# Project handoff

Last updated: 2026-07-02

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
- Hardware mode supports desktop Chrome/Edge. Demo mode exists for UI testing
  without a controller.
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

1. Manually inspect one downloaded Demo CSV in desktop Chrome/Edge.
2. Test the Web Serial workflow on the real controller.
3. Connect the GitHub repository to Cloudflare Pages with output directory
   `web`, or perform a Direct Upload after hardware validation.
