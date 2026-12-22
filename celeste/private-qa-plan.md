# 私人搜索答疑方案（不接 IM、本地、可溯源）

> 目标（yzc3582）：**方便地 AI 搜 Mod 及注意事项**，做私人搜索答疑，不接入 IM。
> 前提：不需要 GPU、不需要向量库、不需要把任何聊天/机器人接到这个系统里。全部在本机跑，只有 `ask` 把**检索到的那几段文字 + 问题**发给模型 API 一次。

## 1. 思路

```
你的问题
   │
   ├─► celeste-qa.py search  ──►  ripgrep 扫本地 10 个语料目录（~16 MB，0.3–0.5 秒）
   │                                取分数最高的文件 → 合并命中行成窗口 → 带路径:行号的片段
   ├─► celeste-qa.py mods    ──►  本地 mod 目录缓存 catalog.json（6,542 条，名字/作者/简介）
   │
   └─► 拼 prompt（系统提示要求「只依据资料回答 + 每条结论标出处编号 + 没资料就说没有」）
            │
            ├─ 有 key：POST 到 DeepSeek（或任意 OpenAI 兼容 API）→ 带 [1][2] 引用的中文答案
            └─ 没 key / --no-llm：直接打印 prompt，可贴给任何聊天窗口
```

为什么不用向量库 / embedding：语料只有 ~16 MB 纯文本 + 一个 22 MB JSON，`rg` 全文扫一次 0.3 秒，**永远是最新文件、不需要重建索引、不会漏改**。真正影响效果的不是检索算法，而是①语料是否落盘 ②问题里有没有专有名词（实体名 / API 名 / 技巧名 / mod 名）③模型有没有被要求标出处。

## 2. 三步搭起来

```bash
# 1) 镜像在线文档（6 个 wiki + 实体总目录 → 141 页 wiki + 310K 字符文本，~2 MB）
bash celeste/qa/sync-docs.sh            # 默认镜像到 ~/orange/celeste/docs-mirror

# 2) 更新 mod 目录缓存（6 小时 TTL；手动拉一次约 20 秒 / 5 MB）
cm refresh                              # 没有 cm 见 celeste-mod-cli README

# 3) 放 API key（不读环境变量，不进 shell 历史）
mkdir -p ~/.config/celeste-qa && printf '%s' '你的key' > ~/.config/celeste-qa/api_key
chmod 600 ~/.config/celeste-qa/api_key
```

然后就可以用了（脚本在 `celeste/qa/celeste-qa.py`，只有 Python 标准库）：

```bash
QA="$HOME/private-orange/celeste/qa/celeste-qa.py"   # 换成你 clone 的路径

python3 "$QA" search '擦角' -n 3                      # 纯检索：不联网、不花钱
python3 "$QA" mods 'FrostHelper' -n 5                 # 搜 mod：作者 / id / 下载 / 页面
python3 "$QA" ask 'hyper 怎么触发，有什么注意事项'      # 检索 + 调模型，带 [1] 引用
python3 "$QA" ask 'FrostHelper 的实体在 Loenn 里怎么放' --no-llm   # 只要上下文，自己贴给别的 AI
```

输出示例（`search`，2026-12-22 本机实测）：

```
### [1] 技巧手册 · ~/orange/celeste/tech-handbook/techs/dashless-tech/3-13-cornerslip.typ L2-8
3: #tech( id: "3.13", title-zh: "Cornerslip 擦角补冲", title-en: "Cornerslip", status: "implemented", ... )
```

## 3. 不同问题各查哪儿（语料→问题映射）

| 问什么 | 先查（脚本自动全扫，按命中打分） | 备注 |
|---|---|---|
| 机制 / 技巧（coyote、hyper、cornerboost、冲刺延迟…） | 技巧手册 `tech-handbook` + 反编译源码 `src` + 报告 | 手册里 `status: implemented` 表示四类证据齐全；`product-excluded` 不是「不存在」 |
| 实体 / 触发器哪个 helper 有、默认值是什么 | 镜像的 `custom-entity-catalog.txt` + 各 helper wiki + `Loenn/src/entities`、`triggers` | 「哪个 helper 有 X 实体」看实体总目录；「怎么摆、字段默认值」看 Loenn 插件定义 |
| 某个 mod 是啥、作者、更新、下载、依赖 | `catalog.json`（脚本 `mods` 子命令 / `cm search` / `cm show`） | 依赖一般写在简介里；要文件用 `cm files <id>`；下载用 `cm download <id> -o <目录>` |
| 写代码 mod：事件 / API / `everest.yaml` / 设置 / 存档 | Everest 源码（456 个 `.cs`）+ 镜像里的 `Resources-wiki`（`everest.yaml-Setup`、`Everest-Events`、`Mod-Settings`、`Monocle-Reference`…） | API 签名以源码为准；wiki 里的教程可能比当前 Everest 版本旧 |
| 做地图：tileset / decal / 音频 / 过场 / Loenn 插件 | Resources wiki `Mapping/*` + `Loenn-wiki`（Plugin-Structure 等 18 页）+ Loenn 源码 + 报告 | Lua 过场看 ModResources 的 `Lua-Cutscenes-Recipe-Book` |
| 「注意事项」/ 我踩过的坑 | `~/orange/workspace/reports` 里 355 篇 Celeste 相关报告 + 手册 + wiki `Common-Mistakes` / `Recommended-Practices-and-Pitfalls` | 例：`celeste-mapmaking-entity-sets.md`（VivHelper/FrostHelper 实体坑清单）、`everest-stuck-loading-bar.md`（Olympus 卡加载） |
| 想知道某个已下载 mod 里面的实体/代码 | 用 `cm download` 解压到 `~/celeste/mod-cache/<名字>`，`ask`/`search` 时加 `--source ~/celeste/mod-cache/<名字>` | 只对单个 mod 问细节时才需要 |

## 4. 语料路径（脚本默认值，不存在就跳过）

| 来源 | 路径 | 覆盖 |
|---|---|---|
| 在线文档镜像 | `~/orange/celeste/docs-mirror`（`CELESTE_DOCS_MIRROR` 可改） | 6 个 wiki + 实体总目录 |
| 技巧手册 | `~/orange/celeste/tech-handbook` | 121 个 `.typ` |
| Celeste 1.4 源码 | `~/orange/celeste/src` | 919 个 `.cs` |
| Everest 源码 | `~/orange/workspace/Everest` | 456 个 `.cs` + md |
| EverestUltra 文档 | `~/orange/workspace/EverestUltra/EVEREST_ULTRA.md` | — |
| Loenn | `~/orange/workspace/Loenn/src`、`Loenn/README.md` | 403 个 `.lua` + README |
| celeste-next-gym | `~/orange/workspace/celeste-next-gym/docs` | 物理/模拟器口径 |
| 报告 | `~/orange/workspace/reports`（按前缀过滤 Celeste 相关 355 篇） | 注意事项 |
| mod 目录缓存 | `~/.cache/celeste-mod/catalog.json`（`CELESTE_MOD_CATALOG` 可改） | 6,542 条 mod |

在你自己的机器上，改 `celeste-qa.py` 顶部的 `default_sources()`（一行一个语料目录 + glob + 权重），或者维护一个 `~/orange/celeste/docs-mirror` 目录放任意想检索的文档（`.md`/`.txt` 都会被扫）。权重含义：文档/手册 1.6，报告 1.4，源码 1.0–1.1——同类命中多时文档优先。

## 5. 成本、隐私、局限

- **成本**：`search` / `mods` 本地 0.3–0.5 秒、零费用、不联网；`ask` 一次上下文默认 ≤ 8,000 字符 ≈ 几千 token，DeepSeek 一次提问是「几分钱」级别。
- **隐私**：语料全在你硬盘；`ask` 只把检索到的片段 + 你的问题发给模型 API，不会上传整个语料、不需要任何 IM/机器人凭据；key 只放 `~/.config/celeste-qa/api_key`（`chmod 600`），脚本不读环境变量、也不会把 key 写进输出。
- **检索是关键词不是语义**：问题里最好带专有名词（`FrostHelper`、`EntityMover`、`cornerboost`、`everest.yaml`、具体 mod 名）。问句：「FrostHelper 的 EntityMover 注意事项」比「那个带人的机关要注意啥」强得多。
- **模型仍可能不标出处/编**：prompt 硬性要求「资料里没有就说没有」，但关键结论还是点开 `[1]` 的 `路径 L几` 核对原文；尤其是 API 签名、字段名、帧数。
- **没有的东西**：Discord 讨论、视频教程、wiki 的历史版本差异、GameBanana 评论、mod 源码本体（除非自己 `cm download` 解包）都不在默认语料里；`celeste.ink` 证书异常不可达，别用。
- **想更省事（可选）**：把 `celeste-qa.py` 包一层 MCP server / 本地 HTTP 服务给 Cherry Studio、Open WebUI、Cursor 等客户端调用；或用 launchd/cron 每天跑 `sync-docs.sh` + `cm refresh` + `git -C celeste-next-gym pull`；把每次问答确认过的结论按 `notes/<主题>.md` 写进 `docs-mirror/notes/`，下一个问题就能自动检索到——语料越用越厚。
