# -*- coding: utf-8 -*-
"""Receipts read correctly, in French: checked, and read again when they do not add up.

The owner's words, 9 December 2026: "reads the invoices easily and most
importantly correctly -- remember they are mostly in French, picks up the
total easily." WHAT IS WORTH TESTING, and why:

  A FRENCH FIGURE IS NOT A PYTHON FLOAT. '1 234,56 €' is twelve hundred euros
  and '37,70' is thirty-seven. A form that read the first as an error, or a
  check that read the second as 3770, would be wrong on the paper the house
  actually gets.

  THE READING IS CHECKED THE WAY A BOOKKEEPER CHECKS IT. The total against the
  characters printed, before-VAT plus VAT against the total, each VAT line
  against its rate, the date not in the future (the day and month the wrong
  way round), the IBAN against its own check digits. One that fails is read
  again, harder, naming what did not add up; one that still fails WAITS for
  the owner, and is neither sent to Pennylane nor filed under figures that
  disagree with each other.

  ONE LINE PER VAT RATE. A supermarket's 5.5% food and 20% wine, a
  restaurant's 10% meal and 20% bottle: sent as the paper prints them, so the
  accountant does not split them again by hand -- and only when they add up.

NOTHING HERE REACHES ANTHROPIC OR PENNYLANE. The harness blocks both by name;
each check stands in its own and puts the blocked one back.
"""
import json

from _harness import Suite, clients, db
import _harness
from test_receipts_from_a_phone import Everything, one, photo, snap, work

m = _harness.m
VALID_IBAN = "FR7630006000011234567890189"


def reading(**over):
    """A clean French invoice's reading: everything agrees."""
    base = {"kind": "invoice", "vendor_name": "Bricomarché Foix SAS", "vendor_short": "Bricomarché",
            "spent_on": m.house_today().isoformat(), "amount": 1234.56, "tax_amount": 205.76,
            "amount_before_tax": 1028.80, "total_as_printed": "1 234,56 €", "currency": "EUR",
            "vat_lines": [{"rate": 20, "base": 1028.80, "tax": 205.76}],
            "total_sure": True, "payment_state": "to_pay", "iban": VALID_IBAN,
            "due_date": None}
    base.update(over)
    return base


def run():
    s = Suite("Receipts read correctly, in French")
    oc, _ec, _owner, _emp = clients()
    today = m.house_today()

    # ------------------------------------------------------------------
    s.section("Figures as France prints them")
    cases = [("1 234,56 €", 1234.56), ("37,70", 37.70), ("1.234,56", 1234.56),
             ("1 234,56", 1234.56), ("12,5", 12.5), ("1,234.56", 1234.56),
             ("43.20", 43.20), ("-12,00", -12.0), ("(5,00)", -5.0), ("1.234", 1234.0),
             ("TOTAL TTC 48,20 EUR", 48.20)]
    for text, want in cases:
        got = m.parse_printed_amount(text)
        s.check(f"'{text}' is {want}", got is not None and abs(got - want) < 0.001, detail=str(got))
    s.check("words with no figure are no figure", m.parse_printed_amount("Espèces") is None
            and m.parse_printed_amount(None) is None)

    s.section("An IBAN checks itself")
    s.check("a real IBAN, written in fours, passes", m.iban_clean("FR76 3000 6000 0112 3456 7890 189")
            == VALID_IBAN)
    s.check("one digit misread does not", m.iban_clean("FR76 3000 6000 0112 3456 7890 188") is None)
    s.check("nor does something that is not an IBAN", m.iban_clean("Crédit Agricole") is None)
    s.check("and it is written back in fours, to be read down a telephone",
            m.iban_spaced(VALID_IBAN) == "FR76 3000 6000 0112 3456 7890 189")

    # ------------------------------------------------------------------
    s.section("What a bookkeeper checks by eye")
    s.check("a French invoice that holds together raises nothing",
            m.receipt_reading_doubts(reading()) == [],
            detail=str(m.receipt_reading_doubts(reading())))
    found = m.receipt_reading_doubts(reading(amount=1028.80))
    s.check("the before-VAT figure taken for the total is caught",
            any("printed" in d for d in found), detail=str(found))
    found = m.receipt_reading_doubts(reading(amount_before_tax=1000.00))
    s.check("before VAT plus VAT that is not the total is caught",
            any("do not make the total" in d for d in found), detail=str(found))
    found = m.receipt_reading_doubts(reading(vat_lines=[{"rate": 20, "base": 1028.80, "tax": 105.76}]))
    s.check("a VAT line that is not its rate of its base is caught",
            any("would be" in d or "add up" in d for d in found), detail=str(found))
    later = (today + m.timedelta(days=40)).isoformat()
    found = m.receipt_reading_doubts(reading(spent_on=later))
    s.check("a date in the future -- the day and month swapped -- is caught",
            any("wrong way round" in d for d in found), detail=str(found))
    found = m.receipt_reading_doubts(reading(due_date=(today - m.timedelta(days=3)).isoformat()))
    s.check("a bill due before its own date is caught", any("due before" in d for d in found),
            detail=str(found))
    found = m.receipt_reading_doubts(reading(iban="FR7630006000011234567890188"))
    s.check("an IBAN to pay into that fails its check digits is caught",
            any("IBAN" in d for d in found), detail=str(found))
    found = m.receipt_reading_doubts(reading(total_sure=False))
    s.check("and a reader unsure of a digit says so, and is believed",
            any("not sure" in d for d in found), detail=str(found))

    # ------------------------------------------------------------------
    s.section("Read again, harder, when it does not add up")
    saved = m.read_receipt
    asked = []
    try:
        answers = [reading(amount=1028.80), reading()]
        m.read_receipt = lambda data, media_type="image/jpeg", recheck=None: (
            asked.append(recheck) or answers.pop(0))
        got, doubts = m.read_receipt_checked(b"x")
        s.check("a reading that does not add up is read a second time", len(asked) == 2)
        s.check("naming to the reader what did not add up",
                len(asked) > 1 and asked[1] and any("printed" in d for d in asked[1]),
                detail=str(asked[1:]))
        s.check("and the second reading, which holds together, is the one kept",
                got and got["amount"] == 1234.56 and doubts == [], detail=str(doubts))

        asked.clear()
        answers = [reading(amount=1028.80), reading(amount=1028.80)]
        got, doubts = m.read_receipt_checked(b"x")
        s.check("read twice and still wrong, the doubts stand", doubts, detail=str(doubts))

        asked.clear()
        answers = [reading(amount=1028.80), None]
        got, doubts = m.read_receipt_checked(b"x")
        s.check("a second reading that fails leaves the first and its doubts",
                got and got["amount"] == 1028.80 and doubts)

        asked.clear()
        answers = [reading()]
        got, doubts = m.read_receipt_checked(b"x")
        s.check("one that adds up first time is never paid for twice", len(asked) == 1)
    finally:
        m.read_receipt = saved

    s.section("What the reader is asked")
    requests = []

    class Client:
        def __init__(self, **kw):
            pass

    saved = (m.claude_structured, m.anthropic.Anthropic, m.ANTHROPIC_API_KEY)
    try:
        m.anthropic.Anthropic = Client
        m.ANTHROPIC_API_KEY = "zz-not-a-key"
        m.claude_structured = lambda client, **kw: (requests.append(kw) or (reading(), None))
        _harness.REAL_READ_RECEIPT(b"\xff\xd8 a jpeg")
        _harness.REAL_READ_RECEIPT(b"\xff\xd8 a jpeg", recheck=["the total was read as 9 but is printed 90"])
    finally:
        m.claude_structured, m.anthropic.Anthropic, m.ANTHROPIC_API_KEY = saved
    first, again = (requests + [{}, {}])[:2]
    s.check("by the most capable model", first.get("model") == "claude-opus-5-5",
            detail=str(first.get("model")))
    s.check("thinking hard the first time", first.get("effort") == "high", detail=str(first.get("effort")))
    s.check("and harder the second", again.get("effort") == "xhigh", detail=str(again.get("effort")))
    said = json.dumps(again.get("messages", ""), ensure_ascii=False)
    s.check("told what did not add up", "is printed 90" in said, detail=said[:200])
    system = first.get("system") or ""
    for words, why in [("Total TTC", "the total is the one with VAT"),
                       ("Total HT", "and never the one without"),
                       ("Rendu", "nor the change given back"),
                       ("comma for decimals", "French decimals"),
                       ("day first", "French dates"),
                       ("09310 Château-Verdun", "the house is the customer, not the supplier"),
                       ("293 B", "no VAT under the micro-entreprise rule"),
                       ("Avoir", "a credit note is one")]:
        s.check(f"the reader knows: {why}", words in system, detail=words)
    s.check("and its answer must carry the figure as printed, to be checked against",
            "total_as_printed" in m.RECEIPT_SCHEMA["required"]
            and "vat_lines" in m.RECEIPT_SCHEMA["required"])

    # ------------------------------------------------------------------
    s.section("One that still does not add up waits for the owner")
    bad = one("Bricomarché", today.isoformat(), 1028.80, tax=205.76, kind="invoice",
              amount_before_tax=1028.80, total_as_printed="1 234,56 €",
              vat_lines=[{"rate": 20, "base": 1028.80, "tax": 205.76}])
    with Everything(reading={"receipts": [bad]}, closer=dict(bad)) as ev:
        sid, _had = m.receive_receipt_photo(photo(), source="upload")
        work()
        work()
        row = snap(sid)
        s.check("it was read again, harder", ev.rechecks, detail=str(ev.read_calls))
        s.check("and its doubt is kept, in words", row["read_doubt"] and "printed" in row["read_doubt"],
                detail=str(row["read_doubt"]))
        s.check("it waits for the owner", m.receipt_stage(row) == "needs_you",
                detail=m.receipt_stage(row))
        s.check("and nothing went to Pennylane under figures that disagree",
                not ev.pl.asked("POST", r"/supplier_invoices/import"))
        s.check("nor to OneDrive", not ev.od.put, detail=str(ev.od.put))
        s.check("nor was it emailed the same day", not ev.mail)
        r = oc.get(f"/admin/receipts/{sid}")
        page = r.get_data(as_text=True)
        s.check("its page says what to check", r.status_code == 200 and "Check this one" in page
                and "printed" in page)
        r = oc.post(f"/admin/receipts/{sid}/save", data={
            "vendor": "Bricomarché", "spent_on": today.isoformat(), "total": "1 234,56",
            "tax": "205,76", "currency": "EUR", "invoice_number": "FA-2026-118",
            "payment_state": "to_pay", "iban": "FR76 3000 6000 0112 3456 7890 189",
            "due_date": (today + m.timedelta(days=30)).isoformat()})
        row = snap(sid)
        s.check("the owner types the total the French way and it is taken",
                row["total"] == 1234.56 and row["tax"] == 205.76, detail=f"{row['total']} {row['tax']}")
        s.check("with the bill's number, due date and IBAN",
                row["invoice_number"] == "FA-2026-118" and row["iban"] == VALID_IBAN and row["due_date"])
        s.check("and, checked, it no longer waits", m.receipt_stage(row) != "needs_you"
                and not m.receipt_doubtful(row), detail=m.receipt_stage(row))
        r = oc.post(f"/admin/receipts/{sid}/save", data={
            "vendor": "Bricomarché", "spent_on": today.isoformat(), "total": "1 234,56",
            "iban": "FR76 3000 6000 0112 3456 7890 188"})
        s.check("an IBAN that fails its check digits is refused, and nothing is saved",
                snap(sid)["iban"] == VALID_IBAN)

    good = one("Carrefour", today.isoformat(), 48.20, tax=8.03, total_as_printed="48,20")
    with Everything(reading={"receipts": [dict(good, amount=4.82)]}, closer=dict(good)) as ev:
        sid, _had = m.receive_receipt_photo(photo(), source="upload")
        work()
        row = snap(sid)
        s.check("a decimal misplaced on the first reading is put right by the second",
                row["total"] == 48.20 and not row["read_doubt"],
                detail=f"{row['total']} {row['read_doubt']}")
    conn = db()
    conn.execute("DELETE FROM expenses WHERE receipt_snap_id IN (SELECT id FROM receipt_snaps "
                 "WHERE vendor IN ('Bricomarché', 'Carrefour') AND source = 'upload')")
    conn.execute("DELETE FROM receipt_snaps WHERE vendor IN ('Bricomarché', 'Carrefour') "
                 "AND source = 'upload'")
    conn.commit()
    conn.close()

    # ------------------------------------------------------------------
    s.section("One line per VAT rate")
    shop = {"total": 40.70, "tax": 4.25, "description": None, "vendor": "Super U",
            "read_json": json.dumps({"vat_lines": [{"rate": 5.5, "base": 21.00, "tax": 1.16},
                                                   {"rate": 20, "base": 15.45, "tax": 3.09}]})}
    lines, tax = m.receipt_invoice_lines(shop)
    s.check("food at 5.5% and wine at 20% go as two lines, at their own rates",
            [l["vat_rate"] for l in lines] == ["FR_55", "FR_200"], detail=str(lines))
    s.check("which come to the total to the cent, VAT included",
            abs(sum(float(l["currency_amount"]) for l in lines) - 40.70) < 0.005
            and abs(sum(float(l["currency_tax"]) for l in lines) - 4.25) < 0.005, detail=str(lines))
    lines, _t = m.receipt_invoice_lines(dict(shop, total=40.00, tax=5.00))
    s.check("a total corrected since the reading is sent as one line, not as lines that "
            "no longer describe it", len(lines) == 1 and lines[0]["vat_rate"] == "mixed",
            detail=str(lines))
    odd = dict(shop, read_json=json.dumps({"vat_lines": [{"rate": 7, "base": 21.00, "tax": 1.47},
                                                         {"rate": 20, "base": 15.45, "tax": 3.09}]}))
    lines, _t = m.receipt_invoice_lines(dict(odd, total=41.01, tax=4.56))
    s.check("a rate France does not have is never sent as a code",
            len(lines) == 1, detail=str(lines))
    s.check("5.5% is FR_55 and nothing is FR_000, as Pennylane spells them",
            m.pennylane_vat_code(5.5) == "FR_55" and m.pennylane_vat_code(2.1) == "FR_21"
            and m.pennylane_vat_code(0) == "exempt" and m.pennylane_vat_code(20) == "FR_200")
    return s


if __name__ == "__main__":
    print(run().report())
