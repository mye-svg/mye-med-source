# Four workflow edits are pending a workflow-scoped push

Commit 34d42a6 on this branch changes four files under .github/workflows/:

- android.yml
- win-build.yml
- docs-gate.yml
- index-check.yml

The GitHub token in use has no `workflow` scope, so GitHub refuses any push that contains a commit
touching those paths ("refusing to allow a Personal Access Token to create or update workflow").
Reverting them in a later commit does not help: GitHub checks every commit in the push range.

The rest of 34d42a6 (ten code files) is on the remote as branch sec-code-only (acf0474), plus the
coach-wire commit (c204219). Only these four files are missing from the remote.

Their diff is also held outside git as workflow-edits-pending-34d42a6.diff.

Nothing is lost by waiting: Actions cannot run on this account until the billing year resets on
1 January 2027, so these edits have no effect until then. To move them, push this branch with a
token that carries `workflow` scope.
