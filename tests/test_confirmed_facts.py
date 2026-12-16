"""What the owner has confirmed about the house, held to across every template.

The design side keeps a FACT LEDGER: every claim the site makes about the
property, one line each, so that the wrong ones are caught on purpose rather
than by chance. Two were found by chance first — one dog, not two; ten acres,
not six — and then this round found the same wrong facts again in the NINE
PARTIALS the design side cannot see, because a ledger kept in a text file is
checked by whoever happens to read it.

So the parts the owner has confirmed are checks, and a handover that brings a
retired claim back is named by file.

  THE ANIMALS. Bruce, our French bulldog. No second dog and no chickens —
  which the site had printed in three places, one of them the allergy line on
  the booking form. And no cats on the site at all (the owner's standing rule,
  12 Dec 2026): the line had said "and four cats" since October.

  THE ESTATE. Ten acres, about four hectares. Not six, not 2.4, and not "six
  hectares" in French either.

  THE STAIRS. Every bedroom is reached by stairs, the one on the ground floor
  included (z28, 17 October 2026), and nothing may call a room step-free.
  Before z28: every bedroom upstairs and every bathroom downstairs.
  This is the one that costs somebody something. The house told an arriving
  guest "tell us if the staircase is a problem and we will put you on the
  ground floor" — to precisely the guest who needs that promise kept, about a
  floor with no bedroom on it. And it described private bathrooms as "along
  the corridor", when they are a flight of stairs away at three in the
  morning.

  AND THE ROOM THAT IS CHEAPEST. Tilleul was called "the least expensive way
  into" the house, at €240, beside Cerise at €220.

Checked on the SOURCE, with comments stripped, because partials are where
these hide: a claim in a macro nothing currently calls is a claim the next
page to call it will print.
"""
import glob
import io
import os
import re
from datetime import timedelta

from _harness import Suite, clients, db
import _harness

m = _harness.m
TAG = "ZZFACT"

# Retired claims. Each is something the site said that the owner has said is
# not so. Lower-case, matched on words.
RETIRED = {
    # ariege@ was here from 12 October ("nothing to ariege@") until 15 October,
    # when the owner brought it back for general enquiries (handovers z21, z22).
    "six acres": "ten acres, about four hectares",
    "2.4 hectares": "about four hectares",
    "six hectares": "about four hectares",
    "two dogs": "one dog, Bruce",
    "six cats": "no cats on the site: Bruce alone (owner, 12 Dec 2026)",
    "four cats": "no cats on the site: Bruce alone (owner, 12 Dec 2026)",
    "cats live": "no cats on the site: Bruce alone (owner, 12 Dec 2026)",
    "chickens": "there are none",
    "put you on the ground floor": "the one room on the ground floor is still reached by stairs",
    "along the corridor": "the bathrooms are downstairs",
    # 2 October: the design side wrote "tennis or padel" into the free-time
    # copy. There is no padel court -- padel needs a walled court of its own.
    # Guests play pickleball on the tennis court with the house's racquets;
    # the court has NO pickleball lines (owner, 3 October), so "a pickleball
    # court" is as wrong as a padel one. tools/repair_handover.py rewrites
    # both on install; these name any that get past it.
    "padel": "no padel court; pickleball is played on the tennis court",
    "pickleball court": "no pickleball court or lines; guests play it on the "
                        "tennis court with the house's racquets",
    "lined for pickleball": "the tennis court has no pickleball lines",
    # 9 October, the owner, and not for the first time: "I have always said
    # the 5 rooms/rest to come isn't right". About fifty-five rooms may say how
    # big the house is and five bedrooms what a guest can stay in, but never
    # together, never the rest to come, and never why five. The design side's
    # sweep that day missed the Stay page and the availability strip;
    # tools/repair_handover.py now cuts these on install.
    "five of fifty-five": "five bedrooms for guests -- never set against fifty-five",
    "five of about fifty-five": "five bedrooms for guests -- never set against fifty-five",
    "the rest to come": "never the rest to come (owner, 9 October)",
    "rest still to come": "never the rest to come (owner, 9 October)",
    "the rest are waiting": "never the rest to come (owner, 9 October)",
    "work still ahead": "never the rest to come (owner, 9 October)",
    "les autres à venir": "never the rest to come (owner, 9 October)",
    "les autres attendent": "never the rest to come (owner, 9 October)",
    "as the restoration reaches them": "never why five, nor when more will open",
    # 15 October: the Twin Room's two beds are doubles (owner). Its line in
    # room_note came back as "a twin room" in z22 and again in z26;
    # tools/repair_handover.py now rewrites it on install.
    "a twin room, with a private bathroom": "the Twin Room has two double beds",
}
COMMENTS = re.compile(r"\{#.*?#\}|<!--.*?-->", re.S)


def _templates():
    root = os.path.join(_harness.ROOT, "templates")
    for path in sorted(glob.glob(os.path.join(root, "*.html"))):
        with io.open(path, encoding="utf-8", errors="replace") as fh:
            yield os.path.basename(path), COMMENTS.sub("", fh.read()).lower()


def _cleanup():
    conn = db()
    conn.execute("DELETE FROM workshop_sessions WHERE notes = ?", (TAG,))
    conn.execute("DELETE FROM workshops WHERE title LIKE ?", (TAG + "%",))
    conn.execute("DELETE FROM event_inquiries WHERE contact_name LIKE ?", (TAG + "%",))
    conn.execute("DELETE FROM waitlist_entries WHERE email LIKE ?", ("zzfact%",))
    conn.execute("DELETE FROM tasks WHERE title LIKE ?", ("%zzfact%",))
    conn.commit()
    conn.close()


def parse_qs_arrival(card, day):
    """Whether the atelier card offers a stay arriving on `day`."""
    if not day:
        return False
    return ("arrival=%s&" % day.isoformat()) in card.replace("&amp;", "&")


def _atelier(start, days):
    conn = db()
    now = m.datetime.now(m.timezone.utc).isoformat()
    conn.execute("INSERT INTO workshops (title, description, price_per_person, "
                 "active, created_at) VALUES (?, 'x', 100, 1, ?)",
                 (TAG + " atelier", now))
    wid = conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
    conn.execute("INSERT INTO workshop_sessions (workshop_id, start_date, end_date, "
                 "capacity, notes, created_at) VALUES (?, ?, ?, 8, ?, ?)",
                 (wid, start.isoformat(), (start + timedelta(days=days - 1)).isoformat(),
                  TAG, now))
    conn.commit()
    conn.close()


def run():
    s = Suite("What the owner has confirmed about the house")
    _cleanup()
    clients()
    anon = m.app.test_client()

    s.section("No template says what the owner has said is not so")
    pages = list(_templates())
    s.check("there are templates to read", len(pages) > 100, detail=str(len(pages)))
    for claim, truth in RETIRED.items():
        found = [name for name, text in pages if claim in text]
        s.check(f"nothing says \"{claim}\"", not found,
                detail=f"{', '.join(found)} — {truth}")

    s.section("The room data agrees")
    conn = db()
    rooms = conn.execute("SELECT name, floor, price_per_night FROM rooms "
                         "WHERE active = 1").fetchall()
    conn.close()
    # Since 17 October 2026 one room IS on the ground floor: The Twin Room
    # (Ground Floor), z28. It is still reached by stairs. So the fact to hold
    # is no longer "no bedroom down there" but "nothing calls a room step-free",
    # which is the promise the old fault made to the guest who needed it kept.
    grounded = [r["name"] for r in rooms if (r["floor"] or "").lower() == "ground"]
    s.check("no room on sale carries the floor the picker reads as step-free",
            not grounded,
            detail=f"{grounded} — the room picker reads 'ground' and tells a "
                   "guest who said stairs were difficult \"it is on the ground "
                   "floor, so no staircase\"; the ground-floor room is saved as "
                   "'Ground floor' and is still reached by stairs")
    seeded = [row for row in m.ROOM_IDENTITY if (row[6] or "").lower() == "ground"]
    s.check("and nothing seeds one there",
            not seeded,
            detail=f"{[r[1] for r in seeded]} — the rename runs after the seed")
    six = [r for r in m.DEFAULT_ROOMS if "ground" in (r.get("floor") or "").lower()]
    s.check("the ground-floor room is seeded off sale, and says it is reached by stairs",
            len(six) == 1 and six[0].get("active") == 0
            and "still reached by stairs" in six[0]["description"]
            and (six[0].get("floor") or "").lower() != "ground",
            detail=str([(r["name"], r.get("floor"), r.get("active")) for r in six]))
    picker = anon.get("/book").get_data(as_text=True)
    s.check("and the Stay page never says a room has no stairs",
            not re.search(r"(?i)\b(no staircase|no stairs|step[- ]free|without (?:any )?stairs)\b",
                          COMMENTS.sub("", picker)),
            detail="the ground floor is not the same as no stairs")

    s.section("A price comparison in prose names the right room")
    cheapest = min(rooms, key=lambda r: r["price_per_night"] or 1e9)["name"] if rooms else None
    wrong = []
    for name, text in pages:
        for hit in re.finditer(r"least expensive|cheapest|costs least", text):
            window = text[max(0, hit.start() - 400):hit.end() + 80]
            named = [r["name"] for r in rooms if r["name"].lower() in window]
            if named and cheapest and cheapest.lower() not in " ".join(named).lower():
                wrong.append(f"{name}: {named}")
    s.check("no page calls a room the cheapest when another is",
            not wrong, detail=f"{wrong} — the cheapest is {cheapest}")

    s.section("When an atelier is why no room is free, the page says so")
    start = m.house_today() + timedelta(days=500)
    _atelier(start, days=3)
    q = "/book?arrival=%s&departure=%s" % (start.isoformat(),
                                           (start + timedelta(days=1)).isoformat())
    page = anon.get(q).get_data(as_text=True)
    # Since 23 November 2026 the refusal is a card offering the atelier itself
    # (test_atelier_on_your_dates holds the card); the check here is still on
    # the substance -- that the house is held, by what, and when it is free --
    # not on the sentence that used to say it.
    card = re.search(r'<aside class="g-onyour".*?</aside>', page, re.S)
    card = card.group(0) if card else ""
    conn = db()
    row = conn.execute("SELECT start_date, end_date FROM workshop_sessions WHERE notes = ? "
                       "ORDER BY start_date LIMIT 1", (TAG,)).fetchone()
    conn.close()
    dates = m.format_date_range(row["start_date"], row["end_date"]) if row else "?"
    s.check("the refusal names the atelier and its dates",
            TAG + " atelier" in card and dates in card.replace("&amp;", "&"),
            detail="a blind \"no rooms free\" sends somebody away from a house "
                   "that is free the day after")
    # The house is free from the morning the atelier's guests leave: the card
    # offers a stay of the guest's own length from that day.
    after = parse_qs_arrival(card, m.parse_date(row["end_date"]) if row else None)
    s.check("and says when the house is free again", after,
            detail="no stay offered from the day the atelier ends")
    # Back to back: the next one arrives the day this one leaves, so that
    # morning is held too and offering a stay from it would be false.
    _atelier(start + timedelta(days=2), days=2)
    page = anon.get(q).get_data(as_text=True)
    card = re.search(r'<aside class="g-onyour".*?</aside>', page, re.S)
    s.check("but not when the day after is held too",
            card is not None and not parse_qs_arrival(card.group(0), m.parse_date(row["end_date"])),
            detail="two ateliers back to back make that offer a promise the "
                   "house cannot keep")
    _cleanup()
    free = m.house_today() + timedelta(days=520)
    page = anon.get("/book?arrival=%s&departure=%s" % (
        free.isoformat(), (free + timedelta(days=1)).isoformat())).get_data(as_text=True)
    s.check("and says nothing about ateliers when none is the reason",
            'class="g-onyour"' not in page and "atelier has the château" not in page)

    s.section("A guest's own account lists their event enquiries")
    conn = db()
    email = "zzfact.event@example.invalid"
    now = m.datetime.now(m.timezone.utc).isoformat()
    for label, status in (("live", "quoted"), ("gone", "declined")):
        conn.execute(
            """INSERT INTO event_inquiries (event_type, contact_name, contact_email,
                 preferred_date, status, reference_code, manage_token, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            ("Wedding " + label, TAG + " " + label, email,
             (m.house_today() + timedelta(days=200)).isoformat(), status,
             m.make_event_reference_code(), "zzfact" + m.secrets.token_hex(6), now))
    conn.commit()
    stays, dinners, ateliers, events = m.guest_portal_contents(conn, email)
    conn.close()
    kinds = [e["event_type"] for e in events]
    s.check("the enquiry they have is there", "Wedding live" in kinds,
            detail=f"{kinds} — a couple whose only booking was their wedding "
                   "read \"Nothing booked at the moment\"")
    s.check("and one the house declined is not", "Wedding gone" not in kinds,
            detail=str(kinds))

    s.section("The Contact form takes what people actually know")
    # Since z29 ("Write to Us"): no nights and no flexibility on the form, a
    # topic first, and the message required.
    r = anon.post("/contact", data={
        "action": "flexible", "email": "zzfact.flex@example.invalid",
        "name": TAG + " Margot", "rough_month": "", "topic": "private_event",
        "rough_guests": "", "message": "A birthday dinner for my mother, we have not decided when.",
        **_harness.contact_form_fields()},
        follow_redirects=True)
    conn = db()
    row = conn.execute("SELECT * FROM waitlist_entries WHERE email = ?",
                       ("zzfact.flex@example.invalid",)).fetchone()
    task = conn.execute("SELECT title FROM tasks WHERE title LIKE ?",
                        ("%zzfact.flex%",)).fetchone()
    conn.close()
    s.check("an enquiry with no month is accepted", bool(row),
            detail=f"HTTP {r.status_code} — a press or general question should "
                   "not have to pick a month")
    s.check("it says what it is about first, and nothing about nights or guests nobody gave",
            # 24 Nov 2026: the topic is "Private retreat" now (the private page is a private retreat).
            row and (row["notes"] or "").startswith("Private retreat.")
            and "night" not in (row["notes"] or "") and "guest" not in (row["notes"] or ""),
            detail=f"{row['notes'] if row else None!r} -- a blank once arrived as one "
                   "night, then as 'length not decided' and two guests")
    s.check("and the name they gave is kept", row and row["name"] == TAG + " Margot",
            detail=f"{row['name'] if row else None!r}")
    s.check("so the task says who to answer",
            task and "Margot" in task["title"], detail=f"{task['title'] if task else None}")

    s.section("A stay is paid online, and the letter does not argue with itself")
    # The confirmation ends by saying the house only ever takes payment on its
    # own site. {stay_details} is built separately and dropped into the middle
    # of it, and used to say the balance was due on arrival, in cash -- so the
    # one sentence that helps a guest spot a scam was contradicted above it.
    conn = db()
    room = conn.execute("SELECT * FROM rooms WHERE active = 1 "
                        "ORDER BY id LIMIT 1").fetchone()
    day = m.house_today()
    conn.execute(
        """INSERT INTO bookings (room_id, reference_code, manage_token, guest_name,
             guest_email, arrival_date, departure_date, party_size, status,
             total_price, amount_paid, balance_due_date, created_at)
           VALUES (?, ?, ?, ?, 'zzfact@example.invalid', ?, ?, 2, 'confirmed',
                   900, 200, ?, ?)""",
        (room["id"], TAG + "PAY", TAG + "paytok", TAG + " Payer",
         (day + timedelta(days=30)).isoformat(),
         (day + timedelta(days=33)).isoformat(),
         (day + timedelta(days=16)).isoformat(),
         m.utc_now_iso() if hasattr(m, "utc_now_iso") else day.isoformat()))
    conn.commit()
    booking = conn.execute("SELECT * FROM bookings WHERE reference_code = ?",
                           (TAG + "PAY",)).fetchone()
    # An app context: the builder makes the guest's own links with url_for,
    # which is the whole reason the letter can be read without the app.
    with m.app.test_request_context("/"):
        # It answers (context, the figures the caller also needs), so the
        # letter's own merge fields are the first half.
        details = m.room_confirmation_context(
            conn, booking, room["name"])[0]["stay_details"]
    conn.close()
    s.check("the balance is not asked for at the door",
            "on arrival" not in details.lower() and "cash" not in details.lower(),
            detail=details)
    # The MONEY line, not the whole block: "Check in online" sits a few lines
    # below, so searching the block passed with the sentence deleted. The
    # control caught that, which is the only reason it is written this way.
    money_line = next((l for l in details.splitlines()
                       if "to pay" in l.lower()), "")
    s.check("and that line says where to settle it",
            "online" in money_line.lower(), detail=repr(money_line))
    s.check("with the date the house set, so nobody has to work out the day",
            m.format_date_human((day + timedelta(days=16)).isoformat()) in details,
            detail=details)

    # 8 October (owner): "events are more likely to be bank transfer". The
    # anti-scam sentence promises the house never asks for one -- true of a
    # stay and an atelier, not of an event, where this file already says the
    # balance is usually a transfer somebody arranges. On an event letter it
    # would teach a real client to refuse a real request.
    #
    # Both ways in one check: the sentence quietly going missing from the
    # letters it protects is the same kind of silent failure as it appearing
    # where it is false.
    # 25 Nov 2026 (owner, "yes to all"): every stay or atelier letter that
    # takes or acknowledges money, so the payments, statements, a share of the
    # bill and the reserved room too.
    MONEY_LETTERS_THAT_WARN = {
        "room_confirmed", "room_balance_before", "room_balance_after",
        "workshop_confirmed", "workshop_deposit_receipt",
        "workshop_balance_reminder",
        "room_payment_received", "workshop_payment_received", "room_statement",
        "workshop_statement", "room_share_request", "room_reserved",
        # 16 Dec 2026: the same letter for several rooms reserved for one party.
        "room_reserved_party"}
    bodies = {k: b for k, _l, _s, b in m.DEFAULT_EMAIL_TEMPLATES}
    warns = {k for k, b in bodies.items() if m.PAYMENT_SAFETY_LINE in b}
    s.check("no event letter promises the house never asks for a transfer",
            not any(k.startswith("event") for k in warns),
            detail=str(sorted(k for k in warns if k.startswith("event"))))
    s.check("and every stay and atelier money letter still carries it",
            warns == MONEY_LETTERS_THAT_WARN,
            detail="missing %s; unexpected %s"
                   % (sorted(MONEY_LETTERS_THAT_WARN - warns),
                      sorted(warns - MONEY_LETTERS_THAT_WARN)))

    _cleanup()
    return s
