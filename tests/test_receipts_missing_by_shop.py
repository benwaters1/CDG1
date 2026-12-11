# -*- coding: utf-8 -*-
"""The bank lines still wanting a receipt, listed by who they paid.

The owner, 11 Dec 2026, of grouping the six hundred lines Pennylane wants a
receipt for by shop: "yes I guess so". One statement, or one sitting with a
supplier's invoices, can clear a whole row. WHAT IS WORTH TESTING, and why:

  ONE SHOP IN ANOTHER TOWN IS ONE SHOP, and two that share a word are two:
  the same key the categories go by (bank_payee_key), or a row would split
  the motorway in four and merge two bakeries.

  THE ROWS ADD UP TO THE LINES, and the filters above still apply to them.

  A ROW OPENS ON ITS OWN LINES, and a line that names nobody is said as such
  rather than dropped.

NOTHING HERE REACHES PENNYLANE.
"""
import re

from _harness import Suite, clients, db
import _harness
from test_receipts_from_a_phone import bank_line

m = _harness.m


def cleanup():
    conn = db()
    conn.execute("DELETE FROM pennylane_transactions WHERE id LIKE '99500%'")
    conn.commit()
    conn.close()


def shop_rows(page):
    """(name, lines, total, the row's own link) for each row of the shop table."""
    out = []
    for row in re.findall(r"<tr>(.*?)</tr>", page, re.S):
        cells = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)
        if len(cells) == 5 and re.fullmatch(r"\s*\d+\s*", cells[1]):
            link = re.search(r'href="([^"]+)"', cells[4])
            out.append((" ".join(cells[0].split()), int(cells[1]), " ".join(cells[2].split()),
                        link.group(1).replace("&amp;", "&") if link else None))
    return out


def run():
    s = Suite("The bank lines without a receipt, by shop")
    oc, ec, _owner, _emp = clients()
    cleanup()
    today = m.house_today()
    day = lambda n: (today - m.timedelta(days=n)).isoformat()   # noqa: E731
    for tid, n, amount, label in (
            ("99500001", 2, -6.80, "Card transaction of 6.80 EUR issued by Zzpeage Asf VEDENE CEDEX"),
            ("99500002", 9, -3.80, "Card transaction of 3.80 EUR issued by Zzpeage Asf NARBONNE"),
            ("99500003", 15, -14.60, "Card transaction of 14.60 EUR issued by Zzpeage Asf VEDENE CEDEX"),
            ("99500004", 4, -18.20, "Card transaction of 18.20 EUR issued by Zzboulangerie Fournil "
                                    "LES CABANNES"),
            ("99500005", 5, -120.00, "Card transaction of 120.00 EUR issued by Zzboulangerie Martin FOIX"),
            ("99500006", 60, -1625.00, "Sent money to Zzdiane Zzutting"),
            ("99500007", 7, -12.00, "Card transaction of 12.00 EUR issued by ZZ 4512 3301"),
            ("99500008", 3, 400.00, "Received money from Zzguest Alpha with reference 4410/A"),
            ("99500009", 6, 250.00, "Received money from Zzguest Bravo with reference 5520/B"),
            ("99500010", 8, 3000.00, "Moved 3,000.00 EUR from Zzworkshop Deposits"),
            ("99500011", 11, 3000.00, "Moved 3,000.00 EUR from Zzworkshop Deposits"),
    ):
        bank_line(tid, day(n), amount, label)

    s.section("One row for each shop or person paid")
    r = oc.get("/admin/receipts/missing?view=shops&q=Zz")
    page = r.get_data(as_text=True)
    rows = shop_rows(page)
    by_name = {name: (n, total, link) for name, n, total, link in rows}
    s.check("the page opens on the shops", r.status_code == 200
            and re.search(r'aria-selected="true">By shop', page) is not None,
            detail=str(r.status_code))
    s.check("one shop in another town is one shop, named by its newest line",
            by_name.get("Zzpeage Asf VEDENE CEDEX", (0,))[0] == 3
            and not any("NARBONNE" in name for name in by_name), detail=str(rows))
    s.check("and its total is its lines added up",
            by_name.get("Zzpeage Asf VEDENE CEDEX", (0, ""))[1] == m.money(-25.20),
            detail=str(rows))
    s.check("two shops that share a word are two rows",
            "Zzboulangerie Fournil LES CABANNES" in by_name and "Zzboulangerie Martin FOIX" in by_name,
            detail=str(rows))
    s.check("a person sent money is a row too", by_name.get("Zzdiane Zzutting", (0,))[0] == 1)
    s.check("money coming in is grouped by who sent it, not all as one",
            by_name.get("Zzguest Alpha", (0,))[0] == 1 and by_name.get("Zzguest Bravo", (0,))[0] == 1,
            detail=str(rows))
    s.check("and a move between the house's own accounts by the other account",
            by_name.get("Zzworkshop Deposits", (0, ""))[:2] == (2, m.money(6000.00)),
            detail=str(rows))
    s.check("a line that names nobody is said as such, not dropped, and has no row of its own",
            by_name.get("Not named by the bank", (0, "", "x"))[0] >= 1
            and by_name["Not named by the bank"][2] is None, detail=str(rows))
    # Other suites leave lines of their own: only these are counted.
    ours = {"Zzpeage Asf VEDENE CEDEX": 3, "Zzboulangerie Fournil LES CABANNES": 1,
            "Zzboulangerie Martin FOIX": 1, "Zzdiane Zzutting": 1, "Zzguest Alpha": 1,
            "Zzguest Bravo": 1, "Zzworkshop Deposits": 2}
    s.check("each row's count is that shop's lines",
            {name: by_name.get(name, (0,))[0] for name in ours} == ours, detail=str(rows))
    order = [name for name, *_rest in rows]
    s.check("the most lines first",
            all(order.index("Zzpeage Asf VEDENE CEDEX") < order.index(name)
                for name in ours if name != "Zzpeage Asf VEDENE CEDEX" and name in order),
            detail=str(order))

    s.section("Filters, sorting, and a row's own lines")
    big = shop_rows(oc.get("/admin/receipts/missing?view=shops&q=Zz&size=over100")
                    .get_data(as_text=True))
    s.check("the filters above still apply",
            sorted(name for name, *_rest in big if name in ours)
            == ["Zzboulangerie Martin FOIX", "Zzdiane Zzutting", "Zzguest Alpha",
                "Zzguest Bravo", "Zzworkshop Deposits"], detail=str(big))
    largest = [name for name, *_rest in shop_rows(
        oc.get("/admin/receipts/missing?view=shops&q=Zz&sort=amount").get_data(as_text=True))
        if name in ours]
    s.check("sorted by the largest, the largest total first",
            largest[:3] == ["Zzworkshop Deposits", "Zzdiane Zzutting", "Zzguest Alpha"],
            detail=str(largest))
    link = by_name.get("Zzpeage Asf VEDENE CEDEX", (0, "", ""))[2] or ""
    s.check("each row opens on its own lines", "shop=asf-zzpeage" in link
            and "view=shops" not in link, detail=link)
    own = oc.get(link).get_data(as_text=True) if link else ""
    # The table, not the chips above it, which name the other shops to pick.
    table = "".join(re.findall(r"<tbody>(.*?)</tbody>", own, re.S))
    s.check("which are its lines and nobody else's",
            table.count("issued by Zzpeage Asf") == 3 and "Zzboulangerie" not in table,
            detail=table[:600])
    each = oc.get("/admin/receipts/missing?q=Zz").get_data(as_text=True)
    s.check("each line is still listed, with the shops among the filters",
            "issued by Zzboulangerie Martin FOIX" in each and "shop=asf-zzpeage" in each
            and re.search(r'aria-selected="true">Each line', each) is not None)
    s.check("and the list is the owner's",
            ec.get("/admin/receipts/missing?view=shops").status_code == 403)

    cleanup()
    return s


if __name__ == "__main__":
    print(run().report())
