"""La Chambre Marie Curie: two double beds, and "The Twin Room (Ground Floor)" under its title, with no "Queen" (9 Dec 2026).

The room (named The Twin Room (Ground Floor), the key Booking.com and the rates
use) was seeded on 17 October as a queen bed and a double. Its line under the
title was given on 24 November as "The Queen Room (ground floor)". On 29
November the owner said "it should say queen twin ground floor", "its also 2
doubles", and apply_room_marie_curie_2026_11_29 set the beds to two doubles and
the line to "The Queen Twin Room (Ground Floor)".

On 9 December the owner's standing instruction replaced that wording: the line
is "The Twin Room (Ground Floor)", with no "Queen" anywhere. In French "La
chambre twin (rez-de-chaussée)", in Spanish "La habitación con dos camas dobles
(planta baja)". The beds were right and stay.

The line is live data on Railway, so a once-only update
(apply_room_marie_curie_line_2026_12_09) moves it only where it still reads
exactly what 29 November wrote. The same update writes the owner's French and
Spanish into the translation memory as approved, over whatever the memory on
Railway holds for them: the old line's machine translations, and a machine one
of the new English from when the room's name was its title. Not in
page_text.py, because a key there must be on a page the suite reaches, and this
room is there only on a database that holds it. Held here:

  - the 29 November update still moves its three fields once (a fresh database
    runs it), and leaves an owner's edit alone;
  - the 9 December update moves the line and nothing else, once, only from 29
    November's exact words; an owner's own line is left alone; a fresh database
    run in order ends at the new line;
  - it files the French and Spanish as approved, over stale rows, against a
    page that is nobody's own, so the guest-page purge leaves them;
  - in English, French and Spanish, the room's own page says "queen" nowhere
    (title and tags included), its card and its row on Stay say the new line,
    and no page carries the old line in any language -- with the translation
    memory holding the old translations, even under the new line's own key;
  - the room page's title in English and Spanish names it by the new line;
  - a guest's letter does too.
"""
import inspect
import re

from _harness import Suite, db, keep_rows, visible_text
import _harness

m = _harness.m
NAME = "The Twin Room (Ground Floor)"
FLAG_29 = "room_marie_curie_2026_11_29"
FLAG_09 = "room_marie_curie_line_2026_12_09"
OLD_LABEL, LABEL_29 = m.ROOM_MARIE_CURIE_2026_11_29["website_label"]
OLD_BEDS, NEW_BEDS = m.ROOM_MARIE_CURIE_2026_11_29["bed_setup"]
OLD_DESC, NEW_DESC = m.ROOM_MARIE_CURIE_2026_11_29["description"]
WAS_09, NEW_LABEL = m.ROOM_MARIE_CURIE_LINE_2026_12_09["website_label"]
TITLE = "La Chambre Marie Curie"

# What a guest reads, in each language: the line, and where each page is.
LINE = {"en": "The Twin Room (Ground Floor)",
        "fr": "La chambre twin (rez-de-chaussée)",
        "es": "La habitación con dos camas dobles (planta baja)"}
PREFIX = {"en": "", "fr": "/fr", "es": "/es"}
# The old line in each language, as the live site served it on 30 Nov and 9 Dec.
OLD_LINES = ("The Queen Twin Room (Ground Floor)",
             "La chambre Queen Twin (rez-de-chaussée)",
             "La habitación con dos camas queen (planta baja)")
ES_TITLE_KEY = f"Book {TITLE}, {NEW_LABEL} — Château de Gudanes"
ES_TITLE = f"Reservar {TITLE}, la habitación con dos camas dobles (planta baja) — Château de Gudanes"
# What the update files in the memory: {(language, English): what a guest reads}.
WANT_MEMORY = {(lang, source): said
               for lang, lines in m.ROOM_MARIE_CURIE_LINE_2026_12_09["translations"].items()
               for source, said in lines.items()}
# The translation memory as Railway may hold it: the old line's translations,
# and -- the worst case -- the same stale words filed under the NEW line's key
# and the new title's, one of them even marked approved. The update must write
# over all of it.
STALE_MEMORY = (
    ("The Queen Twin Room (Ground Floor)", "fr", "La chambre Queen Twin (rez-de-chaussée)", "machine"),
    ("The Queen Twin Room (Ground Floor)", "es", "La habitación con dos camas queen (planta baja)", "machine"),
    (NEW_LABEL, "fr", "La chambre Queen Twin (rez-de-chaussée)", "machine"),
    (NEW_LABEL, "es", "La habitación con dos camas queen (planta baja)", "approved"),
    (ES_TITLE_KEY, "es",
     f"Reservar {TITLE}, la habitación con dos camas queen (planta baja) — Château de Gudanes", "machine"),
)


def _queen_at(text):
    hit = re.search(r".{0,70}queen.{0,70}", text, re.I | re.S)
    return " ".join(hit.group(0).split()) if hit else ""


def _plant_stale_memory(conn):
    """The memory as Railway may hold it when the update runs at the deploy."""
    for source, lang, said, status in STALE_MEMORY:
        conn.execute("INSERT OR REPLACE INTO page_translations "
                     "(source_text, lang, translated, status, created_at, translated_at) "
                     "VALUES (?, ?, ?, ?, '2026-11-30T00:00:00+00:00', '2026-11-30T00:00:00+00:00')",
                     (source, lang, said, status))
    conn.commit()


def run():
    s = Suite("La Chambre Marie Curie: two double beds, and its line with no Queen (9 Dec 2026)")
    conn = db()
    s.section("What the owner gave")
    s.check("the line under the title is the owner's words of 9 December", NEW_LABEL == LINE["en"],
            detail=NEW_LABEL)
    s.check("with no Queen in it", "queen" not in NEW_LABEL.lower())
    s.check("it moves only from what 29 November wrote", WAS_09 == LABEL_29, detail=WAS_09)
    s.check("the room keeps its name", m.ROOM_MARIE_CURIE_LINE_2026_12_09["name"] == NAME)
    s.check("the beds are two doubles", NEW_BEDS == "Two double beds")
    s.check("a fresh database is seeded with them: its beds and words",
            any(r["name"] == NAME and r["bed_setup"] == NEW_BEDS and r["description"] == NEW_DESC
                for r in m.DEFAULT_ROOMS))
    s.check("and the line-up's words for it are the same sentence", m.ROOM_LINEUP_WORDS.get(NAME) == NEW_DESC)
    init = inspect.getsource(m.init_db)
    at_29 = init.find("apply_room_marie_curie_2026_11_29(conn)")
    at_09 = init.find("apply_room_marie_curie_line_2026_12_09(conn)")
    s.check("the database's start-up runs 9 December's update after 29 November's",
            -1 < at_29 < at_09, detail=f"29 Nov at {at_29}, 9 Dec at {at_09}")
    s.check("the update carries the owner's French and Spanish for the line, and the Spanish title",
            WANT_MEMORY == {("fr", NEW_LABEL): LINE["fr"], ("es", NEW_LABEL): LINE["es"],
                            ("es", ES_TITLE_KEY): ES_TITLE},
            detail=str(WANT_MEMORY))
    s.check("and none of it says queen", not any("queen" in v.lower() for v in WANT_MEMORY.values()))
    s.check("nothing hand-written in page_text.py for it, where a database without the room makes it a stale key",
            NEW_LABEL not in m.translations.TABLES["fr"] and NEW_LABEL not in m.translations.TABLES["es"]
            and ES_TITLE_KEY not in m.translations.TABLES["es"])

    made = None
    room = conn.execute("SELECT id FROM rooms WHERE name = ?", (NAME,)).fetchone()
    if not room:
        made = conn.execute(
            "INSERT INTO rooms (name, website_title, description, max_occupancy, max_adults, max_children, "
            "price_per_night, active, sort_order, bed_setup, bathroom, outlook, export_token) "
            "VALUES (?, ?, ?, 3, 2, 1, 270, 1, 99, ?, 'private', 'mountain', "
            "'zz-marie-curie-29-nov')", (NAME, TITLE, OLD_DESC, OLD_BEDS)).lastrowid
        conn.commit()
    room_id = made or room["id"]
    put_room = keep_rows(conn, "rooms", "id = ?", (room_id,))
    put_flags = keep_rows(conn, "app_settings", "key IN (?, ?)", (FLAG_29, FLAG_09))
    keys = sorted({k for k, _l, _t, _s in STALE_MEMORY})
    put_memory = keep_rows(conn, "page_translations",
                           f"source_text IN ({', '.join('?' * len(keys))})", tuple(keys))
    try:
        s.section("29 November's update, on a room as the house wrote it")
        conn.execute("UPDATE rooms SET active = 1, website_title = ?, website_label = ?, "
                     "bed_setup = ?, description = ? WHERE id = ?", (TITLE, OLD_LABEL, OLD_BEDS, OLD_DESC, room_id))
        conn.execute("DELETE FROM app_settings WHERE key IN (?, ?)", (FLAG_29, FLAG_09))
        conn.commit()
        s.check("it moves the line, the beds and the words: three fields",
                m.apply_room_marie_curie_2026_11_29(conn) == 3)
        row = conn.execute("SELECT * FROM rooms WHERE id = ?", (room_id,)).fetchone()
        s.check("the line is 29 November's", row["website_label"] == LABEL_29, detail=row["website_label"])
        s.check("the beds are two doubles", row["bed_setup"] == NEW_BEDS, detail=row["bed_setup"])
        s.check("the words say two double beds", row["description"] == NEW_DESC, detail=row["description"])
        s.check("and a second run changes nothing", m.apply_room_marie_curie_2026_11_29(conn) == 0)

        s.section("9 December's update: Queen out of the line, and nothing else")
        conn.execute("UPDATE rooms SET website_label = ?, max_occupancy = 3, max_adults = 2, max_children = 1, "
                     "price_per_night = 270 WHERE id = ?", (LABEL_29, room_id))
        conn.commit()
        _plant_stale_memory(conn)
        before = dict(conn.execute("SELECT * FROM rooms WHERE id = ?", (room_id,)).fetchone())
        s.check("it moves the line: one room", m.apply_room_marie_curie_line_2026_12_09(conn) == 1)
        after = dict(conn.execute("SELECT * FROM rooms WHERE id = ?", (room_id,)).fetchone())
        s.check("the line is The Twin Room (Ground Floor)", after["website_label"] == NEW_LABEL,
                detail=after["website_label"])
        moved = sorted(k for k in before if before[k] != after[k])
        s.check("and nothing else on the room moved: name, beds, words, price, occupancy",
                moved == ["website_label"], detail=", ".join(moved))
        s.check("it records that it has run",
                conn.execute("SELECT 1 FROM app_settings WHERE key = ?", (FLAG_09,)).fetchone() is not None)
        filed = {(r["lang"], r["source_text"]): r for r in conn.execute(
            "SELECT * FROM page_translations WHERE (lang, source_text) IN (VALUES "
            + ", ".join("(?, ?)" for _ in WANT_MEMORY) + ")",
            [x for k in WANT_MEMORY for x in k])}
        wrong = [f"{lang} {source[:40]!r}: {filed[(lang, source)]['translated'] if (lang, source) in filed else None!r}"
                 for (lang, source), said in WANT_MEMORY.items()
                 if (lang, source) not in filed or filed[(lang, source)]["translated"] != said]
        s.check("it writes the owner's French and Spanish over the stale ones in the memory",
                not wrong, detail="; ".join(wrong))
        s.check("as approved, which the translation job never overwrites",
                all(r["status"] == "approved" for r in filed.values()) and len(filed) == len(WANT_MEMORY),
                detail=str({k: r["status"] for k, r in filed.items()}))
        s.check("filed against the room's own page, which is nobody's in particular",
                all(r["seen_on"] == f"/book/{room_id}" and not m.address_is_a_guests_page(r["seen_on"])
                    for r in filed.values()),
                detail=str({k: r["seen_on"] for k, r in filed.items()}))
        m.purge_guest_page_translations(conn)
        s.check("so the purge of what was read off a guest's own page leaves them",
                conn.execute("SELECT COUNT(*) FROM page_translations WHERE status = 'approved' AND "
                             "(lang, source_text) IN (VALUES " + ", ".join("(?, ?)" for _ in WANT_MEMORY) + ")",
                             [x for k in WANT_MEMORY for x in k]).fetchone()[0] == len(WANT_MEMORY))
        conn.execute("UPDATE rooms SET website_label = ? WHERE id = ?", (LABEL_29, room_id))
        conn.commit()
        s.check("so a second run changes nothing, even with the old line back",
                m.apply_room_marie_curie_line_2026_12_09(conn) == 0
                and conn.execute("SELECT website_label FROM rooms WHERE id = ?",
                                 (room_id,)).fetchone()[0] == LABEL_29)

        s.section("An owner's own line is left as it is")
        for typed in ("A line the owner typed", NEW_LABEL):
            conn.execute("DELETE FROM app_settings WHERE key = ?", (FLAG_09,))
            conn.execute("UPDATE rooms SET website_label = ? WHERE id = ?", (typed, room_id))
            conn.commit()
            got = m.apply_room_marie_curie_line_2026_12_09(conn)
            line = conn.execute("SELECT website_label FROM rooms WHERE id = ?", (room_id,)).fetchone()[0]
            s.check(f"typed in Admin > Rooms ({typed!r}): nothing to move, and the line is still that",
                    got == 0 and line == typed, detail=f"{got} moved, line {line!r}")

        s.section("A fresh database, run in order, ends at the new line")
        conn.execute("DELETE FROM app_settings WHERE key IN (?, ?)", (FLAG_29, FLAG_09))
        conn.execute("UPDATE rooms SET website_label = ?, bed_setup = ?, description = ? WHERE id = ?",
                     (OLD_LABEL, OLD_BEDS, OLD_DESC, room_id))
        conn.commit()
        # And the memory as Railway may hold it, so the pages below are read
        # after the update has had to write over it, as it will at the deploy.
        _plant_stale_memory(conn)
        m.apply_room_marie_curie_2026_11_29(conn)
        m.apply_room_marie_curie_line_2026_12_09(conn)
        row = conn.execute("SELECT website_label, bed_setup, description FROM rooms WHERE id = ?",
                           (room_id,)).fetchone()
        s.check("the line with no Queen, and two double beds",
                (row["website_label"], row["bed_setup"], row["description"]) == (NEW_LABEL, NEW_BEDS, NEW_DESC),
                detail=str(tuple(row)))

        s.section("What a guest reads, in English, French and Spanish")
        m.translation_memory(force=True)
        for lang in ("en", "fr", "es"):
            # A client of its own per language: the language chosen is kept for
            # the visit, so a client that has read /es/ reads /book in Spanish.
            anon = m.app.test_client()
            p = PREFIX[lang]
            room_page = anon.get(f"{p}/book/{room_id}").get_data(as_text=True)
            s.check(f"{p or ''}/book/{room_id}: the line is {LINE[lang]}",
                    LINE[lang] in visible_text(room_page), detail=_queen_at(visible_text(room_page)))
            s.check(f"{p or ''}/book/{room_id}: Queen nowhere on the room's own page, title and tags included",
                    "queen" not in room_page.lower(), detail=_queen_at(room_page))
            stay = anon.get(f"{p}/book").get_data(as_text=True)
            card_at = stay.find(f'id="room-{room_id}"')
            card = visible_text(stay[card_at:stay.find("</article>", card_at)]) if card_at != -1 else ""
            s.check(f"{p or ''}/book: its card says {LINE[lang]}, and no Queen",
                    LINE[lang].lower() in card.lower() and "queen" not in card.lower(),
                    detail=_queen_at(card) or card[:200])
            table = stay[stay.find('class="g-rcmp"'):]
            table = table[:table.find("</table>")]
            row_at = table.find(f'book/{room_id}"')
            row_html = table[row_at:table.find("</tr>", row_at)] if row_at != -1 else ""
            s.check(f"{p or ''}/book: its row on the comparison table says {LINE[lang]}, and no Queen",
                    LINE[lang] in visible_text(row_html) and "queen" not in row_html.lower(),
                    detail=_queen_at(row_html) or visible_text(row_html)[:200])
            for path in (f"{p}/", f"{p}/book", f"{p}/book/{room_id}"):
                page = anon.get(path).get_data(as_text=True)
                said = [old for old in OLD_LINES if old.lower() in page.lower()]
                s.check(f"{path}: the old line is nowhere, in any language", not said, detail="; ".join(said))
            if lang == "en":
                home = visible_text(anon.get("/").get_data(as_text=True))
                s.check("/: the home page names it by the new line", NEW_LABEL in home)
        en_title = re.search(r"<title>(.*?)</title>",
                             m.app.test_client().get(f"/book/{room_id}").get_data(as_text=True), re.S)
        en_title = " ".join(en_title.group(1).split()) if en_title else ""
        s.check("/book/<id>: the title names it by the new line",
                en_title == f"Book {TITLE}, {NEW_LABEL} — Château de Gudanes", detail=en_title)
        es_title = re.search(r"<title>(.*?)</title>",
                             m.app.test_client().get(f"/es/book/{room_id}").get_data(as_text=True), re.S)
        es_title = " ".join(es_title.group(1).split()) if es_title else ""
        s.check("/es/book/<id>: and so does the Spanish, over the stale one in the memory",
                es_title == ES_TITLE, detail=es_title)
        with m.app.test_request_context("/"):
            letter = m.room_title_and_plain(NAME, conn)
        s.check("and a guest's letter names it by the new line", letter == f"{TITLE}, {NEW_LABEL}", detail=letter)
    finally:
        put_room()
        put_flags()
        put_memory()
        m.translation_memory(force=True)
        if made:
            conn.execute("DELETE FROM rooms WHERE id = ?", (made,))
            conn.commit()
        conn.close()
    return s


if __name__ == "__main__":
    print(run().report())
