// Browser test double for environments that prohibit WebRTC.
const channel = new BroadcastChannel("bogue-test");
class Events {
  constructor() {
    this.handlers = {};
  }
  on(type, fn) {
    (this.handlers[type] ??= []).push(fn);
  }
  emit(type, data) {
    for (const fn of this.handlers[type] || []) fn(data);
  }
}
class Link extends Events {
  constructor(from, to, metadata) {
    super();
    this.from = from;
    this.to = to;
    this.metadata = metadata;
    this.open = true;
  }
  post(kind, data) {
    channel.postMessage({ kind, data, src: this.from, dst: this.to });
  }
  send(data) {
    this.post("data", data);
  }
  close() {
    if (this.open) this.post("close");
    this.open = false;
  }
}
class Peer extends Events {
  constructor(id) {
    super();
    this.id = id;
    this.links = new Map();
    channel.onmessage = ({ data: m }) => {
      if (m.dst !== this.id) return;
      if (m.kind === "connect") {
        const c = new Link(id, m.src, m.data);
        this.links.set(m.src, c);
        this.emit("connection", c);
        c.emit("open");
        return;
      }
      this.links.get(m.src)?.emit(m.kind, m.data);
    };
    setTimeout(() => this.emit("open"), 1);
  }
  connect(to, options) {
    const c = new Link(this.id, to, options.metadata);
    this.links.set(to, c);
    c.post("connect", options.metadata);
    return c;
  }
  destroy() {
    for (const c of this.links.values()) c.close();
    channel.onmessage = null;
  }
}
