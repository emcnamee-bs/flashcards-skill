"""Headless-Chrome behaviour tests for server/flashcards.js, run against the tile HTML the (patched) server really renders.

Run:  python tests/run_browser_tests.py            (needs Chrome or Edge; SLOT_WRITER_DIR as in test_server.py)
Builds a throwaway harness page that holds the tile at several panel sizes, drives it with synthetic clicks, and prints PASS/FAIL per check.
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
SRC = os.environ.get("SLOT_WRITER_DIR") or os.path.join(ROOT, ".scratch")
os.environ.setdefault("GRAFANA_TOKEN", "test")
os.environ.setdefault("WALL_KEY", "test")
sys.path.insert(0, SRC)
import app  # noqa: E402

CHROMES = [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
           "/usr/bin/google-chrome", "/usr/bin/chromium", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]

LONG_BACK = ("A deliberately long definition that runs to the full two hundred and forty characters allowed on a card back, so the layout test "
             "proves that the text is shrunk to fit inside the card rather than overflowing it or being clipped somewhere unreadable now.")
LONG_FRONT = "Time to first successful provisioning cycle"   # 42 chars

SPEC = {"project": "flashcards", "name": "Flashcards", "slot": 6, "flashcards": {"sets": [
    {"id": "canaries", "name": "Canaries", "cards": [
        {"front": "Canary", "back": "A scripted test player that exercises provisioning."},
        {"front": "Streak", "back": "Successes since the last error bucket."},
        {"front": LONG_FRONT, "back": LONG_BACK[:240]},
        {"front": "Update", "back": "Probe that checks a player picks up a new firmware."}]},
    {"id": "wall", "name": "Grafana Wall, a set with a long name", "cards": [
        {"front": "Slot", "back": "One of 18 squares across the three monitors."},
        {"front": "Tile", "back": "The card drawn in a slot."}]},
    {"id": "ids", "name": "Identifiers", "cards": [
        {"front": "Pool", "back": "A named group of players."},
        {"front": "existingSecretName", "back": "The Kubernetes Secret whose keys become the pod's env vars."},
        {"front": "runnerMetricsPorts", "back": "pool=port pairs naming the runner's metrics port."},
        {"front": "image.repository", "back": "The one ECR repo holding every canary image."},
        {"front": "serviceAccount.annotations", "back": "Extra metadata on the pod's identity."}]}]}}

HARNESS = r"""<!doctype html><meta charset="utf-8"><title>fc</title>
<style>body{margin:0;background:#000;font-family:Inter,sans-serif}.panel{overflow:hidden;margin:10px}</style>
<div id="panels"></div><pre id="res"></pre>
<script>
var TILE = __TILE__, LONG_FRONT_JS = "__LF__";
var SIZES = [[540, 469], [640, 540], [460, 400]];
var out = [], sleep = function (ms) { return new Promise(function (r) { setTimeout(r, ms); }); };
function ok(name, cond, extra) { out.push({ name: name, pass: !!cond, extra: extra === undefined ? "" : String(extra) }); }
function click(el, frac) { var r = el.getBoundingClientRect(); el.dispatchEvent(new MouseEvent("click", { bubbles: true, clientX: r.left + r.width * frac, clientY: r.top + r.height / 2 })); }
function q(root, s) { return root.querySelector(s); }
function shown(root) { return { side: q(root, ".fc-side").textContent, text: q(root, ".fc-text").textContent, pos: q(root, ".fc-pos").textContent }; }
async function run(w, h, idx) {
  if (window.wallFlashcards && window.wallFlashcards.reset) window.wallFlashcards.reset();   // each size starts from a clean in-memory state
  document.getElementById("panels").textContent = "";
  var panel = document.createElement("div"); panel.className = "panel"; panel.style.width = w + "px"; panel.style.height = h + "px";
  panel.innerHTML = TILE; document.getElementById("panels").appendChild(panel);
  var root = panel.querySelector(".wl-fc"), tag = "[" + w + "x" + h + "] ";
  if (idx === 0) { var s = document.createElement("script"); s.src = "__JS__"; document.head.appendChild(s); await sleep(1500); }
  else await sleep(1200);
  var card = q(root, ".fc-card"), bar = q(root, ".fc-bar");
  var st = shown(root);
  ok(tag + "starts on first card, word side", st.side === "WORD" && st.text === "Canary" && st.pos === "1 / 4", JSON.stringify(st));
  // layout: bar ~20%, card ~80%
  var inner = q(root, ".fc-in").getBoundingClientRect(), bh = bar.getBoundingClientRect().height, ch = card.getBoundingClientRect().height;
  ok(tag + "title bar is ~20% of the tile", Math.abs(bh / inner.height - 0.2) < 0.03, (bh / inner.height).toFixed(3));
  ok(tag + "card is ~80% of the tile", Math.abs(ch / inner.height - 0.8) < 0.03, (ch / inner.height).toFixed(3));
  ok(tag + "bar controls fit on one row", bar.scrollWidth <= bar.clientWidth + 1 && q(root, ".fc-sel").getBoundingClientRect().width >= 60,
     bar.scrollWidth + "/" + bar.clientWidth + " sel=" + q(root, ".fc-sel").getBoundingClientRect().width);
  ok(tag + "toggle starts on WORD (off)", q(root, ".fc-tg").getAttribute("aria-checked") === "false");
  // zones
  click(card, 0.50); await sleep(300); st = shown(root);
  ok(tag + "center click flips to definition", st.side === "DEFINITION" && st.text.indexOf("A scripted test player") === 0 && st.pos === "1 / 4", JSON.stringify(st));
  click(card, 0.26); await sleep(300); st = shown(root);
  ok(tag + "26% is still the flip zone", st.side === "WORD" && st.pos === "1 / 4", JSON.stringify(st));
  click(card, 0.74); await sleep(300); st = shown(root);
  ok(tag + "74% is still the flip zone", st.side === "DEFINITION" && st.pos === "1 / 4", JSON.stringify(st));
  click(card, 0.80); await sleep(300); st = shown(root);
  ok(tag + "right 25% goes next and starts on the word", st.pos === "2 / 4" && st.side === "WORD" && st.text === "Streak", JSON.stringify(st));
  click(card, 0.10); await sleep(300); st = shown(root);
  ok(tag + "left 25% goes back", st.pos === "1 / 4" && st.text === "Canary", JSON.stringify(st));
  click(card, 0.10); await sleep(300); st = shown(root);
  ok(tag + "back from the first card wraps to the last", st.pos === "4 / 4" && st.text === "Update", JSON.stringify(st));
  click(card, 0.90); await sleep(300); st = shown(root);
  ok(tag + "next from the last card wraps to the first", st.pos === "1 / 4" && st.text === "Canary", JSON.stringify(st));
  click(card, 0.24); await sleep(300); st = shown(root);
  ok(tag + "24% is the left zone", st.pos === "4 / 4", JSON.stringify(st));
  click(card, 0.76); await sleep(300); st = shown(root);
  ok(tag + "76% is the right zone", st.pos === "1 / 4", JSON.stringify(st));
  // flipped card resets to the configured side on navigation
  click(card, 0.5); await sleep(300); click(card, 0.9); await sleep(300); st = shown(root);
  ok(tag + "a flipped card does not carry its flip to the next card", st.side === "WORD" && st.pos === "2 / 4", JSON.stringify(st));
  click(card, 0.1); await sleep(300);
  // toggle
  click(q(root, ".fc-tg"), 0.5); await sleep(300); st = shown(root);
  ok(tag + "toggle to DEF shows the definition at once", q(root, ".fc-tg").getAttribute("aria-checked") === "true" && st.side === "DEFINITION" && st.pos === "1 / 4", JSON.stringify(st));
  click(card, 0.9); await sleep(300); st = shown(root);
  ok(tag + "with DEF first, the next card starts on its definition", st.side === "DEFINITION" && st.pos === "2 / 4" && st.text.indexOf("Successes since") === 0, JSON.stringify(st));
  click(card, 0.5); await sleep(300); st = shown(root);
  ok(tag + "with DEF first, a flip shows the word", st.side === "WORD" && st.text === "Streak", JSON.stringify(st));
  // long text fits (card 3: long front, long back)
  click(card, 0.9); await sleep(300);
  var t = q(root, ".fc-text"), fits = t.scrollHeight <= t.clientHeight + 1 && t.scrollWidth <= t.clientWidth + 1;
  ok(tag + "long definition fits in the card", fits && shown(root).side === "DEFINITION", t.scrollHeight + "/" + t.clientHeight + " font=" + t.style.fontSize);
  click(card, 0.5); await sleep(300); t = q(root, ".fc-text");
  fits = t.scrollHeight <= t.clientHeight + 1 && t.scrollWidth <= t.clientWidth + 1;
  ok(tag + "long word/phrase fits in the card", fits && shown(root).side === "WORD", t.scrollHeight + "/" + t.clientHeight + " font=" + t.style.fontSize);
  // set selection
  var sel = q(root, ".fc-sel");
  ok(tag + "dropdown lists all sets with counts", sel.options.length === 3 &&sel.options[0].textContent === "Canaries (4)" && sel.options[1].value === "wall", Array.prototype.map.call(sel.options, function (o) { return o.textContent; }).join("|"));
  sel.value = "wall"; sel.dispatchEvent(new Event("change", { bubbles: true })); await sleep(300); st = shown(root);
  ok(tag + "choosing a set shows its first card per the toggle (DEF)", st.pos === "1 / 2" && st.side === "DEFINITION" && st.text.indexOf("One of 18") === 0, JSON.stringify(st));
  click(q(root, ".fc-tg"), 0.5); await sleep(300); st = shown(root);
  ok(tag + "toggle back to WORD shows the word", st.side === "WORD" && st.text === "Slot", JSON.stringify(st));
  click(card, 0.1); await sleep(300); click(card, 0.1); await sleep(300); st = shown(root);
  ok(tag + "two-card set wraps correctly going back twice", st.pos === "1 / 2", JSON.stringify(st));
  sel.value = "canaries"; sel.dispatchEvent(new Event("change", { bubbles: true })); await sleep(300); st = shown(root);
  ok(tag + "choosing the first set again restarts at card 1", st.pos === "1 / 4" && st.text === "Canary" && st.side === "WORD", JSON.stringify(st));
  // a long single word shrinks to stay on ONE line (the definition side may still wrap)
  sel.value = "ids"; sel.dispatchEvent(new Event("change", { bubbles: true })); await sleep(300);
  var fonts = {};
  for (var k = 0; k < 5; k++) {
    st = shown(root); t = q(root, ".fc-text");
    var rg = document.createRange(); rg.selectNodeContents(t);
    var rw = rg.getBoundingClientRect().width;
    fonts[st.text] = parseInt(t.style.fontSize, 10);
    ok(tag + "word '" + st.text + "' sits on one line inside the card", st.side === "WORD" && rg.getClientRects().length === 1 && rw <= t.clientWidth + 1,
       rg.getClientRects().length + " line(s) " + Math.round(rw) + "/" + t.clientWidth + " font=" + t.style.fontSize);
    if (k === 1) {
      click(card, 0.5); await sleep(300);
      ok(tag + "its definition is allowed to wrap normally", shown(root).side === "DEFINITION" && getComputedStyle(q(root, ".fc-text")).whiteSpace !== "nowrap", getComputedStyle(q(root, ".fc-text")).whiteSpace);
      click(card, 0.5); await sleep(300);
    }
    click(card, 0.9); await sleep(300);
  }
  ok(tag + "longer words get a smaller font than a short word", fonts["existingSecretName"] < fonts["Pool"] && fonts["serviceAccount.annotations"] <= fonts["existingSecretName"], JSON.stringify(fonts));
  sel.value = "canaries"; sel.dispatchEvent(new Event("change", { bubbles: true })); await sleep(300);
  // shuffle (Math.random forced to 0 gives the fixed Fisher-Yates order [1,2,3,0])
  var sh = q(root, ".fc-sh"), real = Math.random;
  ok(tag + "shuffle button is in the bar and starts unlit", !!sh && !sh.classList.contains("on"));
  Math.random = function () { return 0; };
  click(sh, 0.5); await sleep(300); st = shown(root);
  Math.random = real;
  ok(tag + "shuffle jumps to card 1 of the new order, on the word side", st.pos === "1 / 4" && st.side === "WORD" && st.text === "Streak", JSON.stringify(st));
  ok(tag + "shuffle button lights up once shuffled", q(root, ".fc-sh").classList.contains("on"));
  var seen = [st.text];
  for (var w = 0; w < 4; w++) { click(card, 0.9); await sleep(300); seen.push(shown(root).text); }
  ok(tag + "the shuffled order is followed card by card and wraps", seen.join("|") === ["Streak", LONG_FRONT_JS, "Update", "Canary", "Streak"].join("|"), seen.join("|"));
  click(card, 0.1); await sleep(300); st = shown(root);
  ok(tag + "back from the first shuffled card wraps to the last shuffled card", st.pos === "4 / 4" && st.text === "Canary", JSON.stringify(st));
  var perms = 0, identity = 0;
  for (var t2 = 0; t2 < 6; t2++) {
    click(sh, 0.5); await sleep(300);
    var o = [shown(root).text];
    for (var w2 = 0; w2 < 3; w2++) { click(card, 0.9); await sleep(300); o.push(shown(root).text); }
    if (o.slice().sort().join("|") === ["Canary", "Streak", LONG_FRONT_JS, "Update"].sort().join("|")) perms++;
    if (o.join("|") === ["Canary", "Streak", LONG_FRONT_JS, "Update"].join("|")) identity++;
  }
  ok(tag + "random shuffles keep every card exactly once", perms === 6, perms + "/6");
  ok(tag + "a shuffle never leaves the original order", identity === 0, identity);
  Math.random = function () { return 0; }; click(sh, 0.5); await sleep(300); Math.random = real;
  var sel0 = q(root, ".fc-sel");
  sel0.value = "wall"; sel0.dispatchEvent(new Event("change", { bubbles: true })); await sleep(300);
  ok(tag + "another set is not shuffled by default", !q(root, ".fc-sh").classList.contains("on") && shown(root).text === "Slot", JSON.stringify(shown(root)));
  sel0.value = "canaries"; sel0.dispatchEvent(new Event("change", { bubbles: true })); await sleep(300); st = shown(root);
  ok(tag + "a set keeps its shuffled order when you come back to it", q(root, ".fc-sh").classList.contains("on") && st.pos === "1 / 4" && st.text === "Streak", JSON.stringify(st));
  // persistence of set + toggle only
  var saved = JSON.parse(localStorage.getItem("wlfc:flashcards") || "{}");
  ok(tag + "set and toggle are remembered, card position is not", saved.set === "canaries" && saved.defFirst === false && saved.i === undefined, JSON.stringify(saved));
  if (idx === sizes_last()) { await persistenceAcrossRebuild(); }
}
function sizes_last() { return SIZES.length - 1; }
async function persistenceAcrossRebuild() {
  // Grafana may replace the element: a fresh root must come back up on the same set/switch with the card position kept in memory.
  var panel = document.createElement("div"); panel.className = "panel"; panel.style.cssText = "width:540px;height:469px";
  panel.innerHTML = TILE; document.getElementById("panels").appendChild(panel); await sleep(1500);
  var root = panel.querySelector(".wl-fc");
  ok("a re-rendered tile is rebuilt by the page script", !!q(root, ".fc-card") && shown(root).text.length > 0, JSON.stringify(shown(root)));
}
(async function () {
  try { for (var k = 0; k < SIZES.length; k++) { localStorage.clear(); await run(SIZES[k][0], SIZES[k][1], k); } }
  catch (e) { ok("harness ran without exception", false, e && e.stack); }
  document.getElementById("res").textContent = "RESULT" + JSON.stringify(out) + "ENDRESULT";
})();
</script>"""


def main():
    sp = app.validate(SPEC)
    panels, _ = app.render_tile(6, 5, sp)
    tile = panels[0]["options"]["content"]
    # the boot image's onload loads the script from the slot-writer port; the harness loads the file directly instead
    tmp = tempfile.mkdtemp(prefix="fc-harness-")
    js = os.path.join(ROOT, "server", "flashcards.js")   # always the repo's script, whatever copy the slot-writer dir holds
    page = HARNESS.replace("__LF__", LONG_FRONT).replace("__TILE__", json.dumps(tile)).replace("__JS__", "file:///" + js.replace("\\", "/").lstrip("/"))
    path = os.path.join(tmp, "harness.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    chrome = next((c for c in CHROMES if os.path.exists(c)), None)
    if not chrome:
        print("no Chrome/Edge found")
        return 2
    cmd = [chrome, "--headless=new", "--disable-gpu", "--no-sandbox", "--allow-file-access-from-files", "--user-data-dir=" + os.path.join(tmp, "profile"),
           "--virtual-time-budget=120000", "--window-size=1400,1000", "--dump-dom", "file:///" + path.replace("\\", "/")]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=240, encoding="utf-8", errors="replace")
    dom = r.stdout
    if "RESULT" not in dom:
        print("no result from the harness\n", r.stderr[-800:], dom[-800:])
        return 2
    res = json.loads(dom.split("RESULT", 1)[1].split("ENDRESULT", 1)[0].replace("&quot;", '"').replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">"))
    bad = [x for x in res if not x["pass"]]
    for x in res:
        print(("PASS " if x["pass"] else "FAIL ") + x["name"] + ("" if x["pass"] else "   -> " + x["extra"]))
    print("\n%d checks, %d failed" % (len(res), len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
