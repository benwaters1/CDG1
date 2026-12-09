"""La Chambre Marie Curie: two double beds, and "The Queen Twin Room (Ground Floor)" under its title (29 Nov 2026).

The owner, with screenshots of Stay's comparison table and the room's card:
"it should say queen twin ground floor", "its also 2 doubles", "the ground
floor is 2 doubles". The room (named The Twin Room (Ground Floor), the key
Booking.com and the rates use) was seeded on 17 October as a queen bed and a
double, and the line under its title given on 24 November said "The Queen Room
(ground floor)".

Its beds, its line and its stock words are in the database, which is live on
Railway, so a once-only update (apply_room_marie_curie_2026_11_29) moves each
field where it still holds exactly what the house wrote, and leaves anything
the owner has typed since. Held here:

  - the update moves all three fields, once, and leaves an owner's edit alone;
  - a fresh database is seeded with the two doubles already;
  - Stay (its table and its card), the home page and the room's own page say
    two double beds and the new line, and nothing says a queen and a double;
  - a guest's letter names the room by the new line.
"""
import re

from _harness import Suite, db, keep_rows, visible_text
import _harness

m = _harness.m
NAME = "The Twin Room (Ground Floor)"
FLAG = "room_marie_curie_2026_11_29"
OLD_LABEL, NEW_LABEL = m.ROOM_MARIE_CURIE_2026_11_29["website_label"]
OLD_BEDS, NEW_BEDS = m.ROOM_MARIE_CURIE_2026_11_29["bed_setup"]
OLD_DESC, NEW_DESC = m.ROOM_MARIE_CURIE_2026_11_29["description"]


def run():
    s = Suite("La Chambre Marie Curie: two double beds, and its line (29 Nov 2026)")
    conn = db()
    s.section("What the owner gave")
    s.check("the line under the title is the owner's words", NEW_LABEL == "The Queen Twin Room (Ground Floor)")
    s.check("the beds are two doubles", NEW_BEDS == "Two double beds")
    s.check("a fresh database is seeded with them: its beds and words",
            any(r["name"] == NAME and r["bed_setup"] == NEW_BEDS and r["description"] == NEW_DESC
                for r in m.DEFAULT_ROOMS))
    s.check("and the line-up's words for it are the same sentence", m.ROOM_LINEUP_WORDS.get(NAME) == NEW_DESC)

    made = None
    room = conn.execute("SELECT id FROM rooms WHERE name = ?", (NAME,)).fetchone()
    if not room:
        made = conn.execute(
            "INSERT INTO rooms (name, website_title, description, max_occupancy, max_adults, max_children, "
            "price_per_night, active, sort_order, bed_setup, bathroom, outlook, export_token) "
            "VALUES (?, 'La Chambre Marie Curie', ?, 3, 2, 1, 270, 1, 99, ?, 'private', 'mountain', "
            "'zz-marie-curie-29-nov')", (NAME, OLD_DESC, OLD_BEDS)).lastrowid
        conn.commit()
    room_id = made or room["id"]
    put_room = keep_rows(conn, "rooms", "id = ?", (room_id,))
    put_flag = keep_rows(conn, "app_settings", "key = ?", (FLAG,))
    try:
        s.section("The once-only update, on a room as the house wrote it")
        conn.execute("UPDATE rooms SET active = 1, website_title = 'La Chambre Marie Curie', website_label = ?, "
                     "bed_setup = ?, description = ? WHERE id = ?", (OLD_LABEL, OLD_BEDS, OLD_DESC, room_id))
        conn.execute("DELETE FROM app_settings WHERE key = ?", (FLAG,))
        conn.commit()
        s.check("it moves the line, the beds and the words: three fields",
                m.apply_room_marie_curie_2026_11_29(conn) == 3)
        row = conn.execute("SELECT * FROM rooms WHERE id = ?", (room_id,)).fetchone()
        s.check("the line is The Queen Twin Room (Ground Floor)", row["website_label"] == NEW_LABEL,
                detail=row["website_label"])
        s.check("the beds are two doubles", row["bed_setup"] == NEW_BEDS, detail=row["bed_setup"])
        s.check("the words say two double beds", row["description"] == NEW_DESC, detail=row["description"])
        s.check("the room keeps its name, the key Booking.com and the rates use", row["name"] == NAME)
        s.check("and it records that it has run",
                conn.execute("SELECT 1 FROM app_settings WHERE key = ?", (FLAG,)).fetchone() is not None)
        s.check("so a second run changes nothing", m.apply_room_marie_curie_2026_11_29(conn) == 0)

        s.section("An owner's own edit is left as it is")
        conn.execute("DELETE FROM app_settings WHERE key = ?", (FLAG,))
        conn.execute("UPDATE rooms SET website_label = 'A line the owner typed', bed_setup = 'King bed', "
                     "description = 'Words the owner typed.' WHERE id = ?", (room_id,))
        conn.commit()
        s.check("nothing typed in Admin > Rooms is overwritten", m.apply_room_marie_curie_2026_11_29(conn) == 0)
        row = conn.execute("SELECT website_label, bed_setup, description FROM rooms WHERE id = ?",
                           (room_id,)).fetchone()
        s.check("the line, the beds and the words are still the owner's",
                (row["website_label"], row["bed_setup"], row["description"])
                == ("A line the owner typed", "King bed", "Words the owner typed."), detail=str(tuple(row)))

        s.section("What a guest reads")
        conn.execute("UPDATE rooms SET website_label = ?, bed_setup = ?, description = ? WHERE id = ?",
                     (NEW_LABEL, NEW_BEDS, NEW_DESC, room_id))
        conn.commit()
        anon = m.app.test_client()
        stay = anon.get("/book").get_data(as_text=True)
        table = stay[stay.find('class="g-rcmp"'):]
        table = table[:table.find("</table>")]
        row_at = table.find(f'href="/book/{room_id}"')
        row_html = table[row_at:table.find("</tr>", row_at)] if row_at != -1 else ""
        s.check("Stay's comparison table: its row says The Queen Twin Room (Ground Floor)",
                NEW_LABEL in visible_text(row_html), detail=visible_text(row_html)[:160])
        s.check("and two double beds", NEW_BEDS in visible_text(row_html), detail=visible_text(row_html)[:160])
        card_at = stay.find(f'id="room-{room_id}"')
        card = visible_text(stay[card_at:stay.find("</article>", card_at)]) if card_at != -1 else ""
        s.check("Stay's card: the line and two double beds",
                NEW_LABEL.upper() in card.upper() and "two double beds" in card.lower(), detail=card[:240])
        for path in ("/", "/book", f"/book/{room_id}"):
            text = visible_text(anon.get(path).get_data(as_text=True)).lower()
            s.check(f"{path}: nothing says a queen and a double",
                    "queen bed and a double" not in text and "queen bed and double bed" not in text
                    and "the queen room (ground floor)" not in text,
                    detail=re.search(r".{0,60}queen.{0,60}", text).group(0) if "queen bed" in text else "")
        page = anon.get(f"/book/{room_id}").get_data(as_text=True)
        s.check("its own page's title names it by the new line",
                f"La Chambre Marie Curie, {NEW_LABEL}" in page)
        with m.app.test_request_context("/"):
            letter = m.room_title_and_plain(NAME, conn)
        s.check("and a guest's letter does too", letter == f"La Chambre Marie Curie, {NEW_LABEL}", detail=letter)
    finally:
        put_room()
        put_flag()
        if made:
            conn.execute("DELETE FROM rooms WHERE id = ?", (made,))
            conn.commit()
        conn.close()
    return s


if __name__ == "__main__":
    print(run().report())
