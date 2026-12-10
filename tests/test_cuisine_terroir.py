"""Cuisine du Terroir: the retreats' food (owner's brief, 9 Dec 2026).

"i dont want it to be called the table ... photos of the food in a nice design arrangement", then "a real
marketing tool ... French cuisine, local, fine dining, gourmet: that is what we offer". One partial,
templates/_cuisine_terroir.html, on every retreat's page (after In Short, before the dates) and on /workshops in
place of The Table. The restaurants moved out of it to What's On's Dinner Nearby, and a guest's word on the
breakfast went to the room page's With the Room.

What is held:
  - the section is on /workshops and every retreat's page, once, and The Table is gone from /workshops;
  - on a retreat's page it comes after In Short and before the days, so its invitation leads down to the dates;
  - every photograph in it has words for somebody who cannot see it, and every drawing is aria-hidden;
  - no photograph on the page is shown twice (the strip leaves out what the page already draws);
  - the larder is eight real buttons that say what they control, with the first line already written, so the
    page reads whole without its script;
  - Noël's is December's: nothing on the terrace and nothing under the stars, in the words or the larder;
  - no restaurant in the section; the two tables on What's On, each with its drawing and its kind of table, and
    the pizzeria and the bar beneath them as they were;
  - the guests' words are as they wrote them, in every language (translate="no"); the section's French stays
    French on /es/, and its English lines are French on /fr/ and Spanish on /es/;
  - what is included names the two tables and the lunches out only on the retreats that go to them;
  - gold words under 24px use the darker gold, which passes contrast on ivory;
  - at 320px and 375px on a touch screen, in headless Chrome: the page is not dragged sideways, nothing of the
    section is past the edge (but the strip of photographs, which scrolls), every caption shows, the larder's
    buttons are 44px each way, and nothing is set under 12px.
Each check is run once more against a page broken on purpose, so a pass says the check can fail.
"""
import html as htmllib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

from _harness import Suite, db, visible_text
import _harness
from test_staff_header_on_a_phone import find_browser
from test_page_pictures import _visible

m = _harness.m
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WIDTHS = (320, 375)
MEAL_LINE = "Every meal from the château’s chefs: a French breakfast, a long luncheon, and dinners of several courses"
TABLES_LINE = "Dinner out at Maison Beaucoup, the finer table of the valley"
LUNCH_LINE = "Lunch out at favourite tables in the old towns of Foix and Ax-les-Thermes"
DANIEL = "“The breakfast was outstanding, with local produce and fresh fruit.”"


def section(page):
    """The section's markup, or ''."""
    a = page.find('<section class="g-sec g-ct" id="cuisine"')
    return page[a:page.index("</section>", a) + len("</section>")] if a >= 0 else ""


def key(src):
    """A photograph, whatever size of it was asked for."""
    name = htmllib.unescape(src).split("?", 1)[0].rsplit("/", 1)[-1]
    return re.sub(r"-\d{3,4}(?=\.\w+$)", "", name)


def photos(page):
    """The photographs a page shows: not the lightbox's or See all's hidden copies (test_page_pictures' reading)."""
    page = _visible(re.sub(r"<noscript>.*?</noscript>", "", page, flags=re.S))
    return [key(s) for s in re.findall(r'<img\b[^>]*?\ssrc="([^"]+)"', page)]


def shown_twice(page):
    """The section's photographs that are also elsewhere on the page, or twice in it. (A page's own photographs
    against each other are test_retreat_pictures' and test_page_pictures', which also see one photograph at two
    addresses.)"""
    sec = section(page)
    mine, rest = photos(sec), photos(page.replace(sec, "")) if sec else []
    return sorted({k for k in mine if mine.count(k) > 1 or k in rest})


def unnamed(sec):
    """Photographs with no words for somebody who cannot see them."""
    return [t[:90] for t in re.findall(r"<img\b[^>]*>", sec) if not re.search(r'\salt="[^"]*\S[^"]*"', t)]


def loud(sec):
    """Drawings a screen reader would announce: an <svg> neither aria-hidden nor inside something that is."""
    out, depth, stack = [], 0, []
    for t in re.finditer(r"<(/?)([a-z0-9]+)\b([^>]*?)(/?)>", sec):
        close, tag, attrs, selfclose = t.groups()
        if close:
            while stack:
                if stack.pop() == tag:
                    break
            depth = sum(1 for _ in stack if _ == "#hidden")
            continue
        hidden = 'aria-hidden="true"' in attrs
        if tag == "svg" and not hidden and "#hidden" not in stack:
            out.append(t.group(0)[:80])
        if not selfclose and tag not in ("img", "br", "path", "circle", "ellipse", "rect", "line", "polyline",
                                         "polygon", "source", "input", "meta", "link"):
            stack.append("#hidden" if hidden else tag)
    return out


def larder_faults(sec):
    picks = re.findall(r"<button\b[^>]*class=\"g-ct__pick[^\"]*\"[^>]*>", sec)
    out = []
    if len(picks) != 8:
        out.append("%d buttons, not eight" % len(picks))
    for b in picks:
        if 'type="button"' not in b or 'aria-controls="ct-desc"' not in b or "aria-pressed=" not in b:
            out.append(b[:100])
    if picks and 'aria-pressed="true"' not in picks[0]:
        out.append("the first is not the one shown")
    desc = re.search(r'<p class="g-ct__desc" id="ct-desc"[^>]*>(.*?)</p>', sec, re.S)
    if not desc or "aria-live" not in desc.group(0) or "Herbs, salads and vegetables" not in desc.group(1):
        out.append("the line beneath is not written before the script runs")
    return out


def drawn(kind):
    """The lines of one of _illus.html's drawings, as the page would carry them: '' for a kind it does not draw."""
    with m.app.test_request_context("/"):
        svg = m.app.jinja_env.from_string("{% from '_illus.html' import illus %}{{ illus(k, 'x') }}").render(k=kind)
    inner = re.search(r"<svg\b[^>]*>(.*)</svg>", svg, re.S)
    return inner.group(1).strip() if inner and inner.group(1).strip() else ""


WINTER_NOT = (r"\bterrace\b", r"(?:under|beneath) the stars", r"\bin the garden\b|\binto the garden\b")


def summer_in(sec):
    words = visible_text(sec)
    return [p for p in WINTER_NOT if re.search(p, words, re.I)]


def strong_gold(css):
    """Rules of the section's that colour words in the bright gold at under 24px (it fails contrast on ivory)."""
    out = []
    for sel, body in re.findall(r"([^{}]*\.g-ct[^{}]*)\{([^}]*)\}", css):
        col = re.search(r"(?<![-\w])color:\s*var\(--gold\)", body)
        size = re.search(r"font-size:\s*(\d+)px", body)
        if col and size and int(size.group(1)) < 24:
            out.append(sel.strip()[-60:])
    return out


# ---------------------------------------------------------------------------- Chrome, at a phone's width

PROBE = r"""
<script>
(function () {
  var q = {};
  location.hash.slice(1).split('&').forEach(function (kv) {
    var p = kv.split('='); q[p[0]] = decodeURIComponent(p[1] || '');
  });
  function scroller(el) {
    for (var n = el.parentElement; n && n !== document.body; n = n.parentElement) {
      var o = getComputedStyle(n).overflowX;
      if (o === 'auto' || o === 'scroll') return true;
    }
    return false;
  }
  function name(el) { return el.tagName.toLowerCase() + '.' + (el.getAttribute('class') || '').split(' ')[0]; }
  function go() {
    var de = document.documentElement, W = de.clientWidth;
    var out = {id: +q.id, w: +q.w, p: q.p, wide: de.scrollWidth, vw: W, roots: 0,
               past: [], hidden: [], small: [], tiny: []};
    [].forEach.call(document.querySelectorAll('#cuisine, .g-dine, .g-fquote'), function (root) {
      out.roots += 1;
      [].forEach.call(root.querySelectorAll('*'), function (el) {
        var cs = getComputedStyle(el), r = el.getBoundingClientRect();
        if (el.closest('[hidden]')) return;
        if (el.tagName === 'FIGCAPTION' && (cs.display === 'none' || r.height < 1)) out.hidden.push(name(el));
        if (cs.display === 'none' || cs.visibility === 'hidden' || r.width < 1 || r.height < 1) return;
        if (r.right > W + 0.5 && !scroller(el)) out.past.push(name(el) + ' ' + Math.round(r.right));
        if ((el.tagName === 'BUTTON' || el.tagName === 'SUMMARY' || (el.tagName === 'A' && el.hasAttribute('href')))
            && (r.width < 44 || r.height < 44)) out.small.push(name(el) + ' ' + Math.round(r.width) + 'x' + Math.round(r.height));
        var own = [].some.call(el.childNodes, function (n) { return n.nodeType === 3 && n.textContent.trim(); });
        if (own && parseFloat(cs.fontSize) < 12) out.tiny.push(name(el) + ' ' + cs.fontSize);
      });
    });
    parent.postMessage(JSON.stringify(out), '*');
  }
  window.addEventListener('load', function () { setTimeout(go, 0); });
})();
</script>
"""

WRAPPER = """<!doctype html><html><head><meta charset="utf-8"></head><body style="margin:0">
<script>window.addEventListener('message', function (e) {
  var pre = document.createElement('pre'); pre.className = 'r'; pre.textContent = e.data; document.body.appendChild(pre);
});</script>
%s
</body></html>"""


def localise(page):
    """The page with its two stylesheets read from the folder and nothing from the network; no photographs."""
    def link(t):
        tag = t.group(0)
        href = re.search(r'href="([^"]+)"', tag)
        if not href or "stylesheet" not in tag:
            return ""
        url = href.group(1)
        return ('<link rel="stylesheet" href="%s">' % url[len("/static/"):].split("?")[0]
                if url.startswith("/static/") else "")
    page = re.sub(r"<link\b[^>]*>", link, page)
    return re.sub(r'(<img\b[^>]*?)\ssrc="[^"]*"', r'\1 src="data:,"', page).replace(' srcset="', ' data-srcset="')


def measure(browser, pages, workdir):
    """[(path, body)] at each width with a touch screen; a result per page and width."""
    cells, n = [], 0
    for i, (path, body) in enumerate(pages):
        name = "p%d.html" % i
        with open(os.path.join(workdir, name), "w", encoding="utf-8") as fh:
            fh.write(body.replace("</body>", PROBE + "</body>", 1))
        for w in WIDTHS:
            cells.append('<iframe src="%s#id=%d&w=%d&p=%s" style="display:block;border:0;width:%dpx;height:700px">'
                         '</iframe>' % (name, n, w, path.replace("&", "%26"), w))
            n += 1
    wrapper = os.path.join(workdir, "all.html")
    with open(wrapper, "w", encoding="utf-8") as fh:
        fh.write(WRAPPER % "\n".join(cells))
    cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
           "--disable-extensions", "--user-data-dir=" + os.path.join(workdir, "profile"), "--hide-scrollbars",
           "--allow-file-access-from-files", "--host-resolver-rules=MAP * ~NOTFOUND",
           "--virtual-time-budget=60000", "--dump-dom",
           "--blink-settings=primaryPointerType=2,availablePointerTypes=2,primaryHoverType=1,availableHoverTypes=1"]
    if sys.platform.startswith("linux"):
        cmd.insert(1, "--no-sandbox")
    cmd.append("file:///" + wrapper.replace("\\", "/").lstrip("/"))
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    seen = [json.loads(htmllib.unescape(b)) for b in re.findall(r'<pre class="r">(.*?)</pre>', proc.stdout, re.S)]
    return seen, n


def phone_faults(r):
    out = []
    if r["wide"] > r["vw"]:
        out.append("the page is %dpx wide on a %dpx screen" % (r["wide"], r["vw"]))
    for k, what in (("past", "past the edge"), ("hidden", "caption hidden"), ("small", "under 44px"),
                    ("tiny", "under 12px")):
        if r[k]:
            out.append("%s: %s" % (what, ", ".join(r[k][:4])))
    return out


# ---------------------------------------------------------------------------- the run

def _retreats(client):
    """{kind: (path, page)} for the public retreats, by what their plan is."""
    conn = db()
    rows = conn.execute("SELECT id FROM workshops").fetchall()
    conn.close()
    out = {}
    for row in rows:
        try:
            path = m.retreat_path(row["id"])
        except Exception:  # noqa: BLE001 -- a retreat with no page of its own
            continue
        r = client.get(path)
        if r.status_code != 200:
            continue
        page = r.get_data(as_text=True)
        nights = re.search(r"<h2 class=\"g-place\">(\w+) Nights at Gudanes</h2>", page)
        kind = "noel" if "noel" in path else (nights.group(1).lower() if nights else path)
        out[kind] = (path, page)
    return out


def _dining(conn, mode):
    conn.execute("DELETE FROM app_settings WHERE key = 'dining_mode'")
    if mode is not None:
        conn.execute("INSERT INTO app_settings (key, value) VALUES ('dining_mode', ?)", (mode,))
    conn.commit()


def run():
    s = Suite("Cuisine du Terroir: the retreats' food")
    client = m.app.test_client()
    retreats = _retreats(client)
    workshops = client.get("/workshops").get_data(as_text=True)
    pages = {"/workshops": workshops}
    pages.update({path: page for path, page in retreats.values()})

    s.section("Where it is")
    s.check("the retreats measured include five, seven, three nights and Noël",
            {"five", "seven", "three", "noel"} <= set(retreats), detail=str(sorted(retreats)))
    for path, page in pages.items():
        s.check("%s: the section, once" % path, page.count('id="cuisine"') == 1, detail=str(page.count('id="cuisine"')))
    s.check("/workshops: The Table is gone", '<h2 class="g-place">The Table</h2>' not in workshops
            and 'aria-label="The Table"' not in workshops)
    for kind, (path, page) in sorted(retreats.items()):
        at = page.find('id="cuisine"')
        short = page.find('<p class="g-eyebrow">In Short</p>')
        dates = page.find('id="dates"')
        s.check("%s: after In Short, before the dates" % path, 0 <= short < at < dates,
                detail="In Short %d, section %d, dates %d" % (short, at, dates))

    s.section("Words for every photograph; drawings kept quiet")
    for path, page in pages.items():
        sec = section(page)
        s.check("%s: every photograph has its alt" % path, bool(sec) and not unnamed(sec), detail=str(unnamed(sec)[:2]))
        s.check("%s: every drawing is aria-hidden" % path, bool(sec) and not loud(sec), detail=str(loud(sec)[:2]))
    broken = section(workshops).replace('alt="', 'data-alt="', 1)
    s.check("negative control: a photograph without its alt is seen", bool(unnamed(broken)))
    broken = section(workshops).replace(' aria-hidden="true"', "")
    s.check("negative control: a drawing a screen reader would read is seen", bool(loud(broken)))

    s.section("No photograph twice on a page")
    for path, page in pages.items():
        s.check("%s: nothing in the section the page shows elsewhere" % path, bool(section(page))
                and not shown_twice(page), detail=", ".join(shown_twice(page)[:4]))
    cooking = retreats["five"][1]
    s.check("negative control: a photograph of the section's shown again on the page is seen",
            bool(shown_twice(cooking.replace("</main>", section(cooking).replace('id="cuisine"', 'id="again"')
                                             + "</main>", 1))))
    reel = re.findall(r'class="g-ct__plate g-ct__plate--', section(retreats["five"][1]))
    s.check("Cooking's strip leaves out what Cooking's page shows, and keeps the rest",
            6 <= len(reel) < 11, detail="%d in the strip" % len(reel))

    s.section("The larder: buttons, and the first line written")
    for path, page in pages.items():
        s.check("%s: eight buttons that say what they control" % path, not larder_faults(section(page)),
                detail="; ".join(larder_faults(section(page))[:3]))
    s.check("negative control: a larder item that is not a button is seen",
            bool(larder_faults(section(workshops).replace('<button type="button"', '<div', 1))))

    s.section("Noël is December's")
    noel = section(retreats["noel"][1])
    s.check("Noël: nothing on the terrace, under the stars or in the garden", not summer_in(noel),
            detail=str(summer_in(noel)))
    s.check("Noël: l'apéritif by the fire, in Le Bar", "by the fire" in visible_text(noel)
            and "everyone gathers in Le Bar." in visible_text(noel))
    s.check("negative control: the summer's words on Noël are seen", bool(summer_in(section(workshops))))
    summer = ("A summer dessert", "A summer luncheon", "Luncheon in the garden")
    s.check("Noël: no summer meal on its strip", not [w for w in summer if w in noel])
    year_round = [section(page) for path, page in pages.items() if path != retreats["noel"][0]]
    s.check("and the year-round pages keep those plates (each on a page that does not show it already)",
            all(any(w in sec for sec in year_round) for w in summer),
            detail=str([w for w in summer if not any(w in sec for sec in year_round)]))

    s.section("The restaurants are on What's On, not here")
    for path, page in pages.items():
        sec = visible_text(section(page))
        s.check("%s: no restaurant in the section" % path, "Beaucoup" not in sec and "Lacube" not in sec)
    conn = db()
    was = (conn.execute("SELECT value FROM app_settings WHERE key = 'dining_mode'").fetchone() or [None])[0]
    try:
        _dining(conn, "hidden")
        whats_on = client.get("/whats-on").get_data(as_text=True)
        es_whats_on = client.get("/es/whats-on").get_data(as_text=True)
    finally:
        _dining(conn, was)
        conn.close()
    dine = whats_on[whats_on.find('<div class="g-dine">'):whats_on.find('g-dine__more')]
    s.check("What's On: the two tables in one panel", dine.count('class="g-dine__i"') == 2,
            detail=str(dine.count('class="g-dine__i"')))
    for kind, kicker, name, line in (
            ("cloche", "La table gastronomique", "Maison Beaucoup",
             "A menu that follows the seasons and changes every week, served in three intimate rooms of a "
             "nineteenth-century presbytery."),
            ("bbq", "La table de la ferme", "La Maison Lacube",
             "A farming family’s own Gascon beef and pork, cooked over the grill in their house on the village "
             "square. Recommended by Gault &amp; Millau.")):
        s.check("What's On: %s, its drawing, its kind of table and its line" % name,
                bool(drawn(kind)) and drawn(kind) in dine and kicker in dine and name in dine and line in dine)
    s.check("negative control: the wrong drawing is seen", drawn("wine") not in dine and drawn("cloche") != drawn("bbq"))
    s.check("What's On: the drawings are aria-hidden", bool(dine) and not loud(dine), detail=str(loud(dine)[:1]))
    more = whats_on[whats_on.find("g-dine__more"):whats_on.find("g-eat__also")]
    s.check("What's On: the pizzeria and the bar stay beneath, as plain lines",
            "Le Petit En Cas" in more and "The local bar" in more)
    s.check("What's On, in Spanish: the names and the street held, the line translated",
            "Maison Beaucoup" in es_whats_on and "3 place des Platanes" in es_whats_on
            and "junto a la iglesia" in es_whats_on and "Un menú que sigue las estaciones" in es_whats_on)

    s.section("A guest on the breakfast, on the room page")
    conn = db()
    room = conn.execute("SELECT id FROM rooms WHERE active = 1 AND COALESCE(one_off, 0) = 0 ORDER BY id LIMIT 1").fetchone()
    conn.close()
    for lang in ("", "/fr"):
        page = client.get("%s/book/%d" % (lang, room["id"])).get_data(as_text=True)
        a = page.find('class="g-sec g-fstrip-sec"')
        page = page[a:page.find("</section>", a)] if a >= 0 else ""
        card = re.search(r'<figure class="g-fquote">\s*<blockquote lang="en" translate="no">(.*?)</blockquote>\s*'
                         r'<figcaption>(.*?)</figcaption>', page, re.S)
        s.check("%s/book/%d: Daniel's words, as he wrote them, under With the Room" % (lang, room["id"]),
                bool(card) and card.group(1) == DANIEL and card.group(2) == "Daniel")

    s.section("The guests' words stay theirs; the French stays French")
    fr = client.get("/fr" + retreats["five"][0]).get_data(as_text=True)
    es = client.get("/es" + retreats["five"][0]).get_data(as_text=True)
    for lang, page in (("fr", fr), ("es", es)):
        sec = section(page)
        s.check("/%s: the guests' words in English, as written" % lang,
                "“The food is out of this world.”" in sec and sec.count('<blockquote lang="en" translate="no">') == 2)
        s.check("/%s: the section's French labels are French" % lang,
                all(w in sec for w in ("Les chefs du château", "Tout est compris", "Le garde-manger",
                                       "Volailles dorées au four", "Venez goûter la vie de château")))
    s.check("/fr: its English lines in French, and no English gloss left",
            "Chaque repas au château, préparé dans ses propres cuisines" in section(fr)
            and "Every meal at the château" not in section(fr) and 'class="g-fr__en"' not in section(fr))
    s.check("/es: its English lines in Spanish",
            "Cada comida en el castillo, preparada en sus propias cocinas" in section(es)
            and "Hierbas, ensaladas y verduras" in section(es))

    s.section("What is included: the tables and the lunches out, only where they are")
    for kind, (path, page) in sorted(retreats.items()):
        ticks = page[page.find('<ul class="g-ticks">'):]
        ticks = ticks[:ticks.find("</ul>")]
        out = kind in ("five", "seven")
        s.check("%s: the meals line" % path, MEAL_LINE in ticks)
        s.check("%s: the two tables and the lunches out %s" % (path, "named" if out else "not claimed"),
                (TABLES_LINE in ticks and LUNCH_LINE in ticks) if out
                else (TABLES_LINE not in ticks and LUNCH_LINE not in ticks))

    s.section("Gold that can be read")
    css = open(os.path.join(ROOT, "static", "gudanes-pictures.css"), encoding="utf-8").read()
    s.check("no small words of the section's in the bright gold", not strong_gold(css),
            detail=", ".join(strong_gold(css)[:3]))
    s.check("negative control: a small word in the bright gold is seen",
            bool(strong_gold(".g .g-ct__x{ font-size: 13px; color: var(--gold); }")))

    s.section("On a phone, in headless Chrome")
    browser = find_browser()
    s.check("headless Chrome, Chromium or Edge is on this machine", bool(browser),
            detail="set GUDANES_CHROME to its path; a check that quietly does not run reads as cover")
    if not browser:
        return s
    workdir = tempfile.mkdtemp(prefix="gudanes_cuisine_")
    try:
        for css_name in ("gudanes.css", "gudanes-pictures.css"):
            shutil.copy(os.path.join(ROOT, "static", css_name), os.path.join(workdir, css_name))
        room_page = client.get("/book/%d" % room["id"]).get_data(as_text=True)
        measured = [("/workshops", workshops), retreats["five"], retreats["noel"], ("/whats-on", whats_on),
                    ("/book/%d" % room["id"], room_page)]
        # A line wider than the phone (outside the larder's flex row, which would shrink it to fit), a larder
        # button made small, and the inset's caption hidden: the measuring must see all three.
        wide = section(workshops).replace('<div class="g-ct__lh g-rv">',
                                          '<p style="width:420px">x</p><div class="g-ct__lh g-rv">', 1)
        doctored = workshops.replace(section(workshops), wide.replace('class="g-ct__pick', 'style="width:30px;'
                                     'min-height:0;height:30px;padding:0;overflow:hidden" class="g-ct__pick', 1))
        caption = '<figcaption lang="fr" translate="no">L’entrée</figcaption>'
        s.check("the inset's caption, to hide in the doctored page, is there", doctored.count(caption) == 1)
        doctored = doctored.replace(caption, caption.replace("<figcaption ",
                                                             '<figcaption style="display:none !important" '), 1)
        bodies = [(p, localise(b)) for p, b in measured] + [("doctored", localise(doctored))]
        seen, n = measure(browser, bodies, workdir)
        s.check("every page measured at every width", len(seen) == n, detail="%d of %d" % (len(seen), n))
        for r in sorted(seen, key=lambda r: r["id"]):
            if r["p"] == "doctored":
                f = phone_faults(r)
                s.check("negative control at %dpx: a wide line, a small button and a hidden caption are seen"
                        % r["w"], any("past the edge" in x or "wide" in x for x in f)
                        and any("under 44px" in x for x in f) and any("caption hidden" in x for x in f),
                        detail="; ".join(f))
                continue
            s.check("%s at %dpx: measured" % (r["p"], r["w"]), r["roots"] >= 1, detail="nothing of it found")
            s.check("%s at %dpx: not dragged sideways, nothing past the edge, every caption shown, 44px to touch, "
                    "nothing under 12px" % (r["p"], r["w"]), not phone_faults(r), detail="; ".join(phone_faults(r)))
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    return s


if __name__ == "__main__":
    print(run().report())
