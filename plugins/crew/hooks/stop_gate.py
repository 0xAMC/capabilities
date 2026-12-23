"""Stop / SubagentStop.

Verify gate (your session and the developer agent): if this session changed code
and the current tree has not passed `crew-verify`, block the stop and ask for
verification. Only files this session edited count (the guard records them), so
another session working in the same repo never blocks this one; after a shell
command that may change any file, every change since the baseline counts. At most once per turn: when Claude is already continuing
because of a stop hook (stop_hook_active), it is let through with a notice, so the
gate cannot loop. Docs, caches, logs and build output never count as code changes.
Your own session is gated only in repos set up for crew (.crew/config.json) or when
CREW_STOP_GATE is set; crew's developer agents are gated everywhere.
Mode: CREW_STOP_GATE or "stopGate" in .crew/config.json: block (default) | warn | off.

Handoff check (architect, reviewers, release engineer): the final message must
name the report file it wrote (REPORT: <path>), and reviewers must give a VERDICT.
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import crewlib as E  # noqa: E402


def gate(data, subagent=False):
    root = E.repo_root(data.get("cwd"))
    if not root or not (subagent or E.gate_opted_in(root)):
        return False
    config = E.load_config(root)
    mode = E.gate_mode(root, config)
    if mode == "off":
        return False
    cur = E.worktree_tree(root)
    if not cur or E.is_green(root, cur):
        return False
    sid = data.get("session_id")
    edits = E.session_edits(root, sid)
    if not edits:
        return False
    base = E.load_baseline(root, sid) or E.head_tree(root)
    if base == cur:
        return False
    names = E.diff_names(root, base, cur) if base else E.changed_files(root)
    changed = E.relevant(names)
    edited, shell = edits
    if not shell:
        changed = [c for c in changed if c in edited]
    if not changed or not E.has_verify_steps(root, config):
        return False
    sample = ", ".join(changed[:3]) + (" and %d more" % (len(changed) - 3) if len(changed) > 3 else "")
    if mode == "warn":
        E.emit({"systemMessage": "crew: %d changed file(s) have not passed crew-verify (%s)." % (len(changed), sample)})
        return True
    if data.get("stop_hook_active"):
        E.emit({"systemMessage": "crew: finished without a passing crew-verify on the latest changes (%s)." % sample})
        return True
    verify = E.plugin_root() / "bin" / "crew-verify"
    E.emit({
        "decision": "block",
        "reason": (
            "crew verify gate: %d file(s) changed since the last passing check (%s). "
            "Run `crew-verify --fix` and fix any failures before you finish. "
            "If that command is not found, run `%s --fix` instead. "
            "If a check cannot run here (toolchain or service missing), tell the user exactly which check did not run and why."
        ) % (len(changed), sample, verify),
    })
    return True


def report_check(data, role):
    if data.get("stop_hook_active"):
        return
    msg = (data.get("last_assistant_message") or "").replace("*", "")
    problems = []
    m = re.search(r"(?mi)^\W*REPORT:\s*`?([^\s`]+)`?", msg)
    if not m:
        problems.append("a `REPORT: <path>` line naming the report file you wrote")
    else:
        p = Path(m.group(1))
        cwd = Path(data.get("cwd") or ".")
        root = E.repo_root(str(cwd)) or cwd
        if not (p.is_file() or (root / p).is_file() or (cwd / p).is_file()):
            problems.append("a report file that exists (%s was not found)" % m.group(1))
    if role in E.REVIEW_ROLES and not re.search(
        r"(?mi)^\W*VERDICT:\s*(APPROVE_WITH_CONDITIONS|APPROVE|CHANGES_REQUESTED|BLOCKED)\b", msg
    ):
        problems.append("a `VERDICT: APPROVE | APPROVE_WITH_CONDITIONS | CHANGES_REQUESTED | BLOCKED` line")
    if problems:
        E.emit({"decision": "block", "reason": "crew handoff: end your final message with " + " and ".join(problems) + "."})


def main():
    data = E.read_hook_input()
    event = data.get("hook_event_name") or "Stop"
    if event == "SubagentStop":
        role = E.role_of(data.get("agent_type"))
        if role in E.GATED_ROLES and gate(data, subagent=True):
            return
        if role in E.REPORT_ROLES:
            report_check(data, role)
        return
    if data.get("agent_id"):
        return
    gate(data)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # a gate bug must never trap a session
        sys.stderr.write("crew stop_gate: %s\n" % e)
