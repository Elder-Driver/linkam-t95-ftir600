# Linkam T95 Web Controller

Static browser controller for the Linkam T95 / FTIR600. Cloudflare Pages only
serves these files; the browser communicates directly with the local USB-RS232
adapter through the Web Serial API.

## Browser requirements

- Desktop Chrome or Edge with Web Serial support.
- HTTPS in production. `http://localhost` is accepted for local development.
- The operator must choose and authorize the serial port.

Safari and Firefox are not supported for hardware control. They can display the
interface and run Demo mode, but cannot access the controller.

## Local preview

From the repository root:

```bash
python3 -m http.server 8788 --directory web
```

Open <http://localhost:8788>. Use **Preview with demo data** when no controller
is connected.

## Cloudflare Pages

Recommended project settings:

- Framework preset: `None`
- Build command: leave blank
- Build output directory: `web`
- Production branch: `main`

For a one-time Direct Upload with Wrangler:

```bash
npx wrangler pages deploy web --project-name etc-linkam-t95
```

Do not configure a Worker or serial proxy. Serial access must stay in the local
browser attached to the instrument.

## Device validation checklist

1. Use desktop Chrome or Edge on the instrument computer.
2. Connect the USB-RS232 adapter and power on the T95.
3. Click **Connect device** and select the adapter.
4. Confirm the displayed room temperature is plausible.
5. Start with `25 °C`, `1 °C/min`, and a short hold.
6. Confirm Start, Stop, automatic hold completion, and downloaded CSV data.

The web controller uses the same FTIR600-oriented safety limits as the Python
desktop app. Keep the desktop build available as the operational fallback until
the web workflow has been tested on the real stage.
