#!/usr/bin/env python3
"""
Automated zero-dependency regression test suite for AIBridge v3.5.0 (unrooted-first):
  - 112-library 2026 Multi-Stack OSS Catalog (Android/KMP/Flutter/3D/Security) integrity, search, recommender, idempotent installer, plugin injection & inspector
  - Procedural zero-copyright Micro-SFX (.wav) & 5 AGSL RuntimeShader generator (aib_assets.py)
  - Scaffolder with adaptive launcher icons, signing template & UI / Animation / Micro-Interaction / Audio preset packs
  - 24-point security, Compose stability, audio leak, accessibility & legacy dependency auditor
  - Quantitative Perf/Jank gfxinfo parser & pure-Python PPM/PNG SSIM visual diff engine (aib_perf.py)
  - Pure-Python 16KB ELF64 APK verifier
  - Unified `aibridge` CLI & 41-tool JSON-RPC 2.0 MCP server protocol / profile compliance
"""
from __future__ import annotations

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
sys.path.insert(0, str(ROOT))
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
        kmp = aib_catalog.list_libraries(ecosystem="kmp")
        self.assertGreater(kmp["matched_count"], 0)
        with tempfile.TemporaryDirectory() as tmp:
            fl_res = aib_catalog.install_into_project(Path(tmp), libs=["flutter_animate", "flutter_just_audio"])
            self.assertTrue(fl_res["ok"])
            self.assertTrue(fl_res["manual_step_required"])
            self.assertEqual(fl_res["installed_libraries"], [])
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

    def test_mcp_server_default_studio_end_to_end(self):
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
                encoding="utf-8",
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

            self.assertEqual(lines[0]["result"]["serverInfo"], {"name": "aibridge", "version": "3.5.0"})
            # Default profile is `studio` (23 unrooted-safe pure-ADB tools)
            self.assertEqual(len(lines[1]["result"]["tools"]), 23)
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

    def test_toml_per_section_dedup_and_all_presets_valid(self):
        """Regression: single-word aliases (okhttp, timber, turbine, etc.) must appear in BOTH [versions] and [libraries]."""
        try:
            import tomllib
        except ImportError:
            tomllib = None

        cat = aib_catalog.load_catalog()
        with tempfile.TemporaryDirectory() as tmp:
            app_dir = Path(tmp) / "AllPacks"
            res = aib_scaffold.scaffold_project(
                app_name="AllPacks",
                package_name="com.indie.allpacks",
                out_dir=app_dir,
                bootstrap_wrapper=False,
                packs=list(cat["presets"].keys()),
                libs=["okhttp5", "retrofit3", "amplituda", "qrose", "turbine", "compottie", "timber", "rebugger"],
            )
            self.assertTrue(res["ok"])
            toml_text = (app_dir / "gradle/libs.versions.toml").read_text(encoding="utf-8")
            if tomllib is not None:
                parsed = tomllib.loads(toml_text)
                for alias in ("okhttp", "retrofit", "amplituda", "qrose", "turbine", "compottie", "timber", "rebugger"):
                    self.assertIn(alias, parsed["versions"], f"Missing [versions].{alias}")
                    self.assertIn(alias, parsed["libraries"], f"Missing [libraries].{alias}")
                for pl in ("ksp", "kotlin-serialization", "sqldelight", "roborazzi"):
                    self.assertIn(pl, parsed["plugins"], f"Missing [plugins].{pl}")
            root_gradle_txt = (app_dir / "build.gradle.kts").read_text(encoding="utf-8")
            self.assertIn("alias(libs.plugins.ksp) apply false", root_gradle_txt)
            gradle_txt = (app_dir / "app/build.gradle.kts").read_text(encoding="utf-8")
            for alias in ("okhttp", "retrofit", "turbine", "timber"):
                self.assertIn(f"libs.{alias}", gradle_txt)
            self.assertIn("alias(libs.plugins.ksp)", gradle_txt)
            self.assertIn("ksp(libs.androidx.room.compiler)", gradle_txt)

            # Re-install must NOT overwrite user-edited AgslShaders.kt
            agsl = app_dir / "app/src/main/java/com/indie/allpacks/ui/fx/AgslShaders.kt"
            agsl.write_text("// custom user shader\n", encoding="utf-8")
            aib_catalog.install_into_project(app_dir, packs=["ui_delight"], write_starters=True)
            self.assertEqual(agsl.read_text(encoding="utf-8"), "// custom user shader\n")

    def test_recommender_word_boundaries_for_short_ascii(self):
        rec = aib_catalog.recommend_for_prompt("build a simple offline plain daily tracker")
        pack_ids = {p["id"] for p in rec["recommended_packs"]}
        # 'build' must NOT trigger 'ui', 'plain'/'daily' must NOT trigger 'ai'
        self.assertNotIn("ui_delight", pack_ids)
        self.assertNotIn("ai_chat", pack_ids)
        self.assertIn("data_pro", pack_ids)

    def test_vm_avd_create_default_image_tag_and_serial_default(self):
        from unittest import mock
        import aib_vm

        with mock.patch.object(aib_vm, "avd_create", return_value={"ok": True}) as m_create:
            aib_vm.dispatch("avd_create", {"name": "MyAvd", "api_level": 35})
            self.assertEqual(m_create.call_args.kwargs["tag"], "google_apis")
        with mock.patch.object(aib_vm, "snapshot_action", return_value={"ok": True}) as m_snap:
            aib_vm.dispatch("snapshot_list", {})
            self.assertEqual(m_snap.call_args.args, ("list", "emulator-5554", "aibridge_snap"))
        with self.assertRaises(ValueError):
            aib_vm.avd_create("bad;name")

    def test_mcp_error_resilience_protocol_and_injection_guards(self):
        p = subprocess.Popen(
            [sys.executable, str(ROOT / "host" / "aibridge_mcp.py")],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        assert p.stdin is not None and p.stdout is not None
        p.stdin.write("{not valid json\n")
        p.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}) + "\n")
        p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 2, "method": "unknown/method"}) + "\n")
        p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "aib_app_launch", "arguments": {"package_name": "com.a.b;id"}}}) + "\n")
        p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "aib_perf_probe", "arguments": {"package_name": "com.a.b && id"}}}) + "\n")
        p.stdin.close()
        msgs = [json.loads(ln) for ln in p.stdout if ln.strip()]
        p.stdout.close()
        p.wait(timeout=10)

        self.assertEqual(msgs[0]["error"]["code"], -32700)
        self.assertEqual(msgs[1], {"jsonrpc": "2.0", "id": 1, "result": {}})
        self.assertEqual(msgs[2]["error"]["code"], -32601)
        self.assertTrue(msgs[3]["result"]["isError"])
        self.assertIn("Invalid Android package_name", msgs[3]["result"]["content"][0]["text"])
        self.assertTrue(msgs[4]["result"]["isError"])

    def test_mux_json_codec_and_allowlist(self):
        import socket
        import threading
        import aibridge_muxd

        sample = {"b": b"\x00\x01\xff", "t": ({"k": "v"}, b"px")}
        self.assertEqual(aibridge_client.mux_decode_value(aibridge_client.mux_encode_value(sample)), sample)

        class _FakeCli:
            def get_edition(self):
                return "Lite"
            def secret_method(self):
                return "PWNED"
            def close(self):
                pass

        s_srv, s_cli = socket.socketpair()
        srv = aibridge_muxd.MuxServer(sock_path="/tmp/unused", client=_FakeCli())
        t = threading.Thread(target=srv.handle_client, args=(s_srv,), daemon=True)
        t.start()
        try:
            aibridge_muxd.send_msg(s_cli, {"cmd": "get_edition"})
            self.assertEqual(aibridge_muxd.recv_msg(s_cli), {"ok": True, "res": "Lite"})
            aibridge_muxd.send_msg(s_cli, {"cmd": "secret_method"})
            bad = aibridge_muxd.recv_msg(s_cli)
            self.assertFalse(bad["ok"])
            self.assertIn("Disallowed", bad["err"])
            aibridge_muxd.send_msg(s_cli, {"cmd": "__class__"})
            self.assertFalse(aibridge_muxd.recv_msg(s_cli)["ok"])
        finally:
            s_cli.close()
            t.join(timeout=2)

    def test_scaffold_escaping_and_overwrite_guard(self):
        import xml.etree.ElementTree as ET

        with tempfile.TemporaryDirectory() as tmp:
            app_dir = Path(tmp) / "Special"
            aib_scaffold.scaffold_project(
                app_name='Ben\'s & "Co" $App',
                package_name="com.indie.special",
                out_dir=app_dir,
                bootstrap_wrapper=False,
            )
            ET.fromstring((app_dir / "app/src/main/res/values/strings.xml").read_text(encoding="utf-8"))
            ma = (app_dir / "app/src/main/java/com/indie/special/MainActivity.kt").read_text(encoding="utf-8")
            self.assertIn(r'\"Co\"', ma)
            self.assertIn(r'\$App', ma)
            with self.assertRaises(FileExistsError):
                aib_scaffold.scaffold_project("Special", "com.indie.special", app_dir, bootstrap_wrapper=False)

    def test_auditor_balanced_parens_agp9_alias_and_comments(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty = Path(tmp) / "empty"
            empty.mkdir()
            (empty / ".gitignore").write_text("*.jks\n", encoding="utf-8")
            e_ids = {f["id"] for f in aib_security_audit.audit_project(empty)["findings"]}
            self.assertIn("PROJ-00-NOT-ANDROID", e_ids)

            app_dir = Path(tmp) / "EdgeApp"
            aib_scaffold.scaffold_project("EdgeApp", "com.indie.edge", app_dir, profile_name="agp9_gradle9", bootstrap_wrapper=False)
            kt = app_dir / "app/src/main/java/com/indie/edge/Edge.kt"
            kt.write_text(
                """package com.indie.edge
// comment mentioning GlobalScope.launch { } and MediaPlayer().release()
data class ScreenUiState(val items: List<String> = emptyList(), var dirty: Boolean = false)
fun play(c: android.content.Context) { val mp = android.media.MediaPlayer.create(c, 1) }
fun btn() { IconButton(onClick = { viewModel.refresh() }) { Icon(x, contentDescription = null) } }
class BadTm { fun checkServerTrusted(c: Any, a: String) { } }
fun ok(s: String) { val msg = "Hello!!!!!!!!" }
""",
                encoding="utf-8",
            )
            toml = app_dir / "gradle/libs.versions.toml"
            toml.write_text(toml.read_text(encoding="utf-8") + 'kotlin-android = { id = "org.jetbrains.kotlin.android", version.ref = "kotlin" }\n', encoding="utf-8")
            ag = app_dir / "app/build.gradle.kts"
            ag.write_text(ag.read_text(encoding="utf-8").replace("plugins {\n", "plugins {\n    alias(libs.plugins.kotlin.android)\n", 1), encoding="utf-8")
            ids = {f["id"] for f in aib_security_audit.audit_project(app_dir)["findings"]}
            for expected in ("PERF-21-MUTABLE-UI-STATE", "AUDIO-22-MEDIA-LEAK", "UX-23-ACCESSIBILITY-ICON", "SEC-06-SSL-BYPASS", "PITFALL-12-AGP9-KOTLIN"):
                self.assertIn(expected, ids, ids)
            self.assertNotIn("LIFECYCLE-13-GLOBALSCOPE", ids)
            self.assertNotIn("LIFECYCLE-13-FORCE-UNWRAP", ids)

    def test_assets_atomic_failure_and_agsl_premultiplied(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "no_gradle"
            bad.mkdir()
            res = aib_assets.generate_into_project(bad, include_sfx=True, include_shaders=True)
            self.assertFalse(res["ok"])
            self.assertFalse((bad / "app/src/main/res/raw").exists())
        src = aib_assets.render_agsl_shaders_kt("com.example.demo")
        self.assertIn("half4(a, a, a, a)", src)
        self.assertIn("ringColor.rgb * a, a", src)
        self.assertIn("rememberShaderTimeState", src)
        self.assertIn("rememberRuntimeShaderBrush", src)

    def test_doctor_semver_sort_and_safe_tar(self):
        import io
        import tarfile
        import aib_doctor

        names = [
            "OpenJDK21U-jdk_x64_linux_hotspot_21.0.9_10.tar.gz",
            "OpenJDK21U-jdk_x64_linux_hotspot_21.0.10_7.tar.gz",
            "OpenJDK21U-jdk_x64_linux_hotspot_21.0.2_13.tar.gz",
        ]
        self.assertEqual(sorted(names, key=aib_doctor._semver_sort_key)[-1], names[1])
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tf:
            info = tarfile.TarInfo(name="../evil.txt")
            data = b"nope"
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
        buf.seek(0)
        with tempfile.TemporaryDirectory() as tmp, tarfile.open(fileobj=buf, mode="r:gz") as tf:
            with self.assertRaises(Exception):
                aib_doctor._safe_extract_tar(tf, tmp)

    def test_perf_probe_no_false_positive_and_subthreshold_diff(self):
        from unittest import mock

        fake_proc = mock.Mock(returncode=1, stdout="error: no devices/emulators found")
        with mock.patch("subprocess.run", return_value=fake_proc):
            r = aib_perf.run_perf_probe("com.example.app")
            self.assertFalse(r["ok"])

        with tempfile.TemporaryDirectory() as tmp:
            p1, p2 = Path(tmp) / "a.ppm", Path(tmp) / "b.ppm"
            _write_test_ppm(p1, 16, 16, (100, 100, 100))
            _write_test_ppm(p2, 16, 16, (102, 100, 100))
            d = aib_perf.compute_ui_diff(p1, p2, threshold=12)
            self.assertFalse(d["identical"])
            self.assertTrue(d["within_threshold"])

    def test_cli_entrypoint_and_device_parser(self):
        import contextlib
        import io
        from unittest import mock
        from aibridge import cli as aib_cli

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = aib_cli.main(["--version"])
        self.assertEqual(rc, 0)
        self.assertEqual(buf.getvalue().strip(), "aibridge 3.5.0")

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = aib_cli.main(["--help"])
        self.assertEqual(rc, 0)
        self.assertIn("Fast Inner Loop & QA Commands", buf.getvalue())

        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(aib_cli.main(["unknown-cmd-xyz"]), 2)
            self.assertEqual(aib_cli.main(["pair", "192.168.1.50:41234", "123"]), 2)

        sample = (
            "List of devices attached\n"
            "emulator-5554          device product:sdk_gphone64_arm64 model:sdk_gphone64_arm64 transport_id:1\n"
            "ABC123                 unauthorized model:2304FPN6DC transport_id:2\n"
        )
        with mock.patch.object(aib_cli, "find_adb", return_value="/usr/bin/adb"), \
             mock.patch.object(aib_cli.subprocess, "run", return_value=mock.Mock(returncode=0, stdout=sample)):
            res = aib_cli.list_connected_devices()
        self.assertTrue(res["ok"])
        self.assertEqual(res["count"], 2)
        self.assertEqual(res["ready_count"], 1)
        self.assertEqual(res["devices"][0]["inferred_edition"], "Virtual")
        self.assertEqual(res["devices"][1]["inferred_edition"], "Lite")
        self.assertEqual(res["devices"][1]["state"], "unauthorized")

    def test_mcp_profiles_annotations_and_new_dev_tools(self):
        import base64
        from unittest import mock
        from aibridge._common import rgb24_to_png

        self.assertEqual(len(aibridge_mcp.tools_for_profile("studio")), 23)
        self.assertEqual(len(aibridge_mcp.tools_for_profile("lite")), 30)
        self.assertEqual(len(aibridge_mcp.tools_for_profile("root")), 38)
        self.assertEqual(len(aibridge_mcp.tools_for_profile("kernel")), 43)
        self.assertEqual(len(aibridge_mcp.tools_for_profile("all")), 43)
        for tool in aibridge_mcp.TOOLS:
            ann = tool.get("annotations", {})
            for key in ("readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint"):
                self.assertIn(key, ann, f"Missing annotation {key} on {tool['name']}")

        p = subprocess.Popen(
            [sys.executable, str(ROOT / "host" / "aibridge_mcp.py"), "--profile", "studio"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        assert p.stdin is not None and p.stdout is not None
        p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}) + "\n")
        p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "aib_mem_patch", "arguments": {"pid": 1, "addr": "0x0", "hex_bytes": "00"}}}) + "\n")
        p.stdin.close()
        msgs = [json.loads(ln) for ln in p.stdout if ln.strip()]
        p.stdout.close()
        p.wait(timeout=10)
        self.assertEqual(len(msgs[0]["result"]["tools"]), 23)
        self.assertTrue(msgs[1]["result"]["isError"])
        self.assertIn("disabled under MCP profile", msgs[1]["result"]["content"][0]["text"])

        with self.assertRaises(ValueError):
            aibridge_mcp.handle_dev_tool("aib_input_text", {"text": "你好"})
        with self.assertRaises(ValueError):
            aibridge_mcp.handle_dev_tool("aib_input_text", {"text": "hi\nbye"})
        with mock.patch.object(aibridge_mcp, "_adb_base", return_value=["adb"]), \
             mock.patch.object(aibridge_mcp.subprocess, "run", return_value=mock.Mock(returncode=0, stdout="")) as m_run:
            t_res = aibridge_mcp.handle_dev_tool("aib_input_text", {"text": "hello 100%"})
            self.assertTrue(t_res["ok"])
            shell_arg = m_run.call_args.args[0][-1]
            self.assertIn("hello%s100%", shell_arg)
            self.assertNotIn("%%", shell_arg)

        with self.assertRaises(ValueError):
            aibridge_mcp.handle_dev_tool("aib_keyevent", {"key": "INVALID_KEY"})
        with mock.patch.object(aibridge_mcp, "_adb_base", return_value=["adb"]), \
             mock.patch.object(aibridge_mcp.subprocess, "run", return_value=mock.Mock(returncode=0, stdout="")):
            k_res = aibridge_mcp.handle_dev_tool("aib_keyevent", {"key": "back"})
            self.assertTrue(k_res["ok"])
            self.assertEqual(k_res["key"], "KEYCODE_BACK")

        with self.assertRaises(ValueError):
            aibridge_mcp.handle_dev_tool("aib_open_url", {"url": "javascript:alert(1)"})
        with self.assertRaises(ValueError):
            aibridge_mcp.handle_dev_tool("aib_open_url", {"url": "https://example.com bad"})
        with mock.patch.object(aibridge_mcp, "_adb_base", return_value=["adb"]), \
             mock.patch.object(aibridge_mcp.subprocess, "run", return_value=mock.Mock(returncode=0, stdout="Starting: Intent")):
            u_res = aibridge_mcp.handle_dev_tool("aib_open_url", {"url": "myapp://home"})
            self.assertTrue(u_res["ok"])

        png = rgb24_to_png(bytes([255, 0, 0] * 4), 2, 2)
        with mock.patch.object(aibridge_mcp, "_adb_base", return_value=["adb"]), \
             mock.patch.object(aibridge_mcp.subprocess, "run", return_value=mock.Mock(returncode=0, stdout=png, stderr=b"")):
            s_res = aibridge_mcp.handle_dev_tool("aib_screenshot", {"full_res": True, "return_image": True})
            self.assertTrue(s_res["ok"])
            self.assertEqual((s_res["width"], s_res["height"]), (2, 2))
            img_part = s_res["_mcp_content"][0]
            self.assertEqual(img_part["type"], "image")
            self.assertEqual(img_part["mimeType"], "image/png")
            self.assertEqual(base64.b64decode(img_part["data"]), png)

        with tempfile.TemporaryDirectory() as tmp:
            tr_dir = Path(tmp) / "app/build/test-results/testDebugUnitTest"
            tr_dir.mkdir(parents=True)
            (tr_dir / "TEST-Sample.xml").write_text(
                '<testsuite><testcase classname="c" name="t1"><failure message="boom"/></testcase>'
                '<testcase classname="c" name="t2"><error message="crash"/></testcase></testsuite>',
                encoding="utf-8",
            )
            with mock.patch.object(aibridge_mcp.shutil, "which", return_value="gradle"), \
                 mock.patch.object(aibridge_mcp.subprocess, "run", return_value=mock.Mock(returncode=1, stdout="FAILURE: Build failed")):
                g_res = aibridge_mcp.handle_dev_tool("aib_gradle_build", {"project_dir": tmp, "task": "testDebugUnitTest"})
            self.assertFalse(g_res["ok"])
            self.assertEqual([f["name"] for f in g_res["failed_tests"]], ["t1", "t2"])

    def test_vm_cross_platform_abi_and_redroid_guard(self):
        from unittest import mock
        import aib_vm

        with mock.patch.object(aib_vm.platform, "machine", return_value="arm64"):
            self.assertEqual(aib_vm.default_avd_abi(), "arm64-v8a")
        with mock.patch.object(aib_vm.platform, "machine", return_value="x86_64"):
            self.assertEqual(aib_vm.default_avd_abi(), "x86_64")
        with mock.patch.object(aib_vm.platform, "system", return_value="Darwin"):
            r = aib_vm.redroid_start()
            self.assertFalse(r["ok"])
            self.assertIn("Linux", r["error"])

    def test_scaffold_icons_signing_and_100_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            app_dir = Path(tmp) / "IconApp"
            res = aib_scaffold.scaffold_project("IconApp", "com.indie.iconapp", app_dir, bootstrap_wrapper=False)
            self.assertTrue(res["ok"])
            for rel in (
                "app/src/main/res/drawable/ic_launcher_background.xml",
                "app/src/main/res/drawable/ic_launcher_foreground.xml",
                "app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml",
                "app/src/main/res/mipmap-anydpi-v26/ic_launcher_round.xml",
                "app/src/main/res/mipmap-xhdpi/ic_launcher.png",
                "app/src/main/res/mipmap-xhdpi/ic_launcher_round.png",
                "keystore.properties.example",
            ):
                self.assertTrue((app_dir / rel).is_file(), f"Missing {rel}")
            self.assertTrue((app_dir / "app/src/main/res/mipmap-xhdpi/ic_launcher.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))
            mf = (app_dir / "app/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
            self.assertIn('android:icon="@mipmap/ic_launcher"', mf)
            self.assertIn("android.intent.category.LAUNCHER", mf)
            self.assertNotIn("CATEGORY_LAUNCHER", mf)
            bg = (app_dir / "app/build.gradle.kts").read_text(encoding="utf-8")
            self.assertIn("signingConfigs", bg)
            self.assertIn("AIB_KEYSTORE_FILE", bg)
            audit = aib_security_audit.audit_project(app_dir)
            self.assertEqual(audit["score"], 100, audit["findings"])

    def test_catalog_composeapp_module_notes_and_probe_urls(self):
        with tempfile.TemporaryDirectory() as tmp:
            kmp_dir = Path(tmp) / "KmpDemo"
            (kmp_dir / "gradle").mkdir(parents=True)
            (kmp_dir / "gradle/libs.versions.toml").write_text('[versions]\nkotlin = "2.2.10"\n\n[libraries]\n\n[plugins]\n', encoding="utf-8")
            (kmp_dir / "build.gradle.kts").write_text("plugins {\n}\n", encoding="utf-8")
            (kmp_dir / "composeApp").mkdir()
            (kmp_dir / "composeApp/build.gradle.kts").write_text("plugins {\n}\n\ndependencies {\n}\n", encoding="utf-8")
            res = aib_catalog.install_into_project(kmp_dir, libs=["kotlinx_serialization", "oboe", "camerax_compose"], write_starters=False)
            self.assertTrue(res["ok"], res)
            self.assertEqual(res["module"], "composeApp")
            self.assertEqual(res["added_toml_plugins"], 1)
            self.assertEqual(res["added_module_plugins"], 1)
            self.assertGreaterEqual(res["added_gradle_dependencies"], 3)
            self.assertIn("alias(libs.plugins.kotlin.serialization)", (kmp_dir / "composeApp/build.gradle.kts").read_text(encoding="utf-8"))
            self.assertIn("alias(libs.plugins.kotlin.serialization) apply false", (kmp_dir / "build.gradle.kts").read_text(encoding="utf-8"))
            self.assertTrue(any("oboe:" in n for n in res["setup_notes"]))
            self.assertTrue(any("camerax_compose:" in n for n in res["setup_notes"]))

        self.assertEqual(
            aib_catalog._artifact_probe_url("google", {"group": "androidx.room", "name": "room-ktx", "version": "2.8.5"}),
            "https://dl.google.com/dl/android/maven2/androidx/room/room-ktx/2.8.5/room-ktx-2.8.5.pom",
        )
        self.assertEqual(
            aib_catalog._artifact_probe_url("mavenCentral", {"group": "com.squareup.okhttp3", "name": "okhttp", "version": "5.0.0"}),
            "https://repo1.maven.org/maven2/com/squareup/okhttp3/okhttp/5.0.0/okhttp-5.0.0.pom",
        )
        self.assertEqual(
            aib_catalog._artifact_probe_url("jitpack", {"group": "com.github.foo", "name": "bar", "version": "1.0"}),
            "https://jitpack.io/com/github/foo/bar/1.0/bar-1.0.pom",
        )
        self.assertEqual(
            aib_catalog._artifact_probe_url("pub.dev", {"group": "pub.dev", "name": "dio", "version": "^5.11.1"}),
            "https://pub.dev/api/packages/dio",
        )
        self.assertEqual(
            aib_catalog._artifact_probe_url("google", {"group": "androidx.compose.ui", "name": "ui", "version": ""}),
            "",
        )

    def test_speedup_analyzer_and_safe_apply(self):
        import aib_speedup

        with tempfile.TemporaryDirectory() as tmp:
            pdir = Path(tmp) / "SlowApp"
            (pdir / "app").mkdir(parents=True)
            (pdir / "settings.gradle.kts").write_text('rootProject.name = "Compose + M3"\n', encoding="utf-8")
            (pdir / "gradle.properties").write_text("android.enableJetifier=true\nkotlin.incremental=false\n", encoding="utf-8")
            (pdir / "app/build.gradle.kts").write_text(
                'plugins { id("org.jetbrains.kotlin.kapt") }\ndependencies { kapt("a:b:1.+") }\n',
                encoding="utf-8",
            )
            rep = aib_speedup.analyze_project(pdir)
            self.assertTrue(rep["ok"])
            self.assertLess(rep["score"], 50)
            by_id = {c["id"]: c for c in rep["checks"]}
            self.assertEqual(by_id["AGP-JETIFIER"]["status"], "warn")
            self.assertEqual(by_id["KOTLIN-KAPT"]["status"], "warn")
            self.assertEqual(by_id["DYNAMIC-VERSIONS"]["status"], "warn")
            self.assertTrue(by_id["GRADLE-CONFIG-CACHE"]["auto_fixable"])

            applied = aib_speedup.apply_safe_fixes(pdir)
            self.assertTrue(applied["ok"])
            self.assertGreater(applied["after_score"], applied["before_score"])
            gp = (pdir / "gradle.properties").read_text(encoding="utf-8")
            self.assertIn("org.gradle.configuration-cache=true", gp)
            self.assertIn("org.gradle.configuration-cache.problems=warn", gp)
            self.assertIn("kotlin.incremental=true", gp)
            # Manual items are never silently deleted
            self.assertIn("android.enableJetifier=true", gp)
            self.assertIn("kapt(", (pdir / "app/build.gradle.kts").read_text(encoding="utf-8"))

            # Ensure plain prose "Compose + M3" does NOT trigger DYNAMIC-VERSIONS
            (pdir / "app/build.gradle.kts").write_text('val label = "Compose + M3"\n', encoding="utf-8")
            rep2 = aib_speedup.analyze_project(pdir)
            self.assertEqual({c["id"]: c for c in rep2["checks"]}["DYNAMIC-VERSIONS"]["status"], "ok")

            # Newly scaffolded project should have zero auto-fixable gradle.properties gaps
            new_app = Path(tmp) / "FreshApp"
            aib_scaffold.scaffold_project("FreshApp", "com.indie.fresh", new_app, bootstrap_wrapper=False)
            fresh_rep = aib_speedup.analyze_project(new_app)
            self.assertEqual(fresh_rep["auto_fixable_count"], 0, fresh_rep["checks"])

    def test_aib_run_and_apk_install_unrooted_flows(self):
        from unittest import mock
        from aibridge._common import rgb24_to_png

        png = rgb24_to_png(bytes([0, 128, 255] * 4), 2, 2)
        with tempfile.TemporaryDirectory() as tmp:
            apk = Path(tmp) / "app-debug.apk"
            apk.write_bytes(b"PK\x03\x04")

            # 1. aib_apk_install retries without --fastdeploy and surfaces OEM hint on USER_RESTRICTED
            calls = []
            def fake_install_run(cmd, **kw):
                calls.append(cmd)
                if "--fastdeploy" in cmd:
                    return mock.Mock(returncode=1, stdout="adb: unknown option --fastdeploy")
                return mock.Mock(returncode=0, stdout="Success")

            with mock.patch.object(aibridge_mcp, "_adb_base", return_value=["adb"]), \
                 mock.patch.object(aibridge_mcp.subprocess, "run", side_effect=fake_install_run), \
                 mock.patch.object(aibridge_mcp, "_inspect_apk_metadata", return_value={"package_name": "com.indie.demo"}):
                ir = aibridge_mcp.handle_dev_tool("aib_apk_install", {"apk_path": str(apk)})
            self.assertTrue(ir["ok"])
            self.assertFalse(ir["fast_deploy_used"])
            self.assertEqual(len(calls), 2)

            with mock.patch.object(aibridge_mcp, "_adb_base", return_value=["adb"]), \
                 mock.patch.object(aibridge_mcp, "_get_device_prop", return_value="Xiaomi"), \
                 mock.patch.object(aibridge_mcp.subprocess, "run", return_value=mock.Mock(returncode=1, stdout="Failure [INSTALL_FAILED_USER_RESTRICTED: Install canceled by user]")), \
                 mock.patch.object(aibridge_mcp, "_inspect_apk_metadata", return_value={"package_name": "com.indie.demo"}):
                bad_ir = aibridge_mcp.handle_dev_tool("aib_apk_install", {"apk_path": str(apk)})
            self.assertFalse(bad_ir["ok"])
            self.assertIn("Install via USB", bad_ir["hint"])

            # 2. aib_run passes detected ABI, deep_link, and returns inline screenshot
            seen_build_args = {}
            orig_handle = aibridge_mcp.handle_dev_tool
            def dispatch_stub(name, args):
                if name == "aib_run":
                    return orig_handle(name, args)
                if name == "aib_gradle_build":
                    seen_build_args.update(args)
                    return {"ok": True, "elapsed_ms": 120.0, "apks": [{"path": str(apk), "size_bytes": 4, "mtime": 1.0}], "errors": [], "failed_tests": [], "error_signature": ""}
                if name == "aib_apk_install":
                    return {"ok": True, "package_name": "com.indie.demo", "launchable_activity": ".MainActivity"}
                if name == "aib_open_url":
                    return {"ok": True, "url": args["url"], "output": "Starting"}
                if name == "aib_logcat_tail":
                    return {"ok": True, "has_crash": False, "has_anr": False, "lines": []}
                if name == "aib_screenshot":
                    return {"ok": True, "width": 2, "height": 2, "_mcp_content": [{"type": "image", "data": "AA==", "mimeType": "image/png"}]}
                raise AssertionError(f"Unexpected call {name}")

            with mock.patch.object(aibridge_mcp, "handle_dev_tool", side_effect=dispatch_stub), \
                 mock.patch.object(aibridge_mcp, "_get_device_prop", return_value="arm64-v8a"), \
                 mock.patch.object(aibridge_mcp, "_adb_base", return_value=["adb"]), \
                 mock.patch.object(aibridge_mcp.subprocess, "run", return_value=mock.Mock(returncode=0, stdout="4321")):
                rr = orig_handle("aib_run", {"project_dir": tmp, "deep_link": "myapp://settings", "wait_ms": 0})
            self.assertTrue(rr["ok"], rr)
            self.assertEqual(rr["abi_used"], "arm64-v8a")
            self.assertIn("-Pandroid.injected.build.abi=arm64-v8a", seen_build_args["extra_args"])
            self.assertEqual(rr["pid"], 4321)
            self.assertEqual(rr["_mcp_content"][0]["type"], "image")

            # 3. aib_screenshot(full_res=False) falls back to adb screencap when agent fails
            with mock.patch.object(aibridge_mcp, "AIBridgeClient", side_effect=ConnectionError("no agent")), \
                 mock.patch.object(aibridge_mcp, "_adb_base", return_value=["adb"]), \
                 mock.patch.object(aibridge_mcp.subprocess, "run", return_value=mock.Mock(returncode=0, stdout=png, stderr=b"")):
                sr = orig_handle("aib_screenshot", {"full_res": False, "return_image": False})
            self.assertTrue(sr["ok"])
            self.assertEqual(sr["source"], "adb_screencap_png")

    def test_unrooted_diagnostics_reverse_and_oem_touch_hint(self):
        import contextlib
        import io
        from unittest import mock
        from aibridge import cli as aib_cli

        # Pure-ADB _adb_input_action surfaces Xiaomi OEM toggle hint on SecurityException
        with mock.patch.object(aibridge_mcp, "_adb_base", return_value=["adb"]), \
             mock.patch.object(aibridge_mcp, "_get_device_prop", return_value="Xiaomi"), \
             mock.patch.object(aibridge_mcp.subprocess, "run", return_value=mock.Mock(returncode=1, stdout="java.lang.SecurityException: Injecting input events requires INJECT_EVENTS")):
            with self.assertRaises(PermissionError) as ctx:
                aibridge_mcp._adb_input_action("aib_tap", {"x": 100, "y": 200})
            self.assertIn("USB debugging (Security settings)", str(ctx.exception))

        # devices --diagnose parses mDNS wireless services, unauthorized/offline/no-permissions, and OEM hints
        def fake_adb(cmd, **kw):
            if cmd[1:] == ["devices", "-l"]:
                return mock.Mock(returncode=0, stdout=(
                    "List of devices attached\n"
                    "PHY1 device model:2304FPN6DC\n"
                    "UNAUTH unauthorized\n"
                    "NOPERM no permissions (user in plugdev)\n"
                ))
            if cmd[1:3] == ["-s", "PHY1"] and cmd[3] == "shell":
                return mock.Mock(returncode=0, stdout="M=OPPO\nB=OPPO\nD=CPH\nR=15\nS=35\nA=arm64-v8a\nQ=0\nU=0\nPhysical size: 1080x2400\n")
            if cmd[1:] == ["mdns", "services"]:
                return mock.Mock(returncode=0, stdout="List of discovered mdns services\nadb-123\t_adb-tls-pairing._tcp\t192.168.1.20:41234\n")
            return mock.Mock(returncode=0, stdout="")

        with mock.patch.object(aib_cli, "find_adb", return_value="/usr/bin/adb"), \
             mock.patch.object(aib_cli.subprocess, "run", side_effect=fake_adb):
            diag = aib_cli.list_connected_devices(diagnose=True)
        self.assertTrue(diag["ok"])
        self.assertEqual(diag["devices"][0]["abi"], "arm64-v8a")
        self.assertIn("Disable permission monitoring", diag["devices"][0]["oem_touch_hint"])
        self.assertIn("Allow USB debugging", diag["devices"][1]["fix"])
        self.assertEqual(diag["devices"][2]["state"], "no permissions")
        self.assertIn("udev", diag["devices"][2]["fix"])
        self.assertEqual(diag["mdns_wireless_services"][0]["kind"], "pairing")

        # aibridge reverse validation & happy path
        with mock.patch.object(aib_cli, "adb_base", return_value=["adb"]), \
             mock.patch.object(aib_cli.subprocess, "run", return_value=mock.Mock(returncode=0, stdout="")) as m_rev:
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(aib_cli.main(["reverse", "99999"]), 2)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(aib_cli.main(["reverse", "8080", "3000"]), 0)
            self.assertEqual(m_rev.call_args.args[0], ["adb", "reverse", "tcp:3000", "tcp:8080"])

        # AIBridgeClient wireless connect error includes `aibridge pair` guidance
        with mock.patch.object(aibridge_client, "adb_base", return_value=["adb"]), \
             mock.patch.object(aibridge_client.subprocess, "run", return_value=mock.Mock(returncode=0, stdout="failed to connect to 192.168.1.9:37891")):
            with self.assertRaises(ConnectionError) as wctx:
                aibridge_client.AIBridgeClient(wireless="192.168.1.9:37891")
            self.assertIn("aibridge pair", str(wctx.exception))

    def test_v35_axml_flags_and_emulator_abi_bloat(self):
        # Build minimal synthetic binary AXML with UTF-8 string pool + resource map + <application>
        def _utf8_str(s: str) -> bytes:
            enc = s.encode("utf-8")
            return bytes([len(s), len(enc)]) + enc + b"\x00"

        def _make_axml(test_only: bool, debuggable: bool) -> bytes:
            strs = ["testOnly", "debuggable", "application"]
            encoded = [_utf8_str(s) for s in strs]
            offsets = []
            cur = 0
            for e in encoded:
                offsets.append(cur)
                cur += len(e)
            pool_data = b"".join(encoded)
            while len(pool_data) % 4 != 0:
                pool_data += b"\x00"
            offsets_bytes = b"".join(struct.pack("<I", o) for o in offsets)
            strings_start = 28 + len(offsets_bytes)
            sp_size = strings_start + len(pool_data)
            sp_chunk = struct.pack("<HHIIIIII", 0x0001, 28, sp_size, len(strs), 0, 0x100, strings_start, 0) + offsets_bytes + pool_data

            res_map_ids = [0x01010272, 0x0101000F]
            rm_size = 8 + 4 * len(res_map_ids)
            rm_chunk = struct.pack("<HHI", 0x0180, 8, rm_size) + b"".join(struct.pack("<I", x) for x in res_map_ids)

            attrs = (
                struct.pack("<iiiHBBI", -1, 0, -1, 8, 0, 0x12, 0xFFFFFFFF if test_only else 0)
                + struct.pack("<iiiHBBI", -1, 1, -1, 8, 0, 0x12, 0xFFFFFFFF if debuggable else 0)
            )
            elem_body = struct.pack("<iiHHHHHH", -1, 2, 20, 20, 2, 0, 0, 0) + attrs
            # RES_XML_START_ELEMENT_TYPE header is 16 bytes (type, hdrSize, chunkSize, line, comment)
            elem_chunk = struct.pack("<HHIII", 0x0102, 16, 16 + len(elem_body), 1, 0xFFFFFFFF) + elem_body
            total = 8 + len(sp_chunk) + len(rm_chunk) + len(elem_chunk)
            return struct.pack("<HHI", 0x0003, 8, total) + sp_chunk + rm_chunk + elem_chunk

        flags_to = aib_apk_check.inspect_manifest_flags(_make_axml(True, True))
        self.assertTrue(flags_to["parsed"])
        self.assertTrue(flags_to["test_only"])
        self.assertTrue(flags_to["debuggable"])

        flags_ok = aib_apk_check.inspect_manifest_flags(_make_axml(False, False))
        self.assertFalse(flags_ok["test_only"])
        self.assertFalse(flags_ok["debuggable"])

        with tempfile.TemporaryDirectory() as tmp:
            apk = Path(tmp) / "mixed.apk"
            with zipfile.ZipFile(apk, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("AndroidManifest.xml", _make_axml(True, True))
                zf.writestr("lib/arm64-v8a/liba.so", _make_elf64(16384))
                zf.writestr("lib/x86_64/liba.so", _make_elf64(16384) + b"\x00" * 1024)
            rep = aib_apk_check.audit_apk(apk)
            self.assertTrue(rep["test_only"])
            self.assertTrue(rep["debuggable"])
            self.assertFalse(rep["sideloadable"])
            self.assertEqual(rep["abis"], ["arm64-v8a", "x86_64"])
            ids = {f["id"] for f in rep["findings"]}
            self.assertIn("APK-05-TEST-ONLY", ids)
            self.assertIn("APK-06-EMULATOR-ABI-BLOAT", ids)

    def test_v35_doctor_native_jni_and_scaffold_rust_jni(self):
        from unittest import mock
        import aib_doctor

        with tempfile.TemporaryDirectory() as tmp:
            sdk = Path(tmp) / "sdk"
            (sdk / "ndk" / "29.0.14206865" / "toolchains" / "llvm" / "prebuilt").mkdir(parents=True)
            with mock.patch.dict(os.environ, {"ANDROID_NDK_HOME": "", "ANDROID_NDK_ROOT": "", "NDK_HOME": ""}, clear=False), \
                 mock.patch.object(aib_doctor.shutil, "which", side_effect=lambda x: f"/usr/bin/{x}"), \
                 mock.patch.object(aib_doctor, "_run", return_value=(0, "aarch64-linux-android\nx86_64-unknown-linux-gnu")):
                jni_ok = aib_doctor.detect_native_jni_toolchains(str(sdk))
            self.assertEqual(jni_ok["status"], "ok")
            self.assertTrue(jni_ok["has_aarch64_android"])
            self.assertEqual(jni_ok["ndk_version"], "29.0.14206865")

            with mock.patch.dict(os.environ, {"ANDROID_NDK_HOME": "", "ANDROID_NDK_ROOT": "", "NDK_HOME": ""}, clear=False), \
                 mock.patch.object(aib_doctor.shutil, "which", return_value=None):
                jni_missing = aib_doctor.detect_native_jni_toolchains(str(Path(tmp) / "empty-sdk"))
            self.assertEqual(jni_missing["status"], "info")
            self.assertFalse(jni_missing["ready"])
            self.assertTrue(jni_missing["recommended_cmds"])

            # Scaffold with_rust_jni=True must still score 100/100 on security audit
            app_dir = Path(tmp) / "RustApp"
            res = aib_scaffold.scaffold_project(
                app_name="RustApp",
                package_name="com.indie.rustapp",
                out_dir=app_dir,
                bootstrap_wrapper=False,
                with_rust_jni=True,
            )
            self.assertTrue(res["ok"])
            self.assertTrue(res["with_rust_jni"])
            self.assertTrue((app_dir / "rust/.cargo/config.toml").is_file())
            self.assertIn("max-page-size=16384", (app_dir / "rust/.cargo/config.toml").read_text(encoding="utf-8"))
            self.assertTrue((app_dir / "scripts/build-rust-android.sh").is_file())
            self.assertTrue((app_dir / "app/src/main/java/com/indie/rustapp/bridge/NativeBridge.kt").is_file())
            self.assertIn("app/src/main/jniLibs/", (app_dir / ".gitignore").read_text(encoding="utf-8"))
            self.assertIn("-keep class com.indie.rustapp.bridge.NativeBridge { *; }", (app_dir / "app/proguard-rules.pro").read_text(encoding="utf-8"))
            self.assertIn('abiFilters += listOf("arm64-v8a")', (app_dir / "app/build.gradle.kts").read_text(encoding="utf-8"))
            audit = aib_security_audit.audit_project(app_dir)
            self.assertEqual(audit["score"], 100, audit["findings"])

    def test_v35_install_timeout_fallback_user0_sideloadable_and_assert_ui(self):
        from unittest import mock

        with tempfile.TemporaryDirectory() as tmp:
            apk = Path(tmp) / "test.apk"
            apk.write_bytes(b"PK\x03\x04")

            # 1. Timeout + fallback_push_download pushes to /sdcard/Download/
            def timeout_then_push(cmd, **kw):
                if "install" in cmd:
                    raise subprocess.TimeoutExpired(cmd, kw.get("timeout", 90))
                if "push" in cmd:
                    return mock.Mock(returncode=0, stdout="1 file pushed.")
                return mock.Mock(returncode=0, stdout="")

            with mock.patch.object(aibridge_mcp, "_adb_base", return_value=["adb"]), \
                 mock.patch.object(aibridge_mcp, "_get_device_prop", return_value="vivo"), \
                 mock.patch.object(aibridge_mcp.subprocess, "run", side_effect=timeout_then_push), \
                 mock.patch.object(aibridge_mcp, "_inspect_apk_metadata", return_value={"package_name": "com.indie.demo"}):
                ir = aibridge_mcp.handle_dev_tool("aib_apk_install", {
                    "apk_path": str(apk),
                    "timeout_sec": 5,
                    "fallback_push_download": True,
                })
            self.assertFalse(ir["ok"])
            self.assertTrue(ir["timed_out"])
            self.assertEqual(ir["fallback_pushed_path"], "/sdcard/Download/test.apk")

            # 2. aib_app_launch uses --user 0 for pm clear and am force-stop
            seen_cmds = []
            def launch_run(cmd, **kw):
                seen_cmds.append(cmd)
                if "pidof" in cmd:
                    return mock.Mock(returncode=0, stdout="555")
                return mock.Mock(returncode=0, stdout="Events injected: 1")

            with mock.patch.object(aibridge_mcp, "_adb_base", return_value=["adb"]), \
                 mock.patch.object(aibridge_mcp.subprocess, "run", side_effect=launch_run):
                lr = aibridge_mcp.handle_dev_tool("aib_app_launch", {
                    "package_name": "com.indie.demo",
                    "clear_data": True,
                    "force_stop": True,
                })
            self.assertTrue(lr["ok"])
            self.assertIn(["adb", "shell", "pm", "clear", "--user", "0", "com.indie.demo"], seen_cmds)
            self.assertIn(["adb", "shell", "am", "force-stop", "--user", "0", "com.indie.demo"], seen_cmds)

            # 3. aib_run sideloadable=True skips injected ABI & assert_ui_contains detects missing text
            seen_build_args = {}
            orig_handle = aibridge_mcp.handle_dev_tool

            def dispatch_stub(name, args):
                if name == "aib_run":
                    return orig_handle(name, args)
                if name == "aib_gradle_build":
                    seen_build_args.update(args)
                    return {"ok": True, "elapsed_ms": 50.0, "apks": [{"path": str(apk), "size_bytes": 4, "mtime": 1.0}], "errors": [], "failed_tests": [], "error_signature": ""}
                if name == "aib_apk_install":
                    return {"ok": True, "package_name": "com.indie.demo", "launchable_activity": ".MainActivity"}
                if name == "aib_app_launch":
                    return {"ok": True, "pid": 777, "output": "OK"}
                if name == "aib_logcat_tail":
                    return {"ok": True, "has_crash": False, "has_anr": False, "lines": []}
                if name == "aib_ui_tree":
                    return {"ok": True, "nodes": [{"text": "Hello Dashboard", "desc": "Start Button"}]}
                raise AssertionError(f"Unexpected call {name}")

            with mock.patch.object(aibridge_mcp, "handle_dev_tool", side_effect=dispatch_stub), \
                 mock.patch.object(aibridge_mcp, "_get_device_prop", return_value="arm64-v8a"), \
                 mock.patch.object(aibridge_mcp, "_adb_base", return_value=["adb"]), \
                 mock.patch.object(aibridge_mcp.subprocess, "run", return_value=mock.Mock(returncode=0, stdout="")):
                rr_ok = orig_handle("aib_run", {
                    "project_dir": tmp,
                    "sideloadable": True,
                    "wait_ms": 0,
                    "include_screenshot": False,
                    "assert_ui_contains": ["dashboard", "start button"],
                })
                rr_fail = orig_handle("aib_run", {
                    "project_dir": tmp,
                    "sideloadable": True,
                    "wait_ms": 0,
                    "include_screenshot": False,
                    "assert_ui_contains": ["dashboard", "NON_EXISTENT_LABEL"],
                })
            self.assertTrue(rr_ok["ok"], rr_ok)
            self.assertTrue(rr_ok["sideloadable_build"])
            self.assertFalse(any("android.injected.build.abi" in x for x in seen_build_args["extra_args"]))
            self.assertFalse(rr_fail["ok"])
            self.assertEqual(rr_fail["failed_stage"], "assert_ui")
            self.assertEqual(rr_fail["missing_ui_texts"], ["NON_EXISTENT_LABEL"])


if __name__ == "__main__":
    unittest.main()
