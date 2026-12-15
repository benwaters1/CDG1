# -*- coding: utf-8 -*-
"""Receipts from a phone: one button, then everything else by itself.

A camera link opens a page whose whole screen opens the camera. Each
photograph is read, split when it holds several receipts, matched to its bank
line in Pennylane, filed on OneDrive, and emailed to accounts only when it did
NOT go to Pennylane. WHAT IS WORTH TESTING, and why:

  THE LINK IS THE KEY. No sign-in, so the token must open only its own page,
  never be kept as itself, and stop working the moment it is switched off.

  THE BANK DECIDES, NOT THE READING. A receipt goes to Pennylane by itself
  only when exactly one bank line agrees with it to the cent. Two that could
  be it wait for the owner; a wrong guess puts a photograph against somebody
  else's payment and is found at the year end, if at all.

  THE EMAIL IS ONLY FOR WHAT DID NOT GO (owner, 9 Dec 2026). One that went to
  Pennylane is filed on OneDrive and that is all. One with no bank line is
  given days first -- card payments take days to reach the bank -- and is
  emailed once, not every hour.

  ONE PHOTOGRAPH, SEVERAL RECEIPTS. Each is cut out and becomes a receipt of
  its own; a card slip beside its receipt is the same purchase, not a second.

  "TAKE IT AGAIN" AT ONCE. An unreadable photograph says so on the phone, and
  the retake replaces it rather than leaving both for the owner.

NOTHING HERE REACHES ANTHROPIC, PENNYLANE OR MICROSOFT, AND NOTHING IS
MAILED. The harness blocks all of them by name at import; each check stands
in its own and puts the blocked one back.
"""
from html import unescape
import io
import json
import re
import secrets
from urllib.parse import unquote

from PIL import Image, ImageDraw

from _harness import Suite, clients, db, flashes, visible_text
import _harness

m = _harness.m
TAG = "zzreceiptphone"
SEED = [0]
CLOCK = [0]


def printed_times(got):
    """Each reading the stand-in gives, with a time printed on it of its own
    unless the check names one. A real receipt prints the time it was paid;
    without one, two photographs the stand-in reads alike are the same shop,
    day and total, which the house takes for one receipt photographed twice
    (receipt_taken_again, 15 Dec 2026) and sets the second aside."""
    docs = got.get("receipts") if isinstance(got, dict) and "receipts" in got else [got]
    for d in docs or []:
        if isinstance(d, dict) and "time_printed" not in d:
            # Eleven minutes on each time: never within the minutes either
            # check allows, and round the whole day before one comes again.
            CLOCK[0] = (CLOCK[0] + 11) % 1440
            d["time_printed"] = f"{CLOCK[0] // 60:02d}:{CLOCK[0] % 60:02d}"
    return got


def photo(size=(1400, 1000)):
    """A real JPEG, different every time: the house keys a photograph on its
    bytes, so two checks must never send the same one by accident."""
    SEED[0] += 1
    img = Image.new("RGB", size, (236, 232, 222))
    d = ImageDraw.Draw(img)
    d.rectangle((80, 80, 560, 900), fill=(255, 255, 255), outline=(30, 30, 30))
    d.rectangle((760, 120, 1300, 880), fill=(255, 255, 255), outline=(30, 30, 30))
    d.text((100, 100), f"{TAG} {SEED[0]} {secrets.token_hex(4)}", fill=(0, 0, 0))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=90)
    return out.getvalue()


def pdf():
    """Something that starts like a PDF and that no PDF library can open:
    what a damaged scan looks like."""
    return (b"%PDF-1.4\n% " + secrets.token_hex(6).encode() + b"\n1 0 obj<<>>endobj\n"
            b"trailer<<>>\n%%EOF\n")


def real_pdf(pages, size=(1240, 1754)):
    """A real PDF of so many A4 pages, different every time."""
    imgs = []
    for p in range(pages):
        img = Image.new("RGB", size, (255, 255, 255))
        d = ImageDraw.Draw(img)
        d.rectangle((60, 60, 560, 900), outline=(0, 0, 0))
        d.rectangle((680, 60, 1180, 900), outline=(0, 0, 0))
        d.text((80, 80), f"{TAG} page {p + 1} {secrets.token_hex(4)}", fill=(0, 0, 0))
        imgs.append(img)
    out = io.BytesIO()
    imgs[0].save(out, "PDF", save_all=True, append_images=imgs[1:], resolution=150)
    return out.getvalue()


class FakePennylane:
    """Pennylane's answers, kept so a check can read what was asked."""

    def __init__(self):
        self.calls, self.txns, self.matched = [], [], {}
        self.fail_import = False
        self.n = 0

    def __call__(self, method, path, *, json_body=None, file=None, params=None, timeout=45):
        self.calls.append((method, path, json_body, params))
        self.n += 1
        if method == "GET" and path == "/transactions":
            cursor = int((params or {}).get("cursor") or 0)
            page = self.txns[cursor:cursor + 2]
            more = cursor + 2 < len(self.txns)
            return True, {"items": page, "has_more": more,
                          "next_cursor": str(cursor + 2) if more else None}
        hit = re.fullmatch(r"/transactions/([^/]+)/matched_invoices", path)
        if hit:
            return True, {"items": self.matched.get(hit.group(1), [])}
        if path == "/suppliers":
            return (True, {"items": []}) if method == "GET" else (True, {"id": 501})
        if path == "/file_attachments":
            return True, {"id": 9000 + self.n}
        if path == "/supplier_invoices" and method == "GET":
            return True, {"items": []}
        if path == "/supplier_invoices/import":
            if self.fail_import:
                return False, "Pennylane refused it (422): the lines do not add up"
            return True, {"id": 7000 + self.n}
        if re.fullmatch(r"/supplier_invoices/\d+/matched_transactions", path):
            return True, {}
        return False, f"Pennylane refused it (404): {path}"

    def asked(self, method, pattern):
        return [c for c in self.calls if c[0] == method and re.fullmatch(pattern, c[1])]


LIBRARY_HOST = "zz-house.sharepoint.com"
LIBRARY_WEB = f"https://{LIBRARY_HOST}/sites/Chateau/Shared%20Documents"


class FakeOneDrive:
    """Microsoft's files, as the receipts reach them: a person's OneDrive, and
    the house's library on SharePoint -- found as a link (/shares) when
    `by_link`, by its site (/sites) when `by_site`."""

    def __init__(self):
        self.put, self.put_at, self.deleted, self.refuse = [], [], [], None
        self.by_link = self.by_site = True
        self.links, self.gets = [], []

    def library(self, path):
        import base64
        if path.startswith("/shares/"):
            share = path.split("/")[2][2:]
            self.links.append(base64.urlsafe_b64decode(share + "=" * (-len(share) % 4)).decode())
            if not self.by_link:
                return False, "Microsoft answered 403 (accessDenied: Access denied)"
            if self.links[-1] != LIBRARY_WEB:
                return False, "Microsoft answered 404 (itemNotFound: The sharing link no longer exists)"
            return True, {"id": "zz-root", "name": "root", "root": {},
                          "parentReference": {"driveId": "b!zz-drive", "siteId": "zz-site"}}
        if path.startswith("/drives/b!zz-drive?"):
            return True, {"name": "Documents", "webUrl": LIBRARY_WEB}
        if path.startswith("/sites/zz-site?"):
            return True, {"displayName": "Château de Gudanes"}
        if path.startswith(f"/sites/{LIBRARY_HOST}:"):
            if not self.by_site:
                return False, "Microsoft answered 403 (accessDenied: Either scp or roles claim need to be present)"
            return (True, {"id": "zz-site"}) if path.startswith(f"/sites/{LIBRARY_HOST}:/sites/Chateau?") \
                else (False, "Microsoft answered 404 (itemNotFound: Requested site could not be found)")
        if path.startswith("/sites/zz-site/drives"):
            return True, {"value": [{"id": "b!zz-other", "name": "Site Assets",
                                     "webUrl": f"https://{LIBRARY_HOST}/sites/Chateau/SiteAssets"},
                                    {"id": "b!zz-drive", "name": "Documents", "webUrl": LIBRARY_WEB}]}
        if path.startswith("/drives/b!zz-drive/root:/Compta?"):
            return True, {"id": "zz-compta", "name": "Compta", "folder": {},
                          "parentReference": {"driveId": "b!zz-drive"}}
        if path.startswith("/drives/b!zz-drive/root:/Menu.pdf?"):
            return True, {"id": "zz-menu", "name": "Menu.pdf", "file": {},
                          "parentReference": {"driveId": "b!zz-drive"}}
        if path.startswith("/drives/b!zz-drive/root?") or path.startswith("/drives/b!zz-drive/items/"):
            return True, {"id": "zz-root", "name": "root", "root": {},
                          "parentReference": {"driveId": "b!zz-drive"}}
        return False, "Microsoft answered 404 (itemNotFound: not expected here)"

    def __call__(self, method, url, *, token=None, data=None, form=None, content_type=None):
        if "login.microsoftonline.com" in url:
            return True, {"access_token": "zz-token", "expires_in": 3600}
        if self.refuse:
            return False, self.refuse
        path = url[len(m.GRAPH_BASE_URL):] if url.startswith(m.GRAPH_BASE_URL) else url
        if method == "GET":
            self.gets.append(path)
            return self.library(path)
        if method == "PUT":
            # {folder}:/{path}:/content -- the folder a person's OneDrive's
            # root, or an item in the house's library.
            at, _sep, rest = path.partition(":/")
            path = unquote(rest.split(":/content", 1)[0])
            self.put.append(path)
            self.put_at.append(at)
            # OneDrive's ids are unique across the drive, not counted per
            # caller: two stand-ins numbering from 1 would make a re-filed
            # receipt look like it never moved.
            return True, {"id": f"item-{secrets.token_hex(6)}", "name": path.rsplit("/", 1)[-1],
                          "webUrl": f"https://{LIBRARY_HOST}/file/{secrets.token_hex(4)}.pdf"}
        if method == "DELETE":
            self.deleted.append(url)
            return True, {}
        return False, "not expected"


class Everything:
    """The reader, Pennylane, OneDrive and the mail stood in, and switched on,
    for one block. Put back afterwards whatever happens."""

    def __init__(self, reading=None, closer=None, pennylane=True, onedrive=True, in_pdf=None):
        self.reading = reading          # what read_receipts_in_photo answers
        self.closer = closer            # what read_receipt answers (a cut-out, a PDF)
        self.in_pdf = in_pdf            # what read_receipts_in_pdf answers, given the PDF
        self.why = None
        self.pl = FakePennylane()
        self.od = FakeOneDrive()
        self.mail = []
        self.read_calls = []
        self.rechecks = []
        self.parts_told = []            # a long receipt's parts, as the reader was told
        self._pennylane, self._onedrive = pennylane, onedrive

    def __enter__(self):
        self._saved = {k: getattr(m, k) for k in (
            "read_receipts_in_photo", "read_receipts_in_pdf", "read_receipt",
            "_pennylane_request", "onedrive_request",
            "send_email", "ANTHROPIC_API_KEY", "PENNYLANE_API_TOKEN", "MS_GRAPH_TENANT_ID",
            "MS_FILES_CLIENT_ID", "MS_FILES_CLIENT_SECRET")}
        outer = self

        def in_photo(image_bytes):
            outer.read_calls.append(("photo", len(image_bytes)))
            if outer.reading is None:
                m._LAST_RECEIPT_READ.why = outer.why or "unreadable"
                return None
            return printed_times(json.loads(json.dumps(outer.reading)))

        def in_pdf(pdf_bytes):
            outer.read_calls.append(("pdf", m.receipt_pdf_page_count(pdf_bytes)))
            got = outer.in_pdf(pdf_bytes) if callable(outer.in_pdf) else outer.in_pdf
            if not got:
                m._LAST_RECEIPT_READ.why = outer.why or "unreadable"
                return None
            return printed_times(json.loads(json.dumps(got)))

        def single(image_bytes, media_type="image/jpeg", recheck=None, parts=None):
            # `recheck` is the second, harder reading of one that did not add
            # up (read_receipt_checked): kept, so a check can see it was asked.
            outer.read_calls.append(("again" if recheck else "one", media_type))
            if parts:
                outer.parts_told.append(parts)
            if recheck:
                outer.rechecks.append(recheck)
            got = outer.closer(image_bytes, media_type) if callable(outer.closer) else outer.closer
            if got is None:
                m._LAST_RECEIPT_READ.why = outer.why or "unreadable"
            return printed_times(json.loads(json.dumps(got))) if got else None

        def mail(to, subject, body, **kw):
            outer.mail.append({"to": to, "subject": subject, "body": body, **kw})
            return True

        m.read_receipts_in_photo = in_photo
        m.read_receipts_in_pdf = in_pdf
        m.read_receipt = single
        m._pennylane_request = self.pl
        m.onedrive_request = self.od
        m.send_email = mail
        m.ANTHROPIC_API_KEY = "zz-not-a-key"
        if self._pennylane:
            m.PENNYLANE_API_TOKEN = "zz-not-a-token"
        if self._onedrive:
            m.MS_GRAPH_TENANT_ID, m.MS_FILES_CLIENT_ID, m.MS_FILES_CLIENT_SECRET = "t", "c", "s"
        m._onedrive_token_cache.update(token=None, expires_at=0.0)
        m._receipt_supplier_ids.clear()
        return self

    def __exit__(self, *exc):
        for k, v in self._saved.items():
            setattr(m, k, v)
        m._onedrive_token_cache.update(token=None, expires_at=0.0)
        return False


def work():
    """The worker's pass, as its thread runs it: inside a stand-in request."""
    with m.app.test_request_context("/"):
        return m.work_through_receipts()


def snap(snap_id):
    conn = db()
    row = conn.execute("SELECT * FROM receipt_snaps WHERE id = ?", (snap_id,)).fetchone()
    conn.close()
    return row


def setting(key, value):
    conn = db()
    conn.execute("INSERT INTO app_settings (key, value) VALUES (?, ?) "
                 "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
    conn.commit()
    conn.close()


def bank_line(tid, day, amount, label, needs=1):
    conn = db()
    conn.execute(
        """INSERT OR REPLACE INTO pennylane_transactions
               (id, txn_date, label, amount, currency, attachment_required, synced_at)
           VALUES (?, ?, ?, ?, 'EUR', ?, ?)""",
        (tid, day, label, amount, needs, m.datetime.now(m.timezone.utc).isoformat()))
    conn.commit()
    conn.close()


def synced_now():
    setting("receipts_bank_synced_at", m.datetime.now(m.timezone.utc).isoformat())


def one(vendor, day, total, tax=None, kind="till_receipt", box=None, **more):
    return {"kind": kind, "box": box or {"left": 0.05, "top": 0.08, "right": 0.4, "bottom": 0.9},
            "vendor_name": vendor + " SAS", "vendor_short": vendor, "spent_on": day,
            "amount": total, "tax_amount": tax, "currency": "EUR", **more}


def cleanup():
    conn = db()
    # The bills its invoices made go with them: one to pay, left behind, is an
    # invoice overdue on the owner's home in every suite run after this one.
    conn.execute("DELETE FROM expenses WHERE receipt_snap_id IN (SELECT id FROM receipt_snaps "
                 "WHERE link_id IN (SELECT id FROM receipt_links WHERE label LIKE ?) "
                 "OR uploaded_by_user_id IS NOT NULL)", (TAG + "%",))
    conn.execute("DELETE FROM receipt_snaps WHERE link_id IN (SELECT id FROM receipt_links "
                 "WHERE label LIKE ?) OR uploaded_by_user_id IS NOT NULL", (TAG + "%",))
    conn.execute("DELETE FROM receipt_links WHERE label LIKE ?", (TAG + "%",))
    conn.execute("DELETE FROM pennylane_transactions WHERE id LIKE '9900%' "
                 "OR id IN ('9101', '9102', '9103')")
    conn.execute("DELETE FROM app_settings WHERE key LIKE 'receipts_%'")
    conn.commit()
    conn.close()


def make_link(oc, label):
    r = oc.post("/admin/receipts/links", data={"label": label})
    hit = re.search(r"/r/([A-Za-z0-9_\-]{20,})", r.get_data(as_text=True))
    return r, (hit.group(1) if hit else None)


def send(client, token, body, name="receipt.jpg", **form):
    data = {"photo": (io.BytesIO(body), name), **form}
    return client.post(f"/r/{token}/photo", data=data, content_type="multipart/form-data")


def run():
    s = Suite("Receipts from a phone")
    oc, ec, owner, _emp = clients()
    anon = m.app.test_client()
    cleanup()
    today = m.house_today()
    day = lambda n: (today - m.timedelta(days=n)).isoformat()   # noqa: E731

    # ------------------------------------------------------------------
    s.section("The link is the key")
    r, token = make_link(oc, TAG + " Mum's iPhone")
    s.check("the owner makes a camera link and is shown it", r.status_code == 200 and token,
            detail=str(r.status_code))
    conn = db()
    kept = conn.execute("SELECT * FROM receipt_links WHERE label = ?",
                        (TAG + " Mum's iPhone",)).fetchone()
    conn.close()
    s.check("only its hash is kept, never the link itself",
            kept and token not in json.dumps(dict(kept)) and kept["token_hash"] == m._receipt_token_hash(token))
    s.check("and the page showing it is never cached or passed on",
            r.headers.get("Cache-Control") == "no-store"
            and r.headers.get("Referrer-Policy") == "no-referrer")
    r = ec.post("/admin/receipts/links", data={"label": TAG + " sneaky"})
    s.check("a member of staff cannot make one", r.status_code == 403, detail=str(r.status_code))
    before = db().execute("SELECT COUNT(*) FROM receipt_links").fetchone()[0]
    r = oc.post("/admin/receipts/links", data={"label": "  "}, follow_redirects=True)
    s.check("a link must say whose phone it is for",
            any("whose phone" in f for f in flashes(r))
            and db().execute("SELECT COUNT(*) FROM receipt_links").fetchone()[0] == before,
            detail=str(flashes(r)))

    r = anon.get(f"/r/{token}")
    page = r.get_data(as_text=True)
    s.check("the link opens one page with one button, with nobody signed in",
            r.status_code == 200 and 'id="cam"' in page and 'capture="environment"' in page
            and "Take a photo of a receipt" in page, detail=str(r.status_code))
    s.check("which is never indexed and never names its own address onward",
            "noindex" in (r.headers.get("X-Robots-Tag") or "")
            and r.headers.get("Referrer-Policy") == "no-referrer")
    s.check("and takes several at once, and things dropped on it from a computer",
            'multiple' in page and "application/pdf" in page and '"drop"' in page)
    r = anon.get(f"/r/{token}/app.webmanifest")
    man = json.loads(r.get_data(as_text=True)) if r.status_code == 200 else {}
    s.check("its home-screen icon opens this link and only this link, under its own name",
            man.get("start_url") == f"/r/{token}" and man.get("scope") == f"/r/{token}"
            and man.get("short_name") == "Receipts", detail=str(man)[:200])
    # Opened as an app from the Home Screen, an iPhone asks for the camera
    # every time and cannot be told to remember (WebKit bug 215884): the page
    # told people to do exactly that until 11 Dec 2026.
    s.check("it never asks an iPhone to open it as an app, where the camera is asked for every time",
            man.get("display") == "browser" and "apple-mobile-web-app-capable" not in page
            and 'name="mobile-web-app-capable"' not in page, detail=str(man.get("display")))
    s.check("and says how to allow the camera once, and why it asks when opened as an app",
            "Website Settings" in page and "Open as Web App" in page
            and 'id="app-hint"' in page and "asks for the camera every time" in page)
    r = anon.get("/r/not-a-real-link-at-all")
    s.check("a wrong link says so and nothing else", r.status_code == 404
            and "does not work" in r.get_data(as_text=True))
    r = anon.get("/r/not-a-real-link-at-all/app.webmanifest")
    s.check("and has no icon either", r.status_code == 404)

    # ------------------------------------------------------------------
    s.section("Taking a photograph in")
    shot = photo()
    with Everything(reading=None) as ev:
        ev.why = "Overloaded"     # not the photograph's fault: no "take it again"
        r = send(anon, token, shot)
        first = (r.get_json() or {}).get("id")
        s.check("a photograph arrives and is kept", r.status_code == 200 and first,
                detail=r.get_data(as_text=True)[:200])
        r = send(anon, token, shot)
        s.check("the same photograph sent twice is one receipt, not two",
                (r.get_json() or {}).get("id") == first and r.get_json().get("already_had_it"))
        r = send(anon, token, b"this is not a photograph")
        s.check("something that is not a photograph is refused in words",
                r.status_code == 400 and "photograph" in (r.get_json() or {}).get("error", ""))
        work()
    row = snap(first)
    s.check("a reading that failed for Anthropic's reasons is tried again later, not given up",
            row and not row["read_at"] and row["read_attempts"] == 1 and row["next_try_at"]
            and row["read_error"] is None, detail=str(dict(row) if row else None)[:300])
    conn = db()
    conn.execute("DELETE FROM receipt_snaps WHERE id = ?", (first,))
    conn.commit()
    conn.close()

    saved = m.RECEIPT_LINK_HOURLY
    m.RECEIPT_LINK_HOURLY = 0
    try:
        r = send(anon, token, photo())
        s.check("a link sending more in an hour than anybody could is slowed",
                r.status_code == 429, detail=str(r.status_code))
    finally:
        m.RECEIPT_LINK_HOURLY = saved

    # ------------------------------------------------------------------
    s.section("Matched to its bank line, and only then to Pennylane")
    bank_line("99000101", day(1), -43.20, "CB CARREFOUR MKT 0612")
    bank_line("99000102", day(2), -12.00, "CB BOULANGERIE")
    synced_now()
    with Everything(reading={"receipts": [one("Carrefour Market", day(3), 43.20, 7.20)],
                             "unreadable": False}) as ev:
        r = send(anon, token, photo())
        sid = r.get_json()["id"]
        work()
        row = snap(sid)
        s.check("it is read: the everyday name, the date, the total and the VAT",
                row["vendor"] == "Carrefour Market" and row["spent_on"] == day(3)
                and row["total"] == 43.20 and row["tax"] == 7.20,
                detail=str(dict(row))[:300])
        s.check("the one bank line with that total, near that date, is its line",
                row["bank_txn_id"] == "99000101" and row["bank_how"] == "auto")
        s.check("and it is in Pennylane, matched to that line",
                row["pl_invoice_id"] and row["pl_matched_at"], detail=str(row["pl_error"]))
        imp = ev.pl.asked("POST", r"/supplier_invoices/import")
        body = imp[0][2] if imp else {}
        line = (body.get("invoice_lines") or [{}])[0]
        s.check("sent as a supplier invoice carrying its photograph and its own reference",
                body.get("file_attachment_id") and body.get("external_reference") == f"gudanes-receipt-{sid}"
                and body.get("currency_amount") == "43.20" and body.get("currency_tax") == "7.20")
        s.check("its line is the total with the VAT beside it, at the rate it works out to",
                line.get("currency_amount") == "43.20" and line.get("currency_tax") == "7.20"
                and line.get("vat_rate") == "FR_200", detail=str(line))
        matched = ev.pl.asked("POST", r"/supplier_invoices/\d+/matched_transactions")
        s.check("and matched to the transaction by its number",
                matched and matched[0][2] == {"transaction_id": 99000101},
                detail=str(matched[:1]))
        s.check("the bank line is asked about once more first, in case it was justified by hand",
                ev.pl.asked("GET", r"/transactions/99000101/matched_invoices"))
        s.check("filed on OneDrive by year and month, named by date, shop and total",
                ev.od.put and ev.od.put[-1] == (f"Receipts/{day(3)[:4]}/{day(3)[5:7]} "
                                                f"{m.RECEIPT_MONTHS[int(day(3)[5:7]) - 1]}/"
                                                f"{day(3)} Carrefour Market 43.20 EUR.pdf"),
                detail=str(ev.od.put))
        s.check("and NOT emailed: it went to Pennylane, so accounts has nothing to do",
                not ev.mail and not row["emailed_at"], detail=str([x["subject"] for x in ev.mail]))
        recent = anon.get(f"/r/{token}/recent").get_json()["items"]
        mine = next((i for i in recent if i["id"] == sid), {})
        s.check("the phone says it is done, in the words read off it, and no bank line",
                mine.get("state") == "done" and "Carrefour Market" in mine.get("words", "")
                and "CB CARREFOUR" not in json.dumps(recent), detail=str(mine))
        work()
        s.check("and nothing is sent twice on the next pass",
                len(ev.pl.asked("POST", r"/supplier_invoices/import")) == 1 and not ev.mail)

    # ------------------------------------------------------------------
    s.section("No bank line: given days, then one email")
    with Everything(reading={"receipts": [one("Leroy Merlin", day(1), 88.10, 14.68)],
                             "unreadable": False}) as ev:
        sid = send(anon, token, photo()).get_json()["id"]
        work()
        row = snap(sid)
        s.check("one with no bank line yet waits, filed on OneDrive, and is not emailed",
                not row["bank_txn_id"] and row["onedrive_at"] and not row["emailed_at"]
                and not ev.mail, detail=str([x["subject"] for x in ev.mail]))
        s.check("and the owner's list says it is waiting, not that it needs them",
                m.receipt_stage(row) == "waiting")
        conn = db()
        conn.execute("UPDATE receipt_snaps SET spent_on = ? WHERE id = ?", (day(6), sid))
        conn.commit()
        conn.close()
        synced_now()
        work()
        row = snap(sid)
        s.check("once its days are up with still no line, accounts is emailed",
                len(ev.mail) == 1 and row["emailed_at"], detail=str(len(ev.mail)))
        if ev.mail:
            mail = ev.mail[0]
            s.check("named so it can be found: shop, total, date, and why",
                    mail["subject"].startswith("Receipt — Leroy Merlin, ")
                    and m.format_date_human(day(6)) in mail["subject"]
                    and mail["subject"].endswith(": no bank line yet"), detail=mail["subject"])
            # The owner, 11 Dec 2026: "the email also isn't designed nicely".
            html = mail.get("html") or ""
            s.check("drawn as one of the house's letters, not a block of plain text",
                    "<html" in html.lower() and "Leroy Merlin" in html, detail=html[:200])
            s.check("with what was read as a card, and a button to its page",
                    re.search(r">\s*Shop\s*<", html) is not None
                    and re.search(r">\s*Open the receipt\s*<", html) is not None
                    and f"/admin/receipts/{sid}" in html, detail=html[-400:])
            s.check("with its PDF attached, to the accounts inbox",
                    mail["attachments"][0]["mime"] == "application/pdf"
                    and mail["to"] == m.house_address_for(db(), "accounts")
                    and mail.get("area") == "accounts")
        synced_now()
        work()
        s.check("and only once, however many times the bank lines are read again",
                len(ev.mail) == 1)

    # An invoice is paid on its terms: weeks later is not missing.
    with Everything(reading={"receipts": [one("Plomberie Gaston", day(12), 640.00, 106.67,
                                              kind="invoice")], "unreadable": False}) as ev:
        sid = send(anon, token, photo()).get_json()["id"]
        bank_line("99000103", day(-30) if False else day(0), -640.00, "VIR PLOMBERIE GASTON")
        work()
        row = snap(sid)
        s.check("an A4 invoice is found by its transfer weeks after its date",
                row["doc_kind"] == "invoice" and row["bank_txn_id"] == "99000103",
                detail=f"{row['doc_kind']} {row['bank_txn_id']}")

    # A card payment abroad: Pennylane holds its line in euros, and only the
    # line's words keep what was paid. Until 11 Dec 2026 every receipt in
    # Australian dollars found no line.
    with Everything(reading={"receipts": [one("Anthropic", day(2), 232.73, currency="AUD")],
                             "unreadable": False}) as ev:
        # The same sum, paid in dollars, to a shop whose name holds "AUD":
        # only the words beside the sum may name the currency.
        bank_line("99000150", day(1), -143.36,
                  "Card transaction of 232.73 USD issued by AUDIBLE.CO.UK")
        bank_line("99000151", day(1), -143.36,
                  "Card transaction of 232.73 AUD issued by Anthropic* Claude Team "
                  "ANTHROPIC.COM (fee: 0.62 EUR)")
        sid = send(anon, token, photo()).get_json()["id"]
        work()
        row = snap(sid)
        s.check("a receipt in another currency finds the line whose words state its sum",
                row["bank_txn_id"] == "99000151",
                detail=f"{row['bank_txn_id']} {row['currency']} {row['total']}")
        # Asked as it stood before the match: the line it went on is matched
        # now, and a matched line is never offered. Rolled back, not kept.
        conn = db()
        conn.execute("UPDATE pennylane_transactions SET matched_count = 0 "
                     "WHERE id IN ('99000150', '99000151')")
        found = [c["id"] for c in m.receipt_bank_candidates(conn, snap(sid))]
        conn.rollback()
        conn.close()
        s.check("and only that line: the dollars paid to AUDIBLE are never a candidate",
                found == ["99000151"], detail=str(found))
    s.check("the sum is read however the bank writes it",
            m.receipt_label_states("Card transaction of 1,234.56 AUD", "AUD", (1234.56,))
            and m.receipt_label_states("Paiement 232,73 AUD", "AUD", (232.73,))
            and m.receipt_label_states("of 1 234,56 aud", "AUD", (1234.56,)))
    s.check("and never a near miss, another currency, or a euro receipt",
            not m.receipt_label_states("of 1232.73 AUD", "AUD", (232.73,))
            and not m.receipt_label_states("of 232.73 USD", "AUD", (232.73,))
            and not m.receipt_label_states("of 232.73 EUR", "EUR", (232.73,)))

    # ------------------------------------------------------------------
    s.section("A bank line Pennylane already has a document on")

    def covered(tid):
        conn = db()
        conn.execute("UPDATE pennylane_transactions SET matched_count = 1 WHERE id = ?", (tid,))
        conn.commit()
        conn.close()

    # Anthropic, 11 Dec 2026: its invoice was already on every payment in
    # Pennylane, so the copy from the inbox waited for a line it could never
    # have, and was flagged as having none.
    with Everything(reading={"receipts": [one("Anthropic", day(3), 21.67, kind="invoice",
                                              payment_state="to_pay", due_date=day(3))],
                             "unreadable": False}) as ev:
        bank_line("99000170", day(3), -21.67, "Card transaction of 21.67 EUR issued by Anthropic")
        covered("99000170")
        imports = len(ev.pl.asked("POST", r"/supplier_invoices/import"))
        sid = send(anon, token, photo()).get_json()["id"]
        work()
        row = snap(sid)
        s.check("a receipt whose own line is already justified in Pennylane is set aside, "
                "saying which line",
                row["set_aside_at"] and row["pl_covered_txn_id"] == "99000170"
                and (row["set_aside_why"] or "").startswith("already in Pennylane")
                and "issued by Anthropic" in row["set_aside_why"],
                detail=f"{row['set_aside_at']} {row['pl_covered_txn_id']} {row['set_aside_why']}")
        s.check("and nothing of it goes to Pennylane",
                len(ev.pl.asked("POST", r"/supplier_invoices/import")) == imports
                and not row["pl_sent_at"] and not row["bank_txn_id"])
        conn = db()
        bill = conn.execute("SELECT paid_at, status FROM expenses WHERE receipt_snap_id = ?",
                            (sid,)).fetchone()
        ctx = m.receipt_context(conn)
        conn.close()
        s.check("the bill it put on the list of what is owed is marked paid: its line shows it was",
                bill is not None and bill["paid_at"] and bill["status"] == "paid",
                detail=str(dict(bill) if bill else None))
        s.check("and it is never emailed or flagged as having no bank line",
                m.receipt_email_reason(snap(sid), ctx) is None and not ev.mail)
        conn = db()
        conn.execute("UPDATE receipt_snaps SET mail_box = 'box.zzcov@example.invalid', "
                     "mail_id = 'm-covered' WHERE id = ?", (sid,))
        conn.commit()
        s.check("an emailed invoice set aside so counts as in Pennylane, so its email is tagged",
                m.receipt_mail_on_pennylane(conn, "box.zzcov@example.invalid", "m-covered"))
        conn.execute("UPDATE receipt_snaps SET mail_box = NULL, mail_id = NULL WHERE id = ?", (sid,))
        conn.commit()
        conn.close()
        r = oc.post(f"/admin/receipts/{sid}/set-aside")
        synced_now()
        work()
        row = snap(sid)
        s.check("put back by the owner, it stays back, however often the lines are read",
                r.status_code in (302, 303) and not row["set_aside_at"]
                and row["pl_covered_txn_id"] == "99000170",
                detail=f"{r.status_code} {row['set_aside_at']} {row['set_aside_why']}")

    # The same sum on the same day, on a line that names another shop: not it.
    with Everything(reading={"receipts": [one("Boulangerie Martin", day(3), 21.67)],
                             "unreadable": False}) as ev:
        sid = send(anon, token, photo()).get_json()["id"]
        work()
        row = snap(sid)
        s.check("a justified line that does not name the shop is never taken for its own",
                not row["set_aside_at"] and not row["pl_covered_txn_id"],
                detail=f"{row['set_aside_why']}")

    # A line Pennylane asks no document for is never counted when the bank
    # lines are read. Anthropic's, 11 Dec 2026: its invoice was on it all the
    # same, and the receipt waited for it. Asked when a receipt could be it.
    with Everything(reading={"receipts": [one("Anthropic", day(4), 55.55, kind="invoice")],
                             "unreadable": False}) as ev:
        bank_line("99000176", day(4), -55.55, "Card transaction of 55.55 EUR issued by Anthropic",
                  needs=0)
        ev.pl.matched["99000176"] = [{"id": 7001}]
        sid = send(anon, token, photo()).get_json()["id"]
        work()
        row = snap(sid)
        asked = len(ev.pl.asked("GET", r"/transactions/99000176/matched_invoices"))
        s.check("a line Pennylane asks no document for is asked what is on it, and set aside by",
                row["set_aside_at"] and row["pl_covered_txn_id"] == "99000176" and asked == 1,
                detail=f"{row['set_aside_why']} asked {asked}")
    with Everything(reading={"receipts": [one("Anthropic", day(5), 66.66, kind="invoice")],
                             "unreadable": False}) as ev:
        bank_line("99000178", day(5), -66.66, "Card transaction of 66.66 EUR issued by Anthropic",
                  needs=0)
        sid = send(anon, token, photo()).get_json()["id"]
        work()
        synced_now()
        work()
        row = snap(sid)
        conn = db()
        line = conn.execute("SELECT matched_count FROM pennylane_transactions WHERE id = '99000178'"
                            ).fetchone()
        conn.close()
        s.check("one with nothing on it is not set aside, and is asked once, not every pass",
                not row["set_aside_at"] and line["matched_count"] == 0
                and len(ev.pl.asked("GET", r"/transactions/99000178/matched_invoices")) == 1,
                detail=f"{row['set_aside_why']} {len(ev.pl.asked('GET', r'/transactions/99000178/matched_invoices'))}")

    # A subscription is the same sum every month. Anthropic, 11 Dec 2026:
    # October's invoice took November's payment, a month after its date and
    # well inside an invoice's two months, and November's -- dated that very
    # day -- was left with nothing.
    with Everything(reading={"receipts": [
            one("Anthropic", day(40), 77.77, kind="invoice", payment_state="to_pay",
                due_date=day(40), invoice_number="ZZSUB-0011"),
            one("Anthropic", day(9), 77.77, kind="invoice", payment_state="to_pay",
                due_date=day(9), invoice_number="ZZSUB-0012")],
            "unreadable": False}) as ev:
        bank_line("99000180", day(9), -77.77, "Card transaction of 77.77 EUR issued by Anthropic")
        parent = send(anon, token, photo()).get_json()["id"]
        for _n in range(4):
            work()
        conn = db()
        kids = {r["spent_on"]: r for r in conn.execute(
            "SELECT * FROM receipt_snaps WHERE parent_id = ?", (parent,)).fetchall()}
        conn.close()
        older, newer = kids.get(day(40)), kids.get(day(9))
        s.check("a month's invoice never takes next month's payment from the invoice dated on it",
                older is not None and newer is not None
                and not older["bank_txn_id"] and newer["bank_txn_id"] == "99000180",
                detail=f"older {older and older['bank_txn_id']} newer {newer and newer['bank_txn_id']}")
    # The same total at another shop, nearer the line, is another purchase.
    with Everything(reading={"receipts": [
            one("Quincaillerie Zz", day(20), 88.88),
            one("Boulangerie Yy", day(18), 88.88)],
            "unreadable": False}) as ev:
        bank_line("99000182", day(18), -88.88, "CB QUINCAILLERIE ZZ FOIX")
        parent = send(anon, token, photo()).get_json()["id"]
        for _n in range(4):
            work()
        conn = db()
        kids = {r["vendor"]: r for r in conn.execute(
            "SELECT * FROM receipt_snaps WHERE parent_id = ?", (parent,)).fetchall()}
        conn.close()
        shop = kids.get("Quincaillerie Zz")
        s.check("but a receipt from another shop, the same total nearer the line, takes nothing from it",
                shop is not None and shop["bank_txn_id"] == "99000182",
                detail=f"{shop and shop['bank_txn_id']} {list(kids)}")

    # A refund from the shop, the same size and justified: money in, not it.
    with Everything(reading={"receipts": [one("Decathlon", day(6), 44.44)],
                             "unreadable": False}) as ev:
        bank_line("99000174", day(6), 44.44, "REMBOURSEMENT DECATHLON FOIX")
        covered("99000174")
        sid = send(anon, token, photo()).get_json()["id"]
        work()
        row = snap(sid)
        s.check("nor a justified refund from the same shop",
                not row["set_aside_at"] and not row["pl_covered_txn_id"],
                detail=f"{row['set_aside_why']}")

    # Two purchases the same size at the same shop: the first went on its line
    # from here; the second's line has not come yet. Not a copy of the first.
    with Everything(reading={"receipts": [one("Castorama", day(5), 33.33)],
                             "unreadable": False}) as ev:
        bank_line("99000172", day(5), -33.33, "CB CASTORAMA PAMIERS")
        first = send(anon, token, photo()).get_json()["id"]
        work()
    with Everything(reading={"receipts": [one("Castorama", day(4), 33.33)],
                             "unreadable": False}) as ev:
        second = send(anon, token, photo()).get_json()["id"]
        work()
        row = snap(second)
        s.check("a line one of the house's own receipts went on never sets another aside",
                snap(first)["bank_txn_id"] == "99000172"
                and not row["set_aside_at"] and not row["pl_covered_txn_id"],
                detail=f"{snap(first)['bank_txn_id']} {row['set_aside_why']}")

    # ------------------------------------------------------------------
    s.section("Two lines that could be it: the owner picks")
    bank_line("99000104", day(1), -25.00, "CB SUPER U")
    bank_line("99000105", day(2), -25.00, "CB TABAC")
    synced_now()
    with Everything(reading={"receipts": [one("Bricomarché", day(3), 25.00)],
                             "unreadable": False}) as ev:
        sid = send(anon, token, photo()).get_json()["id"]
        work()
        row = snap(sid)
        s.check("neither names the shop, so neither is taken and nothing is sent",
                not row["bank_txn_id"] and not ev.pl.asked("POST", r"/supplier_invoices/import"))
        s.check("and it asks the owner to pick", m.receipt_stage(row) == "choose")
        r = oc.get(f"/admin/receipts/{sid}")
        s.check("the receipt's page offers both lines", r.status_code == 200
                and "CB SUPER U" in r.get_data(as_text=True) and "CB TABAC" in r.get_data(as_text=True))
        r = oc.post(f"/admin/receipts/{sid}/bank", data={"txn_id": "99000101"})
        s.check("a line the page did not offer is refused",
                not snap(sid)["bank_txn_id"], detail=str(flashes(r)))
        r = oc.post(f"/admin/receipts/{sid}/bank", data={"txn_id": "99000105"})
        work()
        row = snap(sid)
        s.check("the line the owner picks is matched in Pennylane",
                row["bank_txn_id"] == "99000105" and row["bank_how"] == "chosen"
                and row["pl_matched_at"], detail=str(row["pl_error"]))
    bank_line("99000106", day(1), -31.40, "CB INTERMARCHE 33")
    bank_line("99000107", day(1), -31.40, "CB PHARMACIE")
    synced_now()
    with Everything(reading={"receipts": [one("Intermarché", day(2), 31.40)],
                             "unreadable": False}) as ev:
        sid = send(anon, token, photo()).get_json()["id"]
        work()
        s.check("but of two, the one whose label names the shop is taken by itself",
                snap(sid)["bank_txn_id"] == "99000106")

    # ------------------------------------------------------------------
    s.section("Justified by hand in Pennylane meanwhile")
    bank_line("99000108", day(1), -19.99, "CB DECATHLON")
    synced_now()
    with Everything(reading={"receipts": [one("Decathlon", day(2), 19.99)],
                             "unreadable": False}) as ev:
        ev.pl.matched["99000108"] = [{"id": 1}]
        sid = send(anon, token, photo()).get_json()["id"]
        work()
        row = snap(sid)
        s.check("a line somebody matched by hand since it was read is let go, not sent over",
                not row["bank_txn_id"] and not ev.pl.asked("POST", r"/supplier_invoices/import"),
                detail=str(row["pl_error"]))

    # ------------------------------------------------------------------
    s.section("Pennylane refusing")
    bank_line("99000109", day(1), -77.70, "CB CASTORAMA")
    synced_now()
    saved_tries = m.RECEIPT_PENNYLANE_TRIES
    with Everything(reading={"receipts": [one("Castorama", day(2), 77.70)],
                             "unreadable": False}) as ev:
        ev.pl.fail_import = True
        sid = send(anon, token, photo()).get_json()["id"]
        for _ in range(saved_tries):
            work()
            conn = db()
            conn.execute("UPDATE receipt_snaps SET next_try_at = NULL WHERE id = ?", (sid,))
            conn.commit()
            conn.close()
        work()
        row = snap(sid)
        s.check("a refusal is kept in Pennylane's own words and tried again, then handed over",
                "do not add up" in (row["pl_error"] or "") and m.receipt_stage(row) == "needs_you",
                detail=f"{row['pl_attempts']} {row['pl_error']}")
        s.check("and that one IS emailed, because it did not go",
                any("Pennylane refused it" in x["subject"] for x in ev.mail),
                detail=str([x["subject"] for x in ev.mail]))

    # ------------------------------------------------------------------
    s.section("Could not read it: said at once, and the retake replaces it")
    with Everything(reading=None) as ev:
        bad = send(anon, token, photo()).get_json()["id"]
        work()
        row = snap(bad)
        s.check("the reader's 'cannot read it' is not paid for twice",
                row["read_error"] == m.RECEIPT_UNREADABLE
                and len([c for c in ev.read_calls if c[0] == "photo"]) == 1)
        recent = anon.get(f"/r/{token}/recent").get_json()["items"]
        mine = next((i for i in recent if i["id"] == bad), {})
        s.check("the phone is told to take it again", mine.get("state") == "retake"
                and "take it again" in mine.get("words", "").lower(), detail=str(mine))
        s.check("and nobody is emailed about it yet: the retake has its chance",
                not ev.mail and not snap(bad)["onedrive_at"])
    with Everything(reading={"receipts": [one("Gamm Vert", day(1), 15.30)],
                             "unreadable": False}) as ev:
        other_r, other = make_link(oc, TAG + " another phone")
        r = send(anon, other, photo(), replaces=str(bad))
        s.check("another link cannot set somebody else's photograph aside",
                (r.get_json() or {}).get("replaced") is None and not snap(bad)["set_aside_at"])
        r = send(anon, token, photo(), replaces=str(bad))
        s.check("the retake sets the unreadable one aside",
                (r.get_json() or {}).get("replaced") == bad
                and (snap(bad)["set_aside_why"] or "").startswith("taken again"),
                detail=str(r.get_json()))
        good = r.get_json()["id"]
        work()
        r = send(anon, token, photo(), replaces=str(good))
        s.check("and a photograph that WAS read cannot be replaced that way",
                (r.get_json() or {}).get("replaced") is None and not snap(good)["set_aside_at"])
        recent = anon.get(f"/r/{token}/recent").get_json()["items"]
        s.check("the phone then calls the old one taken again",
                any(i["id"] == bad and "Taken again" in i["words"] for i in recent))
    with Everything(reading=None) as ev:
        late = send(anon, token, photo()).get_json()["id"]
        work()
        conn = db()
        conn.execute("UPDATE receipt_snaps SET received_at = ? WHERE id = ?",
                     ((m.datetime.now(m.timezone.utc) - m.timedelta(hours=25)).isoformat(), late))
        conn.commit()
        conn.close()
        work()
        s.check("one never taken again is emailed after a day, PDF attached",
                any("could not be read" in x["subject"] for x in ev.mail) and snap(late)["pdf_filename"],
                detail=str([x["subject"] for x in ev.mail]))

    # ------------------------------------------------------------------
    s.section("Several receipts in one photograph")
    left = {"left": 0.05, "top": 0.08, "right": 0.4, "bottom": 0.9}
    right = {"left": 0.54, "top": 0.12, "right": 0.93, "bottom": 0.88}
    reading = {"receipts": [one("Biocoop", day(2), 21.60, 1.13, box=left),
                            one("Imprimerie Fabre", day(4), 180.00, 30.00, kind="invoice", box=right)],
               "unreadable": False}

    def closer(image_bytes, media_type):
        img = Image.open(io.BytesIO(image_bytes))
        # The cut-out on the left is the shop receipt, the right the invoice;
        # telling them apart by shape is enough for a stand-in.
        if img.size[0] < img.size[1] * 0.75:
            return one("Biocoop Foix", day(2), 21.60, 1.13)
        return dict(one("Imprimerie Fabre", day(4), 180.00, 30.00), kind="invoice")

    with Everything(reading=reading, closer=closer) as ev:
        sid = send(anon, token, photo()).get_json()["id"]
        work()
        parent = snap(sid)
        conn = db()
        parts = conn.execute("SELECT * FROM receipt_snaps WHERE parent_id = ? ORDER BY id",
                             (sid,)).fetchall()
        conn.close()
        s.check("a photograph of two documents becomes two receipts",
                parent["split_count"] == 2 and len(parts) == 2, detail=str(len(parts)))
        if len(parts) == 2:
            full = Image.open(io.BytesIO(open(m.os.path.join(m.UPLOAD_DIR, parent["filename"]), "rb").read()))
            cut = Image.open(io.BytesIO(open(m.os.path.join(m.UPLOAD_DIR, parts[0]["filename"]), "rb").read()))
            s.check("each cut out of the photograph, a little wider than the reader's box",
                    cut.size[0] < full.size[0] * 0.5 and cut.size[0] > full.size[0] * 0.35,
                    detail=f"{cut.size} of {full.size}")
            s.check("and read again on its own, closer up",
                    parts[0]["vendor"] == "Biocoop Foix"
                    and len([c for c in ev.read_calls if c[0] == "one"]) == 2)
            s.check("the A4 one is known for an invoice", parts[1]["doc_kind"] == "invoice"
                    and parts[0]["doc_kind"] == "receipt")
            s.check("each filed on OneDrive as itself",
                    any("Biocoop Foix 21.60" in p for p in ev.od.put)
                    and any("Imprimerie Fabre 180.00" in p for p in ev.od.put))
        s.check("the photograph they came from is not a receipt to deal with",
                m.receipt_stage(parent) == "split" and not parent["onedrive_at"])
        listing = visible_text(oc.get("/admin/receipts?who=all").get_data(as_text=True))
        s.check("the owner's list shows the two, not the photograph",
                "Biocoop Foix" in listing and "Imprimerie Fabre" in listing)
        recent = anon.get(f"/r/{token}/recent").get_json()["items"]
        s.check("and the phone says how many it found",
                any("2 receipts in one photo" in i["words"] for i in recent))
        r = oc.get(f"/admin/receipts/{sid}")
        s.check("the photograph's own page lists what was cut out of it",
                r.status_code == 200 and "2 receipts were in this photograph" in r.get_data(as_text=True))
        if parts:
            r = oc.get(f"/admin/receipts/{parts[0]['id']}")
            s.check("and each cut-out's page leads back to the whole photograph",
                    f"/admin/receipts/{sid}" in r.get_data(as_text=True))
        r = oc.post(f"/admin/receipts/{sid}/read-again", follow_redirects=True)
        s.check("a split photograph is not read again into more copies",
                snap(sid)["read_at"] and snap(sid)["split_count"] == 2
                and any("split into its receipts" in f for f in flashes(r)), detail=str(flashes(r)))

    slip = {"receipts": [one("Café du Midi", day(1), 12.50),
                         {"kind": "card_slip", "box": {"left": 0.5, "top": 0.1, "right": 0.7, "bottom": 0.5},
                          "amount": 12.50, "spent_on": day(1), "paid_with": "card"}],
            "unreadable": False}
    with Everything(reading=slip) as ev:
        sid = send(anon, token, photo()).get_json()["id"]
        work()
        conn = db()
        n = conn.execute("SELECT COUNT(*) FROM receipt_snaps WHERE parent_id = ?", (sid,)).fetchone()[0]
        conn.close()
        s.check("a card slip beside its receipt is the same purchase, not a second receipt",
                n == 0 and snap(sid)["vendor"] == "Café du Midi" and not snap(sid)["split_count"])

    # ------------------------------------------------------------------
    s.section("A PDF dropped from a computer")
    with Everything(reading=None, closer=one("EDF", day(5), 212.40, 35.40, kind="invoice")) as ev:
        # One no library can open is still read: whole, by the reader.
        r = send(anon, token, pdf(), name="facture-edf.pdf")
        sid = (r.get_json() or {}).get("id")
        work()
        row = snap(sid) if sid else None
        s.check("a PDF is kept as the PDF it is", row and row["filename"].endswith(".pdf")
                and row["pdf_filename"] == row["filename"], detail=r.get_data(as_text=True)[:200])
        s.check("and read as a document, whole, not looked for receipts in",
                ("one", "application/pdf") in ev.read_calls
                and not [c for c in ev.read_calls if c[0] == "photo"]
                and row["vendor"] == "EDF" and row["doc_kind"] == "invoice")
        r = oc.get(f"/admin/receipts/{sid}/photo")
        s.check("the owner opens it as a PDF", r.status_code == 200
                and r.headers.get("Content-Type", "").startswith("application/pdf"))

    # A scanned stack: a receipt on page 1, a two-page invoice on pages 2-3.
    def by_pages(image_bytes, media_type):
        if media_type != "application/pdf":
            return one("Cut-out", day(2), 9.99)
        n = m.receipt_pdf_page_count(image_bytes)
        return (dict(one("Orange", day(8), 59.99, 10.00), kind="invoice") if n == 2
                else one("TotalEnergies", day(2), 71.30, 11.88))

    stack = {"receipts": [dict(one("Total", day(2), 71.30, 11.88), pages=[1]),
                          dict(one("Orange", day(8), 59.99, 10.00, kind="invoice"), pages=[2, 3])],
             "unreadable": False}
    for d in stack["receipts"]:
        d.pop("box")
    with Everything(in_pdf=stack, closer=by_pages) as ev:
        sid = send(anon, token, real_pdf(3), name="scan.pdf").get_json()["id"]
        work()
        conn = db()
        parts = conn.execute("SELECT * FROM receipt_snaps WHERE parent_id = ? ORDER BY id",
                             (sid,)).fetchall()
        conn.close()
        s.check("a PDF of several documents is looked through as a whole, once",
                [c for c in ev.read_calls if c[0] == "pdf"] == [("pdf", 3)], detail=str(ev.read_calls))
        s.check("and becomes one receipt per document", snap(sid)["split_count"] == 2
                and len(parts) == 2, detail=str(len(parts)))
        if len(parts) == 2:
            counts = [m.receipt_pdf_page_count(open(m.os.path.join(m.UPLOAD_DIR, p["filename"]), "rb").read())
                      for p in parts]
            s.check("each a PDF of its own pages: the receipt one page, the invoice both of its",
                    all(p["filename"].endswith(".pdf") for p in parts) and counts == [1, 2],
                    detail=str(counts))
            s.check("each read again on its own",
                    parts[0]["vendor"] == "TotalEnergies" and parts[1]["vendor"] == "Orange"
                    and parts[1]["doc_kind"] == "invoice")
            s.check("and filed as that PDF, not a picture of it",
                    parts[0]["pdf_filename"] == parts[0]["filename"]
                    and any("TotalEnergies 71.30" in p for p in ev.od.put))
            r = oc.get(f"/admin/receipts/{parts[1]['id']}/photo?preview=1")
            s.check("the owner sees a PDF's first page as a picture", r.status_code == 200
                    and r.headers.get("Content-Type", "").startswith("image/jpeg"))
            r = oc.get(f"/admin/receipts/{parts[1]['id']}")
            s.check("on its page", "preview=1" in r.get_data(as_text=True))
        recent = anon.get(f"/r/{token}/recent").get_json()["items"]
        s.check("and the phone says how many the PDF held",
                any("2 receipts in one PDF" in i["words"] for i in recent))

    # Three receipts scanned on one page: the page is cut up like a photograph.
    page = {"receipts": [dict(one("Lidl", day(1), 18.40), pages=[1],
                              box={"left": 0.05, "top": 0.03, "right": 0.45, "bottom": 0.5}),
                         dict(one("Netto", day(1), 6.20), pages=[1],
                              box={"left": 0.55, "top": 0.03, "right": 0.95, "bottom": 0.5})],
            "unreadable": False}
    with Everything(in_pdf=page, closer=lambda b, mt: one("Lidl Foix", day(1), 18.40)) as ev:
        sid = send(anon, token, real_pdf(1), name="flatbed.pdf").get_json()["id"]
        work()
        conn = db()
        parts = conn.execute("SELECT * FROM receipt_snaps WHERE parent_id = ? ORDER BY id",
                             (sid,)).fetchall()
        conn.close()
        s.check("receipts sharing a scanned page are each cut out of it as a picture",
                len(parts) == 2 and all(p["filename"].endswith(".jpg") for p in parts)
                and json.loads(parts[0]["crop_box"]).get("page") == 1,
                detail=str([p["filename"] for p in parts]))
        if parts:
            cut = Image.open(m.os.path.join(m.UPLOAD_DIR, parts[0]["filename"]))
            s.check("at a size it can be read at", cut.size[0] > 600, detail=str(cut.size))

    # A long scan is read in parts, each part split in its turn.
    saved_pages = m.RECEIPT_PDF_PAGES_PER_READ
    m.RECEIPT_PDF_PAGES_PER_READ = 2

    def one_a_page(pdf_bytes):
        n = m.receipt_pdf_page_count(pdf_bytes)
        return {"receipts": [dict(one(f"Shop {p}", day(1), 10.0 + p), pages=[p]) for p in range(1, n + 1)],
                "unreadable": False}

    try:
        with Everything(in_pdf=one_a_page, closer=lambda b, mt: None) as ev:
            sid = send(anon, token, real_pdf(5), name="long.pdf").get_json()["id"]
            work()
            conn = db()
            chunks = conn.execute("SELECT * FROM receipt_snaps WHERE parent_id = ? ORDER BY id",
                                  (sid,)).fetchall()
            leaves = conn.execute(
                "SELECT * FROM receipt_snaps WHERE parent_id IN "
                "(SELECT id FROM receipt_snaps WHERE parent_id = ?) "
                "OR (parent_id = ? AND split_count IS NULL) ORDER BY id", (sid, sid)).fetchall()
            conn.close()
            s.check("a PDF longer than the reader takes is cut into parts first, unread",
                    snap(sid)["doc_kind"] == "long_pdf" and len(chunks) == 3
                    and [json.loads(c["crop_box"])["pages"] for c in chunks] == [[1, 2], [3, 4], [5, 5]],
                    detail=str([c["crop_box"] for c in chunks]))
            s.check("and every page of it ends a receipt, read where the closer look failed",
                    len(leaves) == 5 and sorted(x["vendor"] for x in leaves)
                    == ["Shop 1", "Shop 1", "Shop 1", "Shop 2", "Shop 2"],
                    detail=str([(x["vendor"], x["parent_id"]) for x in leaves]))
            s.check("each part read once, never the whole of it",
                    sorted(c[1] for c in ev.read_calls if c[0] == "pdf") == [1, 2, 2],
                    detail=str(ev.read_calls))
            recent = anon.get(f"/r/{token}/recent").get_json()["items"]
            s.check("the phone says it was read in parts",
                    any("A long PDF: read in 3 parts" in i["words"] for i in recent)
                    and any(i["words"].startswith("Pages 1–2: 2 receipts") for i in recent))
    finally:
        m.RECEIPT_PDF_PAGES_PER_READ = saved_pages

    saved_lib = m.pdf_library
    m.pdf_library = lambda: None
    try:
        with Everything(in_pdf=stack, closer=one("Free", day(3), 29.99)) as ev:
            sid = send(anon, token, real_pdf(2), name="no-library.pdf").get_json()["id"]
            work()
            s.check("without the PDF library a PDF is still read, whole, as one",
                    snap(sid)["vendor"] == "Free" and not snap(sid)["split_count"]
                    and not [c for c in ev.read_calls if c[0] == "pdf"])
    finally:
        m.pdf_library = saved_lib

    # ------------------------------------------------------------------
    s.section("One long receipt, a piece at a time")

    def piece(n, size, sideways=False):
        """A photograph of one piece of a long receipt, different every time.
        Sideways: the pixels lie on their side, with the tag a phone writes
        to say so."""
        img = Image.new("RGB", size, (250, 250, 250))
        d = ImageDraw.Draw(img)
        for i in range(12):
            d.text((30, 30 + i * 40), f"{TAG} piece {n} line {i} {secrets.token_hex(3)}",
                   fill=(0, 0, 0))
        out = io.BytesIO()
        if sideways:
            exif = Image.Exif()
            exif[0x0112] = 6
            img.save(out, "JPEG", quality=90, exif=exif.tobytes())
        else:
            img.save(out, "JPEG", quality=90)
        return out.getvalue()

    def send_parts(pieces, **form):
        data = {"part": [(io.BytesIO(b), f"part-{i}.jpg") for i, b in enumerate(pieces, 1)],
                **form}
        return anon.post(f"/r/{token}/photo", data=data, content_type="multipart/form-data")

    def kept_count():
        conn = db()
        n = conn.execute("SELECT COUNT(*) FROM receipt_snaps WHERE link_id = "
                         "(SELECT id FROM receipt_links WHERE label = ?)",
                         (TAG + " Mum's iPhone",)).fetchone()[0]
        conn.close()
        return n

    def page_shapes(raw):
        return [("tall" if img.height > img.width else "wide")
                for img in (m.receipt_pdf_page_image(raw, n, max_side=400)
                            for n in range(1, m.receipt_pdf_page_count(raw) + 1))]

    # Top to bottom: tall, tall, and a short last piece, so the order shows.
    pieces = [piece(1, (900, 1300)), piece(2, (900, 1100)), piece(3, (900, 600))]
    with Everything(reading=None, closer=one("Zzsuperu", day(3), 87.45, 6.10)) as ev:
        before = kept_count()
        r = send_parts(pieces)
        sid = (r.get_json() or {}).get("id")
        work()
        row = snap(sid) if sid else None
        raw = open(m.os.path.join(m.UPLOAD_DIR, row["filename"]), "rb").read() if row else b""
        # Only a PDF has pages to look at: kept any other way, the checks say so.
        is_pdf = bool(row) and row["filename"].endswith(".pdf")
        shapes = page_shapes(raw) if is_pdf else None
        s.check("three photographs of one long receipt are one receipt, not three",
                r.status_code == 200 and row and kept_count() == before + 1
                and row["photo_parts"] == 3, detail=r.get_data(as_text=True)[:200])
        s.check("kept as one PDF, a photograph to a page, top first",
                is_pdf and m.receipt_pdf_page_count(raw) == 3
                and shapes == ["tall", "tall", "wide"], detail=f"{row and row['filename']} {shapes}")
        s.check("read once, whole, as one receipt: never looked through for several",
                ev.read_calls == [("one", "application/pdf")] and ev.parts_told == [3]
                and row["vendor"] == "Zzsuperu" and row["total"] == 87.45,
                detail=f"{ev.read_calls} {ev.parts_told}")
        r = send_parts(pieces)
        s.check("sent again after a lost answer, it is that receipt, not a second",
                r.status_code == 200 and (r.get_json() or {}).get("id") == sid
                and (r.get_json() or {}).get("already_had_it") is True
                and kept_count() == before + 1, detail=r.get_data(as_text=True)[:200])
        page = oc.get(f"/admin/receipts/{sid}").get_data(as_text=True)
        s.check("the owner's page shows every part, top to bottom, and says what it was",
                all(m.re.search(rf"/admin/receipts/{sid}/photo\?[^\"]*page={n}", page)
                    for n in (1, 2, 3)) and "one long receipt in 3 parts" in page,
                detail=page[page.find("Photographed"):][:300])
        r = oc.get(f"/admin/receipts/{sid}/photo?preview=1&page=3")
        shape = None
        if r.status_code == 200:
            got = Image.open(io.BytesIO(r.data))
            shape = "tall" if got.height > got.width else "wide"
        s.check("and each part opens as a picture of that part",
                r.status_code == 200 and r.headers.get("Content-Type") == "image/jpeg"
                and shape == "wide", detail=f"{r.status_code} {shape}")

        # The readers themselves are told what it is.
        told = {}
        was = m.claude_structured

        def listening(client, **request):
            told["text"] = " ".join(b.get("text", "") for b in request["messages"][0]["content"]
                                    if b.get("type") == "text")
            told["kinds"] = [b.get("type") for b in request["messages"][0]["content"]]
            raise RuntimeError("stood in")

        # Its client stood in too: nothing here may reach Anthropic, and the
        # stand-in for the request itself answers before anything could.
        was_client = m.anthropic.Anthropic
        m.claude_structured, m.anthropic.Anthropic = listening, lambda **_kw: object()
        try:
            _harness.REAL_READ_RECEIPT(raw, "application/pdf", parts=3)
        finally:
            m.claude_structured, m.anthropic.Anthropic = was, was_client
        s.check("the reader is told the pages are one receipt, in order, overlapping, a "
                "line seen twice at a join counted once",
                told.get("kinds") == ["document", "text"]
                and "These 3 pages are ONE long receipt" in told.get("text", "")
                and "to be counted once" in told.get("text", ""), detail=str(told)[:300])
        asked = []
        was_split = m.ask_receipt_split

        def split_listening(ask, labels, block):
            asked.append((ask, block.get("type")))
            return {"error": "stood in"}

        m.ask_receipt_split = split_listening
        try:
            if sid:
                m.receipt_category_split(snap(sid), {"id": "1", "label": "Repas"})
        finally:
            m.ask_receipt_split = was_split
        s.check("and so is the look at its lines that shares it between categories",
                asked and asked[0][1] == "document"
                and "These 3 pages are ONE long receipt" in asked[0][0],
                detail=str(asked)[:300])

    with Everything(reading=None, closer=one("Zzsuperu", day(3), 12.00)) as ev:
        before = kept_count()
        r = send_parts([piece(1, (900, 1300))])
        row = snap((r.get_json() or {}).get("id") or 0)
        s.check("one part on its own is simply a photograph",
                r.status_code == 200 and row and row["filename"].endswith(".jpg")
                and row["photo_parts"] is None, detail=r.get_data(as_text=True)[:200])
        before = kept_count()
        r = send_parts([piece(n, (600, 800)) for n in range(1, m.RECEIPT_PARTS_MAX + 2)])
        s.check(f"more than {m.RECEIPT_PARTS_MAX} parts is refused, saying so, and nothing kept",
                r.status_code == 400 and f"at most {m.RECEIPT_PARTS_MAX}"
                in (r.get_json() or {}).get("error", "") and kept_count() == before,
                detail=r.get_data(as_text=True)[:200])
        r = send_parts([piece(1, (600, 800)), b"not a photograph at all"])
        s.check("a part that is not a photograph is refused, naming the part, and nothing kept",
                r.status_code == 400 and "Part 2 of that receipt is not a photograph"
                in (r.get_json() or {}).get("error", "") and kept_count() == before,
                detail=r.get_data(as_text=True)[:200])
    raw = m.receipt_parts_as_pdf([piece(1, (900, 1300)), piece(2, (1300, 900), sideways=True)])
    s.check("a part taken with the phone on its side is put the right way up",
            page_shapes(raw) == ["tall", "tall"], detail=str(page_shapes(raw)))
    r = anon.get(f"/r/{token}")
    s.check("the camera page offers a long receipt, in the camera and from the photos",
            r.status_code == 200 and 'id="live-long"' in r.get_data(as_text=True)
            and 'id="pick-parts"' in r.get_data(as_text=True)
            and f"PARTS_MAX = {m.RECEIPT_PARTS_MAX}" in r.get_data(as_text=True))

    # ------------------------------------------------------------------
    s.section("A backlog of six hundred")
    with Everything(reading={"receipts": [one("Gamm Vert", day(1), 15.30)], "unreadable": False}) as ev:
        resting = send(anon, token, photo()).get_json()["id"]
        work()
        conn = db()
        row = dict(conn.execute("SELECT * FROM receipt_snaps WHERE id = ?", (resting,)).fetchone())
        s.check("one waiting for its bank line has nothing to do meanwhile",
                m.receipt_next_step(conn, conn.execute(
                    "SELECT * FROM receipt_snaps WHERE id = ?", (resting,)).fetchone()) is None)
        old = (m.datetime.now(m.timezone.utc) - m.timedelta(days=30)).isoformat()
        cols = [c for c in row if c != "id"]
        for n in range(450):
            vals = dict(row, sha256=f"{row['sha256']}:rest{n}", received_at=old)
            conn.execute(f"INSERT INTO receipt_snaps ({', '.join(cols)}) VALUES "
                         f"({', '.join('?' * len(cols))})", [vals[c] for c in cols])
        conn.commit()
        conn.close()
        fresh = send(anon, token, photo()).get_json()["id"]
        conn = db()
        due = m.receipts_due(conn, limit=1000)
        conn.execute("DELETE FROM receipt_snaps WHERE sha256 LIKE ?", (row["sha256"] + ":rest%",))
        conn.commit()
        conn.close()
        s.check("a new photograph behind 450 older ones still waiting is read all the same",
                fresh in due, detail=f"{len(due)} due")

    # ------------------------------------------------------------------
    s.section("Reading the bank lines")
    with Everything() as ev:
        ev.pl.txns = [
            {"id": 9101, "date": day(3), "label": "CB ZZ ONE", "amount": "-10.00", "currency": "EUR",
             "attachment_required": True, "updated_at": "2026-01-01T00:00:00Z"},
            {"id": 9102, "date": day(3), "label": "CB ZZ TWO", "amount": "-20.00", "currency": "EUR",
             "attachment_required": True, "updated_at": "2026-01-01T00:00:00Z"},
            {"id": 9103, "date": day(3), "label": "VIR ZZ IN", "amount": "300.00", "currency": "EUR",
             "attachment_required": False, "customer": {"id": 4}},
        ]
        ev.pl.matched["9102"] = [{"id": 55}]
        conn = db()
        ok, counts = m.sync_pennylane_bank_lines(conn, since=today - m.timedelta(days=10))
        rows = {r["id"]: r for r in conn.execute(
            "SELECT * FROM pennylane_transactions WHERE id IN ('9101','9102','9103')")}
        conn.close()
        s.check("every page of lines is read, following Pennylane's cursor",
                ok and set(rows) == {"9101", "9102", "9103"}
                and len(ev.pl.asked("GET", r"/transactions")) == 2, detail=str(counts))
        s.check("and each line wanting a receipt is asked whether it has one",
                rows.get("9102") and rows["9102"]["matched_count"] == 1
                and rows["9101"]["matched_count"] == 0)
        s.check("money coming in is never a receipt's line", rows.get("9103")
                and rows["9103"]["customer_id"] == "4")
        r = oc.post("/admin/receipts/bank-sync", follow_redirects=True)
        s.check("the owner's button reads them too", r.status_code == 200
                and any("bank lines are read" in f for f in flashes(r)), detail=str(flashes(r)))
        conn = db()
        try:
            m.run_receipt_bank_sync_job(conn)
            ran = True
        except Exception as e:
            ran = repr(e)
        conn.close()
        s.check("the hourly job runs", ran is True, detail=str(ran))
    conn = db()
    try:
        m.run_receipt_bank_sync_job(conn)
        not_set_up = False
    except m.JobNotSetUp:
        not_set_up = True
    conn.close()
    s.check("and without Pennylane it says it is not set up, rather than failing",
            not_set_up)

    # ------------------------------------------------------------------
    s.section("The owner's pages")
    r = oc.get("/admin/receipts")
    text = visible_text(r.get_data(as_text=True))
    s.check("the receipts page opens, with what is connected and the camera links",
            r.status_code == 200 and "What is connected" in text and TAG in text)
    r = ec.get("/admin/receipts")
    s.check("and is the owner's, not the staff's", r.status_code == 403, detail=str(r.status_code))
    r = oc.get("/admin/receipts?who=you")
    s.check("it filters to the ones that need the owner", r.status_code == 200)
    r = oc.get("/admin/receipts/missing")
    s.check("the bank lines still wanting a receipt are listed", r.status_code == 200
            and "CB ZZ ONE" in r.get_data(as_text=True))
    conn = db()
    some = conn.execute("SELECT id FROM receipt_snaps WHERE vendor = 'Leroy Merlin'").fetchone()
    conn.close()
    sid = some["id"]
    r = oc.get(f"/admin/receipts/{sid}/photo")
    s.check("its photograph opens", r.status_code == 200
            and r.headers.get("Content-Type", "").startswith("image/jpeg"))
    r = oc.get(f"/admin/receipts/{sid}/photo?pdf=1")
    s.check("and its PDF", r.status_code == 200
            and r.headers.get("Content-Type", "").startswith("application/pdf"))
    with Everything() as ev:
        r = oc.post(f"/admin/receipts/{sid}/save", data={
            "vendor": "Leroy Merlin Foix", "spent_on": day(6), "total": "88,10", "tax": "14.68",
            "currency": "EUR", "description": "Paint"})
        row = snap(sid)
        s.check("the owner corrects what it says, a comma for a decimal point included",
                row["vendor"] == "Leroy Merlin Foix" and row["total"] == 88.10 and row["checked_at"])
        s.check("and a corrected name is filed again on OneDrive under it",
                row["onedrive_at"] is None)
        r = oc.post(f"/admin/receipts/{sid}/save", data={"vendor": "", "spent_on": "", "total": "x"},
                    follow_redirects=True)
        s.check("a correction with nothing in it saves nothing",
                snap(sid)["vendor"] == "Leroy Merlin Foix"
                and any("Nothing was saved" in f for f in flashes(r)))
        work()
        s.check("the old copy goes to the OneDrive bin, the new one is filed",
                ev.od.deleted and any("Leroy Merlin Foix" in p for p in ev.od.put))
        r = oc.post(f"/admin/receipts/{sid}/read-again", follow_redirects=True)
        s.check("a receipt the owner has checked is not read again over them",
                any("write over you" in f for f in flashes(r)))
        # Nothing goes to Pennylane but a receipt on its bank line (owner,
        # 11 Dec 2026): the button that sent one without a line is gone, and a
        # receipt marked so from before reaches Pennylane with no request.
        page = oc.get(f"/admin/receipts/{sid}").get_data(as_text=True)
        r = oc.post(f"/admin/receipts/{sid}/no-bank-line")
        s.check("there is no sending a receipt to Pennylane without its bank line",
                r.status_code == 404 and "without a bank line" not in visible_text(page),
                detail=str(r.status_code))
        asked = len(ev.pl.calls)
        conn = db()
        conn.execute("UPDATE receipt_snaps SET pl_no_bank = 1, bank_txn_id = NULL, pl_error = NULL, "
                     "pl_attempts = 0, next_try_at = NULL WHERE id = ?", (sid,))
        conn.commit()
        conn.close()
        work()
        m._receipt_pennylane_step(sid)
        row = snap(sid)
        s.check("and one marked so before is sent nowhere, not one request made",
                not row["pl_sent_at"] and not row["pl_invoice_id"] and len(ev.pl.calls) == asked,
                detail=str(ev.pl.calls[asked:])[:300])
        conn = db()
        ctx = m.receipt_context(conn)
        step_no_line = m.receipt_next_step(conn, snap(sid), ctx=ctx)
        # A bill still to pay used to go in before its payment, on a setting
        # still in the table from then: it waits for its bank line now.
        conn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('receipts_bills_early', '1')")
        conn.execute("UPDATE receipt_snaps SET pl_no_bank = 0, doc_kind = 'invoice', "
                     "payment_state = 'to_pay' WHERE id = ?", (sid,))
        conn.commit()
        ctx = m.receipt_context(conn)
        step_bill = m.receipt_next_step(conn, snap(sid), ctx=ctx)
        conn.execute("DELETE FROM app_settings WHERE key = 'receipts_bills_early'")
        conn.commit()
        conn.close()
        s.check("its next step is never Pennylane, nor a bill's still to pay with no bank line",
                ctx["pennylane_on"] and step_no_line != "pennylane" and step_bill != "pennylane",
                detail=f"{ctx['pennylane_on']} {step_no_line} {step_bill}")
        conn = db()
        conn.execute("UPDATE receipt_snaps SET pl_sent_at = ?, pl_error = NULL WHERE id = ?",
                     ("2026-10-20T10:00:00+00:00", sid))
        conn.commit()
        conn.close()
        r = oc.post(f"/admin/receipts/{sid}/save", data={"vendor": "X", "spent_on": day(1), "total": "1"},
                    follow_redirects=True)
        s.check("and once in Pennylane, it is changed there, not here",
                snap(sid)["vendor"] == "Leroy Merlin Foix"
                and any("already in Pennylane" in f for f in flashes(r)))
    conn = db()
    unread = conn.execute("SELECT id FROM receipt_snaps WHERE read_error = ? AND set_aside_at IS NULL",
                          (m.RECEIPT_UNREADABLE,)).fetchone()
    conn.close()
    if unread:
        r = oc.post(f"/admin/receipts/{unread['id']}/read-again")
        s.check("an unread one can be read again", snap(unread["id"])["read_error"] is None
                and snap(unread["id"])["read_attempts"] == 0)
        r = oc.post(f"/admin/receipts/{unread['id']}/retry")
        s.check("and its filing tried again now", r.status_code == 302)
        r = oc.post(f"/admin/receipts/{unread['id']}/set-aside", data={"why": "a duplicate"})
        s.check("set aside, with a reason", snap(unread["id"])["set_aside_why"] == "a duplicate")
        r = oc.post(f"/admin/receipts/{unread['id']}/set-aside")
        s.check("and put back", snap(unread["id"])["set_aside_at"] is None)
    r = oc.post("/admin/receipts/upload", data={
        "photos": [(io.BytesIO(photo()), "a.jpg"), (io.BytesIO(b"nope"), "b.jpg")]},
        content_type="multipart/form-data", follow_redirects=True)
    said = " ".join(flashes(r))
    s.check("photographs on a computer are taken in, and the one that was not is named",
            "Received 1 of 2" in said and "b.jpg" in said, detail=said)
    r = oc.post("/admin/receipts/upload", data={"photos": [(io.BytesIO(photo()), "c.jpg")]},
                content_type="multipart/form-data", follow_redirects=True)
    s.check("and one dropped on its own is taken in, saying so",
            'class="flash flash-success"' in r.get_data(as_text=True)
            and "Received" in " ".join(flashes(r)), detail=" ".join(flashes(r)))
    r = oc.post("/admin/receipts/settings", data={
        "receipts_email_to": "", "receipts_onedrive_user": "", "receipts_onedrive_folder": "Reçus/Gudanes",
        "receipts_bank_since": "", "receipts_days_before": "3", "receipts_days_after": "10",
        "receipts_wait_days": "7", "receipts_auto_pennylane": "1"})
    conn = db()
    s.check("the settings save", m.receipt_setting(conn, "receipts_onedrive_folder") == "Reçus/Gudanes"
            and m.receipt_setting(conn, "receipts_wait_days") == "7")
    conn.close()
    r = oc.post("/admin/receipts/settings", data={"receipts_email_to": "not an address"},
                follow_redirects=True)
    s.check("and refuse an email address that is not one",
            any("not an email address" in f for f in flashes(r)))

    # ------------------------------------------------------------------
    s.section("The house's library")

    def settings_now(**more):
        """The settings form as the page would send it, with `more` changed."""
        conn = db()
        form = {k: m.receipt_setting(conn, k) for k in m.RECEIPT_SETTING_DEFAULTS}
        conn.close()
        form.update(more)
        for box in ("receipts_auto_pennylane", "receipts_mail_on"):
            if form.get(box) != "1":
                form.pop(box, None)
        return form

    def place():
        conn = db()
        found = m.receipts_onedrive_place(conn)
        conn.close()
        return found

    def filed(sid, passes=6):
        for _n in range(passes):
            if snap(sid)["onedrive_at"]:
                break
            work()
        return snap(sid)

    with Everything(reading={"receipts": [one("Quincaillerie Rouge", day(2), 12.34)],
                             "unreadable": False}) as ev:
        sid = send(anon, token, photo()).get_json()["id"]
        first = filed(sid)
        s.check("without a library, a receipt is filed in a person's OneDrive",
                first["onedrive_at"] and ev.od.put_at
                and ev.od.put_at[-1].startswith("/users/") and ev.od.put_at[-1].endswith("/drive/root"),
                detail=str(ev.od.put_at[-1:]))

        r = oc.post("/admin/receipts/settings", follow_redirects=True,
                    data=settings_now(receipts_onedrive_library="https://example.com/Documents"))
        s.check("an address that is not SharePoint's saves nothing, saying what to copy",
                any("not a SharePoint address" in f and "Nothing was saved" in f for f in flashes(r))
                and not place()["folder"].startswith("/drives/"), detail=" ".join(flashes(r)))

        ev.od.by_link = ev.od.by_site = False
        r = oc.post("/admin/receipts/settings", follow_redirects=True,
                    data=settings_now(receipts_onedrive_library=LIBRARY_WEB + "/Forms/AllItems.aspx"))
        said = " ".join(flashes(r))
        s.check("a library Microsoft will not open saves nothing, in Microsoft's words both ways",
                "Nothing was saved" in said and "as a link: Microsoft answered 403" in said
                and "by the site: Microsoft answered 403" in said
                and not place()["folder"].startswith("/drives/"), detail=said)

        ev.od.by_link = True
        # Filed before the place could change, with no drive written down --
        # every receipt filed before 11 Dec 2026 -- and whose OneDrive changes
        # in the same save: the old copy is still where it was.
        conn = db()
        conn.execute("UPDATE receipt_snaps SET onedrive_drive = NULL WHERE id = ?", (sid,))
        conn.commit()
        conn.close()
        r = oc.post("/admin/receipts/settings", follow_redirects=True,
                    data=settings_now(receipts_onedrive_library=LIBRARY_WEB + "/Forms/AllItems.aspx",
                                      receipts_onedrive_user="zzlib-next@example.invalid"))
        said = unescape(" ".join(flashes(r)))
        lib = place()
        s.check("the library is found from the browser's address, its list page taken off",
                ev.od.links and ev.od.links[-1] == LIBRARY_WEB
                and lib["folder"] == "/drives/b!zz-drive/items/zz-root", detail=f"{ev.od.links[-1:]} {lib}")
        s.check("and called what Explorer calls it",
                lib["label"] == "Château de Gudanes - Documents", detail=lib["label"])
        s.check("the owner is told receipts go there now, and the ones already filed are moving",
                "filed in Château de Gudanes - Documents from now on" in said
                and "already filed are being moved there" in said
                and "recycle bin of" in said and "'s OneDrive" in said, detail=said)
        waiting = snap(sid)
        s.check("one already filed waits to be filed again, remembering where its copy is",
                waiting["onedrive_at"] is None and waiting["onedrive_drive"] == first["onedrive_drive"]
                and waiting["onedrive_item_id"] == first["onedrive_item_id"],
                detail=f"{waiting['onedrive_at']} {waiting['onedrive_drive']}")
        deleted_before = len(ev.od.deleted)
        moved = filed(sid)
        s.check("it is filed in the library, under the same folders",
                moved["onedrive_at"] and moved["onedrive_drive"] == "/drives/b!zz-drive"
                and any(at == "/drives/b!zz-drive/items/zz-root" and "Quincaillerie Rouge 12.34" in p
                        for at, p in zip(ev.od.put_at, ev.od.put))
                and moved["onedrive_path"].split("/")[-1].startswith(f"{day(2)} Quincaillerie Rouge"),
                detail=f"{moved['onedrive_drive']} {moved['onedrive_path']}")
        s.check("and its old copy goes to the bin of the OneDrive it was in, not the library's",
                f"{m.GRAPH_BASE_URL}{first['onedrive_drive']}/items/{first['onedrive_item_id']}"
                in ev.od.deleted[deleted_before:] and "zzlib-next" not in " ".join(ev.od.deleted),
                detail=str(ev.od.deleted[deleted_before:]))
        page = oc.get(f"/admin/receipts/{sid}").get_data(as_text=True)
        s.check("its page links to the file where it is now",
                moved["onedrive_web_url"] and f'href="{moved["onedrive_web_url"]}"' in page)
        r = oc.post("/admin/receipts/settings", follow_redirects=True,
                    data=settings_now(receipts_onedrive_library=LIBRARY_WEB + "/Forms/AllItems.aspx"))
        s.check("saving the settings again asks Microsoft nothing and moves nothing",
                ev.od.links.count(LIBRARY_WEB) == 2 and not any("being moved" in f for f in flashes(r))
                and snap(sid)["onedrive_at"], detail=" ".join(flashes(r)))

        # Asked by the site, when the app may not use links: down to a folder.
        ev.od.by_link, ev.od.by_site = False, True
        folder_view = (f"https://{LIBRARY_HOST}/sites/Chateau/Shared%20Documents/Forms/AllItems.aspx"
                       "?id=%2Fsites%2FChateau%2FShared%20Documents%2FCompta&viewid=zz")
        r = oc.post("/admin/receipts/settings", follow_redirects=True,
                    data=settings_now(receipts_onedrive_library=folder_view))
        lib = place()
        s.check("a folder opened in the browser is found by its site when the link is refused",
                lib["folder"] == "/drives/b!zz-drive/items/zz-compta"
                and lib["label"].endswith("› Compta"), detail=f"{lib} {' '.join(flashes(r))}")
        before = snap(sid)
        deleted_before = len(ev.od.deleted)
        again = filed(sid)
        s.check("moved from the library into the folder, the library's copy to the library's bin",
                again["onedrive_at"] and ev.od.put_at[-1] == "/drives/b!zz-drive/items/zz-compta"
                and any(x[len(m.GRAPH_BASE_URL):] ==
                        f"/drives/b!zz-drive/items/{before['onedrive_item_id']}"
                        for x in ev.od.deleted[deleted_before:]),
                detail=str(ev.od.deleted[deleted_before:]))
        r = oc.post("/admin/receipts/settings", follow_redirects=True,
                    data=settings_now(receipts_onedrive_library=f"https://{LIBRARY_HOST}/sites/Chateau/"
                                                                 "Shared%20Documents/Menu.pdf"))
        s.check("a file is not a place to file receipts",
                any("that is a file" in f for f in flashes(r))
                and place()["folder"].endswith("/zz-compta"), detail=" ".join(flashes(r)))

        r = oc.post("/admin/receipts/settings", follow_redirects=True,
                    data=settings_now(receipts_onedrive_library=""))
        s.check("emptied, receipts go back to the person's OneDrive, and move back",
                place()["folder"] == "/users/zzlib-next@example.invalid/drive/root"
                and any("being moved there" in f for f in flashes(r))
                and filed(sid)["onedrive_drive"] == "/users/zzlib-next@example.invalid/drive",
                detail=" ".join(flashes(r)))
        setting("receipts_onedrive_user", "")

    # ------------------------------------------------------------------
    s.section("The owner home")
    conn = db()
    with m.app.test_request_context("/"):
        warned = [w for w in m.owner_home_warnings(conn, today) if "receipt" in w["title"]]
    conn.close()
    s.check("receipts that need the owner are on the owner home", warned
            and warned[0]["href"].endswith("who=you"), detail=str(warned))

    # ------------------------------------------------------------------
    s.section("Switched off")
    conn = db()
    link_id = conn.execute("SELECT id FROM receipt_links WHERE label = ?",
                           (TAG + " Mum's iPhone",)).fetchone()["id"]
    conn.close()
    r = oc.post(f"/admin/receipts/links/{link_id}/off")
    s.check("the owner switches a link off", r.status_code == 302)
    r = anon.get(f"/r/{token}")
    s.check("and its page says so", r.status_code == 404
            and "switched off" in r.get_data(as_text=True))
    s.check("and it takes no more photographs", send(anon, token, photo()).status_code == 404)
    s.check("and tells the phone nothing more", anon.get(f"/r/{token}/recent").status_code == 404)

    # ------------------------------------------------------------------
    s.section("The arithmetic")
    lines = lambda total, tax: m.receipt_invoice_lines({"total": total, "tax": tax, "description": None, "vendor": "X"})  # noqa: E731
    s.check("5.5% is FR_55, as Pennylane spells it", lines(10.55, 0.55)[0][0]["vat_rate"] == "FR_55")
    s.check("2.1% is FR_21", lines(10.21, 0.21)[0][0]["vat_rate"] == "FR_21")
    s.check("10% is FR_100", lines(11.00, 1.00)[0][0]["vat_rate"] == "FR_100")
    s.check("a till mixing rates goes as mixed, at the VAT it states",
            lines(30.00, 3.00)[0][0]["vat_rate"] == "mixed" and lines(30.00, 3.00)[1] == 3.00)
    s.check("no VAT shown is none, never a rate assumed",
            lines(9.00, None)[0][0]["vat_rate"] == "exempt" and lines(9.00, None)[1] == 0.0)
    img = Image.new("RGB", (1000, 500), (255, 255, 255))
    whole = Image.open(io.BytesIO(m.receipt_crop(img, None)))
    pixels = Image.open(io.BytesIO(m.receipt_crop(img, {"left": 100, "top": 50, "right": 300, "bottom": 250},
                                                  small_size=(500, 250))))
    s.check("a missing box keeps the whole photograph rather than guessing", whole.size == (1000, 500))
    s.check("a box given in the reader's pixels is read as pixels",
            abs(pixels.size[0] - (0.4 + 0.06) * 1000) <= 2, detail=str(pixels.size))
    s.check("a shop's name is found in a bank's label",
            m.receipt_name_matches("Carrefour Market", "CB CARREFOUR MKT 12/11")
            and not m.receipt_name_matches("Carrefour Market", "CB LECLERC"))

    cleanup()
    return s


if __name__ == "__main__":
    print(run().report())
