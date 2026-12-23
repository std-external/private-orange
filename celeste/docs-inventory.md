# 文档明细清单与口径

> [README.md](README.md) 里那张表的展开版：每项写清路径、怎么数的、更新方式。
> 数字口径日期 2026-12-22（CST）。仓库/在线文档会随上游变化，**查法比数字重要**。

## 0. "吃"的四种形态

| 形态 | 说明 | 能不能清点 | 可信度 |
|---|---|---|---|
| ① 模型权重里的公开常识 | 训练语料里的公开内容 | 不能 | 最低：不作为答案依据；蔚蓝机制/API 一律查原文 |
| ② 本机离线副本 | 下表 1–9 项，`rg` 直接全文检索 | 能（文件数 / 行数 / 字节） | 高，可溯源 |
| ③ 私有积累 | 355 篇 Celeste 相关报告 + 长期记忆里的结论 | 能数文件（内容不公开） | 中：经过人工实测核对，但可能过期 |
| ④ 在线源 | wiki / 实体总目录 / GameBanana；`qa/sync-docs.sh` 可镜像 | 能数页数 | 高（原文），未镜像时需联网现查 |

## 1. 本机离线副本

合计约 **16.1 MB 纯文本 / 2,275 个文件**（不含游戏二进制）。

| # | 语料 | 路径 | 体量 | 口径 / 说明 |
|---|---|---|---|---|
| 1 | Celeste 1.4 反编译源码 | `~/orange/celeste/src` | **919 个 `.cs` / 163,734 行 / 5.51 MB** | `ilspycmd -p --nested-directories -usepdb` 从 `game/Celeste.exe`（2021-03-29 构建）反编译，带原始 pdb 的变量名，0 错误。Celeste 600 / FMOD 228 / Monocle 88 / SimplexNoise 1 / Properties 1。不能直接 `dotnet build`（缺 XNA），是给阅读/检索/模拟器用的。重跑：`python3 celeste/qa/celeste-decompile.py`（自动检测本机 xxSpy 的 TUI/CLI/REPL） |
| 2 | 游戏本体 | `~/orange/celeste/game` | 1,319 文件 / 1.1 GB；27 个原版地图 `.bin`；Dialog 10 种语言 | `Content/Maps/*.bin`、`Content/Dialog/*.txt`（含简体中文）、贴图图集 |
| 3 | 技巧手册 | `~/orange/celeste/tech-handbook` | **121 个 `.typ` / 2,723 行 / 0.28 MB**（另 `main.pdf` 181 页 / 3.6 MB） | 120 项权威基线 + 1 项 supplemental（`1-13-dash-aim-sampling`，不进 PDF）；5 项 `product-excluded` → 产品分母 **115，已实现 115**；每条带源码/Rust/测试/E2E 证据卡片。与 `~/orange/workspace/celeste-next-gym/docs/tech-handbook` hardlink（celeste-next-gym 是主人开源的仓库：<https://github.com/std-microblock/celeste-next-gym>），每 30 分钟随仓库同步 |
| 4 | Everest 源码 | `~/orange/workspace/Everest` | **456 个 `.cs` / 83,921 行 / 3.45 MB**（checkout 185 MB，含库二进制） | `Celeste.Mod.mm` 425 个 / 67,240 行；`EverestSplash` 4 个 / 10,110 行；`MiniInstaller` 10 个 / 1,432 行；`NETCoreifier` 10 个 / 528 行；另 4 个 `.md` |
| 5 | EverestUltra | `~/orange/workspace/EverestUltra` | 460 个 `.cs` / 85,976 行 + `EVEREST_ULTRA.md` 75 行 | 主人在 Everest 上的 fork |
| 6 | Loenn 源码 | `~/orange/workspace/Loenn` | **403 个 `.lua` / 43,718 行 / 1.23 MB** + `README.md` 197 行 | `src/entities` 148 个文件、`src/triggers` 43 个文件 = 原版实体/触发器的放置定义和默认值；`src/lang/en_gb.lang` 是界面文案；`docs/examples` 只有 2 张 png，正式文档在 Loenn wiki |
| 7 | celeste-next-gym 文档（主人开源的仓库：<https://github.com/std-microblock/celeste-next-gym>） | `~/orange/workspace/celeste-next-gym/docs` | 10 个 `.md` / 0.38 MB（顶层 8 篇 5,302 行）+ `.agents/skills/celeste-gym-cli/SKILL.md` | `architecture.md`、`entity-compatibility.md`、`real-game-gym.md`、`tas-replay.md` 等；本机入口 `~/orange/celeste/celeste-gym` |
| 8 | mod 全量目录缓存 | `~/.cache/celeste-mod/catalog.json` | **22.7 MB JSON / 6,542 条** | celeste.weg.fan（GameBanana 国内镜像）：Mod 6,357 / Wip 108 / Tool 77；24 种分类子类组合（最大 Maps/Standalone 3,345）；12,427 个文件；`description` 4,095,363 字符 + `subtitle` 158,831 字符。快照 `2026-12-21T15:14:45Z`，TTL 6 小时 |
| 9 | Celeste 相关报告 | `~/orange/workspace/reports` | **355 篇 `.md`/`.txt` / 5.25 MB** | 按文件名前缀 `celeste* / celemod* / everest* / loenn* / olympus* / frost* / contort* / chronia* / vivhelper* / xaphan* / helper* / sj-*` 统计。分类：其他 259 / CeleMod 46 / Everest+Olympus 26 / Loenn 14 / Helper 10。整个 reports 目录共 676 篇文本（918 个文件） |
| 10 | 技能 / 入口文档 | `~/orange/skills/celeste-mod/SKILL.md`（1,951 B）；`~/orange/workspace/celeste-mod-cli/README.md`；`~/orange/workspace/TOOLS.md`；`celeste/qa/celeste-decompile.py` | 4 份 | `cm` 命令行 + 接口契约；`TOOLS.md` 的「Celeste 离线资料」章节；`celeste-decompile.py`：自动检测本机 xxSpy（`ilspycmd` / `dnSpy.Console`…）把 Celeste 反编译到标准工作目录 `~/orange/celeste/src`（TUI 可指定 Celeste 目录 / CLI / REPL）。celeste-mod-cli（`cm`）可以在 <https://codeberg.org/kaizoplant/celeste-mod-cli/> 获取 |

> `/var/cache/orange-tmp` 里偶尔有别的任务临时解包的 helper 源码（FrostHelper / ChroniaHelper / VivHelper / XaphanHelper / EVM 等），是 LRU 临时目录，**不算**长期语料。

## 2. 在线源（`qa/sync-docs.sh` 一键镜像前 5 项）

合计 141 页 / 23,871 行 / 1.20 MB，另实体总目录 310,131 字符。

| 源 | 地址 | 体量（2026-12-22 实测） | 明细 |
|---|---|---|---|
| Everest Wiki（Resources） | `github.com/EverestAPI/Resources/wiki` | **74 页 / 16,862 行 / 0.87 MB** | 根目录 35 页 8,337 行（Common-Mistakes、Logging、Mod-Updating-Guide、Camera、Custom-States、Settings/SaveData、Monocle.Engine…）· Mapping 12 页 3,529 行 · Coding 14 页 3,517 行 · General 7 页 841 行 · Guides 3 页 294 行 · Tutorials 2 页 244 行 · Reference 1 页 100 行 |
| Everest ModResources Wiki | `github.com/EverestAPI/ModResources/wiki` | **22 页 / 2,760 行 / 0.14 MB** | `Helper-List` + Contort / CollabUtils2 / Helping Hand / Brokemia Helper / Viv's Entities / AltSides / Jackal / Lua-Cutscenes Recipe Book 等专题 |
| Loenn Wiki | `github.com/CelestialCartographers/Loenn/wiki` | **18 页 / 1,269 行 / 0.08 MB** | Plugin-Structure、Entity/Trigger/Effect Plugins、Custom-Tools/Scenes/UI/Windows/Forms/Themes、Language-File-Format、Snapshots、Utility-Functions |
| Helper 库自带 wiki | FrostHelper `JaThePlayer/FrostHelper/wiki` 17 页 1,355 行（Entities 7 / SessionExpressions 2 / Shaders 2 / Misc 3 / 根 3）· ChroniaHelper `Und3rDragon/ChroniaHelper/wiki` 9 页 1,620 行 · VivHelper `vivianlonging/VivHelper/wiki` 1 页 5 行 | **27 页 / 2,980 行** | XaphanHelper、CherryHelper 没有独立 wiki（文档在各自仓库 README / DOCUMENTATION） |
| 自定义实体总目录 | `maddie480.ovh/celeste/custom-entity-catalog` | 2.6 MB HTML → 转文本 **310,131 字符** | 332 个 mod 小节（Helpers 216 / Maps 72 / Other-Misc 13 / Mechanics 12 / Tools 5 / WiPs 4 / Assets 3 / Effects 3 / Skins 2 / UI 2）；872 个 h4（Entities 293 / Triggers 206 / Styleground Effects 41 / Sample everest.yaml 332） |
| mod 平台 | `gamebanana.com/games/6460`（原站）· `celeste.weg.fan`（国内镜像，`cm` 用）· `maddie480.ovh/celeste/olympus-news` | 6,542 条 | 搜 mod、简介、依赖、文件、下载 |
| 其它入口 | `everestapi.github.io`（17 KB 落地页，**不是 API 文档**）；Olympus 安装器；Loenn/Ahorn README；Everest 仓库的 ExampleMod / RainbowMod / GhostMod / CelesteModTemplate；`CelesteTAS-EverestInterop`；`CelesteCollabUtils2` | — | Discord（`discord.gg/6qjaePQ`）与 YouTube 教程不是可检索文本 |

试过不可用：`celeste.ink`（TLS 证书主机名不匹配，curl 失败），别当官方文档用。

## 3. 更新方式

| 语料 | 谁更新 | 怎么更新 |
|---|---|---|
| Celeste 源码 / 游戏本体 / 技巧手册 | `orange-repos-sync`（每 30 分钟 fetch + fast-forward，再重新 hardlink 技巧手册） | 自动。改技巧手册要去 `celeste-next-gym`（主人开源：<https://github.com/std-microblock/celeste-next-gym>）仓库提 PR，别直接改 `~/orange/celeste/tech-handbook`。反编译源码要重生成：`python3 celeste/qa/celeste-decompile.py`（TUI）/ `decompile` / `repl` |
| Everest / EverestUltra / Loenn / celeste-next-gym / reports | 同上（`~/orange/workspace/repos.txt` 自动同步） | 自动；reports 随干活新增 |
| mod 目录缓存 | `cm` | 6 小时过期自动重拉；手动 `cm refresh`；查新发布用 `cm search ... --no-cache` |
| 在线 wiki / 实体目录 | `celeste/qa/sync-docs.sh` | 随时跑：wiki 是 `git clone --depth 1` + `fetch/reset --hard`，实体目录整页重下并转文本 |

## 4. 怎么复算

```bash
# 本机体量
find ~/orange/celeste/src -name '*.cs' -exec cat {} + | wc -l                    # 163734
find ~/orange/workspace/Everest -name '*.cs' -exec cat {} + | wc -l              # 83921
find ~/orange/workspace/Loenn/src -name '*.lua' -exec cat {} + | wc -l           # 43718
find ~/orange/celeste/tech-handbook/techs -name '*.typ' | wc -l                  # 121
# mod 目录
python3 -c "import json;d=json.load(open('$HOME/.cache/celeste-mod/catalog.json'));print(len(d['items']), d['fetchedAtIso'])"
# 在线（镜像之后）
bash celeste/qa/sync-docs.sh
find ~/orange/celeste/docs-mirror -name '*.md' | wc -l                           # 141
```
