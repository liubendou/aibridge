// SPDX-License-Identifier: GPL-2.0
/*
 * aibridge_time.c - EL1 Per-Process/Per-UID Time Freeze & Time Dilation Engine
 *
 * Allows an external AI developer agent to:
 *  1. Freeze a target Android app (SIGSTOP thread group) + pause its perceived
 *     CLOCK_MONOTONIC / CLOCK_BOOTTIME / CLOCK_REALTIME so AI thinking time
 *     equals 0.000ms to the app (no timeouts, no expired tokens, no lost toasts).
 *  2. Scale time velocity (e.g., 5x..20x time dilation) continuously without
 *     affecting system services or hardware timers.
 *
 * Zero overhead when inactive: single atomic_read() check + vDSO stays enabled.
 */

#include <linux/kernel.h>
#include <linux/atomic.h>
#include <linux/spinlock.h>
#include <linux/sched.h>
#include <linux/pid.h>
#include <linux/cred.h>
#include <linux/signal.h>
#include <linux/ktime.h>
#include <linux/math64.h>
#include <linux/aibridge_compat.h>
#include <linux/aibridge_time.h>

#define AIB_TIME_MAX_SLOTS 16

struct aib_time_slot {
	bool in_use;
	bool frozen;
	pid_t tgid;        /* 0 = wildcard */
	u32 uid;           /* 0 = wildcard */

	s64 frozen_accum_ns;
	s64 freeze_start_ns;

	/* Continuous piecewise-linear dilation anchored at (anchor_raw, anchor_virt) */
	s64 anchor_raw_ns;
	s64 anchor_virt_ns;
	u32 scale_num;
	u32 scale_den;
};

static DEFINE_RAW_SPINLOCK(aib_time_lock);
static struct aib_time_slot aib_slots[AIB_TIME_MAX_SLOTS];
static atomic_t aib_active_cnt = ATOMIC_INIT(0);

bool aibridge_time_is_active(void)
{
	return unlikely(atomic_read(&aib_active_cnt) > 0);
}
EXPORT_SYMBOL_GPL(aibridge_time_is_active);

u32 aibridge_time_active_count(void)
{
	return (u32)atomic_read(&aib_active_cnt);
}
EXPORT_SYMBOL_GPL(aibridge_time_active_count);

static int aib_signal_tgid(pid_t tgid, int sig)
{
	struct pid *pid;
	int ret;

	if (tgid <= 0)
		return 0;

	rcu_read_lock();
	pid = find_vpid(tgid);
	if (!pid) {
		rcu_read_unlock();
		return -ESRCH;
	}
	get_pid(pid);
	rcu_read_unlock();

	ret = kill_pid_info(sig, SEND_SIG_PRIV, pid);
	put_pid(pid);
	return ret;
}

static struct aib_time_slot *find_or_alloc_slot_locked(pid_t tgid, u32 uid,
						       bool alloc, bool *created)
{
	int i, free_idx = -1;

	*created = false;
	for (i = 0; i < AIB_TIME_MAX_SLOTS; i++) {
		if (aib_slots[i].in_use) {
			if (aib_slots[i].tgid == tgid && aib_slots[i].uid == uid)
				return &aib_slots[i];
		} else if (free_idx < 0) {
			free_idx = i;
		}
	}
	if (!alloc || free_idx < 0)
		return NULL;

	memset(&aib_slots[free_idx], 0, sizeof(aib_slots[free_idx]));
	aib_slots[free_idx].in_use = true;
	aib_slots[free_idx].tgid = tgid;
	aib_slots[free_idx].uid = uid;
	aib_slots[free_idx].scale_num = 1000;
	aib_slots[free_idx].scale_den = 1000;
	aib_slots[free_idx].anchor_raw_ns = ktime_get_ns();
	aib_slots[free_idx].anchor_virt_ns = aib_slots[free_idx].anchor_raw_ns;
	*created = true;
	return &aib_slots[free_idx];
}

static s64 compute_virt_mono_locked(const struct aib_time_slot *s, s64 now_mono_ns)
{
	s64 eff_raw = now_mono_ns;
	s64 delta_raw;
	s64 scaled_delta;

	if (s->frozen)
		eff_raw = s->freeze_start_ns;
	eff_raw -= s->frozen_accum_ns;

	delta_raw = eff_raw - s->anchor_raw_ns;
	if (s->scale_num == s->scale_den || s->scale_den == 0) {
		scaled_delta = delta_raw;
	} else if (delta_raw >= 0) {
		scaled_delta = div_u64((u64)delta_raw * (u64)s->scale_num,
				       s->scale_den);
	} else {
		scaled_delta = -(s64)div_u64((u64)(-delta_raw) * (u64)s->scale_num,
					     s->scale_den);
	}
	return s->anchor_virt_ns + scaled_delta;
}

int aibridge_time_freeze(pid_t tgid, u32 uid)
{
	unsigned long flags;
	struct aib_time_slot *s;
	bool created = false;
	s64 now_ns;
	int ret = 0;

	if (tgid <= 0 && uid == 0)
		return -EINVAL;

	now_ns = ktime_get_ns();
	raw_spin_lock_irqsave(&aib_time_lock, flags);
	s = find_or_alloc_slot_locked(tgid, uid, true, &created);
	if (!s) {
		raw_spin_unlock_irqrestore(&aib_time_lock, flags);
		return -ENOSPC;
	}
	if (!s->frozen) {
		s->frozen = true;
		s->freeze_start_ns = now_ns;
	}
	if (created)
		atomic_inc(&aib_active_cnt);
	raw_spin_unlock_irqrestore(&aib_time_lock, flags);

	aibridge_vdso_refresh();

	if (tgid > 0)
		ret = aib_signal_tgid(tgid, SIGSTOP);

	pr_info("aibridge_time: FREEZE tgid=%d uid=%u ret=%d\n", tgid, uid, ret);
	return ret;
}
EXPORT_SYMBOL_GPL(aibridge_time_freeze);

int aibridge_time_resume(pid_t tgid, u32 uid)
{
	unsigned long flags;
	struct aib_time_slot *s;
	bool dummy;
	s64 now_ns;
	int ret = 0;

	now_ns = ktime_get_ns();
	raw_spin_lock_irqsave(&aib_time_lock, flags);
	s = find_or_alloc_slot_locked(tgid, uid, false, &dummy);
	if (!s) {
		raw_spin_unlock_irqrestore(&aib_time_lock, flags);
		return -ENOENT;
	}
	if (s->frozen) {
		s64 paused = now_ns - s->freeze_start_ns;
		if (paused > 0)
			s->frozen_accum_ns += paused;
		s->frozen = false;
	}
	raw_spin_unlock_irqrestore(&aib_time_lock, flags);

	if (tgid > 0)
		ret = aib_signal_tgid(tgid, SIGCONT);

	pr_info("aibridge_time: RESUME tgid=%d uid=%u accum_ms=%lld ret=%d\n",
		tgid, uid, div_s64(s->frozen_accum_ns, 1000000), ret);
	return ret;
}
EXPORT_SYMBOL_GPL(aibridge_time_resume);

int aibridge_time_set_scale(pid_t tgid, u32 uid, u32 scale_num, u32 scale_den)
{
	unsigned long flags;
	struct aib_time_slot *s;
	bool created = false;
	s64 now_ns, cur_virt;

	if ((tgid <= 0 && uid == 0) || scale_den == 0 || scale_num == 0)
		return -EINVAL;

	now_ns = ktime_get_ns();
	raw_spin_lock_irqsave(&aib_time_lock, flags);
	s = find_or_alloc_slot_locked(tgid, uid, true, &created);
	if (!s) {
		raw_spin_unlock_irqrestore(&aib_time_lock, flags);
		return -ENOSPC;
	}

	/* Re-anchor so time dilation transitions are strictly continuous */
	cur_virt = compute_virt_mono_locked(s, now_ns);
	s->anchor_raw_ns = (s->frozen ? s->freeze_start_ns : now_ns) - s->frozen_accum_ns;
	s->anchor_virt_ns = cur_virt;
	s->scale_num = scale_num;
	s->scale_den = scale_den;
	if (created)
		atomic_inc(&aib_active_cnt);
	raw_spin_unlock_irqrestore(&aib_time_lock, flags);

	aibridge_vdso_refresh();
	pr_info("aibridge_time: SCALE tgid=%d uid=%u ratio=%u/%u\n",
		tgid, uid, scale_num, scale_den);
	return 0;
}
EXPORT_SYMBOL_GPL(aibridge_time_set_scale);

int aibridge_time_reset(pid_t tgid, u32 uid)
{
	unsigned long flags;
	struct aib_time_slot *s;
	bool dummy;
	bool was_frozen = false;

	raw_spin_lock_irqsave(&aib_time_lock, flags);
	s = find_or_alloc_slot_locked(tgid, uid, false, &dummy);
	if (!s) {
		raw_spin_unlock_irqrestore(&aib_time_lock, flags);
		return -ENOENT;
	}
	was_frozen = s->frozen;
	s->in_use = false;
	s->frozen = false;
	atomic_dec(&aib_active_cnt);
	raw_spin_unlock_irqrestore(&aib_time_lock, flags);

	if (was_frozen && tgid > 0)
		aib_signal_tgid(tgid, SIGCONT);

	aibridge_vdso_refresh();
	pr_info("aibridge_time: RESET tgid=%d uid=%u\n", tgid, uid);
	return 0;
}
EXPORT_SYMBOL_GPL(aibridge_time_reset);

void aibridge_time_adjust_ts(struct task_struct *tsk, clockid_t which_clock,
			     struct timespec *ts)
{
	unsigned long flags;
	int i;
	pid_t tgid;
	u32 uid;
	s64 now_mono_ns, virt_mono_ns, delta_ns;
	s64 ts_ns;

	if (likely(atomic_read(&aib_active_cnt) == 0))
		return;

	if (which_clock != CLOCK_MONOTONIC &&
	    which_clock != CLOCK_MONOTONIC_COARSE &&
	    which_clock != CLOCK_MONOTONIC_RAW &&
	    which_clock != CLOCK_BOOTTIME &&
	    which_clock != CLOCK_REALTIME &&
	    which_clock != CLOCK_REALTIME_COARSE)
		return;

	tgid = task_tgid_nr(tsk);
	uid = from_kuid_munged(current_user_ns(), task_uid(tsk));

	raw_spin_lock_irqsave(&aib_time_lock, flags);
	for (i = 0; i < AIB_TIME_MAX_SLOTS; i++) {
		struct aib_time_slot *s = &aib_slots[i];

		if (!s->in_use)
			continue;
		if ((s->tgid > 0 && s->tgid == tgid) ||
		    (s->uid > 0 && s->uid == uid)) {
			now_mono_ns = ktime_get_ns();
			virt_mono_ns = compute_virt_mono_locked(s, now_mono_ns);
			delta_ns = virt_mono_ns - now_mono_ns;
			raw_spin_unlock_irqrestore(&aib_time_lock, flags);

			ts_ns = timespec_to_ns(ts) + delta_ns;
			if (ts_ns < 0)
				ts_ns = 0;
			*ts = ns_to_timespec(ts_ns);
			return;
		}
	}
	raw_spin_unlock_irqrestore(&aib_time_lock, flags);
}
EXPORT_SYMBOL_GPL(aibridge_time_adjust_ts);
