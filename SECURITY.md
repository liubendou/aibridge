# Security Policy

## Intended Usage & Hardware Scope
`AIBridge` is designed strictly for dedicated Android development and testing devices owned by the developer. Because Tier 1 (`0xFF/0xA1/0x01` USB gadget) and Tier 2 (root module) expose low-latency memory inspection, process snapshot/rollback, and filesystem streaming over local USB/loopback:
- Do **not** connect a device running `AIBridge` Tier 1/2 to untrusted public USB ports or shared hosts.
- Keep `AibUniversalAgent` bound strictly to `127.0.0.1:27183` (enforced by default; never expose to external Wi-Fi interfaces).
- Keep `/tmp/aibridge_mux.sock` restricted to owner permissions (`0600`, enforced by default in `host/aibridge_muxd.py`).

## Reporting a Vulnerability
Please report security issues via GitHub Security Advisories on `https://github.com/liubendou/aibridge/security/advisories`.
