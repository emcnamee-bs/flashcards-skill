"""Render the flashcards tile in headless Chrome and save PNGs: python tests/screenshot.py [outdir]

Shows the word side, then (after a flip) the definition side, at the wall's real panel size. Use it to eyeball layout changes.
"""
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_browser_tests as rb  # noqa: E402

PAGE = """<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#000}.panel{width:%dpx;height:%dpx;margin:10px;overflow:hidden}</style>
<div class="panel" id="p"></div>
<script>document.getElementById("p").innerHTML = %s;</script><script src="%s"></script>
<script>setTimeout(function(){ %s }, 800);</script>"""


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(rb.ROOT, ".scratch")
    os.makedirs(out, exist_ok=True)
    sp = rb.app.validate(rb.SPEC)
    tile = rb.app.render_tile(6, 5, sp)[0][0]["options"]["content"]
    js = os.path.join(rb.ROOT, "server", "flashcards.js")
    chrome = next(c for c in rb.CHROMES if os.path.exists(c))
    tmp = tempfile.mkdtemp(prefix="fc-shot-")
    for name, action in (("word", ""), ("definition", "var c=document.querySelector('.fc-card');var r=c.getBoundingClientRect();c.dispatchEvent(new MouseEvent('click',{bubbles:true,clientX:r.left+r.width/2,clientY:r.top+20}));"),
                         ("hover-next", "var c=document.querySelector('.fc-card');var r=c.getBoundingClientRect();c.dispatchEvent(new MouseEvent('mousemove',{bubbles:true,clientX:r.left+r.width*0.9,clientY:r.top+20}));")):
        page = os.path.join(tmp, name + ".html")
        with open(page, "w", encoding="utf-8") as f:
            f.write(PAGE % (540, 469, rb.json.dumps(tile), "file:///" + js.replace("\\", "/"), action))
        png = os.path.join(out, "flashcards-%s.png" % name)
        subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-sandbox", "--allow-file-access-from-files", "--user-data-dir=" + os.path.join(tmp, "p" + name),
                        "--virtual-time-budget=4000", "--window-size=580,500", "--screenshot=" + png, "file:///" + page.replace("\\", "/")],
                       capture_output=True, timeout=120)
        print(png)


if __name__ == "__main__":
    main()
