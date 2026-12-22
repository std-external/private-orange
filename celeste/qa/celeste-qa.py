#!/usr/bin/env python3
"""celeste-qa — 本地 Celeste 模组资料的检索 + 问答小工具（不接 IM、不建向量库）。

三个子命令：
  search  在本地离线文档/源码里检索，拼出带出处的片段（纯检索，不联网）
  mods    在 celeste.weg.fan 的全量目录缓存里搜 mod（名字/作者/简介）
  ask     检索 + 调任意 OpenAI 兼容 API 回答（默认 DeepSeek）；没配置 key 就只打印拼好的 prompt

只依赖 Python 标准库；检索优先用 ripgrep（rg），没有 rg 时退回纯 Python 扫描。
API key 不读环境变量，放在 ~/.config/celeste-qa/api_key（chmod 600）或 --api-key-file 指定的文件里。
"""

from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

HOME = Path.home()

# ── 语料来源（路径不存在就跳过）────────────────────────────────────────────
REPORT_PREFIXES = (
    "celeste", "celemod", "everest", "loenn", "olympus", "frost", "contort",
    "chronia", "vivhelper", "xaphan", "helper", "sj-",
)
REPORT_GLOBS = [f"{p}*.{ext}" for p in REPORT_PREFIXES for ext in ("md", "txt")]


def default_sources() -> list[tuple[str, Path, list[str] | None, float]]:
    """(显示名, 路径, 文件 glob 列表（None = 单文件）, 权重)。"""
    ws = HOME / "orange" / "workspace"
    cel = HOME / "orange" / "celeste"
    mirror = Path(os.environ.get("CELESTE_DOCS_MIRROR", cel / "docs-mirror"))
    return [
        ("在线文档镜像", mirror, ["*.md", "*.txt"], 1.6),
        ("技巧手册", cel / "tech-handbook", ["*.typ", "*.md"], 1.6),
        ("Celeste 1.4 反编译源码", cel / "src", ["*.cs"], 1.0),
        ("Everest 源码", ws / "Everest", ["*.cs", "*.md"], 1.0),
        ("EverestUltra 文档", ws / "EverestUltra" / "EVEREST_ULTRA.md", None, 1.4),
        ("Loenn 源码", ws / "Loenn" / "src", ["*.lua"], 1.1),
        ("Loenn README", ws / "Loenn" / "README.md", None, 1.4),
        ("celeste-next-gym 文档", ws / "celeste-next-gym" / "docs", ["*.md"], 1.3),
        ("celeste-mod-cli 文档", ws / "celeste-mod-cli" / "README.md", None, 1.2),
        ("Celeste 相关报告", ws / "reports", REPORT_GLOBS, 1.4),
    ]


# ── 查询分词：ASCII 词 + 中文二元组（去掉口语停用词）───────────────────────────
STOP_PHRASES = [
    "为什么", "怎么样", "怎么办", "怎么", "如何", "什么", "哪些", "哪个", "哪里", "哪儿",
    "请问", "一下", "可以", "能不能", "是不是", "有没有", "关于", "注意", "有什么",
    "这个", "那个", "我们", "你们", "他们", "需要", "应该", "还是", "然后", "以及",
    "如果", "的话", "里面", "在哪", "怎么写", "怎么用", "怎么弄", "帮我看",
]
STOP_CHARS = set("的了呢吗啊吧吗嘛是在和与里中个这那我你他它把被给让对就也都很多么呀哦呗")
CJK_RE = re.compile(r"[\u4e00-\u9fff]+")
ASCII_RE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.\-]*")


def tokenize(query: str, limit: int = 14) -> list[str]:
    q = query.lower()
    for p in STOP_PHRASES:
        q = q.replace(p, " ")
    terms: list[str] = []

    def add(t: str) -> None:
        t = t.strip().strip("._-")
        if len(t) < 2 or t in terms:
            return
        terms.append(t)

    for m in ASCII_RE.finditer(q):
        add(m.group(0))
    for run in CJK_RE.findall(q):
        run = "".join(ch for ch in run if ch not in STOP_CHARS)
        if len(run) == 1:
            continue
        if len(run) <= 6:
            add(run)
        for i in range(len(run) - 1):
            add(run[i:i + 2])
    return terms[:limit]


# ── 检索 ──────────────────────────────────────────────────────────────────
def _rg_one(root: Path, globs: list[str] | None, terms: list[str], rg: str) -> dict[str, dict]:
    """跑一次 rg，返回 {path: {term: [line_no...]}}。"""
    cmd = [rg, "--json", "--no-config", "--no-ignore", "-i", "-F"]
    for t in terms:
        cmd += ["-e", t]
    if root.is_file():
        cmd.append(str(root))
    else:
        for g in (globs or []):
            cmd += ["--glob", g]
        cmd.append(str(root))
    proc = subprocess.run(cmd, capture_output=True, text=True, errors="ignore")
    out: dict[str, dict] = {}
    for line in proc.stdout.splitlines():
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("type") != "match":
            continue
        data = ev["data"]
        path = data["path"]["text"]
        lineno = data["line_number"]
        text = data["lines"]["text"].lower()
        for t in terms:
            if t in text:
                out.setdefault(path, {}).setdefault(t, []).append(lineno)
    return out


def _py_one(root: Path, globs: list[str] | None, terms: list[str]) -> dict[str, dict]:
    """没有 rg 时的纯 Python 兜底扫描。"""
    out: dict[str, dict] = {}
    files: list[Path] = []
    if root.is_file():
        files = [root]
    else:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if not d.startswith(".") and d != "node_modules"]
            for fn in filenames:
                if globs and not any(Path(fn).match(g) for g in globs):
                    continue
                files.append(Path(dirpath) / fn)
    for f in files:
        try:
            text = f.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        low = text.lower()
        if not any(t in low for t in terms):
            continue
        for i, line in enumerate(text.splitlines(), 1):
            ll = line.lower()
            for t in terms:
                if t in ll:
                    out.setdefault(str(f), {}).setdefault(t, []).append(i)
    return out


def _display_path(p: str) -> str:
    try:
        rel = os.path.relpath(p, HOME)
        return "~/" + rel if not rel.startswith("..") else p
    except ValueError:
        return p


def _windows(linenos: list[int], gap: int = 3) -> list[tuple[int, int, int]]:
    """把命中行合并成窗口，返回 [(start, end, 命中行数)]（行号 1-based，闭区间）。"""
    if not linenos:
        return []
    ls = sorted(set(linenos))
    res: list[tuple[int, int, int]] = []
    start = prev = ls[0]
    cnt = 1
    for n in ls[1:]:
        if n <= prev + 2 * gap + 1:
            prev = n
            cnt += 1
        else:
            res.append((max(1, start - gap), prev + gap, cnt))
            start = prev = n
            cnt = 1
    res.append((max(1, start - gap), prev + gap, cnt))
    return res


def search(query: str, top: int = 8, max_chars: int = 8000,
           sources: list | None = None, verbose: bool = False) -> list[dict]:
    terms = tokenize(query)
    if not terms:
        return []
    rg = shutil.which("rg")
    file_hits: dict[str, dict] = {}
    for label, root, globs, weight in (sources or default_sources()):
        if not root.exists():
            continue
        hits = _rg_one(root, globs, terms, rg) if rg else _py_one(root, globs, terms)
        for path, termmap in hits.items():
            rec = file_hits.setdefault(path, {"terms": {}, "weight": weight, "source": label})
            for t, lines in termmap.items():
                rec["terms"].setdefault(t, []).extend(lines)

    ranked = []
    ascii_terms = [t for t in terms if t.isascii()]
    for path, rec in file_hits.items():
        distinct = len(rec["terms"])
        total = sum(len(v) for v in rec["terms"].values())
        bonus = 0.5 if any(t in os.path.basename(path).lower() for t in ascii_terms) else 0.0
        score = rec["weight"] * (distinct + 0.25 * math.log2(1 + total) + bonus)
        ranked.append((score, path, rec, total))
    ranked.sort(key=lambda x: (-x[0], -x[3], x[1]))

    snippets: list[dict] = []
    used_chars = 0
    for score, path, rec, total in ranked:
        if len(snippets) >= top or used_chars >= max_chars:
            break
        all_lines = sorted({n for v in rec["terms"].values() for n in v})
        wins = sorted(_windows(all_lines), key=lambda w: (-w[2], w[0]))
        try:
            with open(path, encoding="utf-8", errors="ignore") as fh:
                content = fh.read().splitlines()
        except OSError:
            continue
        taken = 0
        for start, end, cnt in wins:
            if taken >= 2 or used_chars >= max_chars:
                break
            start = max(1, start)
            end = min(len(content), end)
            if end < start:
                continue
            body = "\n".join(f"{i}: {content[i - 1][:400]}" for i in range(start, end + 1))
            if not body.strip():
                continue
            snippets.append({
                "source": rec["source"],
                "path": _display_path(path),
                "start": start,
                "end": end,
                "score": round(score, 2),
                "text": body,
            })
            taken += 1
            used_chars += len(body)
    if verbose:
        print(f"[检索词] {' '.join(terms)} → {len(file_hits)} 个文件命中", file=sys.stderr)
    return snippets


# ── mod 目录搜索 ───────────────────────────────────────────────────────────
def default_catalog() -> Path:
    return Path(os.environ.get("CELESTE_MOD_CATALOG",
                               HOME / ".cache" / "celeste-mod" / "catalog.json"))


TAG_RE = re.compile(r"<[^>]+>")


def strip_html(s: str) -> str:
    s = re.sub(r"<br\s*/?>", " ", s or "", flags=re.I)
    s = TAG_RE.sub("", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def search_mods(query: str, top: int = 8) -> list[dict]:
    cat = default_catalog()
    if not cat.exists():
        return []
    try:
        data = json.loads(cat.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    terms = tokenize(query)
    if not terms:
        return []
    hits = []
    for it in data.get("items", []):
        name = (it.get("name") or "").lower()
        sub = (it.get("subtitle") or "").lower()
        author = (it.get("submitter") or "").lower()
        desc = strip_html(it.get("description") or "").lower()
        score = 0.0
        matched = 0
        for t in terms:
            s = 0.0
            if t in name:
                s += 6
            if t in sub:
                s += 2
            if t in author:
                s += 4
            if t in desc:
                s += 1
            if s:
                matched += 1
                score += s
        if not matched:
            continue
        score += 0.1 * math.log2(1 + int(it.get("downloads") or 0))
        hits.append((score, it))
    hits.sort(key=lambda x: (-x[0], -int(x[1].get("downloads") or 0)))
    out = []
    for score, it in hits[:top]:
        out.append({
            "name": it.get("name"),
            "author": it.get("submitter"),
            "id": it.get("id"),
            "category": " / ".join(x for x in (it.get("categoryName"), it.get("subCategoryName")) if x),
            "updated": (it.get("updateTime") or "")[:10],
            "downloads": it.get("downloads"),
            "page": it.get("pageUrl"),
            "desc": strip_html(it.get("description") or it.get("subtitle") or "")[:160],
        })
    return out


# ── 问答 ──────────────────────────────────────────────────────────────────
SYSTEM_PROMPT = (
    "你是 Celeste 模组资料助手，只依据检索到的【参考资料】回答问题。\n"
    "规则：\n"
    "1. 每条结论后面标出处编号（[1]、[2]… 对应文档/源码片段；[M1]、[M2]… 对应 mod 目录），"
    "并给出 路径 L行号（或 mod id），供人核对原文。\n"
    "2. 参考资料里没有的内容直接说「资料里没有」，不要凭印象编造 API、字段名、版本号、帧数。\n"
    "3. 蔚蓝机制/API 的细节以原文为准：源码（Celeste 1.4 反编译、Everest）> 技巧手册 > wiki > 报告；"
    "资料之间有冲突时把两边都列出来。\n"
    "4. 问「注意事项」时把踩坑/限制/兼容性单独列一节。\n"
    "5. 中文回答：先结论，再列依据，最后写「注意事项」。\n"
)


def build_prompt(query: str, snippets: list[dict], mods: list[dict]) -> str:
    parts = []
    if snippets:
        parts.append("# 参考资料（文档/源码片段）")
        for i, s in enumerate(snippets, 1):
            parts.append(f"[{i}] {s['source']} · {s['path']} L{s['start']}-{s['end']}\n{s['text']}")
    if mods:
        parts.append("# 参考资料（mod 目录命中，celeste.weg.fan 镜像）")
        for i, m in enumerate(mods, 1):
            parts.append(
                f"[M{i}] {m['name']} · 作者 {m['author']} · id {m['id']} · {m['category']} · "
                f"更新 {m['updated']} · 下载 {m['downloads']} · {m['page']}\n简介：{m['desc']}"
            )
    if not parts:
        parts.append("# 参考资料\n（本地检索没有命中任何资料）")
    parts.append(f"# 问题\n{query}")
    return "\n\n".join(parts)


def read_api_key(path: str | None) -> str:
    for p in ([Path(path)] if path else []) + [HOME / ".config" / "celeste-qa" / "api_key"]:
        try:
            if p.is_file():
                key = p.read_text(encoding="utf-8").strip()
                if key:
                    return key
        except OSError:
            pass
    return ""


def call_llm(prompt: str, model: str, api_base: str, api_key: str, timeout: int = 120) -> str:
    url = api_base.rstrip("/") + "/chat/completions"
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
        "stream": False,
    }
    req = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"].strip()


# ── 命令行 ────────────────────────────────────────────────────────────────
def _sources_with_extra(extra: list[str] | None) -> list:
    if not extra:
        return default_sources()
    out = default_sources()
    for p in extra:
        path = Path(p).expanduser()
        out.append((f"自定义·{path.name}", path, ["*.md", "*.txt", "*.cs", "*.lua", "*.typ", "*.json"], 1.3))
    return out


def cmd_search(args: argparse.Namespace) -> int:
    snips = search(args.query, top=args.top, max_chars=args.max_chars,
                   sources=_sources_with_extra(args.source), verbose=args.verbose)
    if args.json:
        print(json.dumps(snips, ensure_ascii=False, indent=1))
        return 0 if snips else 1
    if not snips:
        print("（没有命中）", file=sys.stderr)
        return 1
    for i, s in enumerate(snips, 1):
        print(f"### [{i}] {s['source']} · {s['path']} L{s['start']}-{s['end']}")
        print(s["text"])
        print()
    return 0


def cmd_mods(args: argparse.Namespace) -> int:
    mods = search_mods(args.query, top=args.top)
    if args.json:
        print(json.dumps(mods, ensure_ascii=False, indent=1))
        return 0 if mods else 1
    if not mods:
        print("（目录缓存里没有命中；缓存不存在请先跑 cm refresh）", file=sys.stderr)
        return 1
    for i, m in enumerate(mods, 1):
        print(f"[M{i}] {m['name']}  ·  {m['author']}  ·  {m['category']}")
        print(f"     id={m['id']}  更新 {m['updated']}  下载 {m['downloads']}")
        print(f"     {m['page']}")
        print(f"     {m['desc']}")
    return 0


def cmd_ask(args: argparse.Namespace) -> int:
    snips = search(args.query, top=args.top, max_chars=args.max_chars,
                   sources=_sources_with_extra(args.source), verbose=args.verbose)
    mods = search_mods(args.query, top=args.mods)
    prompt = build_prompt(args.query, snips, mods)
    if args.context_out:
        Path(args.context_out).write_text(prompt, encoding="utf-8")
    if args.no_llm:
        print(prompt)
        return 0
    api_key = args.api_key or read_api_key(args.api_key_file)
    if not api_key:
        print("没有找到 API key：把 key 写进 ~/.config/celeste-qa/api_key（chmod 600）"
              "或用 --api-key-file 指定。下面是拼好的 prompt，可以自己贴给任意模型：", file=sys.stderr)
        print(prompt)
        return 2
    model = args.model or "deepseek-chat"
    api_base = args.api_base or "https://api.deepseek.com"
    try:
        print(call_llm(prompt, model, api_base, api_key))
    except urllib.error.HTTPError as e:
        print(f"API 请求失败：HTTP {e.code} {e.read().decode('utf-8', 'ignore')[:300]}", file=sys.stderr)
        return 1
    except Exception as e:  # noqa: BLE001
        print(f"API 请求失败：{e}", file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="celeste-qa.py",
        description="本地 Celeste/Everest 文档检索 + mod 目录搜索 + 可选 LLM 问答",
        epilog="示例：\n"
               "  celeste-qa.py search '擦角' -n 3\n"
               "  celeste-qa.py mods FrostHelper -n 5\n"
               "  celeste-qa.py ask 'FrostHelper 的实体在 Loenn 里怎么放？'\n",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("search", help="检索本地文档/源码片段")
    p.add_argument("query")
    p.add_argument("-n", "--top", type=int, default=8)
    p.add_argument("--max-chars", type=int, default=8000)
    p.add_argument("--json", action="store_true")
    p.add_argument("-v", "--verbose", action="store_true")
    p.add_argument("--source", action="append", default=[], help="额外语料目录/文件，可重复")
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("mods", help="搜 mod 目录缓存")
    p.add_argument("query")
    p.add_argument("-n", "--top", type=int, default=8)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_mods)

    p = sub.add_parser("ask", help="检索 + 调模型回答")
    p.add_argument("query")
    p.add_argument("-n", "--top", type=int, default=8)
    p.add_argument("--mods", type=int, default=5)
    p.add_argument("--max-chars", type=int, default=8000)
    p.add_argument("--model", default=None)
    p.add_argument("--api-base", default=None, help="OpenAI 兼容 API 根地址，默认 https://api.deepseek.com")
    p.add_argument("--api-key", default=None, help="直接给 key（不推荐，会进 shell 历史）")
    p.add_argument("--api-key-file", default=None, help="key 文件，默认 ~/.config/celeste-qa/api_key")
    p.add_argument("--no-llm", action="store_true", help="只打印拼好的 prompt，不调 API")
    p.add_argument("--context-out", default=None, help="把 prompt 另存为文件")
    p.add_argument("-v", "--verbose", action="store_true")
    p.add_argument("--source", action="append", default=[], help="额外语料目录/文件，可重复")
    p.set_defaults(func=cmd_ask)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
