# -*- coding: utf-8 -*-
"""Shops the bank calls something else (10 Dec 2026).

A receipt goes to Pennylane by itself when exactly one bank payment agrees
with it to the cent -- or, of several, when exactly one names the shop. Plenty
of shops never appear on the bank under their own name: Carrefour Market at
Tarascon is "CB DISTRIB ARIEG", a market stall is "SUMUP *MARCHE BIO". Every
one of those waited for the owner, every time.

So when the owner picks the payment by hand, the house remembers the words
the bank used, and the shop's next receipt treats a line carrying them as
naming the shop. WHAT IS WORTH TESTING, and why:

  IT MATCHES BY ITSELF NEXT TIME, which is the whole point -- through the
  same step the worker runs, not a helper beside it.

  ONLY FOR THAT SHOP. A wording learned for one shop must not pull another
  shop's receipt onto the same kind of line. A wrong match puts a photograph
  against somebody else's payment, found at the year end if at all.

  EVERY WORD, NO FIGURES, NO CARD MACHINES. A date, card number or mandate
  reference changes from one payment to the next, so it is never learned; nor
  is SumUp or PayPal, which head the lines of hundreds of different shops.

  A WRONG PICK CAN BE FORGOTTEN, from the receipts page, and then it stops
  matching anything.

Nothing here reaches Pennylane: the matching step reads only the bank lines
already copied into the database.
"""
import secrets

from _harness import Suite, clients, db, flashes, visible_text
import _harness

m = _harness.m
TAG = "zzbanknames"


def receipt(vendor, day, total, **more):
    conn = db()
    cols = {"filename": f"{TAG}.jpg", "sha256": f"{TAG}-{secrets.token_hex(8)}",
            "received_at": m.datetime.now(m.timezone.utc).isoformat(),
            "vendor": vendor, "spent_on": day, "total": total, "currency": "EUR",
            "doc_kind": "receipt", "description": TAG, **more}
    cur = conn.execute(f"INSERT INTO receipt_snaps ({', '.join(cols)}) "
                       f"VALUES ({', '.join('?' for _ in cols)})", tuple(cols.values()))
    conn.commit()
    sid = cur.lastrowid
    conn.close()
    return sid


def bank_line(tid, day, amount, label):
    conn = db()
    conn.execute(
        """INSERT OR REPLACE INTO pennylane_transactions
               (id, txn_date, label, amount, currency, attachment_required, synced_at)
           VALUES (?, ?, ?, ?, 'EUR', 1, ?)""",
        (tid, day, label, amount, m.datetime.now(m.timezone.utc).isoformat()))
    conn.commit()
    conn.close()


def snap(sid):
    conn = db()
    row = conn.execute("SELECT * FROM receipt_snaps WHERE id = ?", (sid,)).fetchone()
    conn.close()
    return row


def choice(sid):
    conn = db()
    row = conn.execute("SELECT * FROM receipt_snaps WHERE id = ?", (sid,)).fetchone()
    picked, _n = m.receipt_bank_choice(conn, row)
    conn.close()
    return picked["id"] if picked else None


def learned():
    conn = db()
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM receipt_bank_names ORDER BY id").fetchall()]
    conn.close()
    return rows


def cleanup():
    conn = db()
    conn.execute("DELETE FROM receipt_bank_names")
    conn.execute("DELETE FROM receipt_snaps WHERE description = ?", (TAG,))
    conn.execute("DELETE FROM pennylane_transactions WHERE id LIKE '9930%'")
    conn.execute("DELETE FROM app_settings WHERE key = 'receipts_auto_pennylane'")
    conn.commit()
    conn.close()


def run():
    s = Suite("Shops the bank calls something else")
    oc, ec, _owner, _emp = clients()
    cleanup()
    try:
        _run(s, oc, ec)
    finally:
        cleanup()
    return s


def _run(s, oc, ec):
    today = m.house_today()
    day = lambda n: (today - m.timedelta(days=n)).isoformat()   # noqa: E731

    # ------------------------------------------------------------------
    s.section("Before: a shop the bank calls something else waits for the owner")
    r = oc.get("/admin/receipts")
    s.check("with nothing learned, the receipts page draws no list of them",
            r.status_code == 200
            and "Shops the bank calls something else" not in r.get_data(as_text=True))
    first = receipt("Carrefour Market", day(3), 47.37)
    bank_line("99300001", day(2), -47.37, "CB DISTRIB ARIEG 08/12")
    bank_line("99300002", day(2), -47.37, "CB BOULANGERIE DU PONT 08/12")
    s.check("two payments of the same amount, neither naming the shop: none taken",
            choice(first) is None)
    waiting = receipt("Carrefour Market", day(1), 22.13,
                      bank_looked_at=m.datetime.now(m.timezone.utc).isoformat())
    bank_line("99300003", day(0), -22.13, "CB DISTRIB ARIEG 10/12")
    bank_line("99300004", day(0), -22.13, "CB TABAC PRESSE 10/12")
    s.check("nor for the same shop's next receipt", choice(waiting) is None)

    # ------------------------------------------------------------------
    s.section("The owner picks the payment, and the house remembers its words")
    r = oc.post(f"/admin/receipts/{first}/bank", data={"txn_id": "99300001"},
                follow_redirects=True)
    said = " ".join(flashes(r))
    s.check("the pick is taken", snap(first)["bank_txn_id"] == "99300001"
            and snap(first)["bank_how"] == "chosen", detail=said)
    rows = learned()
    s.check("the bank's words are kept for that shop, without the CB or the date",
            [(x["vendor"], x["bank_words"]) for x in rows]
            == [("Carrefour Market", "DISTRIB ARIEG")], detail=str(rows))
    s.check("the owner is told, in words, what will now match by itself",
            "DISTRIB ARIEG" in said and "Carrefour Market" in said, detail=said)
    conn = db()
    logged = conn.execute("SELECT details FROM audit_log WHERE action = "
                          "'receipt_bank_name_learned' ORDER BY id DESC LIMIT 1").fetchone()
    conn.close()
    s.check("and it is in the audit log", logged is not None
            and "DISTRIB ARIEG" in logged["details"], detail=str(logged and logged["details"]))
    s.check("the same shop's receipt already waiting is looked at again at once",
            snap(waiting)["bank_looked_at"] is None)

    # ------------------------------------------------------------------
    s.section("Next time it matches by itself")
    s.check("of two payments, the one carrying the learned words is chosen",
            choice(waiting) == "99300003", detail=str(choice(waiting)))
    conn = db()
    conn.execute("UPDATE receipt_snaps SET bank_looked_at = NULL WHERE id = ?", (waiting,))
    conn.commit()
    conn.close()
    m._receipt_match_step(waiting)
    row = snap(waiting)
    s.check("and the worker's own step takes it, as matched by itself",
            row["bank_txn_id"] == "99300003" and row["bank_how"] == "auto",
            detail=f"{row['bank_txn_id']} {row['bank_how']}")
    stamp = row["bank_looked_at"]

    # ------------------------------------------------------------------
    s.section("Only for that shop, and only on every word")
    other = receipt("Leclerc", day(1), 18.67)
    bank_line("99300005", day(0), -18.67, "CB DISTRIB ARIEG 10/12")
    bank_line("99300006", day(0), -18.67, "CB PHARMACIE 10/12")
    s.check("another shop's receipt is not pulled onto a line in those words",
            choice(other) is None, detail=str(choice(other)))
    part = receipt("Carrefour Market", day(1), 12.41)
    bank_line("99300007", day(0), -12.41, "CB DISTRIB 10/12")
    bank_line("99300008", day(0), -12.41, "CB GARAGE 10/12")
    s.check("a line carrying only some of the words is not taken as the shop",
            choice(part) is None, detail=str(choice(part)))
    spelt = receipt("CARREFOUR MARKET TARASCON", day(1), 9.17)
    bank_line("99300009", day(0), -9.17, "CB DISTRIB ARIEG 11/12")
    bank_line("99300010", day(0), -9.17, "CB TABAC 11/12")
    s.check("the shop spelt longer on its next receipt is still the same shop",
            choice(spelt) == "99300009", detail=str(choice(spelt)))

    # ------------------------------------------------------------------
    s.section("No figures and no card machines")
    stall = receipt("Le Fournil d'Ussat", day(2), 14.03)
    bank_line("99300011", day(1), -14.03, "CB SUMUP *MARCHE BIO 08/12 CARTE X4821")
    bank_line("99300012", day(1), -14.03, "CB PRESSE 08/12")
    oc.post(f"/admin/receipts/{stall}/bank", data={"txn_id": "99300011"},
            follow_redirects=True)
    words = [x["bank_words"] for x in learned() if x["vendor"] == "Le Fournil d'Ussat"]
    s.check("SumUp, the date and the card number are left out; the stall's own words kept",
            words == ["MARCHE BIO"], detail=str(words))
    bills = receipt("EDF", day(5), 88.29, doc_kind="invoice")
    bank_line("99300013", day(1), -88.29, "PRLV SEPA EDF CLIENTS PARTICULIERS RUM FR22ZZZ0045 "
              "REF 18839202")
    bank_line("99300014", day(1), -88.29, "CB QUINCAILLERIE 05/12")
    oc.post(f"/admin/receipts/{bills}/bank", data={"txn_id": "99300013"},
            follow_redirects=True)
    words = [x["bank_words"] for x in learned() if x["vendor"] == "EDF"]
    s.check("a direct debit's mandate and reference numbers are left out",
            words == ["EDF CLIENTS PARTICULIERS RUM REF"], detail=str(words))
    pay = receipt("Amazon", day(2), 31.93)
    bank_line("99300015", day(1), -31.93, "PAYPAL 1049393 08/12")
    bank_line("99300016", day(1), -31.93, "CB FNAC 08/12")
    before = len(learned())
    r = oc.post(f"/admin/receipts/{pay}/bank", data={"txn_id": "99300015"},
                follow_redirects=True)
    s.check("a line with nothing but a card machine and figures teaches nothing",
            len(learned()) == before and snap(pay)["bank_txn_id"] == "99300015",
            detail=str(learned()[before:]))
    s.check("and the owner is not told it will match by itself",
            "by itself" not in " ".join(flashes(r)), detail=str(flashes(r)))
    named = receipt("Intermarché", day(2), 27.53)
    bank_line("99300017", day(1), -27.53, "CB INTERMARCHE 33 08/12")
    bank_line("99300018", day(1), -27.53, "CB INTERMARCHE 33 08/12 ")
    before = len(learned())
    oc.post(f"/admin/receipts/{named}/bank", data={"txn_id": "99300017"},
            follow_redirects=True)
    s.check("a line that names the shop already teaches nothing new",
            len(learned()) == before, detail=str(learned()[before:]))

    # ------------------------------------------------------------------
    s.section("Picked again, kept once")
    again = receipt("Carrefour Market", day(1), 5.23)
    bank_line("99300019", day(0), -5.23, "CB DISTRIB ARIEG 12/12")
    conn = db()
    row = conn.execute("SELECT * FROM receipt_snaps WHERE id = ?", (again,)).fetchone()
    m.receipt_learn_bank_name(conn, row, "CB DISTRIB ARIEG 12/12")
    conn.commit()
    conn.close()
    s.check("the same words for the same shop are one entry, not two",
            [x["bank_words"] for x in learned() if x["vendor"] == "Carrefour Market"]
            == ["DISTRIB ARIEG"])

    # ------------------------------------------------------------------
    s.section("On the receipts page, and forgotten when wrong")
    r = oc.get("/admin/receipts")
    page = visible_text(r.get_data(as_text=True))
    s.check("the receipts page lists what it learned, shop beside the bank's words",
            "Shops the bank calls something else" in page and "DISTRIB ARIEG" in page
            and "MARCHE BIO" in page, detail=page[:300])
    html = r.get_data(as_text=True)
    card = (visible_text(html.split('id="bank-names"', 1)[1].split("</table>", 1)[0])
            if 'id="bank-names"' in html else "")
    conn = db()
    who = conn.execute("SELECT name FROM users WHERE role = 'owner' LIMIT 1").fetchone()["name"]
    conn.close()
    s.check("and who taught it each one, on the card itself",
            "DISTRIB ARIEG" in card and f", by {who}" in card, detail=card[-400:])
    entry = [x for x in learned() if x["vendor"] == "Carrefour Market"][0]
    r = ec.post(f"/admin/receipts/bank-names/{entry['id']}/forget")
    s.check("staff cannot forget one", r.status_code in (302, 403)
            and any(x["id"] == entry["id"] for x in learned()), detail=str(r.status_code))
    r = oc.post(f"/admin/receipts/bank-names/{entry['id']}/forget", follow_redirects=True)
    s.check("the owner forgets one, and is told which",
            not any(x["id"] == entry["id"] for x in learned())
            and "DISTRIB ARIEG" in " ".join(flashes(r)), detail=str(flashes(r)))
    conn = db()
    logged = conn.execute("SELECT details FROM audit_log WHERE action = "
                          "'receipt_bank_name_forgotten' ORDER BY id DESC LIMIT 1").fetchone()
    conn.close()
    s.check("that is in the audit log too", logged is not None
            and "DISTRIB ARIEG" in logged["details"])
    s.check("and the shop's receipts wait for the owner again", choice(spelt) is None,
            detail=str(choice(spelt)))
    r = oc.post("/admin/receipts/bank-names/999999/forget")
    s.check("one that is not there is a 404", r.status_code == 404, detail=str(r.status_code))
    s.check("the receipt that matched stays matched", snap(waiting)["bank_txn_id"] == "99300003"
            and snap(waiting)["bank_looked_at"] == stamp)
