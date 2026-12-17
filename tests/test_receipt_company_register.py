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
    conn.execute("DELETE FROM company_register WHERE siren IN (?, ?, '999999999')",
                 (OME, FOURNIL))
    conn.commit()
    conn.close()


# The register, as it answers: an O.Q.Z. in Les Cabannes for its number (as
# O.M.E. is Maison Beaucoup), one bakery for its name, and a hundred and
# nineteen Intermarchés. The names are made up, and so are the shops'
# below: the suite runs on a copy of the real database, whose bank lines
# carry the real ones.
ANSWERS = {
    OME: {"total_results": 1, "results": [{
        "siren": OME, "nom_complet": "O.Q.Z.", "nom_raison_sociale": "O.Q.Z.", "sigle": None,
        "etat_administratif": "A",
        "siege": {"libelle_commune": "LES CABANNES", "liste_enseignes": None,
                  "nom_commercial": None}, "matching_etablissements": []}]},
    "Zzfournil Cabannais": {"total_results": 1, "results": [{
        "siren": FOURNIL, "nom_complet": "LE ZZFOURNIL CABANNAIS",
        "nom_raison_sociale": "LE ZZFOURNIL CABANNAIS", "sigle": None, "etat_administratif": "A",
        "siege": {"libelle_commune": "LES CABANNES",
                  "liste_enseignes": ["LE ZZFOURNIL CABANNAIS"]},
        "matching_etablissements": [{"libelle_commune": "LES CABANNES",
                                     "liste_enseignes": ["LE ZZFOURNIL CABANNAIS"]}]}]},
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
    beaucoup = receipt("Zz Maison Beaucoup", day(10), 400.07, vendor_vat="42445550900036")
    m._receipt_company_step(beaucoup)
    row = snap(beaucoup)
    s.check("by the number on the paper: O.Q.Z., found by its number",
            row["company_siren"] == OME and row["company_how"] == "number"
            and register.asked[-1] == {"q": OME, "per_page": 1},
            detail=f"{row['company_siren']} {row['company_how']} {register.asked}")
    conn = db()
    kept = conn.execute("SELECT * FROM company_register WHERE siren = ?", (OME,)).fetchone()
    conn.close()
    s.check("what the register said is kept: its legal name and its town",
            kept is not None and kept["legal_name"] == "O.Q.Z."
            and m.json.loads(kept["towns"]) == ["LES CABANNES"])
    asked = len(register.asked)
    second = receipt("Zz Maison Beaucoup", day(9), 12.53, vendor_vat="FR09424455509")
    m._receipt_company_step(second)
    s.check("the same business on another receipt is not asked about again",
            len(register.asked) == asked and snap(second)["company_siren"] == OME,
            detail=str(register.asked[asked:]))
    bakery = receipt("Zzfournil Cabannais", day(10), 8.43)
    m._receipt_company_step(bakery)
    s.check("with no number, by its name, when one business round here answers to it",
            snap(bakery)["company_siren"] == FOURNIL and snap(bakery)["company_how"] == "name"
            and register.asked[-1].get("departement") == m.COMPANY_REGISTER_AREA,
            detail=str(register.asked[-1]))
    chain = receipt("Zz Intermarche", day(10), 31.07)
    m._receipt_company_step(chain)
    s.check("a chain that answers a hundred times is no answer",
            snap(chain)["company_siren"] is None and snap(chain)["company_how"] == "none")
    asked = len(register.asked)
    foreign = receipt("Zz Anthropic", day(10), 86.03, currency="AUD")
    m._receipt_company_step(foreign)
    s.check("a bill in dollars with no French number is not asked about at all",
            len(register.asked) == asked and snap(foreign)["company_how"] == "none")

    # ------------------------------------------------------------------
    s.section("The register being down stops nothing")
    register.down = True
    lost = receipt("Zzfournil Cabannais", day(4), 6.23)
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
    conn.execute("UPDATE receipt_snaps SET vendor = 'Zzfournil of Ussat' WHERE id = ?", (lost,))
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
    shop = receipt("Zz Maison Beaucoup", day(6), 400.07, vendor_vat="42445550900036")
    bank_line("99310001", day(5), -400.07, "CB O.Q.Z. LES CABANNES 10/12")
    bank_line("99310002", day(5), -400.07, "CB GARAGE DU PONT 10/12")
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
    company = {"legal_name": "O.Q.Z.", "sigle": "", "trade_names": [], "towns": ["LES CABANNES"]}
    s.check("its initials alone, in another town, are not its name",
            not m.receipt_label_names_company(company, "CB OQZ TOULOUSE 10/12")
            and m.receipt_label_names_company(company, "CB OQZ LES CABANNES 10/12"))
    baker = {"legal_name": "BOULANGERIE MARTIN", "sigle": "", "trade_names": [],
             "towns": ["FOIX"]}
    s.check("a word every other business has is never its name on its own",
            not m.receipt_label_names_company(baker, "CB BOULANGERIE DU PONT")
            and m.receipt_label_names_company(baker, "CB MARTIN FOIX"))

    # ------------------------------------------------------------------
    # 16 Dec 2026, on the live receipts: ACTION is inside TRANSACTION, which
    # every Wise card line says, so every card payment named Action; and
    # Spar Les Cabannes was offered Le Fournil, both being in Les Cabannes.
    s.section("A name is a whole word, and a town is nobody's name")
    wise = "Card transaction of {} EUR issued by {}".format
    s.check("Action is not named by every card payment, only by its own",
            not m.receipt_name_matches("Action", wise("31.94", "Microsoft Payments MSBILL.INFO"))
            and m.receipt_name_matches("Action", wise("92.97", "Action 4324 Foix")))
    s.check("a shop's town does not name it, its own name beside the town does",
            not m.receipt_name_matches("Spar Les Cabannes", wise("12.30", "Le Fournil LES CABANNES"))
            and not m.receipt_name_matches("E.Leclerc Foix", wise("40.00", "Intermarche Foix FOIX"))
            and m.receipt_name_matches("Spar Les Cabannes", wise("12.44", "Spar LES CABANNES")))
    s.check("a name the bank runs together or cuts short is still its name",
            m.receipt_name_matches("Carrefour Market", "CB CARREFOUR MKT 12/11")
            and m.receipt_name_matches("Super U", "CB SUPERU TARASCON")
            and m.receipt_name_matches("E.Leclerc", "CB ELECLERC FOIX")
            and m.receipt_name_matches("Intermarché", "CB INTERMARCH FOIX"))
    bank_line("99310011", day(30), -5.03, wise("5.03", "Zzbar ZZBOURG"))
    bank_line("99310012", day(30), -6.03, wise("6.03", "Zzboucherie ZZBOURG"))
    conn = db()
    before = "ZZBOURG" in m.receipt_place_words(conn)
    conn.close()
    bank_line("99310013", day(30), -7.03, wise("7.03", "Zzpharma ZZBOURG"))
    conn = db()
    places = m.receipt_place_words(conn)
    conn.close()
    s.check("a word the bank's lines carry after three shops' names is a place",
            not before and "ZZBOURG" in places and "ZZBAR" not in places)
    s.check("and so names none of them",
            not m.receipt_name_matches("Zzmode Zzbourg", wise("5.00", "Zzbar ZZBOURG"), places)
            and m.receipt_name_matches("Zzbar", wise("5.00", "Zzbar ZZBOURG"), places))
    conn = db()
    conn.execute("INSERT OR REPLACE INTO company_register (siren, legal_name, towns, fetched_at) "
                 "VALUES ('999999999', 'ZZFIRME', ?, ?)",
                 (m.json.dumps(["ZZVILLE-SUR-ZZ"]), m.datetime.now(m.timezone.utc).isoformat()))
    conn.commit()
    places = m.receipt_place_words(conn)
    conn.close()
    s.check("a town the company register gives for a business is a place",
            "ZZVILLE" in places)
    pamiers = {"legal_name": "PAMIERS", "sigle": "", "trade_names": [], "towns": ["PAMIERS"]}
    s.check("a business registered under its town's name is not every line from there",
            not m.receipt_label_names_company(pamiers, wise("37.05", "Action 4375 Pamiers")))
    s.check("a wording learned from a pick that is only a town names nobody",
            not m.receipt_label_learned([["TRANSACTION", "ISSUED", "CABANNES"]],
                                        wise("9.00", "Le Fournil LES CABANNES")))
    nowhere = receipt("Zz Nowhere Shop", day(16), 9.03)
    conn = db()
    learnt = m.receipt_learn_bank_name(conn, snap(nowhere), wise("9.03", "SARL LES CABANNES"))
    conn.commit()
    conn.close()
    s.check("and a pick whose line says only where is not learned as the shop's name",
            learnt is None, detail=str(learnt))
    s.check("one learned before TRANSACTION was a word every line has still works",
            m.receipt_label_learned([["TRANSACTION", "ISSUED", "ZZBAKERY", "CABANNES"]],
                                    wise("9.00", "Zzbakery LES CABANNES")))
    # Maison Beaucoup's line is "O.M.E. LES CABANNES": a pick of it has to
    # teach OME, not only the town.
    handwritten = receipt("Zz Maison Zzbeaucoup", day(16), 400.09)
    conn = db()
    learnt = m.receipt_learn_bank_name(conn, snap(handwritten),
                                       wise("400.09", "O.Q.Z. LES CABANNES"))
    conn.commit()
    conn.close()
    s.check("a pick of a line in a company's initials teaches its initials",
            learnt == "OQZ CABANNES", detail=str(learnt))
    s.check("which name its lines, and not the town's other shops",
            m.receipt_label_learned([learnt.split()] if learnt else [],
                                    wise("120.00", "O.Q.Z. LES CABANNES"))
            and not m.receipt_label_learned([learnt.split()] if learnt else [],
                                            wise("120.00", "Le Fournil LES CABANNES")))
    action = receipt("Action", day(16), 17.77)
    bank_line("99310014", day(15), -17.77, wise("17.77", "Microsoft Payments MSBILL.INFO"))
    bank_line("99310015", day(15), -17.77, "CB ZZBAR FOIX")
    s.check("so a card payment to someone else is never taken for an Action receipt by itself",
            choice(action) is None, detail=str(choice(action)))

    # ------------------------------------------------------------------
    s.section("Nearly fitting: offered to the owner, never taken")
    # Read a month back; paid on the same day of the month two months before.
    read_as = today - m.timedelta(days=30)
    read_as = read_as.replace(day=min(read_as.day, 28))
    y, mo = (read_as.year, read_as.month - 2) if read_as.month > 2 else (read_as.year - 1,
                                                                        read_as.month + 10)
    paid = read_as.replace(year=y, month=mo)
    misread = receipt("Zzfournil Cabannais", read_as.isoformat(), 27.37, company_siren=FOURNIL,
                      company_how="name")
    bank_line("99310003", paid.isoformat(), -27.37, "CB LE ZZFOURNIL LES CABANNES")
    bank_line("99310004", (paid + m.timedelta(days=1)).isoformat(), -27.37, "CB TABAC PRESSE")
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
            and "LE ZZFOURNIL CABANNAIS" in page,
            detail=f"{r.status_code} {page[max(0, page.find('bank line') - 100):][:600]}")
    off = receipt("Zzfournil Cabannais", day(3), 26.37, company_siren=FOURNIL,
                  company_how="name")
    bank_line("99310005", day(2), -27.37, "CB LE ZZFOURNIL LES CABANNES")
    bank_line("99310006", day(2), -27.27, "CB SPAR AX LES THERMES")
    found = near(off)
    s.check("a euro more near its date, from the same business, is offered as a total misread",
            [c["id"] for c in found] == ["99310005"] and found[0]["kind"] == "total"
            and found[0]["to"] == 27.37, detail=str(found))
    stranger = receipt("Zz Quincaillerie Rouge", read_as.isoformat(), 54.13)
    bank_line("99310007", paid.isoformat(), -54.13, "CB DECATHLON FOIX")
    s.check("the same figures on a line that does not name the business are never offered",
            near(stranger) == [])
    fits = receipt("Zzfournil Cabannais", day(20), 4.47, company_siren=FOURNIL,
                   company_how="name")
    bank_line("99310008", day(19), -4.47, "CB LE ZZFOURNIL LES CABANNES")
    s.check("a line that fits exactly is a choice, not a near miss",
            near(fits) == [] and choice(fits) == "99310008")
    shop_a = receipt("Action", day(14), 31.53)
    bank_line("99310021", day(13), -31.83, wise("31.83", "Action 4324 Foix"))
    bank_line("99310022", day(13), -31.97, wise("31.97", "Microsoft Payments MSBILL.INFO"))
    found = near(shop_a)
    s.check("Action is offered its own line nearly fitting, and nobody else's",
            "99310021" in [c["id"] for c in found] and "99310022" not in [c["id"] for c in found]
            and all(m.re.search(r"\bAction\b", c["label"]) for c in found), detail=str(found))
    spar = receipt("Zzspar Les Cabannes", day(12), 12.47)
    bank_line("99310023", day(12), -12.33, wise("12.33", "Zzfournil LES CABANNES"))
    bank_line("99310024", day(12), -12.57, wise("12.57", "Zzspar LES CABANNES"))
    found = near(spar)
    s.check("a shop in Les Cabannes is offered its own line, not the bakery's next door",
            [c["id"] for c in found] == ["99310024"], detail=str(found))
    less = receipt("Zzsuper U", day(8), 86.77)
    exact = receipt("Zzsuper U", day(6), 88.77)
    bank_line("99310025", day(6), -88.77, wise("88.77", "Zzsuper U 9232742 09TARASCON SU"))
    bank_line("99310026", day(8), -84.83, wise("84.83", "Zzsuper U 9236130 09TARASCON SU"))
    found = [c["id"] for c in near(less)]
    s.check("a line that is exactly another receipt's is not offered as this one misread",
            found == ["99310026"] and choice(exact) == "99310025", detail=str(found))
    conn = db()
    conn.execute("UPDATE receipt_snaps SET set_aside_at = ? WHERE id = ?",
                 (m.datetime.now(m.timezone.utc).isoformat(), exact))
    conn.commit()
    conn.close()
    s.check("and is, once that receipt is set aside",
            "99310025" in [c["id"] for c in near(less)])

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
            snap(off)["bank_txn_id"] == "99310005" and snap(off)["total"] == 27.37)
    r = oc.post(f"/admin/receipts/{stranger}/bank", data={"txn_id": "99310007"},
                follow_redirects=True)
    s.check("a line the page never offered is refused",
            snap(stranger)["bank_txn_id"] is None
            and snap(stranger)["spent_on"] == read_as.isoformat())

    # ------------------------------------------------------------------
    s.section("On the pages, and in the email")
    page = visible_text(oc.get(f"/admin/receipts/{shop}").get_data(as_text=True))
    s.check("a receipt's page says who the register says the business is, and how it was found",
            "In the company register: O.Q.Z." in page and "Les Cabannes" in page
            and "by the number printed on it" in page, detail=page[page.find("register"):][:300])
    late = receipt("Zzfournil Cabannais", day(40), 13.57, company_siren=FOURNIL,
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

    # ------------------------------------------------------------------
    s.section("When the matching rules change, the waiting receipts are looked at again")
    stamp = m.datetime.now(m.timezone.utc).isoformat()
    waiting = receipt("Zzfournil Cabannais", day(5), 3.17, bank_looked_at=stamp, bank_near=1)
    placed = receipt("Zzfournil Cabannais", day(5), 3.19, bank_looked_at=stamp,
                     bank_txn_id="99310099")
    conn = db()
    conn.execute("INSERT INTO app_settings (key, value) VALUES ('receipts_match_rules', 'older') "
                 "ON CONFLICT(key) DO UPDATE SET value = excluded.value")
    conn.commit()
    conn.close()
    # A pass whose worker has been replaced does nothing but this.
    m.work_through_receipts(generation=-1)
    conn = db()
    said = conn.execute("SELECT value FROM app_settings WHERE key = 'receipts_match_rules'"
                        ).fetchone()
    conn.close()
    s.check("the worker's next pass looks again at every receipt still waiting for its line",
            snap(waiting)["bank_looked_at"] is None and snap(placed)["bank_looked_at"] == stamp,
            detail=f"{snap(waiting)['bank_looked_at']} {snap(placed)['bank_looked_at']}")
    conn = db()
    conn.execute("UPDATE receipt_snaps SET bank_looked_at = ? WHERE id = ?", (stamp, waiting))
    conn.commit()
    conn.close()
    m.work_through_receipts(generation=-1)
    s.check("once, not at every pass",
            said is not None and said["value"] == m.RECEIPT_MATCH_RULES
            and snap(waiting)["bank_looked_at"] == stamp)
