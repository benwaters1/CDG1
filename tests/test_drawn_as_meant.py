"""Photographs and headings on the public pages are drawn as they were meant (15 Dec 2026).

Two faults of one kind, found by looking on one evening: a class name that
meant one thing in one stylesheet and another thing somewhere else.

I. NO PHOTOGRAPH IS DRAWN AS A SLIVER.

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

II. NO HEADING IS DRAWN FADED. The gallery's five section headings were
"g-h2 g-rule". .g-rule began as a heading with a line under it, and was later
made the gilt dividing line too, drawn at 55% opacity: the five headings came
out a washed-out grey, the only faded headings on the site. They are now
g-place, like the two further down the same page. Every h1 and h2 in a public
page's main part is measured: its opacity, multiplied up through everything
it sits in, must be at least 0.9. (The fade-in as a section scrolls up is
switched off for the measuring, as it is in every suite here.)

III. NO PHOTOGRAPH IS LEFT ON A ROW OF ITS OWN (16 Dec 2026). /gallery's The
Work, As It Happens had six photographs in rows of three, and the open day in
the Gold Suite hung under them on its own, centred, cut to a landscape it was
never taken as, with the two buttons pressed against its foot. It leads the
grid now, an upright print two rows high. The grid's last row must hold more
than one photograph, at both widths, and the open day must be drawn upright.

IV. NO DRAWING IN A MEDALLION BESIDE A PHOTOGRAPH (16 Dec 2026). A section of
words with a drawing puts the drawing in a gilt medallion in the right-hand
column. /restoration's Why the Walls Stay has a photograph under its words, and
got the medallion too: words and photograph down the left half, the medallion
alone on the right at the photograph's height. Where a section has a
photograph, the photograph takes that column. At desktop width no drawing is
drawn as a medallion in a section with a photograph, and on /restoration the
photograph sits beside the words.

V. ON A PHONE, A LINK IN A SENTENCE STAYS IN THE SENTENCE (16 Dec 2026). The
5 Oct rule that makes a link on a line of its own 44px tall picked those links
out as the only element in their paragraph (p > a:only-child), which every
paragraph with one link in its words also is. So on a phone each such link was
drawn as a box 44px tall: its line stood apart from the rest, and the full stop
after it went to the start of the next line (/getting-here: ". Coming from
London"). At 390px every link inside a sentence is drawn inline, and a link
alone in its paragraph is still 44px tall.

VI. NO FIGURE IN A STRIP IS SQUEEZED (16 Dec 2026). The strip of figures under
a hero goes three across on a phone (13 Oct). /events/photoshoots has four: the
fourth took a wide column of its own and the other three were 39px, their
words printed over one another. At both widths every figure is at least 80px
wide and its words fit inside it.

VII. ON A TABLET, NOTHING IS LEFT ALONE OR CUT (16 Dec 2026). The pages were
reviewed at a desk and on a phone, and the widths between (600px to 1023px)
were left to fall out of the two. At 768px:

  - the home page's rooms still slid, one card and most of the next, the second
    room's words cut mid-line at the screen's edge: the fault the owner would not
    have on a computer (23 Nov, "it looks shit"). Every card is whole now;
  - Stay's three add-ons, Contact's three links, the press page's five stories
    and the retreats' five things beyond the kitchen each left one card alone on
    the left of its row, beside an empty one;
  - /events/photoshoots's four figures had room for three and the fourth ran past
    the edge, cut through "On site";
  - the private retreat's three All Inclusive photographs went one under another
    at the page's full width, each a portrait about 880px tall, and the three
    places to stay on the event pages were a full screen each.

Each of those pages is measured at 768px (and the home page, Contact, the press
page and the retreats at 900px): no slide with words is cut by the edge of its
row, no card is left alone at one side of a row under a fuller one (a list of
facts, a mosaic, and a room's facts are read down, and are named in
LEFT_ALONE_ON_PURPOSE), no figure runs past its strip, the three photographs
share a row, and each place to stay has its photograph beside its words.

THE CONTROLS. The old clash is put back by a style block, and the old class
is put back on the gallery's headings: the check must find the slivers on
/press and /events/weddings, and the faded headings on /gallery, or it
cannot see the faults it is here for. And the gallery's grid is put back to
three across with the open day in a cell like the rest: the check must find
a photograph alone on the last row. And /restoration's drawing is put back in
its medallion with the photograph under the words: the check must find both.
And at 768px the home page's rooms are put back to sliding, Contact's three
links back to two columns, the photoshoot strip back to three columns and an overflow,
and the private retreat's photographs and places to stay back to one under
another: the check must find each.
"""
import os
import re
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
MIN_OPACITY = 0.9
# Pictures that are small by design, by the selector of something they sit in.
SMALL_ON_PURPOSE = {
    ".g-car__thumbs": "a slider's row of thumbnails under a room's photographs, each a button for its photograph",
    ".g-med": "a round medallion: Bruce, or a bathroom, beside a room's facts",
    ".rc-oval": "a guest's oval portrait above their words on the home page",
    ".g-full__ph": "the photograph beside each date in the home page's list of next dates",
    ".g-facil__photo": "a facility's tile, three to a row on a phone",
    "img[src*='Logo']": "the house's mark above a page's last buttons",
}

# Pages measured on a tablet too, and at which widths.
TABLET = {
    768: ("/", "/book", "/contact", "/press", "/workshops", "/events/private", "/events/photoshoots",
          "/events/weddings"),
    900: ("/", "/contact", "/press", "/workshops"),
}
# Grids whose last item may sit alone at one side of its row, by the selector of the grid, with the reason.
LEFT_ALONE_ON_PURPOSE = {
    ".g-key": "a list of facts with their drawings, read down its columns like a page",
    ".g-mos": "a mosaic, its first photograph two rows tall: the last small one only looks alone by its top",
    ".g-glance": "a room's facts, read down",
}

# The tablet faults of 16 Dec, put back, each for its own control frame at 768px.
OLD_TABLET = {
    "slide": """<style>@media (min-width: 37.5rem) and (max-width: 63.99rem){
.g .g-car--cards .g-car__track{ grid-auto-flow: column !important; grid-template-columns: none !important;
  grid-auto-columns: min(25rem, 84%) !important; overflow-x: auto !important; }
.g .g-car--cards .g-car__s{ grid-column: auto !important; display: flex !important; } }</style>""",
    # Contact's three links back in two columns. (Stay's add-ons are the same fault, but how many there are is the
    # catalogue's: four in a test database, three on the site, so they cannot be the control.)
    "links": """<style>.g .g-contact-links.g-contact-links.g-contact-links{ grid-template-columns: 1fr 1fr !important; }</style>""",
    # Raised above the fix's own :has() selector, or the fix wins and there is nothing to find.
    "strip": """<style>.g .g-strip.g-strip.g-strip.g-strip.g-strip{ grid-auto-flow: column !important;
  grid-template-columns: repeat(auto-fit, minmax(min(11rem, 100%), 1fr)) !important; }</style>""",
    "stacked": """<style>.g .g-wedus{ grid-template-columns: minmax(0, 1fr) !important; }
.g .g-nearby__i{ display: block !important; }</style>""",
}
CONTROL_PAGE = {"slide": "/", "links": "/contact", "strip": "/events/photoshoots", "stacked": "/events/private"}

# The gallery's work grid as three across, the open day one cell like the rest: seven in threes.
OLD_WORK = """<style>
.g .g-work-now > .g-work-now__tall{ grid-row: auto !important; }
.g .g-grid--gal.g-work-now{ grid-template-columns: repeat(3, minmax(0, 1fr)) !important; }
</style>"""

# /restoration's Why the Walls Stay as it was: the drawing in its medallion on the right, the photograph under the words.
OLD_MEDALLION = """<style>
@media (min-width: 64rem){
.g .g-sec .g-wrap > .g-vignette{ grid-column: 2 !important; grid-row: 1 / span 40 !important; width: 220px !important;
  aspect-ratio: 1 !important; padding: 40px !important; border: 1px solid #c6a66e !important; border-radius: 50% !important; }
.g .g-sec .g-wrap > figure.g-found__lead{ grid-column: 1 !important; grid-row: auto !important; }
}
</style>"""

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
  var LEFT = %s;
  function shown(el) {
    for (var x = el; x && x !== document.body; x = x.parentElement) {
      var cs = getComputedStyle(x);
      if (cs.display === 'none' || cs.visibility === 'hidden' || x.hidden) return false;
      if (x.matches('dialog:not([open]), template, [aria-hidden="true"] *')) return false;
    }
    return true;
  }
  function go() {
    var de = document.documentElement, out = {id: q.id, vw: de.clientWidth, imgs: [], lone: null, press: [], heads: [], work: null, medal: [], lead: null, boxed: [], alone: [], lifted: [], strip: [],
                                              cut: [], leftalone: [], three: null, stay: []};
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
    // The strip of figures under a hero: each figure's width, and whether its words fit inside it.
    [].forEach.call(document.querySelectorAll('main .g-strip__i'), function (i) {
      if (!shown(i)) return;
      var r = i.getBoundingClientRect(), over = [].some.call(i.querySelectorAll('.g-strip__n, .g-strip__l'), function (t) {
        var tr = t.getBoundingClientRect(); return tr.width > 0 && (tr.left < r.left - 1 || tr.right > r.right + 1 || t.scrollWidth > t.clientWidth + 1); });
      // A figure past the strip's own edge is cut by it, however wide it is (the fourth on a tablet, 16 Dec).
      var sr = i.parentElement.getBoundingClientRect(), past = r.right > sr.right + 1 || r.left < sr.left - 1;
      if (r.width < 80 || over || past)
        out.strip.push((i.querySelector('.g-strip__n') || i).textContent.trim().slice(0, 20) + ' ' + Math.round(r.width) + 'px' + (over ? ', words outside it' : '') + (past ? ', past the edge of the strip' : ''));
    });
    // A slide with words cut by the edge of its row: the home page's rooms on a tablet (16 Dec).
    [].forEach.call(document.querySelectorAll('main [data-car-track]'), function (t) {
      if (!shown(t) || t.scrollWidth <= t.clientWidth + 2) return;
      var tb = t.getBoundingClientRect();
      [].forEach.call(t.children, function (sl) {
        var b = sl.getBoundingClientRect();
        if (b.left < tb.right - 2 && b.right > tb.right + 2 && sl.querySelector('p, h3'))
          out.cut.push((sl.querySelector('h3') || sl).textContent.trim().replace(/\s+/g, ' ').slice(0, 30) + ': ' +
                       Math.round(tb.right - b.left) + ' of ' + Math.round(b.width) + 'px shown');
      });
    });
    // A card alone at one side of the last row of a grid, under a fuller row. Centred under it is a layout of its
    // own (the retreats' cards); a grid named in LEFT is read down, not across.
    [].forEach.call(document.querySelectorAll('main *'), function (c) {
      var cs = getComputedStyle(c);
      if (!(cs.display === 'grid' || (cs.display === 'flex' && cs.flexWrap === 'wrap'))) return;
      if (Object.keys(LEFT).some(function (sel) { return c.matches(sel); })) return;
      var kids = [].filter.call(c.children, function (k) { var kr = k.getBoundingClientRect(); return shown(k) && kr.width > 2 && kr.height > 60; });
      if (kids.length < 3) return;
      var rows = {};
      kids.forEach(function (k) { var t = Math.round(k.getBoundingClientRect().top / 6); (rows[t] = rows[t] || []).push(k); });
      var keys = Object.keys(rows).map(Number).sort(function (a, b) { return a - b; });
      if (keys.length < 2) return;
      var last = rows[keys[keys.length - 1]], prev = rows[keys[keys.length - 2]];
      if (last.length !== 1 || prev.length < 2) return;
      var lb = last[0].getBoundingClientRect(), cb = c.getBoundingClientRect();
      if (lb.width >= cb.width * 0.8) return;
      var mid = (cb.left + parseFloat(cs.paddingLeft) + cb.right - parseFloat(cs.paddingRight)) / 2;
      if (Math.abs((lb.left + lb.right) / 2 - mid) < 24) return;
      var sec = c.closest('section'), h = sec && sec.querySelector('h2, h3');
      out.leftalone.push((h ? h.textContent.trim().replace(/\s+/g, ' ').slice(0, 36) : '(no heading)') +
                         ' (.' + (typeof c.className === 'string' ? c.className.split(' ')[0] : '') + ')');
    });
    // The private retreat's three photographs: how many rows they take. Each place to stay: photograph beside words?
    var wd = document.querySelectorAll('main .g-wedus > .g-wedus__i');
    if (wd.length) {
      var wt = {};
      [].forEach.call(wd, function (f) { wt[Math.round(f.getBoundingClientRect().top)] = 1; });
      out.three = {n: wd.length, rows: Object.keys(wt).length};
    }
    [].forEach.call(document.querySelectorAll('main .g-nearby__i'), function (it) {
      var im = it.querySelector('.g-nearby__img'), t = it.querySelector('.g-nearby__t');
      if (!im || !t || !shown(im)) return;
      var a = im.getBoundingClientRect(), b = t.getBoundingClientRect();
      out.stay.push({name: t.textContent.trim(), beside: a.right <= b.left + 1 && a.bottom > b.top});
    });
    // Links in a paragraph's words, and links alone in their paragraph.
    [].forEach.call(document.querySelectorAll('main p a[href]:not(.g-btn)'), function (a) {
      if (!shown(a)) return;
      var p = a.closest('p'), sq = function (t) { return t.replace(/\s+/g, ' ').trim(); };
      var pt = sq(p.textContent), at = sq(a.textContent);
      if (!at) return;
      // Room above and below a link moves whatever is drawn at its edge: a rule for an underline, or a fill.
      var cs = getComputedStyle(a), padB = parseFloat(cs.paddingBottom);
      if (padB > 3 && (parseFloat(cs.borderBottomWidth) > 0 || !/rgba\(0, 0, 0, 0\)|transparent/.test(cs.backgroundColor)))
        out.lifted.push(at.slice(0, 30) + ' (' + Math.round(padB) + 'px under its words)');
      if (pt === at) {
        var r = a.getBoundingClientRect();
        if (r.height < 44) out.alone.push(at.slice(0, 30) + ' ' + Math.round(r.height) + 'px');
        return;
      }
      // Words of the paragraph's own, outside every link and button in it: a row of links is not a sentence.
      var own = p.cloneNode(true);
      [].forEach.call(own.querySelectorAll('a, button'), function (x) { x.remove(); });
      if (!/[A-Za-z\u00C0-\u024F]{2}/.test(own.textContent)) return;
      // A box set in the line (inline-flex, inline-block): a link given a line of its own (flex, block) is meant.
      var d = getComputedStyle(a).display;
      if (/^inline-/.test(d)) out.boxed.push(at.slice(0, 30) + ' (' + d + ')');
    });
    // A drawing in a medallion (a round border) in a section that also has a photograph.
    [].forEach.call(document.querySelectorAll('main .g-vignette'), function (v) {
      if (!shown(v)) return;
      var cs = getComputedStyle(v);
      if (!(parseFloat(cs.borderTopWidth) > 0 && /50%%/.test(cs.borderTopLeftRadius))) return;
      var wrap = v.closest('.g-wrap') || v.parentElement;
      var pics = [].filter.call(wrap.querySelectorAll('img'), function (i) {
        return !v.contains(i) && shown(i) && i.getBoundingClientRect().width > 1; });
      if (pics.length) {
        var h = wrap.querySelector('h2, h3');
        out.medal.push(h ? h.textContent.trim().replace(/\s+/g, ' ').slice(0, 40) : '(no heading)');
      }
    });
    // /restoration: the photograph under Why the Walls Stay, and the last paragraph of its words.
    var lead = document.querySelector('main .g-found__lead img');
    if (lead) {
      var ps = lead.closest('.g-wrap').querySelectorAll(':scope > p.g-p'), lp = ps[ps.length - 1];
      var lb = lead.getBoundingClientRect(), pb = lp ? lp.getBoundingClientRect() : null;
      out.lead = pb ? {beside: lb.left >= pb.right - 2 && lb.top < pb.bottom, img: [Math.round(lb.left), Math.round(lb.top)],
                       words: [Math.round(pb.right), Math.round(pb.bottom)]} : null;
    }
    // The gallery's work grid: how many photographs share its last row, and the open day's shape.
    var wg = document.querySelector('main .g-work-now');
    if (wg) {
      var rows = {}, tall = wg.querySelector('img[src*="gold-suite-open-day"]');
      [].forEach.call(wg.querySelectorAll('img'), function (i) {
        var t = Math.round(i.getBoundingClientRect().top); rows[t] = (rows[t] || 0) + 1;
      });
      var tops = Object.keys(rows).map(Number).sort(function (a, b) { return a - b; });
      var tb = tall && tall.getBoundingClientRect();
      out.work = {last: tops.length ? rows[tops[tops.length - 1]] : 0, rows: tops.length,
                  tall: tb ? [Math.round(tb.width), Math.round(tb.height)] : null};
    }
    [].forEach.call(document.querySelectorAll('main .g-print .g-print__p'), function (p) {
      out.press.push(Math.round(p.getBoundingClientRect().width));
    });
    [].forEach.call(document.querySelectorAll('main h1, main h2'), function (h) {
      if (!shown(h) || h.getBoundingClientRect().height < 1) return;
      var o = 1;
      for (var x = h; x && x !== document.documentElement; x = x.parentElement) o *= +getComputedStyle(x).opacity;
      out.heads.push({text: h.textContent.trim().replace(/\s+/g, ' ').slice(0, 40), o: Math.round(o * 100) / 100,
                      cls: h.className});
    });
    parent.postMessage(JSON.stringify(out), '*');
  }
  window.addEventListener('load', function () { setTimeout(go, 0); });
})();
</script>
"""


def run():
    s = Suite("photographs and headings on the public pages are drawn as meant")

    s.section("The measuring")
    browser = phone.find_browser()
    if not s.check("a browser to measure with was found", browser,
                   detail="install Chrome or Chromium, or set GUDANES_CHROME to one -- "
                          "this suite measures and cannot without one"):
        return s

    import json
    probe = PROBE % (json.dumps({k: v for k, v in SMALL_ON_PURPOSE.items()}),
                     json.dumps({k: v for k, v in LEFT_ALONE_ON_PURPOSE.items()}))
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
    for must in ("/press", "/events/weddings", "/gallery") + tuple(p for ps in TABLET.values() for p in ps):
        s.check(f"{must} is measured", must in got_paths)
    if not pages:
        return s

    files, frames = [], []
    for path, page in pages:
        files.append(page)
        for w in WIDTHS:
            frames.append({"page": len(files) - 1, "width": w, "path": path, "control": False})
        here = len(files) - 1
        for w, paths in TABLET.items():
            if path in paths:
                frames.append({"page": here, "width": w, "path": path, "control": False, "tablet": True})
        # Contact has a fourth link, the restaurant, only while dinner is offered: four go two by two, and three
        # (the site as it is) went two and one. The three-link page is made here, and measured as it is drawn now
        # and with the old two columns.
        three = re.sub(r'<a href="[^"]*/restaurant"[^>]*class="g-contact-link">.*?</a>', "", page, count=1, flags=re.S)
        if path == "/contact":
            files.append(three)
            frames.append({"page": len(files) - 1, "width": 768, "path": path, "control": "tablet-links-now"})
        for kind, page_path in CONTROL_PAGE.items():
            if path == page_path:
                base = three if kind == "links" else page
                files.append(base.replace("</head>", OLD_TABLET[kind] + "</head>", 1))
                frames.append({"page": len(files) - 1, "width": 768, "path": path, "control": "tablet-" + kind})
        if path in ("/press", "/events/weddings"):
            files.append(page.replace("</head>", OLD_RULES + "</head>", 1))
            frames.append({"page": len(files) - 1, "width": 1280, "path": path, "control": True})
        if path == "/gallery":
            files.append(page.replace('<h2 class="g-place" id="', '<h2 class="g-h2 g-rule" id="'))
            frames.append({"page": len(files) - 1, "width": 1280, "path": path, "control": True})
            files.append(page.replace("</head>", OLD_WORK + "</head>", 1))
            frames.append({"page": len(files) - 1, "width": 1280, "path": path, "control": "work"})
        if path == "/restoration":
            files.append(page.replace("</head>", OLD_MEDALLION + "</head>", 1))
            frames.append({"page": len(files) - 1, "width": 1280, "path": path, "control": "medal"})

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

    s.section(f"No heading is drawn faded (opacity {MIN_OPACITY} or more)")
    heads = sum(len(d["heads"]) for _, d in real)
    s.check(f"headings were measured ({heads})", heads >= 100, detail="too few: the probe is not finding them")
    for w in WIDTHS:
        bad = [f"{f['path']} -- {h['text']} ({h['o']}, class {h['cls']})"
               for f, d in real if f["width"] == w for h in d["heads"] if h["o"] < MIN_OPACITY]
        s.check(f"at {w}px, every heading is drawn at full strength", not bad, detail="; ".join(bad[:8]))

    s.section("No photograph is left on a row of its own")
    for f, d in real:
        if f["path"] != "/gallery":
            continue
        wk = d["work"] or {}
        s.check(f"/gallery at {f['width']}px: the work grid's last row holds more than one photograph",
                (wk.get("last") or 0) >= 2, detail=str(wk))
        tall = wk.get("tall") or [1, 0]
        s.check(f"/gallery at {f['width']}px: the open day is drawn upright, as it was taken",
                tall[1] > tall[0] * 1.1, detail=f"drawn {tall[0]}x{tall[1]}")

    s.section("No drawing in a medallion beside a photograph")
    bad = [f"{f['path']} -- {h}" for f, d in real if f["width"] == 1280 for h in d["medal"]]
    s.check("at 1280px, no section draws its drawing as a medallion beside a photograph", not bad,
            detail="; ".join(bad[:6]))
    for f, d in real:
        if f["path"] == "/restoration" and f["width"] == 1280:
            s.check("/restoration: Why the Walls Stay has its photograph beside the words",
                    bool(d["lead"] and d["lead"]["beside"]), detail=str(d["lead"]))

    s.section("On a phone, a link in a sentence stays in the sentence")
    for f, d in real:
        if f["width"] != 390:
            continue
        s.check(f"{f['path']} at 390px: every link inside a sentence is drawn inline", not d["boxed"],
                detail="; ".join(d["boxed"][:6]))
        s.check(f"{f['path']} at 390px: a link alone in its paragraph is 44px tall or more", not d["alone"],
                detail="; ".join(d["alone"][:6]))
        s.check(f"{f['path']} at 390px: no link's underline or fill is pushed away from its words", not d["lifted"],
                detail="; ".join(d["lifted"][:6]))

    s.section("No figure in a strip is squeezed")
    for f, d in real:
        if f["path"].startswith("/events/"):
            s.check(f"{f['path']} at {f['width']}px: every figure in the strip is 80px or more, its words inside it",
                    not d["strip"], detail="; ".join(d["strip"][:6]))

    s.section("On a tablet, nothing is left alone or cut")
    tab = [(f, d) for f, d in real if f.get("tablet")]
    s.check(f"the tablet frames were measured ({len(tab)})", len(tab) == sum(len(p) for p in TABLET.values()))
    for f, d in tab:
        where = f"{f['path']} at {f['width']}px"
        s.check(f"{where}: no slide with words is cut by the edge of its row", not d["cut"], detail="; ".join(d["cut"][:4]))
        s.check(f"{where}: no card is left alone at one side of a row", not d["leftalone"],
                detail="; ".join(d["leftalone"][:6]))
        if d["three"]:
            s.check(f"{where}: the three All Inclusive photographs share a row", d["three"]["rows"] == 1,
                    detail=f"{d['three']['n']} photographs on {d['three']['rows']} rows")
        if f["path"] == "/events/private":
            s.check(f"{where}: the private retreat's photographs were found", bool(d["three"]))
            s.check(f"{where}: the places to stay were found (3)", len(d["stay"]) == 3, detail=str(d["stay"]))
        for st in d["stay"]:
            s.check(f"{where}: {st['name']} has its photograph beside its words", st["beside"])

    s.section("The controls: the faults put back")
    for f, d in got:
        if not f["control"]:
            continue
        if f["control"] == "tablet-slide":
            s.check("with the rooms sliding again at 768px, a room's words are found cut at the edge", bool(d["cut"]),
                    detail="the check cannot see the fault it is here for")
            continue
        if f["control"] == "tablet-links-now":
            s.check("Contact with three links (no dinner) at 768px: none is left alone", not d["leftalone"],
                    detail="; ".join(d["leftalone"][:4]))
            continue
        if f["control"] == "tablet-links":
            s.check("with Contact's three links back in two columns at 768px, the third is found alone",
                    any("g-contact-links" in x for x in d["leftalone"]), detail=str(d["leftalone"]))
            continue
        if f["control"] == "tablet-strip":
            s.check("with the photoshoot strip back to three columns at 768px, a figure is found past its edge",
                    any("past the edge" in x for x in d["strip"]), detail=str(d["strip"]))
            continue
        if f["control"] == "tablet-stacked":
            s.check("with the private retreat's photographs one under another, they are found on three rows",
                    bool(d["three"]) and d["three"]["rows"] == 3, detail=str(d["three"]))
            s.check("and its places to stay are found with their photographs over their words",
                    bool(d["stay"]) and not any(x["beside"] for x in d["stay"]), detail=str(d["stay"]))
            continue
        if f["path"] == "/events/weddings":
            s.check("with the clash back, the bride is found too small", (d["lone"] or 999) < 300,
                    detail=f"drawn {d['lone']}px: the check cannot see the fault it is here for")
        if f["path"] == "/press":
            found = slivers(d) or ([1] if d["press"] and min(d["press"]) < 150 else [])
            s.check("with the clash back, the press pages are found squeezed", bool(found),
                    detail=f"{d['press']}: the check cannot see the fault it is here for")
        if f["control"] == "medal":
            s.check("with the medallion back on /restoration, it is found beside a photograph",
                    bool(d["medal"]), detail="the check cannot see the fault it is here for")
            s.check("and the photograph is found under the words, not beside them",
                    bool(d["lead"]) and not d["lead"]["beside"], detail=str(d["lead"]))
            continue
        if f["control"] == "work":
            s.check("with the grid back to threes, a photograph is found alone on its last row",
                    ((d["work"] or {}).get("last") or 0) == 1,
                    detail=f"{d['work']}: the check cannot see the fault it is here for")
            continue
        if f["path"] == "/gallery":
            faded = [h for h in d["heads"] if h["o"] < MIN_OPACITY]
            s.check(f"with the old class back, the gallery's headings are found faded ({len(faded)})",
                    len(faded) >= 5, detail="the check cannot see the fault it is here for")
    return s
