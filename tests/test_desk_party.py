"""Several rooms for one party, from the desk, with one payment (16 Dec 2026).

The owner, asked whether staff should book several rooms for one party with
one pay link: "Yes, build it". Guests could already book a party's rooms
together online, on one form with one card payment (test_party_rooms). At the
desk the same family was still a room at a time: "Reserve it for them" held
one room and sent one link, so a family of six agreed by email got two or
three letters, two or three forms and two or three card payments.

WHAT THIS PINS.
  - Add a booking takes several rooms: the tiles tick, a room too small for the
    whole party can still be ticked, and a party no one room takes is shown
    the ways the free rooms do, the lowest price first, on the page and as the
    dates and the party change.
  - A party is checked whole before anything is written: every room needs an
    adult, every room is held to its own limits, another room is booked on its
    own, a reservation needs an address. A refusal leaves nothing behind.
  - Reserved: a booking per room, each at its own agreed price, tied as one
    party, off sale and held to the same time; ONE letter with ONE link,
    whichever room it is asked again from.
  - The link is one form for every room: who sleeps where, held to each room's
    limits, and the guest's details once; the taxe de sejour stamped on each
    room for its own party; then one payment.
  - ONE Checkout Session for every room still owing, its lines adding up; the
    payment, recorded twice (the success page and the webhook), puts each
    room's share on its own bill, confirms both rooms, sends ONE receipt, and
    a restart that cut it off is finished by the next call; a refund of one
    room goes back for that room's share and no more.
  - Booked with a payment link: both confirmed and tied, the cash taken at the
    desk put on the rooms in order, and every confirmation's Pay button pays
    for all the rooms at once, as the booking page offers too.
  - A hold that runs out gives every room back, without a "declined" letter.
"""
import re
from datetime import datetime, timedelta, timezone

from _harness import BOOKING_DETAILS, Suite, clients, db, flashes, house_today
import _harness

m = _harness.m
MAIL = "zzdeskp."


def _cleanup(conn):
    ids = f"(SELECT id FROM bookings WHERE guest_email LIKE '{MAIL}%')"
    parties = [r[0] for r in conn.execute(
        f"SELECT DISTINCT party_id FROM bookings WHERE id IN {ids} AND party_id IS NOT NULL")]
    for table in ("booking_payments", "booking_extras", "tasks", "early_checkins"):
        try:
            conn.execute(f"DELETE FROM {table} WHERE booking_id IN {ids}")
        except Exception:
            pass
    conn.execute(f"DELETE FROM refunds WHERE category = 'room' AND booking_id IN {ids}")
    conn.execute(f"DELETE FROM bookings WHERE id IN {ids}")
    for pid in parties:
        conn.execute("DELETE FROM booking_parties WHERE id = ?", (pid,))
    conn.execute(f"DELETE FROM guests WHERE email LIKE '{MAIL}%'")
    conn.execute(f"DELETE FROM mail_log WHERE to_address LIKE '{MAIL}%'")
    conn.commit()


def _letters(conn, to):
    return [r["template_key"] or r["subject"] for r in conn.execute(
        "SELECT template_key, subject FROM mail_log WHERE to_address = ? ORDER BY id", (to,))]


# The words of every letter as it went, by address. The record of letters
# keeps no words for one that carries a way in, which is every letter here.
SENT = []

# Whether the stand-in says a letter was delivered. The suite's mail falls
# through to the held outbox, which says it was not; the resend's working
# branch is the one where it went, so that check turns this on.
DELIVERED = {"say": False}


def _bodies(conn, to, subject_starts):
    return [b for t, s, b in SENT if t == to and s.startswith(subject_starts)]


def _empty_window(conn, rooms, nights, start_days):
    """The first run of nights where both rooms are free and nothing else is
    let, so the house's rooms-a-night limit counts only this suite."""
    a = house_today() + timedelta(days=start_days)
    for _ in range(80):
        b = a + timedelta(days=nights)
        with m.app.test_request_context("/"):
            free = all(m.is_range_available(conn, r["id"], a, b)[0] for r in rooms)
        if free:
            pic = m._availability_picture(conn, fresh=True)
            if not any(m.rooms_let_on(pic, a + timedelta(days=i)) for i in range(nights + 1)):
                return a
        a += timedelta(days=11)
    return None


class _Session(dict):
    """Raises on attribute access as a real StripeObject does, so the code
    reaches it through sval()/smeta()."""
    def __getattr__(self, name):
        raise AttributeError(name)


def run():
    s = Suite("Several rooms for one party, from the desk")
    conn = db()
    _cleanup(conn)
    was_send = m.send_email

    def send(to, subject, body, *a, **kw):
        SENT.append((to, subject, body))
        went = was_send(to, subject, body, *a, **kw)
        return True if DELIVERED["say"] else went
    m.send_email = send
    try:
        _checks(s, conn)
    finally:
        m.send_email = was_send
        _cleanup(conn)
        conn.close()
    return s


def _units(s):
    s.section("The arithmetic underneath")
    s.check("cash taken goes on the rooms in order, each up to what it owes",
            m.split_desk_payment([100.0, 50.0], 120.0) == [100.0, 20.0])
    s.check("and anything over all of them goes on the first room",
            m.split_desk_payment([100.0, 50.0], 200.0) == [150.0, 50.0])
    s.check("a party's shares read back as written",
            m.unpack_party_shares("12:820.00,13:640.50") == [(12, 820.0), (13, 640.5)])
    s.check("and anything else reads as nothing, rather than as some of it",
            m.unpack_party_shares("12:820.00,x:5") == [] and m.unpack_party_shares("12:1,12:2") == []
            and m.unpack_party_shares("12:0") == [] and m.unpack_party_shares("") == [])


def _checks(s, conn):
    _units(s)
    owner = clients()[0]
    rooms = [r for r in conn.execute(
        f"SELECT * FROM rooms WHERE active = 1 AND {m.LISTED_ROOM} ORDER BY sort_order, id").fetchall()
        if m.room_sure_capacity(r) == 2]
    if len(rooms) < 2:
        s.check("two rooms that take two adults each, to book together", False, detail=str(len(rooms)))
        return
    A, B = rooms[0], rooms[1]
    a = _empty_window(conn, [A, B], 2, 240)
    s.check("an empty run of nights to book in", a is not None)
    if a is None:
        return
    b = a + timedelta(days=2)
    with m.app.test_request_context("/"):
        rack_a = m.compute_room_total(conn, A, a, b)
        rack_b = m.compute_room_total(conn, B, a, b)
    dates = {"arrival_date": a.isoformat(), "departure_date": b.isoformat()}

    s.section("The desk page takes several rooms, and shows the ways to share a party")
    page = owner.get("/admin/bookings/walk-in", query_string=dict(dates, party_size="4"))
    body = page.get_data(as_text=True)
    s.check("the page opens", page.status_code == 200, detail=str(page.status_code))
    s.check("the rooms are ticked, not chosen one at a time",
            re.search(r'<input type="checkbox" name="room_id" value="%d"' % A["id"], body) is not None
            and 'type="radio" name="room_id"' not in body)
    tile = re.search(r'<input type="checkbox" name="room_id" value="%d"[^>]*>' % A["id"], body)
    s.check("a room too small for the whole party can still be ticked",
            tile is not None and "disabled" not in tile.group(0) and 'data-fits="0"' in tile.group(0),
            detail=tile.group(0) if tile else "")
    plans = re.findall(r'class="nb-plan" data-rooms="([\d,]+)"', body)
    s.check("four guests are shown the ways the free rooms take them", len(plans) >= 1, detail=str(plans))
    js = owner.get("/admin/bookings/walk-in/options.json",
                   query_string=dict(dates, party_size="4")).get_json()
    totals = [p["total"] for p in js["plans"]]
    s.check("and asked again as the page changes, the lowest price first",
            totals and totals == sorted(totals) and all(len(p["ids"]) == 2 for p in js["plans"]),
            detail=str(js["plans"])[:300])
    s.check("each plan shares the four between its rooms",
            all(sum(x["guests"] for x in p["rooms"]) == 4 for p in js["plans"]))
    two = owner.get("/admin/bookings/walk-in/options.json",
                    query_string=dict(dates, party_size="2")).get_json()
    s.check("two guests are shown none of it", two["plans"] == [] and not two["plans_problem"])

    to = MAIL + "family@example.invalid"
    base = dict(dates, mode="reserve", guest_email=to, guest_name="", hold_days="2",
                party_size="4", adults="4", guests_under_18="0")
    pair = [str(A["id"]), str(B["id"])]

    def count():
        return conn.execute("SELECT COUNT(*) FROM bookings WHERE guest_email LIKE ?",
                            (MAIL + "%",)).fetchone()[0]

    s.section("A party is checked whole, and a refusal leaves nothing behind")
    r = owner.post("/admin/bookings/walk-in", data=dict(base, room_id=pair, adults_1="", **{
        f"adults_{A['id']}": "2"}))
    s.check("a room with nobody in it is refused, by name",
            count() == 0 and any(B["name"] in f and "adults" in f for f in flashes(r)), detail=str(flashes(r)))
    over = (A["max_adults"] or A["max_occupancy"]) + 1
    r = owner.post("/admin/bookings/walk-in", data=dict(base, room_id=pair, **{
        f"adults_{A['id']}": str(over), f"adults_{B['id']}": "1"}))
    s.check("more adults than a room takes is refused, by name",
            count() == 0 and any(A["name"] in f for f in flashes(r)), detail=str(flashes(r)))
    r = owner.post("/admin/bookings/walk-in", data=dict(base, room_id=pair + ["custom"], **{
        f"adults_{A['id']}": "2", f"adults_{B['id']}": "2"}))
    s.check("another room is booked on its own", count() == 0
            and any("on its own" in f for f in flashes(r)), detail=str(flashes(r)))
    r = owner.post("/admin/bookings/walk-in", data=dict(base, room_id=pair, guest_email="", **{
        f"adults_{A['id']}": "2", f"adults_{B['id']}": "2"}))
    s.check("a reservation needs their address", count() == 0
            and any("email address" in f for f in flashes(r)), detail=str(flashes(r)))
    s.check("the refused form comes back with who was in each room",
            f'name="adults_{A["id"]}" data-k="a"' in r.get_data(as_text=True)
            and 'value="2"' in r.get_data(as_text=True))

    s.section("Reserved: a booking per room, tied, held, at the prices agreed")
    agreed_a = round(rack_a + 50, 2)
    r = owner.post("/admin/bookings/walk-in", data=dict(base, room_id=pair, **{
        f"adults_{A['id']}": "2", f"adults_{B['id']}": "2",
        f"price_{A['id']}": f"{agreed_a:.2f}", f"price_{B['id']}": ""}), follow_redirects=True)
    stays = conn.execute("SELECT * FROM bookings WHERE guest_email = ? ORDER BY id", (to,)).fetchall()
    s.check("two stays, one for each room", len(stays) == 2
            and {x["room_id"] for x in stays} == {A["id"], B["id"]}, detail=str(flashes(r)))
    if len(stays) != 2:
        return
    lead, other = stays
    s.check("both waiting on the guest, held to the same time",
            lead["status"] == other["status"] == "pending"
            and lead["reserved_until"] and lead["reserved_until"] == other["reserved_until"])
    held = m.parse_datetime_iso(lead["reserved_until"])
    s.check("for the two days chosen", held is not None
            and abs((held - datetime.now(timezone.utc)).total_seconds() - 2 * 86400) < 600)
    s.check("tied as one party", lead["party_id"] and lead["party_id"] == other["party_id"])
    with m.app.test_request_context("/"):
        s.check("both rooms off sale from now",
                not m.is_range_available(conn, A["id"], a, b)[0]
                and not m.is_range_available(conn, B["id"], a, b)[0])
        bills = {x["room_id"]: m.booking_bill(conn, x["id"]) for x in stays}

    def room_lines(bill):
        return round(sum(l["amount"] for l in bill["lines"] if l.get("kind") != "city_tax"), 2)
    s.check("the first room at the price typed, above the rate card",
            abs(room_lines(bills[A["id"]]) - agreed_a) < 0.01, detail=f"{room_lines(bills[A['id']])} vs {agreed_a}")
    s.check("the second at its rate card, its price left blank",
            abs(room_lines(bills[B["id"]]) - rack_b) < 0.01, detail=f"{room_lines(bills[B['id']])} vs {rack_b}")
    s.check("the owner is told one link went for both", any("one link" in f.lower() for f in flashes(r)),
            detail=str(flashes(r)))

    s.section("One letter, with one link, for both rooms")
    letters = _letters(conn, to)
    s.check("the party's reservation letter, once", letters.count("room_reserved_party") == 1
            and "room_reserved" not in letters, detail=str(letters))
    s.check("and nothing confirming or asking about a request",
            "room_confirmed" not in letters and "room_request_received" not in letters)
    letter = (_bodies(conn, to, "Your rooms are reserved") or [""])[0]
    s.check("it names both references and links to one form",
            lead["reference_code"] in letter and other["reference_code"] in letter
            and f"/booking/{lead['manage_token']}/finish" in letter
            and f"/booking/{other['manage_token']}/finish" not in letter, detail=letter[:600])
    DELIVERED["say"] = True
    try:
        r = owner.post(f"/admin/bookings/{other['id']}/reservation-link", follow_redirects=True)
    finally:
        DELIVERED["say"] = False
    s.check("sent again from the other room, it is the same one letter",
            _letters(conn, to).count("room_reserved_party") == 2
            and "room_reserved" not in _letters(conn, to), detail=str(_letters(conn, to)))
    s.check("and the owner is told it went to their address",
            any(f"sent to {to.lower()}" in f.lower() for f in flashes(r)), detail=str(flashes(r)))

    s.section("One form for both rooms")
    guest = m.app.test_client()
    url = f"/booking/{lead['manage_token']}/finish"
    page = guest.get(url)
    text = page.get_data(as_text=True)
    s.check("their page opens, never indexed", page.status_code == 200
            and 'name="robots" content="noindex' in text)
    s.check("asking who sleeps in each room", "Your rooms are reserved" in text
            and f'name="adults_{lead["id"]}"' in text and f'name="adults_{other["id"]}"' in text)
    s.check("from the other room's link too",
            f'name="adults_{lead["id"]}"' in guest.get(f"/booking/{other['manage_token']}/finish").get_data(as_text=True))
    answers = {"guest_name": "Olena Family", "agree_terms": "on", **BOOKING_DETAILS,
               f"adults_{lead['id']}": "2", f"under18_{lead['id']}": "0",
               f"adults_{other['id']}": "1", f"under18_{other['id']}": "0"}
    room_b = conn.execute("SELECT * FROM rooms WHERE id = ?", (other["room_id"],)).fetchone()
    guest.post(url, data=dict(answers, **{
        f"adults_{other['id']}": str((room_b["max_adults"] or room_b["max_occupancy"]) + 1)}))

    def done_at(x):
        return conn.execute("SELECT details_done_at FROM bookings WHERE id = ?", (x["id"],)).fetchone()[0]
    s.check("more adults than one room takes is refused, and nothing is kept",
            done_at(lead) is None and done_at(other) is None)
    guest.post(url, data=dict(answers, guest_address=""))
    s.check("so is a missing address", done_at(lead) is None and done_at(other) is None)
    r = guest.post(url, data=answers)
    fin = {x["id"]: x for x in conn.execute(
        "SELECT * FROM bookings WHERE id IN (?, ?)", (lead["id"], other["id"])).fetchall()}
    s.check("their details are kept on both rooms",
            all(fin[i]["details_done_at"] and fin[i]["guest_name"] == "Olena Family"
                and fin[i]["guest_address"] == BOOKING_DETAILS["guest_address"] for i in fin))
    s.check("each room with its own party", fin[lead["id"]]["party_size"] == 2
            and fin[other["id"]]["party_size"] == 1)
    with m.app.test_request_context("/"):
        tax2 = m.compute_city_tax(conn, 2, 0, 2)[0]
        tax1 = m.compute_city_tax(conn, 1, 0, 2)[0]
    s.check("and the taxe de sejour stamped on each for its own party",
            abs((fin[lead["id"]]["city_tax"] or 0) - tax2) < 0.01
            and abs((fin[other["id"]]["city_tax"] or 0) - tax1) < 0.01,
            detail=f"{fin[lead['id']]['city_tax']}/{tax2}, {fin[other['id']]['city_tax']}/{tax1}")
    s.check("then on to one payment for both", r.status_code in (302, 303)
            and f"/book/party-pay/{lead['manage_token']}" in r.headers.get("Location", ""),
            detail=r.headers.get("Location", ""))
    back = guest.get(url).get_data(as_text=True)
    s.check("coming back, the page says it is done and offers one card payment",
            "your details are in" in back and "for all the rooms" in back)

    s.section("One card page for both rooms")
    off = guest.get(f"/book/party-pay/{lead['manage_token']}")
    s.check("with card payments off, back to their booking rather than an error",
            off.status_code == 302
            and off.headers.get("Location", "").endswith(f"/book/manage/{lead['manage_token']}"),
            detail=off.headers.get("Location", ""))
    calls = []

    class _Checkout:
        url = "https://checkout.example.invalid/zzdeskp"

    def create(**kw):
        calls.append(kw)
        return _Checkout()

    with m.app.test_request_context("/"):
        owed = {x["id"]: m.booking_bill(conn, x["id"])["owed"] for x in stays}
    was_enabled, was_create = m.stripe_enabled, m.stripe.checkout.Session.create
    m.stripe_enabled = lambda: True
    m.stripe.checkout.Session.create = create
    try:
        out = guest.get(f"/book/party-pay/{other['manage_token']}")
    finally:
        m.stripe_enabled, m.stripe.checkout.Session.create = was_enabled, was_create
    s.check("one Checkout Session, from either room's link", len(calls) == 1 and out.status_code == 303
            and out.headers.get("Location") == _Checkout.url, detail=str(out.status_code))
    if not calls:
        return
    kw = calls[0]
    charged = sum(li["price_data"]["unit_amount"] * li["quantity"] for li in kw["line_items"])
    s.check("a line for each room, adding up to what both still owe",
            len(kw["line_items"]) == 2 and charged == round(sum(owed.values()) * 100),
            detail=f"{charged} vs {owed}")
    s.check("each line named with its room's reference",
            lead["reference_code"] in kw["line_items"][0]["price_data"]["product_data"]["name"]
            and other["reference_code"] in kw["line_items"][1]["price_data"]["product_data"]["name"])
    shares = m.unpack_party_shares(kw["metadata"].get("party_shares", ""))
    s.check("the shares travel with it", kw["metadata"].get("kind") == "party_balance"
            and [b_ for b_, _x in shares] == [lead["id"], other["id"]])
    s.check("and the payment is labelled, for Stripe's list of payments",
            lead["reference_code"] in kw["payment_intent_data"]["description"]
            and "rooms booked together" in kw["payment_intent_data"]["description"])

    s.section("The payment confirms both rooms, each with its share")
    session = _Session({"id": "cs_test_zzdeskp", "payment_status": "paid", "amount_total": charged,
                        "payment_intent": "pi_zzdeskp", "metadata": _Session(dict(kw["metadata"]))})
    was_retrieve = m.stripe.checkout.Session.retrieve
    m.stripe_enabled = lambda: True
    m.stripe.checkout.Session.retrieve = lambda sid: session
    try:
        landed = guest.get(f"/book/party-paid?manage_token={lead['manage_token']}&session_id=cs_test_zzdeskp")
        with m.app.test_request_context("/"):
            m.mark_party_payment_paid(conn, session)      # and the webhook, a moment later
    finally:
        m.stripe_enabled, m.stripe.checkout.Session.retrieve = was_enabled, was_retrieve
    s.check("the guest lands on their booking", landed.status_code == 302
            and lead["manage_token"] in landed.headers.get("Location", ""))
    rows = conn.execute("SELECT booking_id, amount, stripe_session_id, stripe_payment_intent_id "
                        "FROM booking_payments WHERE booking_id IN (?, ?) ORDER BY booking_id",
                        (lead["id"], other["id"])).fetchall()
    s.check("one payment row on each room, written once though asked twice",
            len(rows) == 2 and [r_["booking_id"] for r_ in rows] == [lead["id"], other["id"]],
            detail=str([dict(r_) for r_ in rows]))
    s.check("each its own share, adding up to the charge",
            len(rows) == 2 and round(sum(r_["amount"] for r_ in rows) * 100) == charged
            and abs(rows[1]["amount"] - owed[other["id"]]) < 0.005)
    s.check("the first carries the Checkout Session, both the payment",
            len(rows) == 2 and rows[0]["stripe_session_id"] == "cs_test_zzdeskp"
            and not rows[1]["stripe_session_id"]
            and rows[0]["stripe_payment_intent_id"] == rows[1]["stripe_payment_intent_id"] == "pi_zzdeskp")
    now = {x["id"]: x for x in conn.execute(
        "SELECT * FROM bookings WHERE id IN (?, ?)", (lead["id"], other["id"])).fetchall()}
    s.check("both rooms confirmed", all(x["status"] == "confirmed" for x in now.values()))
    with m.app.test_request_context("/"):
        left = [m.booking_bill(conn, i)["owed"] for i in now]
    s.check("and neither owes anything", all(o <= 0.005 for o in left), detail=str(left))
    letters = _letters(conn, to)
    s.check("a confirmation for each room", letters.count("room_confirmed") == 2, detail=str(letters))
    s.check("and ONE receipt for the one payment", letters.count("room_payment_received") == 1,
            detail=str(letters))
    receipt = (_bodies(conn, to, "Payment received") or [""])[0]
    s.check("which names both rooms' references", lead["reference_code"] in receipt
            and other["reference_code"] in receipt, detail=receipt[:400])

    s.section("A restart that cut the recording off is finished by the next call")
    conn.execute("DELETE FROM booking_payments WHERE booking_id = ?", (other["id"],))
    conn.commit()
    with m.app.test_request_context("/"):
        m.mark_party_payment_paid(conn, session)
    s.check("the missing share is written, once", conn.execute(
        "SELECT COUNT(*) FROM booking_payments WHERE booking_id = ?", (other["id"],)).fetchone()[0] == 1)
    s.check("and no second receipt", _letters(conn, to).count("room_payment_received") == 1)

    s.section("A refund of one room goes back for that room's share")
    with m.app.test_request_context("/"):
        items = m.payments_received(conn, "room", now[other["id"]])
        ceiling = m.refundable_amount(conn, "room", now[other["id"]])
    s.check("the second room offers its own share back to the one payment",
            len(items) == 1 and items[0]["card"] == "pi_zzdeskp"
            and abs(ceiling - owed[other["id"]]) < 0.005, detail=f"{items} / {ceiling}")

    s.section("Booked with a payment link: one Pay button for both rooms")
    c = _empty_window(conn, [A, B], 2, 300)
    s.check("another empty run of nights", c is not None)
    if c is None:
        return
    d = c + timedelta(days=2)
    to2 = MAIL + "paylink@example.invalid"
    with m.app.test_request_context("/"):
        free = all(m.is_range_available(conn, x["id"], c, d)[0] for x in (A, B))
    s.check("the next nights are free too", free)
    r = owner.post("/admin/bookings/walk-in", data={
        "mode": "paylink", "room_id": pair, "arrival_date": c.isoformat(), "departure_date": d.isoformat(),
        "guest_name": "Mykola Family", "guest_email": to2, "party_size": "3", "adults": "3",
        "guests_under_18": "0", f"adults_{A['id']}": "2", f"adults_{B['id']}": "1",
        "amount_taken": "100", "method": "cash"}, follow_redirects=True)
    booked = conn.execute("SELECT * FROM bookings WHERE guest_email = ? ORDER BY id", (to2,)).fetchall()
    s.check("both booked, confirmed and tied", len(booked) == 2
            and all(x["status"] == "confirmed" for x in booked)
            and booked[0]["party_id"] and booked[0]["party_id"] == booked[1]["party_id"],
            detail=str(flashes(r)))
    if len(booked) != 2:
        return
    taken = conn.execute("SELECT booking_id, amount FROM booking_payments WHERE booking_id IN (?, ?) "
                         "AND method = 'cash'", (booked[0]["id"], booked[1]["id"])).fetchall()
    s.check("the cash taken goes on the first room, which owes more than it",
            [(t["booking_id"], t["amount"]) for t in taken] == [(booked[0]["id"], 100.0)],
            detail=str([dict(t) for t in taken]))
    confirmations = _bodies(conn, to2, "Booking confirmed")
    s.check("a confirmation for each room", len(confirmations) == 2, detail=str(_letters(conn, to2)))
    s.check("each one's payment link pays for both rooms",
            len(confirmations) == 2 and all(f"/book/party-pay/" in x and "two rooms together" in x
                                            for x in confirmations), detail=(confirmations or [""])[0][:900])
    s.check("the owner is told one button pays for all the rooms",
            any("for all the rooms" in f for f in flashes(r)), detail=str(flashes(r)))
    with m.app.test_request_context("/"):
        both = sum(m.booking_bill(conn, x["id"])["owed"] for x in booked)
    m.stripe_enabled = lambda: True
    try:
        mine = guest.get(f"/book/manage/{booked[1]['manage_token']}").get_data(as_text=True)
    finally:
        m.stripe_enabled = was_enabled
    s.check("and the booking page offers the one payment for both",
            f"€{both:,.2f} for both rooms" in mine and f"/book/party-pay/{booked[1]['manage_token']}" in mine,
            detail=f"€{both:,.2f}")

    s.section("A hold that runs out gives every room back")
    e = _empty_window(conn, [A, B], 2, 360)
    s.check("and a third", e is not None)
    if e is None:
        return
    f_ = e + timedelta(days=2)
    to3 = MAIL + "quiet@example.invalid"
    r = owner.post("/admin/bookings/walk-in", data={
        "mode": "reserve", "room_id": pair, "arrival_date": e.isoformat(), "departure_date": f_.isoformat(),
        "guest_email": to3, "hold_days": "1", "party_size": "2", "adults": "2", "guests_under_18": "0",
        f"adults_{A['id']}": "1", f"adults_{B['id']}": "1"})
    quiet = conn.execute("SELECT * FROM bookings WHERE guest_email = ? ORDER BY id", (to3,)).fetchall()
    s.check("a second reservation of two rooms", len(quiet) == 2, detail=str(flashes(r)))
    if len(quiet) != 2:
        return
    with m.app.test_request_context("/"):
        s.check("inside its hold, kept", m.release_lapsed_reservations(conn) == 0)
        released = m.release_lapsed_reservations(conn, now=datetime.now(timezone.utc) + timedelta(days=2))
    states = [conn.execute("SELECT status FROM bookings WHERE id = ?", (x["id"],)).fetchone()[0] for x in quiet]
    s.check("after it, both rooms given back", released == 2 and states == ["declined", "declined"],
            detail=f"{released} {states}")
    s.check("without a 'request declined' letter", "room_declined" not in _letters(conn, to3))
    s.check("and the link says the hold has ended",
            "has now been released" in guest.get(f"/booking/{quiet[0]['manage_token']}/finish").get_data(as_text=True))


if __name__ == "__main__":
    print(run().report())
