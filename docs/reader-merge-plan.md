# Merging the shared reader into the app

The files are in place on this branch and hashed to what the user was shown. The three surface
edits are NOT done - this branch exists so the merge starts from files that are already in the app
tree rather than from a scratch directory.

| file | bytes | sha256 (first 16) |
| --- | --- | --- |
| js/mmreader.js | 41,311 | 5a7352f00ec88567 |
| js/mmreader-5e540c1b.css | 9,036 | 5e540c1b6a33e6e5 |
| js/mmreader-store.js | 4,518 | ac6ea3cc81eefcca |
| vendor/pdf-lib.min.js | 525,099 | 0f9a5cad07941f08 |

The css is content-hashed the way css/app-66770de752.css is, so it needs no ?v=.

## How the component is driven

    var R = new MMReader({
      pdfjs: window.__pdfjs,        // the app's own pdf.js
      url: blobUrlOrPath,           // it fetches the document itself
      docKey: "spdf:" + key,        // stable key: annotations hang off it
      title: ..., sub: ...,
      store: undefined,             // OMIT IT: annotations go to localStorage
      startPage: n, theme: "light",
      standardFontDataUrl: "standard_fonts/"
    });
    await R.open();
    await R.render();
    R.destroy();                    // when the panel closes

MMReaderUtils.localStore(key) is exported if a store must be made explicitly. Passing a store that
talks to /api/sync is what is NOT being published yet.

## The three edits

1. Lesson parts - js/app.js: fileViewerHTML() (line ~2889) returns the old #pdfv chrome (pvprev,
   pvnext, pvzin, pvzout, pvtoc, pvcv, pvpage). Return a bare host instead and let bindPdfv()
   (line ~2857) mount the reader into it, wrapping the buffer it already holds in a blob URL so the
   paid/auth path is unchanged. Call sites: ~3290, ~3351, ~3381.
2. Home-page library viewer - the IIFE in <script id="mmLibS"> in index.html: entry
   function viewer(f,n), overlay #mmLibV, global window.__mmLibOpen(sel). Replace the overlay's
   contents with the component and keep __mmLibOpen working - other code calls it.
3. مذاكرتي - mozakerti.js: the same swap. Its text-to-AI code stays untouched.

Do not convert the USMLE viewer (function openV(x), #mmViewer): it is continuous scroll and the
component is single-page, so converting it would take away something students have. No-regression
beats consistency. The follow-up is a scroll mode inside the component.

## destroy() is not optional

Reader.prototype.destroy() releases the document, stops read-aloud and drops the listeners. Every
converted surface must call it from whatever closes the panel - the USMLE viewer already has the
convention (closeV() calls d.__cleanup() if the node defines it). Without it a closed reader keeps
a PDF and a speech synthesiser alive, which on Android shows up as the reader still talking after
the student dismissed it.

## Cache-busting

Bump app.js?v=72030011 in index.html. The css is already content-hashed. The app registers a
service worker, so confirm the worker actually updated on a device that has used the app before; a
clean profile proves nothing.

## Acceptance, as what was seen

One part in each converted surface, both scripts: page draws, counter shows the real total. Old
counter and pager gone from the DOM, not hidden. Highlight, zoom, highlight again - both sit on the
right words. Arabic search returns snippets with the surrounding line. Reload keeps the highlight.
Palette: one tap closes the sheet, hides the bar and lands the colour. Read-aloud starts, panel
closes, the voice stops. /pf and a paid path still 401 without a session. The reader still works
with the vendor file blocked. USMLE books behave exactly as before.

## Marker, for the same deploy window

Three states, all derivable from what a row already holds - no index write: READY = pages >= 20;
SHORT = a file is named and pages < 20 (it opens, and it is not labelled a full lesson);
COMING SOON = no file named. 15,900 rows are one-pagers carrying 300-500 words, so a two-state
marker tells a student "coming soon" on documents that would open.
