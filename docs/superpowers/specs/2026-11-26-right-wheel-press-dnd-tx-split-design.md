# 单 CAN 3.0.0 · 右滚轮按压免打扰移植 + 提醒抑制收敛 + TX 分路 — 设计

| 项 | 内容 |
|---|---|
| 日期 | 2026-11-26 |
| 状态 | 已批准（Jordan，2026-11-26）。独立审阅已完成，见附录 A 末尾。 |
| 作者 | Claude，与 Jordan 经头脑风暴定稿。标「我的取定」的是 Claude 的决定，Jordan 可以改。 |
| 项目 | `waveshare-single-can-firmware`（公开仓库 `JordanzhaoD/waveshare-single-can-firmware`，基线 v2.10 = `e67f336`） |
| 来源 | `LILYGO-T-2Can-firmware` 6.1.0-beta.12（`main` = `9a03670`，已实车验证，功能冻结） |

## 0. 一页摘要

升级到 3.0.0 后，单CAN 固件的用户会看到：

- 防护页多了一块「Legacy 右滚轮按压免打扰」：一个开关、一条状态横条、一张 7 行诊断表。默认关。
- 原来的三个提醒抑制开关全部消失：Legacy 状态克隆免打扰（bit27）、0x045 拨杆 NAG、内置 NAG 抑制。
- 首页「模块总开关」（FSD 注入总开关）关掉后，右滚轮免打扰照常工作。
- 版本号 3.0.0。分两步交付，每一步都经过 Jordan 实车验证才进入下一步，两步都通过才公开发版。

## 1. 意图与原因

双CAN 固件在 2026-11-26 用 6.1.0-beta.12 找到了唯一通过实车验证的提醒抑制：右滚轮「按住」免打扰。约 75 分钟实车，21 轮提醒、126 个按压帧、0 次发送失败，当时 FSD 注入是关着的。

单CAN 固件现在是 v2.10。它带着三个提醒抑制，没有一个在实车上被证明有效：

| 功能 | 引入版本 | 实车结论 |
|---|---|---|
| Legacy 状态克隆免打扰（bit27 克隆） | v2.0.0 | 从双CAN beta17 原样移植。同一条路线在双CAN 上已被否决：beta.06 开启后车辆大量报警。 |
| 0x045 拨杆 NAG（单次 Resume） | v1.20.10 | 双CAN 上的同款已整体删除；只交互不出力的手势累积到一定次数会被车辆判定 strike-out。 |
| 内置 NAG 抑制（Off / A / B / C） | v1.0.x 起 | Jordan：「其实一直都没有效果」。 |

Jordan 的三个决定（2026-11-26）：

1. 把双CAN 最新的右滚轮按压免打扰移植到单CAN，只考虑 Legacy 车型。
2. 把上面三个旧功能一并移除，保证链路稳定干净。
3. 移植双CAN 的 TX 分路：FSD 注入总开关不再影响免打扰。

## 2. 目标、非目标、反目标

### 目标

1. 单CAN 上有一个提醒抑制：右滚轮按压免打扰，引擎与双CAN beta.12 逐字节相同。
2. 总线上写 0x045 的只有两个：右滚轮引擎和防甩程序。写 0x370 的一个也没有。
3. 右滚轮免打扰的运行不依赖 FSD 注入总开关、防护总开关、车辆 OTA 标志中的任何一个。
4. 界面能显示右滚轮引擎的状态，以及它被哪一道闸门拦住。
5. 三个旧功能在代码、界面、接口、测试、构建配置里全部移除。
6. 除提醒抑制之外，固件行为零变化：FSD 激活注入、速度偏移、防甩、插件、声音警告抑制都不受影响。

### 非目标（这次不做）

- 左滚轮免打扰（双CAN 的另一个引擎）不移植。
- 右滚轮免打扰不适配 HW3 / HW4 车型。
- 「音量滚轮DND」「速度滚轮DND」两个 0x3C2 开关不动。它们在单CAN 板型上是空开关：发帧代码只在双CAN 板型里编译。
- 声音警告抑制、速度免打扰不动。
- 速度偏移在 FSD 注入总开关关闭时的接管（双CAN 的 A3 0x2F8 骑载）不移植。
- 录制分析脚本（`scripts/ev_can_analyzer.py`、`decode_epas_capture.py`、`crack_stalk_crc.py`）和它们的测试不动。
- 宣发素材不在本设计范围内，发版后另行处理。

### 反目标（即使技术上做成了也算失败）

- **引擎有任何改动。** 行为、时间常量、闸门语义都必须与双CAN beta.12 相同。「顺手优化」也算失败。
- **总线上出现第二个提醒抑制的发帧者。** 任何 0x370 发帧、拨杆 Resume 帧、bit27 克隆帧回来都算失败。
- **免打扰暗中依赖别的开关。** 右滚轮开着却因为别的开关关着而不工作，正是双CAN 上「总开关一关免打扰就死」和「左轮沉默两天」两个问题，不能重演。
- **实车验证之前公开发版。**
- **实车验证之前，在界面或发布说明里把它写成「已验证」。**
- **提醒抑制之外的行为发生变化。** 特别是 FSD 激活帧 0x3EE 里的 bit 19（见 §5.7 的保留边界）。
- **`/status` 的 JSON 坏掉。** v2.0.0 出过一次「一个引号让整个状态页空白」。

## 3. 约束

**来源引擎是冻结的。** Jordan 在 2026-11-26 冻结了双CAN 的两个滚轮引擎。在单CAN 这份副本上改任何东西，同样需要 Jordan 明确同意，并重新与来源对齐。

**来源事实。**

- 引擎文件：`LILYGO-T-2Can-firmware/include/dash_legacy_wheel_045_press.h`。
- SHA-256：`f1f7deb81303cc98b02ca1addbd0b55a169847fddb565ed8de67835a20ce8278`。
- 引擎代码最后一次修改在 `3a2a2bb`，冻结说明加在 `5bc0a2f`。
- 原生测试：`test/test_native_right_wheel_press/test_right_wheel_press.cpp`，485 行，22 个用例，SHA-256 `c3ff944b3499e807e87589edd4f593294be656a98be590412a78e51be0286c00`。

**两个固件面对的是同一辆车、同一条总线。** 单CAN 板接在 DAS/CH 线上，原生滚轮帧 0x045 约 100 ms 一拍，手部状态 0x399 约 0.5 s 一帧。两个固件的 CAN 任务结构相同（独立任务，优先级 18，核 0，栈 6144）。

**构建纪律（这个仓库自己的规矩）。**

- ESP 构建必须走 `scripts/pio-build.sh`，不能裸跑 `pio run`。
- 每次构建都会重戳 `include/web/mcp2515_dashboard_ui.h`（界面压缩产物），构建后必须单独提交一次。
- 界面改的是 `mcp2515_dashboard_ui.src.h`，由 `scripts/minify_dashboard.py` 生成 `.h`。
- 本地 clang-format 通过不等于 CI 通过：连续行的尾注释对齐在两个平台上判定不同，注释写在语句上方。
- 发布说明必须纯英文（`CHANGELOG.md` 的新条目就是发布说明，CI 从里面提取）。
- NVS 键名不超过 15 个字符。
- `push` 到 `main` 且 `VERSION` 是正式号时，CI 会自动打标签并公开发版。`tests.yml` 在任何分支的 push 上都会跑。

**冻结的引擎文件过不了格式检查。** 引擎源文件第 93 行的尾注释前面多了几个空格，`clang-format` 不接受。按来源仓库自己的规则和按本仓库的规则，报的都是这一行，而且是这个文件里唯一的一处；来源仓库自己的 CI 也是因此报错的。

副本必须逐字节相同，所以不能在副本里改。处理办法：把 `include/dash_legacy_wheel_045_press.h` 加进 `tests.yml` 格式检查步骤的排除列表（那里已经排除了两个界面产物），旁边注明「冻结的逐字节副本，由 SHA-256 钉住」。格式检查对这个文件本来就没有意义，它永远不该被格式化工具改写。

如果 Jordan 以后同意在来源仓库里修这一处空白，副本和哈希同步更新，再把排除项去掉。这件事不影响本次交付。

**界面的本地化机制比双CAN 弱。** 单CAN 界面没有 `data-i18n` 属性，静态标签只有中文；只有经 `T('中文')` 渲染的动态文案会查 `I18N` 字典（格式 `'中文':'English'`）。

**`/status` 的 JSON 段必须能被自动检查解析。** `test/test_status_json_validity.py` 逐行模拟 `j += …` 的拼接，每一行只能是它认得的几种写法。条件表达式要先算进一个局部变量，再写 `j += x ? "true" : "false";`。

## 4. 方案对比（已选 A）

Jordan 在 2026-11-26 选了做法 A 和两步交付。

| | 做法 A：完整对齐双CAN（已选） | 做法 B：最小接线 |
|---|---|---|
| 引擎 | 原样搬 | 原样搬 |
| 界面 | 开关 + 状态横条 + 7 行诊断表 | 只有开关 |
| `/status` | `rightWheelPressDiag`，字段名与双CAN 相同 | 同左 |
| 代价 | 界面和自动检查的工作量大一些 | 实车上引擎不动作时，界面看不出是哪道闸门 |

选 A 的理由：台架只能证明「会发对的帧」，清不清得掉提醒只有实车能证明；实车排障靠的就是横条和诊断表。双CAN 查「左轮为什么沉默」花了两天，最后是靠这两样解决的。

交付顺序上考虑过「一次做完再实车」，没选：万一出问题，分不清是移植引起的还是删除引起的。两步交付的代价是 Jordan 多跑一次短途。

## 5. 设计

### 5.1 引擎

`include/dash_legacy_wheel_045_press.h` 是来源文件的逐字节副本，不加不减，连文件头的冻结说明也原样保留。说明里提到的 `t2canRightWheelPressTick` 等名字属于来源仓库，在本仓库的对应物写在 tick 函数的注释里。

副本里有几个本仓库用不到的接口（`siblingOwnsBeat`、`observeNative045`，它们是给双CAN 的左滚轮引擎做协调用的）。保留，因为它们是冻结文件的一部分，去掉就不是逐字节副本了。

**自动检查**：一个 pytest 钉住整个文件的 SHA-256 等于上面那个值。任何人改了引擎，检查失败。

**格式检查对这个文件豁免**，原因见 §3。

引擎的要点（供理解，不要改）：

- 触发：手部状态在 [3,6] 或 [9,10]，且 AP 状态在 3–6。手部状态 2 是「手不在盘上」的常态，不是提醒，永不触发。
- 动作：提醒期间，每个空闲的原生滚轮帧后面跟一帧按压。按压帧 = 原生帧 + 中央键位（`data[4] |= 0x10`）+ 计数器加 1 + 重算 CRC8-J1850。
- 每轮提醒最多 6 帧。不发松开帧，车自己的下一帧原生帧就是松开。
- 新的一轮需要提醒先连续消失 1.5 秒。
- 连续 2 次发送失败自动停用，0.8 秒后自恢复，每 60 秒最多 3 次。
- 已知代价：每次按压车机会弹出中央键菜单，约 3–4 秒后自己消失。

### 5.2 接线

名字沿用双CAN，方便两个仓库对照。

| 东西 | 名字 | 位置 |
|---|---|---|
| 引擎实例 | `dashRightWheelPressCtrl` | `mcp2515_dashboard.h` 的全局区，取代 `dashLegacy045Clone27Ctrl` |
| 开关 | `dashRightWheelPressEnabled`，默认 `false` | 同上，取代 `dashClone27Dnd` |
| 闸门名 | `dashRightWheelPressBlock`（`const char *`，允许发帧时为空指针） | 同上，见 §5.3 |
| CAN 任务里的 tick | `appRightWheelPressTick()` | `src/main.cpp`，取代 `appClone27Tick()` |
| `/status` 段 | `appendRightWheelPressDiagJson(String &j, unsigned long now)` | `mcp2515_dashboard.h`，取代 `appendClone27DiagJson` |
| NVS 键 | `def_rwp`（命名空间 `ADunlock`） | `dashSavePrefs()` 和加载处，取代 `def_c27` |
| `/defense_config` 字段 | `right_wheel_press`（读取和保存同名） | 取代 `clone27_dnd` |
| 设置导出 / 导入 | `defense.rightWheelPress` | 取代 `clone27Dnd` |
| Abort Guard 路径 | `DashAbortGuardBlockPath::Legacy045WheelPress`，显示名 `legacy_0x045_wheel_press` | 取代 `Legacy045Bit27Clone` |
| 原生测试环境 | `native_right_wheel_press` | `platformio.ini` 和 CI 矩阵里新增 |

**接收路径（`mcpDashOnFrame`）。** 按压帧必须紧跟在原生帧后面，所以发帧发生在这里，不在 tick 里。

- `f.id == 69` 的分支里，喂完防甩程序的缓存之后：`dashRightWheelPressCtrl.onNative045(f.data, f.dlc, now, press)` 返回真时，用 `dashDriver->send(out)` 发出，再调 `recordTxResult(ok, now)`。`out` 是原帧，只替换 8 个数据字节。
- `f.id == 921` 的分支里（已有 `dashLegacyHandlerActive()` 条件）加 `dashRightWheelPressCtrl.onDasStatus(apState, handsState, now)`。
- 不要在这里手动累加发送计数或记录帧。驱动发帧后会回调 `mcpDashOnTxFrame`，它会做这两件事。

**CAN 任务里的 tick（`appRightWheelPressTick`）。** 在 `app_can_task` 里紧挨 `appJitterTick()` 之后调用，取代 `appClone27Tick()`。tick 做三件事：

1. `dashRightWheelPressCtrl.configure(dashRightWheelPressEnabled)`。双CAN 是在网页任务里调这一句；这里放到 CAN 任务里每轮调一次，让引擎只被一个任务碰。引擎在这个调用里不碰回合状态，两种放法效果相同。
2. 算闸门链（§5.3），把闸门名写进 `dashRightWheelPressBlock`，调 `setRuntimeAllowed(允许)`。
3. `healTick(now)`。

### 5.3 闸门链与 TX 分路

允许发帧的条件，全部满足才行：

| 顺序 | 条件 | 不满足时写进 `dashRightWheelPressBlock` 的代码 |
|---|---|---|
| 1 | 总线在线（`canOnline`，10 秒内有帧） | `bus_offline` |
| 2 | 当前是 Legacy 车型（`dashLegacyHandlerActive()`） | `not_legacy` |
| 3 | 防甩程序没在运行（`!dashJitterCtrl.procedureActive()`） | `jitter_active` |
| 4 | Abort Guard 没锁止（`dashHandler->abortGuard.allowsInjection()`） | `abort_guard` |
| 5 | CAN 发送器就绪（TWAI 状态为 `Running`） | `twai_unavailable` |

外加引擎自己的开关（`configure`）。**里面没有 FSD 注入总开关（`canActive`），没有防护总开关（`dashDefenseEnabled`），没有车辆 OTA 标志（`vehicleOtaActive`）。**

这就是 TX 分路在单CAN 上的全部内容。双CAN 的 TX 分路只把滚轮免打扰从 FSD 注入总开关里分了出来，其它功能照旧；这里一样。FSD 激活注入、速度偏移、防甩、插件继续受 FSD 注入总开关管，一行不改。

**和双CAN 的两处不同（都只影响诊断，不影响发帧）：**

- 双CAN 的右滚轮 tick 只给引擎一个「允许 / 不允许」，状态横条不知道是哪道闸。这里 tick 另外记下闸门名，`/status` 发给界面。这是双CAN 上已知并搁置的小瑕疵，在这里顺手避开，而且不用碰引擎。
- Abort Guard 的拦截计数：本仓库的规矩是「只有模块真的有帧要发时才记一次」（bit27 和拨杆 NAG 都这样做），避免空转的总线把计数刷大。右滚轮沿用：只在提醒正在发生、且闸门刚刚关上的那一刻记一次。

**钉住这些约定的自动检查：**

- `appRightWheelPressTick` 的函数体里不得出现 `canActive`、`dashDefenseEnabled`、`vehicleOtaActive`、`dashOtaGuardAllowInjection`、`dashOtaGuardStatus`；必须出现 `canOnline`、`dashLegacyHandlerActive()`、`dashJitterCtrl.procedureActive()`、`abortGuard`。
- `appJitterTick` 的函数体里必须有 `canActive` 和 `vehicleOtaActive`。
- `dashLegacyFsdActivationAllowed` 的函数体里必须有 `canActive`。

**界面文字跟着改。**

- 首页「模块总开关」的说明补一句：Legacy 右滚轮免打扰不受它影响，由防护页的独立开关控制。
- 防护页「FSD 防护总开关」的说明现在写的是「控制 DND / slew / BanShield 等防护项；NAG 模式独立启停」。它实际只管 BanShield 和两个空着的 0x3C2 开关。第一步先把「DND」的说法改准；第二步删掉内置 NAG 抑制后，把「NAG 模式」的说法也去掉。

### 5.4 `/status`

`rightWheelPressDiag` 对象，23 个字段与双CAN 同名同序：

`enabled`、`disarmed`、`handsState`、`pressed`、`txFail`、`echoSuppressed`、`actionFrameSkipped`、`disarmHeals`、`apState`、`warningActive`、`apActive`、`dasStatusSeen`、`runtimeAllowed`、`pressInFlight`、`warningEpisodes`、`pressesThisEpisode`、`maxPressesPerEpisode`、`sequenceState`、`native045Seen`、`native045AgeMs`、`nativeCounter`、`dasStatusAgeMs`、`blockedReason`。

外加一个本仓库才有的字段：`runtimeBlock`，字符串，内容是 §5.3 表里的闸门代码，允许发帧时为空串。

自动检查：界面读取的每个 `rp.<字段>` 都必须出现在这个对象里（双CAN 出过界面读了 `/status` 没发的字段，结果 AP 状态显示成空白的 bug）。

### 5.5 界面

位置：bit27 开关原来所在的地方，slew rate 那一行下面。第一步做完后它下面是内置 NAG 抑制的卡片；第二步做完后下面直接是「声音警告抑制」。

```
Legacy 右滚轮按压免打扰            [徽标]      [开关]
┌────────────────────────────────────────────────┐
│ ● 右滚轮按压免打扰：运行中                        │  ← 状态横条
│ 告警状态              AP6 · 手部2 · 等待          │
│ 原生 0x045            85 ms · C9                  │
│ 状态/本轮按压帧/上限    pressed / 2 / 6           │
│ 按下帧/按住中/发送失败   126 / 0 / 0               │
│ 回声/动作帧            0 / 34                      │
│ 提醒轮次/自愈           21 / 0                      │
│ 阻断原因               待命                        │
└────────────────────────────────────────────────┘
```

**从双CAN 搬过来的东西**（都在 `mcp2515_dashboard_ui.src.h`）：开关那一行、状态横条、7 个诊断格、它们的 `id`（`def-right-press-tgl`、`rp-gate-bar`、`rp-gate-text`、`rp-hands-state`、`rp-native-045`、`rp-sequence-state`、`rp-click-counts`、`rp-echo-state`、`rp-episode-state`、`rp-blocked-reason`）、`.eng-status` 一组样式、`paintEngBar` 和 `gateText` 两个函数、诊断格的填值代码（放进 `updateDefensePage(d)`）、读取和保存开关的两行。

**状态横条的五种状态**，按这个先后判断：

| 条件 | 样式 | 文字 |
|---|---|---|
| 开关没开 | 灰 | 开关未开启 |
| `runtimeBlock` 不是空串 | 红 | 被闸门拦截 + 闸门的中文名和代码 |
| 引擎自动停用中 | 红 | 连续发送失败，已自动停用（约 0.8 秒后自恢复） |
| 有按压帧正在总线上 | 黄 | 按键按下中 |
| 其它 | 绿 | 运行中 |

闸门代码和引擎「阻断原因」代码都要有中文名和英文名。

**文案**（实现者可以润色，事实不能变）：

- 名称：Legacy 右滚轮按压免打扰。
- 徽标：实车通过之前是「实验」，通过后改成「实车路径」。
- 说明：提醒出现时按住右滚轮中央键，每个原生滚轮帧后跟一帧按压，每轮最多 6 帧。按压会弹出车机中央键菜单，约 3–4 秒消失。只对 Legacy 车型生效。独立于 FSD 注入总开关。默认关。

**非 Legacy 车型**：这一块照常显示，横条显示「被闸门拦截：当前车型不是 Legacy」。不做按车型隐藏，本仓库的界面没有这个机制。

**本地化**：静态标签保持中文，与现有各行一致。所有经 `T()` 渲染的新文案都要在 `I18N` 里有英文项，并加一条自动检查。

**防护页上别的地方**：「实验项」标记的汇总里去掉随功能删除的项，加上右滚轮免打扰（开着时标记）。

### 5.6 第一步的移除：bit27 克隆和拨杆 NAG

两个都是叶子模块，整体删除。

**bit27 克隆。**

- 删 `include/dash_legacy_045_bit27_clone.h`、`test/test_native_legacy_045_bit27_clone/`、`platformio.ini` 的 `native_legacy_045_bit27_clone`、CI 矩阵里的同名项。
- `src/main.cpp`：删 `appClone27Tick()` 和它的调用。
- `mcp2515_dashboard.h`：删引擎实例、开关、`appendClone27DiagJson`、接收路径里的两处喂帧、`/defense_config` 的读取和保存（`clone27_dnd`、`legacy_045_bit27_clone`）、设置导出导入里的 `clone27Dnd`、Abort Guard 路径 `Legacy045Bit27Clone`。这些位置都由 §5.2 的新东西接替。
- 界面：删开关行和说明条。
- `scripts/webui_simulator.py`：去掉 `clone27_dnd` 和 `clone27Diag`，加上右滚轮的字段。

**拨杆 NAG。**

- 删 `include/dash_legacy_stalk_nag.h`、`test/test_native_legacy_stalk_nag/`、对应的 `platformio.ini` 环境和 CI 矩阵项。
- `handlers.h`：删基类里的 `legacyStalkNagEnabled`、`legacyStalkNagDiag()`、Legacy 处理器里的 `stalkNag` 成员、`handleMessage` 开头的 `stalkNag.setEnabled(...)`、`frame.id == 69` 分支里的拨杆调用、`frame.id == 921` 分支里的 `stalkNag.onDasStatus(...)`、`setNagMode` 里的 `stalkNag.resetRuntime()`。`frame.id == 69` 分支里其余的部分（跟车距离拨杆到速度档位的映射）保留。
- `mcp2515_dashboard.h`：删 `dashLegacyStalkNagSwitch`、NVS 键 `stalk_nag` 的读写、`dashApplyRuntimeState` 里的 `legacyStalkNag` 路由、`/defense_config` 的 `stalk_nag`、`/status` 里 `builtInNag` 对象中的拨杆分支、设置导出导入里的 `stalkNag`。
- 界面：删拨杆开关行和说明条。
- `scripts/webui_simulator.py`：去掉 `stalk_nag`。

**第一步里的临时状态。** 内置 NAG 抑制此时还在。`dashApplyRuntimeState` 里 Legacy 路由原来写的「拨杆 NAG 开着时 0x370 三种模式让位」，现在去掉让位条件，只剩「选了非零模式就启用」。第二步会把这一整段删掉。

**旧设置。** NVS 键 `def_c27`、`stalk_nag` 在加载时清掉一次（沿用本仓库清理 `apfe`、`ap_dly` 的先例）。原来开着这两个功能的用户，升级后需要自己打开右滚轮开关。

**测试。** 删除针对这两个功能的合约测试；`test_status_json_validity.py` 里 bit27 的四条检查换成右滚轮的。

**文档。** `docs/legacy-045-stalk-nag-port.md` 保留，文件开头加一段说明：该功能已于 3.0.0 移除，取代它的是右滚轮按压免打扰。

### 5.7 第二步的移除：内置 NAG 抑制

这一块埋得深，分五层删，每层删完都要构建和测试全绿再删下一层。

**第 1 层，表面。** 界面上的模式卡片（关闭 / A / B / C）、8 行 NAG 诊断表、相关文案；`/defense_config` 的读取字段（`nag_mode`、`nag_mode_name`、`nag_independent`、`nag_torque_tamper`、`bionic_steering`、`bionic_disabled`）和保存参数（`nag_mode`、`nagMode`、`nag_torque_tamper`、`bionic_steering`）；设置导出导入里的 `nagMode`、`nagTorqueTamper`、`bionicSteering`。

**第 2 层，`mcp2515_dashboard.h` 里的接线。** 全局变量（`dashBionicSteering`、`dashNagMode`、`dashNagHandler`、`dashBionicDisabled`、`dashNagTorqueTamper`、`dashNagRouteDiag` 和它的结构体）；`dashApplyRuntimeState` 里的 NAG 路由；`dashCheckNagDisabled` 和 `checkNag` 的绑定；`mcpDashOnFrame` 里把 0x370 帧转给 `dashNagHandler` 的那段；为了 NAG 模式多放进接收过滤器的帧号；`/status` 里的 `nagMode` 和 `builtInNag` 对象；`handleStatus` 里的 `dashReactiveCountersMaintenance`；两处 `dashNagHandler.resetSessionCounters()`；NVS 键 `def_bio`、`def_nag_mode`、`def_ntt` 和 8 个计数器键的读写。

**第 3 层，`handlers.h`。** `NagRuntimeDiag` 结构体；基类 `CarManagerBase` 里 NAG 相关的成员和虚函数（`bionicSteering`、`bionicDisabled`、`resetBionic`、`setNagMode`、`reactiveDiag`、`lateEchoRuntimeDiag`、`nagDiagForMode`、`nagCountersDirty`、`markNagCountersPersisted`、`bumpNagCounters`、`setNagCounters`、`resetNagCounters` 及三个 `…ReactiveCounters` 变体、`checkNag`）；Legacy 处理器里的 `reactiveHoldNag`、`lateNag`、`nag`、`nagMode` 及其辅助函数；`tick()` 里发 0x370 回放帧的那段；`handleMessage` 里 `frame.id == 880` 的整个分支；`frame.id == 921` 分支里的 NAG 部分；`NagHandler` 整个结构体；Abort Guard 路径 `Nag`。

`frame.id == 921` 分支里要留的：`APActive` 的更新、`fusedSpeedLimitRaw` 的读取、`observeSafetyApState` 的调用。右滚轮引擎需要的 `apState` 和 `handsState` 是在 `mcpDashOnFrame` 里喂的，不经过这里。

**第 4 层，头文件和编译开关。** 删 7 个头文件：`dash_epas_late_echo.h`、`dash_reactive_nag.h`、`dash_reactive_hold_nag.h`、`dash_nag_diag.h`、`dash_nag_mode.h`、`dash_nag_runtime.h`、`dash_legacy_370_echo.h`。删 `NAG_KILLER` 编译开关：`can_helpers.h` 里的开关和 `nagKillerRuntime`、`nagTorqueTamperRuntime`；`app.h` 里用它选处理器的分支和那条 `#error`；`platformio.ini` 里三个原生环境上的 `-DNAG_KILLER`；`scripts/platformio_set_profile.py` 和 `platformio_sync_profile.py` 里的已知开关列表。

**第 5 层，测试、脚本、文档。**

- 删 `test/test_native_nag/`、`test/test_native_reactive_nag/`、`test/test_native_epas_late_echo/`、`test/test_no_epas_nag_contract.py`（整份文件都是为这套功能写的保护，由 §5.8 的缺席检查接替）、对应的 `platformio.ini` 环境和 CI 矩阵项。
- `test/test_native_legacy/` 里 NAG 相关的用例（现在 82 个里有 25 个）和只有它们在用的辅助代码。
- `test_dashboard_api_contract.py` 等文件里针对这套功能的合约测试。
- `scripts/run_nag_bench.sh`：它是 NagHandler 的台架脚本，随之删除。
- 文档：`README.md`、`docs/OPERATION_MANUAL.md`（及其 html、pdf）、`docs/dashboard.md` 里提到这些功能的地方。8 份历史设计文档保留，开头加「已于 3.0.0 移除」。

**旧设置。** 上面列的 NVS 键在加载时清掉一次。

**保留边界，删的时候不能碰：**

- **FSD 激活帧 0x3EE mux1 里的 bit 19。** HW3、HW4 处理器的注释把它叫「nag suppression」，它是激活注入报文内容的一部分，和内置 NAG 抑制无关。
- HW3、HW4 处理器接收过滤器里的 880、923。只有确认没有任何别的代码读这个帧号之后才能拿掉；拿不准就留着，只改注释。
- 0x399 的 AP 状态处理、防甩程序、声音警告抑制、两个 0x3C2 开关、速度免打扰、插件引擎、录制器。
- 录制分析脚本和它们的测试（见非目标）。
- `DashAbortGuard` 本身（只去掉 `Nag` 这一个路径值）。

### 5.8 缺席检查

双CAN 的教训：声明「写入点都盖住了」之前，必须把全仓库的 `send(` 调用按帧号数一遍。这一节把它做成自动检查，新增一份 pytest 文件，第二步落地，内容是：

1. **已删除的东西不得出现。** 在 `include/`、`src/`、`scripts/`、`platformio.ini`、`.github/` 里，不得出现任何被删头文件名、被删符号（`Clone27`、`StalkNag`、`NagHandler`、`bionicSteering`、`nagKiller`、`lateNag`、`reactiveHoldNag`、`dashBuildLegacy370Echo`、`NAG_KILLER` 等）、被删接口字段、被删 NVS 键、被删界面 `id`。`CHANGELOG.md`、`docs/`、`scratch/` 不在扫描范围内。三个录制分析脚本和它们的测试也不在：`decode_epas_capture.py` 里有 `NagHandler` 字样，它解析的是历史录制，属于非目标。
2. **0x370 一个发帧点都没有。**
3. **0x045 的发帧点恰好是两个。** 数遍所有 `send(` 调用，能发出 0x045 的函数只能有 `appJitterTick`（防甩程序的合成帧）和 `mcpDashOnFrame`（右滚轮）。插件引擎是用户插件的通用发帧通道，不在这个检查的范围里，在测试的说明里写明。
4. **发到板子上的界面产物里**，被删的界面 `id` 一个都没有，新的 10 个 `id` 都在。

具体怎么写这个检查留给实现者，但这四条断言必须有，而且每一条都要验证过：故意把被删的东西加回去时，检查确实会失败。

### 5.9 测试与门禁

**第一步。**

- 原生测试：把双CAN 的 22 个用例搬过来，一个不少。改动只有两处，都不涉及逻辑：
  - 期望 CRC 的来源：双CAN 用左滚轮引擎里的 `crc8J1850`，本仓库没有那个文件，改用 `dash_jitter_procedure.h` 里的 `jitter_045::crc8J1850`。它是另一份独立实现，仍然能起到交叉验证的作用。
  - 第 379、380 两行尾注释的对齐：照原样搬过来过不了 clang-format，把这两条注释挪到语句上方。

  审阅者在两个仓库之外把这两种形态都编译运行过，都是 22 个全过。
- 合约测试（新增一份 pytest 文件）：
  - 接线完整：NVS 键的读写、`/defense_config` 的参数、`/status` 的对象、设置导出导入、接收路径的两处喂帧、tick 在 CAN 任务里紧挨 `appJitterTick`、Abort Guard 路径。
  - §5.3 的闸门约定。
  - §5.4 的字段对齐。
  - 引擎文件的 SHA-256。
  - 新文案的英文项。
- `test_status_json_validity.py`：新段能被解析成合法 JSON；发到板子上的界面产物里有右滚轮的开关、横条和 7 个诊断格，位置在 NAG 卡片上方；没有 `def-clone27-tgl` 和 `def-stalk-nag-tgl`。
- 原有的原生测试全部保持通过。

**第二步。**

- 原有的原生测试在删掉 NAG 用例之后全部通过。重点关注 `native_legacy`、`native_jitter`、`native_dashboard`、`native_single_can_dashboard`、`native_plugin_engine`、`native_hw3`、`native_hw4`。
- §5.8 的缺席检查。
- 版本号的硬钉（`test_dashboard_api_contract.py` 里有一处断言版本号）跟着更新。

**每一步共同的门禁，顺序不能换：**

1. 原生测试全绿。
2. pytest 全绿。
3. clang-format 检查。引擎文件豁免（§3）。搬过来的测试文件以 CI 上的 clang-format 为准：CI 装的版本和本机的不一样，CI 报了就按同样的办法把尾注释挪到语句上方。测试文件不受冻结约束。
4. 界面脚本做一次语法检查（`node --check`）。三元表达式里多一个右括号会让整页脚本悄悄失效，双CAN 出过。
5. ESP 构建，走 `scripts/pio-build.sh`。
6. 产物校验 `scripts/check_flash_artifacts.py`。
7. 用 `scripts/webui_simulator.py` 起界面，无头浏览器在手机宽度和 1280 宽度下各截一张防护页，中文和英文都看一遍。
8. 提交重新生成的界面产物。
9. push 分支，等 CI 全绿。

### 5.10 版本、文档、发版

- **版本号 3.0.0。** 公开固件删掉了三个已发布的功能，是不兼容变更。
- **分支上的版本号**：第一步 `3.0.0-rc.1`，第二步 `3.0.0-rc.2`，合并前改成 `3.0.0`。好处有两个：两个实车构建在 `uiBuildId` 里一眼能分清；万一分支被误合并，自动发版的流程不认带后缀的版本号，不会公开发版。如果某个门禁不接受带后缀的版本号，退回到全程 `3.0.0`，靠 `uiBuildId` 里的提交短号区分。
- **分支上的 `CHANGELOG.md` 标题要跟着版本号走。** `check_release_metadata.py` 每次 CI 都会跑，它要求 `CHANGELOG.md` 里有与 `VERSION` 完全一致的发布标题。所以第一步的标题写成 `## [3.0.0-rc.1] - 日期`，第二步改成 `rc.2`，合并前改成 `## [3.0.0] - 日期`。`## [Unreleased]` 这一行一直留着。
- **`CHANGELOG.md`** 的 3.0.0 一段，纯英文，分三部分写：
  - Added：右滚轮按压免打扰（Legacy）、TX 分路、状态横条和诊断表。
  - Removed：三个旧功能，各自被什么取代，哪些接口字段和设置导出字段没有了，HW3 / HW4 车型不再有内置的提醒抑制。
  - Changed：两个总开关的说明文字。
  - 迁移说明：原来开着旧功能的用户需要手动打开右滚轮开关。
  - 实车结论只在 Jordan 验证通过之后才写，写明验证的条件（时长、FSD 注入开关的状态）。
- **实车构建**：用本仓库现有的本地 `platformio_profile.h`（它不在版本管理里，v2.10 的实车镜像就是用它构建的），走 `scripts/pio-build.sh` 构建，再用 `scripts/build_release_assets.sh` 出一套资产。资产放在标明步骤的目录里（`release-assets-3.0.0-rc1/`、`release-assets-3.0.0-rc2/`），附 `uiBuildId` 和 SHA-256。
- **发版流程**：全部在分支 `feat/right-wheel-dnd-3.0.0` 上做。两步都通过后合并到 `main`，CI 自动打标签、构建、发版。
- **提交策略**：在功能分支上按步提交（构建戳的纪律要求每次构建后提交界面产物）。push 分支到远端、合并到 `main`，都先问 Jordan。

### 5.11 验证

**台架上能证明的**：引擎逻辑（22 个原生测试）、接线没有漏（合约测试）、`/status` 是合法 JSON、界面显示正确、固件能构建、除提醒抑制外的行为没变（原有测试）。

**台架上证明不了的**：提醒是否真的被清掉。台架没有总线。板子通电但不接车时，横条应显示「被闸门拦截：总线离线」，这是对的。

如果有第二块能发 CAN 的板子，可以做一个可选的台架回放：让它回放录下来的 0x045 和 0x399 帧，单CAN 板的 `pressed` 应该增长，发出的帧应该是原生帧加中央键位、计数器加 1、CRC 正确。有条件就做，没条件直接实车。

**实车验证清单**在附录 C。判断规则来自双CAN 的教训：

- 只算持续型提醒。短的那种约 0.5 秒自己就消失，不算数。
- 宣布通过之前先确认板子确实发了帧（`pressed` 大于 0）。
- 实车不通的时候不调引擎。先抓 `/status` 和串口日志，把情况报给 Jordan，再决定怎么办。

## 6. 我的取定清单

这些是 Claude 定的，Jordan 读文档时请顺便核对：

1. 引擎文件是来源的逐字节副本，冻结说明原样保留；用 SHA-256 钉住。
2. 引擎文件在 CI 的格式检查里豁免（§3）。其它文件照常检查。
3. `configure()` 放在 CAN 任务的 tick 里，而不是像双CAN 那样放在网页任务里。
4. tick 额外记下闸门名，`/status` 多一个 `runtimeBlock` 字段，状态横条能写明是哪道闸。这比双CAN 多做了一点。
5. Abort Guard 的拦截计数沿用本仓库的规矩，不沿用双CAN 的。
6. NVS 键名 `def_rwp`。旧的 NVS 键在加载时清掉。
7. 非 Legacy 车型不隐藏这一块，只在横条里显示被拦。
8. 徽标在实车通过前是「实验」。
9. 版本号 3.0.0，分支上用 `-rc.1`、`-rc.2`，`CHANGELOG.md` 的标题跟着改。
10. 分支名 `feat/right-wheel-dnd-3.0.0`。
11. 实车构建用现有的本地 `platformio_profile.h`，资产放 `release-assets-3.0.0-rc1/`、`-rc2/`。
12. `scripts/run_nag_bench.sh` 随功能删除；录制分析脚本保留，也不进缺席检查的扫描范围。
13. 历史设计文档保留并加移除说明，不删。
14. 8 个 NAG 计数器键和 3 个设置键一并清掉。
15. 实现计划分两份：第一份覆盖第一步，第二份等第一步实车通过后再写。
16. 提交策略：分支上按步提交；push 分支和合并都先问 Jordan。

## 7. 风险

| 风险 | 怎么防 |
|---|---|
| 移除内置 NAG 抑制时碰坏了旁边的代码，尤其是 0x3EE 的 bit 19 和 0x399 的 AP 状态处理 | 保留边界写明；原有原生测试全绿；第二步的实车冒烟要确认 FSD 激活正常 |
| 实车上引擎不动 | 状态横条写明闸门；先确认 `pressed` 是否增长，再下结论 |
| 提醒清不掉 | 不调引擎。报给 Jordan。第一个要谈的旋钮是每轮上限 6 → 8，但那等于改冻结的引擎，需要 Jordan 同意 |
| 新板子上发帧的时序和双CAN 不同 | 两个固件用同一种 TWAI 驱动和同一种任务结构；实车看 `txFail` 和 `echoSuppressed` |
| 界面在手机上排版出问题 | 两个宽度、两种语言截图目检 |
| 界面产物没提交，板子上跑的是旧界面 | 构建后单独提交；上板后核对 `uiBuildId` |
| 冻结的引擎文件让 CI 的格式检查变红 | 格式检查对这个文件豁免，由 SHA-256 钉住（§3） |
| 合约测试删多了，把还有用的检查一起删了 | 每层删完立刻跑全量；只删与被删功能直接相关的用例 |
| HW3 / HW4 用户升级后失去提醒抑制 | 发布说明写明；Jordan 已决定 |

## 8. 交付

| 步 | 内容 | 结束条件 |
|---|---|---|
| 第一步 | 右滚轮移植；删 bit27 克隆和拨杆 NAG；TX 分路；界面文字；本地构建 | §5.9 的门禁全过，CI 全绿，实车构建交到 Jordan 手上 |
| 第一步实车 | Jordan 按附录 C 验证 | 附录 C 的通过条件全部满足 |
| 第二步 | 删内置 NAG 抑制；缺席检查；文档；`CHANGELOG` | 门禁全过，CI 全绿 |
| 第二步实车 | 短途冒烟 | 附录 C 最后一段的条件满足 |
| 合并发版 | 版本号改成 `3.0.0`，补实车结论 | Jordan 点头后合并，CI 自动发版 |

第一步实车不通过时不进入第二步。此时只做诊断和报告。

## 9. 留给实现者的

- 每一处改动的具体代码。
- 新增测试和辅助函数的命名。
- 每一步内部怎么拆提交。
- 缺席检查的具体实现，只要 §5.8 的四条断言都在，并且都验证过。
- 界面文案的措辞，只要 §5.5 列的事实不变。
- `CHANGELOG` 和其它文档的英文措辞。
- 8 个 NAG 计数器键所在的命名空间，以及它们确切的读写位置。
- 清理 `test_native_legacy` 时，哪些辅助代码只被 NAG 用例使用。
- 是否能把界面里「实验项」标记的汇总整理得更简洁。

## 附录 A：读码时确认的事实

实现者可以直接依赖，也可以自己再核一遍。

**来源仓库（双CAN）。**

- 引擎的接线有三处：`mcpDashOnFrame` 里的接收路径发帧、`src/main.cpp` 的 `t2canRightWheelPressTick`、`mcp2515_dashboard.h` 里的开关、NVS、接口、界面。
- 右滚轮和左滚轮的协调代码（`setSiblingCloneFilter`、`setYieldGate`）都挂在左滚轮引擎上。右滚轮引擎本身不依赖左滚轮引擎。
- 双CAN 在实车上从 11-24 到 beta.11 只有右滚轮一个引擎在发帧（左滚轮被一道闸门挡着）。所以「只有右滚轮一个」这个组合有实车数据。
- 来源仓库 `main` 的 CI（Tests）目前是红的，至少从 11-24 起每次都失败。格式检查报 10 处，其中 1 处在冻结引擎的第 93 行，2 处在它的测试文件；python 测试和 ESP32 的各构建作业也失败；原生测试全部通过。这与本次移植无关，这里只记录，不处理。

**本仓库（单CAN）。**

- 产品的构建环境是 `waveshare_single_can_standalone`：TWAI 驱动，带界面，16 MB。
- `mcpDashOnFrame` 里 `f.id == 69` 和 `f.id == 921` 两个分支已经在收帧（防甩程序和 bit27 在用）。
- `mcpDashOnFrame` 在每个车型处理器的 `handleMessage` 开头被调用，所以右滚轮的按压帧先于处理器里其它逻辑发出。拨杆 NAG 删掉之后，处理器的 `frame.id == 69` 分支不再发帧。
- CAN 任务 `app_can_task` 里现在调 `appJitterTick()` 和 `appClone27Tick()`。
- `dashDriver` 是界面这一层持有的驱动指针，`mcpDashboardSetup` 时赋值。TWAI 驱动发帧后会回调 `onSendFrame`。
- 自己发的帧不会被 TWAI 收回来（普通模式，没有自收）。
- 现在会写 0x045 的有四个：防甩程序、拨杆 NAG、bit27 克隆，以及插件引擎这个通用通道。
- `canOnline` 在接收路径里置真，在网页任务 `handleStatus` 里 10 秒没有帧之后变假。
- `dashDefenseEnabled` 实际只管 BanShield 和两个 0x3C2 开关。
- `/status` 里有 `uiBuildId`，格式是「版本-环境-提交短号-UTC 时间」。
- OTA 的入口是 `POST /update`。
- `CHANGELOG.md` 的新段就是发布说明。

**独立审阅时核实过的。**

- §5.3 合约测试用到的锚点在现有代码里都存在。
- 接收路径不看 `canActive`，TX 分路在调度层面成立。
- 写 0x045 的发帧点与本文所列一致。
- 22 个原生用例在原始形态和改动后的形态下都通过（在两个仓库之外的临时目录里编译运行，没有改动任何仓库文件）。
- 引擎文件第 93 行在来源仓库的规则和本仓库的规则下都过不了 clang-format，本机（clang-format 22.1.8）和来源仓库的 CI（21.1.8）结果相同。

## 附录 B：移除清单总表

| 类别 | 第一步删 | 第二步删 |
|---|---|---|
| 头文件 | `dash_legacy_045_bit27_clone.h`、`dash_legacy_stalk_nag.h` | `dash_epas_late_echo.h`、`dash_reactive_nag.h`、`dash_reactive_hold_nag.h`、`dash_nag_diag.h`、`dash_nag_mode.h`、`dash_nag_runtime.h`、`dash_legacy_370_echo.h` |
| 原生测试目录 | `test_native_legacy_045_bit27_clone`、`test_native_legacy_stalk_nag` | `test_native_nag`、`test_native_reactive_nag`、`test_native_epas_late_echo`，以及 `test_native_legacy` 里的 NAG 用例 |
| pytest | bit27 和拨杆的合约测试、`test_status_json_validity.py` 里的 bit27 检查 | `test_no_epas_nag_contract.py` 整份，其余文件里的 NAG 合约测试 |
| `platformio.ini` 环境 | `native_legacy_045_bit27_clone`、`native_legacy_stalk_nag` | `native_nag`、`native_reactive_nag`、`native_epas_late_echo`，三个环境上的 `-DNAG_KILLER`，`[env:native]` 的忽略列表 |
| CI 矩阵 | 同上的两项 | 同上的三项 |
| `/defense_config` 读取 | `stalk_nag`、`clone27_dnd`、`legacy_045_bit27_clone` | `nag_mode`、`nag_mode_name`、`nag_independent`、`nag_torque_tamper`、`bionic_steering`、`bionic_disabled` |
| `/defense_config` 保存 | `stalk_nag`、`clone27_dnd`、`legacy_045_bit27_clone` | `nag_mode`、`nagMode`、`nag_torque_tamper`、`bionic_steering` |
| `/status` 字段 | `clone27Diag`，`builtInNag` 里的拨杆分支 | `nagMode`、`builtInNag` |
| 设置导出 / 导入 | `stalkNag`、`clone27Dnd` | `nagMode`、`nagTorqueTamper`、`bionicSteering` |
| NVS 键（加载时清掉） | `stalk_nag`、`def_c27` | `def_bio`、`def_nag_mode`、`def_ntt`，以及 8 个 NAG 计数器键 |
| 界面 | bit27 的开关行和说明条，拨杆的开关行和说明条 | 模式卡片、8 行 NAG 诊断表、`def-ntt-tgl` 和 `def-bionic-tgl` 相关的脚本 |
| 脚本 | `webui_simulator.py` 里的对应字段 | `webui_simulator.py` 里的对应字段，`run_nag_bench.sh`，两个 profile 脚本里的 `NAG_KILLER` |
| Abort Guard 路径 | `Legacy045Bit27Clone` | `Nag` |

## 附录 C：实车验证清单（给 Jordan）

**上车之前**

1. 板子接的是 DAS/CH 线（和双CAN 板接的是同一条）。
2. 打开 `/status`，`uiBuildId` 开头是 `3.0.0-rc.1-`，中间是这一次构建的提交短号，页面数据都显示得出来。
3. 防护页上有「Legacy 右滚轮按压免打扰」，开关、横条、7 行诊断都在。bit27 和拨杆 NAG 的开关不见了。

**第一步：右滚轮 + TX 分路**

按顺序做，每一步做完记一下 `/status` 里 `rightWheelPressDiag` 的数字。

1. **先开 FSD 注入总开关，短途。** 确认 FSD 激活、速度偏移、防甩都和升级前一样。这是确认删除没有伤到别的功能。
2. **打开右滚轮开关，跑一段有提醒的路。** 横条应是绿色「运行中」。出现提醒时：
   - 横条短暂变黄「按键按下中」；
   - 「按下帧」增长，「发送失败」是 0；
   - 提醒消失，没有红方向盘；
   - 车机弹出中央键菜单，3–4 秒自己消失。
3. **关掉 FSD 注入总开关，用车辆自己的方式激活，再跑一段。** 右滚轮的横条仍然是绿色，提醒仍然被清掉，「按下帧」继续增长。这一条证明的是 TX 分路。
4. **累计开够 1 小时左右。** 结束时记下：提醒轮次、按下帧、发送失败、自愈、阻断原因。
5. 有一次提醒没被清掉，或者出现红方向盘：当时就抓一份 `/status` 存下来，记下时间，不要动任何开关。

**怎么判通过**

- 「按下帧」大于 0。是 0 就说明板子根本没发帧，先查闸门，不谈效果。
- 提醒轮数和按下帧数对得上。每轮上限 6 帧，短提醒大约 5 帧。如果总帧数正好等于轮数乘以 6，说明每一轮都按满了。
- 没有红方向盘，没有发送失败，没有新的车辆告警。
- FSD 注入总开关开着和关着，右滚轮都工作。
- 你的实际感受：提醒有没有被压下去。

**第二步：删内置 NAG 抑制之后**

一次短途就够：FSD 激活正常，速度偏移正常，防护页上模式卡片和 NAG 诊断表不见了，其它开关都在，手机上中英文排版正常，`/status` 能正常读出来。
