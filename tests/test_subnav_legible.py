"""The header's dropdowns can be read over a photograph (owner, 29 Nov 2026).

WHAT WENT WRONG. The owner sent a screenshot of the home page with Events
open: "hard to see these drop downs". Over a photograph the header's links
are white (body.has-hero .g-top:not(.is-solid) .g-nav a, and
.g.has-hero.at-top .g-nav a), and the panel's links are links in the header,
so Weddings, Private Retreats and Photoshoots went white on the panel's cream:
1.13 to 1. The panel's own rule said navy and lost on specificity. Every word
was there; nothing errored.

WHAT IS MEASURED, in headless Chrome at 1400px (the plumbing of
test_staff_header_on_a_phone), on the home page and on /events/weddings,
with the header at the top over the photograph and again scrolled, each
dropdown opened as a keyboard opens it (focus on its link):
- the panel is open and drawn;
- every link in it is at least 4.5:1 against the panel (WCAG AA for text);
- the page you are on keeps its gilt in the panel, so you can still see
  where you are.

THE CONTROL. The same pages with the fix taken out of the stylesheet must be
reported: white links on cream, at the top of the home page. No browser is a
failure, not a skip; set GUDANES_CHROME.
"""
import os
import re
import shutil
import subprocess
import tempfile

from _harness import Suite
import _harness
import test_staff_header_on_a_phone as phone

WIDTH = 1400
AA = 4.5
GILT = "rgb(115, 86, 45)"
PAGES = (("the home page", "/"), ("the weddings page", "/events/weddings"))
FIX = re.compile(r'\.g \.g-subnav a:not\(\[aria-current="page"\]\)\{ color: var\(--blue-deep\) !important; \}')

PROBE = r"""
<script>
(function () {
  var q = {};
  location.hash.slice(1).split('&').forEach(function (kv) {
    var p = kv.split('='); q[p[0]] = decodeURIComponent(p[1] || '');
  });
  function rgb(s) { var m = (s || '').match(/[\d.]+/g) || []; return m.slice(0, 4).map(Number); }
  function lum(c) {
    return [0, 1, 2].reduce(function (t, i) {
      var x = c[i] / 255; x = x <= 0.03928 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4);
      return t + [0.2126, 0.7152, 0.0722][i] * x;
    }, 0);
  }
  function ratio(a, b) { var x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); }
  function read(state) {
    var out = [];
    [].forEach.call(document.querySelectorAll('.g-nav__has-sub'), function (sub) {
      var top = sub.querySelector(':scope > a'), panel = sub.querySelector('.g-subnav');
      if (!top || !panel) return;
      top.focus();
      var ps = getComputedStyle(panel), pr = panel.getBoundingClientRect(), bg = rgb(ps.backgroundColor);
      [].forEach.call(panel.querySelectorAll('a'), function (a) {
        var c = getComputedStyle(a).color;
        out.push({state: state, menu: top.textContent.trim(), link: a.textContent.trim(),
                  current: a.getAttribute('aria-current') === 'page', color: c, bg: ps.backgroundColor,
                  ratio: bg.length >= 3 && (bg.length < 4 || bg[3] === 1) ? ratio(rgb(c), bg) : 0,
                  open: ps.visibility === 'visible' && +ps.opacity > 0.99 && pr.height > 0});
      });
      top.blur();
    });
    return out;
  }
  function go() {
    var out = {id: q.id, vw: document.documentElement.clientWidth, atTop: document.body.classList.contains('at-top')};
    // The panel fades in over .18s: no transition, so what is read is what is shown once it has opened.
    var st = document.createElement('style'); st.textContent = '.g-subnav{ transition: none !important; }';
    document.head.appendChild(st);
    out.links = read('at the top');
    // Scrolled, the header is solid: the page takes at-top off the body and puts is-solid on the header. A frame
    // in a headless browser does not run the page's scroll handling reliably, so the state is set as it sets it.
    window.scrollTo(0, 1500);
    document.body.classList.remove('at-top');
    var head = document.querySelector('.g-top'); if (head) head.classList.add('is-solid');
    setTimeout(function () {
      out.scrolledAtTop = document.body.classList.contains('at-top');
      out.links = out.links.concat(read('scrolled'));
      parent.postMessage(JSON.stringify(out), '*');
    }, 800);
  }
  window.addEventListener('load', function () { setTimeout(go, 800); });
})();
</script>
"""


def run():
    s = Suite("the header's dropdowns can be read")

    s.section("The measuring")
    browser = phone.find_browser()
    if not s.check("a browser to measure with was found",
                   browser, detail="install Chrome or Chromium, or set GUDANES_CHROME "
                                   "to one -- this suite measures and cannot without one"):
        return s

    css = open(os.path.join(_harness.ROOT, "static", "gudanes.css"), encoding="utf-8").read()
    s.check("the stylesheet makes the panel's links navy, once", len(FIX.findall(css)) == 1,
            detail=f"found {len(FIX.findall(css))}")

    files, frames = [], []
    for name, path in PAGES:
        r = _harness.m.app.test_client().get(path)
        if not s.check(f"{name} renders", r.status_code == 200, r, detail=f"status {r.status_code}"):
            return s
        page = phone.standalone(r.get_data(as_text=True))
        if not s.check(f"{name} can be fitted with the probe", phone.PROBE in page):
            return s
        page = page.replace(phone.PROBE, PROBE)
        s.check(f"{name} has the header's dropdowns", page.count('class="g-subnav"') >= 2)
        without = FIX.sub("", page)
        s.check(f"{name}'s control has the fix taken out", without != page and not FIX.search(without))
        for control, html in ((False, page), (True, without)):
            files.append(html)
            frames.append({"page": len(files) - 1, "width": WIDTH, "name": name, "control": control})

    workdir = tempfile.mkdtemp(prefix="gudanes_subnav_")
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
    got = {(f["name"], f["control"]): seen[i] for i, f in enumerate(frames) if i in seen}

    def say(x):
        return f"{x['state']}: {x['menu']} > {x['link']} {x['color']} on {x['bg']}, {x['ratio']:.2f}:1"

    s.section("The control: the fix taken out must be caught")
    ctl = got.get(("the home page", True))
    if s.check("the home page was measured without the fix", ctl is not None):
        white = [x for x in ctl["links"] if x["state"] == "at the top" and x["ratio"] < AA]
        s.check("its dropdown links are reported unreadable at the top, over the photograph", white,
                detail="nothing reported: the measuring cannot see the fault")
        s.check("white on cream, as the owner saw it",
                any(x["color"] == "rgb(255, 255, 255)" for x in white), detail="; ".join(say(x) for x in white))

    for name, _path in PAGES:
        d = got.get((name, False))
        if d is None:
            continue
        s.section(f"{name} at {WIDTH}px")
        s.check("it opens with the header at the top, over the photograph, and is measured scrolled too",
                d["atTop"] and not d["scrolledAtTop"],
                detail=f"at the top: {d['atTop']}, after scrolling: {d['scrolledAtTop']}")
        links = d["links"]
        s.check("both dropdowns are measured, in both states",
                {(x["state"], x["menu"]) for x in links} >= {(st, m) for st in ("at the top", "scrolled")
                                                             for m in ("What’s On", "Events")},
                detail=str(sorted({(x["state"], x["menu"]) for x in links})))
        shut = [say(x) for x in links if not x["open"]]
        s.check("each panel is open when its link has the focus", not shut, detail="; ".join(shut))
        faint = [say(x) for x in links if x["ratio"] < AA]
        s.check(f"every link in it is at least {AA}:1 against the panel", not faint, detail="; ".join(faint))
        if name == "the weddings page":
            here = [x for x in links if x["current"]]
            s.check("the page you are on keeps its gilt in the panel",
                    here and all(x["color"] == GILT for x in here) and {x["link"] for x in here} == {"Weddings"},
                    detail="; ".join(say(x) for x in here) or "no current link in the panel")
    return s


if __name__ == "__main__":
    print(run().report())
