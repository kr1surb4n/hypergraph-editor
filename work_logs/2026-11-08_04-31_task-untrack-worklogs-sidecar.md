# Work Log — Task: Stop tracking the work_logs canvas autosave (2026-11-08)

Follow-up to the project-state review, step 2.

## What was asked

"Do" — the review's step 2: decide on the tracked `work_logs/.canvas/canvas.json`
runtime sidecar that kept showing as modified from debug runs.

## What was done

- Chose gitignore autosave: the sidecar is regenerated on every debug run, so
  tracking it only creates working-tree noise; the local file stays untouched.
- Matched the existing precedent in `.gitignore` (`/.canvas/` for the repo
  root's runtime sidecar, fixture sidecars deliberately stay tracked).
- `.gitignore`: new commented entry `/work_logs/.canvas/`.
- `git rm -r --cached work_logs/.canvas/` so the tree stops tracking it.

## Verification

- `git status` clean after the commit (the sidecar no longer appears as modified).
- `./tasks.sh test` → gate unaffected (only `.gitignore` + index change), suite still 122 passed.

## Commits

- (this commit) chore: stop tracking the work_logs canvas autosave
