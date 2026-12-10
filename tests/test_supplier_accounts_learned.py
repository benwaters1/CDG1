# -*- coding: utf-8 -*-
"""Each supplier's category, learned from Pennylane's own books.

The owner said yes, 9 December 2026, to a receipt going into Pennylane under
the account the accountant already files that supplier under. WHAT IS WORTH
TESTING, and why:

  THE ACCOUNTANT'S CHOICE, NEVER OURS. The account is read back off the
  supplier's own invoices already filed in Pennylane. A supplier with nothing
  filed goes in with no account, as before -- a wrong account is worse than
  none, because nobody looks at one that is filled in.

  ONE VOTE PER INVOICE, BY ITS LARGEST LINE. A supplier of cleaning products
  who once sold a ladder is still cleaning products; the VAT account on every
  invoice is not a category at all.

  NEVER IN THE WAY. A refusal from Pennylane, or an account since closed,
  sends the receipt without one rather than holding it. And it is asked once a
  month, not once a receipt: six hundred receipts are not six hundred lookups.

NOTHING HERE REACHES PENNYLANE: its answers are stood in.
"""
import json
import re

from _harness import Suite, clients, db
import _harness
from test_receipts_from_a_phone import (Everything, FakePennylane, bank_line, one, photo, snap,
                                        synced_now, work)

m = _harness.m
SUPPLIER_ID = "990001"


def line(acct_id, number, amount):
    return {"ledger_account": {"id": acct_id, "number": number}, "currency_amount": str(amount)}


class BooksPennylane(FakePennylane):
    """Pennylane with a supplier's past invoices already filed."""

    def __init__(self, history, refuse_accounts=False, refuse_list=False):
        super().__init__()
        self.history, self.refuse_accounts, self.refuse_list = history, refuse_accounts, refuse_list

    def __call__(self, method, path, *, json_body=None, file=None, params=None, timeout=45):
        flt = json.loads((params or {}).get("filter") or "[]")
        if method == "GET" and path == "/supplier_invoices" \
                and any(f.get("field") == "supplier_id" for f in flt):
            self.calls.append((method, path, json_body, params))
            if self.refuse_list:
                return False, "Pennylane refused it (403): missing scope"
            return True, {"items": [inv for inv, _lines in self.history]}
        hit = re.fullmatch(r"/supplier_invoices/(\d+)/invoice_lines", path)
        if hit:
            self.calls.append((method, path, json_body, params))
            return True, {"items": next(ls for inv, ls in self.history
                                        if str(inv["id"]) == hit.group(1))}
        if path == "/supplier_invoices/import" and self.refuse_accounts and any(
                "ledger_account_id" in ln for ln in (json_body or {}).get("invoice_lines", [])):
            self.calls.append((method, path, json_body, params))
            return False, "Pennylane refused it (422): this ledger account is closed"
        return super().__call__(method, path, json_body=json_body, file=file, params=params,
                                timeout=timeout)


def forget(*ids):
    conn = db()
    conn.execute(f"DELETE FROM receipt_supplier_accounts WHERE pl_supplier_id IN "
                 f"({','.join('?' * len(ids))})", ids)
    conn.commit()
    conn.close()


def age(supplier_id, days):
    conn = db()
    conn.execute("UPDATE receipt_supplier_accounts SET learned_at = ? WHERE pl_supplier_id = ?",
                 ((m.datetime.now(m.timezone.utc) - m.timedelta(days=days)).isoformat(),
                  supplier_id))
    conn.commit()
    conn.close()


def cleanup():
    forget(SUPPLIER_ID, "501")
    conn = db()
    conn.execute("DELETE FROM expenses WHERE receipt_snap_id IN "
                 "(SELECT id FROM receipt_snaps WHERE vendor LIKE 'Zz%')")
    conn.execute("DELETE FROM receipt_snaps WHERE vendor LIKE 'Zz%'")
    conn.execute("DELETE FROM pennylane_transactions WHERE id LIKE '99100%'")
    conn.execute("DELETE FROM app_settings WHERE key LIKE 'receipts_%'")
    conn.commit()
    conn.close()


def run():
    s = Suite("Each supplier's category, learned from Pennylane")
    oc, _ec, _owner, _emp = clients()
    cleanup()
    today = m.house_today()

    # ------------------------------------------------------------------
    s.section("Which account, from the invoices filed before")
    pick = m.supplier_account_from_lines
    s.check("most of its invoices under one account: that account",
            pick([[line(11, "6061", 40)], [line(11, "6061", 52)], [line(15, "6152", 300)]])
            == (11, "6061", 2, 3))
    s.check("each invoice counts once, by its largest line: the ladder among the cleaning "
            "products does not move the supplier",
            pick([[line(12, "6063", 180), line(13, "6068", 12)], [line(13, "6068", 30)],
                  [line(13, "6068", 41)]])[1] == "6068")
    s.check("the VAT and the supplier's own account are not a category",
            pick([[line(20, "445660", 900), line(21, "401000", 900), line(11, "6061", 10)]])[1]
            == "6061")
    s.check("a fixed asset is one", pick([[line(30, "2154", 4200)]])[1] == "2154")
    s.check("a tie goes to the newer filing",
            pick([[line(11, "6061", 10)], [line(15, "6152", 10)]])[1] == "6061"
            and pick([[line(15, "6152", 10)], [line(11, "6061", 10)]])[1] == "6152")
    s.check("nothing filed yet is nothing, never a guess",
            pick([[{"ledger_account": None, "currency_amount": "20"}], []]) is None)

    # ------------------------------------------------------------------
    s.section("Asked once a month, not once a receipt")
    filed = [({"id": 7000 + n, "date": f"2026-{(n % 11) + 1:02d}-10"},
              [line(4242, "6061", 30 + n)]) for n in range(10)]
    conn = db()
    chart = conn.execute("SELECT label FROM pennylane_accounts WHERE number = '6061'").fetchone()
    conn.close()
    ev = Everything()
    ev.pl = BooksPennylane(filed)
    with ev:
        ok, got = m.learn_supplier_account(SUPPLIER_ID)
        lines_asked = ev.pl.asked("GET", r"/supplier_invoices/\d+/invoice_lines")
        listed = ev.pl.asked("GET", r"/supplier_invoices")
        s.check("its invoices are listed by supplier",
                listed and json.loads(listed[0][3]["filter"]) == [
                    {"field": "supplier_id", "operator": "eq", "value": SUPPLIER_ID}],
                detail=str(listed[:1]))
        newest = sorted(filed, key=lambda f: f[0]["date"], reverse=True)[:8]
        s.check("and the lines of the newest eight read, no more",
                sorted(c[1] for c in lines_asked)
                == sorted(f"/supplier_invoices/{f[0]['id']}/invoice_lines" for f in newest),
                detail=str([c[1] for c in lines_asked]))
        s.check("the account learned is the accountant's, by its id in the chart",
                ok and got and got["ledger_account_id"] == 4242 and got["ledger_number"] == "6061"
                and got["learned_from"] == "8 of its last 8 filed invoices", detail=str(got))
        s.check("named as the chart names it",
                got and got["ledger_label"] == (chart["label"] if chart else None))
        before = len(ev.pl.calls)
        again = m.learn_supplier_account(SUPPLIER_ID)
        s.check("asked again the same month, Pennylane is not", len(ev.pl.calls) == before
                and again[1]["ledger_account_id"] == 4242)
        age(SUPPLIER_ID, m.RECEIPT_ACCOUNT_RELEARN_DAYS + 1)
        m.learn_supplier_account(SUPPLIER_ID)
        s.check("a month on, it is read again, in case the accountant moved it",
                len(ev.pl.calls) > before)

    forget(SUPPLIER_ID)
    ev = Everything()
    ev.pl = BooksPennylane([({"id": 7101, "date": "2026-11-02"},
                             [{"ledger_account": None, "currency_amount": "90"}])])
    with ev:
        ok, got = m.learn_supplier_account(SUPPLIER_ID)
        s.check("a supplier with nothing filed has no account, and it says why",
                ok and got is None and db().execute(
                    "SELECT learned_from FROM receipt_supplier_accounts WHERE pl_supplier_id = ?",
                    (SUPPLIER_ID,)).fetchone()[0] == "none of its 1 invoices in Pennylane is filed yet")
        before = len(ev.pl.calls)
        age(SUPPLIER_ID, 3)
        m.learn_supplier_account(SUPPLIER_ID)
        s.check("it is not asked again for a week", len(ev.pl.calls) == before)
        age(SUPPLIER_ID, m.RECEIPT_ACCOUNT_RETRY_DAYS + 1)
        m.learn_supplier_account(SUPPLIER_ID)
        s.check("then it is, sooner than a month: its first may be filed any day",
                len(ev.pl.calls) > before)

    # ------------------------------------------------------------------
    s.section("Sent under it, and never held up by it")
    synced_now()
    day = lambda n: (today - m.timedelta(days=n)).isoformat()   # noqa: E731
    forget("501")
    bank_line("99100101", day(2), -186.40, "PRLV EDF ZZ 1204")
    reading = one("Zzélectricité", day(4), 186.40, tax=31.07)
    ev = Everything(reading={"receipts": [reading]})
    ev.pl = BooksPennylane(filed)
    with ev:
        sid, _had = m.receive_receipt_photo(photo(), source="upload")
        work()
        sent = ev.pl.asked("POST", r"/supplier_invoices/import")
        body = sent[-1][2] if sent else {}
        s.check("a receipt from a supplier the accountant files under 6061 goes in under 6061",
                body.get("invoice_lines") and all(ln.get("ledger_account_id") == 4242
                                                  for ln in body["invoice_lines"]),
                detail=str(body.get("invoice_lines")))
        s.check("and never under an account number Pennylane does not take",
                not any("ledger_account_number" in ln for ln in body.get("invoice_lines") or []))
        row = snap(sid)
        s.check("its page says what it was filed under",
                row["pl_sent_at"] and (row["pl_account"] or "").startswith("6061")
                and "Filed under 6061" in oc.get(f"/admin/receipts/{sid}").get_data(as_text=True),
                detail=str(row["pl_account"]))

    forget("501")
    bank_line("99100102", day(2), -64.10, "PRLV EDF ZZ 1205")
    reading = one("Zzélectricité", day(5), 64.10, tax=10.68)
    ev = Everything(reading={"receipts": [reading]})
    ev.pl = BooksPennylane(filed, refuse_accounts=True)
    with ev:
        sid, _had = m.receive_receipt_photo(photo(), source="upload")
        work()
        sent = ev.pl.asked("POST", r"/supplier_invoices/import")
        row = snap(sid)
        s.check("an account Pennylane refuses is dropped, and the receipt sent without it",
                len(sent) == 2 and "ledger_account_id" in sent[0][2]["invoice_lines"][0]
                and "ledger_account_id" not in sent[1][2]["invoice_lines"][0]
                and row["pl_sent_at"] and not row["pl_account"],
                detail=f"{len(sent)} {row['pl_error']}")

    forget("501")
    bank_line("99100103", day(2), -12.90, "PRLV EDF ZZ 1206")
    reading = one("Zzélectricité", day(6), 12.90, tax=2.15)
    ev = Everything(reading={"receipts": [reading]})
    ev.pl = BooksPennylane(filed, refuse_list=True)
    with ev:
        sid, _had = m.receive_receipt_photo(photo(), source="upload")
        work()
        row = snap(sid)
        s.check("Pennylane refusing to list the supplier's invoices does not hold the receipt",
                row["pl_sent_at"] and not row["pl_error"], detail=str(row["pl_error"]))
        s.check("and the refusal is kept, so it is not asked again on every receipt",
                "would not list" in (db().execute(
                    "SELECT learned_from FROM receipt_supplier_accounts WHERE pl_supplier_id = '501'"
                ).fetchone() or [""])[0])

    cleanup()
    return s


if __name__ == "__main__":
    print(run().report())
