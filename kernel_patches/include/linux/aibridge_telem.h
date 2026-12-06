/* SPDX-License-Identifier: GPL-2.0 */
#ifndef _LINUX_AIBRIDGE_TELEM_H
#define _LINUX_AIBRIDGE_TELEM_H

#include <linux/types.h>
#include <uapi/linux/aibridge.h>

struct task_struct;

#ifdef CONFIG_USB_F_AIBRIDGE
void aibridge_telem_record_binder(int src_pid, int dst_pid,
				  const char *src_comm, const char *dst_comm,
				  u32 code, u64 data_size, u64 is_reply);
void aibridge_telem_record_crash(struct task_struct *t, int sig,
				 unsigned long fault_addr);
void aibridge_telem_subscribe(s32 filter_pid, u32 mask);
u32 aibridge_telem_poll(struct aib_telem_event *out, u32 max_events);
#else
static inline void aibridge_telem_record_binder(int src_pid, int dst_pid,
						const char *src_comm,
						const char *dst_comm,
						u32 code, u64 data_size,
						u64 is_reply) {}
static inline void aibridge_telem_record_crash(struct task_struct *t, int sig,
					       unsigned long fault_addr) {}
#endif

#endif /* _LINUX_AIBRIDGE_TELEM_H */
