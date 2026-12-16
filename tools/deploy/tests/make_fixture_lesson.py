#!/usr/bin/env python3
"""Generate a filler lesson source that a kit builds, to exercise the assembly stage end to end.

    python3 tools/deploy/tests/make_fixture_lesson.py --out /tmp/fx --kit /tmp/kit/kit-6.380
    python3 <kit>/build_lesson.py /tmp/fx/lesson.json --out /tmp/fx/build
    python3 <kit>/run_gates.py --lesson /tmp/fx --pdf /tmp/fx/build/<slug>.pdf --out /tmp/fx

The content is filler and says so: it exists so the builder, the kit's gates and
tools/deploy/assemble_pack.py can be run on a PDF the kit itself produced. It is not lesson
content and it is not part of the library. Every sentence is distinct so the duplicate and
token-frequency gates have something real to judge; it carries one plate (the kit's own
regression PNG) so the figure gates measure rather than skip.

What it can and cannot answer is written down in tools/deploy/ASSEMBLE-PACK.md. In short: it
can prove the stage obeys the kit's verdict and that a real build flows through a pack. It
cannot say whether the renderer changed between two kits - its fill and parasplit numbers are
a fact about filler, and it will always fail `markers` because it states numbers and cites
nothing by design.
"""
import argparse
import json
import os
import shutil

PARTS = 14
LABELS = ["The resting value", "The driving force", "The second stage", "The limiting step",
          "The recovery phase", "The measured range", "The failure mode", "The compensating change",
          "The threshold", "The steady state", "The transient", "The residual effect",
          "The baseline shift", "The control point"]
VERBS = ["sets", "fixes", "bounds", "raises", "lowers", "holds", "moves", "tracks", "limits",
         "governs", "follows", "corrects", "opposes", "restores"]
NOUNS = ["the filling pressure", "the stroke volume", "the flow rate", "the wall tension",
         "the oxygen demand", "the conduction speed", "the vascular resistance", "the blood volume",
         "the perfusion gradient", "the compliance", "the afterload", "the preload",
         "the ejection fraction", "the cardiac output"]

META = {"subject": "kitdemo", "chapter": "Assembly proof", "chapter_no": 1, "part": 1,
        "lesson": 1, "part_lessons": 1,
        "title": "A fixture lesson built by the kit to prove the pack assembly stage",
        "footer_left": "MYE_N  KITDEMO ch1 p1 L1"}


def sentence(i, k, base):
    v = VERBS[(i * 3 + k) % len(VERBS)]
    n = NOUNS[(i * 5 + k) % len(NOUNS)]
    m = NOUNS[(i * 7 + k + 3) % len(NOUNS)]
    return ("<b>%s %d.</b> In part %d subsection %d.%d the figure for %s %s at %d units, and it "
            "moves with %s in the same direction because the two are linked by the geometry of the "
            "same structure rather than by coincidence."
            % (LABELS[(i + k) % len(LABELS)], i * 100 + base * 10 + k, i, i, base, n, v,
               40 + i * 3 + k, m))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True, help='directory to write lesson.json, figs/ and plates-spec.md into')
    ap.add_argument('--kit', required=True, help='an unpacked kit, for its regression fixture PNG')
    a = ap.parse_args()
    os.makedirs(os.path.join(a.out, 'figs'), exist_ok=True)
    shutil.copy(os.path.join(a.kit, 'regress', 'fixture', 'figs', 'f1.png'),
                os.path.join(a.out, 'figs', 'plate.png'))

    parts, answers, contents = [], [], []
    for i in range(1, PARTS + 1):
        title = "Fixture part %d, which exists to fill pages honestly" % i
        contents.append("%d %s" % (i, title))
        blocks = [{"type": "section", "n": "%d.1" % i, "title": "What this fixture part states",
                   "items": [sentence(i, k, 1) for k in range(7)]}]
        if i in (1, 2):
            blocks.append({"type": "figure", "num": "%d.1" % i, "src": "figs/plate.png",
                           "caption": "Figure %d.1 \u00b7 A plate for part %d (section %d.1)." % (i, i, i),
                           "takeaway": "What to take from it: the drawing carries one line that "
                                       "rises across the page, and the claim above names the number "
                                       "at which it crosses the second line."})
        blocks.append({"type": "section", "n": "%d.2" % i, "title": "What follows from it",
                       "items": [sentence(i, k, 2) for k in range(6)]})
        blocks.append({"type": "table", "headers": ["Compared", "First form", "Second form"],
                       "rows": [["Rate", "%d per minute" % (60 + i), "%d per minute" % (70 + i)],
                                ["Volume", "%d millilitres" % (200 + i), "%d millilitres" % (240 + i)],
                                ["Pressure", "%d millimetres of mercury" % (90 + i),
                                 "%d millimetres of mercury" % (110 + i)]]})
        blocks.append({"type": "box", "kind": "def", "label": "Definition",
                       "text": "Fixture definition %d: the term %s is used in this part, and it is "
                               "defined here once so the reader is not left to infer it from the "
                               "bullets. It matters because %s follows from it."
                               % (i, NOUNS[i % len(NOUNS)], NOUNS[(i + 4) % len(NOUNS)])})
        parts.append({"num": i, "title": title,
                      "summary": "Fixture part %d establishes one fact with its number.<br>It exists "
                                 "so the builder has fourteen parts of real structure to lay out." % i,
                      "blocks": blocks,
                      "keypoints": ["Key point one for part %d: %s is %d units at rest."
                                    % (i, NOUNS[i % len(NOUNS)], 40 + i),
                                    "Key point two: the mechanism is the geometry of the structure, "
                                    "not a separate rule for part %d." % i,
                                    "Key point three: in a patient, part %d's change shows up as a "
                                    "shift in %s before anything else." % (i, NOUNS[(i + 2) % len(NOUNS)])],
                      "questions": ["Q1 of part %d: what value does the first claim name?" % i,
                                    "Q2 of part %d: what follows from it?" % i]})
        answers.append({"part": i, "title": title,
                        "answers": ["A1 of part %d: the first claim names %d units for %s, and that "
                                    "is the value because the structure it describes has the parts "
                                    "the subsection lists, so the two move together and a student "
                                    "who keeps only the number will misapply it the moment the "
                                    "structure changes." % (i, 40 + i, NOUNS[i % len(NOUNS)]),
                                    "A2 of part %d: what follows is the shift in %s named in the key "
                                    "points, which appears before any change in the value the first "
                                    "claim names, and that order is what makes it useful at the "
                                    "bedside." % (i, NOUNS[(i + 2) % len(NOUNS)])]})

    lesson = {"meta": META,
              "references": "none",
              "references_reason": "fixture lesson for the assembly proof; it cites nothing",
              "answer_key": {"none": "the self-test here is open questions with written answers"},
              "contents": [contents[i:i + 2] for i in range(0, len(contents), 2)],
              "parts": parts, "answers": answers,
              "answer_intro": "Answers to the self-test questions, in the order they were asked."}
    with open(os.path.join(a.out, 'lesson.json'), 'w', encoding='utf-8') as fh:
        json.dump(lesson, fh, ensure_ascii=False, indent=1)

    # check_lesson.py reads this from the lesson directory's PARENT, and parses ## Plate N
    # blocks each carrying a "Section: X.Y" line. A markdown table of plates parses as zero.
    spec = ["# plates-spec.md", "",
            "Two plates, both the kit's own regression fixture PNG copied to figs/plate.png.", "",
            "## Plate 1", "Figure: 1.1", "Section: 1.1",
            "What it shows: one rising line crossing a second line.", "",
            "## Plate 2", "Figure: 2.1", "Section: 2.1",
            "What it shows: the same drawing, placed again for part 2.", "",
            "The plate is a fixture, not a medical drawing. Nothing in the library uses it."]
    parent = os.path.dirname(os.path.abspath(a.out))
    for p in (os.path.join(a.out, 'plates-spec.md'), os.path.join(parent, 'plates-spec.md')):
        with open(p, 'w', encoding='utf-8') as fh:
            fh.write("\n".join(spec) + "\n")
    print('wrote %s (%d parts) and plates-spec.md in %s and its parent' % (a.out, len(parts), a.out))


if __name__ == '__main__':
    main()
