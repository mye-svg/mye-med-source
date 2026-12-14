# MYE_N design system

The rules a new screen follows so that it looks like the rest of MYE_N. This file describes what
the app already ships. It does not introduce a design, and it does not settle a question the app
has not settled itself: where the shipped surfaces disagree, section 11 lists the disagreement and
picks nothing.

Every value below is copied from a file that is live today and is committed in this repository at
the path the site serves it from (section 13 of `docs/ARCHITECTURE.md`). The source is named next to
it:

- `identity`: the inline style block in `index.html` that starts with
  `/* MYE_N identity layer. Load LAST. Navy + cream paper + one green. */`
- `style-c`: `css/stylec2.css`, the design layer v2, served at `/css/stylec2.css?v=74` and loaded
  after the app CSS. Its own header calls it "matte dark + lime; light with olive accent".
- `android`: `android-native/app/src/main/res/values/colors.xml`, `styles.xml`, `dimens.xml` in
  `mye-svg/mye-med-media`.
- `panel`: the `:root` block in `panel/index.html`.
- `drama`: `drama/drama.css`, served at `/drama/drama.css`.

Where a rule is the owner's instruction rather than a value in a file, it is marked with its date.

## 1. The look

Matte black with one lime accent, hairline rules, and almost no shadow. Every button is outlined,
every list row is its own bordered block, every surface is flat. There is a day version and a night
version of the same thing, and no other look exists.

Two layers produce it, and the order matters:

1. `identity` sets the tokens: palette names, three radii, a 4px spacing scale, the font.
2. `style-c` repaints those tokens and every component into the black and lime look, using
   `html:root:root:root:root body` selectors and `!important` so it beats the app's own theme blocks.

A new screen writes against the tokens in section 3 (`--d-*` from `style-c`), never against the
older token names (`--accent`, `--bg`, `--card`), which still resolve to the old teal palette.

## 2. Colour

Night is the default. Day is the same screen with the light tokens; the app switches by putting
`color-scheme: dark` (or `light`) on the root element and toggling `body.dark`.

### Night (`style-c`)

| Token | Value | Used for |
| --- | --- | --- |
| `--d-bg` | `#08070A` | page background, header, bottom bar |
| `--d-card` | `#100F14` | card surface |
| `--d-card2` | `#16151A` | second surface inside a card |
| `--d-line` | `#1B1A20` | hairline rules, card borders |
| `--d-text` | `#F3F3F2` | body and heading text |
| `--d-muted` | `#ADACB4` | numerals, subtitles, metadata, inactive icons |
| `--d-acc` | `#C8FC3C` | accent text, active tab, section numbers |
| `--d-fill` | `#C8FC3C` | the filled button's fill |
| `--d-ink` | `#0A0A0A` | text and icons on top of the fill |
| `--d-soft` | `rgba(200,252,60,.14)` | tinted background behind accent content |
| `--d-edge` | `#C8FC3C` | the 1px edge on every button |

### Day (`style-c`)

| Token | Value |
| --- | --- |
| `--d-bg` | `#FFFFFF` |
| `--d-card` | `#FFFFFF` |
| `--d-card2` | `#F5F6F2` |
| `--d-line` | `#E3E4DE` |
| `--d-text` | `#12140F` |
| `--d-muted` | `#4A4E43` |
| `--d-acc` | `#3F6B00` |
| `--d-fill` | `#C8FC3C` |
| `--d-ink` | `#0A0A0A` |
| `--d-soft` | `#EFF6DD` |
| `--d-edge` | `#3F6B00` |

The accent is not the same colour in both themes, and that is deliberate: lime on white falls to
about 1.1 to 2.0:1, so day mode uses the darker olive `#3F6B00` for accent text and edges while the
filled button keeps lime with dark ink. `style-c` states this in its light-theme legibility block.
Five chip accents get darker siblings in day mode for the same reason (`#1F6B2E`, `#14568A`,
`#A03A17`, `#5B2FA8`, `#7A5A00`).

### Content actions

PDF and Video buttons in medical content keep their own colours in both themes (`style-c`):

| Token | Value | Ink |
| --- | --- | --- |
| `--d-pdf` | `#C9A227` gold | `--d-pdf-ink` `#141006` |
| `--d-vid` | `#7C5CFF` violet | `--d-vid-ink` `#FFFFFF` |

### Rules that follow from the palette

- Never white text on lime. Text on `--d-fill` is `--d-ink` (`#0A0A0A`). The owner flagged
  white-on-lime header text on 2026-12-11.
- Every button carries the Open button's edge, in the edge colour of the theme (owner,
  2026-12-11: `كل زرار جوانب له بلون زرار اوبن`). Every list row gets its own frame too.
- No gradients and no glows on surfaces: `style-c` clears `background-image` on the app and kills
  the hero's `::before` and `::after`.
- Shadows are off on cards and buttons. The only depth is the hairline.

## 3. Shape

`identity` ships a three-step radius scale, and `style-c` then hardcodes its own shapes. Both are
live; section 11 keeps the disagreement.

From `identity`:

| Token | Value |
| --- | --- |
| `--r-s` | `6px` |
| `--r-m` | `10px` |
| `--r-l` | `14px` |

From `style-c`, the shapes a new screen actually uses:

| Element | Radius |
| --- | --- |
| Button, chip, pill, filter | `999px` |
| Card, panel, input, textarea, select | `12px` |
| Header logo | `9px` |
| Header icon button | `10px` |
| Progress ring | `50%` |

## 4. Spacing and density

`identity` defines a 4px base scale and `style-c` sets the density that goes with it:

| Token | Value |
| --- | --- |
| `--s1` | `4px` |
| `--s2` | `8px` |
| `--s3` | `12px` |
| `--s4` | `16px` |
| `--s5` | `24px` |
| `--s6` | `32px` |

Measured rhythm in the shipped components (`style-c`):

- Page body: `15px` type, `line-height: 1.55`.
- Button padding `9px 14px`; filled button `9px 16px`.
- Row button inside a list card: padding `14px 2px`, `min-height: 56px`.
- Lesson and part row: padding `14px 2px`, `min-height: 68px`.
- Chip row: `gap: 8px`, horizontal scroll, no visible scrollbar.
- Bottom tab bar: padding `8px 0 10px`, `11px` labels.
- Fixed bottom action bars sit at `calc(88px + env(safe-area-inset-bottom))` on phones, so they
  never land under the tab bar.
- On Android the bottom navigation reserves `69dp` (`nav_inset`), which is a 60dp bar plus a 1dp
  rule plus 8dp so the last row is never clipped.

## 5. Buttons

Three shapes, and nothing else.

**Pill button** (`style-c`, `.btn`). Transparent fill, `1px` edge, `999px` radius, `12.5px` at weight
`500`, padding `9px 14px`, `inline-flex` with `6px` gap, `16px` icons that inherit the text colour.

**Filled button** (`.btn.pri`, `.btn.on`, `.go`). `--d-fill` background, same-colour edge so it reads
as one shape, `--d-ink` text at weight `700`, padding `9px 16px`, `999px` radius.

**Row button** (`.card .btn` that is not filled). No outer border, `border-bottom: 1px` hairline,
no radius, padding `14px 2px`, `15px` at weight `700`, full width, text aligned to the start,
`min-height: 56px`, last row in a card drops the hairline.

Every button, including chips and submit inputs, also gets the theme edge from the rule in section
2. The header's icon buttons are the one exception: `style-c` removes their ring.

## 6. Cards and rows

- Generic card: `1px solid var(--d-line)`, `12px` radius, transparent background, no shadow.
- Lesson and part cards become rows: transparent, no border, `border-bottom: 1px` hairline, no
  radius, padding `14px 2px`, `min-height: 68px`. The title is `17px` at weight `700`, the numeral
  above it is `11px` at weight `500` in `--d-muted`, the subtitle below is `11.5px` in `--d-muted`.
- Inputs: `1px solid var(--d-line)`, `12px` radius, `13px`, padding `10px 12px`, transparent fill.
- Section label (`.secnum`): `12.5px` at weight `700` in `--d-acc`.
- Small print (`.note`, `small`): `13px`, `line-height: 1.55`.

## 7. Type

**Family** (`identity`, the inline style block in `index.html`): `"IBM Plex Sans Arabic", "IBM Plex
Sans", NEM, CairoVar, Cairo, system-ui, sans-serif`, with emoji fallbacks. It is self-hosted, not
fetched from a CDN: seven `woff2` files under `/vendor/`. `plexar-400/500/700.woff2` cover the
Arabic range (U+0600-06FF and the Arabic presentation forms), `plexlat-400/500/700.woff2` cover
Latin, and `noto-emoji.woff2` covers symbols.

Where the face is actually declared matters. `css/app-66770de752.css` carries only the Latin display
families (IBM Plex Mono, Space Grotesk, Source Serif 4, Newsreader, Inter, IBM Plex Sans), and
`stylec2.css` declares no `font-family` at all. The Arabic face comes from the identity layer in
`index.html`, which sets `--font` with `!important` on `:root:root:root` and applies it to `html,
body,button,input,select,textarea`. A screen that puts one of the Latin families on an element that
contains Arabic drops that text to the device font.

Checked in Chrome against the live site on 2026-12-14: `body` computes to the stack above, the 400
and 700 Arabic faces are requested and return 200, and every Arabic string on the home page resolves
to the same stack.

**Weights**: `400`, `500` and `700` ship. The interface works in two of them: body and metadata at
500, headings and row titles at 700. Nothing in the interface uses 900.

**Quran text** keeps its own faces and never uses the interface font: `hafs18`, then `"Amiri Quran"`,
`"Traditional Arabic"`, serif, at `line-height: 2.7` in the mushaf and `2` to `2.4` in the reading
views.

**Scale** (`style-c`):

| Role | Size | Weight | Line height |
| --- | --- | --- | --- |
| Page title (h1) | `26px` | 700 | `1.3` |
| Section title (h2) | `20px` | 700 | `1.35` |
| Card title (h3) | `16px` | 700 | `1.4` |
| Row title | `17px` | 700 | default |
| Body | `15px` | 500 | `1.55` |
| Button | `12.5px` | 500 (700 filled) | `1.4` |
| Section label | `12.5px` | 700 | default |
| Note, caption, breadcrumb | `13px` | 500 | `1.55` |
| Metadata, subtitle | `11.5px` | 500 | default |
| Numeral, tab label, smallest label | `11px` | 500 | default |
| Chip, header icon | `12.5px` | 600 | default |

The owner asked for a bigger, heavier, roomier small-text pass on 2026-12-11, and that is where the
`11.5px` to `13px` floor comes from: nothing in the interface is smaller than `10.5px`, and the
`10.5px` size is confined to the header's language and account chips, the stat labels under the home
numbers, and the question-bank numerals.

## 8. Language and direction

- The interface is English and Arabic, switched by the EN/AR toggle in the header. The toggle
  switches the whole app, and the app sets `dir` on the root element: `rtl` for Arabic, `ltr` for
  English (owner, 2026-11-26).
- Quran, qira'at, hadith and tafsir stay Arabic whatever the toggle says (owner, 2026-11-26).
- Medical content is English only (owner, 2026-12-05).
- One language per table: an Arabic table is all Arabic, an English table all English, no mixing
  (owner, 2026-11-30).
- Digits are Western, `0` to `9`, not Arabic-Indic (owner, stated for the native Android build on
  2026-12-11).
- Names never change to fit a look. Every name from the old version stays letter for letter (owner,
  2026-12-10).

## 9. Bidi

Direction on the root element is not enough. Inside a right-to-left run, a neutral character takes
its direction from its neighbours, so a comparison sign or a unit can render on the wrong side of
the numbers even when the paragraph is correctly RTL. This is not a CSS bug and no paragraph-level
`dir` fixes it.

The rule: **any run that mixes Arabic with a neutral character, a number, or a Latin token gets its
own isolate.**

- Markup: wrap the run in `<bdi>` or in a `<span dir="ltr">` / `<span dir="rtl">` that states the
  direction of the content, not of the sentence.
- Text without markup: wrap it in `U+2068 FIRST STRONG ISOLATE` and `U+2069 POP DIRECTIONAL
  ISOLATE`, for example `\u2068> \u2069` or `\u20683 > 2\u2069`.

Worked example, the case that cost a rebuild: a comparison like `أ > ب` inside an Arabic paragraph.
The `>` is neutral, and its two neighbours are Arabic letters, so it takes the right-to-left
direction and appears where an Arabic reader does not expect it. `أ \u2068>\u2069 ب` keeps the sign
where it was written. The same applies to `+`, `-`, `±`, `=`, `≤`, `≥`, `<`, `>`, to a number with a
unit (`5 mg`), and to a Latin abbreviation dropped into Arabic text.

Where it stands in the shipped code: there is no isolate helper and no `unicode-bidi` rule anywhere
in the app today. `js/app.js`, `css/app-66770de752.css` and `index.html` contain zero `U+2068` /
`U+2069` characters and no `unicode-bidi` declaration; the app sets `dir` on the root and uses nine
literal `dir="rtl"` fragments, nothing finer.

The bidi fix in flight does not live in the app. It is applied to the card text itself, so the
isolates travel with the data and hold whatever the CSS says. Checked on 2026-12-14, the live
`practical/data.json` carried no isolates yet, so until that deploy lands the rule below is the only
protection a screen has. A new screen applies it to its own markup; it cannot assume a helper exists.

## 10. What a new screen must do

- Write against `--d-*` tokens. Never `--accent`, `--bg`, `--card`, `--text`: those still resolve to
  the old teal palette and will read as a foreign screen.
- Take the theme from the two token sets in section 2 and check both. If a colour is hardcoded, it
  is wrong in one of the two themes.
- Use one of the three button shapes in section 5. No new button shape, no shadow, no gradient.
- Cards: hairline border, `12px` radius, no fill beyond `--d-card`.
- Rows: the numbers in section 6. A row is `56px` for a button and `68px` for a lesson or part.
- Type: the scale in section 7, weights 500 and 700 only.
- Every button and every list row gets the theme edge (section 2).
- PDF and Video keep gold and violet, in both themes.
- Any Arabic run that carries a neutral character, a number or a Latin token gets an isolate
  (section 9).
- Keep the names. If the screen is a new version of an old one, the labels are the old labels.

## 11. Inconsistencies in what ships

Listed, not resolved. Nothing here is a decision for this document.

1. **The lime is two colours.** Web `--d-acc` and `--d-fill` are `#C8FC3C` (`style-c`); the Android
   native app's `accent` is `#C8FF3D` (`android`). Same for the surfaces: background `#08070A`
   against `#08080A`, card `#100F14` against `#101014`, line `#1B1A20` against `#1C1C21`, text
   `#F3F3F2` against `#F2F2F0`, muted `#ADACB4` against `#A9A9B2`.
2. **Two radius scales.** `identity` defines `6 / 10 / 14px`; `style-c` hardcodes `999px` pills,
   `12px` cards, `9px` logo, `10px` icon buttons. Nothing maps one to the other.
3. **The admin panel is not Style C.** Its tokens are navy and teal: `--bg #0b1d23`, `--card
   #132831`, `--acc #2dd4bf`, `--fg #e2e8f0` (`panel`). The app it controls is black and lime.
4. **The drama section brings its own palette.** `drama.css` sets `--dr-bg #0c0f14`, `--dr-accent
   #e0b45c`, `--dr-radius 16px`, `font-family: 'Cairo'` and `direction: ltr` by default with a
   `.dr-rtl` class for Arabic, instead of the app's tokens and root direction.
5. **Android has one theme.** `values/` holds a single Style C palette and there is no `values-night`,
   so the native build has no day version while the rule is a day and a night version.
6. **The PDF and video colours are defined twice.** An earlier block in `style-c` gives the light
   theme `--d-pdf #8A6A12` and `--d-vid #5B3FD1`; a later block sets `#C9A227` and `#7C5CFF` for
   both themes and wins. The first pair is dead.
7. **Two body line-heights.** `identity` sets `1.7`; `style-c` sets `1.55` and wins.
8. **Two header treatments.** `identity` paints a navy band with a flat green logo and rectangular
   chips; `style-c` repaints it to the page background with a lime logo, `9px` radius, and pill
   chips. Only the second is visible.
9. **The font he approved is not in the product.** See the open item in section 12. The shipped
   surfaces do not agree with each other either: the site loads IBM Plex Sans Arabic, the Android APK
   carries no font files at all, and the admin panel names Noto Naskh Arabic in its stack without
   shipping it.
10. **Dead theme data still ships.** The page still carries the old teal `:root` block and a list of
    theme presets (`T4b` Ocean Glass, `T7` Violet Night and others) that no picker exposes. A screen
    that reads `--accent` gets teal, not lime.

## 12. Open item: the font he approved is not in the product

On 2026-12-10 the owner asked for the typeface from the app-tour reel, exactly
(`عاوز الخط زي الفيديو`). It was identified at the time as Noto Naskh Arabic Bold, and he answered
(`جامده`). That face is not in the product on any surface.

What each surface actually loads, checked on 2026-12-14:

| Surface | Arabic face that renders | How it was checked |
| --- | --- | --- |
| Site | IBM Plex Sans Arabic 400 and 700, from `/vendor/plexar-400.woff2` and `-700.woff2` | Chrome against the live site: `body` computes to the IBM Plex stack, both Arabic faces are requested and return 200, and every Arabic string on the home page resolves to that stack |
| Windows | the same face, because the shell loads the live site (`winapp/main.js` loads `https://mye-med.pages.dev/`) | the shell's source |
| Android, shipped (9.0.86) | the device's own Arabic font | unzipped the APK: zero `.woff2`, `.ttf` or `.otf` files inside it, while the bundled page asks for `/vendor/plexar-400/500/700.woff2`; there is no `data:` font inlining either |
| Android, native (held back) | the system face: the layouts set `android:fontFamily="sans-serif-condensed"` and there are no font resources | `android-native/app/src/main/res/layout` and `res/values` |
| Admin panel | Segoe UI, Tahoma, system-ui, with `"Noto Naskh Arabic"` named as a fallback that exists only if the device has it | the font stack in `panel/index.html`, no `@font-face` |

Noto Naskh Arabic Bold exists nowhere in the product: no `@font-face` on the site, no file in the
APK, and `/vendor/notonaskh-ar-400-700.woff2` returns 404. The name survives in two places that do
not load it: a dead home layout in `index.html` (`body.on-home[data-ly="L4"]`, from the
layout-picker era) and the panel's font stack.

So the question for him is not "which font do you want". It is "the face you approved on 10 December
is not in the app: do we bundle Noto Naskh Arabic Bold, or keep IBM Plex Sans Arabic and change the
record". That is his decision, and this document does not make it.

The Android gap stands on its own as a defect: the APK ships no fonts at all, so Android renders in
the device face while the site renders in IBM Plex Sans Arabic, and the two do not match.
