// usage: node render2.mjs <pdf> <outdir> [scale]
import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import { chromium } from 'playwright-core';

const [, , src, out, scaleArg] = process.argv;
const scale = Number(scaleArg || 1.5);
fs.mkdirSync(out, { recursive: true });
const here = path.dirname(new URL(import.meta.url).pathname).replace(/^\/(\w:)/, '$1');

const server = http.createServer((req, res) => {
  if (req.url === '/doc.pdf') { res.writeHead(200, { 'content-type': 'application/pdf' }); return res.end(fs.readFileSync(src)); }
  if (req.url === '/') { res.writeHead(200, { 'content-type': 'text/html' }); return res.end('<html><body></body></html>'); }
  const f = path.join(here, decodeURIComponent(req.url));
  if (fs.existsSync(f)) { res.writeHead(200, { 'content-type': 'text/javascript' }); return res.end(fs.readFileSync(f)); }
  res.writeHead(404); res.end();
});
await new Promise(r => server.listen(0, r));
const port = server.address().port;
const browser = await chromium.launch({ channel: 'chrome' });
const page = await browser.newPage();
await page.goto(`http://127.0.0.1:${port}/`);
const n = await page.evaluate(async () => {
  const pdfjs = await import('/pdf.min.mjs');
  pdfjs.GlobalWorkerOptions.workerSrc = '/pdf.worker.min.mjs';
  window.doc = await pdfjs.getDocument('/doc.pdf').promise;
  return window.doc.numPages;
});
console.log('pages', n);
let allText = '';
for (let i = 1; i <= n; i++) {
  const r = await page.evaluate(async ({ i, scale }) => {
    const p = await window.doc.getPage(i);
    const vp = p.getViewport({ scale });
    const c = document.createElement('canvas');
    c.width = Math.ceil(vp.width); c.height = Math.ceil(vp.height);
    const ctx = c.getContext('2d');
    ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, c.width, c.height);
    await p.render({ canvasContext: ctx, viewport: vp }).promise;
    const tc = await p.getTextContent();
    let lastY = null, line = ''; const lines = [];
    for (const it of tc.items) {
      const y = Math.round(it.transform[5]);
      if (lastY !== null && Math.abs(y - lastY) > 2) { lines.push(line); line = ''; }
      line += it.str + ' '; lastY = y;
    }
    lines.push(line);
    return { png: c.toDataURL('image/png'), text: lines.join('\n'), w: p.view[2], h: p.view[3] };
  }, { i, scale });
  fs.writeFileSync(path.join(out, `p${String(i).padStart(2, '0')}.png`), Buffer.from(r.png.split(',')[1], 'base64'));
  allText += `\n===== PAGE ${i} (${r.w}x${r.h}) =====\n${r.text}`;
}
fs.writeFileSync(path.join(out, 'text.txt'), allText);
await browser.close(); server.close();
