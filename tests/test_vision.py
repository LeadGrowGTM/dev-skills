"""Vision tests for dev-skills: verify the repository's core outcomes end to end.

Core outcomes (from README.md and .claude-plugin/plugin.json):
1. Installable Claude Code plugin: manifests agree, strict validation passes,
   and an isolated CLAUDE_CONFIG_DIR install enables the plugin with all skills
   while keeping always-loaded descriptions within listing budget.
2. Eval mining & confusion-matrix pipeline: mine.py -> propose.valid ->
   make_cases.py / new_case.py scrub secrets/emails/home paths, preserve intent,
   enforce stable 60/40 splits, and generate working confusion-matrix & depth
   graders.
3. Safe hill-climbing: climb.py keeps held-out improvements, reverts overfits,
   rejects clean-rate regressions and partial runs, stops before crossing the
   cost cap, and enforces the exact pass bar in `climb.py report`.
4. Live bundled eval suite: evals/ covers every shipped skill + near-misses
   across train and hold with valid JS-/u-safe regexes, matching depth targets,
   and zero leaked PII/secrets.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "skills/evals/scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(REPO / "scripts"))

from check import check as lint_plugin  # noqa: E402
from climb import climb  # noqa: E402
from mine import ASSIGNED, EMAIL, HOME, SECRET  # noqa: E402
from new_case import skills_of, split_for  # noqa: E402
from propose import valid as valid_proposals  # noqa: E402


def parse_frontmatter(text):
    assert text.startswith("---\n") and "\n---\n" in text[4:], "missing YAML frontmatter"
    head, body = text[4:].split("\n---\n", 1)
    fields = {}
    for line in head.splitlines():
        k, sep, v = line.partition(": ")
        if sep and not line.startswith(" "):
            fields[k.strip()] = v.strip()
    return fields, body


def extract_quoted(val):
    if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
        return val[1:-1]
    return val


class TestInstallablePluginVision(unittest.TestCase):
    def test_manifests_agree_and_cover_all_shipped_skills(self):
        plugin = json.loads((REPO / ".claude-plugin/plugin.json").read_text())
        market = json.loads((REPO / ".claude-plugin/marketplace.json").read_text())

        self.assertEqual(plugin["name"], "dev-skills")
        self.assertRegex(plugin["version"], r"^\d+\.\d+\.\d+")
        self.assertTrue(plugin.get("description"))
        self.assertEqual(market["name"], plugin["name"])
        self.assertTrue(market.get("description"))
        entries = [p for p in market.get("plugins", []) if p.get("name") == plugin["name"]]
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["description"], plugin["description"])
        source_root = (REPO / entries[0]["source"]).resolve()
        self.assertEqual(source_root, REPO.resolve())
        self.assertEqual(skills_of(REPO), ["build", "evals", "grill"])

    def test_always_loaded_budget_and_check_cli_pass(self):
        proc = subprocess.run(
            [sys.executable, str(REPO / "scripts/check.py")],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(lint_plugin(REPO)[0], [])

        total_desc = 0
        for skill in skills_of(REPO):
            fields, body = parse_frontmatter((REPO / "skills" / skill / "SKILL.md").read_text())
            desc = fields.get("description", "")
            self.assertGreater(len(desc), 40, f"{skill} description unexpectedly empty")
            self.assertLessEqual(len(desc), 1536, f"{skill} description exceeds limit")
            self.assertLess(len(body.splitlines()), 150, f"{skill} SKILL.md router bloated")
            total_desc += len(desc)
        # Keep total always-loaded description budget compact so all 3 skills fit Claude Code's 1% listing cap.
        self.assertLessEqual(total_desc, 2200, f"total description budget grew to {total_desc} chars")

    @unittest.skipUnless(shutil.which("claude"), "claude CLI not installed")
    def test_strict_validation_and_isolated_install_lifecycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src = tmp_path / "src"
            # Copy tracked/shipped plugin structure without untracked harness files (e.g. CLAUDE.local.md).
            src.mkdir()
            for rel in (".claude-plugin", "skills", "evals", "scripts", "README.md", "LICENSE"):
                target = REPO / rel
                if target.is_dir():
                    shutil.copytree(target, src / rel, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
                elif target.is_file():
                    shutil.copy2(target, src / rel)

            for target in (src, src / ".claude-plugin/plugin.json"):
                v = subprocess.run(
                    ["claude", "plugin", "validate", "--strict", str(target)],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(v.returncode, 0, f"strict validate failed for {target}:\n{v.stdout}\n{v.stderr}")

            cfg = tmp_path / "claude-cfg"
            cfg.mkdir()
            env = {**os.environ, "CLAUDE_CONFIG_DIR": str(cfg)}

            add = subprocess.run(
                ["claude", "plugin", "marketplace", "add", str(src)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(add.returncode, 0, add.stdout + add.stderr)

            inst = subprocess.run(
                ["claude", "plugin", "install", "dev-skills@dev-skills"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(inst.returncode, 0, inst.stdout + inst.stderr)

            listed = subprocess.run(
                ["claude", "plugin", "list", "--json"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(listed.returncode, 0, listed.stdout + listed.stderr)
            plugins = json.loads(listed.stdout)
            match = [p for p in plugins if p.get("id") == "dev-skills@dev-skills"]
            self.assertEqual(len(match), 1, f"plugin missing from list: {plugins}")
            expected_version = json.loads((REPO / ".claude-plugin/plugin.json").read_text())["version"]
            self.assertTrue(match[0]["enabled"])
            self.assertEqual(match[0]["version"], expected_version)
            install_path = Path(match[0]["installPath"])
            self.assertEqual(skills_of(install_path), ["build", "evals", "grill"])


class TestEvalPipelineVision(unittest.TestCase):
    def test_mine_propose_make_cases_cli_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plugin = root / "plugin"
            for s in ("build", "evals", "grill"):
                (plugin / "skills" / s).mkdir(parents=True)
                (plugin / "skills" / s / "SKILL.md").write_text(
                    f"---\nname: {s}\ndescription: Handle {s} work.\n---\n# {s}\n"
                )

            logs = root / "logs/project-a"
            logs.mkdir(parents=True)
            long_paste = "error trace " + ("word " * 140)
            events = [
                {"type": "user", "message": {"content": "<command-name>/clear</command-name>"}},
                {"type": "user", "isMeta": True, "message": {"content": "Base directory for this skill"}},
                {
                    "type": "user",
                    "message": {
                        "content": (
                            "Deploy worker from /home/alice/repo with key sk-abcdef1234567890abcd "
                            "and ghp_1234567890abcdef1234 and password=SuperSecret99 "
                            "mail ops@example.org <pasted_content id=\"1\">"
                            + long_paste
                            + "</pasted_content id=\"1\">"
                        )
                    },
                },
                {"type": "user", "message": {"content": [{"type": "tool_result", "content": "ignored"}]}},
                {"type": "user", "message": {"content": "check C:\\Users\\Bob\\app and /Users/carol/app"}},
                {"type": "user", "message": {"content": "also rotate tr_dev_secretTokenValue12345"}},
                {"type": "user", "message": {"content": "go ahead"}},
                {
                    "type": "assistant",
                    "message": {
                        "content": [{"type": "tool_use", "name": "Skill", "input": {"skill": "dev-skills:build"}}]
                    },
                },
                # Duplicate invocation with same opening should be deduplicated
                {
                    "type": "assistant",
                    "message": {
                        "content": [{"type": "tool_use", "name": "Skill", "input": {"skill": "build"}}]
                    },
                },
                {
                    "type": "assistant",
                    "message": {
                        "content": [{"type": "tool_use", "name": "Skill", "input": {"skill": "old-grill"}}]
                    },
                },
            ]
            (logs / "sess1.jsonl").write_text("\n".join(json.dumps(e) for e in events) + "\n")

            map_file = root / "map.json"
            map_file.write_text(
                json.dumps(
                    {
                        "map": {"build": "build", "old-grill": "grill"},
                        "none": "ordinary coding",
                    }
                )
            )

            mine_run = subprocess.run(
                [sys.executable, str(SCRIPTS / "mine.py"), "--plugin", str(plugin), "--map", str(map_file), "--logs", str(root / "logs")],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(mine_run.returncode, 0, mine_run.stdout + mine_run.stderr)

            cands_path = plugin / "evals/mine-out/candidates.jsonl"
            cands = [json.loads(line) for line in cands_path.read_text().splitlines() if line.strip()]
            self.assertEqual(len(cands), 2)
            self.assertEqual([c["expect"] for c in cands], ["build", "grill"])

            raw_dump = cands_path.read_text()
            for leaked in (
                "alice",
                "carol",
                "Bob",
                "ops@example.org",
                "sk-abcdef1234567890abcd",
                "ghp_1234567890abcdef1234",
                "SuperSecret99",
                "tr_dev_secretTokenValue12345",
                "<command-name>",
                "Base directory for this skill",
                "ignored",
            ):
                self.assertNotIn(leaked, raw_dump)
            self.assertEqual(len(cands[0]["context"]), 3)
            self.assertIn("[pasted: error trace", cands[0]["opening"])
            self.assertLess(len(cands[0]["opening"]), 650)

            # Validate proposals and build confusion-matrix cases through make_cases.py CLI
            raw_proposals = [
                {"slug": f"worker-case-{i}", "expect": "build", "prompt": f"deploy worker {i}", "source": "mined"}
                for i in range(10)
            ] + [
                {"slug": "grill-migration", "expect": "grill", "prompt": "stress-test docs/plan.md", "source": "mined"},
                {"slug": "plain-diff", "expect": "none", "prompt": "review this PR diff", "source": "near-miss"},
                {"slug": "Bad Slug!", "expect": "build", "prompt": "bad", "source": "mined"},
                {"slug": "grill-migration", "expect": "grill", "prompt": "dup", "source": "mined"},
            ]
            clean_proposals = valid_proposals(raw_proposals, {"build", "evals", "grill", "none"})
            self.assertEqual(len(clean_proposals), 12)

            prop_path = plugin / "evals/mine-out/proposed.jsonl"
            prop_path.write_text("".join(json.dumps(r) + "\n" for r in clean_proposals))

            mk = subprocess.run(
                [sys.executable, str(SCRIPTS / "make_cases.py"), "--plugin", str(plugin), "--per-group", "2"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(mk.returncode, 0, mk.stdout + mk.stderr)
            self.assertIn("written 12, skipped 0", mk.stdout)

            case_dirs = sorted(p for p in (plugin / "evals").iterdir() if p.is_dir() and p.name != "mine-out")
            self.assertEqual(len(case_dirs), 12)
            smoke_per_group = {}
            for case in case_dirs:
                sp, exp, slug = case.name.split("-", 2)
                self.assertEqual(sp, split_for(slug))
                prompt_fields, _ = parse_frontmatter((case / "prompt.md").read_text())
                if "smoke" in prompt_fields["tags"]:
                    smoke_per_group[(exp, sp)] = smoke_per_group.get((exp, sp), 0) + 1
                graders = sorted(p.name for p in (case / "graders").glob("*.md"))
                expected_graders = sorted(
                    f"{'fires' if s == exp else 'silent'}-{s}.md" for s in ("build", "evals", "grill")
                )
                self.assertEqual(graders, expected_graders)
                for gfile in (case / "graders").glob("*.md"):
                    gfields, _ = parse_frontmatter(gfile.read_text())
                    pat = extract_quoted(gfields["input_match"])
                    self.assertNotIn(r"\-", pat)
                    target_skill = gfile.stem.split("-", 1)[1]
                    self.assertRegex(f'{{"skill": "dev-skills:{target_skill}"}}', pat)
                    self.assertRegex(f'{{"skill": "{target_skill}"}}', pat)
                    for other in ("build", "evals", "grill"):
                        if other != target_skill:
                            self.assertNotRegex(f'{{"skill": "dev-skills:{other}"}}', pat)

            for group, count in smoke_per_group.items():
                self.assertLessEqual(count, 2, f"smoke group {group} exceeded --per-group=2")

    def test_new_case_cli_builds_depth_graders(self):
        with tempfile.TemporaryDirectory() as tmp:
            plugin = Path(tmp)
            for s in ("build", "evals", "grill"):
                (plugin / "skills" / s).mkdir(parents=True)
                (plugin / "skills" / s / "SKILL.md").write_text(f"---\nname: {s}\ndescription: {s}\n---\n")

            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS / "new_case.py"),
                    "cf-rollback",
                    "build",
                    "roll back our Cloudflare Worker and rotate its secret",
                    "--plugin",
                    str(plugin),
                    "--reads",
                    "references/platforms.md",
                    "--skips",
                    "references/containers.md",
                    "--smoke",
                    "--tag",
                    "custom",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            case = Path(proc.stdout.strip())
            self.assertTrue(case.is_dir())
            pfields, pbody = parse_frontmatter((case / "prompt.md").read_text())
            self.assertEqual(pfields["max_turns"], "6")
            self.assertIn("depth", pfields["tags"])
            self.assertIn("smoke", pfields["tags"])
            self.assertIn("custom", pfields["tags"])
            self.assertIn("Cloudflare Worker", pbody)

            reads_fields, _ = parse_frontmatter((case / "graders/reads-platforms.md").read_text())
            reads_pat = extract_quoted(reads_fields["input_match"])
            self.assertRegex('{"file_path": "/p/skills/build/references/platforms.md"}', reads_pat)
            self.assertNotRegex('{"file_path": "/p/skills/build/references/platformsXmd"}', reads_pat)

            skips_fields, _ = parse_frontmatter((case / "graders/skips-containers.md").read_text())
            self.assertEqual(skips_fields["max"], "0")


class TestHillclimbVision(unittest.TestCase):
    @staticmethod
    def _case(name, runs):
        return {
            "name": name,
            "promptMarkdown": f"---\nname: {name}\n---\nprompt for {name}\n",
            "arms": {
                "with": [
                    {"graders": [{"name": g, "passed": ok} for g, ok in r.items()]}
                    for r in runs
                ]
            },
        }

    def test_climb_keeps_real_hold_gain_and_reverts_overfit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for s in ("build", "evals"):
                (root / "skills" / s).mkdir(parents=True)
                (root / "skills" / s / "SKILL.md").write_text(
                    f"---\nname: {s}\ndescription: initial {s} description\n---\n# {s}\n"
                )

            eval_outputs = {
                # Iter 0: build misses on train & hold; evals passes.
                0: {
                    "costUsd": 2.0,
                    "cases": [
                        self._case("train-build-a", [{"fires-build": False, "silent-evals": True}, {"fires-build": True, "silent-evals": True}]),
                        self._case("train-evals-b", [{"fires-evals": True, "silent-build": True}, {"fires-evals": False, "silent-build": True}]),
                        self._case("hold-build-c", [{"fires-build": False, "silent-evals": True}, {"fires-build": True, "silent-evals": True}]),
                        self._case("hold-evals-d", [{"fires-evals": True, "silent-build": True}, {"fires-evals": True, "silent-build": True}]),
                    ],
                },
                # Iter 1: build fixed on train & hold (hold trigger 75%->100%, clean stays 100%) -> KEPT
                1: {
                    "costUsd": 2.0,
                    "cases": [
                        self._case("train-build-a", [{"fires-build": True, "silent-evals": True}, {"fires-build": True, "silent-evals": True}]),
                        self._case("train-evals-b", [{"fires-evals": False, "silent-build": True}, {"fires-evals": True, "silent-build": True}]),
                        self._case("hold-build-c", [{"fires-build": True, "silent-evals": True}, {"fires-build": True, "silent-evals": True}]),
                        self._case("hold-evals-d", [{"fires-evals": True, "silent-build": True}, {"fires-evals": True, "silent-build": True}]),
                    ],
                },
                # Iter 2: evals overfits train (100%) but causes false fire on hold -> REJECTED & REVERTED
                2: {
                    "costUsd": 2.0,
                    "cases": [
                        self._case("train-build-a", [{"fires-build": True, "silent-evals": True}, {"fires-build": True, "silent-evals": True}]),
                        self._case("train-evals-b", [{"fires-evals": True, "silent-build": True}, {"fires-evals": True, "silent-build": True}]),
                        self._case("hold-build-c", [{"fires-build": True, "silent-evals": False}, {"fires-build": True, "silent-evals": False}]),
                        self._case("hold-evals-d", [{"fires-evals": True, "silent-build": True}, {"fires-evals": True, "silent-build": True}]),
                    ],
                },
            }

            proposals = [
                ({"build": "improved build description", "evals": "improved evals description"}, 0.25),
                ({"evals": "overfit evals description"}, 0.25),
            ]
            seen_iters = []

            def fake_eval(i, _budget):
                seen_iters.append(i)
                return eval_outputs[i]

            def fake_propose(_descs, _fails, _failing, _model):
                return proposals.pop(0)

            climb(root, cap=20.0, iters=5, model="test", run_eval=fake_eval, propose_fn=fake_propose)

            self.assertEqual(seen_iters, [0, 1, 2])
            self.assertIn("description: improved build description", (root / "skills/build/SKILL.md").read_text())
            self.assertIn("description: improved evals description", (root / "skills/evals/SKILL.md").read_text())

    def test_climb_stops_before_cap_and_rejects_partial(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "skills/build").mkdir(parents=True)
            (root / "skills/build/SKILL.md").write_text("---\nname: build\ndescription: orig\n---\n")

            # Cap = 5.0, baseline costs 3.0 -> next pass estimated at 3.0 would cross 5.0 -> stops without iter 1.
            called = []

            def cap_eval(i, _budget):
                called.append(i)
                return {
                    "costUsd": 3.0,
                    "cases": [
                        self._case("train-build-a", [{"fires-build": False}]),
                        self._case("hold-build-b", [{"fires-build": False}]),
                    ],
                }

            climb(root, cap=5.0, iters=3, model="test", run_eval=cap_eval, propose_fn=lambda *_: ({"build": "new"}, 0.1))
            self.assertEqual(called, [0])
            self.assertIn("description: orig", (root / "skills/build/SKILL.md").read_text())

            # Partial iter 1 must be rejected & reverted even when scores improved.
            def partial_eval(i, _budget):
                if i == 0:
                    return {
                        "costUsd": 1.0,
                        "cases": [
                            self._case("train-build-a", [{"fires-build": False}]),
                            self._case("hold-build-b", [{"fires-build": False}]),
                        ],
                    }
                return {
                    "costUsd": 1.0,
                    "partial": True,
                    "cases": [
                        self._case("train-build-a", [{"fires-build": True}]),
                        self._case("hold-build-b", [{"fires-build": True}]),
                    ],
                }

            climb(root, cap=20.0, iters=3, model="test", run_eval=partial_eval, propose_fn=lambda *_: ({"build": "new"}, 0.1))
            self.assertIn("description: orig", (root / "skills/build/SKILL.md").read_text())

    def test_report_cli_enforces_exact_verdict_gates(self):
        def make_result(hold_hits, hold_total, hold_clean, depth_ok=True, partial=False):
            hold_runs = []
            for idx in range(hold_total):
                graders = {
                    "fires-build": idx < hold_hits,
                    "silent-evals": idx < hold_clean,
                }
                if idx == 0:
                    graders["reads-platforms"] = depth_ok
                hold_runs.append(graders)
            cases = [self._case("train-build-t", [{"fires-build": True, "silent-evals": True}])]
            if hold_total > 0:
                cases.append(self._case("hold-build-h", hold_runs))
            res = {"costUsd": 1.23, "cases": cases}
            if partial:
                res["partial"] = True
            return res

        scenarios = [
            ("pass_all_gates", make_result(19, 20, 20, depth_ok=True), 0, "VERDICT PASS"),
            ("fail_trigger_below_90", make_result(17, 20, 20, depth_ok=True), 1, "VERDICT FAIL"),
            ("fail_clean_below_95", make_result(20, 20, 18, depth_ok=True), 1, "VERDICT FAIL"),
            ("fail_depth_grader", make_result(20, 20, 20, depth_ok=False), 1, "VERDICT FAIL"),
            ("fail_empty_hold", make_result(0, 0, 0, depth_ok=True), 1, "VERDICT FAIL"),
            ("fail_partial", make_result(20, 20, 20, depth_ok=True, partial=True), 1, "VERDICT FAIL"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            for label, payload, want_rc, want_verdict in scenarios:
                p = Path(tmp) / f"{label}.json"
                p.write_text(json.dumps(payload))
                proc = subprocess.run(
                    [sys.executable, str(SCRIPTS / "climb.py"), "report", str(p)],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(proc.returncode, want_rc, f"{label}: {proc.stdout}\n{proc.stderr}")
                self.assertIn(want_verdict, proc.stdout, f"{label}: {proc.stdout}")


class TestBundledEvalsVision(unittest.TestCase):
    def test_bundled_eval_suite_is_valid_leak_free_confusion_matrix(self):
        skills = skills_of(REPO)
        evals_dir = REPO / "evals"
        cases = sorted(
            p for p in evals_dir.iterdir()
            if p.is_dir() and (p / "prompt.md").is_file()
        )
        self.assertGreaterEqual(len(cases), 12, "eval suite shrank below baseline")

        splits_seen = set()
        expects_seen = set()

        for case in cases:
            parts = case.name.split("-", 2)
            self.assertEqual(len(parts), 3, f"bad eval case dir name: {case.name}")
            sp, exp, slug = parts
            self.assertEqual(sp, split_for(slug), f"{case.name} split disagrees with split_for({slug!r})")
            self.assertIn(exp, [*skills, "none"])
            splits_seen.add(sp)
            expects_seen.add(exp)

            p_text = (case / "prompt.md").read_text()
            p_fields, p_body = parse_frontmatter(p_text)
            self.assertEqual(p_fields.get("name"), case.name)
            self.assertIn(sp, p_fields.get("tags", ""))
            self.assertIn(f"expect-{exp}", p_fields.get("tags", ""))
            self.assertTrue(p_body.strip(), f"empty prompt in {case.name}")

            # Privacy/leak guard across every shipped eval prompt
            for pat_name, rx in (("email", EMAIL), ("secret", SECRET), ("assigned", ASSIGNED), ("home", HOME)):
                self.assertIsNone(rx.search(p_body), f"{pat_name} leaked in {case.name}/prompt.md")

            graders_dir = case / "graders"
            grader_files = {p.name: p for p in graders_dir.glob("*.md")}
            for s in skills:
                want = f"{'fires' if s == exp else 'silent'}-{s}.md"
                self.assertIn(want, grader_files, f"{case.name} missing grader {want}")
                g_fields, _ = parse_frontmatter(grader_files[want].read_text())
                self.assertEqual(g_fields.get("tool"), "Skill")
                pat = extract_quoted(g_fields["input_match"])
                self.assertNotIn(r"\-", pat, f"{case.name}/{want} has JS /u-breaking \\-")
                re.compile(pat)
                self.assertRegex(f'{{"skill": "dev-skills:{s}"}}', pat)
                self.assertRegex(f'{{"skill": "{s}"}}', pat)
                for other in skills:
                    if other != s:
                        self.assertNotRegex(f'{{"skill": "dev-skills:{other}"}}', pat)
                if s != exp:
                    self.assertEqual(g_fields.get("min"), "0")
                    self.assertEqual(g_fields.get("max"), "0")

            # Depth graders must point to real reference files inside skills/<exp>/
            for gname, gpath in grader_files.items():
                if gname.startswith(("reads-", "skips-")):
                    self.assertNotEqual(exp, "none", f"depth grader {gname} on none case {case.name}")
                    g_fields, _ = parse_frontmatter(gpath.read_text())
                    self.assertEqual(g_fields.get("tool"), "Read")
                    pat = extract_quoted(g_fields["input_match"])
                    compiled = re.compile(pat)
                    refs = [f"references/{p.name}" for p in (REPO / "skills" / exp / "references").glob("*.md")]
                    self.assertTrue(
                        any(compiled.search(r) for r in refs),
                        f"{case.name}/{gname} regex {pat!r} matches no reference in {refs}",
                    )

        self.assertEqual(splits_seen, {"train", "hold"})
        self.assertEqual(expects_seen, {*skills, "none"})


if __name__ == "__main__":
    unittest.main()
