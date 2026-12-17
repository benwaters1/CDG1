"""Buttons that count rooms, and the one-line summaries search results print (17 December 2026).

Found by reading every English page's headings, buttons and summaries off the live site, the morning after the
owner turned down the home page's "Meet all five rooms" ("meet all five isnt nice"):

  - The weddings page's button under the Marquis Suite said "See all five rooms", the same words, under the
    same six rooms. Both buttons now say Les Chambres. No button may count rooms: the site says five at most
    (ROOM_COUNT_SAID_AT_MOST) while six are on sale, so any count on a button is either the owner's "dont say
    6" broken or a number a guest can see is wrong.
  - Every occasion page's summary was "{name} at Château de Gudanes", so Christmas read "Christmas at Gudanes
    at Château de Gudanes", and so did Easter, New Year and Mother's Day.
  - The sixth room's summary put its line in brackets after its name, and its line has brackets of its own:
    "La Chambre Marie Curie (The Twin Room (Ground Floor))". It now names the room the way the letters do
    (room_title_and_plain): a comma where the line has brackets.
  - A retreat whose rooms are all needed for sharing told a guest coming alone that "every room on these dates
    is taken", which reads as a retreat that is full, on the page selling its places. It says what it means:
    no room is left to take on your own.

The summaries never show on the page, so test_copy_unchanged cannot see them; and the test database holds no
occasion, no room with a bracketed line and no retreat with a single supplement, so this makes one of each.

THE CONTROLS. Each check is first shown a page with the fault put back and must find it, so a check that has
stopped reading what it was written for goes red rather than passing.
"""
import os
import re
from html.parser import HTMLParser

from _harness import Suite, db, visible_text
import _harness
from test_copy_unchanged import public_paths

m = _harness.m

# A count of rooms in a button's words: "all five rooms", "See 6 rooms", "Meet all five rooms".
COUNTS_ROOMS = re.compile(r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|\d+)\s+(?:guest\s+)?rooms?\b", re.I)


class Parts(HTMLParser):
    """The page's buttons, by their words, and its summary."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.buttons, self.description, self._open = [], "", None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta" and a.get("name") == "description":
            self.description = a.get("content") or ""
        if tag in ("a", "button") and "g-btn" in (a.get("class") or "").split():
            self._open = [tag, []]

    def handle_data(self, data):
        if self._open:
            self._open[1].append(data)

    def handle_endtag(self, tag):
        if self._open and tag == self._open[0]:
            self.buttons.append(re.sub(r"\s+", " ", "".join(self._open[1])).strip())
            self._open = None


def parts(html):
    p = Parts()
    p.feed(html)
    return p


def summary_faults(text):
    """What is wrong with a page's one-line summary, if anything."""
    found = []
    if re.search(r"\([^()]*\(", text):
        found.append("brackets inside brackets")
    if re.search(r"Gudanes at Château de Gudanes", text):
        found.append("Gudanes at Château de Gudanes")
    doubled = re.search(r"\b(\w{3,}) \1\b", text, re.I)
    if doubled:
        found.append("a word twice: %r" % doubled.group(0))
    return found


def run():
    s = Suite("Buttons that count rooms, and the summaries search results print")
    client = m.app.test_client()

    s.section("The checks find the faults they were written for")
    s.check("a button saying Meet all five rooms counts rooms", bool(COUNTS_ROOMS.search("Meet all five rooms")))
    s.check("and See all 6 rooms", bool(COUNTS_ROOMS.search("See all 6 rooms")))
    s.check("but See all 23 photos and Les Chambres do not", not COUNTS_ROOMS.search("See all 23 photos")
            and not COUNTS_ROOMS.search("Les Chambres"))
    s.check("the sixth room's old summary is found",
            "brackets inside brackets" in summary_faults(
                "La Chambre Marie Curie (The Twin Room (Ground Floor)) at Château de Gudanes, in the Pyrénées."))
    s.check("so is Christmas's",
            summary_faults("Christmas at Gudanes at Château de Gudanes, 23 – 26 December 2026: a room and breakfast."))
    s.check("and a summary with neither is left alone",
            not summary_faults("La Suite Joséphine (The Marquis Suite) at Château de Gudanes, in the Pyrénées."))

    s.section("No button on a public page counts rooms; no summary doubles or nests")
    paths = public_paths(client)
    s.check("the sitemap lists the public pages", len(paths) > 20, detail=str(len(paths)))
    counted, bad_summary, buttons_seen = [], [], 0
    for path in paths:
        r = client.get(path)
        if r.status_code != 200:
            continue
        p = parts(r.get_data(as_text=True))
        buttons_seen += len(p.buttons)
        counted += ["%s: %s" % (path, b) for b in p.buttons if COUNTS_ROOMS.search(b)]
        bad_summary += ["%s: %s" % (path, f) for f in summary_faults(p.description)]
    s.check("buttons were read", buttons_seen > 50, detail=str(buttons_seen))
    s.check("no button counts rooms", not counted, detail="; ".join(counted[:5]))
    s.check("no summary doubles a word or nests its brackets", not bad_summary, detail="; ".join(bad_summary[:5]))
    for path in ("/", "/events/weddings"):
        p = parts(client.get(path).get_data(as_text=True))
        s.check("%s: the button under the rooms says Les Chambres" % path, "Les Chambres" in p.buttons,
                detail=str(p.buttons))

    conn = db()
    stamp = m.datetime.now(m.timezone.utc).isoformat()
    room = conn.execute("SELECT id, name, website_label FROM rooms WHERE active = 1 ORDER BY id LIMIT 1").fetchone()
    shop = conn.execute("SELECT id, slug, single_supplement FROM workshops WHERE slug = 'cooking-in-the-cuisine'"
                        ).fetchone()
    first = m.house_today() + m.timedelta(days=30)
    real_solo = m.workshop_solo_bookable
    try:
        s.section("A room whose line has brackets of its own")
        conn.execute("UPDATE rooms SET website_label = ? WHERE id = ?", ("The Test Room (Ground Floor)", room["id"]))
        conn.commit()
        said = parts(client.get("/book/%d" % room["id"]).get_data(as_text=True)).description
        s.check("its summary names it with a comma, not a second pair of brackets",
                "(Ground Floor)" in said and not summary_faults(said), detail=said)

        s.section("An occasion named for the house")
        conn.execute(
            """INSERT INTO stay_occasions (name, slug, first_night, last_night, status, created_at, updated_at)
               VALUES ('Christmas at Gudanes', 'zz-christmas-at-gudanes', ?, ?, 'live', ?, ?)""",
            (first.isoformat(), (first + m.timedelta(days=2)).isoformat(), stamp, stamp))
        conn.commit()
        r = client.get("/whats-on/at-gudanes/zz-christmas-at-gudanes")
        said = parts(r.get_data(as_text=True)).description
        s.check("its page is served", r.status_code == 200, detail=str(r.status_code))
        s.check("its summary says the house's name once", said.startswith("Christmas at Gudanes, ")
                and said.count("Gudanes") == 2 and not summary_faults(said), detail=said)

        s.section("A retreat with no room left for one guest alone")
        s.check("there is a retreat to try it on", bool(shop))
        if shop:
            conn.execute("UPDATE workshops SET single_supplement = 1400 WHERE id = ?", (shop["id"],))
            conn.commit()
            m.workshop_solo_bookable = lambda *a, **k: False
            words = visible_text(client.get("/retreats/" + shop["slug"]).get_data(as_text=True))
            s.check("a guest coming alone is told no room is left to take on their own",
                    "no room left to take on your own" in words)
            s.check("and not that every room is taken", "every room on these dates is taken" not in words)
            m.workshop_solo_bookable = lambda *a, **k: True
            words = visible_text(client.get("/retreats/" + shop["slug"]).get_data(as_text=True))
            s.check("with a room left, the page still offers one for €1,400 more", "€1,400 more" in words)
    finally:
        m.workshop_solo_bookable = real_solo
        conn.execute("UPDATE rooms SET website_label = ? WHERE id = ?", (room["website_label"], room["id"]))
        conn.execute("DELETE FROM stay_occasions WHERE slug = 'zz-christmas-at-gudanes'")
        if shop:
            conn.execute("UPDATE workshops SET single_supplement = ? WHERE id = ?",
                         (shop["single_supplement"], shop["id"]))
        conn.commit()
        conn.close()

    # 17 Dec 2026, the header (owner: "this needs tidying too its not very nice the square shit", a screenshot of
    # EN in a bordered box beside the Book block). The language reads as one more word of the menu, and Book is no
    # taller than it needs where there is a mouse. Read from the stylesheet: the last rule for each wins.
    s.section("The header: the language is a word of the menu, not a box")
    old_rule = (".g .g-curtop__s{ font-family: var(--serif); font-size: 13px; padding: 2px 4px; "
                "border: 1px solid currentColor; background: transparent; color: inherit; border-radius: 0; }")
    s.check("control: the old boxed rule is found out", header_faults(old_rule) != [], detail=str(header_faults(old_rule)))
    css = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "static", "gudanes-pictures.css"),
               encoding="utf-8").read()
    s.check("the language select has no box, and is set as the menu words are", header_faults(css) == [],
            detail=str(header_faults(css)))
    book = re.findall(r"@media \(pointer: fine\)\{\s*\.g \.g-top \.g-reserve\{([^}]*)\}", css)
    s.check("Book is 40px tall where there is a mouse, not a 48px block",
            bool(book) and "min-height: 40px" in book[-1], detail=str(book))
    return s


def header_faults(css):
    rules = re.findall(r"\.g \.g-curtop__s\{([^}]*)\}", css)
    if not rules:
        return ["no rule for the language select"]
    rule = rules[-1]
    found = []
    if not re.search(r"(?<![-\w])border:\s*0\b", rule) or re.search(r"border:\s*1px", rule):
        found.append("it has a border")
    if "appearance: none" not in rule:
        found.append("it is drawn as a form control")
    if "uppercase" not in rule or "Inter" not in rule:
        found.append("it is not in the menu's face and capitals")
    return found


if __name__ == "__main__":
    run().report()
