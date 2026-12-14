# Which branch each deploy path reads

> **Rule, before you touch anything: no edits to `android-app/**` on `build`, ever.** The Android CI
> builds from `main` only. `build`'s copy of the app is 39 files behind and was last touched on
> 13 Dec 05:24, so a change written there goes into a dead copy that the app will never build. If the
> Android app needs a change, it is made on `main`, in the same commit series that starts the build.

Measured 14 Dec 2026, with `main` at `61ebd07` and `build` at `fabc6b9`.

## The answers

| Path | Reads | How it is proved |
|---|---|---|
| **Site** (mye-med.pages.dev) | `build` | The site is not built by CI at all. It is uploaded with `wrangler pages deploy` from the local deploy tree, so the branch that matters is the one the tree is committed to: `build`. No GitHub workflow deploys the site. |
| **Android** (APK, android.yml) | **`main`** | `.github/workflows/android.yml` exists only on `main` (`build` carries just `win-build.yml`). Its trigger is `on: push: branches: [main]`, filtered to `paths: android-app/**` and the workflow file itself. The most recent Android commit on `main` is `921c2f9` "9.0.89: the app's own lime on the gate…", 13 Dec 19:20 +0200. |
| **Windows** (MSIX + NSIS) | `build` | `.github/workflows/win-build.yml` on both branches: `on: push: branches: [build]` plus `workflow_dispatch`. The panel's build button writes `desktop/ci/build-request.json` on `build` and that push starts the run. Results are committed to `desktop/ci/last-run.json`. |

So the two branches are two lanes, not a stale copy of one:

- **`main`** is the Android lane. App code, `android-app/**`, the android workflow.
- **`build`** is the site and tooling lane, and it is also what the Windows build reads.

## The divergence, measured

`git rev-list --left-right --count main...build` = **165 on `main` only / 214 on `build` only**.

- The 165 commits on `main` that are not on `build` are mostly the Android line: 9.0.87 through 9.0.89, the gate work, the first-run off-device proof, plus `docs-gate.yml` and `index-check.yml`.
- The 214 commits on `build` that are not on `main` are the site, index and deploy tooling: the window list and its tools, the index classification, the pack manifest repair, the type-size audit, and tonight's deploy docs.
- `android-app/**` differs between the two in 39 files. `build` last touched it on 13 Dec 05:24 (`9e076b9`), before `main`'s 19:20 Android commit, so `build`'s copy of the app is the older one.

## How the repo works, decided 14 Dec 2026

The question is answered and closed. These are not options to weigh again:

1. **`main` is the Android lane. `build` is the site, Windows and tooling lane.** Neither is a stale
   copy of the other, and no merge is attempted between them.
2. **No edits to `android-app/**` on `build`, ever** - see the rule at the top.
3. **Anything needed on both sides goes to both, deliberately, and the commit message says so.** That
   duplication is the price of the split, and it is cheaper than a merge nobody can do safely.
4. **Nothing is discarded from either branch without a copy proved to exist.** `main`'s 165 main-only
   commits stay where they are.

## What this means for the merge

A merge of `build` into `main` was attempted and **aborted** on 14 Dec. It produced add/add conflicts
across `tools/`, the Android sources and the CI files, which is what two independently written copies of
the same files do. Nothing was force-pushed; `main` was left at `61ebd07`.

Consequences, stated plainly:

1. **Nothing on `build` is reaching the Android app.** Correct: those commits are the site, index and
   deploy tooling, which the app does not build. It would only be a problem if a change under
   `android-app/**` were made on `build` and expected to ship - which rule 2 now forbids.
2. **Nothing on `main` is reaching the site.** Also correct: the site tree is deployed from the working
   copy, and `main` carries no site content of its own beyond the app.
3. The five `build`-only android commits (`a13ff1f`, `75528a8`, `62de522`, `0c7b590`, `9e076b9`) are CI
   and packaging work. The features they describe - the drama sync check, publishing on `android-v` tags
   only, the RSA-3072 manifest verification - are present on `main` too, reached by `main`'s own commits.
