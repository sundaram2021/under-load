// Draw the first measured city route on a compressed grid. Recompute it in
// the browser, outside the experiment. Never draw a trace for an unknown seed.
export function draw(canvas, test) {
  if (test.seed !== 1337 || test.size !== 384) return;
  const n = test.size,
    source = 3097,
    target = 137078;
  let x = test.seed;
  const terrain = Uint8Array.from({ length: n * n }, () => {
    x = (x * 48271) % 2147483647;
    return (x % 11) % 10;
  });
  terrain[73920] = 0;
  const prev = new Int32Array(terrain.length).fill(-1);
  const bins = Array.from({ length: 10 }, () => []);
  let d = 0,
    live = 1;
  bins[0].push(source);
  prev[source] = source;
  while (live) {
    if (!bins[d % 10].length) {
      d++;
      continue;
    }
    const u = bins[d % 10].pop();
    if (u === target) break;
    live--;
    for (const v of [
      u - n,
      u + n,
      u % n ? u - 1 : -1,
      (u + 1) % n ? u + 1 : -1,
    ]) {
      if (terrain[v] && prev[v] === -1) {
        prev[v] = u;
        bins[(d + terrain[v]) % 10].push(v);
        live++;
      }
    }
  }
  if (!live || String(d) !== test.answers[0]) return;
  const ctx = canvas.getContext("2d");
  ctx.scale(2, 2);
  const pt = (i) => [
    13 + 1.04 * ((i % n) + Math.floor(i / n)) * 0.6,
    109 + (Math.floor(i / n) - (i % n)) * 0.262,
  ];
  for (let r = 0; r < 64; r++)
    for (let c = 0; c < 64; c++) {
      const i = 6 * (r * n + c);
      const [a, b] = pt(i);
      const h = terrain[i] * 1.95;
      ctx.fillStyle = terrain[i] ? "#e7ece6" : "#d7ddd6";
      ctx.beginPath();
      ctx.moveTo(a - 3, b);
      ctx.lineTo(a, b + 1.35);
      ctx.lineTo(a + 3, b);
      ctx.lineTo(a, b - 1.35);
      ctx.fill();
      if (h > 0) {
        ctx.fillStyle = "#bbc9c0";
        ctx.fillRect(a - 0.38, b - h, 0.75, h);
        ctx.fillStyle = h > 12 ? "#64847b" : "#9fb7ad";
        ctx.fillRect(a - 0.85, b - h - 0.85, 1.7, 1.7);
      }
    }
  const path = new Path2D();
  path.moveTo(...pt(target));
  for (let i = target; i !== source; ) {
    i = prev[i];
    path.lineTo(...pt(i));
  }
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  ctx.strokeStyle = "#f9fbf4";
  ctx.lineWidth = 6;
  ctx.stroke(path);
  ctx.strokeStyle = "#007455";
  ctx.lineWidth = 2.5;
  ctx.stroke(path);
  for (const [i, tag] of [
    [source, "A"],
    [target, "B"],
  ]) {
    const [a, b] = pt(i);
    ctx.fillStyle = "#20372f";
    ctx.beginPath();
    ctx.arc(a, b, 9, 0, 2 * Math.PI);
    ctx.fill();
    ctx.fillStyle = "#d7ff97";
    ctx.textAlign = "center";
    ctx.font = "bold 11px sans-serif";
    ctx.fillText(tag, a, b + 4);
  }
}
