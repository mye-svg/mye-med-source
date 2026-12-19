# Shell drift: tracked site tree at HEAD vs the deploy mirror (20 Dec 2026, 00:17 Cairo)

Why this exists: a commit on 18 Dec said a service-worker fix shipped, and the bytes students got did
not contain it. The fix was live for 23 minutes (deployment 7301d914, sha c1438066) and a deploy at
00:26:52 Cairo put the pre-commit bytes back (deployment cbdc14a6, sha ed559a5c). This measures how
much else is in that condition.

Method: compare every tracked file under site/ at HEAD to the same path in /tmp/d_drama, the tree that
was uploaded. The mirror was confirmed equal to what the site serves for /remote-config.json,
/css/codescreen.css, /js/trial.js and /index.html, so it is a valid stand-in on these paths. The
normalization applied to sw.js strips the cache-name constant, because the merge stage stamps it from
index.html plus js/app.js.

  1,203 compared. 1,187 identical. 16 different. 2 tracked files absent from the mirror
  (SHELLS.md and index.live.html, documentation artifacts, neither served).

## A. Committed, not in what is served (2)

| path | what is lost |
|---|---|
| /sw.js | the 'undefined' cache sweep. Live = pre-commit bytes. |
| /functions/media/manifest.js | inline x-content-type-options: nosniff. No visible loss: the middleware sets it on every Function response. |

## B. Served, in no commit (12)

| path | what production has that git does not |
|---|---|
| /_routes.json | "/cns/*" in the Function include list. Verified by effect: /cns/ answers 404 carrying x-mye-functions. |
| /index.html | ghaSrc(), which appends the session token as ?token= to /gha URLs for the horror, TJ and sakina players. |
| /js/app.js | tonight's Arabic label fix and BUILD_VER 9.0.93 (repo: 9.0.89, older labels). |
| /js/trial.js | livePaid(): one Worker call when the static snapshot says free, ten-minute hold, refuse if live says paid. |
| /a.html, /boot.html | codescreen stylesheet plus deferred script; /media/manifest.json instead of /media/manifest. |
| /css/codescreen.css | ten lines of glass styling for the sign-in card (#em-step2 blurred fields). |
| /functions/dl/[[path]].js | map-miss fallback: resolve a superseded chapter name through books.json with -vN stripped, 308 to the current name. |
| /functions/packs/[[path]].js | conditional paid check for per-subject qbank/index/les/video-links JSON, same paidList(env). |
| /functions/verify/[[path]].js | a 3xx means "not this root, try the next", not a hard not-found. |
| /remote-config.json | ts 2026-12-19T11:23:16Z, a _fail block, the apk URL line removed. |
| /data/sakina-videos.json | equals the working tree, differs from HEAD. Uncommitted content, deployed. |

## C. The deploy's own published state (2)

/version.json and /version.json.rsa.sig. Expected to differ; not a loss.

## Unmeasured, not clean

21 of the 27 paths in live-shell.sha256 have no git blob at all: every stylesheet, most of /js/
(vplay, exampanel, rchips, qwhy, map-panel, player-ui, notes-map, lesson-map), all seven vendor fonts,
both favicons. A git-vs-served gate can cover 6 of the 27 shell paths today. /_routes.json cannot be
fetched from outside: Pages answers that path with the 404 page, so it was verified by effect.

Scale, for context and not as a finding: the mirror holds 18,250 files and 17,047 have no tracked
source, dominated by packs 9,403, rd 1,985, practical 1,546, atlas 837, vendor 668.

## What this implies

overlay_shell.sh prevents group A and has no caller. Group B is the opposite failure and is worse for
reproducibility: the deploy tree is the only copy of a working livePaid hook, a /dl alias fallback, a
redirect fix in /verify, a paid-json rule, and a token-in-URL helper for media.
