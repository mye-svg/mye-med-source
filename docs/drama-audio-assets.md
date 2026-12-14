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

## Not done yet, and why

The manifest edit (duration 2452 -> 608, 2780 -> 545, 2809 -> 570, and the three audioUrls moved to the
-192k names) is **not applied**. The live manifest (version 43, identical to the tree copy) shows these
three series live with the long recordings and with **no `comingSoon` on any episode** - the flag exists
only at series level, on 29 other series. Whether tonight's ten-minute files replace the long ones or sit
beside them is the owner's decision and was asked of him directly on 14 Dec.

Playback proof through `/gha` is also outstanding: the Function is down on quota, so the check that a
student can actually hear the file comes after the window.
