# -*- coding: utf-8 -*-
"""What each retreat spent: the receipts placed on the sittings by their dates.

The owner, 15 December 2026: "alot of the shopping during workshops is a big
amount / after this we need it to link into budgets / where it clearly shows
amounts spent per workshop / some is prebuying, some is general, you have the
workshop dates so you should be able to build something that can apportion
costs". WHAT IS WORTH TESTING, and why:

  A RECEIPT GOES WHERE ITS DATE PUTS IT. During a sitting it is that
  sitting's; in the days before one it was bought ahead; otherwise it is
  general. Two sittings on the same day share it by their guests, to the
  cent. A sitting nobody booked, or one called off, takes nothing: the house
  did not shop for a retreat that did not happen.

  ONLY SHOPPING COUNTS, AND EACH PURCHASE ONCE. A garage bill on a retreat
  day is not the retreat's. A split receipt gives only its shopping part. A
  card slip kept beside the receipt it paid is one purchase, not two. A
  receipt with no category yet is taken as its shop's other receipts, or
  listed as not placed -- never quietly dropped.

  THE OWNER'S WORD WINS. Any receipt, or shares of it, can be put anywhere,
  a garage bill onto a retreat too, and the dates no longer move it. Shares
  that do not add up are refused with nothing changed.

  EVERY FIGURE IS THE SUM OF THE LINES UNDER IT, and the budget is a figure
  the owner sets, blank meaning not set. Over it, near today, the owner home
  says so -- and stops saying so once it is not true.

Every date here is in 2031, where no real receipt is, except the one sitting
the owner home has to see, which is around today and is the suite's own.
"""
from datetime import date

from _harness import Suite, clients, db, flashes
import _harness

m = _harness.m
TAG = "zzspend"
CAT_GOODS, CAT_MEALS, CAT_REPAIRS, CAT_TRANSPORT = "994001", "994002", "994003", "994004"


def cleanup():
    conn = db()
    conn.execute("DELETE FROM receipt_retreat_places WHERE snap_id IN "
                 "(SELECT id FROM receipt_snaps WHERE sha256 LIKE ?)", (TAG + "%",))
    conn.execute("DELETE FROM receipt_snaps WHERE sha256 LIKE ?", (TAG + "%",))
    conn.execute("DELETE FROM workshop_bookings WHERE reference_code LIKE ?", (TAG + "%",))
    conn.execute("DELETE FROM workshop_sessions WHERE workshop_id IN "
                 "(SELECT id FROM workshops WHERE title LIKE ?)", (TAG + "%",))
    conn.execute("DELETE FROM workshops WHERE title LIKE ?", (TAG + "%",))
    conn.execute("DELETE FROM pennylane_categories WHERE id LIKE '9940%'")
    conn.execute("DELETE FROM app_settings WHERE key LIKE 'receipts_retreat_%'")
    conn.commit()
    conn.close()


def now():
    return m.datetime.now(m.timezone.utc).isoformat()


def make_sitting(conn, wid, start, end, guests, *, cancelled=False, label=""):
    conn.execute(
        """INSERT INTO workshop_sessions (workshop_id, start_date, end_date, capacity, notes,
                                          created_at, cancelled_at)
           VALUES (?, ?, ?, 15, ?, ?, ?)""",
        (wid, start, end, TAG + label, now(), now() if cancelled else None))
    sid = conn.execute("SELECT MAX(id) FROM workshop_sessions").fetchone()[0]
    if guests:
        conn.execute(
            """INSERT INTO workshop_bookings (session_id, reference_code, manage_token, guest_name,
                   guest_email, party_size, status, total_price, created_at)
               VALUES (?, ?, ?, ?, ?, ?, 'confirmed', ?, ?)""",
            (sid, f"{TAG}{label}", f"{TAG}tk{label}", "Zz Guest", "zz@example.invalid",
             guests, 2500.0 * guests, now()))
    return sid


def make_receipt(conn, label, day, total, *, vendor=None, category=None, split=None,
                 currency="EUR", credit=False, aside=False, kind=None):
    labels = {CAT_GOODS: "Achats de marchandise - Purchases of merchandise",
              CAT_MEALS: "Repas / Réception - Meals / hospitality",
              CAT_REPAIRS: "Entretien / Maintenance - Upkeep / maintenance",
              CAT_TRANSPORT: "Transports - Transport"}
    conn.execute(
        """INSERT INTO receipt_snaps (filename, sha256, received_at, vendor, spent_on, total,
               currency, pl_category_id, pl_category_label, pl_category_split, pl_categorised_at,
               credit_note, set_aside_at, read_json)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (f"{label}.jpg", f"{TAG}-{label}", now(), vendor or f"Zz {label}", day, total, currency,
         category, labels.get(category), m.json.dumps(split) if split else None,
         now() if category else None, 1 if credit else None, now() if aside else None,
         m.json.dumps({"kind": kind}) if kind else None))
    return conn.execute("SELECT MAX(id) FROM receipt_snaps").fetchone()[0]


def lines_of(data, sid):
    row = next((r for r in data["rows"] if r["id"] == sid), None)
    return {(x["snap_id"], x["how"]): x["amount"] for x in (row["lines"] if row else [])}


def run():
    s = Suite("What each retreat spent: receipts placed on the sittings")
    oc, ec, owner, _emp = clients()
    cleanup()
    conn = db()
    for cid, label in ((CAT_GOODS, "Achats de marchandise - Purchases of merchandise"),
                       (CAT_MEALS, "Repas / Réception - Meals / hospitality"),
                       (CAT_REPAIRS, "Entretien / Maintenance - Upkeep / maintenance"),
                       (CAT_TRANSPORT, "Transports - Transport")):
        conn.execute("INSERT INTO pennylane_categories (id, label, direction, synced_at) "
                     "VALUES (?, ?, 'cash_out', ?)", (cid, label, now()))
    conn.execute(
        """INSERT INTO workshops (title, description, price_per_person, default_capacity, active,
               sort_order, nights_label, created_at)
           VALUES (?, '', 2500, 15, 0, 99, 'Four nights', ?)""", (f"{TAG} Atelier", now()))
    wid = conn.execute("SELECT id FROM workshops WHERE title = ?", (f"{TAG} Atelier",)).fetchone()["id"]
    A = make_sitting(conn, wid, "2031-03-10", "2031-03-14", 8, label="A")
    B = make_sitting(conn, wid, "2031-03-12", "2031-03-13", 2, label="B")
    C = make_sitting(conn, wid, "2031-04-20", "2031-04-24", 0, label="C")
    D = make_sitting(conn, wid, "2031-03-30", "2031-04-02", 4, cancelled=True, label="D")
    E = make_sitting(conn, wid, "2031-05-10", "2031-05-12", 5, label="E")
    r = {}
    r["during"] = make_receipt(conn, "during", "2031-03-11", 100.0, vendor="Zz Super U", category=CAT_GOODS)
    r["overlap"] = make_receipt(conn, "overlap", "2031-03-12", 50.0, category=CAT_MEALS)
    r["ahead"] = make_receipt(conn, "ahead", "2031-05-05", 200.0, vendor="Zz Metro", category=CAT_GOODS)
    r["early"] = make_receipt(conn, "early", "2031-05-01", 30.0, vendor="Zz Metro", category=CAT_GOODS)
    r["garage"] = make_receipt(conn, "garage", "2031-03-11", 80.0, category=CAT_REPAIRS)
    r["split"] = make_receipt(conn, "split", "2031-03-13", 60.0, category=CAT_GOODS, split=[
        {"id": CAT_GOODS, "label": "Achats", "amount": 40.0},
        {"id": CAT_TRANSPORT, "label": "Transports", "amount": 20.0}])
    r["nobody"] = make_receipt(conn, "nobody", "2031-04-21", 25.0, category=CAT_GOODS)
    r["guessed"] = make_receipt(conn, "guessed", "2031-03-12", 10.0, vendor="ZZ SUPER-U")
    r["unsorted"] = make_receipt(conn, "unsorted", "2031-03-12", 12.0, vendor="Zz Never Seen")
    r["aside"] = make_receipt(conn, "aside", "2031-03-11", 999.0, category=CAT_GOODS, aside=True)
    r["slip"] = make_receipt(conn, "slip", "2031-03-11", 100.0, vendor="Zz Super U", kind="card_slip")
    r["called_off"] = make_receipt(conn, "calledoff", "2031-03-31", 70.0, category=CAT_GOODS)
    r["aud"] = make_receipt(conn, "aud", "2031-03-11", 150.0, currency="AUD", category=CAT_GOODS)
    # A software bill in dollars: its category already says it is not shopping.
    r["aud_bill"] = make_receipt(conn, "audbill", "2031-03-11", 86.0, currency="AUD",
                                 category=CAT_REPAIRS)
    r["credit"] = make_receipt(conn, "credit", "2031-03-11", 20.0, vendor="Zz Super U",
                               category=CAT_GOODS, credit=True)
    # Read off a faded receipt: the right shape, and no day at all.
    r["no_day"] = make_receipt(conn, "noday", "2031-02-31", 44.0, category=CAT_GOODS)
    conn.commit()
    conn.close()
    window = (date(2031, 3, 1), date(2031, 5, 31))
    q = {"from": "2031-03-01", "to": "2031-05-31"}

    def spend():
        c = db()
        out = m.retreat_spending(c, *window)
        c.close()
        return out

    # ------------------------------------------------------------------
    s.section("Placed by its date")
    data = spend()
    la, lb, le = lines_of(data, A), lines_of(data, B), lines_of(data, E)
    s.check("bought while a retreat runs, it is that retreat's",
            la.get((r["during"], "during")) == 100.0, detail=str(la))
    s.check("on a day two retreats share, it is shared by their guests, eight to two",
            la.get((r["overlap"], "during")) == 40.0 and lb.get((r["overlap"], "during")) == 10.0,
            detail=f"{la} {lb}")
    s.check("bought in the days before a retreat, it was bought ahead for it",
            le.get((r["ahead"], "ahead")) == 200.0, detail=str(le))
    general = {x["snap_id"]: x["amount"] for x in data["general"]}
    s.check("bought before those days, it is general shopping",
            general.get(r["early"]) == 30.0 and not any(k[0] == r["early"] for k in le))
    s.check("a retreat nobody booked takes nothing: its days are general",
            general.get(r["nobody"]) == 25.0 and data["by_session"].get(C) == 0.0,
            detail=str(general))
    s.check("a retreat called off takes nothing and is not listed",
            general.get(r["called_off"]) == 70.0 and D not in data["by_session"])

    s.section("Only shopping, and each purchase once")
    every = {x[0] for x in la} | {x[0] for x in lb} | set(general)
    s.check("a repair on a retreat day is not the retreat's, and is counted as left out",
            r["garage"] not in every and data["left_out"]["n"] >= 1
            and data["left_out"]["amount"] >= 80.0, detail=str(data["left_out"]))
    s.check("of a split receipt only the shopping part counts, shared like the rest",
            la.get((r["split"], "during")) == 32.0 and lb.get((r["split"], "during")) == 8.0,
            detail=f"{la} {lb}")
    s.check("one with no category yet is taken as its shop's others, however the shop is spelt",
            la.get((r["guessed"], "during")) == 8.0 and lb.get((r["guessed"], "during")) == 2.0)
    unsorted = {x["snap_id"]: x for x in data["unsorted"]}
    s.check("one whose shop has never had a category is listed as not placed, not dropped",
            unsorted.get(r["unsorted"], {}).get("kind") == "unsorted")
    s.check("one paid in another currency with no bank line yet is listed, not guessed at",
            unsorted.get(r["aud"], {}).get("kind") == "no_euros")
    bill_page = oc.get(f"/admin/receipts/{r['aud_bill']}")
    s.check("one in another currency whose category is not shopping is not waiting on its euros",
            r["aud_bill"] not in unsorted and r["aud_bill"] not in every
            and bill_page.status_code == 200
            and "Not shopping" in bill_page.get_data(as_text=True),
            detail=str(unsorted.get(r["aud_bill"])))
    s.check("a receipt set aside counts nowhere", r["aside"] not in every and r["aside"] not in unsorted)
    s.check("a card slip beside the receipt it paid is left out, and said to be",
            r["slip"] not in every and data["slips_left"] == 1)
    s.check("a credit note takes its amount off", la.get((r["credit"], "during")) == -20.0)
    s.check("a date that is no day is left out, and nothing breaks over it",
            r["no_day"] not in every and r["no_day"] not in unsorted
            and oc.get(f"/admin/receipts/{r['no_day']}").status_code == 200)

    s.section("Every figure is the sum of the lines under it")
    rows = {x["id"]: x for x in data["rows"]}
    s.check("A: 100 + 40 + 32 + 8 - 20 = 160",
            rows[A]["spent"] == 160.0 and rows[A]["during"] == 160.0, detail=str(rows[A]["spent"]))
    s.check("B: 10 + 8 + 2 = 20, and E 200 all bought ahead",
            rows[B]["spent"] == 20.0 and rows[E]["spent"] == 200.0 and rows[E]["ahead"] == 200.0)
    s.check("each retreat's figure is its lines added up",
            all(x["spent"] == round(sum(l["amount"] for l in x["lines"]), 2) for x in data["rows"]))
    s.check("the total is the retreats added up, and so is what was bought ahead",
            data["spent"] == round(sum(x["spent"] for x in data["rows"]), 2)
            and data["ahead"] == round(sum(x["ahead"] for x in data["rows"]), 2))
    s.check("per guest is the shopping over the guests", rows[A]["per_head"] == 20.0)
    s.check("general shopping is its lines added up: 30 + 25 + 70",
            data["general_total"] == 125.0, detail=str(data["general_total"]))

    # ------------------------------------------------------------------
    s.section("The page")
    page = oc.get("/management/retreat-spending", query_string=q)
    html = page.get_data(as_text=True)
    s.check("it opens for the owner", page.status_code == 200, page)
    s.check("it names each retreat with its shopping and its lines",
            f"{TAG} Atelier" in html and "€160.00" in html and f'id="lines-{A}"' in html
            and "Bought ahead" in html and "a share of €50.00" in html)
    s.check("it lists general shopping and what is not placed yet",
            'id="general"' in html and 'id="unsorted"' in html and "Zz Never Seen" in html)
    s.check("it opens with no dates given", oc.get("/management/retreat-spending").status_code == 200)
    s.check("it is the owner's: staff are turned away",
            ec.get("/management/retreat-spending", query_string=q).status_code in (302, 403))
    csv = oc.get("/management/retreat-spending.csv", query_string=q)
    text = csv.get_data(as_text=True)
    s.check("the CSV has a line for each receipt on a retreat, in euros VAT included",
            csv.status_code == 200 and "euros_vat_included" in text and "Zz overlap" in text
            and text.count("Zz overlap") == 2, detail=text[:300])
    receipt_page = oc.get(f"/admin/receipts/{r['overlap']}").get_data(as_text=True)
    s.check("a receipt's own page says where it went and why",
            'id="retreat"' in receipt_page and "Which retreat it was for" in receipt_page
            and "shared by guests between retreats" in receipt_page and "€40.00" in receipt_page)
    s.check("and offers the retreats near its date to put it on",
            f'<option value="{A}"' in receipt_page and f'<option value="{B}"' in receipt_page)

    # ------------------------------------------------------------------
    s.section("Moved by hand, and the move stays")
    res = oc.post(f"/admin/receipts/{r['early']}/retreat", data={"place_0": str(E)},
                  follow_redirects=True)
    data = spend()
    s.check("a general receipt put on a retreat is that retreat's, as put there by you",
            lines_of(data, E).get((r["early"], "yours")) == 30.0
            and r["early"] not in {x["snap_id"] for x in data["general"]}
            and any("Receipt #" in f for f in flashes(res)), res, detail=str(flashes(res)))
    res = oc.post(f"/admin/receipts/{r['garage']}/retreat",
                  data={"place_0": str(A), "amount_0": "50", "place_1": "general",
                        "amount_1": "30,00"}, follow_redirects=True)
    data = spend()
    s.check("a repair can be put on a retreat too, in shares",
            lines_of(data, A).get((r["garage"], "yours")) == 50.0
            and {x["snap_id"]: x["amount"] for x in data["general"]}.get(r["garage"]) == 30.0
            and next(x for x in data["rows"] if x["id"] == A)["yours"] == 50.0)
    page = oc.get(f"/admin/receipts/{r['garage']}").get_data(as_text=True)
    s.check("its page says who put it there, and keeps the shares in the form",
            f"Put there by {owner['name']}" in page and 'value="50.00"' in page
            and 'value="30.00"' in page)
    before = spend()
    res = oc.post(f"/admin/receipts/{r['garage']}/retreat",
                  data={"place_0": str(A), "amount_0": "50", "place_1": str(B), "amount_1": "10"},
                  follow_redirects=True)
    s.check("shares that do not come to the receipt are refused, nothing changed",
            spend()["by_session"] == before["by_session"]
            and any("come to €60.00 and the receipt is €80.00" in f for f in flashes(res)),
            detail=str(flashes(res)))
    res = oc.post(f"/admin/receipts/{r['garage']}/retreat",
                  data={"place_0": str(A), "amount_0": "lots"}, follow_redirects=True)
    s.check("an amount that is not one is refused", any("is not an amount" in f for f in flashes(res)))
    res = oc.post(f"/admin/receipts/{r['aside']}/retreat", data={"place_0": str(A)},
                  follow_redirects=True)
    s.check("a receipt set aside cannot be put anywhere", any("counted nowhere" in f for f in flashes(res))
            and not lines_of(spend(), A).get((r["aside"], "yours")))
    conn = db()
    conn.execute("UPDATE receipt_snaps SET total = 160 WHERE id = ?", (r["garage"],))
    conn.commit()
    conn.close()
    data = spend()
    s.check("its total corrected later, the shares keep their proportions",
            lines_of(data, A).get((r["garage"], "yours")) == 100.0
            and {x["snap_id"]: x["amount"] for x in data["general"]}.get(r["garage"]) == 60.0)
    res = oc.post(f"/admin/receipts/{r['early']}/retreat", data={"auto": "1", "back": "spending",
                                                                  **q})
    s.check("put back to its date, it goes where its date says, and back to the page",
            res.status_code == 302 and "/management/retreat-spending" in res.headers["Location"]
            and {x["snap_id"]: x["amount"] for x in spend()["general"]}.get(r["early"]) == 30.0)
    res = oc.post(f"/admin/receipts/{r['unsorted']}/retreat",
                  data={"place_0": str(A), "back": "spending", **q})
    s.check("one not placed yet can be put on a retreat from the spending page",
            res.status_code == 302 and lines_of(spend(), A).get((r["unsorted"], "yours")) == 12.0)

    # ------------------------------------------------------------------
    s.section("The budget")
    res = oc.post(f"/management/retreat-spending/budget/{A}", data={"budget": "150", **q})
    data = spend()
    row = next(x for x in data["rows"] if x["id"] == A)
    s.check("a budget saved is held against the shopping, and said over",
            res.status_code == 302 and row["budget"] == 150.0 and row["over"]
            and row["against"] == round(150.0 - row["spent"], 2) and row["budget_per_head"] == 18.75,
            detail=str((row["budget"], row["spent"], row["against"])))
    html = oc.get("/management/retreat-spending", query_string=q).get_data(as_text=True)
    s.check("the page says how far over", "over</span>" in html and "row-alert" in html)
    res = oc.post(f"/management/retreat-spending/budget/{A}", data={"budget": "plenty", **q},
                  follow_redirects=True)
    s.check("a budget that is not an amount is refused, the old one kept",
            any("is not an amount" in f for f in flashes(res))
            and next(x for x in spend()["rows"] if x["id"] == A)["budget"] == 150.0)
    oc.post(f"/management/retreat-spending/budget/{A}", data={"budget": "", **q})
    row = next(x for x in spend()["rows"] if x["id"] == A)
    s.check("left empty it is not set, never a budget of nothing",
            row["budget"] is None and row["against"] is None and not row["over"])

    s.section("Over budget near today, the owner home says so, and stops")
    today = m.house_today()
    conn = db()
    F = make_sitting(conn, wid, (today - m.timedelta(days=2)).isoformat(),
                     (today + m.timedelta(days=2)).isoformat(), 3, label="F")
    make_receipt(conn, "today", today.isoformat(), 300.0, category=CAT_GOODS)
    conn.execute("UPDATE workshop_sessions SET shopping_budget = 100 WHERE id = ?", (F,))
    conn.commit()

    def warned():
        with m.app.test_request_context("/"):
            return [w for w in m.owner_home_warnings(conn, today)
                    if w["title"].startswith(f"{TAG} Atelier: shopping over")]

    s.check("a retreat running now over its budget is on the owner home",
            len(warned()) == 1 and "against a budget of €100.00" in warned()[0]["detail"],
            detail=str(warned()))
    conn.execute("UPDATE workshop_sessions SET shopping_budget = 1000000 WHERE id = ?", (F,))
    conn.commit()
    s.check("the budget raised, the warning is gone by itself", warned() == [])
    conn.execute("UPDATE workshop_sessions SET shopping_budget = NULL WHERE id = ?", (F,))
    conn.commit()
    s.check("no budget, no warning", warned() == [])
    conn.close()

    # ------------------------------------------------------------------
    s.section("What counts as shopping")
    html = oc.get("/management/retreat-spending", query_string=q).get_data(as_text=True)
    s.check("not ticked yet, goods and meals are ticked and repairs are not",
            f'value="{CAT_GOODS}" checked' in html and f'value="{CAT_MEALS}" checked' in html
            and f'value="{CAT_REPAIRS}" checked' not in html)
    res = oc.post("/management/retreat-spending/settings",
                  data={"category": [CAT_GOODS, CAT_MEALS], "ahead_days": "3", **q})
    data = spend()
    s.check("three days ahead: what was five days before a retreat is general now",
            res.status_code == 302 and data["ahead_days"] == 3
            and not lines_of(data, E).get((r["ahead"], "ahead"))
            and {x["snap_id"]: x["amount"] for x in data["general"]}.get(r["ahead"]) == 200.0)
    res = oc.post("/management/retreat-spending/settings",
                  data={"category": [CAT_REPAIRS, "not-a-category"], "ahead_days": "7", **q})
    data = spend()
    s.check("the owner's ticks are what count, and an unknown one is ignored",
            res.status_code == 302 and set(data["shopping"]) & {CAT_GOODS, CAT_REPAIRS,
                                                                  CAT_MEALS} == {CAT_REPAIRS}
            and not lines_of(data, A).get((r["during"], "during"))
            and lines_of(data, A).get((r["garage"], "yours")) == 100.0)
    res = oc.post("/management/retreat-spending/settings",
                  data={"category": [CAT_GOODS], "ahead_days": "99", **q}, follow_redirects=True)
    c = db()
    still = (m.receipt_setting(c, "receipts_retreat_ahead_days"),
             m.receipt_setting(c, "receipts_retreat_categories"))
    c.close()
    s.check("days out of range are refused, nothing changed",
            still == ("7", CAT_REPAIRS) and any("from 0 to 30" in f for f in flashes(res)),
            detail=str(still))
    oc.post("/management/retreat-spending/settings", data={"ahead_days": "7", **q})
    html = oc.get("/management/retreat-spending", query_string=q).get_data(as_text=True)
    s.check("none ticked, none counts, and the page says so",
            spend()["shopping"] == {} and "No category counts as shopping" in html)
    oc.post("/management/retreat-spending/settings",
            data={"category": [CAT_GOODS, CAT_MEALS], "ahead_days": "7", **q})

    # ------------------------------------------------------------------
    s.section("On the atelier margins")
    conn = db()
    margins = m.workshop_margins(conn, *window)
    conn.close()
    mrow = next((x for x in margins["rows"] if x["session_id"] == A), None)
    s.check("each sitting's shopping is a column, and comes off what it left",
            mrow is not None and mrow["shopping"] == spend()["by_session"][A]
            and mrow["margin"] == round(mrow["revenue"] - mrow["materials"] - mrow["shopping"], 2),
            detail=str(mrow and (mrow["shopping"], mrow["margin"])))
    html = oc.get("/management/workshop-margins", query_string=q).get_data(as_text=True)
    s.check("the margins page shows it and links to each retreat's receipts",
            "<th class=\"num\">Shopping</th>" in html and f"#lines-{A}" in html)
    csv = oc.get("/management/workshop-margins.csv", query_string=q).get_data(as_text=True)
    s.check("and its CSV has it", csv.splitlines()[0].split(",")[5] == "shopping", detail=csv[:120])

    cleanup()
    return s


if __name__ == "__main__":
    print(run().report())
