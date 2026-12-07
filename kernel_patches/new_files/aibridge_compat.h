/* SPDX-License-Identifier: GPL-2.0 */
/*
 * aibridge_compat.h - Universal Linux 4.4 -> 6.6+ Kernel API Compatibility Layer
 * Enables AIBridge kernel modules to compile cleanly across legacy non-GKI
 * (4.4/4.9/4.14/4.19) and modern GKI 2.0 (5.4/5.10/5.15/6.1/6.6+) Android trees.
 */
#ifndef _LINUX_AIBRIDGE_COMPAT_H
#define _LINUX_AIBRIDGE_COMPAT_H

#include <linux/version.h>
#include <linux/mm.h>
#include <linux/fs.h>
#include <linux/proc_fs.h>
#include <linux/sched.h>
#include <linux/cpumask.h>

#if LINUX_VERSION_CODE >= KERNEL_VERSION(4, 11, 0)
#include <linux/sched/signal.h>
#include <linux/sched/mm.h>
#include <linux/sched/task.h>
#endif

/* 1. mmap_lock (5.8+) vs mmap_sem (< 5.8) */
static inline void aib_mmap_read_lock(struct mm_struct *mm)
{
#if LINUX_VERSION_CODE >= KERNEL_VERSION(5, 8, 0)
	mmap_read_lock(mm);
#else
	down_read(&mm->mmap_sem);
#endif
}

static inline void aib_mmap_read_unlock(struct mm_struct *mm)
{
#if LINUX_VERSION_CODE >= KERNEL_VERSION(5, 8, 0)
	mmap_read_unlock(mm);
#else
	up_read(&mm->mmap_sem);
#endif
}

/* 2. kernel_read / kernel_write signature change in Linux 4.14 */
static inline ssize_t aib_kernel_read(struct file *file, void *buf,
				      size_t count, loff_t *pos)
{
#if LINUX_VERSION_CODE >= KERNEL_VERSION(4, 14, 0)
	return kernel_read(file, buf, count, pos);
#else
	int ret = kernel_read(file, *pos, (char *)buf, count);
	if (ret > 0)
		*pos += ret;
	return ret;
#endif
}

static inline ssize_t aib_kernel_write(struct file *file, const void *buf,
				       size_t count, loff_t *pos)
{
#if LINUX_VERSION_CODE >= KERNEL_VERSION(4, 14, 0)
	return kernel_write(file, buf, count, pos);
#else
	ssize_t ret = kernel_write(file, (const char *)buf, count, *pos);
	if (ret > 0)
		*pos += ret;
	return ret;
#endif
}

/* 3. vfs_getattr signature change in Linux 4.11 & mtime timespec64 in 4.18 */
static inline int aib_vfs_getattr(struct path *path, struct kstat *stat)
{
#if LINUX_VERSION_CODE >= KERNEL_VERSION(4, 11, 0)
	return vfs_getattr(path, stat, STATX_BASIC_STATS, AT_STATX_SYNC_AS_STAT);
#else
	return vfs_getattr(path, stat);
#endif
}

static inline u64 aib_kstat_mtime_ns(const struct kstat *st)
{
#if LINUX_VERSION_CODE >= KERNEL_VERSION(4, 18, 0)
	return (u64)timespec64_to_ns(&st->mtime);
#else
	return (u64)timespec_to_ns(&st->mtime);
#endif
}

/* 4. access_process_vm flags (FOLL_FORCE|FOLL_WRITE on 4.9+, 1/0 on 4.4) */
static inline int aib_access_process_vm(struct task_struct *tsk,
					unsigned long addr, void *buf,
					int len, bool write)
{
#if LINUX_VERSION_CODE >= KERNEL_VERSION(4, 9, 0)
	unsigned int gup_flags = write ? (FOLL_FORCE | FOLL_WRITE) : FOLL_FORCE;
	return access_process_vm(tsk, addr, buf, len, gup_flags);
#else
	return access_process_vm(tsk, addr, buf, len, write ? 1 : 0);
#endif
}

/* 5. 5-level paging p4d_offset introduced in Linux 4.12 */
static inline pud_t *aib_pud_offset(pgd_t *pgd, unsigned long addr)
{
#if LINUX_VERSION_CODE >= KERNEL_VERSION(4, 12, 0)
	p4d_t *p4d = p4d_offset(pgd, addr);
	if (p4d_none(*p4d) || p4d_bad(*p4d))
		return NULL;
	return pud_offset(p4d, addr);
#else
	return pud_offset(pgd, addr);
#endif
}

/* 6. Universal prime/highest online CPU selection (works on 4/6/8/9/10-core SoCs) */
static inline int aib_select_prime_cpu(int override_cpu)
{
	int c, last_cpu = -1;

	if (override_cpu >= 0 && cpu_online(override_cpu))
		return override_cpu;

	for_each_online_cpu(c)
		last_cpu = c;
	if (last_cpu >= 0)
		return last_cpu;
	return WORK_CPU_UNBOUND;
}

#endif /* _LINUX_AIBRIDGE_COMPAT_H */
