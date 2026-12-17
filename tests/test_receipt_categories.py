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

  MOVED ONCE IT IS MADE. A payment the house gave the nearest, or one the
  owner noted a better category for, is looked at again when categories are
  added to the list: moved to the one noted, by name, without asking; else
  to one of the new ones only where it fits better. Never one changed in
  Pennylane since, never the owner's own choice unless they noted one, and
  each once for the categories made.

  SPLIT WHEN IT BOUGHT SEVERAL KINDS. The owner: "a Super U shop that's half
  food and half cleaning could be split across two categories". Shared out by
  the receipt's own lines; a small part goes with the largest; parts that do
  not come to the total are no split at all; the parts add up to the total to
  the cent and the weights to 1 exactly. The owner can split one by hand, and
  a split is never moved to a new category by itself.

  THE MORNING EMAIL TELLS WHAT WAS DONE, ONCE. The owner: "I need an email
  summary of what's occurred each day to check and make sure things are in
  the right spot". Each receipt put on a bank line, with the line and its
  category; moves and poor fits first; what was set aside. A category the
  owner chose themselves is not news to them, and a morning with nothing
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
# Made later, by people: the house never makes one.
GARDEN, VEHICLES, SPORT = "99300006", "99300007", "99300008"
NEW = [
    {"id": int(GARDEN), "label": "Jardin - Garden", "direction": "cash_out",
     "category_group": {"id": 77}},
    {"id": int(VEHICLES), "label": "Véhicules / Entretien - Vehicles & maintenance",
     "direction": "cash_out", "category_group": {"id": 77}},
    {"id": int(SPORT), "label": "Sport - Sport", "direction": "cash_out",
     "category_group": {"id": 77}},
]
WORDS = {str(c["id"]): " ".join(c["label"].split()) for c in LIST + NEW}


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
        self.by_shop = {}
        self.mixed = set()          # shops whose receipts may hold several kinds

    def __call__(self, ask, labels):
        answer = self._answer(ask, labels)
        if "error" not in answer:
            answer["mixed"] = any(f"Shop: {shop}\n" in ask for shop in self.mixed)
        return answer

    def _answer(self, ask, labels):
        self.asked.append((ask, list(labels)))
        for shop, (category, why) in self.by_shop.items():
            if f"Shop: {shop}\n" in ask:
                return {"category": category, "why": why, "better": ""}
        if not self.answer:
            return {"error": "the model declined"}
        own = re.search(r"This payee's own earlier payments:\n- [^:\n]+: ([^\n(]+)", ask)
        if own and not self.always and own.group(1).strip() in labels:
            return {"category": own.group(1).strip(), "why": "as before", "better": self.better}
        return {"category": self.answer[0], "why": self.answer[1], "better": self.better}


class Splitter:
    """Claude's share-out of a receipt between categories, stood in: what it
    was asked and shown, and its answer for each total."""

    def __init__(self):
        self.asked, self.answers = [], {}

    def __call__(self, ask, labels, block):
        self.asked.append((ask, list(labels), block))
        hit = re.search(r"Total to share out: ([\d.]+)", ask)
        answer = self.answers.get(hit.group(1) if hit else "")
        return answer if answer is not None else {"error": "the model declined"}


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


def receipt_on(tid):
    """The receipt on this bank line, set aside or not."""
    conn = db()
    row = conn.execute("SELECT * FROM receipt_snaps WHERE bank_txn_id = ? "
                       "ORDER BY set_aside_at IS NOT NULL, id DESC LIMIT 1", (tid,)).fetchone()
    conn.close()
    return row


def hours_ago(n):
    return (m.datetime.now(m.timezone.utc) - m.timedelta(hours=n)).isoformat()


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
    s.section("Split between categories, when it bought several kinds")
    ev = Everything()
    ev.pl = BooksPennylane()
    picker, splitter = Picker(), Splitter()
    saved_splitter = m.ask_receipt_split
    m.ask_receipt_category, m.ask_receipt_split = picker, splitter

    def part(cat, amount, what=""):
        return {"category": WORDS[cat], "amount": amount, "what": what}

    def plain(response):
        return m.re.sub(r"\s+", " ", html.unescape(response.get_data(as_text=True)))

    try:
        with ev:
            picker.by_shop = {"Zzsuperu": ("Repas / Réception - Meals / hospitality", "groceries")}
            picker.mixed = {"Zzsuperu"}
            splitter.answers = {
                "42.30": {"parts": [part(MEALS, 30.20, "food for the kitchen"),
                                    part(TRANSPORT, 12.10, "fuel")], "why": "by line"},
                "25.00": {"parts": [part(MEALS, 22.00, "food"),
                                    part(TRANSPORT, 3.00, "a car air freshener")], "why": ""},
                "50.00": {"parts": [part(MEALS, 30.00, "food"), part(TRANSPORT, 15.00, "fuel")],
                          "why": ""},
            }
            given("99200101", day(4), -42.30, "Card transaction of 42.30 EUR issued by "
                  "Zzsuperu Market FOIX")
            synced_now()
            ev.reading = {"receipts": [one("Zzsuperu", day(4), 42.30, tax=3.59, vat_lines=[
                {"rate": 5.5, "base": 28.63, "tax": 1.57},
                {"rate": 20.0, "base": 10.08, "tax": 2.02}])], "unreadable": False}
            send(anon, token, photo())
            for _n in range(4):
                work()
            r = receipt_on("99200101")
            parts = m.receipt_split_of(r) if r else []
            s.check("a receipt that bought several kinds is split between categories by its lines",
                    r and r["pl_category_how"] == "split"
                    and [(p["id"], p["amount"]) for p in parts] == [(MEALS, 30.20), (TRANSPORT, 12.10)],
                    detail=str(r and dict(r)))
            s.check("sent to Pennylane as weights adding up to exactly 1",
                    ev.pl.put_on("99200101") == [[{"id": int(MEALS), "weight": "0.713948"},
                                                  {"id": int(TRANSPORT), "weight": "0.286052"}]],
                    detail=str(ev.pl.put_on("99200101")))
            ask, _labels, block = splitter.asked[-1] if splitter.asked else ("", [], {})
            s.check("Claude is shown the receipt itself, its total, the category given, and its "
                    "VAT summary as a check on the sums",
                    block.get("type") == "image" and block["source"]["media_type"] == "image/jpeg"
                    and "Total to share out: 42.30 EUR" in ask
                    and "before its lines were looked at: Repas / Réception - Meals / hospitality"
                    in ask and "5.5% on 28.63, VAT 1.57; 20% on 10.08, VAT 2.02" in ask,
                    detail=ask)
            s.check("kept here as Pennylane has it, with each part's share",
                    line_cats("99200101") == [MEALS, TRANSPORT]
                    and r["pl_category_label"] == "Repas / Réception - Meals / hospitality (71%), "
                                                  "Transports - Transport (29%)",
                    detail=str(r and r["pl_category_label"]))
            raw = oc.get(f"/admin/receipts/{r['id']}")
            page = plain(raw)
            s.check("its page gives each part, its amount and what it bought, and who split it",
                    f"{m.money(30.20)} Repas / Réception - Meals / hospitality (food for the "
                    f"kitchen); {m.money(12.10)} Transports - Transport (fuel): split by the house, "
                    "by what each line of the receipt bought" in page,
                    detail=page[page.find("Category"):][:700])
            s.check("with the split there to change, and no note of a better category",
                    "Change the split" in page and 'value="30.20"' in page
                    and 'value="12.10"' in page and 'name="better"' not in page)

            given("99200102", day(3), -25.00, "Card transaction of 25.00 EUR issued by "
                  "Zzsuperu Market PAMIERS")
            synced_now()
            r = photographed(anon, token, ev, "Zzsuperu", day(3), 25.00)
            s.check("a small part of another kind goes with the rest: one category, not split",
                    r and r["pl_category_how"] == "picked" and not r["pl_category_split"]
                    and r["pl_category_id"] == MEALS and r["pl_category_why"] == "groceries"
                    and ev.pl.put_on("99200102") == [[{"id": int(MEALS), "weight": "1"}]],
                    detail=str(r and dict(r)))
            given("99200103", day(2), -50.00, "Card transaction of 50.00 EUR issued by "
                  "Zzsuperu Market VARILHES")
            synced_now()
            r = photographed(anon, token, ev, "Zzsuperu", day(2), 50.00)
            s.check("parts that do not come to the total are no split, and why is kept beside it",
                    r and r["pl_category_how"] in ("picked", "copied") and not r["pl_category_split"]
                    and "not split: its lines were read as coming to 45.00, not its total of 50.00"
                    in (r["pl_category_why"] or ""), detail=str(r and dict(r)))
            given("99200104", day(1), -33.00, "Card transaction of 33.00 EUR issued by "
                  "Zzsuperu Market SAVERDUN")
            synced_now()
            r = photographed(anon, token, ev, "Zzsuperu", day(1), 33.00)
            s.check("Claude unable to look at its lines, it still gets its one category, and says so",
                    r and r["pl_categorised_at"] and r["pl_category_id"] == MEALS
                    and not r["pl_category_split"] and not r["pl_category_error"]
                    and "not split: Claude could not look at its lines" in (r["pl_category_why"] or ""),
                    detail=str(r and dict(r)))
            asked = len(splitter.asked)
            given("99200105", day(2), -20.00, "Card transaction of 20.00 EUR issued by "
                  "Zzbrico Depot FOIX")
            synced_now()
            r = photographed(anon, token, ev, "Zzbrico", day(2), 20.00)
            s.check("one that bought one kind of thing is never looked at to split",
                    r and r["pl_categorised_at"] and len(splitter.asked) == asked
                    and not r["pl_category_split"], detail=str(r and dict(r)))

            # The owner's split, by the amounts on the paper.
            third = receipt_on("99200103")
            url = f"/admin/receipts/{third['id']}/category-split"
            puts = len(ev.pl.asked("PUT", r"/transactions/\d+/categories"))
            said = []
            for form, words in (
                    ({"cat_1": MEALS, "amount_1": "30", "cat_2": TRANSPORT, "amount_2": "15"},
                     f"the parts come to {m.money(45)}, not the receipt's {m.money(50)}"),
                    ({"cat_1": MEALS, "cat_2": TRANSPORT}, "only one amount can be left empty"),
                    ({"cat_1": MEALS, "amount_1": "20", "cat_2": MEALS},
                     "each part needs a category of its own"),
                    ({"cat_1": MEALS, "amount_1": "50"}, "a split needs two parts"),
                    ({"cat_1": MEALS, "amount_1": "40", "amount_2": "10"},
                     "part 2 has an amount but no category"),
                    ({"cat_1": MEALS, "amount_1": "40", "cat_2": WORKSHOPS},
                     "part 2's category is not on your list"),
                    ({"cat_1": MEALS, "amount_1": "60", "cat_2": TRANSPORT}, "leaving nothing"),
                    ({"cat_1": MEALS, "amount_1": "abc", "cat_2": TRANSPORT},
                     "is not an amount above nothing")):
                got = [html.unescape(f) for f in flashes(oc.post(url, data=form,
                                                                  follow_redirects=True))]
                if not any(words in f and "Nothing was changed" in f for f in got):
                    said.append((words, got))
            s.check("a split that does not hold together is refused, saying why, and nothing is sent",
                    not said and len(ev.pl.asked("PUT", r"/transactions/\d+/categories")) == puts
                    and not receipt_on("99200103")["pl_category_split"], detail=str(said))
            r = oc.post(url, data={"cat_1": MEALS, "amount_1": "35,00", "cat_2": TRANSPORT,
                                   "amount_2": ""}, follow_redirects=True)
            third = receipt_on("99200103")
            s.check("the owner's split, one amount left empty to take the rest, goes to Pennylane",
                    ev.pl.put_on("99200103")[-1:] == [[{"id": int(MEALS), "weight": "0.7"},
                                                       {"id": int(TRANSPORT), "weight": "0.3"}]]
                    and [(p["id"], p["amount"]) for p in m.receipt_split_of(third)]
                    == [(MEALS, 35.0), (TRANSPORT, 15.0)]
                    and third["pl_category_how"] == "chosen" and third["pl_category_by_user_id"],
                    detail=f"{ev.pl.put_on('99200103')} {dict(third)}")
            s.check("and says what it did",
                    any(f"Split in Pennylane: {m.money(35)} to Repas / Réception - Meals / "
                        f"hospitality; {m.money(15)} to Transports - Transport" in f
                        for f in flashes(r)), detail=str(flashes(r)))
            page = plain(oc.get(f"/admin/receipts/{third['id']}"))
            s.check("its page says who split it", "Transports - Transport: split by" in page,
                    detail=page[page.find("Category"):][:600])
            r = oc.post(f"/admin/receipts/{third['id']}/category-note",
                        data={"better": "Groceries"}, follow_redirects=True)
            s.check("a split takes no note of a better category: its parts are changed instead",
                    any("is split between categories" in f for f in flashes(r))
                    and receipt_on("99200103")["pl_category_suggest"] is None,
                    detail=str(flashes(r)))
            oc.post(f"/admin/receipts/{third['id']}/category", data={"category_id": MEALS})
            s.check("given one category instead, it is no longer split",
                    receipt_on("99200103")["pl_category_split"] is None
                    and ev.pl.put_on("99200103")[-1] == [{"id": int(MEALS), "weight": "1"}])
            oc.post(url, data={"cat_1": MEALS, "amount_1": "35", "cat_2": TRANSPORT})
            s.check("(split again, for the morning)",
                    len(m.receipt_split_of(receipt_on("99200103"))) == 2)

            # What a split may be.
            by = {WORDS[c]: {"id": c, "label": WORDS[c]} for c in (MEALS, TRANSPORT, SOFTWARE, BANK)}
            split = m.receipt_split_parts
            parts, why = split([part(MEALS, 60.00), part(TRANSPORT, 25.00), part(SOFTWARE, 14.95),
                                part(BANK, 0.40)], 100.00, by)
            s.check("a part too small goes with the largest, which takes the cents so the parts "
                    "come to the total exactly",
                    parts and [(p["id"], p["amount"]) for p in parts]
                    == [(MEALS, 60.05), (TRANSPORT, 25.00), (SOFTWARE, 14.95)]
                    and [p["weight"] for p in parts] == ["0.6005", "0.25", "0.1495"] and why == "",
                    detail=str(parts))
            parts, _why = split([part(MEALS, 40), part(TRANSPORT, 30), part(SOFTWARE, 20),
                                 part(BANK, 10)], 100.00, by)
            s.check("never more than three parts",
                    parts and [(p["id"], p["amount"]) for p in parts]
                    == [(MEALS, 50.0), (TRANSPORT, 30.0), (SOFTWARE, 20.0)], detail=str(parts))
            parts, why = split([part(MEALS, 185), part(TRANSPORT, 15)], 200.00, by)
            s.check("nor a part under a tenth of the total, however many euros",
                    parts is None and why == "", detail=f"{parts} {why}")
            parts, _why = split([part(MEALS, 20), part(MEALS, 10), part(TRANSPORT, 20)], 50.00, by)
            s.check("two lines of one category are one part",
                    parts and [(p["id"], p["amount"]) for p in parts]
                    == [(MEALS, 30.0), (TRANSPORT, 20.0)], detail=str(parts))
            parts, why = split([part(MEALS, 30), {"category": "Ateliers - Workshops",
                                                  "amount": 20, "what": ""}], 50.00, by)
            s.check("a category not on the list for money going out is no split",
                    parts is None and "not on your list" in why, detail=why)
            weights = [m.receipt_split_weights(a, t) for a, t in (([3.34, 3.33, 3.33], 10.00),
                                                                ([30.20, 12.10], 42.30),
                                                                ([0.07, 0.03], 0.10),
                                                                ([10.00, 10.00, 10.00], 30.00))]
            s.check("Pennylane's weights: at most 7 decimals, adding up to exactly 1",
                    weights[0] == ["0.334", "0.333", "0.333"]
                    and weights[3] == ["0.3333334", "0.3333333", "0.3333333"]
                    and all(sum(m.Decimal(w) for w in ws) == 1
                            and all(len(w.partition(".")[2]) <= 7 for w in ws) for ws in weights),
                    detail=str(weights))
            now = m.datetime.now(m.timezone.utc)
            due = {"pl_matched_at": (now - m.timedelta(days=20)).isoformat(), "bank_txn_id": "1",
                   "pl_categorised_at": (now - m.timedelta(days=20)).isoformat(),
                   "pl_category_how": "picked", "pl_category_suggest": "Groceries",
                   "pl_category_split": None, "pl_category_rechecked_at": None,
                   "pl_category_next_at": None}
            ctx = {"categorise_on": True, "categories_new_at": (now - m.timedelta(days=10)).isoformat()}
            s.check("a split is never moved to a new category by itself, whatever else it carries",
                    m.receipt_recheck_due(due, ctx)
                    and not m.receipt_recheck_due({**due, "pl_category_split": "[{}]"}, ctx))
            s.check("a receipt whose file cannot be opened is not looked at",
                    m.receipt_document_block({"filename": "zz-not-there.jpg"}) is None)
    finally:
        m.ask_receipt_category, m.ask_receipt_split = saved_picker, saved_splitter

    # ------------------------------------------------------------------
    s.section("Noted by the owner, and moved once it is made")
    ev = Everything()
    ev.pl = BooksPennylane()
    picker = Picker()
    m.ask_receipt_category = picker
    try:
        with ev:
            never = receipt_of("Zzneverseen")
            r = oc.post(f"/admin/receipts/{never['id']}/category-note",
                        data={"better": "  Vehicles   and maintenance "}, follow_redirects=True)
            s.check("the owner can name the category that would fit, in their own words",
                    receipt_of_id(never["id"])["pl_category_suggest"] == "Vehicles and maintenance"
                    and any("Noted: “Vehicles and maintenance”" in f for f in flashes(r)),
                    detail=str(flashes(r)))
            page = m.re.sub(r"\s+", " ", html.unescape(
                oc.get(f"/admin/receipts/{never['id']}").get_data(as_text=True)))
            s.check("its page says so, with the note there to change",
                    "“Vehicles and maintenance” would" in page and 'name="better"' in page
                    and "moves to it by itself" in page, detail=page[page.find("Category"):][:700])
            pep = receipt_on("99200083")
            oc.post(f"/admin/receipts/{pep['id']}/category-note", data={"better": "jardin - garden"})
            pep = receipt_on("99200083")
            s.check("a name noted before, spelt another way, is kept as first spelt -- on a "
                    "payment the owner chose, too",
                    pep["pl_category_suggest"] == "Jardin - Garden"
                    and pep["pl_category_how"] == "chosen", detail=str(dict(pep)))
            toll = receipt_on("99200002")
            r = oc.post(f"/admin/receipts/{toll['id']}/category-note",
                        data={"better": "logiciels - SOFTWARE"}, follow_redirects=True)
            s.check("a name already on the list is not noted: it is there to be chosen",
                    receipt_on("99200002")["pl_category_suggest"] is None
                    and any("is on your list already" in f for f in flashes(r)),
                    detail=str(flashes(r)))
            oc.post(f"/admin/receipts/{toll['id']}/category-note", data={"better": "Péages - Tolls"})
            noted = receipt_on("99200002")["pl_category_suggest"]
            r = oc.post(f"/admin/receipts/{toll['id']}/category-note", data={"better": "  "},
                        follow_redirects=True)
            s.check("and sent empty, a note comes off",
                    noted == "Péages - Tolls" and receipt_on("99200002")["pl_category_suggest"] is None
                    and any("taken off" in f for f in flashes(r)), detail=f"{noted} {flashes(r)}")
            conn = db()
            bare = conn.execute("SELECT id FROM receipt_snaps WHERE bank_txn_id = '99200061'"
                                ).fetchone()
            conn.close()
            r = oc.post(f"/admin/receipts/{bare['id']}/category-note",
                        data={"better": "Anything"}, follow_redirects=True)
            s.check("one with no category has nothing to note beside",
                    any("no category yet" in f for f in flashes(r))
                    and receipt_of_id(bare["id"])["pl_category_suggest"] is None,
                    detail=str(flashes(r)))
            conn = db()
            panel = {p["name"]: p for p in m.receipt_setup(conn)}
            conn.close()
            said = panel["Categories"]["said"]
            s.check("the owner's notes are counted with the house's",
                    "“Jardin - Garden” (2)" in said and "“Vehicles and maintenance” (1)" in said,
                    detail=said)

            # Pennylane's lines as the house left them; the accountant has
            # since given the Zzsupply line another.
            conn = db()
            for row in conn.execute(
                    """SELECT bank_txn_id, pl_category_id, pl_category_label FROM receipt_snaps
                        WHERE vendor LIKE 'Zz%' AND bank_txn_id IS NOT NULL
                          AND pl_category_id IS NOT NULL AND set_aside_at IS NULL""").fetchall():
                ev.pl.lines[row["bank_txn_id"]] = {"categories": [
                    {"id": int(row["pl_category_id"]), "label": row["pl_category_label"],
                     "weight": "1.0"}]}
            conn.close()
            ev.pl.lines["99200032"] = {"categories": [
                {"id": int(TRANSPORT), "label": WORDS[TRANSPORT], "weight": "1.0"}]}
            picker.by_shop = {"Zzbasicfit": ("Sport - Sport", "a gym day pass"),
                              "Zzsupply": ("Sport - Sport", "never to be asked")}
            ev.pl.categories = LIST + NEW
            conn = db()
            m.sync_pennylane_categories(conn)
            seen = {r["id"]: r["first_seen_at"] for r in conn.execute(
                "SELECT id, first_seen_at FROM pennylane_categories WHERE id LIKE '9930%'")}
            conn.close()
            s.check("a category added to the list is marked as new; one on it already is not",
                    all(seen[c] and seen[c] > (seen[TRANSPORT] or "")
                        for c in (GARDEN, VEHICLES, SPORT)), detail=str(seen))
            calls = len(ev.pl.calls)
            work()
            s.check("not looked at again at once: new ones are made a few at a time",
                    not [c for c in ev.pl.calls[calls:] if c[0] == "PUT"]
                    and receipt_of("Zzbasicfit")["pl_category_rechecked_at"] is None)
            conn = db()
            conn.execute("UPDATE pennylane_categories SET first_seen_at = ? WHERE id IN (?,?,?)",
                         (hours_ago(3), GARDEN, VEHICLES, SPORT))
            conn.execute("UPDATE receipt_snaps SET pl_categorised_at = ? WHERE vendor LIKE 'Zz%' "
                         "AND pl_categorised_at IS NOT NULL", (hours_ago(4),))
            conn.commit()
            conn.close()
            asked = len(picker.asked)
            for _n in range(2):
                work()
            new_asks = [q for q, _labels in picker.asked[asked:]]
            pep84 = receipt_on("99200084")
            s.check("one noted is moved to the category of that name once it is made",
                    pep84["pl_category_id"] == GARDEN
                    and pep84["pl_category_moved_from"] == WORDS[MEALS]
                    and pep84["pl_category_suggest"] is None
                    and ev.pl.put_on("99200084") == [[{"id": int(GARDEN), "weight": "1"}]],
                    detail=f"{ev.pl.put_on('99200084')} {dict(pep84)}")
            s.check("without asking Claude: the name says where it goes",
                    not any("Shop: Zzpepiniere" in q for q in new_asks))
            pep83 = receipt_on("99200083")
            s.check("one the owner chose moves too, when they noted where it belongs",
                    pep83["pl_category_id"] == GARDEN
                    and pep83["pl_category_moved_from"] == WORDS[TRANSPORT], detail=str(dict(pep83)))
            nev = receipt_of("Zzneverseen")
            s.check("a name in the owner's own words finds the English side of the one made",
                    nev["pl_category_id"] == VEHICLES and nev["pl_category_suggest"] is None
                    and "Vehicles and maintenance" in (nev["pl_category_why"] or ""),
                    detail=str(dict(nev)))
            ask = next((q for q in new_asks if "Shop: Zzbasicfit" in q), "")
            s.check("one with nothing noted is asked about again, shown what it has and what is new",
                    "It was given “Repas / Réception - Meals / hospitality” before these "
                    "categories were added to the list" in ask and "Sport - Sport" in ask,
                    detail=ask)
            bf = receipt_of("Zzbasicfit")
            s.check("and moved where one of the new ones fits it better",
                    bf["pl_category_id"] == SPORT and bf["pl_category_why"] == "a gym day pass"
                    and bf["pl_category_moved_from"] == WORDS[MEALS] and bf["pl_category_moved_at"]
                    and ev.pl.put_on("99200021") == [[{"id": int(SPORT), "weight": "1"}]],
                    detail=str(dict(bf)))
            act = receipt_on("99200082")
            s.check("one that fits where it is stays there, looked at once",
                    act["pl_category_id"] == MEALS and act["pl_category_rechecked_at"]
                    and not ev.pl.put_on("99200082") and not act["pl_category_moved_at"],
                    detail=str(dict(act)))
            sup = receipt_on("99200032")
            s.check("one changed in Pennylane since is left as it is there, and not asked about",
                    sup["pl_category_id"] == BANK and not ev.pl.put_on("99200032")
                    and sup["pl_category_rechecked_at"]
                    and not any("Shop: Zzsupply" in q for q in new_asks), detail=str(dict(sup)))
            s.check("the owner's own choice, with nothing noted, is never looked at",
                    receipt_on("99200002")["pl_category_rechecked_at"] is None
                    and not ev.pl.asked("GET", r"/transactions/99200002"))
            s.check("nor the accountant's",
                    receipt_on("99200011")["pl_category_rechecked_at"] is None
                    and not ev.pl.asked("GET", r"/transactions/99200011"))
            s.check("nor one split between categories: a new one is no home for every part",
                    receipt_on("99200101")["pl_category_rechecked_at"] is None
                    and not ev.pl.asked("GET", r"/transactions/99200101"))
            page = m.re.sub(r"\s+", " ", html.unescape(
                oc.get(f"/admin/receipts/{bf['id']}").get_data(as_text=True)))
            s.check("its page says what it was moved from",
                    "Sport - Sport: picked by the house: a gym day pass; moved from “Repas / "
                    "Réception - Meals / hospitality” once it was on your list" in page,
                    detail=page[page.find("Category"):][:500])
            calls = len(ev.pl.calls)
            work()
            s.check("each is looked at once for the categories made: nothing more is asked",
                    not [c for c in ev.pl.calls[calls:] if "/transactions/" in c[1]],
                    detail=str(ev.pl.calls[calls:]))
    finally:
        m.ask_receipt_category = saved_picker

    # ------------------------------------------------------------------
    s.section("Each morning, what was done, to accounts")
    ev = Everything()
    ev.pl = BooksPennylane()
    picker = Picker()
    m.ask_receipt_category = picker
    try:
        with ev:
            conn = db()
            conn.execute(
                "INSERT INTO receipt_snaps (filename, sha256, received_at, vendor, set_aside_at, "
                "set_aside_why) VALUES (?,?,?,?,?,?)",
                ("zzold.jpg", TAG + "-zzold", hours_ago(80), "Zzoldaside", hours_ago(72),
                 "came by email, and is not an invoice"))
            conn.commit()
            conn.close()
            conn = db()
            with m.app.test_request_context("/"):
                said = m.run_receipt_category_report_job(conn)
            conn.close()
            ours = [x for x in ev.mail if x["subject"].startswith("Receipts: ")]
            body = ours[0]["body"].replace("\r\n", "\n") if ours else ""
            subject = ours[0]["subject"] if ours else said
            s.check("one email, to the accounts address",
                    len(ours) == 1 and ours[0]["to"] == m.receipts_email_to(db()), detail=said)
            seal = db().execute("SELECT entry_hash FROM receipt_log WHERE entry_hash IS NOT NULL "
                                "ORDER BY id DESC LIMIT 1").fetchone()
            # COPIES THAT COUNT: the log's newest seal, written down outside the
            # database every morning, so a later change to the log would show.
            s.check("and it carries the receipts log's newest seal, written down outside the house",
                    seal is not None and f"sealed as {seal['entry_hash']}." in body,
                    detail=body[-300:])
            s.check("its subject says what was done",
                    all(w in subject for w in ("put on bank lines", "moved to a new category",
                                               "a poor fit", "set aside")), detail=subject)
            s.check("the first says it lists every receipt on a bank line so far",
                    "This first one lists every receipt on a bank line so far" in body)
            at = [body.find(h) for h in ("Moved to one of your new categories",
                                         "None of your categories fits these well",
                                         "Put on bank lines in Pennylane",
                                         "Set aside: not sent to Pennylane")]
            s.check("the moves first, then the poor fits, then each put on a bank line, then what "
                    "was set aside", 0 <= at[0] < at[1] < at[2] < at[3], detail=str(at))
            s.check("a move says what it was before",
                    "Category: Sport - Sport" in body
                    and "Was: “Repas / Réception - Meals / hospitality”" in body, detail=body[:1500])
            at_split = body.find("Split between categories: each part to check")
            s.check("a split is told part by part, under its own heading after the poor fits",
                    at[1] < at_split < at[2] and "1 split between categories" in subject
                    and f"Category: {m.money(30.20)} Repas / Réception - Meals / hospitality "
                        f"(food for the kitchen); {m.money(12.10)} Transports - Transport (fuel)"
                    in body and "Why: Split by the house, by what each line of the receipt bought"
                    in body, detail=f"{subject} {body[at_split:][:700]}")
            s.check("and one the owner split, as theirs",
                    "Why: Split by you" in body
                    and f"Category: {m.money(35)} Repas / Réception - Meals / hospitality; "
                        f"{m.money(15)} Transports - Transport" in body)
            s.check("a poor fit names the category that would fit",
                    "Would fit better: “Dépenses personnelles / Compte courant d'associé" in body,
                    detail=body[at[1]:][:900])
            s.check("each with the bank line it went on, so a wrong match is seen as readily as a "
                    "wrong category",
                    f"Bank line: {m.format_date_human(day(3))}, Zzautoroute Asf VEDENE CEDEX, €12.34"
                    in body and "Matched: Found by the house: the same amount, near the date" in body,
                    detail=body[at[2]:][:900])
            s.check("and the category, with whose it is: the owner's, the accountant's, the house's",
                    "Why: Chosen by you" in body
                    and "Why: Given in Pennylane, not by the house" in body
                    and "Why: Picked by the house" in body, detail=body[at[2]:][:1500])
            zz = receipt_of("Zzbasicfit")
            with m.app.test_request_context("/"):
                its = m.house_url_for("admin_receipt", snap_id=zz["id"], _external=True)
            s.check("each with a button to its page", "Open it:\n" + its in body, detail=its)
            s.check("drawn as one of the house's letters", "Open it" in (ours[0].get("html") or ""))
            s.check("what was set aside is listed, and why",
                    "Receipt: Zzwaitedlist" in body and "Receipt: Zzrefusedline" in body,
                    detail=body[at[3]:][:600])
            s.check("but the first does not list every email set aside since the reader began",
                    "Zzoldaside" not in body)
            s.check("and it ends with how many bank lines still want a receipt",
                    "still want a receipt" in body or "still wants a receipt" in body,
                    detail=body[-500:])
            conn = db()
            with m.app.test_request_context("/"):
                said = m.run_receipt_category_report_job(conn)
            conn.close()
            s.check("each is told of once: the next morning has nothing, and sends nothing",
                    len([x for x in ev.mail if x["subject"].startswith("Receipts: ")]) == 1
                    and "nothing was done" in said, detail=said)
            act = receipt_on("99200082")
            oc.post(f"/admin/receipts/{act['id']}/category", data={"category_id": TRANSPORT})
            conn = db()
            with m.app.test_request_context("/"):
                said = m.run_receipt_category_report_job(conn)
            conn.close()
            s.check("a category the owner chooses on one already told of is not news to them",
                    receipt_on("99200082")["pl_category_how"] == "chosen"
                    and "nothing was done" in said, detail=said)
            given("99200095", day(1), -7.70, "Card transaction of 7.70 EUR issued by "
                  "Zzfournil LES CABANNES")
            synced_now()
            photographed(anon, token, ev, "Zzfournil", day(1), 7.70)
            conn = db()
            with m.app.test_request_context("/"):
                said = m.run_receipt_category_report_job(conn)
            conn.close()
            ours = [x for x in ev.mail if x["subject"].startswith("Receipts: ")]
            body2 = ours[-1]["body"] if len(ours) == 2 else ""
            s.check("the next tells only what was done since: the one receipt put on its line",
                    len(ours) == 2 and ours[-1]["subject"] == "Receipts: 1 put on a bank line"
                    and body2.count("Shop: ") == 1 and "Shop: Zzfournil" in body2
                    and "first one" not in body2, detail=f"{said} {body2[:600]}")
            with m.app.test_request_context("/"):
                conn = db()
                row = conn.execute(
                    "SELECT s.*, t.txn_date AS line_date, t.label AS line_label, "
                    "t.amount AS line_amount, t.currency AS line_currency, "
                    "t.currency_amount AS line_currency_amount FROM receipt_snaps s "
                    "JOIN pennylane_transactions t ON t.id = s.bank_txn_id "
                    "WHERE s.bank_txn_id = '99200095'").fetchone()
                _s, words = m.receipt_daily_report(conn, [row], missing=10, missing_was=12)
                conn.close()
            s.check("and says how the bank lines wanting a receipt have gone down",
                    "10 bank lines in Pennylane still want a receipt, 2 fewer than at the last "
                    "of these" in words, detail=words[-400:])
            row = {"line_amount": -18.50, "total": 18.20, "currency": "EUR",
                   "line_currency": "EUR", "line_currency_amount": None}
            s.check("a receipt and its bank line that disagree on the amount are said to",
                    m.receipt_line_differs(row) == "the receipt says €18.20, the bank €18.50"
                    and m.receipt_line_differs(dict(row, total=18.50)) == "",
                    detail=m.receipt_line_differs(row))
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
    finally:
        m.ask_receipt_category = saved_picker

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
