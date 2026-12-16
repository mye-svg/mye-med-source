<!-- Placed in docs/ 16 Dec 2026 by the app lane, from the UX lane's own file.
     THIS IS A REFERENCE, NOT A SPECIFICATION. It describes what the site SERVED on
     16 Dec 12:19 - /css/stylec2.css?v=76 at 66,456 bytes (sha256 c7321917...cd331)
     and index.html at 662,433 bytes (sha256 0feac977...f113c). It goes stale the
     moment either file changes, and nothing here will notice. Read it as evidence
     about that day, not as a rule for today. -->

# Design system vs shipped CSS - REBUILD, 16 Dec 2026 12:19 EET

**This is a rebuild.** The original `design-system-diff.md` was written by a lane
whose box was deleted; it no longer exists. This document was regenerated from the
bytes actually served, so it is the same kind of document on a later date, not the
same file. Where it disagrees with the original plan, the disagreement is recorded
under "Where the rebuild differs" instead of being quietly reconciled.

## What was read

| file | bytes | sha256 |
|---|---|---|
| `https://mye-med.pages.dev/css/stylec2.css?v=76` | 66,456 | `c732191769086888211e9ecf86db2a4052b914a3653979c4b0e234958a1cd331` |
| `https://mye-med.pages.dev/` (index.html) | 662,433 | `0feac9774720323571ff7205128b6fe761403ebf3b5e790a5f5bd9d9e87f113c` |

Four stylesheets are linked: `css/app-66770de752.css`, `/css/stylec2.css?v=76`,
`js/mmreader-1633b0b2.css`, `/drama/drama.css`. `index.html` additionally carries
**36 inline `<style>` blocks, 124,111 characters of CSS**, one of them 39,123
characters on its own. Most of what looks like "the stylesheet" is inline in the
document, which is why an inline `!important` block can outrank the linked sheet -
the deploy lesson the app lane already learned twice.

## The `--d-*` layer: 16 tokens, confirmed

Declared in `stylec2.css`, 3-4 declarations each (one per theme scope):

| token | value | note |
|---|---|---|
| `--d-bg` | `#FFFFFF` | page |
| `--d-card` | `#FFFFFF` | card |
| `--d-card2` | `#F5F6F2` | nested card |
| `--d-line` | `#E3E4DE` | hairline |
| `--d-edge` | `#3F6B00` | frame, dark olive |
| `--d-acc` | `#3F6B00` | accent, dark olive |
| `--d-fill` | `#C8FC3C` | the lime |
| `--d-soft` | `#EFF6DD` | tint |
| `--d-ink` | `#0A0A0A` | text on lime |
| `--d-text` | `#12140F` | body text |
| `--d-muted` | `#4A4E43` | secondary text |
| `--d-rowedge` | `rgba(200,252,60,.30)` / `rgba(63,107,0,.35)` | 15 uses |
| `--d-pdf` | `#8A6A12` / `#C9A227` | 2 uses |
| `--d-pdf-ink` | `#FFF8E1` | 2 uses |
| `--d-vid` | `#5B3FD1` / `#7C5CFF` | 2 uses |
| `--d-vid-ink` | `#FFFFFF` | 2 uses |

`--d-rowedge` is real, live and used 15 times: it is the 12px-radius row frame
shipped in `?v=76`. It belongs in the document.

## 11.9, corrected

`--accent` is declared `var(--d-acc) !important` in `stylec2.css`. It therefore
resolves to **`#3F6B00`, a dark olive**, not to teal and **not** to the lime.
The lime is `--d-fill` (`#C8FC3C`) and is a different token used for fills and the
3D controls. Any text set on `--accent` is ink-on-olive, not ink-on-lime; the
white-on-lime failures that were fixed in `?v=76` were on `--d-fill`, and the
distinction matters for the next contrast pass.

`index.html` also declares `--accent` five more times (`#0a7a70`, `#2dd4bf`,
`#047857`, `var(--k-acc)`, `var(--green)`, `#4E9A8C`). Those are the legacy
layer's own declarations and are outranked by the `!important` one in the linked
sheet. They are why `--accent` reads differently depending on which file you open.

## The `--k-*` legacy layer: the debt that was never in the document

This is the part the original document never mentioned, and it is the reason the
token pass exists.

- **11 tokens**: `--k-bg #f5f0e6`, `--k-bg2 #ece5d6`, `--k-card #fffcf5`,
  `--k-text #2c2a26`, `--k-muted #6a6559`, `--k-line #e0d7c4`, `--k-line2 #cfc4ab`,
  `--k-acc #337066`, `--k-ink #ffffff`, `--k-soft rgba(59,122,111,.11)`,
  `--k-sh 0 1px 2px rgba(60,50,30,.06)`.
- **A different palette**: cream and teal, not black and lime. Nothing about it
  matches `--d-*`; it is a second design system living in the same document.
- **164 declarations in `index.html`**, roughly 15 per token, because the block is
  repeated per theme scope.
- **182 `var(--k-*)` uses** across the document.
- **96 rules force it with `!important`** - `body,body.dark`, `header,.hdr`,
  `.grid>.card,.card` and 93 more. Those rules are why a `--d-*` change can land in
  the stylesheet and still not appear on screen.

**Standing decision, carried from the plan:** write this layer into the document
as legacy debt, close `--k-*` to new uses, and do **not** refactor the 182 usages.
It is a migration that needs its own lane and its own screenshots, not a cleanup
that rides along with a design fix.

## Where the rebuild differs from the lost plan

1. **`--d-pdf` and `--d-vid` are not dead.** The plan called them a dead pair to
   drop (`#8A6A12` / `#5B3FD1`). The served CSS declares each twice - one value per
   theme - and `var(--d-pdf)` / `var(--d-vid)` are each used twice. They also carry
   two of his fixed look decisions: gold for PDF, purple for Video. Dropping them
   would remove his colours, not dead weight. **Do not delete them on the strength
   of the old plan.** If they are to go, the two usages have to move to something
   else first, and he has to see the result.
2. **`--k-*` consumption is 182, not 346.** The plan's figure was either a count of
   declarations rather than uses, or a count from an older document. The layer is
   still the same debt; the size of the migration is roughly half what was planned.
3. **`--accent` is olive, not lime.** See 11.9 above.
4. **Most CSS is inline.** 124,111 characters of `<style>` in `index.html` against
   66,456 in the linked sheet. Any future "the stylesheet says X" claim has to say
   which of the two it read.

## Open

- Day theme: the `--d-*` values above are the light set; the night set is declared
  in the same file under `.dark`. Contrast in day mode has never been measured.
- The `--k-*` migration plan, if it ever happens, needs its own diff of every
  screen - 96 routes at the current count.
