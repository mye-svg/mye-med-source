# Where each window file goes (14 Dec)

Verified in /downloads by `tools/deploy/check_window_content.py`: 37 files, 37 measured against the
list, 0 red. This is the placement map, checked against the packs and the notes tree tonight.

## Lessons into packs

| file | pack | member | action |
| --- | --- | --- | --- |
| path-ch1-p1-L1-652f254c.pdf | packs/pat-ch1-p1.zip | Lessons/L01_Pathology_scope_cell_stress_and_the_responses_to_EN.pdf | replace |
| path-ch1-p1-L2-0ae8d996.pdf | packs/pat-ch1-p1.zip | Lessons/L02_Atrophy_and_hypertrophy_EN.pdf | replace |
| clin-ch2-p1-L1-f2a61872.pdf | packs/pgclinicalpathology-ch2-p1.zip | new member, L1 | add |
| clin-ch2-p1-L2-342fb9c5.pdf | same pack | new member, L2 | add |
| clin-ch2-p1-L3-dd9ee0d0.pdf | same pack | new member, L3 | add |
| clin-ch2-p1-L4-253ee695.pdf | same pack | new member, L4 | add |
| clin-ch2-p1-L5-94189528.pdf | same pack | new member, L5 | add |
| clin-ch2-p1-L6-c608a920.pdf | same pack | new member, L6 | add |
| clin-ch3-p1-L1-0c5cc91d.pdf | packs/pgclinicalpathology-ch3-p1.zip | new member, L1 | add |
| clin-ch3-p1-L2-b30d5c4f.pdf | same pack | new member, L2 | add |
| clin-ch3-p1-L3-f61c3df2.pdf | same pack | new member, L3 | add |
| clin-ch3-p1-L4-c6b5cdab.pdf | same pack | new member, L4 | add |
| clin-ch3-p1-L5-bbae31c9.pdf | same pack | new member, L5 | add |
| msk-ch1-p3-L13..L18 | packs/msk-ch1-p3.zip | new members, L13 to L18 | add |
| msk-ch2-p3-L1-26f923c0.pdf, L2-38bc61d3.pdf | packs/msk-ch2-p3.zip | new members, L1 and L2 | add |
| pguro-ch1-p11-L1-64bfe78c.pdf | packs/pguro-ch1-p11.zip | **member L3** | replace: that part holds L3 to L8 for its six rows, and its own lessons.json maps row 1 to Lessons/L3_EN.pdf, so a file called L1 is position 1 |
| pguro-ch1-p11-L2-70c64bb6.pdf | same pack | **member L4** | replace, position 2 |
| pgsurg-ch1-L3-preoperative-assessment-a2549956.pdf | packs/pgsurg-ch1-p11.zip | member numbered 3 | replace |
| pgsurg-ch1-L4-cardiac-pulmonary-risk-e088229f.pdf | same pack | member numbered 4 | replace |
| anat-ch5-p2-L14-5175f106.pdf | packs/anat-ch5-p2.zip | Lessons/Anatomy_Ch5_Part2_L14_EN.pdf | replace |
| anat-ch5-p2-L15-cb4d7f05.pdf | same pack | new member, L15 | add |
| chest-ch5-p3-05-74cf6821.pdf | packs/pgchest-ch5-p3.zip | member numbered 17 | replace, **by position**: that part's members run L13 to L18, so the file named "05" is position 5 = member 17 |
| fami-ch4-p1-L1.pdf | packs/pgfamilymedicine-ch4-p1.zip | new member, L1 | add |

The index row for each of these parts then points at the member: 11 of them are rows the catalogue
currently lists as genuinely missing, so a student gains them; 15 replace a build already held.

## Book chapters and notes into notes/

Rule: a new file beside the old one, the link moves to the new file, nothing is deleted.

| file | replaces the link to | books.json row |
| --- | --- | --- |
| MYE-pat-ch1-Cell-Injury-59cb3f6b.pdf | notes/PAT-ch1-Cell-Injury-and-Cell-Death.pdf | p 189 -> 106 |
| MYE-pat-ch2-Inflammation-and-Repair-1cdc938b.pdf | notes/PAT-ch2-Inflammation-and-Repair.pdf | pages -> 120 |
| MYE-pat-ch6-Medical-Genetics-61316e4c.pdf | notes/MYE-pat-ch6-Medical-Genetics.pdf | pages -> 118 |
| MYE-pat-ch7-Pulmonary-Pathology-43ee4c07.pdf | notes/PAT-ch7-Pulmonary-Pathology.pdf | pages -> 114 |
| MYE-pat-ch8-Gastrointestinal-and-Hepatobiliary-Pathology-39833f00.pdf | notes/PAT-ch8-... | pages -> 102 |
| MYE-pat-ch9-Renal-and-Genitourinary-Pathology-5a762e1a.pdf | notes/PAT-ch9-... | pages -> 101 |
| MYE-pat-ch11-Breast-Pathology-a0d844f5.pdf | notes/PAT-ch11-Breast-Pathology.pdf | pages -> 100 |
| MYE-pat-ch12-Endocrine-Pathology-bd54479a.pdf | notes/PAT-ch12-Endocrine-Pathology.pdf | pages -> 100 |
| MYE-pharm-ch1-v2-1fe11669.pdf | notes/MYE-pharm-ch1-v3.pdf (live) | p 101 -> 102 |
| MYE-pharm-ch2-fa710fcf.pdf | notes/MYE-pharm-ch2-v2.pdf (live) | p 111 -> 111 |
| MYE-pharm-ch3-d94828f5.pdf | notes/MYE-pharm-ch3.pdf (live, 100 pages at 6.9 pt) | p 100 -> 171 |

Each books.json row also carries a size string (`s`) that has to move with the page count.

## What could stop placement

Nothing in the list lacks a destination: every lesson has a pack, every chapter has a live
counterpart. Two places need care rather than repair: the chest file's name does not follow its
pack's numbering (position 5 is member 17), and the pguro L2 is described as unchanged, so its bytes
are compared before anything is written - a no-op write is not worth a new pack hash.
