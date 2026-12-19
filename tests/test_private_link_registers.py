"""A private stay's link opens its registration form (owner, 12 Dec 2026).

"get rid of the marketing page... it's meant to be a registration link."

/p/<token> was the public retreat page with its catalogue links taken off: a
photo banner, "Choose your dates", the generic write-up about Mirepoix and the
brocantes, and the form at the bottom behind "Book these dates". But a private
stay is somebody else's party. Its organiser has sold it to their group, and
whoever opens the link has said yes. So the link is the form, as RetreatGuru's
registration link was:

  one date open               the form itself, at /p/<token>, posted back there
  several open                a plain list of dates, each with Register
  none open, or every one full a short page saying so, with "Ask us" -- the
                               link was genuine, so never a 404
  a wrong or retired link     a 404, as before

and every one of them never indexed and never handing its key on in a Referer.

The form, on a private stay, also stops promising what nobody agreed: no
promo box (and no code taken), no "Back to" a page that is gone, no "What you
are booking" unless the stay has its own wording for it, no "you share a room"
unless it pairs its solo guests, and no "move to other dates" when there are
none. And the site names no cats anywhere (the owner's standing rule).

Every "it is not there" below has a page beside it where the same thing IS
there -- the public atelier's form, or the private one with the setting on --
so an absence is never a page that failed to draw. Stripe is stood in for;
nothing leaves the building.
"""
import json
import re
from datetime import timedelta

from _harness import Suite, clients, db, ensure_room, free_window, visible_text, WORKSHOP_DETAILS
import _harness

m = _harness.m
TAG = "ZZPLR"
ORGANISER = f"{TAG} Organiser"
FAKE_URL = "https://checkout.stripe.invalid/c/pay/" + TAG
PROMO = f"{TAG}HALF"
NOINDEX = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]+noindex', re.I)
# What only the old marketing page drew (workshop_detail.html): its banner,
# its dates section and buttons, the day-by-day plan, the generic write-up.
DETAIL_MARKERS = ("Book these dates", "Choose your dates", "Choose Your Stay", 'class="g-hero',
                  "g-journey", "g-sittings-grid", "Mirepoix", "brocante", "Compare the retreats")
SHARE_LINE = "you share a room with another guest travelling solo"
_ip = [0]
_answers = []          # every answer a private link gave, for the headers


class _Made:
    def __init__(self, **kw):
        self.kw = kw
        self.id = f"cs_{TAG}_{len(kw)}_{_ip[0]}"
        self.url = FAKE_URL


class _CardMachine:
    """Stripe answers for the length of one branch, and never actually."""

    def __enter__(self):
        self.sessions = []
        self.saved = (m.stripe_enabled, m.stripe.checkout.Session.create,
                      m.stripe.Customer.create, m.card_from_stripe)
        m.stripe_enabled = lambda: True

        def _session(**kw):
            self.sessions.append(kw)
            return _Made(**kw)

        m.stripe.checkout.Session.create = _session
        m.stripe.Customer.create = lambda **kw: _Made(**kw)
        m.card_from_stripe = lambda ref: None
        return self

    def __exit__(self, *_exc):
        (m.stripe_enabled, m.stripe.checkout.Session.create,
         m.stripe.Customer.create, m.card_from_stripe) = self.saved
        return False


def _cleanup():
    conn = db()
    ids = "(SELECT id FROM workshop_bookings WHERE guest_email LIKE ?)"
    args = (TAG.lower() + "%",)
    for table in ("workshop_transactions", "workshop_booking_guests", "workshop_messages",
                  "workshop_custom_field_responses"):
        conn.execute(f"DELETE FROM {table} WHERE workshop_booking_id IN {ids}", args)
    conn.execute("DELETE FROM workshop_bookings WHERE guest_email LIKE ?", args)
    conn.execute("DELETE FROM workshop_waitlist WHERE email LIKE ?", args)
    conn.execute("""DELETE FROM workshop_sessions WHERE workshop_id IN
                    (SELECT id FROM workshops WHERE title LIKE ?)""", (TAG + "%",))
    conn.execute("DELETE FROM workshops WHERE title LIKE ?", (TAG + "%",))
    conn.execute("DELETE FROM promo_code_redemptions WHERE promo_code_id IN "
                 "(SELECT id FROM promo_codes WHERE code = ?)", (PROMO,))
    conn.execute("DELETE FROM promo_codes WHERE code = ?", (PROMO,))
    conn.execute("DELETE FROM notifications WHERE title LIKE ?", (f"%{TAG}%",))
    conn.execute("DELETE FROM email_outbox WHERE to_address LIKE ?", args)
    conn.execute("DELETE FROM mail_log WHERE to_address LIKE ?", args)
    conn.commit()
    conn.close()


def _workshop(title, *, private=True, supplement=None):
    conn = db()
    conn.execute(
        """INSERT INTO workshops (title, description, price_per_person, default_capacity, active,
           sort_order, created_at, deposit_percent, private_token, organiser_name, single_supplement)
           VALUES (?, '', 3000, 10, 1, 97, ?, 20, ?, ?, ?)""",
        (f"{TAG} {title}", _harness.datetime_now(), m.new_private_token() if private else None,
         ORGANISER if private else None, supplement))
    row = conn.execute("SELECT * FROM workshops WHERE title = ?", (f"{TAG} {title}",)).fetchone()
    conn.commit()
    conn.close()
    return row


def _sitting(workshop_id, start, nights=4, capacity=10):
    conn = db()
    cur = conn.execute(
        """INSERT INTO workshop_sessions (workshop_id, start_date, end_date, capacity, created_at)
           VALUES (?, ?, ?, ?, ?)""",
        (workshop_id, start.isoformat(), (start + timedelta(days=nights)).isoformat(), capacity,
         _harness.datetime_now()))
    conn.commit()
    conn.close()
    return cur.lastrowid


def _set(workshop_id, **cols):
    conn = db()
    conn.execute("UPDATE workshops SET {} WHERE id = ?".format(", ".join(f"{k} = ?" for k in cols)),
                 (*cols.values(), workshop_id))
    conn.commit()
    conn.close()


def _get(client, path):
    r = client.get(path)
    if path.startswith("/p/") and r.status_code != 404:
        _answers.append((f"GET {path}", r))
    return r, r.get_data(as_text=True)


def _post(path, who, extra=None, party=1):
    """Post a registration form as a guest would, from an address of its own."""
    _ip[0] += 1
    data = {"guest_name": f"{TAG} {who}", "guest_email": f"{TAG.lower()}.{who.lower()}@example.invalid",
            "party_size": str(party), "occupancy_type": "double",
            "dietary_notes": "No shellfish", "guest_phone": "+33 6 12 34 56 78",
            **WORKSHOP_DETAILS, **(extra or {})}
    r = m.app.test_client().post(path, data=data, environ_base={"REMOTE_ADDR": f"198.51.100.{_ip[0]}"})
    if path.startswith("/p/"):
        _answers.append((f"POST {path}", r))
    conn = db()
    row = conn.execute("SELECT * FROM workshop_bookings WHERE guest_email = ?",
                       (data["guest_email"],)).fetchone()
    conn.close()
    return r, row


# The site as a guest reaches it, for the anti-forgery check's https rule.
HTTPS = "https://www.chateaugudanes.com"

# Policies that never put a page's path in a Referer sent to another site.
# The ones that send nothing at all are left off on purpose: on https the
# anti-forgery check refuses a post with no Referer.
KEY_SAFE_POLICIES = {"strict-origin", "origin", "same-origin",
                     "strict-origin-when-cross-origin", "origin-when-cross-origin"}


def _referer_under(policy, page_url):
    """The Referer a browser sends when a page posts a form back to its own
    address over https, under that page's Referrer-Policy. None for none."""
    origin = re.match(r"https://[^/]+", page_url).group(0) + "/"
    return {"no-referrer": None, "origin": origin, "strict-origin": origin,
            "same-origin": page_url, "strict-origin-when-cross-origin": page_url,
            "origin-when-cross-origin": page_url, "no-referrer-when-downgrade": page_url,
            "unsafe-url": page_url}.get(policy or "strict-origin-when-cross-origin")


def _main(html):
    return html[html.find("<main"):html.find("</main>")]


def _dates(start, nights=4):
    return m.format_date_range(start.isoformat(), (start + timedelta(days=nights)).isoformat())


def run():
    s = Suite("A private stay's link opens its registration form")
    oc, _ec, _owner, _emp = clients()
    anon = m.app.test_client()
    _cleanup()
    _answers.clear()
    room = ensure_room()
    w0 = free_window(room["id"], 40, after_days=150, clear_of_ateliers=True)

    # Five private stays, each on dates of its own, and a public atelier beside them.
    public = _workshop("Open Atelier", private=False)
    public_sid = _sitting(public["id"], w0 + timedelta(days=300))
    one = _workshop("Four Nights", supplement=800)
    one_start = w0 + timedelta(days=1)
    one_sid = _sitting(one["id"], one_start)
    two = _workshop("Two Weekends")
    two_a, two_b = w0 + timedelta(days=7), w0 + timedelta(days=13)
    sid_a, sid_b = _sitting(two["id"], two_a, nights=3), _sitting(two["id"], two_b, nights=3)
    none = _workshop("Not Yet Dated")
    gone = _workshop("Called Off")
    gone_sid = _sitting(gone["id"], w0 + timedelta(days=19))
    conn = db()
    conn.execute("UPDATE workshop_sessions SET cancelled_at = ? WHERE id = ?",
                 (_harness.datetime_now(), gone_sid))
    conn.commit()
    conn.close()
    full = _workshop("Full House")
    full_sid = _sitting(full["id"], w0 + timedelta(days=25), capacity=1)
    tok = {w["id"]: w["private_token"] for w in (one, two, none, gone, full)}
    link = f"/p/{one['private_token']}"

    # ------------------------------------------------------------------
    s.section("One date open: the link is the form")
    r, page = _get(anon, link)
    s.check("the link answers 200 where it is, never by a redirect", r.status_code == 200,
            detail=f"{r.status_code} {r.headers.get('Location')}")
    s.check("it is the registration form: name, email, and the Pay button",
            'id="workshop_register-form"' in page and 'name="guest_name"' in page
            and 'name="guest_email"' in page and 'id="ws_pay_btn"' in page
            and "Pay &amp; register" in page, detail=visible_text(_main(page))[:200])
    # Read in <main>: the date picker every public page carries is labelled
    # "Choose your dates" for a screen reader, in the frame's script.
    left = [x for x in DETAIL_MARKERS if x in _main(page)]
    s.check("and none of the old marketing page: no banner, no dates section, no write-up",
            _main(page) and not left, detail=str(left))
    s.check("it is that stay's form, its dates and its organiser",
            _dates(one_start) in visible_text(page) and f"Arranged by {ORGANISER}" in visible_text(page))
    form_tag = re.search(r'<form id="workshop_register-form"[^>]*>', page)
    s.check("it posts back to the link itself, not to a numbered address",
            form_tag and "action=" not in form_tag.group(0), detail=form_tag and form_tag.group(0))
    s.check("the key rides in the form, as it always has",
            f'name="k" value="{one["private_token"]}"' in page)
    s.check("and never in a query string on the page",
            f"k={one['private_token']}" not in page and "/workshops/register/" not in page)
    s.check("never indexed: the meta as well as the header", bool(NOINDEX.search(page)))
    # Found while building this (16 Dec 2026): the header's quick booking bar has
    # a party_size of its own, 2 by default, earlier on the page. The form's
    # script read the first by name, so a guest coming alone was shown "Total
    # for 2 guests" and "Pay €1,200" for a €600 deposit. It reads its own by id.
    s.check("the running total reads the form's own party size, not the header bar's",
            "document.getElementById('party_size')" in page
            and """querySelector('[name="party_size"]')""" not in page)

    # ------------------------------------------------------------------
    s.section("The form on a private stay promises only what was agreed")
    _r, pub = _get(anon, f"/workshops/register/{public_sid}")
    old = f"/workshops/register/{one_sid}?k={one['private_token']}"
    _r2, old_page = _get(anon, old)
    for name, html in (("at the link", page), ("at the old ?k= address", old_page)):
        s.check(f"{name}: no promo box", 'name="promo_code"' not in html and "Promo code" not in html)
        s.check(f"{name}: no 'Back to', and the title in the crumbs is not a link",
                "Back to " not in visible_text(html)
                and f'href="{link}"' not in html, detail=visible_text(html)[:120])
        s.check(f"{name}: no 'What you are booking' while the stay has no wording of its own",
                "What You Are Booking" not in html and "a wine tasting" not in html
                and "the classes" not in html)
        s.check(f"{name}: and no 'you share a room' when it does not pair solo guests",
                SHARE_LINE not in html)
    s.check("the public atelier's form still has all four, so their absence above is the stay's",
            'name="promo_code"' in pub and "What You Are Booking" in pub and "a wine tasting" in pub
            and SHARE_LINE in pub and "Compare the retreats" in pub)
    s.check("a room to oneself is still offered on the private stay, priced, without the sharing",
            "take a room to yourself for €800 more" in visible_text(page)
            and 'id="occupancy_solo"' in page)

    _set(one["id"], private_pairs_solo=1,
         private_terms=json.dumps({"included": f"{TAG} three dinners and the picnic",
                                   "children": f"{TAG} adults only", "sharing": ""}))
    _r, page = _get(anon, link)
    text = visible_text(page)
    s.check("with its own wording set, 'What you are booking' shows that wording",
            "What You Are Booking" in page and f"{TAG} three dinners and the picnic" in text
            and f"{TAG} adults only" in text, detail=text[text.find("What You"):][:300])
    s.check("only the rows it has: no empty Sharing row, nothing of the public list",
            "a wine tasting" not in page and "Rooms are arranged for two" not in page
            and not re.search(r"<dt>Sharing</dt>", page) and "Eight and over" not in page)
    s.check("with one date, it does not offer to move to other dates",
            "Move to other dates" not in page)
    s.check("set up to pair solo guests, it says so", SHARE_LINE in page)

    # ------------------------------------------------------------------
    s.section("Several dates: a plain list to choose from")
    two_link = f"/p/{two['private_token']}"
    r, chooser = _get(anon, two_link)
    main = _main(chooser)
    s.check("the link answers 200 with the list, not a form",
            r.status_code == 200 and 'id="workshop_register-form"' not in chooser, detail=str(r.status_code))
    s.check("the title and both sets of dates", f"{TAG} Two Weekends" in visible_text(main)
            and _dates(two_a, 3) in visible_text(main) and _dates(two_b, 3) in visible_text(main))
    s.check("each with its price and its places left",
            visible_text(main).count("€3,000") == 2 and visible_text(main).count("10 places left") == 2,
            detail=visible_text(main))
    want = {f"{two_link}?sitting={sid_a}", f"{two_link}?sitting={sid_b}"}
    got = set(re.findall(r'href="([^"]*\?sitting=\d+)"', chooser))
    s.check("and a Register button for each, on the link's own address", got == want
            and visible_text(main).count("Register") >= 2, detail=f"{got} / {want}")
    s.check("no banner, no write-up, no photographs",
            "<img" not in main and not [x for x in DETAIL_MARKERS if x in main and x != "g-sittings-grid"],
            detail=str([x for x in DETAIL_MARKERS if x in main]))
    s.check("nothing on it leads to the public catalogue",
            not re.search(r'href="(https?://[^/]+)?/(workshops|retreats)\b', chooser))
    r, picked = _get(anon, f"{two_link}?sitting={sid_b}")
    s.check("Register opens that date's form, at the link", r.status_code == 200
            and 'id="workshop_register-form"' in picked and _dates(two_b, 3) in visible_text(picked))
    s.check("whose crumb goes back to the list of dates, as there is one",
            f'href="{two_link}"' in picked)
    _set(two["id"], private_terms=json.dumps({"included": f"{TAG} the lot"}))
    _r, picked = _get(anon, f"{two_link}?sitting={sid_b}")
    s.check("and with other dates to move to, it offers to", "Move to other dates" in picked)
    _r, stale = _get(anon, f"{two_link}?sitting=987654321")
    s.check("a date that is not this stay's gives the list again, not somebody else's form",
            _r.status_code == 200 and 'id="workshop_register-form"' not in stale
            and f"?sitting={sid_a}" in stale)

    # ------------------------------------------------------------------
    s.section("Nothing to register on: said plainly, never a 404")
    for w, why in ((none, "no dates ever set"), (gone, "its only date called off")):
        r, closed = _get(anon, f"/p/{tok[w['id']]}")
        s.check(f"{why}: 200, the 'no dates open' page", r.status_code == 200
                and 'data-closed="no-dates"' in closed and "No dates are open" in visible_text(closed),
                detail=f"{r.status_code} {visible_text(_main(closed))[:160]}")
        s.check(f"{why}: with the way to ask, and no form",
                re.search(r'href="[^"]*/contact[^"]*"[^>]*>Ask us<', closed)
                and 'id="workshop_register-form"' not in closed)
    r, row = _post(f"/p/{full['private_token']}", "Filler")
    s.check("the one place on the full stay is taken through its link",
            row is not None and row["session_id"] == full_sid, detail=str(r.status_code))
    r, closed = _get(anon, f"/p/{full['private_token']}")
    s.check("every place taken: 200, saying so, with 'Ask us'", r.status_code == 200
            and 'data-closed="full"' in closed and "Every place on this stay is taken" in visible_text(closed)
            and ">Ask us<" in closed, detail=f"{r.status_code} {visible_text(_main(closed))[:160]}")
    conn = db()
    conn.execute("UPDATE workshop_sessions SET capacity = 0 WHERE id = ?", (sid_a,))
    conn.commit()
    conn.close()
    _r, chooser = _get(anon, two_link)
    s.check("one of two full: still the list, that date marked full and not offered",
            "Fully booked" in chooser and f"?sitting={sid_a}" not in chooser
            and f"?sitting={sid_b}" in chooser)

    # ------------------------------------------------------------------
    s.section("A wrong or retired link is a 404, as before")
    wrong = one["private_token"][:-1] + ("y" if one["private_token"][-1] == "x" else "x")
    s.check("one character off", anon.get(f"/p/{wrong}").status_code == 404)
    s.check("and the old address with no key", anon.get(f"/workshops/register/{one_sid}").status_code == 404)
    _set(none["id"], active=0)
    s.check("a stay switched off", anon.get(f"/p/{tok[none['id']]}").status_code == 404)
    oc.post(f"/admin/workshops/{gone['id']}/new-link")
    s.check("a link replaced by a new one",
            anon.get(f"/p/{tok[gone['id']]}").status_code == 404)

    # ------------------------------------------------------------------
    s.section("Posting from the link registers exactly as the old address does")
    with _CardMachine() as card:
        r_new, via_link = _post(link, "Linked", {"k": one["private_token"]})
        r_old, via_old = _post(old, "Numbered", {"k": one["private_token"]})
    s.check("both send the guest to the card page", r_new.status_code == r_old.status_code == 303
            and r_new.headers.get("Location") == r_old.headers.get("Location") == FAKE_URL,
            detail=f"{r_new.status_code} {r_new.headers.get('Location')} / {r_old.status_code}")
    s.check("both registrations exist", via_link is not None and via_old is not None)
    if via_link is not None and via_old is not None:
        same = ("session_id", "party_size", "status", "deposit_amount", "balance_amount", "total_price",
                "occupancy_type", "dietary_notes", "balance_due_date", "promo_code_id")
        cols = [c for c in same if c in via_link.keys()]
        differ = {c: (via_link[c], via_old[c]) for c in cols if via_link[c] != via_old[c]}
        s.check("and are the same registration, field for field", not differ and len(cols) >= 8,
                detail=f"{differ} over {cols}")
        s.check("each held for its deposit", via_link["deposit_hold_until"] and via_old["deposit_hold_until"])
        amounts = [[(li.get("price_data") or {}).get("unit_amount") for li in (c.get("line_items") or [])]
                   for c in card.sessions]
        s.check("the deposit asked of Stripe is the same: 20% of 3,000",
                amounts == [[60000], [60000]], detail=str(amounts))
        conn = db()
        guests = [conn.execute("SELECT COUNT(*) AS n FROM workshop_booking_guests WHERE workshop_booking_id = ?",
                               (b["id"],)).fetchone()["n"] for b in (via_link, via_old)]
        conn.close()
        s.check("with its party list, the same way", guests == [1, 1], detail=str(guests))
    s.check("the hand-off to Stripe never sends the link in a Referer",
            r_new.headers.get("Referrer-Policy") == m.PRIVATE_REFERRER_POLICY)

    s.section("A guest on a phone can press Register: the anti-forgery check, on https")
    # A guest, 19 Dec 2026: "It keeps saying my session timed out." The page
    # said no-referrer, so the browser posted the form with no Referer, and on
    # https the anti-forgery check refuses exactly that. This suite runs with
    # the check off and over http, so it never saw it. Here the check is on,
    # the site is on https, and the post carries the Referer the page's own
    # header lets a browser send -- read off the header, not assumed.
    policy = _r0 = None
    was_csrf = m.app.config.get("WTF_CSRF_ENABLED")
    m.app.config["WTF_CSRF_ENABLED"] = True
    try:
        phone = m.app.test_client()
        _r0 = phone.get(link, base_url=HTTPS)
        policy = _r0.headers.get("Referrer-Policy")
        form_tok = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', _r0.get_data(as_text=True))
        sent = _referer_under(policy, HTTPS + link)
        data = {"csrf_token": form_tok.group(1) if form_tok else "", "k": one["private_token"],
                "guest_name": ""}
        pressed = phone.post(link, base_url=HTTPS, data=data,
                             headers={"Referer": sent} if sent else {})
        bare = phone.post(link, base_url=HTTPS, data=data)
    finally:
        m.app.config["WTF_CSRF_ENABLED"] = was_csrf
    s.check("the form carries its token", form_tok is not None)
    s.check("posted as the phone posts it, the form is taken, not refused as timed out",
            pressed.status_code == 200 and "Name and email are required" in pressed.get_data(as_text=True),
            detail=f"policy {policy!r}, sent Referer {sent!r}: {pressed.status_code} "
                   f"{pressed.headers.get('Location')}")
    s.check("while a post with no Referer at all is refused, so the check above was armed",
            bare.status_code == 302 and bare.headers.get("Location", "").rstrip("/") in ("", HTTPS),
            detail=f"{bare.status_code} {bare.headers.get('Location')}")
    s.check("and what the page lets a browser send never holds the key",
            policy in KEY_SAFE_POLICIES and one["private_token"] not in (sent or ""),
            detail=f"{policy!r} -> {sent!r}")

    r, nobody = _post(link, "Nameless", {"k": one["private_token"], "guest_name": ""})
    body = r.get_data(as_text=True)
    s.check("a form with a fault comes back where it was, the fault said, nothing taken",
            r.status_code == 200 and nobody is None and "Name and email are required" in body
            and 'id="workshop_register-form"' in body, detail=str(r.status_code))

    conn = db()
    conn.execute(
        """INSERT INTO promo_codes (code, description, discount_type, discount_value, applies_to,
           active, created_at) VALUES (?, ?, 'percent', 50, 'workshop', 1, ?)""",
        (PROMO, TAG, _harness.datetime_now()))
    conn.commit()
    conn.close()
    _r, coded = _post(link, "Coded", {"k": one["private_token"], "promo_code": PROMO})
    _r, public_coded = _post(f"/workshops/register/{public_sid}", "PublicCoded", {"promo_code": PROMO})
    s.check("a code posted to a private stay anyway is not taken",
            coded is not None and not coded["promo_code_id"] and not coded["discount_amount"],
            detail=str(coded and (coded["promo_code_id"], coded["discount_amount"])))
    s.check("while the same code takes half off a public atelier, so the refusal is the stay's",
            public_coded is not None and public_coded["promo_code_id"]
            and round(public_coded["discount_amount"] or 0) == 1500,
            detail=str(public_coded and (public_coded["promo_code_id"], public_coded["discount_amount"])))

    # ------------------------------------------------------------------
    s.section("What a registered guest is sent leads to the form or their own page, never the old one")
    _r, confirmed = _post(link, "Confirmed", {"k": one["private_token"]})
    s.check("with Stripe off the place is confirmed at once",
            confirmed is not None and confirmed["status"] == "confirmed")
    conn = db()
    letters = conn.execute("SELECT body FROM email_outbox WHERE to_address = ?",
                           (f"{TAG.lower()}.confirmed@example.invalid",)).fetchall()
    conn.close()
    urls = sorted({re.sub(r"^https?://[^/]+", "", u).rstrip(".,")
                   for row in letters for u in re.findall(r"https?://[^\s\"'<>)]+", row["body"] or "")})
    manage = anon.get(f"/workshops/manage/{confirmed['manage_token']}").get_data(as_text=True) if confirmed else ""
    confirmation = (anon.get(f"/workshops/confirmation/{confirmed['manage_token']}").get_data(as_text=True)
                    if confirmed else "")
    hrefs = urls + re.findall(r'href="([^"]+)"', _main(manage)) + re.findall(r'href="([^"]+)"', _main(confirmation))
    # A retreat page is /workshops/<number> and nothing after but a separator:
    # the calendar link is /workshops/<random key>/calendar.ics, and a key that
    # happened to start with a digit read as a retreat page (red one run in six).
    retreat_page = re.compile(r"^(https?://[^/]+)?/(workshops/\d+(?=[/?#]|$)|retreats/)")
    s.check("the scan tells a retreat page from a calendar link",
            retreat_page.search("/workshops/12") and retreat_page.search("https://x.fr/workshops/12?y=1")
            and retreat_page.search("/retreats/four-nights")
            and not retreat_page.search("/workshops/2tzhASM55WqTF/calendar.ics"))
    marketing = [h for h in hrefs if retreat_page.search(h)]
    s.check("nothing in the letters, the confirmation or the manage page goes to a retreat page",
            letters and manage and not marketing, detail=f"{len(letters)} letters; {marketing}")
    for u in [h for h in hrefs if h.startswith("/p/") or "/p/" in h]:
        here = re.sub(r"^https?://[^/]+", "", u)
        got = anon.get(here)
        s.check(f"{here} lands on the form", got.status_code == 200
                and 'id="workshop_register-form"' in got.get_data(as_text=True))

    s.section("The link to send, and the owner's settings")
    admin = oc.get(f"/admin/workshops/{one['id']}").get_data(as_text=True)
    sent = re.search(r'value="([^"]+)"[^>]*data-private-link', admin)
    s.check("the admin's link to send is still /p/<token>",
            sent and sent.group(1).endswith(link), detail=sent and sent.group(1))
    with m.app.test_request_context("/"):
        s.check("and so is workshop_page_url", m.workshop_page_url(one) == link)
    edit = {"title": one["title"], "price_per_person": "3000", "default_capacity": "10",
            "deposit_percent": "20", "private": "1", "active": "on", "organiser_name": ORGANISER,
            "terms_included": f"{TAG} breakfast only", "terms_transfers": f"{TAG} from Foix station",
            "private_pairs_solo": "1"}
    oc.post(f"/admin/workshops/{one['id']}/edit", data=edit)
    conn = db()
    saved = conn.execute("SELECT private_terms, private_pairs_solo, private_token FROM workshops WHERE id = ?",
                         (one["id"],)).fetchone()
    conn.close()
    s.check("the workshop form saves the stay's own wording, only the rows filled in",
            json.loads(saved["private_terms"] or "{}") == {"included": f"{TAG} breakfast only",
                                                           "transfers": f"{TAG} from Foix station"},
            detail=saved["private_terms"])
    s.check("and the pairing, and keeps the link", saved["private_pairs_solo"] == 1
            and saved["private_token"] == one["private_token"])
    shown = oc.get(f"/admin/workshops/{one['id']}/edit").get_data(as_text=True)
    s.check("the form shows them back to be changed", f'value="{TAG} from Foix station"' in shown
            and re.search(r'name="private_pairs_solo"[^>]*checked', shown))
    edit.pop("private_pairs_solo")
    for k in ("terms_included", "terms_transfers"):
        edit[k] = ""
    oc.post(f"/admin/workshops/{one['id']}/edit", data=edit)
    _r, page = _get(anon, link)
    s.check("emptied and unticked, the form says nothing of either again",
            "What You Are Booking" not in page and SHARE_LINE not in page)

    # ------------------------------------------------------------------
    s.section("Every answer from a private link is never indexed and never referred")
    bad = [f"{what} -> {r.status_code}" for what, r in _answers
           if r.headers.get("X-Robots-Tag") != "noindex, nofollow"
           or r.headers.get("Referrer-Policy") != m.PRIVATE_REFERRER_POLICY]
    kinds = {what.split(" ")[0] for what, _r in _answers}
    s.check("both headers on all of them: the form, the list, the closed page, the posts",
            len(_answers) >= 15 and kinds == {"GET", "POST"} and not bad,
            detail=f"{len(_answers)} answers; {bad}")

    # ------------------------------------------------------------------
    s.section("No cats on the site (the owner's standing rule)")
    sitemap = anon.get("/sitemap.xml").get_data(as_text=True)
    paths = sorted({re.sub(r"^https?://[^/]+", "", u) or "/" for u in re.findall(r"<loc>([^<]+)</loc>", sitemap)})
    paths += ["/book/%s" % room["id"], f"/workshops/register/{public_sid}", link, two_link,
              f"{two_link}?sitting={sid_b}", f"/p/{full['private_token']}"]
    rendered, broken, cats = 0, [], []
    for path in paths:
        r = anon.get(path, follow_redirects=True)
        if r.status_code != 200:
            broken.append(f"{path} {r.status_code}")
            continue
        rendered += 1
        html = r.get_data(as_text=True)
        if re.search(r"(?i)\bcats\b", html):
            cats.append(path)
    s.check("the site map gives the public pages to read", len(paths) > 20 and rendered > 20,
            detail=f"{rendered} of {len(paths)}; broken {broken[:5]}")
    s.check("the word 'cats' is on none of them", not cats, detail=", ".join(cats))
    allergy = visible_text(anon.get("/book").get_data(as_text=True))
    s.check("Bruce still is, with the allergy line",
            "Bruce, our French bulldog, lives here" in allergy and "allergy" in allergy.lower())

    _cleanup()
    return s


if __name__ == "__main__":
    print(run().report())
