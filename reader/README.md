# Shared PDF reader (highlight, notes, bookmarks, search)

One reader for the three surfaces that show a PDF today: lessons (`spdf`/`spart`), the organised
library (`mmLib`) and USMLE books (`mmViewer`). Before this, each of those had its own canvas
viewer with no text layer, so highlighting was impossible anywhere.

| file | what it is |
| --- | --- |
| `mmreader.js` | the component: pdf.js text layer, selection, five highlight colours, underline, strikethrough, note sheet, bookmarks, resume, search, contents, thumbnails, page jump, themes, read-aloud |
| `mmreader.css` | its styles, scoped under `.mmr` |
| `mmreader-store.js` | annotation store on top of the app's existing `/api/sync` blob (one JSON blob per student, D1) |
| `dev/demo-driver.js` | test driver: opens the reader on a real lesson and walks it into a state for a screenshot |
| `dev/screenshot.html` | the page the screenshots were taken from |
| `../vendor/pdf-lib.min.js` | pdf-lib 1.17.1, MIT, offline; hash and licence beside it |

Needs `window.pdfjsLib` (the app already ships pdf.js) and this css. Storage is pluggable: the app
passes an adapter that writes into the student's account.

## State: complete except for one proof it cannot run

Nothing in the writer path has been exercised against real student data. The sync read against an
existing student blob needs a signed-in session, and there is no signed-in identity to test with,
so the store is written against the documented shape and not against a real blob.

**Do not merge this into anything live on that basis.** The read path has to be proven on a real
existing blob before the gzip writer goes near one. That proof needs a real session.

Also unproven for the same reason: annotation size against the raised guard (400 KB, measured
53-99 KB for 200 highlights on a 197-page lesson), and the Arabic search normalisation on a real
Arabic lesson rather than a fixture.

## Not in this branch

Not wired into `js/app.js`, not in the build path, not deployed, and no change to any page a
student can reach. This branch exists so the work survives a machine restart.
