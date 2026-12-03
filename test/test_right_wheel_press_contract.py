"""Contract pins for the 3.0.0 Legacy right-wheel PRESS DND (step 1).

The engine itself is pinned by its native suite (test_native_right_wheel_press).
This file pins what that suite cannot see: that the engine file is the frozen
dual-CAN source, where it is wired, what gates it, and what the screen reads.
Spec: docs/superpowers/specs/2026-11-26-right-wheel-press-dnd-tx-split-design.md
"""
import hashlib
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "include" / "dash_legacy_wheel_045_press.h"
# LILYGO-T-2Can-firmware include/dash_legacy_wheel_045_press.h at 6.1.0-beta.12 (main 9a03670)
FROZEN_ENGINE_SHA256 = "f1f7deb81303cc98b02ca1addbd0b55a169847fddb565ed8de67835a20ce8278"
# Keys of the /status rightWheelPressDiag object: the 23 dual-CAN keys + runtimeBlock.
EMITTED_KEYS = {
    "enabled", "disarmed", "handsState", "pressed", "txFail", "echoSuppressed",
    "actionFrameSkipped", "disarmHeals", "apState", "warningActive", "apActive",
    "dasStatusSeen", "runtimeAllowed", "pressInFlight", "warningEpisodes",
    "pressesThisEpisode", "maxPressesPerEpisode", "sequenceState", "native045Seen",
    "native045AgeMs", "nativeCounter", "dasStatusAgeMs", "blockedReason", "runtimeBlock",
}
GRID_CELLS = ("rp-hands-state", "rp-native-045", "rp-sequence-state", "rp-click-counts",
              "rp-echo-state", "rp-episode-state", "rp-blocked-reason")


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _function_body(source: str, signature: str) -> str:
    """Body of the function defined by `signature` (forward declarations skipped)."""
    offset = 0
    while True:
        start = source.index(signature, offset)
        brace = source.index("{", start)
        if source[start + len(signature):brace].strip() == "":
            break
        offset = start + len(signature)
    depth = 0
    for index in range(brace, len(source)):
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
            if depth == 0:
                return source[brace + 1:index]
    raise AssertionError(f"unbalanced braces after {signature!r}")


class RightWheelPressContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dash = _read("include/web/mcp2515_dashboard.h")
        cls.main = _read("src/main.cpp")
        cls.handlers = _read("include/handlers.h")
        cls.abort_guard = _read("include/dash_abort_guard.h")
        cls.ui = _read("include/web/mcp2515_dashboard_ui.src.h")
        cls.ui_gen = _read("include/web/mcp2515_dashboard_ui.h")
        cls.ini = _read("platformio.ini")
        cls.tests_yml = _read(".github/workflows/tests.yml")
        cls.simulator = _read("scripts/webui_simulator.py")
        cls.changelog = _read("CHANGELOG.md")
        cls.version = _read("VERSION").strip()

    # ── engine file ──────────────────────────────────────────────────────

    def test_engine_file_is_the_frozen_dual_can_source(self) -> None:
        self.assertEqual(FROZEN_ENGINE_SHA256, hashlib.sha256(ENGINE.read_bytes()).hexdigest())

    def test_engine_file_is_exempt_from_the_lint_job(self) -> None:
        self.assertIn("':!:include/dash_legacy_wheel_045_press.h'", self.tests_yml)

    def test_native_suite_runs_locally_and_in_ci(self) -> None:
        self.assertRegex(self.ini, r"(?m)^\[env:native_right_wheel_press\]$")
        self.assertRegex(self.ini, r"(?m)^test_filter = test_native_right_wheel_press$")
        self.assertRegex(self.tests_yml, r"(?m)^\s+- native_right_wheel_press\s*$")

    # ── wiring ───────────────────────────────────────────────────────────

    def test_rx_path_feeds_the_engine_and_emits_the_press(self) -> None:
        rx = _function_body(self.dash, "static void mcpDashOnFrame(const CanFrame &f)")
        self.assertLess(rx.index("if (f.id == 69)"), rx.index("dashRightWheelPressCtrl.onNative045("))
        self.assertIn("dashRightWheelPressCtrl.onNative045(f.data, f.dlc,", rx)
        self.assertIn("dashDriver->send(out);", rx)
        self.assertIn("dashRightWheelPressCtrl.recordTxResult(ok,", rx)
        self.assertLess(rx.index("if (f.id == 921"), rx.index("dashRightWheelPressCtrl.onDasStatus("))
        self.assertIn("dashRightWheelPressCtrl.onDasStatus(apState, handsState,", rx)
        self.assertIn("if (dashRightWheelPressCtrl.onNative045(f.data, f.dlc, "
                      "static_cast<uint32_t>(now), press)) { CanFrame out = f; "
                      "memcpy(out.data, press, 8); const bool ok = dashDriver && "
                      "dashDriver->send(out); dashRightWheelPressCtrl.recordTxResult(ok, "
                      "static_cast<uint32_t>(now)); }", " ".join(rx.split()))

    def test_tick_gate_chain_is_the_tx_split(self) -> None:
        tick = _function_body(self.main, "static void appRightWheelPressTick()")
        for forbidden in ("canActive", "dashDefenseEnabled", "vehicleOtaActive",
                          "dashOtaGuardAllowInjection", "dashOtaGuardStatus"):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, tick)
        for required in ("canOnline", "dashLegacyHandlerActive()", "dashJitterCtrl.procedureActive()",
                         "abortGuard", "setRuntimeAllowed(", "healTick(",
                         "configure(dashRightWheelPressEnabled)"):
            with self.subTest(required=required):
                self.assertIn(required, tick)
        self.assertIn("appJitterTick();\n        appRightWheelPressTick();", self.main)

    def test_tick_names_its_gates_in_priority_order(self) -> None:
        tick = _function_body(self.main, "static void appRightWheelPressTick()")
        order = [tick.index(token) for token in (
            "!canOnline", "!dashLegacyHandlerActive()", "dashJitterCtrl.procedureActive()",
            "abortGuard.allowsInjection()", "snapshotDiag()")]
        self.assertEqual(order, sorted(order))
        for code in ("bus_offline", "not_legacy", "jitter_active", "abort_guard", "twai_unavailable"):
            with self.subTest(code=code):
                self.assertIn(f'"{code}"', tick)
        # Each gate code follows its own condition, and nothing else in between.
        for condition, code in (("if (!canOnline)", "bus_offline"),
                                ("else if (!dashLegacyHandlerActive())", "not_legacy"),
                                ("else if (dashJitterCtrl.procedureActive())", "jitter_active"),
                                ("abortLatched = true;", "abort_guard"),
                                ("if (twai->snapshotDiag().state != DashTwaiState::Running)",
                                 "twai_unavailable")):
            with self.subTest(code=code):
                after = tick[tick.index(condition) + len(condition):]
                self.assertEqual(f'block = "{code}";', after.strip().splitlines()[0].strip())
        self.assertIn("setRuntimeAllowed(block == nullptr)", tick)
        self.assertIn("else if (dashHandler && !dashHandler->abortGuard.allowsInjection())", tick)

    def test_abort_guard_block_is_recorded_only_when_a_press_was_due(self) -> None:
        tick = _function_body(self.main, "static void appRightWheelPressTick()")
        self.assertIn("warningLive && !s_abortBlockRecorded", tick)
        self.assertIn("if (abortLatched && warningLive && !s_abortBlockRecorded)", tick)
        self.assertIn("s_abortBlockRecorded = abortLatched && warningLive;", tick)
        self.assertIn("recordBlock(DashAbortGuardBlockPath::Legacy045WheelPress)", tick)
        # "A press was due" also requires an engine that could act at all.
        order = [tick.index(term) for term in (
            "diag.enabled &&", "!dashRightWheelPressCtrl.diag.disarmed &&",
            "diag.warningActive &&", "diag.apActive", "warningLive && !s_abortBlockRecorded")]
        self.assertEqual(order, sorted(order))

    def test_activation_and_jitter_keep_the_fsd_master_gate(self) -> None:
        jitter = _function_body(self.main, "static void appJitterTick()")
        self.assertIn("canActive", jitter)
        self.assertIn("vehicleOtaActive", jitter)
        fsd = _function_body(self.dash, "static bool dashLegacyFsdActivationAllowed(uint32_t nowMs)")
        self.assertIn("canActive", fsd)

    def test_abort_guard_names_the_new_path(self) -> None:
        self.assertIn("Legacy045WheelPress,", self.abort_guard)
        self.assertIn('return "legacy_0x045_wheel_press";', self.abort_guard)

    def test_status_emits_the_engine_diagnostic_object(self) -> None:
        start = self.dash.index('"rightWheelPressDiag":{"enabled":')
        block = self.dash[start:self.dash.index("}", start)]
        # Spec §5.4 order: the 23 dual-CAN keys, then this repo's runtimeBlock.
        ordered = ("enabled", "disarmed", "handsState", "pressed", "txFail", "echoSuppressed",
                   "actionFrameSkipped", "disarmHeals", "apState", "warningActive", "apActive",
                   "dasStatusSeen", "runtimeAllowed", "pressInFlight", "warningEpisodes",
                   "pressesThisEpisode", "maxPressesPerEpisode", "sequenceState", "native045Seen",
                   "native045AgeMs", "nativeCounter", "dasStatusAgeMs", "blockedReason",
                   "runtimeBlock")
        self.assertEqual(EMITTED_KEYS, set(ordered))
        self.assertEqual(list(ordered), ["enabled"] + re.findall(r',"([A-Za-z0-9_]+)":', block))

    # ── switch: storage, API, settings backup ────────────────────────────

    def test_switch_persists_under_its_own_key_and_defaults_off(self) -> None:
        self.assertIn("static bool dashRightWheelPressEnabled = false;", self.dash)
        m = re.search(r'prefs\.putBool\("([^"]+)", dashRightWheelPressEnabled\);', self.dash)
        self.assertIsNotNone(m)
        self.assertEqual("def_rwp", m.group(1))
        self.assertLessEqual(len(m.group(1)), 15)
        self.assertIn('dashRightWheelPressEnabled = prefs.getBool("def_rwp", false);', self.dash)

    def test_switch_is_exposed_on_defense_config(self) -> None:
        self.assertIn(',\\"right_wheel_press\\":', self.dash)
        start = self.dash.index("static void handleDefenseConfig()")
        head = self.dash[start:self.dash.index("const bool hasNagModeArg", start)]
        lines = [line.strip() for line in head.splitlines()]
        jitter = lines.index('server.hasArg("jitter") ||')
        self.assertEqual('server.hasArg("right_wheel_press") ||', lines[jitter + 1])
        handler = self.dash[start:]
        self.assertIn('server.hasArg("right_wheel_press")', handler)
        self.assertIn('dashRightWheelPressEnabled = dashArgTruthy(server.arg("right_wheel_press"));', handler)

    def test_switch_round_trips_through_settings_export_and_import(self) -> None:
        self.assertIn(',\\"rightWheelPress\\":', self.dash)
        self.assertIn('p.putBool("def_rwp", defense["rightWheelPress"].as<bool>());', self.dash)
        self.assertIn("bool storedRightWheelPress = dashRightWheelPressEnabled;", self.dash)
        self.assertIn('storedRightWheelPress = p.getBool("def_rwp", dashRightWheelPressEnabled);', self.dash)
        self.assertIn('j += ",\\"rightWheelPress\\":" + String(storedRightWheelPress ? "true" : "false");',
                      self.dash)
        # A backup from an older version simply lacks the key: nothing happens.
        self.assertIn('if (defense["rightWheelPress"].is<bool>())', self.dash)

    # ── retired: bit27 clone ─────────────────────────────────────────────

    def test_bit27_clone_is_gone(self) -> None:
        self.assertFalse((ROOT / "include/dash_legacy_045_bit27_clone.h").exists())
        self.assertFalse((ROOT / "test/test_native_legacy_045_bit27_clone").exists())
        for name, text in (("dash", self.dash), ("main", self.main), ("handlers", self.handlers),
                           ("abort_guard", self.abort_guard)):
            with self.subTest(file=name):
                self.assertNotIn("Clone27", text)
                self.assertNotIn("clone27", text)
                code_only = re.sub(r"//[^\n]*", "", text)
                self.assertIsNone(re.search(r"bit27|clone27", code_only, re.I))
        self.assertNotIn("native_legacy_045_bit27_clone", self.ini)
        self.assertNotIn("native_legacy_045_bit27_clone", self.tests_yml)
        self.assertIn('prefs.remove("def_c27");', self.dash)
        self.assertEqual(1, self.dash.count('"def_c27"'))
        self.assertNotIn('getBool("def_c27"', self.dash)
        self.assertNotIn('putBool("def_c27"', self.dash)
        load = _function_body(self.dash, "static void dashLoadPrefs()")
        self.assertIn('prefs.remove("def_c27");', load)

    # ── retired: 0x045 stalk NAG ─────────────────────────────────────────

    def test_stalk_nag_is_gone(self) -> None:
        self.assertFalse((ROOT / "include/dash_legacy_stalk_nag.h").exists())
        self.assertFalse((ROOT / "test/test_native_legacy_stalk_nag").exists())
        for name, text in (("dash", self.dash), ("handlers", self.handlers)):
            with self.subTest(file=name):
                for token in ("StalkNag", "stalkNag", "legacyStalk"):
                    self.assertNotIn(token, text)
        # The key name survives in exactly one line of the dashboard source: the
        # one-time wipe. (The comment line above it spells "stalk NAG" with a
        # space, so it does not count.)
        for token in ('putBool("stalk_nag"', 'getBool("stalk_nag"',
                      '\\"stalk_nag\\"', 'server.hasArg("stalk_nag")'):
            with self.subTest(token=token):
                self.assertNotIn(token, self.dash)
        self.assertIn('prefs.remove("stalk_nag");', self.dash)
        self.assertEqual(1, self.dash.count("stalk_nag"))
        load = _function_body(self.dash, "static void dashLoadPrefs()")
        self.assertIn('prefs.remove("stalk_nag");', load)
        self.assertNotIn("stalk_nag", self.simulator)
        self.assertNotIn("native_legacy_stalk_nag", self.ini)
        self.assertNotIn("native_legacy_stalk_nag", self.tests_yml)
        for surface in (self.ui, self.ui_gen):
            self.assertNotIn("def-stalk-nag-tgl", surface)

    def test_the_handler_ota_mirror_left_with_the_stalk_nag(self) -> None:
        # The mirror's only reader was the stalk NAG's TX gate; without it the
        # flag would be written on every frame and read by nobody.
        self.assertNotIn("vehicleOtaBlocked", self.handlers)
        self.assertNotIn("vehicleOtaBlocked", self.dash)

    # ── screen ───────────────────────────────────────────────────────────

    def _grid_region(self) -> str:
        start = self.ui.index("var rp=d.rightWheelPressDiag||{};")
        return self.ui[start:self.ui.index("var dot=$('def-dot');", start)]

    def test_status_grid_reads_only_keys_that_status_emits(self) -> None:
        reads = set(re.findall(r"\brp\.([A-Za-z0-9_]+)", self._grid_region()))
        self.assertGreaterEqual(len(reads), 20)
        self.assertEqual([], sorted(reads - EMITTED_KEYS))

    def test_status_grid_cells_exist_and_are_filled(self) -> None:
        for cell in GRID_CELLS:
            with self.subTest(cell=cell):
                self.assertIn(f'id="{cell}"', self.ui)
                self.assertIn(f"setText('{cell}'", self.ui)
        self.assertIn('id="def-right-press-tgl"', self.ui)
        self.assertIn("rpTgl.checked=!!d.right_wheel_press", self.ui)
        self.assertIn("right_wheel_press:rpTgl&&rpTgl.checked?'1':'0'", self.ui)
        self.assertIn("paintEngBar('rp-gate-bar','rp-gate-text'", self.ui)

    def test_gate_bar_shows_the_gate_before_other_states(self) -> None:
        region = self._grid_region()
        first = "if(!rp.enabled) paintEngBar("
        last = "else paintEngBar('rp-gate-bar','rp-gate-text','eng-ok','右滚轮按压免打扰：运行中','');"
        bar = region[region.index(first):region.index(last) + len(last)]
        self.assertLess(bar.index("rp.runtimeBlock"), bar.index("rp.disarmed"))
        self.assertLess(bar.index("rp.disarmed"), bar.index("rp.pressInFlight"))
        # Exactly five states, in priority order: off, gate, disarmed, held, ok.
        calls = [m.start() for m in re.finditer(r"paintEngBar\(", bar)]
        self.assertEqual(5, len(calls))
        for index, condition in enumerate(("!rp.enabled", "rp.runtimeBlock", "rp.disarmed",
                                          "rp.pressInFlight")):
            with self.subTest(condition=condition):
                self.assertIn(condition, bar[calls[index - 1] if index else 0:calls[index]])
        self.assertIn("'eng-ok',", bar[calls[4]:])
        self.assertEqual(5, self.ui.count("paintEngBar('rp-gate-bar'"))

    def test_every_gate_code_has_a_chinese_name(self) -> None:
        gate_map = re.search(r"var GATE_TEXT=\{(.*?)\};", self.ui, re.S).group(1)
        named = set(re.findall(r"(?:^|[,{ ])\s*'?([a-z_]+)'?\s*:", gate_map))
        for code in ("bus_offline", "not_legacy", "jitter_active", "abort_guard", "twai_unavailable",
                     "disabled", "ap_inactive", "warning_clear", "idle", "warn_flicker",
                     "disarmed", "runtime", "waiting_native", "armed", "episode_limit"):
            with self.subTest(code=code):
                self.assertIn(code, named)

    def test_every_new_ui_string_has_an_english_entry(self) -> None:
        dictionary = self.ui[self.ui.index("var I18N={"):self.ui.index("function T(zh)")]
        gate_map = re.search(r"var GATE_TEXT=\{(.*?)\};", self.ui, re.S).group(1)
        gate_words = re.findall(r":'([^']+)'", gate_map)
        bar_texts = [
            "右滚轮按压免打扰：开关未开启", "右滚轮按压免打扰：被闸门拦截",
            "右滚轮按压免打扰：连续发送失败，已自动停用（约 0.8 秒后自恢复）",
            "右滚轮按压免打扰：按键按下中", "右滚轮按压免打扰：运行中",
        ]
        cell_texts = ["手部", "告警", "等待", "等待 0x399", "等待原生 0x045", "已解除", "闸门拦截", "运行中"]
        for zh in gate_words + bar_texts + cell_texts:
            with self.subTest(zh=zh):
                self.assertIn(f"'{zh}':", dictionary)

    def test_the_two_master_switches_say_the_dnd_is_independent(self) -> None:
        home = "控制当前 FSD 注入模块启停；状态会同步保存。Legacy 右滚轮免打扰不受影响，由防护页的独立开关控制。"
        defense = "控制 BanShield 与 0x3C2 滚轮 DND；右滚轮免打扰与 slew 各有独立开关，不随本开关联动；NAG 模式独立启停。"
        subtitle = "NAG 使用上游 beta.8 独立引擎；右滚轮免打扰有自己的开关"
        self.assertIn(home, self.ui)
        self.assertIn(defense, self.ui)
        self.assertIn(subtitle, self.ui)
        self.assertNotIn("NAG 使用上游 beta.8 独立引擎；其他防护仍由总开关控制", self.ui)
        self.assertNotIn("控制当前 FSD 注入模块启停；状态会同步保存。</div>", self.ui)
        self.assertNotIn("控制 DND / slew / BanShield 等防护项；NAG 模式独立启停。", self.ui)

    def test_simulator_mirrors_the_switch_and_serves_the_new_object(self) -> None:
        for token in ('"right_wheel_press": STATE.right_wheel_press,',
                      'STATE.right_wheel_press = self.form_bool(form["right_wheel_press"])',
                      '"rightWheelPressDiag":', '"--hw"', '"--right-wheel-press"',
                      "def with_shot_bootstrap(html: str, qs: dict) -> str"):
            with self.subTest(token=token):
                self.assertIn(token, self.simulator)

    def test_retired_switches_are_gone_from_the_served_page(self) -> None:
        for surface in (self.ui, self.ui_gen):
            for token in ("def-clone27-tgl", "def-stalk-nag-tgl", "clone27_dnd", "stalk_nag"):
                with self.subTest(token=token):
                    self.assertNotIn(token, surface)

    # ── release notes ────────────────────────────────────────────────────

    def test_release_notes_section_is_english(self) -> None:
        start = self.changelog.index(f"## [{self.version}]")
        section = self.changelog[start:self.changelog.index("\n## [", start + 1)]
        self.assertGreater(len(section), 400)
        cjk = any(0x3000 <= ord(ch) <= 0x9FFF or 0xFF00 <= ord(ch) <= 0xFFEF for ch in section)
        self.assertFalse(cjk, "release notes must be English only")


if __name__ == "__main__":
    unittest.main()
