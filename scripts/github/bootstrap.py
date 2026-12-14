#!/usr/bin/env python3
"""
Bootstrap the FieldForce GitHub repository.

Creates labels, milestones and the full Epic -> Feature -> Task backlog
(as linked sub-issues) from backlog.json, and optionally protects `main`.

Requirements: Python 3.9+, GitHub CLI (`gh`) logged in with repo + project scope.
    gh auth login

Usage (from the repo root):
    python scripts/github/bootstrap.py --repo ORG/fieldforce --dry-run   # preview only
    python scripts/github/bootstrap.py --repo ORG/fieldforce             # labels, milestones, issues
    python scripts/github/bootstrap.py --repo ORG/fieldforce --protect   # + branch protection on main

Safe to re-run: existing labels are updated, existing milestones and issues
(matched by exact title) are reused, not duplicated.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent

LABELS = {
    # type
    "type:epic": ("5319e7", "Large body of work, parent of features"),
    "type:feature": ("1d76db", "User-visible capability, parent of tasks"),
    "type:task": ("0e8a16", "One PR worth of work"),
    "type:bug": ("d73a4a", "Something is broken"),
    "type:test": ("c2e0c6", "Tests only"),
    "type:security": ("b60205", "Security hardening"),
    "type:beyond-brief": ("fbca04", "Thinking beyond the brief (high-mark area)"),
    # area
    "area:backend": ("0052cc", "FastAPI routes, services, repositories"),
    "area:frontend": ("1abc9c", "Angular planner/web UI"),
    "area:mobile": ("17a2b8", "Field (phone) screens"),
    "area:db": ("5a3e1b", "Schema, migrations, seed data"),
    "area:devops": ("6f42c1", "CI, Docker, GitHub, demo infra"),
    "area:docs": ("0075ca", "Documentation and diagrams"),
    # priority
    "priority:high": ("b60205", "Must be done for the milestone"),
    "priority:medium": ("fb8c00", "Should be done"),
    "priority:low": ("c5def5", "Only if time is left"),
    # status
    "status:blocked": ("000000", "Waiting on something - say what in a comment"),
    "status:needs-review": ("e99695", "PR open, waiting for review"),
    "good first issue": ("7057ff", "Small and well-defined"),
}

MILESTONES = {
    "M0 Foundations": ("2026-12-14T23:59:00Z", "Docs agreed, repo + board ready, walking skeleton running in Docker"),
    "M1 Core": ("2026-12-17T23:59:00Z", "All P0 flows work end to end"),
    "M2 Beyond the brief & Polish": ("2026-12-19T23:59:00Z", "Offline, privacy, concurrency, UX states, tests, phone demo tested"),
    "M3 Release": ("2026-12-20T23:59:00Z", "Docs final, README verified on clean machine, v1.0.0 tagged, demo rehearsed"),
}

# Names of the CI jobs in .github/workflows/ci.yml that must pass before merge.
REQUIRED_CHECKS = ["backend", "frontend"]


class GH:
    def __init__(self, repo: str, dry_run: bool):
        self.repo = repo
        self.dry = dry_run
        self._fake_id = 10_000

    def api(self, method: str, path: str, body: dict | None = None, ok_codes=()) -> dict | list | None:
        if self.dry and method != "GET":
            self._fake_id += 1
            print(f"  [dry-run] {method} {path} {json.dumps(body)[:110] if body else ''}")
            return {"id": self._fake_id, "number": self._fake_id, "title": (body or {}).get("title")}
        cmd = ["gh", "api", "-X", method, path, "-H", "Accept: application/vnd.github+json"]
        if method == "GET":
            cmd.append("--paginate")
        if body is not None:
            cmd += ["--input", "-"]
        res = subprocess.run(cmd, input=json.dumps(body) if body is not None else None,
                             capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"{method} {path} failed:\n{res.stderr.strip() or res.stdout.strip()}")
        out = res.stdout.strip()
        if not out:
            return None
        if method == "GET" and out.startswith("[") and "][" in out:
            # --paginate concatenates JSON arrays
            out = "[" + out.replace("][", ",")[1:]
        return json.loads(out)


def load_team() -> dict[str, str]:
    path = HERE / "team.json"
    team = json.loads(path.read_text(encoding="utf-8"))
    return {k: v["github"] for k, v in team["members"].items()
            if v.get("github") and not v["github"].startswith("<")}


def ensure_labels(gh: GH) -> None:
    print("Labels")
    existing = {l["name"] for l in (gh.api("GET", f"repos/{gh.repo}/labels?per_page=100") or [])}
    for name, (color, desc) in LABELS.items():
        body = {"name": name, "color": color, "description": desc}
        if name in existing:
            gh.api("PATCH", f"repos/{gh.repo}/labels/{quote(name, safe='')}",
                   {"new_name": name, "color": color, "description": desc})
        else:
            gh.api("POST", f"repos/{gh.repo}/labels", body)
        print(f"  ✓ {name}")


def ensure_milestones(gh: GH) -> dict[str, int]:
    print("Milestones")
    existing = {m["title"]: m["number"]
                for m in (gh.api("GET", f"repos/{gh.repo}/milestones?state=all&per_page=100") or [])}
    result = {}
    for title, (due, desc) in MILESTONES.items():
        if title in existing:
            result[title] = existing[title]
        else:
            m = gh.api("POST", f"repos/{gh.repo}/milestones",
                       {"title": title, "due_on": due, "description": desc})
            result[title] = m["number"]
        print(f"  ✓ {title}")
    return result


class IssueMaker:
    def __init__(self, gh: GH, milestones: dict[str, int], team: dict[str, str]):
        self.gh = gh
        self.milestones = milestones
        self.team = team
        self.types_supported = True
        issues = gh.api("GET", f"repos/{gh.repo}/issues?state=all&per_page=100") or []
        self.existing = {i["title"]: i for i in issues if "pull_request" not in i}

    def create(self, title: str, body: str, labels: list[str], milestone: str,
               owner_key: str | None, issue_type: str) -> dict:
        if title in self.existing:
            print(f"  = exists  #{self.existing[title]['number']} {title}")
            return self.existing[title]
        payload = {
            "title": title,
            "body": body,
            "labels": sorted(set(labels)),
            "milestone": self.milestones.get(milestone),
        }
        if owner_key and owner_key in self.team:
            payload["assignees"] = [self.team[owner_key]]
        if self.types_supported:
            payload["type"] = issue_type
        try:
            issue = self.gh.api("POST", f"repos/{self.gh.repo}/issues", payload)
        except RuntimeError as err:
            if "type" in payload and ("type" in str(err).lower() or "422" in str(err)):
                print("  ! Issue types not available (personal repo or types not configured) - using labels only")
                self.types_supported = False
                payload.pop("type")
                issue = self.gh.api("POST", f"repos/{self.gh.repo}/issues", payload)
            else:
                raise
        print(f"  + #{issue['number']} {title}")
        self.existing[title] = issue
        return issue

    def link(self, parent: dict, child: dict) -> None:
        try:
            self.gh.api("POST", f"repos/{self.gh.repo}/issues/{parent['number']}/sub_issues",
                        {"sub_issue_id": child["id"]})
        except RuntimeError as err:
            if "already" in str(err).lower() or "duplicate" in str(err).lower():
                return
            print(f"  ! could not link #{child['number']} under #{parent['number']}: {str(err).splitlines()[-1]}")


def task_body(task: dict, feature_title: str, epic: dict) -> str:
    ac = "\n".join(f"- [ ] {c}" for c in task.get("ac", []))
    return (
        f"**Epic:** {epic['key']} {epic['title']}  \n**Feature:** {feature_title}\n\n"
        f"### Acceptance criteria\n{ac or '- [ ] _to be written by the owner_'}\n\n"
        "### Subtasks\n- [ ] _break down here before starting_\n\n"
        "### Definition of Done\nSee [CONTRIBUTING.md](../blob/main/CONTRIBUTING.md#3-definition-of-done)."
    )


def build_backlog(gh: GH, milestones: dict[str, int], team: dict[str, str]) -> None:
    print("Issues")
    backlog = json.loads((HERE / "backlog.json").read_text(encoding="utf-8"))
    maker = IssueMaker(gh, milestones, team)
    for epic in backlog["epics"]:
        epic_issue = maker.create(
            title=f"[Epic] {epic['key']} {epic['title']}",
            body=f"{epic['description']}\n\n**Owner:** {epic['owner']}\n\nFeatures and tasks are linked as sub-issues below.",
            labels=["type:epic", *epic["labels"]],
            milestone=epic["milestone"], owner_key=epic["owner"], issue_type="Epic",
        )
        for feature in epic["features"]:
            f_issue = maker.create(
                title=f"[Feature] {feature['title']}",
                body=f"Part of {epic['key']} {epic['title']}.\n\nTasks are linked as sub-issues below.",
                labels=["type:feature", *epic["labels"]],
                milestone=feature.get("milestone", epic["milestone"]),
                owner_key=feature.get("owner", epic["owner"]), issue_type="Feature",
            )
            maker.link(epic_issue, f_issue)
            for task in feature["tasks"]:
                labels = ["type:task", *task.get("labels", [])]
                if not any(l.startswith("priority:") for l in labels):
                    labels.append("priority:medium")
                t_issue = maker.create(
                    title=task["title"],
                    body=task_body(task, feature["title"], epic),
                    labels=labels,
                    milestone=task.get("milestone", feature.get("milestone", epic["milestone"])),
                    owner_key=task.get("owner", feature.get("owner", epic["owner"])),
                    issue_type="Task",
                )
                maker.link(f_issue, t_issue)


def protect_main(gh: GH) -> None:
    print("Branch protection on main")
    gh.api("PUT", f"repos/{gh.repo}/branches/main/protection", {
        "required_status_checks": {"strict": True, "contexts": REQUIRED_CHECKS},
        "enforce_admins": False,
        "required_pull_request_reviews": {
            "required_approving_review_count": 0,
            "dismiss_stale_reviews": True,
            "require_code_owner_reviews": False,
        },
        "restrictions": None,
        "required_linear_history": True,
        "allow_force_pushes": False,
        "allow_deletions": False,
        "required_conversation_resolution": True,
    })
    gh.api("PATCH", f"repos/{gh.repo}", {
        "allow_squash_merge": True, "allow_merge_commit": False, "allow_rebase_merge": False,
        "delete_branch_on_merge": True,
        "squash_merge_commit_title": "PR_TITLE", "squash_merge_commit_message": "PR_BODY",
    })
    print("  ✓ main protected, squash-merge only, branches auto-deleted")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repo", required=True, help="OWNER/REPO, e.g. fieldforce-team/fieldforce")
    p.add_argument("--dry-run", action="store_true", help="print what would be created")
    p.add_argument("--protect", action="store_true", help="also protect main (needs main pushed and CI run once)")
    p.add_argument("--only-protect", action="store_true", help="only apply branch protection")
    args = p.parse_args()

    gh = GH(args.repo, args.dry_run)
    try:
        if not args.only_protect:
            team = load_team()
            if len(team) < 5:
                print(f"Note: {5 - len(team)} member(s) in team.json have no GitHub username yet - their issues stay unassigned.")
            ensure_labels(gh)
            ms = ensure_milestones(gh)
            build_backlog(gh, ms, team)
        if args.protect or args.only_protect:
            protect_main(gh)
    except RuntimeError as err:
        print(f"\nERROR: {err}", file=sys.stderr)
        return 1
    print("\nDone.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
