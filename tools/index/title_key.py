#!/usr/bin/env python3
"""A comparable key for a lesson title.

Row titles in packs/index/*.json and the titles printed inside the served pack
differ in ways that are not differences of lesson:
    row  "Axillary vein and lymphatics"
    file "The axillary vein and the lymphatics of the upper limb"
    row  "Brachial plexus: roots, trunks, divisions, cords"
    file "The brachial plexus: roots, trunks, divisions and cords"
So: lower-case, drop a leading "The", turn punctuation into spaces, drop the
separators "and" and "of", and compare the remaining words as a set. A row
matches when every one of its words appears in the candidate, or when its whole
normalised string appears inside the candidate's. Words that carry meaning are
never dropped: "shoulder" and "pelvic" are what tell two otherwise identical
titles apart, and they stay.
"""
import re

STOP = {"the", "a", "an", "and", "of", "to", "in", "for", "with"}


def _singular(w):
    """joints -> joint, cords -> cord. Not a stemmer: just enough that a plural in one
    title and a singular in the other are not a difference of lesson."""
    if len(w) > 4 and w.endswith('ies'):
        return w[:-3] + 'y'
    if len(w) > 3 and w.endswith('s') and not w.endswith('ss'):
        return w[:-1]
    return w


def words(title):
    t = (title or "").lower()
    t = re.sub(r"[^a-z0-9]+", " ", t)
    toks = [w for w in t.split() if w]
    # "Lesson 1: Introduction to medical bacteriology" and "Introduction to medical
    # bacteriology" are the same lesson; the numbering is the pack's, not the title's.
    if len(toks) >= 2 and toks[0] == "lesson" and re.fullmatch(r"[0-9]+|[ivx]+", toks[1] or ""):
        toks = toks[2:]
    if toks and toks[0] == "the":
        toks = toks[1:]
    return [_singular(w) for w in toks if w not in STOP]


def key(title):
    return " ".join(words(title))


def match_all(row_title, candidates):
    """Every candidate the row could be. More than one means the title cannot tell them
    apart - a number or a word the row omits - and the caller must treat that as unknown
    rather than pick the first."""
    return [c for c in candidates if matches(row_title, c)]


def matches(row_title, candidate_title):
    r, c = words(row_title), words(candidate_title)
    if not r or not c:
        return False
    if set(r) <= set(c):
        return True
    return key(row_title) in key(candidate_title)
