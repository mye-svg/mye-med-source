# The 99-index warm loop: deferred past first-screen-interactive

Date: 19 Dec 2026. Owner decision, recorded rather than acted on.

## What the loop is

On a cold open the app warms 99 catalogue index files: 962 KB gzipped in total. The
warm-up exists so that opening a part does not pay for a fetch at the moment the student
taps it. It runs on the same thread that draws the first screen.

## The decision

Defer the loop until after first-screen-interactive. The first screen must be painted
and interactive before any warm-up work starts, even though that means a part opened in
the first few seconds fetches its index on demand.

## Why it is deferred and not measured first

There is no phone on this box. Any parse or fetch timing produced here would be a
desktop-core extrapolation, and a scheduling change made on an extrapolated number is
the kind of change that is later found to have made a slow phone slower. The cost of
deferring is a single fetch on a first tap; the cost of getting the scheduling wrong on
a real device is the whole cold open.

## What would reopen it

A measurement from a real mid-range Android phone: time to first-screen-interactive with
the loop where it is, against the same build with it deferred. Until that exists, this
stays a recorded deferral and not a pending task.

## Not done, deliberately

No code was changed for this. The loop is where it was.
