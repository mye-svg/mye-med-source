# Windows build CI (inactive until installed)

`win-build.yml` builds the two Windows deliverables from the real shipped shell
(`desktop/shipped-9.0.43/`, the source recovered from the 9.0.43 NSIS exe and MSIX):

* `MYE_N-<ver>-x64.msix` — electron-packager output + `AppxManifest.xml` + `msix-assets/`, packed with `makeappx`
* `mye-med-windows-setup-<ver>.exe` — NSIS installer from electron-builder

Both are then checked by `android-app/tools/check_win.py` (the same gate the shipped
9.0.43 packages pass) and uploaded as one artifact.

## To activate

1. Copy this file to `.github/workflows/win-build.yml` in the repo and push.
   Creating files under `.github/workflows` needs a token with **Workflows: Read and write**
   (otherwise GitHub answers: "refusing to allow a Personal Access Token to create or update workflow").
2. Push a change to `desktop/ci/version.txt` (currently `9.0.65`). The workflow triggers on push.
   Running it by hand (`workflow_dispatch`) additionally needs **Actions: Read and write**.

## Facts baked in

| item | value | source |
| --- | --- | --- |
| Identity Name | `MYEN.MYEN` | shipped 9.0.43 MSIX manifest |
| Publisher | `CN=D998CF7D-D70D-46BD-B1C2-8C1610D42885` | same |
| Architecture / MinVersion | x64 / 10.0.19041.0 | same |
| Capabilities | runFullTrust, internetClient | same |
| Electron | 45.5.0 (Chrome 156.0.8078.109) | strings in the shipped `MYE_N.exe` |
| Store shell | `main-store.js` copied over `main.js` | 3-line diff vs the NSIS build: Store build returns early in `setupUpdater` |

## Not verified

The workflow has never run: there is no Windows builder here, and the repo token cannot
create files under `.github/workflows`. The two steps most likely to need a nudge are the
electron-builder NSIS flags (the shipped installer's exact flags are not recoverable from the
binary) and the `makeappx` discovery path (it searches `Windows Kits\10\bin\*\x64`).

The MSIX this produces is unsigned. The Store signs Store submissions itself; a sideload
install needs a local `signtool` signature.
