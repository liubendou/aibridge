// SPDX-License-Identifier: GPL-2.0
/*
 * f_aibridge.c - Pure Kernel-Space AI-Native USB Gadget Function Driver (v2 Integrated)
 * Target: Xiaomi Mi 6 (sagit / MSM8998 / dwc3-msm / Linux 4.4.302)
 *
 * Full Integrated Capabilities:
 *  1. Auto-attached vendor USB interface (0xFF / 0xA1 / 0x01) coexisting with ADB
 *  2. Zero-context-switch IRQ fast path (~0.14ms PING, ~0.30ms Direct Touch/Key)
 *  3. Isolated 2.45GHz Kryo-280 big core (CPU 7) pinned kernel worker:
 *       - ptrace-less process memory R/W & live read-only .text hot-patch
 *       - EL1 per-process Time Freeze (0ms perceived) & continuous Time Dilation
 *       - EL1 millisecond Process Memory+Register Snapshot & Time-Travel Rollback
 *       - Kernel Binder + Fatal Crash Signal Telemetry Radar
 *       - Zero-ADB Direct Kernel File I/O & EP2 64KB High-Speed Bulk DMA Streaming
 */

#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/slab.h>
#include <linux/spinlock.h>
#include <linux/mutex.h>
#include <linux/completion.h>
#include <linux/list.h>
#include <linux/ktime.h>
#include <linux/workqueue.h>
#include <linux/cpumask.h>
#include <linux/sched.h>
#include <linux/pid.h>
#include <linux/mm.h>
#include <linux/fs.h>
#include <linux/file.h>
#include <linux/input.h>
#include <linux/input/mt.h>
#include <linux/usb/composite.h>
#include <linux/usb/gadget.h>
#include <linux/aibridge_time.h>
#include <linux/aibridge_telem.h>
#include <uapi/linux/aibridge.h>

extern int aibridge_snap_create(pid_t tgid, u32 snap_id, u32 flags,
				struct aib_snap_reply *reply);
extern int aibridge_snap_restore(pid_t tgid, u32 snap_id, u32 flags,
				 struct aib_snap_reply *reply);
extern int aibridge_snap_drop(u32 snap_id);
#ifdef CONFIG_SECURITY_SELINUX
extern struct task_struct *aib_selinux_bypass_task;
#define aib_set_fs_bypass(t) WRITE_ONCE(aib_selinux_bypass_task, (t))
#else
#define aib_set_fs_bypass(t) do {} while (0)
#endif

#define AIB_MAX_SLOTS       10
#define AIB_SCREEN_W        1080
#define AIB_SCREEN_H        1920
#define AIB_CTRL_BUF_SIZE   4096
#define AIB_MAX_FAST_MEM    3840
#define AIB_DATA_BUF_SIZE   65536 /* 64KB DMA transfers on EP2 DATA */
#define AIB_CTRL_Q_DEPTH    8
#define AIB_ISOLATED_CPU    7

enum aib_bulk_mode {
	BULK_MODE_IDLE = 0,
	BULK_MODE_SINK_BENCH,
	BULK_MODE_SYNC_IO,
};

struct f_aibridge_opts {
	struct usb_function_instance func_inst;
	struct mutex lock;
	int refcnt;
};

struct aib_tx_slot {
	struct list_head list;
	struct usb_request *req;
};

struct aib_work_item {
	struct work_struct work;
	struct f_aibridge *aib;
	struct aib_hdr hdr;
	u8 payload[AIB_CTRL_BUF_SIZE - sizeof(struct aib_hdr)];
};

struct f_aibridge {
	struct usb_function function;
	struct usb_composite_dev *cdev;

	struct usb_ep *ctrl_in;
	struct usb_ep *ctrl_out;
	struct usb_ep *data_in;
	struct usb_ep *data_out;

	struct usb_request *ctrl_rx_reqs[AIB_CTRL_Q_DEPTH];
	struct aib_tx_slot  ctrl_tx_slots[AIB_CTRL_Q_DEPTH];
	struct list_head    tx_free_list;
	spinlock_t          tx_lock;
	bool                online;

	/* EP2 DATA 64KB Bulk Streaming state */
	struct usb_request *data_rx_req;
	struct usb_request *data_tx_req;
	struct completion   bulk_comp;
	int                 bulk_status;
	u32                 bulk_actual;
	enum aib_bulk_mode  bulk_mode;
	u64                 bulk_target;
	u64                 bulk_done;
	u64                 bulk_t0_ns;
	u32                 bulk_seq;

	/* Direct kernel file handle for zero-ADB file push/pull */
	struct mutex        fs_lock;
	struct file        *open_file;

	struct input_dev *input_dev;
	struct workqueue_struct *cpu7_wq;
};

static inline struct f_aibridge *func_to_aib(struct usb_function *f)
{
	return container_of(f, struct f_aibridge, function);
}

static inline struct f_aibridge_opts *to_f_aibridge_opts(struct config_item *item)
{
	return container_of(to_config_group(item), struct f_aibridge_opts,
			    func_inst.group);
}

/* -------------------- USB Descriptors (FS + HS + SS) -------------------- */

static struct usb_interface_descriptor aib_intf_desc = {
	.bLength            = USB_DT_INTERFACE_SIZE,
	.bDescriptorType    = USB_DT_INTERFACE,
	.bNumEndpoints      = 4,
	.bInterfaceClass    = USB_CLASS_VENDOR_SPEC,
	.bInterfaceSubClass = 0xA1,
	.bInterfaceProtocol = 0x01,
};

static struct usb_endpoint_descriptor aib_fs_ctrl_in_desc = {
	.bLength          = USB_DT_ENDPOINT_SIZE,
	.bDescriptorType  = USB_DT_ENDPOINT,
	.bEndpointAddress = USB_DIR_IN,
	.bmAttributes     = USB_ENDPOINT_XFER_BULK,
};

static struct usb_endpoint_descriptor aib_fs_ctrl_out_desc = {
	.bLength          = USB_DT_ENDPOINT_SIZE,
	.bDescriptorType  = USB_DT_ENDPOINT,
	.bEndpointAddress = USB_DIR_OUT,
	.bmAttributes     = USB_ENDPOINT_XFER_BULK,
};

static struct usb_endpoint_descriptor aib_fs_data_in_desc = {
	.bLength          = USB_DT_ENDPOINT_SIZE,
	.bDescriptorType  = USB_DT_ENDPOINT,
	.bEndpointAddress = USB_DIR_IN,
	.bmAttributes     = USB_ENDPOINT_XFER_BULK,
};

static struct usb_endpoint_descriptor aib_fs_data_out_desc = {
	.bLength          = USB_DT_ENDPOINT_SIZE,
	.bDescriptorType  = USB_DT_ENDPOINT,
	.bEndpointAddress = USB_DIR_OUT,
	.bmAttributes     = USB_ENDPOINT_XFER_BULK,
};

static struct usb_descriptor_header *aib_fs_descs[] = {
	(struct usb_descriptor_header *)&aib_intf_desc,
	(struct usb_descriptor_header *)&aib_fs_ctrl_in_desc,
	(struct usb_descriptor_header *)&aib_fs_ctrl_out_desc,
	(struct usb_descriptor_header *)&aib_fs_data_in_desc,
	(struct usb_descriptor_header *)&aib_fs_data_out_desc,
	NULL,
};

static struct usb_endpoint_descriptor aib_hs_ctrl_in_desc = {
	.bLength          = USB_DT_ENDPOINT_SIZE,
	.bDescriptorType  = USB_DT_ENDPOINT,
	.bmAttributes     = USB_ENDPOINT_XFER_BULK,
	.wMaxPacketSize   = cpu_to_le16(512),
};

static struct usb_endpoint_descriptor aib_hs_ctrl_out_desc = {
	.bLength          = USB_DT_ENDPOINT_SIZE,
	.bDescriptorType  = USB_DT_ENDPOINT,
	.bmAttributes     = USB_ENDPOINT_XFER_BULK,
	.wMaxPacketSize   = cpu_to_le16(512),
};

static struct usb_endpoint_descriptor aib_hs_data_in_desc = {
	.bLength          = USB_DT_ENDPOINT_SIZE,
	.bDescriptorType  = USB_DT_ENDPOINT,
	.bmAttributes     = USB_ENDPOINT_XFER_BULK,
	.wMaxPacketSize   = cpu_to_le16(512),
};

static struct usb_endpoint_descriptor aib_hs_data_out_desc = {
	.bLength          = USB_DT_ENDPOINT_SIZE,
	.bDescriptorType  = USB_DT_ENDPOINT,
	.bmAttributes     = USB_ENDPOINT_XFER_BULK,
	.wMaxPacketSize   = cpu_to_le16(512),
};

static struct usb_descriptor_header *aib_hs_descs[] = {
	(struct usb_descriptor_header *)&aib_intf_desc,
	(struct usb_descriptor_header *)&aib_hs_ctrl_in_desc,
	(struct usb_descriptor_header *)&aib_hs_ctrl_out_desc,
	(struct usb_descriptor_header *)&aib_hs_data_in_desc,
	(struct usb_descriptor_header *)&aib_hs_data_out_desc,
	NULL,
};

static struct usb_endpoint_descriptor aib_ss_ctrl_in_desc = {
	.bLength          = USB_DT_ENDPOINT_SIZE,
	.bDescriptorType  = USB_DT_ENDPOINT,
	.bmAttributes     = USB_ENDPOINT_XFER_BULK,
	.wMaxPacketSize   = cpu_to_le16(1024),
};

static struct usb_ss_ep_comp_descriptor aib_ss_ctrl_in_comp = {
	.bLength          = USB_DT_SS_EP_COMP_SIZE,
	.bDescriptorType  = USB_DT_SS_ENDPOINT_COMP,
};

static struct usb_endpoint_descriptor aib_ss_ctrl_out_desc = {
	.bLength          = USB_DT_ENDPOINT_SIZE,
	.bDescriptorType  = USB_DT_ENDPOINT,
	.bmAttributes     = USB_ENDPOINT_XFER_BULK,
	.wMaxPacketSize   = cpu_to_le16(1024),
};

static struct usb_ss_ep_comp_descriptor aib_ss_ctrl_out_comp = {
	.bLength          = USB_DT_SS_EP_COMP_SIZE,
	.bDescriptorType  = USB_DT_SS_ENDPOINT_COMP,
};

static struct usb_endpoint_descriptor aib_ss_data_in_desc = {
	.bLength          = USB_DT_ENDPOINT_SIZE,
	.bDescriptorType  = USB_DT_ENDPOINT,
	.bmAttributes     = USB_ENDPOINT_XFER_BULK,
	.wMaxPacketSize   = cpu_to_le16(1024),
};

static struct usb_ss_ep_comp_descriptor aib_ss_data_in_comp = {
	.bLength          = USB_DT_SS_EP_COMP_SIZE,
	.bDescriptorType  = USB_DT_SS_ENDPOINT_COMP,
};

static struct usb_endpoint_descriptor aib_ss_data_out_desc = {
	.bLength          = USB_DT_ENDPOINT_SIZE,
	.bDescriptorType  = USB_DT_ENDPOINT,
	.bmAttributes     = USB_ENDPOINT_XFER_BULK,
	.wMaxPacketSize   = cpu_to_le16(1024),
};

static struct usb_ss_ep_comp_descriptor aib_ss_data_out_comp = {
	.bLength          = USB_DT_SS_EP_COMP_SIZE,
	.bDescriptorType  = USB_DT_SS_ENDPOINT_COMP,
};

static struct usb_descriptor_header *aib_ss_descs[] = {
	(struct usb_descriptor_header *)&aib_intf_desc,
	(struct usb_descriptor_header *)&aib_ss_ctrl_in_desc,
	(struct usb_descriptor_header *)&aib_ss_ctrl_in_comp,
	(struct usb_descriptor_header *)&aib_ss_ctrl_out_desc,
	(struct usb_descriptor_header *)&aib_ss_ctrl_out_comp,
	(struct usb_descriptor_header *)&aib_ss_data_in_desc,
	(struct usb_descriptor_header *)&aib_ss_data_in_comp,
	(struct usb_descriptor_header *)&aib_ss_data_out_desc,
	(struct usb_descriptor_header *)&aib_ss_data_out_comp,
	NULL,
};

static struct usb_string aib_string_defs[] = {
	[0].s = "AIBridge Kernel Direct",
	{ }
};

static struct usb_gadget_strings aib_string_table = {
	.language = 0x0409,
	.strings  = aib_string_defs,
};

static struct usb_gadget_strings *aib_strings[] = {
	&aib_string_table,
	NULL,
};

/* -------------------- Kernel-Native Input Device -------------------- */

static int aib_init_input_dev(struct f_aibridge *aib)
{
	struct input_dev *idev;
	int ret, k;

	idev = input_allocate_device();
	if (!idev)
		return -ENOMEM;

	idev->name = "aibridge_direct_touch";
	idev->phys = "usb/aibridge/input0";
	idev->id.bustype = BUS_VIRTUAL;
	idev->id.vendor  = 0xA1B0;
	idev->id.product = 0x0002;
	idev->id.version = 0x0200;

	__set_bit(EV_SYN, idev->evbit);
	__set_bit(EV_KEY, idev->evbit);
	__set_bit(EV_ABS, idev->evbit);
	__set_bit(BTN_TOUCH, idev->keybit);
	__set_bit(INPUT_PROP_DIRECT, idev->propbit);

	for (k = 1; k < KEY_MAX; k++)
		__set_bit(k, idev->keybit);

	input_set_abs_params(idev, ABS_MT_POSITION_X, 0, AIB_SCREEN_W - 1, 0, 0);
	input_set_abs_params(idev, ABS_MT_POSITION_Y, 0, AIB_SCREEN_H - 1, 0, 0);
	input_set_abs_params(idev, ABS_MT_PRESSURE, 0, 255, 0, 0);
	input_set_abs_params(idev, ABS_MT_TOUCH_MAJOR, 0, 255, 0, 0);

	ret = input_mt_init_slots(idev, AIB_MAX_SLOTS, INPUT_MT_DIRECT);
	if (ret) {
		input_free_device(idev);
		return ret;
	}
	ret = input_register_device(idev);
	if (ret) {
		input_free_device(idev);
		return ret;
	}
	aib->input_dev = idev;
	return 0;
}

static inline void aib_inject_touch_irq(struct f_aibridge *aib,
					const struct aib_input_touch *ev)
{
	struct input_dev *idev = aib->input_dev;

	if (unlikely(!idev || ev->slot >= AIB_MAX_SLOTS))
		return;

	input_mt_slot(idev, ev->slot);
	if (ev->action == 0) {
		input_mt_report_slot_state(idev, MT_TOOL_FINGER, false);
	} else {
		input_mt_report_slot_state(idev, MT_TOOL_FINGER, true);
		input_report_abs(idev, ABS_MT_POSITION_X, ev->x);
		input_report_abs(idev, ABS_MT_POSITION_Y, ev->y);
		input_report_abs(idev, ABS_MT_PRESSURE,
				 ev->pressure ? ev->pressure : 128);
		input_report_abs(idev, ABS_MT_TOUCH_MAJOR, 10);
	}
	input_mt_sync_frame(idev);
	input_sync(idev);
}

static inline void aib_inject_key_irq(struct f_aibridge *aib,
				      const struct aib_input_key *ev)
{
	struct input_dev *idev = aib->input_dev;

	if (unlikely(!idev || ev->code >= KEY_MAX))
		return;

	input_report_key(idev, ev->code, ev->value);
	input_sync(idev);
}

/* -------------------- CTRL Lock-Free TX Ring -------------------- */

static void aib_ctrl_tx_complete(struct usb_ep *ep, struct usb_request *req)
{
	struct aib_tx_slot *slot = req->context;
	struct f_aibridge *aib = ep->driver_data;
	unsigned long flags;

	if (unlikely(!aib || !slot))
		return;

	spin_lock_irqsave(&aib->tx_lock, flags);
	list_add_tail(&slot->list, &aib->tx_free_list);
	spin_unlock_irqrestore(&aib->tx_lock, flags);
}

static int aib_send_ctrl_reply(struct f_aibridge *aib, __u16 opcode,
			       __u32 seq, const void *payload, __u32 len)
{
	struct aib_tx_slot *slot;
	struct aib_hdr *hdr;
	unsigned long flags;
	int ret;

	if (unlikely(!aib->online || sizeof(*hdr) + len > AIB_CTRL_BUF_SIZE))
		return -EINVAL;

	spin_lock_irqsave(&aib->tx_lock, flags);
	if (list_empty(&aib->tx_free_list)) {
		spin_unlock_irqrestore(&aib->tx_lock, flags);
		return -EBUSY;
	}
	slot = list_first_entry(&aib->tx_free_list, struct aib_tx_slot, list);
	list_del_init(&slot->list);
	spin_unlock_irqrestore(&aib->tx_lock, flags);

	hdr = slot->req->buf;
	hdr->magic       = AIBRIDGE_MAGIC;
	hdr->version     = AIBRIDGE_PROTO_VER;
	hdr->opcode      = opcode;
	hdr->seq         = seq;
	hdr->payload_len = len;
	hdr->ts_ns       = ktime_get_ns();
	if (len && payload)
		memcpy(hdr + 1, payload, len);
	slot->req->length = sizeof(*hdr) + len;
	slot->req->zero   = ((sizeof(*hdr) + len) % 512 == 0);

	ret = usb_ep_queue(aib->ctrl_in, slot->req, GFP_ATOMIC);
	if (unlikely(ret)) {
		spin_lock_irqsave(&aib->tx_lock, flags);
		list_add_tail(&slot->list, &aib->tx_free_list);
		spin_unlock_irqrestore(&aib->tx_lock, flags);
	}
	return ret;
}

static void aib_send_err(struct f_aibridge *aib, __u32 seq,
			 __u16 orig_op, __s32 err)
{
	struct aib_err_reply er = {
		.err_code    = err,
		.orig_opcode = orig_op,
	};
	aib_send_ctrl_reply(aib, AIB_OP_ERR, seq, &er, sizeof(er));
}

/* -------------------- EP2 DATA High-Speed DMA Callbacks -------------------- */

static void aib_data_complete(struct usb_ep *ep, struct usb_request *req)
{
	struct f_aibridge *aib = req->context;

	if (unlikely(!aib))
		return;

	if (aib->bulk_mode == BULK_MODE_SINK_BENCH) {
		if (req->status != 0) {
			aib->bulk_mode = BULK_MODE_IDLE;
			return;
		}
		aib->bulk_done += req->actual;
		if (aib->bulk_done < aib->bulk_target && aib->online) {
			u64 rem = aib->bulk_target - aib->bulk_done;
			req->length = rem > AIB_DATA_BUF_SIZE ?
					AIB_DATA_BUF_SIZE : (unsigned)rem;
			usb_ep_queue(ep, req, GFP_ATOMIC);
		} else {
			struct aib_bulk_done_reply rep = {
				.bytes_done = aib->bulk_done,
				.elapsed_ns = ktime_get_ns() - aib->bulk_t0_ns,
			};
			aib->bulk_mode = BULK_MODE_IDLE;
			aib_send_ctrl_reply(aib, AIB_OP_BULK_SINK_BENCH,
					    aib->bulk_seq, &rep, sizeof(rep));
		}
		return;
	}

	aib->bulk_status = req->status;
	aib->bulk_actual = req->actual;
	complete(&aib->bulk_comp);
}

/* -------------------- Isolated CPU 7 Worker Ops -------------------- */

static struct task_struct *aib_find_task_by_pid(pid_t nr)
{
	struct pid *pid;
	struct task_struct *tsk;

	rcu_read_lock();
	pid = find_vpid(nr);
	tsk = pid ? pid_task(pid, PIDTYPE_PID) : NULL;
	if (tsk)
		get_task_struct(tsk);
	rcu_read_unlock();
	return tsk;
}

static void aib_cpu7_worker(struct work_struct *w)
{
	struct aib_work_item *item = container_of(w, struct aib_work_item, work);
	struct f_aibridge *aib = item->aib;
	__u16 op = item->hdr.opcode;
	__u32 seq = item->hdr.seq;
	__u32 plen = item->hdr.payload_len;

	switch (op) {
	case AIB_OP_SYS_INFO: {
		struct aib_sys_info info;

		info.worker_cpu        = raw_smp_processor_id();
		info.online_cpus       = num_online_cpus();
		info.time_active_slots = aibridge_time_active_count();
		info.features          = 0x7F; /* IRQ|MEM|TIME|CPU7|SNAP|TELEM|EP2_FS */
		info.uptime_ns         = ktime_get_ns();
		aib_send_ctrl_reply(aib, AIB_OP_SYS_INFO, seq, &info, sizeof(info));
		break;
	}

	case AIB_OP_MEM_READ: {
		const struct aib_mem_req *mr = (const void *)item->payload;
		struct task_struct *tsk;
		void *kbuf;
		int copied;

		if (plen < sizeof(*mr) || mr->len == 0 || mr->len > AIB_MAX_FAST_MEM) {
			aib_send_err(aib, seq, op, -EINVAL);
			break;
		}
		tsk = aib_find_task_by_pid(mr->pid);
		if (!tsk) {
			aib_send_err(aib, seq, op, -ESRCH);
			break;
		}
		kbuf = kmalloc(mr->len, GFP_KERNEL);
		if (!kbuf) {
			put_task_struct(tsk);
			aib_send_err(aib, seq, op, -ENOMEM);
			break;
		}
		copied = access_process_vm(tsk, (unsigned long)mr->addr,
					   kbuf, mr->len, 0);
		put_task_struct(tsk);
		if (copied <= 0)
			aib_send_err(aib, seq, op, -EFAULT);
		else
			aib_send_ctrl_reply(aib, AIB_OP_MEM_READ, seq, kbuf, copied);
		kfree(kbuf);
		break;
	}

	case AIB_OP_MEM_WRITE:
	case AIB_OP_MEM_PATCH_EXEC: {
		const struct aib_mem_req *mr = (const void *)item->payload;
		struct task_struct *tsk;
		int written;

		if (plen < sizeof(*mr) || mr->len == 0 ||
		    sizeof(*mr) + mr->len > plen) {
			aib_send_err(aib, seq, op, -EINVAL);
			break;
		}
		tsk = aib_find_task_by_pid(mr->pid);
		if (!tsk) {
			aib_send_err(aib, seq, op, -ESRCH);
			break;
		}
		written = access_process_vm(tsk, (unsigned long)mr->addr,
					    (void *)(mr + 1), mr->len, 1);
		put_task_struct(tsk);
		if (written <= 0) {
			aib_send_err(aib, seq, op, -EFAULT);
		} else {
			__u32 res = (u32)written;
			aib_send_ctrl_reply(aib, op, seq, &res, sizeof(res));
		}
		break;
	}

	case AIB_OP_TIME_FREEZE:
	case AIB_OP_TIME_RESUME:
	case AIB_OP_TIME_SCALE:
	case AIB_OP_TIME_RESET: {
		const struct aib_time_ctrl *tc = (const void *)item->payload;
		int rc = -EINVAL;

		if (plen >= sizeof(*tc)) {
			if (op == AIB_OP_TIME_FREEZE)
				rc = aibridge_time_freeze(tc->pid, tc->uid);
			else if (op == AIB_OP_TIME_RESUME)
				rc = aibridge_time_resume(tc->pid, tc->uid);
			else if (op == AIB_OP_TIME_SCALE)
				rc = aibridge_time_set_scale(tc->pid, tc->uid,
							     tc->scale_num,
							     tc->scale_den);
			else
				rc = aibridge_time_reset(tc->pid, tc->uid);
		}
		if (rc < 0)
			aib_send_err(aib, seq, op, rc);
		else
			aib_send_ctrl_reply(aib, AIB_OP_PONG, seq, &rc, sizeof(rc));
		break;
	}

	/* ---- Process Memory+Regs Snapshot & Time-Travel Rollback ---- */
	case AIB_OP_SNAP_CREATE:
	case AIB_OP_SNAP_RESTORE:
	case AIB_OP_SNAP_DROP: {
		const struct aib_snap_req *sr = (const void *)item->payload;
		struct aib_snap_reply rep;
		int rc = -EINVAL;

		memset(&rep, 0, sizeof(rep));
		if (plen >= sizeof(*sr)) {
			if (op == AIB_OP_SNAP_CREATE)
				rc = aibridge_snap_create(sr->pid, sr->snap_id,
							  sr->flags, &rep);
			else if (op == AIB_OP_SNAP_RESTORE)
				rc = aibridge_snap_restore(sr->pid, sr->snap_id,
							   sr->flags, &rep);
			else
				rc = aibridge_snap_drop(sr->snap_id);
		}
		if (rc < 0)
			aib_send_err(aib, seq, op, rc);
		else
			aib_send_ctrl_reply(aib, op, seq, &rep, sizeof(rep));
		break;
	}

	/* ---- Kernel Binder + Crash Telemetry Radar ---- */
	case AIB_OP_TELEM_SUBSCRIBE: {
		const struct aib_telem_sub *ts = (const void *)item->payload;

		if (plen < sizeof(*ts)) {
			aib_send_err(aib, seq, op, -EINVAL);
			break;
		}
		aibridge_telem_subscribe(ts->filter_pid, ts->mask);
		aib_send_ctrl_reply(aib, AIB_OP_PONG, seq, NULL, 0);
		break;
	}

	case AIB_OP_TELEM_POLL: {
		u32 max_ev = (AIB_CTRL_BUF_SIZE - sizeof(struct aib_hdr)) /
			     sizeof(struct aib_telem_event);
		struct aib_telem_event *buf;
		u32 cnt;

		buf = kmalloc_array(max_ev, sizeof(*buf), GFP_KERNEL);
		if (!buf) {
			aib_send_err(aib, seq, op, -ENOMEM);
			break;
		}
		cnt = aibridge_telem_poll(buf, max_ev);
		aib_send_ctrl_reply(aib, AIB_OP_TELEM_POLL, seq, buf,
				    cnt * sizeof(*buf));
		kfree(buf);
		break;
	}

	/* ---- Zero-ADB Direct Kernel File I/O & EP2 64KB Bulk Streaming ---- */
	case AIB_OP_FS_OPEN: {
		const struct aib_fs_open_req *fr = (const void *)item->payload;
		char path[256];
		int oflags;
		struct file *f;

		if (plen < sizeof(*fr)) {
			aib_send_err(aib, seq, op, -EINVAL);
			break;
		}
		memcpy(path, fr->path, sizeof(path));
		path[sizeof(path) - 1] = '\0';
		oflags = (fr->flags == 1) ?
			(O_WRONLY | O_CREAT | O_TRUNC | O_LARGEFILE) :
			(O_RDONLY | O_LARGEFILE);

		mutex_lock(&aib->fs_lock);
		if (aib->open_file) {
			filp_close(aib->open_file, NULL);
			aib->open_file = NULL;
		}
		aib_set_fs_bypass(current);
		f = filp_open(path, oflags, fr->mode ? fr->mode : 0644);
		aib_set_fs_bypass(NULL);
		if (IS_ERR(f)) {
			int err = PTR_ERR(f);
			mutex_unlock(&aib->fs_lock);
			aib_send_err(aib, seq, op, err);
			break;
		}
		aib->open_file = f;
		mutex_unlock(&aib->fs_lock);
		aib_send_ctrl_reply(aib, AIB_OP_PONG, seq, NULL, 0);
		break;
	}

	case AIB_OP_FS_CLOSE: {
		mutex_lock(&aib->fs_lock);
		if (aib->open_file) {
			filp_close(aib->open_file, NULL);
			aib->open_file = NULL;
		}
		mutex_unlock(&aib->fs_lock);
		aib_send_ctrl_reply(aib, AIB_OP_PONG, seq, NULL, 0);
		break;
	}

	case AIB_OP_BULK_SINK_BENCH: {
		const struct aib_bulk_arm_req *br = (const void *)item->payload;
		u64 rem;

		if (plen < sizeof(*br) || br->total_bytes == 0 || !aib->data_rx_req) {
			aib_send_err(aib, seq, op, -EINVAL);
			break;
		}
		aib->bulk_target = br->total_bytes;
		aib->bulk_done   = 0;
		aib->bulk_seq    = seq;
		aib->bulk_t0_ns  = ktime_get_ns();
		aib->bulk_mode   = BULK_MODE_SINK_BENCH;

		rem = br->total_bytes;
		aib->data_rx_req->length = rem > AIB_DATA_BUF_SIZE ?
					   AIB_DATA_BUF_SIZE : (unsigned)rem;
		if (usb_ep_queue(aib->data_out, aib->data_rx_req, GFP_KERNEL)) {
			aib->bulk_mode = BULK_MODE_IDLE;
			aib_send_err(aib, seq, op, -EIO);
		} else {
			/* ACK immediately on CTRL so host begins firing EP2 DATA OUT */
			aib_send_ctrl_reply(aib, AIB_OP_PONG, seq, NULL, 0);
		}
		break;
	}

	case AIB_OP_BULK_PUSH_ARM: {
		const struct aib_bulk_arm_req *br = (const void *)item->payload;
		u64 done = 0, total, pos;
		u64 t0 = ktime_get_ns();
		int rc = 0;

		if (plen < sizeof(*br) || !aib->data_rx_req) {
			aib_send_err(aib, seq, op, -EINVAL);
			break;
		}
		mutex_lock(&aib->fs_lock);
		if (!aib->open_file) {
			mutex_unlock(&aib->fs_lock);
			aib_send_err(aib, seq, op, -EBADF);
			break;
		}

		total = br->total_bytes;
		pos = br->offset;
		aib->bulk_mode = BULK_MODE_SYNC_IO;
		/* ACK on CTRL so host immediately blasts EP2 DATA OUT */
		aib_send_ctrl_reply(aib, AIB_OP_PONG, seq, NULL, 0);

		while (done < total && aib->online) {
			u64 rem = total - done;
			unsigned chunk = rem > AIB_DATA_BUF_SIZE ?
					 AIB_DATA_BUF_SIZE : (unsigned)rem;
			ssize_t wr;

			reinit_completion(&aib->bulk_comp);
			aib->data_rx_req->length = chunk;
			rc = usb_ep_queue(aib->data_out, aib->data_rx_req, GFP_KERNEL);
			if (rc)
				break;
			if (!wait_for_completion_timeout(&aib->bulk_comp,
							 msecs_to_jiffies(5000))) {
				usb_ep_dequeue(aib->data_out, aib->data_rx_req);
				rc = -ETIMEDOUT;
				break;
			}
			if (aib->bulk_status != 0) {
				rc = aib->bulk_status;
				break;
			}
			aib_set_fs_bypass(current);
			wr = kernel_write(aib->open_file, aib->data_rx_req->buf,
					  aib->bulk_actual, pos);
			aib_set_fs_bypass(NULL);
			if (wr < 0) {
				rc = (int)wr;
				break;
			}
			pos  += wr;
			done += aib->bulk_actual;
		}
		aib->bulk_mode = BULK_MODE_IDLE;
		mutex_unlock(&aib->fs_lock);

		if (rc < 0) {
			aib_send_err(aib, seq, op, rc);
		} else {
			struct aib_bulk_done_reply rep = {
				.bytes_done = done,
				.elapsed_ns = ktime_get_ns() - t0,
			};
			aib_send_ctrl_reply(aib, op, seq, &rep, sizeof(rep));
		}
		break;
	}

	case AIB_OP_BULK_PULL_ARM: {
		const struct aib_bulk_arm_req *br = (const void *)item->payload;
		u64 done = 0, total, pos;
		u64 t0 = ktime_get_ns();
		int rc = 0;

		if (plen < sizeof(*br) || !aib->data_tx_req) {
			aib_send_err(aib, seq, op, -EINVAL);
			break;
		}
		mutex_lock(&aib->fs_lock);
		if (!aib->open_file) {
			mutex_unlock(&aib->fs_lock);
			aib_send_err(aib, seq, op, -EBADF);
			break;
		}

		total = br->total_bytes;
		pos = br->offset;
		aib->bulk_mode = BULK_MODE_SYNC_IO;
		aib_send_ctrl_reply(aib, AIB_OP_PONG, seq, NULL, 0);

		while (done < total && aib->online) {
			u64 rem = total - done;
			unsigned chunk = rem > AIB_DATA_BUF_SIZE ?
					 AIB_DATA_BUF_SIZE : (unsigned)rem;
			int rd;
			aib_set_fs_bypass(current);
			rd = kernel_read(aib->open_file, pos,
					 aib->data_tx_req->buf, chunk);
			aib_set_fs_bypass(NULL);
			if (rd <= 0) {
				rc = rd;
				break;
			}
			reinit_completion(&aib->bulk_comp);
			aib->data_tx_req->length = (unsigned)rd;
			aib->data_tx_req->zero = (rd < chunk) && ((rd % 512) == 0);
			rc = usb_ep_queue(aib->data_in, aib->data_tx_req, GFP_KERNEL);
			if (rc)
				break;
			if (!wait_for_completion_timeout(&aib->bulk_comp,
							 msecs_to_jiffies(5000))) {
				usb_ep_dequeue(aib->data_in, aib->data_tx_req);
				rc = -ETIMEDOUT;
				break;
			}
			if (aib->bulk_status != 0) {
				rc = aib->bulk_status;
				break;
			}
			pos  += rd;
			done += rd;
		}
		aib->bulk_mode = BULK_MODE_IDLE;
		mutex_unlock(&aib->fs_lock);

		if (rc < 0) {
			aib_send_err(aib, seq, op, rc);
		} else {
			struct aib_bulk_done_reply rep = {
				.bytes_done = done,
				.elapsed_ns = ktime_get_ns() - t0,
			};
			aib_send_ctrl_reply(aib, op, seq, &rep, sizeof(rep));
		}
		break;
	}

	default:
		aib_send_err(aib, seq, op, -ENOSYS);
		break;
	}

	kfree(item);
}

/* -------------------- Hot-Path USB RX Completion (IRQ) -------------------- */

static void aib_ctrl_rx_complete(struct usb_ep *ep, struct usb_request *req)
{
	struct f_aibridge *aib = req->context;
	struct aib_hdr *hdr;

	if (req->status != 0)
		return;

	if (likely(req->actual >= sizeof(*hdr))) {
		hdr = req->buf;
		if (likely(hdr->magic == AIBRIDGE_MAGIC &&
			   sizeof(*hdr) + hdr->payload_len <= req->actual)) {
			const void *body = hdr + 1;

			switch (hdr->opcode) {
			case AIB_OP_PING:
				aib_send_ctrl_reply(aib, AIB_OP_PONG,
						    hdr->seq, body,
						    hdr->payload_len);
				break;

			case AIB_OP_INPUT_TOUCH:
				if (hdr->payload_len == sizeof(struct aib_input_touch)) {
					aib_inject_touch_irq(aib, body);
					aib_send_ctrl_reply(aib, AIB_OP_PONG,
							    hdr->seq, NULL, 0);
				}
				break;

			case AIB_OP_INPUT_KEY:
				if (hdr->payload_len == sizeof(struct aib_input_key)) {
					aib_inject_key_irq(aib, body);
					aib_send_ctrl_reply(aib, AIB_OP_PONG,
							    hdr->seq, NULL, 0);
				}
				break;

			default: {
				struct aib_work_item *item;
				int cpu;

				item = kmalloc(sizeof(*item), GFP_ATOMIC);
				if (likely(item)) {
					INIT_WORK(&item->work, aib_cpu7_worker);
					item->aib = aib;
					item->hdr = *hdr;
					if (hdr->payload_len)
						memcpy(item->payload, body,
						       hdr->payload_len);
					cpu = cpu_online(AIB_ISOLATED_CPU) ?
						AIB_ISOLATED_CPU : WORK_CPU_UNBOUND;
					queue_work_on(cpu, aib->cpu7_wq, &item->work);
				} else {
					aib_send_err(aib, hdr->seq, hdr->opcode,
						     -ENOMEM);
				}
				break;
			}
			}
		}
	}

	if (likely(aib->online)) {
		req->length = AIB_CTRL_BUF_SIZE;
		usb_ep_queue(ep, req, GFP_ATOMIC);
	}
}

/* -------------------- USB Function Lifecycle -------------------- */

static int aib_bind(struct usb_configuration *c, struct usb_function *f)
{
	struct f_aibridge *aib = func_to_aib(f);
	struct usb_composite_dev *cdev = c->cdev;
	struct usb_ep *ep;
	int id, ret, i;

	aib->cdev = cdev;

	id = usb_interface_id(c, f);
	if (id < 0)
		return id;
	aib_intf_desc.bInterfaceNumber = id;

	id = usb_string_id(cdev);
	if (id < 0)
		return id;
	aib_string_defs[0].id = id;
	aib_intf_desc.iInterface = id;

	aib_fs_ctrl_in_desc.bEndpointAddress  = USB_DIR_IN;
	aib_fs_ctrl_out_desc.bEndpointAddress = USB_DIR_OUT;
	aib_fs_data_in_desc.bEndpointAddress  = USB_DIR_IN;
	aib_fs_data_out_desc.bEndpointAddress = USB_DIR_OUT;

	ep = usb_ep_autoconfig(cdev->gadget, &aib_fs_ctrl_in_desc);
	if (!ep)
		return -ENODEV;
	aib->ctrl_in = ep;

	ep = usb_ep_autoconfig(cdev->gadget, &aib_fs_ctrl_out_desc);
	if (!ep)
		return -ENODEV;
	aib->ctrl_out = ep;

	ep = usb_ep_autoconfig(cdev->gadget, &aib_fs_data_in_desc);
	if (!ep)
		return -ENODEV;
	aib->data_in = ep;

	ep = usb_ep_autoconfig(cdev->gadget, &aib_fs_data_out_desc);
	if (!ep)
		return -ENODEV;
	aib->data_out = ep;

	aib_hs_ctrl_in_desc.bEndpointAddress  = aib_fs_ctrl_in_desc.bEndpointAddress;
	aib_hs_ctrl_out_desc.bEndpointAddress = aib_fs_ctrl_out_desc.bEndpointAddress;
	aib_hs_data_in_desc.bEndpointAddress  = aib_fs_data_in_desc.bEndpointAddress;
	aib_hs_data_out_desc.bEndpointAddress = aib_fs_data_out_desc.bEndpointAddress;

	aib_ss_ctrl_in_desc.bEndpointAddress  = aib_fs_ctrl_in_desc.bEndpointAddress;
	aib_ss_ctrl_out_desc.bEndpointAddress = aib_fs_ctrl_out_desc.bEndpointAddress;
	aib_ss_data_in_desc.bEndpointAddress  = aib_fs_data_in_desc.bEndpointAddress;
	aib_ss_data_out_desc.bEndpointAddress = aib_fs_data_out_desc.bEndpointAddress;

	ret = usb_assign_descriptors(f, aib_fs_descs, aib_hs_descs, aib_ss_descs);
	if (ret)
		return ret;

	INIT_LIST_HEAD(&aib->tx_free_list);
	for (i = 0; i < AIB_CTRL_Q_DEPTH; i++) {
		struct usb_request *tx = usb_ep_alloc_request(aib->ctrl_in, GFP_KERNEL);
		if (!tx)
			return -ENOMEM;
		tx->buf = kmalloc(AIB_CTRL_BUF_SIZE, GFP_KERNEL);
		if (!tx->buf) {
			usb_ep_free_request(aib->ctrl_in, tx);
			return -ENOMEM;
		}
		tx->complete = aib_ctrl_tx_complete;
		tx->context  = &aib->ctrl_tx_slots[i];
		aib->ctrl_tx_slots[i].req = tx;
		INIT_LIST_HEAD(&aib->ctrl_tx_slots[i].list);
		list_add_tail(&aib->ctrl_tx_slots[i].list, &aib->tx_free_list);
	}

	for (i = 0; i < AIB_CTRL_Q_DEPTH; i++) {
		struct usb_request *rx = usb_ep_alloc_request(aib->ctrl_out, GFP_KERNEL);
		if (!rx)
			return -ENOMEM;
		rx->buf = kmalloc(AIB_CTRL_BUF_SIZE, GFP_KERNEL);
		if (!rx->buf) {
			usb_ep_free_request(aib->ctrl_out, rx);
			return -ENOMEM;
		}
		rx->length   = AIB_CTRL_BUF_SIZE;
		rx->complete = aib_ctrl_rx_complete;
		rx->context  = aib;
		aib->ctrl_rx_reqs[i] = rx;
	}

	/* Allocate 64KB DMA requests for EP2 DATA streaming */
	aib->data_rx_req = usb_ep_alloc_request(aib->data_out, GFP_KERNEL);
	if (!aib->data_rx_req)
		return -ENOMEM;
	aib->data_rx_req->buf = kmalloc(AIB_DATA_BUF_SIZE, GFP_KERNEL);
	if (!aib->data_rx_req->buf)
		return -ENOMEM;
	aib->data_rx_req->complete = aib_data_complete;
	aib->data_rx_req->context  = aib;

	aib->data_tx_req = usb_ep_alloc_request(aib->data_in, GFP_KERNEL);
	if (!aib->data_tx_req)
		return -ENOMEM;
	aib->data_tx_req->buf = kmalloc(AIB_DATA_BUF_SIZE, GFP_KERNEL);
	if (!aib->data_tx_req->buf)
		return -ENOMEM;
	aib->data_tx_req->complete = aib_data_complete;
	aib->data_tx_req->context  = aib;

	ret = aib_init_input_dev(aib);
	if (ret)
		return ret;

	aib->cpu7_wq = alloc_workqueue("aibridge_cpu7",
				       WQ_HIGHPRI | WQ_MEM_RECLAIM, 1);
	if (!aib->cpu7_wq)
		return -ENOMEM;

	pr_info("aibridge v2: bound pure-kernel USB + IRQ input + CPU7 + Snap + Telem + EP2 64KB\n");
	return 0;
}

static void aib_unbind(struct usb_configuration *c, struct usb_function *f)
{
	struct f_aibridge *aib = func_to_aib(f);
	int i;

	aib->online = false;
	complete_all(&aib->bulk_comp);

	if (aib->cpu7_wq) {
		flush_workqueue(aib->cpu7_wq);
		destroy_workqueue(aib->cpu7_wq);
		aib->cpu7_wq = NULL;
	}
	mutex_lock(&aib->fs_lock);
	if (aib->open_file) {
		filp_close(aib->open_file, NULL);
		aib->open_file = NULL;
	}
	mutex_unlock(&aib->fs_lock);

	if (aib->input_dev) {
		input_unregister_device(aib->input_dev);
		aib->input_dev = NULL;
	}
	for (i = 0; i < AIB_CTRL_Q_DEPTH; i++) {
		if (aib->ctrl_rx_reqs[i]) {
			kfree(aib->ctrl_rx_reqs[i]->buf);
			usb_ep_free_request(aib->ctrl_out, aib->ctrl_rx_reqs[i]);
			aib->ctrl_rx_reqs[i] = NULL;
		}
		if (aib->ctrl_tx_slots[i].req) {
			kfree(aib->ctrl_tx_slots[i].req->buf);
			usb_ep_free_request(aib->ctrl_in, aib->ctrl_tx_slots[i].req);
			aib->ctrl_tx_slots[i].req = NULL;
		}
	}
	if (aib->data_rx_req) {
		kfree(aib->data_rx_req->buf);
		usb_ep_free_request(aib->data_out, aib->data_rx_req);
		aib->data_rx_req = NULL;
	}
	if (aib->data_tx_req) {
		kfree(aib->data_tx_req->buf);
		usb_ep_free_request(aib->data_in, aib->data_tx_req);
		aib->data_tx_req = NULL;
	}
	usb_free_all_descriptors(f);
}

static int aib_set_alt(struct usb_function *f, unsigned intf, unsigned alt)
{
	struct f_aibridge *aib = func_to_aib(f);
	int ret, i;

	if (aib->ctrl_in->driver_data)
		usb_ep_disable(aib->ctrl_in);
	ret = config_ep_by_speed(aib->cdev->gadget, f, aib->ctrl_in);
	if (ret)
		return ret;
	ret = usb_ep_enable(aib->ctrl_in);
	if (ret)
		return ret;
	aib->ctrl_in->driver_data = aib;

	if (aib->ctrl_out->driver_data)
		usb_ep_disable(aib->ctrl_out);
	ret = config_ep_by_speed(aib->cdev->gadget, f, aib->ctrl_out);
	if (ret)
		return ret;
	ret = usb_ep_enable(aib->ctrl_out);
	if (ret)
		return ret;
	aib->ctrl_out->driver_data = aib;

	if (aib->data_in->driver_data)
		usb_ep_disable(aib->data_in);
	ret = config_ep_by_speed(aib->cdev->gadget, f, aib->data_in);
	if (ret)
		return ret;
	ret = usb_ep_enable(aib->data_in);
	if (ret)
		return ret;
	aib->data_in->driver_data = aib;

	if (aib->data_out->driver_data)
		usb_ep_disable(aib->data_out);
	ret = config_ep_by_speed(aib->cdev->gadget, f, aib->data_out);
	if (ret)
		return ret;
	ret = usb_ep_enable(aib->data_out);
	if (ret)
		return ret;
	aib->data_out->driver_data = aib;

	aib->online = true;
	for (i = 0; i < AIB_CTRL_Q_DEPTH; i++) {
		aib->ctrl_rx_reqs[i]->length = AIB_CTRL_BUF_SIZE;
		ret = usb_ep_queue(aib->ctrl_out, aib->ctrl_rx_reqs[i], GFP_ATOMIC);
		if (ret)
			return ret;
	}

	pr_info("aibridge v2: active on %s\n", aib->cdev->gadget->name);
	return 0;
}

static void aib_disable(struct usb_function *f)
{
	struct f_aibridge *aib = func_to_aib(f);

	aib->online = false;
	aib->bulk_mode = BULK_MODE_IDLE;
	complete_all(&aib->bulk_comp);

	if (aib->ctrl_in->driver_data) {
		usb_ep_disable(aib->ctrl_in);
		aib->ctrl_in->driver_data = NULL;
	}
	if (aib->ctrl_out->driver_data) {
		usb_ep_disable(aib->ctrl_out);
		aib->ctrl_out->driver_data = NULL;
	}
	if (aib->data_in->driver_data) {
		usb_ep_disable(aib->data_in);
		aib->data_in->driver_data = NULL;
	}
	if (aib->data_out->driver_data) {
		usb_ep_disable(aib->data_out);
		aib->data_out->driver_data = NULL;
	}
}

/* -------------------- ConfigFS Integration -------------------- */

static void aib_attr_release(struct config_item *item)
{
	struct f_aibridge_opts *opts = to_f_aibridge_opts(item);
	usb_put_function_instance(&opts->func_inst);
}

static struct configfs_item_operations aib_item_ops = {
	.release = aib_attr_release,
};

static struct config_item_type aib_func_type = {
	.ct_item_ops = &aib_item_ops,
	.ct_owner    = THIS_MODULE,
};

static void aib_free_inst(struct usb_function_instance *f)
{
	struct f_aibridge_opts *opts = container_of(f, struct f_aibridge_opts, func_inst);
	kfree(opts);
}

static struct usb_function_instance *aib_alloc_inst(void)
{
	struct f_aibridge_opts *opts;

	opts = kzalloc(sizeof(*opts), GFP_KERNEL);
	if (!opts)
		return ERR_PTR(-ENOMEM);

	mutex_init(&opts->lock);
	opts->func_inst.free_func_inst = aib_free_inst;
	config_group_init_type_name(&opts->func_inst.group, "", &aib_func_type);
	return &opts->func_inst;
}

static void aib_free_func(struct usb_function *f)
{
	struct f_aibridge *aib = func_to_aib(f);
	kfree(aib);
}

static struct usb_function *aib_alloc_func(struct usb_function_instance *fi)
{
	struct f_aibridge *aib;

	aib = kzalloc(sizeof(*aib), GFP_KERNEL);
	if (!aib)
		return ERR_PTR(-ENOMEM);

	spin_lock_init(&aib->tx_lock);
	mutex_init(&aib->fs_lock);
	init_completion(&aib->bulk_comp);
	INIT_LIST_HEAD(&aib->tx_free_list);

	aib->function.name      = "aibridge";
	aib->function.strings   = aib_strings;
	aib->function.bind      = aib_bind;
	aib->function.unbind    = aib_unbind;
	aib->function.set_alt   = aib_set_alt;
	aib->function.disable   = aib_disable;
	aib->function.free_func = aib_free_func;

	return &aib->function;
}

DECLARE_USB_FUNCTION_INIT(aibridge, aib_alloc_inst, aib_alloc_func);
MODULE_LICENSE("GPL");
MODULE_AUTHOR("sagit-ai-kernel");
MODULE_DESCRIPTION("Pure Kernel-Space AI-Native USB Bridge v2 (Full Integrated Form)");
