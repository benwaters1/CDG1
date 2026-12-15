"""A photograph beside words is as tall as the words, on every public page (15 Dec 2026).

WHAT WENT WRONG. A split -- words on one side, a photograph on the other, the
commonest section on the public site -- drew its photograph side by side as
a 4:5 portrait, 776px tall at full width, whatever stood beside it, and
centred the two. Two short paragraphs therefore floated in the middle of a
field of empty sand, a third of the photograph's height above them and a
third below. The owner, of the private retreat page: "this looks terrible
the design", then "are other pages like that where it looks shit?", and
"those big gaps dont look good ... it doesnt make you want to scroll".
Measured before the fix, at 1440px: thirteen sections on eight pages, as bad
as one paragraph 100px tall beside the 776px photograph (the church on the
weddings page) and 210px beside it (the light on the photoshoots page). A
class that drew the photograph landscape (g-sp--few, 9 Nov) had fixed it one
section at a time, which is how seven more pages still had it.

THE RULE NOW (gudanes-pictures.css, after the split). Side by side, the row is
as tall as the words and the photograph fills it: never shorter than 24rem,
never taller than 44rem, and beside words longer than that it stays in view
while they are read. A small photograph tucked over the big one's corner
hangs from the big one's foot, not the column's. Framed photographs, the
occasions list and the list that keeps its photograph in view (.g-how) have
their own rules and are left out.

WHY A BROWSER. Whether words float is a sum: how many words, in what font, in
a column how wide. No reading of the stylesheet can do that arithmetic, so the
real pages are rendered through the test client, loaded into headless Chrome
with this suite's machinery (test_staff_header_on_a_phone), and measured.

WHAT IS MEASURED, on every page in the sitemap that has a split:

  - At 1440, 1100 and 920px (920 is just past the 56rem line where the two go
    side by side): the words start level with the photograph, and the
    photograph is as tall as the words, within the floor and the ceiling.
  - A tucked photograph overlaps the big one's foot.
  - On a phone (390px), stacked, the photograph is still a 4:5 portrait and
    the page does not scroll sideways.
  - The history page's postcards and engravings (.g-hist__grid), a different
    layout with the same fault: side by side, one 200-300px tall was centred
    beside 500-600px of history. It now starts level with the words and stays
    beside them while they are read (position: sticky).

THE CONTROL. The same pages again at 1440 with the old look put back by a
style block (centred, 4:5; the history grid centred and still): the check must
find words floating, and a postcard floating, or it is not able to see the
fault it is here for.
"""
import json
import os
import shutil
import subprocess
import tempfile

from _harness import Suite
import _harness
import test_staff_header_on_a_phone as phone
from test_copy_unchanged import public_paths

m = _harness.m

SIDE_BY_SIDE = (1440, 1100, 920)
PHONE = 390
FLOOR, CEILING = 384, 704          # 24rem and 44rem
LEVEL = 24                          # words may start this far from the photograph's top
SLACK = 32                          # an eyebrow's margin, a last paragraph's
# Pages known to have a split side by side; each must be measured, so a
# sitemap that loses one cannot make the run quietly smaller.
KNOWN = ("/events/private", "/events/weddings", "/events/photoshoots", "/history", "/whats-on")
# A postcard is a framed object with its own margin; it may start this far from the words' column.
POSTCARD_LEVEL = 72

# The look before 15 Dec, for the control.
OLD_RULES = """<style>@media (min-width: 56rem){
  .g .g-sp:not(.g-sp--framed):not(.g-sp--occ):not(:has(.g-how)){ align-items: center !important; }
  .g .g-sp .g-sp__main{ position: static !important; height: auto !important; min-height: 0 !important; }
  .g .g-sp .g-sp__main img{ position: static !important; height: auto !important; aspect-ratio: 4 / 5 !important; }
}
.g .g-hist__grid{ align-items: center !important; }
.g .g-hist__grid > *{ position: static !important; }</style>"""

PROBE = r"""
<style>.g .g-rv{ opacity: 1 !important; transform: none !important; transition: none !important; }</style>
<script>
(function () {
  var q = {};
  location.hash.slice(1).split('&').forEach(function (kv) {
    var p = kv.split('='); q[p[0]] = decodeURIComponent(p[1] || '');
  });
  function rect(el) {
    var r = el.getBoundingClientRect();
    return {t: r.top, b: r.bottom, l: r.left, r: r.right, w: r.width, h: r.height};
  }
  // Where the words are: from the top of the first thing in the column to the
  // foot of the last, not the column's box, which the row stretches.
  function words(col) {
    var t = null, b = null;
    [].forEach.call(col.children, function (k) {
      var r = k.getBoundingClientRect();
      if (r.height < 1 || getComputedStyle(k).display === 'none') return;
      t = t === null ? r.top : Math.min(t, r.top);
      b = b === null ? r.bottom : Math.max(b, r.bottom);
    });
    return t === null ? null : {t: t, b: b, h: b - t};
  }
  function go() {
    var de = document.documentElement, out = {
      id: q.id, asked: +q.w, vw: de.clientWidth, docW: de.scrollWidth, splits: []};
    [].forEach.call(document.querySelectorAll('main .g-sp'), function (sp) {
      var col = sp.querySelector(':scope > .g-sp__text'), main = sp.querySelector('.g-sp__main');
      if (!col || !main) return;
      var head = sp.querySelector('h2, h3') || (sp.closest('section') || sp).querySelector('h2, h3');
      var c = rect(col), p = rect(main), img = main.querySelector('img'), tuck = sp.querySelector('.g-sp__tuck');
      out.splits.push({
        head: head ? head.textContent.trim().replace(/\s+/g, ' ').slice(0, 48) : '(no heading)',
        ordinary: !sp.matches('.g-sp--framed, .g-sp--occ') && !sp.querySelector('.g-how'),
        side: p.l >= c.r - 2 || p.r <= c.l + 2,
        words: words(col), photo: p, img: img ? rect(img) : null, tuck: tuck ? rect(tuck) : null});
    });
    out.hist = [];
    [].forEach.call(document.querySelectorAll('main .g-hist__grid'), function (g) {
      var col = g.querySelector(':scope > .g-hist__text');
      var fig = [].filter.call(g.children, function (k) { return k !== col; })[0];
      if (!col || !fig) return;
      var h = g.querySelector('h2, h3'), c = rect(col), f = rect(fig);
      out.hist.push({head: h ? h.textContent.trim().slice(0, 48) : '(no heading)',
                     side: f.l >= c.r - 2 || f.r <= c.l + 2, words: words(col), fig: f,
                     position: getComputedStyle(fig).position});
    });
    parent.postMessage(JSON.stringify(out), '*');
  }
  window.addEventListener('load', function () { setTimeout(go, 0); });
})();
</script>
"""


def run():
    s = Suite("a photograph beside words is as tall as the words")

    s.section("The measuring")
    browser = phone.find_browser()
    if not s.check("a browser to measure with was found", browser,
                   detail="install Chrome or Chromium, or set GUDANES_CHROME to one -- "
                          "this suite measures and cannot without one"):
        return s

    client = m.app.test_client()
    pages = []                                   # (path, html)
    for path in public_paths(client):
        r = client.get(path)
        body = r.get_data(as_text=True)
        if r.status_code != 200 or 'class="g-sp' not in body:
            continue
        page = phone.standalone(body)
        if not s.check(f"{path} can be fitted with the probe", phone.PROBE in page):
            continue
        pages.append((path, page.replace(phone.PROBE, PROBE)))
    got = [p for p, _ in pages]
    s.check("every page known to have a split is measured", all(k in got for k in KNOWN),
            detail=f"missing {[k for k in KNOWN if k not in got]}")
    if not pages:
        return s

    files, frames = [], []
    for path, page in pages:
        files.append(page)
        for w in SIDE_BY_SIDE + (PHONE,):
            frames.append({"page": len(files) - 1, "width": w, "path": path, "control": False})
        files.append(page.replace("</head>", OLD_RULES + "</head>", 1))
        frames.append({"page": len(files) - 1, "width": 1440, "path": path, "control": True})

    workdir = tempfile.mkdtemp(prefix="gudanes_split_")
    try:
        for i, page in enumerate(files):
            with open(os.path.join(workdir, f"page{i}.html"), "w", encoding="utf-8") as fh:
                fh.write(page)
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
    got = [(f, seen[i]) for i, f in enumerate(frames) if i in seen]
    s.check("each frame is the width asked for", all(d["vw"] == f["width"] for f, d in got),
            detail=str([(f["path"], f["width"], d["vw"]) for f, d in got if d["vw"] != f["width"]][:5]))

    def faults(d):
        """Every ordinary split, side by side, whose words float or whose photograph is the wrong height."""
        out = []
        for sp in d["splits"]:
            if not (sp["ordinary"] and sp["side"] and sp["words"]):
                continue
            w, p = sp["words"], sp["photo"]
            if abs(w["t"] - p["t"]) > LEVEL:
                out.append(f"{sp['head']}: its words start {round(w['t'] - p['t'])}px below the photograph's top")
            # As tall as the words, give or take a margin, and never past the floor or the ceiling.
            lo = max(FLOOR, min(CEILING, w["h"] - SLACK)) - 3
            hi = min(CEILING, max(FLOOR, w["h"] + SLACK)) + 3
            if not lo <= p["h"] <= hi:
                out.append(f"{sp['head']}: words {round(w['h'])}px, photograph {round(p['h'])}px")
        return out

    real = [(f, d) for f, d in got if not f["control"]]
    sides = [(f, d) for f, d in real if f["width"] in SIDE_BY_SIDE]
    counted = sum(1 for _, d in sides for sp in d["splits"] if sp["ordinary"] and sp["side"])
    s.check(f"splits were measured side by side ({counted})", counted >= 3 * len(KNOWN),
            detail="too few: the probe is not finding them")

    s.section("Side by side, the photograph is as tall as the words")
    for w in SIDE_BY_SIDE:
        bad = [f"{f['path']} -- {x}" for f, d in sides if f["width"] == w for x in faults(d)]
        s.check(f"at {w}px, no words float beside a photograph", not bad, detail="; ".join(bad[:6]))
    tucks = []
    for f, d in sides:
        for sp in d["splits"]:
            if sp["ordinary"] and sp["side"] and sp["tuck"]:
                t, p = sp["tuck"], sp["photo"]
                if not t["t"] < p["b"] < t["b"]:
                    tucks.append(f"{f['path']} at {f['width']}: {sp['head']} (photograph's foot {round(p['b'])}, "
                                 f"tuck {round(t['t'])}-{round(t['b'])})")
    s.check("a tucked photograph hangs over the big one's foot", not tucks, detail="; ".join(tucks[:4]))

    s.section("The history page's postcards start level with the words, and stay beside them")

    def floating_postcards(d):
        out = []
        for g in d.get("hist", []):
            w, f = g["words"], g["fig"]
            if not (g["side"] and w) or f["h"] >= w["h"] - 100:
                continue          # stacked, or as tall as the words: nothing to float in
            if abs(f["t"] - w["t"]) > POSTCARD_LEVEL:
                out.append(f"{g['head']}: starts {round(f['t'] - w['t'])}px below the words")
            if g["position"] != "sticky":
                out.append(f"{g['head']}: does not stay beside the words ({g['position']})")
        return out
    hist = [(f, d) for f, d in sides if f["path"] == "/history"]
    counted = sum(1 for _, d in hist for g in d.get("hist", []) if g["side"])
    s.check(f"its grids were measured side by side ({counted})", counted >= 3 * len(SIDE_BY_SIDE),
            detail="too few: the probe is not finding them")
    bad = [f"at {f['width']}: {x}" for f, d in hist for x in floating_postcards(d)]
    s.check("no postcard floats in the middle of its column", not bad, detail="; ".join(bad[:6]))

    s.section("On a phone, stacked, the portrait stays")
    phones = [(f, d) for f, d in real if f["width"] == PHONE]
    wide = [f"{f['path']} ({d['docW']}px)" for f, d in phones if d["docW"] > d["vw"] + 1]
    s.check("no page scrolls sideways", not wide, detail=", ".join(wide))
    shape = [f"{f['path']}: {sp['head']} {round(sp['img']['w'])}x{round(sp['img']['h'])}"
             for f, d in phones for sp in d["splits"]
             if sp["ordinary"] and sp["img"] and sp["img"]["w"] and abs(sp["img"]["h"] / sp["img"]["w"] - 1.25) > .02]
    s.check("every split's photograph is 4:5", not shape, detail="; ".join(shape[:4]))

    s.section("The control: the old look put back")
    found = [x for f, d in got if f["control"] for x in faults(d)]
    s.check(f"with the old rule back, the check finds words floating ({len(found)})", len(found) >= 5,
            detail="it cannot see the fault it is here for: " + "; ".join(found[:3]))
    found = [x for f, d in got if f["control"] and f["path"] == "/history" for x in floating_postcards(d)]
    s.check(f"and finds postcards floating on the history page ({len(found)})", len(found) >= 2,
            detail="it cannot see the fault it is here for: " + "; ".join(found[:3]))
    return s
