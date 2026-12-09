"""A photograph cropped to fill its frame is fetched for the width it is drawn at.

WHAT WENT WRONG. On 28 November 2026 the owner sent a screenshot of the
estate from the air that opens the rooms on the home page: "this photo is
all fuzzy". The file is 1,600px and sharp. The page asked for the wrong copy.

The photographs say sizes="auto, <a guess>", and public_base's script puts
the width each one is drawn at in place of the guess. Both read the width of
the picture's BOX. A photograph cropped to fill its box (object-fit: cover)
is drawn wider than its box whenever the box is a taller shape than the
photograph, and only its middle shows. The aerial is a 4:3 photograph in a
card 366 by 812 at 1280px: drawn 1,082 wide, it was sent the 480px copy and
stretched it to more than twice its size. The retreat tiles on /workshops
were the same, drawn 1.9 times the width they were fetched for. Nothing
errored; every page rendered.

WHAT THE PAGE DOES NOW. Where a cropped photograph is drawn wider than its
box, the script gives sizes the drawn width and takes auto off (a browser
that knows auto reads the box instead of anything after it), and marks the
picture data-drawn so a resize finds it again. Every other photograph keeps
"auto, <its width>" as before. A picture whose tag does not give its shape
is measured again once it has loaded.

Taking auto off also takes off what Chrome gives a picture with auto:
contain: size, a 150px floor on its height. The first version of this fix
let that go, and one tile on /workshops (the mountain walk) dropped from 150
to 122px at 1024 while the tiles beside it stayed at 150 -- caught by the
layout check below. So the script hands the picture whatever containment the
browser was giving it, and nothing moves.

WHAT IS MEASURED, in headless Chrome (the plumbing of
test_staff_header_on_a_phone), at 1440, 1280, 1024 and 800px, on the home
page and /workshops:
- every cropped photograph that loads lazily (the script's to size) is
  offered at no less than the width it is drawn at -- the box's width for
  "auto", the figure otherwise. A hero is not: it is fetched before any
  script runs, and says sizes="100vw" (size_the_heroes);
- the aerial is among them, and drawn well past its box, so the case that
  went wrong is the case being measured;
- the photographs not drawn past their box keep "auto, ";
- not one picture's box moves: the fix changes which copy is fetched, never
  the layout (taking auto off also takes off Chrome's contain: size, which
  must not matter here);
- a picture with no width and height on its tag, cropped in a tall box, is
  given its drawn width once it has loaded.

THE CONTROL. The same pages with the script as it was before put back must be
reported: the aerial offered at its box's width, and the loaded picture too.
No browser is a failure, not a skip; set GUDANES_CHROME.
"""
import os
import re
import shutil
import subprocess
import tempfile

from _harness import Suite
import _harness
import test_staff_header_on_a_phone as phone

WIDTHS = (1440, 1280, 1024, 800)
PAGES = (("the home page", "/"), ("the retreats", "/workshops"))
AERIAL = "from-the-air-pool-garden"

# public_base's script as it was before 28 Nov 2026, for the control.
OLD_SCRIPT = """<script>
(function(){
  function fit(){
    document.querySelectorAll('img[srcset][sizes^="auto"]').forEach(function(i){
      var w = Math.ceil(i.getBoundingClientRect().width);
      if (w > 0) i.sizes = 'auto, ' + w + 'px';
    });
  }
  fit(); window.addEventListener('load', fit);
  var t; window.addEventListener('resize', function(){ clearTimeout(t); t = setTimeout(fit, 200); });
})();
</script>"""

# Every inline script carries the response's CSP nonce, so the tag is matched with whatever it holds.
FIT_SCRIPT = re.compile(r"<script\b[^>]*>\s*/\* 9 Nov 2026, evening \(owner's second review, 3\.1\): "
                        r"sizes=\"auto\".*?</script>", re.S)

# A picture whose tag gives no shape, as pictures_at_their_size writes one by hand: lazy, "auto, 100vw", a real
# file to load, cropped in a box twice as tall as it is wide. Drawn 4:3 in 200 by 400, it is 534 wide. The probe
# gives it its file a second after the page has loaded, as a lazy picture far down the page gets its own when the
# reader scrolls to it: a picture loaded before then is measured by the page's own pass on load, and the path for
# one loaded later never runs. (Lazy loading itself was tried and is not to be relied on in a headless frame: the
# picture was fetched before the scroll.)
LOADED = ('<img id="zloaded" loading="lazy" decoding="async" sizes="auto, 100vw" data-src="{one}" '
          'data-srcset="{one} 800w, {two} 1600w" alt="" '
          'style="display:block;width:200px;height:400px;object-fit:cover">')

PROBE = r"""
<script>
(function () {
  var q = {};
  location.hash.slice(1).split('&').forEach(function (kv) {
    var p = kv.split('='); q[p[0]] = decodeURIComponent(p[1] || '');
  });
  var atLoad = null;
  function go() {
    var de = document.documentElement, out = {id: q.id, vw: de.clientWidth, pics: [], zAtLoad: atLoad};
    [].forEach.call(document.querySelectorAll('img[srcset]'), function (i) {
      var r = i.getBoundingClientRect();
      if (r.width < 1 || r.height < 1) return;
      out.pics.push({src: (i.getAttribute('src') || '').split('/').pop().split('?')[0], id: i.id,
                     w: r.width, h: r.height, x: r.left + scrollX, y: r.top + scrollY,
                     aw: +i.getAttribute('width') || i.naturalWidth, ah: +i.getAttribute('height') || i.naturalHeight,
                     loaded: i.complete && i.naturalWidth > 0, lazy: i.loading === 'lazy',
                     fit: getComputedStyle(i).objectFit, sizes: i.getAttribute('sizes') || '',
                     marked: i.hasAttribute('data-drawn')});
    });
    parent.postMessage(JSON.stringify(out), '*');
  }
  /* The file is given a second after load: a frame is resized as it is laid out, and the page's resize pass
     (200ms after) would otherwise land after the picture had loaded and measure it, whatever the load path does. */
  window.addEventListener('load', function () {
    setTimeout(function () {
      var z = document.getElementById('zloaded');
      if (z) {
        atLoad = z.naturalWidth > 0;
        z.srcset = z.getAttribute('data-srcset'); z.src = z.getAttribute('data-src'); z.scrollIntoView();
      }
      setTimeout(go, 1500);
    }, 1000);
  });
})();
</script>
"""


def drawn(p):
    """The width a picture is drawn at: its box's, or wider where cover crops a taller box."""
    if p["fit"] == "cover" and p["aw"] and p["ah"]:
        return max(p["w"], p["h"] * p["aw"] / p["ah"])
    return p["w"]


def offered(p):
    """The width the browser is told to fetch for: auto reads the box, before anything after it."""
    if p["sizes"].startswith("auto"):
        return p["w"]
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)px\s*", p["sizes"])
    return float(m.group(1)) if m else 0.0


def short(p):
    return (f"{p['src'][:40]} {p['w']:.0f}x{p['h']:.0f} drawn {drawn(p):.0f}, "
            f"offered {offered(p):.0f} (sizes \"{p['sizes']}\")")


def run():
    s = Suite("cropped photographs at their drawn width")

    s.section("The measuring")
    browser = phone.find_browser()
    if not s.check("a browser to measure with was found",
                   browser, detail="install Chrome or Chromium, or set GUDANES_CHROME "
                                   "to one -- this suite measures and cannot without one"):
        return s

    static = "file:///" + os.path.join(_harness.ROOT, "static", "img", "rk").replace("\\", "/").lstrip("/")
    loaded = LOADED.format(one=f"{static}/{AERIAL}-800.jpg", two=f"{static}/{AERIAL}.jpg")
    files, frames = [], []
    for name, path in PAGES:
        r = _harness.m.app.test_client().get(path)
        if not s.check(f"{name} renders", r.status_code == 200, r, detail=f"status {r.status_code}"):
            return s
        page = phone.standalone(r.get_data(as_text=True))
        if not s.check(f"{name} can be fitted with the probe", phone.PROBE in page):
            return s
        page = page.replace(phone.PROBE, PROBE)
        if not s.check(f"{name} carries the sizing script, once", len(FIT_SCRIPT.findall(page)) == 1,
                       detail=f"found {len(FIT_SCRIPT.findall(page))}"):
            return s
        s.check(f"{name}'s script knows a cropped photograph is drawn past its box",
                "objectFit === 'cover'" in page and "data-drawn" in page)
        if path == "/":
            page = page.replace(PROBE, loaded + PROBE, 1)
            s.check("the picture with no shape on its tag goes in at the foot of the home page",
                    page.count('id="zloaded"') == 1)
        old = FIT_SCRIPT.sub(lambda m: OLD_SCRIPT, page)
        for control, html in ((False, page), (True, old)):
            files.append(html)
            for w in WIDTHS:
                frames.append({"page": len(files) - 1, "width": w, "name": name, "control": control})

    workdir = tempfile.mkdtemp(prefix="gudanes_coversizes_")
    try:
        for i, html in enumerate(files):
            with open(os.path.join(workdir, f"page{i}.html"), "w", encoding="utf-8") as fh:
                fh.write(html)
        try:
            seen, proc = phone.measure(browser, frames, workdir)
        except subprocess.TimeoutExpired:
            s.check("the browser finished measuring", False, detail="timed out after 240s")
            return s
    finally:
        shutil.rmtree(workdir, ignore_errors=True)

    missing = [i for i in range(len(frames)) if i not in seen]
    s.check(f"every frame reported back ({len(seen)} of {len(frames)})", not missing,
            detail="the browser said: " + " | ".join(proc.stderr.strip().splitlines()[-3:]))
    got = {(f["name"], f["width"], f["control"]): seen[i] for i, f in enumerate(frames) if i in seen}
    wrong = [f"{k[0]} {k[1]}: {d['vw']}px" for k, d in got.items() if d["vw"] != k[1]]
    s.check("each frame is the width asked for", not wrong, detail="; ".join(wrong))

    def under(d):
        return [p for p in d["pics"] if p["lazy"] and p["fit"] == "cover" and offered(p) < drawn(p) - 1]

    def aerial(d):
        return [p for p in d["pics"] if p["src"].startswith(AERIAL) and p["id"] != "zloaded"]

    def probe_pic(d):
        return [p for p in d["pics"] if p["id"] == "zloaded"]

    s.section("The control: the script as it was must be caught")
    ctl = got.get(("the home page", 1280, True))
    if s.check("the home page was measured at 1280px with the old script", ctl is not None):
        bad = [p for p in under(ctl) if p["src"].startswith(AERIAL) and p["id"] != "zloaded"]
        s.check("the aerial is reported offered at its box's width, not the width it is drawn at", bad,
                detail="; ".join(short(p) for p in aerial(ctl)) or "the aerial was not measured")
        z = probe_pic(ctl)
        s.check("so is the picture with no shape on its tag, once loaded",
                z and z[0]["loaded"] and offered(z[0]) < drawn(z[0]) - 1,
                detail="; ".join(short(p) + (" loaded" if p["loaded"] else " NOT loaded") for p in z)
                or "not measured")
    ctl = got.get(("the retreats", 1280, True))
    if s.check("the retreats were measured at 1280px with the old script", ctl is not None):
        s.check("their cropped tiles are reported too", under(ctl),
                detail="nothing reported: the measuring cannot see the fault")

    for name, _path in PAGES:
        for w in WIDTHS:
            d, c = got.get((name, w, False)), got.get((name, w, True))
            if d is None:
                continue
            s.section(f"{name} at {w}px")
            if name == "the home page":
                a = aerial(d)
                s.check("the estate from the air opens the rooms, and is measured", a,
                        detail="no aerial drawn")
                s.check("it is cropped well past its box: drawn at least twice its box's width",
                        a and all(drawn(p) >= 2 * p["w"] for p in a),
                        detail="; ".join(short(p) for p in a))
                z = probe_pic(d)
                s.check("the picture with no shape on its tag had not loaded until it was scrolled to",
                        d.get("zAtLoad") is False, detail=f"loaded before the scroll: {d.get('zAtLoad')}")
                s.check("it loaded once scrolled to, and was then given its drawn width",
                        z and z[0]["loaded"] and z[0]["marked"] and offered(z[0]) >= drawn(z[0]) - 1,
                        detail="; ".join(short(p) for p in z) or "not measured")
            bad = under(d)
            s.check("every cropped photograph is offered at no less than the width it is drawn at", not bad,
                    detail="; ".join(short(p) for p in bad))
            unmarked = [p for p in d["pics"] if p["lazy"] and not p["sizes"].startswith("auto") and not p["marked"]]
            s.check("a photograph that lost auto is one the script marked as drawn past its box", not unmarked,
                    detail="; ".join(short(p) for p in unmarked))
            kept = [p for p in d["pics"] if p["sizes"].startswith("auto, ")]
            s.check("the rest keep \"auto, <their width>\"", kept,
                    detail="no photograph on the page kept auto")
            if c is not None:
                before = sorted((p["src"], p["id"], round(p["x"]), round(p["y"]), round(p["w"]), round(p["h"]))
                                for p in c["pics"])
                after = sorted((p["src"], p["id"], round(p["x"]), round(p["y"]), round(p["w"]), round(p["h"]))
                               for p in d["pics"])
                moved = sorted(set(before) ^ set(after))
                s.check("not one picture's box moved: only the copy fetched changed", not moved,
                        detail="; ".join(f"{m[0][:36]} at {m[2]},{m[3]} {m[4]}x{m[5]}" for m in moved[:6]))
    return s


if __name__ == "__main__":
    print(run().report())
