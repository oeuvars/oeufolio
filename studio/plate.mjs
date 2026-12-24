// The ID card's type plate. Writes studio/assets/overlay.png from studio/plate.html, with the headless Chromium in
// studio/browser.mjs. Run it after changing anything printed on the plate, then studio/badge.py:
//
//   node studio/plate.mjs && uv run studio/badge.py
import { writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

import { open } from "./browser.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const { send, run, close } = await open();
await send("Emulation.setDeviceMetricsOverride", { width: 830, height: 1310, deviceScaleFactor: 2, mobile: false });
await send("Page.enable");
await send("Page.navigate", { url: pathToFileURL(join(HERE, "plate.html")).href });
await run(`new Promise((done) => (document.readyState === "complete" ? done() : addEventListener("load", done)))`);
const face = await run(`document.fonts.ready.then(() => document.fonts.check("600 16px Card"))`);
if (!face) throw new Error("The plate's face did not load.");
const { result } = await send("Page.captureScreenshot", { format: "png" });
writeFileSync(join(HERE, "assets", "overlay.png"), Buffer.from(result.data, "base64"));
close();
