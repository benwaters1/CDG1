"""The search box at the top of every staff page: "Search or jump to…".

It is the way round menus that do not yet list everything, so a page it cannot
find is a page nobody can find. Two faults, found by the owner on 15 October
2026 the day before launch:

  THE PHRASE, NOT THE WORDS. What was typed had to appear whole, so "photo
  mirror" and "add employee" found nothing: no entry holds those words side
  by side. People type two words far more often than a label.

  A NAME NOBODY USES. "mirror" did find the photo mirror, listed as
  "Photographs we do not own", which nobody looking for the photo mirror
  read as the answer.

And on 10 December 2026 the owner found it "doesn't seem to work": its own
three LIKEs against the search page's seventeen sources, no pages on the
search page, no accents folded, "booking" pages above the King Room, and a
click held past 150ms landing on nothing. The later sections hold each.
"""
import os
import re
from datetime import datetime, timedelta, timezone

from _harness import Suite, clients, db

import _harness

m = _harness.m
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAG = "ZZPALETTE"


def _urls(client, q):
    res = client.get("/api/palette", query_string={"q": q}).get_json()["results"]
    return {x["url"] for x in res}, [x["label"] for x in res]


def _stay(conn, name, ref):
    room = conn.execute("SELECT id FROM rooms WHERE active = 1 ORDER BY id LIMIT 1").fetchone()
    day = m.house_today() + timedelta(days=40)
    conn.execute(
        """INSERT INTO bookings (room_id, reference_code, manage_token, guest_name, guest_email,
               arrival_date, departure_date, party_size, status, total_price, created_at)
           VALUES (?, ?, ?, ?, 'zz@example.invalid', ?, ?, 2, 'confirmed', 100, ?)""",
        (room["id"], ref, ref + "tok", name, day.isoformat(),
         (day + timedelta(days=1)).isoformat(), datetime.now(timezone.utc).isoformat()))
    return conn.execute("SELECT id FROM bookings WHERE reference_code = ?", (ref,)).fetchone()["id"]


def _the_box_and_the_page_agree(s, oc, ec):
    """10 December 2026: the owner found the box "doesn't seem to work".

    Three faults, none of which errored. The box ran three LIKEs of its own
    (guests, stays, staff) while the page Enter leads to looked through
    seventeen kinds of record, so a room or a supplier was in one and not the
    other. That page did not know the pages, so "calendar" typed and entered
    quickly said nothing in the house mentioned it. And neither folded
    accents, so "fonte" never found Annabelle Fonté.
    """
    conn = db()
    conn.execute("DELETE FROM bookings WHERE reference_code LIKE ?", (TAG + "%",))
    try:
        accented = _stay(conn, f"Annabelle Fonté {TAG}", TAG + "1")
        # The tag last, so each search below can carry it and find ours only,
        # however many real Fontés and Elodies the copied database holds.
        plain = _stay(conn, f"Garnier Elodie {TAG}", TAG + "2")
        room = conn.execute("SELECT id, name FROM rooms WHERE active = 1 "
                            "ORDER BY id LIMIT 1").fetchone()
        conn.commit()
        with m.app.test_request_context("/"):
            accented_url = m.url_for("admin_booking", booking_id=accented)
            plain_url = m.url_for("admin_booking", booking_id=plain)
            calendar_url = m.url_for("ops_calendar")

        s.section("Accents and case fold away, both ways")
        for q, url, what in (("fonte " + TAG.lower(), accented_url, "Fonté typed without its accent"),
                             ("FONTÉ " + TAG, accented_url, "Fonté in capitals"),
                             ("élodie " + TAG.lower(), plain_url, "an Elodie typed with one")):
            urls, labels = _urls(oc, q)
            s.check(f"the box finds {what}", url in urls, detail=str(labels))
        with m.app.test_request_context("/"):      # its links are url_for's
            groups = m.search_house(conn, "fonte " + TAG.lower())
        stays = next((g for g in groups if g["key"] == "bookings"), None)
        s.check("and so does the search page",
                stays is not None and any(accented_url == h["href"] for h in stays["hits"]),
                detail=str(stays))
        s.check("search_fold drops accents and case and reads None as nothing",
                m.search_fold("Fonté ÉLODIE") == "fonte elodie" and m.search_fold(None) == "")

        s.section("The box finds what the search page finds")
        res = oc.get("/api/palette", query_string={"q": room["name"]}).get_json()
        kinds = {x["kind"] for x in res["results"]}
        s.check(f'a room by its name ("{room["name"]}")', "Room" in kinds,
                detail=f"{kinds} -- the box asked guests, stays and staff only")
        with m.app.test_request_context("/"):
            everything = m.url_for("search", q=room["name"])
        s.check("and gives the address of every match, for the box's last line",
                res.get("full_url") == everything, detail=str(res.get("full_url")))
        emp = ec.get("/api/palette", query_string={"q": "fonte"}).get_json()
        s.check("a member of staff is offered no guest's record",
                not any(x["kind"] != "Page" for x in emp["results"]) and not emp.get("full_url"),
                detail=str(emp))

        s.section("Whole words before letters inside a word")
        for args, want, what in (
                (("king", "The King Room"), 1, "a word of the name"),
                (("the k", "The King Room"), 0, "the start of the name"),
                (("king", "Date Change Test", "The King Suite · 10 – 12 May"), 2,
                 "a word of the line under it"),
                (("king", "Add a booking"), 3, "only inside a word"),
                (("fonte", "Annabelle Fonté"), 1, "a word, through its accent")):
            got = m.palette_score(*args)
            s.check(f'"{args[0]}" in "{args[1]}" ranks as {what}', got == want,
                    detail=f"scored {got}, wanted {want}")
        res = oc.get("/api/palette", query_string={"q": "king"}).get_json()["results"]
        order = [x.get("score") for x in res]
        s.check('"king" lists its best answers first, pages and records together',
                order == sorted(order),
                detail=f"{[(x['kind'], x['label'], x.get('score')) for x in res]} -- five pages "
                       "holding 'booking' sat above the King Room")

        s.section("The search page knows the pages")
        page = oc.get("/search", query_string={"q": "calendar"}).get_data(as_text=True)
        s.check('"calendar" entered on the search page offers the Calendar',
                f'href="{calendar_url}"' in page and "Nothing in the house mentions" not in page,
                detail="Enter before the box has answered comes here")
    finally:
        conn.execute("DELETE FROM bookings WHERE reference_code LIKE ?", (TAG + "%",))
        conn.commit()
        conn.close()


def _a_click_reaches_the_result(s):
    """The box closes 150ms after it loses focus, and pressing the mouse takes
    the focus. A click held longer than that let go over nothing."""
    with open(os.path.join(ROOT, "templates", "base.html"), encoding="utf-8") as fh:
        base = fh.read()
    s.section("A slow click still lands")
    s.check("pressing inside the list does not take the focus from the box",
            re.search(r"panel\.addEventListener\('mousedown',\s*function \(ev\) "
                      r"\{\s*ev\.preventDefault\(\);", base) is not None)


def _the_header(s, oc):
    s.section("The house's logo is on the header")
    page = oc.get("/").get_data(as_text=True)
    with m.app.test_request_context("/"):
        home = m.url_for("admin_home")
    brand = re.search(r'<a href="([^"]+)" class="brand"[^>]*>(.*?)</a>', page, re.S)
    s.check("the brand is a link to the staff front page",
            brand is not None and brand.group(1) == home, detail=brand and brand.group(1))
    s.check("carrying the logo and, for a phone, the crest",
            brand is not None and "brand-logo" in brand.group(2) and "brand-crest" in brand.group(2))
    with open(os.path.join(ROOT, "static", "style.css"), encoding="utf-8") as fh:
        css = fh.read()
    for name in ("logo-white.png", "crest-navy.png"):
        s.check(f"the stylesheet draws {name}, and the file is in the repo",
                f'url("email/{name}")' in css
                and os.path.exists(os.path.join(ROOT, "static", "email", name)),
                detail="a mask with nothing behind it draws an empty box, and reports nothing")
    conn = db()
    owner = conn.execute("SELECT name, role FROM users WHERE role = 'owner' LIMIT 1").fetchone()
    conn.close()
    if owner and (owner["name"] or "").strip().lower() == "owner":
        s.check('an account called "Owner" is not labelled OWNER again',
                "role-badge" not in page.split('class="topbar-account"')[0])


def run():
    s = Suite("Search or jump to")
    oc, ec, _owner, _emp = clients()
    with m.app.test_request_context("/"):
        mirror = m.url_for("admin_photo_mirror")
        add_person = m.url_for("new_employee")

    s.section("Every word typed, not the phrase")
    for q in ("mirror", "photo mirror", "mirror photo", "Photo Mirror"):
        urls, labels = _urls(oc, q)
        s.check(f'"{q}" finds the photo mirror', mirror in urls, detail=str(labels))
    urls, labels = _urls(oc, "mirror zebra")
    s.check("but every word has to be there, not any one of them",
            mirror not in urls,
            detail=f"{labels} — matching any word would bury the answer under "
                   "everything that shares one")

    s.section("Under a name somebody would recognise")
    _urls_, labels = _urls(oc, "mirror")
    s.check("it is listed as the photo mirror",
            any(l.lower().startswith("photo mirror") for l in labels),
            detail=str(labels))

    s.section("Adding somebody to the team")
    for q in ("add employee", "team member", "new staff", "invite"):
        urls, labels = _urls(oc, q)
        s.check(f'"{q}" finds Add a team member', add_person in urls,
                detail=str(labels))
    urls, labels = _urls(ec, "add employee")
    s.check("and a member of staff, who cannot open it, is not offered it",
            add_person not in urls,
            detail=f"{labels} — offering a page that refuses them is worse "
                   "than not offering it")

    s.section("Every page it offers is a page")
    dead = []
    with m.app.test_request_context("/"):
        for label, endpoint, _kw in m.PALETTE_PAGES:
            try:
                m.url_for(endpoint)
            except Exception:
                dead.append(f"{label} ({endpoint})")
    s.check("each entry names a page that exists", not dead,
            detail=f"{dead} — a renamed page drops out of the search silently, "
                   "because the lookup is wrapped to keep the box working")

    _the_box_and_the_page_agree(s, oc, ec)
    _a_click_reaches_the_result(s)
    _the_header(s, oc)
    return s


if __name__ == "__main__":
    print(run().report())
