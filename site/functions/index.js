// "/" has to be produced by a Function for the security headers to exist at all:
// Pages skips _headers for anything that passes through the Functions router.
// This handler just hands the request to the static asset and lets _middleware.js
// add the headers, so the root page matches every other page.
export async function onRequest({ request, next }) {
  return next();
}
