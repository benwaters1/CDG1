# -*- coding: utf-8 -*-
"""Who a shop is, from the French company register (16 Dec 2026).

The owner: "there must be more where the date and amount dont line up and it
just doesnt recognise the business name ... maybe it should search online and
confirm". The bank prints the business as the company register has it, not as
its shop sign does: Maison Beaucoup's €400 went through as "O.M.E. LES
CABANNES", and no word of the one is in the other. So the house asks the
state's register (recherche-entreprises.api.gouv.fr) who each receipt's
business is. WHAT IS WORTH TESTING, and why:

  FOUND BY THE NUMBER ON THE PAPER, or by its name only when one business
  round here answers to it. A misread figure looks up a stranger, so only a
  number that passes its own check digits is asked; a chain answers a dozen
  times, so a name search with more than one answer is no answer.

  A LINE IN THE COMPANY'S NAME NAMES THE SHOP, through the worker's own
  steps -- and initials alone (OME) only beside the company's town, and a
  word every other company has (BOULANGERIE) never on its own.

  NEARLY FITTING IS OFFERED, NEVER TAKEN. The same total months away (a
  misread month), or a total a little off near the date: the owner sees it
  on the page, and picking it puts the misread figure right as the bank has
  it. A coincidence of figures from a business the line does not name is
  never offered.

  THE REGISTER BEING DOWN STOPS NOTHING, and it is asked once a business,
  not once a receipt.

Nothing here reaches the register: the harness refuses it, and this suite
stands its own in for the length of the run.
"""
import secrets

from _harness import Suite, clients, db, flashes, visible_text
import _harness

m = _harness.m
TAG = "zzcompanyreg"
OME, FOURNIL = "424455509", "819438128"
REAL_PENNYLANE_CONFIGURED = m.pennylane_configured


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


def bank_line(tid, day, amount, label, needs=1):
    conn = db()
    conn.execute(
        """INSERT OR REPLACE INTO pennylane_transactions
               (id, txn_date, label, amount, currency, attachment_required, synced_at)
           VALUES (?, ?, ?, ?, 'EUR', ?, ?)""",
        (tid, day, label, amount, needs, m.datetime.now(m.timezone.utc).isoformat()))
    conn.commit()
    conn.close()


def snap(sid):
    conn = db()
    row = conn.execute("SELECT * FROM receipt_snaps WHERE id = ?", (sid,)).fetchone()
    conn.close()
    return row


def choice(sid):
    conn = db()
    picked, _n = m.receipt_bank_choice(conn, snap(sid))
    conn.close()
    return picked["id"] if picked else None


def near(sid):
    conn = db()
    out = m.receipt_bank_near_misses(conn, snap(sid))
    conn.close()
    return out


def cleanup():
    conn = db()
    conn.execute("DELETE FROM receipt_bank_names WHERE vendor LIKE 'Zz%'")
    conn.execute("DELETE FROM receipt_snaps WHERE description = ?", (TAG,))
    conn.execute("DELETE FROM pennylane_transactions WHERE id LIKE '9931%'")
    conn.execute("DELETE FROM company_register WHERE siren IN (?, ?)", (OME, FOURNIL))
    conn.commit()
    conn.close()


# The register, as it answers: an O.M.E. in Les Cabannes for its number, one
# bakery for its name, and a hundred and nineteen Intermarchés.
ANSWERS = {
    OME: {"total_results": 1, "results": [{
        "siren": OME, "nom_complet": "O.M.E.", "nom_raison_sociale": "O.M.E.", "sigle": None,
        "etat_administratif": "A",
        "siege": {"libelle_commune": "LES CABANNES", "liste_enseignes": None,
                  "nom_commercial": None}, "matching_etablissements": []}]},
    "Zz Fournil Cabannais": {"total_results": 1, "results": [{
        "siren": FOURNIL, "nom_complet": "LE FOURNIL CABANNAIS",
        "nom_raison_sociale": "LE FOURNIL CABANNAIS", "sigle": None, "etat_administratif": "A",
        "siege": {"libelle_commune": "LES CABANNES",
                  "liste_enseignes": ["LE FOURNIL CABANNAIS"]},
        "matching_etablissements": [{"libelle_commune": "LES CABANNES",
                                     "liste_enseignes": ["LE FOURNIL CABANNAIS"]}]}]},
    "Zz Intermarche": {"total_results": 119, "results": [
        {"siren": "987787421", "nom_raison_sociale": "CALAO 16", "siege": {},
         "matching_etablissements": [{"liste_enseignes": ["INTERMARCHE"],
                                      "libelle_commune": "BLAGNAC"}]},
        {"siren": "312085392", "nom_raison_sociale": "APICIUS", "siege": {},
         "matching_etablissements": [{"liste_enseignes": ["INTERMARCHE"],
                                      "libelle_commune": "TOULOUSE"}]}]},
}


class Register:
    def __init__(self):
        self.asked, self.down = [], False

    def __call__(self, params, timeout=12):
        self.asked.append(dict(params))
        if self.down:
            raise m.URLError("the register is down")
        return ANSWERS.get(params["q"], {"total_results": 0, "results": []})


def run():
    s = Suite("Who a shop is, from the company register")
    oc, _ec, _owner, _emp = clients()
    register = Register()
    was = (m.COMPANY_REGISTER_ON, m.company_register_fetch, m.pennylane_configured)
    m.COMPANY_REGISTER_ON, m.company_register_fetch = True, register
    cleanup()
    try:
        _run(s, oc, register)
    finally:
        m.COMPANY_REGISTER_ON, m.company_register_fetch, m.pennylane_configured = was
        cleanup()
    return s


def _run(s, oc, register):
    today = m.house_today()
    day = lambda n: (today - m.timedelta(days=n)).isoformat()   # noqa: E731

    # ------------------------------------------------------------------
    s.section("Only a number that passes its own check is asked about")
    s.check("a French VAT number gives its SIREN",
            m.receipt_siren_of("FR 09 424 455 509") == OME)
    s.check("so does a SIRET, written with spaces and a word before it",
            m.receipt_siren_of("SIRET : 424 455 509 00036") == OME)
    s.check("a VAT number whose key does not fit its SIREN is no number",
            m.receipt_siren_of("FR10424455509") is None)
    s.check("a SIREN with one figure misread is no number",
            m.receipt_siren_of("424455508") is None and m.receipt_siren_of("") is None)

    # ------------------------------------------------------------------
    s.section("Who the business is")
    beaucoup = receipt("Zz Maison Beaucoup", day(10), 400.0, vendor_vat="42445550900036")
    m._receipt_company_step(beaucoup)
    row = snap(beaucoup)
    s.check("by the number on the paper: O.M.E., found by its number",
            row["company_siren"] == OME and row["company_how"] == "number"
            and register.asked[-1] == {"q": OME, "per_page": 1},
            detail=f"{row['company_siren']} {row['company_how']} {register.asked}")
    conn = db()
    kept = conn.execute("SELECT * FROM company_register WHERE siren = ?", (OME,)).fetchone()
    conn.close()
    s.check("what the register said is kept: its legal name and its town",
            kept is not None and kept["legal_name"] == "O.M.E."
            and m.json.loads(kept["towns"]) == ["LES CABANNES"])
    asked = len(register.asked)
    second = receipt("Zz Maison Beaucoup", day(9), 12.5, vendor_vat="FR09424455509")
    m._receipt_company_step(second)
    s.check("the same business on another receipt is not asked about again",
            len(register.asked) == asked and snap(second)["company_siren"] == OME,
            detail=str(register.asked[asked:]))
    bakery = receipt("Zz Fournil Cabannais", day(10), 8.4)
    m._receipt_company_step(bakery)
    s.check("with no number, by its name, when one business round here answers to it",
            snap(bakery)["company_siren"] == FOURNIL and snap(bakery)["company_how"] == "name"
            and register.asked[-1].get("departement") == m.COMPANY_REGISTER_AREA,
            detail=str(register.asked[-1]))
    chain = receipt("Zz Intermarche", day(10), 31.0)
    m._receipt_company_step(chain)
    s.check("a chain that answers a hundred times is no answer",
            snap(chain)["company_siren"] is None and snap(chain)["company_how"] == "none")
    asked = len(register.asked)
    foreign = receipt("Zz Anthropic", day(10), 86.0, currency="AUD")
    m._receipt_company_step(foreign)
    s.check("a bill in dollars with no French number is not asked about at all",
            len(register.asked) == asked and snap(foreign)["company_how"] == "none")

    # ------------------------------------------------------------------
    s.section("The register being down stops nothing")
    register.down = True
    lost = receipt("Zz Fournil Cabannais", day(4), 6.2)
    m._receipt_company_step(lost)
    register.down = False
    row = snap(lost)
    s.check("it is noted as not reached, and nothing else on the receipt is touched",
            row["company_how"] == "failed" and row["company_siren"] is None
            and row["pl_error"] is None and row["bank_looked_at"] is None)
    s.check("and not asked again until a day has gone by",
            not m.receipt_company_due(row)
            and m.receipt_company_due(row, now=m.datetime.now(m.timezone.utc)
                                      + m.timedelta(hours=25)))
    conn = db()
    conn.execute("UPDATE receipt_snaps SET vendor = 'Zz Fournil of Ussat' WHERE id = ?", (lost,))
    conn.commit()
    conn.close()
    s.check("a shop the owner corrects is asked about again at once",
            m.receipt_company_due(snap(lost)))
    m.pennylane_configured = lambda: True
    conn = db()
    conn.execute("UPDATE receipt_snaps SET settled_at = ?, checked_at = ?, "
                 "pdf_filename = 'x.pdf', company_looked_at = NULL WHERE id = ?",
                 (m.datetime.now(m.timezone.utc).isoformat(),
                  m.datetime.now(m.timezone.utc).isoformat(), lost))
    conn.commit()
    ctx = dict(m.receipt_context(conn), synced_at=m.datetime.now(m.timezone.utc).isoformat())
    step = m.receipt_next_step(conn, snap(lost), ctx=ctx)
    conn.close()
    s.check("the worker looks the business up before it looks for the bank line",
            step == "company", detail=str(step))
    m.COMPANY_REGISTER_ON = False
    conn = db()
    step = m.receipt_next_step(conn, snap(lost), ctx=ctx)
    conn.close()
    m.COMPANY_REGISTER_ON = True
    m.pennylane_configured = REAL_PENNYLANE_CONFIGURED
    s.check("and with the register off, it goes straight to the bank line",
            step == "match", detail=str(step))

    # ------------------------------------------------------------------
    s.section("A bank line in the company's name names the shop")
    shop = receipt("Zz Maison Beaucoup", day(6), 400.0, vendor_vat="42445550900036")
    bank_line("99310001", day(5), -400.0, "CB O.M.E. LES CABANNES 10/12")
    bank_line("99310002", day(5), -400.0, "CB GARAGE DU PONT 10/12")
    s.check("before the register is asked, two lines of €400 and neither names it: none taken",
            choice(shop) is None, detail=str(choice(shop)))
    m._receipt_company_step(shop)
    s.check("once it is, it is to be looked for again",
            snap(shop)["company_siren"] == OME and snap(shop)["bank_looked_at"] is None)
    s.check("and of the two, the line in the company's name is the one",
            choice(shop) == "99310001", detail=str(choice(shop)))
    m._receipt_match_step(shop)
    row = snap(shop)
    s.check("the worker's own step takes it, as matched by itself",
            row["bank_txn_id"] == "99310001" and row["bank_how"] == "auto",
            detail=f"{row['bank_txn_id']} {row['bank_how']}")
    company = {"legal_name": "O.M.E.", "sigle": "", "trade_names": [], "towns": ["LES CABANNES"]}
    s.check("its initials alone, in another town, are not its name",
            not m.receipt_label_names_company(company, "CB OME TOULOUSE 10/12")
            and m.receipt_label_names_company(company, "CB OME LES CABANNES 10/12"))
    baker = {"legal_name": "BOULANGERIE MARTIN", "sigle": "", "trade_names": [],
             "towns": ["FOIX"]}
    s.check("a word every other business has is never its name on its own",
            not m.receipt_label_names_company(baker, "CB BOULANGERIE DU PONT")
            and m.receipt_label_names_company(baker, "CB MARTIN FOIX"))

    # ------------------------------------------------------------------
    s.section("Nearly fitting: offered to the owner, never taken")
    # Read a month back; paid on the same day of the month two months before.
    read_as = today - m.timedelta(days=30)
    read_as = read_as.replace(day=min(read_as.day, 28))
    y, mo = (read_as.year, read_as.month - 2) if read_as.month > 2 else (read_as.year - 1,
                                                                        read_as.month + 10)
    paid = read_as.replace(year=y, month=mo)
    misread = receipt("Zz Fournil Cabannais", read_as.isoformat(), 27.3, company_siren=FOURNIL,
                      company_how="name")
    bank_line("99310003", paid.isoformat(), -27.3, "CB LE FOURNIL LES CABANNES")
    bank_line("99310004", (paid + m.timedelta(days=1)).isoformat(), -27.3, "CB TABAC PRESSE")
    found = near(misread)
    s.check("the same total two months before, from the same business, is offered",
            [c["id"] for c in found] == ["99310003"] and found[0]["kind"] == "date"
            and found[0]["to"] == paid.isoformat(), detail=str(found))
    s.check("and never taken by itself", choice(misread) is None)
    m._receipt_match_step(misread)
    s.check("it is counted on the receipt as one that nearly fits",
            snap(misread)["bank_near"] == 1 and snap(misread)["bank_txn_id"] is None)
    r = oc.get(f"/admin/receipts/{misread}")
    page = visible_text(r.get_data(as_text=True))
    s.check("its page shows it, and what picking it puts right",
            r.status_code == 200 and "From the same business, nearly fitting" in page
            and f"This one, dated {m.format_date_short(paid.isoformat())}" in page
            and "LE FOURNIL CABANNAIS" in page,
            detail=f"{r.status_code} {page[max(0, page.find('bank line') - 100):][:600]}")
    off = receipt("Zz Fournil Cabannais", day(3), 26.3, company_siren=FOURNIL,
                  company_how="name")
    bank_line("99310005", day(2), -27.3, "CB LE FOURNIL LES CABANNES")
    bank_line("99310006", day(2), -27.2, "CB SPAR AX LES THERMES")
    found = near(off)
    s.check("a euro more near its date, from the same business, is offered as a total misread",
            [c["id"] for c in found] == ["99310005"] and found[0]["kind"] == "total"
            and found[0]["to"] == 27.3, detail=str(found))
    stranger = receipt("Zz Quincaillerie Rouge", read_as.isoformat(), 54.1)
    bank_line("99310007", paid.isoformat(), -54.1, "CB DECATHLON FOIX")
    s.check("the same figures on a line that does not name the business are never offered",
            near(stranger) == [])
    fits = receipt("Zz Fournil Cabannais", day(20), 4.4, company_siren=FOURNIL,
                   company_how="name")
    bank_line("99310008", day(19), -4.4, "CB LE FOURNIL LES CABANNES")
    s.check("a line that fits exactly is a choice, not a near miss",
            near(fits) == [] and choice(fits) == "99310008")

    # ------------------------------------------------------------------
    s.section("Picking one puts the misread figure right")
    r = oc.post(f"/admin/receipts/{misread}/bank", data={"txn_id": "99310003"},
                follow_redirects=True)
    row = snap(misread)
    said = " ".join(flashes(r))
    s.check("the line is taken, and the date is now the bank's",
            row["bank_txn_id"] == "99310003" and row["bank_how"] == "chosen"
            and row["spent_on"] == paid.isoformat() and row["bank_near"] == 0,
            detail=f"{row['bank_txn_id']} {row['spent_on']} {said}")
    s.check("the owner is told the date was put right",
            m.format_date_human(paid.isoformat()) in said, detail=said)
    conn = db()
    logged = conn.execute("SELECT details FROM audit_log WHERE action = "
                          "'receipt_bank_line_chosen' ORDER BY id DESC LIMIT 1").fetchone()
    conn.close()
    s.check("and the audit log says what it was before",
            logged is not None and read_as.isoformat() in logged["details"]
            and paid.isoformat() in logged["details"], detail=str(logged and logged["details"]))
    oc.post(f"/admin/receipts/{off}/bank", data={"txn_id": "99310005"})
    s.check("a total misread is put right the same way",
            snap(off)["bank_txn_id"] == "99310005" and snap(off)["total"] == 27.3)
    r = oc.post(f"/admin/receipts/{stranger}/bank", data={"txn_id": "99310007"},
                follow_redirects=True)
    s.check("a line the page never offered is refused",
            snap(stranger)["bank_txn_id"] is None
            and snap(stranger)["spent_on"] == read_as.isoformat())

    # ------------------------------------------------------------------
    s.section("On the pages, and in the email")
    page = visible_text(oc.get(f"/admin/receipts/{shop}").get_data(as_text=True))
    s.check("a receipt's page says who the register says the business is, and how it was found",
            "In the company register: O.M.E." in page and "Les Cabannes" in page
            and "by the number printed on it" in page, detail=page[page.find("register"):][:300])
    late = receipt("Zz Fournil Cabannais", day(40), 13.5, company_siren=FOURNIL,
                   company_how="name", bank_near=1, settled_at="2026-10-30T10:00:00+00:00",
                   checked_at="2026-10-30T10:00:00+00:00",
                   bank_looked_at=m.datetime.now(m.timezone.utc).isoformat())
    m.pennylane_configured = lambda: True
    try:
        html = oc.get("/admin/receipts").get_data(as_text=True)
    finally:
        m.pennylane_configured = REAL_PENNYLANE_CONFIGURED
    s.check("the receipts list says one nearly fits, beside it",
            f'/admin/receipts/{late}#nearly' in html
            and "1 line from the same business nearly fits" in visible_text(html),
            detail=str(snap(late)["bank_near"]))
    conn = db()
    with m.app.test_request_context():
        _subject, body = m.receipt_email(conn, snap(late), "no_line")
    conn.close()
    s.check("and the no-bank-line email says so",
            "from the same business nearly fits it" in body, detail=body[:300])
