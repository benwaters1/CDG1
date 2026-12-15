"""No page is wall-to-wall navy, and the home page keeps its blue as framed panels (15 Dec 2026).

WHAT WENT WRONG. The home page ran navy three times under the hero's film:
La Vie de Château (950px at 1440), then the restoration's before and after
and Ways to Spend the Days back to back (1,600px between them), then the
footer. Every other public page has one navy band at most. The owner, of the
home page: "thats looking very blue too". It came in on purpose, a handover
titled "a little more blue" -- one section at a time, each fine on its own,
which is how nobody saw the sum.

THE RULE NOW. The owner then: "keep the blue but redesign it so its not one
big block". So the blue stays, framed (gudanes.css, at the end): the three
sections stand on parchment and sand, and each holds a navy panel set in from
the page's edges -- the card of the next dates, the before and after, and the
words of Ways to Spend the Days over the photograph's edge.

WHY A BROWSER. Which colour a section ends up is the last of a dozen rules
that touch it, and whether two navy sections touch depends on what lies
between them at a given width. Both are answered by rendering the page: every
public page in the sitemap is rendered through the test client, loaded into
headless Chrome with this suite's machinery (test_staff_header_on_a_phone),
and measured at 1440 and 390px.

WHAT IS MEASURED.
  - A navy band is any block in <main> as wide as the page and 200px or more
    tall whose own background is the house navy, with touching blocks joined.
    A block that a photograph or film fills is a picture, not a band, and so
    is the hero at the top of a page: on a phone the home page's film fills
    the top of it and its opening words sit on navy below. A line under 200px
    (the place name under the hero) is a line, not a block.
  - Each page has one navy band at most; no band holds two sections, each
    with its own heading; and no band runs into the navy footer. The home
    page has none at all.
  - The home page keeps its blue: three navy panels, each set in from the
    page's edges with a light ground around it. A fix that took the blue away
    would pass every other check here, and the owner said to keep it.
  - Every word in the three sections reads against what is behind it (4.5:1,
    3:1 for large type). Colour fades are stopped first: halfway through one
    a word is neither colour.

THE CONTROLS. The home page with its three sections put back to navy edge to
edge: the check must find bands, two sections back to back, and words in navy
on navy. And the home page with its panels emptied of their blue: the check
must find the panels gone. Without both it cannot see what it is here for.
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

WIDTHS = (1440, 390)
HOME_SECTIONS = {".g-full": "La Vie de Château", ".g-homeresto": "From Ruin to Restoration",
                 ".g-plaisirs": "Ways to Spend the Days"}
PANELS = {".g-full__side": "the card of the next dates", ".g-homeresto > .g-wrap": "the before and after",
          ".g-plaisirs__b": "the words of Ways to Spend the Days"}

# The home page's three sections as they were, edge to edge, for the first control.
OLD_NAVY = ("<style>.g.g-home .g-full, .g.g-home .g-homeresto, .g.g-home .g-plaisirs"
            "{ background: #14305F !important; }</style>")
# And with the blue taken away, for the second.
NO_BLUE = ("<style>.g.g-home .g-full__side, .g.g-home .g-homeresto > .g-wrap, .g.g-home .g-plaisirs__b"
           "{ background: transparent !important; }</style>")

PROBE = r"""
<style>.g .g-rv{ opacity: 1 !important; transform: none !important; }
*, *::before, *::after{ transition: none !important; }</style>
<script>
(function () {
  var q = {};
  location.hash.slice(1).split('&').forEach(function (kv) {
    var p = kv.split('='); q[p[0]] = decodeURIComponent(p[1] || '');
  });
  function parse(c) {
    var n = (c || '').match(/[\d.]+/g);
    if (!n) return null;
    n = n.map(Number);
    if (n.length === 3) n.push(1);
    return n;
  }
  // The house navy, #14305F, and anything near it; not the steel greys or the ink-2.
  function isNavy(c) {
    var p = parse(c);
    return !!p && p[3] > .8 && p[2] > p[0] + 30 && p[0] < 60 && p[2] < 140;
  }
  function lum(p) {
    function f(v) { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); }
    return .2126 * f(p[0]) + .7152 * f(p[1]) + .0722 * f(p[2]);
  }
  function behind(el) {
    for (var e = el; e; e = e.parentElement) {
      var p = parse(getComputedStyle(e).backgroundColor);
      if (p && p[3] > .5) return p;
    }
    return [255, 255, 255, 1];
  }
  function heading(el) {
    var h = el.querySelector('h1, h2, h3');
    return h ? h.textContent.trim().replace(/\s+/g, ' ').slice(0, 40) : (el.className || el.tagName).toString().slice(0, 40);
  }
  function faint(sec) {
    var out = [];
    [].forEach.call(sec.querySelectorAll('*'), function (el) {
      var own = [].some.call(el.childNodes, function (n) { return n.nodeType === 3 && n.textContent.trim(); });
      if (!own) return;
      var r = el.getBoundingClientRect(), cs = getComputedStyle(el);
      if (r.width <= 1 || r.height <= 1 || cs.visibility === 'hidden') return;
      var fg = parse(cs.color), bg = behind(el), a = fg[3];
      var mix = [0, 1, 2].map(function (i) { return fg[i] * a + bg[i] * (1 - a); });
      var l1 = lum(mix), l2 = lum(bg);
      var ratio = (Math.max(l1, l2) + .05) / (Math.min(l1, l2) + .05);
      var px = parseFloat(cs.fontSize), big = px >= 24 || (px >= 18.66 && +cs.fontWeight >= 700);
      if (ratio < (big ? 3 : 4.5)) out.push('"' + el.textContent.trim().slice(0, 30) + '" ' + ratio.toFixed(2) + ':1');
    });
    return out;
  }
  function go() {
    var de = document.documentElement, W = de.clientWidth, main = document.querySelector('main');
    var out = {id: q.id, asked: +q.w, vw: W, docW: de.scrollWidth, bands: [], footer: null, home: null};
    var foot = document.querySelector('footer.g-footer') || document.querySelector('body > footer');
    if (foot) out.footer = {navy: isNavy(getComputedStyle(foot).backgroundColor),
                            t: foot.getBoundingClientRect().top + scrollY};
    var blocks = [];
    if (main) [main].concat([].slice.call(main.querySelectorAll('*'))).forEach(function (el) {
      if (!isNavy(getComputedStyle(el).backgroundColor)) return;
      var r = el.getBoundingClientRect();
      if (r.width < W - 2 || r.height < 200 || el.closest('.g-hero')) return;
      var picture = [].some.call(el.querySelectorAll('img, video, picture'), function (i) {
        var b = i.getBoundingClientRect(); return b.width * b.height > r.width * r.height * .7;
      });
      if (!picture) blocks.push({t: r.top + scrollY, b: r.bottom + scrollY});
    });
    blocks.sort(function (x, y) { return x.t - y.t; });
    var runs = [];
    blocks.forEach(function (k) {
      var l = runs[runs.length - 1];
      if (l && k.t <= l.b + 40) l.b = Math.max(l.b, k.b); else runs.push({t: k.t, b: k.b});
    });
    runs.forEach(function (run) {
      // The sections in it: each navy section with a heading of its own.
      var secs = [];
      [].forEach.call(main.querySelectorAll('h2'), function (h) {
        var r = h.getBoundingClientRect(), t = r.top + scrollY;
        if (r.height < 1 || t < run.t || t > run.b || !isNavy('rgb(' + behind(h).slice(0, 3).join(',') + ')')) return;
        var sec = h.closest('section') || h.parentElement;
        if (secs.indexOf(sec) < 0) secs.push(sec);
      });
      out.bands.push({t: Math.round(run.t), b: Math.round(run.b), h: Math.round(run.b - run.t),
                      heads: secs.map(heading)});
    });
    if (document.body.classList.contains('g-home')) {
      out.home = {};
      ['.g-full', '.g-homeresto', '.g-plaisirs'].forEach(function (sel) {
        var sec = document.querySelector(sel);
        out.home[sel] = sec ? {navy: isNavy(getComputedStyle(sec).backgroundColor), faint: faint(sec)} : null;
      });
      // A panel: navy itself, set in from both edges, with something not navy around it.
      out.panels = {};
      ['.g-full__side', '.g-homeresto > .g-wrap', '.g-plaisirs__b'].forEach(function (sel) {
        var p = document.querySelector('.g-home ' + sel);
        if (!p) { out.panels[sel] = null; return; }
        var r = p.getBoundingClientRect();
        out.panels[sel] = {navy: isNavy(getComputedStyle(p).backgroundColor),
                           inset: r.left >= 8 && r.right <= W - 8, h: Math.round(r.height),
                           ground: !isNavy('rgb(' + behind(p.parentElement).slice(0, 3).join(',') + ')')};
      });
    }
    parent.postMessage(JSON.stringify(out), '*');
  }
  window.addEventListener('load', function () { setTimeout(go, 0); });
})();
</script>
"""


def run():
    s = Suite("no page is wall-to-wall navy")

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
        if r.status_code != 200 or "text/html" not in (r.content_type or ""):
            continue
        page = phone.standalone(r.get_data(as_text=True))
        if not s.check(f"{path} can be fitted with the probe", phone.PROBE in page):
            continue
        pages.append((path, page.replace(phone.PROBE, PROBE)))
    got = [p for p, _ in pages]
    s.check(f"the public pages are measured ({len(got)})", "/" in got and len(got) >= 20,
            detail=f"only {got}")
    if not pages:
        return s

    files, frames = [], []
    for path, page in pages:
        files.append(page)
        for w in WIDTHS:
            frames.append({"page": len(files) - 1, "width": w, "path": path, "control": False})
        if path == "/":
            for kind, style in (("navy", OLD_NAVY), ("no blue", NO_BLUE)):
                files.append(page.replace("</head>", style + "</head>", 1))
                frames.append({"page": len(files) - 1, "width": 1440, "path": path, "control": kind})

    workdir = tempfile.mkdtemp(prefix="gudanes_navy_")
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
    # The footer is navy on every page: if the probe cannot see that, it cannot see a band either.
    blind = [f"{f['path']} at {f['width']}" for f, d in real if not (d["footer"] and d["footer"]["navy"])]
    s.check("the probe sees the footer's navy on every page", not blind, detail=", ".join(blind[:6]))

    def faults(d):
        out = []
        if len(d["bands"]) > 1:
            out.append(f"{len(d['bands'])} navy bands (" + "; ".join(
                f"{b['h']}px {' + '.join(b['heads']) or 'no heading'}" for b in d["bands"]) + ")")
        for b in d["bands"]:
            if len(b["heads"]) > 1:
                out.append(f"two sections back to back in navy: {' + '.join(b['heads'])} ({b['h']}px)")
            if d["footer"] and d["footer"]["navy"] and b["b"] >= d["footer"]["t"] - 40:
                out.append(f"{' + '.join(b['heads']) or 'a navy band'} runs into the navy footer")
        return out

    s.section("One navy band at most, never two sections back to back")
    for w in WIDTHS:
        bad = [f"{f['path']}: {x}" for f, d in real if f["width"] == w for x in faults(d)]
        s.check(f"at {w}px, no page is wall-to-wall navy", not bad, detail="; ".join(bad[:6]))

    s.section("The home page: no navy band, and its blue kept as panels")
    homes = [(f, d) for f, d in real if f["path"] == "/"]
    s.check("the home page was measured at both widths", len(homes) == len(WIDTHS) and all(d["home"] for _, d in homes))
    for f, d in homes:
        w = f["width"]
        s.check(f"at {w}px, the home page has no navy band edge to edge", not d["bands"],
                detail="; ".join(f"{b['h']}px {' + '.join(b['heads']) or 'no heading'}" for b in d["bands"]))
        for sel, name in PANELS.items():
            p = (d.get("panels") or {}).get(sel)
            if not s.check(f"at {w}px, {name} is on the page", p):
                continue
            s.check(f"at {w}px, {name} is a navy panel, set in, on a light ground ({p['h']}px)",
                    p["navy"] and p["inset"] and p["ground"] and p["h"] >= 120, detail=str(p))
        for sel, name in HOME_SECTIONS.items():
            sec = (d["home"] or {}).get(sel)
            if not s.check(f"at {w}px, {name} is on the page", sec):
                continue
            s.check(f"at {w}px, every word in {name} can be read", not sec["faint"],
                    detail="; ".join(sec["faint"][:5]))

    s.section("The controls")
    ctl = [d for f, d in got if f["control"] == "navy"]
    if s.check("the home page in navy edge to edge reported back", ctl):
        d = ctl[0]
        s.check(f"it finds navy bands on the home page ({len(d['bands'])})", len(d["bands"]) >= 2)
        s.check("and two sections back to back", any(len(b["heads"]) > 1 for b in d["bands"]),
                detail=str([b["heads"] for b in d["bands"]]))
        lost = sum(len((d["home"] or {}).get(sel, {}).get("faint", [])) for sel in HOME_SECTIONS)
        s.check(f"and words in navy on navy ({lost})", lost >= 4)
    ctl = [d for f, d in got if f["control"] == "no blue"]
    if s.check("the home page with its blue taken away reported back", ctl):
        gone = [sel for sel, p in (ctl[0].get("panels") or {}).items() if p and not p["navy"]]
        s.check(f"it finds the panels gone ({len(gone)} of {len(PANELS)})", len(gone) == len(PANELS), detail=str(gone))
    return s
