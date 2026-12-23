import { readSync, writeSync } from 'node:fs';

// A blocking pipe is intentional. An individual worker handles one job at a time.
const buf = Buffer.allocUnsafe(65536);
let at = 0, end = 0;
function next() {
  if (at === end) {
    at = 0;
    end = readSync(0, buf, 0, buf.length, null);
    if (!end) return -1;
  }
  return buf[at++];
}
function number() {
  let v = 0, c;
  while ((c = next()) > 32) v = v * 10 + c - 48;
  if (c < 0) throw new Error('truncated stream');
  return v;
}
const prefix = Buffer.from('/dispatch/');
function pathMatches() {
  let ok = true, i = 0, c;
  while ((c = next()) > 32) {
    if (i < prefix.length && c !== prefix[i]) ok = false;
    i++;
  }
  return ok && i >= prefix.length;
}
function route(grid, w, start, goal) {
  if (!grid[start] || !grid[goal]) return -1;
  const free = grid.slice();
  const bins = Array.from({length: 10}, () => []);
  const offsets = [-1, 1, -w, w];
  bins[0].push(start);
  free[start] = 0;
  let dist = 0, live = 1;
  while (live) {
    while (!bins[dist % 10].length) dist++;
    const u = bins[dist % 10].pop();
    if (u === goal) return dist;
    live--;
    for (const d of offsets) {
      const v = u + d, cost = free[v];
      if (cost) {
        bins[(dist + cost) % 10].push(v);
        free[v] = 0;
        live++;
      }
    }
  }
  return -1;
}
function paths() {
  const n = number(), w = n + 2;
  let x = number(), count = number();
  const grid = new Uint8Array(w * w);
  const index = i => i + 2 * Math.floor(i / n) + n + 3;
  for (let i = 0; i < n * n; i++) {
    x = x * 48271 % 2147483647;
    grid[index(i)] = x % 11 % 10;
  }
  let out = '';
  while (count--) {
    const a = index(number()), b = index(number()), cell = index(number());
    grid[cell] = number();
    out += route(grid, w, a, b) + '\n';
  }
  return out;
}
function replay() {
  const stats = new Float64Array(number() * 6);
  let count = number();
  while (count--) {
    const i = number() * 6, ms = number(), code = number();
    if (!pathMatches()) continue;
    stats[i]++;
    stats[i+1] += ms;
    stats[i+2] = Math.max(stats[i+2], ms);
    if (ms >= 250 || code >= 500) {
      stats[i+3]++;
      stats[i+4] = Math.max(stats[i+4], ++stats[i+5]);
    } else stats[i+5] = 0;
  }
  let out = '';
  for (let i = 0; i < stats.length; i += 6)
    if (stats[i]) out += i/6 + ' ' + stats.subarray(i, i+5).join(' ') + '\n';
  return out;
}
for (;;) {
  const op = next();
  if (op < 0) break;
  next();
  if (![82, 84, 80].includes(op)) throw new Error('invalid command');
  const response = Buffer.from((op === 82 ? paths() : op === 84 ? replay() : '') + '.\n');
  for (let i = 0; i < response.length;) i += writeSync(1, response, i, response.length - i);
}
