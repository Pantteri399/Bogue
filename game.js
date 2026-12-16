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
const round = Math.round;
const runtime = "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/";
const modules =
  "bogue saves alchemy chambers attire character forge dungeon rogue advanced echo encounters trials tactics ritual heraldry vault web_engine".split(
    " ",
  );
let loading,
  engine,
  world = null,
  controls = {},
  orders = [],
  session = [],
  serial = 0,
  dirty = false;
async function boot() {
  if (!window.loadPyodide)
    await new Promise((ok, fail) => {
      const script = document.createElement("script");
      script.src = runtime + "pyodide.js";
      script.onload = ok;
      script.onerror = () => fail(Error("Python download failed"));
      document.head.append(script);
    });
  const py = await loadPyodide({
    indexURL: runtime,
    env: { PYTHONHASHSEED: "0" },
  });
  await Promise.all([
    py.loadPackage("pygame-ce"),
    ...modules.map(async (name) => {
      const filename = name + ".py",
        response = await fetch(filename, { cache: "no-cache" });
      if (!response.ok) throw Error(filename + " unavailable");
      py.FS.writeFile(filename, await response.text());
    }),
  ]);
  engine = py.pyimport("web_engine");
}
async function prepare() {
  if (engine) return true;
  popup(
    "Loading Bogue",
    "Preparing the original Python engine and artwork. The first download is about 18 MB.",
    [],
  );
  try {
    await (loading ??= boot());
    closePopup();
    return true;
  } catch (e) {
    console.error(e);
    loading = null;
    popup(
      "Could not load Bogue",
      "Check your connection and allow cdn.jsdelivr.net. " +
        e.message.slice(0, 160),
      [["Back", closePopup]],
    );
    return false;
  }
}
function party(message) {
  for (const c of links.values()) send(c, message);
}
function readSave() {
  try {
    return localStorage.getItem(room ? "party-ascent" : "ascent");
  } catch {
    return null;
  }
}
function saveRun() {
  try {
    localStorage.setItem(room ? "party-ascent" : "ascent", engine.checkpoint());
    return true;
  } catch (e) {
    console.error(e);
    return false;
  }
}
function begin(config) {
  session = config.seats;
  controls = {};
  orders = [];
  serial = 0;
  world = JSON.parse(engine.start(JSON.stringify(config), me));
  dirty = true;
  paused = false;
  lastFrame = then = performance.now();
  acc = 0;
  lastSent = "";
  display();
}
function runFrames(frames) {
  const level = world.level;
  world = JSON.parse(engine.advance(JSON.stringify(frames)));
  if (!hostLink && world.level > level) saveRun();
  serial += frames.length;
  dirty = true;
  display();
}
function choose(n) {
  if (hostLink) send(hostLink, { kind: "choice", n });
  else orders.push([0, n]);
}
function receiveFrames(m) {
  if (!world) return;
  lastFrame = performance.now();
  if (m.frames.length) runFrames(m.frames);
  if (m.check !== undefined && engine.digest() !== m.check)
    throw Error("Game states diverged. Rejoin a new round.");
}
function tickHost(n) {
  // Catch-up ticks in this batch share a single input sample.
  const inputs = session.map((id) => (controls[id] || [0, 0, 0, 0, 0]).slice());
  const frames = [];
  for (const a of Object.values(controls)) a.unread = false;
  while (n-- > 0) {
    frames.push([inputs, orders]);
    orders = [];
  }
  const prev = serial;
  runFrames(frames);
  if (hosting) {
    const msg = { kind: "frames", frames };
    if (Math.floor(serial / 90) !== Math.floor(prev / 90))
      msg.check = engine.digest();
    party(msg);
  }
}
function gameError(e) {
  console.error(e);
  if (hosting) back();
  else reset();
  popup(
    "Game interrupted",
    String(e.message).split("\n").filter(Boolean).at(-1),
    [["Back", closePopup]],
  );
}
