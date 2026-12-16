# The two shells

`site/index.html` (10,648,387 bytes, sha256 22a03d79...) is the shell the repo has held since
commit 673f555 on 6 Dec 2026. **Production does not serve it.**

`site/index.live.html` (662,330 bytes, sha256 8f23af31c810fa451d3eee0bc1b9f2585bf992ecde6d578284e422506ffddb5f)
is the shell production actually serves, committed byte for byte from the deploy tree on
16 Dec 2026 so that the only remaining copy of what students load is not a temp directory.
It links js/app.js externally and carries 101 script tags; the older one inlines differently
and carries 35.

Which of the two should be the site's shell is a product decision, not a build detail. Until
that decision is made, do not edit either one expecting the change to reach students: a change
to `site/index.html` reaches nothing, and a change to `site/index.live.html` reaches production
only if it is also copied into the deploy tree before a deploy.
