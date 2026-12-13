#!/usr/bin/env python3
"""
Fill in the repo's placeholders in one go, after you know the org name and
everyone's GitHub username (in scripts/github/team.json).

    python scripts/github/personalize.py --org fieldforce-team            # preview
    python scripts/github/personalize.py --org fieldforce-team --write    # apply

Replaces: ORG / <org> in README, docs and issue-template config, and the
@Mx-username placeholders in .github/CODEOWNERS.
"""
import argparse, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FILES = ["README.md", ".github/ISSUE_TEMPLATE/config.yml", "docs/project-management.md",
         "docs/deployment-runbook.md", "docs/lead-setup-guide.md"]

def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--org", required=True)
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}", a.org):
        print("invalid org name"); return 1
    team = json.loads((ROOT / "scripts/github/team.json").read_text())["members"]
    users = {k: v["github"] for k, v in team.items()}
    missing = [k for k, u in users.items() if not u or u.startswith("<")]
    if missing:
        print(f"Fill GitHub usernames in team.json first: {', '.join(missing)}"); return 1
    changes = {}
    for f in FILES:
        path = ROOT / f
        s = path.read_text()
        n = re.sub(r"github\.com/ORG/", f"github.com/{a.org}/", s)
        n = n.replace("--repo ORG/", f"--repo {a.org}/").replace("<org>/fieldforce", f"{a.org}/fieldforce")
        if n != s: changes[path] = n
    co = ROOT / ".github/CODEOWNERS"
    s = co.read_text()
    n = re.sub(r"@(M[1-5])-username", lambda m: "@" + users[m.group(1)], s)
    if n != s: changes[co] = n
    for path in changes: print(("updated " if a.write else "would update ") + str(path.relative_to(ROOT)))
    if a.write:
        for path, text in changes.items(): path.write_text(text)
    else:
        print("\nPreview only. Run again with --write to apply.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
