// node cropmap.mjs <pdf> <page> <scale> <x0> <y0> <x1> <y1> <out.png>   (crop fractions of page 0..1)
import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import { chromium } from 'playwright-core';
const [, , src, pageNo, scale, x0, y0, x1, y1, out] = process.argv;
const here = path.dirname(new URL(import.meta.url).pathname).replace(/^\/(\w:)/, '$1');
const server = http.createServer((req, res) => {
  if (req.url === '/doc.pdf') { res.writeHead(200, { 'content-type': 'application/pdf' }); return res.end(fs.readFileSync(src)); }
  if (req.url === '/') { res.writeHead(200, { 'content-type': 'text/html' }); return res.end('<html><body></body></html>'); }
  const f = path.join(here, decodeURIComponent(req.url));
  if (fs.existsSync(f)) { res.writeHead(200, { 'content-type': 'text/javascript' }); return res.end(fs.readFileSync(f)); }
  res.writeHead(404); res.end();
});
await new Promise(r => server.listen(0, r));
const browser = await chromium.launch({ channel: 'chrome' });
const page = await browser.newPage();
await page.goto(`http://127.0.0.1:${server.address().port}/`);
const png = await page.evaluate(async ({ pageNo, scale, x0, y0, x1, y1 }) => {
  const pdfjs = await import('/pdf.min.mjs');
  pdfjs.GlobalWorkerOptions.workerSrc = '/pdf.worker.min.mjs';
  const doc = await pdfjs.getDocument('/doc.pdf').promise;
  const p = await doc.getPage(pageNo);
  const vp = p.getViewport({ scale });
  const c = document.createElement('canvas');
  c.width = Math.ceil(vp.width); c.height = Math.ceil(vp.height);
  await p.render({ canvasContext: c.getContext('2d'), viewport: vp }).promise;
  const sx = Math.round(x0 * c.width), sy = Math.round(y0 * c.height), sw = Math.round((x1 - x0) * c.width), sh = Math.round((y1 - y0) * c.height);
  const o = document.createElement('canvas'); o.width = sw; o.height = sh;
  o.getContext('2d').drawImage(c, sx, sy, sw, sh, 0, 0, sw, sh);
  return o.toDataURL('image/png');
}, { pageNo: +pageNo, scale: +scale, x0: +x0, y0: +y0, x1: +x1, y1: +y1 });
fs.writeFileSync(out, Buffer.from(png.split(',')[1], 'base64'));
await browser.close(); server.close();
console.log('ok');
