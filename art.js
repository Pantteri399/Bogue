const canvas = document.getElementById("scene"),
  ctx = canvas.getContext("2d");
const box = (x, y, w, h, c) => {
  ctx.fillStyle = c;
  ctx.fillRect(round(x), round(y), round(w), round(h));
};
const ink = "#19142d";
function robot(x, y, color, t) {
  ctx.save();
  ctx.translate(round(x), round(y));
  box(-7, 6, 14, 2, "#12112577");
  for (let i of [-1, 1]) {
    box(i * 4 - 2, 4, 4, 3, ink);
    box(i * 4 - 1, 4, 2, 2, color);
    box(i * 6 - 1, 1, 3, 4, ink);
    box(i * 6, 2, 1, 2, color);
  }
  box(-5, 0, 10, 6, ink);
  box(-3, 1, 6, 3, color);
  box(-1, 2, 2, 2, "white");
  ctx.translate(0, round(Math.sin(t / 300) * 0.6));
  box(-1, -10, 2, 4, ink);
  box(-1, -10, 2, 2, "#fff6bb");
  box(-7, -6, 14, 7, ink);
  box(-5, -8, 10, 10, ink);
  box(-6, -5, 12, 5, color);
  box(-4, -7, 8, 8, color);
  box(-4, -7, 6, 1, "#ffffffaa");
  box(-5, -5, 10, 5, ink);
  for (let i of [-3, 2]) box(i, -4, 2, t % 4000 < 120 ? 1 : 3, "#fffbc4");
  ctx.restore();
}
let scenery;
function sky(W, H) {
  const bg = document.createElement("canvas");
  bg.width = W;
  bg.height = H;
  let g = ctx.createLinearGradient(0, 0, 0, H);
  ["#23204b", "#77487c", "#ef8073", "#ffbb77", "#503962"].forEach((c, i) =>
    g.addColorStop(i / 4, c),
  );
  box(0, 0, W, H, g);
  let seed = 78;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  for (let i = 0; i < 140; i++)
    box(rnd() * W, rnd() * H * 0.4, 1, 1, "#ffdea999");
  const sun = W * 0.854;
  for (let r of [46, 36, 28])
    for (let y = -r; y <= r; y++) {
      let d = Math.sqrt(r * r - y * y);
      box(sun - d, H * 0.39 + y, d * 2, 1, r === 28 ? "#ffe9a1" : "#ffb35a33");
    }
  for (let i = 0; i < 30; i++) {
    const x = rnd() * W,
      y = rnd() * H * 0.45 + H * 0.19;
    box(x, y, 18 + rnd() * 40, 1, "#ffb28599");
    box(x + 7, y - 2, 8 + rnd() * 18, 2, "#ffb28577");
  }
  for (let layer = 0; layer < 3; layer++) {
    const c = ["#a45471", "#673e69", "#392b54"][layer];
    for (let x = 0; x < W; x += 2) {
      let y =
        H * (0.51 + layer * 0.13) +
        Math.sin(x * 0.038 + layer) * 14 +
        Math.cos(x * 0.113) * 4 +
        rnd() * 3;
      box(x, y, 2, H, c);
      if (layer && rnd() < 0.17)
        for (let k = 0; k < 6; k++) box(x - k, y - 16 + k * 3, k * 2 + 1, 4, c);
    }
  }
  for (let i = 0; i < 5; i++) {
    let x = round(W * 0.89) + i * 12 - 24,
      y = round(H * 0.56) - [7, 19, 32, 14, 4][i];
    box(x, y, 13, H, ink);
    for (let j = 0; j < 4; j++) box(x + j * 4, y - 3, 2, 4, ink);
    for (let j = 0; j < 3; j++) box(x + 3 + j * 3, y + 5, 1, 4, "#ffb450");
    if (i === 2) {
      box(x + 5, y - 17, 1, 15, ink);
      box(x + 6, y - 17, 11, 6, "#ed4e54");
    }
  }
  for (let x = 0; x < W; x += 2) {
    let y = H * 0.86 + Math.sin(x * 0.03) * 5 + Math.cos(x * 0.08) * 3;
    box(x, y, 2, H, ink);
    box(x, y, 2, rnd() * 3 + 1, "#814060");
    if (rnd() < 0.22) box(x, y - 3, 1, 3, "#ff995d");
  }
  bg.getContext("2d").drawImage(canvas, 0, 0);
  scenery = bg;
}
function render(t) {
  let H = round(Math.min(innerHeight, innerWidth) / 2.3),
    W = round((H * innerWidth) / innerHeight);
  if (!world) {
    if (canvas.width !== W || canvas.height !== H || !scenery) {
      canvas.width = W;
      canvas.height = H;
      sky(W, H);
    }
    countFrame(t);
    ctx.drawImage(scenery, 0, 0);
    for (let i = 0; i < 3; i++)
      robot(
        W * 0.79 + i * 18,
        H * 0.86 - 10 + Math.sin(W * 0.79 * 0.03) * 4,
        colors[i],
        t + i * 400,
      );
    for (let i = 0; i < 32; i++)
      box(
        (i * 73 + Math.sin(t / 1300 + i) * 4) % W,
        H - ((t * 0.008 + i * 37) % (H * 0.45)),
        1,
        1,
        "#ffe97f",
      );
    return;
  }
  if (world.phase === "shop" || !dirty) return;
  countFrame(t);
  dirty = false;
  // Preserve the original artwork's aspect ratio. Reserve the sides for thumbs.
  const phone = matchMedia("(pointer: coarse)").matches || innerWidth < 900;
  const full = !phone && !room;
  const pixels = engine.paint(!full, fastGraphics);
  // Reacquire after drawing, since WebAssembly memory can grow between frames.
  const view = pixels.getBuffer("u8clamped");
  try {
    screenContext.putImageData(
      new ImageData(view.data, full ? 1280 : 920, 720),
      0,
      0,
    );
  } finally {
    view.release();
    pixels.destroy();
  }
  const player = world.players.find((p) => p.id === me);
  let x = full ? 0 : 24,
    y = 0,
    w = full ? 1280 : 892,
    h = full ? 720 : 698;
  if (room && world.mode === "Classic" && player) {
    w = 588;
    h = 420;
    x = Math.max(29, Math.min(911 - w, 29 + (player.x + 0.5) * 42 - w / 2));
    y = Math.max(62, Math.min(692 - h, 62 + (player.y + 0.5) * 42 - h / 2));
  }
  const width = innerWidth,
    height = innerHeight;
  if (canvas.width !== width || canvas.height !== height) {
    canvas.width = width;
    canvas.height = height;
  }
  const header = phone ? 54 : 62;
  const footer = phone && height > width ? 165 : 0;
  const scale = Math.min(width / w, (height - header - footer) / h);
  box(0, 0, width, height, "#151326");
  const left = (width - w * scale) / 2,
    top = header + (height - header - footer - h * scale) / 2;
  ctx.drawImage(screenCanvas, x, y, w, h, left, top, w * scale, h * scale);
  if (world.phase !== "play") return;
  ctx.save();
  ctx.beginPath();
  ctx.rect(left, top, w * scale, h * scale);
  ctx.clip();
  for (const p of world.players) {
    if (!p.hp) continue;
    const ax = world.origin[0] + 42 * p.x,
      ay = world.origin[1] + 42 * p.y;
    if (ax < 29 || ax > 911 || ay < 62 || ay > 692) continue;
    playerMeters(
      p,
      round(left + (ax - x) * scale),
      round(top + (ay - y + 22) * scale),
      scale,
      latency[p.id],
    );
  }
  ctx.restore();
}
function playerMeters(p, x, y, scale, ping) {
  const width = Math.max(24, round(46 * scale)),
    h = Math.max(3, round(5 * scale));
  function bar(offset, remaining, total, color) {
    if (!(remaining > 0 && total > 0)) return;
    const left = x - round(width / 2);
    box(left - 1, y + offset - 1, width + 2, h + 2, "#100e1d");
    box(left, y + offset, width, h, "#393349");
    box(left, y + offset, width * Math.max(0, 1 - remaining / total), h, color);
  }
  bar(0, p.skill, p.skillDuration, "#54baff");
  bar(h + 3, p.dashRemaining, p.dashDuration, "#ffd05b");
  if (!(ping > 100)) return;
  const text = ping + " ms",
    base =
      y + (p.dashRemaining > 0 ? 2 * (h + 3) : p.skill > 0 ? h + 3 : 0) + 11;
  ctx.font = "bold 12px system-ui";
  ctx.textAlign = "center";
  ctx.lineWidth = 3;
  ctx.strokeStyle = "#100e1d";
  ctx.strokeText(text, x, base);
  ctx.fillStyle = ping >= 200 ? "#ff655e" : "#ffdc62";
  ctx.fillText(text, x, base);
}
const screenCanvas = document.createElement("canvas");
screenCanvas.width = 1280;
screenCanvas.height = 720;
const screenContext = screenCanvas.getContext("2d");
window.addEventListener("resize", () => (dirty = true));
