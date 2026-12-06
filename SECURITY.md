# Security Policy

##Intended Usage & Hardware Scope
`sagit-ai-kernel` is designed strictly for dedicated Android development and testing devices owned by the developer. Because the kernel USB gadget interface (`0xFF/0xA1/0x01`) exposes low-latency memory inspection, process snapshot/rollback, and filesystem streaming over physical USB:
- Do **not** connect a device running `sagit-ai-kernel` to untrusted public USB ports or shared hosts.
- Keep `/tmp/aibridge_mux.sock` restricted to owner permissions (`0600`, enforced by default in `host/aibridge_muxd.py`).

## Reporting a Vulnerability
Please report security issues via GitHub Security Advisories on `https://github.com/liubendou/sagit-ai-kernel/security/advisories`.
