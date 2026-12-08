#!/usr/bin/env python3
"""
Automated zero-dependency regression test suite for AIBridge v3.3.0:
  - 112-library 2026 Multi-Stack OSS Catalog (Android/KMP/Flutter/3D/Security) integrity, search, recommender, idempotent installer & inspector
  - Procedural zero-copyright Micro-SFX (.wav) & 5 AGSL RuntimeShader generator (aib_assets.py)
  - Scaffolder with UI / Animation / Micro-Interaction / Audio preset packs
  - 24-point security, Compose stability, audio leak, accessibility & legacy dependency auditor
  - Quantitative Perf/Jank gfxinfo parser & pure-Python PPM/PNG SSIM visual diff engine (aib_perf.py)
  - Pure-Python 16KB ELF64 APK verifier
  - 36-tool JSON-RPC 2.0 MCP server protocol compliance
"""
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import wave
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "host"))
sys.path.insert(0, str(ROOT / "scripts"))

import aib_apk_check  # noqa: E402
import aib_assets  # noqa: E402
import aib_catalog  # noqa: E402
import aib_perf  # noqa: E402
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


def _write_test_ppm(path: Path, w: int, h: int, color: tuple[int, int, int], patch_box=None, patch_color=(255, 0, 0)):
    buf = bytearray(w * h * 3)
    for y in range(h):
        for x in range(w):
            c = patch_color if (patch_box and patch_box[0] <= x < patch_box[2] and patch_box[1] <= y < patch_box[3]) else color
            i = (y * w + x) * 3
            buf[i], buf[i + 1], buf[i + 2] = c
    path.write_bytes(f"P6\n{w} {h}\n255\n".encode("ascii") + bytes(buf))


class TestAIBridgeStudio(unittest.TestCase):
    def test_oss_catalog_schema_and_multistack_coverage(self):
        cat = aib_catalog.load_catalog()
        libs = cat["libraries"]
        self.assertGreaterEqual(len(libs), 100)
        cat_ids = {c["id"] for c in cat["categories"]}
        lib_ids = set()
        ecosystems = set()
        for lib in libs:
            self.assertNotIn(lib["id"], lib_ids, f"Duplicate library id: {lib['id']}")
            lib_ids.add(lib["id"])
            self.assertIn(lib["category"], cat_ids)
            ecosystems.add(lib.get("ecosystem", "android"))
            self.assertTrue(lib["artifacts"], f"Library {lib['id']} has no artifacts")
            for art in lib["artifacts"]:
                self.assertIn("alias", art)
                self.assertIn("group", art)
                self.assertIn("name", art)
        self.assertIn("android", ecosystems)
        self.assertIn("flutter", ecosystems)
        for pid, preset in cat["presets"].items():
            for lid in preset["libs"]:
                self.assertIn(lid, lib_ids, f"Preset {pid} references unknown lib {lid}")

    def test_oss_recommender_and_flutter_ecosystem(self):
        rec = aib_catalog.recommend_for_prompt("做一款带毛玻璃、微交互震动和音频波形的播客播放器")
        self.assertTrue(rec["ok"])
        pack_ids = [p["id"] for p in rec["recommended_packs"]]
        self.assertIn("audio_pro", pack_ids)
        self.assertIn("micro_ux", pack_ids)
        self.assertIn("ui_delight", pack_ids)

        fl = aib_catalog.list_libraries(ecosystem="flutter")
        self.assertGreaterEqual(fl["matched_count"], 20)
        with tempfile.TemporaryDirectory() as tmp:
            fl_res = aib_catalog.install_into_project(Path(tmp), libs=["flutter_animate", "flutter_just_audio"])
            self.assertTrue(fl_res["ok"])
            self.assertIn("flutter pub add flutter_animate just_audio", fl_res["flutter_pub_add_cmd"])

    def test_scaffold_with_packs_assets_100_score_and_idempotent(self):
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
            self.assertIn("app/src/main/java/com/indie/sonicglass/ui/fx/AgslShaders.kt", inj["generated_starter_files"])
            self.assertEqual(len(inj["generated_sfx_files"]), 6)

            # Verify every generated WAV is valid 48kHz 16-bit mono PCM with audible non-zero frames
            for rel_wav in inj["generated_sfx_files"]:
                with wave.open(str(app_dir / rel_wav), "rb") as wf:
                    self.assertEqual(wf.getnchannels(), 1)
                    self.assertEqual(wf.getsampwidth(), 2)
                    self.assertEqual(wf.getframerate(), 48000)
                    self.assertGreater(wf.getnframes(), 500)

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

    def test_perf_gfxinfo_parser_and_ui_diff_ssim(self):
        sample_gfx = """
Total frames rendered: 240
Janky frames: 3 (1.25%)
50th percentile: 5ms
90th percentile: 9ms
95th percentile: 12ms
99th percentile: 16ms
Number Missed Vsync: 1
Number Slow UI thread: 2
Number Slow bitmap uploads: 0
"""
        gfx = aib_perf.parse_gfxinfo(sample_gfx)
        self.assertEqual(gfx["total_frames"], 240)
        self.assertEqual(gfx["janky_frames"], 3)
        self.assertAlmostEqual(gfx["jank_percent"], 1.25)
        self.assertEqual(gfx["smoothness_grade"], "A+")

        mem = aib_perf.parse_meminfo("TOTAL PSS:   98304   TOTAL RSS: 140000")
        self.assertAlmostEqual(mem["total_pss_mb"], 96.0)

        with tempfile.TemporaryDirectory() as tmp:
            p1 = Path(tmp) / "before.ppm"
            p2 = Path(tmp) / "after.ppm"
            p3 = Path(tmp) / "diff.ppm"
            _write_test_ppm(p1, 64, 64, (240, 244, 248))
            _write_test_ppm(p2, 64, 64, (240, 244, 248), patch_box=(16, 16, 48, 48), patch_color=(0, 113, 227))
            same = aib_perf.compute_ui_diff(p1, p1)
            self.assertTrue(same["identical"])
            self.assertAlmostEqual(same["ssim"], 1.0)
            diff = aib_perf.compute_ui_diff(p1, p2, out_diff_ppm=p3)
            self.assertTrue(diff["ok"])
            self.assertFalse(diff["identical"])
            self.assertAlmostEqual(diff["changed_pixel_percent"], 25.0)
            self.assertEqual(diff["changed_bbox"], [16, 16, 47, 47])
            self.assertTrue(p3.is_file())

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

    def test_mcp_server_36_tools_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            app_dir = os.path.join(tmp, "McpApp")
            p1 = Path(tmp) / "a.ppm"
            p2 = Path(tmp) / "b.ppm"
            _write_test_ppm(p1, 32, 32, (250, 250, 250))
            _write_test_ppm(p2, 32, 32, (250, 250, 250), patch_box=(4, 4, 12, 12), patch_color=(16, 185, 129))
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
                {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "aib_assets_gen", "arguments": {"project_dir": app_dir}}},
                {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "aib_security_audit", "arguments": {"project_dir": app_dir}}},
                {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "aib_ui_diff", "arguments": {"before_path": str(p1), "after_path": str(p2)}}},
            ]
            for r in reqs:
                p.stdin.write(json.dumps(r) + "\n")
            p.stdin.close()
            lines = [json.loads(ln) for ln in p.stdout if ln.strip()]
            p.stdout.close()
            p.wait(timeout=15)

            self.assertEqual(lines[0]["result"]["serverInfo"], {"name": "aibridge", "version": "3.3.0"})
            self.assertEqual(len(lines[1]["result"]["tools"]), 36)
            rec = json.loads(lines[2]["result"]["content"][0]["text"])
            self.assertTrue(rec["ok"])
            scaf = json.loads(lines[3]["result"]["content"][0]["text"])
            self.assertTrue(scaf["ok"])
            assets = json.loads(lines[4]["result"]["content"][0]["text"])
            self.assertTrue(assets["ok"] and assets["sfx_count"] == 6)
            sec = json.loads(lines[5]["result"]["content"][0]["text"])
            self.assertTrue(sec["ok"] and sec["score"] == 100)
            diff = json.loads(lines[6]["result"]["content"][0]["text"])
            self.assertTrue(diff["ok"] and not diff["identical"])


if __name__ == "__main__":
    unittest.main()
