# 橘宝到底"吃"了多少 Everest / Helper / Modder / Mapper 文档

> 统计时间：2026-12-22（CST），机器：橘宝的 MacBook Pro 执行环境（macOS arm64）。
> 数字都是在本机逐项数出来的；仓库/文档的体量会随上游更新变化，**口径和查法比具体数字更重要**。

## 0. 先把「吃了」说清楚

橘宝不训练、不微调、不建向量库（公开框架里也没有任何向量库）。所以「文档进肚子」只有四种形态，可信度从低到高：

| 形态 | 是什么 | 能不能清点 | 可信度 |
|---|---|---|---|
| ① 模型权重里的公开常识 | 训练语料里的博客、GitHub、Discord 公开片段…… | **不能**。没有任何办法说"读了多少页" | 最低。容易把旧版本 API、别的引擎、凭空的字段名当成 Everest 的事实；所以橘宝的规矩是**蔚蓝机制一律先查本机源码和技巧手册，不拿印象回答** |
| ② 本机离线副本（可全文 `rg`） | 下面第 1 节逐项列出 | 能（文件数/行数/字节） | 高：原文可溯源 |
| ③ 私有积累（橘宝特有） | 355 篇 Celeste 相关报告、长期记忆里的结论 | 能数文件（内容不公开） | 中：已经过人工/实测核对，但可能过期 |
| ④ 在线源（按需拉，没镜像时只能现查） | 下面第 2 节的 wiki / 实体目录 / GameBanana | 能数页数 | 高（原文），但**需要联网** |

**话题边界**：橘宝负责 `CeleMod` / `EverestUltra` / `MicroblocksQolUtils` 这几个主人的项目；Everest、Celeste mod/map/crash 属于「能给出确定答案才开口」的可帮忙话题。所以「答得对不对」不是靠权重记忆，而是靠本机这 ~16 MB 文档 + 工具现查。

---

## 1. 本机离线副本（真正能当"吃进肚子"的部分）

合计：**约 16.1 MB 纯文本，2,100+ 个文件**（不含游戏二进制）。

| # | 语料 | 路径 | 体量 | 说明 / 口径 |
|---|---|---|---|---|
| 1 | **Celeste 1.4 反编译源码**（Modder / Mapper 的地基） | `~/orange/celeste/src` | **919 个 `.cs` / 163,734 行 / 5.51 MB** | `ilspycmd -p --nested-directories -usepdb` 从 `game/Celeste.exe`（2021-03-29 构建）反编译，带原始 `Celeste.pdb` 的变量名，0 反编译错误。Celeste 600 / FMOD 228 / Monocle 88 / SimplexNoise 1 / Properties 1。问物理、实体、碰撞、State、画法一律先 `rg` 这里 |
| 2 | **游戏本体** | `~/orange/celeste/game` | 1,319 个文件 / 1.1 GB；27 个原版图 `.bin`；Dialog 10 种语言 | `Content/Maps/*.bin`、`Content/Dialog/*.txt`（含简体中文）、贴图图集。不能直接 `dotnet build`（缺 XNA），是给阅读/检索/模拟器用的 |
| 3 | **技巧手册**（tech handbook，Mapper 也要看） | `~/orange/celeste/tech-handbook` | **121 个 `.typ` / 2,723 行 / 0.28 MB**（另 `main.pdf` 181 页 / 3.6 MB） | 120 项权威基线 + 1 项 supplemental（`1-13-dash-aim-sampling`，不进 PDF）；5 项 `product-excluded` → 产品分母 **115，已实现 115**；每条带源码/Rust/测试/E2E 证据卡片。和 `~/orange/workspace/celeste-next-gym/docs/tech-handbook` 是 hardlink，每 30 分钟随仓库同步 |
| 4 | **Everest 源码**（Modder / Helper 的 API 真相） | `~/orange/workspace/Everest` | **456 个 `.cs` / 83,921 行 / 3.45 MB 文本**（checkout 185 MB，含库二进制） | `Celeste.Mod.mm` 425 个 / 67,240 行（Mod loader 本体 + Patches + Mod API）；`EverestSplash` 4 个 / 10,110 行；`MiniInstaller` 10 个 / 1,432 行；`NETCoreifier` 10 个 / 528 行；4 个 `.md`（README / CONTRIBUTING 等） |
| 5 | **EverestUltra**（主人 fork） | `~/orange/workspace/EverestUltra` | 460 个 `.cs` / 85,976 行 + `EVEREST_ULTRA.md` 75 行 | 在 Everest 基础上加了文档；问 EU 与上游差异时看它 |
| 6 | **Loenn 地图编辑器源码**（Mapper） | `~/orange/workspace/Loenn` | **403 个 `.lua` / 43,718 行 / 1.23 MB** + `README.md` 0.01 MB | `src/entities` 148 个文件、`src/triggers` 43 个文件就是原版实体/触发器的 Loenn 放置定义和默认值；`src/lang/en_gb.lang` 是界面/选项文案；`README.md` 是编辑器操作和快捷键。`docs/examples` 只有两张 png，Loenn 的正式文档在它的 wiki（见第 2 节） |
| 7 | **celeste-next-gym 文档**（物理模拟器口径） | `~/orange/workspace/celeste-next-gym/docs` | 10 个 `.md` / 0.38 MB（顶层 8 篇 5,302 行）+ `tech-handbook` + `.agents/skills/celeste-gym-cli/SKILL.md` | `architecture.md`、`entity-compatibility.md`（哪些实体模拟器支持）、`real-game-gym.md`、`tas-replay.md` 等；本机入口 `~/orange/celeste/celeste-gym`（模拟/查地图/fuzz/出图） |
| 8 | **mod 全量目录缓存**（Mod 搜索） | `~/.cache/celeste-mod/catalog.json` | **22.7 MB JSON / 6,542 条** | celeste.weg.fan（GameBanana 国内镜像）全量：Mod 6,357 / Wip 108 / Tool 77；24 种分类/子类组合（最大：Maps/Standalone 3,345）；12,427 个文件；`description` 共 4,095,363 字符 + `subtitle` 158,831 字符（依赖常写在简介里）。快照 `fetchedAtIso = 2026-12-21T15:14:45Z`，TTL 6 小时，`cm refresh` 重拉（gzip 约 5 MB / ~20 秒） |
| 9 | **Celeste 相关报告**（"注意事项"最密集） | `~/orange/workspace/reports` | **355 篇 `.md`/`.txt` / 5.25 MB**（整个 reports 共 676 篇文本 / 918 个文件） | 按文件名前缀 `celeste* / celemod* / everest* / loenn* / olympus* / frost* / contort* / chronia* / vivhelper* / xaphan* / helper* / sj-*` 统计。例：`celeste-mapmaking-entity-sets.md`（各 helper 实体坑）、`everest-stuck-loading-bar.md`、大量 `celemod-*.md` bug 复盘 |
| 10 | **技能 / 入口文档** | `~/orange/skills/celeste-mod/SKILL.md`（1,951 字节）；`~/orange/workspace/celeste-mod-cli/README.md`；`~/orange/workspace/TOOLS.md` | 3 份 | `cm` 命令行（搜/看/下 mod）+ `celeste-mod-cli` 接口契约；`TOOLS.md` 的「Celeste 离线资料」章节就是本清单的机器视角版本 |

> 第 1、3、4、5、6、7 项的文本行数/字节数是在本机 `find` + `cat | wc` 出来的；第 9 项按文件名前缀过滤。`/var/cache/orange-tmp` 里偶尔会有别的任务临时解包的 helper 源码（FrostHelper / ChroniaHelper / VivHelper / XaphanHelper / EVM 等），是 LRU 临时目录，**不算**长期语料。

---

## 2. 在线源（没镜像，按需拉；`qa/sync-docs.sh` 能一键镜像前 5 项）

| 源 | 地址 | 体量（2026-12-22 实测） | 覆盖什么 |
|---|---|---|---|
| **Everest Wiki（Resources）** | https://github.com/EverestAPI/Resources/wiki （wiki git：`Resources.wiki.git`） | **74 个 `.md` / 16,808 行 / ~1.4 MB** | 官方社区文档总站。`General/`（Mod-Structure、Common-Crashes、Installing-Mods、FAQ）、`Guides/`（Mod-Setup、Custom-Maps、Texture-Packs、Making-Code-Mods…）、`Coding/`（Your-First-Code-Mod、Code-Mod-Setup、Everest-Events、Mod-Settings、Recommended-Practices-and-Pitfalls、Monocle-Reference、TextMenu-Reference、Understanding-Input、Making-Code-Mods、Creating-Custom-Events、Adding-Sprites、Character-Dialogues…）、`Mapping/`（Entity-and-Trigger-Documentation、Helper-Manuals、Custom-Tilesets、Decal-Registry、Map-Metadata、Tileset-Format-Reference、Ahorn-Installation-Help、Custom-Portraits、Adding-Stylegrounds、Reskinning-Entities…）、`Tutorials/`（First-Custom-Map、Replacing-A-Texture）、`Reference/`（everest.yaml-Setup、Generated-Dialog-Keys、Vanilla-Metadata…） |
| **Everest ModResources Wiki** | https://github.com/EverestAPI/ModResources/wiki | **22 个 `.md` / ~380 KB** | **Helper 手册索引**：`Helper-List.md`（社区 helper 清单 + 文档链接）+ Contort / CollabUtils2 / Helping Hand / Brokemia Helper / Viv's Entities / AltSides / Jackal / Lua-Cutscenes Recipe Book 等专题页 |
| **Loenn Wiki** | https://github.com/CelestialCartographers/Loenn/wiki | 18 页 | **Mapper / 插件作者**：Plugin-Structure、Entity/Trigger/Effect Plugins、Custom-Tools、Custom-Scenes、Custom-UI-elements、Custom-Windows、Custom-Forms、Custom-Themes、Language-File-Format、Snapshots、Utility-Functions… |
| **Helper 库自己的 wiki** | FrostHelper：`JaThePlayer/FrostHelper/wiki`（17 页）· ChroniaHelper：`Und3rDragon/ChroniaHelper/wiki`（9 页）· VivHelper：`vivianlonging/VivHelper/wiki`（1 页） | 27 页 | 具体 helper 的实体/触发器/字段文档。XaphanHelper、CherryHelper 没有独立 wiki，文档在各自仓库 README / DOCUMENTATION |
| **自定义实体总目录（Custom Entity Catalog）** | https://maddie480.ovh/celeste/custom-entity-catalog | **2.6 MB HTML**（转文本 310,131 字符） | 自动生成：社区所有 helper 的自定义实体/触发器速查（「哪个 helper 提供这个实体」）。**332 个 mod 小节**（Helpers 216 / Maps 72 / Other-Misc 13 / Mechanics 12 / Tools 5 / WiPs 4 / Assets 3 / Effects 3 / Skins 2 / UI 2）、**872 个 h4 小节**（Entities 293 / Triggers 206 / Styleground Effects 41 / Sample everest.yaml 332） |
| **mod 平台** | https://gamebanana.com/games/6460（原站）· https://celeste.weg.fan/（国内镜像，`cm` 用）· https://maddie480.ovh/celeste/olympus-news（RSS 新闻） | 6,542 条（同第 1 节第 8 项） | mod 搜索、简介、依赖、文件、下载 |
| **工具/入口** | https://everestapi.github.io/ 只有 17 KB 落地页（安装链接，**不是 API 参考站**）；Olympus 安装器；Loenn/Ahorn 官方 README；Everest 源码仓库、ExampleMod / RainbowMod / GhostMod / CelesteModTemplate 等示例；CelesteTAS-EverestInterop；CelesteCollabUtils2 | — | API 参考只能看源码 + wiki；Discord（`discord.gg/6qjaePQ`）和 YouTube 教程不是可检索文本，模型读不到 |

**镜像后在线部分合起来 ≈ 141 页 wiki（~1.8 MB 文本）+ 310 K 字符实体目录**。  
试过的两个不可用/非官方源：`celeste.ink`（TLS 证书主机名不匹配，curl 直接失败）别当官方文档用；`everestapi.github.io` 没有 API 文档内容。

---

## 3. 更新方式

| 语料 | 谁更新 | 怎么更新 |
|---|---|---|
| Celeste 源码 / 游戏本体 / 技巧手册 | `orange-repos-sync`（每 30 分钟 fetch + fast-forward，再 hardlink 技巧手册） | 自动；技巧手册改内容要去 `celeste-next-gym` 仓库提 PR，别直接改 `~/orange/celeste/tech-handbook` |
| Everest / EverestUltra / Loenn / celeste-next-gym / reports | 同上（`~/orange/workspace/repos.txt` 自动同步） | 自动；reports 随橘宝干活新增 |
| mod 目录缓存 | `cm` | 6 小时过期自动重拉；手动 `cm refresh`；查新发布用 `cm search ... --no-cache` |
| 在线 wiki / 实体目录 | `celeste/qa/sync-docs.sh` | 随时跑；wiki 是普通 git clone + `fetch/reset --hard`，实体目录整页重下 |

## 4. 「吃了多少」直白加总

- **本地可检索文本**：≈ **16.1 MB / 2,100+ 个文件**：Celeste 反编译 5.51 MB + Everest 3.45 MB + 报告 5.25 MB + Loenn 1.23 MB + next-gym 0.38 MB + 技巧手册 0.28 MB（行数：163,734 + 83,921 + 85,976(EU) + 43,718 行代码/文本）。
- **mod 目录**：6,542 条（22.7 MB JSON，4.1 M 字符简介）。
- **在线可补**：wiki 141 页（Resources 74 + ModResources 22 + Loenn 18 + Helper 27）+ 实体目录 332 个小节。
- **模型权重**：不可清点，且不作为答案依据。
- **私有记忆**：有若干条 Celeste 相关长期结论 + 355 篇报告，内容不对外公开，但报告文件和上面这些一起可被橘宝本机检索。

换句话说：**文档不是"学进脑子里"的，是"放在硬盘上随时翻"的。** 你想要的「方便地 AI 搜索 MOD 及注意事项」靠的就是第 1 节这份语料 + 检索；方案和现成脚本见 [private-qa-plan.md](private-qa-plan.md)。
