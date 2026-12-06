/* SPDX-License-Identifier: GPL-2.0 */
#ifndef _LINUX_AIBRIDGE_FRAME_H
#define _LINUX_AIBRIDGE_FRAME_H

#include <linux/types.h>
#include <uapi/linux/aibridge.h>

struct inode;

#ifdef CONFIG_USB_F_AIBRIDGE
void aibridge_mdss_on_commit(void);
u64 aibridge_mdss_get_seq(void);
int aibridge_frame_init(void (*tap_cb)(int x, int y),
			void (*async_cb)(const struct aib_async_event *ev));
void aibridge_frame_exit(void);
int aibridge_frame_snapshot_for_usb(u64 last_seq, struct aib_frame_grab_reply *rep,
				    void **out_buf, u32 *out_len);
void aibridge_frame_unlock_usb(void);
void aibridge_reflex_arm(const struct aib_reflex_rule *rule);
void aibridge_reflex_get_status(struct aib_reflex_status *st);
int aibridge_reflex_capture_template(const struct aib_reflex_tmpl_req *req,
				     struct aib_reflex_tmpl_reply *rep);
bool aibridge_is_frame_inode(struct inode *inode);
#else
static inline void aibridge_mdss_on_commit(void) {}
static inline bool aibridge_is_frame_inode(struct inode *inode) { return false; }
#endif

#endif /* _LINUX_AIBRIDGE_FRAME_H */
