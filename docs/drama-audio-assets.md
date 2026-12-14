# Drama audio assets uploaded 14 Dec 2026

Release `lesson-videos-drama-v1` on `mye-svg/mye-med` (release id 465791911, 294 assets at the time of
upload). Served to the app through `/gha?t=lesson-videos-drama-v1&f=<name>`, which is a Pages Function.

| Episode | Asset | Size | Duration | Asset id |
|---|---|---|---|---|
| el-vampyre-e1 | el-vampyre-e1-192k.mp3 | 14,585,147 | 607.640 s | 881221772 |
| hagar-el-qamar-e1 | hagar-el-qamar-e1-192k.mp3 | 13,093,033 | 545.480 s | 881221885 |
| el-maraa-el-bayda-e1 | el-maraa-el-bayda-e1-192k.mp3 | 13,679,848 | 569.920 s | 881222033 |

All three verified with ffprobe: 192 kbps, 44.1 kHz, stereo, loudnorm I=-16.1 TP=-1.2 LRA=11.

## Why the -192k names

The plain names are already taken, by **different, longer recordings of the same episode 1s**:

- `el-vampyre-e1.mp3` 29,426,670 bytes (manifest says 2452 s)
- `hagar-el-qamar-e1-96k.mp3` 33,371,055 bytes (2780 s), plus `hagar-el-qamar-e1.mp3` 19,208,685 bytes
- `el-maraa-el-bayda-e1.mp3` 33,713,677 bytes (2809 s)

Uploading under new names keeps the old audio in place, so pointing the manifest at the new files is
reversible and nothing was deleted.

## The owner's decision: uploaded, verified, NOT adopted

Asked and answered on 14 Dec. **The long recordings stay and the manifest does not change.** The live
episodes are 40 to 47 minutes and he does not want a shorter cut beside them.

So the three `-192k` assets sit in the release unused. They are harmless and reversible, and nothing is
deleted - not the new uploads, not the long recordings.

**The rule that follows, for future work:** no drama episode under 40 minutes. The scripts have to be
written at length before anything is recorded, and the three remaining episodes are ten-minute scripts
today. Recording is no longer the bottleneck; writing is.

## Still outstanding

Playback proof through `/gha` for anything in this release: the Function is down on quota, so the check
that a student can actually hear a file comes after the window. That now applies to the live long
recordings, not to the three unused uploads.

## loghz-el-ghorfa, for the record

Live with one real episode of **2,244 s = 37.4 minutes** (`loghz-el-ghorfa-e1.mp3`, 26,935,529 bytes).
That is **under the owner's new 40-minute rule but already shipped**, so it stays exactly as it is. If it
is ever re-recorded it would need to be longer, not merely different.
