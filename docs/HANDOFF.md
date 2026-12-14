# Project handoff

Last updated: 2026-12-14

Web console refresh: matching Connect/Disconnect controls, dark monitor and
light controls, inline Setup & safety below logging. Chrome mock checks passed:
Stop with help open, manual/auto pump, hold countdown, CSV download/clear,
unsupported browser and 320–1440 px layout. No physical instrument tested.

Production: Workers Builds tracks main at the repository root, no build command.
Worker linkam serves web/ only. wrangler.jsonc supplies the missing compatibility
date and Worker name. Checked JSON and static entry point; verify live after CI.

### Experimental LN₂ pump panel

Desktop retains the advanced panel. Web now has a dedicated visible panel
below Stop with Auto/Manual and − / numeric input / +. Explicit Apply only.
Chrome mock verified 7 → 6 → 7 and Auto sent Pa only, apart from T polling.
Removed the web demo including the query parameter. Chrome with an injected
serial mock: checked bounds, Enter isolation, manual and auto writes, hold,
Stop, CSV and clear, desktop and narrow views. No hardware used.
DESY mapping: Pa or Pm then P + ASCII(48 + level); T byte 2 minus 128
reported only in 0–30. No response interrupts the sequence; nonempty responses
are not proof of acceptance. No change to temperature limits or program commands.
Python compilation and mocked Tk/Chrome serial tests passed (manual 30, Auto,
missing reply). Chrome demo: chart, Start/Stop, hold countdown, logging, CSV
download, clear, unsupported notice and 1215/375 px overflow checks passed.
Before release, verify pump model, mode, replies, speed readback and Stop behavior
on real equipment. No real hardware used; desktop packages not rebuilt.

## Current objective

Add a static Web Serial controller for the Linkam T95 / FTIR600 and prepare it
for Cloudflare Pages without disrupting the existing Python desktop builds.

## Repository strategy

- One GitHub repository remains the source of truth.
- Desktop implementation stays at the repository root.
- Browser implementation lives under `web/` and has no Python dependency.
- Protocol and safety changes must be reconciled across both implementations.
- Platform builds and deployments use separate branches/threads when active,
  then merge through GitHub.

## Current branch

`codex/web-controller`, created from `main` at commit `a948a17`.

## Decisions

- Web UI uses no framework or build step so Cloudflare Pages can serve `web/`
  directly.
- Hardware access uses Web Serial locally at `19200 8N1`; Cloudflare never
  receives serial data or commands.
- Hardware mode supports desktop Chrome/Edge. For offline tests inject a mock
  Web Serial port in a test browser only.
- CSV readings stay in memory until the operator downloads or clears them.
- The existing desktop app remains the fallback until real-hardware browser
  testing is complete.

## Test results

- 2026-07-02: `python3 -m py_compile linkam_t95_gui.py linkam_t95_rs232.py` passed.
- 2026-07-02: `git diff --check` passed.
- 2026-07-02: protocol checks passed for positive/negative temperature
  parsing, command scaling, heating/cooling limits, missing values, and CSV
  quoting.
- 2026-07-02: Chromium Demo mode passed at the default desktop viewport with
  no console errors. Temperature updates, chart rendering, Start, Stop,
  validation, disconnect state, logging, and clear controls were exercised.
- 2026-07-02: responsive check passed at `390 × 844`; overview and workspace
  panels stack correctly and the page has no horizontal overflow.
- 2026-07-30: compact-layout check passed at `1280 × 720` and `390 × 844`.
  The non-actionable operating-envelope card was removed, the current-temperature
  display and chart were reduced, the program workspace begins higher on the
  desktop screen, and neither viewport had horizontal overflow or console errors.
- 2026-07-30: macOS detected `/dev/cu.usbserial-FTEKNV8S`; the Python helper
  opened it at `19200 8N1` and issued one read-only `T` status query, receiving
  a valid T95-style packet with temperature `26.3 °C`. This is not a browser
  Web Serial validation and did not send a program, rate, target, or Start command.
- 2026-07-30: redesigned the Web Serial UI as a two-column workbench: live
  temperature and history on the left, compact ramp-and-hold controls on the
  right, and logging in a bottom utility row. Browser checks passed at
  `1440 × 1024` and `390 × 844` with no horizontal overflow. Demo mode showed
  temperature data, a chart, and enabled Start/Stop with no console errors;
  it sends no serial commands. The visual QA record is in `design-qa.md`.
- 2026-07-31: pushed the workbench redesign to GitHub and changed
  `Elder-Driver/linkam-t95-ftir600` visibility to public. Confirmed the
  Cloudflare custom hostname `https://linkam.aaa.codes/` resolves to the web
  controller and serves the current static Web Serial UI. Cloudflare still
  serves static files only; serial traffic remains local to the operator's
  browser.
- 2026-08-01: added public-release safety and open-source documents:
  `LICENSE`, `DISCLAIMER.md`, `NOTICE.md`, `SECURITY.md`,
  `CONTRIBUTING.md`, and GitHub issue templates for normal bugs and
  safety-sensitive reports. README files now point users to the safety,
  trademark/non-affiliation, warranty, and reporting guidance.
- 2026-08-01: renamed the public GitHub repository to
  `Elder-Driver/linkam-t95-ftir600`, updated the local `origin` remote,
  GitHub description, and public-facing documentation links. Existing
  software/package names were not renamed.
- Browser automation could not capture the Blob download event even though the
  Download button became enabled and produced no console error. Manually verify
  the downloaded CSV file in Chrome/Edge before treating logging as validated.
- Real T95/FTIR600 hardware has not been tested from the browser.

## Required real-hardware validation

- [ ] Windows + Chrome/Edge + lab USB-RS232 adapter
- [ ] macOS + Chrome/Edge + lab USB-RS232 adapter
- [ ] Temperature packet parsing matches the desktop app
- [ ] Start sequence sends rate, target, and start commands correctly
- [ ] Manual Stop and automatic Stop after hold both work
- [ ] CSV data matches observed temperature and phase

Record the date, computer, OS, browser version, adapter, serial port, and package
or commit tested when completing an item.

## New-thread startup prompt

Use this at the beginning of each Windows, macOS, or web thread:

```text
Read AGENTS.md and docs/HANDOFF.md first. Then run git status, report the current
branch and latest three commits, confirm the working tree is safe to edit, and
continue only the platform task assigned to this thread. Preserve unrelated
changes. Run the required checks, review the final diff, and update
docs/HANDOFF.md with decisions, test results, and unfinished work before handoff.
```

## Next steps

1. Manually inspect one downloaded CSV in desktop Chrome/Edge.
2. Test the Web Serial workflow on the real controller.
3. In desktop Chrome or Edge, open `https://linkam.aaa.codes/` and test the
   Web Serial workflow on the real controller.
