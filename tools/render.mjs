// usage: node render.mjs <pdf> <outdir> [scale]
import fs from 'node:fs';
import path from 'node:path';
import { createCanvas } from '@napi-rs/canvas';
import * as pdfjs from 'pdfjs-dist/legacy/build/pdf.mjs';

const [, , src, out, scaleArg] = process.argv;
const scale = Number(scaleArg || 1.5);
fs.mkdirSync(out, { recursive: true });
const data = new Uint8Array(fs.readFileSync(src));
const doc = await pdfjs.getDocument({ data, disableFontFace: true, useSystemFonts: true }).promise;
console.log('pages', doc.numPages);
let allText = '';
for (let i = 1; i <= doc.numPages; i++) {
  const page = await doc.getPage(i);
  const vp = page.getViewport({ scale });
  const canvas = createCanvas(Math.ceil(vp.width), Math.ceil(vp.height));
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, canvas.width, canvas.height);
  await page.render({ canvasContext: ctx, viewport: vp }).promise;
  fs.writeFileSync(path.join(out, `p${String(i).padStart(2, '0')}.png`), canvas.toBuffer('image/png'));
  const tc = await page.getTextContent();
  let lastY = null, line = '';
  const lines = [];
  for (const it of tc.items) {
    const y = Math.round(it.transform[5]);
    if (lastY !== null && Math.abs(y - lastY) > 2) { lines.push(line); line = ''; }
    line += it.str + (it.hasEOL ? '' : '');
    lastY = y;
  }
  lines.push(line);
  allText += `\n===== PAGE ${i} (${page.view[2]}x${page.view[3]}) =====\n` + lines.join('\n');
}
fs.writeFileSync(path.join(out, 'text.txt'), allText);
