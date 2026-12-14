# Linkam T95 / FTIR600 Controller

This is a controller for the Linkam T95 / FTIR600 temperature stage.
There are three ways to use it:

## Safety First

This is an independent tool, not official Linkam software. It controls
real heating/cooling equipment. Use it only if you understand the instrument,
sample, window material, purge, cooling water, LN2 setup, and local lab safety
procedure.

The software is provided as-is, without warranty. Read
[`DISCLAIMER.md`](DISCLAIMER.md), [`NOTICE.md`](NOTICE.md), and
[`SECURITY.md`](SECURITY.md) before using or modifying it.

## Use The Web Version

Open this link in desktop Chrome or Edge:

<https://linkam.aaa.codes/>

Click `Connect device`, choose the USB-RS232 serial adapter, then use Start and
Stop in the page. The web page connects to the instrument from your own browser;
instrument data is not sent to Cloudflare.

## Download The Desktop App

Go to the GitHub Releases page:

<https://github.com/Elder-Driver/linkam-t95-ftir600/releases/latest>

Download the file for your computer:

- Windows: download the `.exe` file.
- Mac: download the `.dmg` file.

## What Is In This Repository

This repository keeps three operator-facing versions aligned in one place:

- Windows desktop app
- macOS desktop app
- Web Serial version

This repository also contains a static Web Serial controller in `web/`. The web
version is intended for desktop Chrome/Edge and can be hosted on Cloudflare
Pages; see `web/README.md`. The Python desktop app remains the operational
fallback until browser control has been validated on the real stage.

## License

The source code is released under the MIT License. See [`LICENSE`](LICENSE).

## Quick Start

Run the packaged app:

```text
dist\ETC-Linkam-T95-FTIR600.exe
```

Or, for development, double-click:

```text
start_linkam_gui.bat
```

Or run from PowerShell:

```powershell
cd "C:\Users\tervo-ad\Documents\New project 2"; python .\linkam_t95_gui.py
```

## Rebuild The EXE

The current EXE was built with PyInstaller:

```powershell
python -m PyInstaller --noconfirm --clean --onefile --windowed --name "ETC-Linkam-T95-FTIR600" --add-data "Flush-ETC-Lab-Logo-Transparent-Background-1024x242.png;." linkam_t95_gui.py
```

The checked-in spec file also includes the app icon and the high-quality resized GUI logo:

```powershell
python -m PyInstaller --noconfirm --clean ETC-Linkam-T95-FTIR600-windows.spec
```

The output file is:

```text
dist\ETC-Linkam-T95-FTIR600.exe
```

Or run the Windows helper script from PowerShell:

```powershell
.\build_windows_exe.ps1
```

For continuing the Windows build on another computer, see `WINDOWS_HANDOFF.md`.

## Build The macOS App And DMG

The macOS build must be created on a Mac. PyInstaller does not cross-compile a
Windows build into a macOS app.

From Terminal:

```bash
cd "/path/to/linkam-t95-ftir600"
chmod +x ./build_macos_dmg.sh
./build_macos_dmg.sh
```

The script creates a local build virtual environment, installs PyInstaller,
builds:

```text
dist/ETC-Linkam-T95-FTIR600.app
```

and packages:

```text
dist/ETC-Linkam-T95-FTIR600-macOS-<arch>.dmg
```

The `<arch>` value is usually `arm64` on Apple Silicon Macs. Build on an Intel
Mac as well if you need to support older Intel-only Macs.

### Gatekeeper / Developer Account Notes

A paid Apple Developer account is not required to build the DMG for personal or
internal lab use. Without a Developer ID certificate and Apple notarization,
macOS will warn that the app is from an unidentified developer.

For an unsigned/internal build, users can usually launch it by control-clicking
the app and choosing `Open` the first time. If macOS still blocks a copied DMG
or app, remove the quarantine flag:

```bash
xattr -dr com.apple.quarantine /Applications/ETC-Linkam-T95-FTIR600.app
```

For normal double-click installation with no scary warning on other Macs, sign
and notarize with Apple:

```bash
SIGN_IDENTITY="Developer ID Application: Your Name (TEAMID)" ./build_macos_dmg.sh
```

Then submit the DMG for notarization with `xcrun notarytool`.

## Development Launch

Double-click:

```text
start_linkam_gui.bat
```

Or run from PowerShell:

```powershell
cd "C:\Users\tervo-ad\Documents\New project 2"; python .\linkam_t95_gui.py
```

The GUI automatically scans USB-RS232 ports, finds the Linkam controller by sending a read-only status query, and connects to the first port that returns a valid temperature packet.

## GUI Controls

- Current temperature
- Live temperature plot, showing the last 15 minutes
- Target temperature in C
- Rate in C/min
- Hold time in minutes
- Start / Stop
- Optional CSV temperature logging

CSV logging is off by default. Use `Choose...` to select a save location; selecting a CSV file also enables logging.

### LN₂ pump (experimental)

Web: below Start/Stop, choose Auto or Manual. In Manual, use + / − or type a
level from 0 to 30. Only Apply sends the pump request.
Desktop source build: expand Advanced, select Auto or Manual 0–30 and press Apply.
The number beside the heading is the reported speed level, not measured flow or
mode confirmation. A dash means unavailable. No pump command is sent on connection.
Manual mode and speed are separate writes: a failure can leave manual mode active.
Verify both on the controller. Stop and disconnect do not explicitly restore Auto.
Hardware compatibility and reply behavior have not been verified.

## Safety Limits

The GUI currently enforces FTIR600-oriented limits:

- Target temperature: `-195..600 C`
- Heating rate: `0.1..150 C/min`
- Cooling rate: `0.1..100 C/min` when the target is below the current measured temperature
- Target tolerance for hold countdown: `0.5 C`

The hold timer is handled in software. The app sends rate, target, and start commands; then it watches the measured temperature. Once the measured temperature is within `0.5 C` of the target, the app starts the hold countdown. When the countdown finishes, the app sends Stop.

For the first real test, use a target near room temperature, for example `25 C`, and a rate of `1 C/min`. Confirm the FTIR600 cooling/water circulation setup and window/sample limits are appropriate before high-temperature or below-ambient programs.

## Command-Line Tools

List serial ports:

```powershell
python linkam_t95_rs232.py ports
```

Find the first T95-like response:

```powershell
python linkam_t95_rs232.py find
```

Read one status packet:

```powershell
python linkam_t95_rs232.py probe --port COM5
```

Monitor temperature and append to CSV:

```powershell
python linkam_t95_rs232.py monitor --port COM5 --interval 1 --csv readings.csv
```

Set rate, set target, and start manually:

```powershell
python linkam_t95_rs232.py set-rate --port COM5 1.0 --send
python linkam_t95_rs232.py set-limit --port COM5 25 --send
python linkam_t95_rs232.py start --port COM5 --send
```

Stop manually:

```powershell
python linkam_t95_rs232.py stop --port COM5 --send
```

Without `--send`, control commands run as dry runs and only print the command that would be sent.

## Serial Settings

The tested controller responded on:

- Port: `COM5` on this computer
- Baud rate: `19200`
- Data bits: `8`
- Parity: `None`
- Stop bits: `1`
- Command terminator: carriage return, `0x0D`

The app automatically scans USB serial adapters, so the controller can still be found if Windows assigns a different COM number later.

## Where The Instructions Came From

The low-level RS232 command mapping is not from an official Linkam protocol sheet. It is based on a public DESY T95 integration note that shows a working T95 interface and command mapping:

- DESY T95 interface notes: <https://hasyweb.desy.de/services/computing/hardware/node96.html>

Official Linkam documentation was used to confirm the higher-level operating concepts:

- Linkam FTIR600 page, showing the FTIR600 stage family and its temperature range: <https://www.linkam.co.uk/ftir600>
- Linkam FTIR stages brochure, showing FTIR600 heating/cooling rates up to `150 C/min`: <https://www.analytical-online.com/uploads/3/4/8/8/34882511/ftir_stages_-_linkam_product_brochure_v1.01.pdf>
- Linkam LINK Software User Guide, RS232 connection procedure and basic controls: <https://manualzz.com/doc/28375454/linkam-link-software-user-guide>
- Linkam SDK page, confirming Linkam supports T95/T96 control over USB and serial through the SDK: <https://www.linkam.co.uk/sdk>
- ESRF BLISS Linkam configuration example, showing Linkam TMS94/T95 RS232 use and `19200` as a documented optional baudrate: <https://bliss.gitlab-pages.esrf.fr/bliss/2.2.x/config_linkam.html>

Because the command set is inferred from third-party public implementations, the GUI uses only the minimum commands needed for normal temperature programs.

## RS232 Command Table

Each command is sent as ASCII followed by carriage return, `\r`.

| Command | Meaning | Scaling / Notes | Used by GUI |
| --- | --- | --- | --- |
| `T` | Read status packet | Response contains status bytes and temperature. The app parses bytes 6-9 as signed hex, then multiplies by `0.1 C`. | Yes |
| `R1<value>` | Set temperature rate | `value = rate_C_per_min * 100`. Example: `1.0 C/min` -> `R1100`. | Yes |
| `L1<value>` | Set temperature limit / target | `value = target_C * 10`. Example: `25 C` -> `L1250`. | Yes |
| `S` | Start temperature program | Starts ramping toward the current target at the current rate. | Yes |
| `E` | Stop | Used for manual stop and automatic stop after software hold time finishes. | Yes |
| `O` | Hold | Immediate controller hold command from DESY mapping. Not used because this app manages hold timing in software. | No |
| `H` | Heat override | Hidden from GUI to avoid confusing operator workflow. | No |
| `C` | Cool override | Hidden from GUI to avoid confusing operator workflow. | No |
| `Pa` | Pump automatic mode | Advanced only, experimental | Advanced |
| `Pm` | Pump manual mode | Advanced only, experimental | Advanced |
| `P<char>` | Pump speed | DESY maps speed `0..30` to `chr(speed + 48)`. | Advanced |

## Status Packet Parsing

The read command is:

```text
T\r
```

A typical response from this controller was:

```text
01 80 80 21 80 80 30 30 46 35 0D
```

The app currently parses it as:

- Byte 0: status
- Byte 1: error
- Byte 2: pump status
- Byte 3: general status
- Bytes 6-9: temperature as ASCII hex

Example:

```text
30 30 46 35 -> "00F5" hex -> 245 -> 24.5 C
```

## Project Files

- `linkam_t95_gui.py`: GUI controller with logo, live plot, auto-connect, hold timer, and CSV logging.
- `linkam_t95_rs232.py`: serial communication helper and command-line test tool.
- `start_linkam_gui.bat`: double-click launcher.
- `ETC-Linkam-T95-FTIR600-windows.spec`: PyInstaller Windows executable configuration.
- `ETC-Linkam-T95-FTIR600-macos.spec`: PyInstaller macOS `.app` bundle configuration.
- `build_macos_dmg.sh`: macOS build script that creates `.app` and `.dmg` outputs.
- `build_windows_exe.ps1`: Windows build script that creates the `.exe` output.
- `WINDOWS_HANDOFF.md`: exact handoff steps for rebuilding and uploading the Windows EXE.
- `Flush-ETC-Lab-Logo-Transparent-Background-1024x242.png`: bundled logo shown in the GUI header.
- `etc_lab_logo_display.png`: pre-resized high-quality GUI logo to avoid blurry runtime scaling.
- `etc_lab_icon.ico`: Windows executable and window icon generated from the bundled logo.
- `etc_lab_icon.icns`: macOS app icon generated from the Windows icon when building the DMG.
- `requirements.txt`: Python package dependencies.
