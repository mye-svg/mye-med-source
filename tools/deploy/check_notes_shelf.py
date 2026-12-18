#!/usr/bin/env python3
"""Check that every chapter in the live notes shelf catalogue matches what it serves.

Run from any directory:
    python3 tools/deploy/check_notes_shelf.py

The script is read-only. It fetches /notes/books.json and each file named by its
chapter records, compares SHA-256, and checks PDF page counts with pdfinfo.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import PurePosixPath

DEFAULT_BASE = "https://mye-med.pages.dev"
USER_AGENT = "mye-med-notes-shelf-check/1.0"
TIMEOUT_SECONDS = 60


def fetch(url):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Cache-Control": "no-cache"},
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return response.status, response.read()


def chapter_rows(catalogue):
    if not isinstance(catalogue, dict) or not isinstance(catalogue.get("subjects"), list):
        raise ValueError("catalogue must contain a subjects array")
    for subject in catalogue["subjects"]:
        if not isinstance(subject, dict) or not isinstance(subject.get("chapters"), list):
            raise ValueError("each subject must contain a chapters array")
        subject_name = subject.get("name_en") or subject.get("id") or "unknown subject"
        subject_id = subject.get("id") or subject_name
        for chapter in subject["chapters"]:
            if not isinstance(chapter, dict):
                raise ValueError("chapter entry must be an object")
            number = chapter.get("n", "?")
            title = chapter.get("t") or "untitled"
            filename = chapter.get("f")
            expected_sha = chapter.get("sha256")
            expected_pages = chapter.get("p")
            if not isinstance(filename, str) or not filename:
                raise ValueError("%s chapter %s has no file name" % (subject_id, number))
            if not isinstance(expected_sha, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", expected_sha):
                raise ValueError("%s chapter %s has an invalid sha256" % (subject_id, number))
            yield {
                "subject": str(subject_name),
                "subject_id": str(subject_id),
                "number": str(number),
                "title": str(title),
                "file": filename,
                "sha256": expected_sha.lower(),
                "pages": expected_pages,
            }


def safe_shelf_path(filename):
    """Accept only catalogue paths under /notes, never absolute or traversing paths."""
    if "\\" in filename or "?" in filename or "#" in filename:
        raise ValueError("unsafe catalogue file path")
    path = PurePosixPath(filename)
    if path.is_absolute() or ".." in path.parts or not path.parts or path.parts[0] != "notes":
        raise ValueError("catalogue file must be a relative path under notes/")
    return "/".join(path.parts)


def page_count(pdf_bytes):
    with tempfile.NamedTemporaryFile(suffix=".pdf") as pdf:
        pdf.write(pdf_bytes)
        pdf.flush()
        result = subprocess.run(
            ["pdfinfo", pdf.name],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=TIMEOUT_SECONDS,
            check=False,
        )
    if result.returncode != 0:
        raise ValueError("pdfinfo could not read the PDF")
    match = re.search(r"^Pages:\s+(\d+)\s*$", result.stdout, re.MULTILINE)
    if not match:
        raise ValueError("pdfinfo did not report a page count")
    return int(match.group(1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base",
        default=DEFAULT_BASE,
        help="site origin serving /notes/books.json (default: %(default)s)",
    )
    args = parser.parse_args()
    base = args.base.rstrip("/")
    parsed = urllib.parse.urlsplit(base)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or parsed.username or parsed.password:
        print("ERROR: --base must be an http(s) site origin", file=sys.stderr)
        return 2
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        print("ERROR: --base must not include a path, query, or fragment", file=sys.stderr)
        return 2

    index_url = base + "/notes/books.json"
    try:
        _, index_bytes = fetch(index_url)
        catalogue = json.loads(index_bytes.decode("utf-8"))
        rows = list(chapter_rows(catalogue))
    except urllib.error.HTTPError as error:
        print("ERROR: books.json returned HTTP %d" % error.code, file=sys.stderr)
        return 2
    except (urllib.error.URLError, TimeoutError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as error:
        print("ERROR: could not read books.json: %s" % error, file=sys.stderr)
        return 2

    if not rows:
        print("ERROR: books.json names no chapters", file=sys.stderr)
        return 2

    matches = 0
    failures = []
    for row in rows:
        label = "%s ch%s (%s)" % (row["subject_id"], row["number"], row["title"])
        try:
            path = safe_shelf_path(row["file"])
            url = base + "/" + urllib.parse.quote(path, safe="/")
            _, content = fetch(url)
        except urllib.error.HTTPError as error:
            if error.code in (404, 410):
                status = "file not found (HTTP %d)" % error.code
            else:
                status = "HTTP error (HTTP %d)" % error.code
            print("%s: %s [%s]" % (label, status, row["file"]))
            failures.append("%s: %s [%s]" % (label, status, row["file"]))
            continue
        except (urllib.error.URLError, TimeoutError, ValueError) as error:
            status = "fetch error (%s)" % type(error).__name__
            print("%s: %s [%s]" % (label, status, row["file"]))
            failures.append("%s: %s [%s]" % (label, status, row["file"]))
            continue

        actual_sha = hashlib.sha256(content).hexdigest()
        problems = []
        if actual_sha != row["sha256"]:
            problems.append("sha mismatch, expected %s got %s" % (row["sha256"], actual_sha))

        if row["file"].lower().endswith(".pdf"):
            try:
                actual_pages = page_count(content)
                if not isinstance(row["pages"], int) or isinstance(row["pages"], bool):
                    problems.append("page mismatch, catalogue page count is invalid")
                elif actual_pages != row["pages"]:
                    problems.append("page mismatch, expected %s got %s" % (row["pages"], actual_pages))
            except (OSError, subprocess.SubprocessError, ValueError) as error:
                problems.append("page count error (%s)" % type(error).__name__)

        if problems:
            status = "; ".join(problems)
            print("%s: %s [%s]" % (label, status, row["file"]))
            failures.append("%s: %s [%s]" % (label, status, row["file"]))
        else:
            matches += 1
            print("%s: match [%s]" % (label, row["file"]))

    print("SUMMARY: %d chapters, %d match, %d do not match" % (len(rows), matches, len(failures)))
    if failures:
        print("NON-MATCHING CHAPTERS:")
        for failure in failures:
            print("- " + failure)
        return 1
    print("All catalogue entries match the live shelf.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
