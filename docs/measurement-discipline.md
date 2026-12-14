# Measurement discipline (14 Dec 2026)

Written after a day when our own probing was a material part of an account's daily request
budget, and when three separate numbers were quoted that measured different things.

1. **No full-population sweep without the owner's word.** reader_coverage.py defaults to a
   sample of 60 parts (`--sample 0` for all 1,532). A sweep of the whole catalogue is 1,532
   Function invocations against a 100,000/day account limit.
2. **State the request budget before starting.** Say how many requests a run will make, in
   the report, before it runs. If the number is not obvious, it is not ready to run.
3. **A poll is two requests.** The outage watch does two HEADs per fire. Anything that
   multiplies into hundreds per fire is a sweep wearing a poll's clothes.
4. **Name the artefact measured.** Status code on which URL form, which tree, which
   population. "461 of 1,532" means: HEAD on /pf/<subj>/ch<N>/p<M>/merged_EN.pdf for the
   parts named in the live content-index.json. Any other form is a different number.
5. **A directory count is not a fetch.** When the two disagree, the fetch is the number.
6. **Cloudflare analytics has two separate datasets.** workersInvocationsAdaptive excludes
   Pages Functions; pagesFunctionsInvocationsAdaptiveGroups is where they are counted. Its
   only dimensions are scriptName, status, date and datetime - there is no path dimension,
   so a per-path split cannot be read from analytics.
