"""Early check-in, asked and answered (owner, 28 November 2026: "we need a way
to approve early check in requests").

Guests could already ask: every form that takes an arrival time offers
"Before 3pm: early check-in, on request", and the public pages promise "we
will do our best". What came in was a phrase in estimated_arrival_time with no
answer, nobody's name on a decision and no way for the guest to hear one.

Checked here, each with a negative control -- a deliberately broken version of
the thing checked, run through the same check, which must fail:

  - WHAT COUNTS AS A REQUEST: the forms' own words, or a time before check-in,
    however the guest wrote it; not a time after it, nor "no early check-in".
  - IT IS FOUND, wherever it was written -- the booking form, the guest's own
    page, the arrival-time box -- and follows the arrival time until somebody
    answers; one asked in words does not.
  - THE ANSWER IS A RECORD: approved at a time, or declined, with who and when,
    a line in the changes log, and the task on the calendar closed at once.
  - INFORMED, NOT ENFORCED: the room the night before, the walk, the rota; a
    time before the previous guest has to be out is warned about and allowed.
  - A DAY'S SET AT ONCE is the same helper, each time, and the report names
    what was not done (bulk_message).
  - THE AGREED HOUR IS WHERE THE ROOM IS PREPARED AND THE GUEST MET: the front
    desk, the arrivals sheet and its checklist, the booking page, the calendar
    (and the Outlook event's start), room checks.
  - STILL WAITING NEAR ARRIVAL: on the owner home and as a watch task, both of
    which close themselves.
  - THE LETTER goes through Guest emails: held while its wording is not
    approved, sent once it is. Nothing reaches anybody: the transport is
    stood in for.
  - BOOKING.COM'S GUESTS ask on their online check-in and are answered the same.
  - NO PRICE: the owner does not charge for it (28 November 2026), so nothing
    a guest or the staff read about it speaks of money -- not a fee, and not
    "free" either.
"""
import ast
import inspect
import os
import re
import textwrap
from datetime import datetime, timedelta, timezone

from _harness import Suite, clients, db, flashes, house_today, free_window, visible_text
import _harness

m = _harness.m
TAG = "ZZECI"
OUTSIDE = "zzeci.guest@example.invalid"


def _cleanup():
    conn = db()
    conn.execute("DELETE FROM early_checkins WHERE booking_id IN "
                 "(SELECT id FROM bookings WHERE reference_code LIKE ?)", (TAG + "%",))
    conn.execute("DELETE FROM early_checkins WHERE ota_reservation_id IN "
                 "(SELECT id FROM ota_reservations WHERE reservation_number LIKE ?)", (TAG + "%",))
    conn.execute("DELETE FROM room_check_items WHERE check_id IN (SELECT id FROM room_checks "
                 "WHERE booking_id IN (SELECT id FROM bookings WHERE reference_code LIKE ?))",
                 (TAG + "%",))
    conn.execute("DELETE FROM room_checks WHERE booking_id IN "
                 "(SELECT id FROM bookings WHERE reference_code LIKE ?)", (TAG + "%",))
    conn.execute("DELETE FROM tasks WHERE booking_id IN "
                 "(SELECT id FROM bookings WHERE reference_code LIKE ?)", (TAG + "%",))
    conn.execute("DELETE FROM tasks WHERE title LIKE ?", (f"%{TAG}%",))
    conn.execute("DELETE FROM shifts WHERE role_note = ?", (TAG,))
    conn.execute("DELETE FROM bookings WHERE reference_code LIKE ?", (TAG + "%",))
    conn.execute("DELETE FROM ota_reservations WHERE reservation_number LIKE ?", (TAG + "%",))
    conn.execute("DELETE FROM audit_log WHERE target LIKE ?", (TAG + "%",))
    conn.execute("DELETE FROM email_outbox WHERE to_address LIKE ?", ("zzeci%",))
    conn.execute("DELETE FROM mail_log WHERE to_address LIKE ?", ("zzeci%",))
    conn.commit()
    conn.close()


def _setting(key, value):
    conn = db()
    if value is None:
        conn.execute("DELETE FROM app_settings WHERE key = ?", (key,))
    else:
        conn.execute("INSERT INTO app_settings (key, value) VALUES (?, ?) "
                     "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
    conn.commit()
    conn.close()


def _stay(conn, ref, room_id, arrive, nights=2, eta=None, status="confirmed", **more):
    cols = {"room_id": room_id, "reference_code": TAG + ref,
            "manage_token": (TAG + "tok" + ref).lower(), "guest_name": f"Ada {TAG}{ref}",
            "guest_email": f"zzeci.{ref.lower()}@example.invalid",
            "guest_phone": "+44 7700 900123", "arrival_date": arrive.isoformat(),
            "departure_date": (arrive + timedelta(days=nights)).isoformat(),
            "party_size": 2, "status": status, "total_price": 300,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "estimated_arrival_time": eta}
    cols.update(more)
    conn.execute(f"INSERT INTO bookings ({', '.join(cols)}) VALUES "
                 f"({', '.join('?' * len(cols))})", tuple(cols.values()))
    conn.commit()
    return conn.execute("SELECT * FROM bookings WHERE reference_code = ?",
                        (TAG + ref,)).fetchone()


def _ota(conn, ref, room_id, arrive, nights=2, eta=None):
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """INSERT INTO ota_reservations (reservation_number, status, guest_name, arrival_date,
               departure_date, room_id, guests, first_seen_at, updated_at,
               estimated_arrival_time, guest_email)
           VALUES (?, 'confirmed', ?, ?, ?, ?, 2, ?, ?, ?, ?)""",
        (TAG + ref, f"Bea {TAG}{ref}", arrive.isoformat(),
         (arrive + timedelta(days=nights)).isoformat(), room_id, now, now, eta,
         f"zzeci.{ref.lower()}@example.invalid"))
    conn.commit()
    return conn.execute("SELECT * FROM ota_reservations WHERE reservation_number = ?",
                        (TAG + ref,)).fetchone()


def _req(conn, booking_id=None, ota_id=None):
    if booking_id:
        return conn.execute("SELECT * FROM early_checkins WHERE booking_id = ?",
                            (booking_id,)).fetchone()
    return conn.execute("SELECT * FROM early_checkins WHERE ota_reservation_id = ?",
                        (ota_id,)).fetchone()


def _rooms(conn, n):
    rows = conn.execute("SELECT id, name FROM rooms WHERE active = 1 ORDER BY id").fetchall()
    return rows[:n]


# ---------------------------------------------------------------------------
# What counts as a request -- the check, written so a broken reader can be run
# through it too.
READS = [
    ("Before 3pm (early check-in requested)", True),
    ("12:00 – 13:00", True),
    ("2pm-3pm", True),
    ("2-3pm", True),
    ("14h30", True),
    ("around noon", True),
    ("I'd like an early check-in please", True),
    ("3pm-4pm", False),
    ("After 10pm", False),
    ("around 3pm", False),
    ("12 May, arriving 17:00", False),
    ("No early check-in needed", False),
    ("", False),
    (None, False),
]


_OPEN = []


def _reads_requests(fn):
    return [(text, want) for text, want in READS if bool(fn(text)) != want]


# ---------------------------------------------------------------------------
# No price. Asked on 28 November 2026 whether early check-in is charged for,
# the owner said "no i dont". So no word a guest reads about it -- or that a
# member of staff reads out to one -- speaks of money: not a fee, and not
# "free" either, which promises the same thing from the other side. English,
# French and Spanish, since the guest's page is in all three.
MONEY = re.compile(
    r"€|£|\$\s?\d|\b(?:eur|euros?|charge[sd]?|charging|fees?|costs?|costing|"
    r"pric(?:e[sd]?|ing)|pa(?:y|ys|id|ying|yable|yment)|supplements?|surcharges?|free|"
    r"complimentary|invoice[sd]?|bill(?:ed)?|gratuite?s?|frais|co[uû]ts?|prix|"
    r"suppl[ée]ments?|payante?s?|payer|gratis|costes?|precios?|cargos?|suplementos?|"
    r"tarifas?|pagar|pagos?)\b", re.I)

# Planted in each set of words below, to prove its check can fail.
PLANTED = "Early check-in is free of charge."


def _money_words(texts):
    """[(where, word, the words either side)] for every word about money."""
    found = []
    for where, text in texts:
        for hit in MONEY.finditer(text or ""):
            found.append((where, hit.group(0),
                          " ".join(text[max(0, hit.start() - 40):hit.end() + 40].split())))
    return found


def _caught(texts, planted):
    """The words found once `planted` is added to `texts`. Only the planted
    sentence's own, in order, if the rest is clean -- so a control passes only
    when the reader catches the plant AND the real words were clean."""
    return [h[1] for h in _money_words(list(texts) + [("planted", planted)])]


def _element(html, marker, tag="div"):
    """The element whose opening tag carries `marker`, to its own closing tag."""
    at = html.find(marker)
    if at < 0:
        return ""
    start = html.rfind("<" + tag, 0, at + len(tag) + 1)
    depth = 0
    for hit in re.finditer(rf"<{tag}\b|</{tag}>", html[start:]):
        depth += -1 if hit.group(0).startswith("</") else 1
        if depth == 0:
            return html[start:start + hit.end()]
    return html[start:]


def _strings_in(fn):
    """The words a function can say: its string constants, the fixed parts of
    its f-strings included; its docstring and comments not."""
    tree = ast.parse(textwrap.dedent(inspect.getsource(fn)))
    body = tree.body[0].body
    doc = (body[0].value if body and isinstance(body[0], ast.Expr)
           and isinstance(body[0].value, ast.Constant) else None)
    return [n.value for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and n is not doc]


def _flat(v):
    """Every string in a constant, however nested."""
    if isinstance(v, str):
        return [v]
    if isinstance(v, dict):
        return [x for k, val in v.items() for x in _flat(k) + _flat(val)]
    if isinstance(v, (list, tuple, set, frozenset)):
        return [x for val in v for x in _flat(val)]
    return []


def run():
    s = Suite("Early check-in, asked and answered")
    oc, ec, owner, emp = clients()
    _cleanup()
    conn = db()
    keep = {k: (r["value"] if r else None) for k in ("guest_mail_live", "guest_emails_on")
            for r in [conn.execute("SELECT value FROM app_settings WHERE key = ?",
                                   (k,)).fetchone()]}
    approvals = [dict(r) for r in conn.execute("SELECT * FROM guest_letter_approvals")]
    conn.close()
    sent = []
    was = (m.send_email_via_resend, m.resend_enabled, m.guest_letter_held_why)
    m.resend_enabled = lambda: True
    m.send_email_via_resend = (
        lambda to, subj, body, ics=None, name=None, html=None, reply_to=None, **kw:
        (sent.append({"to": to, "subject": subj, "body": body}), (True, None))[1])
    try:
        _checks(s, oc, ec, owner, sent)
    finally:
        # A check that crashes mid-write leaves its connection holding the
        # lock, and everything below would wait on it.
        for c in _OPEN:
            try:
                c.rollback()
                c.close()
            except Exception:
                pass
        del _OPEN[:]
        (m.send_email_via_resend, m.resend_enabled, m.guest_letter_held_why) = was
        for k, v in keep.items():
            _setting(k, v)
        conn = db()
        conn.execute("DELETE FROM guest_letter_approvals")
        for a in approvals:
            conn.execute("INSERT INTO guest_letter_approvals (letter_key, wording_hash, "
                         "approved_at, approved_by_user_id) VALUES (?, ?, ?, ?)",
                         (a["letter_key"], a["wording_hash"], a["approved_at"],
                          a["approved_by_user_id"]))
        conn.commit()
        conn.close()
        _cleanup()
    return s


def _checks(s, oc, ec, owner, sent):
    today = house_today()
    letters_out = []      # every letter that reached a guest, read again under No price

    # -----------------------------------------------------------------
    s.section("What counts as a request")
    wrong = _reads_requests(m.eta_asks_early)
    s.check("the forms' words, a time before check-in however written; not after it",
            not wrong, detail=str(wrong))
    s.check("negative control: a reader that only knows clock times misses the forms' words",
            bool(_reads_requests(lambda t: (m.clock_minutes(t) or 9999) < 900)))
    s.check("12.30pm is half past twelve, 12am is midnight, 13pm is no time",
            m.clock_minutes("12.30pm") == 750 and m.clock_minutes("12am") == 0
            and m.clock_minutes("13pm") is None)
    s.check("a time box's value or a typed time is read as HH:MM",
            m.agreed_time_from("12:00") == "12:00" and m.agreed_time_from("11h30") == "11:30"
            and m.agreed_time_from("") is None)

    conn = db()
    _OPEN.append(conn)
    room_a, room_b = _rooms(conn, 2)
    win = free_window(room_a["id"], 5, after_days=150, clear_of_ateliers=True)
    win_b = free_window(room_b["id"], 4, after_days=150, clear_of_ateliers=True)
    if not (win and win_b):
        s.check("found free nights to work in", False)
        return
    arrive = win + timedelta(days=2)
    arrive_b = win_b + timedelta(days=1)

    # -----------------------------------------------------------------
    s.section("Found wherever it was written, and following the arrival time")
    anon = m.app.test_client()

    def book_on_the_site(name, email, when):
        anon.post(f"/book/{room_b['id']}", data={
            "arrival_date": when.isoformat(),
            "departure_date": (when + timedelta(days=2)).isoformat(),
            "guest_name": name, "guest_email": email, "party_size": "2",
            "guests_under_18": "0", "special_requests": "", "agree_terms": "on",
            **dict(_harness.BOOKING_DETAILS,
                   estimated_arrival_time="Before 3pm (early check-in requested)")})
        return conn.execute("SELECT * FROM bookings WHERE guest_email = ?", (email,)).fetchone()

    site_win = free_window(room_b["id"], 3, after_days=230, clear_of_ateliers=True)
    form_stay = book_on_the_site(f"Cleo {TAG}FORM", "zzeci.form@example.invalid", site_win)
    r = _req(conn, form_stay["id"]) if form_stay else None
    s.check("choosing it on the booking form is a request at once, said as from the form",
            r is not None and r["state"] == "asked" and r["asked_via"] == "the booking form"
            and r["from_arrival_time"] == 1,
            detail=str(dict(r) if r else ("no booking" if not form_stay else "no request")))
    real_sync = m.sync_early_checkins
    m.sync_early_checkins = lambda *a, **k: 0
    try:
        site_win2 = free_window(room_b["id"], 3, after_days=260, clear_of_ateliers=True)
        form2 = book_on_the_site(f"Cleo {TAG}FORM2", "zzeci.form2@example.invalid", site_win2)
    finally:
        m.sync_early_checkins = real_sync
    s.check("negative control: with nothing finding it, the same booking has no request",
            form2 is not None and _req(conn, form2["id"]) is None)
    conn.execute("DELETE FROM early_checkins WHERE booking_id IN (SELECT id FROM bookings "
                 "WHERE guest_email IN (?, ?))",
                 ("zzeci.form@example.invalid", "zzeci.form2@example.invalid"))
    conn.execute("DELETE FROM booking_extras WHERE booking_id IN (SELECT id FROM bookings "
                 "WHERE guest_email IN (?, ?))",
                 ("zzeci.form@example.invalid", "zzeci.form2@example.invalid"))
    conn.execute("DELETE FROM bookings WHERE guest_email IN (?, ?)",
                 ("zzeci.form@example.invalid", "zzeci.form2@example.invalid"))
    conn.commit()

    b1 = _stay(conn, "B1", room_a["id"], arrive, eta="12:30")
    m.sync_early_checkins(conn)
    r = _req(conn, b1["id"])
    s.check("a typed time before check-in is a request, waiting",
            r is not None and r["state"] == "asked" and r["asked_words"] == "12:30")
    conn.execute("UPDATE bookings SET estimated_arrival_time = '5pm-6pm' WHERE id = ?", (b1["id"],))
    conn.commit()
    m.sync_early_checkins(conn)
    s.check("moving it past check-in before anybody answers withdraws it",
            _req(conn, b1["id"])["state"] == "withdrawn")
    conn.execute("UPDATE bookings SET estimated_arrival_time = 'Before 3pm (early check-in "
                 "requested)' WHERE id = ?", (b1["id"],))
    conn.commit()
    m.sync_early_checkins(conn)
    r = _req(conn, b1["id"])
    s.check("choosing early again asks again", r["state"] == "asked"
            and "early check-in" in r["asked_words"])

    # Their own booking page.
    b2 = _stay(conn, "B2", room_b["id"], arrive_b, eta="6pm-7pm")
    page = oc.get(f"/book/manage/{b2['manage_token']}").get_data(as_text=True)
    s.check("the guest's page offers to ask", "Ask for an early check-in" in page)
    oc.post(f"/book/manage/{b2['manage_token']}",
            data={"action": "early_checkin", "early_words": "about midday"})
    r = _req(conn, b2["id"])
    s.check("asking from their page is a request in their words, not tied to the time",
            r is not None and r["state"] == "asked" and r["asked_words"] == "about midday"
            and r["asked_via"] == "their booking page" and r["from_arrival_time"] == 0,
            detail=str(dict(r) if r else None))
    m.sync_early_checkins(conn)
    s.check("and their 6pm arrival time does not withdraw it", _req(conn, b2["id"])["state"] == "asked")
    page = oc.get(f"/book/manage/{b2['manage_token']}").get_data(as_text=True)
    s.check("their page says it is asked and they will hear", "You have asked to check in early" in page)
    oc.post(f"/book/manage/{b2['manage_token']}", data={"action": "early_checkin", "withdraw": "1"})
    s.check("they can take it back", _req(conn, b2["id"])["state"] == "withdrawn")
    oc.post(f"/book/manage/{b2['manage_token']}",
            data={"action": "early_checkin", "early_words": "about midday"})
    s.check("and ask again", _req(conn, b2["id"])["state"] == "asked")

    # Written down by the house.
    b3 = _stay(conn, "B3", room_b["id"], arrive_b + timedelta(days=6), eta=None)
    r = oc.post("/admin/early-checkins/record",
                data={"kind": "stay", "stay_id": b3["id"], "words": "11:00, train",
                      "how": "phone"}, follow_redirects=True)
    req3 = _req(conn, b3["id"])
    s.check("a request taken on the telephone is written down, with who wrote it",
            req3 is not None and req3["state"] == "asked"
            and req3["asked_via"] == f"on the telephone, written down by {owner['name']}",
            r, detail=str(dict(req3) if req3 else None))

    # -----------------------------------------------------------------
    s.section("Informed: the room the night before, the walk, the rota")
    prev = _stay(conn, "P1", room_a["id"], arrive - timedelta(days=2), nights=2, eta=None)
    conn.execute("INSERT INTO shifts (user_id, shift_date, start_time, end_time, role_note, "
                 "created_at) VALUES (?, ?, '09:00', '17:00', ?, ?)",
                 (owner["id"], arrive.isoformat(), TAG, datetime.now(timezone.utc).isoformat()))
    chk = conn.execute(
        "INSERT INTO room_checks (room_id, booking_id, for_date, checked_by_user_id, "
        "checked_at) VALUES (?, ?, ?, ?, ?)",
        (room_a["id"], b1["id"], arrive.isoformat(), owner["id"],
         datetime.now(timezone.utc).isoformat())).lastrowid
    conn.execute("INSERT INTO room_check_items (check_id, what, passed) VALUES (?, ?, 0)",
                 (chk, f"Hot water runs hot {TAG}"))
    conn.commit()
    page = oc.get(f"/admin/bookings/{b1['id']}").get_data(as_text=True)
    text = visible_text(page)
    s.check("the booking page has the early check-in panel, waiting",
            'id="early-checkin"' in page and "Nobody has answered yet" in text)
    s.check("it says who is in the room the night before and when they must be out",
            f"Ada {TAG}P1 ({TAG}P1) is in the room the night before and leaves that morning, "
            f"by {m.CHECK_OUT_TIME}" in text, detail=text[:300])
    s.check("it says what the last walk of the room found",
            f"thing wrong (Hot water runs hot {TAG})" in text)
    with m.app.test_request_context("/"):
        panel = m.early_checkin_panel(conn, "stay", m._stay_row(conn, b1["id"]))
        pic = panel["picture"]
        warns_10 = m.early_checkin_warnings(pic, "10:00")
        warns_12 = m.early_checkin_warnings(pic, "12:00")
    s.check("10:00 is warned about: before the guest the night before has to be out",
            any(lvl == "warn" and "has to be out" in w for lvl, w in warns_10), detail=str(warns_10))
    s.check("12:00 is not, and says the time left to turn the room round and who is on",
            not any("has to be out" in w for _l, w in warns_12)
            and any(w.startswith("That leaves 1 hour between their check-out")
                    for _l, w in warns_12)
            and any(lvl == "ok" and "On the rota at 12:00" in w for lvl, w in warns_12),
            detail=str(warns_12))
    s.check("negative control: a warner that says nothing fails the same check",
            not any(lvl == "warn" and "has to be out" in w
                    for lvl, w in (lambda p, at: [])(pic, "10:00")))
    with m.app.test_request_context("/"):
        panel_b = m.early_checkin_panel(conn, "stay", m._stay_row(conn, b2["id"]))
    s.check("a room nobody is in the night before says so",
            any("Nobody is in the room the night before" in w
                for _l, w in panel_b["picture"]["facts"]), detail=str(panel_b["picture"]["facts"]))

    # -----------------------------------------------------------------
    s.section("The answer is a record, and warns rather than refuses")
    _setting("guest_mail_live", "1")
    _setting("guest_emails_on", "0")
    m.guest_letter_held_why = _harness.REAL_GUEST_LETTER_HELD_WHY
    req1 = _req(conn, b1["id"])
    del sent[:]
    r = oc.post(f"/admin/early-checkins/{req1['id']}/answer",
                data={"decision": "approve", "agreed_time": "10:00", "note": f"bags in the hall {TAG}",
                      "tell_guest": "1", "back": "booking"}, follow_redirects=True)
    after = _req(conn, b1["id"])
    said = " ".join(flashes(r))
    s.check("approved at 10:00 although that is before the room is empty: warned, not refused",
            after["state"] == "approved" and after["agreed_time"] == "10:00"
            and "has to be out" in said, r, detail=said)
    s.check("with who decided and when, and the house's note",
            after["decided_by_user_id"] == owner["id"] and after["decided_at"]
            and after["note"] == f"bags in the hall {TAG}")
    s.check("and a line in the changes log",
            conn.execute("SELECT 1 FROM audit_log WHERE action = 'early_checkin_approved' "
                         "AND target = ?", (TAG + "B1",)).fetchone() is not None)
    held = conn.execute("SELECT * FROM email_outbox WHERE to_address = ? AND sent_at IS NULL",
                        (b1["guest_email"],)).fetchall()
    s.check("the letter is held at Guest emails while the wording is not approved",
            not sent and held and "guest emails are off" in (held[-1]["reason"] or "")
            and after["told"] == "held", detail=str([dict(h) for h in held]))
    s.check("and the page says so", "held at Guest emails" in said, detail=said)
    s.check("the held letter is the approval letter, filled in",
            held and held[-1]["subject"].startswith("Early check-in on ")
            and "10am" in (held[-1]["body"] or "") and "{agreed_time}" not in (held[-1]["body"] or ""),
            detail=(held[-1]["body"] if held else ""))
    ge = oc.get("/admin/guest-emails").get_data(as_text=True)
    s.check("Guest emails lists both letters, to approve",
            "Rooms: Early check-in approved" in ge and "Rooms: Early check-in not possible" in ge)

    # The wording approved and the switch on: it goes.
    with m.app.test_request_context("/"):
        for key in m.EARLY_CHECKIN_LETTERS.values():
            conn.execute("INSERT OR REPLACE INTO guest_letter_approvals (letter_key, wording_hash, "
                         "approved_at, approved_by_user_id) VALUES (?, ?, ?, ?)",
                         (key, m.letter_wording_hash(conn, key),
                          datetime.now(timezone.utc).isoformat(), owner["id"]))
    conn.commit()
    _setting("guest_emails_on", "1")
    del sent[:]
    r = oc.post(f"/admin/early-checkins/{req1['id']}/answer",
                data={"decision": "approve", "agreed_time": "12:00", "tell_guest": "1",
                      "back": "booking"}, follow_redirects=True)
    after = _req(conn, b1["id"])
    mine = [x for x in sent if x["to"] == b1["guest_email"]]
    letters_out.extend(mine)
    s.check("changing the time, approved wording and switch on: the guest is sent it",
            after["agreed_time"] == "12:00" and after["told"] == "sent" and len(mine) == 1,
            r, detail=str(sent))
    with m.app.test_request_context("/"):
        titled = m.room_title(room_a["name"], conn)
    s.check("in words: 12pm, the room as the website names it, the house's usual hour",
            mine and "12pm" in mine[0]["body"] and titled in mine[0]["body"]
            and m.CHECK_IN_WORDS in mine[0]["body"], detail=(mine[0]["body"] if mine else ""))
    del sent[:]
    oc.post(f"/admin/early-checkins/{req1['id']}/answer",
            data={"decision": "approve", "agreed_time": "12:00", "tell_guest": "1"})
    s.check("approving the same time again is refused and writes nothing", not sent)
    r = oc.post(f"/admin/early-checkins/{req1['id']}/answer",
                data={"decision": "approve", "agreed_time": m.CHECK_IN_TIME}, follow_redirects=True)
    s.check("a time that is not before check-in is refused, in words",
            any("not before check-in" in f for f in flashes(r)) and _req(conn, b1["id"])["agreed_time"] == "12:00")

    req3 = _req(conn, b3["id"])
    del sent[:]
    r = oc.post(f"/admin/early-checkins/{req3['id']}/answer",
                data={"decision": "decline", "tell_guest": "1"}, follow_redirects=True)
    after3 = _req(conn, b3["id"])
    mine = [x for x in sent if x["to"] == b3["guest_email"]]
    letters_out.extend(mine)
    s.check("declined: recorded, and the guest told their room is ready at the usual hour",
            after3["state"] == "declined" and after3["agreed_time"] is None and mine
            and m.CHECK_IN_WORDS in mine[0]["body"] and "sorry" in mine[0]["body"],
            r, detail=str(mine))
    del sent[:]
    oc.post(f"/admin/early-checkins/{req3['id']}/answer", data={"decision": "reopen"})
    s.check("opened again: waiting, and nobody written to",
            _req(conn, b3["id"])["state"] == "asked" and not sent)
    oc.post(f"/admin/early-checkins/{req3['id']}/answer",
            data={"decision": "approve", "agreed_time": "11:00"})
    s.check("tell the guest unticked: approved, and no letter",
            _req(conn, b3["id"])["state"] == "approved" and not sent
            and not _req(conn, b3["id"])["told"])

    # -----------------------------------------------------------------
    s.section("A day's whole set, through the same helper")
    day = arrive_b + timedelta(days=12)
    d1 = _stay(conn, "D1", room_a["id"], day, eta="Before 3pm (early check-in requested)")
    d2 = _stay(conn, "D2", room_b["id"], day, eta="13:00")
    d3 = _stay(conn, "D3", _rooms(conn, 3)[-1]["id"], day, eta="12:00")
    m.sync_early_checkins(conn)
    # D3 moves their arrival past check-in before anybody answers: withdrawn.
    conn.execute("UPDATE bookings SET estimated_arrival_time = '6pm-7pm' WHERE id = ?", (d3["id"],))
    conn.commit()
    m.sync_early_checkins(conn)
    ids = [_req(conn, x["id"])["id"] for x in (d1, d2, d3)]
    page = oc.get("/admin/early-checkins").get_data(as_text=True)
    s.check("the list draws the day with one button for all of it",
            "Approve all 2" in page and f'value="{ids[0]}"' in page)
    calls = []
    real_decide = m.decide_early_checkin

    def counting(*a, **k):
        calls.append(a[1])
        return real_decide(*a, **k)
    m.decide_early_checkin = counting
    try:
        del sent[:]
        r = oc.post("/admin/early-checkins/bulk",
                    data={"decision": "approve", "agreed_time": "13:00", "tell_guest": "1",
                          "request_ids": [str(i) for i in ids]}, follow_redirects=True)
    finally:
        m.decide_early_checkin = real_decide
    said = " ".join(flashes(r))
    s.check("each one answered by decide_early_checkin, once", calls == ids, detail=str(calls))
    s.check("both waiting ones approved at 13:00",
            all(_req(conn, x["id"])["state"] == "approved" and _req(conn, x["id"])["agreed_time"] == "13:00"
                for x in (d1, d2)))
    s.check("and each logged and told, as one alone would be",
            conn.execute("SELECT COUNT(*) FROM audit_log WHERE action = 'early_checkin_approved' "
                         "AND target IN (?, ?)", (TAG + "D1", TAG + "D2")).fetchone()[0] == 2
            and len([x for x in sent if x["to"] in (d1["guest_email"], d2["guest_email"])]) == 2)
    s.check("the one not done is named, with why, and the message is not a success",
            f"Approved 2 of 3 early check-in requests" in said and f"Ada {TAG}D3" in said
            and "the guest withdrew it" in said, detail=said)
    r = oc.post("/admin/early-checkins/bulk",
                data={"decision": "decline", "request_ids": [str(ids[0]), str(ids[1])]},
                follow_redirects=True)
    said = " ".join(flashes(r))
    s.check("a set that all goes through says so plainly, as a success",
            said.startswith("Declined 2 early check-in requests.")
            and all(_req(conn, x["id"])["state"] == "declined" for x in (d1, d2)), detail=said)
    src = inspect.getsource(m.bulk_answer_early_checkins)

    def same_helper(code):
        return "decide_early_checkin(" in code and "bulk_message(" in code
    s.check("the bulk route calls the single answer's helper and reports by bulk_message",
            same_helper(src))
    s.check("negative control: a bulk route that loops its own update fails that check",
            not same_helper("for rid in ids:\n    conn.execute('UPDATE early_checkins SET "
                            "state = ?', ('approved',))\nflash(f'Approved {n}')"))

    # -----------------------------------------------------------------
    s.section("The agreed hour where the room is prepared and the guest met")
    t1 = _stay(conn, "T1", room_b["id"], today, nights=2, eta="Before 3pm (early check-in requested)")
    m.sync_early_checkins(conn)
    reqt = _req(conn, t1["id"])
    with m.app.test_request_context("/"):
        m.decide_early_checkin(conn, reqt["id"], "approve", agreed_time="12:00",
                               user_id=owner["id"], tell_guest=False)
    desk = oc.get("/admin/desk").get_data(as_text=True)
    s.check("the front desk: the arrival carries the agreed hour",
            "Early check-in 12:00" in desk, detail=visible_text(desk)[:200])
    s.check("and the room card says when it is wanted", "wanted by 12:00" in desk)
    sheet = oc.get("/admin/arrivals").get_data(as_text=True)
    s.check("the arrivals sheet: on the guest's card",
            "early check-in agreed, room ready from 12:00" in sheet)
    s.check("and on the checklist housekeeping ticks", "ready by 12:00: early check-in" in sheet)
    bp = visible_text(oc.get(f"/admin/bookings/{t1['id']}").get_data(as_text=True))
    s.check("the booking page", "Their room is ready from 12:00" in bp)
    rc = oc.get("/admin/room-checks").get_data(as_text=True)
    s.check("room checks: the hour the walk has to be done by", "Wanted by 12:00" in rc)
    with m.app.test_request_context("/"):
        rows = m.build_overview(conn, "day", today)["rows"]
        items = m.house_calendar_items(conn, today, today + timedelta(days=1))
    arrival_row = [x for x in rows if x.get("kind") == "booking" and x.get("id") == t1["id"]
                   and x.get("date") == today.isoformat()]
    s.check("the calendar: on the arrival",
            arrival_row and "early check-in 12:00" in arrival_row[0]["title"]
            and arrival_row[0]["facts"].get("early") == "12:00",
            detail=str([x.get("title") for x in arrival_row]))
    ev = [i for i in items if i["key"] == f"stay:{t1['id']}"]
    s.check("the Outlook calendar's event begins at the agreed hour",
            ev and ev[0]["start"] == f"{today.isoformat()}T12:00:00",
            detail=str([e["start"] for e in ev]))
    cal = oc.get(f"/calendar?view=day&date={today.isoformat()}").get_data(as_text=True)
    s.check("and the calendar's card for the stay", "agreed: room ready from 12:00" in cal)
    # Contrast: the same stay, not agreed, carries none of it.
    conn.execute("UPDATE early_checkins SET state = 'declined', agreed_time = NULL WHERE id = ?",
                 (reqt["id"],))
    conn.commit()
    desk2 = oc.get("/admin/desk").get_data(as_text=True)
    s.check("negative control: declined, the desk shows no agreed hour and says declined",
            "Early check-in 12:00" not in desk2 and "Early check-in declined" in desk2)
    with m.app.test_request_context("/"):
        m.decide_early_checkin(conn, reqt["id"], "approve", agreed_time="12:00",
                               user_id=owner["id"], tell_guest=False)

    # -----------------------------------------------------------------
    s.section("Still waiting near arrival: the owner home and the calendar, closing themselves")
    soon = _stay(conn, "S1", _rooms(conn, 3)[-1]["id"], today + timedelta(days=1),
                 eta="Before 3pm (early check-in requested)")
    far = _stay(conn, "F1", _rooms(conn, 3)[-1]["id"], today + timedelta(days=40),
                eta="Before 3pm (early check-in requested)")
    with m.app.test_request_context("/"):
        warns = m.owner_home_warnings(conn, today)
    mine = [w for w in warns if "early check-in request" in w["title"]]
    s.check("the owner home: a blocker, since they come tomorrow, naming them",
            mine and mine[0]["severity"] == "blocker" and f"Ada {TAG}S1" in mine[0]["detail"],
            detail=str(mine))
    s.check("not the stay forty days off",
            not mine or f"Ada {TAG}F1" not in mine[0]["detail"])
    real_wait = m.early_checkins_waiting
    m.early_checkins_waiting = lambda *a, **k: []
    try:
        with m.app.test_request_context("/"):
            blind = [w for w in m.owner_home_warnings(conn, today)
                     if "early check-in request" in w["title"]]
    finally:
        m.early_checkins_waiting = real_wait
    s.check("negative control: with nothing waiting found, there is no finding", not blind)
    with m.app.test_request_context("/"):
        m.generate_watch_tasks(conn, today)
    title = f"{m.EARLY_CHECKIN_WATCH_PREFIX}Ada {TAG}S1 ({TAG}S1)"
    task = conn.execute("SELECT * FROM tasks WHERE title = ? AND origin = 'watch'",
                        (title,)).fetchone()
    s.check("a watch task, due today (the day before they come)",
            task is not None and task["status"] != "done" and task["due_date"] == today.isoformat(),
            detail=str(dict(task) if task else None))
    with m.app.test_request_context("/"):
        rows = m.build_overview(conn, "day", today)["rows"]
    s.check("on the calendar", any(x.get("kind") == "task" and x.get("title") == title for x in rows))
    req_s = _req(conn, soon["id"])
    oc.post(f"/admin/early-checkins/{req_s['id']}/answer",
            data={"decision": "approve", "agreed_time": "13:30"})
    task = conn.execute("SELECT status FROM tasks WHERE title = ? AND origin = 'watch'",
                        (title,)).fetchone()
    s.check("answered: the task closes at once", task is not None and task["status"] == "done")
    with m.app.test_request_context("/"):
        warns = m.owner_home_warnings(conn, today)
        m.generate_watch_tasks(conn, today)
    s.check("and the finding is gone, so the panel can be empty of it",
            not [w for w in warns if f"Ada {TAG}S1" in (w.get("detail") or "")])
    s.check("and the next run does not raise it again",
            conn.execute("SELECT COUNT(*) FROM tasks WHERE title = ? AND status != 'done'",
                         (title,)).fetchone()[0] == 0)

    # -----------------------------------------------------------------
    s.section("Booking.com's guests")
    o1 = _ota(conn, "O1", room_a["id"], today, nights=1, eta="Before 3pm (early check-in requested)")
    m.sync_early_checkins(conn)
    ro = _req(conn, ota_id=o1["id"])
    s.check("asked on their online check-in: a request on the Booking.com stay",
            ro is not None and ro["state"] == "asked")
    page = oc.get(f"/admin/channel-stays/{o1['id']}").get_data(as_text=True)
    s.check("the Booking.com stay's page has the panel", 'id="early-checkin"' in page
            and "Nobody has answered yet" in visible_text(page))
    del sent[:]
    r = oc.post(f"/admin/early-checkins/{ro['id']}/answer",
                data={"decision": "approve", "agreed_time": "11:30", "tell_guest": "1",
                      "back": "channel"}, follow_redirects=True)
    s.check("approved, and told at the address Booking.com gave",
            _req(conn, ota_id=o1["id"])["state"] == "approved"
            and [x for x in sent if x["to"] == o1["guest_email"]], r, detail=str(sent))
    theirs = [x for x in sent if x["to"] == o1["guest_email"]]
    letters_out.extend(theirs)
    # The house's guest above was written to with the website's title; a
    # Booking.com guest gets the plain name, as every channel_* letter does.
    s.check("their letter names the room plainly, as every letter to a Booking.com guest does",
            theirs and titled != room_a["name"] and room_a["name"] in theirs[0]["body"]
            and titled not in theirs[0]["body"],
            detail=f"plain {room_a['name']!r}, title {titled!r}: "
                   + (theirs[0]["body"] if theirs else "no letter"))
    desk = oc.get("/admin/desk").get_data(as_text=True)
    s.check("the desk shows it on the Booking.com arrival", "Early check-in 11:30" in desk)

    # -----------------------------------------------------------------
    s.section("Who may answer, and the list")
    s.check("a member of staff without the bookings area is turned away",
            ec.get("/admin/early-checkins").status_code in (302, 403))
    lst = oc.get("/admin/early-checkins?state=all&q=" + TAG + "B1").get_data(as_text=True)
    s.check("the list searches and filters with counted chips (list_view)",
            f"Ada {TAG}B1" in lst and "list-toolbar" in lst and f"Ada {TAG}D1" not in lst)
    tables, wraps = lst.count("<table"), lst.count('class="table-wrap"')
    s.check("every table on it sits in a table-wrap", tables >= 1 and tables == wraps,
            detail=f"{tables} tables, {wraps} wraps")

    # -----------------------------------------------------------------
    s.section("No price: the house does not charge for it")
    tdir = os.path.join(m.app.root_path, m.app.template_folder)

    def source(name):
        with open(os.path.join(tdir, name), encoding="utf-8") as fh:
            return fh.read()

    # The letters: as the app holds them, as this database keeps them, and
    # every one that actually went to a guest above.
    keys = tuple(m.EARLY_CHECKIN_LETTERS.values())
    letters = [(f"{k}: {part}", text)
               for k, _label, subject, body in m.DEFAULT_EMAIL_TEMPLATES if k in keys
               for part, text in (("subject", subject), ("body", body))]
    letters += [(f"{r['template_key']} as stored", f"{r['subject']}\n{r['body']}")
                for r in conn.execute("SELECT template_key, subject, body FROM email_templates "
                                      "WHERE template_key IN (?, ?)", keys)]
    letters += [(f"the letter sent to {x['to']}", f"{x['subject']}\n{x['body']}")
                for x in letters_out]
    hits = _money_words(letters)
    s.check("the two letters say nothing of money: as written, as stored, and as sent",
            len([w for w, _t in letters if ": " in w]) == 4 and len(letters_out) >= 3
            and not hits, detail=str(hits[:5]) or f"{len(letters_out)} letters sent")
    s.check("negative control: a letter that says it is free of charge is caught, and only it",
            _caught(letters, PLANTED) == ["free", "charge"])

    # The guest's own page in each state it can be in, and what it says back
    # when they ask or take it back; the forms' and the arrival card's lines;
    # then all of the page's words as French and Spanish guests read them.
    gwin = free_window(room_b["id"], 14, after_days=320, clear_of_ateliers=True)
    if not gwin:
        s.check("found free nights for the guest's page", False)
        conn.close()
        return
    n1, n2, n3, n4 = (_stay(conn, f"N{i}", room_b["id"], gwin + timedelta(days=3 * (i - 1)))
                      for i in (1, 2, 3, 4))
    pages, said = {}, []

    def guest_page(n):
        return oc.get(f"/book/manage/{n['manage_token']}").get_data(as_text=True)

    def ask(n, **extra):
        said.extend(flashes(oc.post(f"/book/manage/{n['manage_token']}",
                                    data={"action": "early_checkin", "early_words": "about noon",
                                          **extra}, follow_redirects=True)))

    pages["nothing asked"] = guest_page(n1)
    for n in (n2, n3, n4):
        ask(n)
    pages["asked"] = guest_page(n4)
    oc.post(f"/admin/early-checkins/{_req(conn, n2['id'])['id']}/answer",
            data={"decision": "approve", "agreed_time": "13:00"})
    oc.post(f"/admin/early-checkins/{_req(conn, n3['id'])['id']}/answer",
            data={"decision": "decline"})
    pages["approved"], pages["declined"] = guest_page(n2), guest_page(n3)
    ask(n2)                       # already agreed
    ask(n4, withdraw="1")         # taken back
    blocks = {k: visible_text(_element(v, 'class="g-mb-early"')) for k, v in pages.items()}
    guest = [(f"their page, {k}", v) for k, v in blocks.items()]
    guest += [("what their page said back", x) for x in said]
    for name in ("book_room.html", "booking_finish.html", "stay_checkin.html",
                 "channel_checkin.html", "_arrival_card.html", "_guest_timeline.html"):
        guest += [(name, line) for line in source(name).splitlines()
                  if "early check" in line.lower()]
    mb = source("manage_booking.html")
    mb = mb[mb.index("EARLY CHECK-IN (28 November 2026)"):]
    mb = mb[:mb.index("{% endif %}\n</div>")]
    words = re.findall(r"t\('((?:[^'\\]|\\.)*)'", mb) + said
    for lang, table in (("French", m.translations.FR), ("Spanish", m.translations.ES)):
        guest += [(f"{lang}: {w}", table.get(w, "")) for w in words]
    hits = _money_words(guest)
    s.check("the guest's page says nothing of money, in any state, in any of its languages",
            all(blocks.values()) and len(said) == 5 and not hits,
            detail=str(hits[:5]) or str({k: bool(v) for k, v in blocks.items()}) + str(said))
    s.check("negative control: their page saying it is free of charge is caught, and only it",
            _caught(guest, PLANTED) == ["free", "charge"])
    fr_planted = "L’arrivée anticipée est gratuite, sans frais."
    s.check("negative control: and in French",
            _caught(guest, fr_planted) == ["gratuite", "frais"])

    # The staff side: the panel on a stay in each state, the list, both of its
    # templates whole (the script that redraws the warnings included), every
    # word the app's early check-in code can say, Guest emails' notes on the
    # two letters, and the lines that put the agreed hour on the desk, the
    # sheet, the calendar and the checks.
    n5 = _stay(conn, "N5", room_b["id"], gwin + timedelta(days=12),
               eta="Before 3pm (early check-in requested)")
    m.sync_early_checkins(conn)
    staff = []
    for label, n in (("nothing asked", n1), ("approved", n2), ("declined", n3),
                     ("withdrawn", n4), ("waiting", n5)):
        panel = visible_text(_element(oc.get(f"/admin/bookings/{n['id']}").get_data(as_text=True),
                                      'id="early-checkin"', "section"))
        staff.append((f"the panel, {label}", panel))
    listed = oc.get(f"/admin/early-checkins?state=all&q={TAG}N").get_data(as_text=True)
    staff.append(("the list", visible_text(_element(listed, "<main", "main"))))
    staff += [(name, source(name)) for name in ("_early_checkin.html", "early_checkins.html")]
    code = [f for name, f in vars(m).items()
            if inspect.isfunction(f) and getattr(f, "__module__", "") == m.__name__
            and ("early_checkin" in name or name == "gap_words")]
    for f in code:
        staff += [(f.__name__, t) for t in _strings_in(f)]
    staff += [(name, t) for name, v in vars(m).items() if name.startswith("EARLY_CHECKIN")
              for t in _flat(v)]
    staff += [(f"Guest emails on {k}", t) for k in keys
              for t in _flat(m.EMAIL_TEMPLATE_INFO.get(k)) + _flat(m.LETTER_TRIGGERS.get(k))]
    with open(m.__file__, encoding="utf-8") as fh:
        staff += [("app.py", line) for line in fh
                  if "early check-in" in line.lower() and not line.lstrip().startswith("#")]
    for name in ("front_desk.html", "arrivals_sheet.html", "room_checks.html",
                 "admin_booking.html", "channel_stay.html", "_stay_bits.html"):
        staff += [(name, line) for line in source(name).splitlines() if "early" in line.lower()]
    hits = _money_words(staff)
    panels = [t for w, t in staff if w.startswith("the panel, ")]
    s.check("the staff pages say nothing of money: panels, list, the code's words, the notes",
            all(panels) and len(code) >= 20 and not hits,
            detail=str(hits[:5]) or f"{len(code)} functions; panels {[bool(p) for p in panels]}")
    s.check("negative control: a warning that names a supplement is caught, and only it",
            _caught(staff, "A €20 supplement applies.") == ["€", "supplement"])

    conn.close()


if __name__ == "__main__":
    print(run().report())
