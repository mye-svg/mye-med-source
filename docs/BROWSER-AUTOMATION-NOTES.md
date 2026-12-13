# Browser automation notes

Standing facts about driving the admin panel from an automated browser session.
Each one cost a run to learn once. Do not re-derive them.

## Click handlers do not fire in the automated browser

On the panel (`mye-ctl-…pages.dev`), a button's `onclick` does not run in the
automated cloud-browser session. Calling the same function from the page works.

Evidence, 2026-12-13, cache-busted load (`?cb=…`) of the signed-in panel:

- `#pp_month`, `#psecs`, `#pcodes` all exist in the DOM after load.
- `pFetch('state')` returns `ok:true` with the full config: 23 codes, 1 request,
  45 sections, 6 subscribers.
- `payLoad()` invoked directly returns clean and renders 23 rows in `#pcodes`,
  with the month price input reading `75`.
- Clicking the «🔄 تحديث» button that calls `payLoad()` leaves the card as it was.
- Clicking «🔄 اعرض الحالي» on the version card leaves that card unpopulated too.
  Two cards, same symptom, both work when the function is called.

So a click that appears to do nothing is the environment, not the page. An empty
card read from that browser is not evidence of a panel fault.

### What to do instead

Drive the panel by calling its functions or its API directly:

```js
// read state
var j = await pFetch('state');
// render the pay card
await payLoad();
// load the version card
await verLoad();   // whatever the button's onclick names
```

A same-origin `fetch('api/pay/state')` from the panel page works too.

## His clicks are real; a lease click is not

The owner uses that panel himself. His clicks work, which is why codes issued at
01:01 and 12:14 exist at all. Never change a control, or "fix" a card, on the
strength of a click that did nothing in an automated session. Reproduce through
the function or the API, and only believe a fault you can show that way.
