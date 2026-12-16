const $ = (id) => document.getElementById(id);
let peer,
  hostLink,
  hosting = false,
  room = "",
  me = 0,
  mode = "Classic",
  roster = [],
  links = new Map(),
  pending = false,
  timer,
  paused = false,
  muted = false,
  modal = "",
  lastPhase = "",
  lastFrame = 0;
const alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
const randomCode = () =>
  Array.from(
    crypto.getRandomValues(new Uint8Array(6)),
    (n) => alphabet[n % 32],
  ).join("");
const nick = () => $("nick").value.trim() || "Player";
const prefix = "bogue-v05-";
const statusText = (s) => ($("status").textContent = s);
const localSeat = () => roster.find((a) => a.id === me);
function button(label, fn) {
  let b = document.createElement("button");
  b.textContent = label;
  b.onclick = fn;
  return b;
}
function menu() {
  const online = !!room;
  $("setup").hidden = online || pending;
  $("room").hidden = !online;
  $("leave").hidden = !online && !pending;
  $("local").hidden = online;
  $("count").textContent = roster.length + " / 10";
  $("copy").textContent = room + "  ⧉";
  $("list").replaceChildren();
  for (const p of roster) {
    const row = document.createElement("div"),
      name = document.createElement("span");
    row.className = "row";
    name.style.color = colors[p.id];
    name.textContent =
      (p.id === 0 ? "♛ " : "") + p.name + (p.id === me ? " (you)" : "");
    row.append(name, p.ready ? "✓" : "…");
    if (hosting && p.id !== 0)
      row.append(button("Kick", () => remove(p.id, true)));
    $("list").append(row);
  }
  $("ready").textContent = localSeat()?.ready ? "✓ Ready • Undo" : "Ready";
  $("ready").classList.toggle("on", !!localSeat()?.ready);
  for (const id of ["classic", "rogue"]) {
    $(id).disabled = pending || (online && !hosting);
    $(id).classList.toggle("selected", mode.toLowerCase() === id);
  }
  $("about").textContent =
    mode === "Classic"
      ? "Old Quarry  •  Last robot standing"
      : "Ascent  •  Survive together and level up";
  $("start").textContent = online
    ? hosting
      ? "Start game"
      : "Waiting for host"
    : "Play solo";
  $("start").disabled =
    pending ||
    (online &&
      (!hosting || roster.length < 2 || !roster.every((p) => p.ready)));
  if (online)
    statusText(
      roster.length < 2
        ? "Share the code to invite friends"
        : roster.every((p) => p.ready)
          ? "Everyone ready"
          : "Waiting for everyone to ready up",
    );
}
function send(c, data) {
  if (c?.open) c.send(data);
}
function sync() {
  menu();
  for (const [id, c] of links) send(c, { kind: "room", id, roster, mode });
}
function reset(msg = "Invite up to 9 friends") {
  clearTimeout(timer);
  const old = peer;
  peer = null;
  hostLink = null;
  hosting = false;
  pending = false;
  links.clear();
  roster = [];
  me = 0;
  room = "";
  world = null;
  paused = false;
  old?.destroy();
  closePopup();
  menu();
  statusText(msg);
  display();
}
function remove(id, kick = false) {
  const c = links.get(id);
  if (!c) return;
  links.delete(id);
  delete controls[id];
  roster = roster.filter((p) => p.id !== id);
  if (world) world.players = world.players.filter((p) => p.id !== id);
  if (kick) send(c, { kind: "error", message: "Removed by host" });
  setTimeout(() => c.close(), 300);
  sync();
  if (world && roster.length === 1) end("Everyone left");
}
function accept(c) {
  const owner = peer;
  c.on("open", () => {
    if (owner !== peer) return c.close();
    if (world || links.size >= 9 || c.metadata?.version !== 5) {
      send(c, {
        kind: "error",
        message: world ? "Already playing" : "Room full or incompatible",
      });
      setTimeout(() => c.close(), 400);
      return;
    }
    let id = 1;
    while (links.has(id)) id++;
    links.set(id, c);
    const p = {
      id,
      name: String(c.metadata.name || "Player").slice(0, 14),
      ready: false,
    };
    roster.push(p);
    sync();
    const gone = () => {
      if (links.get(id) === c) remove(id);
    };
    c.on("close", gone);
    c.on("error", gone);
    c.on("data", (m) => {
      if (links.get(id) !== c || !m) return;
      if (m.kind === "ready" && !world) {
        p.ready = !!m.ready;
        sync();
      }
      if (m.kind === "choice" && world) choice(id, m.n);
      if (
        m.kind === "input" &&
        world &&
        Array.isArray(m.keys) &&
        m.keys.length === 5 &&
        m.keys.every((v) => Number.isFinite(v) && Math.abs(v) <= 1)
      )
        setInput(id, m.keys);
    });
  });
}
function connect(host) {
  if (peer || pending) return;
  const code = host ? randomCode() : $("code").value.trim().toUpperCase();
  if (code.length !== 6 || ![...code].every((c) => alphabet.includes(c)))
    return statusText("Check the six-character code");
  pending = true;
  menu();
  statusText("Connecting…");
  const instance = (peer = new Peer(
    host ? prefix + code : prefix + "guest-" + randomCode() + randomCode(),
    {
      secure: true,
    },
  ));
  timer = setTimeout(
    () => reset("Connection timed out. Check network and code."),
    20000,
  );
  instance.on("error", (e) => {
    if (instance !== peer) return;
    if (pending || !room)
      reset(
        e.type === "peer-unavailable"
          ? "Room not found"
          : e.type === "unavailable-id"
            ? "Code taken. Try again."
            : "PeerJS connection failed • " + e.type,
      );
    else statusText("Connection error • " + e.type);
  });
  instance.on("disconnected", () => {
    if (instance === peer && !instance.destroyed)
      setTimeout(() => {
        if (instance === peer && instance.disconnected) instance.reconnect();
      }, 1500);
  });
  instance.on("connection", (c) => {
    if (host && hosting) accept(c);
    else c.close();
  });
  instance.on("open", () => {
    if (instance !== peer || !pending) return;
    if (host) {
      clearTimeout(timer);
      hosting = true;
      pending = false;
      room = code;
      roster = [{ id: 0, name: nick(), ready: false }];
      sync();
      return;
    }
    const c = (hostLink = instance.connect(prefix + code, {
      reliable: true,
      metadata: { version: 5, name: nick() },
    }));
    const lost = () => {
      if (c === hostLink) reset("Host disconnected");
    };
    c.on("error", lost);
    c.on("close", lost);
    c.on("data", (m) => {
      if (c !== hostLink) return;
      if (m.kind === "error") return reset(m.message);
      if (m.kind === "room") {
        if (pending) {
          clearTimeout(timer);
          pending = false;
          room = code;
        }
        me = m.id;
        roster = m.roster;
        mode = m.mode;
        menu();
      }
      if (m.kind === "state" && room) {
        if (!m.world.grid) m.world.grid = world.grid;
        world = m.world;
        paused = m.paused;
        lastFrame = performance.now();
        display();
      }
      if (m.kind === "menu") {
        world = null;
        paused = false;
        closePopup();
        display();
        menu();
      }
    });
  });
}
$("make").onclick = () => connect(true);
$("join").onclick = () => connect(false);
$("code").onkeydown = (e) => {
  if (e.key === "Enter") connect(false);
};
$("leave").onclick = () => reset();
$("copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText(room);
    statusText("Code copied");
  } catch {
    statusText("Room code • " + room);
  }
};
$("ready").onclick = () => {
  if (hosting) {
    localSeat().ready = !localSeat().ready;
    sync();
  } else send(hostLink, { kind: "ready", ready: !localSeat().ready });
};
for (const m of ["Classic", "Rogue"])
  $(m.toLowerCase()).onclick = () => {
    if (mode === m) return;
    mode = m;
    roster.forEach((p) => (p.ready = false));
    sync();
  };
$("start").onclick = () => {
  if ($("start").disabled || world) return;
  newGame(room ? roster : [{ id: 0, name: nick() }], mode);
  display();
  broadcast();
};
function broadcast() {
  if (!hosting || !world) return;
  // Reliable, ordered channels let us send terrain only when it changes.
  const key = world.grid.join("");
  const { grid, ...dynamic } = world;
  for (const c of links.values()) {
    if ((c.dataChannel?.bufferedAmount || 0) >= 48000) continue;
    send(c, {
      kind: "state",
      world: c.gridKey === key ? dynamic : world,
      paused,
    });
    c.gridKey = key;
  }
}
function back() {
  if (!hosting) return reset();
  world = null;
  paused = false;
  closePopup();
  roster.forEach((p) => (p.ready = false));
  for (const c of links.values()) {
    c.gridKey = null;
    send(c, { kind: "menu" });
  }
  sync();
  display();
}
function closePopup() {
  $("popup").hidden = true;
  modal = "";
  clearInput();
}
function popup(title, body, options) {
  const a = $("popup"),
    h = document.createElement("h2"),
    p = document.createElement("p");
  h.textContent = title;
  p.textContent = body;
  a.replaceChildren(h, p, ...options.map(([label, fn]) => button(label, fn)));
  a.hidden = false;
  modal = title;
  clearInput();
}
const helpText =
  "Move with the stick or WASD / arrows. Drop with Space. Avoid every blast. In Rogue, dash with Alt and hold E for your ability. Clear each wave, choose a class after wave 2 and shop from wave 5. Esc opens the menu. M toggles sound.";
$("help").onclick = () => popup("Controls", helpText, [["Back", closePopup]]);
$("pause").onclick = () => {
  if (!world || world.phase !== "play") return;
  if (modal) {
    paused = false;
    closePopup();
    broadcast();
    return;
  }
  if (!hostLink) paused = true;
  popup(hostLink ? "Game continues" : "Paused", helpText, [
    ["Resume", $("pause").onclick],
    [hosting ? "Return party to lobby" : "Leave game", back],
  ]);
  broadcast();
};
$("full").onclick = async () => {
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else if (document.documentElement.requestFullscreen)
      await document.documentElement.requestFullscreen();
    else if (document.documentElement.webkitRequestFullscreen)
      document.documentElement.webkitRequestFullscreen();
    else throw Error();
  } catch {
    popup(
      "Fullscreen",
      "On iPhone, use Safari → Share → Add to Home Screen, then launch Bogue from the icon.",
      [["Back", closePopup]],
    );
  }
};
document.onfullscreenchange = () => {
  $("full").textContent = document.fullscreenElement
    ? "Exit full"
    : "⛶ Fullscreen";
};
const audio = new Audio("audio/drop.ogg");
$("sound").onclick = () => {
  muted = !muted;
  $("sound").textContent = muted ? "Sound off" : "Sound on";
};
let lastBombs = 0;
function display() {
  const p = world?.players.find((a) => a.id === me),
    phase = world?.phase || "menu";
  if (lastPhase !== phase) {
    closePopup();
    lastPhase = phase;
    window.scrollTo(0, 0);
  }
  $("menu").hidden = $("brand").hidden = !!p;
  $("hud").hidden = !p;
  $("pause").hidden = phase !== "play";
  $("touch").hidden = phase !== "play" || !p?.hp || paused;
  if (!p) return;
  const r = world.mode === "Rogue";
  $("dash").hidden = $("skill").hidden = !r;
  $("dash").textContent = p.dash ? "Dash " + Math.ceil(p.dash) : "Dash";
  $("skill").textContent = p.skill
    ? "Skill " + Math.ceil(p.skill)
    : ["Burst", "Turret", "Slash", "Frost", "Heal", "Sprint"][p.job] || "Stick";
  $("hud").textContent =
    (p.hp ? "♥ " + p.hp + "  •  " + p.name : "Spectating") +
    "\n" +
    (r
      ? "Wave " + world.level + " • " + world.foes.length + " left"
      : "Alive " + world.players.filter((q) => q.hp).length) +
    "   +" +
    p.cap +
    "  R" +
    p.range;
  if (world.bombs.length > lastBombs && !muted) audio.play().catch(() => {});
  lastBombs = world.bombs.length;
  if (hostLink && paused && modal !== "Host paused")
    popup("Host paused", "Waiting for host", [["Leave", back]]);
  if (!paused && modal === "Host paused") closePopup();
  if (phase === "end" && !modal)
    popup(world.title, r ? "Wave " + world.level : "Old Quarry", [
      [
        hostLink ? "Leave room" : hosting ? "Return to lobby" : "Main menu",
        back,
      ],
    ]);
  if (phase === "shop" || phase === "class") {
    const shop = phase === "shop",
      title = p.done
        ? "Waiting for party"
        : shop
          ? "Shop • " + p.coins + " coins"
          : "Choose a class";
    if (modal === title) return;
    const choose = (n) => {
      if (hostLink) send(hostLink, { kind: "choice", n });
      else choice(me, n);
    };
    const opts = p.done
      ? []
      : (shop ? upgrades : classes).map((s, i) => [s, () => choose(i)]);
    if (shop && !p.done) opts.push(["Ready", () => choose(-1)]);
    popup(
      title,
      p.done
        ? "Next wave starts when everyone is ready"
        : shop
          ? "3 coins per upgrade"
          : "Pick your ability",
      opts.concat([[hosting ? "End run" : "Leave", back]]),
    );
  }
}
let keys = new Set(),
  stick = [0, 0],
  finger = null,
  lastSent = "",
  sentAt = 0;
function clearInput() {
  keys.clear();
  finger = null;
  stick = [0, 0];
  $("stick").firstChild.style.transform = "";
}
window.onblur = clearInput;
window.onkeydown = (e) => {
  if (!world || e.repeat) return;
  if (["Escape", "Enter"].includes(e.code)) return $("pause").click();
  if (e.code === "KeyM") return $("sound").click();
  if (!modal) {
    e.preventDefault();
    keys.add(e.code);
  }
};
window.onkeyup = (e) => keys.delete(e.code);
const pad = $("stick");
pad.onpointerdown = (e) => {
  finger = e.pointerId;
  pad.setPointerCapture(finger);
  pad.onpointermove(e);
};
pad.onpointermove = (e) => {
  if (e.pointerId !== finger) return;
  const b = pad.getBoundingClientRect(),
    x = e.clientX - b.left - b.width / 2,
    y = e.clientY - b.top - b.height / 2,
    l = Math.hypot(x, y),
    d = Math.max(b.width * 0.32, l);
  stick = l < b.width * 0.09 ? [0, 0] : [x / d, y / d];
  pad.firstChild.style.transform =
    "translate(" + stick[0] * 70 + "%," + stick[1] * 70 + "%)";
};
pad.onlostpointercapture =
  pad.onpointercancel =
  pad.onpointerup =
    (e) => {
      if (finger === e.pointerId) {
        finger = null;
        stick = [0, 0];
        pad.firstChild.style.transform = "";
      }
    };
for (const k of ["drop", "dash", "skill"]) {
  const b = $(k);
  b.onpointerdown = (e) => {
    b.setPointerCapture(e.pointerId);
    keys.add(k);
    input(performance.now());
  };
  b.onlostpointercapture =
    b.onpointercancel =
    b.onpointerup =
      () => keys.delete(k);
}
document.oncontextmenu = (e) => {
  if (world) e.preventDefault();
};
// Keep a brief tap until the next simulation tick even if its release
// arrived in the same network batch.
function setInput(id, a) {
  const old = controls[id];
  if (old?.unread) for (let k = 2; k < 5; k++) a[k] = Math.max(a[k], old[k]);
  a.unread = true;
  controls[id] = a;
}
function input(now) {
  const has = (...k) => +k.some((v) => keys.has(v));
  const a = [
    stick[0] || has("KeyD", "ArrowRight") - has("KeyA", "ArrowLeft"),
    stick[1] || has("KeyS", "ArrowDown") - has("KeyW", "ArrowUp"),
    has("drop", "Space"),
    has("dash", "AltLeft", "AltRight"),
    has("skill", "KeyE"),
  ];
  if (hostLink) {
    if (a.join() !== lastSent || now - sentAt > 400) {
      send(hostLink, { kind: "input", keys: a });
      lastSent = a.join();
      sentAt = now;
    }
  } else setInput(0, a);
}
let then = performance.now(),
  acc = 0,
  net = 0;
function frame(now) {
  const dt = Math.min(0.1, (now - then) / 1000);
  then = now;
  if (world) {
    input(now);
    if (!hostLink) {
      if (!paused) {
        acc += dt;
        while (acc >= 1 / 60) {
          step(1 / 60);
          for (const a of Object.values(controls)) a.unread = false;
          acc -= 1 / 60;
        }
      }
      if ((net += dt) >= 0.05) {
        net = 0;
        broadcast();
      }
      display();
    } else if (now - lastFrame > 15000) reset("Host stopped responding");
  }
  render(now);
  requestAnimationFrame(frame);
}
menu();
display();
requestAnimationFrame(frame);
