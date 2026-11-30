// SPDX-License-Identifier: MIT — Copyright (c) 2026 Sai Akash Neela — https://github.com/SaiAkashNeela/cartoon-short-skill
// Render a papercraft-style film (https://github.com/xikhar/papercraft, popup-3d harness) to MP4 on a machine without
// a GPU, in parallel chunks, using the page's fixed-clock hook (window.__papercraft: restart, step).
//
//   node papercraft_render.mjs <served root> <page path> <seconds> <out.mp4> [--size 720x1280] [--fps 30] [--workers 3]
//
// <served root> is served over http (the folder that holds lib/ and your page); <page path> is relative to it, e.g.
// templates/popup-3d/index.html or film/index.html. The film starts at t=0 after restart(), as capture.py's
// timeline= shot does. Video only: mux the soundtrack afterwards with ffmpeg. Needs playwright (Chromium) and ffmpeg.
// Without a GPU a 720x1280 frame takes ~2-3 s per worker: a 50 s Short is ~1500 frames, so expect 20-40 minutes.
import { createRequire } from 'module';
import { spawn } from 'child_process';
import http from 'http';
import fs from 'fs';
import path from 'path';
const { chromium } = createRequire(import.meta.url)('playwright');

const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(k); if (i < 0) return d; const v = args[i + 1]; args.splice(i, 2); return v; };
const [W, H] = opt('--size', '720x1280').split('x').map(Number);
const FPS = Number(opt('--fps', '30')), WORKERS = Number(opt('--workers', '3'));
const [root, page, secs, out] = args;
if (!out) { console.error('usage: node papercraft_render.mjs <root> <page> <seconds> <out.mp4> [--size WxH] [--fps N] [--workers N]'); process.exit(2); }
const N = Math.round(Number(secs) * FPS);

const types = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.png': 'image/png', '.jpg': 'image/jpeg', '.wav': 'audio/wav', '.css': 'text/css' };
const server = http.createServer((req, res) => {
  const p = path.join(path.resolve(root), decodeURIComponent(req.url.split('?')[0]));
  if (!p.startsWith(path.resolve(root)) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'Content-Type': types[path.extname(p)] || 'application/octet-stream' }); fs.createReadStream(p).pipe(res);
}).listen(0);
const port = server.address().port;
const url = `http://localhost:${port}/${page}?capture&size=${W}x${H}`;

async function chunk(k, a, b) {
  const file = `${out}.part${k}.mp4`;
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-i', '-',
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', file], { stdio: ['pipe', 'inherit', 'inherit'] });
  const br = await chromium.launch({ args: ['--enable-gpu', '--ignore-gpu-blocklist'] });
  const pg = await br.newPage({ viewport: { width: W, height: H } });
  pg.on('pageerror', (e) => { console.error(`chunk ${k} page error: ${e.message}`); process.exit(1); });
  await pg.goto(url, { timeout: 180000 });
  await pg.waitForFunction(() => window.__papercraft && window.__papercraft.ready, null, { timeout: 300000 });
  // same fixed clock in every chunk: restart, then step to the chunk's first frame in 1/FPS steps
  await pg.evaluate(([a, fps]) => { const P = window.__papercraft; P.restart(); if (a > 0) P.step(a / fps, fps); else P.step(0.0001, fps); }, [a, FPS]);
  const t0 = Date.now();
  for (let f = a; f < b; f++) {
    if (f > a) await pg.evaluate((fps) => window.__papercraft.step(1 / fps, fps), FPS);
    ff.stdin.write(await pg.screenshot({ type: 'jpeg', quality: 92 }));
    if ((f - a) % 60 === 0) console.log(`chunk ${k}: frame ${f - a}/${b - a} (${((Date.now() - t0) / 1000).toFixed(0)}s)`);
  }
  ff.stdin.end(); await new Promise((r) => ff.on('close', r)); await br.close();
  return file;
}

const parts = await Promise.all([...Array(WORKERS)].map((_, k) => chunk(k, Math.floor(N * k / WORKERS), Math.floor(N * (k + 1) / WORKERS))));
fs.writeFileSync(`${out}.list.txt`, parts.map((p) => `file '${path.resolve(p)}'`).join('\n'));
await new Promise((r) => spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', `${out}.list.txt`, '-c', 'copy', out], { stdio: 'inherit' }).on('close', r));
parts.forEach((p) => fs.unlinkSync(p)); fs.unlinkSync(`${out}.list.txt`);
server.close();
console.log(`done: ${out} (${N} frames, ${W}x${H} @ ${FPS})`);
