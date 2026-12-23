# celeste-qa 脚本用法

`celeste-qa.py`：本地 Celeste/Everest 文档检索 + mod 目录搜索 + 可选 LLM 问答。只依赖 Python 3 标准库和 `rg`（ripgrep；没有 `rg` 会退回纯 Python 扫描，但慢一些）。

```
celeste/
├── celeste-qa.py     # 主脚本（search / mods / ask）
├── celeste-decompile.py  # 自动检测本机 xxSpy 并反编译 Celeste 到标准工作目录（TUI/CLI/REPL）
├── sync-docs.sh      # 把 6 个 wiki + 自定义实体总目录镜像到本地
├── README.md         # 本文件
├── ../README.md      # 吃了多少文档 + Agent 总览
├── ../AGENT.md       # 系统提示词 + 工作流（抄进任何 agent 运行时）
└── ../docs-inventory.md  # 文档明细
```

## 三个子命令

```bash
# 1) 纯检索：本地文档/源码 → 带路径:行号的片段（不联网、不花钱）
python3 celeste-qa.py search '擦角' -n 3
python3 celeste-qa.py search 'EntityMover 注意事项' -n 5 --max-chars 4000
python3 celeste-qa.py search 'On.AreaEnter' --json          # 给脚本用
python3 celeste-qa.py search 'hyper 触发' -v                 # -v 在 stderr 打印切出来的检索词

# 2) 搜 mod：读 celeste.weg.fan 的全量目录缓存
python3 celeste-qa.py mods 'FrostHelper' -n 5
python3 celeste-qa.py mods '皮肤 中文' --json

# 3) 检索 + 问答：默认调 DeepSeek（OpenAI 兼容），上下文不足会自动在 prompt 里写明
python3 celeste-qa.py ask 'hyper 怎么触发，有什么注意事项'
python3 celeste-qa.py ask 'FrostHelper 的实体在 Loenn 里怎么放' -n 10 --mods 3
python3 celeste-qa.py ask '某个问题' --no-llm               # 只打印 prompt（自己贴给任意模型）
python3 celeste-qa.py ask '某个问题' --context-out /tmp/q.md  # prompt 另存文件
```

通用选项：`-n/--top`（片段/条数，默认 8）、`--max-chars`（上下文上限，默认 8000）、`--json`；`search`/`ask` 还支持 `--source <目录或文件>`（可重复）临时追加语料，例如解包后的某个 mod 源码。

## API key 与模型

- key **不放环境变量**：写进 `~/.config/celeste-qa/api_key`（`chmod 600`），或 `--api-key-file <路径>`。
- 默认 `--api-base https://api.deepseek.com`、`--model deepseek-chat`；任何 OpenAI 兼容接口都行：
  `--api-base https://xxx/v1 --model xxx`。
- 没配 key 时 `ask` 打印拼好的 prompt 并返回退出码 2，不会报错崩掉。

## 环境变量（可选）

| 变量 | 默认 | 作用 |
|---|---|---|
| `CELESTE_DOCS_MIRROR` | `~/orange/celeste/docs-mirror` | 镜像文档目录（`sync-docs.sh` 和 `celeste-qa.py` 都读它） |
| `CELESTE_MOD_CATALOG` | `~/.cache/celeste-mod/catalog.json` | mod 目录缓存路径 |

## 语料

见脚本顶部 `default_sources()`：镜像文档、技巧手册、Celeste 反编译源码、Everest 源码、EverestUltra 文档、Loenn 源码/README、celeste-next-gym 文档、celeste-mod-cli 文档（`cm`，可以在 <https://codeberg.org/kaizoplant/celeste-mod-cli/> 获取）、Celeste 相关报告。路径不存在的自动跳过；换成你自己的目录改这个函数即可（`(显示名, 路径, 文件glob 列表或 None, 权重)`）。

## 分词 / 打分（想调效果看这里）

- 查询切成：ASCII 词（含 `.` `_` `-`，如 `On.AreaEnter`、`everest.yaml`）+ 中文二元组（去掉「为什么/怎么/什么/可以…」等口语停用词和「的了吗呢在…」等虚字）。
- 每个语料目录跑一次 `rg --json -i -F`，按「命中的不同检索词数 × 语料权重 + 命中总数对数 + 文件名命中」给文件打分，再取 top 文件、把命中行合并成 ±3 行窗口，最多每文件 2 段。
- `mods` 按 名字×6 / 作者×4 / 副标题×2 / 简介×1 + 下载量对数 打分。

## 自测（不联网）

```bash
export CELESTE_DOCS_MIRROR=/tmp/celeste-mirror
bash sync-docs.sh                                 # 需要网络；约 10 秒
python3 celeste-qa.py search '擦角' -n 1          # 应命中 techs/dashless-tech/3-13-cornerslip.typ
python3 celeste-qa.py mods 'FrostHelper' -n 1     # 应命中 Frost Helper（JaThePlayer）
python3 celeste-qa.py ask 'hyper 怎么触发' --no-llm | head
```

## 反编译：celeste-decompile.py

`celeste-decompile.py`：自动检测本机反编译器（xxSpy：`ilspycmd` / `dnSpy.Console` 等），找到 Celeste 游戏本体，把 Celeste 反编译到**标准工作目录** `~/orange/celeste/src`（就是 `celeste-qa.py search` 的「Celeste 1.4 反编译源码」语料）。给私人橘宝用，只依赖 Python 3 标准库。

三个入口（共用同一套检测 / 命令拼装 / 原子换入逻辑）：

| 入口 | 命令 | 说明 |
|---|---|---|
| **TUI** | `python3 celeste-decompile.py`（或 `tui`） | curses 界面：选反编译器 → **指定 Celeste 目录**（自动候选 + 手动输入/粘贴路径）→ 确认输出目录 → 反编译 → 看结果；运行中 Esc 取消。`--plain` 或非 tty 时自动退回逐行问答 |
| **CLI** | `celeste-decompile.py detect` / `decompile [--dry-run]` | 一行命令：自动检测 / 直接反编译（`--celeste` `--out` `--tool` `--no-pdb` `--no-backup` `--quiet` `--json`） |
| **REPL** | `celeste-decompile.py repl` | 逐条：`detect` / `tool <n\|名字\|路径>` / `celeste <n\|路径>` / `out [路径]` / `plan` / `run` / `status` / `pdb on\|off` / `backup on\|off` / `quit` |
| 自测 | `celeste-decompile.py selftest` | 用假 `ilspycmd` / `dnSpy.Console` 脚本在临时目录跑 37 项检查（不联网、不碰真实 `~/orange`） |

### 自动检测（xxSpy）

- **命令行**（能直接反编译）：`ilspycmd`（推荐，`dotnet tool install -g ilspycmd`）、`dnSpy.Console` / `dnSpy-x86.Console`（dnSpy / dnSpyEx 发行包）
- **仅图形界面**（会列出但不能命令行调用，只作提示）：`ILSpy.app`、`dnSpy.exe` 等
- **找的地方**：`PATH`、`~/.dotnet/tools`、`/usr/local/bin`、`/opt/homebrew/bin`、`~/Applications`、`/Applications`、`~/Downloads`、`~/Desktop`、`~/tools`、`~/bin`（名字带 `spy` 的目录再往里看一层）；Windows 另加 `%LOCALAPPDATA%\Programs`、`%LOCALAPPDATA%\Microsoft\dotnet\tools`、`C:\tools`、scoop / chocolatey；也可用环境变量 `CELESTE_DECOMPILER=<路径>` 直接指定

### Celeste 目录候选（TUI 第 2 步选择或手动输入）

`$CELESTE_GAME_DIR`、`~/orange/celeste/game`（标准工作目录）、`~/orange/celeste-mac/Celeste.app/Contents/Resources`、Steam 库里的 `steamapps/common/Celeste`（macOS / Windows / Linux + `libraryfolders.vdf` 里登记的其他库）。手动输入接受目录、`Celeste.exe`、`Celeste.app` 或含 `Celeste.app` 的目录。

### 标准工作目录（`ORANGE_HOME` 可改根目录，默认 `~/orange`）

| 路径 | 内容 |
|---|---|
| `~/orange/celeste/game` | 游戏本体 `Celeste.exe` + `Celeste.pdb` + `Content/` |
| `~/orange/celeste/src` | 反编译输出（ILSpy 工程，919 个 `.cs` / 163,734 行） |
| `~/orange/workspace/celeste-next-gym` | 主人开源的 Celeste 物理模拟器 / 逐帧输入工作台：<https://github.com/std-microblock/celeste-next-gym> |

### 反编译口径（与 [../README.md](../README.md) 一致，ilspycmd 11.x 实测约 3–14 秒）

```bash
ilspycmd -p --nested-directories -usepdb --disable-updatecheck -r <game> -o <out> <game>/Celeste.exe   # 默认
dnSpy.Console -o <out> <game>/Celeste.exe                                                              # dnSpy 线
```

- `ilspycmd`：`--nested-directories` / `--disable-updatecheck` 会先看该版本 `--help` 有没有再加；有 `Celeste.pdb` 才加 `-usepdb`（没 pdb 会在摘要里标出来，变量名会变成 `num1`）。
- `dnSpy.Console`：没有 `-usepdb` / `--nested-directories`，自动读同目录 pdb，输出结构略不同（带 `Celeste.sln`）。
- **落盘**：先写到输出目录同级的临时目录 → 校验有 `.cs` → 旧目录改名 `src.bak-<时间>` 备份 → 原子换入；失败/取消时旧目录原样不动、临时目录清掉（`--no-backup` 才直接删旧目录）。
- 默认输出 = `~/orange/celeste/src`；本机已有 919 个 `.cs`，重跑会先备份再换。

### 常用

```bash
python3 celeste-decompile.py                              # TUI（要指定 Celeste 目录就用这个）
python3 celeste-decompile.py detect                       # 检测本机 xxSpy + Celeste 目录 + 输出目录现状（--json）
python3 celeste-decompile.py decompile --dry-run          # 只打印命令不执行
python3 celeste-decompile.py decompile --celeste ~/orange/celeste/game
python3 celeste-decompile.py repl
```

环境变量：`ORANGE_HOME`（改 `~/orange` 根目录）、`CELESTE_GAME_DIR`（直接指定游戏目录）、`CELESTE_DECOMPILER`（直接指定反编译器路径）。
