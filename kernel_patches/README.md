# AIBridge Kernel Patches (`Kernel` Edition)

> **Scope & Safety**: The `Kernel` edition is strictly optional and intended only for dedicated Android development/testing hardware with an unlocked bootloader. Most developers should use `Virtual`, `Lite`, or `Root` editions (zero kernel compilation). Custom kernels modified with these patches are **not** GKI KMI-compliant.

## Single Source of Truth

- **`new_files/`**: Canonical standalone C/H sources copied into a target Linux kernel tree by `aibridge patch-kernel` (`scripts/patch_any_kernel.py`):
  - `aibridge.h` (UAPI protocol definitions; mirrored to `include/uapi/linux/aibridge.h`)
  - `aibridge_compat.h` (Linux 4.4 → 6.6 compatibility helpers)
  - `f_aibridge.c` (USB ConfigFS vendor gadget `0xFF/0xA1/0x01`)
  - `aibridge_frame.c` / `aibridge_frame.h` (`/proc/aibridge_frame`, mode `0600`, ROI reflex engine)
  - `aibridge_snap.c` (PTE CoW snapshot/rollback engine)
  - `aibridge_time.c` / `aibridge_time.h` (per-process time freeze/scale state)
  - `aibridge_telem.c` / `aibridge_telem.h` (Binder & crash ring buffer)
- **`sagit_ai_kernel_final.patch`**: Historical reference patch captured from a Xiaomi Mi 6 (`sagit`, MSM8998, Linux 4.4.302) development tree. It is **not** a universal patch — use it only as a reference when wiring the optional manual hook sites listed below.

## Optional Manual Kernel Hooks

`scripts/patch_any_kernel.py` automatically copies `new_files/` and registers Kconfig/Makefile/DRM commit hooks on clean full-line boundaries. Deeper kernel hooks depend heavily on the exact SoC/kernel version and must be reviewed and applied manually:

1. `mm/memory.c`: call `aibridge_snap_on_wp(mm, vma, address, old_page)` inside `do_wp_page()` before CoW mutation (for incremental snapshots).
2. `drivers/android/binder.c`: call `aibridge_telem_record_binder()` inside `binder_transaction()`.
3. `kernel/signal.c`: call `aibridge_telem_record_crash()` on fatal signals.
4. `kernel/time/` & `vdso`: wire `aibridge_time` hooks for time freeze/dilation.
5. SELinux filesystem bypass is **disabled by default** (`CONFIG_AIBRIDGE_SELINUX_BYPASS`); leave it off unless you also define `aib_selinux_bypass_task` in `security/selinux` on a dedicated lab device.

## License

All files in `kernel_patches/` are licensed under `GPL-2.0-only` (see `../LICENSES/GPL-2.0-only.txt`).
