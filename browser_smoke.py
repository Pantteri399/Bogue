"""Run with python browser_smoke.py after installing Playwright and Chromium.
Default uses local signaling and real RTCDataChannels. Set BOGUE_TEST_DOUBLE=1
to test the UI and simulation via BroadcastChannel without WebRTC.
"""
import json
import os
from pathlib import Path
import shutil
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
from playwright.sync_api import sync_playwright


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def test_browser():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    sockets = {}
    errors = []

    def signal(ws):
        key = parse_qs(urlparse(ws.url).query)["id"][0]
        sockets[key] = ws

        def forward(raw):
            m = json.loads(raw)
            if m.get("dst") in sockets:
                sockets[m["dst"]].send(json.dumps(dict(m, src=key)))

        ws.on_message(forward)
        ws.send('{"type":"OPEN"}')

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"),
            args=["--disable-background-timer-throttling", "--disable-renderer-backgrounding",
                  "--disable-backgrounding-occluded-windows"])
        context = browser.new_context(viewport={"width": 844, "height": 390}, has_touch=True)
        context.route_web_socket("**/peerjs?*", signal)
        if cache := os.getenv("BOGUE_RUNTIME_CACHE"):
            context.route("https://cdn.jsdelivr.net/pyodide/**",
                          lambda route: route.fulfill(
                              path=Path(cache) / route.request.url.split("/")[-1],
                              headers={"Access-Control-Allow-Origin": "*"}))
        if os.getenv("BOGUE_TEST_DOUBLE"):
            context.route("**/peerjs.min.js", lambda route: route.fulfill(path="test_transport.js"))
        def page(i):
            p = context.new_page()
            p.on("pageerror", lambda e: errors.append(str(e)))
            p.goto(f"http://127.0.0.1:{server.server_port}")
            p.fill("#nick", f"Robot {i}")
            return p

        host = page(0)
        host.tap("#make")
        host.wait_for_function("!!room", timeout=6000)
        code = host.evaluate("room")
        guests = []
        for i in range(1, 11):
            p = page(i)
            p.fill("#code", code)
            p.tap("#join")
            if i == 10:
                p.wait_for_function("!pending")
                assert not p.evaluate("room")
                p.close()
                break
            p.wait_for_function("!!room", timeout=8000)
            guests.append(p)
        print("10 seated, 11th refused")
        assert host.is_disabled("#start")
        # Keep two engines in memory for the cross-browser replay check.
        for p in reversed(guests[1:]):
            host.locator(".row button").last.click()
            p.wait_for_function("!room")
            p.close()
        guest = guests[0]
        assert host.evaluate("roster.length===2")
        print("Kick passed")
        for mode in ("Classic", "Rogue"):
            host.tap("#" + mode.lower())
            for p in (host, guest):
                p.wait_for_function(f"mode==='{mode}'")
                p.tap("#ready")
            host.click("#start", timeout=150000)
            guest.wait_for_function("world?.players.length===4" if mode == "Classic" else "world?.players.length===2")
            assert guest.evaluate(f"me===1 && world.mode==='{mode}'")
            if mode == "Classic":
                guest.keyboard.down("Space")
                host.wait_for_function("world.bombs===1")
                guest.keyboard.up("Space")
            else:
                assert guest.evaluate("world.rooms>=12 && world.rooms<=20")
                guest.tap("#dash")
                host.wait_for_function("world.players.some(p=>p.id===1&&p.dash>0)")
                host.wait_for_function("serial>100")
                host.click("#pause")
                guest.wait_for_function("paused")
                assert host.evaluate("engine.digest()") == guest.evaluate("engine.digest()")
            host.evaluate("back()")
            guest.wait_for_function("!world")
            print(mode, "passed")
        assert not errors, errors
        browser.close()
    server.shutdown()


if __name__ == "__main__":
    test_browser()
