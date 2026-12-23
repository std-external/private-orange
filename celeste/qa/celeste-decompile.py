#!/usr/bin/env python3
"""celeste-decompile.py — 自动检测本机反编译器（xxSpy），把 Celeste 反编译到标准工作目录。

给私人橘宝用（不接 IM）。三个入口，共用同一套检测 / 命令拼装 / 落盘逻辑：

  TUI     python3 celeste-decompile.py            （或 `tui`） curses 界面，一步步选：
          选反编译器 → 指定 Celeste 目录 → 确认输出目录 → 反编译 → 看结果
  CLI     python3 celeste-decompile.py detect     自动检测本机反编译器 / Celeste 目录 / 输出目录现状
          python3 celeste-decompile.py decompile  一行命令直接反编译（可 --dry-run）
  REPL    python3 celeste-decompile.py repl       逐条交互：detect / celeste / tool / out / plan / run …

「本机已有的 xxSpy」指 .NET 反编译器：
  - ilspycmd（ILSpy 命令行工具，推荐；`dotnet tool install -g ilspycmd` 或随 ILSpy 发行）
  - dnSpy.Console / dnSpy-x86.Console（dnSpy / dnSpyEx 发行包里的命令行版）
  - 同时会报告 ILSpy.app / dnSpy.exe 这类只有图形界面的（不能命令行调用，只作提示）
会在 PATH、~/.dotnet/tools、/usr/local/bin、/opt/homebrew/bin、/Applications、
以及 Windows 的 %LOCALAPPDATA%\\Programs、C:\\tools、scoop/chocolatey 等常见位置找。

标准工作目录（`ORANGE_HOME` 环境变量可改根目录，默认 ~/orange）：
  <ORANGE_HOME>/celeste/game              Celeste 游戏本体（Celeste.exe + Celeste.pdb + Content/）
  <ORANGE_HOME>/celeste/src               反编译输出目录（ILSpy 工程：Celeste.csproj + 919 个 .cs）
  <ORANGE_HOME>/celeste/docs-mirror        在线 wiki 镜像（qa/sync-docs.sh）
  ~/orange/workspace/celeste-next-gym      主人开源的 Celeste 物理模拟器 / 逐帧输入工作台
                                           （std-microblock/celeste-next-gym，
                                            https://github.com/std-microblock/celeste-next-gym ）

反编译口径（与 celeste/README.md、docs-inventory.md 一致，本机 ilspycmd 11.x 实测约 3–14 秒）：
  ilspycmd -p --nested-directories -usepdb --disable-updatecheck \\
      -r <game_dir> -o <out_dir> <game_dir>/Celeste.exe
  dnSpy.Console -o <out_dir> <game_dir>/Celeste.exe
（dnSpy.Console 没有 --nested-directories，输出目录结构会略有不同；要跟本机 919 文件的口径完全一致就用 ilspycmd。）

安全落盘：先写到输出目录同级的临时目录，成功并校验出 .cs 之后才原子换入；旧目录改名为
`src.bak-<时间>` 保留（`--no-backup` 才直接删旧目录）。失败时旧目录原样不动、临时目录清掉。

只依赖 Python 3 标准库（curses 在 Windows 上不可用时会退回逐行问答；readline 同理）。
"""

from __future__ import annotations

import argparse
import cmd
import collections
import io
import json
import os
import queue
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

try:  # Windows 没有 curses；TUI 会退回逐行问答
    import curses
except Exception:  # noqa: BLE001
    curses = None  # type: ignore[assignment]

try:
    import readline  # noqa: F401  （REPL 行编辑；没有也能跑）
except Exception:  # noqa: BLE001
    pass


# ── 标准工作目录 ─────────────────────────────────────────────────────────────

def _home(env: dict | None = None) -> Path:
    env = os.environ if env is None else env
    return Path(env.get("HOME") or env.get("USERPROFILE") or Path.home())


def standard_paths(env: dict | None = None) -> dict[str, Path]:
    """标准工作目录（与 README / docs-inventory 的 ~/orange/celeste 口径一致）。"""
    env = os.environ if env is None else env
    home = _home(env)
    orange = Path(env.get("ORANGE_HOME") or (home / "orange"))
    celeste = orange / "celeste"
    workspace = orange / "workspace"
    return {
        "home": home,
        "orange_home": orange,
        "celeste": celeste,
        "game": celeste / "game",
        "src": celeste / "src",
        "mirror": celeste / "docs-mirror",
        "workspace": workspace,
        "next_gym": workspace / "celeste-next-gym",
        "mac_app": orange / "celeste-mac" / "Celeste.app" / "Contents" / "Resources",
    }


def _disp(p: Path | str, home: Path | None = None) -> str:
    """把家目录缩成 ~/ 显示。"""
    home = home or _home()
    try:
        rel = os.path.relpath(str(Path(p).expanduser()), home)
    except ValueError:
        return str(p)
    return "~/" + rel if not rel.startswith("..") else str(p)


# ── xxSpy 检测 ───────────────────────────────────────────────────────────────

# 已知的工具名（小写比较）。dnSpy 的发行包改名比较多，所以另外用名字规则兜底。
KNOWN_NAMES = [
    "ilspycmd", "ilspycmd.exe",
    "dnSpy.Console", "dnSpy.Console.exe",
    "dnSpy-x86.Console", "dnSpy-x86.Console.exe",
    "dnSpy.Console.netcore", "dnSpy.Console.netcore.exe",
    "dnSpy-x64.Console", "dnSpy-x64.Console.exe",
    "dnSpy", "dnSpy.exe", "dnSpy-x86", "dnSpy-x86.exe", "dnSpy-x64", "dnSpy-x64.exe",
    "dnSpy.app", "dnSpy-netcore.app",
    "ILSpy", "ILSpy.exe", "ILSpy.app",
]

KIND_LABEL = {
    "ilspycmd": "ilspycmd（ILSpy 命令行，推荐）",
    "dnspy": "dnSpy.Console（dnSpy 命令行）",
    "gui": "仅图形界面，不能命令行反编译",
}

_KIND_RANK = {"ilspycmd": 0, "dnspy": 1, "gui": 9}


def classify_tool_name(name: str) -> str | None:
    """按可执行文件名判断它是哪种反编译器：ilspycmd / dnspy / gui / None。"""
    b = name.lower()
    for suf in (".exe", ".app", ".cmd", ".bat", ".sh"):
        if b.endswith(suf):
            b = b[: -len(suf)]
            break
    if b == "ilspycmd":
        return "ilspycmd"
    if "dnspy" in b:
        return "dnspy" if "console" in b else "gui"
    if b == "ilspy":
        return "gui"
    return None


def _clean_tool_name(name: str) -> str:
    for suf in (".exe", ".cmd", ".bat", ".sh"):
        if name.lower().endswith(suf):
            return name[: -len(suf)]
    return name


@dataclass
class Decompiler:
    name: str
    path: Path
    kind: str                       # ilspycmd / dnspy / gui
    version: str = ""
    via: str = ""                   # 从哪儿找到的（PATH / ~/.dotnet/tools …）
    help_text: str | None = None    # 懒加载的 --help 输出

    @property
    def usable(self) -> bool:
        return self.kind in ("ilspycmd", "dnspy")

    def title(self) -> str:
        v = f" {self.version}" if self.version else ""
        return f"{self.name}{v}"


def _probe_version(tool: Decompiler, timeout: float = 20.0) -> str:
    if tool.version:
        return tool.version
    if tool.kind == "ilspycmd":
        try:
            r = subprocess.run([str(tool.path), "--version"], capture_output=True,
                               text=True, errors="ignore", timeout=timeout)
            out = (r.stdout or r.stderr or "").strip().splitlines()
            for line in out:
                m = re.search(r"(\d+\.\d+(?:\.\d+)*(?:[-+][\w.]+)?)", line)
                if m:
                    tool.version = m.group(1)
                    break
        except Exception:  # noqa: BLE001
            pass
    return tool.version


def tool_help_text(tool: Decompiler) -> str:
    """取 `--help` 文本（缓存）；失败返回空串。"""
    if tool.help_text is None:
        try:
            r = subprocess.run([str(tool.path), "--help"], capture_output=True,
                               text=True, errors="ignore", timeout=30)
            tool.help_text = (r.stdout or "") + (r.stderr or "")
        except Exception:  # noqa: BLE001
            tool.help_text = ""
    return tool.help_text


def _platform(env: dict) -> str:
    return env.get("_ORANGE_PLATFORM") or sys.platform


def detect_decompilers(env: dict | None = None, extra_dirs: list[Path] | None = None,
                       probe: bool = True, system_dirs: bool = True) -> list[Decompiler]:
    """扫描本机的 xxSpy 反编译器，按可用性排序（ilspycmd > dnSpy.Console > GUI）。

    system_dirs=False 时不扫 /usr/local/bin、/opt/homebrew/bin、/Applications 这些系统目录
    （自测用，避免看见宿主机真装的东西）。
    """
    env = dict(os.environ if env is None else env)
    home = _home(env)
    plat = _platform(env)
    found: dict[str, Decompiler] = {}

    def consider(p: Path, via: str) -> None:
        try:
            p = Path(p)
        except TypeError:
            return
        kind = classify_tool_name(p.name)
        if kind is None:
            return
        if not p.exists():
            return
        if kind != "gui" and plat != "win32" and p.is_file() and not os.access(p, os.X_OK):
            return
        key = os.path.realpath(p)
        if key in found:
            return
        found[key] = Decompiler(name=_clean_tool_name(p.name), path=p, kind=kind, via=via)

    # 1) PATH
    path_env = env.get("PATH", "")
    for nm in KNOWN_NAMES:
        hit = shutil.which(nm, path=path_env)
        if hit:
            consider(Path(hit), "PATH")

    # 2) 常见目录（直接子项）
    scan_dirs: list[tuple[Path, str]] = [
        (home / ".dotnet" / "tools", "~/.dotnet/tools"),
        (home / "Downloads", "~/Downloads"),
        (home / "Desktop", "~/Desktop"),
        (home / "tools", "~/tools"),
        (home / "bin", "~/bin"),
        (home / ".local" / "bin", "~/.local/bin"),
    ]
    if system_dirs:
        scan_dirs += [
            (Path("/usr/local/bin"), "/usr/local/bin"),
            (Path("/opt/homebrew/bin"), "/opt/homebrew/bin"),
        ]
    if plat == "darwin":
        scan_dirs.append((home / "Applications", "~/Applications"))
        if system_dirs:
            scan_dirs.append((Path("/Applications"), "/Applications"))
    elif plat == "win32":
        for key in ("LOCALAPPDATA", "ProgramFiles", "ProgramFiles(x86)"):
            v = env.get(key)
            if v:
                scan_dirs.append((Path(v), f"%{key}%"))
        local = env.get("LOCALAPPDATA")
        if local:
            scan_dirs.append((Path(local) / "Programs", "%LOCALAPPDATA%/Programs"))
            scan_dirs.append((Path(local) / "Microsoft" / "dotnet" / "tools", "%LOCALAPPDATA%/Microsoft/dotnet/tools"))
        choco = env.get("ChocolateyInstall") or "C:/ProgramData/chocolatey"
        scan_dirs += [
            (Path("C:/tools"), "C:/tools"),
            (Path(choco) / "bin", "chocolatey/bin"),
            (home / "scoop" / "shims", "~/scoop/shims"),
        ]
    for d in extra_dirs or []:
        scan_dirs.append((Path(d), "指定目录"))

    for root, label in scan_dirs:
        if not root.is_dir():
            continue
        try:
            entries = sorted(root.iterdir(), key=lambda x: x.name.lower())
        except OSError:
            continue
        for e in entries:
            consider(e, label)
            # 例如 ~/Downloads/dnSpy-net-win64/dnSpy.Console.exe：名字带 spy 的目录再往里看一层
            if e.is_dir() and e.suffix != ".app" and "spy" in e.name.lower():
                try:
                    subs = sorted(e.iterdir(), key=lambda x: x.name.lower())
                except OSError:
                    continue
                for sub in subs:
                    consider(sub, f"{label}/{e.name}")

    # 3) 环境变量显式指定
    explicit = env.get("CELESTE_DECOMPILER")
    if explicit:
        consider(Path(explicit).expanduser(), "$CELESTE_DECOMPILER")

    tools = sorted(found.values(), key=lambda t: (_KIND_RANK.get(t.kind, 8), len(str(t.path)), str(t.path)))
    if probe:
        for t in tools:
            if t.kind == "ilspycmd":
                _probe_version(t)
    return tools


# ── Celeste 游戏目录检测 ─────────────────────────────────────────────────────

@dataclass
class CelesteLocation:
    game_dir: Path
    exe: Path
    pdb: Path | None
    origin: str = ""

    def summary(self, home: Path | None = None) -> str:
        pdb = "Celeste.pdb" if self.pdb else "无 Celeste.pdb（变量名会是 num1 之类）"
        return f"{_disp(self.game_dir, home)}  ·  {pdb}  ·  {self.origin}"


def _celeste_from_dir(d: Path, origin: str) -> CelesteLocation | None:
    try:
        d = Path(d)
        exe = d / "Celeste.exe"
        if not exe.is_file():
            return None
        pdb = d / "Celeste.pdb"
        return CelesteLocation(game_dir=d, exe=exe, pdb=pdb if pdb.is_file() else None, origin=origin)
    except (OSError, ValueError):
        return None


def resolve_celeste(path: str | Path, origin: str = "手动指定") -> CelesteLocation:
    """把一个路径（目录 / Celeste.exe / .app 包 / 含 Celeste.app 的目录）解析成 CelesteLocation。"""
    p = Path(str(path).strip().strip('"').strip("'")).expanduser()
    tries: list[Path] = []
    if p.name.lower() == "celeste.exe" and p.is_file():
        tries.append(p.parent)
    if p.is_dir():
        tries.append(p)
        tries.append(p / "game")
        tries.append(p / "Celeste.app" / "Contents" / "Resources")
        tries.append(p / "Contents" / "Resources")
    if p.name.lower().endswith(".app"):
        tries.insert(0, p / "Contents" / "Resources")
    # 也接受直接指向 Contents/Resources 这种嵌套路径里的 exe
    for d in tries:
        loc = _celeste_from_dir(d, origin)
        if loc:
            return loc
    raise ValueError(f"没找到 Celeste.exe：{p}（给目录、Celeste.exe 或 Celeste.app 都行）")


def _steam_library_dirs(env: dict) -> list[Path]:
    """从 Steam 的 libraryfolders.vdf 里抠库目录（抠不到就返回空）。"""
    home = _home(env)
    plat = _platform(env)
    vdf: list[Path] = []
    if plat == "darwin":
        vdf.append(home / "Library" / "Application Support" / "Steam" / "steamapps" / "libraryfolders.vdf")
    elif plat == "win32":
        for key in ("ProgramFiles(x86)", "ProgramFiles"):
            v = env.get(key)
            if v:
                vdf.append(Path(v) / "Steam" / "steamapps" / "libraryfolders.vdf")
    else:
        vdf.append(home / ".steam" / "steam" / "steamapps" / "libraryfolders.vdf")
        vdf.append(home / ".local" / "share" / "Steam" / "steamapps" / "libraryfolders.vdf")
    libs: list[Path] = []
    for f in vdf:
        try:
            text = f.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for m in re.finditer(r'"path"\s+"([^"]+)"', text):
            raw = m.group(1).replace("\\\\", "\\")
            libs.append(Path(raw))
    return libs


def detect_celeste_dirs(env: dict | None = None) -> list[CelesteLocation]:
    """找本机的 Celeste 游戏目录：标准工作目录 + celeste-mac + Steam 库 + $CELESTE_GAME_DIR。"""
    env = dict(os.environ if env is None else env)
    home = _home(env)
    std = standard_paths(env)
    plat = _platform(env)
    cands: list[tuple[Path, str]] = []

    if env.get("CELESTE_GAME_DIR"):
        cands.append((Path(env["CELESTE_GAME_DIR"]).expanduser(), "$CELESTE_GAME_DIR"))
    cands += [
        (std["game"], "标准工作目录 ~/orange/celeste/game"),
        (std["mac_app"], "celeste-mac（去 Steam 版）"),
        (std["orange_home"] / "celeste-win" / "game", "标准工作目录（windows 解压）"),
    ]
    if plat == "darwin":
        cands.append((home / "Library" / "Application Support" / "Steam" / "steamapps" / "common" / "Celeste",
                      "Steam（macOS）"))
    elif plat == "win32":
        for key in ("ProgramFiles(x86)", "ProgramFiles"):
            v = env.get(key)
            if v:
                cands.append((Path(v) / "Steam" / "steamapps" / "common" / "Celeste", "Steam（Windows）"))
    else:
        cands.append((home / ".steam" / "steam" / "steamapps" / "common" / "Celeste", "Steam（Linux）"))
    for lib in _steam_library_dirs(env):
        cands.append((lib / "steamapps" / "common" / "Celeste", f"Steam 库 {lib}"))

    out: list[CelesteLocation] = []
    seen: set[str] = set()
    for d, origin in cands:
        loc = _celeste_from_dir(d, origin)
        if not loc:
            continue
        key = os.path.realpath(loc.exe)
        if key in seen:
            continue
        seen.add(key)
        out.append(loc)
    return out


# ── 输出目录统计 ─────────────────────────────────────────────────────────────

@dataclass
class Stats:
    files: int = 0
    lines: int = 0
    bytes: int = 0
    by_dir: dict[str, int] = field(default_factory=dict)
    has_project: bool = False
    has_solution: bool = False

    def describe(self) -> str:
        if not self.files:
            return "（没有 .cs）"
        mb = self.bytes / 1024 / 1024
        proj = "Celeste.csproj" if self.has_project else ("*.sln" if self.has_solution else "无工程文件")
        return f"{self.files} 个 .cs / {self.lines:,} 行 / {mb:.1f} MB / {proj}"


def scan_stats(root: Path | str) -> Stats:
    root = Path(root)
    st = Stats()
    if not root.is_dir():
        return st
    st.has_project = (root / "Celeste.csproj").is_file()
    st.has_solution = any(root.glob("*.sln"))
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in (".git", "bin", "obj")]
        for fn in filenames:
            if not fn.endswith(".cs"):
                continue
            p = Path(dirpath) / fn
            try:
                data = p.read_bytes()
            except OSError:
                continue
            st.files += 1
            st.bytes += len(data)
            st.lines += data.count(b"\n")
            rel = p.relative_to(root)
            top = rel.parts[0] if len(rel.parts) > 1 else "(根)"
            st.by_dir[top] = st.by_dir.get(top, 0) + 1
    return st


# ── 反编译命令 / 执行 / 原子换入 ─────────────────────────────────────────────

class DecompileError(RuntimeError):
    def __init__(self, message: str, tail: list[str] | None = None, rc: int | None = None):
        super().__init__(message)
        self.tail = tail or []
        self.rc = rc


class Cancelled(RuntimeError):
    pass


def build_command(tool: Decompiler, cel: CelesteLocation, out_dir: Path | str,
                  use_pdb: bool = True) -> list[str]:
    out_dir = Path(out_dir).expanduser()
    if tool.kind == "ilspycmd":
        help_text = tool_help_text(tool)
        cmd = [str(tool.path), "-p"]
        if not help_text or "--nested-directories" in help_text:
            cmd.append("--nested-directories")
        if use_pdb and cel.pdb is not None:
            cmd.append("-usepdb")
        if not help_text or "--disable-updatecheck" in help_text:
            cmd.append("--disable-updatecheck")
        cmd += ["-r", str(cel.game_dir), "-o", str(out_dir), str(cel.exe)]
        return cmd
    if tool.kind == "dnspy":
        # dnSpy.Console 没有 -usepdb / --nested-directories；它会自动读同目录的 Celeste.pdb
        return [str(tool.path), "-o", str(out_dir), str(cel.exe)]
    raise ValueError(f"{tool.name} 是图形界面工具，不能命令行反编译；请装 ilspycmd 或 dnSpy.Console")


@dataclass
class RunResult:
    command: list[str]
    out_dir: Path
    elapsed: float
    stats: Stats
    backup: Path | None = None
    tool: Decompiler | None = None
    celeste: CelesteLocation | None = None


def _backup_path(out_dir: Path) -> Path:
    ts = time.strftime("%Y%m%d-%H%M%S")
    cand = out_dir.with_name(f"{out_dir.name}.bak-{ts}")
    i = 2
    while cand.exists() or cand.is_symlink():
        cand = out_dir.with_name(f"{out_dir.name}.bak-{ts}-{i}")
        i += 1
    return cand


def _remove_path(p: Path) -> None:
    if p.is_dir() and not p.is_symlink():
        shutil.rmtree(p)
    else:
        p.unlink()


def run_decompile(tool: Decompiler, cel: CelesteLocation, out_dir: Path | str,
                  use_pdb: bool = True, keep_backup: bool = True, dry_run: bool = False,
                  log=None, cancel_event: threading.Event | None = None,
                  proc_holder: dict | None = None) -> RunResult:
    """执行反编译：写到同级临时目录 → 校验 → 旧目录备份改名 → 换入。"""
    out_dir = Path(out_dir).expanduser()
    if dry_run:
        cmd = build_command(tool, cel, out_dir, use_pdb)
        return RunResult(command=cmd, out_dir=out_dir, elapsed=0.0, stats=scan_stats(out_dir),
                         tool=tool, celeste=cel)
    if not cel.exe.is_file():
        raise DecompileError(f"Celeste.exe 不存在：{cel.exe}")
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix=f".{out_dir.name}.new-", dir=str(out_dir.parent)))
    # 命令里的 -o 必须指向临时目录（最终目录在成功换入时才出现）
    cmd = build_command(tool, cel, tmp_dir, use_pdb)
    tail: collections.deque[str] = collections.deque(maxlen=200)
    t0 = time.monotonic()
    proc = None
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, errors="replace", bufsize=1, cwd=str(cel.game_dir))
        if proc_holder is not None:
            proc_holder["proc"] = proc
        assert proc.stdout is not None
        for line in proc.stdout:
            line = line.rstrip("\r\n")
            tail.append(line)
            if log:
                log(line)
            if cancel_event is not None and cancel_event.is_set():
                try:
                    proc.kill()
                except OSError:
                    pass
                break
        rc = proc.wait()
    except KeyboardInterrupt:
        if proc is not None:
            try:
                proc.kill()
                proc.wait(timeout=5)
            except Exception:  # noqa: BLE001
                pass
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise Cancelled("已取消") from None
    finally:
        if proc is not None and proc.stdout is not None:
            try:
                proc.stdout.close()
            except Exception:  # noqa: BLE001
                pass
    elapsed = time.monotonic() - t0
    if cancel_event is not None and cancel_event.is_set():
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise Cancelled("已取消")
    if rc != 0:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise DecompileError(f"{tool.name} 退出码 {rc}", list(tail)[-20:], rc)
    stats = scan_stats(tmp_dir)
    if stats.files == 0:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise DecompileError(f"{tool.name} 跑完了，但没有生成任何 .cs 文件", list(tail)[-20:], rc)
    backup: Path | None = None
    try:
        if out_dir.exists() or out_dir.is_symlink():
            if keep_backup:
                backup = _backup_path(out_dir)
                os.rename(out_dir, backup)
            else:
                _remove_path(out_dir)
        os.rename(tmp_dir, out_dir)
    except Exception:
        if backup is not None and not out_dir.exists() and backup.exists():
            try:
                os.rename(backup, out_dir)
            except OSError:
                pass
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise
    return RunResult(command=cmd, out_dir=out_dir, elapsed=elapsed, stats=stats,
                     backup=backup, tool=tool, celeste=cel)


def result_lines(res: RunResult, home: Path | None = None) -> list[str]:
    """结果摘要（CLI / TUI / REPL 共用）。"""
    home = home or _home()
    lines = [
        f"✓ 反编译完成：{res.stats.files} 个 .cs / {res.stats.lines:,} 行 / "
        f"{res.stats.bytes / 1024 / 1024:.1f} MB → {_disp(res.out_dir, home)}"
        f"（{res.elapsed:.1f}s，{res.tool.name if res.tool else '?'}）",
    ]
    if res.backup is not None:
        lines.append(f"  旧目录已备份：{_disp(res.backup, home)}（确认没问题可以删）")
    if res.stats.by_dir:
        parts = ", ".join(f"{k} {v}" for k, v in sorted(res.stats.by_dir.items(), key=lambda kv: -kv[1]))
        lines.append(f"  分布：{parts}")
    return lines


def plan_lines(tool: Decompiler, cel: CelesteLocation, out_dir: Path,
               use_pdb: bool = True, keep_backup: bool = True, home: Path | None = None) -> list[str]:
    """确认页 / plan 命令的摘要。"""
    home = home or _home()
    cmd = build_command(tool, cel, out_dir, use_pdb)
    st = scan_stats(out_dir)
    if out_dir.exists() or out_dir.is_symlink():
        exist = f"已有：{st.describe()}"
        if keep_backup:
            exist += f"（会先备份到 {out_dir.name}.bak-<时间>）"
        else:
            exist += "（--no-backup：会被直接删除）"
    else:
        exist = "（不存在，会新建）"
    exe_line = _disp(cel.exe, home) + ("（有 Celeste.pdb）" if cel.pdb else "（无 Celeste.pdb）")
    return [
        f"反编译器：{tool.title()}  [{KIND_LABEL.get(tool.kind, tool.kind)}]  {_disp(tool.path, home)}",
        f"Celeste ：{exe_line}  [{cel.origin}]",
        f"输出目录：{_disp(out_dir, home)}",
        f"现有内容：{exist}",
        f"命令：{shlex.join(cmd)}",
    ]


# ── 会话（CLI / TUI / REPL 共用的状态）────────────────────────────────────────

@dataclass
class Session:
    env: dict = field(default_factory=lambda: dict(os.environ))
    out_dir: Path | None = None
    tool: Decompiler | None = None
    celeste: CelesteLocation | None = None
    use_pdb: bool = True
    keep_backup: bool = True
    tools: list[Decompiler] = field(default_factory=list)
    celestes: list[CelesteLocation] = field(default_factory=list)
    system_dirs: bool = True   # False = 不扫系统目录（自测用）

    def __post_init__(self) -> None:
        if self.out_dir is None:
            self.out_dir = standard_paths(self.env)["src"]

    def refresh(self) -> None:
        self.tools = detect_decompilers(self.env, system_dirs=self.system_dirs)
        self.celestes = detect_celeste_dirs(self.env)
        if self.tool is None or self.tool not in self.tools:
            usable = [t for t in self.tools if t.usable]
            self.tool = usable[0] if usable else None
        if self.celeste is None:
            self.celeste = self.celestes[0] if self.celestes else None

    @property
    def home(self) -> Path:
        return _home(self.env)


def pick_tool(session: Session, spec: str | None) -> Decompiler | None:
    """--tool / REPL `tool` 参数：序号 | 名字（ilspycmd/dnspy）| 路径。"""
    if spec is None:
        return session.tool
    s = str(spec).strip()
    if s.isdigit():
        i = int(s) - 1
        if 0 <= i < len(session.tools):
            return session.tools[i]
        raise ValueError(f"序号超出范围（1..{len(session.tools)}）")
    p = Path(s).expanduser()
    if p.exists():
        kind = classify_tool_name(p.name)
        if kind is None:
            raise ValueError(f"{p} 看起来不是 xxSpy 反编译器")
        t = Decompiler(name=_clean_tool_name(p.name), path=p, kind=kind, via="手动指定")
        if not any(os.path.realpath(x.path) == os.path.realpath(p) for x in session.tools):
            session.tools.append(t)
        return t
    low = s.lower()
    hits = [t for t in session.tools if low in t.name.lower() or (low == "dnspy" and t.kind == "dnspy")]
    if not hits:
        raise ValueError(f"没找到反编译器 {spec!r}；本机检测到：{', '.join(t.name for t in session.tools) or '无'}")
    usable = [t for t in hits if t.usable]
    return (usable or hits)[0]


# ── REPL ─────────────────────────────────────────────────────────────────────

REPL_COMMANDS = [
    ("help", "显示命令"), ("detect", "重新检测反编译器与 Celeste 目录"),
    ("tools", "列出检测到的反编译器"), ("tool", "tool <序号|名字|路径>  选择反编译器"),
    ("celeste", "celeste <序号|路径>  列出/选择 Celeste 目录"),
    ("out", "out [路径]  查看/设置输出目录"), ("plan", "打印将要执行的命令"),
    ("run", "开始反编译"), ("status", "看输出目录现状"), ("pdb", "pdb on|off"),
    ("backup", "backup on|off  旧目录是否备份"), ("quit", "退出"),
]


class Repl(cmd.Cmd):
    prompt = "celeste> "
    intro = "Celeste 反编译 REPL：输入 help 看命令；detect → celeste <n> → tool <n> → plan → run。"

    def __init__(self, session: Session, instream=None, outstream=None):
        super().__init__(stdin=instream, stdout=outstream)
        if instream is not None or outstream is not None:
            self.use_rawinput = False
        self.session = session

    # cmd.Cmd 默认把输出打到 self.stdout；这里显式写，保证可测
    def say(self, text: str = "") -> None:
        self.stdout.write(text + "\n")
        self.stdout.flush()

    def emptyline(self) -> bool:
        return False

    def do_help(self, arg: str) -> None:
        """显示命令"""
        if arg.strip():
            super().do_help(arg)
            return
        for name, desc in REPL_COMMANDS:
            self.say(f"  {name:<8} {desc}")

    def _refresh(self) -> None:
        s = self.session
        s.refresh()

    # 命令 ────────────────────────────────────────────────────────────────
    def do_detect(self, arg: str) -> None:
        """重新检测反编译器与 Celeste 目录"""
        self._refresh()
        self._print_survey()

    do_d = do_detect

    def _print_survey(self) -> None:
        s = self.session
        home = s.home
        self.say(f"反编译器（{len(s.tools)} 个）：")
        for i, t in enumerate(s.tools, 1):
            ver = f"  {t.version}" if t.version else ""
            mark = "●" if t is s.tool else " "
            usable = "" if t.usable else "  [不可命令行调用]"
            self.say(f"  {mark} [{i}] {t.name}{ver}  ({t.via}){usable}\n        {_disp(t.path, home)}")
        if not any(t.usable for t in s.tools):
            self.say("  ! 没有可用的命令行反编译器：dotnet tool install -g ilspycmd 或装 dnSpyEx 的 dnSpy.Console.exe")
        self.say(f"Celeste 目录（{len(s.celestes)} 个）：")
        for i, c in enumerate(s.celestes, 1):
            mark = "●" if s.celeste and c.game_dir == s.celeste.game_dir else " "
            self.say(f"  {mark} [{i}] {c.summary(home)}")
        if not s.celestes:
            self.say("  （没找到；用 `celeste <路径>` 手动指定 Celeste.exe / 目录 / Celeste.app）")
        st = scan_stats(s.out_dir)
        self.say(f"输出目录：{_disp(s.out_dir, home)}  —  {st.describe()}")

    def do_tools(self, arg: str) -> None:
        """列出检测到的反编译器"""
        for i, t in enumerate(self.session.tools, 1):
            ver = f" {t.version}" if t.version else ""
            mark = "●" if t is self.session.tool else " "
            self.say(f" {mark} [{i}] {t.name}{ver}  {KIND_LABEL.get(t.kind, t.kind)}  {t.path}")

    def do_tool(self, arg: str) -> None:
        """tool <序号|名字|路径>  选择反编译器"""
        if not arg.strip():
            self.do_tools("")
            return
        try:
            t = pick_tool(self.session, arg)
        except ValueError as e:
            self.say(f"✗ {e}")
            return
        self.session.tool = t
        self.say(f"已选反编译器：[{t.title()}] {t.path}")

    def do_celeste(self, arg: str) -> None:
        """celeste <序号|路径>  列出/选择 Celeste 目录"""
        s = self.session
        if not arg.strip():
            for i, c in enumerate(s.celestes, 1):
                mark = "●" if s.celeste and c.game_dir == s.celeste.game_dir else " "
                self.say(f" {mark} [{i}] {c.summary(s.home)}")
            if not s.celestes:
                self.say("（没有候选；`celeste <目录|Celeste.exe|Celeste.app>` 手动指定）")
            return
        a = arg.strip()
        try:
            if a.isdigit():
                c = s.celestes[int(a) - 1]
            else:
                c = resolve_celeste(a)
                if not any(x.game_dir == c.game_dir for x in s.celestes):
                    s.celestes.append(c)
        except (ValueError, IndexError) as e:
            self.say(f"✗ {e}")
            return
        s.celeste = c
        self.say(f"已选 Celeste：{c.game_dir}（{'有' if c.pdb else '无'} Celeste.pdb）")

    do_c = do_celeste

    def do_out(self, arg: str) -> None:
        """out [路径]  查看/设置输出目录"""
        s = self.session
        if arg.strip():
            s.out_dir = Path(arg.strip().strip('"').strip("'")).expanduser().resolve()
        st = scan_stats(s.out_dir)
        self.say(f"输出目录：{_disp(s.out_dir, s.home)}  —  {st.describe()}")

    do_o = do_out

    def do_pdb(self, arg: str) -> None:
        """pdb on|off"""
        a = arg.strip().lower()
        if a in ("on", "off"):
            self.session.use_pdb = a == "on"
        self.say(f"use-pdb = {'on' if self.session.use_pdb else 'off'}")

    def do_backup(self, arg: str) -> None:
        """backup on|off  旧目录是否备份"""
        a = arg.strip().lower()
        if a in ("on", "off"):
            self.session.keep_backup = a == "on"
        self.say(f"旧目录备份 = {'on' if self.session.keep_backup else 'off'}")

    def do_plan(self, arg: str) -> None:
        """打印将要执行的命令"""
        s = self.session
        if not self._require():
            return
        for line in plan_lines(s.tool, s.celeste, s.out_dir, s.use_pdb, s.keep_backup, s.home):
            self.say(line)

    do_p = do_plan

    def _require(self) -> bool:
        s = self.session
        if s.tool is None:
            self.say("✗ 还没选反编译器（本机没检测到；先 install ilspycmd 或 `tool <路径>`）")
            return False
        if not s.tool.usable:
            self.say(f"✗ {s.tool.name} 是图形界面工具，不能命令行反编译")
            return False
        if s.celeste is None:
            self.say("✗ 还没选 Celeste 目录（`celeste <路径>`）")
            return False
        return True

    def do_run(self, arg: str) -> None:
        """开始反编译"""
        s = self.session
        if not self._require():
            return
        for line in plan_lines(s.tool, s.celeste, s.out_dir, s.use_pdb, s.keep_backup, s.home):
            self.say(line)
        try:
            res = run_decompile(s.tool, s.celeste, s.out_dir, use_pdb=s.use_pdb,
                                keep_backup=s.keep_backup)
        except DecompileError as e:
            self.say(f"✗ 反编译失败：{e}")
            for line in e.tail:
                self.say("  | " + line)
            return
        except Cancelled:
            self.say("已取消")
            return
        for line in result_lines(res, s.home):
            self.say(line)

    do_r = do_run

    def do_status(self, arg: str) -> None:
        """看输出目录现状"""
        s = self.session
        st = scan_stats(s.out_dir)
        self.say(f"{_disp(s.out_dir, s.home)}：{st.describe()}")
        if st.by_dir:
            for k, v in sorted(st.by_dir.items(), key=lambda kv: -kv[1]):
                self.say(f"  {k}: {v}")

    do_st = do_status
    do_s = do_status

    def do_quit(self, arg: str) -> bool:
        """退出"""
        return True

    do_q = do_quit
    do_exit = do_quit

    def do_EOF(self, arg: str) -> bool:
        self.say("")
        return True

    do_EOF.__doc__ = "退出（Ctrl-D）"


def run_repl(session: Session, instream=None, outstream=None) -> int:
    session.refresh()
    r = Repl(session, instream=instream, outstream=outstream)
    try:
        r.cmdloop()
    except KeyboardInterrupt:
        (outstream or sys.stdout).write("\n")
    return 0


# ── 字符宽度 / 截断 ──────────────────────────────────────────────────────────

def disp_width(s: str) -> int:
    w = 0
    for ch in s:
        if ord(ch) < 32:
            continue
        ea = unicodedata.east_asian_width(ch)
        if ea in ("W", "F"):
            w += 2
        elif ea == "A":
            w += 2 if ord(ch) > 127 else 1
        else:
            w += 1
    return w


def clip(s: str, width: int) -> str:
    """按显示宽度截断字符串（不拆宽字符）。"""
    if width <= 0:
        return ""
    out = []
    w = 0
    for ch in s:
        cw = disp_width(ch)
        if w + cw > width:
            break
        out.append(ch)
        w += cw
    return "".join(out)


# ── 逐行问答（无 curses / --plain 时的 TUI 退化版）──────────────────────────

def plain_wizard(session: Session, instream=None, outstream=None) -> int:
    out = outstream or sys.stdout
    inp = instream or sys.stdin

    def say(s: str = "") -> None:
        out.write(s + "\n")
        out.flush()

    def ask(prompt: str) -> str:
        out.write(prompt)
        out.flush()
        line = inp.readline()
        if line == "":
            raise EOFError
        return line.rstrip("\r\n")

    session.refresh()
    say("celeste-decompile · 逐行问答（TUI 的简化版）")
    if not session.tools:
        say("没有检测到任何 xxSpy 反编译器。装一个：dotnet tool install -g ilspycmd（需要 .NET SDK）")
        return 1
    say("反编译器：")
    for i, t in enumerate(session.tools, 1):
        tag = "" if t.usable else "  [仅 GUI，不能选]"
        say(f"  [{i}] {t.title()}  {t.path}{tag}")
    default_i = next((i for i, t in enumerate(session.tools, 1) if t.usable), 1)
    try:
        ans = ask(f"选择反编译器序号（回车={default_i}）：").strip()
        t = session.tools[int(ans) - 1 if ans else default_i - 1]
        if not t.usable:
            say("✗ 这个只有图形界面，不能命令行调用。")
            return 1
        session.tool = t

        say("Celeste 目录：")
        for i, c in enumerate(session.celestes, 1):
            say(f"  [{i}] {c.summary(session.home)}")
        say(f"  [m] 手动输入路径")
        ans = ask(f"选择 Celeste 目录（序号 / m / 直接贴路径；回车=1）：").strip()
        if ans.lower() == "m":
            c = resolve_celeste(ask("Celeste 路径（目录 / Celeste.exe / Celeste.app）："))
        elif ans and not ans.isdigit():
            c = resolve_celeste(ans)
        else:
            c = session.celestes[int(ans) - 1 if ans else 0]
        session.celeste = c

        ans = ask(f"输出目录（回车={_disp(session.out_dir, session.home)}）：").strip()
        if ans:
            session.out_dir = Path(ans).expanduser().resolve()
    except (ValueError, IndexError, EOFError) as e:
        say(f"✗ {e}")
        return 1

    for line in plan_lines(session.tool, session.celeste, session.out_dir,
                           session.use_pdb, session.keep_backup, session.home):
        say(line)
    try:
        ans = ask("开始反编译？[Y/n] ").strip().lower()
    except EOFError:
        ans = "n"
    if ans not in ("", "y", "yes"):
        say("已取消")
        return 1
    try:
        res = run_decompile(session.tool, session.celeste, session.out_dir,
                            use_pdb=session.use_pdb, keep_backup=session.keep_backup)
    except DecompileError as e:
        say(f"✗ 反编译失败：{e}")
        for line in e.tail:
            say("  | " + line)
        return 1
    except Cancelled:
        say("已取消")
        return 1
    for line in result_lines(res, session.home):
        say(line)
    return 0


# ── TUI（curses）────────────────────────────────────────────────────────────

class TuiApp:
    STEPS = ["tool", "celeste", "out", "confirm", "running", "done"]

    def __init__(self, scr, session: Session):
        self.scr = scr
        self.session = session
        self.step = "tool"
        self.idx = {"tool": 0, "celeste": 0}
        self.message = ""
        self.msg_attr = 0
        # 行编辑
        self.input_active = False
        self.input_purpose = ""
        self.input_buf = ""
        self.input_pos = 0
        self.input_prompt = ""
        # 运行态
        self.thread: threading.Thread | None = None
        self.queue: queue.Queue = queue.Queue()
        self.cancel_event = threading.Event()
        self.proc_holder: dict = {}
        self.result: RunResult | None = None
        self.error: BaseException | None = None
        self.log_lines: collections.deque[str] = collections.deque(maxlen=500)
        self.started = 0.0
        self.last_tick = 0.0
        self.spin = 0

    # 基础绘制 ────────────────────────────────────────────────────────────
    def _put(self, y: int, x: int, text: str, attr: int = 0) -> None:
        h, w = self.scr.getmaxyx()
        if y < 0 or y >= h or x >= w:
            return
        try:
            self.scr.addnstr(y, x, text, max(0, w - x - 1), attr)
        except Exception:  # noqa: BLE001
            pass

    def _hint(self, text: str) -> None:
        h, w = self.scr.getmaxyx()
        self._put(h - 2, 0, " " * (w - 1), curses.A_REVERSE)
        self._put(h - 2, 1, clip(text, w - 3), curses.A_REVERSE)
        if self.message:
            self._put(h - 3, 1, clip(self.message, w - 2), self.msg_attr)

    def _header(self, step_no: str, title: str) -> None:
        h, w = self.scr.getmaxyx()
        self.scr.attrset(0)
        try:
            self.scr.addnstr(0, 0, " " * (w - 1), curses.A_REVERSE)
        except Exception:  # noqa: BLE001
            pass
        self._put(0, 1, clip(f" 橘宝 · Celeste 反编译   {step_no}", w - 2), curses.A_REVERSE | curses.A_BOLD)
        self._put(1, 1, clip(title, w - 2), curses.A_BOLD)

    def _list(self, start_y: int, items: list[list[tuple[str, int]]], sel: int,
              scroll_state: dict, bottom: int | None = None) -> int:
        """画一个可滚动列表；items 每项是 [(text, attr), ...]。返回下一行 y。"""
        h, w = self.scr.getmaxyx()
        bottom = (h - 4) if bottom is None else bottom
        rows = max(1, bottom - start_y)
        if sel < scroll_state.get("top", 0):
            scroll_state["top"] = sel
        if sel >= scroll_state.get("top", 0) + rows:
            scroll_state["top"] = sel - rows + 1
        top = scroll_state.get("top", 0)
        y = start_y
        for i in range(top, min(len(items), top + rows)):
            mark = "▸ " if i == sel else "  "
            self._put(y, 1, mark, curses.A_BOLD if i == sel else 0)
            x = 3
            for text, attr in items[i]:
                use = attr | (curses.A_REVERSE if i == sel else 0)
                self._put(y, x, text, use)
                x += disp_width(text)
            y += 1
        return y

    # 各步绘制 ────────────────────────────────────────────────────────────
    def draw(self) -> None:
        self.scr.erase()
        getattr(self, f"_draw_{self.step}")()
        self.scr.refresh()

    def _draw_tool(self) -> None:
        s = self.session
        self._header("第 1/4 步", f"选择反编译器（本机自动检测到 {len(s.tools)} 个 xxSpy）")
        if not s.tools:
            msg = [
                "没有检测到任何反编译器。可以任选一种装：",
                "  · dotnet tool install -g ilspycmd      （ILSpy 命令行工具，需要 .NET SDK，推荐）",
                "  · 下载 dnSpyEx 发行包，把 dnSpy.Console(.exe) 放进 PATH",
                "  · 或设置环境变量 CELESTE_DECOMPILER=/path/to/dt 再按 r 重新检测",
            ]
            for i, line in enumerate(msg):
                self._put(4 + i, 2, clip(line, self.scr.getmaxyx()[1] - 3))
            self._hint("r 重新检测   q 退出")
            return
        items = []
        for t in s.tools:
            ver = f" {t.version}" if t.version else ""
            attr = 0 if t.usable else curses.A_DIM
            items.append([
                (f"{t.name}{ver}", curses.A_BOLD if t.usable else curses.A_DIM),
                (f"  {KIND_LABEL.get(t.kind, t.kind)}", attr),
                (f"  {_disp(t.path, s.home)}", attr),
            ])
        h, w = self.scr.getmaxyx()
        t = s.tools[self.idx["tool"]]
        detail = [
            f"路径：{t.path}",
            f"来源：{t.via}    可用：{'是（命令行）' if t.usable else '否（仅图形界面）'}",
            "口径：ilspycmd 输出 = 919 个 .cs 的 ILSpy 工程（-p --nested-directories -usepdb）；"
            "dnSpy.Console 结构略不同",
        ]
        base = max(4, h - 6 - len(detail))
        self._list(3, items, self.idx["tool"], self._scroll("tool"), bottom=base - 1)
        for i, line in enumerate(detail):
            self._put(base + i, 2, clip(line, w - 3), curses.A_DIM)
        self._hint("↑↓ 选择   Enter 确认   r 重新检测   q 退出")

    def _scroll(self, key: str) -> dict:
        d = self.__dict__.setdefault("_scrolls", {})
        return d.setdefault(key, {"top": 0})

    def _draw_celeste(self) -> None:
        s = self.session
        self._header("第 2/4 步", f"指定 Celeste 目录（要反编译的游戏本体，含 Celeste.exe）")
        items = []
        for c in s.celestes:
            pdb = "有 pdb" if c.pdb else "无 pdb"
            items.append([
                (str(c.game_dir), curses.A_BOLD),
                (f"  [{pdb}]", 0 if c.pdb else curses.A_DIM),
                (f"  {c.origin}", curses.A_DIM),
            ])
        items.append([("✎ 手动输入路径…（目录 / Celeste.exe / Celeste.app）", curses.A_BOLD)])
        self._list(3, items, self.idx["celeste"], self._scroll("celeste"))
        if not s.celestes:
            self._put(4 + len(items), 2, "（自动检测没找到 Celeste；请手动输入路径）", curses.A_DIM)
        self._hint("↑↓ 选择   Enter 确认   m 手动输入   ← 上一步   r 重新检测   q 退出")

    def _draw_out(self) -> None:
        s = self.session
        self._header("第 3/4 步", "确认输出目录（标准工作目录）")
        h, w = self.scr.getmaxyx()
        y = 4
        st = scan_stats(s.out_dir)
        lines = [
            ("输出目录：", _disp(s.out_dir, s.home)),
            ("绝对路径：", str(s.out_dir)),
            ("现有内容：", st.describe()),
        ]
        if s.out_dir.exists():
            if s.keep_backup:
                lines.append(("覆盖方式：", "旧目录先改名为 <名字>.bak-<时间> 备份，再换入新结果"))
            else:
                lines.append(("覆盖方式：", "不备份，直接删旧目录（--no-backup）"))
        else:
            lines.append(("覆盖方式：", "目录不存在，将新建"))
        std = standard_paths(s.env)
        lines.append(("说明：", "celeste-qa.py 检索的「Celeste 1.4 反编译源码」就是这里"))
        lines.append(("", f"标准位置 = {_disp(std['src'], s.home)}（ORANGE_HOME 可改）；主人开源仓库 celeste-next-gym："))
        lines.append(("", "  https://github.com/std-microblock/celeste-next-gym（~/orange/workspace/celeste-next-gym）"))
        for k, v in lines:
            self._put(y, 2, clip(k, w - 4), curses.A_BOLD)
            self._put(y, 14, clip(v, w - 15))
            y += 1
        self._hint("Enter 确认   e 修改输出目录   ← 上一步   q 退出")

    def _draw_confirm(self) -> None:
        s = self.session
        self._header("第 4/4 步", "确认并开始")
        h, w = self.scr.getmaxyx()
        y = 4
        if s.tool is None or s.celeste is None:
            self._put(y, 2, "还没选好反编译器或 Celeste 目录，按 ← 返回。")
            self._hint("← 返回   q 退出")
            return
        for line in plan_lines(s.tool, s.celeste, s.out_dir, s.use_pdb, s.keep_backup, s.home):
            k, sep, v = line.partition("：")
            if sep and len(k) <= 6:
                self._put(y, 2, clip(k + sep, w - 4), curses.A_BOLD)
                self._put(y, 13, clip(v, w - 14))
            else:
                self._put(y, 2, clip(line, w - 3))
            y += 1
        self._hint("Enter 开始反编译   p 切换 use-pdb   b 切换备份   ← 上一步   q 退出")

    def _draw_running(self) -> None:
        elapsed = time.monotonic() - self.started
        frames = "|/-\\"
        self._header("运行中", f"正在反编译… {elapsed:5.1f}s  {frames[self.spin % 4]}")
        h, w = self.scr.getmaxyx()
        rows = max(1, h - 5)
        tail = list(self.log_lines)[-rows:]
        for i, line in enumerate(tail):
            self._put(i + 3, 2, clip(line, w - 3), curses.A_DIM)
        self._hint("Esc / q 取消")

    def _draw_done(self) -> None:
        s = self.session
        h, w = self.scr.getmaxyx()
        y = 4
        if isinstance(self.error, Cancelled):
            self._header("结果", "已取消（旧目录没动）")
            self._hint("← 返回确认页   q 退出")
        elif self.error is not None:
            self._header("结果", "✗ 反编译失败（旧目录没动）")
            for line in [str(self.error)] + getattr(self.error, "tail", [])[-10:]:
                self._put(y, 2, clip(line, w - 3), curses.A_BOLD if y == 4 else curses.A_DIM)
                y += 1
            self._hint("← 返回重试   q 退出")
        else:
            self._header("结果", "✓ 完成")
            for line in result_lines(self.result, s.home):
                self._put(y, 2, clip(line, w - 3))
                y += 1
            self._hint("← 返回确认页（可再跑）   q 退出")

    # 输入行 ──────────────────────────────────────────────────────────────
    def _draw_input(self) -> None:
        h, w = self.scr.getmaxyx()
        y = h - 5
        prompt = self.input_prompt
        self._put(y, 2, clip(prompt, w - 4), curses.A_BOLD)
        x0 = 2 + disp_width(prompt)
        self._put(y, x0, clip(self.input_buf, max(1, w - x0 - 2)))
        cx = x0 + disp_width(self.input_buf[: self.input_pos])
        try:
            self.scr.move(y, min(cx, w - 2))
            self.scr.curs_set(1)
        except Exception:  # noqa: BLE001
            pass
        self._hint("Enter 确认   Esc 取消   （支持粘贴路径）")

    def _open_input(self, purpose: str, prompt: str, initial: str = "") -> None:
        self.input_active = True
        self.input_purpose = purpose
        self.input_prompt = prompt
        self.input_buf = initial
        self.input_pos = len(initial)
        self.message = ""

    def _close_input(self) -> None:
        self.input_active = False
        try:
            self.scr.curs_set(0)
        except Exception:  # noqa: BLE001
            pass

    def _apply_input(self, value: str) -> bool:
        """把输入行内容应用到会话；返回 False = 值不合法（输入行保持打开，方便改）。"""
        s = self.session
        value = value.strip().strip('"').strip("'")
        if not value:
            return True
        if self.input_purpose == "celeste":
            try:
                loc = resolve_celeste(value)
            except ValueError as e:
                self.message, self.msg_attr = str(e), curses.A_BOLD
                return False
            if not any(x.game_dir == loc.game_dir for x in s.celestes):
                s.celestes.append(loc)
            s.celeste = loc
            self.idx["celeste"] = next(i for i, c in enumerate(s.celestes) if c.game_dir == loc.game_dir)
            self.message = ""
            self.step = "out"
        elif self.input_purpose == "out":
            s.out_dir = Path(value).expanduser().resolve()
            self.message = ""
            self.step = "confirm"
        return True

    def _handle_input_key(self, ch) -> None:
        if isinstance(ch, str):
            if ch in ("\n", "\r"):
                if self._apply_input(self.input_buf):
                    self._close_input()
                return
            if ch == "\x1b":  # Esc
                self._close_input()
                return
            if ch == "\x03":  # Ctrl-C 取消输入
                self._close_input()
                return
            if ch in ("\x7f", "\b"):
                if self.input_pos > 0:
                    self.input_buf = self.input_buf[: self.input_pos - 1] + self.input_buf[self.input_pos:]
                    self.input_pos -= 1
                return
            if ch == "\x15":  # Ctrl-U 清空
                self.input_buf, self.input_pos = "", 0
                return
            if ch == "\x01":
                self.input_pos = 0
                return
            if ch == "\x05":
                self.input_pos = len(self.input_buf)
                return
            if ord(ch) >= 32:
                self.input_buf = self.input_buf[: self.input_pos] + ch + self.input_buf[self.input_pos:]
                self.input_pos += 1
            return
        # 功能键
        if ch in (curses.KEY_BACKSPACE,):
            if self.input_pos > 0:
                self.input_buf = self.input_buf[: self.input_pos - 1] + self.input_buf[self.input_pos:]
                self.input_pos -= 1
        elif ch == curses.KEY_DC:
            self.input_buf = self.input_buf[: self.input_pos] + self.input_buf[self.input_pos + 1:]
        elif ch == curses.KEY_LEFT:
            self.input_pos = max(0, self.input_pos - 1)
        elif ch == curses.KEY_RIGHT:
            self.input_pos = min(len(self.input_buf), self.input_pos + 1)
        elif ch in (curses.KEY_HOME,):
            self.input_pos = 0
        elif ch in (curses.KEY_END,):
            self.input_pos = len(self.input_buf)

    # 事件处理 ────────────────────────────────────────────────────────────
    def run(self) -> int:
        try:
            curses.curs_set(0)
        except Exception:  # noqa: BLE001
            pass
        self.scr.keypad(True)
        self.scr.timeout(150)
        self.session.refresh()
        self._normalize_indices()
        while True:
            self.draw()
            if self.input_active:
                self._draw_input()
                self.scr.refresh()
            try:
                ch = self.scr.get_wch()
            except curses.error:
                if self.step == "running":
                    self._pump_running()
                continue
            if ch == curses.KEY_RESIZE:
                if self.step == "running":
                    self._pump_running()
                continue
            if self.input_active:
                self._handle_input_key(ch)
                continue
            if self.step == "running":
                self._pump_running()
                if ch in (27, "\x1b", "q", "Q"):
                    self._cancel_running()
                continue
            self._handle_key(ch)
            if self.step == "__quit__":
                return 0
            if self.step == "running":
                self._start_running()

    def _normalize_indices(self) -> None:
        s = self.session
        if s.tools:
            self.idx["tool"] = min(self.idx["tool"], len(s.tools) - 1)
        if s.celestes:
            self.idx["celeste"] = min(self.idx["celeste"], len(s.celestes) - 1)
        if s.celeste:
            for i, c in enumerate(s.celestes):
                if c.game_dir == s.celeste.game_dir:
                    self.idx["celeste"] = i

    def _move(self, key: str, delta: int, count: int) -> None:
        if count <= 0:
            return
        self.idx[key] = (self.idx[key] + delta) % count
        s = self.session
        if self.step == "tool" and key == "tool":
            s.tool = s.tools[self.idx["tool"]]
        if self.step == "celeste" and key == "celeste":
            i = self.idx["celeste"]
            s.celeste = s.celestes[i] if i < len(s.celestes) else None

    def _handle_key(self, ch) -> None:
        s = self.session
        if ch in ("q", "Q"):
            self.step = "__quit__"
            return
        if ch == curses.KEY_RESIZE:
            return
        if self.step == "tool":
            n = len(s.tools)
            if ch in (curses.KEY_UP, "k"):
                self._move("tool", -1, n)
            elif ch in (curses.KEY_DOWN, "j"):
                self._move("tool", 1, n)
            elif ch in ("r", "R"):
                s.refresh()
                self._normalize_indices()
                self.message = ""
            elif ch in ("\n", "\r", curses.KEY_ENTER):
                if not n:
                    s.refresh()
                    self._normalize_indices()
                    return
                t = s.tools[self.idx["tool"]]
                if not t.usable:
                    self.message, self.msg_attr = f"{t.name} 只有图形界面，不能命令行反编译；请选 ilspycmd / dnSpy.Console", curses.A_BOLD
                    return
                s.tool = t
                self.message = ""
                self.step = "celeste"
        elif self.step == "celeste":
            n = len(s.celestes)
            items = n + 1  # 最后一项 = 手动输入
            if ch in (curses.KEY_UP, "k"):
                self._move("celeste", -1, items)
            elif ch in (curses.KEY_DOWN, "j"):
                self._move("celeste", 1, items)
            elif ch in ("m", "M", "e", "E"):
                self._open_input("celeste", "Celeste 路径: ")
            elif ch in ("r", "R"):
                s.refresh()
                self._normalize_indices()
                self.message = ""
            elif ch in (curses.KEY_BACKSPACE, curses.KEY_LEFT):
                self.step = "tool"
            elif ch in ("\n", "\r", curses.KEY_ENTER):
                if self.idx["celeste"] >= n:
                    self._open_input("celeste", "Celeste 路径: ")
                else:
                    s.celeste = s.celestes[self.idx["celeste"]]
                    self.message = ""
                    self.step = "out"
            elif isinstance(ch, str) and ord(ch) >= 32:
                # 直接贴/敲路径（以 / ~ C 开头等）也能进输入行
                self._open_input("celeste", "Celeste 路径: ", ch)
        elif self.step == "out":
            if ch in ("e", "E"):
                self._open_input("out", "输出目录: ", str(s.out_dir))
            elif ch in (curses.KEY_BACKSPACE, curses.KEY_LEFT):
                self.step = "celeste"
            elif ch in ("\n", "\r", curses.KEY_ENTER):
                if s.celeste is None:
                    self.message = "还没选 Celeste 目录"
                    return
                self.step = "confirm"
        elif self.step == "confirm":
            if ch in ("p", "P"):
                s.use_pdb = not s.use_pdb
            elif ch in ("b", "B"):
                s.keep_backup = not s.keep_backup
            elif ch in (curses.KEY_BACKSPACE, curses.KEY_LEFT):
                self.step = "out"
            elif ch in ("\n", "\r", curses.KEY_ENTER):
                if s.tool is None or s.celeste is None or not s.tool.usable:
                    self.message = "还没选好可用的反编译器和 Celeste 目录，按 ← 返回"
                    return
                self.message = ""
                self.step = "running"
        elif self.step == "done":
            if ch in (curses.KEY_BACKSPACE, curses.KEY_LEFT, "\n", "\r", curses.KEY_ENTER, "r", "R"):
                self.error = None
                self.result = None
                self.step = "confirm"

    # 运行 ────────────────────────────────────────────────────────────────
    def _start_running(self) -> None:
        s = self.session
        self.result = None
        self.error = None
        self.log_lines.clear()
        self.queue = queue.Queue()
        self.cancel_event = threading.Event()
        self.proc_holder = {}
        self.started = time.monotonic()
        self.spin = 0

        def worker() -> None:
            try:
                self.result = run_decompile(
                    s.tool, s.celeste, s.out_dir, use_pdb=s.use_pdb, keep_backup=s.keep_backup,
                    log=self.queue.put, cancel_event=self.cancel_event, proc_holder=self.proc_holder)
            except BaseException as e:  # noqa: BLE001
                self.error = e
            finally:
                self.queue.put(None)

        self.thread = threading.Thread(target=worker, daemon=True)
        self.thread.start()

    def _pump_running(self) -> None:
        while True:
            try:
                line = self.queue.get_nowait()
            except queue.Empty:
                break
            if line is None:
                continue
            self.log_lines.append(line)
        now = time.monotonic()
        if now - self.last_tick > 0.15:
            self.last_tick = now
            self.spin += 1
        if self.thread is not None and not self.thread.is_alive() and self.queue.empty():
            self.thread.join(timeout=0.2)
            self.step = "done"

    def _cancel_running(self) -> None:
        self.cancel_event.set()
        proc = self.proc_holder.get("proc")
        if proc is not None:
            try:
                proc.kill()
            except OSError:
                pass
        if self.thread is not None:
            self.thread.join(timeout=3)
        self._pump_running()   # 线程已退出 → 立刻切到 done 画面，接下来的 q 才能退出


def run_tui(session: Session, plain: bool = False, instream=None, outstream=None) -> int:
    if plain or curses is None or not sys.stdin.isatty() or not sys.stdout.isatty():
        return plain_wizard(session, instream, outstream)
    try:
        def _main(scr):
            return TuiApp(scr, session).run()
        return curses.wrapper(_main)
    except KeyboardInterrupt:
        return 130
    except curses.error as e:
        print(f"curses 初始化失败（{e}），改用逐行问答。", file=sys.stderr)
        return plain_wizard(session)


# ── CLI ──────────────────────────────────────────────────────────────────────

def _print_detect(session: Session, as_json: bool = False) -> int:
    s = session
    home = s.home
    std = standard_paths(s.env)
    st_out = scan_stats(s.out_dir)
    if as_json:
        data = {
            "decompilers": [
                {"name": t.name, "path": str(t.path), "kind": t.kind, "version": t.version,
                 "via": t.via, "usable": t.usable} for t in s.tools
            ],
            "celeste": [
                {"game_dir": str(c.game_dir), "exe": str(c.exe),
                 "pdb": str(c.pdb) if c.pdb else None, "origin": c.origin} for c in s.celestes
            ],
            "standard": {k: str(v) for k, v in std.items()},
            "output": {"path": str(s.out_dir), "exists": s.out_dir.exists(),
                       "files": st_out.files, "lines": st_out.lines, "bytes": st_out.bytes},
        }
        print(json.dumps(data, ensure_ascii=False, indent=1))
        return 0
    print(f"反编译器（xxSpy，本机 {len(s.tools)} 个）：")
    for i, t in enumerate(s.tools, 1):
        ver = f"  {t.version}" if t.version else ""
        tag = "可用 CLI" if t.usable else "仅 GUI"
        print(f"  [{i}] {t.name}{ver}  [{tag}]  {t.path}  （来源：{t.via}）")
    if not any(t.usable for t in s.tools):
        print("  ! 没有可用的命令行反编译器：dotnet tool install -g ilspycmd / 装 dnSpyEx 的 dnSpy.Console")
    print(f"Celeste 游戏目录（本机 {len(s.celestes)} 个）：")
    for i, c in enumerate(s.celestes, 1):
        print(f"  [{i}] {c.summary(home)}")
    if not s.celestes:
        print("  （没找到；用 --celeste 或 $CELESTE_GAME_DIR 指定）")
    print(f"输出目录（标准工作目录）：{_disp(s.out_dir, home)}  —  {st_out.describe()}")
    print(f"相关：主人开源的 celeste-next-gym = https://github.com/std-microblock/celeste-next-gym"
          f"（本机 {_disp(std['next_gym'], home)}）")
    return 0


def cmd_detect(args: argparse.Namespace) -> int:
    session = Session(out_dir=Path(args.out).expanduser() if args.out else None)
    session.refresh()
    return _print_detect(session, as_json=args.json)


def cmd_decompile(args: argparse.Namespace) -> int:
    session = Session(out_dir=Path(args.out).expanduser() if args.out else None)
    session.refresh()
    try:
        tool = pick_tool(session, args.tool)
    except ValueError as e:
        print(f"✗ {e}", file=sys.stderr)
        return 1
    if tool is None:
        print("✗ 没有检测到可用的反编译器（ilspycmd / dnSpy.Console）。"
              "装法：dotnet tool install -g ilspycmd", file=sys.stderr)
        return 1
    if not tool.usable:
        print(f"✗ {tool.name} 只有图形界面，不能命令行反编译", file=sys.stderr)
        return 1
    if args.celeste:
        try:
            cel = resolve_celeste(args.celeste)
        except ValueError as e:
            print(f"✗ {e}", file=sys.stderr)
            return 1
    else:
        cel = session.celeste
        if cel is None:
            print("✗ 没找到 Celeste 目录；用 --celeste 指定，本机也没检测到候选。", file=sys.stderr)
            for c in session.celestes:
                print(f"  候选：{c.game_dir}", file=sys.stderr)
            return 1
    use_pdb = not args.no_pdb
    keep_backup = not args.no_backup
    if args.dry_run:
        cmd = build_command(tool, cel, session.out_dir, use_pdb)
        if args.json:
            print(json.dumps({"command": cmd, "argv": cmd, "out_dir": str(session.out_dir),
                              "celeste": str(cel.exe), "tool": tool.name, "dry_run": True},
                             ensure_ascii=False, indent=1))
        else:
            for line in plan_lines(tool, cel, session.out_dir, use_pdb, keep_backup, session.home):
                print(line)
        return 0
    try:
        res = run_decompile(
            tool, cel, session.out_dir, use_pdb=use_pdb, keep_backup=keep_backup,
            log=(None if args.quiet else (lambda line: print(line, file=sys.stderr))))
    except DecompileError as e:
        print(f"✗ 反编译失败：{e}", file=sys.stderr)
        for line in e.tail:
            print("  | " + line, file=sys.stderr)
        return 1
    except Cancelled:
        print("已取消", file=sys.stderr)
        return 130
    if args.json:
        print(json.dumps({
            "ok": True, "command": res.command, "out_dir": str(res.out_dir),
            "files": res.stats.files, "lines": res.stats.lines, "bytes": res.stats.bytes,
            "elapsed": round(res.elapsed, 2),
            "backup": str(res.backup) if res.backup else None,
            "tool": res.tool.name if res.tool else None,
            "by_dir": res.stats.by_dir,
        }, ensure_ascii=False, indent=1))
    else:
        for line in result_lines(res, session.home):
            print(line)
    return 0


def cmd_repl(args: argparse.Namespace) -> int:
    session = Session(out_dir=Path(args.out).expanduser() if args.out else None)
    return run_repl(session)


def cmd_tui(args: argparse.Namespace) -> int:
    session = Session(out_dir=Path(args.out).expanduser() if args.out else None)
    session.refresh()
    if args.tool:
        try:
            session.tool = pick_tool(session, args.tool)
        except ValueError as e:
            print(f"✗ {e}", file=sys.stderr)
            return 1
    if args.celeste:
        try:
            session.celeste = resolve_celeste(args.celeste)
            if not any(c.game_dir == session.celeste.game_dir for c in session.celestes):
                session.celestes.insert(0, session.celeste)
        except ValueError as e:
            print(f"✗ {e}", file=sys.stderr)
            return 1
    session.keep_backup = not args.no_backup
    return run_tui(session, plain=args.plain)


# ── 自测（不联网、不碰真实 ~/orange；用临时假工具 / 假游戏目录）────────────────

def selftest() -> int:
    import stat as statmod

    checks = 0

    def ok(cond: bool, what: str) -> None:
        nonlocal checks
        if not cond:
            raise AssertionError("selftest failed: " + what)
        checks += 1

    tmp = Path(tempfile.mkdtemp(prefix="celeste-decompile-selftest-"))
    try:
        home = tmp / "home"
        bin_dir = tmp / "bin"
        game = home / "orange" / "celeste" / "game"
        for d in (bin_dir, game, home / "orange" / "workspace"):
            d.mkdir(parents=True, exist_ok=True)
        (game / "Celeste.exe").write_bytes(b"MZ fake")
        (game / "Celeste.pdb").write_bytes(b"fake pdb")

        # 假 ilspycmd：模拟 ilspycmd 的参数与输出（-o 目录里写出 3 个 .cs + csproj）
        fake_ilspy = bin_dir / "ilspycmd"
        fake_ilspy.write_text(
            f"""#!{sys.executable}
import sys, pathlib
args = sys.argv[1:]
if "--help" in args or "-h" in args:
    print("Usage: ilspycmd [options] <Assembly>")
    print("-o|--outputdir <directory>")
    print("-p|--project")
    print("--nested-directories")
    print("-usepdb|--use-varnames-from-pdb")
    print("--disable-updatecheck")
    print("-r|--referencepath <path>")
    sys.exit(0)
if "--version" in args:
    print("ilspycmd: 99.0.0.1")
    sys.exit(0)
if "-o" not in args:
    print("no -o given", file=sys.stderr); sys.exit(2)
out = pathlib.Path(args[args.index("-o") + 1])
out.mkdir(parents=True, exist_ok=True)
(out / "Celeste.csproj").write_text("<Project/>")
(out / "Celeste").mkdir(exist_ok=True)
for n in ("Player", "Level"):
    (out / "Celeste" / (n + ".cs")).write_text("namespace Celeste {{ class %s {{}} }}\\n" % n)
(out / "Monocle").mkdir(exist_ok=True)
(out / "Monocle" / "Engine.cs").write_text("namespace Monocle {{ class Engine {{}} }}\\n")
print("Decompiling fake assembly ->", out)
sys.exit(0)
""",
            encoding="utf-8")
        fake_ilspy.chmod(fake_ilspy.stat().st_mode | statmod.S_IXUSR | statmod.S_IXGRP | statmod.S_IXOTH)

        # 假 dnSpy.Console
        fake_dnspy = bin_dir / "dnSpy.Console"
        fake_dnspy.write_text(
            f"""#!{sys.executable}
import sys, pathlib
args = sys.argv[1:]
if "-o" not in args:
    print("usage: dnSpy.Console -o <outdir> <assembly>", file=sys.stderr); sys.exit(2)
out = pathlib.Path(args[args.index("-o") + 1]); out.mkdir(parents=True, exist_ok=True)
(out / "Celeste.sln").write_text("")
(out / "a.cs").write_text("class A {{}}\\n")
sys.exit(0)
""",
            encoding="utf-8")
        fake_dnspy.chmod(fake_dnspy.stat().st_mode | statmod.S_IXUSR)

        env = dict(os.environ)
        env["HOME"] = str(home)
        env["PATH"] = str(bin_dir) + os.pathsep + "/usr/bin:/bin"
        env["_ORANGE_PLATFORM"] = "linux"  # 不扫 /Applications 等真机目录
        env.pop("CELESTE_DECOMPILER", None)
        env.pop("CELESTE_GAME_DIR", None)
        env.pop("ORANGE_HOME", None)

        # 0) 名字分类
        ok(classify_tool_name("ilspycmd") == "ilspycmd", "分类 ilspycmd")
        ok(classify_tool_name("dnSpy.Console.exe") == "dnspy", "分类 dnSpy.Console.exe")
        ok(classify_tool_name("dnSpy-x86.Console") == "dnspy", "分类 dnSpy-x86.Console")
        ok(classify_tool_name("ILSpy.app") == "gui", "分类 ILSpy.app = gui")
        ok(classify_tool_name("dnSpy.exe") == "gui", "分类 dnSpy.exe = gui")
        ok(classify_tool_name("dotnet") is None, "分类 dotnet = 非反编译器")

        # 1) 检测工具（system_dirs=False：不看宿主机真装的工具）
        tools = detect_decompilers(env, system_dirs=False)
        names = [t.name for t in tools]
        ok("ilspycmd" in names, "detect ilspycmd")
        ok("dnSpy.Console" in names, "detect dnSpy.Console")
        ok(tools[0].kind == "ilspycmd", "ilspycmd 排第一")
        ok(tools[0].version == "99.0.0.1", "ilspycmd 版本探测")
        ok(all(t.usable for t in tools), "两个都能用")

        # 2) 检测 Celeste
        cels = detect_celeste_dirs(env)
        ok(len(cels) == 1 and cels[0].game_dir == game, "检测标准工作目录游戏本体")
        ok(cels[0].pdb is not None, "找到 Celeste.pdb")

        # 3) resolve_celeste：目录 / exe / .app
        app = tmp / "Celeste.app" / "Contents" / "Resources"
        app.mkdir(parents=True)
        (app / "Celeste.exe").write_bytes(b"MZ")
        ok(resolve_celeste(game).game_dir == game, "resolve 目录")
        ok(resolve_celeste(game / "Celeste.exe").game_dir == game, "resolve exe")
        ok(resolve_celeste(tmp / "Celeste.app").game_dir == app, "resolve .app")
        try:
            resolve_celeste(tmp / "nope")
            ok(False, "不存在的路径应该报错")
        except ValueError:
            ok(True, "不存在的路径报错")

        # 4) 命令拼装
        ilspy, dnspy = tools[0], tools[1]
        out_dir = home / "orange" / "celeste" / "src"
        cmd = build_command(ilspy, cels[0], out_dir)
        ok(cmd[1:] == ["-p", "--nested-directories", "-usepdb", "--disable-updatecheck",
                       "-r", str(game), "-o", str(out_dir), str(cels[0].exe)], "ilspycmd 命令")
        cmd2 = build_command(dnspy, cels[0], out_dir)
        ok(cmd2 == [str(dnspy.path), "-o", str(out_dir), str(cels[0].exe)], "dnSpy.Console 命令")

        # 5) 真跑（假工具）：第一次新建
        res = run_decompile(ilspy, cels[0], out_dir)
        ok(res.stats.files == 3 and res.stats.has_project, "首次反编译统计")
        ok(res.backup is None and out_dir.is_dir(), "首次无备份")
        ok(res.stats.lines == 3, "行数统计")

        # 6) 第二次：旧目录备份 + 换入
        (out_dir / "MINE.txt").write_text("old")
        res2 = run_decompile(ilspy, cels[0], out_dir)
        ok(res2.backup is not None and res2.backup.is_dir(), "第二次产生备份")
        ok((res2.backup / "MINE.txt").read_text() == "old", "备份保留旧内容")
        ok(not (out_dir / "MINE.txt").exists(), "新目录是纯反编译产物")
        ok(not any(p.name.startswith(".src.new-") for p in out_dir.parent.iterdir()), "临时目录已清")

        # 7) 失败时旧目录不动
        bad = Decompiler(name="bad", path=bin_dir / "badtool", kind="ilspycmd")
        bad_script = bin_dir / "badtool"
        bad_script.write_text(f"#!{sys.executable}\nimport sys\nsys.exit(3)\n", encoding="utf-8")
        bad_script.chmod(0o755)
        before = sorted(p.name for p in out_dir.iterdir())
        try:
            run_decompile(bad, cels[0], out_dir)
            ok(False, "退出码非 0 应该失败")
        except DecompileError as e:
            ok(e.rc == 3, "拿到失败退出码")
        ok(sorted(p.name for p in out_dir.iterdir()) == before, "失败时旧目录不动")

        # 8) no-backup 直接换掉
        res3 = run_decompile(dnspy, cels[0], out_dir, keep_backup=False)
        ok(res3.backup is None and res3.stats.files == 1 and res3.stats.has_solution, "no-backup 换入 dnSpy 产物")

        # 9) dry-run 不落盘
        dry = run_decompile(ilspy, cels[0], tmp / "dry-out", dry_run=True)
        ok(not (tmp / "dry-out").exists() and dry.command[0] == str(ilspy.path), "dry-run 不落盘")

        # 10) Session + REPL（喂 stdin）
        session = Session(env=env, system_dirs=False)
        session.refresh()
        ok(session.tool is not None and session.tool.kind == "ilspycmd", "Session 自动选工具")
        ok(session.celeste is not None and session.celeste.game_dir == game, "Session 自动选 Celeste")
        repl_out = io.StringIO()
        script = io.StringIO(f"detect\ntool 2\nplan\nout {out_dir}\nrun\nstatus\nquit\n")
        run_repl(session, instream=script, outstream=repl_out)
        text = repl_out.getvalue()
        ok("反编译器（2 个）" in text, "REPL detect 输出")
        ok("反编译完成" in text and "旧目录已备份" in text, "REPL run 输出")
        ok("已选反编译器" in text, "REPL tool 选择")

        # 11) plain_wizard 喂 stdin
        session2 = Session(env=env, system_dirs=False)
        wiz_out = io.StringIO()
        wiz_in = io.StringIO(f"1\n1\n{tmp / 'wiz-out'}\ny\n")
        rc = plain_wizard(session2, instream=wiz_in, outstream=wiz_out)
        ok(rc == 0 and (tmp / "wiz-out" / "Celeste.csproj").is_file(), "plain_wizard 全流程")

        # 12) 输出目录统计
        st = scan_stats(out_dir)
        ok(st.files == 1 and st.has_solution and not st.has_project, "stats 识别 sln")

        print(f"selftest ok：{checks} 项检查通过")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ── argparse ────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="celeste-decompile.py",
        description="自动检测本机反编译器（xxSpy：ilspycmd / dnSpy.Console…）并把 Celeste 反编译到标准工作目录（~/orange/celeste/src）。"
                    "三个入口：TUI（默认）/ CLI（detect、decompile）/ REPL（repl）。",
        epilog="示例：\n"
               "  celeste-decompile.py                              # TUI（curses），一步步选 Celeste 目录\n"
               "  celeste-decompile.py detect                       # 自动检测本机 xxSpy + Celeste 目录 + 输出目录现状\n"
               "  celeste-decompile.py decompile --dry-run          # 只打印将要执行的命令\n"
               "  celeste-decompile.py decompile --celeste ~/orange/celeste/game\n"
               "  celeste-decompile.py repl                         # 逐条交互\n"
               "  celeste-decompile.py selftest                     # 自测（用假工具，不联网）\n",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = ap.add_subparsers(dest="cmd")

    p = sub.add_parser("tui", help="curses 界面：选反编译器 → 指定 Celeste 目录 → 确认输出目录 → 反编译")
    p.add_argument("--celeste", help="预选 Celeste 目录（目录 / Celeste.exe / Celeste.app）")
    p.add_argument("--out", help="预选输出目录（默认 ~/orange/celeste/src，ORANGE_HOME 可改）")
    p.add_argument("--tool", help="预选反编译器（序号 / 名字 / 路径）")
    p.add_argument("--no-backup", action="store_true", help="覆盖旧目录时不备份")
    p.add_argument("--plain", action="store_true", help="不用 curses，逐行问答（非 tty 自动如此）")
    p.set_defaults(func=cmd_tui)

    p = sub.add_parser("detect", help="自动检测本机反编译器 + Celeste 目录 + 输出目录现状")
    p.add_argument("--out", help="输出目录（默认 ~/orange/celeste/src）")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_detect)

    p = sub.add_parser("decompile", help="一行命令直接反编译到标准工作目录")
    p.add_argument("--celeste", help="Celeste 目录 / Celeste.exe / .app（省略则自动检测）")
    p.add_argument("--out", help="输出目录（默认 ~/orange/celeste/src）")
    p.add_argument("--tool", help="反编译器（序号 / 名字 ilspycmd|dnspy / 路径；省略则用检测到的最好那个）")
    p.add_argument("--no-pdb", action="store_true", help="ilspycmd 不加 -usepdb")
    p.add_argument("--no-backup", action="store_true", help="覆盖旧目录时不备份（默认改名为 <名字>.bak-<时间>）")
    p.add_argument("--dry-run", action="store_true", help="只打印命令，不执行")
    p.add_argument("--quiet", action="store_true", help="不把工具输出实时打到 stderr")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_decompile)

    p = sub.add_parser("repl", help="逐条交互：detect / celeste / tool / out / plan / run / status")
    p.add_argument("--out", help="输出目录（默认 ~/orange/celeste/src）")
    p.set_defaults(func=cmd_repl)

    p = sub.add_parser("selftest", help="自测（假工具 + 临时目录，不联网、不碰真实 ~/orange）")
    p.set_defaults(func=lambda a: selftest())

    return ap


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    ap = build_parser()
    if not argv:
        # 无参数：tty 进 TUI，否则当作 detect
        argv = ["tui"] if (sys.stdin.isatty() and sys.stdout.isatty()) else ["detect"]
    args = ap.parse_args(argv)
    if args.cmd is None:
        args = ap.parse_args(["tui"])
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
