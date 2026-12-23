"""PreToolUse guard.

1. Write scope: each crew agent may write only where its role allows (reviewers write
   only their reports). The developer and your own session are not restricted.
2. Read-only shell: reviewers and the architect cannot run commands that change
   files or git state.
Edits are also recorded for the verify gate: the files this session writes, or the
fact that it ran a shell command that changes files.

3. Dangerous commands (force push, push to main, infra apply, publish, DROP TABLE...)
   ask you first, in any session. Turn off with CREW_GUARD=off or
   {"guard": {"dangerousBash": "off"}} in .crew/config.json.

Best effort, not a sandbox: it stops mistakes, not a determined adversary.
"""

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import crewlib as E  # noqa: E402

WRITE_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")

TEST_DIRS = {
    "test", "tests", "__tests__", "spec", "specs", "e2e", "it", "integration-tests",
    "integration_tests", "testdata", "test-data", "fixtures", "__snapshots__", "__mocks__", "testing",
}
TEST_FILE = re.compile(
    r"(^test_.*\.py$|_test\.(py|go|rs|ts|js)$|\.(test|spec)\.[cm]?[jt]sx?$|^conftest\.py$"
    r"|(Test|Tests|IT|TestCase)\.(java|kt)$|_spec\.rb$|^vitest\.config\.|^jest\.config\.|^playwright\.config\.)"
)


def is_test_path(rel):
    parts = rel.split("/")
    return any(p in TEST_DIRS for p in parts[:-1]) or bool(TEST_FILE.search(parts[-1]))


def write_allowed(role, rel):
    if rel.startswith(".crew/"):
        return True
    if role == "architect":
        return rel.startswith(("docs/", "doc/", "adr/", "architecture/"))
    if role == "qa-engineer":
        return is_test_path(rel)
    if role == "principal-reviewer":
        return "/.claude/agent-memory" in "/" + rel
    if role == "release-engineer":
        return Path(rel).name.upper().startswith(("CHANGELOG", "RELEASE")) or rel.startswith(("docs/", "doc/"))
    return False


SCOPE_TEXT = {
    "architect": ".crew/ and docs/ (design, plan, ADRs)",
    "qa-engineer": ".crew/ and test files",
    "security-reviewer": ".crew/ (your report)",
    "principal-reviewer": ".crew/ (your report) and your agent memory",
    "release-engineer": ".crew/, CHANGELOG and docs/",
}


def strip_quoted(cmd):
    return re.sub(r"'[^']*'|\"(?:\\.|[^\"\\])*\"", "''", cmd)


CMD_POS = (
    r"(?:^|[;&|(`]\s*|\$\(\s*"
    r"|\b(?:sudo|xargs|env|command|time|nohup|npx|bunx|yarn|pnpm\s+(?:exec|dlx)|uv\s+run|poetry\s+run)\s+(?:-\S+\s+|\w+=\S*\s+)*)"
)
MUTATING = re.compile(
    CMD_POS + r"(?:"
    r"git\s+(?:commit|push|checkout|switch|reset|rebase|merge|stash|apply|am|cherry-pick|revert|restore|rm|mv|clean|tag|pull|add|update-ref|worktree)\b"
    r"|git\s+branch\s+-[dDmMcC]\b"
    r"|(?:rm|rmdir|mv|cp|ln|chmod|chown|truncate|tee|dd|install|patch)(?=\s|$)"
    r"|sed\s+(?:-[a-zA-Z]*i|--in-place)|perl\s+-[a-zA-Z]*i"
    r"|(?:npm|pnpm|yarn|bun)\s+(?:install|i|ci|add|remove|uninstall|update|upgrade)\b"
    r"|pip3?\s+install\b|uv\s+(?:add|remove|sync|pip|lock)\b|poetry\s+(?:add|remove|install|update|lock)\b"
    r"|cargo\s+(?:add|remove|update|fix|fmt|install)\b"
    r"|ruff\s+format(?![^;&|]*--check)|ruff\s+check[^;&|]*--fix|black(?![^;&|]*--check)(?=\s|$)"
    r"|prettier[^;&|]*--write|biome[^;&|]*--write|crew-verify[^;&|]*--fix"
    r")"
)
REDIRECT = re.compile(r"(?:^|[^-=<>&\w])\d*>{1,2}\s*(?!&|/dev/null\b)[^\s;&|<>()]")

DANGER = [
    (r"\bgit\s+push\b[^;&|]*\s(?:--force\b|--force-with-lease\b|-f\b|--mirror\b|--delete\b|-d\b)", "force push or remote branch deletion"),
    (r"\bgit\s+push\b[^;&|]*\s(?:\S+:)?(?:refs/heads/)?(?:main|master|production|prod)(?=\s|$|[;&|])", "push straight to a protected branch"),
    (r"\bgit\s+reset\s+[^;&|]*--hard\b", "git reset --hard discards uncommitted work"),
    (r"\bgit\s+clean\s+-[a-zA-Z]*f", "git clean deletes untracked files"),
    (r"\bgit\s+(?:checkout|restore)\s+(?:[^;&|]*\s)?(?:--\s+)?\.(?=\s|$|[;&|])", "discards uncommitted changes"),
    (r"\bgit\s+branch\s+[^;&|]*-D\b", "force-deletes a branch"),
    (r"\brm\s+-[a-zA-Z]*[rR][a-zA-Z]*\s+(?:-[a-zA-Z]+\s+)*(?:/|~|\$HOME|\*|\.\.?/?)(?=\s|$|[;&|])", "recursive delete of a top-level path"),
    (r"\b(?:terraform|tofu)\s+(?:apply|destroy|import)\b|\b(?:terraform|tofu)\s+state\s+(?:rm|mv|push)\b", "infrastructure change"),
    (r"\bpulumi\s+(?:up|destroy)\b|\bcdk\s+(?:deploy|destroy)\b|\bsam\s+deploy\b|\bserverless\s+deploy\b", "infrastructure deploy"),
    (r"\bkubectl\b[^;&|]*\s(?:apply|delete|create|replace|patch|scale|edit|drain|cordon)\b|\bkubectl\b[^;&|]*\brollout\s+(?:undo|restart)\b", "Kubernetes change"),
    (r"\bhelm\s+(?:install|upgrade|uninstall|delete|rollback)\b", "Helm release change"),
    (r"\b(?:npm|pnpm|yarn)\s+publish\b|\bcargo\s+publish\b|\btwine\s+upload\b|\b(?:uv|poetry)\s+publish\b|\bmvnw?\b[^;&|]*\bdeploy\b|\bgradlew?\b[^;&|]*\bpublish\b", "publishes a package"),
    (r"\bgh\s+(?:pr\s+merge|release\s+create|repo\s+delete)\b", "merge or release on GitHub"),
    (r"\baws\s+\S+\s+(?:delete-|terminate-|remove-|deregister-)", "deletes cloud resources"),
    (r"\bgcloud\b[^;&|]*\s(?:delete|destroy)\b|\baz\b[^;&|]*\sdelete\b", "deletes cloud resources"),
    (r"\bdocker\s+(?:system|volume)\s+prune\b|\bdocker\s+volume\s+rm\b", "removes Docker data"),
]
DANGER = [(re.compile(p), why) for p, why in DANGER]
SQL_DANGER = re.compile(r"(?i)\b(?:drop\s+(?:table|database|schema)|truncate\s+table|alter\s+table\b[^;]*\bdrop\s+column)\b")


def dangerous(cmd):
    stripped = strip_quoted(cmd)
    for rx, why in DANGER:
        if rx.search(stripped):
            return why
    if SQL_DANGER.search(cmd):
        return "destructive SQL"
    return None


def mutates(cmd):
    stripped = strip_quoted(cmd)
    return bool(MUTATING.search(stripped) or REDIRECT.search(stripped))


def decision(kind, reason):
    E.emit({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": kind,
        "permissionDecisionReason": reason,
    }})


def rel_to(path, root):
    try:
        p = Path(os.path.expanduser(path))
        if not p.is_absolute():
            p = Path(os.getcwd()) / p
        rp = os.path.realpath(str(p))
        rr = os.path.realpath(str(root))
        rel = os.path.relpath(rp, rr)
    except (ValueError, OSError):
        return None
    if rel.startswith(".."):
        return None
    return rel.replace(os.sep, "/")


def file_repo(path):
    p = Path(os.path.expanduser(path))
    if not p.is_absolute():
        p = Path(os.getcwd()) / p
    d = p.parent
    while not d.is_dir() and d != d.parent:
        d = d.parent
    root = E.repo_root(str(d))
    rel = rel_to(str(p), root) if root else None
    return (root, rel) if rel else (None, None)


ONLY_VERIFY = re.compile(r"^\s*(?:\S*/)?crew-verify(?:\s+[\w-]+)*\s*$")


def note(data, root, rel=None):
    try:
        E.note_edit(root, data.get("session_id"), rel)
    except Exception as e:  # recording must never block a tool
        sys.stderr.write("crew guard: %s\n" % e)


def main():
    data = E.read_hook_input()
    tool = data.get("tool_name")
    ti = data.get("tool_input") or {}
    role = E.role_of(data.get("agent_type"))
    cwd = data.get("cwd") or os.getcwd()
    if os.path.isdir(cwd):
        os.chdir(cwd)
    root = E.repo_root(cwd) or Path(cwd)

    if tool in WRITE_TOOLS:
        path = ti.get("file_path") or ti.get("notebook_path") or ""
        if role is not None and role != "developer":
            rel = rel_to(path, root)
            if rel is None or not write_allowed(role, rel):
                decision("deny", "crew guard: %s may only write to %s. Put the change you want in your report instead." % (role, SCOPE_TEXT.get(role, ".crew/")))
                return
        froot, frel = file_repo(path)
        if froot:
            if frel.startswith(".crew/"):
                E.ensure_crew_ignored(froot, create=True)
            note(data, froot, frel)
        return

    if tool == "Bash":
        cmd = str(ti.get("command") or "")
        if role in E.READ_ONLY_BASH_ROLES and mutates(cmd):
            decision("deny", "crew guard: %s works read-only, and this command changes files or git state. "
                             "Use git diff/log/show, grep, tests, or crew-verify without --fix, and put requested changes in your report." % role)
            return
        if mutates(cmd) and not ONLY_VERIFY.match(cmd) and E.repo_root(cwd):
            note(data, E.repo_root(cwd))
        if E.guard_mode(E.load_config(root)) == "ask":
            why = dangerous(cmd)
            if why:
                decision("ask", "crew guard: %s. Confirm this is intended." % why)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # a guard bug must not take tools away
        sys.stderr.write("crew guard: %s\n" % e)
