# -*- coding: utf-8 -*-
"""Invoices to pay: what the house owes, when, and into which account.

The owner's words, 9 December 2026: "invoices to pay yes". WHAT IS WORTH
TESTING, and why:

  ONE LIST OF WHAT IS OWED. A bill read off a photograph or an email and a
  bill somebody typed in on the Expenses page are on it the same way, because
  it is payables_ageing's list -- the one Money Ahead counts. A second list
  would disagree with the first the day somebody paid one.

  WHEN IT IS DUE REACHES THE CALENDAR. Overdue and due-this-week bills are on
  the owner home and become tasks on their due date; paid, the task closes
  itself, because a list of every bill ever paid is a list nobody reads.

  A CHANGED IBAN IS SAID IN RED. The commonest fraud a small business meets
  is a supplier's invoice that looks exactly right with the bank details
  changed. A new IBAN from a supplier the house already pays is a blocker on
  the owner home, red on the list and on the bill, and its task says to ring
  them on a number the house already has.

  A RECEIPT PAID AT THE TILL IS NOT A BILL. It never goes on the list.

NOTHING HERE REACHES ANTHROPIC, PENNYLANE OR MICROSOFT, AND NOTHING IS MAILED.
"""
from _harness import Suite, clients, db
import _harness
from test_receipts_from_a_phone import Everything, one, photo, snap, work

m = _harness.m
SUPPLIER = "Zzplomberie Ariège"
BAKER = "Zzboulangerie Verdun"


def iban(bban, country="FR"):
    """A real IBAN for a BBAN: its check digits worked out, as the bank does."""
    digits = "".join(str(int(c, 36)) for c in bban + country + "00")
    return f"{country}{98 - int(digits) % 97:02d}{bban}"


FIRST = iban("30006000011234567890189")
SECOND = iban("20041010050500013M02606")


def bill(day, total, number, due, account, tax=None):
    return one(SUPPLIER, day, total, tax=tax, kind="invoice", invoice_number=number,
               due_date=due, payment_state="to_pay", iban=account)


def tasks(conn, like):
    return conn.execute("SELECT * FROM tasks WHERE origin = ? AND title LIKE ? ORDER BY id",
                        (m.WATCH_TASK_ORIGIN, like)).fetchall()


def warnings(conn, word):
    with m.app.test_request_context():
        return [w for w in m.owner_home_warnings(conn, m.house_today())
                if word in w["detail"] or word in w["title"]]


def cleanup():
    conn = db()
    conn.execute("DELETE FROM expenses WHERE vendor_name LIKE 'Zz%' OR receipt_snap_id IN "
                 "(SELECT id FROM receipt_snaps WHERE vendor LIKE 'Zz%')")
    conn.execute("DELETE FROM receipt_snaps WHERE vendor LIKE 'Zz%'")
    conn.execute("DELETE FROM tasks WHERE origin = ? AND title LIKE 'Pay Zz%'",
                 (m.WATCH_TASK_ORIGIN,))
    conn.execute("DELETE FROM app_settings WHERE key LIKE 'receipts_%'")
    conn.commit()
    conn.close()


def run():
    s = Suite("Invoices to pay")
    oc, ec, _owner, _emp = clients()
    cleanup()
    today = m.house_today()
    day = lambda n: (today + m.timedelta(days=n)).isoformat()   # noqa: E731
    s.check("the two IBANs used here are real ones, by their own check digits",
            m.iban_clean(FIRST) == FIRST and m.iban_clean(SECOND) == SECOND
            and FIRST == "FR7630006000011234567890189")

    # ------------------------------------------------------------------
    s.section("A bill read off paper goes on the one list of what is owed")
    first = bill(day(-10), 418.80, "FA-2026-001", day(20), FIRST, tax=69.80)
    with Everything(reading={"receipts": [first]}, closer=dict(first)):
        sid_a, _had = m.receive_receipt_photo(photo(), source="upload")
        work()
    conn = db()
    owed_a = conn.execute("SELECT * FROM expenses WHERE receipt_snap_id = ?", (sid_a,)).fetchone()
    s.check("it becomes a supplier invoice, a bill to pay, with its due date and number",
            owed_a and owed_a["kind"] == "supplier_invoice" and owed_a["doc_type"] == "bill_to_pay"
            and owed_a["due_date"] == day(20) and owed_a["invoice_number"] == "FA-2026-001"
            and abs(owed_a["amount"] - 418.80) < 0.005,
            detail=str(dict(owed_a) if owed_a else dict(snap(sid_a)))[:400])
    ageing = m.payables_ageing(conn, today)
    s.check("counted where Money Ahead counts what the house owes",
            any(r["id"] == (owed_a["id"] if owed_a else -1) for r in ageing["buckets"]["not_yet_due"]))
    conn.close()
    r = oc.get("/admin/invoices-to-pay")
    page = r.get_data(as_text=True)
    s.check("listed on Invoices to pay, due later, with the IBAN in fours",
            r.status_code == 200 and SUPPLIER in page and "FA-2026-001" in page
            and "FR76 3000 6000 0112 3456 7890 189" in page and "Due later" in page,
            detail=str(r.status_code))
    s.check("which is the owner's, not staff's", ec.get("/admin/invoices-to-pay").status_code in (302, 403))
    conn = db()
    m.generate_watch_tasks(conn)
    s.check("due in three weeks, it is no task yet", not tasks(conn, f"Pay {SUPPLIER}%"))
    s.check("nor a warning", not warnings(conn, SUPPLIER))
    conn.close()

    # ------------------------------------------------------------------
    s.section("Overdue, from the same supplier, with a different IBAN")
    second = bill(day(-40), 96.00, "FA-2026-002", day(-3), SECOND, tax=16.00)
    with Everything(reading={"receipts": [second]}, closer=dict(second)):
        sid_b, _had = m.receive_receipt_photo(photo(), source="upload")
        work()
    row_b = snap(sid_b)
    s.check("the new IBAN is kept beside the one the supplier gave last time",
            row_b["iban"] == SECOND and row_b["iban_was"] == FIRST,
            detail=f"{row_b['iban']} was {row_b['iban_was']}")
    conn = db()
    owed_b = conn.execute("SELECT * FROM expenses WHERE receipt_snap_id = ?", (sid_b,)).fetchone()
    conn.close()
    r = oc.get("/admin/invoices-to-pay")
    page = r.get_data(as_text=True)
    s.check("listed as overdue", "FA-2026-002" in page and "Overdue" in page)
    s.check("its IBAN in red, saying it is not the one they gave last time",
            f"Not the IBAN {SUPPLIER} gave last time (FR76 3000 6000 0112 3456 7890 189)" in page
            and 'style="color:var(--danger);">' + m.iban_spaced(SECOND) in page,
            detail=m.iban_spaced(SECOND))
    only = oc.get("/admin/invoices-to-pay?iban=changed").get_data(as_text=True)
    s.check("and the changed ones can be listed on their own",
            "FA-2026-002" in only and "FA-2026-001" not in only)
    r = oc.get(f"/admin/receipts/{sid_b}")
    s.check("the bill's own page says it too", r.status_code == 200
            and "Not the IBAN this supplier gave last time" in r.get_data(as_text=True))
    conn = db()
    found = warnings(conn, SUPPLIER)
    s.check("the owner home says it before anything else, as a blocker",
            any(w["severity"] == "blocker" and "new IBAN" in w["title"] for w in found),
            detail=str([(w["severity"], w["title"]) for w in found]))
    s.check("and that it is overdue", any(w["severity"] == "warn" and "overdue" in w["title"]
                                          for w in found))
    m.generate_watch_tasks(conn)
    raised = tasks(conn, f"Pay {SUPPLIER}: invoice FA-2026-002")
    s.check("it becomes a task, on the day it was due",
            len(raised) == 1 and raised[0]["due_date"] == day(-3) and raised[0]["status"] != "done",
            detail=str([dict(t) for t in raised])[:300])
    s.check("urgent, saying how much, where to, and to ring before paying",
            raised and raised[0]["priority"] == "high" and "96" in raised[0]["notes"]
            and m.iban_spaced(SECOND) in raised[0]["notes"]
            and "Ring them on a number you already have" in raised[0]["notes"])
    s.check("the one due in three weeks still is not", not tasks(conn, f"Pay {SUPPLIER}: invoice FA-2026-001"))
    conn.close()

    # ------------------------------------------------------------------
    s.section("A bill somebody typed in is on the same list")
    conn = db()
    cur = conn.execute(
        """INSERT INTO expenses (kind, vendor_name, description, amount, status, submitted_at,
                  doc_type, due_date) VALUES ('supplier_invoice', ?, 'Pain, décembre', 212.40,
                  'approved', ?, 'bill_to_pay', ?)""",
        (BAKER, m.datetime.now(m.timezone.utc).isoformat(), day(3)))
    typed = cur.lastrowid
    conn.commit()
    m.generate_watch_tasks(conn)
    s.check("due in three days, it is a task too, named by its number here",
            [t["title"] for t in tasks(conn, f"Pay {BAKER}%")] == [f"Pay {BAKER}: bill #{typed}"]
            and tasks(conn, f"Pay {BAKER}%")[0]["priority"] == "normal")
    s.check("and is on the owner home as due this week",
            any(w["severity"] == "watch" and "due this week" in w["title"]
                for w in warnings(conn, BAKER)))
    conn.close()
    only = oc.get("/admin/invoices-to-pay?came_by=typed").get_data(as_text=True)
    s.check("listed with the ones read off paper, and told apart from them",
            BAKER in only and SUPPLIER not in only)

    # ------------------------------------------------------------------
    s.section("Marked paid, it goes, and its task and warning with it")
    r = oc.post(f"/expenses/{owed_b['id']}/decide",
                data={"status": "paid", "next": "to_pay", "paid_reference": "VIR 0912"})
    s.check("Mark paid comes back to the list", r.status_code == 302
            and r.headers.get("Location", "").endswith("/admin/invoices-to-pay"),
            detail=r.headers.get("Location"))
    conn = db()
    paid = conn.execute("SELECT * FROM expenses WHERE id = ?", (owed_b["id"],)).fetchone()
    s.check("with when it was paid and the bank's reference",
            paid["paid_at"] and paid["paid_reference"] == "VIR 0912" and paid["status"] == "paid")
    s.check("and it is off the list", "FA-2026-002" not in oc.get("/admin/invoices-to-pay").get_data(as_text=True))
    m.generate_watch_tasks(conn)
    s.check("its task closed itself", all(t["status"] == "done"
                                          for t in tasks(conn, f"Pay {SUPPLIER}: invoice FA-2026-002")))
    s.check("and the owner home no longer warns of it",
            not any(w["severity"] in ("blocker", "warn") for w in warnings(conn, SUPPLIER)),
            detail=str([(w["severity"], w["title"]) for w in warnings(conn, SUPPLIER)]))
    conn.close()
    r = oc.get(f"/admin/receipts/{sid_b}")
    s.check("the bill's own page says it was marked paid, with the reference",
            "marked paid" in r.get_data(as_text=True) and "VIR 0912" in r.get_data(as_text=True))

    # ------------------------------------------------------------------
    s.section("A receipt paid at the till is not a bill")
    till = one("Zzquincaillerie", day(-1), 23.40, tax=3.90, payment_state="paid")
    with Everything(reading={"receipts": [till]}, closer=dict(till)):
        sid_c, _had = m.receive_receipt_photo(photo(), source="upload")
        work()
    conn = db()
    s.check("it never goes on the list of what is owed",
            conn.execute("SELECT COUNT(*) FROM expenses WHERE receipt_snap_id = ?",
                         (sid_c,)).fetchone()[0] == 0)
    conn.close()

    cleanup()
    return s


if __name__ == "__main__":
    print(run().report())
