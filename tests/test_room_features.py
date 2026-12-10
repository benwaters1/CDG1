"""Each room's features, on its own page and on its card on /book (29 November 2026).

The owner: "we need to expand on the room features" -- more features per
room, and a richer layout of them. Each room's page showed a short facts box
(sleeps, the bed, the bathroom, check-in, breakfast, stairs); its size, its
view, the four-posters, the fireplace, the linen and how the rooms are kept
warm were in its paragraph or on /book, but not among its facts.

WHAT THIS PINS:
  - every room has its features (_room_features.html), and every feature is
    one the site already states -- a four-poster only in the two rooms that
    have one, a bath only in the three suites' bathrooms, no bathroom upstairs,
    no "ensuite", no claw-foot bath, the Marquis Suite's walls never mentioned
  - each room's page draws the grouped block under its facts, with every one of
    its features, and its facts now give its size when the room has one
  - each room's card on /book leads with its highlights
  - a room's size comes from its column, else from a size typed among its
    features, else nothing rather than a guess

10 December 2026. The owner, of the Twin Room: "dont say tapestry anywhere its
hardly a feature". It had been a highlight on the card, a feature on the page,
in both its descriptions and in a photograph's description. This holds it out
of all of them, on the pages as drawn. And the card said the beds twice: the
highlight "Two gilded beds" and then, from the room's own bed field, "Two
double beds" -- the live room has no typed features, so its card is built from
its columns, which the copy here does not (it has two typed). The check sets
the room up as it is live.
"""
import re

from _harness import Suite, db, visible_text
import _harness

m = _harness.m

# What each room's features must say, from the owner-confirmed room words.
MUST = {
    "The Twin Room": ("Two gilded double beds", "2021", "mountains", "Jeanne d’Arc"),
    "The King Room": ("king bed", "original floor and ceiling", "mountains", "Olympe de Gouges"),
    "The King Suite": ("king bed", "wooden four-poster", "with a bath", "mountains"),
    "The Marquis Suite": ("emperor bed", "gilded four-poster", "70 m²", "fireplace", "Mountain and front views"),
    "The Family Suite": ("Chambre Bleue", "Chambre des Fleurs", "Antoinette Poisson", "Children from eight",
                         "Mountain and front views"),
    "The Twin Room (Ground Floor)": ("two double beds", "ground floor", "reached by stairs", "mountains"),
}
FOUR_POSTERS = ("The King Suite", "The Marquis Suite")
WITH_A_BATH = ("The King Suite", "The Marquis Suite", "The Family Suite")
GROUPS = ("The bed", "The room", "Your bathroom")


def _module():
    with m.app.app_context():
        return m.app.jinja_env.get_template("_room_features.html").module


def _text(markup):
    return " ".join(visible_text(str(markup)).split())


def run():
    s = Suite("Room features")
    mod = _module()
    features = mod.ROOM_FEATURES
    every = list(mod.FEATURE_EVERY_ROOM)

    s.section("Every room has its features, and they are about that room")
    with m.app.app_context():
        words_mod = m.app.jinja_env.get_template("_room_words.html").module
        worded = {n for n in MUST if str(words_mod.room_words(n)).strip()}
    s.check("the same six rooms as the room words", set(features) == set(MUST) == worded,
            detail=f"{sorted(set(features) ^ set(MUST))}")
    said = {}
    for name in MUST:
        f = features.get(name, {})
        said[name] = " ".join(f.get("bed", []) + f.get("room", []) + f.get("bath", []))
        missing = [n for n in MUST[name] if n.lower() not in said[name].lower()]
        s.check(f"{name}: its features say what it is", said[name] and not missing,
                detail=f"missing {missing}: {said[name][:120]}")
        s.check(f"{name}: a bed, the room, the bathroom and its highlights, each filled",
                all(f.get(k) for k in ("bed", "room", "bath", "highlights")), detail=str({k: len(f.get(k, [])) for k in ("bed", "room", "bath", "highlights")}))

    s.section("Nothing in them the site does not already say")
    s.check("a four-poster only where there is one: the King Suite and the Marquis Suite",
            all(("four-poster" in (said[n] + " ".join(features[n]["highlights"])).lower()) == (n in FOUR_POSTERS)
                for n in MUST))
    s.check("a bathroom with a bath only for the three suites",
            all(("with a bath" in " ".join(features[n]["bath"])) == (n in WITH_A_BATH) for n in MUST))
    allwords = " ".join(said.values()) + " " + " ".join(every)
    s.check("no bathroom is ever called ensuite", not re.search(r"en[- ]?suite", allwords, re.I))
    s.check("no claw-foot bath, in any room", "claw" not in allwords.lower())
    s.check("no bathroom upstairs or on the first floor", not re.search(r"first floor|upstairs", allwords, re.I))
    s.check("the Marquis Suite's walls are not mentioned", "wall" not in said["The Marquis Suite"].lower())
    s.check("Wi-Fi, which is in a common area, is never promised as a room's", "wi-fi" not in allwords.lower())
    s.check("no tapestry, in any room's features or highlights (owner, 10 Dec 2026: \"hardly a feature\")",
            "tapestr" not in (allwords + " " + " ".join(h for n in MUST for h in features[n]["highlights"])).lower())
    s.check("warmth as the questions on /book give it: an electric blanket and a space heater, in every room",
            any("electric blanket and space heater" in e.lower() for e in every))

    s.section("A room's size: its column, else its typed features, else nothing")
    with m.app.app_context():
        size = lambda row: " ".join(str(mod.room_size(row)).split())
        s.check("the column first", size({"size_sqm": 70.0, "amenities": "25 sq m"}) == "70 m²")
        s.check("else a size typed among its features", size({"size_sqm": None, "amenities": "Mountain view, 25 sq m, Desk"}) == "25 m²")
        s.check("and nothing when neither says", size({"size_sqm": None, "amenities": "Mountain view"}) == ""
                and size({"size_sqm": None, "amenities": None}) == "")

    s.section("On each room's page: the block under its facts, with every feature")
    client = m.app.test_client()
    conn = db()
    rooms = conn.execute("SELECT id, name, size_sqm, amenities, outlook FROM rooms "
                         "WHERE active = 1 AND COALESCE(one_off, 0) = 0 ORDER BY sort_order").fetchall()
    conn.close()
    s.check("there are rooms on sale to look at", len(rooms) >= 5, detail=str(len(rooms)))
    for room in rooms:
        name = room["name"]
        r = client.get(f"/book/{room['id']}")
        page = r.get_data(as_text=True)
        at, dl = page.find("data-room-features"), page.find('<dl class="g-glance">')
        s.check(f"{name}: its features are on its page, under its facts", r.status_code == 200 and -1 < dl < at,
                detail=f"{r.status_code} {dl} {at}")
        block = page[at:page.find("</ul>\n    </section>\n  </div>", at)] if at > -1 else ""
        end = page.find('<div class="g-roomgal-car">', at)
        shown = _text(page[at:end]) if at > -1 and end > -1 else ""
        f = features.get(name, {})
        wanted = f.get("bed", []) + f.get("room", []) + f.get("bath", []) + every
        missing = [w for w in wanted if w not in shown]
        s.check(f"{name}: every feature drawn", bool(shown) and not missing, detail=f"missing {missing[:3]}")
        s.check(f"{name}: in its three groups, each with its icon",
                all(g in shown for g in GROUPS) and page[at:end].count('<h3 class="g-rfeat__k"><svg class="g-ci"') == 3)
        facts = _text(page[dl:page.find("</dl>", dl)])
        with m.app.app_context():
            want_size = " ".join(str(mod.room_size(room)).split())
        if want_size:
            s.check(f"{name}: its facts give its size", f"Size {want_size}" in facts, detail=facts[:160])
        s.check(f"{name}: and the free-text tags no longer repeat them at the foot",
                '<ul class="g-tags">' not in page[at:], detail="g-tags after the features")

    s.section("On /book: each room's card leads with its highlights")
    book = client.get("/book").get_data(as_text=True)
    for room in rooms:
        name = room["name"]
        start = book.find(f'id="room-{room["id"]}"')
        card = book[start:book.find("</article>", start)] if start > -1 else ""
        tags = card[card.find('<ul class="g-tags g-tags--icons">'):] if card else ""
        hl = [_text(x) for x in re.findall(r'<li class="g-tags__hl">(.*?)</li>', tags, re.S)]
        first = re.search(r"<li[ >]", tags)
        s.check(f"{name}: its highlights, first among its features",
                hl == list(features[name]["highlights"]) and bool(first) and "g-tags__hl" in tags[first.start():first.start() + 30],
                detail=str(hl))

    s.section("The tapestry, named nowhere a guest reads (owner, 10 Dec 2026)")
    for path in ["/", "/book"] + [f"/book/{room['id']}" for room in rooms]:
        r = client.get(path)
        page = r.get_data(as_text=True).lower()
        at = page.find("tapestr")
        s.check(f"{path}: no tapestry, in its words or a photograph's description", r.status_code == 200 and at == -1,
                detail=f"{r.status_code} {page[max(0, at - 80):at + 40]!r}" if at > -1 else str(r.status_code))

    s.section("On /book: the Twin Room's card says its beds once, set up as it is live")
    conn = db()
    keep = {row["name"]: (row["amenities"], row["bed_setup"], row["outlook"]) for row in conn.execute(
        "SELECT name, amenities, bed_setup, outlook FROM rooms WHERE name IN ('The Twin Room', 'The King Room')")}
    s.check("the Twin Room and the King Room are here to set up", len(keep) == 2, detail=str(sorted(keep)))
    try:
        # Live (10 Dec): no typed features, so the card is built from the columns, bed field included.
        conn.execute("UPDATE rooms SET amenities = NULL, bed_setup = 'Two double beds', outlook = 'mountain' "
                     "WHERE name = 'The Twin Room'")
        conn.execute("UPDATE rooms SET amenities = NULL, bed_setup = 'King bed' WHERE name = 'The King Room'")
        conn.commit()
        book = client.get("/book").get_data(as_text=True)
        lines = {}
        for room in rooms:
            if room["name"] in keep:
                start = book.find(f'id="room-{room["id"]}"')
                card = book[start:book.find("</article>", start)] if start > -1 else ""
                tags = card[card.find('<ul class="g-tags g-tags--icons">'):card.find("</ul>", card.find('<ul class="g-tags g-tags--icons">'))]
                lines[room["name"]] = [_text(x) for x in re.findall(r"<li[^>]*>(.*?)</li>", tags, re.S)]
        twin = lines.get("The Twin Room", [])
        s.check("the Twin Room: its gilded double beds once, and no plain bed line under them",
                twin.count("Two gilded double beds") == 1 and "Two double beds" not in twin, detail=str(twin))
        s.check("the Twin Room: the rest of its card as before, from its columns",
                "Mountain view" in twin and "Breakfast included" in twin and any(t.startswith("Sleeps") for t in twin),
                detail=str(twin))
        s.check("a room whose highlights do not give its bed keeps its bed line: the King Room",
                "King bed" in lines.get("The King Room", []), detail=str(lines.get("The King Room")))
    finally:
        for name, (amenities, bed, outlook) in keep.items():
            conn.execute("UPDATE rooms SET amenities = ?, bed_setup = ?, outlook = ? WHERE name = ?",
                         (amenities, bed, outlook, name))
        conn.commit()
        conn.close()
    return s


if __name__ == "__main__":
    print(run().report())
