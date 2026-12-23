"""Structure checks for the eval suite (no model calls).

Each control case is a plain-English twin of a crew case: same fixture, same
outcome graders, no slash command. If the twins drift apart, the comparison
between them stops being fair, so these tests fail.
"""

import re
import unittest
from pathlib import Path

EVALS = Path(__file__).resolve().parents[1] / "plugins" / "crew" / "evals"
PAIRS = {
    "control-review-idor": "review-catches-idor",
    "control-debug-root-cause": "debug-finds-root-cause",
    "control-investigate-paths": "investigate-finds-all-paths",
    "control-plan-migration": "deliver-plans-safe-migration",
    "control-follows-project-rules": "deliver-follows-project-rules",
}
PROMPT_KEYS = {"name", "tags", "plugins", "runs", "model", "max_turns", "timeout_seconds",
               "allowed_tools", "disallowed_tools", "env"}
GRADER_TYPES = {"regex", "tool_used", "tool_order", "file_exists", "llm", "baseline"}


def frontmatter(path):
    text = path.read_text()
    m = re.match(r"---\n(.*?)\n---\n?(.*)", text, re.S)
    if not m:
        return {}, text
    fields = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            fields[k.strip()] = v.strip()
    return fields, m.group(2)


def cases():
    return sorted(p for p in EVALS.iterdir() if p.is_dir() and (p / "prompt.md").exists())


class EvalSuiteTest(unittest.TestCase):
    def test_every_case_is_well_formed(self):
        self.assertGreaterEqual(len(cases()), 9)
        for case in cases():
            with self.subTest(case=case.name):
                fields, body = frontmatter(case / "prompt.md")
                self.assertTrue(body.strip(), "empty prompt")
                self.assertLessEqual(set(fields), PROMPT_KEYS, "unknown prompt.md keys")
                case_yaml = (case / "case.yaml").read_text()
                self.assertIn('schema_version: "1.1"', case_yaml)
                self.assertIn("name: %s\n" % case.name, case_yaml)
                fixture = case / "fixture.sh"
                self.assertTrue(fixture.exists() and fixture.stat().st_mode & 0o111, "fixture missing or not executable")
                graders = sorted((case / "graders").glob("*.md"))
                self.assertTrue(graders, "no graders")
                for g in graders:
                    gf, gbody = frontmatter(g)
                    self.assertIn(gf.get("type"), GRADER_TYPES, g.name)
                    if gf["type"] == "llm":
                        self.assertTrue(gbody.strip(), "llm grader without a rubric: " + g.name)

    def test_crew_cases_use_their_command_and_controls_do_not(self):
        for case in cases():
            with self.subTest(case=case.name):
                _, body = frontmatter(case / "prompt.md")
                tags = (case / "case.yaml").read_text()
                if case.name.startswith("control-"):
                    self.assertIn("tags: [control]", tags)
                    self.assertNotIn("/crew:", body)
                else:
                    self.assertRegex(tags, r"tags: \[crew\b")
                    self.assertTrue(body.strip().startswith("/crew:"))

    def test_controls_match_their_pair(self):
        for control, pair in PAIRS.items():
            c, p = EVALS / control, EVALS / pair
            with self.subTest(control=control):
                self.assertEqual((c / "fixture.sh").read_text(), (p / "fixture.sh").read_text())
                # every outcome grader (scored in both arms) is shared, word for word
                shared = [g for g in (p / "graders").glob("*.md") if frontmatter(g)[0].get("arm") != "with-only"]
                self.assertTrue(shared)
                for g in shared:
                    self.assertEqual((c / "graders" / g.name).read_text(), g.read_text(), g.name)
                # controls carry no plugin-only indicators
                for g in (c / "graders").glob("*.md"):
                    self.assertNotEqual(frontmatter(g)[0].get("arm"), "with-only", g.name)
                # same limits as the pair
                cf, pf = frontmatter(c / "prompt.md")[0], frontmatter(p / "prompt.md")[0]
                self.assertEqual(cf.get("max_turns"), pf.get("max_turns"))
                self.assertEqual(cf.get("timeout_seconds"), pf.get("timeout_seconds"))


if __name__ == "__main__":
    unittest.main()
