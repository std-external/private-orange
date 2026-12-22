#!/usr/bin/env bash
# 把在线的 Celeste 模组文档镜像到本地，供 celeste-qa.py 检索。
# 用法：bash sync-docs.sh            （默认镜像到 ~/orange/celeste/docs-mirror）
#       CELESTE_DOCS_MIRROR=/path bash sync-docs.sh
set -euo pipefail

MIRROR="${CELESTE_DOCS_MIRROR:-$HOME/orange/celeste/docs-mirror}"
mkdir -p "$MIRROR"

# 仓库名|git 地址
WIKIS=(
  "resources-wiki|https://github.com/EverestAPI/Resources.wiki.git"
  "modresources-wiki|https://github.com/EverestAPI/ModResources.wiki.git"
  "loenn-wiki|https://github.com/CelestialCartographers/Loenn.wiki.git"
  "frosthelper-wiki|https://github.com/JaThePlayer/FrostHelper.wiki.git"
  "vivhelper-wiki|https://github.com/vivianlonging/VivHelper.wiki.git"
  "chroniahelper-wiki|https://github.com/Und3rDragon/ChroniaHelper.wiki.git"
)

for entry in "${WIKIS[@]}"; do
  name="${entry%%|*}"
  url="${entry#*|}"
  dir="$MIRROR/$name"
  if [ -d "$dir/.git" ]; then
    git -C "$dir" fetch -q --depth 1 origin && git -C "$dir" reset -q --hard FETCH_HEAD
  else
    git clone -q --depth 1 "$url" "$dir"
  fi
  echo "$name: $(find "$dir" -maxdepth 3 -name '*.md' | wc -l | tr -d ' ') 页"
done

# 社区自定义实体总目录（2.6 MB 单页，自动生成，含各 helper 的实体/触发器/sample everest.yaml）
RAW="$MIRROR/.custom-entity-catalog.html"
OUT="$MIRROR/custom-entity-catalog.txt"
if curl -fsSL --max-time 60 "https://maddie480.ovh/celeste/custom-entity-catalog" -o "$RAW"; then
  python3 - "$RAW" "$OUT" <<'PY'
import html, re, sys
raw, out = sys.argv[1], sys.argv[2]
h = open(raw, encoding="utf-8", errors="ignore").read()
h = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", h, flags=re.S | re.I)
h = re.sub(r"<h3[^>]*>", "\n\n## ", h, flags=re.I)
h = re.sub(r"<h4[^>]*>", "\n### ", h, flags=re.I)
h = re.sub(r"<(br|/p|/div|/li|/tr)[^>]*>", "\n", h, flags=re.I)
h = re.sub(r"<[^>]+>", " ", h)
h = html.unescape(h)
h = re.sub(r"[ \t]+", " ", h)
h = re.sub(r"\n\s*\n+", "\n\n", h)
open(out, "w", encoding="utf-8").write(h.strip() + "\n")
print(f"custom-entity-catalog: {len(h)} 字符 → {out}")
PY
else
  echo "custom-entity-catalog 下载失败（跳过，不影响 wiki 镜像）" >&2
fi

echo "镜像完成：$MIRROR"
