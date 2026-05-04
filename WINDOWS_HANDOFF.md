# Windows Handoff: Linkam T95 / FTIR600 Controller

This document captures the current state so the Windows build can be continued
on a Windows computer.

## Current GitHub Repository

Private repo:

```text
https://github.com/Elder-Driver/etc-linkam-t95-ftir600
```

Current release:

```text
https://github.com/Elder-Driver/etc-linkam-t95-ftir600/releases/tag/v2026.05.04-ftir600
```

Current release assets:

- `ETC-Linkam-T95-FTIR600-macOS-arm64.dmg`: current Mac build, rebuilt and verified on Apple Silicon.
- `ETC-Linkam-T95-PE.exe`: legacy Windows build uploaded temporarily. Do not treat this as the final FTIR600 Windows build.

## Why The Windows EXE Needs Rebuilding

The source code now targets the FTIR600 stage:

- Target temperature: `-195..600 C`
- Heating ramp: `0.1..150 C/min`
- Cooling ramp: `0.1..100 C/min` when target is below current measured temperature
- App/package name: `ETC-Linkam-T95-FTIR600`

The old `ETC-Linkam-T95-PE.exe` was built before the final FTIR600 packaging
cleanup. It was uploaded only so there is a temporary Windows binary available.
The correct Windows deliverable should be rebuilt from this repo and named:

```text
dist\ETC-Linkam-T95-FTIR600.exe
```

## On The Windows Computer

Install these first:

- Python 3.11 or newer
- Git
- GitHub CLI, `gh`: <https://cli.github.com/>

Then log in:

```powershell
gh auth login
```

Clone the repo:

```powershell
git clone https://github.com/Elder-Driver/etc-linkam-t95-ftir600.git
cd etc-linkam-t95-ftir600
```

Build the EXE:

```powershell
.\build_windows_exe.ps1
```

Expected output:

```text
dist\ETC-Linkam-T95-FTIR600.exe
```

## Quick Windows Validation

Before distributing the EXE:

1. Connect the T95 controller and FTIR600 stage.
2. Connect the USB-RS232 adapter.
3. Check Device Manager for the assigned COM port.
4. Run a read-only serial check:

```powershell
.\.venv-windows-build\Scripts\python.exe .\linkam_t95_rs232.py ports
.\.venv-windows-build\Scripts\python.exe .\linkam_t95_rs232.py find --timeout 1.5
```

Expected behavior:

- The USB-RS232 adapter appears as a COM port.
- The controller responds at `19200` baud.
- A temperature packet is printed.

Then launch:

```powershell
.\dist\ETC-Linkam-T95-FTIR600.exe
```

Expected GUI behavior:

- It auto-connects, or connects after clicking `Rescan`.
- Connection text is similar to `Connected to COM5 / 19200`.
- The displayed temperature updates.

Start with a low-risk test:

- Target: `25 C`
- Rate: `1 C/min`
- Hold: `1 min`

Do not run high-temperature or below-ambient programs until the FTIR600 setup,
windows, sample holder, sample, purge/water/LN2 setup, and local lab procedure
are confirmed.

## Upload The New Windows EXE To The Existing Release

After rebuilding and testing:

```powershell
gh release upload v2026.05.04-ftir600 .\dist\ETC-Linkam-T95-FTIR600.exe --repo Elder-Driver/etc-linkam-t95-ftir600
```

Optional: delete the temporary legacy EXE from the release after the new EXE is
uploaded and confirmed:

```powershell
gh release delete-asset v2026.05.04-ftir600 ETC-Linkam-T95-PE.exe --repo Elder-Driver/etc-linkam-t95-ftir600 --yes
```

## Files That Matter

- `linkam_t95_gui.py`: GUI app and FTIR600 safety limits.
- `linkam_t95_rs232.py`: serial communication helper and command-line diagnostics.
- `ETC-Linkam-T95-FTIR600-windows.spec`: PyInstaller Windows build config.
- `build_windows_exe.ps1`: Windows build script.
- `LAB_DISTRIBUTION.md`: user-facing internal lab distribution guide.
- `README.md`: project overview and build notes.

## Do Not Commit These

The repo already ignores these:

- `dist/`
- `build/`
- `.venv-*`
- `*.csv`
- `*.exe`
- `*.dmg`

Packaged apps should go in GitHub Releases, not in git commits.
