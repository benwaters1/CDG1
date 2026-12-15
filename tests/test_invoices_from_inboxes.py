# -*- coding: utf-8 -*-
"""Invoices from the inboxes: read, taken in, tagged green, and the app's own mail left alone.

The owner's words, 9 December 2026: "make sure it ignores stuff it sends
itself i.e. from the app -- if it's an email invoice not a pdf it creates a pdf
of the email and uploads it -- tag the email a colour like green which means
it's on Pennylane -- file emails in folders automatically". WHAT IS WORTH
TESTING, and why:

  THE APP'S OWN MAIL IS NEVER READ AS AN INVOICE. The app emails accounts a
  receipt it could not match, with the receipt attached. Read back in, that is
  a second copy of the receipt, in the books twice. Every letter the app sends
  now carries a header saying so; what it sent before the header is known by
  its own record of sending it. A house address is NOT the app: the owner
  forwarding a supplier's invoice from reservations@ is the very mail this is
  for, and skipping it would lose an invoice without a word.

  AN EMAIL THAT IS THE INVOICE BECOMES A PDF. Every word of it, the total
  beside its label, and no remote picture fetched (a tracking pixel tells the
  sender the house opened it).

  TAGGED ONLY WHEN IT IS TRUE. Green "On Pennylane" goes on when every
  document from the email is in Pennylane -- not when it was read, not when
  one of two is. Then, if the owner named a folder, it is filed by year.

  WHAT IT SKIPPED CAN BE READ. Every email looked at is written down with
  what it was and why, on a page of its own.

NOTHING HERE REACHES MICROSOFT, ANTHROPIC OR RESEND. The harness blocks them;
each check stands in its own and puts the blocked one back.
"""
import base64
import io
import json
import re

from _harness import Suite, clients, db, flashes
import _harness
from test_receipts_from_a_phone import real_pdf
import secrets
from PIL import Image, ImageDraw

m = _harness.m
BOX = "zzinvoices@example.invalid"
GUEST = "zz.guest.invoices@example.invalid"
OTHER_BOX = "zzinvoices-two@example.invalid"

ORDER_HTML = """<html><head><style>.x{color:red}</style></head><body>
<table width="100%"><tr><td><img src="https://tracker.example.invalid/pixel.gif" width="1" height="1">
<table><tr><td><h2>Merci pour votre commande&nbsp;!</h2>
<p>Bonjour Château de Gudanes,<br>Votre commande n° 402-1234567 a été expédiée.</p></td></tr></table>
<table><tr><th>Article</th><th>Qté</th><th>Prix TTC</th></tr>
<tr><td>Draps en lin lavé 240×260</td><td>4</td><td>356,00&nbsp;€</td></tr>
<tr><td>Taies d’oreiller</td><td>8</td><td>96,00 €</td></tr>
<tr><td><b>Total HT</b></td><td></td><td>376,67 €</td></tr>
<tr><td><b>TVA 20 %</b></td><td></td><td>75,33 €</td></tr>
<tr><td><b>Total TTC</b></td><td></td><td><b>452,00 €</b></td></tr></table>
</td></tr></table><script>document.write('SECRET-SCRIPT')</script></body></html>"""


def pdf_text(data):
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(data)
    return "\n".join(doc[i].get_textpage().get_text_range() for i in range(len(doc)))


class FakeGraph:
    """One or two mailboxes as Microsoft would answer for them."""

    def __init__(self):
        self.boxes = {BOX: [], OTHER_BOX: []}
        self.files = {}           # (message id, attachment id) -> bytes
        self.categories = {}      # message id -> list
        self.master = {BOX: [], OTHER_BOX: []}
        self.folders = {}         # (mailbox, parent or None, name) -> id
        self.moved = []
        self.patched = []
        self.fail_message = set()
        self.refuse_patch = False
        self.flags = {}           # message id -> Outlook's flagStatus
        self.flag_calls = []
        self.last_error = None

    def add(self, box, mid, subject, sender, *, html=None, text=None, files=(), headers=(),
            when="2026-12-01T09:00:00Z", internet_id=None, inline=False):
        self.boxes[box].append({
            "id": mid, "internetMessageId": internet_id or f"<{mid}@example.invalid>",
            "receivedDateTime": when, "subject": subject,
            "from": {"emailAddress": {"address": sender, "name": sender.split("@")[0]}},
            # Microsoft says an email has no attachments when every file in
            # it is inline -- as every photo from iPhone Mail is.
            "hasAttachments": bool(files) and not inline,
            "internetMessageHeaders": [{"name": k, "value": v} for k, v in headers],
            "_body": {"contentType": "html" if html else "text", "content": html or text or ""},
            "_files": [{"@odata.type": "#microsoft.graph.fileAttachment", "id": f"a{i}",
                        "name": name, "contentType": ctype, "size": len(data),
                        "isInline": inline}
                       for i, (name, ctype, data) in enumerate(files)],
        })
        for i, (_name, _ctype, data) in enumerate(files):
            self.files[(mid, f"a{i}")] = data

    def _msg(self, box, mid):
        return next((x for x in self.boxes.get(box, []) if x["id"] == mid), None)

    def get(self, path, token, params=None, headers=None):
        params = params or {}
        hit = re.fullmatch(r"/users/([^/]+)/mailFolders/inbox/messages", path)
        if hit:
            return {"value": [{k: v for k, v in x.items() if not k.startswith("_")}
                              for x in sorted(self.boxes[hit.group(1)],
                                              key=lambda x: x["receivedDateTime"])]}
        hit = re.fullmatch(r"/users/([^/]+)/messages/([^/]+)/attachments/([^/]+)", path)
        if hit:
            data = self.files.get((hit.group(2), hit.group(3)))
            return {"contentBytes": base64.b64encode(data).decode()} if data else None
        hit = re.fullmatch(r"/users/([^/]+)/messages/([^/]+)/attachments", path)
        if hit:
            msg = self._msg(hit.group(1), hit.group(2))
            return {"value": msg["_files"]} if msg else None
        hit = re.fullmatch(r"/users/([^/]+)/messages/([^/]+)", path)
        if hit:
            if hit.group(2) in self.fail_message:
                self.last_error = "Microsoft said 503"
                return None
            msg = self._msg(hit.group(1), hit.group(2))
            if "internetMessageHeaders" in params.get("$select", ""):
                return {k: v for k, v in msg.items() if not k.startswith("_")} if msg else None
            if "categories" in params.get("$select", ""):
                return {"categories": self.categories.get(hit.group(2), [])}
            return {"body": msg["_body"], "toRecipients": [{"emailAddress": {"address": hit.group(1)}}],
                    "from": msg["from"], "subject": msg["subject"],
                    "receivedDateTime": msg["receivedDateTime"]}
        hit = re.fullmatch(r"/users/([^/]+)/outlook/masterCategories", path)
        if hit:
            return {"value": self.master[hit.group(1)]}
        hit = re.fullmatch(r"/users/([^/]+)/mailFolders(?:/([^/]+)/childFolders)?", path)
        if hit:
            name = re.search(r"displayName eq '(.*)'", params.get("$filter", "")).group(1)
            fid = self.folders.get((hit.group(1), hit.group(2), name))
            return {"value": [{"id": fid}] if fid else []}
        self.last_error = f"not expected: {path}"
        return None

    def send(self, method, path, token, body=None, headers=None):
        hit = re.fullmatch(r"/users/([^/]+)/outlook/masterCategories", path)
        if hit and method == "POST":
            self.master[hit.group(1)].append(body)
            return 201, body, None
        hit = re.fullmatch(r"/users/([^/]+)/messages/([^/]+)", path)
        if hit and method == "PATCH":
            if self.refuse_patch:
                return 403, None, "Access is denied (403)"
            if "flag" in body:
                self.flags[hit.group(2)] = body["flag"]["flagStatus"]
                self.flag_calls.append(hit.group(2))
                return 200, {}, None
            self.categories[hit.group(2)] = body["categories"]
            self.patched.append(hit.group(2))
            return 200, {}, None
        hit = re.fullmatch(r"/users/([^/]+)/mailFolders(?:/([^/]+)/childFolders)?", path)
        if hit and method == "POST":
            fid = f"folder-{len(self.folders) + 1}"
            self.folders[(hit.group(1), hit.group(2), body["displayName"])] = fid
            return 201, {"id": fid}, None
        hit = re.fullmatch(r"/users/([^/]+)/messages/([^/]+)/move", path)
        if hit and method == "POST":
            self.moved.append((hit.group(2), body["destinationId"]))
            return 201, {}, None
        return 404, None, f"not expected: {method} {path}"


class Inboxes:
    """Microsoft and the email sorter stood in, the reader switched on."""

    def __init__(self, graph, sorter=None):
        self.graph, self.sorter, self.sorted = graph, sorter, []

    def __enter__(self):
        self._saved = {k: getattr(m, k) for k in (
            "graph_enabled", "get_graph_token", "graph_get", "graph_mailbox_write",
            "graph_last_error",
            "triage_invoice_mail", "wake_receipt_worker")}
        m.graph_enabled = lambda: True
        m.get_graph_token = lambda: "zz-token"
        m.graph_get = self.graph.get
        m.graph_mailbox_write = self.graph.send
        m.graph_last_error = lambda: self.graph.last_error
        m.wake_receipt_worker = lambda: None

        def sort(subject, sender, text, files):
            self.sorted.append(subject)
            return self.sorter(subject, sender, text, files) if self.sorter else None
        m.triage_invoice_mail = sort
        return self

    def __exit__(self, *exc):
        for k, v in self._saved.items():
            setattr(m, k, v)
        return False


def setting(key, value):
    conn = db()
    conn.execute("INSERT INTO app_settings (key, value) VALUES (?, ?) "
                 "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
    conn.commit()
    conn.close()


def seen(mid, box=BOX):
    conn = db()
    row = conn.execute("SELECT * FROM receipt_mail_seen WHERE mailbox = ? AND message_id = ?",
                       (box, mid)).fetchone()
    conn.close()
    return row


def snaps_of(mid, box=BOX):
    conn = db()
    rows = conn.execute("SELECT * FROM receipt_snaps WHERE mail_box = ? AND mail_id = ?",
                        (box, mid)).fetchall()
    conn.close()
    return rows


def cleanup():
    conn = db()
    conn.execute("DELETE FROM receipt_snaps WHERE mail_box IN (?, ?)", (BOX, OTHER_BOX))
    conn.execute("DELETE FROM receipt_mail_seen WHERE mailbox IN (?, ?)", (BOX, OTHER_BOX))
    # Every receipts setting, as the receipts suite clears them: what is left
    # over from one suite is never a setting the next one meant.
    conn.execute("DELETE FROM app_settings WHERE key LIKE 'receipts_%'")
    conn.execute("DELETE FROM mail_log WHERE to_address IN (?, ?)", (BOX, OTHER_BOX))
    conn.execute("DELETE FROM guests WHERE email = ?", (GUEST,))
    # The settings saved here name these test inboxes in the audit log;
    # test_stale_mail reads the whole log for test addresses afterwards.
    conn.execute("DELETE FROM audit_log WHERE action = 'receipt_settings_changed' "
                 "AND details LIKE '%zzinvoices%'")
    conn.commit()
    conn.close()


def run_job():
    conn = db()
    try:
        with m.app.test_request_context("/"):
            return m.run_receipt_mail_job(conn)
    finally:
        conn.close()


def run():
    s = Suite("Invoices from the inboxes")
    oc, ec, _owner, _emp = clients()
    cleanup()
    # Filing in folders has its own suite (test_accounts_inbox_folders),
    # with a stand-in Microsoft that keeps emails in folders; this one's
    # does not.
    setting("receipts_mail_sort", "0")

    # ------------------------------------------------------------------
    s.section("Every letter the app sends says so")
    asked = {}

    class Answer:
        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False

        def read(self):
            return b'{"id": "zz-resend"}'

    def post(req, timeout=None):
        asked["payload"] = json.loads(req.data.decode("utf-8"))
        return Answer()
    saved = m.urlopen
    m.urlopen = post
    try:
        _harness.REAL_SEND_EMAIL_VIA_RESEND("reader.zzinv@example.invalid", "Hello", "Words")
    finally:
        m.urlopen = saved
    s.check("through Resend, with the header that says it is the app's",
            (asked.get("payload") or {}).get("headers", {}).get(m.APP_MAIL_HEADER) == "app",
            detail=str((asked.get("payload") or {}).get("headers")))

    class Smtp:
        def __init__(self, *_a, **_kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False

        def starttls(self, **_kw):
            pass

        def login(self, *_a):
            pass

        def send_message(self, msg):
            asked["smtp"] = msg
    saved = (m.resend_enabled, m.email_enabled, m.smtplib.SMTP)
    m.resend_enabled, m.email_enabled, m.smtplib.SMTP = (lambda: False), (lambda: True), Smtp
    try:
        m.send_email("reader.zzinv@example.invalid", "Hello", "Words", keep=False, log=False,
                     despite_switch="the suite's own test of the transport")
    finally:
        m.resend_enabled, m.email_enabled, m.smtplib.SMTP = saved
    s.check("and through the mail server, the same",
            asked.get("smtp") is not None and asked["smtp"][m.APP_MAIL_HEADER] == "app")

    # ------------------------------------------------------------------
    s.section("An email that is the invoice, as a PDF")
    pdf = m.email_to_pdf({"from": "Linge de Maison <commandes@example.invalid>", "to": BOX,
                          "date": "1 Dec 2026, 10:00", "subject": "Votre commande 402-1234567",
                          "mailbox": BOX}, html=ORDER_HTML)
    text = pdf_text(pdf)
    flat = " ".join(text.split())
    s.check("it is a PDF", pdf.startswith(b"%PDF"))
    s.check("headed by who sent it, when, and to which inbox",
            "commandes@example.invalid" in text and "1 Dec 2026" in text and BOX in text)
    s.check("with every word, French accents and the euro sign kept",
            "Château de Gudanes" in text and "expédiée" in text and "€" in text, detail=flat[:300])
    s.check("and the total beside its label, as the table had it",
            re.search(r"Total TTC\s+452,00\s*€", flat) is not None, detail=flat[-200:])
    s.check("never the page's script", "SECRET-SCRIPT" not in text)
    s.check("a plain-text email is drawn too",
            "Montant : 89,90" in pdf_text(m.email_to_pdf({"subject": "Facture"},
                                                          text="Bonjour,\n\nMontant : 89,90 €")))
    # A table can break between its rows but never inside one, and one email
    # on 11 Dec had a layout cell taller than a page: the PDF would not draw,
    # and the inbox reader stopped on that email every hour.
    terms = " ".join(f"Clause {i} of the terms, which go on and on." for i in range(400))
    tall = "".join(f"<tr><td>Item {i}</td><td>{terms if i == 3 else 'Total 12,00 EUR'}</td></tr>"
                   for i in range(6))
    try:
        pdf = m.email_to_pdf({"from": "x@example.invalid", "subject": "Conditions"},
                             html=f"<table>{tall}</table>")
        lines = pdf_text(pdf).splitlines()
        flat = " ".join(" ".join(lines).split())
    except Exception as e:
        lines, flat = [], f"{type(e).__name__}: {str(e)[:200]}"
    s.check("an email with a table cell taller than a page is still drawn, every word kept",
            "Clause 0 of the terms" in flat and "Clause 399 of the terms" in flat,
            detail=flat[:200])
    # On one line, as a row puts them: laid out one after the other they
    # would read the same once the lines are run together.
    s.check("and the rows either side of it stay rows, each figure beside its label",
            all(any(f"Item {i}" in ln and "Total 12,00 EUR" in ln for ln in lines) for i in (2, 5)),
            detail=" | ".join(ln for ln in lines if "Item" in ln)[:200])
    try:
        flat = " ".join(pdf_text(m.email_to_pdf(
            {"from": "x@example.invalid", "subject": "To everyone",
             "to": ", ".join(f"guest{i}@example.invalid" for i in range(900))},
            text="Facture 12,00 €")).split())
    except Exception as e:
        flat = f"{type(e).__name__}: {str(e)[:200]}"
    s.check("and so is one sent to more people than fit on a page",
            "guest899@example.invalid" in flat and "Facture 12,00" in flat, detail=flat[:200])

    # ------------------------------------------------------------------
    s.section("Reading an inbox")
    g = FakeGraph()
    invoice_pdf = real_pdf(1)
    g.add(BOX, "m-app-new", "Receipt to look at: Carrefour 43,20", "notices@example.invalid",
          files=[("receipt.pdf", "application/pdf", real_pdf(1))],
          headers=[(m.APP_MAIL_HEADER, "app")], when="2026-12-01T08:00:00Z")
    g.add(BOX, "m-app-domain", "A booking", "letters@send.chateaugudanes.com",
          text="Total 120,00", when="2026-12-01T08:05:00Z")
    g.add(BOX, "m-app-old", "Receipt: Leclerc 12,40", "accounts-copy@example.invalid",
          files=[("leclerc.pdf", "application/pdf", real_pdf(1))], when="2026-12-01T08:10:00Z")
    g.add(BOX, "m-supplier", "Facture FA-118", "compta@bricomarche.example.invalid",
          text="Veuillez trouver ci-joint notre facture.", when="2026-12-01T09:00:00Z",
          files=[("FA-118.pdf", "application/pdf", invoice_pdf),
                 ("logo.png", "image/png", b"\x89PNG" + b"0" * 2000)])
    g.add(BOX, "m-order", "Votre commande 402-1234567", "commandes@linge.example.invalid",
          html=ORDER_HTML, when="2026-12-01T10:00:00Z")
    g.add(BOX, "m-news", "Les nouveautés de décembre", "news@linge.example.invalid",
          html="<p>Découvrez nos nouveautés</p>", when="2026-12-01T11:00:00Z")
    g.add(BOX, "m-forward", "TR: Facture FA-119", "reservations@chateaugudanes.com",
          files=[("FA-119.pdf", "application/pdf", real_pdf(1))], when="2026-12-01T12:00:00Z")
    # The old one the app sent before the header: its own record of sending it.
    conn = db()
    conn.execute("INSERT INTO mail_log (to_address, subject, status, created_at) VALUES (?, ?, 'sent', ?)",
                 (BOX, "Receipt: Leclerc 12,40", "2026-12-01T08:09:30+00:00"))
    conn.commit()
    conn.close()

    def sorter(subject, sender, text, files):
        if "nouveautés" in subject:
            return {"why": "a newsletter", "bought": False, "holds": "none", "attachments": []}
        if files:
            return {"why": "a supplier's invoice", "bought": True, "holds": "attachments",
                    "attachments": [f["name"] for f in files if f["name"].endswith(".pdf")]}
        return {"why": "an order confirmation", "bought": True, "holds": "email", "attachments": []}

    with Inboxes(g, sorter) as ib:
        try:
            run_job()
            s.check("switched off, it reads nothing", False, detail="the job ran while off")
        except m.JobNotSetUp as e:
            s.check("switched off, it reads nothing", not ib.sorted and "switched off" in str(e),
                    detail=str(e))
        setting("receipts_mail_on", "1")
        setting("receipts_mail_boxes", BOX)
        setting("receipts_mail_since", "2026-11-01")
        said = run_job()
    s.check("then it reads the inbox", "7 looked at" in said, detail=said)
    s.check("an email with the app's header is the app's, and is not even sorted",
            seen("m-app-new")["outcome"] == "ours" and not snaps_of("m-app-new")
            and "Receipt to look at: Carrefour 43,20" not in ib.sorted)
    s.check("nor is one from the domain only the app sends from",
            seen("m-app-domain")["outcome"] == "ours")
    s.check("and one the app sent before the header is known by its own record of sending it",
            seen("m-app-old")["outcome"] == "ours" and not snaps_of("m-app-old"),
            detail=str(dict(seen("m-app-old"))))
    sup = snaps_of("m-supplier")
    s.check("a supplier's attached invoice is taken in, as it is",
            len(sup) == 1 and sup[0]["source"] == "mail" and sup[0]["filename"].endswith(".pdf"),
            detail=str([dict(r) for r in sup])[:200])
    s.check("and its logo is not", seen("m-supplier")["documents"] == 1)
    order = snaps_of("m-order")
    stored = open(m.os.path.join(m.UPLOAD_DIR, order[0]["filename"]), "rb").read() if order else b""
    s.check("an email that is itself the invoice is taken in as a PDF of itself",
            len(order) == 1 and stored.startswith(b"%PDF") and "452,00" in pdf_text(stored),
            detail=str(len(order)))
    s.check("a newsletter is left alone, saying why",
            seen("m-news")["outcome"] == "not_a_bill" and seen("m-news")["why"] == "a newsletter")
    s.check("an invoice forwarded from a house address IS read: a house address is not the app",
            len(snaps_of("m-forward")) == 1, detail=str(dict(seen("m-forward"))))

    # Run again: nothing is read twice.
    with Inboxes(g, sorter) as ib:
        run_job()
    s.check("run again, nothing is read twice", ib.sorted == [], detail=str(ib.sorted))

    # A guest writing to accounts about their bill: left alone before anything
    # is fetched, and its subject not kept. The privacy notice says so.
    conn = db()
    conn.execute("INSERT INTO guests (name, email, created_at) VALUES (?, ?, ?)",
                 ("Zz Guest Invoices", GUEST, "2026-11-01T10:00:00+00:00"))
    conn.commit()
    conn.close()
    g.add(BOX, "m-guest", "ZZ ma facture du séjour", GUEST.upper(),
          text="Bonjour, pourriez-vous m'envoyer la facture ? Montant 450,00 €",
          files=[("devis.pdf", "application/pdf", real_pdf(1))], when="2026-12-01T13:00:00Z")
    fetched = []
    real_get = g.get
    def watched_get(path, *a, **k):
        if "m-guest" in path:
            fetched.append(path)
        return real_get(path, *a, **k)
    g.get = watched_get
    with Inboxes(g, sorter) as ib:
        run_job()
    g.get = real_get
    row = seen("m-guest")
    s.check("an email from a guest is left alone", row and row["outcome"] == "guest"
            and not snaps_of("m-guest"), detail=str(dict(row) if row else None))
    s.check("before anything of it is fetched, and it is never sent to be sorted",
            fetched == [] and not any("facture du séjour" in x for x in ib.sorted),
            detail=f"{fetched} {ib.sorted}")
    s.check("and its subject is not kept", row and row["subject"] is None)

    # Read again in a second inbox the same email went to.
    g.add(OTHER_BOX, "m-supplier-copy", "Facture FA-118", "compta@bricomarche.example.invalid",
          files=[("FA-118.pdf", "application/pdf", invoice_pdf)], when="2026-12-01T09:00:00Z",
          internet_id="<m-supplier@example.invalid>")
    setting("receipts_mail_boxes", f"{BOX}, {OTHER_BOX}")
    with Inboxes(g, sorter):
        run_job()
    s.check("the same email in a second inbox is not taken in twice",
            seen("m-supplier-copy", OTHER_BOX)["outcome"] == "elsewhere"
            and not snaps_of("m-supplier-copy", OTHER_BOX))
    setting("receipts_mail_boxes", BOX)

    # ------------------------------------------------------------------
    s.section("Not an invoice, wherever its words are")
    # 11 Dec 2026, the real accounts inbox: the sorter put "email" on alerts,
    # newsletters and payment reminders -- the email being where the words
    # were -- while writing in the same answer that each was not an invoice,
    # and every one was taken in. 15 of the first 40.
    g.add(BOX, "m-alert", "Your organization has used 75% of its usage credits",
          "no-reply@usage.example.invalid", text="You have used 75% of this month's credits.",
          when="2026-12-01T14:00:00Z")
    g.add(BOX, "m-reminder", "Action required: pay your past due invoice",
          "billing@cloud.example.invalid", text="Invoice G1849 for AUD 20.86 is past due.",
          when="2026-12-01T14:05:00Z")
    g.add(BOX, "m-renewed", "You've renewed your subscription", "billing@cloud.example.invalid",
          text="Thanks for renewing Apps for business, 25 licences.", when="2026-12-01T14:10:00Z")

    def said_not_but_filed_as_email(subject, sender, text, files):
        if "renewed" in subject:
            return {"why": "a renewal confirmation", "bought": True, "holds": "email",
                    "attachments": []}
        return {"why": "an alert, not an invoice", "bought": False, "holds": "email",
                "attachments": []}

    with Inboxes(g, said_not_but_filed_as_email):
        run_job()
    alert = seen("m-alert")
    s.check("an email the sorter says is no purchase is not taken in, wherever it says its words are",
            alert is not None and alert["outcome"] == "not_a_bill" and not snaps_of("m-alert")
            and alert["why"] == "an alert, not an invoice", detail=str(dict(alert or {})))
    reminder = seen("m-reminder")
    s.check("nor a reminder about a bill, though it names the amount",
            reminder is not None and reminder["outcome"] == "not_a_bill"
            and not snaps_of("m-reminder"), detail=str(dict(reminder or {})))
    renewed = seen("m-renewed")
    s.check("an email taken as its own invoice must state an amount: one with none is left, saying so",
            renewed is not None and renewed["outcome"] == "not_a_bill" and not snaps_of("m-renewed")
            and "states no amount" in (renewed["why"] or ""), detail=str(dict(renewed or {})))

    s.section("What the sorter is asked")
    props = list(m.RECEIPT_MAIL_TRIAGE_SCHEMA["properties"])
    s.check("whether it is a purchase is asked on its own, and must be answered",
            "bought" in props and "bought" in m.RECEIPT_MAIL_TRIAGE_SCHEMA["required"]
            and m.RECEIPT_MAIL_TRIAGE_SCHEMA["properties"]["bought"]["type"] == "boolean",
            detail=str(props))
    s.check("after the why, so the answer follows the reasoning instead of coming first",
            props.index("why") < props.index("bought") < props.index("holds"), detail=str(props))
    told = m.RECEIPT_MAIL_TRIAGE_SYSTEM
    s.check("and it is told what is not one: alerts, reminders, declined cards, quotes, terms",
            all(w in told for w in ("alert", "reminder", "declined", "devis",
                                    "terms and conditions")))
    s.check("and to name only the invoice when the receipt for it comes too",
            "name only the invoice" in told)

    s.section("The reader's door into a mailbox opens nowhere else")
    # The writer underneath is stood in, so a door left open is a red check
    # here rather than a request to Microsoft.
    written = []
    real_write = m._graph_write
    m._graph_write = lambda method, path, *a, **k: written.append((method, path)) or (204, None, None)
    try:
        status, _body, why = m.graph_mailbox_write("PATCH", f"/users/{BOX}/events/abc", "zz-token",
                                                   {"subject": "x"})
        s.check("a calendar event is refused before anything is sent",
                status == 0 and "not a mailbox write" in (why or "") and not written,
                detail=f"{why} {written}")
        status, _body, why = m.graph_mailbox_write("POST", f"/users/{BOX}/sendMail", "zz-token", {})
        s.check("and so is sending mail", status == 0 and not written, detail=f"{why} {written}")
        status, _body, why = m.graph_mailbox_write(
            "PATCH", f"/users/{BOX}/messages/abc", "zz-token", {"categories": ["On Pennylane"]})
        s.check("while tagging an email goes through",
                status == 204 and written == [("PATCH", f"/users/{BOX}/messages/abc")],
                detail=f"{status} {written}")
    finally:
        m._graph_write = real_write

    s.section("Where the sorter cannot be asked")
    files = [{"name": "f.pdf", "kind": "pdf", "type": "application/pdf", "size": 9000}]
    s.check("an attached PDF is read", m.receipt_mail_guess("Hello", "", files)["holds"] == "attachments")
    s.check("an email whose words are an invoice's is drawn as one",
            m.receipt_mail_guess("Votre facture", "Montant total : 89,90 €", [])["holds"] == "email")
    s.check("and anything else is left", m.receipt_mail_guess("Bonjour", "À bientôt", [])["holds"] == "none")
    s.check("an amount is found however it is written",
            all(m.receipt_mail_has_amount(w) for w in
                ("Total 89,90", "AUD 20.86", "€5", "12 €", "45 EUR", "USD 9")))
    s.check("and words with none have none",
            not any(m.receipt_mail_has_amount(w) for w in
                    ("You have used 75% of your credits", "25 licences", "Bonjour", "")))

    s.section("Microsoft not answering")
    g.add(BOX, "m-flaky", "Facture FA-120", "compta@bricomarche.example.invalid",
          text="Facture 12,00 €", when="2026-12-02T09:00:00Z")
    g.add(BOX, "m-after", "Facture FA-121", "compta@bricomarche.example.invalid",
          text="Facture 13,00 €", when="2026-12-02T10:00:00Z")
    g.fail_message.add("m-flaky")
    with Inboxes(g, sorter):
        try:
            run_job()
        except m.JobFailed:
            pass
    s.check("an email Microsoft would not give is tried again next time, not passed over",
            seen("m-flaky")["outcome"] == "failed" and seen("m-flaky")["tries"] == 1
            and seen("m-after") is None, detail=str(dict(seen("m-flaky"))))
    for _ in range(2):
        with Inboxes(g, sorter):
            try:
                run_job()
            except m.JobFailed:
                pass
    s.check("and after three tries it is written down as not read, and the inbox read on past it",
            seen("m-flaky")["error"] is None and "not read after 3 tries" in (seen("m-flaky")["why"] or "")
            and seen("m-after") is not None and seen("m-after")["outcome"] == "read",
            detail=str(dict(seen("m-flaky"))))
    g.fail_message.clear()

    s.section("An email the reader trips on")
    g.add(BOX, "m-trips", "Facture FA-122", "compta@bricomarche.example.invalid",
          text="Facture 14,00 €", when="2026-12-03T09:00:00Z")
    g.add(BOX, "m-past-it", "Facture FA-123", "compta@bricomarche.example.invalid",
          text="Facture 15,00 €", when="2026-12-03T10:00:00Z")
    real_draw, real_note, noted = m.email_to_pdf, m.note_site_error, []

    def trips(meta, html=None, text=None):
        if "FA-122" in (meta.get("subject") or ""):
            raise RuntimeError("drawn too tall for a page")
        return real_draw(meta, html=html, text=text)
    m.email_to_pdf = trips
    m.note_site_error = lambda kind, place, exc: noted.append((place, str(exc)))
    first = None
    try:
        for i in range(3):
            with Inboxes(g, sorter):
                try:
                    run_job()
                except Exception:
                    pass
            if i == 0:
                first = seen("m-trips")
    finally:
        m.email_to_pdf, m.note_site_error = real_draw, real_note
    s.check("an email the reader trips on is tried again next time, like one Microsoft would not give",
            first is not None and first["outcome"] == "failed" and first["tries"] == 1
            and "drawn too tall" in (first["error"] or ""),
            detail=str(dict(first)) if first else "never written down")
    later = seen("m-trips")
    s.check("and after three tries it is written down as not read, and the inbox read on past it",
            later is not None and later["error"] is None
            and "not read after 3 tries" in (later["why"] or "")
            and "drawn too tall" in (later["why"] or "")
            and seen("m-past-it") is not None and seen("m-past-it")["outcome"] == "read",
            detail=str(dict(later)) if later else "never written down")
    s.check("and each time it is written on Site errors, so the fault is seen",
            len(noted) == 3 and all("drawn too tall" in e for _p, e in noted), detail=str(noted))

    s.section("Photographs sent from a phone")
    # iPhone Mail sends every photograph inline, and Microsoft then says the
    # email has no attachments: on 11 Dec four photographed receipts were
    # passed over as a blank email.

    def snapshot():
        img = Image.new("RGB", (900, 1200), (240, 238, 230))
        img.paste(Image.effect_noise((700, 500), 60).convert("RGB"), (100, 300))
        ImageDraw.Draw(img).text((120, 120), f"zz {secrets.token_hex(8)}", fill=(0, 0, 0))
        out = io.BytesIO()
        img.save(out, "JPEG", quality=92)
        return out.getvalue()
    shots = [snapshot() for _ in range(3)]
    s.check("(the test's photographs are as big as a phone's)",
            all(len(b) > m.RECEIPT_MAIL_INLINE_PHOTO_MIN for b in shots),
            detail=str([len(b) for b in shots]))
    logo = io.BytesIO()
    Image.new("RGB", (120, 40), (20, 60, 120)).save(logo, "PNG")
    g.add(BOX, "m-iphone", "", "owner.zzinv@example.invalid", text="\n\n\nSent from my iPhone",
          files=[(f"IMG_{i}.JPG", "image/jpeg", b) for i, b in enumerate(shots[:2])],
          inline=True, when="2026-12-04T09:00:00Z")
    g.add(BOX, "m-signed", "Votre facture 77", "boutique@example.invalid",
          html="<p>Merci de votre visite. Total 30,00 €</p>",
          files=[("logo.png", "image/png", logo.getvalue())], inline=True,
          when="2026-12-04T09:10:00Z")
    g.add(BOX, "m-hero", "Les nouveautés de Noël", "news@linge.example.invalid",
          html="<p>" + "Découvrez nos nouvelles collections de linge pour la maison. " * 12 + "</p>",
          files=[("hero.jpg", "image/jpeg", shots[2])], inline=True,
          when="2026-12-04T09:20:00Z")
    asked = {}

    def asking(subject, sender, text, files):
        asked[sender] = [f["name"] for f in files]
        return sorter(subject, sender, text, files)
    with Inboxes(g, asking):
        try:
            run_job()
        except Exception as e:
            s.check("the inbox is read", False, detail=f"{type(e).__name__}: {e}")
    row = seen("m-iphone")
    s.check("a phone's photographs are taken in, though Microsoft says nothing is attached",
            row is not None and row["outcome"] == "read" and row["documents"] == 2
            and len(snaps_of("m-iphone")) == 2,
            detail=str(dict(row)) if row else "never looked at")
    s.check("without asking the sorter, which is told names and never sees a picture",
            not any("owner.zzinv" in k for k in asked), detail=str(asked))
    s.check("a logo set in an invoice's words is not taken for a receipt",
            len(snaps_of("m-signed")) == 1 and any("boutique" in k and v == [] for k, v in asked.items()),
            detail=f"{len(snaps_of('m-signed'))} taken in; asked {asked}")
    s.check("a big picture in a wordy email is shown to the sorter, and the sorter decides",
            any("news@linge" in k and v == ["hero.jpg"] for k, v in asked.items())
            and seen("m-hero")["outcome"] == "not_a_bill" and not snaps_of("m-hero"),
            detail=str(asked))
    s.check("next to no words is a phone's sign-off, or a line of the sender's own",
            m.receipt_mail_wordless("\n\nSent from my iPhone")
            and m.receipt_mail_wordless(
                "Les reçus de ce matin, pour la comptabilité : merci beaucoup\n\nEnvoyé de mon iPhone")
            and not m.receipt_mail_wordless("Découvrez nos nouvelles collections. " * 4))
    s.check("and the sorter is told so for photographs that come with a few words",
            "Photographs sent with a few words" in m.RECEIPT_MAIL_TRIAGE_SYSTEM)

    s.section("Looking at one email again")
    passed = [snapshot() for _ in range(2)]
    g.add(BOX, "m-passed", "", "owner.zzinv@example.invalid", text="Sent from my iPhone",
          files=[(f"IMG_9{i}.JPG", "image/jpeg", b) for i, b in enumerate(passed)],
          inline=True, when="2026-12-04T10:00:00Z")
    # As the reader before 11 Dec wrote it down: a blank email.
    conn = db()
    m._receipt_mail_seen(conn, BOX, g._msg(BOX, "m-passed"), "not_a_bill", "a blank email")
    conn.commit()
    conn.close()
    with Inboxes(g, sorter):
        page = oc.get("/admin/receipts/inbox").get_data(as_text=True)
    s.check("an email passed over can be looked at again from its row",
            'value="m-passed"' in page and "Look at it again" in page)
    s.check("but not one taken in, which would be taken in twice, nor a guest's",
            'value="m-iphone"' not in page and 'value="m-guest"' not in page)
    with Inboxes(g, sorter):
        r = oc.post("/admin/receipts/inbox/again",
                    data={"mailbox": BOX, "message_id": "m-passed"}, follow_redirects=True)
    row = seen("m-passed")
    s.check("looked at again, its photographs are taken in",
            row["outcome"] == "read" and row["documents"] == 2 and len(snaps_of("m-passed")) == 2
            and any("Taken in: 2 documents" in f for f in flashes(r)),
            detail=f"{dict(row)} {flashes(r)}")
    with Inboxes(g, sorter):
        r = oc.post("/admin/receipts/inbox/again",
                    data={"mailbox": BOX, "message_id": "m-passed"}, follow_redirects=True)
    s.check("and asked again, it is refused rather than taken in twice",
            len(snaps_of("m-passed")) == 2 and any("cannot be looked at again" in f for f in flashes(r)),
            detail=str(flashes(r)))
    with Inboxes(g, sorter) as ib:
        r = oc.post("/admin/receipts/inbox/again",
                    data={"mailbox": BOX, "message_id": "m-guest"}, follow_redirects=True)
    s.check("a guest's email is never looked at again, nor sent to be sorted",
            seen("m-guest")["outcome"] == "guest" and not ib.sorted
            and any("cannot be looked at again" in f for f in flashes(r)), detail=str(flashes(r)))
    s.check("which is not staff's",
            ec.post("/admin/receipts/inbox/again",
                    data={"mailbox": BOX, "message_id": "m-passed"}).status_code in (302, 403))

    # ------------------------------------------------------------------
    s.section("Tagged green only when it is in Pennylane")
    with Inboxes(g, sorter):
        tagged, filed, refused = m.receipt_mail_follow_up("zz-token")
    s.check("nothing is tagged while its invoice is still on its way", tagged == 0 and not g.patched)
    conn = db()
    conn.execute("UPDATE receipt_snaps SET pl_sent_at = ? WHERE mail_box = ? AND mail_id = ?",
                 ("2026-12-02T10:00:00+00:00", BOX, "m-supplier"))
    conn.commit()
    conn.close()
    g.categories["m-supplier"] = ["Red category"]
    with Inboxes(g, sorter):
        tagged, filed, refused = m.receipt_mail_follow_up("zz-token")
    s.check("in Pennylane, its email is tagged On Pennylane", "m-supplier" in g.patched
            and "On Pennylane" in g.categories["m-supplier"], detail=str(g.categories))
    s.check("keeping the owner's own tags", "Red category" in g.categories["m-supplier"])
    s.check("in green, the colour made once in the mailbox's list",
            g.master[BOX] == [{"displayName": "On Pennylane", "color": "preset4"}],
            detail=str(g.master[BOX]))
    s.check("and no other email is tagged", g.patched == ["m-supplier"], detail=str(g.patched))
    s.check("and tagging moves nothing: filing is the sorter's",
            not g.moved and seen("m-supplier")["tagged_at"] and not seen("m-supplier")["filed_at"])
    with Inboxes(g, sorter):
        tagged, filed, refused = m.receipt_mail_follow_up("zz-token")
    s.check("tagged once, not again every hour", tagged == 0 and g.patched == ["m-supplier"],
            detail=str(g.patched))
    s.check("and the colour is not made twice", len(g.master[BOX]) == 1)
    conn = db()
    conn.execute("UPDATE receipt_snaps SET pl_sent_at = ? WHERE mail_box = ? AND mail_id = ?",
                 ("2026-12-02T10:00:00+00:00", BOX, "m-order"))
    conn.commit()
    conn.close()
    g.refuse_patch = True
    with Inboxes(g, sorter):
        tagged, filed, refused = m.receipt_mail_follow_up("zz-token")
    s.check("a refusal to tag is said, naming the permission it needs",
            refused and "Mail.ReadWrite" in refused and not seen("m-order")["tagged_at"],
            detail=str(refused))
    g.refuse_patch = False

    s.section("Flagged in Outlook, never written about")
    # The owner, 11 Dec: the invoice is already there in the inbox, so a
    # letter about it is one email too many -- "use flags".
    conn = db()
    conn.execute("UPDATE receipt_snaps SET read_at = ?, vendor = NULL, total = NULL, "
                 "spent_on = NULL, set_aside_at = NULL WHERE mail_box = ? AND mail_id = ?",
                 (m.datetime.now(m.timezone.utc).isoformat(), BOX, "m-passed"))
    conn.execute("UPDATE receipt_mail_seen SET flagged_at = NULL WHERE mailbox = ?", (BOX,))
    conn.commit()
    passed_ids = [r["id"] for r in conn.execute(
        "SELECT id FROM receipt_snaps WHERE mail_box = ? AND mail_id = ?", (BOX, "m-passed"))]
    conn.close()
    g.flags.clear()
    g.flag_calls.clear()
    g.flags["m-supplier"] = "flagged"      # the owner's own flag, on an email in Pennylane
    with Inboxes(g, sorter):
        flagged, unflagged, refused = m.receipt_mail_flags("zz-token")
    s.check("an emailed invoice that cannot be read has its own email flagged in Outlook",
            g.flags.get("m-passed") == "flagged" and seen("m-passed")["flagged_at"]
            and refused is None, detail=f"{g.flags} {refused}")
    page = oc.get(f"/admin/receipts/{passed_ids[0]}").get_data(as_text=True)
    s.check("and its page says so", "Its email is flagged in Outlook" in page)
    s.check("an email whose invoice is in Pennylane is not flagged, and the owner's own "
            "flag on it is left alone",
            "m-supplier" not in g.flag_calls and g.flags["m-supplier"] == "flagged",
            detail=str(g.flag_calls))
    letters, real_send = [], m.send_email
    m.send_email = lambda *a, **k: letters.append(a) or True
    try:
        conn = db()
        steps = [m.receipt_next_step(conn, conn.execute(
            "SELECT * FROM receipt_snaps WHERE id = ?", (sid,)).fetchone()) for sid in passed_ids]
        conn.close()
        for sid in passed_ids:
            m._receipt_email_step(sid)
    finally:
        m.send_email = real_send
    s.check("and nothing is ever written to accounts about it",
            not letters and not any(st in ("email", "pdf") for st in steps),
            detail=f"{steps} {letters}")
    before = list(g.flag_calls)
    with Inboxes(g, sorter):
        m.receipt_mail_flags("zz-token")
    s.check("flagged once, not again every hour", g.flag_calls == before, detail=str(g.flag_calls))
    conn = db()
    conn.execute("UPDATE receipt_snaps SET set_aside_at = ? WHERE mail_box = ? AND mail_id = ?",
                 (m.datetime.now(m.timezone.utc).isoformat(), BOX, "m-passed"))
    conn.commit()
    conn.close()
    with Inboxes(g, sorter):
        flagged, unflagged, refused = m.receipt_mail_flags("zz-token")
    s.check("once nothing in it needs the owner, the flag comes off by itself",
            g.flags.get("m-passed") == "notFlagged" and not seen("m-passed")["flagged_at"]
            and unflagged >= 1, detail=f"{g.flags.get('m-passed')} {unflagged}")

    # ------------------------------------------------------------------
    s.section("The owner's pages")
    r = oc.get("/admin/receipts/inbox")
    page = r.get_data(as_text=True)
    s.check("every email it looked at is listed, with what it made of it",
            r.status_code == 200 and "Facture FA-118" in page and "a newsletter" in page
            and "Sent by the app" in page, detail=str(r.status_code))
    s.check("a guest's is listed as left alone, its subject not shown",
            "From a guest, left alone" in page and "facture du séjour" not in page)
    r = oc.get("/admin/receipts/inbox?outcome=ours")
    s.check("and the app's own can be listed on their own",
            "Receipt to look at" in r.get_data(as_text=True)
            and "Facture FA-118" not in r.get_data(as_text=True))
    s.check("which is not staff's", ec.get("/admin/receipts/inbox").status_code in (302, 403))
    with Inboxes(g, sorter):
        r = oc.post("/admin/receipts/mail-now", follow_redirects=True)
    s.check("the owner can have the inboxes read now", r.status_code == 200
            and any("read" in f.lower() for f in flashes(r)), detail=str(flashes(r)))
    setting("receipts_mail_on", "0")
    r = oc.post("/admin/receipts/mail-now", follow_redirects=True)
    s.check("and is told when reading is switched off", any("switched off" in f for f in flashes(r)),
            detail=str(flashes(r)))
    r = oc.post("/admin/receipts/settings", data={
        "receipts_email_to": "", "receipts_onedrive_user": "", "receipts_onedrive_folder": "Reçus",
        "receipts_bank_since": "", "receipts_days_before": "3", "receipts_days_after": "10",
        "receipts_wait_days": "7", "receipts_mail_on": "1", "receipts_mail_boxes": f"{BOX}; {OTHER_BOX}",
        "receipts_mail_since": "2026-10-01", "receipts_mail_sort": "1", "receipts_fy_start": "4"})
    conn = db()
    s.check("the inbox settings save", m.receipt_setting(conn, "receipts_mail_on") == "1"
            and m.receipt_setting(conn, "receipts_mail_boxes") == f"{BOX}, {OTHER_BOX}"
            and m.receipt_setting(conn, "receipts_mail_since") == "2026-10-01",
            detail=m.receipt_setting(conn, "receipts_mail_boxes"))
    s.check("and so do the folders and the month the financial year starts",
            m.receipt_setting(conn, "receipts_mail_sort") == "1"
            and m.receipt_setting(conn, "receipts_fy_start") == "4",
            detail=m.receipt_setting(conn, "receipts_fy_start"))
    conn.close()
    r = oc.post("/admin/receipts/settings", data={"receipts_mail_boxes": "not an address"},
                follow_redirects=True)
    s.check("an inbox that is not an address is refused", any("not an email address" in f
                                                               for f in flashes(r)))

    cleanup()
    return s


if __name__ == "__main__":
    print(run().report())
