# -*- coding: utf-8 -*-
"""Copies that count: a receipt's paper can go once the house keeps a copy of
it that French law accepts in its place (art. A102 B-2 LPF). WHAT IS WORTH
TESTING, and why:

  THE COPY IS THE PHOTOGRAPH ITSELF. Nothing done to the image -- not made
  smaller, not turned, not saved again. So a JPEG must sit in the PDF byte for
  byte, a phone's sideways photograph must be drawn upright by the page and
  never by touching a pixel, and anything else must be kept without loss. A
  copy that was quietly re-encoded would look exactly the same and would not
  be what the law asks for: only the bytes can tell.

  ONLY A WHOLE PHOTOGRAPH COUNTS. A phone that had to send a smaller copy
  says so, and that receipt's paper is kept. The same photograph sent whole
  later gives the receipt the copy it lacked.

  THE LOG CANNOT BE REWRITTEN. The database refuses a deletion or a change,
  every entry is sealed with the one before, and an entry altered behind the
  database's back is found by the next check -- which then says so on the
  owner's home until it is put right.

  NO PAPER GOES UNTIL A SPOT-CHECK PASSES. A few copies picked at random are
  compared with their paper; one that is not the same keeps every receipt the
  check covers, and the next check covers them again.

NOTHING HERE REACHES ANTHROPIC, PENNYLANE OR MICROSOFT. The harness blocks
them; the library is stood in where filing is the point.
"""
import csv
import hashlib
import io
import json
import os
import re
import secrets
import sqlite3
import zlib

from PIL import Image, ImageDraw, ImageOps

from _harness import Suite, clients, db, flashes, visible_text
import _harness
from test_receipts_from_a_phone import Everything, make_link, one, snap, work

m = _harness.m
TAG = "zzcopies"
MADE = []          # receipts made here without a link, removed at the end
SEED = [0]


def picture(size=(900, 1200), quality=90, orientation=None, mode="RGB"):
    """A real photograph of a receipt, different every time."""
    SEED[0] += 1
    img = Image.new(mode, size, (248, 246, 240) if mode == "RGB" else 245)
    d = ImageDraw.Draw(img)
    for i in range(10):
        d.text((30, 30 + i * 40), f"{TAG} {SEED[0]} line {i} {secrets.token_hex(3)}",
               fill=(0, 0, 0) if mode == "RGB" else 0)
    out = io.BytesIO()
    if orientation:
        exif = Image.Exif()
        exif[0x0112] = orientation
        img.save(out, "JPEG", quality=quality, exif=exif.tobytes())
    else:
        img.save(out, "JPEG", quality=quality)
    return out.getvalue()


def quadrants(orientation):
    """Four colours, one to a corner, stored with this EXIF orientation: every
    way of drawing it wrongly puts a colour in the wrong corner."""
    img = Image.new("RGB", (300, 200))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, 149, 99), fill=(220, 30, 30))       # red, top left
    d.rectangle((150, 0, 299, 99), fill=(30, 180, 30))     # green, top right
    d.rectangle((0, 100, 149, 199), fill=(30, 30, 220))    # blue, bottom left
    d.rectangle((150, 100, 299, 199), fill=(240, 220, 20))  # yellow, bottom right
    exif = Image.Exif()
    exif[0x0112] = orientation
    out = io.BytesIO()
    img.save(out, "JPEG", quality=95, exif=exif.tobytes())
    return out.getvalue()


def corners(img):
    img = img.convert("RGB")
    return [img.getpixel((int(img.width * fx), int(img.height * fy)))
            for fy in (0.25, 0.75) for fx in (0.25, 0.75)]


def near(a, b):
    return all(abs(x - y) < 60 for x, y in zip(a, b))


def padded(raw, extra):
    """A JPEG made bigger by comments a reader skips: a large photograph that
    costs nothing to draw, so the working copy of it stays small."""
    segs = []
    while extra > 0:
        n = min(65000, extra)
        extra -= n
        segs.append(b"\xff\xfe" + (n + 2).to_bytes(2, "big") + secrets.token_bytes(n))
    return raw[:2] + b"".join(segs) + raw[2:]


def copy_of(row):
    with open(os.path.join(m.UPLOAD_DIR, row["copy_filename"]), "rb") as fh:
        return fh.read()


def entries(snap_id, event=None):
    conn = db()
    rows = conn.execute("SELECT * FROM receipt_log WHERE snap_id = ?"
                        + (" AND event = ?" if event else "") + " ORDER BY id",
                        (snap_id, event) if event else (snap_id,)).fetchall()
    conn.close()
    return rows


def paper(snap_id):
    conn = db()
    row = conn.execute("SELECT * FROM receipt_snaps WHERE id = ?", (snap_id,)).fetchone()
    parent = (conn.execute("SELECT copy_problem, paper_differs FROM receipt_snaps WHERE id = ?",
                           (row["parent_id"],)).fetchone() if row["parent_id"] else None)
    state = m.receipt_paper_state(row, m.receipt_paper_passed(conn), parent=parent)
    conn.close()
    return state


def cleanup():
    conn = db()
    conn.execute("DELETE FROM receipt_snaps WHERE link_id IN (SELECT id FROM receipt_links "
                 "WHERE label LIKE ?)", (TAG + "%",))
    conn.execute("DELETE FROM receipt_snaps WHERE parent_id IN (%s) OR id IN (%s)"
                 % (",".join("?" * len(MADE)) or "NULL", ",".join("?" * len(MADE)) or "NULL"),
                 MADE + MADE)
    conn.execute("DELETE FROM receipt_snaps WHERE sha256 LIKE ?", (TAG + "%",))
    conn.execute("DELETE FROM receipt_links WHERE label LIKE ?", (TAG + "%",))
    conn.commit()
    conn.close()


def run():
    s = Suite("Copies of receipts that count in law")
    cleanup()
    try:
        _run(s)
    finally:
        cleanup()
    return s


def _run(s):
    oc, ec, owner, _emp = clients()
    anon = m.app.test_client()
    _r, token = make_link(oc, TAG + " Mum's phone")
    today = m.house_today()
    day = lambda n: (today - m.timedelta(days=n)).isoformat()   # noqa: E731

    def send(body, **form):
        return anon.post(f"/r/{token}/photo", content_type="multipart/form-data",
                         data={"photo": (io.BytesIO(body), "receipt.jpg"), **form})

    def send_parts(pieces, **form):
        return anon.post(f"/r/{token}/photo", content_type="multipart/form-data",
                         data={"part": [(io.BytesIO(b), f"part-{i}.jpg")
                                        for i, b in enumerate(pieces, 1)], **form})

    # ------------------------------------------------------------------
    s.section("The copy is the photograph itself")
    raw = picture()
    pdf = m.receipt_true_copy_pdf([raw], made_at="2026-12-12T10:00:00+00:00", title="t")
    s.check("a JPEG goes into its copy byte for byte, once",
            pdf.startswith(b"%PDF-") and pdf.count(raw) == 1)
    s.check("and the copy opens as a PDF of one page", m.receipt_pdf_page_count(pdf) == 1)
    img = m.receipt_pdf_page_image(pdf, 1)
    s.check("drawn at its own size, so the page is the photograph's own shape",
            abs(img.width / img.height - 900 / 1200) < 0.01, detail=str(img.size))
    s.check("the same photograph, moment and title always make the same copy",
            m.receipt_true_copy_pdf([raw], made_at="2026-12-12T10:00:00+00:00", title="t") == pdf)
    s.check("and the moment it was made is in it",
            m.receipt_true_copy_pdf([raw], made_at="2026-12-12T11:00:00+00:00", title="t") != pdf
            and b"D:20261212100000" in pdf)

    wrong = []
    for o in range(1, 9):
        q = quadrants(o)
        want = ImageOps.exif_transpose(Image.open(io.BytesIO(q)))
        copy = m.receipt_true_copy_pdf([q])
        got = m.receipt_pdf_page_image(copy, 1, max_side=600)
        if q not in copy or (got.width > got.height) != (want.width > want.height) or not all(
                near(a, b) for a, b in zip(corners(got), corners(want))):
            wrong.append((o, got.size, corners(got), corners(want)))
    s.check("all eight ways a phone stores a photograph come out upright, with every pixel "
            "as it was", not wrong, detail=str(wrong)[:400])

    noise = Image.frombytes("RGB", (64, 48), os.urandom(64 * 48 * 3))
    png = io.BytesIO()
    noise.save(png, "PNG")
    copy = m.receipt_true_copy_pdf([png.getvalue()])
    hit = re.search(rb"6 0 obj\n<< /Type /XObject /Subtype /Image /Width 64 /Height 48 "
                    rb"[^>]*/FlateDecode /Length (\d+) >>\nstream\n", copy)
    stream = copy[hit.end():hit.end() + int(hit.group(1))] if hit else b""
    s.check("anything that is not a JPEG is kept without loss, pixel for pixel",
            bool(hit) and zlib.decompress(stream) == noise.tobytes())

    tiff = io.BytesIO()
    Image.new("L", (200, 300), 250).save(tiff, "TIFF", save_all=True,
                                         append_images=[Image.new("L", (200, 300), 240)])
    s.check("a scanner's TIFF of two pages is a copy of two pages",
            m.receipt_pdf_page_count(m.receipt_true_copy_pdf([tiff.getvalue()])) == 2)
    a, b, c = picture((900, 1300)), picture((900, 1100)), picture((900, 600))
    copy = m.receipt_true_copy_pdf([a, b, c])
    s.check("a long receipt's parts are a page each, top first, each byte for byte",
            m.receipt_pdf_page_count(copy) == 3 and 0 < copy.index(a) < copy.index(b) < copy.index(c))
    a_pdf = b"%PDF-1.4\n" + secrets.token_bytes(64) + b"\n%%EOF\n"
    s.check("a PDF that came as a PDF is its own copy, untouched",
            m.receipt_true_copy_pdf([a_pdf]) == a_pdf)
    refused = []
    for bad in ([a, a_pdf], [b"not a photograph at all"]):
        try:
            m.receipt_true_copy_pdf(bad)
        except ValueError:
            refused.append(True)
    s.check("a PDF among a long receipt's photographs, or something that is not one, is refused",
            refused == [True, True])

    # ------------------------------------------------------------------
    s.section("Each receipt's copy, made as it arrives")
    with Everything(reading={"receipts": [
            one("Zzboulangerie", day(2), 4.20),
            one("Zzboucherie", day(2), 18.40,
                box={"left": 0.55, "top": 0.08, "right": 0.95, "bottom": 0.9})],
            "unreadable": False}, pennylane=False, onedrive=False):
        two = (send(picture((1400, 1000)), whole="1").get_json() or {}).get("id")
        for _n in range(3):
            work()
    conn = db()
    parent = conn.execute("SELECT * FROM receipt_snaps WHERE id = ?", (two,)).fetchone()
    kids = conn.execute("SELECT * FROM receipt_snaps WHERE parent_id = ? ORDER BY id",
                        (two,)).fetchall()
    conn.close()
    s.check("receipts cut out of one photograph share that photograph's copy",
            len(kids) == 2 and all(k["copy_sha256"] == parent["copy_sha256"]
                                   and k["copy_kind"] == "whole" for k in kids),
            detail=str([(k["copy_kind"], k["copy_sha256"]) for k in kids]))
    conn = db()
    listed = {r["id"]: r for r in m.receipt_paper_rows(conn)}
    conn.close()
    s.check("and the paper list has each of them, not the photograph they were cut from",
            two not in listed and all(k["id"] in listed for k in kids))

    raw = picture()
    r = send(raw, whole="1")
    sid = (r.get_json() or {}).get("id")
    row = snap(sid) if sid else None
    kept = copy_of(row) if row and row["copy_filename"] else b""
    s.check("a photograph the phone sent whole has a copy that counts",
            row is not None and row["copy_kind"] == "whole" and row["copy_made_at"],
            detail=str(r.get_json()))
    s.check("which holds the photograph exactly as it was sent",
            kept.count(raw) == 1 and hashlib.sha256(kept).hexdigest() == row["copy_sha256"])
    s.check("kept apart from the working copy the house reads it from",
            row is not None and row["copy_filename"] != row["filename"]
            and row["copy_filename"].endswith("_copy.pdf"))
    arrived = entries(sid, "arrived") if sid else []
    detail = json.loads(arrived[0]["detail"]) if arrived else {}
    s.check("and the log says when, with the copy's fingerprint, the photograph's, and whose "
            "phone it came from",
            len(arrived) == 1 and arrived[0]["file_sha256"] == row["copy_sha256"]
            and detail.get("sha256") == hashlib.sha256(raw).hexdigest()
            and detail.get("from") == TAG + " Mum's phone" and detail.get("copy_kind") == "whole",
            detail=str(detail)[:300])
    s.check("sealed into the log as soon as it is written",
            arrived and arrived[0]["entry_hash"] and arrived[0]["prev_hash"] is not None)
    s.check("its paper waits for a spot-check", paper(sid)[0] == "wait", detail=str(paper(sid)))

    big = picture((1400, 1800), quality=95)
    small_img = Image.open(io.BytesIO(big))
    small_img.thumbnail((700, 900))
    small = io.BytesIO()
    small_img.save(small, "JPEG", quality=80)
    r = send(small.getvalue(), original=hashlib.sha256(big).hexdigest())
    shrunk = (r.get_json() or {}).get("id")
    s.check("one the phone had to make smaller has a copy that does not count",
            shrunk and snap(shrunk)["copy_kind"] == "smaller")
    s.check("so its paper is kept, and the page says why",
            shrunk and paper(shrunk)[0] == "keep" and "smaller copy" in paper(shrunk)[1],
            detail=str(shrunk and paper(shrunk)))
    r = send(big, whole="1")
    got = r.get_json() or {}
    row = snap(shrunk) if shrunk else None
    s.check("the photograph itself, sent whole afterwards, is the same receipt",
            got.get("id") == shrunk and got.get("already_had_it"), detail=str(got))
    s.check("and gives it the copy that counts, written in the log",
            row is not None and row["copy_kind"] == "whole" and copy_of(row).count(big) == 1
            and len(entries(shrunk, "copy")) == 1 and paper(shrunk)[0] == "wait")

    up = picture()
    r = oc.post("/admin/receipts/upload", content_type="multipart/form-data",
                data={"photos": [(io.BytesIO(up), "dropped.jpg")]})
    conn = db()
    dropped = conn.execute("SELECT * FROM receipt_snaps WHERE sha256 = ?",
                           (hashlib.sha256(up).hexdigest(),)).fetchone()
    conn.close()
    if dropped:
        MADE.append(dropped["id"])
    s.check("a photograph dropped on the receipts page is a copy that counts",
            dropped is not None and dropped["copy_kind"] == "whole"
            and copy_of(dropped).count(up) == 1, detail=str(r.status_code))

    page = Image.new("RGB", (1240, 1754), (255, 255, 255))
    ImageDraw.Draw(page).text((80, 80), f"{TAG} invoice {secrets.token_hex(4)}", fill=(0, 0, 0))
    out = io.BytesIO()
    page.save(out, "PDF", resolution=150)
    invoice = out.getvalue()
    with m.app.test_request_context("/"):
        mailed, _had = m.receive_receipt_photo(invoice, source="mail", mail_box="accounts",
                                               mail_id="zz-" + secrets.token_hex(6))
    MADE.append(mailed)
    row = snap(mailed)
    s.check("an invoice that came by email is kept exactly as it came",
            row["copy_kind"] == "email" and copy_of(row) == invoice)
    s.check("and has no paper to keep or throw away", paper(mailed)[0] == "none")

    conn = db()
    old_piece = conn.execute("INSERT INTO receipt_snaps (filename, sha256, received_at, source) "
                             "VALUES ('zzpiece.jpg', ?, '2026-11-02T10:00:00+00:00', 'phone')",
                             (TAG + secrets.token_hex(6),)).lastrowid
    conn.commit()
    conn.close()
    MADE.append(old_piece)
    pieces = [picture((900, 1300)), picture((900, 1100)), picture((900, 600))]
    r = send_parts(pieces, whole="1")
    long_id = (r.get_json() or {}).get("id")
    row = snap(long_id) if long_id else None
    kept = copy_of(row) if row and row["copy_filename"] else b""
    s.check("a long receipt's parts, sent whole, are one copy of a page each, top first",
            row is not None and row["copy_kind"] == "whole" and row["photo_parts"] == 3
            and m.receipt_pdf_page_count(kept) == 3
            and 0 < kept.index(pieces[0]) < kept.index(pieces[1]) < kept.index(pieces[2]),
            detail=str(r.get_json()))
    detail = json.loads(entries(long_id, "arrived")[0]["detail"]) if long_id else {}
    s.check("and the log keeps each part's fingerprint",
            detail.get("parts") == 3 and detail.get("parts_sha256")
            == [hashlib.sha256(p).hexdigest() for p in pieces], detail=str(detail)[:300])
    # A long receipt taken as separate photographs and joined afterwards: its
    # copy is made from the pieces' own photographs, read back out of their
    # copies untouched -- a sideways one and a PNG among them.
    sideways = picture((900, 1300), orientation=6)
    flat = io.BytesIO()
    Image.frombytes("RGB", (80, 60), os.urandom(80 * 60 * 3)).save(flat, "PNG")
    tops = [(send(sideways, whole="1").get_json() or {}).get("id"),
            (send(flat.getvalue(), whole="1").get_json() or {}).get("id")]
    conn = db()
    cur = conn.execute("INSERT INTO receipt_snaps (filename, sha256, received_at, source) "
                       "VALUES ('zzjoined.pdf', ?, ?, 'phone')",
                       (TAG + secrets.token_hex(6), m.datetime.now(m.timezone.utc).isoformat()))
    joined = cur.lastrowid
    conn.commit()
    conn.close()
    MADE.append(joined)
    m.receipt_keep_joined_copy(joined, tops)
    row = snap(joined)
    kept = copy_of(row) if row["copy_filename"] else b""
    first = m.receipt_pdf_page_image(kept, 1) if kept else None
    s.check("a receipt joined from separate photographs gets a copy of them that counts, "
            "the first byte for byte",
            row["copy_kind"] == "whole" and kept.count(sideways) == 1
            and m.receipt_pdf_page_count(kept) == 2, detail=str(row["copy_kind"]))
    s.check("still drawn upright, and the other's pixels exactly as they were",
            first is not None and first.height < first.width
            and m.receipt_copy_photographs(row)[0] == sideways
            and Image.open(io.BytesIO(m.receipt_copy_photographs(row)[1])).tobytes()
            == Image.open(flat).convert("RGB").tobytes())
    still_small = (send(picture()).get_json() or {}).get("id")
    m.receipt_keep_joined_copy(joined, [tops[0], still_small])
    s.check("joined with a piece the phone made smaller, it does not count",
            snap(joined)["copy_kind"] == "smaller")
    s.check("and joined with one from before copies that count, it has none",
            m.receipt_keep_joined_copy(joined, [tops[0], old_piece]) is None)
    # The house's own join of two pieces (receipt_join_pieces, 15 Dec 2026),
    # by itself or by the owner's hand, gives the joined receipt its copy the
    # same way: from the pieces' photographs as taken, not the working ones.
    top_half, foot = picture((900, 1300)), picture((900, 700))
    halves = [snap((send(p, whole="1").get_json() or {}).get("id")) for p in (top_half, foot)]
    by_house = m.receipt_join_pieces(halves[0], halves[1])
    MADE.append(by_house)
    row = snap(by_house)
    kept = copy_of(row) if row["copy_filename"] else b""
    s.check("one joined by the house gets a copy that counts, of its pieces' photographs "
            "byte for byte, top first",
            row["copy_kind"] == "whole" and m.receipt_pdf_page_count(kept) == 2
            and 0 < kept.find(top_half) < kept.find(foot), detail=str(row["copy_kind"]))
    told = entries(by_house, "arrived")
    s.check("and the log says what it was joined from",
            told and json.loads(told[0]["detail"]).get("joined_from")
            == [h["id"] for h in halves], detail=str(told[:1])[:300])
    r = send_parts([picture(), picture()])
    s.check("parts the phone made smaller do not count",
            (r.get_json() or {}).get("id") and snap(r.get_json()["id"])["copy_kind"] == "smaller")

    heavy = [padded(picture((600, 800)), 3_000_000) for _n in range(6)]
    r = send_parts(heavy, whole="1")
    heavy_id = (r.get_json() or {}).get("id")
    s.check("six whole photographs of one long receipt, eighteen megabytes together, are taken",
            r.status_code == 200 and heavy_id and sum(map(len, heavy)) > 15 * 1024 * 1024
            and m.receipt_pdf_page_count(copy_of(snap(heavy_id))) == 6,
            detail=f"{r.status_code} {sum(map(len, heavy))}")

    # ------------------------------------------------------------------
    s.section("The receipts log cannot be rewritten")
    m.seal_receipt_log()
    conn = db()
    chain = m.verify_receipt_log(conn)
    first = entries(sid, "arrived")[0]
    s.check("every entry is sealed, each from the one before, and they all add up",
            chain["broken_at"] is None and chain["sealed"] == chain["entries"] > 0,
            detail=str(chain))
    for sql, words in (("DELETE FROM receipt_log WHERE id = ?", "deleted"),
                       ("UPDATE receipt_log SET detail = '{}' WHERE id = ?", "changed")):
        try:
            conn.execute(sql, (first["id"],))
            conn.commit()
            refused = False
        except sqlite3.DatabaseError as e:
            conn.rollback()
            refused = "receipts log" in str(e)
        s.check(f"the database refuses to let an entry be {words}", refused)
    m.receipt_log(conn, "check", detail={"zz": TAG})
    conn.commit()
    fresh = conn.execute("SELECT id FROM receipt_log ORDER BY id DESC LIMIT 1").fetchone()["id"]
    try:
        conn.execute("UPDATE receipt_log SET detail = '{}' WHERE id = ?", (fresh,))
        conn.commit()
        refused = False
    except sqlite3.DatabaseError:
        conn.rollback()
        refused = True
    s.check("even one not yet sealed: only its seal can be written, once", refused)
    conn.close()
    s.check("and sealing it does", m.seal_receipt_log() >= 1)

    conn = db()
    keep_sql = conn.execute("SELECT sql FROM sqlite_master WHERE name = 'receipt_log_sealed_once'"
                            ).fetchone()["sql"]
    try:
        conn.execute("DROP TRIGGER receipt_log_sealed_once")
        conn.execute("UPDATE receipt_log SET detail = ? WHERE id = ?",
                     ('{"source": "altered"}', first["id"]))
        conn.commit()
        chain = m.verify_receipt_log(conn)
        s.check("an entry altered behind the database's back is found, at that entry",
                chain["broken_at"] == first["id"] and "not what was sealed" in chain["why"],
                detail=str(chain))
        with m.app.test_request_context("/"):
            m.run_receipt_copies_job(conn)
        problems = m.receipt_copy_problems(conn)
        s.check("and the hourly check says so",
                any(f"stops adding up at entry {first['id']}" in p for p in problems),
                detail=str(problems))
        with m.app.test_request_context("/"):
            warned = [w for w in m.owner_home_warnings(conn, m.house_today())
                      if w["title"] == "A receipt's copy fails its check"]
        s.check("on the owner's home page", warned, detail=str(problems))
    finally:
        conn.execute("UPDATE receipt_log SET detail = ? WHERE id = ?",
                     (first["detail"], first["id"]))
        conn.execute(keep_sql)
        conn.commit()
    with m.app.test_request_context("/"):
        m.run_receipt_copies_job(conn)
    problems = m.receipt_copy_problems(conn)
    s.check("put back, the next check finds the log whole and says nothing",
            m.verify_receipt_log(conn)["broken_at"] is None
            and not any("adding up" in p for p in problems), detail=str(problems))

    before = len(entries(sid, "changed"))
    conn.execute("UPDATE receipt_snaps SET vendor = 'Zzchanged' WHERE id = ?", (sid,))
    conn.commit()
    changed = entries(sid, "changed")
    s.check("a change to what a receipt says is written in the log by the database itself",
            len(changed) == before + 1
            and json.loads(changed[-1]["detail"]) == {"vendor": [None, "Zzchanged"]},
            detail=str([c["detail"] for c in changed]))
    conn.execute("UPDATE receipt_snaps SET phone_check = '{}' WHERE id = ?", (sid,))
    conn.commit()
    s.check("and the house's own working notes are not",
            len(entries(sid, "changed")) == before + 1)
    conn.close()
    m.seal_receipt_log()
    page = oc.get(f"/admin/receipts/{sid}").get_data(as_text=True)
    want = {"card": "Its copy, and its paper" in page, "fingerprint": snap(sid)["copy_sha256"] in page,
            "link": f"/admin/receipts/{sid}/copy" in page, "arrived": "Arrived, and its copy made" in page,
            "change": "shop: nothing → Zzchanged" in visible_text(page)}
    s.check("the receipt's page has its copy, its fingerprint, and its history",
            all(want.values()), detail=str(want))

    # ------------------------------------------------------------------
    s.section("Every copy checked again, and filed to last")
    conn = db()
    with m.app.test_request_context("/"):
        said = m.run_receipt_copies_job(conn)
    check = json.loads(m.receipt_setting(conn, "receipts_log_check") or "{}")
    s.check("the hourly check takes each copy's fingerprint again and works the log through",
            "copies checked" in said and check.get("broken_at") is None and check.get("entries"),
            detail=said)
    s.check("and the day's check is itself written in the log",
            conn.execute("SELECT COUNT(*) FROM receipt_log WHERE event = 'check' AND at > ?",
                         ((m.datetime.now(m.timezone.utc) - m.timedelta(hours=1)).isoformat(),)
                         ).fetchone()[0] >= 1)

    row = snap(sid)
    path = os.path.join(m.UPLOAD_DIR, row["copy_filename"])
    with open(path, "rb") as fh:
        good = fh.read()
    title = "A receipt's copy fails its check"

    def open_tasks():
        return conn.execute("SELECT * FROM tasks WHERE origin = ? AND title = ? AND status != 'done'",
                            (m.WATCH_TASK_ORIGIN, title)).fetchall()

    try:
        with open(path, "ab") as fh:
            fh.write(b"% one byte more\n")
        m.check_receipt_copies(conn, everything=True)
        row = snap(sid)
        s.check("a copy changed on the disk fails its check",
                row["copy_problem"] == "its copy is no longer the file that was made",
                detail=str(row["copy_problem"]))
        s.check("which goes in the log", entries(sid, "copy_problem"))
        s.check("and keeps the paper", paper(sid)[0] == "keep" and "failed a check" in paper(sid)[1])
        with m.app.test_request_context("/"):
            warned = [w for w in m.owner_home_warnings(conn, m.house_today()) if w["title"] == title]
            m.generate_watch_tasks(conn)
        s.check("the owner's home says so, and it becomes a task",
                warned and len(open_tasks()) == 1 and f"Receipt {sid}" in (open_tasks()[0]["notes"]
                                                                           or ""),
                detail=str([dict(t) for t in open_tasks()])[:300])
        listed = oc.get("/admin/receipts/paper").get_data(as_text=True)
        s.check("and the Paper receipts page puts it first",
                "Not all is well" in listed and f"Receipt {sid}" in listed)
        with Everything(pennylane=False, onedrive=True) as ev:
            filed, _refused = m.archive_receipt_copies()
            named = [p for p in ev.od.put if f"Receipt {sid} photographed" in p]
            other = [p for p in ev.od.put if f"Receipt {long_id} photographed" in p]
            deleted = list(ev.od.deleted)
        s.check("a copy that fails its check is never filed as though it were the copy",
                not named and snap(sid)["copy_archived_at"] is None, detail=str(named))
        when = m.parse_datetime_iso(snap(long_id)["copy_made_at"]).astimezone(m.LOCAL_TZ)
        want = (f"{m.RECEIPT_COPY_FOLDER}/{when.year}/{when.month:02d} "
                f"{m.RECEIPT_MONTHS[when.month - 1]}/Receipt {long_id} photographed "
                f"{when.strftime('%Y-%m-%d %H.%M')}.pdf")
        s.check("a good one is filed in the library by the month it was photographed",
                filed >= 1 and any(p.endswith(want) for p in other)
                and snap(long_id)["copy_archived_at"] and entries(long_id, "archived"),
                detail=f"{other} {want}")
        s.check("and nothing is ever taken out of the library", deleted == [])
    finally:
        with open(path, "wb") as fh:
            fh.write(good)
    m.check_receipt_copies(conn, everything=True)
    with m.app.test_request_context("/"):
        warned = [w for w in m.owner_home_warnings(conn, m.house_today()) if w["title"] == title]
        m.generate_watch_tasks(conn)
    s.check("put right, it passes again and says so in the log",
            snap(sid)["copy_problem"] is None and entries(sid, "copy_fine"))
    s.check("and the warning and the task close themselves", not warned and not open_tasks(),
            detail=str(m.receipt_copy_problems(conn)))
    os.replace(path, path + ".away")
    try:
        m.check_receipt_copies(conn, everything=True)
        s.check("a copy gone from the server fails its check",
                snap(sid)["copy_problem"] == "its copy is missing from the server")
    finally:
        os.replace(path + ".away", path)
    m.check_receipt_copies(conn, everything=True)
    conn.close()

    # ------------------------------------------------------------------
    s.section("No paper goes until a spot-check passes")
    mine = []
    for _n in range(7):
        got = send(picture(), whole="1").get_json() or {}
        mine.append(got.get("id"))
    conn = db()
    since = m.receipt_paper_since(conn)
    waiting = {r["id"] for r in m.receipt_paper_candidates(
        conn, since, m.datetime.now(m.timezone.utc).isoformat())}
    conn.close()
    s.check("seven new receipts wait for a spot-check",
            set(mine) <= waiting and all(paper(i)[0] == "wait" for i in mine))
    r = ec.post("/admin/receipts/paper/check")
    s.check("a member of staff cannot start one", r.status_code == 403, detail=str(r.status_code))
    oc.post("/admin/receipts/paper/check")
    conn = db()
    check = m.receipt_paper_open_check(conn)
    picked = [r["snap_id"] for r in conn.execute(
        "SELECT snap_id FROM receipt_paper_check_items WHERE check_id = ?", (check["id"],))] \
        if check else []
    conn.close()
    s.check("it covers every one waiting, and picks five of them at random",
            check and check["covers"] == len(waiting) and check["since"] == since
            and len(picked) == min(m.RECEIPT_PAPER_SAMPLE, len(waiting))
            and set(picked) <= waiting, detail=str(check and dict(check)))
    listed = oc.get("/admin/receipts/paper").get_data(as_text=True)
    s.check("the page shows each one picked, with its copy, to find in the pile",
            all(f"/admin/receipts/{i}/copy" in listed for i in picked)
            and all(f"/admin/receipts/paper/check/{check['id']}/{i}" in listed for i in picked))
    r = oc.post(f"/admin/receipts/paper/check/{check['id']}/{mailed}",
                data={"verdict": "same"}, follow_redirects=True)
    s.check("a receipt the check did not pick cannot be marked",
            any("not one this spot-check picked" in f for f in flashes(r)), detail=str(flashes(r)))
    for i in picked:
        r = oc.post(f"/admin/receipts/paper/check/{check['id']}/{i}",
                    data={"verdict": "same"}, follow_redirects=True)
    s.check("all the same as their paper: the check passes",
            any("Spot-check passed" in f for f in flashes(r)), detail=str(flashes(r)))
    s.check("and the paper of every receipt it covered can go, not only those picked",
            all(paper(i)[0] == "can_go" for i in mine), detail=str([paper(i) for i in mine]))
    r = oc.post(f"/admin/receipts/paper/check/{check['id']}/{picked[0]}",
                data={"verdict": "differs"}, follow_redirects=True)
    s.check("a finished check cannot be changed",
            any("already finished" in f for f in flashes(r)) and paper(picked[0])[0] == "can_go")
    s.check("started again at once, there is nothing new to check",
            m.start_receipt_paper_check(owner["id"]) == (
                None, "Nothing new to check: every copy that counts is already covered by a "
                      "spot-check."))
    listed = visible_text(oc.get("/admin/receipts/paper").get_data(as_text=True))
    s.check("the page lists the check, and which paper can go",
            "Passed: the paper can go" in listed and "The paper can go" in listed)

    more = [(send(picture(), whole="1").get_json() or {}).get("id") for _n in range(3)]
    conn = db()
    since = m.receipt_paper_since(conn)
    conn.close()
    oc.post("/admin/receipts/paper/check")
    conn = db()
    second = m.receipt_paper_open_check(conn)
    picked = [r["snap_id"] for r in conn.execute(
        "SELECT snap_id FROM receipt_paper_check_items WHERE check_id = ? ORDER BY snap_id",
        (second["id"],))]
    conn.close()
    s.check("the next covers only what came after the last that passed",
            second["since"] == since and set(more) <= set(picked) and second["covers"] == 3,
            detail=str(dict(second)))
    bad = picked[0]
    oc.post(f"/admin/receipts/paper/check/{second['id']}/{bad}",
            data={"verdict": "differs", "note": "the total is cut off"})
    for i in picked[1:]:
        r = oc.post(f"/admin/receipts/paper/check/{second['id']}/{i}",
                    data={"verdict": "same"}, follow_redirects=True)
    s.check("one not the same as its paper fails the whole check",
            any("Spot-check failed" in f for f in flashes(r)), detail=str(flashes(r)))
    s.check("and none of the paper it covers can go",
            paper(bad)[0] == "keep" and "the total is cut off" in paper(bad)[1]
            and all(paper(i)[0] == "wait" for i in picked[1:]),
            detail=str([paper(i) for i in picked]))
    oc.post("/admin/receipts/paper/check")
    conn = db()
    third = m.receipt_paper_open_check(conn)
    conn.close()
    s.check("the next check covers the same receipts again, less the one that differed",
            third and third["since"] == since and third["covers"] == 2,
            detail=str(third and dict(third)))
    conn = db()
    for i in conn.execute("SELECT snap_id FROM receipt_paper_check_items WHERE check_id = ?",
                          (third["id"],)).fetchall():
        m.mark_receipt_paper_check(third["id"], i["snap_id"], "same", None, owner["id"])
    conn.close()
    s.check("which passing, lets theirs go and still keeps the one that differed",
            all(paper(i)[0] == "can_go" for i in picked[1:]) and paper(bad)[0] == "keep")
    spot = [e["event"] for e in entries(bad)]
    s.check("and every step of it is in the log", "spot_item" in spot,
            detail=str(spot))

    # ------------------------------------------------------------------
    s.section("The pages")
    row = snap(long_id)
    r = oc.get(f"/admin/receipts/{long_id}/copy")
    s.check("the owner opens a receipt's copy exactly as it was made",
            r.status_code == 200 and r.mimetype == "application/pdf" and r.data == copy_of(row))
    r = oc.get(f"/admin/receipts/{long_id}/copy?preview=1&page=2")
    s.check("or a page of it as a picture, for the spot-check",
            r.status_code == 200 and r.mimetype == "image/jpeg"
            and Image.open(io.BytesIO(r.data)).size[0] > 0)
    s.check("and a member of staff cannot", ec.get(f"/admin/receipts/{long_id}/copy").status_code == 403)
    conn = db()
    cur = conn.execute("INSERT INTO receipt_snaps (filename, sha256, received_at, source) "
                       "VALUES ('zzold.jpg', ?, '2026-11-02T10:00:00+00:00', 'phone')",
                       (TAG + secrets.token_hex(6),))
    old = cur.lastrowid
    conn.commit()
    conn.close()
    MADE.append(old)
    s.check("a receipt photographed before copies that count has none to open",
            oc.get(f"/admin/receipts/{old}/copy").status_code == 404)
    s.check("and its paper is kept", paper(old)[0] == "keep" and "before copies that count"
            in paper(old)[1], detail=str(paper(old)))

    r = oc.get("/admin/receipts/paper")
    words = visible_text(r.get_data(as_text=True))
    s.check("the Paper receipts page opens, with the procedure written down",
            r.status_code == 200 and "article A102 B-2" in words and "Ask your accountant" in words
            and "L123-22" in words, detail=str(r.status_code))
    s.check("which a member of staff cannot open", ec.get("/admin/receipts/paper").status_code == 403)
    found = oc.get("/admin/receipts/paper?q=Zzchanged").get_data(as_text=True)
    found = found[found.find('id="list"'):]
    s.check("and its list finds a receipt by its shop",
            f'href="/admin/receipts/{sid}"' in found
            and f'href="/admin/receipts/{long_id}"' not in found,
            detail=re.sub(r"\s+", " ", visible_text(found))[:600])
    s.check("the receipts page leads to it",
            "/admin/receipts/paper" in oc.get("/admin/receipts").get_data(as_text=True))

    r = oc.post("/admin/receipts/paper/verify", follow_redirects=True)
    conn = db()
    last = conn.execute("SELECT * FROM receipt_log WHERE event = 'check' ORDER BY id DESC LIMIT 1"
                        ).fetchone()
    conn.close()
    s.check("'Check every copy now' checks them all, and the log says who asked",
            any("copies checked" in f and "add up" in f for f in flashes(r))
            and last["by_user_id"] == owner["id"], detail=str(flashes(r)))

    r = oc.get("/admin/receipts/paper/log.csv")
    rows = list(csv.DictReader(io.StringIO(r.get_data(as_text=True))))
    prev, wrong = "", []
    for row in rows:
        body = json.dumps([prev, int(row["entry"]), row["at_utc"],
                           int(row["receipt"]) if row["receipt"] else None, row["event"],
                           row["detail"] or None, row["file_sha256"] or None,
                           int(row["by_user_id"]) if row["by_user_id"] else None],
                          separators=(",", ":"), ensure_ascii=False)
        seal = hashlib.sha256(body.encode("utf-8")).hexdigest()
        if row["prev_hash"] != prev or seal != row["entry_hash"]:
            wrong.append(row["entry"])
        prev = row["entry_hash"]
    conn = db()
    count = conn.execute("SELECT COUNT(*) FROM receipt_log").fetchone()[0]
    conn.close()
    s.check("the log downloads whole, and anyone can work every seal out again from it, "
            "by the rule the page gives",
            r.status_code == 200 and r.mimetype == "text/csv" and len(rows) == count
            and not wrong, detail=f"{len(rows)} of {count}, wrong at {wrong[:5]}")
    s.check("a member of staff cannot download it",
            ec.get("/admin/receipts/paper/log.csv").status_code == 403)

    job = [j for j in m.AUTOMATION_JOBS if j[0] == "receipt_copies"]
    switch = [a for a in m.AUTOMATION_SWITCHES if a["job"] == "receipt_copies"]
    s.check("the hourly check is a job of its own, on by default, with its own switch",
            len(job) == 1 and job[0][3] == 3600 and job[0][4] is m.run_receipt_copies_job
            and m.AUTOMATION_SETTING_DEFAULTS.get("automation_receipt_copies_enabled") == "1"
            and len(switch) == 1, detail=str(job))


if __name__ == "__main__":
    print(run().report())
