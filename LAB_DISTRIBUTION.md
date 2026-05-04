# ETC Lab Linkam T95 / FTIR600 Internal Distribution Guide

This guide is for internal ETC Lab users running the Linkam T95 controller with
the FTIR600 stage.

## What To Send Users

For Mac users with Apple Silicon Macs:

- `ETC-Linkam-T95-FTIR600-macOS-arm64.dmg`

For Windows users:

- `ETC-Linkam-T95-FTIR600.exe`

Keep source code in GitHub. Put packaged `.dmg` and `.exe` files in GitHub
Releases rather than committing them directly to the repository.

Do not distribute an older `ETC-Linkam-T95-PE.exe` binary as an FTIR600 build.
That older name was used during early Peltier-oriented testing and may contain
the wrong safety limits unless it has been rebuilt from the current source.

## Safety Defaults In This App

The app is configured for FTIR600 use:

- Target temperature: `-195..600 C`
- Heating ramp: `0.1..150 C/min`
- Cooling ramp: `0.1..100 C/min` when target is below the current measured temperature
- Hold countdown starts once measured temperature is within `0.5 C` of target

Before high-temperature or below-ambient runs, confirm the FTIR600 setup,
window material, sample holder, sample, purge/water/LN2 setup, and local lab
procedure are appropriate for the selected temperature and ramp.

## Before First Use On A Computer

1. Confirm the T95 controller is powered on and connected to the FTIR600 stage.
2. Confirm the USB-RS232 adapter is plugged into the computer.
3. Confirm the RS232 cable is the correct cable for Linkam serial use.
4. Confirm the stage cooling or heat rejection setup required for the experiment is running.
5. Start with a low-risk test, for example `25 C`, `1 C/min`, and `1 min` hold.

## macOS Install

1. Open the `.dmg`.
2. Drag `ETC-Linkam-T95-FTIR600.app` into `Applications`.
3. On first launch, if macOS blocks the app, control-click the app and choose `Open`.
4. If macOS still blocks it, open Terminal and run:

```bash
xattr -dr com.apple.quarantine /Applications/ETC-Linkam-T95-FTIR600.app
```

5. Launch the app and wait for auto-connect, or click `Rescan`.

Expected connection text on this lab setup is similar to:

```text
Connected to /dev/cu.usbserial-AB0JGYLK / 19200
```

The exact `/dev/cu.usbserial-...` name may differ by USB adapter.

## Windows Install

1. Copy `ETC-Linkam-T95-FTIR600.exe` to a local folder.
2. If Windows shows SmartScreen, choose `More info` then `Run anyway`.
3. If the file is blocked, right-click the `.exe`, open `Properties`, and choose `Unblock` if the checkbox appears.
4. Launch the app and wait for auto-connect, or click `Rescan`.

Expected connection text is similar to:

```text
Connected to COM5 / 19200
```

The COM number may differ by computer.

## Logging

CSV logging is off by default.

1. Click `Choose...` and select a `.csv` file path.
2. Confirm `Log temperature to CSV` is checked.
3. The CSV includes timestamp, temperature, target, and phase.

On macOS, the default log location is the user's `Documents` folder.

## Common Problems

### App Says No Linkam Controller Found

Check:

- T95 controller power.
- USB-RS232 adapter is plugged in.
- RS232 cable is connected to the T95 RS232 port.
- Correct Linkam serial cable is used.
- No other app is using the serial port.
- Click `Rescan` after reconnecting cables.

For macOS, Terminal can list serial ports:

```bash
ls -l /dev/cu.*
```

For Windows, check Device Manager under `Ports (COM & LPT)`.

### USB Adapter Appears But Temperature Does Not Update

Check:

- T95 has finished booting.
- RS232 cable is fully seated.
- Correct baud rate is `19200`.
- Close other software that may have opened the same port.
- Unplug and reconnect the USB-RS232 adapter, then click `Rescan`.

### Rate Or Target Is Rejected

The app rejects values outside the FTIR600 safety envelope listed above. If a
future lab setup uses a different Linkam stage, update the software limits to
match that stage's datasheet before distributing a new build.

### macOS Says The App Is Damaged Or Cannot Be Opened

This usually means Gatekeeper quarantine is still present on an internal,
non-notarized build. Run:

```bash
xattr -dr com.apple.quarantine /Applications/ETC-Linkam-T95-FTIR600.app
```

Then control-click the app and choose `Open`.

## Internal Release Checklist

Before sending a new build to multiple users:

1. Confirm the source code matches the intended stage, currently FTIR600.
2. Run syntax checks:

```bash
python3 -m py_compile linkam_t95_gui.py linkam_t95_rs232.py
```

3. On macOS, build the DMG:

```bash
./build_macos_dmg.sh
```

4. Verify the DMG:

```bash
hdiutil verify dist/ETC-Linkam-T95-FTIR600-macOS-arm64.dmg
```

5. On Windows, rebuild the EXE on a Windows computer:

```powershell
.\build_windows_exe.ps1
```

See `WINDOWS_HANDOFF.md` for the full Windows continuation checklist.

6. Test connection to the real T95/FTIR600 setup on each operating system being released.
7. Record which computer, OS, USB adapter, serial port, and package file were tested.
8. Upload source to GitHub.
9. Upload verified `.dmg` and freshly rebuilt `.exe` files as GitHub Release assets.
10. Send users the release link plus this guide.

## Suggested GitHub Release Notes

Use a version tag such as:

```text
v2026.05.04-ftir600
```

Suggested release notes:

```text
Internal ETC Lab build for Linkam T95 / FTIR600.

Includes:
- macOS Apple Silicon DMG
- Windows EXE if rebuilt on Windows from this source
- FTIR600 limits: -195..600 C, heating up to 150 C/min, cooling up to 100 C/min
- Auto-scan for USB-RS232 Linkam controller at 19200 baud

First launch on macOS may require control-click > Open because this internal
build is not Apple-notarized.
```
