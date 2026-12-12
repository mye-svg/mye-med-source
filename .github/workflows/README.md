# Workflows

Two workflows. Read this before "fixing" a red run.

## `win-build.yml` — Windows installer

Runs on a push to the `build` branch, or by hand from the Actions tab.

- The build version comes from `desktop/ci/build-request.json` (`{"version": "x.y.z"}`), falling back to `desktop/ci/version.txt`.
- All electron-builder settings live in `desktop/shipped-9.0.43/package.json` under `build`. **Do not pass `-c.key=value` flags on the command line**: PowerShell splits `-c.key='value'` into two arguments, electron-builder then reads the second one as a config file path, and the exe step dies with `ENOENT ... .key=value`. That bug made this workflow fail on every run for its whole life.
- The exe is published to a release named `win-<version>` as transport, then it is deleted. The release the app actually updates from is `v<version>` on `mye-svg/mye-med`.
- On failure the last 300 lines of each log are committed to `desktop/ci/exe-build.log`, so a failure can be read without Actions:read.

## `android.yml` — Android APK

Runs on a push to `main`, or by hand.

**A red run here is expected whenever the tag already exists.** The last step publishes to `android-v<version>` and refuses to overwrite an existing tag (so it can never clobber the Windows release `v<version>`). If `android-v<version>` is already out, the build itself succeeds, `android-app/ci/last-run.json` is committed with every step at `success`, and only the publish step exits 1. That is the guard working, not a fault: bump the version before expecting a green run.
