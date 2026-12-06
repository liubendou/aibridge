// SPDX-License-Identifier: GPL-2.0
/*
 * aibridge_snap.c - EL1 Millisecond Process Memory & Register Snapshot / Rollback
 *
 * Captures every resident anonymous (PageAnon) page of a target process
 * (heap, stack, modified .data/.bss, and live COW-patched .text pages) plus
 * full ARM64 pt_regs for all threads, allowing ~1-5ms time-travel rollback
 * directly from host AI commands over USB.
 */

#include <linux/kernel.h>
#include <linux/slab.h>
#include <linux/vmalloc.h>
#include <linux/mm.h>
#include <linux/highmem.h>
#include <linux/sched.h>
#include <linux/pid.h>
#include <linux/signal.h>
#include <linux/ktime.h>
#include <linux/mutex.h>
#include <linux/delay.h>
#include <asm/ptrace.h>
#include <uapi/linux/aibridge.h>

#define AIB_SNAP_MAX_SLOTS    8
#define AIB_SNAP_MAX_PAGES    8192  /* Up to 32 MiB resident anon state per slot */
#define AIB_SNAP_MAX_THREADS  64

struct aib_snap_page {
	unsigned long vaddr;
	struct page *saved_page;
};

struct aib_snap_thread {
	pid_t tid;
	struct pt_regs regs;
};

struct aib_snap_slot {
	bool in_use;
	pid_t tgid;
	u32 nr_pages;
	u32 nr_threads;
	struct aib_snap_page *pages;
	struct aib_snap_thread threads[AIB_SNAP_MAX_THREADS];
};

static DEFINE_MUTEX(snap_lock);
static struct aib_snap_slot snap_slots[AIB_SNAP_MAX_SLOTS];

static struct task_struct *snap_find_leader(pid_t nr)
{
	struct pid *pid;
	struct task_struct *tsk;

	rcu_read_lock();
	pid = find_vpid(nr);
	tsk = pid ? pid_task(pid, PIDTYPE_PID) : NULL;
	if (tsk) {
		tsk = tsk->group_leader;
		get_task_struct(tsk);
	}
	rcu_read_unlock();
	return tsk;
}

static void snap_free_slot_locked(struct aib_snap_slot *s)
{
	u32 i;

	if (!s->in_use)
		return;
	if (s->pages) {
		for (i = 0; i < s->nr_pages; i++) {
			if (s->pages[i].saved_page)
				__free_page(s->pages[i].saved_page);
		}
		vfree(s->pages);
		s->pages = NULL;
	}
	s->nr_pages = 0;
	s->nr_threads = 0;
	s->tgid = 0;
	s->in_use = false;
}

int aibridge_snap_drop(u32 snap_id)
{
	if (snap_id >= AIB_SNAP_MAX_SLOTS)
		return -EINVAL;
	mutex_lock(&snap_lock);
	snap_free_slot_locked(&snap_slots[snap_id]);
	mutex_unlock(&snap_lock);
	return 0;
}

int aibridge_snap_create(pid_t tgid, u32 snap_id, u32 flags,
			 struct aib_snap_reply *reply)
{
	struct task_struct *leader, *t;
	struct mm_struct *mm;
	struct vm_area_struct *vma;
	struct aib_snap_slot *slot;
	struct aib_snap_page *arr;
	u32 count = 0, tcnt = 0;
	u64 t0 = ktime_get_ns();
	int ret = 0;

	if (snap_id >= AIB_SNAP_MAX_SLOTS || tgid <= 0)
		return -EINVAL;

	leader = snap_find_leader(tgid);
	if (!leader)
		return -ESRCH;

	mm = get_task_mm(leader);
	if (!mm) {
		put_task_struct(leader);
		return -ESRCH;
	}

	arr = vzalloc(sizeof(*arr) * AIB_SNAP_MAX_PAGES);
	if (!arr) {
		mmput(mm);
		put_task_struct(leader);
		return -ENOMEM;
	}

	/* Pause process group cleanly for consistent point-in-time snapshot */
	send_sig_info(SIGSTOP, SEND_SIG_PRIV, leader);
	udelay(300);

	down_read(&mm->mmap_sem);
	for (vma = mm->mmap; vma && count < AIB_SNAP_MAX_PAGES; vma = vma->vm_next) {
		unsigned long addr;

		if (vma->vm_flags & (VM_IO | VM_PFNMAP | VM_SHARED))
			continue;

		for (addr = vma->vm_start;
		     addr < vma->vm_end && count < AIB_SNAP_MAX_PAGES;
		     addr += PAGE_SIZE) {
			struct page *pg;
			struct page *copy;
			void *src, *dst;

			pg = follow_page(vma, addr, FOLL_GET);
			if (IS_ERR_OR_NULL(pg))
				continue;

			/*
			 * Snapshot resident anonymous pages AND resident private
			 * writable pages (captures initial untouched .data/.bss,
			 * heap, stack, AND live COW-patched .text pages!).
			 */
			if ((!(PageAnon(pg) || (vma->vm_flags & VM_WRITE))) ||
			    is_zero_pfn(page_to_pfn(pg))) {
				put_page(pg);
				continue;
			}

			copy = alloc_page(GFP_KERNEL);
			if (!copy) {
				put_page(pg);
				ret = -ENOMEM;
				break;
			}

			src = kmap_atomic(pg);
			dst = kmap_atomic(copy);
			memcpy(dst, src, PAGE_SIZE);
			kunmap_atomic(dst);
			kunmap_atomic(src);
			put_page(pg);

			arr[count].vaddr = addr;
			arr[count].saved_page = copy;
			count++;
		}
		if (ret)
			break;
	}
	up_read(&mm->mmap_sem);

	mutex_lock(&snap_lock);
	slot = &snap_slots[snap_id];
	snap_free_slot_locked(slot);

	if (ret == 0) {
		rcu_read_lock();
		t = leader;
		do {
			if (tcnt < AIB_SNAP_MAX_THREADS) {
				slot->threads[tcnt].tid = task_pid_nr(t);
				slot->threads[tcnt].regs = *task_pt_regs(t);
				tcnt++;
			}
		} while_each_thread(leader, t);
		rcu_read_unlock();

		slot->in_use     = true;
		slot->tgid       = tgid;
		slot->pages      = arr;
		slot->nr_pages   = count;
		slot->nr_threads = tcnt;
		arr = NULL;
	}
	mutex_unlock(&snap_lock);

	/* Resume process immediately after snapshot capture */
	send_sig_info(SIGCONT, SEND_SIG_PRIV, leader);

	if (arr) {
		u32 i;
		for (i = 0; i < count; i++)
			if (arr[i].saved_page)
				__free_page(arr[i].saved_page);
		vfree(arr);
	}

	mmput(mm);
	put_task_struct(leader);

	if (ret == 0 && reply) {
		reply->snap_id       = snap_id;
		reply->pages_count   = count;
		reply->threads_count = tcnt;
		reply->reserved      = 0;
		reply->elapsed_ns    = ktime_get_ns() - t0;
	}
	pr_info("aibridge_snap: CREATE slot=%u pid=%d pages=%u threads=%u (%llu us)\n",
		snap_id, tgid, count, tcnt,
		reply ? (reply->elapsed_ns / 1000) : 0);
	return ret;
}

int aibridge_snap_restore(pid_t tgid, u32 snap_id, u32 flags,
			  struct aib_snap_reply *reply)
{
	struct task_struct *leader, *t;
	struct aib_snap_slot *slot;
	void *kbuf;
	u32 i, restored_pages = 0, restored_threads = 0;
	u64 t0 = ktime_get_ns();

	if (snap_id >= AIB_SNAP_MAX_SLOTS || tgid <= 0)
		return -EINVAL;

	leader = snap_find_leader(tgid);
	if (!leader)
		return -ESRCH;

	kbuf = (void *)__get_free_page(GFP_KERNEL);
	if (!kbuf) {
		put_task_struct(leader);
		return -ENOMEM;
	}

	mutex_lock(&snap_lock);
	slot = &snap_slots[snap_id];
	if (!slot->in_use || slot->tgid != tgid) {
		mutex_unlock(&snap_lock);
		free_page((unsigned long)kbuf);
		put_task_struct(leader);
		return -ENOENT;
	}

	send_sig_info(SIGSTOP, SEND_SIG_PRIV, leader);
	udelay(300);

	for (i = 0; i < slot->nr_pages; i++) {
		void *src = kmap_atomic(slot->pages[i].saved_page);
		memcpy(kbuf, src, PAGE_SIZE);
		kunmap_atomic(src);

		if (access_process_vm(leader, slot->pages[i].vaddr,
				      kbuf, PAGE_SIZE, 1) == PAGE_SIZE)
			restored_pages++;
	}

	if (flags & AIB_SNAP_FLAG_WITH_REGS) {
		rcu_read_lock();
		t = leader;
		do {
			pid_t tid = task_pid_nr(t);
			for (i = 0; i < slot->nr_threads; i++) {
				if (slot->threads[i].tid == tid) {
					*task_pt_regs(t) = slot->threads[i].regs;
					restored_threads++;
					break;
				}
			}
		} while_each_thread(leader, t);
		rcu_read_unlock();
	}

	send_sig_info(SIGCONT, SEND_SIG_PRIV, leader);
	mutex_unlock(&snap_lock);

	free_page((unsigned long)kbuf);
	put_task_struct(leader);

	if (reply) {
		reply->snap_id       = snap_id;
		reply->pages_count   = restored_pages;
		reply->threads_count = restored_threads;
		reply->reserved      = 0;
		reply->elapsed_ns    = ktime_get_ns() - t0;
	}
	pr_info("aibridge_snap: RESTORE slot=%u pid=%d pages=%u threads=%u (%llu us)\n",
		snap_id, tgid, restored_pages, restored_threads,
		reply ? (reply->elapsed_ns / 1000) : 0);
	return 0;
}
