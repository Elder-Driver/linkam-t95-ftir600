# Security Policy

## Supported versions

Only the latest code on the `main` branch and the latest GitHub Release are
maintained.

## Reporting a problem

Use GitHub Issues for non-sensitive bugs and safety concerns:

https://github.com/Elder-Driver/etc-linkam-t95-ftir600/issues

Do not post private credentials, unpublished experimental data, personal
information, or sensitive laboratory details in a public issue. If a report
contains sensitive information, share only a minimal public summary and contact
the maintainer through the appropriate ETC Lab channel.

## Safety-sensitive reports

Please report issues promptly if they could cause:

- unintended heating or cooling;
- failure to stop a program;
- incorrect temperature, rate, or hold-time display;
- incorrect serial-port selection;
- browser disconnect behavior that leaves the controller running;
- exposure of raw instrument commands in the normal operator interface.

## Operating assumptions

This project is designed for local operator control of a Linkam T95 / FTIR600
setup. It does not provide remote supervision, access control, interlocks,
certified safety functions, or emergency-stop hardware. Laboratory safety must
come from the instrument setup, operator procedure, and local controls.
