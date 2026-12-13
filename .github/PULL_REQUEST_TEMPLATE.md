## What & why
<!-- One or two sentences. PR title must be a Conventional Commit, e.g. "feat(jobs): enforce state machine" -->

Closes #

## How to test
1.
2.

## Screenshots / recording (UI changes — include a 360 px phone view)

## Checklist
- [ ] Builds locally; CI green
- [ ] Tests added/updated for new logic
- [ ] API changed → Swagger comments + `docs/api-contract.md` updated
- [ ] UI → loading / empty / error states, confirm on destructive actions, success message
- [ ] Schema changed → new migration file (old ones untouched)
- [ ] No secrets, debug logs or commented-out code
- [ ] New/changed route: auth + role + CSRF checked, ownership checked for FieldStaff, security test added
- [ ] I can explain every line of this PR in the viva
