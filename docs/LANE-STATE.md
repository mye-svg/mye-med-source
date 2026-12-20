# Lane state - MYE MED app lane

Written 19 Dec 2026, 22:26 Cairo, at the end of a long night. A morning lane should read this
before running anything, so it inherits the state instead of rediscovering it.

## What is live (proved by fetching the served path, not by a deploy log)

Site https://mye-med.pages.dev, last deployment 45fd1e52.

- Question banks closed: phys 5,897, anat 4,990, bio 4,359. Each has its packs/qbank/index.json row
  in the same push as its file, and each served sha matches the file that was meant to ship.
- Notes live: anat ch1 109b8769, ch2 5d823ff2, ch3 5017cd4f, ch4 1b1e4a0e (Abdomen re-cut),
  pat ch3 Neoplasia f43d6a36. books.json carries those shas.
- pat ch3 p2 and pat ch4 p1 packs served with their delivered members (merged_EN 487 and 506 pages).
- Plates: 1,936 of 17,050 img values on the plates host, 1,239 cards.
- /gha free media restored on the PAID_TAGS split; /cns/ is a 404 by design.
- version.json unchanged all night (sha b389a379...). Do not touch its published pointer.

## Instruments, and what each one can and cannot see

- `tools/index/drop_stub_rows.py` - filler classifier. The signature is the generator's own header
  ("The word", "The sorts", "The two ways") followed by "The set ..." bullets. The old phrase rule
  is GONE: it produced false positives in the same direction twice (physiology's "set point", then
  five real lessons in endo and nerv on 19 Dec). A three-hit threshold cannot tell the body's
  thermostat from a broken template.
- `tools/notes/check_contents.py` - contents-page gate. Every part carries an entry, entries sum to
  the cover total, no section under two parts, numbering stays in sequence. It understands the
  current front-matter design only: 18 of the 50 served notes pass, the other 32 fail on layout
  (no cover total, or a contents page listing only major divisions), not on content.
- `tools/deploy/check_delivery.py`, `check_backup_files.py`, `kit_census.py`, `build_soon_map.py`,
  `merge_plates.py` - all pushed on branch signing-gate.

## "Clean" must name its surface

pat is clean in the CATALOGUE (no filler rows, no part advertising filler) and NOT clean in its
ZIPS: 13 parts with l=0 still ship 173 stub PDFs, all one page, publicly downloadable. They stay
until those parts are rebuilt - nothing gets deleted without the owner's OK.

## The rewrite queue (in priority order)

Rule that governs all of it: every lesson is at least twenty pages. One to three pages among
twenty-page lessons is the thinness the owner keeps finding, so these do NOT get listed at full
catalogue status until they are written at length.

Biggest clusters first - the same lesson numbers repeat across parts, so each is written once and
dropped in every part that wants it.

1. parasit, 28 lesson PDFs across all seven parts (L15-L18 in each), 1-2 pages each.
2. micro, 38 across six parts, 2-3 pages each.
3. cvs, 16 across ch1p1 and ch1p3, 1 page each.
4. forensic 4, phys 2, pat 4 (ch1p1 L17/L18 and ch2p1 L17/L18).

Every one of these is real prose (2,500-5,400 characters, proper header), not filler. They are
shipped and unreachable: the pack's own lessons.json does not list them, so the app never offers
them.

### Not a rewrite: the hist duplicate names

hist ch4p2 and ch4p3 carry 28 PDFs that are byte-identical to a listed lesson under a second
filename (same 3,869 characters, different name). That is a naming defect, not thin content. Keep
one name, drop the alias - but flag it to main first: a rename inside a pack is exactly the change
that breaks a served link quietly.

### Stale shards (data repair, no user impact)

surg ch1p1 has 6 catalogue rows against 10 lessons in its pack; anat ch4p1 has 10 against 16. The
app reads the pack, so nothing is unreachable - the shard is just behind. Fix as data, then re-run
the census: if two shards are stale in that direction, others may be stale the other way and the
census read them as clean.

pgnutrition ch1p1 answers 401 (paid) and is unmeasured. It stays blocked.

## The census, so it can be re-run

Compare each part's catalogue rows against index-core l (2,009 populated parts, 25 disagreements),
then pull the served zip and compare its own lessons.json against the lesson PDFs inside it. The
pack's list is what the app shows. Result on 19 Dec: 21 parts, 120 lesson PDFs not listed, 28 of
them duplicates, so 92 unique.

## Detail per part

### hist-ch4-p2  (catalogue rows 28, index-core l 14, pack lists 14, 56 lesson PDFs)
- `Histology_Ch04_Part2_L01_EN.pdf` - 3 page(s), 3869 chars , DUPLICATE text
- `Histology_Ch04_Part2_L02_EN.pdf` - 2 page(s), 3402 chars , DUPLICATE text
- `Histology_Ch04_Part2_L03_EN.pdf` - 3 page(s), 3916 chars , DUPLICATE text
- `Histology_Ch04_Part2_L04_EN.pdf` - 2 page(s), 3595 chars , DUPLICATE text
- `Histology_Ch04_Part2_L05_EN.pdf` - 2 page(s), 3170 chars , DUPLICATE text
- `Histology_Ch04_Part2_L06_EN.pdf` - 2 page(s), 3363 chars , DUPLICATE text
- `Histology_Ch04_Part2_L07_EN.pdf` - 2 page(s), 4028 chars , DUPLICATE text
- `Histology_Ch04_Part2_L08_EN.pdf` - 2 page(s), 3066 chars , DUPLICATE text
- `Histology_Ch04_Part2_L09_EN.pdf` - 2 page(s), 3563 chars , DUPLICATE text
- `Histology_Ch04_Part2_L10_EN.pdf` - 2 page(s), 3192 chars , DUPLICATE text
- `Histology_Ch04_Part2_L11_EN.pdf` - 3 page(s), 3956 chars , DUPLICATE text
- `Histology_Ch04_Part2_L12_EN.pdf` - 3 page(s), 3903 chars , DUPLICATE text
- `Histology_Ch04_Part2_L13_EN.pdf` - 2 page(s), 3696 chars , DUPLICATE text
- `Histology_Ch04_Part2_L14_EN.pdf` - 3 page(s), 4308 chars , DUPLICATE text

### hist-ch4-p3  (catalogue rows 28, index-core l 14, pack lists 14, 56 lesson PDFs)
- `Histology_Ch04_Part3_L01_EN.pdf` - 2 page(s), 3551 chars , DUPLICATE text
- `Histology_Ch04_Part3_L02_EN.pdf` - 3 page(s), 3846 chars , DUPLICATE text
- `Histology_Ch04_Part3_L03_EN.pdf` - 3 page(s), 3568 chars , DUPLICATE text
- `Histology_Ch04_Part3_L04_EN.pdf` - 3 page(s), 3721 chars , DUPLICATE text
- `Histology_Ch04_Part3_L05_EN.pdf` - 2 page(s), 3126 chars , DUPLICATE text
- `Histology_Ch04_Part3_L06_EN.pdf` - 3 page(s), 3807 chars , DUPLICATE text
- `Histology_Ch04_Part3_L07_EN.pdf` - 3 page(s), 3687 chars , DUPLICATE text
- `Histology_Ch04_Part3_L08_EN.pdf` - 3 page(s), 3791 chars , DUPLICATE text
- `Histology_Ch04_Part3_L09_EN.pdf` - 3 page(s), 3822 chars , DUPLICATE text
- `Histology_Ch04_Part3_L10_EN.pdf` - 2 page(s), 3324 chars , DUPLICATE text
- `Histology_Ch04_Part3_L11_EN.pdf` - 3 page(s), 3711 chars , DUPLICATE text
- `Histology_Ch04_Part3_L12_EN.pdf` - 2 page(s), 3314 chars , DUPLICATE text
- `Histology_Ch04_Part3_L13_EN.pdf` - 2 page(s), 3312 chars , DUPLICATE text
- `Histology_Ch04_Part3_L14_EN.pdf` - 2 page(s), 3751 chars , DUPLICATE text

### cvs-ch1-p3  (catalogue rows 26, index-core l 27, pack lists 18, 27 lesson PDFs)
- `L02_Surface_Anatomy_of_the_Heart_and_Auscultation_Ar_EN.pdf` - 1 page(s), 2701 chars
- `L03_Coronary_Arteries_II_Dominance_Territories_and_M_EN.pdf` - 1 page(s), 2795 chars
- `L05_Innervation_of_the_Heart_and_Referred_Cardiac_Pa_EN.pdf` - 1 page(s), 2536 chars
- `L07_Development_of_the_Heart_Tube_Looping_and_Septat_EN.pdf` - 1 page(s), 2522 chars
- `L08_Congenital_Heart_Defects_I_Left_to_Right_Shunts_EN.pdf` - 1 page(s), 2509 chars
- `L12_The_Fibrous_Skeleton_of_the_Heart_and_Age_Relate_EN.pdf` - 1 page(s), 2532 chars
- `L13_Integrated_Anatomy_Myocardial_Ischemia_and_Infar_EN.pdf` - 1 page(s), 2597 chars
- `L16_Integrated_Anatomy_Vascular_Emergencies_Dissecti_EN.pdf` - 1 page(s), 2503 chars
- `L18_Whole_System_Review_Heart_Vessels_Nerves_and_Lym_EN.pdf` - 1 page(s), 2604 chars

### micro-ch3-p1  (catalogue rows 32, index-core l 16, pack lists 16, 32 lesson PDFs)
- `L01_Sterilization_disinfection_and_antisepsis_the_voca_EN.pdf` - 2 page(s), 5143 chars
- `L03_Physical_control_radiation_filtration_and_other_me_EN.pdf` - 2 page(s), 4740 chars
- `L05_Evaluating_disinfectants_and_hospital_infection_co_EN.pdf` - 3 page(s), 5356 chars
- `L08_Antibacterials_III_nucleic_acid_folate_and_other_a_EN.pdf` - 2 page(s), 5332 chars
- `L09_Susceptibility_testing_and_interpreting_the_labora_EN.pdf` - 3 page(s), 5385 chars
- `L10_Mechanisms_and_spread_of_antibacterial_resistance_EN.pdf` - 3 page(s), 5423 chars
- `L12_Pathogenicity_virulence_and_the_stages_of_infectio_EN.pdf` - 2 page(s), 5297 chars
- `L14_Nosocomial_infections_and_the_grammar_of_epidemiol_EN.pdf` - 2 page(s), 5147 chars
- `L15_Laboratory_biosafety_and_safe_handling_of_pathogen_EN.pdf` - 2 page(s), 5161 chars

### micro-ch6-p1  (catalogue rows 32, index-core l 16, pack lists 16, 32 lesson PDFs)
- `L01_Innate_immunity_I_barriers_pattern_recognition_and_EN.pdf` - 2 page(s), 4952 chars
- `L02_Innate_immunity_II_phagocytes_inflammation_and_fev_EN.pdf` - 2 page(s), 4907 chars
- `L04_B_cells_humoral_responses_and_the_two_kinds_of_hel_EN.pdf` - 2 page(s), 4776 chars
- `L06_T_cells_thymic_education_activation_and_the_CD4_CD_EN.pdf` - 2 page(s), 4544 chars
- `L07_Cytokines_and_immune_regulation_the_signaling_econ_EN.pdf` - 2 page(s), 4771 chars
- `L08_Cell_mediated_immunity_Th1_cytotoxic_T_cells_and_N_EN.pdf` - 2 page(s), 4868 chars
- `L09_Hypersensitivity_I_and_II_immediate_and_cytotoxic_EN.pdf` - 2 page(s), 4670 chars
- `L12_Immunodeficiency_primary_defects_and_acquired_coll_EN.pdf` - 2 page(s), 4780 chars
- `L15_Immunodiagnostics_reading_immunity_in_the_laborato_EN.pdf` - 2 page(s), 4858 chars

### micro-ch5-p1  (catalogue rows 32, index-core l 16, pack lists 16, 32 lesson PDFs)
- `L01_Introduction_to_the_fungi_yeasts_molds_and_the_dim_EN.pdf` - 2 page(s), 5026 chars
- `L02_Fungal_cell_structure_and_the_diagnostic_bench_KOH_EN.pdf` - 2 page(s), 4953 chars
- `L03_Antifungal_drugs_polyenes_azoles_echinocandins_and_EN.pdf` - 2 page(s), 5035 chars
- `L07_Pneumocystis_the_fungus_that_reads_like_a_protozoa_EN.pdf` - 2 page(s), 5153 chars
- `L10_Histoplasma_and_Blastomyces_the_systemic_dimorphs_EN.pdf` - 2 page(s), 4942 chars
- `L11_Coccidioides_and_Paracoccidioides_desert_and_jungl_EN.pdf` - 2 page(s), 4908 chars
- `L13_The_opportunistic_and_emerging_molds_Fusarium_Sced_EN.pdf` - 2 page(s), 4764 chars
- `L15_Laboratory_diagnosis_and_antifungal_susceptibility_EN.pdf` - 2 page(s), 5143 chars

### cvs-ch1-p1  (catalogue rows 18, index-core l 25, pack lists 18, 25 lesson PDFs)
- `L01_Overview_of_the_Cardiovascular_System_the_Medias_EN.pdf` - 1 page(s), 2899 chars
- `L04_External_Anatomy_of_the_Heart_Surfaces_Borders_a_EN.pdf` - 1 page(s), 2549 chars
- `L11_Coronary_Arteries_I_Origin_Course_and_the_Right_EN.pdf` - 1 page(s), 2609 chars
- `L12_Coronary_Arteries_II_Left_Coronary_Artery_Domina_EN.pdf` - 1 page(s), 2611 chars
- `L15_Innervation_of_the_Heart_and_Cardiac_Referred_Pa_EN.pdf` - 1 page(s), 2712 chars
- `L16_Surface_Anatomy_of_the_Heart_and_Auscultation_Ar_EN.pdf` - 1 page(s), 2653 chars
- `L18_Fetal_Circulation_and_Common_Congenital_Heart_De_EN.pdf` - 1 page(s), 2569 chars

### micro-ch4-p1  (catalogue rows 32, index-core l 16, pack lists 16, 32 lesson PDFs)
- `L02_Coagulase_negative_staphylococci_and_the_coccus_wo_EN.pdf` - 2 page(s), 4717 chars
- `L07_Corynebacterium_Listeria_Nocardia_and_Actinomyces_EN.pdf` - 2 page(s), 4622 chars
- `L08_Mycobacteria_tuberculosis_leprosy_and_the_atypical_EN.pdf` - 2 page(s), 5404 chars
- `L10_Enterobacterales_I_E_coli_Klebsiella_Proteus_and_r_EN.pdf` - 2 page(s), 4989 chars
- `L11_Enterobacterales_II_Salmonella_Shigella_and_Yersin_EN.pdf` - 2 page(s), 4649 chars
- `L12_Vibrio_Campylobacter_and_Helicobacter_the_curved_r_EN.pdf` - 2 page(s), 4769 chars
- `L14_Haemophilus_Bordetella_Brucella_and_the_small_fast_EN.pdf` - 2 page(s), 5110 chars

### forensic-ch1-p1  (catalogue rows 18, index-core l 14, pack lists 14, 32 lesson PDFs)
- `L15_Sexual_Offences_Examination_Evidence_and_the_Rep_EN.pdf` - 2 page(s), 4860 chars
- `L16_Torture_and_Custodial_Deaths_Documentation_and_t_EN.pdf` - 2 page(s), 4955 chars
- `L17_Forensic_Toxicology_Poisons_Samples_and_Common_A_EN.pdf` - 2 page(s), 4831 chars
- `L18_Forensic_Pathology_Clinical_Cases_and_Revision_EN.pdf` - 1 page(s), 4654 chars

### parasit-ch1-p1  (catalogue rows 18, index-core l 14, pack lists 14, 32 lesson PDFs)
- `L15_Blastocystis_Microsporidia_and_the_Other_Gut_Org_EN.pdf` - 2 page(s), 4811 chars
- `L16_Comparative_Morphology_Identifying_Intestinal_Pr_EN.pdf` - 2 page(s), 4884 chars
- `L17_Trichomoniasis_in_Depth_Sexual_Health_Pregnancy_EN.pdf` - 1 page(s), 4140 chars
- `L18_Intestinal_and_Urogenital_Protozoa_Case_Based_In_EN.pdf` - 1 page(s), 4121 chars

### parasit-ch1-p2  (catalogue rows 18, index-core l 14, pack lists 14, 32 lesson PDFs)
- `L15_Malaria_in_Special_Hosts_Pregnancy_Children_Trav_EN.pdf` - 2 page(s), 4675 chars
- `L16_The_Haemoflagellates_Compared_Leishmania_and_Try_EN.pdf` - 2 page(s), 4573 chars
- `L17_Antiprotozoal_Drugs_for_Blood_and_Tissue_Infecti_EN.pdf` - 1 page(s), 4219 chars
- `L18_Malaria_Vaccines_Epidemiology_and_Integrated_Con_EN.pdf` - 1 page(s), 4107 chars

### parasit-ch2-p1  (catalogue rows 18, index-core l 14, pack lists 14, 32 lesson PDFs)
- `L15_Laboratory_Diagnosis_of_Intestinal_Nematodes_Egg_EN.pdf` - 1 page(s), 4287 chars
- `L16_Anthelmintic_Drugs_Mechanisms_Choices_and_Safety_EN.pdf` - 1 page(s), 4092 chars
- `L17_Intestinal_Nematodes_in_Children_Pregnancy_and_M_EN.pdf` - 1 page(s), 3878 chars
- `L18_Intestinal_Nematodes_Clinical_Cases_and_Exam_Int_EN.pdf` - 1 page(s), 3919 chars

### parasit-ch2-p2  (catalogue rows 18, index-core l 14, pack lists 14, 32 lesson PDFs)
- `L15_Laboratory_Diagnosis_of_Filarial_and_Tissue_Nema_EN.pdf` - 1 page(s), 4206 chars
- `L16_Treatment_and_Control_of_Filariasis_and_Onchocer_EN.pdf` - 1 page(s), 4176 chars
- `L17_Lymphatic_Filariasis_Pathology_Lymphoedema_Hydro_EN.pdf` - 1 page(s), 4127 chars
- `L18_Filarial_and_Tissue_Nematodes_Clinical_Cases_and_EN.pdf` - 1 page(s), 3605 chars

### parasit-ch3-p1  (catalogue rows 18, index-core l 14, pack lists 14, 32 lesson PDFs)
- `L15_Cystic_Echinococcosis_Imaging_Serology_and_Manag_EN.pdf` - 1 page(s), 4124 chars
- `L16_Neurocysticercosis_Diagnosis_Treatment_and_Epile_EN.pdf` - 1 page(s), 3952 chars
- `L17_Cestode_Life_Cycles_Compared_Hosts_Larvae_and_In_EN.pdf` - 1 page(s), 3778 chars
- `L18_Cestodes_Clinical_Cases_and_Revision_EN.pdf` - 1 page(s), 3525 chars

### parasit-ch3-p2  (catalogue rows 18, index-core l 14, pack lists 14, 32 lesson PDFs)
- `L15_Schistosomiasis_Pathology_Granulomas_Fibrosis_an_EN.pdf` - 2 page(s), 4371 chars
- `L16_Ectopic_and_Unusual_Trematode_Infections_EN.pdf` - 1 page(s), 4244 chars
- `L17_Diagnosing_the_Trematodes_Serology_Antigen_Tests_EN.pdf` - 1 page(s), 4312 chars
- `L18_Trematodes_Clinical_Cases_and_Exam_Revision_EN.pdf` - 1 page(s), 4297 chars

### parasit-ch4-p1  (catalogue rows 18, index-core l 14, pack lists 14, 32 lesson PDFs)
- `L15_Mosquito_Borne_Transmission_Vectorial_Capacity_i_EN.pdf` - 2 page(s), 4484 chars
- `L16_Insecticide_Resistance_and_Integrated_Vector_Man_EN.pdf` - 2 page(s), 4518 chars
- `L17_Insect_Bites_and_Stings_The_Clinical_Approach_EN.pdf` - 1 page(s), 4527 chars
- `L18_Entomology_Clinical_Cases_and_Exam_Revision_EN.pdf` - 1 page(s), 4411 chars

### micro-ch2-p1  (catalogue rows 32, index-core l 16, pack lists 16, 32 lesson PDFs)
- `L02_Virion_structure_capsid_nucleocapsid_and_envelope_EN.pdf` - 2 page(s), 5223 chars
- `L04_Replication_I_attachment_penetration_and_uncoating_EN.pdf` - 2 page(s), 4444 chars
- `L09_Virus_host_interactions_cytopathic_effects_and_inc_EN.pdf` - 2 page(s), 5024 chars

### micro-ch1-p1  (catalogue rows 32, index-core l 16, pack lists 16, 32 lesson PDFs)
- `L03_Cytoplasmic_membrane_and_intracellular_structures_EN.pdf` - 2 page(s), 4965 chars
- `L12_Gene_transfer_transformation_transduction_and_conj_EN.pdf` - 2 page(s), 4972 chars

### pat-ch1-p1  (catalogue rows 18, index-core l 16, pack lists 16, 34 lesson PDFs)
- `L17_Ischaemia_Reperfusion_Injury_and_Oxidative_Stres_EN.pdf` - 1 page(s), 4646 chars
- `L18_Cell_Injury_Clinical_Cases_and_Revision_EN.pdf` - 1 page(s), 4505 chars

### pat-ch2-p1  (catalogue rows 18, index-core l 16, pack lists 16, 34 lesson PDFs)
- `L17_Fibrosis_Cirrhosis_and_the_Failure_of_Repair_EN.pdf` - 1 page(s), 4605 chars
- `L18_Inflammation_and_Repair_Clinical_Cases_and_Revis_EN.pdf` - 1 page(s), 4525 chars

### phys-ch2-p1  (catalogue rows 18, index-core l 16, pack lists 16, 28 lesson PDFs)
- `L11_Dead_Space_and_Gas_Mixing_in_the_Lung_EN.pdf` - 1 page(s), 3977 chars
- `L14_The_Respiratory_System_in_the_Newborn_EN.pdf` - 1 page(s), 4059 chars

## Standing rules a new lane must not relearn the hard way

- No deletions without the owner's approval, ever.
- Nothing deploys without main seeing it first, and the revert is named in the same message as the
  change.
- After a deploy reports success, fetch the served path and compare its hash to the file meant to
  ship. A static path answering 200 is not evidence that Functions are back.
- A packer rebuilds the container from the live pack, so a served zip's sha never equals the
  delivered zip's sha. Hash the members, never the container.
- version.json's published pointer, prices and paid flags are not touched by this lane.
- English only for medical content; the EN/AR pair is the lesson design.
- msk and pgnutrition stay blocked.

## Question-bank label census (19 Dec 2026, 22:40) - recorded, not acted on

The app's lesson filter compares q.l and nothing else (js/app.js, qbFilter line 2631-2637). q.p is read
only by qbChapKey (line 2623) to print a chapter label, and it accepts three shapes -
<sub><digits>p<digits>, <sub>/<digits>/<digits>, <sub>-ch<digits>-p<digits>. Anything else resolves
to chapter "0" and prints no label, which is why nobody noticed.

Three families, counted:
1. REPAIRABLE - 2,841 items. phys 1,198 (ids of the form Ph6P1-M001 with p="1", so the part is in the
   id) and anat 1,643 (p="an1".."an14", a running part number, ids of the form "an1|<question>"). Each
   resolves to a part the catalogue lists. Awaiting main's approval of a before/after preview.
2. ONE PART THAT DOES NOT EXIST - community3p3, 216 items, every one with an l. The p matches an
   accepted shape and names a part the catalogue does not list. This is a decision (build the part or
   take the questions out), not a data fix.
3. BUCKET LABELS WITH NO LESSON - 6,177 items carrying p like "pat/new/b1", "pharm/new/b1",
   "phys/new/b1" and no l at all. The lesson filter drops them; a subject-wide quiz still serves them.
   They are servable but unfilterable, and mapping them to a part and a lesson number is a job across
   every subject. Main decides in daylight.

## Arabic explanations: the two slots are different documents

1_Explanation_AR.pdf is a FULL Arabic explanation where it exists - 31 to 51 pages in five anatomy
parts, longer than the English in every one. 2_Explanation_AR.pdf is a 4-5 page outline of the whole
part (112 words for an 18-lesson part in micro-ch1-p2). The app used to label both "شرح" / "Explanation";
since deployment ffd7d2f2 (19 Dec 22:43) it says:
  1_Explanation_AR.pdf  شرح عربي / Explanation AR
  2_Explanation_AR.pdf  ملخص عربي مختصر (مش النسخة الكاملة) / Arabic summary (short, not the full document)
  merged_AR_EN.pdf      نسخة عربية مدمجة / Merged Arabic PDF
Rows are filtered against the pack's own file list, so a part without a file shows no row for it.

48 parts are lopsided (EN >= 3x AR). Six are new-shape and would ship looking finished while being an
outline in Arabic: phys-ch3-p3 (576/5), micro-ch1-p2 (227/4), metab-ch1-p1 (550/11), phys-ch4-p2
(346/21), pat-ch4-p1 (506/32), phys-ch4-p1 (311/24). pat-ch4-p1 is one this lane shipped on 19 Dec.
The other 42 are old-shape parts, thin in both languages.

REBUILD STANDARD FROM 19 DEC: a rebuilt part ships BOTH languages at the twenty-page floor, written as
its own lesson set in each, not translated. A 26-page English part with a 4-page Arabic outline is
half rebuilt and does not count as done.

## The carrier rule (19 Dec 2026, from main) - this governs every lesson built from here

1. EVERY CLAIM CARRIES A FETCHABLE OPEN-ACCESS CARRIER - a PMC article, a StatPearls entry, OpenStax,
   a CC BY or public-domain text - and its text goes into corpus/<id>.txt beside sources.json. The
   corpus gate exists to check that the source says what the lesson says, and it can only do that if
   we hold the text.
2. STANDARD WORKS MAY APPEAR AS FURTHER READING, clearly labelled as such, never as the support for a
   specific sentence. Grey's on a reading list is honest; Grey's cited for "the axillary nerve
   supplies X" is a citation nobody can verify.
3. IF A CLAIM HAS NO CARRIER, THE CLAIM IS CUT OR SOFTENED - never carried on a bare reference. That
   is what keeps the twenty-page floor honest.

pat ch3p2 already does this (four CC BY carriers per lesson, PMC ids in the provenance) and it is the
pattern to copy. `python3 run_gates.py --lesson DIR --subject S --pdf build/x.pdf` is the real gate:
29 pass, 5 skip, 1 incomplete, 12 FAIL for a lesson with no corpus, and the twelve are the corpus and
citation gates. gate.py's four page checks passing is NOT the real gate.

## Parasit ch1p1 L01, built and not published

/tmp/lesson/L01 - 10 parts, 20 sections, one table and two self-tests per part, 25 pages, built with
kit 6.814 (identity c4c54a90). gate.py: all four page checks PASS. run_gates.py: 29 pass / 5 skip /
1 incomplete / 12 fail, all twelve because there is no corpus and no citation codes. Next step is
fetching real open-access carriers, not writing more prose.

## The p label repair, live (deployment 535d0b0b, 19 Dec 22:48)

phys 1,198 and anat 1,642 items rewritten from bare labels ("1"/"2", "an1".."an14") to part ids in the
accepted shape, after checking each item's l against the target part's lesson count: phys 1,198/1,198
pass, anat 1,642/1,643. Served counts: phys 5,530 of 5,897 labels resolve (was 4,332), anat 4,670 of
4,990 (was 3,028). Backups /tmp/qbank-phys.before.json and /tmp/qbank-anat.before.json - a revert is a
file copy and an index row.

HELD, with the residue: id "an1|The anatomical snuffbox be...", l=16, targets anat-ch1-p1 which has 15
lessons. Out of range, not mislabelled. One item, no decision needed tonight.
Residue list: community3p3 (216 items, p names a part the catalogue does not list); 2,080 items whose
p is neither a shape nor a bucket, of which postgrad is 864 with not one label resolving; 6,177
bucket-labelled items with no l (servable by a subject-wide quiz, unfilterable by lesson).

## Open: the payment worker has no source in any tree we can read

/pay/config is served by medmaster-bot.mye-med.workers.dev. The site's functions only fetch it
(functions/dl, /packs, /pf). Live response at 22:48: {"ok":true,"paid":[],"plans":{75/350/700},
"wallet":"","instapay":"","note":"...فودافون كاش..."} - so the note tells the student to transfer and
both payment fields are empty. Because "paid":[] nothing is being sold, so it is a latent break.
DO NOT write the owner's number into that config on inference. Find the worker source first: a worker
that runs the payment chain and has no readable source is a bigger finding than the empty field.

## Pending

- imed bank /downloads/imed-aadf26bc.json (2,716 items, sha d4a725fd) - deploy with
  {"s":"imed","n":2716,"b":2032126}; it arrived after the repair preview was built, so it did not ride
  that push.
- The six new-shape parts stay lopsided in Arabic BY THE OWNER'S RULE: no Arabic medical content
  («متتعملش اي محتوي طبي بالعربي», restated four times, and «فكك من العربي» on 8 Dec killed the anatomy
  translation). The label fix is the whole remedy. Do not write Arabic lesson sets.

## Correction, 19 Dec 23:12: the pharm "1,512 out-of-range lessons" was not a finding

The qbank lane's merged gate printed "l N is not a lesson of part pharm<1-7>p3" for 1,512 items. It
was wrong: all seven p3 parts list 18 lessons, each part's bank holds 216 items at l 1-18, twelve per
lesson, highest l 18 - which I confirmed independently against index-core before deploying pharm.
The gate had fetched no lesson list into its workspace, so it had nothing to check against.

THE RULE THIS TEACHES, and it belongs in every instrument we write: a gate that cannot measure must
say so in a DIFFERENT WORD from the one it uses when it has measured and found a fault. "NO CORPUS"
at least names its missing input; "l N is not a lesson of part X" accuses the data. The shape to use
is "UNMEASURED: no lesson list for part X, N items not checked", and those items must not be counted
as findings at all.

That gate is the qbank lane's instrument, not this lane's, so the message fix goes to them; it is
recorded here so it is not lost.

The anat single held item stays as it is - that one is real (an1|The anatomical snuffbox, l=16, in a
15-lesson part).

## Banks live at 23:14, deployment 76151532

phys 5,897 | anat 4,990 | bio 4,359 | micro 3,503 | community 2,669 | imed 2,716 | pharm 2,770.
Every one placed with its index row in the same push and its served sha checked against the file that
was meant to ship.

## Bank coverage, restated in lessons (19 Dec 23:26) - THE WORD "COVERED" IS RETIRED

A bank is not covered because its subject has a row. Measured by extracting the lesson PDFs out of
each part's own pack and comparing them to the l values in its bank:

  subject    lessons covered / exist   items pointing at a lesson that does not exist   parts
  bio            343 / 343                          1,440                                33 (15 parts)
  ctsurg         126 / 126                          1,080                                30 (18 parts)
  pharm          345 / 345                              0                                22
  micro          154 / 154 measured                     0                                11 measured; 11 packs carry no lessons.json
  anat           383 / 387                              0                                23
  phys           395 / 463                              0                                33
  imed           304 / 446                              0                                40
  community      100 / 250                              0                                15
  derm           120 / 318                              0                                30

TWO SHAPES, NOT ONE:
- UNDER-COVERAGE: lessons exist and the bank asks about a fraction - derm 198, community 150, imed
  142, phys 68, anat 4. derm's 198 was independently reached by the qbank lane, which is the check
  that the method is right.
- OVER-HOLD: the bank's lesson numbers point at lessons the part does not have - bio 1,440 items
  across 15 parts, ctsurg 1,080 across 18. bio is the worst ratio in the table and nobody had looked.

THE MORNING'S SINGLE QUESTION: for one part, fetch the lesson PDFs, count how many lessons actually
exist, and compare that to BOTH the catalogue list and the bank's l range. Three numbers, one part.
The family resolves from that, and it is the same question for all of them rather than four.

THE RULE: report a bank as "live, N items, covering X of Y lessons". Never "covered" on a part count.
micro's eleven unmeasured parts are a measurement gap and no number is quoted for them.

Banks live at 23:25, deployment 13d65011: phys 5,897 | anat 4,990 | bio 4,359 | micro 3,503 |
community 2,669 | imed 2,716 | pharm 2,770 | ctsurg 1,730 | derm 1,392.

## community: 135 and 150 are both right, and the difference is one part (19 Dec 23:27)

Per part: the five p1 parts are fully covered (70 lessons, 0 uncovered). The ten p2/p3 parts carry 18
lessons each and the bank asks about lessons 1-3 only, so 15 uncovered each.
  135 = nine parts = lessons a student can open with no questions (the parts the catalogue serves).
  150 = ten parts = the same counting community ch3 p3, which exists as a pack (18 lessons, 216
        questions in the bank) and is absent from the catalogue entirely - catalogue l = none.
So the qbank lane's 135 is the student-facing number and the one to quote; 150 is the pack-level
number and belongs in the residue beside the 216.

That also sharpens the residue entry: community ch3 p3 is not 216 stray questions, it is a WHOLE PART
that was built and never indexed - 18 lessons and 216 questions, missing from the catalogue. Index it
or take it out; it is a build decision, not a data repair.

## The part-document door (19 Dec 23:37, deployment path)

tools/deploy/publish_gate.py runs in pages_deploy.sh after the backup-file check and before the
gates and the upload. It takes the packs directory, walks every pack and refuses the tree on a
failure. Three checks, after main corrected the first version:

- A lesson copy: the part document (merged_EN.pdf) byte-identical to a LESSON (L<digits>). The FIRST
  version compared it to every member and counted 1_Explanation_EN.pdf - the same document under two
  names - and refused 1,392 innocent packs. An alias proves nothing.
- Abridged: the part document below two thirds of the pages its lessons hold. This is the defect that
  is real (anat ch2 p2: one 48-page document where the lessons total 663), measured in pages.
- No part document at all in a pack that otherwise looks like a part pack.
Single-lesson parts are excluded (their document IS the lesson by construction). Lessons are read
from Lessons/ and PerLesson/, AR counterparts out of the denominator.

THE BASELINE IS A RATCHET: publish_gate_baseline.json names known debt with its reason, a baselined
pack that now PASSES refuses the deploy until its name is removed, and entries are keyed by the path
under packs/ so a same-named copy cannot stand in. On the real tree: 1,972 checked, 38 known, 0
now-passing, 0 new, exit 0, 23 seconds.

packs/_prev-20261210/ is SKIPPED and counted, not judged: it holds a previous deployment's copies, and
with filename keys an old int-med ch1 p1 tripped the ratchet for the live one that passes. Whether a
previous deployment's copies belong inside a deploy tree at all is a finding for the lane that owns
the tree - an old document one path away from being served again is the same shape as the
backup-file finding. Nothing deleted.

Cost measured, so the next person knows: 23 seconds for 2,013 zips, reading and hashing every member.
Deploy only, never a pre-commit hook.

## READ THIS BEFORE APPLYING THE CARRIER RULE TO THE EXISTING LIBRARY (19 Dec 23:42)

The carrier rule is for what the REBUILD WRITES FROM HERE. It is NOT a retrospective audit and it does
not put 16,000 existing lessons out of compliance.

Why: the repo tracks lesson sources under trees/<subject>/<ch>/<part>/<lesson>/ for FOUR subjects only
- msk, anat, peds, pgfamilymedicine. trees/ holds nothing else but _superseded. For the other 86
subjects the library exists only as built packs: no lesson.json, no sources.json, no corpus, no source
text anywhere we can read, only the PDF. That single fact explains the surgery ch1 p1 L7 loss (its
sources died with a lane's workspace and were never in the repo), the parasit corpus problem (a lesson
cannot pass the corpus gates because there is no text to put in corpus/), and why the rule has to be
forward-looking.

So: a part gets its carriers as it is rebuilt, part by part. A lesson built before 19 Dec 2026 that
cites standard works without a corpus is the norm, not a defect to be swept.

## THE 404 WINDOW ON /notes/ (20 Dec 00:10) - NOT A DEPLOY, NOT THE TREES

The auditor saw /notes/MYE-anat-ch3-The-Thorax.pdf return the site's own 537-byte error page at
00:10:00, then 200 at 6,122,512 bytes 34 seconds later, then six more 200s. Re-fetched at 00:12:51:
200, sha256 5017cd4f..., cf-ray a6c9c04efb9bc36d-PDX. The bytes equal /downloads/
MYE-anat-ch3-The-Thorax-0087af3f.pdf exactly, so the file shipped intact and nothing was lost.

What the pipeline says, checked rather than assumed:

1. A deploy is atomic. wrangler pages deploy uploads a NEW deployment with its own short id and
   manifest, and Cloudflare promotes it whole. Nothing is written into the live site file by file, so
   a path present in both trees cannot 404 because of a deploy.
2. NO DEPLOY WAS IN FLIGHT. The project's deployment list from the Cloudflare API at 00:12 has
   64b35292 created 2026-12-19T21:33:55Z (23:33:55 Cairo) as the newest, 36 minutes before the window.
   Nothing between then and now.
3. THE TREES ARE SEPARATE. Deploy mirror /tmp/d_drama and build tree /tmp/src are different
   directories (different inodes) and neither is served. The merge stage's writes on disk cannot reach
   a student. The bigger finding does not apply.
4. /notes/* is not in _routes.json's include list, so no Pages Function runs for it. Plain static
   asset, etag 8ce3fc31e4c8707a219d2306870f9236, cache-control public, max-age=0, must-revalidate. No
   long-lived edge copy that could serve a negative hit either.

Conclusion: "not us, and not reproducible from here" is honest but it is NOT a cause. The finding
stays OPEN as DPL-404window. A second instance on a different file is worth more than this one. If it
recurs, capture the cf-ray of the 404 first: that names the colo and makes it traceable.

## APPROVED, NOT YET BUILT: THE /notes/ AND /pf/ 404 RETRY (20 Dec 00:13)

Main approved a preview with these conditions: sw.js is the place (one fetch layer, every call site
now and later, instead of chasing fetches); ONE retry on 404 for /notes/ and /pf/ after a delay in the
low hundreds of milliseconds; a hard ceiling on the whole attempt so a hanging retry cannot be worse
than the error page; do NOT retry 403, 451 or 402, because a paywall or a refusal must stay a refusal;
and if the second attempt also 404s the error page must say the file could not be loaded rather than
spin, so the student knows it is not their connection. Preview first, revert named in the same
message, nothing deployed before main has seen it.

## THE LIVE sw.js IS NOT IN GIT (found 20 Dec 00:13)

Served https://mye-med.pages.dev/sw.js = sha256 12eda72bce4e500ac8f1428f1155defc252d2a0713737756592271f455bc8dca,
byte-identical to site/sw.js in the working tree and to /tmp/d_drama/sw.js. HEAD:site/sw.js is
c1438066b73056f7e49c41eba1034f243ee552b667f6bba74ffc72dca7a87e2f. The working tree carries two
changes that are live and uncommitted: the cache name is mye-med-c30f6e4be4, and the 18 Dec sweep of
zero-entry caches literally named 'undefined' is GONE (the served file contains no 'undefined' at all).
Not mine to judge and not touched tonight; whoever owns the 18 Dec register CL-offline work should say
whether that sweep was meant to come out. The retry patch will be built on the LIVE bytes so its diff
is only the retry, and the live bytes get committed first so the change is reviewable.

## THE SWEEP WAS LIVE FOR 23 MINUTES AND A DEPLOY PUT THE OLD FILE BACK (20 Dec 00:15)

Every deployment keeps its own copy, so sw.js can be read from <short_id>.mye-med.pages.dev after the
fact. Doing that for the deployments around the commit:

  18 Dec 22:02:20Z  5f8857e9   6,512 B  ed559a5c  no sweep
  18 Dec 22:03:01Z  commit 7010f5d adds the sweep
  18 Dec 22:03:51Z  7301d914   6,796 B  c1438066  SWEEP PRESENT
  18 Dec 22:06:09Z  b87f0519   6,796 B  c1438066  SWEEP PRESENT
  18 Dec 22:26:52Z  cbdc14a6   6,512 B  ed559a5c  SWEEP GONE
  through 19 Dec 05:00Z: 6,512 B, ed559a5c, no sweep
  19 Dec 21:12Z     2b0cee92   6,512 B  12eda72b  same body, stamped name c30f6e4be4

The commit reached production and was served for 23 minutes. A deploy at 00:26:52 Cairo then shipped
the pre-commit bytes. No commit exists in that hour except 7010f5d, so the reverting deploy carried no
commit. The failure is "a later deploy put the old file back", not "the commit never deployed".

TWO GUARDS EXIST AND NEITHER IS WIRED.

tools/deploy/overlay_shell.sh is the preventive fix, already written, and its header names this exact
failure: the mirror is rebuilt from the live deployment, so without the overlay a deploy ships the
shell that is already live while the repo holds something else. It copies repo -> mirror and asserts
the copy landed, and it prescribes its own pipeline order: rebuild mirror, overlay, preview, gate,
publish. IT HAS NO CALLER anywhere in the repo.

publish.sh refreshes tools/deploy/live-shell.sha256 FROM PRODUCTION after each deploy and prints
"SHELL STAMP: refreshed from production". A manifest written from production cannot disagree with
production, so it can only catch a hand edit made after a deploy, never a deploy that dropped a
commit. That is a read-back presented as a check.

WHAT TO BUILD: compare the served sha to `git show HEAD:<path>` for the deploy's changed set. The merge
stage rewrites sw.js's cache name from index.html + js/app.js and the index generators rewrite their
own files, so those need the same normalization before comparison or the check cries wolf every deploy.

DEPLOYMENTS ARE ANONYMOUS: every deployment has trigger type ad_hoc and an empty commit hash, so a
deploy cannot be traced to a commit after the fact. Pass the commit hash into the deploy if wrangler's
direct-upload path accepts one (confirm the flag, do not assume).

tools/deploy/live-shell.sha256 is modified and uncommitted in the working tree (refreshed from
production after tonight's deploys: /sw.js 12eda72b, /index.html 95d3c842, /js/app.js d6d5dab3).
Commit it with the live bytes.

MORNING ORDER AGREED WITH MAIN: live bytes + refreshed manifest committed; overlay_shell.sh wired as a
preview; the git-vs-served comparison; then the 404 retry.

## THE TWELVE ARE NOW IN GIT (20 Dec 00:18, commit 297a2ed)

The Group B files from docs/audits/shell-drift-20261220.md were copied byte for byte from the deploy
mirror and committed as a photograph of what production serves, not as a review. Verified after the
copy: 12 of 12 identical to the mirror. Marker scan found three files whose text contains "XXX"
(index.html, a.html, boot.html) and all three are false positives: base64 blobs and the activation
code placeholder "XXXX-XXXX-XXXX". Nothing looked half-written.

## ghaSrc() PUTS THE SESSION CREDENTIAL IN A URL, AND /gha NEVER READS IT

index.html's ghaSrc() appends the app's session token as ?token= to /gha media URLs (the horror, TJ and
sakina players). The token is the app's session credential: the same value the app sends elsewhere as
authorization: Bearer, taken from the auth response (resp.credential / j.token).

functions/gha.js reads only "t" and "f" from searchParams. There is no ?token= path in the handler; it
authenticates with the Authorization header and nothing else. PAID_TAGS is empty, so no tag requires
auth today either. Net: the query parameter authenticates nothing and puts a live credential in URLs,
which land in Cloudflare's request logs and in browser history. referrer-policy is
strict-origin-when-cross-origin, so a cross-origin Referer carries only the origin, but same-origin
requests carry the full URL.

Not changed: it is live and uncommitted-as-code-review. If it is fixed, the fix is to drop the token
append and keep the header path; a media element that cannot send a header wants a short-lived signed
URL, not the session token in a query string.

## A COMMITTED HEADER THAT NEVER DEPLOYED IS A FIX THAT DOES NOT EXIST

functions/media/manifest.js: HEAD sets x-content-type-options: nosniff inline, the deployed file does
not. It is harmless TODAY only because functions/_middleware.js sets that header on every Function
response. If the middleware changes, whoever changes it needs to know a second line was supposed to be
there and was not. Same reasoning as the 'undefined' sweep: harmless until someone needed it.

## remote-config.json SERVES THE OWNER'S OWN MOBILE NUMBER

https://mye-med.pages.dev/remote-config.json carries "wallet" set to his own number (the digits of his
verified number, local format) and an empty "instapay". It was already in HEAD before this commit, so
it is a deliberate configuration rather than tonight's drift. It is public at a guessable URL and
readable by anyone. Worth one question to the owner: intended for payments, or should it be empty?
Nothing changed.

## remote-config.json IS A SNAPSHOT WITH ITS OWN TIMESTAMP, AND A DEPLOY OVERWRITES IT

It carries "ts": "2026-12-19T11:23:16Z" inside the file. The copy committed in 297a2ed is that
snapshot; the live URL has already moved on (its links block advertises apk 9.0.97). Editing the served
URL directly does not persist: the next deploy uploads whatever the mirror holds and replaces it. So a
change to this file is made in the source and deployed, never in the live copy. Same shape as Group A:
an edit that looks done because the served bytes changed for a while.

## A PACK CAN BE REPLACED IN PRODUCTION WITH NO AUTHORSHIP RECORD (20 Dec 02:06)

Four phys packs in the deploy tree were replaced at 14:12 on 19 Dec: phys-ch2-p2, phys-ch3-p1,
phys-ch3-p2, phys-ch5-p1. None of the four contains kit_identity.json or build-record.jsonl. There is
no cut, no build time, no tree path, nothing naming a builder. The physiology lane checked and says
they are not its packs; its own phys-ch3-p2 has ten lessons with ten distinct titles.

That is the second instance tonight of the same class, the first being the shell revert: a change that
reaches production with no record of who made it or from what. Two instances make a class.

THE CLASS IS: our packs can be replaced on the live tree with no authorship record, and saying nothing
currently passes. The pack instrument check refuses a pack whose members disagree with its index; it
cannot refuse a pack that carries no identity at all. It should. A pack without a kit identity should be
a finding at the gate, the same way a lesson without a carrier is a finding at the build.

## lessons.json IS NOT WHAT THE APP READS (20 Dec 02:06) - a correction worth keeping

The app has zero references to lessons.json; so does everything under functions/. The part page takes
its titles and its file paths from packs/index/<subject>.json, and the click opens packf=[pack, path].
lessons.json is read only by build tooling: sync_lesson_rows.py, merge_lessons.py, place.py,
index_orphans.py, check_new_parts.py.

Measured on the four replaced parts: every index row's en path exists inside its pack (0 missing), and
no index row points at an _AR.pdf (0). So no student is served Arabic from those parts and no lesson
button on them is dead. The Arabic pointers live in lessons.json, which no student surface reads.

What IS wrong: lessons.json carries placeholder titles (the part title repeated), 13 entries point at
the _AR file when the _EN twin is in the same zip, and it omits 7-11 English files per part. And the
student-facing gap runs the other way: six real English lessons sit in those packs with no index row
pointing at them - L10_Oxygen_Delivery (ch2 p2), L10_Renal_Endocrine (ch3 p1), L10_Free_Water and
L8_EN (ch3 p2), L10_Thalassaemia and L9_EN (ch5 p1) - while the index's rows 9 and 10 point at generic
L9_EN.pdf / L10_EN.pdf files under older titles.

So the parity gate compares the index to a file the app does not read. That does not make the gate
wrong - the build tooling depends on lessons.json, and metadata that disagrees with the document it
describes is a fault either way - but it does mean a parity failure is not evidence that a student is
being served the wrong thing, and tonight I said it was before checking. Check which surface reads a
file before describing its fault.

## DEPLOY PENDING: THE TREE IS SEALED AND THE UPLOAD DOES NOT FIT IN A 120-SECOND CALL (20 Dec 02:12)

/tmp/d_drama is sealed at fingerprint 963914c87363, 18,249 files, verdict pass written. NOT DEPLOYED.
Newest main deployment is still 64b35292; production js/app.js is still 8f0cb153.

In the tree and ready to go out together:
- practical bundle: 2,060 part keys (+147), 36,898 cards (+294), zero empty parts, zero cards lost.
- pat-ch4-p1: new pack sha 9888cd4f..., 16 lessons, MANIFEST kit 6.822p20 identity 2599f3ee...; index
  row 6 title corrected to the pack's wording; /rd/pat/ch4/p1.pdf -> /pf/pat/ch4/p1/en 302 added because
  its merged document is 27,455,953 bytes, over the 25 MiB cap.
- /kit/lane-starter.zip, sha bfed8c77..., 5,775,588 bytes; no /kit collision anywhere.
- the paywall: functions/pf/[[path]].js __index route, js/app.js subjIndex fallback, blocked.html,
  _redirects targets. Proven on preview d7228549.
- physiology reconciliation: 6 parts' index rows rebuilt to match their packs; 4 packs' lessons.json
  repaired (titles, AR pointers to EN twins, bytes); phys/5/2's lessons.json rebuilt from its 20 lesson
  files because it listed only 10. parity: 1994 checked, 1840 agree, 60 known drift, ceiling 67, OK.
- 10 duplicate index rows removed across 6 phys parts.

WHY IT DID NOT LAND: publish.sh deploy --stage deploy ran 105 s and was killed inside its gates, before
the upload. The gates plus an 18,000-file upload need several minutes. The next run must hold the
process that long, or split gates from upload.

GATE NOTES: check_served refuses a changed pack by comparing PRODUCTION's /pf/<part>/en length to the
tree's merged entry, so a pack whose merged document changed size can only pass once the deploy lands.
The supported escape is MYE_DECLARED="pat/4/1", which names the part as changed in this deploy.

## THE APP READS TWO INDEXES, IN THIS ORDER (20 Dec 02:12)

packIndex() loads /packs/index-core.json (falling back to /packs/content-index.json). subjIndex(s)
returns the aggregate when that subject's first part already carries lessons, and only then fetches
/packs/index/<subject>.json. So a write into packs/index/<subject>.json is invisible for any part the
aggregate covers - which is why the renal writes changed nothing. renal/1/1 in content-index.json has
18 lessons; packs/index/renal.json has 0.

The 206 lessons titled "lessons", the 1,161 parts named "Part 1", and the null page metadata are all in
the aggregate, and gen_content_index.py --tree <tree> --write (plus sync_core_index.py --apply, both
run by publish.sh's merge stage) is what regenerates it.

## STILL OPEN

1. Deploy the sealed tree, then prove: practical keys vs index-core, pat pack sha, /pf/msk/__index 401,
   free index shas byte-identical.
2. anat/1/1 and anat/1/2 hold no English lesson member at all (15 and 16 _AR.pdf), and lessons.json
   points "en" at the Arabic document. Test what a signed-out student sees, then either rebuild in
   English or pull the parts. 31 lessons hang on it.
3. Build-record stamping in the deploy: every pack gets a record (name, sha, bytes, members, kit cut,
   identity, lane, timestamp); UNKNOWN provenance deploys and is listed, unreadable pack refuses.
4. Part-identity check: a pack's own part title vs the index row's part_en, normalised, UNMEASURED when
   the pack carries none. Pathology's planning index has 45 parts against the live 21, and one of its
   trees holds an immunology lesson under "Pulmonary Pathology".
5. Regenerate index-core: 206 "lessons" titles, 1,161 generic part names, null page metadata.
6. The 25 MiB / /pf capacity question: how many parts need the /pf route, what the daily request cap is,
   and at what number of served parts it is hit.

## DEPLOYED (20 Dec 02:17): 84afe0e7, AND HOW THE UPLOAD GOT THROUGH

Production now serves js/app.js f8e0d924 (was 8f0cb153). Deployment 84afe0e7, wrangler exit 0.

HOW: the first wrangler run was killed at 115 s inside the file transfer. The RETRY exited 0 in 94 s,
because Cloudflare keeps the blobs the first run already uploaded and the second run sends only the
remainder. So an 18,000-file upload that cannot fit in one call can be finished by simply running it
again - no flags, no bypass, no smaller tree. Worth remembering: it looks like a failure and it is
half a success.

Detached processes do not survive here: nohup/setsid children are killed the moment the bash call
returns. The upload has to be a foreground call, retried.

LIVE AND PROVED from outside after the deploy:
  /js/app.js               f8e0d924 (the paywall fallback and the token removal)
  /kit/lane-starter.zip    200, 5,775,588 bytes
  /pf/msk/__index          401 {"ok":false,"error":"paid"} - the paid door, refusing anonymous
  /packs/index/msk.json    302 -> /blocked.html
  /blocked                 200
  /packs/index/pgsurgonc.json  200, 27,589 bytes, 10 parts, 91 lesson rows

IN THIS DEPLOY: practical bundle (2,060 parts, 36,898 cards), pat-ch4-p1 (16 lessons), the /kit starter,
the paywall, the physiology reconciliation, the duplicate removal, /rd/pat/ch4/p1.pdf -> /pf 302.
NOT in it: phys-ch2-p1 (held on instruction), and the six lane-A packs (metab ch1-p2/p3, metab ch2-p1,
int-med ch1-p1/p3, pginfcontrol ch1-p1) which are on disk unmerged.

## __langs FIXED IN THE TREE, NOT DEPLOYED (20 Dec 02:28)

The probe answered "is there a MERGED Arabic document", not "are there Arabic lessons". 730 parts told a
student there was no Arabic version while their packs held L01_AR.pdf and siblings (the auditor's count;
1,980 files is a file-name upper bound, body-checked 19 of them, 17 Arabic).

The change, in functions/pf/[[path]].js: arOk and enOk now come from the lesson members actually present
- L<digits>..._AR.pdf and the _AR_v<N>.pdf form anat uses - falling back to pickMain for the merged
document, and the merge-identity guard now only fires when the answer came from the merged document.
Syntax-checked with node --check. Regex verified against L01_AR.pdf, L01_AR_v2.pdf, L9_EN.pdf,
L02_Explanation_EN.pdf and merged_AR_EN.pdf.

NOT DEPLOYED. The gates stage needs roughly 180 s (117 s to reach the tree manifest and stamp, then
pages_deploy --gates-only on top) and no single call here holds more than ~119 s.

THE FIX FOR THAT, for the next run: make the gate runner resumable. Each stage writes <stage>.done with
its verdict line into the verdict directory before the next begins; a rerun skips the stages that
finished. Then gates, seal and upload each get their own call and the total wall time stops mattering.
Second, cheaper: tree_manifest.py hashes all 18,249 files every attempt; cache by (path, size, mtime) so
a resume re-hashes only what moved. Do not weaken the check - make it remember.

ALSO IN THE TREE AND WAITING: five lane-A packs (metab ch1-p3, ch1-p2, ch2-p1, int-med ch1-p3, ch1-p1),
parity OK, plus five /rd/ -> /pf redirects because three merged documents are 30-34 MB, over the 25 MiB
cap. pginfcontrol ch1-p1 is NOT in it: its pack has no merged document, check_served called it [nopack],
and the served pack was put back so that part ships unchanged.
