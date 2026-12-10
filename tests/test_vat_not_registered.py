"""Not registered for VAT: bills carry none, and say why, until the owner says from when.

The house is under the franchise en base. It registers when turnover passes
the threshold (owner, 9 Dec 2026: Pennylane "will automatically switch over";
10 Dec: "we will register soonish"), not on a day anybody can name in advance.
Until then a French bill must not show VAT -- a guest's company would reclaim
it, and the house would owe what it printed -- and must carry the mention
"TVA non applicable, art. 293 B du CGI". Every bill showed VAT by rate.

  THE SWITCH. "Registered for VAT" on the rates page, and the day it takes
  effect. A day on its own used to count, and defaulted to 1 January 2027;
  the rates page saves every field it shows, so any save stored that date and
  bills would have started printing VAT on that morning. A day without the
  switch now counts for nothing, the page will not save the switch without a
  day, and it does not offer a stale day back.

  THE BILLS. A stay goes by its arrival and a dinner by its service day, as the
  VAT working counts them, so a stay from before the day never grows VAT on a
  reprint and one from the day on always shows it. The stay's statement (its
  page and its letter), the till's bill (printed and emailed) and a guest's
  statement across every stay.

  THE WORKING. Nothing to declare in any period while not registered, and the
  page and its CSV say why.
"""
from datetime import date, timedelta

from _harness import Suite, clients, db, ensure_room, visible_text
import _harness

m = _harness.m
TAG = "zzvatnr"
NOTE = "TVA non applicable, art. 293 B du CGI"
ARRIVE, LEAVE = "2031-06-10", "2031-06-12"


def _set(conn, day, switch):
    for key, value in (("tax_vat_registered_from", day), ("tax_vat_registered", switch)):
        conn.execute("""INSERT INTO app_settings (key, value) VALUES (?, ?)
                        ON CONFLICT(key) DO UPDATE SET value = excluded.value""", (key, value))
    conn.commit()


def _cleanup(conn):
    conn.execute("DELETE FROM bookings WHERE reference_code LIKE ?", (TAG.upper() + "%",))
    conn.execute("DELETE FROM guests WHERE email = ?", (f"{TAG}@example.invalid",))
    conn.execute("DELETE FROM pos_orders WHERE table_label LIKE ?", (TAG + "%",))
    conn.commit()


def run():
    s = Suite("Not registered for VAT: bills say so, until the owner says from when")
    conn = db()
    put_back = _harness.keep_rows(
        conn, "app_settings", "key IN ('tax_vat_registered_from', 'tax_vat_registered')")
    _cleanup(conn)
    sent = []
    was_send = m.send_email

    def capture(to, subject, body, *a, **kw):
        sent.append({"to": to, "subject": subject, "body": body, "html": kw.get("html") or ""})
        return True

    try:
        m.send_email = capture
        _run(s, conn, sent)
    finally:
        m.send_email = was_send
        _cleanup(conn)
        put_back()
        conn.close()
    return s


def _stay(conn):
    room = ensure_room()
    conn.execute(
        """INSERT INTO bookings (room_id, reference_code, manage_token, guest_name,
               guest_email, guest_phone, arrival_date, departure_date, party_size,
               guests_under_18, status, total_price, amount_paid, city_tax, created_at)
           VALUES (?, ?, ?, ?, ?, '', ?, ?, 2, 0, 'confirmed', 900, 0, 0, ?)""",
        (room["id"], f"{TAG.upper()}-1", f"tok{TAG}1", f"{TAG} Guest",
         f"{TAG}@example.invalid", ARRIVE, LEAVE, m.datetime.now(m.timezone.utc).isoformat()))
    conn.commit()
    return conn.execute(
        """SELECT bookings.*, rooms.name AS room_name FROM bookings
             JOIN rooms ON rooms.id = bookings.room_id WHERE reference_code = ?""",
        (f"{TAG.upper()}-1",)).fetchone()


def _letter(conn, sent, stay):
    before = len(sent)
    with m.app.test_request_context(base_url="https://www.chateaugudanes.com"):
        m.send_room_statement(conn, stay)
    mine = [x for x in sent[before:] if x["to"] == stay["guest_email"]]
    return mine[0] if mine else {"body": "", "html": ""}


def _tab(conn):
    now = m.datetime.now(m.timezone.utc).isoformat()
    oid = conn.execute(
        """INSERT INTO pos_orders (table_label, covers, status, service_date, opened_at)
           VALUES (?, 2, 'open', ?, ?)""",
        (f"{TAG}1", m.service_day().isoformat(), now)).lastrowid
    for price, rate, course in ((40.0, 10.0, "main"), (30.0, 20.0, "wine")):
        conn.execute(
            """INSERT INTO pos_order_lines (order_id, name, unit_price, quantity, vat_rate,
                   package_covered, voided, course, created_at)
               VALUES (?, 'x', ?, 1, ?, 0, 0, ?, ?)""", (oid, price, rate, course, now))
    conn.commit()
    return oid


def _run(s, conn, sent):
    oc = clients()[0]
    guest_client = m.app.test_client()

    # ---------------------------------------------------------------------
    s.section("Left alone, the house is not registered")
    conn.execute("DELETE FROM app_settings WHERE key IN "
                 "('tax_vat_registered_from', 'tax_vat_registered')")
    conn.commit()
    s.check("no day, no switch: not registered", m.vat_registered_from(conn) is None,
            detail=str(m.vat_registered_from(conn)))
    s.check("so a bill for today carries the mention, not VAT",
            m.bill_vat_note(conn, m.house_today()) == NOTE,
            detail=repr(m.bill_vat_note(conn, m.house_today())))
    _set(conn, "2027-01-01", "")
    s.check("a day saved without the switch counts for nothing (the old default, "
            "which every save of the rates page stored)",
            m.vat_registered_from(conn) is None and not m.house_charges_vat(conn, "2031-06-10"),
            detail=str(m.vat_registered_from(conn)))

    # ---------------------------------------------------------------------
    s.section("A stay's bill, not registered")
    stay = _stay(conn)
    st = m.guest_statement(conn, stay)
    s.check("no VAT bands, and the mention", st["vat"] == [] and st["vat_note"] == NOTE,
            detail=f"{st['vat']} {st['vat_note']!r}")
    s.check("the total is what was charged, untouched", abs(st["total"] - 900.0) < 0.005,
            detail=str(st["total"]))
    page = visible_text(guest_client.get(f"/booking/{stay['manage_token']}/statement")
                        .get_data(as_text=True))
    s.check("the guest's statement page says it, and shows no VAT",
            NOTE in page and "VAT included in the above" not in page, detail=page[-400:])
    letter = _letter(conn, sent, stay)
    s.check("the statement letter says it, in its words and its drawing",
            NOTE in letter["body"] and NOTE in letter["html"], detail=letter["body"][-300:])
    s.check("and has no 'of which VAT' line",
            "of which VAT" not in letter["body"] and "of which VAT" not in letter["html"])

    # ---------------------------------------------------------------------
    s.section("Registered from before the stay")
    _set(conn, "2031-01-01", "1")
    st = m.guest_statement(conn, stay)
    s.check("VAT by rate, and no mention", st["vat"] and st["vat_note"] == "",
            detail=f"{st['vat']} {st['vat_note']!r}")
    page = visible_text(guest_client.get(f"/booking/{stay['manage_token']}/statement")
                        .get_data(as_text=True))
    s.check("the page shows the VAT and not the mention",
            "VAT included in the above" in page and NOTE not in page)
    letter = _letter(conn, sent, stay)
    s.check("and so does the letter", "of which VAT" in letter["body"] and NOTE not in letter["body"],
            detail=letter["body"][-300:])
    _set(conn, ARRIVE, "1")
    s.check("a stay arriving on the day itself carries VAT",
            m.guest_statement(conn, stay)["vat"] != [])

    s.section("Registered from after the stay")
    _set(conn, "2031-06-11", "1")
    st = m.guest_statement(conn, stay)
    s.check("a stay that arrived before the day never grows VAT on a reprint",
            st["vat"] == [] and st["vat_note"] == NOTE, detail=f"{st['vat']} {st['vat_note']!r}")

    # ---------------------------------------------------------------------
    s.section("The till's bill")
    conn.execute("DELETE FROM app_settings WHERE key IN "
                 "('tax_vat_registered_from', 'tax_vat_registered')")
    conn.commit()
    oid = _tab(conn)
    bill = m.pos_bill(conn, oid)
    s.check("not registered: the bill carries the mention", bill["vat_note"] == NOTE,
            detail=repr(bill["vat_note"]))
    s.check("and keeps its split by rate for the day's closure",
            set(bill["vat_by_rate"]) == {10.0, 20.0}, detail=str(list(bill["vat_by_rate"])))
    page = visible_text(oc.get(f"/pos/{oid}/receipt").get_data(as_text=True))
    s.check("the printed bill says it, with a Total, no TTC and no rates",
            NOTE in page and "Total TTC" not in page and "Dont TVA" not in page
            and "Total" in page, detail=page[:400])
    mail = m.pos_receipt_email_context(conn, bill)
    s.check("and so does the emailed copy", NOTE in mail["totals"] and "VAT at" not in mail["totals"],
            detail=mail["totals"])
    _set(conn, "2020-01-01", "1")
    bill = m.pos_bill(conn, oid)
    page = visible_text(oc.get(f"/pos/{oid}/receipt").get_data(as_text=True))
    s.check("registered: TTC and VAT by rate, no mention",
            bill["vat_note"] == "" and "Total TTC" in page and "Dont TVA" in page and NOTE not in page,
            detail=page[:400])
    mail = m.pos_receipt_email_context(conn, bill)
    s.check("and the emailed copy lists the VAT", "VAT at" in mail["totals"]
            and NOTE not in mail["totals"], detail=mail["totals"])

    # ---------------------------------------------------------------------
    s.section("A guest's statement across every stay")
    gid = conn.execute("INSERT INTO guests (name, email, created_at) VALUES (?, ?, ?)",
                       (f"{TAG} Guest", f"{TAG}@example.invalid",
                        m.datetime.now(m.timezone.utc).isoformat())).lastrowid
    conn.commit()
    registered = visible_text(oc.get(f"/guests/{gid}/statement").get_data(as_text=True))
    conn.execute("DELETE FROM app_settings WHERE key IN "
                 "('tax_vat_registered_from', 'tax_vat_registered')")
    conn.commit()
    franchise = visible_text(oc.get(f"/guests/{gid}/statement").get_data(as_text=True))
    s.check("not registered, it says so rather than 'VAT included'",
            NOTE in franchise and "VAT included" not in franchise, detail=franchise[-400:])
    s.check("registered, it says the figures include VAT",
            "VAT included" in registered and NOTE not in registered, detail=registered[-400:])

    # ---------------------------------------------------------------------
    s.section("The VAT page")
    page = visible_text(oc.get("/admin/vat?period=month&date=2031-06-15").get_data(as_text=True))
    s.check("nothing to declare, because the house is not registered",
            "Nothing in this period is VAT to declare" in page
            and "not registered for VAT" in page, detail=page[:400])
    csv_text = oc.get("/admin/vat/export.csv?period=month&date=2031-06-15").get_data(as_text=True)
    s.check("and the CSV says why", "franchise en base" in csv_text, detail=csv_text[-300:])

    # ---------------------------------------------------------------------
    s.section("The rates page")
    _set(conn, "2027-01-01", "")
    form = oc.get("/admin/tax").get_data(as_text=True)
    text = visible_text(form)
    s.check("it says the house is not registered, and what bills say",
            "Not registered for VAT" in text and NOTE in text, detail=text[:500])
    s.check("and does not offer the stale day back to be ticked with",
            'name="vat_registered"' in form and 'value="2027-01-01"' not in form)
    current = {k: m.tax_setting(conn, k) for k in m.TAX_DEFAULTS}
    current.update(vat_registered_from="")
    r = oc.post("/admin/tax", data=dict(current, vat_registered="1"), follow_redirects=True)
    s.check("ticked with no day, nothing is saved, and it says why",
            m.vat_registered_from(conn) is None and m.tax_setting(conn, "vat_registered") != "1"
            and "Say the day the house is registered" in r.get_data(as_text=True))
    r = oc.post("/admin/tax", data=dict(current, vat_registered="1",
                                        vat_registered_from="2031-03-01"))
    logged = conn.execute("SELECT details FROM audit_log WHERE action = 'tax_settings_changed' "
                          "ORDER BY id DESC LIMIT 1").fetchone()
    s.check("ticked with a day, the house is registered from it",
            r.status_code in (302, 303) and m.vat_registered_from(conn) == date(2031, 3, 1),
            detail=str(m.vat_registered_from(conn)))
    s.check("and the audit log says so", logged is not None
            and "VAT: registered from 2031-03-01" in (logged["details"] or ""),
            detail=logged["details"] if logged else None)
    text = visible_text(oc.get("/admin/tax").get_data(as_text=True))
    s.check("the page then says registered, and from when",
            "Registered for VAT from" in text, detail=text[:500])
    current = {k: m.tax_setting(conn, k) for k in m.TAX_DEFAULTS}
    current.pop("vat_registered")
    oc.post("/admin/tax", data=current)
    logged = conn.execute("SELECT details FROM audit_log WHERE action = 'tax_settings_changed' "
                          "ORDER BY id DESC LIMIT 1").fetchone()
    s.check("unticked, it is not registered again, and the log says that too",
            m.vat_registered_from(conn) is None and logged is not None
            and "VAT: not registered" in (logged["details"] or ""),
            detail=logged["details"] if logged else None)
