#!/usr/bin/env python3
"""
sync_official_android_skills.py - Fetch curated Apache-2.0 official Android Agent Skills
from https://github.com/android/skills into a local project or Antigravity plugin.

Supports --target, --skills, --json, and --yes / --non-interactive.
"""
import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path

UPSTREAM_REPO = "android/skills"
UPSTREAM_BRANCH = "main"

# Curated lean set for indie Android developers (avoids XR/Wear/TV/Cars context bloat)
CURATED_INDIE_SKILLS = {
    "jetpack-compose-performance": "jetpack-compose/jetpack-compose-performance",
    "navigation-3": "navigation/navigation-3",
    "edge-to-edge": "system/edge-to-edge",
    "testing-setup": "testing/testing-setup",
    "anr-audit-and-fix": "performance/anr-audit-and-fix",
    "adaptive": "jetpack-compose/adaptive",
    "android-permissions-security": "security/android-permissions-security",
}

DEFAULT_SKILLS = [
    "jetpack-compose-performance",
    "navigation-3",
    "edge-to-edge",
    "testing-setup",
    "anr-audit-and-fix",
]


def _http_get(url: str) -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "aibridge-skills-sync/2.1",
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def sync_skills(target_dir: Path, skill_names: list[str]) -> dict:
    tree_url = f"https://api.github.com/repos/{UPSTREAM_REPO}/git/trees/{UPSTREAM_BRANCH}?recursive=1"
    tree = json.loads(_http_get(tree_url).decode("utf-8"))["tree"]
    blobs = [t["path"] for t in tree if t.get("type") == "blob"]

    target_dir.mkdir(parents=True, exist_ok=True)
    synced = []

    for name in skill_names:
        if name not in CURATED_INDIE_SKILLS:
            raise ValueError(f"Unknown skill '{name}'. Valid choices: {sorted(CURATED_INDIE_SKILLS)}")
        prefix = CURATED_INDIE_SKILLS[name] + "/"
        matched = [p for p in blobs if p.startswith(prefix)]
        if not matched:
            raise RuntimeError(f"No upstream files found for {prefix}")

        dst_root = target_dir / name
        dst_root.mkdir(parents=True, exist_ok=True)
        file_count = 0
        total_bytes = 0
        for rel_upstream in matched:
            rel_local = rel_upstream[len(prefix):]
            raw_url = f"https://raw.githubusercontent.com/{UPSTREAM_REPO}/{UPSTREAM_BRANCH}/{rel_upstream}"
            data = _http_get(raw_url)
            dst_file = dst_root / rel_local
            dst_file.parent.mkdir(parents=True, exist_ok=True)
            dst_file.write_bytes(data)
            file_count += 1
            total_bytes += len(data)

        notice = (
            f"Upstream Source: https://github.com/{UPSTREAM_REPO}/tree/{UPSTREAM_BRANCH}/{CURATED_INDIE_SKILLS[name]}\n"
            f"License: Apache-2.0 (Google / Android Open Source Project)\n"
        )
        (dst_root / "UPSTREAM_NOTICE.txt").write_text(notice, encoding="utf-8")
        synced.append({"skill": name, "files": file_count, "bytes": total_bytes, "path": str(dst_root)})

    return {
        "ok": True,
        "upstream": f"https://github.com/{UPSTREAM_REPO}",
        "license": "Apache-2.0",
        "target_dir": str(target_dir),
        "synced": synced,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Sync curated official Google android/skills for indie Android dev")
    ap.add_argument(
        "--target",
        default=os.path.expanduser("~/.gemini/config/plugins/aibridge/skills"),
        help="Destination skills directory (default: Antigravity AIBridge plugin skills/)",
    )
    ap.add_argument(
        "--skills",
        default=",".join(DEFAULT_SKILLS),
        help=f"Comma-separated skill names or 'all' (available: {', '.join(CURATED_INDIE_SKILLS)})",
    )
    ap.add_argument("--json", action="store_true", help="Emit JSON output")
    ap.add_argument("-y", "--yes", "--non-interactive", action="store_true", help="Non-interactive mode")
    args = ap.parse_args()

    if args.skills.strip().lower() == "all":
        chosen = list(CURATED_INDIE_SKILLS.keys())
    else:
        chosen = [s.strip() for s in args.skills.split(",") if s.strip()]

    res = sync_skills(Path(args.target).expanduser().resolve(), chosen)
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(f"Synced {len(res['synced'])} official Google Android skills into {res['target_dir']}:")
        for item in res["synced"]:
            print(f"  - {item['skill']}: {item['files']} files ({item['bytes'] / 1024:.1f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
