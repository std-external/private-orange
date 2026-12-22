# Celeste 文档清单 + 私人搜索答疑方案

> 回答群友 yzc3582 的问题：「其实我是想要方便地 AI 搜索 MOD 及注意事项，做私人搜索答疑，不接入 IM。换句话说：请告诉我你吃了多少 Everest / Helper / Modder / Mapper 文档。」
>
> 一句话答案：**橘宝并没有把 Everest 文档"吃进模型"——不训练、不微调、不建向量库。** 能算"吃了"的只有三块：① 模型权重自带的公开常识（不可清点、也不可靠）；② 这台机器上实际躺着、能 `rg` 的离线资料（约 **16 MB 文本 / 2,100+ 个文件** + 一份 **6,542 条 mod 目录**）；③ 在线可现查的社区文档（两个 Everest wiki 共 **96 页**、Loenn wiki 18 页、Helper wiki、自定义实体总目录）。下面把每一块列清楚，并给出一个不接 IM、在本机就能跑的私人搜索答疑方案（[`qa/`](qa/) 里是能直接跑的脚本）。

## 文件

| 文件 | 内容 |
|---|---|
| [docs-inventory.md](docs-inventory.md) | **吃了多少**：权重 / 本机离线 / 在线源 / 私有积累，逐项体量、路径、更新方式 |
| [private-qa-plan.md](private-qa-plan.md) | **私人搜索答疑方案**：怎么用这些语料做一个不接 IM 的本地 AI 搜索问答 |
| [qa/celeste-qa.py](qa/celeste-qa.py) | 能直接跑的检索 + 问答脚本（`search` / `mods` / `ask`，只用 Python 标准库） |
| [qa/sync-docs.sh](qa/sync-docs.sh) | 把在线文档（6 个 wiki + 实体总目录）镜像到本地，供检索 |
| [qa/README.md](qa/README.md) | 脚本用法、语料路径、环境变量 |

## 30 秒速览：能查什么、靠什么查

| 问题 | 靠哪个语料（本机路径） | 量 |
|---|---|---|
| 蔚蓝机制 / 技巧怎么触发、帧数多少 | 技巧手册 `~/orange/celeste/tech-handbook`；反编译源码 `~/orange/celeste/src` | 121 个 `.typ` 条目 + 181 页 PDF；919 个 `.cs` / 163,734 行 |
| 某个实体 / 触发器是哪个 helper 的、怎么摆 | 自定义实体总目录（在线镜像）+ Loenn 源码实体定义 + Helper wiki | 332 个 mod 小节 / 872 个条目；148+43 个 Loenn 插件 |
| 某个 mod 是什么、作者、依赖、注意啥 | `cm` 客户端 + 全量目录缓存 `~/.cache/celeste-mod/catalog.json` | 6,542 条（含 4.1M 字符简介） |
| 写代码 mod / API / 事件 / `everest.yaml` | Everest 源码 `~/orange/workspace/Everest`（456 个 `.cs` / 83,921 行）+ Everest wiki | 源码 + 74 页 wiki |
| 「注意事项」/ 踩过的坑 | `~/orange/workspace/reports` 里 355 篇 Celeste 相关报告 | 5.25 MB 中文笔记 |

**结论**：离线语料 ≈ 16 MB 纯文本（2,100+ 个文件），在线还能再镜像 ~2 MB wiki 文本 + 2.6 MB 实体目录；mod 目录缓存 22.7 MB JSON。检索 0.3～0.5 秒，不花钱、不联网；要 AI 总结时再把检索到的片段（默认 ≤8,000 字符）交给 DeepSeek 或任意 OpenAI 兼容模型。

> 橘宝的私有记忆、聊天记录、群配置不在这里，也不对外（见主 [README](../README.md)）。本分支只写公开文档、公开仓库和本机工具。
