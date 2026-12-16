"""Run with python browser_smoke.py after installing Playwright and Chromium.
Default uses local signaling and real RTCDataChannels. Set BOGUE_TEST_DOUBLE=1
to test the UI and simulation via BroadcastChannel without WebRTC.
"""
import json
import os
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
            p.tap("#ready")
            guests.append(p)
        print("10 seated, 11th refused")
        assert host.is_disabled("#start")
        host.tap("#ready")
        host.click("#start")
        guest = guests[0]
        guest.wait_for_function("world?.players.length===10")
        assert guest.evaluate("me===1 && world.mode==='Classic'")
        guest.keyboard.down("Space")
        host.wait_for_function("world.bombs.some(b=>b.id===1)")
        guest.keyboard.up("Space")
        host.evaluate("back()")
        guest.wait_for_function("!world")
        host.locator(".row button").first.click()
        guest.wait_for_function("!room")
        assert host.evaluate("roster.length===9")
        print("Classic input and kick passed")
        host.tap("#rogue")
        for p in [host]+guests[1:]:
            p.wait_for_function("mode==='Rogue'")
            p.tap("#ready")
        host.click("#start")
        guest = guests[1]
        guest.wait_for_function("world?.mode==='Rogue'")
        guest.tap("#dash")
        host.wait_for_function("world.players.some(p=>p.id===2&&p.dash>0)")
        host.evaluate("world.foes=[]")
        host.wait_for_function("world.level===2")
        host.evaluate("world.foes=[]")
        for p in [host]+guests[1:]:
            p.get_by_text("Knight", exact=True).click()
        host.wait_for_function("world.level===3")
        assert host.evaluate("world.players.every(p=>p.job===2)")
        assert not errors, errors
        print("Rogue dash and class choices passed")
        browser.close()
    server.shutdown()


if __name__ == "__main__":
    test_browser()
