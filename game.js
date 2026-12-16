// The host owns the simulation. All world coordinates are measured in tiles.
const classes = [
  "Demolitionist",
  "Engineer",
  "Knight",
  "Alchemist",
  "Warden",
  "Scout",
];
const upgrades = [
  "More range",
  "Extra capacity",
  "Faster boots",
  "Extra heart",
  "Quick dash",
];
const colors = [
  "#62ebcf",
  "#ff7a66",
  "#fac855",
  "#be99ff",
  "#77caff",
  "#ff98d1",
  "#b0e57c",
  "#ffa259",
  "#d5ecff",
  "#df72ff",
];
const round = Math.round,
  dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y),
  pick = (a) => a[Math.floor(Math.random() * a.length)];
let world,
  controls = {},
  age = 0;
function newGame(roster, mode) {
  controls = {};
  age = 0;
  const players = roster.map(({ id, name }) => ({
    id,
    name,
    hp: mode === "Classic" ? 1 : 4,
    max: 4,
    range: 2,
    cap: 1,
    speed: 4,
    coins: 0,
    job: -1,
  }));
  if (mode === "Classic" && players.length === 1)
    for (let i = 1; i < 4; i++)
      players.push({ ...players[0], id: i, name: "Bot " + i, bot: true });
  world = { players, mode, level: 0 };
  nextLevel();
}
function nextLevel() {
  const w = world,
    r = w.mode === "Rogue",
    wide = w.players.length > 4;
  Object.assign(w, {
    level: w.level + 1,
    pathTime: 0,
    width: wide ? 31 : 21,
    height: r ? 25 : wide ? 21 : 15,
    phase: "play",
    bombs: [],
    fire: [],
    items: [],
    foes: [],
    effects: [],
    towers: [],
    time: 0,
  });
  const X = w.width - 2,
    Y = w.height - 2,
    M = Math.floor(X / 4) * 2 + 1,
    N = Math.floor(Y / 4) * 2 + 1;
  const places = r
    ? Array.from({ length: 10 }, (_, i) => [
        1 + (i % 5) * 2,
        1 + 2 * Math.floor(i / 5),
      ])
    : [
        [1, 1],
        [X, Y],
        [X, 1],
        [1, Y],
        [M, 1],
        [M, Y],
        [1, N],
        [X, N],
        [M - 6, N],
        [M + 6, N],
      ];
  w.grid = Array.from({ length: Y + 2 }, (_, y) =>
    Array.from({ length: X + 2 }, (_, x) =>
      !x || !y || x > X || y > Y || !(x % 2 || y % 2)
        ? "#"
        : Math.random() < (r ? 0.19 : 0.54)
          ? "+"
          : ".",
    ).join(""),
  );
  w.players.forEach((p, i) => {
    const [x, y] = places[i];
    Object.assign(p, {
      x,
      y,
      hp: Math.min(p.max, Math.max(1, p.hp) + (w.level > 1 ? 1 : 0)),
      dx: 1,
      dy: 0,
      dash: 0,
      skill: 0,
      shield: 0,
      boost: 0,
      drop: 0,
      done: false,
    });
    for (let j = y - 1; j <= y + 1; j++)
      for (let k = x - 1; k <= x + 1; k++)
        if (w.grid[j][k] === "+") tile(k, j, ".");
  });
  if (r) {
    const boss = w.level % 5 === 0;
    for (let i = 0; i < Math.min(38, 3 + w.level + w.players.length * 2); i++) {
      let x = 1 + 2 * Math.floor((Math.random() * (X + 1)) / 2),
        y = Y - 2 * Math.floor(Math.random() * 7);
      tile(x, y, ".");
      const king = boss && i === 0,
        hp = king ? 8 + w.players.length * 3 : 1 + Math.floor(w.level / 4);
      w.foes.push({
        x,
        y,
        hp,
        max: hp,
        king,
        slow: 0,
        speed: king ? 1.6 : 1.2 + Math.random() + Math.min(1, w.level * 0.09),
      });
    }
  }
}
function tile(x, y, s) {
  let a = world.grid[y];
  world.grid[y] = a.slice(0, x) + s + a.slice(x + 1);
}
function move(p, dx, dy) {
  for (let [a, b] of [
    [dx, 0],
    [0, dy],
  ]) {
    let x = p.x + a,
      y = p.y + b;
    if (
      [-0.3, 0.3].every((i) =>
        [-0.3, 0.3].every(
          (j) => world.grid[round(y + j)]?.[round(x + i)] === ".",
        ),
      )
    ) {
      p.x = x;
      p.y = y;
    } else if (a || b) {
      // Ease past the corner of a single-tile passage.
      const k = a ? "y" : "x",
        v = round(p[k]) - p[k];
      if (
        Math.abs(v) < 0.4 &&
        world.grid[round(y + Math.sign(b) * 0.4)]?.[
          round(x + Math.sign(a) * 0.4)
        ] === "."
      )
        p[k] += Math.sign(v) * Math.min(Math.abs(v), Math.abs(a + b));
    }
  }
}
const dirs = [
  [1, 0],
  [-1, 0],
  [0, 1],
  [0, -1],
];
function blast(b) {
  const w = world;
  w.fire.push({ x: b.x, y: b.y, t: 0.4, id: b.id });
  for (let [dx, dy] of dirs)
    for (let i = 1; i <= b.range; i++) {
      let x = b.x + i * dx,
        y = b.y + i * dy,
        k = w.grid[y][x];
      if (k === "#") break;
      w.fire.push({ x, y, t: 0.4, id: b.id });
      if (k === "+") {
        tile(x, y, ".");
        if (Math.random() < 0.42)
          w.items.push({ x, y, type: pick(["+", "R", "»"]) });
        break;
      }
    }
}
function ability(p) {
  const w = world,
    j = p.job;
  p.skill = [6, 7, 1.2, 6, 9, 8][j] ?? 3;
  const radius = [2.5, 0, 2, 3, 3, 0][j] ?? 1.3;
  if (j === 1) w.towers.push({ x: p.x, y: p.y, t: 9, cd: 0 });
  if (j === 5) p.boost = 3;
  if (j === 4) {
    for (let q of w.players)
      if (q.hp && dist(p, q) <= 3) {
        q.hp = Math.min(q.max, q.hp + 1);
        q.shield = 2;
      }
  } else
    for (let f of w.foes)
      if (dist(p, f) <= radius) {
        f.hp -= j === 0 || j === 2 ? 2 : 1;
        if (j === 3) f.slow = 3;
      }
  w.effects.push({ x: p.x, y: p.y, r: radius || 1, t: 0.3 });
}
function choice(id, n) {
  const w = world,
    p = w.players.find((a) => a.id === id);
  if (!p || p.done || !Number.isInteger(n)) return;
  if (w.phase === "class" && classes[n]) {
    p.job = n;
    if (n === 0) p.range++;
    if (n === 1) p.cap++;
    if (n === 2) p.speed += 0.4;
    if (n === 4) {
      p.max++;
      p.hp++;
    }
    p.done = true;
  } else if (w.phase === "shop") {
    if (n === -1) p.done = true;
    else if (upgrades[n] && p.coins >= 3) {
      p.coins -= 3;
      if (n === 0) p.range++;
      if (n === 1) p.cap++;
      if (n === 2) p.speed = Math.min(7, p.speed + 0.4);
      if (n === 3) {
        p.max++;
        p.hp++;
      }
      if (n === 4) p.quick = true;
    }
  }
}
function end(title) {
  world.phase = "end";
  world.title = title;
}
function step(dt) {
  const w = world;
  if (!w) return;
  if (w.phase === "class" || w.phase === "shop") {
    if (w.players.every((p) => p.done)) nextLevel();
    return;
  }
  if (w.phase !== "play") return;
  w.time += dt;
  age += dt;
  const r = w.mode === "Rogue";
  for (const p of w.players) {
    if (!p.hp) continue;
    for (const k of ["drop", "skill", "dash", "boost", "shield"])
      p[k] = Math.max(0, p[k] - dt);
    let [x, y, drop, dash, skill] = controls[p.id] || [0, 0];
    if (p.bot) {
      if (!p.ai || w.time > p.ai) {
        p.ai = w.time + 0.45;
        [p.ax, p.ay] = pick(
          dirs.filter(
            ([a, b]) => w.grid[round(p.y) + b]?.[round(p.x) + a] === ".",
          ),
        ) || [0, 0];
      }
      x = p.ax;
      y = p.ay;
      drop = Math.random() < 0.014;
    }
    let len = Math.hypot(x, y);
    if (len) {
      p.dx = x / len;
      p.dy = y / len;
      let d = p.speed * dt * (p.boost ? 1.55 : 1);
      move(p, p.dx * d, p.dy * d);
    }
    if (r && dash && !p.dash) {
      p.dash = p.quick ? 1.3 : 3;
      for (let i = 0; i < 10; i++) move(p, p.dx * 0.2, p.dy * 0.2);
    }
    if (r && skill && !p.skill) ability(p);
    if (
      drop &&
      !p.drop &&
      w.bombs.filter((b) => b.id === p.id).length < p.cap &&
      !w.bombs.some((b) => round(p.x) === b.x && round(p.y) === b.y)
    ) {
      p.drop = 0.35;
      w.bombs.push({
        x: round(p.x),
        y: round(p.y),
        id: p.id,
        t: 2,
        range: p.range,
      });
    }
    w.items = w.items.filter((a) => {
      if (dist(p, a) > (p.job === 5 ? 1.5 : 0.6)) return true;
      if (a.type === "+") p.cap++;
      else if (a.type === "R") p.range++;
      else p.speed = Math.min(7, p.speed + 0.4);
      return false;
    });
  }
  const hot = (p) => w.fire.some((a) => dist(a, p) < 0.73);
  w.bombs = w.bombs.filter((b) => {
    if ((b.t -= dt) > 0 && !hot(b)) return true;
    blast(b);
    return false;
  });
  for (const a of w.towers)
    if ((a.cd -= dt) <= 0) {
      let f = w.foes.find((f) => dist(a, f) < 5.5);
      if (f) {
        a.cd = 1.25;
        f.hp--;
        w.effects.push({ x: f.x, y: f.y, t: 0.2, r: 0.6 });
      }
    }
  for (const k of ["fire", "effects", "towers"])
    w[k] = w[k].filter((a) => (a.t -= dt) > 0);
  // Multi-source distance field for the whole party.
  if (r && (!w.pathTime || w.time >= w.pathTime)) {
    w.pathTime = w.time + 0.25;
    const queue = w.players
        .filter((p) => p.hp)
        .map((p) => [round(p.x), round(p.y), 0]),
      seen = new Set(),
      field = {};
    for (const [x, y, n] of queue) {
      const key = y * w.width + x;
      if (seen.has(key)) continue;
      seen.add(key);
      for (const [a, b] of dirs)
        if (w.grid[y + b][x + a] === ".") {
          const i = (y + b) * w.width + x + a;
          if (!seen.has(i) && !field[i]) {
            field[i] = [x, y];
            queue.push([x + a, y + b, n + 1]);
          }
        }
    }
    for (const f of w.foes) {
      let target = field[round(f.y) * w.width + round(f.x)];
      if (target) [f.tx, f.ty] = target;
      else {
        const q = w.players.find((p) => p.hp && dist(p, f) < 1.5);
        f.tx = q?.x ?? f.x;
        f.ty = q?.y ?? f.y;
      }
    }
  }
  for (const f of w.foes) {
    if (hot(f) && !(f.hit > w.time)) {
      f.hp -= 2;
      f.hit = w.time + 0.5;
    }
    if (f.hp <= 0) continue;
    const a = f.tx - f.x,
      b = f.ty - f.y,
      d = Math.min(
        1,
        (f.speed * dt * ((f.slow -= dt) > 0 ? 0.25 : 1)) /
          (Math.hypot(a, b) || 1),
      );
    if (Number.isFinite(d) && Number.isFinite(a)) move(f, a * d, b * d);
  }
  w.foes = w.foes.filter((f) => f.hp > 0);
  for (const p of w.players)
    if (
      p.hp &&
      !p.shield &&
      (hot(p) || w.foes.some((f) => dist(f, p) < 0.72))
    ) {
      p.hp--;
      p.shield = 1.4;
    }
  const alive = w.players.filter((p) => p.hp);
  if (!alive.length || !alive.some((p) => !p.bot))
    end(r ? "Party defeated" : "Round over");
  else if (!r && alive.length === 1) end(alive[0].name + " wins!");
  else if (r && !w.foes.length) {
    for (const p of w.players) p.coins += 2;
    if (w.level === 2) w.phase = "class";
    else if (w.level >= 5) w.phase = "shop";
    else nextLevel();
  }
}
