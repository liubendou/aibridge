#!/usr/bin/env python3
"""
Automated zero-dependency regression test suite for AIBridge v3.3.0:
  - 60-library 2026 OSS Catalog integrity, search, recommender, idempotent installer & inspector
  - Scaffolder with UI / Animation / Micro-Interaction / Audio preset packs
  - 24-point security, Compose stability, audio leak, accessibility & legacy dependency auditor
  - Pure-Python 16KB ELF64 APK verifier
  - 33-tool JSON-RPC 2.0 MCP server protocol compliance
"""
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "host"))
sys.path.insert(0, str(ROOT / "scripts"))

import aib_apk_check  # noqa: E402
import aib_catalog  # noqa: E402
import aib_scaffold  # noqa: E402
import aib_security_audit  # noqa: E402
import aibridge_client  # noqa: E402
import aibridge_mcp  # noqa: E402


def _make_elf64(align: int) -> bytes:
    eh = bytearray(64)
    eh[0:4] = b"\x7fELF"
    eh[4] = 2
    eh[5] = 1
    struct.pack_into("<Q", eh, 32, 64)
    struct.pack_into("<HH", eh, 54, 56, 1)
    ph = bytearray(56)
    struct.pack_into("<I", ph, 0, 1)
    struct.pack_into("<Q", ph, 48, align)
    return bytes(eh + ph)


class TestAIBridgeStudio(unittest.TestCase):
    def test_oss_catalog_schema_and_coverage(self):
        cat = aib_catalog.load_catalog()
        libs = cat["libraries"]
        self.assertGreaterEqual(len(libs), 60)
        cat_ids = {c["id"] for c in cat["categories"]}
        lib_ids = set()
        for lib in libs:
            self.assertNotIn(lib["id"], lib_ids, f"Duplicate library id: {lib['id']}")
            lib_ids.add(lib["id"])
            self.assertIn(lib["category"], cat_ids)
            self.assertTrue(lib["artifacts"], f"Library {lib['id']} has no artifacts")
            for art in lib["artifacts"]:
                self.assertIn("alias", art)
                self.assertIn("group", art)
                self.assertIn("name", art)
        for pid, preset in cat["presets"].items():
            for lid in preset["libs"]:
                self.assertIn(lid, lib_ids, f"Preset {pid} references unknown lib {lid}")

    def test_oss_recommender_multidomain(self):
        rec = aib_catalog.recommend_for_prompt("做一款带毛玻璃、微交互震动和音频波形的播客播放器")
        self.assertTrue(rec["ok"])
        pack_ids = [p["id"] for p in rec["recommended_packs"]]
        self.assertIn("audio_pro", pack_ids)
        self.assertIn("micro_ux", pack_ids)
        self.assertIn("ui_delight", pack_ids)

    def test_scaffold_with_packs_is_100_score_and_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            app_dir = Path(tmp) / "SonicGlass"
            res = aib_scaffold.scaffold_project(
                app_name="SonicGlass",
                package_name="com.indie.sonicglass",
                out_dir=app_dir,
                bootstrap_wrapper=False,
                packs=["ui_delight", "motion_fx", "micro_ux", "audio_pro", "perf_qa"],
                libs=["backdrop_liquid_glass", "vico_charts"],
            )
            self.assertTrue(res["ok"])
            inj = res["oss_catalog_injection"]
            self.assertTrue(inj["ok"])
            self.assertTrue(inj["jitpack_repository_added"])
            self.assertIn("app/src/main/java/com/indie/sonicglass/ui/motion/MicroMotion.kt", inj["generated_starter_files"])
            self.assertIn("app/src/main/java/com/indie/sonicglass/core/audio/UiSoundEngine.kt", inj["generated_starter_files"])
            self.assertIn("app/src/main/java/com/indie/sonicglass/ui/theme/ExpressiveTokens.kt", inj["generated_starter_files"])

            # Verify HomeScreen wires pressBounce when micro_ux is active
            home_kt = (app_dir / "app/src/main/java/com/indie/sonicglass/feature/home/HomeScreen.kt").read_text(encoding="utf-8")
            self.assertIn("Modifier.pressBounce(", home_kt)
            self.assertIn("HapticPreset.Confirm", home_kt)

            # Verify 24-point security/perf/audio audit scores a spotless 100/100
            audit = aib_security_audit.audit_project(app_dir)
            self.assertTrue(audit["ok"], audit)
            self.assertEqual(audit["score"], 100, audit["findings"])

            # Verify idempotent re-install adds 0 duplicate entries
            re_inj = aib_catalog.install_into_project(app_dir, packs=["ui_delight", "audio_pro"], libs=["vico_charts"])
            self.assertTrue(re_inj["ok"])
            self.assertEqual(re_inj["added_toml_versions"], 0)
            self.assertEqual(re_inj["added_toml_libraries"], 0)
            self.assertEqual(re_inj["added_gradle_dependencies"], 0)

            # Verify project inspector detects installed libraries cleanly
            insp = aib_catalog.inspect_project(app_dir)
            self.assertTrue(insp["ok"])
            self.assertIn("haze_blur", insp["detected_catalog_libraries"])
            self.assertIn("media3_exoplayer", insp["detected_catalog_libraries"])
            self.assertEqual(insp["legacy_migration_alerts"], [])

    def test_24_point_auditor_catches_new_perf_audio_ux_legacy_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            app_dir = Path(tmp) / "BuggyApp"
            aib_scaffold.scaffold_project(
                app_name="BuggyApp",
                package_name="com.indie.buggy",
                out_dir=app_dir,
                bootstrap_wrapper=False,
            )
            bad_kt = app_dir / "app/src/main/java/com/indie/buggy/BadAudioScreen.kt"
            bad_kt.write_text(
                """package com.indie.buggy
import android.media.MediaPlayer
data class PlayerUiState(var playing: Boolean = false, val tracks: MutableList<String> = mutableListOf())
fun leakAudio() { val mp = MediaPlayer() }
fun badIcon() { IconButton(onClick = {}) { Icon(imageVector = x, contentDescription = null) } }
""",
                encoding="utf-8",
            )
            toml = app_dir / "gradle/libs.versions.toml"
            toml.write_text(
                toml.read_text(encoding="utf-8") + '\nlegacy-exo = "com.google.android.exoplayer:exoplayer:2.19.1"\n',
                encoding="utf-8",
            )
            audit = aib_security_audit.audit_project(app_dir)
            ids = {f["id"] for f in audit["findings"]}
            self.assertIn("PERF-21-MUTABLE-UI-STATE", ids)
            self.assertIn("AUDIO-22-MEDIA-LEAK", ids)
            self.assertIn("UX-23-ACCESSIBILITY-ICON", ids)
            self.assertIn("LEGACY-24-DEPRECATED-DEP", ids)
            self.assertFalse(audit["ok"])

    def test_4_edition_classifier_and_16kb_elf(self):
        self.assertEqual(aibridge_client.classify_edition("kernel_usb"), "Kernel")
        self.assertEqual(aibridge_client.classify_edition("universal_root"), "Root")
        self.assertEqual(aibridge_client.classify_edition("universal_shell", serial="emulator-5554"), "Virtual")
        self.assertEqual(aibridge_client.classify_edition("universal_shell", serial="DEV1", manufacturer="Xiaomi"), "Lite")
        self.assertIn("USB", aibridge_client.get_oem_touch_hint("Xiaomi"))

        with tempfile.TemporaryDirectory() as tmp:
            bad_apk = Path(tmp) / "bad4k.apk"
            good_apk = Path(tmp) / "good16k.apk"
            with zipfile.ZipFile(bad_apk, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("lib/arm64-v8a/libold.so", _make_elf64(4096))
            with zipfile.ZipFile(good_apk, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("lib/arm64-v8a/libnew.so", _make_elf64(16384))
            self.assertFalse(aib_apk_check.audit_apk(bad_apk)["all_16kb_aligned"])
            self.assertTrue(aib_apk_check.audit_apk(good_apk)["all_16kb_aligned"])

    def test_mcp_server_33_tools_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            app_dir = os.path.join(tmp, "McpApp")
            p = subprocess.Popen(
                [sys.executable, str(ROOT / "host" / "aibridge_mcp.py")],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                text=True,
            )
            assert p.stdin is not None and p.stdout is not None
            reqs = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "aib_oss_catalog", "arguments": {"action": "recommend", "prompt": "毛玻璃音乐播放器带粒子动效"}}},
                {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "aib_project_scaffold", "arguments": {"app_name": "McpApp", "package_name": "com.indie.mcpapp", "out_dir": app_dir, "bootstrap_wrapper": False, "packs": ["ui_delight", "micro_ux", "audio_pro"]}}},
                {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "aib_security_audit", "arguments": {"project_dir": app_dir}}},
                {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "aib_oss_catalog", "arguments": {"action": "inspect", "project_dir": app_dir}}},
            ]
            for r in reqs:
                p.stdin.write(json.dumps(r) + "\n")
            p.stdin.close()
            lines = [json.loads(ln) for ln in p.stdout if ln.strip()]
            p.stdout.close()
            p.wait(timeout=15)

            self.assertEqual(lines[0]["result"]["serverInfo"], {"name": "aibridge", "version": "3.3.0"})
            self.assertEqual(len(lines[1]["result"]["tools"]), 33)
            rec = json.loads(lines[2]["result"]["content"][0]["text"])
            self.assertTrue(rec["ok"])
            scaf = json.loads(lines[3]["result"]["content"][0]["text"])
            self.assertTrue(scaf["ok"])
            sec = json.loads(lines[4]["result"]["content"][0]["text"])
            self.assertTrue(sec["ok"])
            self.assertEqual(sec["score"], 100)
            insp = json.loads(lines[5]["result"]["content"][0]["text"])
            self.assertIn("media3_exoplayer", insp["detected_catalog_libraries"])


if __name__ == "__main__":
    unittest.main()
