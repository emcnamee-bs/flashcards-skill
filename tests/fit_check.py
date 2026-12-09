"""Text-fit check for server/flashcards.js: every card, both sides, at every wall panel size, must sit inside its text box.

Run:  python tests/fit_check.py                      (built-in worst cases; SLOT_WRITER_DIR as in test_server.py)
      python tests/fit_check.py --sets ~/.flashcards/sets   (also every real set on this machine)

For each card side it checks, on the visible text after the flip/next animation has settled:
  - the text's line boxes lie inside the text box (nothing clipped or spilling out),
  - the text keeps 6px clear of the arrow glyphs, the WORD/DEFINITION label or the "n / N" counter,
  - a one-token word (no spaces) stays on one line, a phrase uses at most 2 lines unless its font is down to 22px or less,
  - a word is split mid-token only as the last resort (reported, and failed for any front of 40 characters or fewer).
"""
import glob
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_browser_tests as rb  # noqa: E402

WORST = {"id": "worst", "name": "Worst cases", "cards": [
    {"front": "One controller per player", "back": "Rule that only one runner, in sandbox or apps-a, may drive a given player at a time."},
    {"front": "Heartbeat grace", "back": "x"},
    {"front": "serviceAccount.annotations.eks.amazonaws.com/role-arn", "back": "A single 53-character token with no spaces."},
    {"front": "A" * 60, "back": "Sixty characters, one token: the very worst a front may be."},
    {"front": "Time to first successful provisioning cycle per player", "back": "A long phrase."},
    {"front": "existingSecretName runnerMetricsPorts imagePullSecrets", "back": "Three long tokens in one phrase."},
    {"front": "Leaf-node-TLS-certificate-renewal", "back": "A hyphenated token must not break at its hyphens."},
    {"front": "W" * 12 + " " + "M" * 12, "back": "Wide glyphs."},
    {"front": "Pool", "back": "B" * 240},
    {"front": "Two words", "back": ("word " * 48).strip()}]}

PAGE = r"""<!doctype html><meta charset="utf-8"><title>fit</title>
<style>body{margin:0;background:#000;font-family:Inter,sans-serif}.panel{overflow:hidden;margin:10px}</style>
<div id="panels"></div><pre id="res"></pre>
<script>
var TILE = __TILE__, SETS = __SETS__, SIZES = [[540, 469], [640, 540], [460, 400]];
var out = [], sleep = function (ms) { return new Promise(function (r) { setTimeout(r, ms); }); };
function click(el, frac) { var r = el.getBoundingClientRect(); el.dispatchEvent(new MouseEvent("click", { bubbles: true, clientX: r.left + r.width * frac, clientY: r.top + r.height / 2 })); }
function textRect(node) { var rg = document.createRange(); rg.selectNodeContents(node); return rg; }
function hit(a, b) { var g = 6; return a.left < b.right + g && a.right > b.left - g && a.top < b.bottom + g && a.bottom > b.top - g; }   // closer than 6px counts
async function check(root, tag, set, k, side) {
  var t = root.querySelector(".fc-text"), rg = textRect(t), r = rg.getBoundingClientRect(), box = t.getBoundingClientRect();
  var txt = t.textContent, rects = rg.getClientRects(), tops = {}, lines = 0;
  for (var j = 0; j < rects.length; j++) { var tp = Math.round(rects[j].top); if (rects[j].width > 0 && !tops[tp]) { tops[tp] = 1; lines++; } }
  var font = parseInt(t.style.fontSize, 10), cs = getComputedStyle(t), why = [];
  if (!(r.left >= box.left - 0.5 && r.right <= box.right + 0.5 && r.top >= box.top - 0.5 && r.bottom <= box.bottom + 0.5)) why.push("outside its box");
  ["l", "r"].forEach(function (z) { var g = textRect(root.querySelector(".fc-z." + z)).getBoundingClientRect(); if (hit(r, g)) why.push("touches arrow " + z); });
  [".fc-side", ".fc-pos"].forEach(function (s) { var g = textRect(root.querySelector(s)).getBoundingClientRect(); if (hit(r, g)) why.push("touches " + s); });
  var front = side === "WORD", multi = /\s/.test(txt);
  if (front && !multi && lines !== 1 && cs.overflowWrap !== "anywhere") why.push("token on " + lines + " lines");
  if (front && multi && lines > 2 && font > 22) why.push(lines + " lines at " + font + "px");
  if (front && cs.overflowWrap === "anywhere" && txt.length <= 40) why.push("split mid-word");
  out.push({ name: tag + set + " #" + (k + 1) + " " + side + " '" + txt.slice(0, 40) + "'", pass: why.length === 0,
             extra: why.join(", ") + " | font=" + font + " lines=" + lines + " wrap=" + cs.overflowWrap + " text=" + Math.round(r.width) + "x" + Math.round(r.height) + " box=" + Math.round(box.width) + "x" + Math.round(box.height) });
}
async function run(w, h) {
  var panel = document.createElement("div"); panel.className = "panel"; panel.style.width = w + "px"; panel.style.height = h + "px";
  panel.innerHTML = TILE; document.getElementById("panels").appendChild(panel); await sleep(1500);
  var root = panel.querySelector(".wl-fc"), card = root.querySelector(".fc-card"), sel = root.querySelector(".fc-sel"), tag = w + "x" + h + " ";
  for (var s = 0; s < SETS.length; s++) {
    sel.value = SETS[s][0]; sel.dispatchEvent(new Event("change", { bubbles: true })); await sleep(300);
    for (var k = 0; k < SETS[s][1]; k++) {
      await check(root, tag, SETS[s][0], k, root.querySelector(".fc-side").textContent);
      click(card, 0.5); await sleep(300);
      await check(root, tag, SETS[s][0], k, root.querySelector(".fc-side").textContent);
      click(card, 0.9); await sleep(300);
    }
  }
  panel.remove();
}
(async function () {
  try { localStorage.clear(); for (var k = 0; k < SIZES.length; k++) await run(SIZES[k][0], SIZES[k][1]); }
  catch (e) { out.push({ name: "harness ran without exception", pass: false, extra: e && e.stack }); }
  document.getElementById("res").textContent = "RESULT" + JSON.stringify(out) + "ENDRESULT";
})();
</script><script src="__JS__"></script>"""


def main():
    sets = [WORST]
    if "--sets" in sys.argv:
        d = os.path.expanduser(sys.argv[sys.argv.index("--sets") + 1])
        for p in sorted(glob.glob(os.path.join(d, "*.json"))):
            s = json.load(open(p, encoding="utf-8"))
            sets.append({"id": s.get("id") or os.path.splitext(os.path.basename(p))[0], "name": s.get("title") or s.get("name") or "set", "cards": s["cards"]})
    sp = rb.app.validate({"project": "flashcards", "name": "Flashcards", "slot": 6, "flashcards": {"sets": sets}})
    tile = rb.app.render_tile(6, 5, sp)[0][0]["options"]["content"]
    tmp = tempfile.mkdtemp(prefix="fc-fit-")
    js = os.environ.get("FC_JS") or os.path.join(rb.ROOT, "server", "flashcards.js")   # FC_JS: check another copy (e.g. the deployed one)
    page = (PAGE.replace("__TILE__", json.dumps(tile)).replace("__SETS__", json.dumps([[s["id"], len(s["cards"])] for s in sets]))
            .replace("__JS__", "file:///" + js.replace("\\", "/").lstrip("/")))
    path = os.path.join(tmp, "fit.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    chrome = next((c for c in rb.CHROMES if os.path.exists(c)), None)
    if not chrome:
        print("no Chrome/Edge found")
        return 2
    cmd = [chrome, "--headless=new", "--disable-gpu", "--no-sandbox", "--allow-file-access-from-files", "--user-data-dir=" + os.path.join(tmp, "profile"),
           "--virtual-time-budget=3000000", "--window-size=1400,1000", "--dump-dom", "file:///" + path.replace("\\", "/")]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600, encoding="utf-8", errors="replace")
    dom = r.stdout
    if "RESULT" not in dom:
        print("no result from the harness\n", r.stderr[-800:], dom[-800:])
        return 2
    res = json.loads(dom.split("RESULT", 1)[1].split("ENDRESULT", 1)[0].replace("&quot;", '"').replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">"))
    bad = [x for x in res if not x["pass"]]
    verbose = "-v" in sys.argv
    for x in res:
        if verbose or not x["pass"]:
            print(("PASS " if x["pass"] else "FAIL ") + x["name"] + "   -> " + x["extra"])
    print("\n%d card sides checked, %d failed" % (len(res), len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
