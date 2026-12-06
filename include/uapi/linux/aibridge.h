/* SPDX-License-Identifier: GPL-2.0 */
/*
 * sagit-ai-kernel: Unified AI-Native Kernel Bridge Protocol (UAPI) v3
 * Target: Xiaomi Mi 6 (sagit / MSM8998 / Linux 4.4.302)
 */
#ifndef _UAPI_LINUX_AIBRIDGE_H
#define _UAPI_LINUX_AIBRIDGE_H

#ifdef __KERNEL__
#include <linux/types.h>
#else
#include <stdint.h>
typedef uint8_t  __u8;
typedef uint16_t __u16;
typedef uint32_t __u32;
typedef uint64_t __u64;
typedef int32_t  __s32;
typedef int64_t  __s64;
#endif

#define AIBRIDGE_MAGIC          0x41494252U /* "AIBR" */
#define AIBRIDGE_PROTO_VER      3

enum aibridge_opcode {
	/* 0x00xx: Link & Benchmark */
	AIB_OP_PING             = 0x0001,
	AIB_OP_PONG             = 0x0002,
	AIB_OP_SYS_INFO         = 0x0003,
	AIB_OP_ERR              = 0x00FF,

	/* 0x01xx: In-IRQ Direct Kernel Input Injection (0 userspace switches) */
	AIB_OP_INPUT_TOUCH      = 0x0101,
	AIB_OP_INPUT_KEY        = 0x0102,

	/* 0x02xx: EL1 Time Control (Per-PID/UID Time Freeze & Time Dilation) */
	AIB_OP_TIME_FREEZE      = 0x0201,
	AIB_OP_TIME_RESUME      = 0x0202,
	AIB_OP_TIME_SCALE       = 0x0203,
	AIB_OP_TIME_RESET       = 0x0204,

	/* 0x03xx: Millisecond Process Memory+Regs Snapshot & Time-Travel Rollback */
	AIB_OP_SNAP_CREATE      = 0x0301,
	AIB_OP_SNAP_RESTORE     = 0x0302,
	AIB_OP_SNAP_DROP        = 0x0303,

	/* 0x04xx: ptrace-less Memory R/W & In-Memory Live Hot-Patch */
	AIB_OP_MEM_READ         = 0x0401,
	AIB_OP_MEM_WRITE        = 0x0402,
	AIB_OP_MEM_PATCH_EXEC   = 0x0403,

	/* 0x05xx: Zero-ADB Direct Kernel File I/O (with FBE Keyring) & EP2 64KB DMA */
	AIB_OP_FS_OPEN          = 0x0501,
	AIB_OP_FS_CLOSE         = 0x0502,
	AIB_OP_BULK_PUSH_ARM    = 0x0510,
	AIB_OP_BULK_PULL_ARM    = 0x0511,
	AIB_OP_BULK_SINK_BENCH  = 0x0512,

	/* 0x06xx: Kernel Telemetry Radar (Binder Transactions + Crash Signals) */
	AIB_OP_TELEM_SUBSCRIBE  = 0x0601,
	AIB_OP_TELEM_POLL       = 0x0602,

	/* 0x07xx: MDSS Frame Zero-Copy Grab & CPU7 Local Visual Reflex Engine */
	AIB_OP_FRAME_GRAB       = 0x0701,
	AIB_OP_REFLEX_ARM       = 0x0702,
	AIB_OP_REFLEX_STATUS    = 0x0703,
};

struct aib_hdr {
	__u32 magic;
	__u16 version;
	__u16 opcode;
	__u32 seq;
	__u32 payload_len;
	__u64 ts_ns;
} __attribute__((packed));

struct aib_sys_info {
	__u32 worker_cpu;
	__u32 online_cpus;
	__u32 time_active_slots;
	__u32 features; /* 0xFF = IRQ|MEM|TIME|CPU7|SNAP|TELEM|FBE_FS|MDSS_FRAME_REFLEX */
	__u64 uptime_ns;
} __attribute__((packed));

struct aib_err_reply {
	__s32 err_code;
	__u32 orig_opcode;
} __attribute__((packed));

struct aib_input_touch {
	__u8  slot;
	__u8  action;
	__u16 pressure;
	__s32 x;
	__s32 y;
	__s32 tracking_id;
} __attribute__((packed));

struct aib_input_key {
	__u16 code;
	__u16 value;
} __attribute__((packed));

struct aib_time_ctrl {
	__s32 pid;
	__u32 uid;
	__u32 scale_num;
	__u32 scale_den;
} __attribute__((packed));

struct aib_mem_req {
	__s32 pid;
	__u32 len;
	__u64 addr;
	__u32 flags;
	__u32 reserved;
} __attribute__((packed));

#define AIB_SNAP_FLAG_WITH_REGS (1U << 0)

struct aib_snap_req {
	__s32 pid;
	__u32 snap_id;
	__u32 flags;
	__u32 reserved;
} __attribute__((packed));

struct aib_snap_reply {
	__u32 snap_id;
	__u32 pages_count;
	__u32 threads_count;
	__u32 reserved;
	__u64 elapsed_ns;
} __attribute__((packed));

#define AIB_TELEM_TYPE_BINDER  1
#define AIB_TELEM_TYPE_CRASH   2
#define AIB_TELEM_MASK_BINDER  (1U << 0)
#define AIB_TELEM_MASK_CRASH   (1U << 1)

struct aib_telem_sub {
	__s32 filter_pid;
	__u32 mask;
} __attribute__((packed));

struct aib_telem_event {
	__u64 ts_ns;
	__u32 type;
	__s32 src_pid;
	__s32 dst_pid;
	__u32 code;
	__u64 val0;
	__u64 val1;
	char  src_comm[12];
	char  dst_comm[12];
} __attribute__((packed));

struct aib_fs_open_req {
	__u32 flags;
	__u32 mode;
	char  path[256];
} __attribute__((packed));

struct aib_bulk_arm_req {
	__u64 total_bytes;
	__u64 offset;
} __attribute__((packed));

struct aib_bulk_done_reply {
	__u64 bytes_done;
	__u64 elapsed_ns;
} __attribute__((packed));

/* ---- MDSS Frame Buffer & CPU7 Local Visual Reflex ---- */
#define AIB_FRAME_FMT_RGB565  1

/* Header prepended to writes into /dev/aibridge_frame */
struct aib_frame_feed_hdr {
	__u32 magic;      /* AIBRIDGE_MAGIC */
	__u16 width;
	__u16 height;
	__u32 format;     /* AIB_FRAME_FMT_RGB565 */
	__u32 byte_len;
} __attribute__((packed));

struct aib_frame_grab_req {
	__u64 last_seq;   /* 0 = force fetch, >0 = skip transfer if unchanged */
} __attribute__((packed));

struct aib_frame_grab_reply {
	__u16 width;
	__u16 height;
	__u32 format;
	__u32 byte_len;
	__u32 changed;        /* 1 = EP2 DATA payload follows, 0 = unchanged */
	__u64 frame_seq;
	__u64 mdss_commit_seq;
	__u64 capture_ts_ns;
} __attribute__((packed));

#define AIB_REFLEX_MODE_OFF         0
#define AIB_REFLEX_MODE_COLOR_MATCH 1 /* Fire when ROI avg RGB within tolerance */
#define AIB_REFLEX_MODE_ANY_CHANGE  2 /* Fire when ROI avg RGB drifts > tolerance from baseline */

struct aib_reflex_rule {
	__u32 mode;       /* AIB_REFLEX_MODE_* */
	__u16 roi_x;      /* In frame coordinates */
	__u16 roi_y;
	__u16 roi_w;
	__u16 roi_h;
	__u8  target_r;
	__u8  target_g;
	__u8  target_b;
	__u8  tolerance;  /* Per-channel abs diff tolerance (0..255) */
	__s32 tap_x;      /* Raw panel X (0..1079) to auto-tap when triggered (<0 = no tap) */
	__s32 tap_y;      /* Raw panel Y (0..1919) */
	__u32 one_shot;   /* 1 = disarm immediately after firing */
} __attribute__((packed));

struct aib_reflex_status {
	__u32 armed;
	__u32 triggered;
	__u32 frames_scanned;
	__u8  last_r;
	__u8  last_g;
	__u8  last_b;
	__u8  reserved;
	__u64 trigger_ts_ns;
	__u64 mdss_commit_seq;
	__u64 frame_seq;
} __attribute__((packed));

#endif /* _UAPI_LINUX_AIBRIDGE_H */
