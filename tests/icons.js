// Draws the app icons:  node tests/icons.js
const { chromium } = require("playwright-core"); const fs = require("fs"), path = require("path");
const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"><defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2f9bff"/><stop offset="1" stop-color="#0057c2"/></linearGradient></defs><rect width="512" height="512" fill="url(#g)"/><g fill="none" stroke="#fff" stroke-linecap="round" stroke-linejoin="round"><rect x="150" y="128" width="212" height="256" rx="34" stroke-width="22" opacity=".45" transform="rotate(-8 256 256)"/><rect x="150" y="128" width="212" height="256" rx="34" stroke-width="26"/><path d="M204 262l38 40 72-84" stroke-width="30"/></g></svg>`;
(async () => { let b; for (const ch of ["msedge", "chrome"]) { try { b = await chromium.launch({ channel: ch }); break; } catch (e) {} }
  for (const [name, size] of [["icon-512.png", 512], ["icon-192.png", 192], ["apple-touch-icon.png", 180]]) {
    const p = await b.newPage({ viewport: { width: size, height: size } });
    await p.setContent(`<body style="margin:0"><img src="data:image/svg+xml;base64,${Buffer.from(svg).toString("base64")}" width="${size}" height="${size}" style="display:block"></body>`);
    await p.screenshot({ path: path.join(__dirname, "..", "engine", name) }); await p.close(); }
  await b.close(); })();
