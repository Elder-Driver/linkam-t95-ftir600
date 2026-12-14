# Linkam T95 Web Controller

Static browser controller for the Linkam T95 / FTIR600. Cloudflare Pages only
serves these files; the browser communicates directly with the local USB-RS232
adapter through the Web Serial API.

## Safety and scope

This is an independent tool, not official Linkam software. It controls
real heating/cooling equipment through the operator's browser. Use it only if
you understand the instrument, sample, window material, purge, cooling water,
LN2 setup, and local lab safety procedure.

The page is static and hosted at <https://linkam.aaa.codes/>. Serial
communication stays local between the browser and the USB-RS232 adapter; this
project does not intentionally send instrument serial data to Cloudflare.

Read the repository-level `DISCLAIMER.md`, `NOTICE.md`, and `SECURITY.md`
before operating or modifying this interface.

## Browser requirements

- Desktop Chrome or Edge with Web Serial support.
- HTTPS in production. `http://localhost` is accepted for local development.
- The operator must choose and authorize the serial port.

Safari and Firefox are not supported for hardware control. They can display the
interface but cannot access the controller.

## Local preview

From the repository root:

```bash
python3 -m http.server 8788 --directory web
```

Open <http://localhost:8788>. Without a controller the page remains disconnected.

The LN₂ pump panel shows the reported level separately from the requested
setting. Select Auto or choose Manual and adjust 0–30 with + / − or the keyboard.
Only Apply sends a pump request. Auto requests controller-side regulation
(`Pa`); the browser does not calculate pump speed. Verify on the controller; Stop does not send
a pump reset. This experimental feature has not been verified with hardware.

## Production: Cloudflare Workers static assets

Worker `linkam` tracks `main`. Use the repository root, leave Build command
empty and deploy with `npx wrangler deploy --assets ./web`. Keep the Worker
name and compatibility date in the root `wrangler.jsonc`.

## Cloudflare Pages (alternative)

Recommended project settings:

- Framework preset: `None`
- Build command: leave blank
- Build output directory: `web`
- Production branch: `main`

For a one-time Direct Upload with Wrangler:

```bash
npx wrangler pages deploy web --project-name linkam-t95
```

Do not configure a Worker or serial proxy. Serial access must stay in the local
browser attached to the instrument.

## Device validation checklist

1. Use desktop Chrome or Edge on the instrument computer.
2. Connect the USB-RS232 adapter and power on the T95.
3. Click **Connect** and select the adapter. If your OS does not list its serial
   port, check the USB connection and adapter driver. See **Setup & safety**.
4. Confirm the displayed room temperature is plausible.
5. Start with `25 °C`, `1 °C/min`, and a short hold.
6. Confirm Start, Stop, automatic hold completion, and downloaded CSV data.

The web controller uses the same FTIR600-oriented safety limits as the Python
desktop app. Keep the desktop build available as the operational fallback until
the web workflow has been tested on the real stage.
