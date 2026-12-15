"""No photograph on a public page is drawn as a sliver (15 Dec 2026).

WHAT WENT WRONG. Two stylesheets each gave .g-print a meaning. On 26 Nov
gudanes-pictures.css made it one small print on its own (the bride at the
window on /events/weddings, centred, at most 24rem). On 23 Nov /press had
taken the same name in gudanes.css for its six magazine pages in a row, a
six-column grid. Both rules reached both pages:

  - the bride was drawn in one column of six: 60px wide, a postage stamp above
    the guest's words;
  - the six magazine pages were squeezed into the bride's 24rem, about 50px a
    page, with their captions broken one word to a line.

Nothing errored and every test stayed green, because every word was still on
the page and every photograph still loaded. It was found by looking. The
same thing had happened once already that day (.g-family). The lone print is
now .g-loneprint.

THE CHECK. Every public page in the sitemap is rendered through the test
client and measured in headless Chrome at desktop width (1280) and on a phone
(390). Every photograph in the page's main part that is drawn at all must be
at least MIN_W wide, unless it is one of the few kinds of picture that are
meant to be small, named in SMALL_ON_PURPOSE with the reason. The two pages
that broke are also checked by size, so the fault they had cannot come back
under a rule that happens to keep the floor.

THE CONTROL. The old clash is put back by a style block: the check must find
the slivers on /press and /events/weddings, or it cannot see the fault it is
here for.
"""
import os
import shutil
import subprocess
import tempfile

from _harness import Suite
import _harness
import test_staff_header_on_a_phone as phone
from test_copy_unchanged import public_paths

m = _harness.m

WIDTHS = (1280, 390)
MIN_W = 100
# Pictures that are small by design, by the selector of something they sit in.
SMALL_ON_PURPOSE = {
    ".g-car__thumbs": "a slider's row of thumbnails under a room's photographs, each a button for its photograph",
    ".g-med": "a round medallion: Bruce, or a bathroom, beside a room's facts",
    ".rc-oval": "a guest's oval portrait above their words on the home page",
    ".g-full__ph": "the photograph beside each date in the home page's list of next dates",
    ".g-facil__photo": "a facility's tile, three to a row on a phone",
    "img[src*='Logo']": "the house's mark above a page's last buttons",
}

# The clash of 23 Nov / 26 Nov, put back for the control.
OLD_RULES = """<style>
.g .g-loneprint{ display: grid !important; grid-template-columns: repeat(6, minmax(0, 1fr)) !important; }
.g .g-print{ max-width: 24rem !important; margin-left: auto !important; margin-right: auto !important; }
</style>"""

PROBE = r"""
<style>.g .g-rv{ opacity: 1 !important; transform: none !important; transition: none !important; }</style>
<script>
(function () {
  var q = {};
  location.hash.slice(1).split('&').forEach(function (kv) {
    var p = kv.split('='); q[p[0]] = decodeURIComponent(p[1] || '');
  });
  var SMALL = %s;
  function shown(el) {
    for (var x = el; x && x !== document.body; x = x.parentElement) {
      var cs = getComputedStyle(x);
      if (cs.display === 'none' || cs.visibility === 'hidden' || x.hidden) return false;
      if (x.matches('dialog:not([open]), template, [aria-hidden="true"] *')) return false;
    }
    return true;
  }
  function go() {
    var de = document.documentElement, out = {id: q.id, vw: de.clientWidth, imgs: [], lone: null, press: []};
    [].forEach.call(document.querySelectorAll('main img'), function (i) {
      if (!shown(i)) return;
      var r = i.getBoundingClientRect();
      if (r.width < 1 && r.height < 1) return;
      var why = null;
      Object.keys(SMALL).forEach(function (sel) { if (!why && i.closest(sel)) why = sel; });
      var sec = i.closest('section'), h = sec && sec.querySelector('h1, h2, h3');
      var chain = [], x = i.parentElement;
      while (x && chain.length < 3 && x !== document.body) { if (x.className && typeof x.className === 'string') chain.push(x.className.split(' ')[0]); x = x.parentElement; }
      out.imgs.push({w: Math.round(r.width), h: Math.round(r.height), small: why, chain: chain.join('<'),
                     src: (i.getAttribute('src') || '').split('/').pop().split('?')[0].slice(0, 48),
                     where: h ? h.textContent.trim().replace(/\s+/g, ' ').slice(0, 40) : '(no heading)'});
    });
    // Found by the photograph, not the class: a check keyed on the new name would pass on a page that
    // had gone back to the old one.
    var lone = document.querySelector('main img[src*="bride-at-the-window"]');
    if (lone) out.lone = Math.round(lone.getBoundingClientRect().width);
    [].forEach.call(document.querySelectorAll('main .g-print .g-print__p'), function (p) {
      out.press.push(Math.round(p.getBoundingClientRect().width));
    });
    parent.postMessage(JSON.stringify(out), '*');
  }
  window.addEventListener('load', function () { setTimeout(go, 0); });
})();
</script>
"""


def run():
    s = Suite("no photograph on a public page is drawn as a sliver")

    s.section("The measuring")
    browser = phone.find_browser()
    if not s.check("a browser to measure with was found", browser,
                   detail="install Chrome or Chromium, or set GUDANES_CHROME to one -- "
                          "this suite measures and cannot without one"):
        return s

    import json
    probe = PROBE % json.dumps({k: v for k, v in SMALL_ON_PURPOSE.items()})
    client = m.app.test_client()
    pages = []
    for path in public_paths(client):
        r = client.get(path)
        body = r.get_data(as_text=True)
        if r.status_code != 200 or "<img" not in body:
            continue
        page = phone.standalone(body)
        if not s.check(f"{path} can be fitted with the probe", phone.PROBE in page):
            continue
        pages.append((path, page.replace(phone.PROBE, probe)))
    got_paths = [p for p, _ in pages]
    for must in ("/press", "/events/weddings"):
        s.check(f"{must} is measured", must in got_paths)
    if not pages:
        return s

    files, frames = [], []
    for path, page in pages:
        files.append(page)
        for w in WIDTHS:
            frames.append({"page": len(files) - 1, "width": w, "path": path, "control": False})
        if path in ("/press", "/events/weddings"):
            files.append(page.replace("</head>", OLD_RULES + "</head>", 1))
            frames.append({"page": len(files) - 1, "width": 1280, "path": path, "control": True})

    workdir = tempfile.mkdtemp(prefix="gudanes_tiny_")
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
    real = [(f, d) for f, d in got if not f["control"]]
    counted = sum(len(d["imgs"]) for _, d in real)
    s.check(f"photographs were measured ({counted})", counted >= 200,
            detail="too few: the probe is not finding them")

    def slivers(d):
        return [f"{x['where']}: {x['src']} {x['w']}px (in {x['chain']})" for x in d["imgs"]
                if x["w"] < MIN_W and not x["small"]]

    s.section(f"Every photograph is at least {MIN_W}px wide, unless it is small on purpose")
    for w in WIDTHS:
        bad = [f"{f['path']} -- {x}" for f, d in real if f["width"] == w for x in slivers(d)]
        s.check(f"at {w}px, no photograph is a sliver", not bad, detail="; ".join(bad[:8]))

    s.section("The two pages that broke, by size")
    for f, d in real:
        if f["path"] == "/events/weddings" and f["width"] == 1280:
            s.check("/events/weddings: the bride at the window is a print, not a stamp (300px or more)",
                    (d["lone"] or 0) >= 300, detail=f"drawn {d['lone']}px wide")
        if f["path"] == "/press" and f["width"] == 1280:
            s.check("/press: six magazine pages in the row", len(d["press"]) == 6, detail=str(d["press"]))
            s.check("/press: each page is drawn 150px wide or more", d["press"] and min(d["press"]) >= 150,
                    detail=str(d["press"]))

    s.section("The control: the clash put back")
    for f, d in got:
        if not f["control"]:
            continue
        if f["path"] == "/events/weddings":
            s.check("with the clash back, the bride is found too small", (d["lone"] or 999) < 300,
                    detail=f"drawn {d['lone']}px: the check cannot see the fault it is here for")
        if f["path"] == "/press":
            found = slivers(d) or ([1] if d["press"] and min(d["press"]) < 150 else [])
            s.check("with the clash back, the press pages are found squeezed", bool(found),
                    detail=f"{d['press']}: the check cannot see the fault it is here for")
    return s
