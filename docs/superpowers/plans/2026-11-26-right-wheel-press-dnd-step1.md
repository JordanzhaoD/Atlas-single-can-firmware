# 单 CAN 3.0.0 第一步：右滚轮按压免打扰移植 — 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把与双CAN 6.1.0-beta.12 逐字节相同的右滚轮按压免打扰接进单CAN 固件，删掉 bit27 克隆和 0x045 拨杆 NAG，让 FSD 注入总开关不再影响免打扰，产出交给 Jordan 实车验证的 `3.0.0-rc.1` 构建。

**Architecture:** 引擎是冻结源文件的逐字节副本（纯头文件）。按压帧在 CAN 任务的接收路径里紧跟原生 0x045 帧发出；允不允许发帧由 CAN 任务里的 tick 每轮计算，闸门链里没有 FSD 注入总开关。开关、存储、接口、界面占用被删的 bit27 的位置。删除内置 NAG 抑制是第二步，不在本计划内。

**Tech Stack:** PlatformIO espressif32@7.0.0 / ESP-IDF 6.0.1、Arduino（WebServer、Preferences、ArduinoJson）、Unity 原生测试、Python `unittest` 合约测试、原生 HTML/JS 界面（压缩进固件）。

**Spec:** `docs/superpowers/specs/2026-11-26-right-wheel-press-dnd-tx-split-design.md`

## Global Constraints

- 来源仓库（只读）：`/Users/ziwind/my-vibe-project/LILYGO-T-2Can-firmware`。引擎副本必须逐字节相同，SHA-256 `f1f7deb81303cc98b02ca1addbd0b55a169847fddb565ed8de67835a20ce8278`。
- 分支 `feat/right-wheel-dnd-3.0.0`，起点 `main` = `e67f336`。全程不碰 `main`。push 分支、烧录、OTA 之前先问 Jordan。
- `VERSION` 全程是 `3.0.0-rc.1`，文件末尾不加换行。
- ESP 构建只走 `scripts/pio-build.sh`。构建会重戳 `include/web/mcp2515_dashboard_ui.h`。
- 界面只改 `include/web/mcp2515_dashboard_ui.src.h`；`.h` 只用 `python3 scripts/update_ota_build_timestamp.py` 或构建生成。
- 连续的代码行不写尾注释，注释写在语句上方。
- 新增界面文案的英文项、`CHANGELOG.md` 新段，都必须是纯英文。
- NVS 键名不超过 15 个字符；新键是 `def_rwp`。
- `/status` 新段里的每一行只能是 `test/test_status_json_validity.py` 的 `_emulate` 认得的写法：条件先算进局部变量。
- 界面脚本沿用本文件的主流写法：`var`、字符串拼接、`!=null` 判断，不用 `??`。静态标签保持中文，不引入 `data-i18n`。
- 合约测试用 `unittest`。CI 的命令是 `python -m unittest discover -s test -p 'test_*.py'`。
- 提交信息用英文，前缀沿用仓库习惯（`feat:`、`refactor:`、`test:`、`docs:`、`chore(ui):`）。`git add` 逐个列文件，不要 `git add -A`：工作区里有大量不该提交的未跟踪目录。
- 不碰：FSD 激活帧 0x3EE 的 bit 19；内置 NAG 抑制及其界面卡片、诊断表（第二步才删）；0x3C2 两个开关；声音警告抑制；速度免打扰；录制分析脚本。
- 本计划的合约测试都写进 `test/test_right_wheel_press_contract.py`，按任务逐个追加。

## Review Focus

这是设计文档隐含、但没有哪个任务的测试直接覆盖、又最可能坑到使用者的五种情况。每一条都配了测试，放在负责那段代码的任务里。

1. 开关在按压进行中被关掉，必须立即停，不能把这一轮按完。（任务 2，`test_disabling_mid_episode_stops_at_once`）
2. AP 在按压进行中掉线（6→1），本轮必须立即结束；提醒稳定消失后再来，要拿到新的预算。（任务 2，`test_ap_drop_mid_episode_ends_it`）
3. 总线上出现长度不足 8 字节的 0x045，不能当作来源帧。（任务 2，`test_short_frames_are_never_a_source`）
4. 板子通着电但总线上没有数据、开关已开：横条要写「总线离线」，且不能每轮都去记一次 Abort Guard 拦截。（任务 3，`test_tick_names_its_gates_in_priority_order` 和 `test_abort_guard_block_is_recorded_only_when_a_press_was_due`）
5. 导入一份带着已删除字段的旧备份：不报错，也不改任何设置。（任务 4，`test_switch_round_trips_through_settings_export_and_import`；任务 5、6 的「已删除」测试）

---

### Task 1: 分支、工作区、版本号、文档

**Files:**
- Modify: `VERSION`
- Modify: `CHANGELOG.md`（`## [Unreleased]` 之后）
- Modify: `test/test_dashboard_api_contract.py:3247-3262`（`test_release_metadata_and_waveshare_ci_are_wired`）
- Create（从主检出拷入，两份都还没提交）: `docs/superpowers/specs/2026-11-26-right-wheel-press-dnd-tx-split-design.md`、`docs/superpowers/plans/2026-11-26-right-wheel-press-dnd-step1.md`

**Interfaces:**
- Consumes: 执行流程在开始前按 `superpowers:using-git-worktrees` 建好的工作区。
- Produces: `VERSION` = `3.0.0-rc.1`；`CHANGELOG.md` 里有 `## [3.0.0-rc.1] - <日期>` 标题；后面所有任务都在这个分支和工作区里做。

- [ ] **Step 1: 确认分支和起点**

Run: `git branch --show-current && git rev-parse --short HEAD`
Expected: `feat/right-wheel-dnd-3.0.0` 和 `e67f336`

- [ ] **Step 2: 把构建环境接进工作区**

这三样是被 git 忽略的本地文件，新工作区里没有。`.pio-core` 有 8 GB，只做链接，不要拷贝。

```bash
MAIN=/Users/ziwind/my-vibe-project/waveshare-single-can-firmware
ln -s "$MAIN/.pio-core" .pio-core
cp -R "$MAIN/managed_components" managed_components
cp "$MAIN/dependencies.lock" "$MAIN/platformio_profile.h" .
```

Run: `.pio-core/packages/toolchain-xtensa-esp-elf/bin/xtensa-esp32s3-elf-gcc --version | head -1`
Expected: 输出里有 `esp-15.2.0_20251204) 15.2.0`

- [ ] **Step 3: 把主检出里的两份文档拷进工作区的同名路径**

`/Users/ziwind/my-vibe-project/waveshare-single-can-firmware/docs/superpowers/specs/2026-11-26-right-wheel-press-dnd-tx-split-design.md` 和 `.../plans/2026-11-26-right-wheel-press-dnd-step1.md`。主检出里的原件不要动。

- [ ] **Step 4: 先改版本钉测试**

在 `test_release_metadata_and_waveshare_ci_are_wired` 里改两处：

```python
        self.assertEqual("3.0.0-rc.1", version)
        # VERSION accepts the project's two-part release form (1.10), the
        # existing three-part form, and a `-rc.N` prerelease used only on
        # feature branches (the auto-tag workflow ignores those).
        self.assertRegex(version, r"^\d+\.\d+(?:\.\d+)?(?:-rc\.\d+)?$", f"VERSION file malformed: {version!r}")
```

- [ ] **Step 5: 跑它，确认失败**

Run: `python3 -m unittest discover -s test -p 'test_dashboard_api_contract.py' -k test_release_metadata_and_waveshare_ci_are_wired 2>&1 | tail -4`
Expected: `FAIL`，`AssertionError: '2.10' != '3.0.0-rc.1'`

- [ ] **Step 6: 改 `VERSION` 和 `CHANGELOG.md`**

`VERSION` 写成 `3.0.0-rc.1`，不加换行。`CHANGELOG.md` 在 `## [Unreleased]` 下面插入（日期用执行当天）：

```markdown
## [3.0.0-rc.1] - 2026-11-26

_Release candidate for the first field test. The notes for this section are written at the end of this implementation step._
```

- [ ] **Step 7: 跑测试和元数据检查**

Run: `python3 -m unittest discover -s test -p 'test_dashboard_api_contract.py' -k test_release_metadata_and_waveshare_ci_are_wired 2>&1 | tail -3 && python3 scripts/check_release_metadata.py`
Expected: `OK`，以及 `release-metadata check passed for version 3.0.0-rc.1`

- [ ] **Step 8: 提交**

```bash
git add VERSION CHANGELOG.md test/test_dashboard_api_contract.py \
  docs/superpowers/specs/2026-11-26-right-wheel-press-dnd-tx-split-design.md \
  docs/superpowers/plans/2026-11-26-right-wheel-press-dnd-step1.md
git commit -m "chore: start 3.0.0 step 1 — spec, plan, rc.1 version pin"
```

---

### Task 2: 引擎文件与原生测试

**Files:**
- Create: `include/dash_legacy_wheel_045_press.h`（来源文件的逐字节副本）
- Create: `test/test_native_right_wheel_press/test_right_wheel_press.cpp`
- Create: `test/test_right_wheel_press_contract.py`
- Modify: `platformio.ini`（新增一个环境；`[env:native]` 的 `test_ignore`）
- Modify: `.github/workflows/tests.yml:37-41`（格式检查排除）、`:57-78`（矩阵）

**Interfaces:**
- Produces: `struct DashLegacyWheel045Press`，名字和接口与来源文件相同。后面的任务用到：`configure(bool enabled)`、`setRuntimeAllowed(bool allowed)`、`onDasStatus(uint8_t apState, uint8_t handsState, uint32_t nowMs)`、`onNative045(const uint8_t data[8], uint8_t dlc, uint32_t nowMs, uint8_t out[8]) -> bool`、`recordTxResult(bool ok, uint32_t nowMs)`、`healTick(uint32_t nowMs)`、`pressInFlight() -> bool`、成员 `diag`（`DashLegacyWheel045PressDiag`）、常量 `kMaxPressesPerEpisode = 6`。
- Produces: 合约测试文件和它的三个辅助：`_read(rel)`、`_function_body(source, signature)`、常量 `EMITTED_KEYS`、`GRID_CELLS`。

- [ ] **Step 1: 写合约测试文件**

新建 `test/test_right_wheel_press_contract.py`：

```python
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


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: 跑它，确认失败**

Run: `python3 -m unittest discover -s test -p 'test_right_wheel_press_contract.py' 2>&1 | tail -4`
Expected: `FAILED (errors=1, failures=2)`，三个测试都因为引擎文件、测试环境和 CI 条目还不存在而失败

- [ ] **Step 3: 建原生测试文件**

把来源仓库的 `test/test_native_right_wheel_press/test_right_wheel_press.cpp` 拷到 `test/test_native_right_wheel_press/`，然后做四处改动，别的一行不动：

1. 最上面加一段来源说明，放在两个 `#include` 之前：

```cpp
// Ported from LILYGO-T-2Can-firmware 6.1.0-beta.12
// (test/test_native_right_wheel_press/test_right_wheel_press.cpp, 22 cases).
// Differences from the source: expected CRCs come from jitter_045::crc8J1850
// (this repo has no left-wheel engine header), two trailing comments moved
// above their statements (clang-format), and three cases added for the
// single-CAN port. The engine under test is the byte-identical frozen copy.
```

2. 第 4 行的 `#include "dash_legacy_wheel_045_dnd.h" // crc8J1850 for expected values` 换成 `#include "dash_jitter_procedure.h" // jitter_045::crc8J1850 for expected values`；四处 `DashLegacyWheel045Dnd::crc8J1850`（原第 28、58、81、360 行）换成 `jitter_045::crc8J1850`。
3. 原第 379、380 行的两条尾注释挪到语句上方：

```cpp
    // a gate drops
    p.setRuntimeAllowed(false);
    // -> owns nothing
    TEST_ASSERT_FALSE(p.siblingOwnsBeat(1060));
```

4. 在 `int main()` 之前加三个用例，并在 `main` 的 `RUN_TEST` 列表末尾（`test_blocked_reasons_are_distinct` 之后）各加一行：

```cpp
// ── single-CAN additions ─────────────────────────────────────────────────

// The owner flips the switch off while presses are in flight: the press
// stops at once and the reason reads "disabled".
void test_disabling_mid_episode_stops_at_once()
{
    DashLegacyWheel045Press p;
    arm(p);
    uint8_t out[8];
    warn(p, 1000, 3);
    TEST_ASSERT_TRUE(p.onNative045(kIdleC, 8, 1050, out));
    p.recordTxResult(true, 1050);
    p.configure(false);
    TEST_ASSERT_FALSE(p.onNative045(kIdleD, 8, 1150, out));
    TEST_ASSERT_EQUAL_STRING("disabled", p.diag.blockedReason);
    TEST_ASSERT_EQUAL_STRING("idle", p.diag.sequenceState);
    TEST_ASSERT_EQUAL_UINT32(1, p.diag.pressed);
}

// AP drops mid-episode (the strike path 6 -> 1): the episode ends at once.
// A warning that returns after the settle time gets a fresh budget.
void test_ap_drop_mid_episode_ends_it()
{
    DashLegacyWheel045Press p;
    arm(p);
    uint8_t out[8];
    warn(p, 1000, 3);
    TEST_ASSERT_TRUE(p.onNative045(kIdleC, 8, 1050, out));
    p.recordTxResult(true, 1050);
    p.onDasStatus(1, 3, 1100);
    TEST_ASSERT_FALSE(p.onNative045(kIdleD, 8, 1150, out));
    TEST_ASSERT_EQUAL_STRING("ap_inactive", p.diag.blockedReason);
    const uint32_t S = DashLegacyWheel045Press::kWarningSettleMs;
    p.onDasStatus(6, 1, 1100 + S + 50);
    p.onDasStatus(6, 3, 1100 + S + 100);
    TEST_ASSERT_EQUAL_UINT32(2, p.diag.warningEpisodes);
    TEST_ASSERT_TRUE(p.onNative045(kIdleC, 8, 1100 + S + 150, out));
}

// A 0x045 shorter than 8 bytes is never a source frame.
void test_short_frames_are_never_a_source()
{
    DashLegacyWheel045Press p;
    arm(p);
    uint8_t out[8];
    warn(p, 1000, 3);
    TEST_ASSERT_FALSE(p.onNative045(kIdleC, 7, 1050, out));
    TEST_ASSERT_EQUAL_UINT32(0, p.diag.pressesThisEpisode);
    TEST_ASSERT_TRUE(p.onNative045(kIdleC, 8, 1150, out));
}
```

- [ ] **Step 4: 加测试环境**

`platformio.ini` 在 `[env:native_abort_guard]` 之后加：

```ini
[env:native_right_wheel_press]
platform = native
extra_scripts = pre:scripts/platformio_native_env.py
build_flags = -std=c++17 -DNATIVE_BUILD
test_filter = test_native_right_wheel_press
```

`[env:native]` 的 `test_ignore` 列表里，`test_native_reactive_nag` 后面加一行 `    test_native_right_wheel_press`。

- [ ] **Step 5: 跑原生测试，确认因为缺引擎而失败**

Run: `pio test -e native_right_wheel_press 2>&1 | grep -E 'No such file|error:|FAILED' | head -3`
Expected: 一行里有 `dash_legacy_wheel_045_press.h: No such file`

- [ ] **Step 6: 拷入引擎文件**

```bash
cp /Users/ziwind/my-vibe-project/LILYGO-T-2Can-firmware/include/dash_legacy_wheel_045_press.h include/
shasum -a 256 include/dash_legacy_wheel_045_press.h
```
Expected: `f1f7deb81303cc98b02ca1addbd0b55a169847fddb565ed8de67835a20ce8278`

- [ ] **Step 7: 跑原生测试和合约测试，确认通过**

Run: `pio test -e native_right_wheel_press 2>&1 | tail -4`
Expected: `25 test cases: 25 succeeded`

Run: `python3 -m unittest discover -s test -p 'test_right_wheel_press_contract.py' 2>&1 | tail -3`
Expected: `FAILED (failures=2)`：此时还缺 CI 的两处改动，下一 step 补上

- [ ] **Step 8: 改 CI 配置**

`.github/workflows/tests.yml` 的格式检查命令里，两条已有的 `':!:include/web/...'` 之后加一行 `            ':!:include/dash_legacy_wheel_045_press.h' \`。矩阵里 `- native_wheel_dnd` 之后加一行 `          - native_right_wheel_press`。

- [ ] **Step 9: 三项确认**

Run: `python3 -m unittest discover -s test -p 'test_right_wheel_press_contract.py' 2>&1 | tail -3`
Expected: `OK`

Run: `clang-format --dry-run --Werror --style=file test/test_native_right_wheel_press/test_right_wheel_press.cpp`
Expected: 没有输出

Run: `pio test -e native 2>&1 | tail -3`
Expected: `128 test cases: 128 succeeded`

- [ ] **Step 10: 提交**

```bash
git add include/dash_legacy_wheel_045_press.h test/test_native_right_wheel_press \
  test/test_right_wheel_press_contract.py platformio.ini .github/workflows/tests.yml
git commit -m "feat: port the right-wheel press DND engine (frozen dual-CAN beta.12) and its native suite"
```

---

### Task 3: 运行链路：接收路径、tick、`/status`、Abort Guard 路径

bit27 的代码这一步先留着，任务 5 再删。

**Files:**
- Modify: `include/dash_abort_guard.h:30`、`:88-90`
- Modify: `include/web/mcp2515_dashboard.h`（`#include` 区约第 51 行、全局区约第 237 行、`mcpDashOnFrame` 约第 909–929 行、约第 2456 行之后新增函数、约第 3225 行）
- Modify: `src/main.cpp`（约第 760 行之前新增函数；约第 839 行）
- Test: `test/test_right_wheel_press_contract.py`、`test/test_status_json_validity.py`

**Interfaces:**
- Consumes: 任务 2 的 `DashLegacyWheel045Press`、`_function_body`、`EMITTED_KEYS`。
- Produces: `static bool dashRightWheelPressEnabled = false;`、`static DashLegacyWheel045Press dashRightWheelPressCtrl;`、`static const char *dashRightWheelPressBlock = nullptr;`（都在 `mcp2515_dashboard.h`）；`static void appRightWheelPressTick()`（`src/main.cpp`）；`static void appendRightWheelPressDiagJson(String &j, unsigned long now)`（`mcp2515_dashboard.h`）；`DashAbortGuardBlockPath::Legacy045WheelPress`，显示名 `legacy_0x045_wheel_press`。

- [ ] **Step 1: 写失败的合约测试**

追加到 `test/test_right_wheel_press_contract.py` 的测试类末尾：

```python
    # ── wiring ───────────────────────────────────────────────────────────

    def test_rx_path_feeds_the_engine_and_emits_the_press(self) -> None:
        rx = _function_body(self.dash, "static void mcpDashOnFrame(const CanFrame &f)")
        self.assertLess(rx.index("if (f.id == 69)"), rx.index("dashRightWheelPressCtrl.onNative045("))
        self.assertIn("dashRightWheelPressCtrl.onNative045(f.data, f.dlc,", rx)
        self.assertIn("dashDriver->send(out);", rx)
        self.assertIn("dashRightWheelPressCtrl.recordTxResult(ok,", rx)
        self.assertLess(rx.index("if (f.id == 921"), rx.index("dashRightWheelPressCtrl.onDasStatus("))
        self.assertIn("dashRightWheelPressCtrl.onDasStatus(apState, handsState,", rx)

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

    def test_abort_guard_block_is_recorded_only_when_a_press_was_due(self) -> None:
        tick = _function_body(self.main, "static void appRightWheelPressTick()")
        self.assertIn("warningLive && !s_abortBlockRecorded", tick)
        self.assertIn("recordBlock(DashAbortGuardBlockPath::Legacy045WheelPress)", tick)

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
        emitted = {"enabled"} | set(re.findall(r',"([A-Za-z0-9_]+)":', block))
        self.assertEqual(sorted(EMITTED_KEYS), sorted(emitted))
```

`test/test_status_json_validity.py` 的 `StatusJsonValidityTests` 里加：

```python
    def test_right_wheel_press_diag_fragment_is_valid_json(self) -> None:
        self._assert_valid(
            "static void appendRightWheelPressDiagJson(String &j, unsigned long now)",
            "rightWheelPressDiag",
        )
```

- [ ] **Step 2: 跑合约测试，确认失败**

Run: `python3 -m unittest discover -s test -p 'test_right_wheel_press_contract.py' 2>&1 | tail -3`
Expected: `FAILED (errors=5, failures=1)`。8 个新测试里有 1 个此刻就能过（`test_activation_and_jitter_keep_the_fsd_master_gate` 钉的是现有行为），它不算在失败里。

- [ ] **Step 3: Abort Guard 路径**

`include/dash_abort_guard.h` 的枚举在 `Legacy045Bit27Clone,` 后加 `Legacy045WheelPress,`；`dashAbortGuardBlockPathName` 在 bit27 那个 `case` 之后加 `case DashAbortGuardBlockPath::Legacy045WheelPress:` 返回 `"legacy_0x045_wheel_press"`。

- [ ] **Step 4: `mcp2515_dashboard.h` 的全局区**

`#include "dash_legacy_045_bit27_clone.h"` 旁边加 `#include "dash_legacy_wheel_045_press.h"`。`static DashWheelDND dashWheelDndCtrl;` 之后加：

```cpp
// 3.0.0: Legacy right-wheel PRESS DND. The engine file is a byte-identical
// copy of the frozen dual-CAN 6.1.0-beta.12 source. Default off; NVS key
// def_rwp; the runtime gate is computed by appRightWheelPressTick() in
// src/main.cpp (the dual-CAN t2canRightWheelPressTick).
static bool dashRightWheelPressEnabled = false;
static DashLegacyWheel045Press dashRightWheelPressCtrl;
// Gate code written by the CAN-task tick; nullptr while the engine may act.
static const char *dashRightWheelPressBlock = nullptr;
```

- [ ] **Step 5: 接收路径 `mcpDashOnFrame`**

`if (f.id == 69)` 分支里，`dashJitterCtrl.observeNative045(...)` 之后、喂 bit27 的那两行之前加：

```cpp
        // 3.0.0: Legacy right-wheel PRESS DND. The press frame goes out HERE,
        // one beat behind the native frame it rides. The frame count and the
        // frame log are not touched: the driver's onSendFrame hook
        // (mcpDashOnTxFrame) already does both.
        if (f.dlc >= 8)
        {
            uint8_t press[8];
            if (dashRightWheelPressCtrl.onNative045(f.data, f.dlc, static_cast<uint32_t>(now), press))
            {
                CanFrame out = f;
                memcpy(out.data, press, 8);
                const bool ok = dashDriver && dashDriver->send(out);
                dashRightWheelPressCtrl.recordTxResult(ok, static_cast<uint32_t>(now));
            }
        }
```

`if (f.id == 921 ...)` 分支里，喂防甩和 bit27 的两行之后加：

```cpp
        dashRightWheelPressCtrl.onDasStatus(apState, handsState, static_cast<uint32_t>(now));
```

- [ ] **Step 6: `/status` 段**

`appendWheelDndDiagJson` 的右花括号之后新增下面的函数。每一行的写法都是 `test_status_json_validity.py` 认得的，改动时保持：

```cpp
// 3.0.0: Legacy right-wheel PRESS DND diagnostics — the /status
// rightWheelPressDiag object. The 23 engine keys are the dual-CAN beta.12
// set (same names, same order). runtimeBlock is this repo's addition: the
// gate code the CAN-task tick last wrote, "" while the engine may act.
static void appendRightWheelPressDiagJson(String &j, unsigned long now)
{
    const DashLegacyWheel045PressDiag &n = dashRightWheelPressCtrl.diag;
    const bool dasSeen = n.dasStatusMs != 0;
    const bool inFlight = dashRightWheelPressCtrl.pressInFlight();
    const unsigned long nativeAge = n.native045Seen ? (now - n.native045Ms) : 0;
    const unsigned long dasAge = dasSeen ? (now - n.dasStatusMs) : 0;
    const uint8_t maxPresses = DashLegacyWheel045Press::kMaxPressesPerEpisode;
    const char *block = dashRightWheelPressBlock ? dashRightWheelPressBlock : "";
    j += R"JSON(,"rightWheelPressDiag":{"enabled":)JSON";
    j += n.enabled ? "true" : "false";
    j += R"JSON(,"disarmed":)JSON";
    j += n.disarmed ? "true" : "false";
    j += R"JSON(,"handsState":)JSON";
    j += n.handsState;
    j += R"JSON(,"pressed":)JSON";
    j += n.pressed;
    j += R"JSON(,"txFail":)JSON";
    j += n.txFail;
    j += R"JSON(,"echoSuppressed":)JSON";
    j += n.echoSuppressed;
    j += R"JSON(,"actionFrameSkipped":)JSON";
    j += n.actionFrameSkipped;
    j += R"JSON(,"disarmHeals":)JSON";
    j += n.disarmHeals;
    j += R"JSON(,"apState":)JSON";
    j += n.apState;
    j += R"JSON(,"warningActive":)JSON";
    j += n.warningActive ? "true" : "false";
    j += R"JSON(,"apActive":)JSON";
    j += n.apActive ? "true" : "false";
    j += R"JSON(,"dasStatusSeen":)JSON";
    j += dasSeen ? "true" : "false";
    j += R"JSON(,"runtimeAllowed":)JSON";
    j += n.runtimeAllowed ? "true" : "false";
    j += R"JSON(,"pressInFlight":)JSON";
    j += inFlight ? "true" : "false";
    j += R"JSON(,"warningEpisodes":)JSON";
    j += n.warningEpisodes;
    j += R"JSON(,"pressesThisEpisode":)JSON";
    j += n.pressesThisEpisode;
    j += R"JSON(,"maxPressesPerEpisode":)JSON";
    j += maxPresses;
    j += R"JSON(,"sequenceState":")JSON";
    j += n.sequenceState;
    j += R"JSON(","native045Seen":)JSON";
    j += n.native045Seen ? "true" : "false";
    j += R"JSON(,"native045AgeMs":)JSON";
    j += nativeAge;
    j += R"JSON(,"nativeCounter":)JSON";
    j += n.nativeCounter;
    j += R"JSON(,"dasStatusAgeMs":)JSON";
    j += dasAge;
    j += R"JSON(,"blockedReason":")JSON";
    j += n.blockedReason;
    j += R"JSON(","runtimeBlock":")JSON";
    j += block;
    j += R"JSON("})JSON";
}
```

`handleStatus` 里 `appendWheelDndDiagJson(j, now);`（后面紧跟 `appendClone27DiagJson` 的那一处）之后加一行 `appendRightWheelPressDiagJson(j, now);`。

- [ ] **Step 7: `src/main.cpp` 的 tick**

`appClone27Tick` 的说明注释之前新增。函数体的注释里不要出现 `canActive` 这个词，合约测试按文本查它：

```cpp
// 3.0.0: Legacy right-wheel PRESS DND runtime gate — the single-CAN twin of
// the dual-CAN 6.1.0-beta.12 t2canRightWheelPressTick. The engine rides the
// native 0x045 stream, so it is gated on bus connectivity and its own switch
// only: the FSD-injection master switch, the defense master switch and the
// vehicle-OTA flag are deliberately absent (the TX split). The press frames
// themselves go out in mcpDashOnFrame, one beat behind the native frame.
// This tick is the single writer of setRuntimeAllowed().
static void appRightWheelPressTick()
{
    const uint32_t now = millis();
    // A plain flag, applied here on the CAN task so the engine has one owner.
    dashRightWheelPressCtrl.configure(dashRightWheelPressEnabled);
    const char *block = nullptr;
    bool abortLatched = false;
    if (!canOnline)
        block = "bus_offline";
    else if (!dashLegacyHandlerActive())
        block = "not_legacy";
    else if (dashJitterCtrl.procedureActive())
        block = "jitter_active";
    else if (dashHandler && !dashHandler->abortGuard.allowsInjection())
    {
        abortLatched = true;
        block = "abort_guard";
    }
    else if (!appDriver)
        block = "twai_unavailable";
    else
    {
        TWAIDriver *twai = static_cast<TWAIDriver *>(appDriver.get());
        if (twai->snapshotDiag().state != DashTwaiState::Running)
            block = "twai_unavailable";
    }
    dashRightWheelPressBlock = block;
    // Single-CAN discipline: the guard's block counter moves only when a
    // press was actually due (a live warning) and only on the rising edge.
    static bool s_abortBlockRecorded = false;
    const bool warningLive = dashRightWheelPressCtrl.diag.warningActive &&
                             dashRightWheelPressCtrl.diag.apActive;
    if (abortLatched && warningLive && !s_abortBlockRecorded)
        dashHandler->abortGuard.recordBlock(DashAbortGuardBlockPath::Legacy045WheelPress);
    s_abortBlockRecorded = abortLatched && warningLive;
    dashRightWheelPressCtrl.setRuntimeAllowed(block == nullptr);
    dashRightWheelPressCtrl.healTick(now);
}
```

`app_can_task` 里 `appJitterTick();` 的下一行加 `appRightWheelPressTick();`（在 `appClone27Tick();` 之前）。

- [ ] **Step 8: 跑测试，确认通过**

Run: `python3 -m unittest discover -s test -p 'test_right_wheel_press_contract.py' 2>&1 | tail -3 && python3 -m unittest discover -s test -p 'test_status_json_validity.py' 2>&1 | tail -3`
Expected: 两个都是 `OK`

Run: `pio test -e native_single_can_dashboard 2>&1 | tail -3`
Expected: `11 test cases: 11 succeeded`

- [ ] **Step 9: ESP 构建确认 tick 能编译**

Run: `scripts/pio-build.sh > /tmp/rwp-build.log 2>&1; grep -E '^(SUCCESS|FAILED)' /tmp/rwp-build.log; grep -c -E 'error:' /tmp/rwp-build.log`
Expected: 有 `SUCCESS`，没有 `FAILED`，最后一个数字是 `0`

构建重戳了界面产物，这个任务没改界面，还原它：`git checkout -- include/web/mcp2515_dashboard_ui.h`

- [ ] **Step 10: 提交**

```bash
git add include/dash_abort_guard.h include/web/mcp2515_dashboard.h src/main.cpp \
  test/test_right_wheel_press_contract.py test/test_status_json_validity.py
git commit -m "feat: wire the right-wheel press DND — RX-path press, CAN-task gate tick, /status diag, TX split"
```

---

### Task 4: 开关的存储、接口、导入导出

**Files:**
- Modify: `include/web/mcp2515_dashboard.h`（`dashSavePrefs` 约第 1637 行；加载处约第 1856 行；`/defense_config` 读取约第 3983 行、保存约第 4025 和 4087 行；设置导出约第 6718、6806、6959 行；导入约第 7286 行）
- Test: `test/test_right_wheel_press_contract.py`

**Interfaces:**
- Consumes: 任务 3 的 `dashRightWheelPressEnabled`。
- Produces: NVS 键 `def_rwp`；`/defense_config` 的读取字段和保存参数 `right_wheel_press`；设置导出 / 导入字段 `defense.rightWheelPress`。

- [ ] **Step 1: 写失败的合约测试**

追加到测试类末尾：

```python
    # ── switch: storage, API, settings backup ────────────────────────────

    def test_switch_persists_under_its_own_key_and_defaults_off(self) -> None:
        self.assertIn("static bool dashRightWheelPressEnabled = false;", self.dash)
        self.assertIn('prefs.putBool("def_rwp", dashRightWheelPressEnabled);', self.dash)
        self.assertIn('dashRightWheelPressEnabled = prefs.getBool("def_rwp", false);', self.dash)
        self.assertLessEqual(len("def_rwp"), 15)

    def test_switch_is_exposed_on_defense_config(self) -> None:
        self.assertIn(',\\"right_wheel_press\\":', self.dash)
        handler = self.dash[self.dash.index("static void handleDefenseConfig()"):]
        self.assertIn('server.hasArg("right_wheel_press")', handler)
        self.assertIn('dashRightWheelPressEnabled = dashArgTruthy(server.arg("right_wheel_press"));', handler)

    def test_switch_round_trips_through_settings_export_and_import(self) -> None:
        self.assertIn(',\\"rightWheelPress\\":', self.dash)
        self.assertIn('p.putBool("def_rwp", defense["rightWheelPress"].as<bool>());', self.dash)
        # A backup from an older version simply lacks the key: nothing happens.
        self.assertIn('if (defense["rightWheelPress"].is<bool>())', self.dash)
```

- [ ] **Step 2: 跑它，确认失败**

Run: `python3 -m unittest discover -s test -p 'test_right_wheel_press_contract.py' 2>&1 | tail -3`
Expected: `FAILED (failures=3)`

- [ ] **Step 3: 照 bit27 的位置接上**

每一处都照挨着的那行 bit27 代码的写法来写，放在它的旁边：

| 位置 | 加上的内容 |
|---|---|
| `dashSavePrefs`，`prefs.putBool("jtr_on", ...)` 之后 | `prefs.putBool("def_rwp", dashRightWheelPressEnabled);` |
| 加载处，`dashJitterEnabled = prefs.getBool("jtr_on", false);` 之后 | `dashRightWheelPressEnabled = prefs.getBool("def_rwp", false);` |
| `/defense_config` 读取，`"jitter"` 字段之后 | `"right_wheel_press":` + `dashRightWheelPressEnabled ? "true" : "false"` |
| `handleDefenseConfig` 开头的 `server.hasArg(...)` 列表 | `server.hasArg("right_wheel_press") \|\|` |
| `handleDefenseConfig` 里处理 `jitter` 参数的那两句之后 | `if (server.hasArg("right_wheel_press"))` 则 `dashRightWheelPressEnabled = dashArgTruthy(server.arg("right_wheel_press"));` |
| 导出函数，`bool storedJitter = dashJitterEnabled;` 之后 | `bool storedRightWheelPress = dashRightWheelPressEnabled;` |
| 导出函数读 NVS 的那段，`storedJitter = p.getBool("jtr_on", ...)` 之后 | `storedRightWheelPress = p.getBool("def_rwp", dashRightWheelPressEnabled);` |
| 导出 JSON，`\"jitter\"` 那行之后 | `j += ",\"rightWheelPress\":" + String(storedRightWheelPress ? "true" : "false");` |
| 导入，处理 `defense["jitter"]` 的两句之后 | 见下 |

导入那两句：

```cpp
        if (defense["rightWheelPress"].is<bool>())
            p.putBool("def_rwp", defense["rightWheelPress"].as<bool>());
```

- [ ] **Step 4: 跑测试，确认通过**

Run: `python3 -m unittest discover -s test -p 'test_right_wheel_press_contract.py' 2>&1 | tail -3`
Expected: `OK`

Run: `pio test -e native_single_can_dashboard 2>&1 | tail -3`
Expected: `11 test cases: 11 succeeded`

- [ ] **Step 5: 提交**

```bash
git add include/web/mcp2515_dashboard.h test/test_right_wheel_press_contract.py
git commit -m "feat: right-wheel press DND switch — NVS def_rwp, /defense_config, settings backup"
```

---

### Task 5: 清除 bit27 克隆

**Files:**
- Delete: `include/dash_legacy_045_bit27_clone.h`、`test/test_native_legacy_045_bit27_clone/`
- Modify: `platformio.ini`、`.github/workflows/tests.yml`、`src/main.cpp`、`include/web/mcp2515_dashboard.h`、`include/dash_abort_guard.h`
- Modify: `test/test_dashboard_api_contract.py:14-15`、`:40`、`:2058-2134`；`test/test_status_json_validity.py:7-14`、`:64`、`:98-103`、`:121-135`
- Test: `test/test_right_wheel_press_contract.py`

**Interfaces:**
- Consumes: 任务 3、4 已经接手了 bit27 的全部位置。
- Produces: 仓库里不再有 bit27 克隆。NVS 键 `def_c27` 在加载时清掉一次。

- [ ] **Step 1: 写失败的合约测试**

追加到测试类末尾：

```python
    # ── retired: bit27 clone ─────────────────────────────────────────────

    def test_bit27_clone_is_gone(self) -> None:
        self.assertFalse((ROOT / "include/dash_legacy_045_bit27_clone.h").exists())
        self.assertFalse((ROOT / "test/test_native_legacy_045_bit27_clone").exists())
        for name, text in (("dash", self.dash), ("main", self.main), ("handlers", self.handlers)):
            with self.subTest(file=name):
                self.assertNotIn("Clone27", text)
                self.assertNotIn("clone27", text)
        self.assertNotIn("native_legacy_045_bit27_clone", self.ini)
        self.assertNotIn("native_legacy_045_bit27_clone", self.tests_yml)
        self.assertIn('prefs.remove("def_c27");', self.dash)
```

- [ ] **Step 2: 跑它，确认失败**

Run: `python3 -m unittest discover -s test -p 'test_right_wheel_press_contract.py' -k test_bit27_clone_is_gone 2>&1 | tail -3`
Expected: `FAIL`

- [ ] **Step 3: 删代码和配置**

用 `grep -n -i 'clone27\|bit27' <文件>` 逐个文件找，全删：

- `git rm` 头文件，`git rm -r` 测试目录。
- `platformio.ini`：删 `[env:native_legacy_045_bit27_clone]` 整段，删 `[env:native]` 忽略列表里的那一行。
- `tests.yml`：删矩阵里的 `- native_legacy_045_bit27_clone`。
- `src/main.cpp`：删 `appClone27Tick()` 整个函数和它的调用。
- `dash_abort_guard.h`：删 `Legacy045Bit27Clone` 枚举值和它的 `case`。
- `mcp2515_dashboard.h`：删 include、两个全局变量及其注释、接收路径里的两处喂帧和那两行注释、`appendClone27DiagJson` 及其调用、`dashSavePrefs` 里的写、`/defense_config` 的读取和保存（两个参数名）、导出导入里的三处。
- 加载处原来那行 `dashClone27Dnd = prefs.getBool("def_c27", false);` 换成下面两行（沿用本仓库清理 `apfe`、`ap_dly` 的写法）：

```cpp
    // bit27 clone DND removed in 3.0.0: drop its stored switch once.
    prefs.remove("def_c27");
```

- [ ] **Step 4: 删对应的旧合约测试**

`test/test_dashboard_api_contract.py`：删常量 `CLONE27`（第 15 行）、`cls.clone27`（第 40 行）、`test_legacy_clone27_dnd_engine_pins_reference_parameters`、`test_legacy_clone27_dnd_wiring_is_complete`、`test_legacy_clone27_tick_uses_the_jitter_permit_family` 三个方法。

`test/test_status_json_validity.py`：删 `test_clone27_diag_fragment_is_valid_json`、`test_clone27_toggle_exists_in_deployed_blob`、`test_clone27_toggle_sits_above_the_nag_dnd_area`；`_emulate` 里那条 `# name-helper call (dashLegacy045Clone27StateName & co.)` 注释改成 `# name-helper call`。模块说明里讲历史的那几句保留。

- [ ] **Step 5: 跑测试，确认通过**

Run: `python3 -m unittest discover -s test -p 'test_*.py' 2>&1 | tail -3`
Expected: `Ran 317 tests`，`OK (skipped=3)`（任务 4 结束时是 322：删了 6 个旧测试，加了 1 个）

Run: `pio test -e native_single_can_dashboard 2>&1 | tail -3 && pio test -e native 2>&1 | tail -3`
Expected: `11 test cases: 11 succeeded` 和 `128 test cases: 128 succeeded`

- [ ] **Step 6: ESP 构建确认**

同任务 3 的 Step 9（含还原界面产物）。

- [ ] **Step 7: 提交**

```bash
git add -u include src platformio.ini .github/workflows/tests.yml test
git commit -m "refactor: remove the bit27 clone DND — superseded by the right-wheel press"
```

---

### Task 6: 删除 0x045 拨杆 NAG

**Files:**
- Delete: `include/dash_legacy_stalk_nag.h`、`test/test_native_legacy_stalk_nag/`
- Modify: `include/handlers.h:20`、`:177-179`、`:442`、`:468`、`:591`、`:600-603`、`:733`、`:813-828`、`:901`
- Modify: `include/web/mcp2515_dashboard.h:230-232`、`:1541-1544`、`:1559-1561`、`:1637`、`:1857`、`:2952-3003`、`:3983-3985`、`:4026`、`:4084-4088`、`:6719`、`:6960`、`:7286-7287`
- Modify: `include/web/mcp2515_dashboard_ui.src.h:1360-1366`、`:2686`、`:3011`、`:3027`；`scripts/webui_simulator.py:72-74`、`:518`、`:842-843`
- Modify: `platformio.ini`、`.github/workflows/tests.yml`
- Modify: `test/test_dashboard_api_contract.py:14`、`:39`、`:397`、`:2017`、`:2034-2056`、`:2157-2189`、`:3128-3202`
- Modify: `include/web/mcp2515_dashboard_ui.h`（生成）
- Test: `test/test_right_wheel_press_contract.py`

**Interfaces:**
- Produces: 仓库里不再有拨杆 NAG。`legacyLateHumanReplay` 的条件变成 `dashEffectiveHwMode == 0 && nagSelected`。NVS 键 `stalk_nag` 在加载时清掉一次。

- [ ] **Step 1: 写失败的合约测试**

追加到测试类末尾：

```python
    # ── retired: 0x045 stalk NAG ─────────────────────────────────────────

    def test_stalk_nag_is_gone(self) -> None:
        self.assertFalse((ROOT / "include/dash_legacy_stalk_nag.h").exists())
        self.assertFalse((ROOT / "test/test_native_legacy_stalk_nag").exists())
        for name, text in (("dash", self.dash), ("handlers", self.handlers)):
            with self.subTest(file=name):
                for token in ("StalkNag", "stalkNag", "legacyStalk"):
                    self.assertNotIn(token, text)
        # The key name itself survives in exactly one line: the one-time wipe.
        for token in ('putBool("stalk_nag"', 'getBool("stalk_nag"',
                      '\\"stalk_nag\\"', 'server.hasArg("stalk_nag")'):
            with self.subTest(token=token):
                self.assertNotIn(token, self.dash)
        self.assertIn('prefs.remove("stalk_nag");', self.dash)
        self.assertNotIn("stalk_nag", self.simulator)
        self.assertNotIn("native_legacy_stalk_nag", self.ini)
        self.assertNotIn("native_legacy_stalk_nag", self.tests_yml)
        for surface in (self.ui, self.ui_gen):
            self.assertNotIn("def-stalk-nag-tgl", surface)
```

- [ ] **Step 2: 跑它，确认失败**

Run: `python3 -m unittest discover -s test -p 'test_right_wheel_press_contract.py' -k test_stalk_nag_is_gone 2>&1 | tail -3`
Expected: `FAIL`

- [ ] **Step 3: 删后端**

用 `grep -n -i 'stalknag\|stalk_nag\|legacyStalk' include/handlers.h include/web/mcp2515_dashboard.h src/main.cpp` 找全，逐处删：

- `git rm` 头文件和测试目录；`platformio.ini` 和 `tests.yml` 同任务 5 的做法。
- `handlers.h`：删 include；删基类的 `legacyStalkNagEnabled` 及其两行注释；删虚函数 `legacyStalkNagDiag`；删 Legacy 处理器的成员 `stalkNag`；删 `resetBionic` 里的 `stalkNag.resetRuntime();`；删 `legacyStalkNagDiag` 的重写；删 `handleMessage` 开头的 `stalkNag.setEnabled(...)`；删 `frame.id == 921` 分支里包着 `stalkNag.onDasStatus(...)` 的那个 `if (frame.dlc >= 6) { ... }` 块（共 5 行）：里面的 `handsOnState` 没有别的用处，留着会报未使用变量。
- `handlers.h` 的 `frame.id == 69` 分支：从 `const bool stalkAbortOk` 到 `framesSent++;` 的整段连同它的注释都删掉。分支里剩下的是 `if (frame.dlc < 2) return;` 起的跟车距离映射，一行不动。
- `mcp2515_dashboard.h`：删全局变量 `dashLegacyStalkNagSwitch` 及注释；`legacyStalkNag` 和 `legacyLateHumanReplay` 两行换成一行 `const bool legacyLateHumanReplay = dashEffectiveHwMode == 0 && nagSelected;`，并把它上面那段讲让位的注释改成一句「Legacy 选了非零模式就启用」；删 `dashHandler->legacyStalkNagEnabled = ...` 及注释；删保存和加载。
- 加载处原来那行换成两行：上一行是注释 `// 0x045 stalk NAG removed in 3.0.0: drop its stored switch once.`，下一行是 `prefs.remove("stalk_nag");`。
- `/status` 的 `builtInNag` 对象：删 `stalkActive`、`legacyStalkDiag` 两个变量和它们的注释；删键 `stalkSwitch`、`stalkArmed`、`stalkPressPending`、`stalkReleasePending`、`stalkTemplateValid`、`stalkPressTxOk`、`stalkReleaseTxOk`、`stalkBlockedOuterGate`；其余几处三目运算符去掉 stalk 分支，保留另外两个分支原样（`implementation` 直接是 `legacyNagPath ? ... : ...`，`modeName` 的条件是 `legacyNagPath && dashNagMode != 0`）。
- `/defense_config` 的读取字段 `stalk_nag`、保存参数、导出导入里的 `stalkNag` 都删。

- [ ] **Step 4: 删界面行和模拟器字段，重新生成界面产物**

`mcp2515_dashboard_ui.src.h`：删「0x045 拨杆 NAG」那一行开关和它下面那条 `hint warn`（6 行）；`loadDefenseConfig` 里删 `var snTgl=...` 那行；`saveDefenseConfig` 里删 `var snTgl=...` 和 `stalk_nag:...` 两行。

`scripts/webui_simulator.py`：`SimState.__init__` 里，把 `self.stalk_nag = False` 连同它上面两行注释删掉，在 `self.hw3_slew = False` 上面留一行注释 `# v1.20.10: HW3 slew limit decoupled from the defense master (NVS h3_slw).`；删 `/defense_config` 读取和保存里的两处。

然后 `python3 scripts/update_ota_build_timestamp.py`，退出码 0。

- [ ] **Step 5: 改旧合约测试**

`test/test_dashboard_api_contract.py`：

- 删常量 `STALK_NAG`（第 14 行）、`cls.stalk_nag`（第 39 行）、第 397 和 2017 行的两个 token。
- 删 `test_legacy_stalk_nag_tx_is_gated_by_ota_and_abort_guard` 整个方法。
- `test_phase3_defense_ui_has_7_toggles`：`toggles` 列表里去掉 `'id="def-stalk-nag-tgl"'`，断言改成 `len(toggles) == 6`，方法名和说明里的 7 改成 6。
- `test_phase3_defense_ui_explains_independent_nag`：删两条 `assertIn`，换成 `self.assertNotIn("0x045 拨杆 NAG", self.ui)` 和 `self.assertNotIn("检测到 AP 6→1 且 Hands=3", self.ui)`。
- `test_stalk_nag_switch_and_slew_decoupling_contract` 改名为 `test_hw3_slew_decoupling_contract`，说明改成只讲 slew。删掉其中所有 stalk 相关的断言：`server.hasArg("stalk_nag")`、NVS 读写两句、`nagSelected && !legacyStalkNag`、`\"stalk_nag\"`、界面上的两处 `def-stalk-nag-tgl` 和 `stalk_nag:snTgl...`、`d.stalk_nag`、模拟器的两个 token。其余断言原样保留。

- [ ] **Step 6: 跑测试，确认通过**

Run: `python3 -m unittest discover -s test -p 'test_*.py' 2>&1 | tail -3`
Expected: `Ran 317 tests`，`OK (skipped=3)`（删了 1 个旧测试，加了 1 个，总数和任务 5 结束时一样）

Run: `pio test -e native_legacy 2>&1 | tail -3 && pio test -e native_single_can_dashboard 2>&1 | tail -3`
Expected: `82 test cases: 82 succeeded` 和 `11 test cases: 11 succeeded`

- [ ] **Step 7: ESP 构建确认，然后提交**

同任务 3 的 Step 9，但构建之后不要还原界面产物：这个任务改了界面，把构建生成的新 `.h` 一起提交。

```bash
git add -u include src scripts platformio.ini .github/workflows/tests.yml test
git commit -m "refactor: remove the 0x045 stalk NAG — superseded by the right-wheel press"
```

---

### Task 7: 界面：开关、状态横条、诊断表

**Files:**
- Modify: `include/web/mcp2515_dashboard_ui.src.h`（样式约第 425 行；首页约第 742 行；防护页约第 1296、1334–1340 行；`experimentSummary` 约第 2063 行；`I18N` 字典约第 2076 行；`updateDefensePage` 约第 2617 和 2667 行；`loadDefenseConfig` 约第 2687、2709 行；`saveDefenseConfig` 约第 3012、3028 行）
- Modify: `scripts/webui_simulator.py`
- Modify: `include/web/mcp2515_dashboard_ui.h`（生成）
- Test: `test/test_right_wheel_press_contract.py`、`test/test_status_json_validity.py`、`test/test_dashboard_api_contract.py`（`test_phase3_defense_ui_has_7_toggles` 的列表加回新开关，断言回到 7）

**Interfaces:**
- Consumes: `/status` 的 `rightWheelPressDiag`（任务 3）、`/defense_config` 的 `right_wheel_press`（任务 4）。
- Produces: 界面 `id`：`def-right-press-tgl`、`rp-gate-bar`、`rp-gate-text` 和 `GRID_CELLS` 的 7 个。JS 函数 `gateText(code)`、`paintEngBar(barId, textId, cls, text, code)`。模拟器参数 `--hw <0|1|2>`、`--right-wheel-press`，以及地址参数 `?page=<页面 id>&lang=<zh|en>`。

- [ ] **Step 1: 写失败的合约测试**

追加到测试类末尾：

```python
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
        bar = self._grid_region()[self._grid_region().index("if(!rp.enabled) paintEngBar"):]
        self.assertLess(bar.index("rp.runtimeBlock"), bar.index("rp.disarmed"))
        self.assertLess(bar.index("rp.disarmed"), bar.index("rp.pressInFlight"))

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
```

`test/test_status_json_validity.py` 的 `DeployedBlobContractTests` 里加：

```python
    def test_right_wheel_press_block_is_in_the_blob_above_the_nag_cards(self) -> None:
        for token in ("def-right-press-tgl", "rp-gate-bar", "rp-gate-text", "rp-blocked-reason"):
            self.assertIn(token, self.blob)
        self.assertLess(self.blob.index("def-right-press-tgl"), self.blob.index("nag-mode-select"))
```

`DeployedBlobContractTests` 的类说明现在讲的是 clone27，改成讲右滚轮这一块。

- [ ] **Step 2: 跑它，确认失败**

Run: `python3 -m unittest discover -s test -p 'test_right_wheel_press_contract.py' 2>&1 | tail -3`
Expected: `FAILED (errors=4, failures=4)`：8 个新测试全部失败

- [ ] **Step 3: 样式**

把来源仓库 `include/web/mcp2515_dashboard_ui.src.h` 第 522–535 行那一组 `.eng-status` 规则（连同它上面三行注释）原样搬过来，插在 `.gate-bar {` 那条规则之前。只改一处：`.eng-status code` 的字体从 `var(--font-mono)` 换成本文件已有的 `'SF Mono', 'Courier New', monospace`。

- [ ] **Step 4: 防护页的 HTML**

把 bit27 那一段整体换掉：从 `<!-- v2.10: 状态克隆免打扰上移至 ...` 这条注释起，到它的 `hint warn` 那一行为止，换成下面这段。静态标签保持中文，不加 `data-i18n`：

```html
  <!-- 3.0.0: Legacy 右滚轮按压免打扰（移植双CAN 6.1.0-beta.12）。占原 bit27
       状态克隆开关的位置：先于全部 NAG 家族开关展示。横条写明是哪道闸拦着。 -->
  <div class="setting-row">
    <div>
      <div class="setting-name">Legacy 右滚轮按压免打扰 <span class="exp-badge">实验</span></div>
      <div class="setting-desc">提醒出现时按住右滚轮中央键：每个原生滚轮帧后跟一帧按压，每轮最多 6 帧。按压会弹出车机中央键菜单，约 3–4 秒消失。只对 Legacy 车型生效；独立于 FSD 注入总开关；默认关。</div>
    </div>
    <label class="tgl"><input type="checkbox" id="def-right-press-tgl" onchange="saveDefenseConfig()"><div class="tgl-track"></div></label>
  </div>
  <div class="eng-status eng-off" id="rp-gate-bar"><span class="led"></span><span id="rp-gate-text">--</span></div>
  <div class="diag-grid" style="margin:6px 0 4px">
    <div class="diag-item"><span class="lbl">告警状态</span><span class="v-dim" id="rp-hands-state">--</span></div>
    <div class="diag-item"><span class="lbl">原生 0x045</span><span class="v-dim" id="rp-native-045">--</span></div>
    <div class="diag-item"><span class="lbl">状态/本轮按压帧/上限</span><span class="v-dim" id="rp-sequence-state">--</span></div>
    <div class="diag-item"><span class="lbl">按下帧/按住中/发送失败</span><span class="v-dim" id="rp-click-counts">--</span></div>
    <div class="diag-item"><span class="lbl">回声/动作帧</span><span class="v-dim" id="rp-echo-state">--</span></div>
    <div class="diag-item"><span class="lbl">提醒轮次/自愈</span><span class="v-dim" id="rp-episode-state">--</span></div>
    <div class="diag-item"><span class="lbl">阻断原因</span><span class="v-dim" id="rp-blocked-reason">--</span></div>
  </div>
```

同一次编辑里改三句说明，文字用 Step 1 测试里的那三句：首页「模块总开关」的 `setting-desc`；防护页「FSD 防护总开关」的 `setting-desc`；防护页那张卡片的 `card-subtitle`（现在写的是「其他防护仍由总开关控制」，已经不准）。

- [ ] **Step 5: 界面脚本**

`function updateDefensePage(d){` 之前加两个函数和一张表：

```js
// Plain-language gate reasons. Keys are the codes /status emits (the
// engine's blockedReason and the tick's runtimeBlock); values are the zh
// wording that T() translates.
var GATE_TEXT={
  disabled:'开关未开启', ap_inactive:'AP 未激活', warning_clear:'提醒已消失', idle:'待命',
  warn_flicker:'提醒闪回·稳定等待中', disarmed:'连续发送失败已停用', runtime:'被闸门拦截',
  waiting_native:'等待原生帧', armed:'按压中', episode_limit:'本轮按压帧已用完',
  bus_offline:'总线离线', not_legacy:'当前不是 Legacy 车型', jitter_active:'防甩程序占用 0x045',
  abort_guard:'Abort Guard 锁止', twai_unavailable:'CAN 发送器未就绪'
};
function gateText(code){ if(!code) return '--'; var k=String(code); return GATE_TEXT.hasOwnProperty(k)?T(GATE_TEXT[k]):k; }
function paintEngBar(barId,textId,cls,text,code){
  var bar=$(barId); if(!bar) return;
  bar.className='eng-status '+cls;
  $(textId).innerHTML=code?T(text)+' <code>'+code+'</code>':T(text);
}
```

`updateDefensePage` 里 `  var dot=$('def-dot');` 那一行之前加：

```js
  var rp=d.rightWheelPressDiag||{};
  setText('rp-hands-state',rp.dasStatusSeen?('AP'+(rp.apState!=null?rp.apState:'--')+' · '+T('手部')+(rp.handsState!=null?rp.handsState:'--')+' · '+(rp.warningActive?T('告警'):T('等待'))+(rp.disarmed?(' · '+T('已解除')):((rp.enabled&&!rp.runtimeAllowed&&rp.runtimeBlock)?(' · '+T('闸门拦截')):''))):T('等待 0x399'));
  setText('rp-native-045',rp.native045Seen?((rp.native045AgeMs||0)+' ms · C'+Number(rp.nativeCounter||0).toString(16).toUpperCase()):T('等待原生 0x045'));
  setText('rp-sequence-state',(rp.sequenceState||'idle')+' / '+(rp.pressesThisEpisode||0)+' / '+(rp.maxPressesPerEpisode!=null?rp.maxPressesPerEpisode:6));
  setText('rp-click-counts',(rp.pressed||0)+' / '+(rp.pressInFlight?1:0)+' / '+(rp.txFail||0));
  setText('rp-echo-state',(rp.echoSuppressed||0)+' / '+(rp.actionFrameSkipped||0));
  setText('rp-episode-state',(rp.warningEpisodes||0)+' / '+(rp.disarmHeals||0));
  setText('rp-blocked-reason',gateText(rp.blockedReason));
  var rpGate=rp.runtimeBlock?(gateText(rp.runtimeBlock)+' ('+rp.runtimeBlock+')'):'';
  if(!rp.enabled) paintEngBar('rp-gate-bar','rp-gate-text','eng-off','右滚轮按压免打扰：开关未开启','');
  else if(rp.runtimeBlock) paintEngBar('rp-gate-bar','rp-gate-text','eng-blocked','右滚轮按压免打扰：被闸门拦截',rpGate);
  else if(rp.disarmed) paintEngBar('rp-gate-bar','rp-gate-text','eng-blocked','右滚轮按压免打扰：连续发送失败，已自动停用（约 0.8 秒后自恢复）',gateText(rp.blockedReason));
  else if(rp.pressInFlight) paintEngBar('rp-gate-bar','rp-gate-text','eng-warn','右滚轮按压免打扰：按键按下中','');
  else paintEngBar('rp-gate-bar','rp-gate-text','eng-ok','右滚轮按压免打扰：运行中','');
```

其余五处小改：

- `loadDefenseConfig`：`var c27Tgl=$('def-clone27-tgl');if(c27Tgl)c27Tgl.checked=!!d.clone27_dnd;` 换成 `var rpTgl=$('def-right-press-tgl');if(rpTgl)rpTgl.checked=!!d.right_wheel_press;`；`var exp=(...)` 里加 `||d.right_wheel_press`。
- `saveDefenseConfig`：`var c27Tgl=$('def-clone27-tgl');` 换成 `var rpTgl=$('def-right-press-tgl');`；`clone27_dnd:...` 那行换成 `right_wheel_press:rpTgl&&rpTgl.checked?'1':'0',`。
- `experimentSummary`：`flags.push('AP/EAP');` 之后加 `var rwp=$('def-right-press-tgl');` 和 `if(rwp&&rwp.checked)flags.push('右滚轮免打扰');`。
- `I18N` 字典里加一段（注释 `// Right-wheel press DND (3.0.0)`），内容是 Step 1 测试列出的全部中文对应的英文项。先查重：字典里已经有 `'运行中':`，不要重复加。英文用这些：

| 中文 | 英文 |
|---|---|
| 开关未开启 | Switch is off |
| AP 未激活 | AP inactive |
| 提醒已消失 | Warning cleared |
| 待命 | Idle |
| 提醒闪回·稳定等待中 | Warning flickered, settling |
| 连续发送失败已停用 | Disabled after repeated TX failures |
| 被闸门拦截 | Blocked by a gate |
| 等待原生帧 | Waiting for a native frame |
| 按压中 | Pressing |
| 本轮按压帧已用完 | Press budget for this round used up |
| 总线离线 | Bus offline |
| 当前不是 Legacy 车型 | Vehicle is not Legacy |
| 防甩程序占用 0x045 | Anti-jerk procedure owns 0x045 |
| Abort Guard 锁止 | Abort Guard latched |
| CAN 发送器未就绪 | CAN transmitter not ready |
| 右滚轮按压免打扰：开关未开启 | Right-wheel press DND: switch is off |
| 右滚轮按压免打扰：被闸门拦截 | Right-wheel press DND: blocked by a gate |
| 右滚轮按压免打扰：连续发送失败，已自动停用（约 0.8 秒后自恢复） | Right-wheel press DND: disabled after repeated TX failures (self-heals in about 0.8 s) |
| 右滚轮按压免打扰：按键按下中 | Right-wheel press DND: button held |
| 右滚轮按压免打扰：运行中 | Right-wheel press DND: running |
| 手部 | Hands |
| 告警 | Alert |
| 等待 | Waiting |
| 等待 0x399 | Waiting for 0x399 |
| 等待原生 0x045 | Waiting for native 0x045 |
| 已解除 | Disarmed |
| 闸门拦截 | Gate blocked |

- [ ] **Step 6: 模拟器**

`scripts/webui_simulator.py` 四处改动：

1. `SimState.__init__`：`self.hw3_slew = False` 之后加 `self.right_wheel_press = False`。加一个方法，`status()` 的返回字典里加一项 `"rightWheelPressDiag": self.right_wheel_press_diag(),`：

```python
    def right_wheel_press_diag(self) -> dict[str, Any]:
        """Sample rightWheelPressDiag (engine running, no warning)."""
        return {
            "enabled": self.right_wheel_press, "disarmed": False, "handsState": 2,
            "pressed": 126, "txFail": 0, "echoSuppressed": 0, "actionFrameSkipped": 34,
            "disarmHeals": 0, "apState": 6, "warningActive": False, "apActive": True,
            "dasStatusSeen": True, "runtimeAllowed": self.right_wheel_press,
            "pressInFlight": False, "warningEpisodes": 21, "pressesThisEpisode": 0,
            "maxPressesPerEpisode": 6, "sequenceState": "idle",
            "native045Seen": True, "native045AgeMs": 85, "nativeCounter": 9,
            "dasStatusAgeMs": 320, "blockedReason": "idle",
            "runtimeBlock": "" if self.hw == 0 else "not_legacy",
        }
```

2. `/defense_config` 的读取加 `"right_wheel_press": STATE.right_wheel_press,`；保存加 `if "right_wheel_press" in form:` 则 `STATE.right_wheel_press = self.form_bool(form["right_wheel_press"])`。
3. 顶层加 `def with_shot_bootstrap(html: str, qs: dict) -> str:`：没有 `page` 参数时原样返回 `html`；有的话在 `</body>` 前插入一段脚本，页面加载后先 `if (typeof hideDisclaimer==='function') hideDisclaimer();`，`lang` 是 `en` 时调一次 `toggleLanguage()`，最后 `showPage('<page>')`。`page` 只接受字母、数字、下划线、连字符，最长 32 个字符，否则原样返回。`do_GET` 的 `/` 分支改成 `self.send_text(with_shot_bootstrap(HTML, qs), "text/html; charset=utf-8")`。
4. `main()` 加两个参数：`--hw`（整数，默认 1，启动后 `STATE.hw = args.hw`）和 `--right-wheel-press`（`store_true`，启动后 `STATE.right_wheel_press = True`）。

- [ ] **Step 7: 生成界面产物，跑检查和测试**

Run: `python3 scripts/update_ota_build_timestamp.py && python3 - <<'PY'
import re, pathlib
src = pathlib.Path("include/web/mcp2515_dashboard_ui.src.h").read_text(encoding="utf-8")
blocks = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", src, re.S)
pathlib.Path("/tmp/ui-inline-check.js").write_text("\n;\n".join(blocks), encoding="utf-8")
PY
node --check /tmp/ui-inline-check.js && echo "node --check: OK"`
Expected: `node --check: OK`

Run: `python3 -m unittest discover -s test -p 'test_*.py' 2>&1 | tail -3`
Expected: 全绿时是 `Ran 326 tests`，`OK (skipped=3)`。此刻只有 `test_phase3_defense_ui_has_7_toggles` 会失败，原因是它的列表少一项：把 `'id="def-right-press-tgl"'` 加回列表，断言改回 `len(toggles) == 7`，方法名和说明里的 6 改回 7，再跑到全绿。

- [ ] **Step 8: 截图目检**

```bash
python3 scripts/webui_simulator.py --port 8088 --hw 0 --right-wheel-press     # 留在后台
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
"$CHROME" --headless=new --disable-gpu --hide-scrollbars --window-size=390,2400 --virtual-time-budget=5000 --screenshot=/tmp/rwp-390-zh.png "http://127.0.0.1:8088/?page=pg-defense"
"$CHROME" --headless=new --disable-gpu --hide-scrollbars --window-size=390,2400 --virtual-time-budget=5000 --screenshot=/tmp/rwp-390-en.png "http://127.0.0.1:8088/?page=pg-defense&lang=en"
"$CHROME" --headless=new --disable-gpu --hide-scrollbars --window-size=1280,1700 --virtual-time-budget=5000 --screenshot=/tmp/rwp-1280-zh.png "http://127.0.0.1:8088/?page=pg-defense"
"$CHROME" --headless=new --disable-gpu --hide-scrollbars --window-size=1280,1700 --virtual-time-budget=5000 --screenshot=/tmp/rwp-1280-en.png "http://127.0.0.1:8088/?page=pg-defense&lang=en"
```

逐张看这四张图，要同时满足：新的一块在 slew 开关下面、NAG 卡片上面；横条是绿色的「右滚轮按压免打扰：运行中」；7 格的值和模拟器给的一致：`AP6 · 手部2 · 等待`、`85 ms · C9`、`idle / 0 / 6`、`126 / 0 / 0`、`0 / 34`、`21 / 0`、阻断原因「待命」；英文图里横条和格子里的动态文字是英文（静态标签本来就是只有中文）；390 宽下没有横向溢出、文字没有被截断；bit27 和拨杆的行都不在了。不满足就改界面源文件，回到 Step 7。看完停掉模拟器。

- [ ] **Step 9: ESP 构建并提交**

同任务 3 的 Step 9，构建之后不要还原界面产物。提交界面源文件、生成的 `.h`、模拟器和测试：

```bash
git add include/web/mcp2515_dashboard_ui.src.h include/web/mcp2515_dashboard_ui.h \
  scripts/webui_simulator.py test/test_right_wheel_press_contract.py \
  test/test_status_json_validity.py test/test_dashboard_api_contract.py
git commit -m "feat: defense page — right-wheel press DND switch, gate status bar, diagnostic grid; TX-split copy"
```

---

### Task 8: 文档、总门禁、实车构建

**Files:**
- Modify: `CHANGELOG.md`（`## [3.0.0-rc.1]` 一段）、`docs/legacy-045-stalk-nag-port.md`（文件开头）
- Test: `test/test_right_wheel_press_contract.py`
- Create（不提交）: `release-assets-3.0.0-rc1/`（8 件资产、`SHA256SUMS`、`README.md`）

- [ ] **Step 1: 写失败的测试**

追加到测试类末尾：

```python
    # ── release notes ────────────────────────────────────────────────────

    def test_release_notes_section_is_english(self) -> None:
        start = self.changelog.index(f"## [{self.version}]")
        section = self.changelog[start:self.changelog.index("\n## [", start + 1)]
        self.assertGreater(len(section), 400)
        cjk = any(0x3000 <= ord(ch) <= 0x9FFF or 0xFF00 <= ord(ch) <= 0xFFEF for ch in section)
        self.assertFalse(cjk, "release notes must be English only")
```

Run: `python3 -m unittest discover -s test -p 'test_right_wheel_press_contract.py' -k test_release_notes_section_is_english 2>&1 | tail -3`
Expected: `FAIL`（占位的那一句不到 400 个字符）

- [ ] **Step 2: 写发布说明和文档说明**

把 `CHANGELOG.md` 里 `## [3.0.0-rc.1]` 下面那句占位换成一页英文说明，分 Added、Removed、Changed 三节，必须讲到：

- Added：Legacy 右滚轮按压免打扰（引擎是与 dual-CAN 6.1.0-beta.12 逐字节相同的副本）；动作形态（每个空闲原生 0x045 帧后跟一帧按压，每轮最多 6 帧）；已知代价（按压会弹出车机中央键菜单，3–4 秒消失）；只对 Legacy 车型生效；默认关；开关在防护页，`/defense_config right_wheel_press`，NVS `def_rwp`。
- Added：TX 分路（FSD 注入总开关不再管这个免打扰；列出生效条件）；状态横条和 7 行诊断表；`/status rightWheelPressDiag`，含本仓库多出来的 `runtimeBlock`。
- Removed：bit27 克隆和拨杆 NAG，各自的原因和被取代的方式；消失的接口字段（`clone27_dnd`、`legacy_045_bit27_clone`、`stalk_nag`、`clone27Diag`、导出里的 `clone27Dnd` 和 `stalkNag`、`builtInNag` 里的 stalk 键）。
- Changed：两个总开关的说明文字。
- 升级提示：两个旧开关的存储值在升级时清掉；原来开着它们的用户需要自己打开新开关。
- 这是候选版本，本段的实车结论在验证之后才写。不写「已验证」。

`docs/legacy-045-stalk-nag-port.md` 最上面加：

```markdown
> **Retired in 3.0.0 (2026-11-26).** The 0x045 stalk NAG was removed from the firmware together with the bit27 clone. The Legacy nag defense is now the right-wheel press DND (`include/dash_legacy_wheel_045_press.h`). This document is kept as history only.
```

- [ ] **Step 3: 跑测试，确认通过，然后提交文档**

Run: `python3 -m unittest discover -s test -p 'test_*.py' 2>&1 | tail -3 && python3 scripts/check_release_metadata.py`
Expected: `Ran 327 tests`，`OK (skipped=3)`，以及 `release-metadata check passed for version 3.0.0-rc.1`。用例数差一个都要查明原因。

```bash
git add CHANGELOG.md docs/legacy-045-stalk-nag-port.md test/test_right_wheel_press_contract.py
git commit -m "docs: 3.0.0-rc.1 release notes; retire the stalk-NAG port document"
```

先提交文档、再做最后的构建：构建戳里的提交短号取的是构建时的 `HEAD`，这样它正好等于最终 `HEAD~1`。

- [ ] **Step 4: 总门禁，顺序不能换**

原生测试全矩阵：

```bash
for e in native native_dashboard native_single_can_dashboard native_log_buffer \
  native_mcp2515_recovery native_nag native_injection_after_ap native_plugin_engine \
  native_hw3 native_hw4 native_legacy native_legacy_speed native_abort_guard \
  native_helpers native_twai native_reactive_nag native_epas_late_echo \
  native_wheel_dnd native_jitter native_right_wheel_press; do
  printf '### %s: ' "$e"; pio test -e "$e" 2>&1 | grep -E 'test cases:|FAILED|error:' | tr '\n' ' '; echo
done
```

Expected: 20 个环境都是 `succeeded`，合计 699 个用例。基线是 21 个环境 698 个：少了拨杆的 8 个和 bit27 的 16 个，多了右滚轮的 25 个。

然后依次：

- `clang-format --dry-run --Werror --style=file include/dash_abort_guard.h include/web/mcp2515_dashboard.h include/handlers.h src/main.cpp test/test_native_right_wheel_press/test_right_wheel_press.cpp`，没有输出。
- 任务 7 Step 7 的 `node --check`，`OK`。
- `scripts/pio-build.sh > /tmp/rwp-build.log 2>&1; grep -E '^(SUCCESS|FAILED)' /tmp/rwp-build.log; grep -c -E 'error:' /tmp/rwp-build.log`，有 `SUCCESS`、没有 `FAILED`、计数是 `0`。
- `python3 scripts/check_flash_artifacts.py`，通过。

- [ ] **Step 5: 提交界面产物**

```bash
git add include/web/mcp2515_dashboard_ui.h
git commit -m "chore(ui): regenerate dashboard blob at v3.0.0-rc.1 HEAD (stamp discipline)"
```

这个提交只含界面产物。如果构建没有改动它（`git status --short include/web/mcp2515_dashboard_ui.h` 是空的），跳过这一步。

- [ ] **Step 6: 出实车资产**

```bash
scripts/build_release_assets.sh .pio/build/waveshare_single_can_standalone release-assets-3.0.0-rc1 3.0.0-rc.1
python3 scripts/check_flash_artifacts.py --release-only --release-dir release-assets-3.0.0-rc1 --version 3.0.0-rc.1
strings .pio/build/waveshare_single_can_standalone/firmware.bin | grep -o -E '3\.0\.0-rc\.1-waveshare_single_can_standalone-[0-9a-f]{12}-[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:]+Z' | sort -u
```

Expected: 8 件资产和 `SHA256SUMS`；校验通过；最后一行是且只是一条 `uiBuildId`，形如 `3.0.0-rc.1-waveshare_single_can_standalone-<12 位提交短号>-<UTC 时间>`，短号等于 `git rev-parse --short=12 HEAD~1`（界面产物提交之前的那个提交）。

- [ ] **Step 7: 写 `release-assets-3.0.0-rc1/README.md`**

中文，五段：这一步改了什么（三行）；`uiBuildId` 和 `firmware-waveshare-single-can.bin` 的 SHA-256；两种上板方式（在固件的 OTA 页面上传 `firmware-waveshare-single-can.bin`，入口是 `POST /update`；或者用 `flash.sh` / `merged-flash.bin` 全量烧录）；怎么退回 v2.10（用 `release-assets/` 里的同名文件再 OTA 一次）；上车之前的台架检查（开关打开后横条应显示「被闸门拦截：总线离线」，`/status` 里有 `rightWheelPressDiag`）。实车清单指向设计文档的附录 C。

- [ ] **Step 8: 推送分支并等 CI**

先问 Jordan 是否可以推送分支。同意之后：

```bash
git push -u origin feat/right-wheel-dnd-3.0.0
gh run list --repo JordanzhaoD/waveshare-single-can-firmware --branch feat/right-wheel-dnd-3.0.0 --workflow Tests --limit 1
```

Expected: `Tests` 的结论是 `success`（格式检查、Python 测试、20 个原生环境、ESP 构建都要过）。格式检查如果报了搬过来的测试文件里的别的行，把那几行的尾注释挪到语句上方，再推一次。

- [ ] **Step 9: 交给 Jordan**

`release-assets-3.0.0-rc1/` 不提交。向 Jordan 报告：分支和提交范围、`uiBuildId`、资产位置和 SHA-256、上板和回退办法、设计文档附录 C 的实车清单。更新项目记忆：第一步完成，等实车结果；实车通过之前不写第二步的计划。
