# -*- coding: utf-8 -*-
"""Each bank line a receipt goes on is given a category in Pennylane.

The owner, 11 Dec 2026, looking at a payment the house had justified: "it
shouldn't justify it without a category"; and then: "can I get a report each
day into the accounts email of what it's categorised things to, so I can
change it if need be". WHAT IS WORTH TESTING, and why:

  ONE ALREADY GIVEN IS NEVER WRITTEN OVER. The accountant's category beats
  anything the house could choose, and it is asked of Pennylane fresh rather
  than read off the hourly copy.

  THE SAME PAYEE, NEVER A WORD IN COMMON. A payee's own payments -- by the
  bank's name for them, or the supplier -- are what Claude is shown and what
  is copied when it cannot be asked; never another payee who shares "France"
  or a town with them.

  WHAT WAS BOUGHT DECIDES. "It'll be both, as it's not always the same
  shops": a shop that sells all sorts is given what this receipt bought, not
  its last category; and only from the owner's list for money going out.

  NONE FITTING WELL, THE NEAREST, AND THE BETTER ONE NOTED -- never made.
  New categories are few and made by people ("say 10-15 max"), so the house
  only names one, once, however often it comes up.

  NEVER IN THE WAY. A refusal waits on its own clock: the receipt is filed on
  OneDrive regardless, and the category is tried again later.

  THE MORNING LIST NAMES EACH ONE, ONCE, the picked ones first; the
  accountant's and the owner's own are not on it, and a morning with nothing
  sends nothing.

  A CHANGE IS THE PAYEE'S FROM THEN ON, and can take the same payee's other
  payments with it -- the same action, done for each.

NOTHING HERE REACHES PENNYLANE, ANTHROPIC OR MICROSOFT, AND NOTHING IS MAILED.
"""
import html
import json
import re

from _harness import Suite, clients, db, flashes
import _harness
from test_receipts_from_a_phone import (Everything, FakePennylane, bank_line, make_link, one,
                                        photo, send, setting, synced_now, work)

m = _harness.m
TAG = "zzcategories"
TRANSPORT, MEALS, SOFTWARE, BANK, WORKSHOPS = (
    "99300001", "99300002", "99300003", "99300004", "99300005")
LIST = [
    {"id": int(TRANSPORT), "label": "Transports - \tTransport", "direction": "cash_out",
     "category_group": {"id": 77}},
    {"id": int(MEALS), "label": "Repas / Réception - Meals / hospitality",
     "direction": "cash_out", "category_group": {"id": 77}},
    {"id": int(SOFTWARE), "label": "Logiciels - Software", "direction": "cash_out",
     "category_group": {"id": 77}},
    {"id": int(BANK), "label": "Frais bancaires - Bank charges", "direction": "cash_out",
     "category_group": {"id": 77}},
    {"id": int(WORKSHOPS), "label": "Ateliers - Workshops", "direction": "cash_in",
     "category_group": {"id": 77}},
]
WORDS = {str(c["id"]): " ".join(c["label"].split()) for c in LIST}


class BooksPennylane(FakePennylane):
    """Pennylane with the owner's list of categories, and each line's own."""

    def __init__(self):
        super().__init__()
        self.lines = {}             # id -> what GET /transactions/{id} adds
        self.refuse_put = None
        self.refuse_list = None
        self.categories = list(LIST)

    def __call__(self, method, path, *, json_body=None, file=None, params=None, timeout=45):
        if method == "GET" and path == "/categories":
            self.calls.append((method, path, json_body, params))
            if self.refuse_list:
                return False, self.refuse_list
            return True, {"items": self.categories, "has_more": False, "next_cursor": None}
        if method == "GET" and path == "/category_groups":
            self.calls.append((method, path, json_body, params))
            return True, {"items": [{"id": 77, "label": "Suivi de trésorerie", "kind": "treasury"}],
                          "has_more": False}
        hit = re.fullmatch(r"/transactions/(\d+)", path)
        if hit and method == "GET":
            self.calls.append((method, path, json_body, params))
            return True, dict({"id": int(hit.group(1)), "categories": []},
                              **self.lines.get(hit.group(1), {}))
        hit = re.fullmatch(r"/transactions/(\d+)/categories", path)
        if hit and method == "PUT":
            self.calls.append((method, path, json_body, params))
            if self.refuse_put:
                return False, self.refuse_put
            given = [dict(c, label=WORDS.get(str(c["id"]), "")) for c in json_body]
            self.lines.setdefault(hit.group(1), {})["categories"] = given
            return True, given
        return super().__call__(method, path, json_body=json_body, file=file, params=params,
                                timeout=timeout)

    def put_on(self, tid):
        return [c[2] for c in self.asked("PUT", rf"/transactions/{tid}/categories")]


class Picker:
    """Claude's pick, stood in: what it was asked, and what it answers. It
    goes by the payee's own last category when the ask shows one, as Claude
    is told to, unless `always`; otherwise `answer`, with `better` named."""

    def __init__(self, answer=("Repas / Réception - Meals / hospitality", "a day pass")):
        self.answer, self.asked, self.always, self.better = answer, [], False, ""

    def __call__(self, ask, labels):
        self.asked.append((ask, list(labels)))
        if not self.answer:
            return {"error": "the model declined"}
        own = re.search(r"This payee's own earlier payments:\n- [^:\n]+: ([^\n(]+)", ask)
        if own and not self.always and own.group(1).strip() in labels:
            return {"category": own.group(1).strip(), "why": "as before", "better": self.better}
        return {"category": self.answer[0], "why": self.answer[1], "better": self.better}


def given(tid, when, amount, label, cats=None, supplier=None):
    """A bank line, with the categories it already has in Pennylane."""
    bank_line(tid, when, amount, label)
    conn = db()
    conn.execute("UPDATE pennylane_transactions SET categories = ?, supplier_id = ? WHERE id = ?",
                 (json.dumps([{"id": c, "label": WORDS[c], "weight": "1"} for c in cats])
                  if cats is not None else None, supplier, tid))
    conn.commit()
    conn.close()


def receipt_of(vendor):
    conn = db()
    row = conn.execute("SELECT * FROM receipt_snaps WHERE vendor = ? ORDER BY id DESC LIMIT 1",
                       (vendor,)).fetchone()
    conn.close()
    return row


def line_cats(tid):
    conn = db()
    row = conn.execute("SELECT categories FROM pennylane_transactions WHERE id = ?",
                       (tid,)).fetchone()
    conn.close()
    return [c["id"] for c in json.loads(row["categories"] or "[]")] if row else None


def photographed(anon, token, ev, vendor, when, total, passes=4):
    ev.reading = {"receipts": [one(vendor, when, total)], "unreadable": False}
    send(anon, token, photo())
    for _n in range(passes):
        work()
    return receipt_of(vendor)


def cleanup():
    conn = db()
    conn.execute("DELETE FROM receipt_snaps WHERE link_id IN (SELECT id FROM receipt_links "
                 "WHERE label LIKE ?) OR vendor LIKE 'Zz%'", (TAG + "%",))
    conn.execute("DELETE FROM receipt_links WHERE label LIKE ?", (TAG + "%",))
    conn.execute("DELETE FROM pennylane_transactions WHERE id LIKE '99200%'")
    conn.execute("DELETE FROM pennylane_categories WHERE id LIKE '9930%'")
    conn.execute("DELETE FROM app_settings WHERE key LIKE 'receipts_%'")
    conn.commit()
    conn.close()


def run():
    s = Suite("Each bank line a receipt goes on is given a category")
    oc, _ec, _owner, _emp = clients()
    anon = m.app.test_client()
    cleanup()
    today = m.house_today()
    day = lambda n: (today - m.timedelta(days=n)).isoformat()   # noqa: E731
    saved_picker = m.ask_receipt_category

    # ------------------------------------------------------------------
    s.section("Who a bank line paid, in the bank's own words")
    payee, key = m.bank_line_payee, m.bank_payee_key
    s.check("a card payment: the shop",
            payee("Card transaction of 75.80 EUR issued by Le Fournil LES CABANNES")
            == "Le Fournil LES CABANNES")
    s.check("the fee Wise adds is not part of the name",
            payee("Card transaction of 232.73 AUD issued by Anthropic* Claude Team "
                  "ANTHROPIC.COM (fee: 0.62 EUR)") == "Anthropic* Claude Team ANTHROPIC.COM")
    s.check("a transfer: the person or firm",
            payee("Sent money to Karina Waters (fee: 5.64 EUR)") == "Karina Waters"
            and payee("Paid to EDF clients particuliers") == "EDF clients particuliers")
    s.check("the same payee in another town is the same payee",
            key("Card transaction of 9.10 EUR issued by Autoroutes Asf VEDENE CEDEX")
            == key("Card transaction of 31.20 EUR issued by Autoroutes Asf NARBONNE") != set())
    s.check("and a person named either way round is one person",
            key("Sent money to Madame Utting Diane") == key("Sent money to Diane Utting") != set())
    s.check("two payees who share only “France” and a town are two payees",
            key("Card transaction of 4.10 EUR issued by Nespresso France S.a.s. PARIS")
            != key("Card transaction of 29.90 EUR issued by Basic Fit France PARIS"))
    s.check("a label with nothing in it naming anybody has no key, so nothing is copied by it",
            key("Card transaction of 12.00 EUR issued by 4512 3301") == set()
            and key("Card transaction of 8.00 EUR issued by SUMUP *AB") == set())

    # ------------------------------------------------------------------
    s.section("The categories, read with the bank lines")
    ev = Everything()
    ev.pl = BooksPennylane()
    with ev:
        given("99200092", day(2), -5.55, "Card transaction of 5.55 EUR issued by Zzkept Shop",
              cats=[MEALS])
        ev.pl.txns = [
            {"id": 99200091, "date": day(2), "label": "Card transaction of 5.00 EUR issued by "
             "Zzread Shop", "amount": "-5.00", "currency": "EUR", "attachment_required": True,
             "categories": [{"id": int(TRANSPORT), "label": "Transports - \tTransport",
                             "weight": "1.0"}]},
            {"id": 99200092, "date": day(2), "label": "Card transaction of 5.55 EUR issued by "
             "Zzkept Shop", "amount": "-5.55", "currency": "EUR", "attachment_required": True},
        ]
        conn = db()
        said = m.run_receipt_bank_sync_job(conn)
        conn.close()
        s.check("each line's categories are kept as Pennylane lists them, the label tidied",
                line_cats("99200091") == [TRANSPORT], detail=str(line_cats("99200091")))
        conn = db()
        kept = conn.execute("SELECT categories FROM pennylane_transactions WHERE id = '99200091'"
                            ).fetchone()["categories"]
        listed = {r["id"]: dict(r) for r in conn.execute(
            "SELECT * FROM pennylane_categories WHERE id LIKE '9930%'").fetchall()}
        conn.close()
        s.check("(“Transports - Transport”, not with Pennylane's tab in it)",
                "Transports - Transport" in kept and "\\t" not in kept, detail=kept)
        s.check("a list that does not say leaves the categories known, rather than wiping them",
                line_cats("99200092") == [MEALS], detail=str(line_cats("99200092")))
        s.check("the owner's own list is read with the bank lines, every one, and said",
                set(listed) == {TRANSPORT, MEALS, SOFTWARE, BANK, WORKSHOPS}
                and listed[TRANSPORT]["label"] == "Transports - Transport"
                and listed[WORKSHOPS]["direction"] == "cash_in"
                and listed[MEALS]["group_label"] == "Suivi de trésorerie"
                and "5 categories" in said, detail=said)
        ev.pl.categories = [c for c in LIST if str(c["id"]) != BANK]
        conn = db()
        m.run_receipt_bank_sync_job(conn)
        gone = conn.execute("SELECT gone_at FROM pennylane_categories WHERE id = ?",
                            (BANK,)).fetchone()
        conn.close()
        s.check("one taken off the list in Pennylane is marked gone, not deleted",
                gone and gone["gone_at"])
        ev.pl.categories = list(LIST)
        ev.pl.refuse_list = "Pennylane refused it (403): missing scope categories:readonly"
        conn = db()
        said = m.run_receipt_bank_sync_job(conn)
        panel = {p["name"]: p for p in m.receipt_setup(conn)}
        conn.close()
        s.check("a refusal is said, and the bank lines are still read: it is not the job's",
                "the categories were not read" in said and "bank lines read" in said, detail=said)
        s.check("and the receipts page says why, and what the key needs",
                not panel["Categories"]["ok"] and "missing scope" in panel["Categories"]["said"]
                and "categories and transactions allowed" in panel["Categories"]["said"],
                detail=str(panel.get("Categories")))
        ev.pl.refuse_list = None
        later = (m.datetime.now(m.timezone.utc) + m.timedelta(hours=8)).isoformat()
        conn = db()
        for vendor, why in (("Zzwaitedlist", "No category to give it: the list of categories "
                                              "has not been read from Pennylane yet"),
                            ("Zzrefusedline", "Pennylane would not take “Transports - Transport”: "
                                              "(422) category archived")):
            conn.execute(
                "INSERT INTO receipt_snaps (filename, sha256, received_at, vendor, set_aside_at, "
                "pl_category_error, pl_category_tries, pl_category_next_at) "
                "VALUES (?,?,?,?,?,?,1,?)",
                (f"{vendor}.jpg", f"{TAG}-{vendor}", m.datetime.now(m.timezone.utc).isoformat(),
                 vendor, m.datetime.now(m.timezone.utc).isoformat(), why, later))
        conn.commit()
        m.run_receipt_bank_sync_job(conn)
        panel = {p["name"]: p for p in m.receipt_setup(conn)}
        conn.close()
        s.check("one that waited for the list is let go as soon as it is read, not hours later",
                receipt_of("Zzwaitedlist")["pl_category_next_at"] is None
                and receipt_of("Zzrefusedline")["pl_category_next_at"] == later,
                detail=f"{dict(receipt_of('Zzwaitedlist'))}")
        s.check("read again, the refusal is forgotten and the panel says what happens",
                panel["Categories"]["ok"] and "the payee's other payments as the strongest hint"
                in panel["Categories"]["said"], detail=str(panel.get("Categories")))

    # ------------------------------------------------------------------
    s.section("A payment it justifies gets its payee's category")
    _r, token = make_link(oc, TAG + " phone")
    ev = Everything()
    ev.pl = BooksPennylane()
    picker = Picker()
    m.ask_receipt_category = picker
    try:
        with ev:
            given("99200001", day(40), -9.10, "Card transaction of 9.10 EUR issued by "
                  "Zzautoroute Asf NARBONNE", cats=[TRANSPORT])
            given("99200002", day(3), -12.34, "Card transaction of 12.34 EUR issued by "
                  "Zzautoroute Asf VEDENE CEDEX")
            synced_now()
            r = photographed(anon, token, ev, "Zzautoroute", day(3), 12.34)
            s.check("it goes on its line", r and r["bank_txn_id"] == "99200002"
                    and r["pl_matched_at"], detail=str(r and dict(r)))
            s.check("its line's own categories are asked of Pennylane fresh",
                    ev.pl.asked("GET", r"/transactions/99200002"))
            s.check("and, having none, it is given the payee's: copied from their other payment",
                    ev.pl.put_on("99200002") == [[{"id": int(TRANSPORT), "weight": "1"}]]
                    and r["pl_category_how"] == "copied" and r["pl_category_id"] == TRANSPORT
                    and r["pl_category_label"] == "Transports - Transport",
                    detail=f"{ev.pl.put_on('99200002')} {r and dict(r)}")
            s.check("saying which payment it came from",
                    "Zzautoroute Asf NARBONNE" in (r["pl_category_why"] or "")
                    and m.format_date_human(day(40)) in (r["pl_category_why"] or ""),
                    detail=r["pl_category_why"])
            s.check("kept here too, so the next payment to them copies it at once",
                    line_cats("99200002") == [TRANSPORT])
            ask = picker.asked[-1][0] if picker.asked else ""
            s.check("Claude was shown the payee's own payment, and gave the same",
                    f"This payee's own earlier payments:\n- {m.format_date_human(day(40))}: "
                    "Transports - Transport" in ask, detail=ask)
            s.check("and it is still filed on OneDrive", r["onedrive_at"])
            s.check("waiting for the morning list", r["pl_category_reported_at"] is None)

            # Already given in Pennylane, by the accountant since the last read.
            given("99200011", day(3), -14.20, "Card transaction of 14.20 EUR issued by "
                  "Zzfournil LES CABANNES")
            given("99200010", day(30), -3.10, "Card transaction of 3.10 EUR issued by "
                  "Zzfournil LES CABANNES", cats=[TRANSPORT])
            ev.pl.lines["99200011"] = {"categories": [
                {"id": int(MEALS), "label": "Repas / Réception - Meals / hospitality",
                 "weight": "1.0"}]}
            synced_now()
            r = photographed(anon, token, ev, "Zzfournil", day(3), 14.20)
            s.check("one the line already has in Pennylane is never written over",
                    r and r["pl_matched_at"] and not ev.pl.put_on("99200011")
                    and r["pl_category_how"] == "already" and r["pl_category_id"] == MEALS,
                    detail=f"{ev.pl.put_on('99200011')} {r and dict(r)}")
            s.check("(and it is not for the morning list: the house chose nothing)",
                    r["pl_category_reported_at"])

            # Another payee, who only shares "France" and a town.
            given("99200020", day(20), -4.10, "Card transaction of 4.10 EUR issued by "
                  "Zznespresso France S.a.s. PARIS", cats=[SOFTWARE])
            given("99200021", day(3), -29.90, "Card transaction of 29.90 EUR issued by "
                  "Zzbasicfit France PARIS")
            synced_now()
            r = photographed(anon, token, ev, "Zzbasicfit", day(3), 29.90)
            s.check("another payee's category is never copied",
                    r and r["pl_category_how"] != "copied" and r["pl_category_id"] != SOFTWARE,
                    detail=str(r and dict(r)))
            s.check("with nothing to copy, one is picked, and given",
                    r["pl_category_how"] == "picked" and r["pl_category_id"] == MEALS
                    and ev.pl.put_on("99200021") == [[{"id": int(MEALS), "weight": "1"}]]
                    and r["pl_category_why"] == "a day pass",
                    detail=f"{ev.pl.put_on('99200021')} {dict(r)}")
            ask, labels = picker.asked[-1] if picker.asked else ("", [])
            s.check("picked from the owner's list for money going out, never money coming in",
                    "Transports - Transport" in labels and "Logiciels - Software" in labels
                    and "Ateliers - Workshops" not in labels, detail=str(labels))
            s.check("and shown what was bought and how the house files its other payees",
                    "Shop: Zzbasicfit" in ask and "On the bank: Card transaction of 29.90" in ask
                    and "Zznespresso France S.a.s. PARIS: Logiciels - Software" in ask
                    and "Zzautoroute Asf" in ask, detail=ask)

            # The same supplier in Pennylane, under another name on the bank.
            given("99200031", day(25), -6.00, "Card transaction of 6.00 EUR issued by "
                  "Zzwholesale Depot TOULOUSE", cats=[BANK], supplier="8801")
            given("99200032", day(3), -33.30, "Card transaction of 33.30 EUR issued by "
                  "Zzsupply Online")
            ev.pl.lines["99200032"] = {"supplier": {"id": 8801}}
            synced_now()
            r = photographed(anon, token, ev, "Zzsupply", day(3), 33.30)
            s.check("the same supplier in Pennylane is the same payee, whatever the bank calls it",
                    r and r["pl_category_how"] == "copied" and r["pl_category_id"] == BANK,
                    detail=str(r and dict(r)))

            # A shop that sells all sorts: this receipt, not its last payment.
            given("99200081", day(30), -8.10, "Card transaction of 8.10 EUR issued by "
                  "Zzaction Discount FOIX", cats=[TRANSPORT])
            given("99200082", day(3), -18.20, "Card transaction of 18.20 EUR issued by "
                  "Zzaction Discount PAMIERS")
            synced_now()
            picker.always = True
            r = photographed(anon, token, ev, "Zzaction", day(3), 18.20)
            ask = picker.asked[-1][0] if picker.asked else ""
            s.check("a shop that sells all sorts: Claude is shown its last category",
                    "Zzaction Discount FOIX" not in ask.split("other payees:")[-1]
                    and f"{m.format_date_human(day(30))}: Transports - Transport" in ask,
                    detail=ask)
            s.check("and what this receipt bought is given, not that",
                    r and r["pl_category_how"] == "picked" and r["pl_category_id"] == MEALS
                    and ev.pl.put_on("99200082") == [[{"id": int(MEALS), "weight": "1"}]]
                    and r["pl_category_why"] == "a day pass", detail=str(r and dict(r)))

            # Claude cannot be asked: the payee's own last one.
            picker.answer = None
            given("99200085", day(2), -9.90, "Card transaction of 9.90 EUR issued by "
                  "Zzaction Discount VARILHES")
            synced_now()
            r = photographed(anon, token, ev, "Zzaction", day(2), 9.90)
            s.check("with Claude not answering, the payee's own last category is copied",
                    r and r["bank_txn_id"] == "99200085" and r["pl_category_how"] == "copied"
                    and r["pl_category_id"] == MEALS and not r["pl_category_tries"]
                    and "PAMIERS" in (r["pl_category_why"] or ""), detail=str(r and dict(r)))
            picker.answer = ("Repas / Réception - Meals / hospitality", "a day pass")

            # None fits well: the nearest is given, and the better one noted.
            picker.better = "Jardin - Garden"
            given("99200083", day(3), -23.30, "Card transaction of 23.30 EUR issued by "
                  "Zzpepiniere Jardins SAVERDUN")
            synced_now()
            r = photographed(anon, token, ev, "Zzpepiniere", day(3), 23.30)
            s.check("none fitting well, it is still given the nearest of the list",
                    r and r["pl_categorised_at"] and r["pl_category_id"] == MEALS
                    and ev.pl.put_on("99200083") == [[{"id": int(MEALS), "weight": "1"}]],
                    detail=str(r and dict(r)))
            s.check("and the category that would fit is noted on it",
                    r["pl_category_suggest"] == "Jardin - Garden", detail=r["pl_category_suggest"])
            s.check("nothing is made in Pennylane: the house never makes a category",
                    not ev.pl.asked("POST", r"/categories"))
            page = m.re.sub(r"\s+", " ", html.unescape(
                oc.get(f"/admin/receipts/{r['id']}").get_data(as_text=True)))
            s.check("its page says so beside the category given",
                    "None of your categories fits it well: “Jardin - Garden” would" in page,
                    detail=page[page.find("Category"):][:500])
            picker.better = "jardin -  GARDEN"
            given("99200084", day(2), -24.40, "Card transaction of 24.40 EUR issued by "
                  "Zzpepiniere Jardins MAZERES")
            synced_now()
            r2 = photographed(anon, token, ev, "Zzpepiniere", day(2), 24.40)
            ask = picker.asked[-1][0] if picker.asked else ""
            s.check("the next is shown the names already noted, so as not to make a near copy",
                    "Better categories already named" in ask and "Jardin - Garden" in ask,
                    detail=ask)
            s.check("and a name noted again is kept as first spelt, so it counts once",
                    r2 and r2["pl_category_suggest"] == "Jardin - Garden",
                    detail=str(r2 and r2["pl_category_suggest"]))
            conn = db()
            panel = {p["name"]: p for p in m.receipt_setup(conn)}
            conn.close()
            s.check("the receipts page counts what has been named, to make the few new ones from",
                    "“Jardin - Garden” (2)" in panel["Categories"]["said"],
                    detail=panel["Categories"]["said"])
            oc.post(f"/admin/receipts/{r['id']}/category", data={"category_id": TRANSPORT})
            s.check("a category the owner chooses is no longer a poor fit",
                    receipt_of_id(r["id"])["pl_category_suggest"] is None
                    and receipt_of_id(r["id"])["pl_category_how"] == "chosen")
            # A long name, in the list's own style, is kept whole.
            long_name = ("Dépenses personnelles / Compte courant d'associé - Personal expenses / "
                         "owner's current account")
            picker.better = long_name
            given("99200086", day(2), -26.60, "Card transaction of 26.60 EUR issued by "
                  "Zzsport Decathlon PAMIERS")
            synced_now()
            r = photographed(anon, token, ev, "Zzsport", day(2), 26.60)
            s.check("a better name in the list's own style, French then English, is kept whole",
                    r and r["pl_category_suggest"] == long_name,
                    detail=str(r and r["pl_category_suggest"]))
            picker.better = ""
            picker.always = False

            # Nothing to give it: waits on its own clock, and OneDrive goes on.
            picker.answer = None
            given("99200041", day(3), -41.40, "Card transaction of 41.40 EUR issued by "
                  "Zzneverseen Garage")
            synced_now()
            r = photographed(anon, token, ev, "Zzneverseen", day(3), 41.40)
            s.check("with nothing to copy and nothing picked, it waits, saying why",
                    r and r["pl_matched_at"] and not r["pl_categorised_at"]
                    and not ev.pl.put_on("99200041") and r["pl_category_tries"] == 1
                    and "the model declined" in (r["pl_category_error"] or ""),
                    detail=str(r and dict(r)))
            s.check("on its own clock, so the receipt is filed on OneDrive regardless",
                    r["onedrive_at"] and r["pl_category_next_at"]
                    and r["pl_category_next_at"] > m.datetime.now(m.timezone.utc).isoformat()
                    and not r["next_try_at"], detail=str(dict(r)))
            picker.answer = ("Transports - Transport", "a garage's tow")
            for _n in range(2):
                work()
            r = receipt_of("Zzneverseen")
            s.check("and not asked again before its time", not r["pl_categorised_at"]
                    and r["pl_category_tries"] == 1)
            setting("receipts_categorise", "1")
            conn = db()
            conn.execute("UPDATE receipt_snaps SET pl_category_next_at = ? WHERE id = ?",
                         ("2000-01-01T00:00:00+00:00", r["id"]))
            conn.commit()
            conn.close()
            work()
            r = receipt_of("Zzneverseen")
            s.check("when it is, it is given", r["pl_categorised_at"]
                    and r["pl_category_id"] == TRANSPORT and not r["pl_category_error"],
                    detail=str(dict(r)))

            # Pennylane refuses the category.
            ev.pl.refuse_put = "Pennylane refused it (403): missing scope transactions:all"
            given("99200051", day(3), -51.50, "Card transaction of 51.50 EUR issued by "
                  "Zzautoroute Asf MURET")
            synced_now()
            r = photographed(anon, token, ev, "Zzautoroute", day(3), 51.50)
            s.check("a refusal is kept, in words, and the line is not called categorised",
                    r and r["bank_txn_id"] == "99200051" and not r["pl_categorised_at"]
                    and "would not take “Transports - Transport”" in (r["pl_category_error"] or "")
                    and "missing scope" in (r["pl_category_error"] or ""),
                    detail=str(r and dict(r)))
            s.check("and the receipt is filed on OneDrive all the same", r["onedrive_at"])
            page = oc.get(f"/admin/receipts/{r['id']}").get_data(as_text=True)
            s.check("its page says so, with the button to try again now",
                    "missing scope transactions:all" in page and "Try again now" in page)
            ev.pl.refuse_put = None
            oc.post(f"/admin/receipts/{r['id']}/retry")
            work()
            r = receipt_of("Zzautoroute")
            s.check("tried again, it is given", r["pl_categorised_at"]
                    and r["pl_category_id"] == TRANSPORT, detail=str(dict(r)))

            # Pennylane refusing the key: held, not tried, no try spent.
            ev.pl.refuse_put = "Pennylane refused it (403): requires scope transactions:all"
            given("99200071", day(3), -71.70, "Card transaction of 71.70 EUR issued by "
                  "Zzautoroute Asf SEIX")
            synced_now()
            r = photographed(anon, token, ev, "Zzautoroute", day(3), 71.70)
            conn = db()
            held = m.receipt_setting(conn, "receipts_categories_error")
            conn.close()
            s.check("a refusal of the house's key spends no try, and holds every line back",
                    r and r["bank_txn_id"] == "99200071" and not r["pl_categorised_at"]
                    and not r["pl_category_tries"] and "transactions:all" in held,
                    detail=f"{held} {r and dict(r)}")
            ev.pl.refuse_put = None
            before = len(ev.pl.calls)
            conn = db()
            conn.execute("UPDATE receipt_snaps SET pl_category_next_at = NULL WHERE id = ?",
                         (r["id"],))
            conn.commit()
            conn.close()
            work()
            s.check("held, nothing is asked of Pennylane about it, however often the house looks",
                    not [c for c in ev.pl.calls[before:] if "99200071" in c[1]]
                    and not receipt_of("Zzautoroute")["pl_categorised_at"])
            oc.post(f"/admin/receipts/{r['id']}/retry")
            work()
            r = receipt_of("Zzautoroute")
            s.check("“Try again now”, pressed once the key is right, lets them all go on",
                    r["bank_txn_id"] == "99200071" and r["pl_categorised_at"]
                    and r["pl_category_id"] == TRANSPORT, detail=str(dict(r)))
            conn = db()
            conn.execute("UPDATE receipt_snaps SET set_aside_at = ? WHERE id = ?",
                         (m.datetime.now(m.timezone.utc).isoformat(), r["id"]))
            conn.commit()
            conn.close()

            # Switched off.
            setting("receipts_categorise", "0")
            given("99200061", day(3), -61.60, "Card transaction of 61.60 EUR issued by "
                  "Zzautoroute Asf AUCH")
            synced_now()
            before = len(ev.pl.calls)
            r = photographed(anon, token, ev, "Zzautoroute", day(3), 61.60)
            asked_line = [c for c in ev.pl.calls[before:]
                          if c[1] in ("/transactions/99200061", "/transactions/99200061/categories")]
            s.check("switched off, a payment is justified and nothing is asked about its category",
                    r and r["bank_txn_id"] == "99200061" and r["pl_matched_at"]
                    and not r["pl_categorised_at"] and not asked_line,
                    detail=f"{asked_line} {r and dict(r)}")
            setting("receipts_categorise", "1")
            conn = db()
            conn.execute("UPDATE receipt_snaps SET set_aside_at = ? WHERE id = ?",
                         (m.datetime.now(m.timezone.utc).isoformat(), r["id"]))
            conn.commit()
            conn.close()
    finally:
        m.ask_receipt_category = saved_picker

    # ------------------------------------------------------------------
    s.section("Changed from the receipt's page")
    ev = Everything()
    ev.pl = BooksPennylane()
    m.ask_receipt_category = Picker()
    try:
        with ev:
            for tid, n, town, total in (("99200005", 5, "TOULOUSE", 15.55),
                                        ("99200006", 6, "FOIX", 16.66)):
                given(tid, day(n), -total, f"Card transaction of {total:.2f} EUR issued by "
                      f"Zzautoroute Asf {town}")
                synced_now()
                photographed(anon, token, ev, "Zzautoroute", day(n), total)
            conn = db()
            rows = {r["bank_txn_id"]: r for r in conn.execute(
                "SELECT * FROM receipt_snaps WHERE vendor = 'Zzautoroute'").fetchall()}
            # The one on FOIX was given something else since.
            conn.execute("UPDATE receipt_snaps SET pl_category_label = ? WHERE id = ?",
                         (WORDS[MEALS], rows["99200006"]["id"]))
            conn.commit()
            conn.close()
            first = rows["99200002"]
            s.check("(two more of the payee's payments copied the same category)",
                    rows["99200005"]["pl_category_how"] == "copied"
                    and rows["99200005"]["pl_category_id"] == TRANSPORT)
            page = oc.get(f"/admin/receipts/{first['id']}").get_data(as_text=True)
            s.check("its page shows the category, where it came from, and the list to change it",
                    "Transports - Transport: the same as the payment to Zzautoroute Asf NARBONNE"
                    in m.re.sub(r"\s+", " ", page)
                    and 'name="category_id"' in page and "Frais bancaires - Bank charges" in page
                    and "Ateliers - Workshops" not in page,
                    detail=m.re.sub(r"\s+", " ", page)[page.find("Category") - 10:][:600])
            s.check("offering to change the payee's other payments the house gave the same one",
                    "And the 2 other payments to Zzautoroute Asf VEDENE CEDEX" in
                    m.re.sub(r"\s+", " ", page))
            puts = len(ev.pl.asked("PUT", r"/transactions/\d+/categories"))
            r = oc.post(f"/admin/receipts/{first['id']}/category",
                        data={"category_id": WORKSHOPS}, follow_redirects=True)
            s.check("a category for money coming in is refused, and nothing is sent",
                    any("Choose one of the categories" in f for f in flashes(r))
                    and len(ev.pl.asked("PUT", r"/transactions/\d+/categories")) == puts,
                    detail=str(flashes(r)))
            ev.pl.refuse_put = "Pennylane refused it (422): category archived"
            r = oc.post(f"/admin/receipts/{first['id']}/category",
                        data={"category_id": BANK, "others": "1"}, follow_redirects=True)
            again = receipt_of_id(first["id"])
            s.check("Pennylane refusing it changes nothing here, and says so",
                    any("would not take “Frais bancaires - Bank charges”" in f
                        and "category archived" in f for f in flashes(r))
                    and again["pl_category_id"] == TRANSPORT, detail=str(flashes(r)))
            ev.pl.refuse_put = None
            ev.pl.calls.clear()
            r = oc.post(f"/admin/receipts/{first['id']}/category",
                        data={"category_id": BANK, "others": "1"}, follow_redirects=True)
            changed = {tid: receipt_of_id(rows[tid]["id"]) for tid in ("99200002", "99200005",
                                                                        "99200051", "99200006")}
            s.check("the owner's choice goes to Pennylane",
                    ev.pl.put_on("99200002") == [[{"id": int(BANK), "weight": "1"}]]
                    and changed["99200002"]["pl_category_how"] == "chosen"
                    and changed["99200002"]["pl_category_id"] == BANK
                    and changed["99200002"]["pl_category_by_user_id"],
                    detail=f"{ev.pl.calls} {dict(changed['99200002'])}")
            s.check("and to the payee's other payments the house gave the same category",
                    ev.pl.put_on("99200005") == [[{"id": int(BANK), "weight": "1"}]]
                    and ev.pl.put_on("99200051") == [[{"id": int(BANK), "weight": "1"}]]
                    and changed["99200005"]["pl_category_id"] == BANK
                    and changed["99200051"]["pl_category_id"] == BANK)
            s.check("but not to one given something else since",
                    not ev.pl.put_on("99200006")
                    and changed["99200006"]["pl_category_label"] == WORDS[MEALS])
            s.check("the page says what happened to each",
                    any("is in Pennylane now" in f and "Changed 2 other payments" in f
                        for f in flashes(r)), detail=str(flashes(r)))
            page = oc.get(f"/admin/receipts/{first['id']}").get_data(as_text=True)
            s.check("and the page says who chose it",
                    "Frais bancaires - Bank charges: chosen by" in m.re.sub(r"\s+", " ", page))
            s.check("an owner's choice is not for the morning list: they made it",
                    changed["99200002"]["pl_category_reported_at"])

            # The payee's next payment: the owner's choice, ahead of a newer one.
            given("99200003", day(2), -2.20, "Card transaction of 2.20 EUR issued by "
                  "Zzautoroute Asf LABEGE", cats=[TRANSPORT])
            given("99200004", day(1), -17.77, "Card transaction of 17.77 EUR issued by "
                  "Zzautoroute Asf PAMIERS")
            synced_now()
            r = photographed(anon, token, ev, "Zzautoroute", day(1), 17.77)
            s.check("the payee's next payment copies the owner's choice, ahead of a newer one",
                    r and r["bank_txn_id"] == "99200004" and r["pl_category_id"] == BANK
                    and "LABEGE" not in (r["pl_category_why"] or ""),
                    detail=str(r and dict(r)))
    finally:
        m.ask_receipt_category = saved_picker

    # ------------------------------------------------------------------
    s.section("The morning list, to accounts")
    ev = Everything()
    ev.pl = BooksPennylane()
    with ev:
        conn = db()
        with m.app.test_request_context("/"):
            said = m.run_receipt_category_report_job(conn)
        conn.close()
        ours = [x for x in ev.mail if "Categories given in Pennylane" in x["subject"]]
        body = ours[0]["body"] if ours else ""
        s.check("its subject says how many are a poor fit",
                bool(ours) and ", 2 a poor fit" in ours[0]["subject"],
                detail=ours[0]["subject"] if ours else said)
        poor_at = body.find("None of yours fits well")
        s.check("those first, each with the category that would fit",
                0 <= poor_at < body.find("Picked by what was bought")
                and "Would fit better: “Jardin - Garden”, not on your list" in body,
                detail=body[:900])
        s.check("one email, to the accounts address",
                len(ours) == 1 and ours[0]["to"] == m.receipts_email_to(db()), detail=said)
        picked_at = body.find("Shop: Zzbasicfit")
        copied_at = body.find("Shop: Zzsupply")
        s.check("each payment named, with its category and where it came from",
                "Category: Repas / Réception - Meals / hospitality" in body
                and "Why: Picked by the house: a day pass" in body
                and "Category: Frais bancaires - Bank charges" in body, detail=body[:900])
        s.check("the picked ones first: those are the ones worth a look",
                0 <= picked_at < copied_at, detail=f"{picked_at} {copied_at}")
        zz = receipt_of("Zzbasicfit")
        with m.app.test_request_context("/"):
            its = m.house_url_for("admin_receipt", snap_id=zz["id"], _external=True) if zz else "?"
        s.check("each with a button to its page to change it",
                "Change it:\n" + its in body.replace("\r\n", "\n"), detail=its)
        s.check("drawn as one of the house's letters",
                "Change it" in (ours[0].get("html") or "") if ours else False)
        s.check("the accountant's own and the owner's own are not on it",
                "Shop: Zzfournil" not in body and body.count("Shop: Zzautoroute") >= 1
                and "chosen by" not in body, detail=body[:900])
        conn = db()
        with m.app.test_request_context("/"):
            said = m.run_receipt_category_report_job(conn)
        conn.close()
        s.check("each is listed once: the next morning has nothing, and sends nothing",
                len([x for x in ev.mail if "Categories given" in x["subject"]]) == 1
                and "nothing was given a category" in said, detail=said)
        setting("receipts_category_report", "0")
        conn = db()
        try:
            with m.app.test_request_context("/"):
                m.run_receipt_category_report_job(conn)
            refused = False
        except m.JobNotSetUp:
            refused = True
        conn.close()
        s.check("switched off, it says so rather than sending", refused)

    # ------------------------------------------------------------------
    s.section("The switches")
    page = oc.get("/admin/receipts").get_data(as_text=True)
    s.check("the receipts page offers both",
            'name="receipts_categorise"' in page and 'name="receipts_category_report"' in page)
    oc.post("/admin/receipts/settings", data={"receipts_auto_pennylane": "1"})
    conn = db()
    off = (m.receipt_setting(conn, "receipts_categorise"),
           m.receipt_setting(conn, "receipts_category_report"))
    conn.close()
    oc.post("/admin/receipts/settings", data={"receipts_auto_pennylane": "1",
                                              "receipts_categorise": "1",
                                              "receipts_category_report": "1"})
    conn = db()
    on = (m.receipt_setting(conn, "receipts_categorise"),
          m.receipt_setting(conn, "receipts_category_report"))
    conn.close()
    s.check("unticked they are saved off, ticked on", off == ("0", "0") and on == ("1", "1"),
            detail=f"{off} {on}")

    cleanup()
    return s


def receipt_of_id(snap_id):
    conn = db()
    row = conn.execute("SELECT * FROM receipt_snaps WHERE id = ?", (snap_id,)).fetchone()
    conn.close()
    return row


if __name__ == "__main__":
    print(run().report())
