# Lead Setup Guide — from zero to a team-ready repo (≈ 1 hour)

Do these in order. After step 8 every member can work independently.

## 1. Create the organization and repo
1. GitHub → **+** → *New organization* → Free → name e.g. `fieldforce-team`.
2. *Org settings → Planning → Issue types* → add **Epic** (Feature, Task, Bug exist by default).
3. New repo in the org: `fieldforce`, **Public** (handout: open source), no README (we push ours).
4. *Org → People → Invite* the 4 members as **Members**; repo *Settings → Collaborators and teams* → give them **Write**.

## 2. Push this starter pack
```bash
cd fieldforce                 # the unzipped folder
git init -b main
git add .
git commit -m "docs: add project documentation and GitHub workflow"
git remote add origin https://github.com/fieldforce-team/fieldforce.git
git push -u origin main
```

## 3. Fill in placeholders
1. Put each member's GitHub username in `scripts/github/team.json` (members must have **accepted** the invite, or assignment fails).
2. Run `python scripts/github/personalize.py --org <your-org>` to preview, then add `--write`. It fills the org name in the README, docs and issue templates, and the usernames in CODEOWNERS.
3. Commit: `git commit -am "chore: personalize repo for team" && git push`.

## 4. Create labels, milestones and the backlog
```bash
gh auth login                 # choose HTTPS, login with browser
python scripts/github/bootstrap.py --repo fieldforce-team/fieldforce --dry-run
python scripts/github/bootstrap.py --repo fieldforce-team/fieldforce
```
Creates 19 labels, 4 milestones, and 106 issues (7 epics → 25 features → 74 tasks) linked as sub-issues and assigned to owners.

## 5. Create the Project board
1. Org → *Projects* → *New project* → **Board** template → name `FieldForce`.
2. Link it to the repo (*Project settings → Linked repositories*).
3. *Workflows*: enable **Auto-add to project** (filter `is:issue,pr`), **Item closed → Done**, **Pull request merged → Done**.
4. Add columns: *Todo, In progress, In review, Done*. Add fields *Milestone*, *Assignees*, *Labels* to the table view.
5. Bulk-add the existing issues once: in the project, type `#` in the add-item row, or use the repo's *Issues → select all → Projects*.

## 6. Walking skeleton (your E1 tasks)
Scaffold backend + frontend + `docker-compose.yml` so CI has something to build. The CI jobs `backend` and `frontend` need `backend/pyproject.toml` + `backend/uv.lock` and `frontend/package-lock.json` to exist.

## 7. Turn on protection (after CI has run once on main)
```bash
python scripts/github/bootstrap.py --repo fieldforce-team/fieldforce --only-protect
```
Repo *Settings → Code security*: enable **Dependabot alerts**, **secret scanning** and **push protection**.

## 8. Hand-over message to the team
> Repo is ready: <link>. Read `CONTRIBUTING.md` and `docs/README.md` (20 min). Your epic is assigned to you on the board. Install the VS Code extensions it recommends. Start with the highest-priority task in **M1 Core** assigned to you: branch → PR → CI green → squash merge. Stand-up daily at 10:00.
