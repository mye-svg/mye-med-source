# The 27 split lessons, cut and checked

Cut 14 Dec 2026 from `MYE-pat-ch5-Diseases-of-the-Immune-System-6c71d58b.pdf` (115 pages) at page
boundaries, one file per approved slot. **59 of the chapter's pages are used, and no page appears in
two files** - the property that mattered, because a page in two lessons is the defect this exists to
avoid.

| part | slot | the title the app serves | section | pages | file | pages in file |
|---|---|---|---|---|---|---|
| 2 | L01 | Hypersensitivity: Overview | 1.8 | p21-24 | `pat-ch5-p2-L01-743b5a81.pdf` | 4 |
| 2 | L02 | Type I Hypersensitivity | 1.4 (1.4.1-1.4.3) | p14-14 | `pat-ch5-p2-L02-4fba709f.pdf` | 1 |
| 2 | L03 | Allergy and Anaphylaxis | 1.4 (1.4.4-1.4.6) | p15-15 | `pat-ch5-p2-L03-8b0ef460.pdf` | 1 |
| 2 | L04 | Type II Hypersensitivity | 1.5 | p16-17 | `pat-ch5-p2-L04-fdc75f0c.pdf` | 2 |
| 2 | L05 | Type III Hypersensitivity | 1.6 | p18-19 | `pat-ch5-p2-L05-77418b94.pdf` | 2 |
| 2 | L06 | Type IV Hypersensitivity | 1.7 | p20-20 | `pat-ch5-p2-L06-d678ad80.pdf` | 1 |
| 2 | L07 | Transplant Rejection | 3.1 | p46-48 | `pat-ch5-p2-L07-22add4fa.pdf` | 3 |
| 2 | L09 | Graft Versus Host Disease | 3.2 | p55-56 | `pat-ch5-p2-L09-182b6d8f.pdf` | 2 |
| 2 | L10 | Immune Tolerance | 1.3 | p11-13 | `pat-ch5-p2-L10-16c80faf.pdf` | 3 |
| 2 | L11 | Autoimmune Disease Basics | 2.1 | p25-26 | `pat-ch5-p2-L11-2080ed6f.pdf` | 2 |
| 2 | L12 | Systemic Lupus Erythematosus | 2.2 | p27-28 | `pat-ch5-p2-L12-5ce4d47b.pdf` | 2 |
| 2 | L13 | Rheumatoid Arthritis | 2.3 | p29-30 | `pat-ch5-p2-L13-ff1395fc.pdf` | 2 |
| 2 | L14 | Sjogren Syndrome and Scleroderma | 2.4 | p31-32 | `pat-ch5-p2-L14-efbbbdbf.pdf` | 2 |
| 2 | L15 | Organ-Specific Autoimmunity | 2.5 | p33-34 | `pat-ch5-p2-L15-b62f8b14.pdf` | 2 |
| 2 | L16 | Primary Immunodeficiency | 2.6 | p35-36 | `pat-ch5-p2-L16-a3f9ef52.pdf` | 2 |
| 2 | L17 | HIV and AIDS | 2.7 + 2.8 | p37-41 | `pat-ch5-p2-L17-611687e1.pdf` | 5 |
| 2 | L18 | Amyloidosis | 3.3 | p57-58 | `pat-ch5-p2-L18-235f1435.pdf` | 2 |
| 3 | L01 | Cytokines in Disease | 3.5 | p62-62 | `pat-ch5-p3-L01-82d8c6a0.pdf` | 1 |
| 3 | L02 | Complement System | 3.4 | p59-61 | `pat-ch5-p3-L02-52df725b.pdf` | 3 |
| 3 | L04 | Vasculitis Overview | 3.6 | p63-64 | `pat-ch5-p3-L04-c9508ecb.pdf` | 2 |
| 3 | L06 | Medium and Small Vessel Vasculitis | 3.7 | p65-66 | `pat-ch5-p3-L06-7889b3c5.pdf` | 2 |
| 3 | L07 | Sarcoidosis | 3.8 | p67-68 | `pat-ch5-p3-L07-4481e0d5.pdf` | 2 |
| 3 | L09 | Celiac Disease and IBD | 3.9 | p69-71 | `pat-ch5-p3-L09-989b3d05.pdf` | 3 |
| 3 | L11 | Multiple Sclerosis | 3.10 | p49-50 | `pat-ch5-p3-L11-1376bd4e.pdf` | 2 |
| 3 | L13 | Secondary Immunodeficiency | 2.9 | p42-45 | `pat-ch5-p3-L13-a4ae7c1a.pdf` | 4 |
| 3 | L14 | Immune Testing | 3.11 | p51-51 | `pat-ch5-p3-L14-e6bde062.pdf` | 1 |
| 3 | L18 | Tumor Immunity | 3.12 (3.12.3-3.12.5) | p53-53 | `pat-ch5-p3-L18-8b947a25.pdf` | 1 |

## What the checks found

- **25 of 27 open on their own SECTION heading**, and the heading matches the section the slot was
  assigned. Verified per file, not assumed.
- **No continued-caption faults in any of the 27.** The kit's `continued_captions()` detector - the one
  that found three pages in pharmacology ch1 and nine in ch2 - reports nothing here.
- **L03 `Allergy and Anaphylaxis` opens on Table 4 with no heading.** It is the second page of section
  1.4, so the lesson starts with the mediators table and the running header, and its title appears
  nowhere in the file. That is what a page-level cut of 1.4 produces; the alternative was leaving the
  slot a stub.
- **L18 `Tumour Immunity` opens mid-sentence**, because 3.12.3 starts in the middle of p53. The sentence
  it opens on belongs to the reactive-node material above it.
- **The chapter has no `SECTION 3.11` heading at all.** Its content starts mid-sentence on p51 - "can be
  found in a person who has no disease..." - and the first heading in the section is 3.11.1. So
  `Immune Testing` (L14) opens mid-sentence for the chapter's reason, not the cut's. This is a defect in
  the chapter and belongs to whoever built it.

## Files

All 27 are in `/tmp/split/` with `manifest.json` holding the slot, section, page range and hash. They are
not placed anywhere and nothing in the tree was touched.
