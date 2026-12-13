// Generate the profile's theme-independent social card from the same H
// sculpture as the page. This is an authoring step, not a request handler.
import sharp from "sharp";
import { fileURLToPath } from "node:url";
import { profileFocus } from "../lib/profile.ts";

const dir = new URL("../../../static/media/hohoo/", import.meta.url);
const card = `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630">
  <rect width="1200" height="630" fill="#f8f7ef"/>
  <g fill="#183d31">
    <text x="84" y="203" font-family="monospace" font-size="19" letter-spacing="2">${profileFocus.toUpperCase()}</text>
    <text x="74" y="376" font-family="Baskerville, Georgia, serif" font-size="169" letter-spacing="-8">Hohoo<tspan fill="#9a793f">.</tspan></text>
    <path d="M84 430H524" stroke="#bdc5bc"/>
    <text x="84" y="480" font-family="sans-serif" font-size="24">huhohoo.com</text>
  </g>
</svg>`;
const mark = await sharp(fileURLToPath(new URL("startrail-left.webp", dir)))
  .resize(590)
  .png()
  .toBuffer();
await sharp(Buffer.from(card))
  .composite([{ input: mark, left: 572, top: 50 }])
  .png()
  .toFile(fileURLToPath(new URL("profile-share.png", dir)));
