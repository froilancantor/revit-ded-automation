// node show.js <file> : prints status/error/output/result compactly
const fs = require('fs');
let t = fs.readFileSync(process.argv[2], 'utf8').replace(/^﻿/, '');
const i = t.indexOf('{');
let r;
try { r = JSON.parse(t.slice(i)); } catch (e) { console.log(t); process.exit(0); }
console.log('status:', r.status, '| decision:', r.decision, '| changes:', r.changes && r.changes.summary);
if (r.error) console.log('ERROR:', JSON.stringify(r.error, null, 1));
if (r.failures && r.failures.length) console.log('failures:', JSON.stringify(r.failures).slice(0, 2000));
if (r.dialogs && r.dialogs.length) console.log('dialogs:', JSON.stringify(r.dialogs).slice(0, 2000));
if (r.blocked && r.blocked.length) console.log('blocked:', JSON.stringify(r.blocked).slice(0, 2000));
if (r.output) console.log('output:', r.output.slice(0, 6000));
if (r.result !== undefined && r.result !== null) console.log('result:', JSON.stringify(r.result).slice(0, 20000));
