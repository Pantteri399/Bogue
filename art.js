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
  const w = world,
    mine = w.players.find((p) => p.id === me),
    p = mine?.hp ? mine : w.players.find((p) => p.hp) || mine;
  if (!p) return;
  const size =
    room || w.mode === "Rogue"
      ? Math.max(28, Math.min(innerWidth, innerHeight) / 10)
      : Math.min(innerWidth / w.width, innerHeight / (w.height + 2));
  W = round((innerWidth * 20) / size);
  H = round((innerHeight * 20) / size);
  if (canvas.width !== W || canvas.height !== H) {
    canvas.width = W;
    canvas.height = H;
  }
  // Keep the playable edge clear of the HUD and both thumbs.
  function cam(v, n, s, before, after) {
    const target = v * 20 + 10 - s / 2;
    const min = -before,
      max = n * 20 + after - s;
    if (max < min) return (max + min) / 2;
    return Math.max(min, Math.min(max, target));
  }
  const scale = H / innerHeight;
  const follow = room || w.mode === "Rogue";
  const margin = follow ? Math.min(W * 0.18, 80 * scale) : 0;
  const left = cam(p.x, w.width, W, margin, margin);
  const top = cam(
    p.y,
    w.height,
    H,
    Math.min(H * 0.18, 58 * scale),
    Math.min(H * 0.36, 150 * scale),
  );
  box(0, 0, W, H, "#151326");
  ctx.save();
  ctx.translate(-round(left), -round(top));
  for (let i = 0; i < w.height; i++)
    for (let j = 0; j < w.width; j++) {
      let x = j * 20,
        y = i * 20,
        k = w.grid[i][j];
      if (x < left - 20 || x > left + W || y < top - 20 || y > top + H)
        continue;
      box(x, y, 20, 20, (i + j) % 2 ? "#3b3551" : "#403a59");
      box(x + 3, y + 4, 2, 1, "#514866");
      if (k === "#") {
        box(x, y, 20, 20, ink);
        box(x + 1, y + 1, 18, 17, "#4e4b71");
        box(x + 1, y, 18, 14, "#79789b");
        box(x + 2, y, 16, 2, "#a5a3bc");
        box(x + 4, y + 5, 3, 2, "#8686ab");
      } else if (k === "+") {
        box(x + 1, y + 1, 18, 18, "#673546");
        box(x + 2, y + 2, 16, 14, "#da8850");
        box(x + 4, y + 4, 12, 10, "#954c3b");
        for (let n = 0; n < 12; n++)
          box(x + 3 + n, y + 13 - n, 3, 2, "#f4af62");
        box(x + 2, y + 2, 16, 1, "#ffd680");
      }
    }
  ctx.textAlign = "center";
  ctx.font = "bold 8px monospace";
  for (const a of w.items) {
    box(a.x * 20 + 4, a.y * 20 + 4, 13, 13, "#ffcc61");
    ctx.fillStyle = ink;
    ctx.fillText(a.type, a.x * 20 + 10, a.y * 20 + 13);
  }
  for (const a of w.bombs) {
    let x = a.x * 20,
      y = a.y * 20;
    box(x + 3, y + 5, 14, 12, ink);
    box(x + 5, y + 3, 10, 16, a.t < 0.7 && round(t / 90) % 2 ? "#ff5367" : ink);
    box(x + 6, y + 6, 3, 3, "white");
    box(x + 10, y, 3, 4, "#ffaf3e");
  }
  for (const a of w.fire) {
    box(a.x * 20, a.y * 20, 20, 20, "#ff6231");
    box(a.x * 20 + 3, a.y * 20 + 3, 14, 14, "#ffed76");
  }
  for (const a of w.towers) {
    box(a.x * 20 + 3, a.y * 20 + 2, 14, 16, ink);
    box(a.x * 20 + 6, a.y * 20 + 5, 8, 5, "#72deee");
  }
  for (const a of w.foes) {
    let x = a.x * 20 + 10,
      y = a.y * 20 + 11,
      s = a.king ? 13 : 8;
    box(x - s, y - 5, s * 2, 12, ink);
    box(x - s + 1, y - 6, s * 2 - 2, 11, a.slow > 0 ? "#84dafa" : "#ed657c");
    for (let i of [-4, 2]) box(x + i, y - 3, 2, 4, ink);
    box(x - s, y - 9, (s * 2 * a.hp) / a.max, 2, "#ffdc62");
    if (a.king)
      for (let i = -1; i <= 1; i++) box(x + i * 5 - 1, y - 15, 3, 5, "gold");
  }
  for (const a of w.players)
    if (a.hp) {
      const x = round(a.x * 20 + 10),
        y = round(a.y * 20 + 10);
      if (!a.shield || round(t / 100) % 2) robot(x, y, colors[a.id], t);
      if (room) {
        ctx.font = "bold 7px monospace";
        ctx.lineWidth = 2;
        ctx.strokeStyle = ink;
        const name = a.id === me ? "▼ YOU" : a.name;
        ctx.strokeText(name, x, y - 13);
        ctx.fillStyle = colors[a.id];
        ctx.fillText(name, x, y - 13);
      }
    }
  for (const a of w.effects) {
    ctx.beginPath();
    ctx.arc(a.x * 20 + 10, a.y * 20 + 10, a.r * 20, 0, 7);
    ctx.strokeStyle = "#89ffdf";
    ctx.stroke();
  }
  ctx.restore();

  if (room || w.mode === "Rogue") {
    // Small radar above the action controls, including enemies beyond the camera.
    const x = W - w.width * 2 - 6,
      y = round((60 * H) / innerHeight);
    box(x - 2, y - 2, w.width * 2 + 4, w.height * 2 + 4, "#161126b0");
    for (const f of w.foes) box(x + f.x * 2, y + f.y * 2, 2, 2, "#ff8480");
    for (const q of w.players)
      if (q.hp) box(x + q.x * 2, y + q.y * 2, 3, 3, colors[q.id]);
    box(x + p.x * 2, y + p.y * 2, 2, 2, "white");
  }
}
