"""Drive the REAL wall's flashcards tile with real mouse events through the Chrome DevTools Protocol (stdlib only, no websocket package).

Run:  python tests/live_check.py [grafana-dashboard-url]
Default URL: http://mini-mac:3000/d/wall-top?kiosk&theme=dark&hideLogo=true   (slot 06 is on wall-top; anonymous viewers can open it)
Reads the tile through the page, clicks the three zones with Input.dispatchMouseEvent, and prints PASS/FAIL. Changes nothing on the server.
"""
import base64
import json
import os
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request

URL = sys.argv[1] if len(sys.argv) > 1 else "http://mini-mac:3000/d/wall-top?kiosk&theme=dark&hideLogo=true"
CHROMES = [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
           "/usr/bin/google-chrome", "/usr/bin/chromium"]
PORT = 9333


class WS:
    def __init__(self, url):
        u = urllib.parse.urlparse(url)
        host, port, path = u.hostname, u.port, u.path
        self.s = socket.create_connection((host, port), timeout=30)
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall(("GET %s HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % (path, host, port, key)).encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            buf += self.s.recv(4096)
        self.buf = buf.split(b"\r\n\r\n", 1)[1]
        self.n = 0

    def _read(self, n):
        while len(self.buf) < n:
            self.buf += self.s.recv(65536)
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def send(self, obj):
        data = json.dumps(obj).encode()
        hdr = bytearray([0x81])
        ln = len(data)
        hdr += bytes([0x80 | ln]) if ln < 126 else bytes([0x80 | 126]) + struct.pack(">H", ln) if ln < 65536 else bytes([0x80 | 127]) + struct.pack(">Q", ln)
        mask = os.urandom(4)
        self.s.sendall(bytes(hdr) + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def recv(self):
        msg = b""
        while True:
            b1, b2 = self._read(2)
            ln = b2 & 0x7F
            if ln == 126:
                ln = struct.unpack(">H", self._read(2))[0]
            elif ln == 127:
                ln = struct.unpack(">Q", self._read(8))[0]
            payload = self._read(ln)
            if b1 & 0x0F in (1, 0):
                msg += payload
                if b1 & 0x80:
                    return json.loads(msg)

    def call(self, method, **params):
        self.n += 1
        self.send({"id": self.n, "method": method, "params": params})
        while True:
            r = self.recv()
            if r.get("id") == self.n:
                if "error" in r:
                    raise RuntimeError(r["error"])
                return r["result"]


def main():
    chrome = next(c for c in CHROMES if os.path.exists(c))
    prof = tempfile.mkdtemp(prefix="fc-live-")
    proc = subprocess.Popen([chrome, "--headless=new", "--disable-gpu", "--no-sandbox", "--remote-debugging-port=%d" % PORT, "--user-data-dir=" + prof,
                             "--window-size=1920,1080", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    res = []
    try:
        for _ in range(60):
            try:
                tabs = json.load(urllib.request.urlopen("http://127.0.0.1:%d/json" % PORT))
                break
            except Exception:
                time.sleep(0.5)
        ws = WS(next(t for t in tabs if t["type"] == "page")["webSocketDebuggerUrl"])
        ws.call("Page.enable")
        ws.call("Page.navigate", url=URL)
        ev = lambda js: ws.call("Runtime.evaluate", expression=js, returnByValue=True)["result"].get("value")
        for _ in range(60):
            time.sleep(1)
            if ev("!!document.querySelector('.wl-fc .fc-card')"):
                break
        else:
            print("FAIL the flashcards tile never appeared on", URL)
            return 1
        time.sleep(1)

        def shown():
            return ev("(function(){var r=document.querySelector('.wl-fc');return JSON.stringify({side:r.querySelector('.fc-side').textContent,text:r.querySelector('.fc-text').textContent,pos:r.querySelector('.fc-pos').textContent})})()")

        def click(frac):
            box = json.loads(ev("(function(){var r=document.querySelector('.wl-fc .fc-card').getBoundingClientRect();return JSON.stringify({l:r.left,t:r.top,w:r.width,h:r.height})})()"))
            x, y = box["l"] + box["w"] * frac, box["t"] + box["h"] / 2
            for typ in ("mouseMoved", "mousePressed", "mouseReleased"):
                ws.call("Input.dispatchMouseEvent", type=typ, x=x, y=y, button="left", clickCount=1)
            time.sleep(0.5)
            return json.loads(shown())

        def check(name, cond, extra=""):
            res.append(cond)
            print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  -> " + str(extra)))

        s0 = json.loads(shown())
        sets = ev("document.querySelector('.fc-sel').options.length")
        check("the tile is on the wall and lists at least one set", sets >= 1, sets)
        check("a card starts on its word side, card 1", s0["side"] == "WORD" and s0["pos"].startswith("1 /"), s0)
        total = int(s0["pos"].split("/")[1])
        s = click(0.5)
        check("real click in the middle flips to the definition", s["side"] == "DEFINITION" and s["pos"] == s0["pos"], s)
        s = click(0.5)
        check("a second middle click flips back", s["side"] == "WORD", s)
        s = click(0.9)
        check("right edge goes to card 2", s["pos"].startswith("2 /") and s["side"] == "WORD", s)
        s = click(0.1)
        check("left edge goes back to card 1", s["pos"].startswith("1 /"), s)
        s = click(0.1)
        check("going back from card 1 wraps to the last card", s["pos"] == "%d / %d" % (total, total), s)
        s = click(0.9)
        check("going forward from the last card wraps to card 1", s["pos"].startswith("1 /"), s)
        ev("document.querySelector('.fc-tg').click()")
        time.sleep(0.5)
        s = json.loads(shown())
        check("the DEF switch shows the definition immediately", s["side"] == "DEFINITION", s)
        s = click(0.9)
        check("the next card also starts on its definition", s["side"] == "DEFINITION" and s["pos"].startswith("2 /"), s)
        ev("document.querySelector('.fc-tg').click()")
        time.sleep(0.5)
        s = json.loads(shown())
        check("switching back to WORD shows the word", s["side"] == "WORD", s)
        geo = json.loads(ev("(function(){var r=document.querySelector('.wl-fc'),b=r.querySelector('.fc-bar'),c=r.querySelector('.fc-card'),i=r.querySelector('.fc-in').getBoundingClientRect();"
                            "return JSON.stringify({bar:b.getBoundingClientRect().height/i.height,card:c.getBoundingClientRect().height/i.height})})()"))
        check("on the real wall the bar is ~20% and the card ~80%", abs(geo["bar"] - 0.2) < 0.03 and abs(geo["card"] - 0.8) < 0.03, geo)
        box = json.loads(ev("(function(){var r=document.querySelector('.fc-sh').getBoundingClientRect();return JSON.stringify({x:r.left+r.width/2,y:r.top+r.height/2})})()"))
        before = []
        for _ in range(total):
            before.append(json.loads(shown())["text"])
            click(0.9)
        for typ in ("mouseMoved", "mousePressed", "mouseReleased"):
            ws.call("Input.dispatchMouseEvent", type=typ, x=box["x"], y=box["y"], button="left", clickCount=1)
        time.sleep(0.5)
        s = json.loads(shown())
        after = []
        for _ in range(total):
            after.append(json.loads(shown())["text"])
            click(0.9)
        check("a real click on the shuffle button lights it and restarts at card 1", ev("document.querySelector('.fc-sh').classList.contains('on')") and s["pos"].startswith("1 /"), s)
        check("shuffling keeps every card exactly once", sorted(after) == sorted(before), (before, after))
        check("shuffling changes the order", after != before or total < 2, (before, after))
        ev("var s=document.querySelector('.fc-sel');s.selectedIndex=0;s.dispatchEvent(new Event('change',{bubbles:true}))")
        time.sleep(0.5)
        check("choosing a set shows its first card", json.loads(shown())["pos"].startswith("1 /"), shown())
    finally:
        proc.kill()
    bad = res.count(False)
    print("\n%d checks, %d failed" % (len(res), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
