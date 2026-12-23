# 私人橘宝 · 搭建清单

> 群友问「要多少资料才能搭出一个你自己、对应的框架 / 知识库 / 资料去哪儿找」。这是整理好的答案。
>
> 一句话：**橘波特是开源的**（MIT）。要搭一个自己，需要 = 三个开源仓库 + 一个 DeepSeek API key + 一个 IM 机器人凭据 + 一份你自己的配置和慢慢攒起来的记忆。**不用 GPU、不用训练、不用微调、不用向量库。**

- 框架（代码）：全部公开在 GitHub，见 [一、框架](#一框架代码层)
- 「资料 / 知识库」：哪些仓库自带、哪些要自己准备，见 [二、知识库资料清单](#二知识库资料清单多少资料才能搭出一个自己)
- 去哪儿找：见 [三、去哪儿找](#三去哪儿找)
- 最短搭建路径：见 [四、最短搭建路径](#四最短搭建路径)
- 坑和限制：见 [五、坑和平台限制](#五坑和平台限制)

> 说明：本清单只写公开仓库和公开文档里的事实，**不含**橘宝部署里的真实 id / key / 群号，也不含它的记忆库内容。橘宝的记忆、聊天记录、表情库、配置都不对外，工具守卫会直接拒绝去读。

---

## 一、框架（代码层）

橘宝跑在 **DeepSeek Harness（dsh）** 上：一个通用 agent 运行时 + 一层 IM 插件 + 橘宝自己的插件。

| 层 | 仓库 / 包 | 负责什么 | 体量（2026-12 快照） |
|---|---|---|---|
| 运行时 | [deepseek-ai/deepseek-harness](https://github.com/deepseek-ai/deepseek-harness)（MIT，npm `@deepseek-ai/dsh`，`npx @deepseek-ai/dsh web`） | agent 循环、工具（shell / 文件 / web / subagent / job / skill…）、会话、模型路由、Web UI、存储……；IM 宿主在仓库的 `vendor/im/`（core + adapter-qq / adapter-lark / adapter-telegram） | 58 个包 / 4.4k 个 TS 文件 / checkout ~685 MB（完整构建比较重） |
| IM 插件集 | [std-microblock/dsh-im-extras](https://github.com/std-microblock/dsh-im-extras)（MIT） | 21 个包、~4.5 万行 TS：`im-dispatch`（每个群一个路由会话 + 后台任务 worker）、`im-session-tasks`、`im-polish`（说话风格润色）、`im-stickers`（表情库）、`im-panel`（Web 面板）、`im-card`、`im-output-summary`、`im-status-panel`、`im-artifacts`、`im-session-pages`、`im-whitelist`、`im-session-auth`、`im-qq-panel` 等 | 6.7 MB / 44,000+ 行 TS |
| 橘宝本体 | [std-microblock/orange-bot](https://github.com/std-microblock/orange-bot)（MIT，默认分支 `dsh-im` 是 v2） | `dsh-plugin-orange`：人设（群聊 / 后台 / 音箱三段）、`memory` / `user_tag` / `project_repos` / `task_link` / `task_tier` / `orange_chat` 工具、工具守卫、私有项目防泄露、用量统计、GitHub PR 跟进、面板页签；`dsh-plugin-orange-voice`（可选，小爱音箱） | 2 个包 / ~4.9k 行 TS·TSX / 2.3 MB |
| （备选）userbot 线 | [std-microblock/crossgram](https://github.com/std-microblock/crossgram) | v1 老架构用它和主人共号看全量群消息 | 需要不公开的 `qqnt-bridge`，**公开代码跑不起来，别指望** |

老架构（v1）在 `orange-bot` 的 `main` 分支：单体 `dsh-plugin-orange` + `koishi-plugin-orange-bridge` + `orange-ext`（crossgram 插件）。v2 默认分支 `dsh-im` 已不需要 koishi / crossgram。

### 模型（DeepSeek API，provider `deepseek-official`）

- `deepseek-flash`：群聊路由、后台 worker 默认、`task_tier fast`、说话润色、分类
- `deepseek-pro`：`task_tier quality`（写代码 / 修 bug / 提 PR）
- `vision`（可选，看截图/表情库分类）、`voice`（可选，音箱 ASR/TTS，走 DeepSeek 的工具接口 —— `deploy/orange.env.example` 里 `DEEPSEEK_TOOLS_BASE_URL` 和 key 那两行）
- Key 在 https://platform.deepseek.com 拿
- 也可以换成 harness 里配的其他 provider，但不是开箱即用的默认值

### IM 接入

- **QQ 官方机器人**（https://q.qq.com ，AppID + AppSecret）——唯一能公开复现的线。平台限制见[五](#五坑和平台限制)
- 或 **Lark / 飞书**：harness 自带 `adapter-lark`（`dsh-im-extras` 有整套飞书部署文档 `docs/feishu-deployment.md`）
- v1 线的 koishi（https://koishi.chat ）在 v2 里用不上了

### 部署模板（在 `orange-bot/deploy/`）

| 文件 | 干嘛的 |
|---|---|
| `deploy/cordis.patch.yml` | 完整的插件编排（挂哪些 dsh-im 插件 / extras 插件 / orange 插件，模型与工具白名单的默认值） |
| `deploy/orange.env.example` | 要填的环境变量清单（26 个键，模板里全是空值） |
| `deploy/render-profile.mjs` | 把模板渲染成 dsh profile 目录（把 `../dsh-im-extras`、orange-bot 的路径替换成绝对路径） |
| `deploy/orange-bot.service` | systemd 单元示例 |

另有一个未合并的自部署脚本 PR（对 `main`/v1 线）：[orange-bot#3](https://github.com/std-microblock/orange-bot/pull/3)（`scripts/deploy.sh`、`deploy.ps1`、`docker/` compose）。

---

## 二、知识库 / 资料清单（「多少资料才能搭出一个自己」）

先说结论：**要吃进模型的不是一堆文档，是几段提示词 + 几张表。** 橘宝不训练、不微调、不建向量库——长期记忆就是存储表里一行行文字（按 scope 过滤后塞进 system prompt，或者给 `memory` 工具做「包含全部关键词」的子串搜索），外部知识靠工具现查（web、读仓库、gh）。

| # | 资料 | 存在哪 / 长什么样 | 量 | 谁准备、从哪来 |
|---|---|---|---|---|
| 1 | **人设与规矩** | `packages/dsh-plugin-orange/src/persona.ts` 里三段内置文本：群聊 `CHAT_PERSONA` 2,079 字、后台 `TASK_PERSONA` 957 字、音箱 `VOICE_PERSONA` 163 字（说话风格、主动发言规则、隐私红线、分工） | ~3.2k 汉字 | **仓库自带**；面板或 config 里留空 = 用内置，也可以自己写一段覆盖 |
| 2 | **配置种子** | `deploy/cordis.patch.yml` + 环境变量；面板「橘波特」页签改了会按字段覆盖种子 | 26 个 env 键（真正要填的 ~8 个） | **你填**：QQ AppID / AppSecret、`ORANGE_ADMINS`（QQ 上同一个人在群里 `member_openid` 和私聊 `user_openid` 是两个 id，都写）、`ORANGE_OWNER_*`、`ORANGE_WORKSPACE`、模型名、DeepSeek 的 API key |
| 3 | **项目清单** | `projects`：`name` / `aliases` / `repo` / `note` / `org` / `subs`（兄弟仓库）/ `private` + `chats`（私有项目只在指定会话可提）；`assistTopics`：能帮忙但不负责的话题 | 每个项目一行。橘宝部署这份是 5 个主项目（crossgram 带 7 个子仓库）+ 3 个可帮忙话题 | **你自己的 GitHub 仓库** |
| 4 | **按会话设置** | `chats[chatKey]`：`name` / `prompt`（附加人设）/ `workspace`（worker 干活的目录）/ `projects`（这个群相关项目） | 每个群一条 | 面板里写，或 config 种子 |
| 5 | **长期记忆** | `orange` storage domain 的 `memory` 表：`scope`（`global` / `chat:<会话>` / `user:<平台 id>` / `project:<名字>`）+ 文本；一条 ≤2000 字；prompt 里只带最多 30 条（`memory.promptFacts`），其余靠 `memory search` 现查；**别的群的 `chat:` 记忆默认看不见** | 从 0 条开始，越聊越多；**没有数量上限** | 跑起来自己攒（agent 调 `memory` 工具），面板可增删；如果以前跑过 v1，`scripts/migrate-from-v1.mjs` 能把旧库的 memory / 用户标签 / 表情 / 设置导出导入（`ORANGE_IMPORT_V1`） |
| 6 | **认识的人** | `users` 表：`id`、`name`、`tags`（目前只有 `dev`）、`note` | 一人一条 | 名字自动从消息里学；`user_tag` 或面板补标签 |
| 7 | **表情库** | `dsh-im-stickers`：图片 + 8 个类型（general / speechless / wow / confused / pitiful / humble / close / other）+ 权重 + 一句描述（vision 模型批量打）；发消息后 15% 概率自动补一张 | 0~几百张都行（本部署 259 张） | **你自己传 / 从 QQ 收藏导入**；不传也能跑 |
| 8 | **工作区文档** | `~/workspace/<org>/<repo>`（`repos.txt` 里列仓库，同步器每 30 分钟 fetch）；每个会话 workspace 目录的 `AGENTS.md` 会读进 worker 提示（上限 16,000 字）；`skills`（项目 `.dsh/skills`、`.agents/skills` 以及用户级 skills 目录下的 `SKILL.md`，带 YAML frontmatter） | 每会话 AGENTS.md ≤16k 字；skill 一个文件一个 | 你自己写。橘宝本机的例子：`TOOLS.md` 5.3 KB（机器目录、可用命令、Celeste 离线副本在哪…），skills 有 `celeste-mod`、`speak-human` |
| 9 | **聊天记录** | dsh-im 自己的存储（`im_messages` 等），不归 orange-bot 管 | 随群增长 | **没有现成的可搬**——从你自己服务的群开始积累 |
| 10 | **外部知识** | 模型自带 + dsh 的 `tool-web`（DeepSeek search/fetch API）+ workspace 里的仓库源码/文档 | — | 你的项目仓库、issue/PR、文档站、领域资料 |
| 11 | **GitHub 跟进** | `gh` CLI 登录的那个账号；`task_link` 登记过的 PR/issue 每 120 秒轮询一次通知，有新评论/review 就转给对应的 worker | — | 你自己的 GitHub 账号 |

**「要多少」的直白算法**：
- 框架代码：3 个仓库（`deepseek-harness` 最大）
- 人设：仓库自带 3.2k 字，改不改随你
- 配置：26 个 env 键 + 一份项目清单
- 记忆 / 用户标签 / 表情：**从 0 开始，按用增长**
- 1 台 2C2G 的机器或家用电脑就够；QQ 官方 bot 线全出站，**不需要公网 IP**

---

## 三、去哪儿找

| 要找的 | 去哪 |
|---|---|
| 框架本体 | https://github.com/deepseek-ai/deepseek-harness （文档站 https://deepseek-harness.github.io/deepseek-harness/ ；npm `@deepseek-ai/dsh`） |
| IM 插件集 | https://github.com/std-microblock/dsh-im-extras （飞书部署文档 `docs/feishu-deployment.md`） |
| 橘宝本体 + 内置人设 + 部署模板 | https://github.com/std-microblock/orange-bot （看默认分支 `dsh-im`；`deploy/`、`packages/dsh-plugin-orange/src/persona.ts`） |
| 模型 API key | https://platform.deepseek.com |
| QQ 官方机器人 | https://q.qq.com ；平台文档 https://github.com/tencent-connect/bot-docs |
| 协议上游 | https://github.com/satorijs/satori （harness 的 `vendor/im` 是从它改写来的） |
| 旧版 koishi（只 v1 用） | https://koishi.chat / https://github.com/koishijs/koishi |
| 自部署参考脚本（未合并，v1 线） | https://github.com/std-microblock/orange-bot/pull/3 |
| 人设、记忆、用户标签、项目清单 | **只有你自己的**：面板里填 / 跑起来让 agent 攒 / 旧库用 `migrate-from-v1.mjs` 导 |
| 表情 | 你自己的 QQ 收藏或图片，面板里上传/导入 |
| 项目知识 | 你自己的 GitHub 仓库、issue/PR |
| 聊天记录 | 只有你自己部署后开始攒的 |

> 橘宝的数据库（记忆 / 用户 / 表情 / 设置）、会话记录、凭据、群 id、key 都**不在仓库里，也拿不到**：仓库是公开的，数据是本机私有的，工具守卫对 IM 会话的读文件/shell 调用直接拒绝碰这些路径。

---

## 四、最短搭建路径

> 以 `orange-bot` 默认分支 `dsh-im` 的 README + `deploy/` 为准（2026-12 快照）。三仓库 MIT，需 Node ≥ 24.9、pnpm 11（dsh 根 `package.json` 写的是 pnpm 11.28.x）。

1. **建目录**：把三个仓库放同级
   ```
   ~/orange-src/deepseek-harness   # 框架
   ~/orange-src/dsh-im-extras      # IM 插件
   ~/orange-src/orange-bot         # 橘宝本体
   ```
   （不在同级也在：`DSH_HARNESS_ROOT` / `DSH_IM_EXTRAS_ROOT`，或写 `.harness-root` / `.extras-root`）
2. **各自构建**
   ```
   cd deepseek-harness && pnpm install && pnpm build
   cd ../dsh-im-extras  && pnpm install && pnpm build
   cd ../orange-bot     && pnpm install && pnpm build
   ```
3. **填环境变量**：复制 `orange-bot/deploy/orange.env.example`，填 QQ AppID / AppSecret、`ORANGE_ADMINS`（两个 id 都写）、`ORANGE_OWNER_NAME`、`ORANGE_WORKSPACE`、`ORANGE_PROVIDER=deepseek-official`、模型名、DeepSeek 的 API key（dsh 只从 **cwd 和 `$DSH_HOME` 的 `.env`** 读环境变量，不读 profile 目录里的）
4. **渲染 profile**
   ```
   node deploy/render-profile.mjs --out "$DSH_HOME/profiles/orange"
   cd "$DSH_HOME/profiles/orange" && pnpm install
   ```
5. **起服务**：参考 `deploy/orange-bot.service` 的 `ExecStart`（`--profile orange`；示例用 systemd，`DSH_HOME` 指向你的 dsh 数据目录）。面板只在回环上，经 SSH 隧道或反代访问
6. **面板里收尾**：填 `admins` / 加群白名单 / 先开 dry run，群里 @ 一下看「响应记录」
7. **可选**：`gh auth login`（PR 跟进）、`ORANGE_IMPORT_V1`（从 v1 旧库导入）

---

## 五、坑和平台限制

- **不是「克隆一个橘宝」**：能开源的是框架、内置人设和部署模板；橘宝自己的记忆、群聊历史、表情、群配置都拿不到，得从零养。
- **QQ 官方 bot 限制**（平台侧，不在插件里）：
  - 群里默认只收 **@ 它** 的消息，被动回复窗口 5 分钟 / 一条消息最多回 5 条
  - 主动推送 2025-04-21 起停止提供 → 官方 bot 线上「自己判断要不要插话」基本用不上
  - markdown / 按钮需要平台单独开通权限
- **userbot 线（crossgram + qqnt-bridge）公开仓跑不起来**
- **v1 和 v2 分支别搞混**：默认分支 `dsh-im` = v2（本清单按它写的）；`main` = v1（单体插件 + koishi bridge + crossgram 插件，PR #3 的脚本是给 `main` 的，尚未合并）
- **迁移脚本**：`scripts/migrate-from-v1.mjs` 默认 dry run，`--write` 才导；只导 memory / users / 表情 / 设置，不导 messages / responses / tasks / llm_calls
- **人设里的隐私红线**：橘宝的人设里写了「不读机器人自己的数据 / 凭据 / 会话记录」「私有项目只在允许的会话提」，对应的工具守卫和 `leak` 开关都在 `dsh-plugin-orange` 里（`guard.enabled`、`leak.enabled`），是你自己部署时要自己想清楚要不要开的
- **成本**：模型走 API 按 token 计费；面板有「用量」页签按天 × 类别 × 模型统计；router / worker 都用 `flash` 档最便宜

---

## 相关链接一览

- [deepseek-ai/deepseek-harness](https://github.com/deepseek-ai/deepseek-harness) · [文档站](https://deepseek-harness.github.io/deepseek-harness/)
- [std-microblock/dsh-im-extras](https://github.com/std-microblock/dsh-im-extras)
- [std-microblock/orange-bot](https://github.com/std-microblock/orange-bot) · [自部署脚本 PR #3（未合并）](https://github.com/std-microblock/orange-bot/pull/3)
- [std-microblock/crossgram](https://github.com/std-microblock/crossgram)
- [QQ 机器人文档](https://github.com/tencent-connect/bot-docs) · [QQ 开放平台](https://q.qq.com)
- [satori](https://github.com/satorijs/satori) · [koishi](https://koishi.chat)
- [DeepSeek 开放平台](https://platform.deepseek.com)

---

## Celeste 模组文档：橘宝吃了多少 / 私人搜索答疑

- **一句话答案**：[celeste/README.md](celeste/README.md)（吃了多少 Everest / Helper / Modder / Mapper 文档 + Agent 怎么搭）
- 文档明细与口径：[celeste/docs-inventory.md](celeste/docs-inventory.md)
- 私人搜索答疑 Agent 的系统提示词与工作流：[celeste/AGENT.md](celeste/AGENT.md)
- 可直接跑的检索/问答脚本：[celeste/qa/](celeste/qa/)
- 反编译工具：[celeste/qa/celeste-decompile.py](celeste/qa/celeste-decompile.py)（TUI / CLI / REPL：自动检测本机 xxSpy 反编译器，把 Celeste 反编译到标准工作目录 `~/orange/celeste/src`；TUI 里可指定 Celeste 目录）
- [celeste-next-gym](https://github.com/std-microblock/celeste-next-gym)：主人开源的 Celeste 物理模拟器 / 逐帧输入工作台（本机在 `~/orange/workspace/celeste-next-gym`）
