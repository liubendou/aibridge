// SPDX-License-Identifier: GPL-2.0
/*
 * aibridge_telem.c - Zero-Overhead Kernel Telemetry Radar v5
 *
 * Captures real-time Binder IPC transactions WITH parsed UTF-16 AIDL Interface
 * Descriptors (e.g. "android.app.IActivityTaskManager") and fatal crash signals
 * (SIGSEGV/SIGBUS/SIGILL/SIGFPE/SIGABRT with exact PC & fault address), plus
 * instant zero-polling asynchronous USB push notifications.
 */

#include <linux/kernel.h>
#include <linux/atomic.h>
#include <linux/spinlock.h>
#include <linux/sched.h>
#include <linux/ktime.h>
#include <linux/string.h>
#include <asm/ptrace.h>
#include <linux/aibridge_compat.h>
#include <linux/aibridge_telem.h>

#define AIB_TELEM_RING_SIZE 1024
#define AIB_TELEM_RING_MASK (AIB_TELEM_RING_SIZE - 1)

static DEFINE_RAW_SPINLOCK(telem_lock);
static struct aib_telem_event telem_ring[AIB_TELEM_RING_SIZE];
static u32 telem_head;
static u32 telem_tail;

static atomic_t telem_mask = ATOMIC_INIT(0);
static atomic_t telem_filter_pid = ATOMIC_INIT(0);
static void (*telem_async_cb)(const struct aib_async_event *ev);

void aibridge_telem_set_async_cb(void (*cb)(const struct aib_async_event *ev))
{
	WRITE_ONCE(telem_async_cb, cb);
}
EXPORT_SYMBOL_GPL(aibridge_telem_set_async_cb);

static inline bool is_aidl_char(u16 c)
{
	return (c >= 'a' && c <= 'z') ||
	       (c >= 'A' && c <= 'Z') ||
	       (c >= '0' && c <= '9') ||
	       c == '.' || c == '_' || c == '$' || c == '/';
}

/*
 * Fast self-aligning Android Parcel InterfaceToken extractor.
 * Handles Android 7..16 Parcel headers (strict_mode_policy, work_source_uid,
 * 'SYST'/'VNDR' stability header) by scanning 32-bit aligned offsets 4..16.
 */
static void extract_binder_iface(const void *parcel_kbuf, u64 data_size,
				 char *out, size_t out_sz)
{
	const u8 *p = parcel_kbuf;
	u32 off;

	out[0] = '\0';
	if (!p || data_size < 24 || out_sz < 2)
		return;

	for (off = 4; off <= 16; off += 4) {
		u32 u16_len;
		const u16 *u16p;
		u32 i, copy_n;
		bool has_dot = false;
		bool valid = true;

		if (off + 4 > data_size)
			break;
		u16_len = *(const u32 *)(p + off);
		if (u16_len < 6 || u16_len > 128)
			continue;
		if ((u64)off + 4 + ((u64)(u16_len + 1) * 2) > data_size)
			continue;

		u16p = (const u16 *)(p + off + 4);
		if (u16p[u16_len] != 0)
			continue;

		for (i = 0; i < u16_len; i++) {
			u16 ch = u16p[i];
			if (!is_aidl_char(ch)) {
				valid = false;
				break;
			}
			if (ch == '.' || ch == '/')
				has_dot = true;
		}
		if (!valid || !has_dot)
			continue;

		/* Keep tail if longer than out_sz - 1 so class name is preserved */
		if (u16_len >= out_sz) {
			u32 skip = u16_len - (u32)(out_sz - 1);
			u16p += skip;
			copy_n = (u32)(out_sz - 1);
		} else {
			copy_n = u16_len;
		}
		for (i = 0; i < copy_n; i++)
			out[i] = (char)(u16p[i] & 0x7F);
		out[copy_n] = '\0';
		return;
	}
}

static void telem_push_locked(const struct aib_telem_event *ev)
{
	telem_ring[telem_head & AIB_TELEM_RING_MASK] = *ev;
	telem_head++;
	if (telem_head - telem_tail > AIB_TELEM_RING_SIZE)
		telem_tail = telem_head - AIB_TELEM_RING_SIZE;
}

void aibridge_telem_record_binder(int src_pid, int dst_pid,
				  const char *src_comm, const char *dst_comm,
				  u32 code, u64 data_size, u64 is_reply,
				  const void *parcel_kbuf)
{
	u32 mask = (u32)atomic_read(&telem_mask);
	s32 fpid;
	unsigned long flags;
	struct aib_telem_event ev;

	if (likely(!(mask & AIB_TELEM_MASK_BINDER)))
		return;

	fpid = atomic_read(&telem_filter_pid);
	if (fpid > 0 && src_pid != fpid && dst_pid != fpid)
		return;

	memset(&ev, 0, sizeof(ev));
	ev.ts_ns   = ktime_get_ns();
	ev.type    = AIB_TELEM_TYPE_BINDER;
	ev.src_pid = src_pid;
	ev.dst_pid = dst_pid;
	ev.code    = code;
	ev.val0    = data_size;
	ev.val1    = is_reply;
	if (src_comm)
		strlcpy(ev.src_comm, src_comm, sizeof(ev.src_comm));
	if (dst_comm)
		strlcpy(ev.dst_comm, dst_comm, sizeof(ev.dst_comm));
	if (!is_reply && parcel_kbuf)
		extract_binder_iface(parcel_kbuf, data_size,
				     ev.iface, sizeof(ev.iface));

	raw_spin_lock_irqsave(&telem_lock, flags);
	telem_push_locked(&ev);
	raw_spin_unlock_irqrestore(&telem_lock, flags);
}
EXPORT_SYMBOL_GPL(aibridge_telem_record_binder);

void aibridge_telem_record_crash(struct task_struct *t, int sig,
				 unsigned long fault_addr)
{
	u32 mask = (u32)atomic_read(&telem_mask);
	s32 fpid;
	unsigned long flags;
	struct aib_telem_event ev;
	struct pt_regs *regs;
	void (*cb)(const struct aib_async_event *ev);

	if (likely(!(mask & AIB_TELEM_MASK_CRASH)))
		return;

	if (!t)
		return;

	fpid = atomic_read(&telem_filter_pid);
	if (fpid > 0 && task_tgid_nr(t) != fpid)
		return;

	memset(&ev, 0, sizeof(ev));
	ev.ts_ns   = ktime_get_ns();
	ev.type    = AIB_TELEM_TYPE_CRASH;
	ev.src_pid = task_tgid_nr(t);
	ev.dst_pid = sig;
	ev.code    = task_pid_nr(t);
	regs       = task_pt_regs(t);
	ev.val0    = regs ? regs->pc : 0;
	ev.val1    = fault_addr;
	strlcpy(ev.src_comm, t->comm, sizeof(ev.src_comm));
	strlcpy(ev.dst_comm, "FATAL_SIG", sizeof(ev.dst_comm));

	raw_spin_lock_irqsave(&telem_lock, flags);
	telem_push_locked(&ev);
	raw_spin_unlock_irqrestore(&telem_lock, flags);

	cb = READ_ONCE(telem_async_cb);
	if (cb && (mask & AIB_TELEM_MASK_ASYNC)) {
		struct aib_async_event aev;

		memset(&aev, 0, sizeof(aev));
		aev.event_type = AIB_ASYNC_TYPE_CRASH;
		aev.pid        = ev.src_pid;
		aev.val0       = ev.val0;
		aev.val1       = ev.val1;
		snprintf(aev.detail, sizeof(aev.detail), "%s:sig=%d",
			 ev.src_comm, sig);
		cb(&aev);
	}
}
EXPORT_SYMBOL_GPL(aibridge_telem_record_crash);

void aibridge_telem_subscribe(s32 filter_pid, u32 mask)
{
	unsigned long flags;

	raw_spin_lock_irqsave(&telem_lock, flags);
	telem_head = 0;
	telem_tail = 0;
	raw_spin_unlock_irqrestore(&telem_lock, flags);

	atomic_set(&telem_filter_pid, filter_pid);
	atomic_set(&telem_mask, (int)mask);
	pr_info("aibridge_telem: subscribe pid=%d mask=0x%x\n", filter_pid, mask);
}
EXPORT_SYMBOL_GPL(aibridge_telem_subscribe);

u32 aibridge_telem_poll(struct aib_telem_event *out, u32 max_events)
{
	unsigned long flags;
	u32 count = 0;

	raw_spin_lock_irqsave(&telem_lock, flags);
	while (count < max_events && telem_tail != telem_head) {
		out[count++] = telem_ring[telem_tail & AIB_TELEM_RING_MASK];
		telem_tail++;
	}
	raw_spin_unlock_irqrestore(&telem_lock, flags);
	return count;
}
EXPORT_SYMBOL_GPL(aibridge_telem_poll);
