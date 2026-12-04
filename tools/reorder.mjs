import { PDFDocument } from 'pdf-lib';
import fs from 'fs';
const [src, order] = [process.argv[2], process.argv[3].split(',').map(Number)];
const a = await PDFDocument.load(fs.readFileSync(src));
const b = await PDFDocument.create();
for (const p of await b.copyPages(a, order)) b.addPage(p);
fs.writeFileSync(src, await b.save());
console.log('pages', b.getPageCount());
