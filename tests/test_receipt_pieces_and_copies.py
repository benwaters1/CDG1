# -*- coding: utf-8 -*-
"""A long receipt in ordinary photographs, a card slip photographed on its
own, and one receipt photographed twice.

The first morning of real use (12 Dec 2026) filed about 140 receipts, and
about 28 of them were second copies of another. WHAT IS WORTH TESTING, and
why:

  A LONG RECEIPT TAKEN AS TWO PHOTOGRAPHS IS ONE RECEIPT. Mum photographed a
  Super U receipt top and bottom, without the camera's "Long receipt?"
  button. The top was told "could not be read" for want of a total and the
  bottom was filed with no shop. A document whose paper runs off the picture
  is a piece, and a piece cut at its foot joins the piece in the very next
  photograph cut at its head -- never across another photograph, never after
  a long gap, never once it is in Pennylane, and never two shops. A piece
  nothing joins goes on by itself after a few minutes.

  THE REST OF THE PILE IS NOT A RECEIPT. Paper round the edges of the
  photograph came back as three receipts of its own, and the top of the long
  receipt as three copies of itself.

  A CARD SLIP PHOTOGRAPHED APART IS THE RECEIPT'S PROOF OF PAYMENT, NOT A
  SECOND PURCHASE. Conuca's slip and the Intermarché receipt it paid were
  filed as two; so were Le Fournil's slip and Le Fournil Cabannais's
  receipt. Whichever comes first, the slip is kept with the receipt and set
  aside. A slip waits a few minutes before going on alone, or it takes the
  bank line the receipt should have.

  ONE RECEIPT PHOTOGRAPHED TWICE IS ONE RECEIPT -- AND TWO PURCHASES OF THE
  SAME TOTAL ARE TWO. One Super U receipt was filed four times. The same
  shop, day and total is a copy unless the times or ticket numbers printed
  on them differ: two coffees at the same price on the same morning print
  two times.

NOTHING HERE REACHES ANTHROPIC, PENNYLANE OR MICROSOFT, AND NOTHING IS
MAILED: test_receipts_from_a_phone's Everything stands in for all of them.
"""
import io
import json
import re
import secrets

from PIL import Image, ImageDraw

from _harness import Suite, clients, db, flashes
import _harness
from test_receipts_from_a_phone import Everything, make_link, send, snap, work

m = _harness.m
TAG = "zzreceiptpieces"


def picture(n, size=(900, 1300)):
    """A real JPEG, different every time."""
    img = Image.new("RGB", size, (250, 250, 250))
    d = ImageDraw.Draw(img)
    for i in range(10):
        d.text((30, 30 + i * 40), f"{TAG} {n} line {i} {secrets.token_hex(3)}", fill=(0, 0, 0))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=90)
    return out.getvalue()


def doc(vendor, day, total, *, cut="none", kind="till_receipt", box=None, background=False,
        time="", number=None):
    return {"kind": kind, "box": box or {"left": 0.05, "top": 0.05, "right": 0.95, "bottom": 0.95},
            "background": background, "vendor_name": (vendor + " SAS") if vendor else None,
            "vendor_short": vendor, "spent_on": day, "amount": total, "tax_amount": None,
            "currency": "EUR", "cut_off": cut, "time_printed": time,
            "invoice_number": number}


def listing(*docs):
    return {"receipts": list(docs), "unreadable": False}


def cleanup():
    conn = db()
    conn.execute("DELETE FROM receipt_snaps WHERE link_id IN (SELECT id FROM receipt_links "
                 "WHERE label LIKE ?)", (TAG + "%",))
    conn.execute("DELETE FROM receipt_links WHERE label LIKE ?", (TAG + "%",))
    conn.execute("DELETE FROM app_settings WHERE key LIKE 'receipts_%'")
    conn.commit()
    conn.close()


def backdate(snap_id, minutes):
    """As if it arrived `minutes` earlier than it did."""
    conn = db()
    row = conn.execute("SELECT received_at FROM receipt_snaps WHERE id = ?", (snap_id,)).fetchone()
    when = m.datetime.fromisoformat(row["received_at"]) - m.timedelta(minutes=minutes)
    conn.execute("UPDATE receipt_snaps SET received_at = ? WHERE id = ? OR parent_id = ?",
                 (when.isoformat(), snap_id, snap_id))
    conn.commit()
    conn.close()


def next_step(snap_id):
    conn = db()
    row = conn.execute("SELECT * FROM receipt_snaps WHERE id = ?", (snap_id,)).fetchone()
    try:
        return m.receipt_next_step(conn, row)
    finally:
        conn.close()


def phone_says(snap_id):
    return m.receipt_phone_words(snap(snap_id), "Mum")


def run():
    s = Suite("Receipts: long ones in pieces, card slips and copies")
    oc, ec, _owner, _emp = clients()
    anon = m.app.test_client()
    cleanup()
    today = m.house_today()
    day = lambda n: (today - m.timedelta(days=n)).isoformat()   # noqa: E731

    _r, token = make_link(oc, TAG + " Mum's iPhone")
    if not s.check("a camera link to send from", bool(token)):
        return s

    def shot(ev, reading, n, via=None):
        """One photograph sent from the phone, read as `reading` lists it."""
        ev.reading = reading
        r = send(anon, via or token, picture(n))
        sid = (r.get_json() or {}).get("id")
        work()
        return sid

    def whole(vendor, total, cut="none", time=""):
        """What reading a joined PDF says, read whole."""
        def read(image_bytes, media_type):
            return doc(vendor, day(2), total, cut=cut, time=time) | {"kind": "till_receipt"}
        return read

    # ------------------------------------------------------------------
    s.section("What the reader is asked")
    item = m.RECEIPTS_IN_PHOTO_SCHEMA["properties"]["receipts"]["items"]
    in_pdf = m.RECEIPTS_IN_PDF_SCHEMA["properties"]["receipts"]["items"]
    s.check("every reading says whether the paper runs off the picture, and the time printed",
            all("cut_off" in sch["required"] and "time_printed" in sch["required"]
                for sch in (m.RECEIPT_SCHEMA, item, in_pdf)),
            detail=str([sch["required"] for sch in (m.RECEIPT_SCHEMA, item, in_pdf)]))
    s.check("a photograph's listing marks the paper it was not taken of; a PDF's has none",
            "background" in item["required"] and "background" not in in_pdf["properties"])
    s.check("and the reader is told a piece of a receipt is not unreadable",
            "A piece of a receipt is not unreadable" in m.RECEIPT_SYSTEM
            and "background" in m.RECEIPTS_IN_PHOTO_SYSTEM)
    f = m.receipt_reading_fields({"time_printed": "7h46", "cut_off": "bottom"})
    g = m.receipt_reading_fields({"time_printed": "25:10", "cut_off": "none"})
    h = m.receipt_reading_fields({"time_printed": "12:01:43", "cut_off": "sideways"})
    s.check("the time is kept as HH:MM, and only a real cut is kept",
            (f["spent_time"], f["cut_off"], g["spent_time"], g["cut_off"], h["spent_time"],
             h["cut_off"]) == ("07:46", "bottom", None, None, "12:01", None),
            detail=str((f["spent_time"], f["cut_off"], g, h["spent_time"])))

    # ------------------------------------------------------------------
    s.section("The rest of the pile is not a receipt")
    edge = {"left": 0.0, "top": 0.85, "right": 0.3, "bottom": 1.0}
    with Everything(pennylane=False, onedrive=False) as ev:
        sid = shot(ev, listing(doc("Zzaction", day(3), 31.58, time="10:54"),
                               doc(None, None, None, box=edge, background=True),
                               doc("Zzother", None, None, box=edge, background=True)), 1)
        row = snap(sid)
        s.check("paper round the edges is dropped: one receipt, read onto the photograph",
                row and not row["split_count"] and row["vendor"] == "Zzaction"
                and row["total"] == 31.58 and row["spent_time"] == "10:54",
                detail=str(row and dict(row)))

        top = {"left": 0.1, "top": 0.0, "right": 0.9, "bottom": 0.5}
        top2 = {"left": 0.12, "top": 0.02, "right": 0.88, "bottom": 0.45}
        top3 = {"left": 0.15, "top": 0.05, "right": 0.85, "bottom": 0.4}
        far = {"left": 0.1, "top": 0.6, "right": 0.9, "bottom": 0.98}
        ev.closer = lambda b, t: doc("Zzcut", day(3), 9.99)
        sid = shot(ev, listing(doc("Zzsuperu", None, None, box=top, cut="bottom"),
                               doc("Zzsuperu", None, None, box=top2, cut="bottom"),
                               doc("Zzsuperu", None, None, box=top3, cut="bottom")), 2)
        row = snap(sid)
        s.check("one document listed three times over is one, not three",
                row and not row["split_count"] and row["vendor"] == "Zzsuperu",
                detail=str(row and (row["split_count"], row["vendor"])))
        sid = shot(ev, listing(doc("Zzcafe", day(3), 2.40, box=top),
                               doc("Zzcafe", day(3), 2.40, box=top2),
                               doc("Zzcafe", day(3), 2.40, box=far)), 3)
        row = snap(sid)
        s.check("but two receipts the same, side by side, stay two",
                row and row["split_count"] == 2, detail=str(row and row["split_count"]))
        s.check("the larger of the two listings is the one kept",
                m.receipt_listed_once([dict(doc("A", None, None), box=top3),
                                       dict(doc("A", None, None), box=top)])[0]["box"] == top)

    # ------------------------------------------------------------------
    s.section("A long receipt taken as two photographs is one receipt")
    with Everything(pennylane=False, onedrive=False) as ev:
        ev.closer = whole("Zzsuperu", 39.98, time="11:12")
        first = shot(ev, listing(doc("Zzsuperu", day(2), None, cut="bottom")), 10)
        s.check("the top, cut off at its foot, waits for the rest rather than being refused",
                snap(first)["cut_off"] == "bottom" and not snap(first)["set_aside_at"]
                and next_step(first) is None and not snap(first)["settled_at"],
                detail=str(dict(snap(first))))
        said = phone_says(first)
        s.check("and the phone asks for the next part, not for it again",
                said == ("reading", "Part of a long receipt ✓ Now take the next part."),
                detail=str(said))
        second = shot(ev, listing(doc(None, None, 39.98, cut="top")), 11)
        a, b = snap(first), snap(second)
        joined = a["joined_into"]
        j = snap(joined) if joined else None
        s.check("the bottom in the next photograph joins it: one receipt, both pieces set aside",
                joined and b["joined_into"] == joined and a["set_aside_at"] and b["set_aside_at"]
                and f"into #{joined}" in (a["set_aside_why"] or ""),
                detail=str((dict(a), dict(b))))
        s.check("joined as one PDF, the top first, read whole as a long receipt",
                j and j["filename"].endswith(".pdf") and j["photo_parts"] == 2
                and json.loads(j["join_parts"]) == [first, second]
                and m.receipt_pdf_page_count(open(m.os.path.join(m.UPLOAD_DIR, j["filename"]),
                                                  "rb").read()) == 2
                and 2 in ev.parts_told and j["vendor"] == "Zzsuperu" and j["total"] == 39.98,
                detail=str(j and dict(j)) + f" {ev.parts_told}")
        s.check("the phone says so of each piece",
                phone_says(first) == ("done", "Joined into one long receipt ✓")
                and phone_says(second) == ("done", "Joined into one long receipt ✓"),
                detail=str((phone_says(first), phone_says(second))))
        page = oc.get(f"/admin/receipts/{joined}").get_data(as_text=True)
        s.check("its page names what it was joined from",
                "Joined here from" in page and f"/admin/receipts/{first}\"" in page
                and f"/admin/receipts/{second}\"" in page, detail=page[:0])
        page = oc.get(f"/admin/receipts/{first}").get_data(as_text=True)
        s.check("and each piece's page what it went into",
                f"Part of <a href=\"/admin/receipts/{joined}\">receipt #{joined}</a>" in page)

    s.section("Three photographs: joined, then joined again")
    with Everything(pennylane=False, onedrive=False) as ev:
        def by_pages(image_bytes, media_type):
            n = m.receipt_pdf_page_count(image_bytes)
            if n == 2:
                return doc("Zzleclerc", day(2), None, cut="bottom")
            return doc("Zzleclerc", day(2), 112.30)
        ev.closer = by_pages
        p1 = shot(ev, listing(doc("Zzleclerc", day(2), None, cut="bottom")), 20)
        p2 = shot(ev, listing(doc(None, None, None, cut="both")), 21)
        j1 = snap(p1)["joined_into"]
        s.check("the top and the middle join at once, and wait as one for the foot",
                j1 and snap(p2)["joined_into"] == j1 and snap(j1)["cut_off"] == "bottom"
                and next_step(j1) is None, detail=str(j1 and dict(snap(j1))))
        p3 = shot(ev, listing(doc(None, None, 112.30, cut="top")), 22)
        j2 = snap(j1)["joined_into"]
        s.check("the foot joins what was joined: one receipt of three photographs",
                j2 and snap(p3)["joined_into"] == j2 and snap(j2)["photo_parts"] == 3
                and json.loads(snap(j2)["join_parts"]) == [p1, p2, p3]
                and snap(j2)["total"] == 112.30, detail=str(j2 and dict(snap(j2))))

    s.section("What is never joined")
    with Everything(pennylane=False, onedrive=False) as ev:
        ev.closer = whole("Zzbad", 1.00)
        a = shot(ev, listing(doc("Zzintermarche", day(2), None, cut="bottom")), 30)
        between = shot(ev, listing(doc("Zzaction", day(2), 2.09)), 31)
        b = shot(ev, listing(doc(None, None, 80.45, cut="top")), 32)
        s.check("not across another photograph taken in between",
                not snap(a)["joined_into"] and not snap(b)["joined_into"]
                and not snap(between)["joined_into"])

        # On a phone of its own, so the photograph before the second is the first.
        _r, slow = make_link(oc, TAG + " the iPad")
        c = shot(ev, listing(doc("Zzgrandfrais", day(2), None, cut="bottom")), 33, via=slow)
        backdate(c, 6)
        d = shot(ev, listing(doc(None, None, 94.44, cut="top")), 34, via=slow)
        conn = db()
        before_d = m.receipt_photo_beside(conn, snap(d), -1, gap=None)
        conn.close()
        s.check("not after more than five minutes between them",
                before_d is not None and before_d["id"] == c
                and not snap(c)["joined_into"] and not snap(d)["joined_into"],
                detail=str(before_d and before_d["id"]))

        e = shot(ev, listing(doc("Zznoz", day(2), None, cut="bottom")), 35)
        f2 = shot(ev, listing(doc("Zzsephora", day(2), 32.17, cut="top")), 36)
        s.check("not two shops", not snap(e)["joined_into"] and not snap(f2)["joined_into"])

        g = shot(ev, listing(doc("Zzshell", day(2), 60.00, cut="bottom")), 37)
        conn = db()
        conn.execute("UPDATE receipt_snaps SET pl_sent_at = ? WHERE id = ?",
                     (m.datetime.now(m.timezone.utc).isoformat(), g))
        conn.commit()
        conn.close()
        h2 = shot(ev, listing(doc(None, None, None, cut="top")), 38)
        s.check("not one already in Pennylane", not snap(h2)["joined_into"]
                and not snap(g)["joined_into"])

        lone = shot(ev, listing(doc("Zzbrico", day(2), 15.99, cut="bottom")), 39)
        waited = next_step(lone) is None and not snap(lone)["settled_at"]
        backdate(lone, 11)
        work()
        s.check("a piece nothing joins waits a few minutes, then goes on by itself",
                waited and snap(lone)["settled_at"] and not snap(lone)["set_aside_at"]
                and phone_says(lone)[0] == "done", detail=str(phone_says(lone)))

    # ------------------------------------------------------------------
    s.section("Joined by hand, when the house did not see it")
    with Everything(pennylane=False, onedrive=False) as ev:
        ev.closer = whole("Zzlacube", 55.00)
        top_id = shot(ev, listing(doc("Zzlacube", day(4), None)), 40)
        foot_id = shot(ev, listing(doc(None, day(4), 55.00)), 41)
        page = oc.get(f"/admin/receipts/{top_id}").get_data(as_text=True)
        s.check("the top's page offers to join it with the next photograph's receipt",
                f"/admin/receipts/{top_id}/join" in page
                and re.search(rf'name="with_id"[^>]*value="{foot_id}"', page),
                detail=re.search(r"rc-join.{0,300}", page, re.S).group(0)
                if "rc-join" in page else "no form")
        r = ec.post(f"/admin/receipts/{top_id}/join", data={"with_id": foot_id})
        s.check("a member of staff cannot", r.status_code == 403
                and not snap(top_id)["joined_into"], detail=str(r.status_code))
        r = oc.post(f"/admin/receipts/{top_id}/join", data={"with_id": top_id},
                   follow_redirects=True)
        s.check("joining one with itself is refused, in words",
                "That is this receipt" in " ".join(flashes(r))
                and not snap(top_id)["joined_into"], detail=str(flashes(r)))
        r = oc.post(f"/admin/receipts/{foot_id}/join", data={"with_id": top_id})
        new_id = snap(top_id)["joined_into"]
        s.check("the owner joins them, from either one, in the order they were taken",
                r.status_code == 302 and new_id and snap(foot_id)["joined_into"] == new_id
                and json.loads(snap(new_id)["join_parts"]) == [top_id, foot_id]
                and r.headers["Location"].endswith(f"/admin/receipts/{new_id}"),
                detail=f"{r.status_code} {r.headers.get('Location')} {new_id}")
        work()
        s.check("and it is read whole", snap(new_id)["total"] == 55.00
                and snap(new_id)["vendor"] == "Zzlacube")
        r = oc.post(f"/admin/receipts/{top_id}/join", data={"with_id": foot_id},
                   follow_redirects=True)
        s.check("a piece already joined is not joined twice",
                "already" in " ".join(flashes(r)), detail=str(flashes(r)))
        conn = db()
        conn.execute("UPDATE receipt_snaps SET pl_sent_at = ? WHERE id = ?",
                     (m.datetime.now(m.timezone.utc).isoformat(), new_id))
        conn.commit()
        conn.close()
        other = shot(ev, listing(doc("Zzlacube", day(4), 3.00)), 42)
        r = oc.post(f"/admin/receipts/{other}/join", data={"with_id": new_id},
                   follow_redirects=True)
        s.check("nor one in Pennylane", "in Pennylane already" in " ".join(flashes(r)) and not snap(other)["joined_into"], detail=str(flashes(r)))

    # ------------------------------------------------------------------
    s.section("A card slip photographed apart is the receipt's proof of payment")
    with Everything(pennylane=False, onedrive=False) as ev:
        paid = shot(ev, listing(doc("Zzfournilcabannais", day(5), 21.60, time="07:46",
                                    number="67359")), 50)
        slip = shot(ev, listing(doc("Zzfournil", day(5), 21.60, kind="card_slip",
                                    time="07:46")), 51)
        row = snap(slip)
        s.check("the receipt first, then the slip: the slip is kept with it, set aside",
                row["set_aside_at"] and row["slip_of"] == paid and row["duplicate_of"] == paid
                and not snap(paid)["set_aside_at"], detail=str(dict(row)))
        s.check("the phone says what became of it",
                phone_says(slip) == ("done", "Card slip: kept with its receipt ✓"),
                detail=str(phone_says(slip)))
        page = oc.get(f"/admin/receipts/{paid}").get_data(as_text=True)
        s.check("and the receipt's page names its card slip",
                f"Its card slip: <a href=\"/admin/receipts/{slip}\">#{slip}</a>" in page)

        slip2 = shot(ev, listing(doc("Zzconuca", day(5), 55.36, kind="card_slip",
                                     time="12:01")), 52)
        s.check("the slip first: it waits a few minutes for its receipt",
                not snap(slip2)["settled_at"] and not snap(slip2)["set_aside_at"]
                and next_step(slip2) is None, detail=str(dict(snap(slip2))))
        paid2 = shot(ev, listing(doc("Zzintermarche", day(5), 55.36, time="12:02")), 53)
        s.check("and the receipt, when it comes, takes the slip with it",
                snap(slip2)["slip_of"] == paid2 and snap(slip2)["set_aside_at"]
                and not snap(paid2)["set_aside_at"], detail=str(dict(snap(slip2))))

        slip3 = shot(ev, listing(doc("Zzcarrefour", day(6), 18.20, kind="card_slip",
                                     time="09:15")), 54)
        backdate(slip3, 11)
        work()
        went_on = bool(snap(slip3)["settled_at"]) and not snap(slip3)["set_aside_at"]
        paid3 = shot(ev, listing(doc("Zzcarrefour", day(6), 18.20, time="09:15")), 55)
        s.check("a slip that went on alone is still set aside when its receipt comes",
                went_on and snap(slip3)["slip_of"] == paid3, detail=str(dict(snap(slip3))))

        slip4 = shot(ev, listing(doc("Zzboulangerie", day(6), 4.20, kind="card_slip",
                                     time="08:05")), 56)
        backdate(slip4, 11)
        other4 = shot(ev, listing(doc("Zzboulangerie", day(6), 4.20, time="16:40")), 57)
        s.check("but not a slip printed hours from the receipt: another purchase",
                not snap(slip4)["slip_of"] and not snap(slip4)["set_aside_at"]
                and not snap(other4)["set_aside_at"], detail=str(dict(snap(slip4))))

    # ------------------------------------------------------------------
    s.section("One receipt photographed twice is one receipt")
    with Everything(pennylane=False, onedrive=False) as ev:
        once = shot(ev, listing(doc("Zzsuperu", day(7), 39.98, time="11:02")), 60)
        again = shot(ev, listing(doc("Zzsuperu", day(7), 39.98, time="11:02")), 61)
        s.check("the second photograph of it is set aside, saying which it copies",
                snap(again)["set_aside_at"] and snap(again)["duplicate_of"] == once
                and (snap(again)["set_aside_why"] or "").startswith("taken again")
                and not snap(once)["set_aside_at"], detail=str(dict(snap(again))))
        s.check("and the phone says it was taken again",
                phone_says(again) == ("done", "Taken again ✓"), detail=str(phone_says(again)))

        coffee1 = shot(ev, listing(doc("Zzcafe", day(7), 2.40, time="08:10")), 62)
        coffee2 = shot(ev, listing(doc("Zzcafe", day(7), 2.40, time="11:45")), 63)
        s.check("two purchases of the same total printed at different times stay two",
                not snap(coffee1)["set_aside_at"] and not snap(coffee2)["set_aside_at"])
        t1 = shot(ev, listing(doc("Zztabac", day(7), 12.00, number="A-1001")), 64)
        t2 = shot(ev, listing(doc("Zztabac", day(7), 12.00, number="A-1002")), 65)
        s.check("and so do two with different ticket numbers",
                not snap(t1)["set_aside_at"] and not snap(t2)["set_aside_at"])

        doubtful = shot(ev, listing(doc("Zzaldi", day(7), 12.56, time="17:20")), 66)
        conn = db()
        conn.execute("UPDATE receipt_snaps SET read_doubt = 'a digit was unclear', "
                     "settled_at = NULL WHERE id = ?", (doubtful,))
        conn.commit()
        conn.close()
        clear = shot(ev, listing(doc("Zzaldi", day(7), 12.56, time="17:20")), 67)
        s.check("a clear second photograph of one that did not add up is the one kept",
                snap(doubtful)["set_aside_at"] and snap(doubtful)["duplicate_of"] == clear
                and not snap(clear)["set_aside_at"],
                detail=str((dict(snap(doubtful)), dict(snap(clear)))))

    # ------------------------------------------------------------------
    s.section("The email to accounts")
    s.check("one bank line is one, not \"1 bank lines\"",
            m.receipt_choose_words(1).startswith("One bank line has exactly")
            and m.receipt_choose_words(3).startswith("3 bank lines have exactly")
            and "1 bank lines" not in m.receipt_choose_words(1))

    cleanup()
    return s


if __name__ == "__main__":
    print(run().report())
