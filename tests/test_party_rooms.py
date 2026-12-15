"""A party bigger than a room (owner, 15 December 2026).

"the guest selector doesnt work on the side bar or home page, you put in 4 and
it just directs you to rooms as normal, not 2 rooms or anything"

and, the same day, of a party that had booked two rooms one after the other:

"it should be they can put in their guests and it does the listing of the
rooms with the minimum price available and they can select, 2 twin, 1 king 1
twin, 1 king 1 suite etc"

The search asked each room on its own whether it held the party. Four guests
were told "Sleeps up to 2" on every room that sleeps two, offered nothing that
put two of them together, and on dates the big suite was closed, "Nothing free"
and the waiting list with four rooms empty. The menu's quick dates had no
guests box at all. And a party that did want two rooms booked them as two
bookings, on two forms, with two card payments.

WHAT THIS PINS.
  - The menu's quick dates and the home page's search both send a guest count.
  - Four guests are shown every way the free rooms take them, the lowest price
    first, priced by the same figure as each card; past the first few, the
    rest behind one line. A free room too small alone books with a second
    room from its own card. A room that takes everyone when some are children
    is named.
  - With the one room that takes four closed, four guests are still offered
    two rooms and are not sent to the waiting list. Two guests see none of it.
    A party the house cannot take online is told so, with nothing to click.
  - The way chosen opens ONE form for all its rooms: who sleeps where, one set
    of details, one payment. A room given more than it takes, or rooms that
    together pass the nightly limit, are refused by name.
  - Without a card page, the form writes a booking for each room, confirmed,
    tied as one party and logged; the extras go on the first room's bill; the
    confirmation lists every room with its reference and the figures together;
    each room's letter names the room it travels with; the house hears once.
  - With the card page, ONE Checkout Session for all the rooms, its lines
    adding up to what each room is charged; cancelling brings the form back
    filled in. The payment writes every room, each with its own share of the
    one payment, safely twice (the success page and the webhook) and again
    after a restart cut it off; a refund of one room goes back for that room's
    share and no more; a refund made in Stripe's dashboard on the shared
    payment asks the owner to look.
"""
import re
from datetime import timedelta
from itertools import combinations

from _harness import BOOKING_DETAILS, Suite, db, fill, flashes, forms_on, house_today, visible_text
import _harness

m = _harness.m
MAIL = "zzparty."
GUEST_IP = "10.77.4.4"


def _cleanup(conn):
    ids = f"(SELECT id FROM bookings WHERE guest_email LIKE '{MAIL}%')"
    parties = [r[0] for r in conn.execute(
        f"SELECT DISTINCT party_id FROM bookings WHERE id IN {ids} AND party_id IS NOT NULL")]
    for table, col in (("booking_payments", "booking_id"), ("booking_extras", "booking_id"),
                       ("tasks", "booking_id"), ("early_checkins", "booking_id")):
        try:
            conn.execute(f"DELETE FROM {table} WHERE {col} IN {ids}")
        except Exception:
            pass
    conn.execute(f"DELETE FROM refunds WHERE category = 'room' AND booking_id IN {ids}")
    conn.execute(f"DELETE FROM bookings WHERE id IN {ids}")
    for pid in parties:
        conn.execute("DELETE FROM booking_parties WHERE id = ?", (pid,))
    conn.execute(f"DELETE FROM guests WHERE email LIKE '{MAIL}%'")
    conn.execute(f"DELETE FROM mail_log WHERE to_address LIKE '{MAIL}%'")
    conn.execute("DELETE FROM room_blocks WHERE reason = 'zzparty'")
    conn.execute("DELETE FROM submission_log WHERE ip_address = ?", (GUEST_IP,))
    conn.execute("DELETE FROM tasks WHERE title LIKE 'Check which room a Stripe refund was for (re_zzparty%'")
    conn.commit()


def _empty_window(conn, rooms, nights, start_days):
    """The first run of nights where every room is free and nothing is let,
    so the limit below counts only this suite."""
    a = house_today() + timedelta(days=start_days)
    for _ in range(80):
        b = a + timedelta(days=nights)
        with m.app.test_request_context("/"):
            free = all(m.is_range_available(conn, r["id"], a, b)[0] for r in rooms)
        if free:
            pic = m._availability_picture(conn, fresh=True)
            clash = conn.execute("SELECT 1 FROM workshop_sessions WHERE start_date < ? AND end_date >= ?",
                                 (b.isoformat(), a.isoformat())).fetchone()
            if not clash and not any(m.rooms_let_on(pic, a + timedelta(days=i)) for i in range(nights + 1)):
                return a
        a += timedelta(days=9)
    return None


def _party_links(body):
    import html
    return [html.unescape(u) for u in re.findall(r'href="(/book/party\?[^"]*)"', body)]


def _query(url):
    from urllib.parse import urlparse, parse_qs
    return {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}


def run():
    s = Suite("A party bigger than a room")
    conn = db()
    _cleanup(conn)
    sent = []
    was_send = m.send_email
    m.send_email = lambda to, subject, body, *a, **kw: sent.append((to, subject, body)) or True
    try:
        _checks(s, conn, sent)
    finally:
        m.send_email = was_send
        _cleanup(conn)
        conn.close()
    return s


def _party_form(page):
    return next((f for f in forms_on(page) if f["method"] == "post"
                 and any(x["name"] == "rooms" for x in f["fields"])), None)


def _checks(s, conn, sent):
    pub = m.app.test_client()

    s.section("Every search box sends how many are coming")
    home = pub.get("/").get_data(as_text=True)
    menu = re.search(r'<form class="g-qbook" method="get"[^>]*>(.*?)</form>', home, re.S)
    s.check("the menu's quick dates carry a guests box",
            menu is not None and re.search(r'<input[^>]*name="party_size"', menu.group(1)) is not None,
            detail="every search from the menu went to Stay as a party of two")
    hero = [f for f in forms_on(home) if f["action"] and f["action"].startswith("/book")
            and any(x["name"] == "arrival" for x in f["fields"])]
    s.check("and so does every dated search on the home page",
            hero and all(any(x["name"] == "party_size" for x in f["fields"]) for f in hero),
            detail=str([[x["name"] for x in f["fields"]] for f in hero]))

    rooms = conn.execute("SELECT * FROM rooms WHERE active = 1 AND one_off = 0 "
                         "ORDER BY sort_order, name").fetchall()
    pairs = [r for r in rooms if m.room_sure_capacity(r) == 2]
    big = [r for r in rooms if (r["max_occupancy"] or 0) >= 4]
    s.check("rooms that sleep two, enough to pair", len(pairs) >= 2, detail=str(len(pairs)))
    a = _empty_window(conn, rooms, 3, 120)
    s.check("three nights with every room free", a is not None)
    if len(pairs) < 2 or a is None:
        return
    d = a + timedelta(days=3)

    def search(party, client=pub):
        return client.get("/book", query_string={"arrival": a.isoformat(), "departure": d.isoformat(),
                                                 "party_size": str(party)})

    s.section("Four guests are shown every way of putting them together, the lowest price first")
    four = search(4).get_data(as_text=True)
    text = visible_text(four)
    s.check("a panel says so", "Two rooms, booked together" in text and 'id="party"' in four,
            detail=text[:400])
    s.check("and the results line counts the rooms free, and how many it takes",
            "four guests take two" in text)
    panel = four[four.find('id="party"'):four.find("</aside>", four.find('id="party"'))]
    plans = _party_links(panel)
    with m.app.test_request_context("/"):
        free = [r for r in rooms if m.room_offer(conn, r, a, d, None)[0]]
        totals = {r["id"]: m.compute_room_total(conn, r, a, d) for r in rooms}
    ways = [c for c in combinations([r for r in free if totals[r["id"]]], 2)
            if m.split_party(4, [m.room_sure_capacity(r) for r in c])]
    s.check("every way, not just a few", len(plans) == len(ways) and len(plans) >= 1,
            detail=f"{len(plans)} links for {len(ways)} ways")
    prices = []
    for url in plans:
        q = _query(url)
        ids = [int(x) for x in q.get("rooms", "").split(",")]
        prices.append(sum(totals[i] for i in ids))
        s.check(f"{url[:60]}... opens one form for {len(ids)} rooms and the party of four",
                len(ids) == 2 and q.get("party") == "4" and q.get("arrival") == a.isoformat()
                and q.get("departure") == d.isoformat(), detail=url)
    s.check("the lowest price first", prices == sorted(prices), detail=str(prices))
    s.check("and the first says so", "Lowest price" in visible_text(panel))
    cheapest = prices[0] if prices else 0
    s.check("priced as the cards are, both rooms for the nights",
            f"€{cheapest:,.0f}" in panel, detail=f"€{cheapest:,.0f} not in the panel")
    if len(plans) > m.PARTY_PLANS_OPEN:
        more = re.search(r'<details class="g-party__more">.*?</details>', panel, re.S)
        s.check(f"past the first {m.PARTY_PLANS_OPEN}, the rest behind one line",
                more is not None and len(_party_links(more.group(0))) == len(plans) - m.PARTY_PLANS_OPEN
                and f"{len(plans) - m.PARTY_PLANS_OPEN} more way" in visible_text(more.group(0)))
    card_links = [u for u in _party_links(four) if u not in plans]
    s.check("a room that sleeps two is not a dead 'Sleeps up to 2' any more: its card books it with a second room",
            "Book with a second room" in four and card_links)
    if card_links:
        first = int(_query(card_links[0])["rooms"].split(",")[0])
        s.check("starting with the room whose card it is",
                f'id="room-{first}"' in four[:four.find(card_links[0].replace("&", "&amp;"))]
                or f"room-{first}" in four)
    if big:
        s.check("the room that takes all four when two are children is named",
                "which takes all four of you when two are under 18" in text)

    s.section("Two guests see none of it")
    two = search(2).get_data(as_text=True)
    s.check("no panel and no party links", 'id="party"' not in two and not _party_links(two))

    s.section("With the room for four closed, four are still offered two rooms")
    for r in big:
        conn.execute("INSERT INTO room_blocks (room_id, start_date, end_date, reason, created_at, display_mode, note) "
                     "VALUES (?, ?, ?, 'zzparty', ?, 'season', 'Resting for the winter.')",
                     (r["id"], a.isoformat(), d.isoformat(), a.isoformat()))
    conn.commit()
    closed = search(4).get_data(as_text=True)
    s.check("two rooms together", "Two rooms, booked together" in closed and _party_links(closed))
    s.check("and not 'Nothing free' with the waiting list, which is what four guests used to get",
            "Nothing free for those dates" not in closed and 'name="desired_arrival"' not in closed)
    conn.execute("DELETE FROM room_blocks WHERE reason = 'zzparty'")
    conn.commit()

    s.section("A party the house cannot take online is told so")
    was_limit = m.MAX_ROOMS_LET_PER_NIGHT
    m.MAX_ROOMS_LET_PER_NIGHT = 1
    try:
        one_left = search(4).get_data(as_text=True)
    finally:
        m.MAX_ROOMS_LET_PER_NIGHT = was_limit
    lt = visible_text(one_left)
    s.check("with one room a night left to let, nothing to click", not _party_links(one_left))
    s.check("and why, in words", "Too many to book online" in lt and "only one is left to let" in lt
            and "Write to us" in lt, detail=lt[lt.find("Four guests"):][:300])

    s.section("The way chosen opens one form for all its rooms")
    A_id, B_id = [int(x) for x in _query(plans[0])["rooms"].split(",")]
    guest = m.app.test_client()
    guest.environ_base["REMOTE_ADDR"] = GUEST_IP
    resp = guest.get(plans[0])
    page = resp.get_data(as_text=True)
    tp = visible_text(page)
    s.check("it opens", resp.status_code == 200, detail=str(resp.status_code))
    s.check("'Two rooms, booked together', with the dates", "Two rooms, booked together" in tp
            and "3 nights" in tp, detail=tp[:300])
    s.check("who sleeps where: a guests box for each room, two adults in each to start",
            all(re.search(rf'name="adults_{i}"[^>]*value="2"', page) for i in (A_id, B_id)))
    s.check("kept out of search results, as every booking page is",
            '<meta name="robots" content="noindex' in page)
    s.check("and one payment for both", "Pay &amp; book both rooms" in page or "Book both rooms" in page)
    with m.app.test_request_context("/"):
        tax = m.compute_city_tax(conn, 4, 0, 3)[0]
    whole = totals[A_id] + totals[B_id] + tax
    s.check("the total is both rooms' nights and the taxe de séjour, as the server works it",
            re.search(r'data-ptotal>€' + re.escape(f"{whole:,.2f}") + "<", page) is not None,
            detail=f"€{whole:,.2f}: " + (re.search(r'data-ptotal>[^<]*', page) or [""])[0])
    form = _party_form(page)
    s.check("a form that posts the rooms", form is not None)
    if not form:
        return
    email = MAIL + "family@example.invalid"
    answers = dict(BOOKING_DETAILS, guest_first="Zzparty", guest_last="Martin", guest_email=email,
                   agree_terms="on", guest_country="France", special_requests="Two couples.")
    data = fill(form, answers)
    unanswered = sorted(f["name"] for f in form["fields"] if f["required"]
                        and f["type"] not in ("checkbox", "radio") and not data.get(f["name"]))
    s.check("every required field has an answer", not unanswered, detail=str(unanswered))
    room_a = next(r for r in rooms if r["id"] == A_id)

    s.section("What one room cannot take, or the rooms together, is refused by name")
    over = dict(data, **{f"adults_{A_id}": str((room_a["max_adults"] or room_a["max_occupancy"] or 2) + 1)})
    r_over = guest.post("/book/party", data=over)
    said = " ".join(flashes(r_over))
    s.check("too many in one room: the form comes back, naming the room",
            r_over.status_code == 200 and m.room_title(room_a["name"]) in said, detail=said[:200])
    s.check("and nothing is booked", not conn.execute(
        "SELECT 1 FROM bookings WHERE guest_email = ?", (email,)).fetchone())
    # Either room passes on its own -- claim_range asks one at a time -- and the pair does not: one other room let,
    # and a limit of two.
    third = next(r for r in free if r["id"] not in (A_id, B_id))
    conn.execute(
        """INSERT INTO bookings (reference_code, manage_token, room_id, guest_name, guest_email,
             arrival_date, departure_date, party_size, status, payment_status, created_at)
           VALUES ('ZZPARTYOTHER', 'zzparty-other-token', ?, 'Zzparty Other', ?, ?, ?, 2, 'confirmed', 'paid', ?)""",
        (third["id"], MAIL + "other@example.invalid", a.isoformat(), d.isoformat(), a.isoformat()))
    conn.commit()
    m.MAX_ROOMS_LET_PER_NIGHT = 2
    try:
        r_lim = guest.post("/book/party", data=data)
    finally:
        m.MAX_ROOMS_LET_PER_NIGHT = was_limit
        conn.execute("DELETE FROM bookings WHERE reference_code = 'ZZPARTYOTHER'")
        conn.commit()
    said = " ".join(flashes(r_lim))
    s.check("two rooms where the house has one more to let that night: refused, saying so",
            "cannot be booked together" in said and not conn.execute(
                "SELECT 1 FROM bookings WHERE guest_email = ?", (email,)).fetchone(),
            detail=f"{r_lim.status_code} {said[:200]} | {visible_text(r_lim.get_data(as_text=True))[:300]}")

    s.section("Without a card page, a booking for each room, tied as one party")
    extra = conn.execute("SELECT * FROM extras WHERE active = 1 AND guest_bookable = 1 "
                         "AND COALESCE(lead_time_days, 0) = 0 AND COALESCE(ask_when, 0) = 0 "
                         "ORDER BY id LIMIT 1").fetchone()
    data_x = dict(data, **({"extras": str(extra["id"])} if extra else {}))
    del sent[:]
    done = guest.post("/book/party", data=data_x, follow_redirects=True)
    booked = conn.execute("SELECT * FROM bookings WHERE guest_email = ? ORDER BY id", (email,)).fetchall()
    s.check("two bookings", len(booked) == 2, detail="; ".join(flashes(done)[:2]) or str(len(booked)))
    if len(booked) != 2:
        return
    b1, b2 = booked
    s.check("one for each room, two guests each, each its own reference",
            {b1["room_id"], b2["room_id"]} == {A_id, B_id} and b1["party_size"] == b2["party_size"] == 2
            and b1["reference_code"] != b2["reference_code"])
    s.check("booked, not requested", b1["status"] == b2["status"] == "confirmed",
            detail=f"{b1['status']} / {b2['status']}")
    s.check("one party", b1["party_id"] and b1["party_id"] == b2["party_id"])
    s.check("the address and arrival time on both", b1["guest_address"] == b2["guest_address"]
            == BOOKING_DETAILS["guest_address"] and b2["estimated_arrival_time"] == BOOKING_DETAILS["estimated_arrival_time"])
    if extra:
        on = {r["booking_id"] for r in conn.execute(
            "SELECT booking_id FROM booking_extras WHERE booking_id IN (?, ?)", (b1["id"], b2["id"]))}
        s.check("the extra is on the first room's bill, once", on == {b1["id"]}, detail=str(on))
    logged = conn.execute("SELECT 1 FROM audit_log WHERE action = 'bookings_linked' AND details LIKE ?",
                          (f"%{b2['reference_code']}%booked together on one form%",)).fetchone()
    s.check("and the house's log says how", logged is not None)
    tc = visible_text(done.get_data(as_text=True))
    s.check("the confirmation lists both rooms with their references",
            "Your rooms · a party of four" in tc and b1["reference_code"] in tc
            and b2["reference_code"] in tc, detail=tc[:500])
    with m.app.test_request_context("/"):
        bills = [m.booking_bill(conn, b["id"])["total"] for b in booked]
        ctx, _card = m.room_confirmation_context(conn, b2, next(
            r["name"] for r in rooms if r["id"] == b2["room_id"]))
    s.check("and the figure for both together", f"€{sum(bills):,.2f}" in tc, detail=f"€{sum(bills):,.2f}")
    s.check("each room's letter names the room it travels with",
            "Booked together with:" in ctx["stay_details"] and b1["reference_code"] in ctx["stay_details"])
    house = [x for x in sent if x[1].startswith(("Booked — two rooms", "Needs you — two rooms"))]
    s.check("the house hears once, for the party", len(house) == 1
            and b1["reference_code"] in house[0][1], detail=str([x[1] for x in sent]))
    s.check("and not once a room", not [x for x in sent if x[1].startswith("Booked — ")
                                        and "rooms for a party" not in x[1]])

    s.section("The room page points a party at the search, not one booking after another")
    one_room = visible_text(guest.get(f"/book/{A_id}").get_data(as_text=True))
    s.check("'Search for everyone', not 'choose each room for the same dates'",
            "Search for everyone" in one_room and "choose each room for the same dates" not in one_room)

    s.section("Through the card page: one payment for both rooms")
    conn.execute("UPDATE bookings SET status = 'cancelled' WHERE guest_email = ?", (email,))
    conn.commit()
    calls = []

    class _Checkout:
        url = "https://checkout.example.invalid/zzparty"

    def create(**kw):
        calls.append(kw)
        return _Checkout()

    card = m.app.test_client()
    card.environ_base["REMOTE_ADDR"] = GUEST_IP
    card_mail = MAIL + "card@example.invalid"
    page_c = card.get(plans[0]).get_data(as_text=True)
    form_c = _party_form(page_c)
    data_c = fill(form_c, dict(answers, guest_email=card_mail, guest_last="Card"))
    was_enabled, was_create = m.stripe_enabled, m.stripe.checkout.Session.create
    m.stripe_enabled = lambda: True
    m.stripe.checkout.Session.create = create
    try:
        out = card.post("/book/party", data=data_c)
    finally:
        m.stripe_enabled, m.stripe.checkout.Session.create = was_enabled, was_create
    s.check("one Checkout Session", len(calls) == 1 and out.status_code == 303, detail=str(out.status_code))
    if not calls:
        return
    kw = calls[0]
    meta = kw["metadata"]
    lines = m.unpack_party_rooms(meta.get("party_rooms", ""))
    s.check("for both rooms", meta.get("kind") == "room_party" and [x["room_id"] for x in lines] == [A_id, B_id],
            detail=str(meta.get("party_rooms")))
    charged = sum(li["price_data"]["unit_amount"] * li["quantity"] for li in kw["line_items"])
    s.check("its lines add up to what each room is charged", charged == round(sum(x["charge"] for x in lines) * 100),
            detail=f"{charged} vs {[x['charge'] for x in lines]}")
    s.check("the payment is labelled with both rooms and the first reference",
            lines and lines[0]["reference"] in kw["payment_intent_data"]["description"]
            and " + " in kw["payment_intent_data"]["description"])
    s.check("nothing is written before they pay", not conn.execute(
        "SELECT 1 FROM bookings WHERE guest_email = ?", (card_mail,)).fetchone())
    back = card.get("/book/stripe-cancel?party=1")
    s.check("cancelling at the card page goes back to the party's form",
            back.status_code == 302 and "/book/party?" in back.headers.get("Location", ""),
            detail=back.headers.get("Location", ""))
    again = card.get(back.headers["Location"]).get_data(as_text=True)
    s.check("filled in as they left it", f'value="{card_mail}"' in again and "Card" in again)

    s.section("The payment writes both rooms, each with its share")
    amount = charged
    session = {"id": "cs_test_zzparty_p1", "payment_intent": "pi_zzparty_p1", "amount_total": amount,
               "payment_status": "paid", "metadata": dict(meta)}
    del sent[:]
    with m.app.test_request_context("/"):
        token = m.create_party_from_stripe_session(conn, session)
        token2 = m.create_party_from_stripe_session(conn, session)
    told = [x[1] for x in sent if x[1].startswith(("Booked — two rooms", "Needs you — two rooms"))]
    s.check("the house hears once, though the payment was written up twice", len(told) == 1, detail=str(told))
    paid = conn.execute("SELECT * FROM bookings WHERE guest_email = ? ORDER BY id", (card_mail,)).fetchall()
    s.check("two bookings, written once though asked twice (the success page and the webhook)",
            len(paid) == 2 and token and token == token2, detail=str(len(paid)))
    if len(paid) != 2:
        return
    p1, p2 = paid
    s.check("the first carries the Checkout Session, both the payment",
            p1["stripe_session_id"] == "cs_test_zzparty_p1" and not p2["stripe_session_id"]
            and p1["stripe_payment_intent_id"] == p2["stripe_payment_intent_id"] == "pi_zzparty_p1")
    s.check("one party, both confirmed", p1["party_id"] and p1["party_id"] == p2["party_id"]
            and p1["status"] == p2["status"] == "confirmed")
    rows = conn.execute("SELECT booking_id, amount FROM booking_payments WHERE booking_id IN (?, ?) "
                        "ORDER BY booking_id", (p1["id"], p2["id"])).fetchall()
    s.check("a payment row on each room, its own share, adding up to the charge",
            len(rows) == 2 and round(sum(r["amount"] for r in rows) * 100) == amount
            and abs(rows[1]["amount"] - lines[1]["charge"]) < 0.005,
            detail=str([dict(r) for r in rows]))
    with m.app.test_request_context("/"):
        owed = [m.booking_bill(conn, b["id"])["owed"] for b in paid]
    s.check("and neither room's bill says anything is owed", all(o <= 0.005 for o in owed)
            or any(b["balance_amount"] for b in paid), detail=str(owed))

    s.section("A restart that cut the writing off is finished by the next call")
    conn.execute("DELETE FROM booking_payments WHERE booking_id = ?", (p2["id"],))
    conn.execute("DELETE FROM bookings WHERE id = ?", (p2["id"],))
    conn.commit()
    with m.app.test_request_context("/"):
        m.create_party_from_stripe_session(conn, session)
    paid = conn.execute("SELECT * FROM bookings WHERE guest_email = ? ORDER BY id", (card_mail,)).fetchall()
    s.check("the missing room is written, once, in the party, with its share",
            len(paid) == 2 and paid[1]["party_id"] == paid[0]["party_id"] and conn.execute(
                "SELECT COUNT(*) FROM booking_payments WHERE booking_id = ?", (paid[1]["id"],)).fetchone()[0] == 1)
    if len(paid) != 2:
        return
    p1, p2 = paid

    s.section("A refund of one room goes back for that room's share and no more")
    with m.app.test_request_context("/"):
        items = m.payments_received(conn, "room", p2)
        ceiling = m.refundable_amount(conn, "room", p2)
    s.check("the second room offers its own share back to the card",
            len(items) == 1 and items[0]["card"] == "pi_zzparty_p1"
            and abs(ceiling - lines[1]["charge"]) < 0.005, detail=f"{items} / {ceiling}")
    refunds = []

    class _Refund:
        def __init__(self, **kw):
            refunds.append(kw)
            self.id = f"re_zzparty_{len(refunds)}"

    was_refund, was_enabled = m.stripe.Refund.create, m.stripe_enabled
    m.stripe.Refund.create = lambda **kw: _Refund(**kw)
    m.stripe_enabled = lambda: True
    try:
        with m.app.test_request_context("/"):
            too_much, why, _ids = m.make_refund(conn, "room", p2, ceiling + 1, "Test", method="stripe")
            ok, why2, _ids = m.make_refund(conn, "room", p2, ceiling, "Test", method="stripe")
    finally:
        m.stripe.Refund.create, m.stripe_enabled = was_refund, was_enabled
    s.check("more than its share is refused", not too_much and "more than" in (why or ""), detail=why)
    s.check("its share goes back to the one payment, for that amount",
            ok and len(refunds) == 1 and refunds[0].get("payment_intent") == "pi_zzparty_p1"
            and refunds[0].get("amount") == round(ceiling * 100), detail=f"{why2} {refunds}")
    with m.app.test_request_context("/"):
        first_left = m.refundable_amount(conn, "room", p1)
    s.check("and the first room's share is untouched", abs(first_left - lines[0]["charge"]) < 0.01
            or abs(first_left - (amount / 100 - lines[1]["charge"])) < 0.01, detail=str(first_left))

    s.section("A refund made in Stripe's dashboard on the shared payment asks the owner to look")
    with m.app.test_request_context("/"):
        said = m.record_refund_from_stripe(conn, {"id": "re_zzparty_dash", "status": "succeeded",
                                                  "amount": 1000, "payment_intent": "pi_zzparty_p1",
                                                  "metadata": {}})
    task = conn.execute("SELECT notes FROM tasks WHERE title = ?",
                        ("Check which room a Stripe refund was for (re_zzparty_dash)",)).fetchone()
    s.check("recorded, and a task naming both rooms", said == "recorded" and task is not None
            and p1["reference_code"] in task[0] and p2["reference_code"] in task[0], detail=str(said))


if __name__ == "__main__":
    print(run().report())
