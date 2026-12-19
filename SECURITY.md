# Security Policy

## Intended Usage & Hardware Scope
`AIBridge` is designed strictly for dedicated Android development and testing devices owned by the developer. Because `Kernel` (`0xFF/0xA1/0x01` USB gadget) and `Root` editions expose low-latency memory inspection, process snapshot/rollback, and filesystem access:

- **Do not** connect a device running `AIBridge` `Kernel` edition to untrusted USB ports or shared hosts. Unlike ADB, the raw USB gadget does not perform RSA host-key pairing.
- **`AibUniversalAgent` (`Virtual` / `Lite` / `Root`)**: by default binds an abstract Unix-domain socket (`localabstract:aibridge_agent`, forwarded on-demand via `adb forward tcp:0 localabstract:aibridge_agent`) and verifies kernel peer credentials (`getPeerCredentials().getUid() ∈ {0, 2000}` — `root` or `com.android.shell`/`adbd` only), rejecting all unprivileged Android apps. The opt-in legacy TCP mode (`tcp:<port>`) refuses to start unless `AIBRIDGE_TOKEN` (≥ 16 characters) is supplied and verified via `OP_AUTH`.
- **Host USB multiplexer (`aibridge-muxd`)**: creates its Unix-domain socket inside a private `0700` directory (`$XDG_RUNTIME_DIR` or `~/.aibridge/run`, never `/tmp`) with `umask(0o177)` held across `bind()`, uses length-prefixed JSON + base64 (never `pickle`), enforces a 128 MiB frame cap, and dispatches only an explicit allowlist of methods.
- **`/proc/aibridge_frame` (`Kernel` edition)**: created with mode `0600` (root-only) and validates `width * height * 2 <= byte_len <= 2 MiB` before copying.
- **Portable JDK auto-install (`aib_doctor.py --auto-fix`)**: requires a matching SHA-256 checksum from Adoptium/TUNA metadata before extracting with `tarfile` path-traversal filtering (`filter="data"`).

## Reporting a Vulnerability
Please report security issues via GitHub Security Advisories on `https://github.com/liubendou/aibridge/security/advisories`.
