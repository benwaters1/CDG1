"""A table's headings sit on top of it, over its first row's head and not on it (29 Nov 2026).

The owner, with a screenshot of The Rooms Side by Side on Stay: "theres errors
here". An empty band ran across the top of the table, the column headings sat
below it, and the first room (The Twin Room) was hidden under them, two
slivers of its words showing above and below.

gudanes.css pins every table's headings 86px from the top of the window (main
thead th, position: sticky), so they clear the site's header while a long table
scrolls past. Every table is also in a .table-wrap (test_table_overflow), which
scrolls sideways so a wide table cannot drag a phone's page with it. A pinned
heading is pinned to the box it scrolls in, not to the window: inside the wrap
it went 86px down the table and was drawn over whatever was there. The guest
statement had met the same fault and been given an exception of its own; the
rule is now one for every wrapped table (gudanes-pictures.css).

It rendered without an error and every word was on the page, so only a browser
can tell. Held here, in headless Chrome, on the real pages with their own
stylesheets, at a computer's width and a tablet's:

  1. every table in a .table-wrap whose headings are shown has them at its top;
  2. its first row starts at or below the headings' foot, so nothing is under them.

The pages are the public ones that have a table with headings and need no
booking to reach: Stay (the rooms side by side) and Getting Here.
"""
import html as htmllib
import json
import os
import re
import subprocess
import sys
import tempfile

from _harness import Suite
import _harness
from test_staff_header_on_a_phone import find_browser
from test_book_form_first import _inline_styles

m = _harness.m

PAGES = ("/book", "/getting-here")
FRAMES = (("computer", 1400, 900), ("tablet", 900, 1024))

PROBE = r"""<script>
(function () {
  var label = location.hash.slice(1);
  function report() {
    var out = {label: label, tables: []};
    try {
      document.querySelectorAll('.table-wrap table').forEach(function (t, i) {
        /* The cells, not the row: position: sticky is on the th, and a pinned cell moves while its row stays put,
           so the row's own box reads as at the top while the words are drawn 62px further down. */
        var head = t.querySelector('thead th');
        if (!head) return;
        var hr = head.getBoundingClientRect();
        if (!hr.height || getComputedStyle(t.querySelector('thead')).display === 'none') return;
        var tr = t.getBoundingClientRect();
        var first = t.querySelector('tbody tr');
        var fr = first ? first.getBoundingClientRect() : null;
        out.tables.push({
          n: i, cls: t.className || '(no class)',
          head_at: Math.round(hr.top - tr.top),
          head_foot: Math.round(hr.bottom - tr.top),
          first_at: fr ? Math.round(fr.top - tr.top) : null,
          first: first ? first.textContent.replace(/\s+/g, ' ').trim().slice(0, 40) : ''
        });
      });
    } catch (e) { out.error = String(e); }
    parent.postMessage(JSON.stringify(out), '*');
  }
  window.addEventListener('load', function () { setTimeout(report, 500); });
})();
</script>"""

WRAPPER = """<!doctype html><html><head><meta charset="utf-8"></head><body style="margin:0">
<script>
window.addEventListener('message', function (e) {
  var pre = document.createElement('pre'); pre.className = 'r'; pre.textContent = e.data; document.body.appendChild(pre);
});
</script>
%s
</body></html>"""


def measure(browser, page, workdir, name):
    with open(os.path.join(workdir, name + ".html"), "w", encoding="utf-8") as fh:
        fh.write(page.replace("</body>", PROBE + "</body>", 1))
    cells = ['<iframe src="%s.html#%s" style="display:block;border:0;width:%dpx;height:%dpx"></iframe>'
             % (name, label, w, h) for label, w, h in FRAMES]
    wrapper = os.path.join(workdir, name + "_wrapper.html")
    with open(wrapper, "w", encoding="utf-8") as fh:
        fh.write(WRAPPER % "\n".join(cells))
    cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
           "--disable-extensions", "--user-data-dir=" + os.path.join(workdir, "profile_" + name),
           "--hide-scrollbars", "--allow-file-access-from-files", "--host-resolver-rules=MAP * ~NOTFOUND",
           "--virtual-time-budget=15000", "--dump-dom",
           "file:///" + wrapper.replace("\\", "/").lstrip("/")]
    if sys.platform.startswith("linux"):
        cmd.insert(1, "--no-sandbox")
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    seen = {}
    for blob in re.findall(r'<pre class="r">(.*?)</pre>', proc.stdout, re.S):
        got = json.loads(htmllib.unescape(blob))
        seen[got.get("label")] = got
    return seen


def run():
    s = Suite("A table's headings sit on top of it, not over its first row (29 Nov 2026)")
    anon = m.app.test_client()

    drawn = {}
    s.section("The pages, as drawn")
    for path in PAGES:
        r = anon.get(path)
        page = r.get_data(as_text=True)
        wrapped = re.findall(r'<div class="table-wrap">\s*<table\b.*?</table>', page, re.S)
        s.check(f"{path} answers, with a wrapped table that has headings",
                r.status_code == 200 and any("<thead" in t for t in wrapped),
                detail=f"{r.status_code}, {len(wrapped)} wrapped table(s)")
        drawn[path] = page

    s.section("And in a browser: a computer, a tablet")
    browser = find_browser()
    s.check("headless Chrome is on this machine to lay the pages out", bool(browser),
            detail="set GUDANES_CHROME; a check that could not run is not a pass")
    if not browser:
        return s
    workdir = tempfile.mkdtemp(prefix="gudanes_tablehead_")
    for path, page in drawn.items():
        name = path.strip("/").replace("/", "_") or "home"
        seen = measure(browser, _inline_styles(page), workdir, name)
        s.check(f"{path}: every width reported back",
                len(seen) == len(FRAMES) and not any(v.get("error") for v in seen.values()),
                detail=f"{len(seen)} of {len(FRAMES)} " + str({k: v.get('error') for k, v in seen.items()}))
        for label, w, _h in FRAMES:
            tables = (seen.get(label) or {}).get("tables") or []
            if not seen.get(label):
                continue
            s.check(f"{path} at {w}px: a table with its headings shown was measured", bool(tables),
                    detail="none found; the probe or the page changed")
            for t in tables:
                where = f"{path} at {w}px, {t['cls']}"
                s.check(f"{where}: the headings are at the table's top",
                        abs(t["head_at"]) <= 1, detail=f"{t['head_at']}px down the table")
                s.check(f"{where}: the first row starts below them, nothing hidden under them",
                        t["first_at"] is not None and t["first_at"] >= t["head_foot"] - 1,
                        detail=f"headings end at {t['head_foot']}px, the first row ({t['first']}) "
                               f"starts at {t['first_at']}px")
    return s


if __name__ == "__main__":
    print(run().report())
