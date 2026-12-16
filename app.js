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
const prefix = "bogue-ascent51-";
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
  $("difficulty").disabled = online && !hosting;
  $("load").hidden =
    pending || (online && !hosting) || mode !== "Rogue" || !readSave();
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
  $("load").disabled = $("start").disabled;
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
  for (const [id, c] of links)
    send(c, {
      kind: "room",
      id,
      roster,
      mode,
      level: $("difficulty").selectedIndex,
    });
}
// One round-trip probe per guest. Only the host measures and reports latency.
let latency = {};
let probeId = 0;
setInterval(() => {
  if (!hosting || !world || paused) return;
  for (const [id, c] of links) {
    const now = performance.now();
    if (c.probe && now - c.probe.start < 5000) continue;
    if (c.probe) delete latency[id];
    c.probe = { token: ++probeId, start: now };
    send(c, { kind: "ping", token: probeId });
  }
  party({ kind: "latency", values: latency });
}, 1000);
function reset(msg = "Invite up to 9 friends") {
  latency = {};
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
  delete latency[id];
  links.delete(id);
  delete controls[id];
  roster = roster.filter((p) => p.id !== id);
  if (world) {
    back();
    statusText("A player left. Reassemble the party to restart.");
  }
  if (kick) send(c, { kind: "error", message: "Removed by host" });
  setTimeout(() => c.close(), 300);
  sync();
}
function accept(c) {
  const owner = peer;
  c.on("open", () => {
    if (owner !== peer) return c.close();
    if (world || links.size >= 9 || c.metadata?.version !== 51) {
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
      if (m.kind === "pong" && c.probe && m.token === c.probe.token) {
        latency[id] = Math.round(performance.now() - c.probe.start);
        c.probe = null;
        return;
      }
      if (m.kind === "ready" && !world) {
        p.ready = !!m.ready;
        sync();
      }
      if (
        m.kind === "choice" &&
        world?.phase === "shop" &&
        Number.isInteger(m.n) &&
        !orders.some(([i]) => i === session.indexOf(id))
      )
        orders.push([session.indexOf(id), m.n]);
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
      metadata: { version: 51, name: nick() },
    }));
    const lost = () => {
      if (c === hostLink) reset("Host disconnected");
    };
    c.on("error", lost);
    c.on("close", lost);
    c.on("data", (m) => {
      if (c !== hostLink) return;
      if (m.kind === "ping") return send(c, { kind: "pong", token: m.token });
      if (m.kind === "latency") {
        latency = m.values;
        return;
      }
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
        $("difficulty").selectedIndex = m.level;
        menu();
      }
      try {
        if (m.kind === "start" && room && engine) begin(m.config);
        if (m.kind === "frames") receiveFrames(m);
        if (m.kind === "pause" && world) {
          paused = m.paused;
          lastFrame = performance.now();
          display();
        }
      } catch (e) {
        gameError(e);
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
$("ready").onclick = async () => {
  if (!(await prepare()) || !localSeat()) return;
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
$("difficulty").onchange = () => {
  roster.forEach((p) => (p.ready = false));
  sync();
};
async function launch(saved = false) {
  if ($("start").disabled || world || !(await prepare()) || $("start").disabled)
    return;
  const config = {
    mode,
    seed: crypto.getRandomValues(new Uint32Array(1))[0],
    seats: room ? roster.map((p) => p.id) : [0],
    level: $("difficulty").selectedIndex,
    save: saved ? readSave() : null,
  };
  try {
    begin(config);
    party({ kind: "start", config });
  } catch (e) {
    gameError(e);
  }
}
$("start").onclick = () => launch();
$("load").onclick = () => launch(true);
function broadcast() {
  if (hosting) party({ kind: "pause", paused });
}
function back() {
  if (!hosting) return reset();
  world = null;
  paused = false;
  closePopup();
  roster.forEach((p) => (p.ready = false));
  for (const c of links.values()) {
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
  a.scrollTop = 0;
  modal = title;
  clearInput();
}
let showFPS = false;
try {
  showFPS = localStorage.getItem("showFPS") === "1";
} catch {}
let sampleStart = performance.now(),
  painted = 0;
function countFrame(now) {
  if (!showFPS) return;
  painted++;
  if (now - sampleStart >= 1000) {
    $("fps").textContent =
      Math.round((1000 * painted) / (now - sampleStart)) + " FPS";
    $("fps").hidden = false;
    sampleStart = now;
    painted = 0;
  }
}
let fastGraphics = true;
try {
  fastGraphics = localStorage.getItem("graphics") !== "smooth";
} catch {}
function settings() {
  popup(
    "Settings",
    "Blue shows skill recharge. Gold shows dash recharge. Ping appears above 100 ms.",
    [
      [
        "Graphics • " + (fastGraphics ? "Fast" : "Smooth"),
        () => {
          fastGraphics = !fastGraphics;
          dirty = true;
          try {
            localStorage.setItem("graphics", fastGraphics ? "fast" : "smooth");
          } catch {}
          settings();
        },
      ],
      [
        "FPS counter • " + (showFPS ? "On" : "Off"),
        () => {
          showFPS = !showFPS;
          try {
            localStorage.setItem("showFPS", showFPS ? "1" : "0");
          } catch {}
          $("fps").hidden = true;
          painted = 0;
          sampleStart = performance.now();
          settings();
        },
      ],
      [
        "Back",
        () => {
          closePopup();
          if (world) $("pause").click();
        },
      ],
    ],
  );
}
$("settings").onclick = settings;
const helpText =
  "Move with the stick or WASD / arrows. Drop with Space. Avoid every blast. In Rogue, dash with Alt and hold E for your ability. Blast north, hunt gold keys, explore both wings and gather at the exit. Choose a class after round 2. Every fifth round ends with a boss. Esc opens the menu. M toggles sound.";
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
    ["Settings", settings],
    ...(world.mode === "Rogue" ? [["My character", sheet]] : []),
    ...(!hostLink && world.mode === "Rogue"
      ? [
          [
            "Save run",
            () => {
              if (!saveRun()) {
                popup("Save unavailable", "Enable storage for this site.", [
                  ["Resume", $("pause").onclick],
                ]);
                return;
              }
              $("pause").click();
            },
          ],
        ]
      : []),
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
const music = new Audio();
music.loop = true;
music.volume = 0.24;
function soundtrack() {
  const file = world?.mode === "Rogue" ? "iron" : "drift";
  if (!world || muted) return music.pause();
  if (music.dataset.file !== file) {
    music.dataset.file = file;
    music.src = "audio/" + file + ".ogg";
  }
  music.play().catch(() => {});
}
document.addEventListener("pointerdown", () => {
  if (world && music.paused && !muted) soundtrack();
});
const clips = new Map();
function playSound(f) {
  const name =
    typeof f === "string"
      ? f
      : { 110: "burst", 320: "drop", 1050: "pickup" }[f];
  if (!name || muted) return;
  if (!clips.has(name)) clips.set(name, new Audio("audio/" + name + ".ogg"));
  const a = clips.get(name);
  a.volume = 0.35;
  a.currentTime = 0;
  a.play().catch(() => {});
}
$("sound").onclick = () => {
  muted = !muted;
  soundtrack();
  $("sound").textContent = muted ? "Sound off" : "Sound on";
};
const amounts = (obj) =>
  Object.entries(obj)
    .filter(([, n]) => n)
    .map(([k, n]) => n + " " + k)
    .join(" • ");
function sheet() {
  const p = world.players.find((a) => a.id === me);
  popup(
    p.job || "Unbound",
    [
      "Level " + p.level + " • XP " + world.xp + "/" + world.threshold,
      "HP " + p.hp + " • Dash " + p.charges,
      "Capacity " + p.cap + " • Range " + p.range,
      amounts(world.bag),
      ...JSON.parse(engine.inventory()).map(
        ([group, name, value, info]) =>
          [group, name, value].filter(Boolean).join(" • ") + "\n" + info,
      ),
    ]
      .filter(Boolean)
      .join("\n"),
    [
      [
        "Back",
        () => {
          closePopup();
          if (world.phase === "shop") {
            shopKey = "";
            display();
          } else {
            $("pause").click();
          }
        },
      ],
    ],
  );
}
let shopKey = "";
function updateLabel(id, text) {
  const node = $(id);
  if (node.textContent !== text) node.textContent = text;
}
function display() {
  const p = world?.players.find((a) => a.id === me),
    phase = world?.phase || "menu";
  const phaseChanged = lastPhase !== phase;
  if (phaseChanged) {
    closePopup();
    shopKey = "";
    controls = {};
    lastSent = "";
    lastPhase = phase;
    sampleStart = performance.now();
    painted = 0;
    $("fps").hidden = true;
    soundtrack();
    window.scrollTo(0, 0);
  }
  if (phaseChanged) {
    $("menu").hidden = $("brand").hidden = !!p;
    $("hud").hidden = !p;
    $("pause").hidden = phase !== "play";
  }
  $("touch").hidden = phase !== "play" || !p?.hp || paused;
  if (!p) return;
  const w = world,
    r = w.mode === "Rogue";
  for (const f of w.sounds) playSound(f);
  w.sounds = [];
  if (phaseChanged) $("dash").hidden = $("skill").hidden = !r;
  updateLabel(
    "dash",
    p.dash ? "Dash " + Math.ceil(p.dash) : "Dash " + (p.charges || ""),
  );
  updateLabel(
    "skill",
    p.skill
      ? "Skill " + Math.ceil(p.skill)
      : {
          Engineer: "Build",
          Knight: "Slash",
          Scout: "Sprint",
          Alchemist: "Frost",
          Warden: "Heal",
          Demolitionist: "Burst",
        }[p.job] || "Stick",
  );
  updateLabel(
    "hud",
    (p.hp ? "♥ " + p.hp : "Out") +
      " • P" +
      (session.indexOf(me) + 1) +
      " • " +
      (r
        ? "Round " +
          w.level +
          "\n" +
          (w.hint || "Rooms " + w.opened + "/" + w.rooms + " • Keys " + w.keys)
        : "Classic • " + Math.ceil(w.time) + "s"),
  );
  if (hostLink && paused && modal !== "Host paused")
    popup("Host paused", "Waiting for host", [["Leave", back]]);
  if (!paused && modal === "Host paused") closePopup();
  if (phase === "end" && !modal)
    popup(w.title, r ? "Round " + w.level : "Old Quarry", [
      [
        hostLink ? "Leave room" : hosting ? "Return to lobby" : "Main menu",
        back,
      ],
    ]);
  if (phase !== "shop") return;
  const key = JSON.stringify([w.stage, w.message, w.ready, w.offers, w.bag]);
  if (key === shopKey) return;
  shopKey = key;
  const options = w.ready
    ? []
    : w.offers.map(([name, desc, cost], i) => [
        name + "  " + amounts(cost) + "\n" + desc,
        () => choose(i),
      ]);
  if (!w.ready && w.refresh && w.stage === "Shop")
    options.push(["Reroll", () => choose(-2)]);
  if (["Shop", "Confirm"].includes(w.stage))
    options.push([w.ready ? "Undo ready" : "Ready", () => choose(-1)]);
  options.push(["My character", sheet], [hosting ? "End run" : "Leave", back]);
  popup(
    w.ready ? "Waiting for party" : w.merchant ? "Merchant" : w.stage,
    w.message + "\n" + amounts(w.bag),
    options,
  );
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
  const controller = navigator.getGamepads?.()[0];
  if (controller && !modal) {
    const pressed = (i) => +!!controller.buttons[i]?.pressed;
    a[0] ||=
      pressed(15) - pressed(14) ||
      (Math.abs(controller.axes[0]) > 0.2 ? controller.axes[0] : 0);
    a[1] ||=
      pressed(13) - pressed(12) ||
      (Math.abs(controller.axes[1]) > 0.2 ? controller.axes[1] : 0);
    a[2] ||= pressed(0);
    a[3] ||= pressed(1);
    a[4] ||= pressed(2);
  }
  if (hostLink) {
    const signature = a.join();
    if (signature !== lastSent || now - sentAt > 400) {
      send(hostLink, { kind: "input", keys: a });
      lastSent = signature;
      sentAt = now;
    }
  } else setInput(0, a);
}
let then = performance.now(),
  acc = 0,
  heartbeat = 0;
function frame(now) {
  const dt = Math.min(0.18, (now - then) / 1000);
  then = now;
  try {
    if (world) {
      if (world.phase === "play" && !paused) input(now);
      if (!hostLink) {
        // The shop only changes when someone makes a choice. Keep the
        // connection alive without replaying identical menus 30 times/sec.
        const active =
          world.phase === "play" || (world.phase === "shop" && orders.length);
        if (!paused && active) {
          acc += dt;
          const n = Math.floor(acc * 30);
          if (n) {
            acc -= n / 30;
            tickHost(n);
          }
        } else if (hosting && now - heartbeat > 1200) {
          heartbeat = now;
          broadcast();
        }
      } else if (now - lastFrame > 30000) reset("Host stopped responding");
    }
    render(now);
  } catch (e) {
    gameError(e);
  }
  requestAnimationFrame(frame);
}
menu();
display();
requestAnimationFrame(frame);
