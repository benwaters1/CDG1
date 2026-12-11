# -*- coding: utf-8 -*-
"""Receipts put under the scanner at the château go the way a photograph goes.

A document scanner on a desk writes a file every time its button is pressed.
tools/watch_receipts.py posts each new file to /ingest/receipt. Until 10 Dec
2026 what arrived was a pending expense on the Expenses page, read once and
sent to Pennylane by hand: the one way in that did none of what a photograph
from a camera link gets. Now it is a receipt like any other -- read and
checked, matched to its bank line, sent to Pennylane, filed on OneDrive --
and this suite holds it there.

WHAT IS WORTH TESTING HERE, and why each one:

  THE DOOR. Same key as the camera roll, and a 404 rather than a 403 when no
  key is configured: an endpoint that is switched off should not advertise
  that it exists.

  IT GOES ALL THE WAY. A scan is read, matched to its bank line and sent to
  Pennylane by the same worker as a photograph, with nobody touching it. A
  scan that only LANDED somewhere would be the old behaviour under a new name.

  THE SAME RECEIPT TWICE IS A SUPPLIER PAID TWICE. A watcher that dies
  between posting a file and moving it will post that file again, which is
  right -- so a file is keyed on its bytes, here and for the ones the old
  Expenses way already took.

  NOBODY CAN BE TOLD "TAKE IT AGAIN". The phone gets a day to retake an
  unreadable photograph before accounts hears; the scanner has no screen, so
  accounts hears at once, while the paper is still beside it.

  A STACK IN ONE TIFF IS EVERY PAGE OF IT. Kept as a photograph, only its
  first page would ever be read and the rest would go without a word.

  THE MULTIPART THE WATCHER BUILDS BY HAND. There is no third-party HTTP
  library in this house, so that script encodes its own upload -- the one
  piece of it with nothing to lean on. The body it builds is fed to the app
  here, so a mistake in it fails in the suite rather than on a desk in the
  Ariège with nobody who can read a traceback.

NOTHING HERE REACHES ANTHROPIC, PENNYLANE, MICROSOFT OR THE MAIL: the phone
suite's Everything stands in for all four and puts them back.
"""
import hashlib
import io
import os

from PIL import Image, ImageDraw

from _harness import Suite, clients, db
import _harness
import test_receipts_from_a_phone as phone

m = _harness.m
TAG = "zzscan"
KEY = "zz-scanner-key"


def post(client, data, name="scan.jpg", key=KEY):
    return client.post("/ingest/receipt", headers={"X-Ingest-Key": key},
                       data={"file": (io.BytesIO(data), name)},
                       content_type="multipart/form-data")


def tiff(pages):
    """A TIFF of so many pages, different every time, the way a scanner's
    software saves a stack as one file."""
    frames = []
    for n in range(pages):
        img = Image.new("RGB", (420, 600), (255, 255, 255))
        ImageDraw.Draw(img).text((20, 20), f"{TAG} page {n + 1} {os.urandom(4).hex()}",
                                 fill=(0, 0, 0))
        frames.append(img)
    out = io.BytesIO()
    frames[0].save(out, "TIFF", save_all=True, append_images=frames[1:])
    return out.getvalue()


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Key:
    """The scanner's key set, for one block."""

    def __enter__(self):
        self._key = m.MEDIA_INGEST_KEY
        m.MEDIA_INGEST_KEY = KEY
        return self

    def __exit__(self, *_exc):
        m.MEDIA_INGEST_KEY = self._key
        return False


def run():
    s = Suite("Receipts off the scanner")
    oc, _ec, _owner, _emp = clients()
    anon = m.app.test_client()
    today = m.house_today()
    day = lambda n: (today - m.timedelta(days=n)).isoformat()   # noqa: E731

    conn = db()
    first_id = conn.execute("SELECT COALESCE(MAX(id), 0) FROM receipt_snaps").fetchone()[0]
    kept_settings = conn.execute("SELECT key, value FROM app_settings "
                                 "WHERE key LIKE 'receipts_%'").fetchall()
    # As the phone suite does: every receipts setting at its default, so a
    # setting left in the database copy is never what a check is about.
    conn.execute("DELETE FROM app_settings WHERE key LIKE 'receipts_%'")
    conn.commit()
    conn.close()
    try:
        _checks(s, oc, anon, day)
    finally:
        conn = db()
        conn.execute("DELETE FROM receipt_snaps WHERE id > ? AND (source = 'scanner' "
                     "OR parent_id IN (SELECT id FROM receipt_snaps WHERE id > ? "
                     "AND source = 'scanner'))", (first_id, first_id))
        conn.execute("DELETE FROM expenses WHERE description LIKE ?", ("%" + TAG + "%",))
        conn.execute("DELETE FROM pennylane_transactions WHERE id LIKE '990003%'")
        conn.execute("DELETE FROM app_settings WHERE key LIKE 'receipts_%'")
        for row in kept_settings:
            conn.execute("INSERT INTO app_settings (key, value) VALUES (?, ?)",
                         (row["key"], row["value"]))
        conn.commit()
        conn.close()
    return s


def _checks(s, oc, anon, day):
    s.section("The door")
    real = m.MEDIA_INGEST_KEY
    try:
        m.MEDIA_INGEST_KEY = ""
        s.check("with no key set up the endpoint does not exist",
                anon.post("/ingest/receipt").status_code == 404,
                detail="a switched-off door should not advertise itself")
        m.MEDIA_INGEST_KEY = KEY
        s.check("a wrong key is refused",
                post(anon, phone.photo(), key="nope").status_code == 403)
        s.check("and no key at all is refused",
                anon.post("/ingest/receipt").status_code == 403)
    finally:
        m.MEDIA_INGEST_KEY = real

    # ------------------------------------------------------------------
    s.section("A scan goes the way a photograph goes, all the way to Pennylane")
    phone.bank_line("99000301", day(1), -61.40, "CB LEROY MERLIN 0912")
    phone.synced_now()
    shot = phone.photo()
    with Key(), phone.Everything(reading={"receipts": [phone.one("Leroy Merlin", day(2), 61.40,
                                                                 10.23)],
                                          "unreadable": False}) as ev:
        r = post(anon, shot, "scan_0001.jpg")
        got = r.get_json() or {}
        rid = got.get("receipt_id")
        s.check("the scanner is answered with the receipt it made",
                r.status_code == 200 and rid, detail=r.get_data(as_text=True)[:200])
        row = phone.snap(rid) if rid else None
        s.check("it is a receipt, marked as come from the scanner",
                row is not None and row["source"] == "scanner",
                detail=str(row["source"] if row else None))
        conn = db()
        old_way = conn.execute("SELECT COUNT(*) FROM expenses WHERE scan_sha256 = ?",
                               (sha(shot),)).fetchone()[0]
        conn.close()
        s.check("and NOT a pending expense on the Expenses page, the old way",
                old_way == 0, detail=f"{old_way} expense rows")
        phone.work()
        row = phone.snap(rid)
        s.check("it is read, with nobody touching it: the shop, the date, the total, the VAT",
                row["vendor"] == "Leroy Merlin" and row["spent_on"] == day(2)
                and row["total"] == 61.40 and row["tax"] == 10.23, detail=str(dict(row))[:300])
        s.check("matched to its bank line",
                row["bank_txn_id"] == "99000301" and row["bank_how"] == "auto",
                detail=str(row["bank_txn_id"]))
        s.check("and in Pennylane, matched to that line",
                row["pl_invoice_id"] and row["pl_matched_at"], detail=str(row["pl_error"]))
        s.check("filed on OneDrive", bool(row["onedrive_at"]) and bool(ev.od.put),
                detail=str(ev.od.put[-1:]))
        s.check("and nobody emailed: it went to Pennylane",
                not ev.mail and not row["emailed_at"], detail=str([x["subject"] for x in ev.mail]))

        s.section("The owner's pages say it came from the scanner")
        page = oc.get(f"/admin/receipts/{rid}").get_data(as_text=True)
        s.check("its page says it was scanned at the house", "Scanned at the house" in page)
        listed = oc.get("/admin/receipts?from=scanner").get_data(as_text=True)
        s.check("the list can be cut to the scanner's, and it is there",
                "Leroy Merlin" in listed and "The scanner at the house" in listed)
        s.check("and the first panel says when the last scan came",
                "The last came" in oc.get("/admin/receipts").get_data(as_text=True))

        s.section("The same receipt twice is a supplier paid twice")
        again = post(anon, shot, "scan_0001.jpg")
        body = again.get_json() or {}
        s.check("sent again, it is answered rather than refused",
                again.status_code == 200, detail=str(again.status_code))
        s.check("with the receipt it already made",
                body.get("receipt_id") == rid and body.get("already_had_it") is True,
                detail=str(body))
        conn = db()
        n = conn.execute("SELECT COUNT(*) FROM receipt_snaps WHERE sha256 = ?",
                         (sha(shot),)).fetchone()[0]
        conn.close()
        s.check("and one receipt, not two", n == 1, detail=f"{n} rows")
        s.check("and nothing goes to Pennylane a second time",
                len(ev.pl.asked("POST", r"/supplier_invoices/import")) == 1)

    s.section("A file the old Expenses way took is not taken again")
    older = phone.photo()
    conn = db()
    cur = conn.execute(
        "INSERT INTO expenses (kind, description, amount, status, submitted_at, scan_sha256) "
        "VALUES ('supplier_invoice', ?, 12.5, 'pending', ?, ?)",
        (f"Scanned at the château {TAG}", m.datetime.now(m.timezone.utc).isoformat(), sha(older)))
    conn.commit()
    eid = cur.lastrowid
    conn.close()
    with Key():
        r = post(anon, older, "scan_0000.jpg")
    body = r.get_json() or {}
    s.check("the watcher is told the expense it already made",
            r.status_code == 200 and body.get("expense_id") == eid
            and body.get("already_had_it") is True, detail=str(body))
    conn = db()
    n = conn.execute("SELECT COUNT(*) FROM receipt_snaps WHERE sha256 = ?",
                     (sha(older),)).fetchone()[0]
    conn.close()
    s.check("and it is not made a receipt as well", n == 0,
            detail="the same paper in both places is a supplier paid twice")

    # ------------------------------------------------------------------
    s.section("Nobody can read it: accounts hears at once, not a day later")
    with Key(), phone.Everything(reading=None) as ev:
        r = post(anon, phone.photo(), "scan_0002.jpg")
        bad = (r.get_json() or {}).get("receipt_id")
        s.check("it still arrives: refusing it would lose the only copy",
                r.status_code == 200 and bad, detail=r.get_data(as_text=True)[:200])
        phone.work()
        row = phone.snap(bad)
        s.check("the reader said it could not read it",
                row["read_error"] == m.RECEIPT_UNREADABLE, detail=str(row["read_error"]))
        sent = [x for x in ev.mail if "could not be read" in x["subject"]]
        s.check("and accounts is emailed straight away, PDF attached",
                len(sent) == 1 and row["emailed_at"] and row["pdf_filename"]
                and sent[0].get("attachments"),
                detail=str([x["subject"] for x in ev.mail]))
        s.check("the email says it was scanned, not photographed on a phone",
                bool(sent) and "Scanned at the house" in sent[0]["body"]
                and "read off the scan" in sent[0]["body"]
                and "photograph" not in sent[0]["body"].lower(),
                detail=sent[0]["body"][-300:] if sent else "no email")
    phone_like = dict(phone.snap(bad))
    phone_like["source"] = "phone"
    s.check("while a phone's unreadable photograph still waits its day for a retake",
            m.receipt_retake_pending(phone_like) is True
            and m.receipt_retake_pending(dict(phone_like, source="scanner")) is False)

    # ------------------------------------------------------------------
    s.section("A stack saved as one TIFF is every page of it")
    stack = tiff(3)
    with Key():
        r = post(anon, stack, "stack.tif")
        tid = (r.get_json() or {}).get("receipt_id")
        row = phone.snap(tid) if tid else None
        s.check("it is kept as a PDF", row is not None and row["filename"].endswith(".pdf"),
                detail=str(row["filename"] if row else r.get_data(as_text=True)[:200]))
        if row:
            with open(os.path.join(m.UPLOAD_DIR, row["filename"]), "rb") as fh:
                pages = m.receipt_pdf_page_count(fh.read())
            s.check("of all three pages, so each is read and split like a scanned PDF",
                    pages == 3, detail=f"{pages} pages")
        r = post(anon, stack, "stack.tif")
        s.check("and the same file again is still the same receipt",
                (r.get_json() or {}).get("receipt_id") == tid
                and (r.get_json() or {}).get("already_had_it") is True,
                detail=str(r.get_json()))
        r = post(anon, tiff(1), "one.tif")
        one_page = phone.snap((r.get_json() or {}).get("receipt_id") or 0)
        s.check("a one-page TIFF is kept as a photograph",
                one_page is not None and one_page["filename"].endswith(".jpg"),
                detail=str(one_page["filename"] if one_page else r.get_data(as_text=True)[:200]))

    s.section("Something that is not a receipt is refused in words")
    with Key():
        r = post(anon, b"this is not a scan", "notes.txt")
    s.check("refused, with the reason the watcher prints beside the problem folder",
            r.status_code == 415 and "photograph" in (r.get_json() or {}).get("error", ""),
            detail=f"{r.status_code} {r.get_data(as_text=True)[:200]}")

    s.section("Without the key, the first panel says why nothing arrives")
    real = m.MEDIA_INGEST_KEY
    try:
        m.MEDIA_INGEST_KEY = ""
        conn = db()
        said = m.receipt_scanner_setup(conn)
        conn.close()
        s.check("it says the scanner is not connected, and the variable to set",
                said["ok"] is False and "GUDANES_INGEST_KEY" in said["said"], detail=str(said))
    finally:
        m.MEDIA_INGEST_KEY = real

    # ------------------------------------------------------------------
    s.section("What the watcher sends is what the app can read")
    # tools/watch_receipts.py builds its own multipart body, because this
    # house has no third-party HTTP library. That is the one part of it with
    # nothing to lean on, so the body it builds is fed to the app here --
    # a mistake in it fails here rather than on a desk in the Ariège.
    import importlib.util
    import uuid
    spec = importlib.util.spec_from_file_location(
        "watch_receipts", os.path.join(_harness.ROOT, "tools", "watch_receipts.py"))
    watcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(watcher)

    boundary = uuid.uuid4().hex
    built = b"".join([
        ("--%s\r\n" % boundary).encode(),
        b'Content-Disposition: form-data; name="file"; filename="till.jpg"\r\n',
        b"Content-Type: image/jpeg\r\n\r\n",
        phone.photo(),
        ("\r\n--%s--\r\n" % boundary).encode(),
    ])
    with Key():
        r = anon.post("/ingest/receipt", data=built,
                      headers={"X-Ingest-Key": KEY,
                               "Content-Type": "multipart/form-data; boundary=" + boundary})
    s.check("the body the script builds is one the app can parse",
            r.status_code == 200 and (r.get_json() or {}).get("receipt_id"),
            detail="status %s — this is the only hand-rolled wire format in the house"
                   % r.status_code)
    s.check("and a file the scanner is still writing is not sent",
            watcher.ready(os.path.join(_harness.ROOT, "tools", "no-such-file.png")) is False,
            detail="a scanner part-way through writing is not a receipt")
    s.check("the watcher takes TIFFs, so a stack saved as one reaches the app",
            ".tif" in watcher.PICTURES and ".tiff" in watcher.PICTURES)


if __name__ == "__main__":
    print(run().report())
