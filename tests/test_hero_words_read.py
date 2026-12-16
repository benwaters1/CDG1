"""The words on a hero photograph can be read, whatever the photograph (16 Dec 2026).

WHAT WENT WRONG. On 26 Nov the wash over every hero photograph was lightened
(owner, of the home page: "its so dark") to a tenth of navy at the top and
half at the foot, and the words were left to their own text shadow. On a dark
photograph that was enough. On a pale one it was not, and seven pages had pale
ones: "Stay the Night" was white on the floral wallpaper and the white beds of
the Family Suite, the kicker above it all but gone and the line under it hard
to make out; the same on the weddings table, the photoshoot's plate, the
clouds over Getting Here, the private table's cloth and the brocante's. Every
word was on the page and every photograph loaded, so nothing reported it.

THE FIX. A soft oval of shade behind the block of words, deepest at its middle
and gone before the photograph's edges (gudanes.css, 16 Dec). The photograph
stays as bright as the owner asked for everywhere the words are not.

THE CHECK. It must hold for a photograph nobody has chosen yet, so it does not
look at the photographs (they are not loaded here anyway). Every public page
with a hero photograph is measured in headless Chrome at desktop width and on a
phone. For each line of words in the hero (the kicker, the title, the line
under it, any other line), at the middle of each line the check works out how
much navy lies between the line and the photograph -- the wash at that height
and the shade at that point, read from the stylesheet as the browser resolved
it -- and puts the line over a WHITE photograph with that navy over it. The
line's own colour against that must still reach MIN_CONTRAST, the figure the
web's accessibility guidelines ask of large text. The text shadows the lines
carry are not counted: they are a margin, not the guarantee.

Two heroes are left out, by name, and must stay the only ones:
  - the home page, whose words have their own arrangement the owner chose (the
    booking panel over the film on a wide screen, a band over navy on a phone);
  - a hero with its words below the photograph (/gallery), on navy already.

THE CONTROL. With the shade taken off /book, the check must find its lines
unreadable over a white photograph, or it cannot see the fault it is here for.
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

WIDTHS = (1280, 390)
MIN_CONTRAST = 3.0
LEFT_OUT = {
    "home": "the home page: the booking panel over the film, a band over navy on a phone",
    "below": "words below the photograph, on navy",
}
NO_SHADE = "<style>.g .g-hero .g-hero__in::before{ content: none !important; }</style>"

PROBE = r"""
<style>.g .g-rv{ opacity: 1 !important; transform: none !important; transition: none !important; }</style>
<script>
(function () {
  var q = {};
  location.hash.slice(1).split('&').forEach(function (kv) {
    var p = kv.split('='); q[p[0]] = decodeURIComponent(p[1] || '');
  });
  function rgba(s) {
    var m = /rgba?\(([^)]+)\)/.exec(s || '');
    if (!m) return null;
    var v = m[1].split(/[ ,\/]+/).filter(Boolean).map(parseFloat);
    return {r: v[0], g: v[1], b: v[2], a: v.length > 3 ? v[3] : 1};
  }
  // The colour stops of a gradient as the browser resolved it: [[alpha, position 0..1], ...]
  function stops(img) {
    var out = [], re = /(rgba?\([^)]*\))\s*(-?[\d.]+)%/g, m;
    while ((m = re.exec(img || ''))) out.push([rgba(m[1]).a, parseFloat(m[2]) / 100]);
    return out;
  }
  function at(st, t) {
    if (!st.length) return 0;
    if (t <= st[0][1]) return st[0][0];
    for (var i = 1; i < st.length; i++) {
      if (t <= st[i][1]) {
        var span = st[i][1] - st[i - 1][1] || 1;
        return st[i - 1][0] + (st[i][0] - st[i - 1][0]) * (t - st[i - 1][1]) / span;
      }
    }
    return st[st.length - 1][0];
  }
  function lin(c) { c /= 255; return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); }
  function lum(c) { return 0.2126 * lin(c.r) + 0.7152 * lin(c.g) + 0.0722 * lin(c.b); }
  function over(top, a, under) {
    return {r: top.r * a + under.r * (1 - a), g: top.g * a + under.g * (1 - a), b: top.b * a + under.b * (1 - a)};
  }
  function go() {
    var de = document.documentElement, out = {id: q.id, vw: de.clientWidth, heroes: []};
    [].forEach.call(document.querySelectorAll('main .g-hero, .g-hero'), function (hero) {
      if (out.heroes.some(function (h) { return h.el === hero; })) return;
      var photo = hero.querySelector('.g-hero__img, .g-hero__video');
      var words = hero.querySelector('.g-hero__in');
      if (!photo || !words) return;
      var rec = {el: hero, left: null, lines: [], shade: false, pos: getComputedStyle(words).position};
      if (hero.querySelector('.g-hbook')) rec.left = 'home';
      else if (hero.classList.contains('g-hero--below')) rec.left = 'below';
      out.heroes.push(rec);
      if (rec.left) return;
      var NAVY = {r: 14, g: 28, b: 48}, WHITE = {r: 255, g: 255, b: 255};
      var wash = hero.querySelector('.g-hero__wash');
      var wcs = wash && getComputedStyle(wash), wbox = wash && wash.getBoundingClientRect();
      var wst = (wcs && wcs.display !== 'none') ? stops(wcs.backgroundImage) : [];
      var ib = words.getBoundingClientRect(), pcs = getComputedStyle(words, '::before');
      var shaded = pcs.content && pcs.content !== 'none' && /radial-gradient/.test(pcs.backgroundImage);
      rec.shade = !!shaded;
      var sst = shaded ? stops(pcs.backgroundImage) : [];
      var bx = {l: ib.left + parseFloat(pcs.left || 0), t: ib.top + parseFloat(pcs.top || 0),
                r: ib.right - parseFloat(pcs.right || 0), b: ib.bottom - parseFloat(pcs.bottom || 0)};
      rec.box = [Math.round(bx.r - bx.l), Math.round(bx.b - bx.t), Math.round(ib.width), Math.round(ib.height)];
      [].forEach.call(words.querySelectorAll('.g-hero__eyebrow, .g-hero__title, .g-hero__lede, .g-hero__motto, ' +
                                             '.g-hero__fact, h1, p:not(.g-hero__cta)'), function (el) {
        if (el.closest('.g-hero__cta, .g-btn') || !el.textContent.trim()) return;
        var cs = getComputedStyle(el);
        if (cs.display === 'none' || cs.visibility === 'hidden') return;
        var range = document.createRange(); range.selectNodeContents(el);
        var col = rgba(cs.color), worst = null;
        [].forEach.call(range.getClientRects(), function (lr) {
          if (lr.width < 4 || lr.height < 4) return;
          var x = lr.left + lr.width / 2, y = lr.top + lr.height / 2;
          var aw = wst.length && wbox.height ? at(wst, (y - wbox.top) / wbox.height) : 0;
          var as = 0;
          if (shaded) {
            var rx = (bx.r - bx.l) / 2, ry = (bx.b - bx.t) / 2;
            var dx = (x - (bx.l + rx)) / rx, dy = (y - (bx.t + ry)) / ry;
            as = at(sst, Math.sqrt(dx * dx + dy * dy));
          }
          var a = 1 - (1 - aw) * (1 - as);
          var bg = over(NAVY, a, WHITE), fg = over(col, col.a * (+cs.opacity || 1), bg);
          var l1 = lum(fg), l2 = lum(bg);
          var c = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
          if (!worst || c < worst.c) worst = {c: Math.round(c * 100) / 100, navy: Math.round(a * 100) / 100};
        });
        if (worst) rec.lines.push({text: el.textContent.trim().replace(/\s+/g, ' ').slice(0, 36),
                                   cls: (el.className || el.tagName).toString().split(' ')[0],
                                   c: worst.c, navy: worst.navy});
      });
    });
    out.heroes.forEach(function (h) { delete h.el; });
    parent.postMessage(JSON.stringify(out), '*');
  }
  window.addEventListener('load', function () { setTimeout(go, 0); });
})();
</script>
"""


def run():
    s = Suite("the words on a hero photograph can be read, whatever the photograph")

    s.section("The measuring")
    browser = phone.find_browser()
    if not s.check("a browser to measure with was found", browser,
                   detail="install Chrome or Chromium, or set GUDANES_CHROME to one -- "
                          "this suite measures and cannot without one"):
        return s

    client = m.app.test_client()
    pages = []
    for path in public_paths(client):
        r = client.get(path)
        body = r.get_data(as_text=True)
        if r.status_code != 200 or 'class="g-hero' not in body:
            continue
        page = phone.standalone(body)
        if not s.check(f"{path} can be fitted with the probe", phone.PROBE in page):
            continue
        pages.append((path, page.replace(phone.PROBE, PROBE)))
    got_paths = [p for p, _ in pages]
    for must in ("/book", "/events/weddings", "/events/photoshoots", "/getting-here", "/", "/gallery"):
        s.check(f"{must} is measured", must in got_paths)
    if not pages:
        return s

    files, frames = [], []
    for path, page in pages:
        files.append(page)
        for w in WIDTHS:
            frames.append({"page": len(files) - 1, "width": w, "path": path, "control": False})
        if path == "/book":
            files.append(page.replace("</head>", NO_SHADE + "</head>", 1))
            for w in WIDTHS:
                frames.append({"page": len(files) - 1, "width": w, "path": path, "control": True})

    workdir = tempfile.mkdtemp(prefix="gudanes_heroread_")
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
    heroes = [(f, h) for f, d in real for h in d["heroes"]]
    measured = [(f, h) for f, h in heroes if not h["left"]]
    lines = sum(len(h["lines"]) for _, h in measured)
    s.check(f"hero photographs with words on them were measured ({len(measured)})", len(measured) >= 30,
            detail="too few: the probe is not finding them")
    s.check(f"their lines were measured ({lines})", lines >= 2 * len(measured),
            detail="a hero has a title and at least a kicker or a line under it")
    untitled = sorted({f"{f['path']} at {f['width']}" for f, h in measured
                       if not any(ln["cls"] in ("g-hero__title", "H1") for ln in h["lines"])})
    s.check("every measured hero's title is among its lines", not untitled, detail="; ".join(untitled[:6]))

    s.section("Only the two heroes named are left out")
    odd = sorted({f"{f['path']} ({h['left']})" for f, h in heroes
                  if h["left"] and not ((h["left"] == "home" and f["path"] in ("/", "/fr/", "/es/"))
                                        or (h["left"] == "below" and f["path"].endswith("gallery")))})
    s.check("no other hero is left out", not odd, detail="; ".join(odd[:8]))

    s.section("Every hero's words carry their shade")
    bare = sorted({f"{f['path']} at {f['width']}" for f, h in measured if not h["shade"]})
    s.check("every measured hero has the oval of shade behind its words", not bare, detail="; ".join(bare[:8]))
    flat = sorted({f"{f['path']} at {f['width']} ({h['pos']})" for f, h in measured if h["pos"] == "static"})
    s.check("and the shade is placed on the words, not on the whole photograph", not flat,
            detail="the block of words is not positioned, so the shade would fill the hero: " + "; ".join(flat[:6]))

    s.section(f"Over a white photograph, every line still reads at {MIN_CONTRAST}:1")
    for w in WIDTHS:
        bad = [f"{f['path']} -- {ln['cls']} \"{ln['text']}\" {ln['c']}:1 (navy {ln['navy']})"
               for f, h in measured if f["width"] == w for ln in h["lines"] if ln["c"] < MIN_CONTRAST]
        s.check(f"at {w}px, every line on a hero photograph reads", not bad, detail="; ".join(bad[:8]))

    s.section("The control: the shade taken off /book")
    for f, d in got:
        if not f["control"]:
            continue
        lost = [ln for h in d["heroes"] if not h["left"] for ln in h["lines"] if ln["c"] < MIN_CONTRAST]
        s.check(f"at {f['width']}px, without the shade its lines are found unreadable ({len(lost)})", len(lost) >= 2,
                detail="the check cannot see the fault it is here for")
    return s
