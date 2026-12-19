// SPDX-License-Identifier: GPL-2.0
/*
 * aibridge_frame.c - Kernel Shared Frame Buffer (/proc/aibridge_frame) +
 *                    MDSS Commit Tracker + CPU 7 Local Visual Reflex Engine v5
 *
 * Supports:
 *   1. Average ROI RGB color matching & baseline drift triggers
 *   2. 4x4 Spatial Grid (16 sub-cells x luma/chroma) structural template matching
 *   3. Zero-polling instant EP1 IN asynchronous push notification on trigger
 */

#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/proc_fs.h>
#include <linux/namei.h>
#include <linux/magic.h>
#include <linux/fs.h>
#include <linux/uaccess.h>
#include <linux/vmalloc.h>
#include <linux/mutex.h>
#include <linux/atomic.h>
#include <linux/ktime.h>
#include <linux/aibridge_compat.h>
#include <linux/aibridge_frame.h>

#define AIB_FRAME_MAX_BYTES (2 * 1024 * 1024)

static atomic64_t mdss_commit_seq = ATOMIC64_INIT(0);
static atomic64_t mdss_commit_ns  = ATOMIC64_INIT(0);

static DEFINE_MUTEX(frame_lock);
static u8 *frame_buf;
static u16 frame_w;
static u16 frame_h;
static u32 frame_fmt;
static u32 frame_len;
static u64 frame_seq;
static u64 frame_ts_ns;

static struct aib_reflex_rule reflex_rule;
static struct aib_reflex_status reflex_st;
static bool reflex_have_base;
static u8 reflex_base_r, reflex_base_g, reflex_base_b;
static void (*reflex_tap_cb)(int x, int y);
static void (*reflex_async_cb)(const struct aib_async_event *ev);

static unsigned long aib_frame_ino;
static struct proc_dir_entry *aib_frame_pde;
static bool aib_frame_registered;

void aibridge_mdss_on_commit(void)
{
	atomic64_inc(&mdss_commit_seq);
	atomic64_set(&mdss_commit_ns, (s64)ktime_get_ns());
}
EXPORT_SYMBOL_GPL(aibridge_mdss_on_commit);

u64 aibridge_mdss_get_seq(void)
{
	return (u64)atomic64_read(&mdss_commit_seq);
}
EXPORT_SYMBOL_GPL(aibridge_mdss_get_seq);

bool aibridge_is_frame_inode(struct inode *inode)
{
	return aib_frame_ino && inode && inode->i_sb &&
	       inode->i_sb->s_magic == PROC_SUPER_MAGIC &&
	       inode->i_ino == aib_frame_ino;
}
EXPORT_SYMBOL_GPL(aibridge_is_frame_inode);

/*
 * Compute 4x4 spatial cell signature (32 bytes: 16 cells x [luma, rg_bias])
 * plus overall ROI average RGB. Distinguishes structural icon/text shapes even
 * when two regions share identical overall average RGB.
 */
static bool compute_roi_grid_locked(u16 rx, u16 ry, u16 rw, u16 rh,
				    u8 out_grid[32], u8 *out_r, u8 *out_g, u8 *out_b)
{
	u32 x0, y0, x1, y1, w, h, gx, gy;
	u64 tot_r = 0, tot_g = 0, tot_b = 0, tot_cnt = 0;

	if (!frame_buf || frame_fmt != AIB_FRAME_FMT_RGB565 ||
	    frame_w == 0 || frame_h == 0)
		return false;

	x0 = min_t(u32, rx, frame_w - 1);
	y0 = min_t(u32, ry, frame_h - 1);
	x1 = min_t(u32, x0 + max_t(u32, rw, 4), frame_w);
	y1 = min_t(u32, y0 + max_t(u32, rh, 4), frame_h);
	w  = max_t(u32, x1 - x0, 1);
	h  = max_t(u32, y1 - y0, 1);

	for (gy = 0; gy < 4; gy++) {
		u32 cy0 = y0 + (gy * h) / 4;
		u32 cy1 = max_t(u32, cy0 + 1, y0 + ((gy + 1) * h) / 4);
		cy1 = min_t(u32, cy1, frame_h);

		for (gx = 0; gx < 4; gx++) {
			u32 cx0 = x0 + (gx * w) / 4;
			u32 cx1 = max_t(u32, cx0 + 1, x0 + ((gx + 1) * w) / 4);
			u64 sr = 0, sg = 0, sb = 0;
			u32 cnt = 0, x, y;
			u32 idx = (gy * 4 + gx) * 2;

			cx1 = min_t(u32, cx1, frame_w);
			for (y = cy0; y < cy1; y++) {
				const u16 *row = (const u16 *)(frame_buf + (y * frame_w * 2));
				for (x = cx0; x < cx1; x++) {
					u16 p = row[x];
					sr += (u8)(((p >> 11) & 0x1F) << 3);
					sg += (u8)(((p >> 5)  & 0x3F) << 2);
					sb += (u8)((p         & 0x1F) << 3);
					cnt++;
				}
			}
			if (cnt > 0) {
				u32 r = (u32)(sr / cnt);
				u32 g = (u32)(sg / cnt);
				u32 b = (u32)(sb / cnt);
				u32 luma = (r * 77 + g * 150 + b * 29) >> 8;
				s32 chroma = 128 + ((s32)r - (s32)b) / 2;

				out_grid[idx]     = (u8)min_t(u32, luma, 255);
				out_grid[idx + 1] = (u8)clamp_t(s32, chroma, 0, 255);
				tot_r += sr;
				tot_g += sg;
				tot_b += sb;
				tot_cnt += cnt;
			} else {
				out_grid[idx] = 0;
				out_grid[idx + 1] = 128;
			}
		}
	}

	if (!tot_cnt)
		return false;
	*out_r = (u8)(tot_r / tot_cnt);
	*out_g = (u8)(tot_g / tot_cnt);
	*out_b = (u8)(tot_b / tot_cnt);
	return true;
}

static void eval_reflex_locked(void)
{
	u8 cur_grid[32];
	u8 ar = 0, ag = 0, ab = 0;
	int dr, dg, db;
	bool hit = false;

	if (!reflex_st.armed || reflex_rule.mode == AIB_REFLEX_MODE_OFF)
		return;
	if (!compute_roi_grid_locked(reflex_rule.roi_x, reflex_rule.roi_y,
				     reflex_rule.roi_w, reflex_rule.roi_h,
				     cur_grid, &ar, &ag, &ab))
		return;

	reflex_st.frames_scanned++;
	reflex_st.last_r = ar;
	reflex_st.last_g = ag;
	reflex_st.last_b = ab;

	if (reflex_rule.mode == AIB_REFLEX_MODE_COLOR_MATCH) {
		dr = abs((int)ar - (int)reflex_rule.target_r);
		dg = abs((int)ag - (int)reflex_rule.target_g);
		db = abs((int)ab - (int)reflex_rule.target_b);
		if (dr <= reflex_rule.tolerance &&
		    dg <= reflex_rule.tolerance &&
		    db <= reflex_rule.tolerance)
			hit = true;
	} else if (reflex_rule.mode == AIB_REFLEX_MODE_ANY_CHANGE) {
		if (!reflex_have_base) {
			reflex_base_r = ar;
			reflex_base_g = ag;
			reflex_base_b = ab;
			reflex_have_base = true;
		} else {
			dr = abs((int)ar - (int)reflex_base_r);
			dg = abs((int)ag - (int)reflex_base_g);
			db = abs((int)ab - (int)reflex_base_b);
			if (dr > reflex_rule.tolerance ||
			    dg > reflex_rule.tolerance ||
			    db > reflex_rule.tolerance)
				hit = true;
		}
	} else if (reflex_rule.mode == AIB_REFLEX_MODE_GRID_TEMPLATE) {
		u32 sum_diff = 0, i;
		u8 mad;

		for (i = 0; i < 32; i++)
			sum_diff += (u32)abs((int)cur_grid[i] - (int)reflex_rule.grid_tmpl[i]);
		mad = (u8)(sum_diff / 32);
		reflex_st.last_mad = mad;
		if (mad <= reflex_rule.tolerance)
			hit = true;
	}

	if (hit) {
		reflex_st.triggered = 1;
		reflex_st.trigger_ts_ns = ktime_get_ns();
		if (reflex_rule.one_shot & 1)
			reflex_st.armed = 0;
		if (reflex_tap_cb && reflex_rule.tap_x >= 0 && reflex_rule.tap_y >= 0)
			reflex_tap_cb(reflex_rule.tap_x, reflex_rule.tap_y);
		if (reflex_async_cb && (reflex_rule.one_shot & 2)) {
			struct aib_async_event aev;

			memset(&aev, 0, sizeof(aev));
			aev.event_type = AIB_ASYNC_TYPE_REFLEX_HIT;
			aev.pid        = 0;
			aev.val0       = frame_seq;
			aev.val1       = reflex_st.last_mad;
			snprintf(aev.detail, sizeof(aev.detail),
				 "rgb=(%u,%u,%u) tap=(%d,%d)",
				 ar, ag, ab, reflex_rule.tap_x, reflex_rule.tap_y);
			reflex_async_cb(&aev);
		}
		pr_info("aibridge_reflex: HIT mode=%u rgb=(%u,%u,%u) mad=%u tap=(%d,%d)\n",
			reflex_rule.mode, ar, ag, ab, reflex_st.last_mad,
			reflex_rule.tap_x, reflex_rule.tap_y);
	}
}

int aibridge_reflex_capture_template(const struct aib_reflex_tmpl_req *req,
				     struct aib_reflex_tmpl_reply *rep)
{
	bool ok;

	memset(rep, 0, sizeof(*rep));
	mutex_lock(&frame_lock);
	ok = compute_roi_grid_locked(req->roi_x, req->roi_y,
				     req->roi_w, req->roi_h,
				     rep->grid_tmpl,
				     &rep->avg_r, &rep->avg_g, &rep->avg_b);
	rep->valid = ok ? 1 : 0;
	mutex_unlock(&frame_lock);
	return ok ? 0 : -EAGAIN;
}
EXPORT_SYMBOL_GPL(aibridge_reflex_capture_template);

static ssize_t aib_frame_write(struct file *filp, const char __user *ubuf,
			       size_t count, loff_t *ppos)
{
	struct aib_frame_feed_hdr hdr;

	if (count < sizeof(hdr) || count - sizeof(hdr) > AIB_FRAME_MAX_BYTES)
		return -EINVAL;
	if (copy_from_user(&hdr, ubuf, sizeof(hdr)))
		return -EFAULT;
	if (hdr.magic != AIBRIDGE_MAGIC ||
	    hdr.width == 0 ||
	    hdr.height == 0 ||
	    hdr.byte_len == 0 ||
	    hdr.byte_len > AIB_FRAME_MAX_BYTES ||
	    hdr.byte_len > count - sizeof(hdr) ||
	    (u64)hdr.width * (u64)hdr.height * 2ULL > (u64)hdr.byte_len)
		return -EINVAL;

	mutex_lock(&frame_lock);
	if (!frame_buf) {
		mutex_unlock(&frame_lock);
		return -ENOMEM;
	}
	if (copy_from_user(frame_buf, ubuf + sizeof(hdr), hdr.byte_len)) {
		mutex_unlock(&frame_lock);
		return -EFAULT;
	}
	frame_w     = hdr.width;
	frame_h     = hdr.height;
	frame_fmt   = hdr.format;
	frame_len   = hdr.byte_len;
	frame_seq++;
	frame_ts_ns = ktime_get_ns();

	eval_reflex_locked();
	mutex_unlock(&frame_lock);

	return count;
}

#if LINUX_VERSION_CODE >= KERNEL_VERSION(5, 6, 0)
static const struct proc_ops aib_frame_fops = {
	.proc_write  = aib_frame_write,
	.proc_lseek  = noop_llseek,
};
#else
static const struct file_operations aib_frame_fops = {
	.owner  = THIS_MODULE,
	.write  = aib_frame_write,
	.llseek = noop_llseek,
};
#endif

int aibridge_frame_init(void (*tap_cb)(int x, int y),
			void (*async_cb)(const struct aib_async_event *ev))
{
	struct path p;

	mutex_lock(&frame_lock);
	reflex_tap_cb = tap_cb;
	reflex_async_cb = async_cb;
	if (!frame_buf) {
		frame_buf = vmalloc(AIB_FRAME_MAX_BYTES);
		if (!frame_buf) {
			mutex_unlock(&frame_lock);
			return -ENOMEM;
		}
	}
	if (!aib_frame_registered) {
		aib_frame_pde = proc_create("aibridge_frame", 0600, NULL,
					    &aib_frame_fops);
		if (!aib_frame_pde) {
			mutex_unlock(&frame_lock);
			return -ENOMEM;
		}
		if (kern_path("/proc/aibridge_frame", 0, &p) == 0) {
			aib_frame_ino = d_inode(p.dentry)->i_ino;
			path_put(&p);
		}
		aib_frame_registered = true;
		pr_info("aibridge_frame: registered /proc/aibridge_frame (ino=%lu)\n",
			aib_frame_ino);
	}
	mutex_unlock(&frame_lock);
	return 0;
}
EXPORT_SYMBOL_GPL(aibridge_frame_init);

void aibridge_frame_exit(void)
{
	struct proc_dir_entry *pde = NULL;

	mutex_lock(&frame_lock);
	reflex_tap_cb = NULL;
	reflex_async_cb = NULL;
	if (aib_frame_registered && aib_frame_pde) {
		pde = aib_frame_pde;
		aib_frame_pde = NULL;
		aib_frame_ino = 0;
		aib_frame_registered = false;
	}
	mutex_unlock(&frame_lock);

	/* proc_remove() waits for active aib_frame_write() callers; must run without frame_lock */
	if (pde)
		proc_remove(pde);

	mutex_lock(&frame_lock);
	if (frame_buf) {
		vfree(frame_buf);
		frame_buf = NULL;
		frame_len = 0;
		frame_w = 0;
		frame_h = 0;
	}
	mutex_unlock(&frame_lock);
}
EXPORT_SYMBOL_GPL(aibridge_frame_exit);

int aibridge_frame_snapshot_for_usb(u64 last_seq, struct aib_frame_grab_reply *rep,
				    void **out_buf, u32 *out_len)
{
	mutex_lock(&frame_lock);
	rep->width           = frame_w;
	rep->height          = frame_h;
	rep->format          = frame_fmt;
	rep->byte_len        = frame_len;
	rep->frame_seq       = frame_seq;
	rep->mdss_commit_seq = aibridge_mdss_get_seq();
	rep->capture_ts_ns   = frame_ts_ns;

	if (!frame_buf || frame_len == 0 || (last_seq != 0 && frame_seq == last_seq)) {
		rep->changed = 0;
		*out_buf = NULL;
		*out_len = 0;
		mutex_unlock(&frame_lock);
		return 0;
	}

	rep->changed = 1;
	*out_buf = frame_buf;
	*out_len = frame_len;
	return 1;
}
EXPORT_SYMBOL_GPL(aibridge_frame_snapshot_for_usb);

void aibridge_frame_unlock_usb(void)
{
	mutex_unlock(&frame_lock);
}
EXPORT_SYMBOL_GPL(aibridge_frame_unlock_usb);

void aibridge_reflex_arm(const struct aib_reflex_rule *rule)
{
	mutex_lock(&frame_lock);
	reflex_rule = *rule;
	memset(&reflex_st, 0, sizeof(reflex_st));
	reflex_have_base = false;
	reflex_st.armed = (rule->mode != AIB_REFLEX_MODE_OFF) ? 1 : 0;
	if (reflex_st.armed)
		eval_reflex_locked();
	mutex_unlock(&frame_lock);
}
EXPORT_SYMBOL_GPL(aibridge_reflex_arm);

void aibridge_reflex_get_status(struct aib_reflex_status *st)
{
	mutex_lock(&frame_lock);
	*st = reflex_st;
	st->mdss_commit_seq = aibridge_mdss_get_seq();
	st->frame_seq = frame_seq;
	mutex_unlock(&frame_lock);
}
EXPORT_SYMBOL_GPL(aibridge_reflex_get_status);
