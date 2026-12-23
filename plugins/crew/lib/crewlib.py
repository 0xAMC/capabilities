"""Shared helpers for the crew plugin's hooks and scripts.

Standard library only; Python 3.8+. Nothing here calls a model.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PLUGIN_NAME = "crew"
ROLES = ("reviewer",)
REVIEW_ROLES = ("reviewer",)
REPORT_ROLES = REVIEW_ROLES
GATED_ROLES = ()
READ_ONLY_BASH_ROLES = ("reviewer",)
VERDICTS = ("APPROVE", "APPROVE_WITH_CONDITIONS", "CHANGES_REQUESTED", "BLOCKED")

DOC_EXTS = {
    ".md", ".mdx", ".txt", ".rst", ".adoc",
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".ico",
}
DOC_DIRS = ("docs/", "doc/", ".crew/", ".claude/agent-memory/", ".claude/agent-memory-local/")
LOCKFILES = {
    "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lock", "bun.lockb",
    "Cargo.lock", "poetry.lock", "uv.lock",
}


# ----------------------------------------------------------------------------
# hook I/O


def read_hook_input():
    try:
        raw = sys.stdin.read()
        data = json.loads(raw) if raw.strip() else {}
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def emit(obj):
    sys.stdout.write(json.dumps(obj))
    sys.stdout.flush()


def role_of(agent_type):
    """'crew:reviewer' -> 'reviewer'. None for anything not ours."""
    if not agent_type:
        return None
    s = str(agent_type)
    if not s.startswith(PLUGIN_NAME + ":"):
        return None
    name = s.split(":")[-1]
    return name if name in ROLES else None


def plugin_root():
    env = os.environ.get("CLAUDE_PLUGIN_ROOT")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[1]


# ----------------------------------------------------------------------------
# git


_GIT_FALLBACKS = (
    "/opt/homebrew/bin/git",
    "/usr/local/bin/git",
    "/Library/Developer/CommandLineTools/usr/bin/git",
    "/Applications/Xcode.app/Contents/Developer/usr/bin/git",
)
_git_bin = None


def git_bin():
    """A git that runs. On macOS /usr/bin/git is an xcrun stub that fails inside
    sandboxes (it cannot reach its cache or the Xcode selection), so if the git on
    PATH does not run, try the real binaries behind it."""
    global _git_bin
    if _git_bin:
        return _git_bin
    for candidate in (shutil.which("git"),) + _GIT_FALLBACKS:
        if not candidate or not os.access(candidate, os.X_OK):
            continue
        try:
            ok = subprocess.run([candidate, "--version"], stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, timeout=10).returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            ok = False
        if ok:
            _git_bin = candidate
            return candidate
    _git_bin = "git"
    return _git_bin


def _git(args, cwd, env=None, binary=False, timeout=120):
    try:
        p = subprocess.run(
            [git_bin()] + list(args),
            cwd=str(cwd),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if p.returncode != 0:
        return None
    return p.stdout if binary else p.stdout.decode("utf-8", "replace").strip()


def repo_root(cwd):
    if not cwd:
        cwd = os.getcwd()
    out = _git(["rev-parse", "--show-toplevel"], cwd)
    return Path(out) if out else None


def _abs_git_path(root, rel):
    p = Path(rel)
    return p if p.is_absolute() else (root / p)


def state_dir(root):
    common = _git(["rev-parse", "--git-common-dir"], root)
    if not common:
        return None
    d = _abs_git_path(root, common) / "crew"
    try:
        d.mkdir(parents=True, exist_ok=True)
    except OSError:
        return None
    return d


def worktree_tree(root):
    """Content hash (git tree id) of the whole working tree, untracked files included,
    .gitignore respected. Identical before and after a commit of the same content.
    Uses a throwaway copy of the index, so the real index is never touched."""
    git_dir = _git(["rev-parse", "--git-dir"], root)
    if not git_dir:
        return None
    index = _abs_git_path(root, git_dir) / "index"
    fd, tmp = tempfile.mkstemp(prefix="crew-index-")
    os.close(fd)
    try:
        if index.exists():
            # copy2 keeps the index mtime, which git's racy-entry check relies on;
            # a fresh mtime would make same-second, same-size edits look unchanged.
            shutil.copy2(str(index), tmp)
        else:
            os.unlink(tmp)
        env = dict(os.environ, GIT_INDEX_FILE=tmp)
        if _git(["add", "-A", "--", "."], root, env=env) is None:
            return None
        return _git(["write-tree"], root, env=env)
    finally:
        for p in (tmp, tmp + ".lock"):
            try:
                os.unlink(p)
            except OSError:
                pass


def head_tree(root):
    return _git(["rev-parse", "--verify", "-q", "HEAD^{tree}"], root)


def diff_names(root, tree_a, tree_b):
    out = _git(["diff", "--name-only", "-z", tree_a, tree_b], root, binary=True)
    if out is None:
        return []
    return [p for p in out.decode("utf-8", "replace").split("\0") if p]


def changed_files(root):
    """Files changed vs HEAD (staged, unstaged) plus untracked, as repo-relative paths."""
    names = []
    if _git(["rev-parse", "--verify", "-q", "HEAD"], root):
        out = _git(["diff", "--name-only", "-z", "HEAD"], root, binary=True) or b""
        names += out.decode("utf-8", "replace").split("\0")
    else:
        out = _git(["ls-files", "-z", "--cached"], root, binary=True) or b""
        names += out.decode("utf-8", "replace").split("\0")
    out = _git(["ls-files", "-z", "--others", "--exclude-standard"], root, binary=True) or b""
    names += out.decode("utf-8", "replace").split("\0")
    seen, result = set(), []
    for n in names:
        if n and n not in seen and (root / n).is_file():
            seen.add(n)
            result.append(n)
    return result



# crew's own vocabulary, which must not leak into a repo's code, docs or file names.
PROCESS_REF_PATTERNS = (
    (re.compile(r"\bAC-\d+\b"), "criterion id"),
    (re.compile(r"\b[Tt]ask T\d+\b"), "task id"),
    (re.compile(r"\.crew/work\b"), "work-folder path"),
)
PROCESS_REF_FILE = re.compile(r"(?:^|/)t\d+_[^/]+$")


def _added_lines(root, tracked):
    """{path: [(line number, text)]} for lines added vs HEAD in tracked files."""
    result = {}
    if not tracked:
        return result
    out = _git(["diff", "HEAD", "-U0", "--no-color", "--no-ext-diff", "--no-renames", "--"] + tracked, root)
    path, line = None, 0
    for raw in (out or "").splitlines():
        if raw.startswith("+++ "):
            path = raw[6:] if raw.startswith("+++ b/") else None
        elif raw.startswith("@@"):
            m = re.search(r"\+(\d+)", raw)
            line = int(m.group(1)) if m else 0
        elif raw.startswith("+") and path:
            result.setdefault(path, []).append((line, raw[1:]))
            line += 1
    return result


def process_refs(root):
    """Crew process references (criterion and task ids, work-folder paths, task-named files)
    that the working tree adds compared with HEAD. Returns [(path, line or 0, what)]."""
    root = Path(root)
    changed = [
        c for c in changed_files(root)
        if not c.startswith(".crew/") and Path(c).name != ".gitignore" and not is_noise_path(c)
    ]
    if not changed:
        return []
    has_head = bool(_git(["rev-parse", "--verify", "-q", "HEAD"], root))
    tracked = []
    if has_head:
        out = _git(["ls-files", "-z", "--"] + changed, root, binary=True) or b""
        tracked = [n for n in out.decode("utf-8", "replace").split("\0") if n]
    lines = _added_lines(root, tracked)
    findings = []
    for rel in changed:
        if rel not in tracked:
            if PROCESS_REF_FILE.search(rel):
                findings.append((rel, 0, "file named after a task"))
            try:
                data = (root / rel).read_bytes()[:1000000]
            except OSError:
                continue
            if b"\0" in data[:8000]:
                continue
            lines[rel] = list(enumerate(data.decode("utf-8", "replace").splitlines(), 1))
        for no, text in lines.get(rel, []):
            for rx, what in PROCESS_REF_PATTERNS:
                if rx.search(text):
                    findings.append((rel, no, what))
                    break
    return findings

def is_doc_path(rel):
    rel = rel.replace("\\", "/")
    if any(rel.startswith(d) for d in DOC_DIRS):
        return True
    return Path(rel).suffix.lower() in DOC_EXTS


NOISE_DIRS = {
    "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox", ".nox", ".venv", "venv",
    "node_modules", ".next", ".nuxt", ".turbo", ".parcel-cache", "target", ".gradle", "dist", "build",
    "out", "coverage", "htmlcov", ".idea", ".vscode", ".cache",
}
NOISE_EXTS = {".pyc", ".pyo", ".log", ".tmp", ".swp", ".swo", ".class", ".o", ".obj"}
NOISE_NAMES = {".DS_Store", "Thumbs.db", ".coverage"}


def is_noise_path(rel):
    """Caches, build output, logs and editor files: things that change when checks
    run, not when code changes. They never count as code changes for the gate."""
    parts = rel.replace("\\", "/").split("/")
    if any(p in NOISE_DIRS for p in parts[:-1]):
        return True
    return parts[-1] in NOISE_NAMES or Path(parts[-1]).suffix.lower() in NOISE_EXTS


def relevant(paths):
    """Paths that count as code changes: not docs, not noise."""
    return [p for p in paths if not is_doc_path(p) and not is_noise_path(p)]


# ----------------------------------------------------------------------------
# gate state (kept in <git-common-dir>/crew, never in the working tree)


def _safe(s):
    return re.sub(r"[^A-Za-z0-9_.-]", "_", str(s or "none"))[:80]


def mark_green(root, tree):
    d = state_dir(root)
    if not d or not tree:
        return
    f = d / "green"
    lines = []
    if f.exists():
        lines = [l for l in f.read_text().splitlines() if l.strip()]
    lines = [l for l in lines if l != tree] + [tree]
    _atomic_write(f, "\n".join(lines[-50:]) + "\n")


def green_trees(root):
    d = state_dir(root)
    if not d:
        return []
    f = d / "green"
    return f.read_text().split() if f.exists() else []


def is_green(root, tree):
    """True if this tree passed crew-verify, or differs from one of the last few
    passing trees only in docs and noise (caches, logs, build output)."""
    if not tree:
        return False
    greens = green_trees(root)
    if tree in greens:
        return True
    for g in reversed(greens[-3:]):
        if not relevant(diff_names(root, g, tree)):
            return True
    return False


def save_baseline(root, session_id, tree):
    d = state_dir(root)
    if not d or not tree:
        return
    sd = d / "sessions"
    sd.mkdir(exist_ok=True)
    f = sd / (_safe(session_id) + ".json")
    if not f.exists():
        _atomic_write(f, json.dumps({"tree": tree, "t": int(time.time())}))
    _cleanup(sd, days=14)


def load_baseline(root, session_id):
    d = state_dir(root)
    if not d:
        return None
    f = d / "sessions" / (_safe(session_id) + ".json")
    try:
        return json.loads(f.read_text()).get("tree")
    except Exception:
        return None




def ensure_crew_ignored(root, create=False):
    """Keep the whole .crew/ folder out of git with a .crew/.gitignore containing `*`,
    so the repo's own .gitignore is never touched. Creates .crew/ only if asked."""
    d = Path(root) / ".crew"
    if not d.is_dir() and not create:
        return
    f = d / ".gitignore"
    try:
        if f.is_file() and "*" in (l.strip() for l in f.read_text().splitlines()):
            return
        d.mkdir(exist_ok=True)
        f.write_text("*\n")
    except OSError:
        pass


def note_edit(root, session_id, rel=None):
    """Record that this session is about to change `rel` in this repo, or, with rel None,
    run a shell command that may change any file. The first record also saves the
    baseline if session start did not (the session began in another directory)."""
    d = state_dir(root)
    if not d:
        return
    sd = d / "sessions"
    sd.mkdir(exist_ok=True)
    f = sd / (_safe(session_id) + ".json")
    try:
        data = json.loads(f.read_text())
    except Exception:
        data = {}
    changed = False
    if not data.get("tree"):
        tree = worktree_tree(root)
        if not tree:
            return
        data.update(tree=tree, t=int(time.time()))
        changed = True
    if rel is None:
        if not data.get("shell"):
            data["shell"] = changed = True
    elif rel not in data.setdefault("edited", []):
        data["edited"].append(rel)
        changed = True
    if changed:
        _atomic_write(f, json.dumps(data))


def session_edits(root, session_id):
    """(set of edited paths, ran a file-changing shell command), or None if this
    session has not changed anything in this repo."""
    d = state_dir(root)
    if not d:
        return None
    try:
        data = json.loads((d / "sessions" / (_safe(session_id) + ".json")).read_text())
    except Exception:
        return None
    edited, shell = set(data.get("edited") or []), bool(data.get("shell"))
    return (edited, shell) if edited or shell else None


def _cleanup(directory, days):
    cutoff = time.time() - days * 86400
    try:
        for f in directory.iterdir():
            if f.stat().st_mtime < cutoff:
                f.unlink()
    except OSError:
        pass


def _atomic_write(path, text):
    tmp = path.with_name(path.name + ".%d.tmp" % os.getpid())
    try:
        tmp.write_text(text)
        os.replace(str(tmp), str(path))
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass


# ----------------------------------------------------------------------------
# config


def load_config(root):
    f = Path(root) / ".crew" / "config.json"
    if not f.exists():
        return {}
    try:
        data = json.loads(f.read_text())
        return data if isinstance(data, dict) else {}
    except Exception as e:  # a broken config must not break the session
        sys.stderr.write("crew: ignoring .crew/config.json (%s)\n" % e)
        return {}


def building(root):
    """True while a /crew:build or a review fix round is under way in this repo."""
    work = Path(root) / ".crew" / "work"
    if not work.is_dir():
        return False
    for ledger in work.glob("*/ledger.md"):
        try:
            head = ledger.read_text(errors="replace")[:2000]
        except OSError:
            continue
        if re.search(r"(?mi)^status:\s*(building|fixing)\b", head):
            return True
    return False


def gate_opted_in(root):
    """The gate on your own session runs only in repos set up for crew (a
    .crew/config.json, as /crew:bootstrap writes), while a crew build is under
    way, or when CREW_STOP_GATE is set."""
    env = (os.environ.get("CREW_STOP_GATE") or "").lower()
    return env in ("block", "warn") or (Path(root) / ".crew" / "config.json").is_file() or building(root)


def gate_mode(root, config=None):
    config = load_config(root) if config is None else config
    mode = os.environ.get("CREW_STOP_GATE") or config.get("stopGate") or "block"
    mode = str(mode).lower()
    return mode if mode in ("block", "warn", "off") else "block"


def guard_mode(config):
    mode = os.environ.get("CREW_GUARD") or (config.get("guard") or {}).get("dangerousBash") or "ask"
    mode = str(mode).lower()
    return mode if mode in ("ask", "off") else "ask"


# ----------------------------------------------------------------------------
# stack detection

SKIP_DIRS = {
    "node_modules", "target", "dist", "build", "out", "vendor", ".venv", "venv",
    ".git", ".crew", ".idea", ".vscode", "__pycache__", ".next", ".gradle", "coverage",
}


def _which(name):
    return shutil.which(name)


def _read(p):
    try:
        return Path(p).read_text(errors="replace")
    except OSError:
        return ""


def _has_recipe(text, name, make=False):
    if make:
        pat = r"(?m)^%s\s*:(?!=)" % re.escape(name)
    else:
        pat = r"(?m)^@?%s(\s+[^:=\n]*)?\s*:(?!=)" % re.escape(name)
    return re.search(pat, text) is not None


def _step(name, cmd, cwd_rel="", timeout=None):
    s = {"name": name, "cmd": cmd, "cwd": cwd_rel}
    if timeout:
        s["timeout"] = timeout
    return s


def _detect_rust(d, rel):
    cargo = _read(d / "Cargo.toml")
    if not cargo or not _which("cargo"):
        return None
    fast = [
        _step("clippy", "cargo clippy --workspace --all-targets -- -D warnings", rel),
        _step("test", "cargo test --workspace", rel),
    ]
    sec = []
    if _which("cargo-audit"):
        sec.append(_step("cargo-audit", "cargo audit", rel))
    if _which("cargo-deny") and (d / "deny.toml").exists():
        sec.append(_step("cargo-deny", "cargo deny check", rel))
    fmt = None
    if _which("rustfmt"):
        fmt = {"exts": [".rs"], "check": "rustfmt --check", "fix": "rustfmt", "rust": True}
    return {"lang": "rust", "fast": fast, "full": list(fast), "security": sec, "format": fmt}



def _toml_section(text, name):
    m = re.search(r"(?ms)^\s*\[%s\]\s*$(.*?)(?=^\s*\[|\Z)" % re.escape(name), text)
    return m.group(1) if m else None


def rust_edition(path, stop):
    """The edition rustfmt must use for a .rs file, as cargo would: from the nearest
    Cargo.toml with a [package], following `edition.workspace = true` up to the
    workspace root; 2015 when the package names none. None when a rustfmt.toml
    sets it (rustfmt reads that itself) or no package is found."""
    stop = Path(stop).resolve()
    d = Path(path).resolve().parent
    package = None
    while True:
        for name in ("rustfmt.toml", ".rustfmt.toml"):
            if re.search(r"(?m)^\s*(?:style_)?edition\s*=", _read(d / name) or ""):
                return None
        text = _read(d / "Cargo.toml")
        if text:
            if package is None:
                pkg = _toml_section(text, "package")
                if pkg is not None:
                    m = re.search(r'(?m)^\s*edition\s*=\s*"(\d{4})"', pkg)
                    if m:
                        return m.group(1)
                    if not re.search(r"(?m)^\s*edition(?:\.workspace\s*=\s*true|\s*=\s*\{[^}]*workspace\s*=\s*true)", pkg):
                        return "2015"
                    package = d
            if package is not None:
                ws = _toml_section(text, "workspace.package")
                m = re.search(r'(?m)^\s*edition\s*=\s*"(\d{4})"', ws or "")
                if m:
                    return m.group(1)
        if d == stop or d == d.parent:
            return None
        d = d.parent


def _py_tool(d, name, prefix, manifest_text):
    for venv in (".venv", "venv"):
        p = d / venv / "bin" / name
        if p.exists():
            return "%s/bin/%s" % (venv, name)
    if prefix and re.search(r"\b%s\b" % re.escape(name), manifest_text):
        return prefix + name
    if _which(name):
        return name
    return None


def _detect_python(d, rel):
    markers = ["pyproject.toml", "setup.py", "setup.cfg", "requirements.txt"]
    if not any((d / m).exists() for m in markers):
        return None
    pyproject = _read(d / "pyproject.toml")
    lock = _read(d / "uv.lock") + _read(d / "poetry.lock")
    reqs = _read(d / "requirements.txt") + _read(d / "requirements-dev.txt")
    manifest = pyproject + lock + reqs
    prefix = ""
    if (d / "uv.lock").exists() and _which("uv"):
        prefix = "uv run "
    elif (d / "poetry.lock").exists() and _which("poetry"):
        prefix = "poetry run "
    fast, sec = [], []
    ruff = _py_tool(d, "ruff", prefix, manifest)
    uses_ruff = bool(re.search(r"\bruff\b", manifest)) or (d / "ruff.toml").exists() or (d / ".ruff.toml").exists()
    if ruff and uses_ruff:
        fast.append(_step("ruff", "%s check ." % ruff, rel))
    if "[tool.mypy]" in pyproject or (d / "mypy.ini").exists() or "[mypy" in _read(d / "setup.cfg"):
        mypy = _py_tool(d, "mypy", prefix, manifest)
        if mypy:
            fast.append(_step("mypy", mypy if re.search(r"(?m)^files\s*=", pyproject) else "%s ." % mypy, rel))
    elif "[tool.pyright]" in pyproject or (d / "pyrightconfig.json").exists():
        pyright = _py_tool(d, "pyright", prefix, manifest)
        if pyright:
            fast.append(_step("pyright", pyright, rel))
    has_tests = (
        (d / "tests").is_dir() or (d / "test").is_dir() or (d / "conftest.py").exists()
        or "[tool.pytest" in pyproject or (d / "pytest.ini").exists()
    )
    if has_tests:
        pytest = _py_tool(d, "pytest", prefix, manifest)
        if pytest:
            fast.append(_step("pytest", "%s -q" % pytest, rel))
    pip_audit = _py_tool(d, "pip-audit", prefix, manifest)
    if pip_audit and (d / "requirements.txt").exists():
        sec.append(_step("pip-audit", "%s -r requirements.txt" % pip_audit, rel))
    fmt = None
    if ruff and uses_ruff:
        fmt = {"exts": [".py", ".pyi"], "check": "%s format --check" % ruff, "fix": "%s format" % ruff}
    elif "[tool.black]" in pyproject:
        black = _py_tool(d, "black", prefix, manifest)
        if black:
            fmt = {"exts": [".py", ".pyi"], "check": "%s --check" % black, "fix": black}
    if not fast and not fmt:
        return None
    return {"lang": "python", "fast": fast, "full": list(fast), "security": sec, "format": fmt}


def _detect_node(d, rel):
    pkg_text = _read(d / "package.json")
    if not pkg_text:
        return None
    try:
        pkg = json.loads(pkg_text)
    except ValueError:
        return None
    scripts = pkg.get("scripts") or {}
    if (d / "pnpm-lock.yaml").exists():
        pm, run = "pnpm", "pnpm run --silent"
    elif (d / "yarn.lock").exists():
        pm, run = "yarn", "yarn run"
    elif (d / "bun.lockb").exists() or (d / "bun.lock").exists():
        pm, run = "bun", "bun run"
    else:
        pm, run = "npm", "npm run --silent"
    if not _which(pm):
        return None
    fast, full_extra, sec = [], [], []
    if "lint" in scripts:
        fast.append(_step("lint", "%s lint" % run, rel))
    tc = next((s for s in ("typecheck", "type-check", "check-types", "types", "tsc") if s in scripts), None)
    if tc:
        fast.append(_step("typecheck", "%s %s" % (run, tc), rel))
    elif (d / "tsconfig.json").exists() and (d / "node_modules" / ".bin" / "tsc").exists():
        fast.append(_step("typecheck", "node_modules/.bin/tsc --noEmit", rel))
    test = scripts.get("test", "")
    if test and "no test specified" not in test:
        fast.append(_step("test", "%s test" % run, rel))
    if "build" in scripts:
        full_extra.append(_step("build", "%s build" % run, rel))
    for s in ("test:integration", "test:e2e", "e2e"):
        if s in scripts:
            full_extra.append(_step(s, "%s %s" % (run, s), rel))
    if pm == "npm" and (d / "package-lock.json").exists():
        sec.append(_step("npm-audit", "npm audit --audit-level=high", rel))
    elif pm == "pnpm":
        sec.append(_step("pnpm-audit", "pnpm audit --audit-level high", rel))
    fmt = None
    bin_dir = d / "node_modules" / ".bin"
    prettier_cfg = any(d.glob(".prettierrc*")) or any(d.glob("prettier.config.*")) or "prettier" in pkg
    if (bin_dir / "biome").exists() and ((d / "biome.json").exists() or (d / "biome.jsonc").exists()):
        fmt = {
            "exts": [".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts", ".json", ".css"],
            "check": "node_modules/.bin/biome format",
            "fix": "node_modules/.bin/biome format --write",
        }
    elif (bin_dir / "prettier").exists() and prettier_cfg:
        fmt = {
            "exts": [".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts", ".json", ".css", ".scss"],
            "check": "node_modules/.bin/prettier --check --ignore-unknown",
            "fix": "node_modules/.bin/prettier --write --ignore-unknown",
        }
    if not fast and not fmt:
        return None
    return {"lang": "typescript", "pm": pm, "fast": fast, "full": fast + full_extra, "security": sec, "format": fmt}


def _detect_java(d, rel):
    if (d / "gradlew").exists() or (d / "build.gradle").exists() or (d / "build.gradle.kts").exists():
        g = "./gradlew" if (d / "gradlew").exists() else ("gradle" if _which("gradle") else None)
        if not g:
            return None
        return {
            "lang": "java", "build": "gradle",
            "fast": [_step("gradle-check", "%s check --console=plain" % g, rel)],
            "full": [_step("gradle-build", "%s build --console=plain" % g, rel)],
            "security": [], "format": None,
        }
    if (d / "pom.xml").exists():
        m = "./mvnw" if (d / "mvnw").exists() else ("mvn" if _which("mvn") else None)
        if not m:
            return None
        return {
            "lang": "java", "build": "maven",
            "fast": [_step("maven-test", "%s -B -ntp test" % m, rel)],
            "full": [_step("maven-verify", "%s -B -ntp verify" % m, rel)],
            "security": [], "format": None,
        }
    return None


DETECTORS = (_detect_rust, _detect_python, _detect_node, _detect_java)


def _repo_security(root):
    sec = []
    if _which("gitleaks"):
        sec.append(_step("gitleaks", "gitleaks detect --no-banner --redact"))
    if _which("semgrep"):
        local = next((c for c in (".semgrep.yml", ".semgrep.yaml", ".semgrep") if (root / c).exists()), None)
        cfg = local or "p/default"
        sec.append(_step("semgrep", "semgrep scan --config %s --error --quiet --metrics=off" % cfg))
    if _which("osv-scanner"):
        sec.append(_step("osv-scanner", "osv-scanner -r ."))
    return sec


def _norm_steps(items, default_cwd=""):
    out = []
    for i, it in enumerate(items or []):
        if isinstance(it, str):
            out.append(_step("step%d" % (i + 1), it, default_cwd))
        elif isinstance(it, dict) and it.get("cmd"):
            out.append(_step(it.get("name") or "step%d" % (i + 1), it["cmd"], it.get("cwd", default_cwd), it.get("timeout")))
    return out


def detect(root, config=None):
    """Work out what crew-verify runs in this repo. Precedence: .crew/config.json,
    then a `verify` recipe in justfile / Makefile / package.json, then per-language
    auto-detection (repo root plus first-level subprojects)."""
    root = Path(root)
    config = load_config(root) if config is None else config
    result = {"root": str(root), "source": "auto", "projects": [], "steps": {}, "format": [], "missing": []}

    projects = []
    found_langs = set()
    for det in DETECTORS:
        p = det(root, "")
        if p:
            projects.append(p)
            found_langs.add(p["lang"])
    try:
        subdirs = sorted(x for x in root.iterdir() if x.is_dir() and x.name not in SKIP_DIRS and not x.name.startswith("."))
    except OSError:
        subdirs = []
    for sub in subdirs:
        for det in DETECTORS:
            p = det(sub, sub.name)
            if p and p["lang"] not in found_langs:
                p["dir"] = sub.name
                projects.append(p)
    for p in projects:
        p.setdefault("dir", "")
    result["projects"] = [{"lang": p["lang"], "dir": p["dir"] or "."} for p in projects]

    def prefixed(steps, p):
        out = []
        for s in steps:
            s = dict(s)
            if p["dir"] and len(projects) > 1:
                s["name"] = "%s:%s" % (p["dir"], s["name"])
            out.append(s)
        return out

    auto_fast, auto_full, auto_sec = [], [], []
    for p in projects:
        auto_fast += prefixed(p["fast"], p)
        auto_full += prefixed(p["full"], p)
        auto_sec += prefixed(p["security"], p)
        if p.get("format"):
            f = dict(p["format"])
            f["dir"] = p["dir"]
            result["format"].append(f)
    auto_sec = _repo_security(root) + auto_sec

    fast, full = auto_fast, auto_full
    justfile = next((root / n for n in ("justfile", "Justfile", ".justfile") if (root / n).exists()), None)
    jtext = _read(justfile) if justfile else ""
    mtext = _read(root / "Makefile")
    pkg_scripts = {}
    try:
        pkg_scripts = json.loads(_read(root / "package.json") or "{}").get("scripts") or {}
    except ValueError:
        pass
    if jtext and _which("just") and _has_recipe(jtext, "verify"):
        result["source"] = "justfile"
        fast = [_step("just verify", "just verify")]
        full = [_step("just verify-full", "just verify-full")] if _has_recipe(jtext, "verify-full") else list(fast)
    elif mtext and _which("make") and _has_recipe(mtext, "verify", make=True):
        result["source"] = "Makefile"
        fast = [_step("make verify", "make verify")]
        full = [_step("make verify-full", "make verify-full")] if _has_recipe(mtext, "verify-full", make=True) else list(fast)
    elif "verify" in pkg_scripts:
        result["source"] = "package.json"
        pm = next((p.get("pm") for p in projects if p.get("pm")), "npm")
        fast = [_step("verify", "%s run verify" % pm)]
        full = [_step("verify:full", "%s run verify:full" % pm)] if "verify:full" in pkg_scripts else list(fast)

    verify_cfg = config.get("verify") or {}
    if verify_cfg.get("fast") is not None:
        result["source"] = ".crew/config.json"
        fast = _norm_steps(verify_cfg.get("fast"))
    if verify_cfg.get("full") is not None:
        full = _norm_steps(verify_cfg.get("full"))
    sec = auto_sec if verify_cfg.get("security") is None else _norm_steps(verify_cfg.get("security"))
    if config.get("format") is False:
        result["format"] = []

    result["steps"] = {"fast": fast, "full": full, "security": sec}
    langs = {p["lang"] for p in projects}
    for tool, why in (("gitleaks", "secret scanning"), ("semgrep", "static security analysis"), ("osv-scanner", "dependency vulnerabilities")):
        if not _which(tool):
            result["missing"].append({"tool": tool, "for": why})
    if "rust" in langs and not _which("cargo-audit"):
        result["missing"].append({"tool": "cargo-audit", "for": "Rust advisories"})
    return result


def has_verify_steps(root, config=None):
    d = detect(root, config)
    return bool(d["steps"]["fast"] or d["format"])


# ----------------------------------------------------------------------------
# output condensing

ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
ERR = re.compile(
    r"(?i)(\berror\b|\berrors\b|\bfailed\b|\bfailure\b|\bFAIL\b|panicked|exception|traceback|"
    r"assert(ion)?(error)?\b|^E\s{2,}|^\s*[\u2717\u00d7\u2716]\s|^error\[|warning: unused|cannot find|undefined)"
)


def condense(text, max_lines=40, ctx=2, width=300):
    lines = [ANSI.sub("", l).rstrip()[:width] for l in text.splitlines()]
    keep = set()
    for i, l in enumerate(lines):
        if ERR.search(l):
            for j in range(max(0, i - 1), min(len(lines), i + ctx + 1)):
                keep.add(j)
    tail = set(range(max(0, len(lines) - 5), len(lines)))
    if not keep:
        tail = set(range(max(0, len(lines) - 25), len(lines)))
    idx = sorted(keep | tail)
    out, prev = [], None
    for i in idx:
        if prev is not None and i != prev + 1:
            out.append("    ...")
        out.append("    " + lines[i])
        prev = i
    if len(out) > max_lines:
        head = out[: max_lines - 6]
        out = head + ["    ... (%d more lines in the log)" % (len(out) - max_lines + 1)] + out[-5:]
    return out
