# celeste-qa 脚本用法

`celeste-qa.py`：本地 Celeste/Everest 文档检索 + mod 目录搜索 + 可选 LLM 问答。只依赖 Python 3 标准库和 `rg`（ripgrep；没有 `rg` 会退回纯 Python 扫描，但慢一些）。

```
celeste/
├── celeste-qa.py     # 主脚本（search / mods / ask）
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
