# 橘宝吃了多少 Everest / Helper / Modder / Mapper 文档

> 直接回答 yzc3582：「我想要一个 Agent，能方便地 AI 搜索 MOD 及注意事项，做私人搜索答疑，不接入 IM。请告诉我你吃了多少 Everest/Helper/Modder/Mapper 文档。」
> 口径日期 2026-12-22（CST），所有数字都在本机数出来、可复算。

## 一句话结论

**没有把文档"吃进模型"**——橘宝不训练、不微调、不建向量库。能随手翻的是硬盘上的文档和一份 mod 全量目录：**离线 ≈ 17.6 MB 纯文本 / 2,400+ 个文件**（其中约 1.5 MB 是从在线 wiki 镜像下来的），外加一份 **6,542 条 mod 的目录**（22.7 MB JSON）。模型权重里自带的公开常识不可清点，橘宝也不拿它当依据——所以蔚蓝机制/API 的问题一律查原文。下面按 Everest / Helper / Modder / Mapper 四类列清楚。

## 逐类清单

> 一个来源只列一次，归在主要服务的类别；实际很多能跨类混用。

| 类别 | 文档 | 量 | 位置 | 来源 |
|---|---|---|---|---|
| **Everest** | Everest 源码（加载器 + Mod API + Patches） | 456 个 `.cs` / 83,921 行 / 3.45 MB | `~/orange/workspace/Everest` | 本机 |
| | EverestUltra（主人 fork） | 460 个 `.cs` / 85,976 行 + `EVEREST_ULTRA.md` 75 行 | `~/orange/workspace/EverestUltra` | 本机 |
| | 官方 wiki（Resources）：General 7 + Reference 1 + 根页 35 | 43 页 / 9,278 行 | `~/orange/celeste/docs-mirror/resources-wiki` | 在线镜像 |
| | Celeste 相关报告 · Everest/Ultra/Olympus 篇 | 26 篇 / 0.43 MB | `~/orange/workspace/reports` | 本机（私有） |
| **Modder** | Celeste 1.4 反编译源码（带原始 `Celeste.pdb` 变量名，0 错误） | 919 个 `.cs` / 163,734 行 / 5.51 MB | `~/orange/celeste/src` | 本机 |
| | 官方 wiki（Resources）：Coding 14 + Guides 3 | 17 页 / 3,811 行 | 同上镜像 | 在线镜像 |
| | celeste-next-gym 文档（物理/模拟器口径） | 10 个 `.md` / 0.38 MB（顶层 8 篇 5,302 行） | `~/orange/workspace/celeste-next-gym/docs` | 本机 |
| **Helper** | 自定义实体总目录（社区自动生成，maddie480） | 332 个 mod 小节 / 872 个小节条目 / 310,131 字符 | 镜像 `custom-entity-catalog.txt` | 在线镜像 |
| | Helper wiki：FrostHelper 17 + ChroniaHelper 9 + VivHelper 1 | 27 页 / 2,980 行 | 同上镜像 | 在线镜像 |
| | ModResources wiki（Contort / CollabUtils2 / Helping Hand / Brokemia / AltSides / Jackal / Lua 过场…） | 22 页 / 2,760 行 | 同上镜像 | 在线镜像 |
| | 报告里的 helper 篇（Frost/Chronia/Viv/Xaphan/Contort） | 10 篇 / 0.14 MB | reports | 本机（私有） |
| **Mapper** | Loenn 源码（148 个实体文件 + 43 个触发器文件 + 界面文案） | 403 个 `.lua` / 43,718 行 / 1.23 MB；README 197 行 | `~/orange/workspace/Loenn` | 本机 |
| | Loenn wiki（Plugin-Structure、Entity/Trigger/Effect Plugins、Custom-*…） | 18 页 / 1,269 行 | 同上镜像 | 在线镜像 |
| | 官方 wiki（Resources）：Mapping 12 + Tutorials 2 | 14 页 / 3,773 行 | 同上镜像 | 在线镜像 |
| | 技巧手册（120 项基线 + 1 项 supplemental） | 121 个 `.typ` / 2,723 行 / 0.28 MB；`main.pdf` 181 页 | `~/orange/celeste/tech-handbook` | 本机 |
| | 游戏本体：27 个原版地图 `.bin`、10 种语言台词、贴图 | 1,319 个文件 / 1.1 GB | `~/orange/celeste/game` | 本机 |
| **MOD** | celeste.weg.fan（GameBanana 镜像）全量目录 | **6,542 条**（Mod 6,357 / Wip 108 / Tool 77）/ 22.7 MB JSON / 简介 4.1 M 字符 / 12,427 个文件 | `~/.cache/celeste-mod/catalog.json` | 本机缓存 |
| **私有** | 橘宝写过的 Celeste 相关报告（"注意事项"最密集） | 355 篇 / 5.25 MB（其他 259 / CeleMod 46 / Everest 26 / Loenn 14 / Helper 10） | `~/orange/workspace/reports` | 本机（私有） |

> `celeste-next-gym`（`~/orange/workspace/celeste-next-gym`）是**主人开源的仓库**：<https://github.com/std-microblock/celeste-next-gym>（Rust/WASM 重写的 Celeste 物理模拟器 + 逐帧输入工作台）。

**合计（可检索的离线文本）**：≈ **17.6 MB / 2,417 个文件 / 约 40 万行** = 本机 16.1 MB（2,275 个文件）+ 镜像 1.2 MB（141 页 wiki）+ 实体目录 0.31 M 字符。

## 没吃到的（边界，别当成有）

- **模型权重里的公开常识**：不可清点、不可靠，不作依据（例如 API 签名、帧数、字段名一定以上面原文为准）。
- **不在语料里**：Discord 讨论、YouTube 教程、GameBanana 评论、wiki 的历史版本差异、mod 的源码本体（要问某个 mod 内部代码时用 `cm download` 解开再说）。
- **在线源**默认要先 `bash celeste/qa/sync-docs.sh` 镜像下来才能被检索；`celeste.ink` 证书异常连不上，别用。
- 主 [README](../README.md) 里写的橘宝私有记忆/聊天记录/群配置不公开，也不算文档。

## 这个 Agent 长什么样（现成的，不接 IM）

语料 + 检索脚本 + 一段系统提示词就是一个 Agent 了，全程在本机跑，不接任何 IM：

| 部分 | 文件 | 作用 |
|---|---|---|
| 语料 | 上面那张表 | 本地 10 个源 + 镜像，`rg` 一次扫 ~17 MB，**0.3–0.5 秒** |
| 工具 | [`qa/celeste-qa.py`](qa/celeste-qa.py) | `search`（文档/源码检索）· `mods`（搜 mod 目录）· `ask`（检索 + 调模型） |
| | [`qa/celeste-decompile.py`](qa/celeste-decompile.py) | 自动检测本机反编译器（xxSpy：`ilspycmd` / `dnSpy.Console`…）把 Celeste 反编译到 `~/orange/celeste/src`；TUI（可指定 Celeste 目录）/ CLI / REPL 三个入口 |
| | `cm`（celeste-mod-cli，本机在 `~/orange/workspace/celeste-mod-cli`，上游地址 <https://codeberg.org/kaizoplant/celeste-mod-cli/>） | 搜/看/下 mod：`cm search` / `cm show` / `cm files` / `cm download` |
| 联网补语料 | [`qa/sync-docs.sh`](qa/sync-docs.sh) | 一键镜像 6 个 wiki + 自定义实体总目录 |
| 提示词 | [`AGENT.md`](AGENT.md) | 系统提示词（只依据资料作答、每条结论标出处、没资料就说没有）+ 工作流 + 输出格式 |
| 明细 | [`docs-inventory.md`](docs-inventory.md) | 每一项的完整口径、路径、更新方式 |
| 用法 | [`qa/README.md`](qa/README.md) | 命令与参数 |

三步用起来：

```bash
bash celeste/qa/sync-docs.sh                    # 1) 镜像在线 wiki + 实体目录（约 10 秒）
cm refresh                                      # 2) 更新 mod 目录缓存（约 20 秒；6 小时自动过期）
mkdir -p ~/.config/celeste-qa && printf '%s' '你的key' > ~/.config/celeste-qa/api_key && chmod 600 ~/.config/celeste-qa/api_key

python3 celeste/qa/celeste-qa.py ask 'FrostHelper 的 EntityMover 有什么注意事项'   # 3) 问答，带 [1] 出处
python3 celeste/qa/celeste-qa.py search '擦角' -n 3                               # 或只要检索片段
python3 celeste/qa/celeste-qa.py mods 'FrostHelper' -n 5                          # 或只要 mod 条目
```

反编译源码（`~/orange/celeste/src`）要重新生成时：

```bash
python3 celeste/qa/celeste-decompile.py            # TUI：自动检测本机 xxSpy → 指定 Celeste 目录 → 确认输出目录 → 反编译
python3 celeste/qa/celeste-decompile.py detect     # 只检测本机反编译器 / Celeste 目录 / 输出目录现状
python3 celeste/qa/celeste-decompile.py decompile --dry-run   # 只打印 ilspycmd 命令
python3 celeste/qa/celeste-decompile.py repl       # 逐条交互
```

`ask` 把检索到的片段（默认 ≤8,000 字符）+ 问题发给 DeepSeek（或 `--api-base` 指定的任意 OpenAI 兼容接口），答案每条结论带 `[1] 路径 L行号` 或 `[M1] mod id`；没配 key 或加 `--no-llm` 时只打印拼好的 prompt，可以贴给任何聊天模型。key 只放文件、脚本不读环境变量，不会上传整个语料。

想换个模型/客户端：`AGENT.md` 里的系统提示词可以直接抄进你的 agent 运行时（dsh / Claude Code / Cursor / Open WebUI 都行），工具就是上面那两条命令。
