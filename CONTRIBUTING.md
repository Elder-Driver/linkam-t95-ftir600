# Contributing

Thank you for helping improve this controller. Because this project can affect
real laboratory hardware, changes must be reviewed with safety in mind.

## Before changing control behavior

Open an issue before changing any behavior that affects:

- serial command generation or parsing;
- target temperature, ramp rate, hold time, or stop behavior;
- connection, disconnection, or browser-close handling;
- exposed controls in the normal operator interface;
- FTIR600 safety limits.

Do not add raw command entry, pump controls, heat/cool override controls, or
other low-level controls to the normal operator interface.

## Required checks

For web changes, run a local static server and test desktop Chrome or Edge:

```bash
python3 -m http.server 8788 --directory web
```

For Python changes, run:

```bash
python3 -m py_compile linkam_t95_gui.py linkam_t95_rs232.py
```

Record any real-hardware validation in `docs/HANDOFF.md`, including computer,
operating system, serial adapter, and exactly what commands were tested.

## Reporting sensitive information

Do not post credentials, unpublished experimental data, private device details,
or personal information in public issues or pull requests.
