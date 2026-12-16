# Deploys now exceed the 120-second tool window

16 Dec 2026. `tools/deploy/pages_deploy.sh` (both stages and the `--manual` recovery path)
takes longer than the 120-second window a single tool call gets. Two attempts were killed
mid-upload and landed nothing; the third completed only because wrangler itself finished
inside the window.

## What that costs

A killed deploy is not a no-op and not a rollback: it is whatever wrangler had uploaded when
it died. On 16 Dec a chained gates+seal+deploy call died with static files uploaded and no
Functions bundle, and every proxied route answered the site's static 404 for two hours while
the platform was also degraded. Chaining stages into one call is how that happened.

## The fallback that keeps the guarantee

Run wrangler from inside the deploy tree:

    cd /tmp/msk22 && CLOUDFLARE_API_TOKEN=$(cat /home/sandbox/.vault/cloudflare-api-token-677521/password) \
      /tmp/wr/node_modules/.bin/wrangler pages deploy . --project-name=mye-med --branch main --commit-dirty=true

`cd` into the tree is the whole point: wrangler resolves `functions/` from the working
directory, and deploying a tree path from somewhere else ships static files only. That is the
one thing the script exists to guarantee, so doing it by hand keeps the guarantee and drops
only the script's smoke checks - which then have to be made by hand.

## After any deploy, say which claim you are making

"Deployed" is wrangler's exit code. "Live" is a fetch of the served bytes with a cache-buster:
status, byte count, and the line you expect to find. The 16 Dec theme fix was accepted only
after `/` served the new boot script and a reload with `mmDark="0"` painted light.
