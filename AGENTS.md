# Repository instructions

## Scope

This repository contains two clients for the same Linkam T95 / FTIR600:

- Python/Tkinter desktop app at the repository root.
- Static Web Serial controller under `web/`.

Keep both clients in this repository so protocol behavior, safety limits, and
operator documentation stay aligned. Do not make one client depend on the
other at runtime.

## Safety and protocol rules

- Treat all control commands as hardware-affecting changes.
- Preserve the FTIR600 limits unless an authoritative stage specification and
  an explicit user request justify changing them: target `-195..600 °C`,
  heating `0.1..150 °C/min`, cooling `0.1..100 °C/min`, hold tolerance `0.5 °C`.
- Do not expose raw commands, heat/cool overrides, or pump controls in either
  normal operator interface.
- Keep Stop available whenever a controller is connected.
- Do not silently disconnect a browser while a program is active. Send Stop
  first and preserve an actionable error state if Stop fails.
- Never claim hardware validation unless the change was tested with the real
  T95/FTIR600 and the computer/OS/adapter are recorded in `docs/HANDOFF.md`.
- Cloudflare serves static files only. Never route serial commands through a
  Worker or remote backend.

## Required checks

After Python changes:

```bash
python3 -m py_compile linkam_t95_gui.py linkam_t95_rs232.py
```

After web changes:

```bash
python3 -m http.server 8788 --directory web
```

Then open `http://localhost:8788/?demo=1` in a Chromium browser and verify:

- no console errors;
- responsive layout at desktop and mobile widths;
- demo temperature chart updates;
- Start, Stop, hold countdown, logging, clear, and CSV download work;
- unsupported browsers see the compatibility notice.

For protocol changes, compare `web/protocol.js` against
`linkam_t95_rs232.py` and update both clients or document why they differ.

## Repository hygiene

- Work on a feature branch; do not develop directly on `main`.
- Before switching computers, update `docs/HANDOFF.md`, commit, and push.
- Do not commit `.venv`, `dist`, packaged binaries, drivers, logs, CSV output,
  local credentials, or Cloudflare account files.
- Keep build scripts and dependency manifests in Git.
- Use separate Codex threads for Windows, macOS, and web deployment work. Each
  new thread must begin by reading `AGENTS.md` and `docs/HANDOFF.md`, then
  checking `git status`, the current branch, and the latest commits.

## Completion standard

A change is complete only when relevant checks pass, the diff is reviewed,
user-facing documentation is current, and remaining real-hardware or
platform-specific validation is recorded in `docs/HANDOFF.md`.
