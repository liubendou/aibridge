/* SPDX-License-Identifier: GPL-2.0 */
#ifndef _LINUX_AIBRIDGE_TIME_H
#define _LINUX_AIBRIDGE_TIME_H

#include <linux/types.h>
#include <linux/time.h>

struct task_struct;

#ifdef CONFIG_USB_F_AIBRIDGE
bool aibridge_time_is_active(void);
u32 aibridge_time_active_count(void);
void aibridge_time_adjust_ts(struct task_struct *tsk, clockid_t which_clock,
			     struct timespec *ts);
int aibridge_time_freeze(pid_t tgid, u32 uid);
int aibridge_time_resume(pid_t tgid, u32 uid);
int aibridge_time_set_scale(pid_t tgid, u32 uid, u32 scale_num, u32 scale_den);
int aibridge_time_reset(pid_t tgid, u32 uid);
void aibridge_vdso_refresh(void);
#else
static inline bool aibridge_time_is_active(void) { return false; }
static inline void aibridge_time_adjust_ts(struct task_struct *tsk,
					   clockid_t which_clock,
					   struct timespec *ts) {}
#endif

#endif /* _LINUX_AIBRIDGE_TIME_H */
