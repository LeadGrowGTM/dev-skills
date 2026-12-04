#!/usr/bin/env python3
"""Structural and eval-hygiene lint for the dev-skills plugin. Prints WARN/FAIL lines; exit 1 on any FAIL.

Limits:
- plugin.json and marketplace.json agree (name, non-empty version/description, valid source)
- only the listed skills, a one-line description of at most 1536 chars with no ': ' or ' #'
  (YAML would misparse it), a SKILL.md body under 150 lines, every references/ file linked
  from another file in its skill, every file SKILL.md links present, no machine-specific paths,
  and no em dash (U+2014) in skills/ markdown
- evals/ cases (dirs containing prompt.md) match split_for(slug), carry complete confusion-matrix
  graders with JS-/u-safe regexes, valid depth targets, and zero leaked emails/secrets/home paths.
"""
import json
import re
import sys
from pathlib import Path

SKILLS = {"build", "evals", "grill"}
MAX_DESC, MAX_BODY = 1536, 150
LOCAL = re.compile(r"/home/[\w.-]+/|/Users/[^/\s]+/")
CITATION = re.compile(r"<!--.*?-->|\(src: [^)]*\)", re.S)  # provenance may name the author's paths; commands may not
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/evals/scripts"))
from climb import desc_problem  # noqa: E402  one rule for check and climb
from mine import ASSIGNED, EMAIL, HOME, SECRET  # noqa: E402  one leak rule for mine and check
from new_case import split_for  # noqa: E402  one split hash for new_case and check

LINK = re.compile(r"(?<![\w/])((?:references|scripts|assets)/[\w.-]*\w)")
LEAK_PATTERNS = (("email", EMAIL), ("secret", SECRET), ("assigned secret", ASSIGNED), ("home path", HOME))


def frontmatter(text):
    if not text.startswith("---\n") or "\n---\n" not in text[4:]:
        return None, text
    head, body = text[4:].split("\n---\n", 1)
    fields = {}
    for line in head.splitlines():
        key, sep, value = line.partition(": ")
        if sep and not line.startswith(" "):
            fields[key] = value
    return fields, body


def _unquote(val):
    if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
        return val[1:-1]
    return val


def _check_marketplace(root, manifest, fails):
    mpath = root / ".claude-plugin/marketplace.json"
    if not mpath.is_file():
        fails.append("marketplace.json missing")
        return
    try:
        market = json.loads(mpath.read_text())
    except (OSError, ValueError) as e:
        fails.append(f"marketplace.json unreadable: {e}")
        return
    if market.get("name") != manifest.get("name"):
        fails.append(f"marketplace.json name {market.get('name')!r} != plugin.json name {manifest.get('name')!r}")
    if not str(market.get("description", "")).strip():
        fails.append("marketplace.json has no description")
    plugins = [p for p in market.get("plugins", []) if isinstance(p, dict) and p.get("name") == manifest.get("name")]
    if len(plugins) != 1:
        fails.append(f"marketplace.json must list exactly one {manifest.get('name')!r} plugin entry")
        return
    entry = plugins[0]
    if not str(entry.get("description", "")).strip():
        fails.append("marketplace.json plugin entry has no description")
    src = entry.get("source")
    if not src or not (root / src).resolve().is_dir():
        fails.append(f"marketplace.json plugin source {src!r} does not resolve to a directory")


def _check_evals(root, present_skills, fails):
    evals_dir = root / "evals"
    if not evals_dir.is_dir():
        return
    for case in sorted(p for p in evals_dir.iterdir() if p.is_dir() and (p / "prompt.md").is_file()):
        parts = case.name.split("-", 2)
        if len(parts) != 3:
            fails.append(f"evals/{case.name}: directory name must be <split>-<expect>-<slug>")
            continue
        sp, exp, slug = parts
        if sp != split_for(slug):
            fails.append(f"evals/{case.name}: split {sp!r} does not match hash split {split_for(slug)!r}")
        if exp not in (*present_skills, "none"):
            fails.append(f"evals/{case.name}: expect {exp!r} is not a skill or 'none'")
        p_fields, p_body = frontmatter((case / "prompt.md").read_text())
        if p_fields is None:
            fails.append(f"evals/{case.name}: prompt.md has no frontmatter")
            continue
        if p_fields.get("name") != case.name:
            fails.append(f"evals/{case.name}: prompt.md name is {p_fields.get('name')!r}")
        for kind, rx in LEAK_PATTERNS:
            if rx.search(p_body):
                fails.append(f"evals/{case.name}: prompt.md contains leaked {kind}")
        gdir = case / "graders"
        gfiles = {p.name: p for p in gdir.glob("*.md")} if gdir.is_dir() else {}
        for s in present_skills:
            want = f"{'fires' if s == exp else 'silent'}-{s}.md"
            if want not in gfiles:
                fails.append(f"evals/{case.name}: missing confusion-matrix grader {want}")
        for gname, gpath in sorted(gfiles.items()):
            gf, _ = frontmatter(gpath.read_text())
            if gf is None:
                fails.append(f"evals/{case.name}/{gname}: no frontmatter")
                continue
            pat = _unquote(gf.get("input_match", ""))
            if r"\-" in pat:
                fails.append(f"evals/{case.name}/{gname}: input_match contains '\\-' (breaks JS /u regex)")
            try:
                compiled = re.compile(pat)
            except re.error as e:
                fails.append(f"evals/{case.name}/{gname}: invalid regex: {e}")
                continue
            if gname.startswith(("reads-", "skips-")):
                if exp == "none":
                    fails.append(f"evals/{case.name}/{gname}: depth grader on 'none' case")
                else:
                    refs = [f"references/{r.name}" for r in (root / "skills" / exp / "references").glob("*.md")]
                    if not any(compiled.search(r) for r in refs):
                        fails.append(f"evals/{case.name}/{gname}: depth regex {pat!r} matches no file in skills/{exp}/references/")


def check(root):
    root = Path(root)
    fails, warns = [], []
    try:
        manifest = json.loads((root / ".claude-plugin/plugin.json").read_text())
    except (OSError, ValueError) as e:
        return [f"plugin.json unreadable: {e}"], warns
    if manifest.get("name") != "dev-skills":
        fails.append("plugin.json name is not dev-skills")
    if not manifest.get("version"):
        fails.append("plugin.json has no version")
    _check_marketplace(root, manifest, fails)
    skills_dir = root / "skills"
    dirs = sorted(p for p in skills_dir.iterdir() if p.is_dir()) if skills_dir.is_dir() else []
    for missing in sorted(SKILLS - {d.name for d in dirs}):
        warns.append(f"missing skill {missing}")
    present_skills = []
    for d in dirs:
        if d.name not in SKILLS:
            fails.append(f"{d.name}: not one of the listed skills")
            continue
        f = d / "SKILL.md"
        if not f.is_file():
            fails.append(f"{d.name}: no SKILL.md")
            continue
        present_skills.append(d.name)
        text = f.read_text()
        fields, body = frontmatter(text)
        if fields is None:
            fails.append(f"{d.name}: no frontmatter")
            continue
        if fields.get("name") != d.name:
            fails.append(f"{d.name}: name field is {fields.get('name')!r}")
        desc = fields.get("description", "")
        problem = desc_problem(desc)
        if problem:
            fails.append(f"{d.name}: {problem}")
        n = len(body.splitlines())
        if n >= MAX_BODY:
            fails.append(f"{d.name}: SKILL.md body is {n} lines, max {MAX_BODY - 1}")
        docs = {p: p.read_text(errors="ignore") for p in d.rglob("*.md")}
        for ref in sorted((d / "references").glob("*.md")):
            rel = f"references/{ref.name}"
            if not any(rel in t for p, t in docs.items() if p != ref):
                fails.append(f"{d.name}: {rel} is not linked from any other file in the skill")
        for link in sorted(set(LINK.findall(text))):
            if not (d / link).exists():
                fails.append(f"{d.name}: SKILL.md links {link}, which does not exist")
    for p in sorted(skills_dir.rglob("*")) if skills_dir.is_dir() else []:
        if not p.is_file() or "__pycache__" in p.parts:
            continue
        text = p.read_text(errors="ignore")
        if LOCAL.search(CITATION.sub("", text)):
            fails.append(f"{p.relative_to(root)}: machine-specific path")
        if p.suffix == ".md" and "\u2014" in text:
            fails.append(f"{p.relative_to(root)}: em dash (U+2014); use ' - '")
    _check_evals(root, present_skills, fails)
    return fails, warns


def main(argv):
    fails, warns = check(argv[1] if len(argv) > 1 else Path(__file__).resolve().parents[1])
    for w in warns:
        print("WARN", w)
    for f in fails:
        print("FAIL", f)
    print("check: ok" if not fails else f"check: {len(fails)} FAIL")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
