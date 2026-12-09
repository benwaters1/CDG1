"""The police register, checked and signed by the guest on the house's phone
(owner, 28 November 2026: "fix this so on arrival i can give them my phone
and they just check their details and sign").

The owner home said "The police register has gaps -- 6 guests who arrived
with no line on it", and the only way to close one was to type the fiche in
on the register page and then open each fiche in turn for a signature, on a
staff page with the owner's name, the bell and Log out across the top.

Now one page per stay, handed over at the door:

  - NOTHING ON IT BUT THE FORM. No staff header, no site menu; every box with
    autocomplete off, because it is the OWNER's phone and a browser offering
    "your" name and address would show the owner's to the guest.
  - WHAT THE HOUSE KNOWS, FILLED IN: the lead guest's name, home, mobile and
    email from the booking, a nationality suggested from their country, an
    atelier's party by name.
  - THE SAME RULES AS THE ONLINE CHECK-IN, read by the same function: a
    foreign guest's fiche has every field the law lists and a signature; a
    French guest's line is a name and a nationality and nothing more.
  - A FICHE TYPED AT THE DOOR AND NOT SIGNED is on the page to check, correct
    and sign -- the same row, not a second one.
  - A PAGE OPENED BEFORE SOMEBODY ELSE CHANGED THE REGISTER is refused rather
    than written over what they did.
  - THEN "PLEASE HAND THE PHONE BACK", with the passport-seen buttons for the
    house, and a room stay on its arrival day is checked in.

And where it is offered: the front desk's arrivals, the booking page, the
Booking.com stay page and the register's own waiting list.
"""
import re
from datetime import datetime, timedelta, timezone

from _harness import Suite, clients, db, flashes, house_today
import _harness

m = _harness.m
TAG = "ZZDSK"
OTA = "66077"          # Booking.com reservation numbers made here


def _cleanup(conn):
    refs = "(SELECT id FROM bookings WHERE reference_code LIKE ?)"
    conn.execute(f"DELETE FROM police_register WHERE booking_id IN {refs}", (TAG + "%",))
    conn.execute("DELETE FROM bookings WHERE reference_code LIKE ?", (TAG + "%",))
    otas = f"(SELECT id FROM ota_reservations WHERE reservation_number LIKE '{OTA}%')"
    conn.execute(f"DELETE FROM channel_police_register WHERE ota_reservation_id IN {otas}")
    conn.execute(f"DELETE FROM ota_reservations WHERE reservation_number LIKE '{OTA}%'")
    places = "(SELECT id FROM workshop_bookings WHERE reference_code LIKE ?)"
    conn.execute(f"DELETE FROM workshop_police_register WHERE workshop_booking_id IN {places}",
                 (TAG + "%",))
    conn.execute(f"DELETE FROM workshop_booking_guests WHERE workshop_booking_id IN {places}",
                 (TAG + "%",))
    conn.execute("DELETE FROM workshop_bookings WHERE reference_code LIKE ?", (TAG + "%",))
    conn.execute("DELETE FROM workshop_sessions WHERE workshop_id IN "
                 "(SELECT id FROM workshops WHERE title LIKE ?)", (TAG + "%",))
    conn.execute("DELETE FROM workshops WHERE title LIKE ?", (TAG + "%",))
    conn.execute("DELETE FROM audit_log WHERE target LIKE ? OR target LIKE ?",
                 (TAG + "%", OTA + "%"))
    conn.commit()


def _room(conn):
    return conn.execute("SELECT id FROM rooms WHERE active = 1 AND one_off = 0 "
                        "ORDER BY id LIMIT 1").fetchone()["id"]


def _stay(conn, ref, arrive_in=0, nights=2, party=2, name="Ada Lovelace",
          country="United Kingdom", **more):
    """A confirmed room stay, written straight in."""
    arrive = house_today() + timedelta(days=arrive_in)
    cols = {"room_id": _room(conn), "reference_code": TAG + ref,
            "manage_token": (TAG + "tok" + ref).lower(), "guest_name": name,
            "guest_email": f"{TAG.lower()}.{ref.lower()}@example.invalid",
            "guest_phone": "+44 7700 900123", "arrival_date": arrive.isoformat(),
            "departure_date": (arrive + timedelta(days=nights)).isoformat(),
            "party_size": party, "status": "confirmed", "total_price": 300,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "guest_address": "1 Mill Lane", "guest_city": "York", "guest_postcode": "YO1 7HH",
            "guest_country": country}
    cols.update(more)
    conn.execute(f"INSERT INTO bookings ({', '.join(cols)}) VALUES "
                 f"({', '.join('?' * len(cols))})", tuple(cols.values()))
    conn.commit()
    return conn.execute("SELECT * FROM bookings WHERE reference_code = ?",
                        (TAG + ref,)).fetchone()


def _ota(conn, n, guests=1, name="Lena Fischer"):
    """A confirmed Booking.com stay arriving today."""
    now = datetime.now(timezone.utc).isoformat()
    arrive = house_today()
    room = conn.execute("SELECT id, name FROM rooms WHERE active = 1 AND one_off = 0 "
                        "ORDER BY id DESC LIMIT 1").fetchone()
    cur = conn.execute(
        """INSERT INTO ota_reservations (channel, reservation_number, status, guest_name,
               arrival_date, departure_date, room_label, room_id, guests, amount, currency,
               first_seen_at, updated_at, guest_email, guest_country)
           VALUES ('booking.com', ?, 'confirmed', ?, ?, ?, ?, ?, ?, 320, 'EUR', ?, ?, ?, 'Germany')""",
        (OTA + n, name, arrive.isoformat(), (arrive + timedelta(days=2)).isoformat(),
         room["name"], room["id"], guests, now, now, f"zzdsk{n}@guest.booking.com"))
    conn.commit()
    return cur.lastrowid


def _place(conn, ref, names, party=2):
    """An atelier place on a sitting starting today."""
    now = datetime.now(timezone.utc).isoformat()
    wid_ = conn.execute("INSERT INTO workshops (title, active, created_at) VALUES (?, 1, ?)",
                        (f"{TAG} atelier {ref}", now)).lastrowid
    start = house_today()
    sid = conn.execute(
        """INSERT INTO workshop_sessions (workshop_id, start_date, end_date, capacity,
               created_at) VALUES (?, ?, ?, 8, ?)""",
        (wid_, start.isoformat(), (start + timedelta(days=4)).isoformat(), now)).lastrowid
    wid = conn.execute(
        """INSERT INTO workshop_bookings (session_id, reference_code, manage_token,
               guest_name, guest_email, party_size, status, created_at, guest_country)
           VALUES (?, ?, ?, ?, ?, ?, 'confirmed', ?, 'Netherlands')""",
        (sid, TAG + ref, (TAG + "wtok" + ref).lower(), names[0],
         f"{TAG.lower()}.w{ref.lower()}@example.invalid", party, now)).lastrowid
    for i, name in enumerate(names):
        conn.execute("""INSERT INTO workshop_booking_guests (workshop_booking_id, guest_name,
                        is_lead, created_at) VALUES (?, ?, ?, ?)""", (wid, name, int(i == 0), now))
    conn.commit()
    return wid


# A real PNG, one pixel, as the signature box posts it.
PNG = ("data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4"
       "2mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")


def _person(n, **fields):
    return {f"p{n}_{k}": v for k, v in fields.items()}


def _foreign(n, first, surname, nationality="British", **more):
    fields = dict(first_names=first, surname=surname, nationality=nationality,
                  born_on="1984-06-11", born_at="Leeds", home="1 Mill Lane, YO1 7HH York",
                  phone="+44 7700 900123", email="ada@example.invalid",
                  signed_name=f"{first} {surname}")
    fields.update(more)
    return _person(n, **fields)


def _seen(body):
    found = re.search(r'name="seen" value="([^"]*)"', body)
    return found.group(1) if found else None


def _fiches(conn, table, column, stay_id):
    return conn.execute(f"SELECT * FROM {table} WHERE {column} = ? ORDER BY id",
                        (stay_id,)).fetchall()


def run():
    s = Suite("The register, signed on the house's phone")
    conn = db()
    _cleanup(conn)
    try:
        _checks(s, conn)
    finally:
        _cleanup(conn)
        conn.close()
    return s


def _checks(s, conn):
    oc, ec, owner, _emp = clients()

    # ------------------------------------------------------------------
    s.section("Where it is offered, before anybody has signed")
    stay = _stay(conn, "ROOM")
    url = f"/admin/register/check-in/booking/{stay['id']}"
    desk = oc.get("/admin/desk").get_data(as_text=True)
    s.check("the front desk's arrival row hands them the phone",
            url in desk and "Register: hand them the phone" in desk)
    bpage = oc.get(f"/admin/bookings/{stay['id']}").get_data(as_text=True)
    s.check("the booking page says who is still to go on the register, and offers it",
            "Guest register" in bpage and "2 still to go on it" in bpage and url in bpage)
    reg = oc.get("/admin/register").get_data(as_text=True)
    s.check("and so does the register's own list of stays waiting", url in reg
            and "Hand them your phone" in reg)
    s.check("with typing a fiche in yourself still there underneath",
            f"/admin/bookings/{stay['id']}/register" in reg and "Or type a fiche in yourself" in reg)
    later = _stay(conn, "LATER", arrive_in=9)
    lpage = oc.get(f"/admin/bookings/{later['id']}").get_data(as_text=True)
    s.check("a stay that has not begun has no register line yet", "Guest register" not in lpage)

    # ------------------------------------------------------------------
    s.section("The page the guest is handed")
    r = oc.get(url)
    body = r.get_data(as_text=True)
    s.check("it opens", r.status_code == 200, detail=str(r.status_code))
    s.check("with no staff header -- no Log out, no owner's name, no menus",
            "Log out" not in body and (owner["name"] not in body)
            and "/admin/desk" not in body.split("dk-forhouse")[0],
            detail="the guest is holding the owner's phone")
    s.check("never indexed", 'name="robots" content="noindex' in body)
    tags = re.findall(r"<input\b[^>]*>", body)
    typed = [t for t in tags if 'type="hidden"' not in t and 'type="checkbox"' not in t]
    s.check("every box it draws has autocomplete off -- the browser's own details are the owner's",
            typed and all('autocomplete="off"' in t for t in typed),
            detail=str([t for t in typed if 'autocomplete="off"' not in t][:2]))
    s.check("one block for each of the party", body.count('<section class="dk-person"') == 2)
    s.check("the lead guest's name, home, mobile and email filled in from the booking",
            'value="Ada"' in body and 'value="Lovelace"' in body and "1 Mill Lane" in body
            and 'value="+44 7700 900123"' in body
            and f'value="{TAG.lower()}.room@example.invalid"' in body)
    s.check("and the nationality suggested from where they live", 'value="British"' in body)
    s.check("a box to sign in, for each", body.count("data-sigpad") == 2)
    s.check("asked how many are under 15", 'name="children_under_15"' in body)
    s.check("the house's half is folded away while the guest has it",
            '<details class="dk-forhouse">' in body)
    s.check("staff without the register's area are turned away",
            ec.get(url).status_code != 200)
    s.check("a register that is not one is a 404",
            oc.get(f"/admin/register/check-in/nope/{stay['id']}").status_code == 404)
    s.check("and a stay that is not there is a 404",
            oc.get("/admin/register/check-in/booking/999999999").status_code == 404)

    # ------------------------------------------------------------------
    s.section("What it refuses")
    seen = _seen(body)
    no_sig = dict(_foreign(1, "Ada", "Lovelace", signed_name=""),
                  **_person(2, first_names="Jean", surname="Martin", nationality="French"),
                  seen=seen, agree="on")
    r = oc.post(url, data=no_sig)
    s.check("a foreign guest who has not signed: refused, naming them",
            any("Ada Lovelace" in f and "signed" in f for f in flashes(r)), detail=str(flashes(r)))
    s.check("with what they typed still in the boxes", 'value="Leeds"' in r.get_data(as_text=True))
    s.check("and nothing written", not _fiches(conn, "police_register", "booking_id", stay["id"]))
    r = oc.post(url, data=dict(_foreign(1, "Ada", "Lovelace", born_on=""),
                               **_person(2, first_names="Jean", surname="Martin",
                                         nationality="French"), seen=seen, agree="on"))
    s.check("no date of birth: refused, as the online check-in refuses it",
            any("date of birth" in f for f in flashes(r)), detail=str(flashes(r)))
    r = oc.post(url, data=dict(_foreign(1, "Ada", "Lovelace"),
                               **_person(2, first_names="Jean", surname="Martin",
                                         nationality="French"), seen=seen))
    s.check("without the tick to say the details are right: refused",
            any("tick" in f for f in flashes(r)), detail=str(flashes(r)))
    r = oc.post(url, data=dict(_foreign(1, "Ada", "Lovelace"), children_under_15="5",
                               seen=seen, agree="on"))
    s.check("more children than leaves an adult: refused",
            any("children" in f for f in flashes(r)), detail=str(flashes(r)))
    s.check("still nothing written", not _fiches(conn, "police_register", "booking_id", stay["id"]))

    # ------------------------------------------------------------------
    s.section("Checked, signed and handed back")
    r = oc.post(url, data=dict(
        _foreign(1, "Ada", "Lovelace", signature=PNG, signed_name=""),
        # A French guest whose block carries birth details anyway -- left by
        # the browser, or typed. None of it is the house's to keep.
        **_person(2, first_names="Jean", surname="Martin", nationality="Française",
                  born_on="1980-01-01", born_at="Lyon", home="2 rue X, Lyon",
                  phone="+33 6 00 00 00 00", email="jean@example.invalid"),
        seen=seen, agree="on"))
    s.check("it goes to the page that asks for the phone back",
            r.status_code == 302 and r.headers.get("Location", "").endswith(url + "?done=1"),
            detail=f"{r.status_code} {r.headers.get('Location')} {flashes(r)}")
    fiches = _fiches(conn, "police_register", "booking_id", stay["id"])
    s.check("a line on the register for each of them", len(fiches) == 2, detail=str(len(fiches)))
    ada = next((f for f in fiches if f["surname"] == "Lovelace"), None)
    s.check("the foreign guest's fiche has every field R. 814-2 lists",
            ada and ada["born_on"] == "1984-06-11" and ada["born_at"] == "Leeds"
            and ada["nationality"] == "British" and "York" in (ada["home_address"] or "")
            and ada["phone"] == "+44 7700 900123" and ada["email"] == "ada@example.invalid",
            detail=str(dict(ada) if ada else None))
    s.check("signed in the box, then and there",
            ada and ada["signature"] == PNG and ada["signature_kind"] == "drawn"
            and bool(ada["signed_at"]))
    s.check("recorded under whoever handed the phone over",
            ada and ada["recorded_by_user_id"] == owner["id"])
    jean = next((f for f in fiches if f["surname"] == "Martin"), None)
    s.check("the French guest's line is a name and a nationality, nothing more",
            jean and not any(jean[k] for k in ("born_on", "born_at", "home_address",
                                                "phone", "email", "signature")),
            detail=str(dict(jean) if jean else None))
    row = conn.execute("SELECT checked_in_at FROM bookings WHERE id = ?", (stay["id"],)).fetchone()
    s.check("on their arrival day, the stay is checked in", bool(row["checked_in_at"]))
    audit = conn.execute("SELECT * FROM audit_log WHERE action = 'desk_checkin_done' "
                         "AND target = ?", (stay["reference_code"],)).fetchone()
    s.check("on the audit record, without the guests' names",
            audit and "Lovelace" not in ((audit["details"] or "") + (audit["target"] or "")))
    back = oc.get(url + "?done=1").get_data(as_text=True)
    s.check("the page thanks them and asks for the phone back",
            "Please hand the phone back" in back and 'name="seen"' not in back)
    s.check("with a Passport seen button for the foreign guest only",
            back.count("Passport seen</button>") == 1
            and f"/admin/register/booking/{ada['id']}/passport-seen" in back)
    r = oc.post(f"/admin/register/booking/{ada['id']}/passport-seen", data={"back": url})
    s.check("pressed, it comes back to this page", r.headers.get("Location", "").endswith(url),
            detail=str(r.headers.get("Location")))
    s.check("having noted it", bool(conn.execute(
        "SELECT id_checked_at FROM police_register WHERE id = ?", (ada["id"],)).fetchone()[0]))
    again = oc.get(url).get_data(as_text=True)
    s.check("opened again it says everyone is on it, the house's half open",
            "All signed" in again and '<details class="dk-forhouse" open>' in again)
    r = oc.post(url, data=dict(_foreign(1, "Ada", "Twice"), seen=seen, agree="on"))
    s.check("sent again, it writes nothing more",
            len(_fiches(conn, "police_register", "booking_id", stay["id"])) == 2)
    with m.app.test_request_context():
        gone = all(x["booking"]["id"] != stay["id"] for x in m.stays_missing_fiches(conn)
                   if not x.get("channel") and x.get("kind") != "workshop")
    s.check("and the stay is off the owner home's list of gaps", gone)
    s.check("the booking page says the register is complete",
            "complete" in oc.get(f"/admin/bookings/{stay['id']}").get_data(as_text=True)
            .split("Guest register", 1)[-1][:400])
    s.check("and the front desk says so",
            "on the register" in oc.get("/admin/desk").get_data(as_text=True))

    # ------------------------------------------------------------------
    s.section("A fiche typed at the door, checked and signed")
    door = _stay(conn, "DOOR", party=1, name="Mary Shelley")
    durl = f"/admin/register/check-in/booking/{door['id']}"
    stale = _seen(oc.get(durl).get_data(as_text=True))
    oc.post(f"/admin/bookings/{door['id']}/register", data={
        "surname": "Shelley", "first_names": "Mary", "nationality": "British",
        "born_on": "1797-08-30", "born_at": "Londn", "home_address": "1 Mill Lane, York"})
    typed_in = _fiches(conn, "police_register", "booking_id", door["id"])
    reg = oc.get("/admin/register").get_data(as_text=True)
    s.check("the register's unsigned line hands them the phone, for its stay", durl in reg)
    r = oc.post(durl, data=dict(_foreign(1, "Mary", "Shelley"), seen=stale, agree="on"),
                follow_redirects=True)
    s.check("a page opened before the desk typed it is refused, saying why",
            any("changed while the page was open" in f for f in flashes(r)),
            detail=str(flashes(r)))
    after = _fiches(conn, "police_register", "booking_id", door["id"])
    s.check("and neither doubles nor signs it",
            len(after) == 1 and not after[0]["signed_at"])
    dbody = oc.get(durl).get_data(as_text=True)
    s.check("opened now, the typed fiche is there to check",
            "Written in at the house" in dbody and 'value="Londn"' in dbody
            and 'value="1797-08-30"' in dbody)
    s.check("and nobody else is asked for", dbody.count('<section class="dk-person"') == 1
            and 'name="children_under_15"' not in dbody)
    r = oc.post(durl, data=dict(_foreign(1, "Mary", "Shelley", born_on="1797-08-30",
                                         born_at="London"),
                                seen=_seen(dbody), agree="on"))
    after = _fiches(conn, "police_register", "booking_id", door["id"])
    s.check("signed, it is the same line, corrected",
            len(after) == 1 and after[0]["id"] == typed_in[0]["id"]
            and after[0]["born_at"] == "London" and after[0]["signature_kind"] == "typed"
            and bool(after[0]["signed_at"]), detail=str([dict(x) for x in after]))
    s.check("still under the name of whoever typed it",
            after[0]["recorded_by_user_id"] == typed_in[0]["recorded_by_user_id"])

    # ------------------------------------------------------------------
    s.section("A family, with a child under 15")
    fam = _stay(conn, "FAM", party=3, name="Ines Garcia", country="Spain")
    furl = f"/admin/register/check-in/booking/{fam['id']}"
    fbody = oc.get(furl).get_data(as_text=True)
    s.check("three blocks drawn, the script hides the child's",
            fbody.count('<section class="dk-person"') == 3 and 'data-new="3"' in fbody)
    r = oc.post(furl, data=dict(
        _foreign(1, "Ines", "Garcia", nationality="Spanish"),
        **_person(2, first_names="Luc", surname="Garcia", nationality="French"),
        children_under_15="1", seen=_seen(fbody), agree="on"))
    ff = _fiches(conn, "police_register", "booking_id", fam["id"])
    s.check("two lines, the child on the foreign adult's fiche",
            len(ff) == 2 and [f["children_under_15"] for f in ff if f["surname"] == "Garcia"
                              and f["nationality"] == "Spanish"] == [1],
            detail=f"{[dict(x) for x in ff]} {flashes(r)}")
    with m.app.test_request_context():
        state = m.police_register_needed(conn, fam["id"])
    s.check("and the party of three is accounted for", state["outstanding"] == 0,
            detail=f"{state['recorded']} of {state['party']}")

    # ------------------------------------------------------------------
    s.section("A Booking.com stay")
    oid = _ota(conn, "01")
    ourl = f"/admin/register/check-in/channel/{oid}"
    cs = oc.get(f"/admin/channel-stays/{oid}").get_data(as_text=True)
    s.check("its page offers the phone", ourl in cs)
    s.check("and so does the front desk", ourl in oc.get("/admin/desk").get_data(as_text=True))
    obody = oc.get(ourl).get_data(as_text=True)
    s.check("its guest's name and email filled in, the nationality from Booking.com's country",
            'value="Lena"' in obody and 'value="Fischer"' in obody
            and 'value="German"' in obody and "zzdsk01@guest.booking.com" in obody)
    oc.post(ourl, data=dict(_foreign(1, "Lena", "Fischer", nationality="German"),
                            seen=_seen(obody), agree="on"))
    of = _fiches(conn, "channel_police_register", "ota_reservation_id", oid)
    s.check("its fiche goes to Booking.com's register, signed",
            len(of) == 1 and bool(of[0]["signed_at"]) and of[0]["nationality"] == "German")

    # ------------------------------------------------------------------
    s.section("An atelier place")
    wid = _place(conn, "ATL", ["Anouk Visser", "Bram Jansen"])
    wurl = f"/admin/register/check-in/workshop/{wid}"
    wbody = oc.get(wurl).get_data(as_text=True)
    s.check("both of the party by name", 'value="Anouk"' in wbody and 'value="Visser"' in wbody
            and 'value="Bram"' in wbody and 'value="Jansen"' in wbody)
    s.check("and nobody asked about children: ateliers are for adults",
            'name="children_under_15"' not in wbody)
    oc.post(wurl, data=dict(_foreign(1, "Anouk", "Visser", nationality="Dutch"),
                            **_foreign(2, "Bram", "Jansen", nationality="Dutch"),
                            seen=_seen(wbody), agree="on"))
    wf = _fiches(conn, "workshop_police_register", "workshop_booking_id", wid)
    s.check("two fiches on the ateliers' register, each signed by its own guest",
            len(wf) == 2 and all(f["signed_at"] for f in wf)
            and {f["signature"] for f in wf} == {"Anouk Visser", "Bram Jansen"})

    # ------------------------------------------------------------------
    s.section("A stay that is not confirmed")
    off = _stay(conn, "OFF", status="cancelled")
    obody = oc.get(f"/admin/register/check-in/booking/{off['id']}").get_data(as_text=True)
    s.check("says there is nothing to sign, and offers no form",
            "Nothing to sign" in obody and 'name="seen"' not in obody)
    oc.post(f"/admin/register/check-in/booking/{off['id']}",
            data=dict(_foreign(1, "Ada", "Lovelace"), seen="", agree="on"))
    s.check("and writes nothing when sent one anyway",
            not _fiches(conn, "police_register", "booking_id", off["id"]))


if __name__ == "__main__":
    print(run().report())
