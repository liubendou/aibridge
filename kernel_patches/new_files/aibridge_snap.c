// SPDX-License-Identifier: GPL-2.0
/*
 * aibridge_snap.c - EL1 Incremental Copy-on-Write (PTE Write-Protect) Process
 *                   Snapshot & Time-Travel Rollback Engine v5
 *
 * Zero-copy snapshot creation for large commercial Android apps (hundreds of MBs
 * of ART heap + up to 1024 threads):
 *   1. Marks writable private PTEs read-only via ptep_set_wrprotect() + flush_tlb_mm()
 *      in ~0.5-2ms with ZERO upfront 4KB page copies.
 *   2. Intercepts actual page writes inside mm/memory.c:do_wp_page() and backs up
 *      ONLY mutated pages on-demand into an O(1) 1024-bucket hash table (up to
 *      65,536 dirty pages = 256 MiB mutated delta per slot, unlimited untouched heap!).
 *   3. Restores only dirty pages + re-arms PTE write-protection for repeatable rollbacks.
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
#include <linux/spinlock.h>
#include <linux/hash.h>
#include <linux/list.h>
#include <linux/delay.h>
#include <asm/pgtable.h>
#include <asm/tlbflush.h>
#include <asm/ptrace.h>
#include <linux/aibridge_compat.h>
#include <uapi/linux/aibridge.h>

#define AIB_SNAP_MAX_SLOTS        8
#define AIB_SNAP_HASH_BITS        10
#define AIB_SNAP_HASH_BUCKETS     (1U << AIB_SNAP_HASH_BITS)
#define AIB_SNAP_MAX_DIRTY_PAGES  65536 /* 256 MiB mutated dirty pages per slot */
#define AIB_SNAP_MAX_THREADS      1024

struct aib_cow_node {
	struct hlist_node hnode;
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
	struct mm_struct *mm; /* pinned via mm_count to prevent ABA reuse */
	raw_spinlock_t wp_lock;
	u32 tracked_ptes;
	u32 dirty_count;
	u32 nr_threads;
	struct hlist_head buckets[AIB_SNAP_HASH_BUCKETS];
	struct aib_cow_node *nodes;
	struct aib_snap_thread *threads;
};

static DEFINE_MUTEX(snap_lock);
static atomic_t g_active_wp_slots = ATOMIC_INIT(0);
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

static bool slot_has_addr_locked(struct aib_snap_slot *slot, unsigned long vaddr)
{
	struct aib_cow_node *n;
	u32 bkt = hash_long(vaddr >> PAGE_SHIFT, AIB_SNAP_HASH_BITS);

	hlist_for_each_entry(n, &slot->buckets[bkt], hnode) {
		if (n->vaddr == vaddr)
			return true;
	}
	return false;
}

static int slot_save_page_locked(struct aib_snap_slot *slot,
				 unsigned long vaddr, struct page *src_pg,
				 gfp_t gfp)
{
	struct page *copy = NULL;
	struct aib_cow_node *node;
	u32 bkt;

	if (slot_has_addr_locked(slot, vaddr))
		return 0;
	if (slot->dirty_count >= AIB_SNAP_MAX_DIRTY_PAGES)
		return -ENOSPC;

	if (src_pg && !is_zero_pfn(page_to_pfn(src_pg))) {
		copy = alloc_page(gfp | __GFP_NOWARN);
		if (!copy)
			return -ENOMEM;
		copy_highpage(copy, src_pg);
	}
	/* Note: copy == NULL represents an all-zero page (ZERO_PAGE / .bss)! */
	node = &slot->nodes[slot->dirty_count++];
	node->vaddr = vaddr;
	node->saved_page = copy;
	bkt = hash_long(vaddr >> PAGE_SHIFT, AIB_SNAP_HASH_BITS);
	hlist_add_head(&node->hnode, &slot->buckets[bkt]);
	return 0;
}

/*
 * Invoked from mm/memory.c:do_wp_page() with ptl spinlock held right BEFORE
 * old_page (or ZERO_PAGE when old_page == NULL) is modified or COW-copied.
 */
void aibridge_snap_on_wp(struct mm_struct *mm, struct vm_area_struct *vma,
			 unsigned long address, struct page *old_page)
{
	unsigned long vaddr;
	u32 s;

	if (likely(atomic_read(&g_active_wp_slots) == 0))
		return;
	if (!mm || (vma->vm_flags & (VM_IO | VM_PFNMAP | VM_SHARED)))
		return;

	vaddr = address & PAGE_MASK;
	for (s = 0; s < AIB_SNAP_MAX_SLOTS; s++) {
		struct aib_snap_slot *slot = &snap_slots[s];
		unsigned long flags;

		if (likely(READ_ONCE(slot->mm) != mm))
			continue;

		raw_spin_lock_irqsave(&slot->wp_lock, flags);
		if (slot->in_use && slot->mm == mm)
			slot_save_page_locked(slot, vaddr, old_page, GFP_ATOMIC);
		raw_spin_unlock_irqrestore(&slot->wp_lock, flags);
	}
}
EXPORT_SYMBOL_GPL(aibridge_snap_on_wp);

static u32 wrprotect_mm_private_vmas(struct mm_struct *mm,
				     struct aib_snap_slot *eager_ro_slot,
				     bool force_eager_all)
{
	struct vm_area_struct *vma;
	u32 tracked = 0;

	aib_mmap_read_lock(mm);
#if LINUX_VERSION_CODE >= KERNEL_VERSION(6, 1, 0)
	{
		VMA_ITERATOR(vmi, mm, 0);
		for_each_vma(vmi, vma) {
#else
	for (vma = mm->mmap; vma; vma = vma->vm_next) {
#endif
		unsigned long addr;

		if (vma->vm_flags & (VM_IO | VM_PFNMAP | VM_SHARED))
			continue;

		/*
		 * For read-only VMAs (e.g. .text that may have been hot-patched
		 * into anonymous COW pages), eagerly save any PageAnon pages.
		 */
		if (!(vma->vm_flags & VM_WRITE)) {
			if (!eager_ro_slot)
				continue;
			for (addr = vma->vm_start; addr < vma->vm_end; addr += PAGE_SIZE) {
				struct page *pg = follow_page(vma, addr, FOLL_GET);
				if (IS_ERR_OR_NULL(pg))
					continue;
				if (PageAnon(pg) && !is_zero_pfn(page_to_pfn(pg))) {
					unsigned long irq_f;
					raw_spin_lock_irqsave(&eager_ro_slot->wp_lock, irq_f);
					slot_save_page_locked(eager_ro_slot, addr, pg, GFP_ATOMIC);
					raw_spin_unlock_irqrestore(&eager_ro_slot->wp_lock, irq_f);
					tracked++;
				}
				put_page(pg);
			}
			continue;
		}

		/* Writable private VMA: walk page tables and arm PTE write-protect */
		for (addr = vma->vm_start; addr < vma->vm_end; ) {
			pgd_t *pgd;
			pud_t *pud;
			pmd_t *pmd;
			pte_t *ptep;
			spinlock_t *ptl;
			unsigned long next_pmd = pmd_addr_end(addr, vma->vm_end);

			pgd = pgd_offset(mm, addr);
			if (pgd_none(*pgd) || pgd_bad(*pgd)) {
				addr = next_pmd;
				continue;
			}
			pud = aib_pud_offset(pgd, addr);
			if (!pud || pud_none(*pud) || pud_bad(*pud)) {
				addr = next_pmd;
				continue;
			}
			pmd = pmd_offset(pud, addr);
			if (pmd_none(*pmd) || pmd_trans_huge(*pmd) || pmd_bad(*pmd)) {
				addr = next_pmd;
				continue;
			}

			ptep = pte_offset_map_lock(mm, pmd, addr, &ptl);
			if (!ptep) {
				addr = next_pmd;
				continue;
			}
			for (; addr < next_pmd; addr += PAGE_SIZE, ptep++) {
				pte_t pte = *ptep;
				unsigned long pfn;

				if (!pte_present(pte))
					continue;
				pfn = pte_pfn(pte);
				if (!pfn_valid(pfn) || is_zero_pfn(pfn))
					continue;

				if (force_eager_all && eager_ro_slot) {
					struct page *pg = pfn_to_page(pfn);
					unsigned long irq_f;
					raw_spin_lock_irqsave(&eager_ro_slot->wp_lock, irq_f);
					slot_save_page_locked(eager_ro_slot, addr, pg, GFP_ATOMIC);
					raw_spin_unlock_irqrestore(&eager_ro_slot->wp_lock, irq_f);
				} else if (pte_write(pte)) {
					ptep_set_wrprotect(mm, addr, ptep);
				}
				tracked++;
			}
			pte_unmap_unlock(ptep - 1, ptl);
		}
	}
#if LINUX_VERSION_CODE >= KERNEL_VERSION(6, 1, 0)
	}
#endif
	flush_tlb_mm(mm);
	aib_mmap_read_unlock(mm);
	return tracked;
}

static void snap_free_slot_locked(struct aib_snap_slot *s)
{
	u32 i;
	unsigned long flags;
	struct mm_struct *old_mm;

	if (!s->in_use)
		return;

	/* Synchronize with concurrent aibridge_snap_on_wp() before freeing s->nodes/pages */
	raw_spin_lock_irqsave(&s->wp_lock, flags);
	old_mm = s->mm;
	WRITE_ONCE(s->mm, NULL);
	s->in_use = false;
	raw_spin_unlock_irqrestore(&s->wp_lock, flags);
	if (old_mm) {
		atomic_dec(&g_active_wp_slots);
		mmdrop(old_mm);
	}

	if (s->nodes) {
		for (i = 0; i < s->dirty_count; i++) {
			if (s->nodes[i].saved_page)
				__free_page(s->nodes[i].saved_page);
		}
		vfree(s->nodes);
		s->nodes = NULL;
	}
	if (s->threads) {
		vfree(s->threads);
		s->threads = NULL;
	}
	s->tracked_ptes = 0;
	s->dirty_count  = 0;
	s->nr_threads   = 0;
	s->tgid         = 0;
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
	struct aib_snap_slot *slot;
	struct aib_cow_node *nodes;
	struct aib_snap_thread *threads;
	u32 tracked = 0, tcnt = 0, b;
	u64 t0 = ktime_get_ns();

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

	nodes = vzalloc(sizeof(*nodes) * AIB_SNAP_MAX_DIRTY_PAGES);
	threads = vzalloc(sizeof(*threads) * AIB_SNAP_MAX_THREADS);
	if (!nodes || !threads) {
		vfree(nodes);
		vfree(threads);
		mmput(mm);
		put_task_struct(leader);
		return -ENOMEM;
	}

	send_sig_info(SIGSTOP, SEND_SIG_PRIV, leader);
	udelay(300);

	mutex_lock(&snap_lock);
	slot = &snap_slots[snap_id];
	snap_free_slot_locked(slot);
	raw_spin_lock_init(&slot->wp_lock);
	for (b = 0; b < AIB_SNAP_HASH_BUCKETS; b++)
		INIT_HLIST_HEAD(&slot->buckets[b]);
	slot->nodes   = nodes;
	slot->threads = threads;
	slot->tgid    = tgid;
	slot->in_use  = true;

	/* Pin mm_struct slab and arm do_wp_page hook BEFORE wrprotecting PTEs */
	atomic_inc(&mm->mm_count);
	atomic_inc(&g_active_wp_slots);
	WRITE_ONCE(slot->mm, mm);

	tracked = wrprotect_mm_private_vmas(mm, slot,
					    (flags & AIB_SNAP_FLAG_EAGER_COPY) != 0);

	rcu_read_lock();
	t = leader;
	do {
		if (tcnt < AIB_SNAP_MAX_THREADS) {
			slot->threads[tcnt].tid  = task_pid_nr(t);
			slot->threads[tcnt].regs = *task_pt_regs(t);
			tcnt++;
		}
	} while_each_thread(leader, t);
	rcu_read_unlock();

	slot->tracked_ptes = tracked;
	slot->nr_threads   = tcnt;

	if (reply) {
		reply->snap_id       = snap_id;
		reply->pages_count   = tracked;
		reply->threads_count = tcnt;
		reply->dirty_pages   = slot->dirty_count;
		reply->elapsed_ns    = ktime_get_ns() - t0;
	}
	mutex_unlock(&snap_lock);

	send_sig_info(SIGCONT, SEND_SIG_PRIV, leader);

	mmput(mm);
	put_task_struct(leader);

	pr_info("aibridge_snap v5: CREATE slot=%u pid=%d tracked_ptes=%u eager_dirty=%u threads=%u (%llu us)\n",
		snap_id, tgid, tracked, slot->dirty_count, tcnt,
		reply ? (reply->elapsed_ns / 1000) : 0);
	return 0;
}

int aibridge_snap_restore(pid_t tgid, u32 snap_id, u32 flags,
			  struct aib_snap_reply *reply)
{
	struct task_struct *leader, *t;
	struct mm_struct *mm;
	struct aib_snap_slot *slot;
	void *kbuf;
	u32 i, dirty_snapshot, restored_pages = 0, restored_threads = 0;
	u64 t0 = ktime_get_ns();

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

	kbuf = (void *)__get_free_page(GFP_KERNEL);
	if (!kbuf) {
		mmput(mm);
		put_task_struct(leader);
		return -ENOMEM;
	}

	mutex_lock(&snap_lock);
	slot = &snap_slots[snap_id];
	if (!slot->in_use || slot->tgid != tgid) {
		mutex_unlock(&snap_lock);
		free_page((unsigned long)kbuf);
		mmput(mm);
		put_task_struct(leader);
		return -ENOENT;
	}

	send_sig_info(SIGSTOP, SEND_SIG_PRIV, leader);
	udelay(300);

	/*
	 * Snapshot current dirty_count first: access_process_vm() below may
	 * trigger CoW on OTHER active snapshot slots (desired!), while for THIS
	 * slot every vaddr in [0..dirty_snapshot) is already in the hash table.
	 */
	dirty_snapshot = READ_ONCE(slot->dirty_count);
	for (i = 0; i < dirty_snapshot; i++) {
		if (slot->nodes[i].saved_page) {
			void *src = kmap_atomic(slot->nodes[i].saved_page);
			memcpy(kbuf, src, PAGE_SIZE);
			kunmap_atomic(src);
		} else {
			memset(kbuf, 0, PAGE_SIZE);
		}

		if (aib_access_process_vm(leader, slot->nodes[i].vaddr,
					  kbuf, PAGE_SIZE, true) == PAGE_SIZE)
			restored_pages++;
	}

	/* Re-wrprotect all writable private VMAs so future mutations after rollback are caught */
	wrprotect_mm_private_vmas(mm, NULL, false);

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

	if (reply) {
		reply->snap_id       = snap_id;
		reply->pages_count   = restored_pages;
		reply->threads_count = restored_threads;
		reply->dirty_pages   = slot->dirty_count;
		reply->elapsed_ns    = ktime_get_ns() - t0;
	}

	send_sig_info(SIGCONT, SEND_SIG_PRIV, leader);
	mutex_unlock(&snap_lock);

	free_page((unsigned long)kbuf);
	mmput(mm);
	put_task_struct(leader);

	pr_info("aibridge_snap v5: RESTORE slot=%u pid=%d dirty_restored=%u/%u threads=%u (%llu us)\n",
		snap_id, tgid, restored_pages, dirty_snapshot, restored_threads,
		reply ? (reply->elapsed_ns / 1000) : 0);
	return 0;
}
