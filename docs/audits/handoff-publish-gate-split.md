# Handoff: make the gates stage read-only and fit one call

State at handover, 15 Dec 2026 ~15:25 EET. Nothing is half-applied: every commit below is
complete and the tree is production-identical.

## What is already done

- `082e288` the merge is its own stage (`publish.sh --stage merge` -> `pages_deploy.sh --merge-only`);
  the gates run with `MYE_NO_MERGE=1`. Proved read-only for the part of the stage that ran:
  two consecutive gates runs changed 0 files under the mirror.
- `082e288` `check_served.py`: a Range answer of 206 is a successful measurement, not a refusal
  (peds ch4 p3 was refused for the shape of its reply).
- `082e288` `merge_lessons.py` writes `merged_rebuilt` into a rebuilt pack's manifest.
- `20b4748` `docs/audits/known-issues.json` + `check_new_parts.py --known`: a tracked defect is
  printed every run as `KNOWN (tracked, not blocking): ... [todo-...]` and does not block.
  pgcard ch1 p13 is the only entry (todo-01M9WX1BYBJ1PXBQC179SAXTR0).

## What is left, in order

1. **Move `gen_dl_map.py` into the merge stage.** It writes `data/dl-map.json`, so the gates
   stage still writes even with the merge out. Once it moves, the gates suite is genuinely
   read-only. If a second writer turns up behind it, stop and report rather than moving it too.

2. **Split the gates invocation.** publish.sh's own checks and `pages_deploy.sh --gates-only`
   are two complementary suites (18 checks, no script in both - measured, do not re-derive).
   Together they run ~140 s against a 118 s call ceiling, and detached processes are killed
   when the call returns, so they cannot be backgrounded. Run them as two recorded halves and
   write the completion record only when both markers exist and are newer than the tree's
   newest file.

3. **Prove it.** Two full passes: 0 files changed under `/tmp/msk22`, the three KNOWN lines
   printed, the catalogue guard green, and from outside `/paid-packs/msk-ch1-p1.zip` 401,
   `/packs/index/msk.json` 302 to `/dl/_blocked`, `/pf/anat/ch1/p1/ar` 200.

## Waiting behind it

`/packs/index/*` is staged in `/tmp/msk22/_routes.json` exclude and unshipped. It is the
Workers-quota change: it takes the index files off the Function's route so they cache at the
edge. Its safety was proved with two throwaway preview deployments: with `/paid-packs/*`
removed from the route include (Function absent for that path) the static layer answers
302 to `/dl/_blocked`, and the control deployment without `_redirects` serves the same dummy
file 200. Revert: delete that one exclude entry and redeploy.

## Do not

- Do not record a gates pass by hand.
- Do not publish pgcard ch1 p13's rebuild: it removes twelve pages of unverified draft lessons
  and needs the owner's word (the endoscopy paragraph in a catheter-ablation block is the
  reason it is not cosmetic). The rebuild is preserved at
  `docs/audits/pgcard-ch1-p13-rebuilt-2026-12-15.pdf`, sha aaae630525026c9aa49d0dd4a5418a98ddd79ece0b4cb379bad595c68edaa9b9.
- Do not delete the hashed duplicate pack zips (`docs/audits/duplicate-packs-2026-12-15.md`):
  119 files, 97.3 MiB, and a deletion the owner decides.
