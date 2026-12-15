# -*- coding: utf-8 -*-
"""The accounts inbox in folders: Issues, Unreconciled, Reconciled by financial year.

The owner, 15 December 2026, of accounts@: "can you put all those emails into
folders too, i note none have flags like i asked, i need the accounts
tidier", then "make sure the files make sense and are automatic, reconciled
FY26/27 etc, unreconciled, issues". WHAT IS WORTH TESTING, and why:

  EACH EMAIL GOES WHERE IT STANDS, AND MOVES ON BY ITSELF. An invoice that
  needs the owner is in Issues; one waiting for its bank line in
  Unreconciled; one on its line in Reconciled, under the financial year of
  the date on it -- not the year it arrived, and not the calendar's. When it
  is reconciled it leaves Issues without anybody touching it. One still being
  read stays in the inbox: there is nothing to say about it yet.

  THE APP'S OWN LETTERS GO WITH THEIR RECEIPT. "Receipt -- Super U: could not
  be read" is about one receipt, found from the link in it, and is filed
  where that receipt stands, flagged while it is an issue. The morning list
  and the app's other letters wait a day in the inbox first.

  ONE THE OWNER MOVED IS THEIRS. Only ever moved out of the inbox, or out of
  the folder this put it in. Deleted, it is let go of, not an error every hour.

  A FLAG DOES NOT FLICKER. "No bank line" is still no bank line while the
  receipt waits to be looked for again after the next bank sync. Before this,
  every hourly sync took the flag off until the worker looked again -- and on
  15 Dec, with the worker stopped, every one in accounts@ was unflagged.

  A WORKER THAT STOPS IS SEEN, AND STARTED AGAIN. It stopped mid-afternoon on
  15 Dec with nothing said. Now one on a step too long is named, with where
  in the code it was, and replaced; the receipt it stuck on is put off.

NOTHING HERE REACHES MICROSOFT, ANTHROPIC OR PENNYLANE: each is stood in.
"""
import re
import threading
import time

from _harness import Suite, clients, db, flashes
import _harness
from test_invoices_from_inboxes import FakeGraph, Inboxes, BOX

m = _harness.m
TAG = "zz-sort-"


class SortingGraph(FakeGraph):
    """FakeGraph, with emails in folders: where each is, the inbox's own id,
    the app's letters' bodies, and emails that have been deleted."""

    def __init__(self):
        super().__init__()
        self.parent = {}        # message id -> folder id (the inbox when absent)
        self.bodies = {}        # message id -> a letter's HTML
        self.gone = set()
        self.opened = []

    def get(self, path, token, params=None, headers=None):
        params = params or {}
        if re.fullmatch(r"/users/([^/]+)/mailFolders/inbox", path):
            return {"id": "inbox-id"}
        hit = re.fullmatch(r"/users/([^/]+)/messages/([^/]+)", path)
        if hit and hit.group(2) in self.gone:
            self.last_error = ("Microsoft answered 404 (ErrorItemNotFound: The specified "
                               "object was not found in the store.)")
            return None
        if hit and params.get("$select") == "parentFolderId":
            return {"parentFolderId": self.parent.get(hit.group(2), "inbox-id")}
        if hit and params.get("$select") == "body" and hit.group(2) in self.bodies:
            self.opened.append(hit.group(2))
            return {"body": {"contentType": "html", "content": self.bodies[hit.group(2)]}}
        return super().get(path, token, params, headers)

    def send(self, method, path, token, body=None, headers=None):
        hit = re.fullmatch(r"/users/([^/]+)/messages/([^/]+)/move", path)
        if hit and method == "POST":
            self.parent[hit.group(2)] = body["destinationId"]
        return super().send(method, path, token, body, headers)

    def where(self, mid):
        """The folder an email is in, as names from the top."""
        named = {fid: (parent, name) for (_box, parent, name), fid in self.folders.items()}
        fid, names = self.parent.get(mid, "inbox-id"), []
        while fid in named:
            fid, name = named[fid]
            names.append(name)
        return "/".join(reversed(names)) or "Inbox"


def setting(key, value):
    conn = db()
    conn.execute("INSERT INTO app_settings (key, value) VALUES (?, ?) "
                 "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
    conn.commit()
    conn.close()


def seen_row(mid, outcome, subject, *, documents=0, hours_ago=48):
    conn = db()
    came = (m.datetime.now(m.timezone.utc) - m.timedelta(hours=hours_ago)).isoformat()
    conn.execute(
        "INSERT INTO receipt_mail_seen (mailbox, message_id, internet_id, received_at, subject, "
        "sender, outcome, documents, seen_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (BOX, mid, f"<{mid}@example.invalid>", came, subject, "x@example.invalid", outcome,
         documents, came))
    conn.commit()
    conn.close()


def snap(name, **cols):
    """One receipt, read and in order unless told otherwise."""
    now = m.datetime.now(m.timezone.utc)
    values = {"filename": f"{TAG}{name}.jpg", "sha256": f"{TAG}{name}",
              "received_at": (now - m.timedelta(days=30)).isoformat(),
              "read_at": (now - m.timedelta(days=30)).isoformat(), "vendor": "Super U",
              "spent_on": "2026-12-01", "total": 66.78, "source": "link"}
    values.update(cols)
    conn = db()
    cur = conn.execute(f"INSERT INTO receipt_snaps ({', '.join(values)}) VALUES "
                       f"({', '.join('?' for _ in values)})", tuple(values.values()))
    conn.commit()
    sid = cur.lastrowid
    conn.close()
    return sid


def set_snap(sid, **cols):
    conn = db()
    conn.execute(f"UPDATE receipt_snaps SET {', '.join(f'{k} = ?' for k in cols)} WHERE id = ?",
                 (*cols.values(), sid))
    conn.commit()
    conn.close()


def seen(mid):
    conn = db()
    row = conn.execute("SELECT * FROM receipt_mail_seen WHERE mailbox = ? AND message_id = ?",
                       (BOX, mid)).fetchone()
    conn.close()
    return row


def cleanup():
    conn = db()
    conn.execute("DELETE FROM receipt_snaps WHERE sha256 LIKE ?", (TAG + "%",))
    conn.execute("DELETE FROM receipt_snaps WHERE mail_box = ?", (BOX,))
    conn.execute("DELETE FROM receipt_mail_seen WHERE mailbox = ?", (BOX,))
    conn.execute("DELETE FROM app_settings WHERE key LIKE 'receipts_%'")
    conn.execute("DELETE FROM audit_log WHERE action = 'receipt_settings_changed' "
                 "AND details LIKE '%zzinvoices%'")
    conn.commit()
    conn.close()


class HouseOn:
    """Reader and Pennylane taken as connected, as they are on the live site."""

    def __enter__(self):
        self.saved = (m.claude_configured, m.pennylane_configured)
        m.claude_configured = lambda: True
        m.pennylane_configured = lambda: True
        return self

    def __exit__(self, *exc):
        m.claude_configured, m.pennylane_configured = self.saved
        return False


def sort(g):
    with Inboxes(g), HouseOn():
        return m.receipt_mail_sort("zz-token")


def run():
    s = Suite("The accounts inbox in folders")
    oc, ec, _owner, _emp = clients()
    cleanup()
    today = m.house_today()
    long_ago = (today - m.timedelta(days=40)).isoformat()
    synced = m.datetime.now(m.timezone.utc).isoformat()
    setting("receipts_bank_synced_at", synced)

    # ------------------------------------------------------------------
    s.section("The financial year a day falls in")
    fy = m.receipt_financial_year
    s.check("from July, 14 December 2026 is FY26-27", fy(m.date(2026, 12, 14), 7) == "FY26-27")
    s.check("and 30 June 2026 the year before it", fy(m.date(2026, 6, 30), 7) == "FY25-26")
    s.check("and 1 July 2026 the first day of FY26-27", fy(m.date(2026, 7, 1), 7) == "FY26-27")
    s.check("from April, 31 March 2027 is FY26-27", fy(m.date(2027, 3, 31), 4) == "FY26-27")
    s.check("a calendar year is named by itself", fy(m.date(2026, 12, 14), 1) == "FY2026")
    s.check("July unless the owner says otherwise", m.receipt_fy_start(db()) == 7)

    # ------------------------------------------------------------------
    s.section("Invoices that came by email, each where it stands")
    g = SortingGraph()
    looked = m.datetime.now(m.timezone.utc).isoformat()
    # On its line in Pennylane, dated 1 December: the year of its date.
    seen_row("m-done", "read", "Facture 118", documents=1)
    snap("done", mail_box=BOX, mail_id="m-done", source="mail", pl_matched_at=looked,
         pl_sent_at=looked, spent_on="2026-12-01")
    # Dated in June, arrived in December: still the year of its date.
    seen_row("m-june", "read", "Facture de juin", documents=1)
    snap("june", mail_box=BOX, mail_id="m-june", source="mail", pl_matched_at=looked,
         spent_on="2026-06-20")
    # Could not be read.
    seen_row("m-unread", "read", "Votre facture", documents=1)
    snap("unread", mail_box=BOX, mail_id="m-unread", source="mail", vendor=None, total=None,
         spent_on=None, read_error="no figures on it")
    # In order, its days for a bank line not up yet.
    seen_row("m-waits", "read", "Facture 119", documents=1)
    snap("waits", mail_box=BOX, mail_id="m-waits", source="mail", spent_on=today.isoformat(),
         bank_looked_at=looked)
    # No bank line after weeks, looked for BEFORE the last sync.
    before_sync = (m.datetime.now(m.timezone.utc) - m.timedelta(hours=2)).isoformat()
    seen_row("m-noline", "read", "Facture Carglass", documents=1)
    snap("noline", mail_box=BOX, mail_id="m-noline", source="mail", spent_on=long_ago,
         bank_looked_at=before_sync, bank_choices=0)
    # Still being read.
    seen_row("m-reading", "read", "Facture 120", documents=1)
    snap("reading", mail_box=BOX, mail_id="m-reading", source="mail", read_at=None,
         vendor=None, total=None, spent_on=None)
    # Set aside, not for the books.
    seen_row("m-aside", "read", "Devis", documents=1)
    snap("aside", mail_box=BOX, mail_id="m-aside", source="mail",
         set_aside_at=looked, set_aside_why="a quote, not an invoice")
    # Two in one email: one in Pennylane, one that needs the owner.
    seen_row("m-mixed", "read", "Deux factures", documents=2)
    snap("mixed-a", mail_box=BOX, mail_id="m-mixed", source="mail", pl_matched_at=looked)
    snap("mixed-b", mail_box=BOX, mail_id="m-mixed", source="mail", vendor=None, total=None,
         spent_on=None, read_error="blurred")

    moved, flagged, unflagged, owners, refused = sort(g)
    s.check("an invoice on its bank line is filed in Reconciled, under its financial year",
            g.where("m-done") == "Reconciled/FY26-27" and seen("m-done")["filed_as"]
            == "Reconciled/FY26-27", detail=g.where("m-done"))
    s.check("by the date on it, not the day it came: June is the year before",
            g.where("m-june") == "Reconciled/FY25-26", detail=g.where("m-june"))
    s.check("one that could not be read is in Issues", g.where("m-unread") == "Issues",
            detail=g.where("m-unread"))
    s.check("one waiting for its bank line is in Unreconciled",
            g.where("m-waits") == "Unreconciled", detail=g.where("m-waits"))
    s.check("one with no bank line after weeks is in Issues, though the bank lines were read "
            "again since it was last looked for", g.where("m-noline") == "Issues",
            detail=g.where("m-noline"))
    s.check("one still being read stays in the inbox", g.where("m-reading") == "Inbox"
            and not seen("m-reading")["filed_as"], detail=g.where("m-reading"))
    s.check("one set aside is in Set aside", g.where("m-aside") == "Set aside",
            detail=g.where("m-aside"))
    s.check("an email with two in it goes by the one that needs the owner",
            g.where("m-mixed") == "Issues", detail=g.where("m-mixed"))
    s.check("the folders are made as they are needed, the year inside Reconciled",
            (BOX, None, "Reconciled") in g.folders and
            (BOX, g.folders[(BOX, None, "Reconciled")], "FY26-27") in g.folders,
            detail=str(sorted(k[2] for k in g.folders)))
    s.check("and the run says what it did, with nothing refused",
            moved == 7 and refused is None, detail=f"{moved} {refused}")

    calls = len(g.moved)
    again = sort(g)
    s.check("run again, nothing is moved that is where it belongs",
            len(g.moved) == calls and again[0] == 0, detail=f"{again} {g.moved[calls:]}")

    set_snap(_sid("unread"), vendor="Leroy Merlin", total=42.0, spent_on="2026-12-02",
             read_error=None, checked_at=looked, pl_matched_at=looked)
    sort(g)
    s.check("once it is put right and on its line, it leaves Issues by itself",
            g.where("m-unread") == "Reconciled/FY26-27", detail=g.where("m-unread"))

    # ------------------------------------------------------------------
    s.section("A flag that does not come off at every bank sync")
    g.flags.clear()
    with Inboxes(g), HouseOn():
        m.receipt_mail_flags("zz-token")
    s.check("no bank line after weeks is flagged, though the bank lines were read again "
            "since it was last looked for", g.flags.get("m-noline") == "flagged",
            detail=str(g.flags))
    with Inboxes(g), HouseOn():
        m.receipt_mail_flags("zz-token")
    s.check("and stays flagged at the next run", g.flags.get("m-noline") == "flagged")
    conn = db()
    row = conn.execute("SELECT * FROM receipt_snaps WHERE sha256 = ?", (TAG + "noline",)).fetchone()
    conn.close()
    with HouseOn():
        conn = db()
        ctx = m.receipt_context(conn)
        conn.close()
    s.check("while a letter still waits for the fresh look before it is written",
            m.receipt_email_reason(row, ctx) is None
            and m.receipt_email_reason(row, ctx, sticky=True) == "no_line")
    set_snap(_sid("noline"), bank_txn_id="txn-1", bank_looked_at=synced)
    with Inboxes(g), HouseOn():
        m.receipt_mail_flags("zz-token")
    s.check("found on a bank line, the flag comes off", g.flags.get("m-noline") == "notFlagged",
            detail=str(g.flags.get("m-noline")))

    # ------------------------------------------------------------------
    s.section("The app's own letters, with their receipt")
    photo = snap("photo", vendor=None, total=None, spent_on=None, read_error="too dark")
    link = f"https://admin.chateaugudanes.com/admin/receipts/{photo}"
    seen_row("m-letter", "ours", "Receipt — Super U: could not be read")
    g.bodies["m-letter"] = (f'<p>Open the receipt:</p><a href="{link}">Open it</a>'
                            f'<a href="https://admin.chateaugudanes.com/admin/receipts/{photo}9/x">'
                            "not this one</a>")
    # Outlook's safe links wrap the address, quoted.
    seen_row("m-safelink", "ours", "Receipt — Aldi, €64.30: check its figures")
    other = snap("other", read_doubt="the lines do not add up to the total")
    g.bodies["m-safelink"] = ('<a href="https://eur01.safelinks.protection.outlook.com/?url='
                              f'https%3A%2F%2Fadmin.chateaugudanes.com%2Fadmin%2Freceipts%2F{other}'
                              '&amp;data=05">Open</a>')
    seen_row("m-report", "ours", "Receipts: 2 put on bank lines", hours_ago=30)
    seen_row("m-report-new", "ours", "Receipts: 1 put on a bank line", hours_ago=2)
    seen_row("m-backup", "ours", "Château de Gudanes — automated backup", hours_ago=72)
    seen_row("m-nolink", "ours", "Receipt: Leclerc 12,40", hours_ago=72)
    g.bodies["m-nolink"] = "<p>An old letter with no link in it.</p>"
    moved, flagged, unflagged, owners, refused = sort(g)
    s.check("a letter about a receipt is opened once to find which",
            seen("m-letter")["about_snap"] == photo and seen("m-safelink")["about_snap"] == other,
            detail=f"{seen('m-letter')['about_snap']} {seen('m-safelink')['about_snap']}")
    s.check("and filed where that receipt stands, flagged while it needs the owner",
            g.where("m-letter") == "Issues" and g.flags.get("m-letter") == "flagged"
            and seen("m-letter")["flagged_at"], detail=f"{g.where('m-letter')} {g.flags}")
    s.check("one whose receipt is in doubt the same", g.where("m-safelink") == "Issues")
    s.check("the morning list goes to Reports a day after it came",
            g.where("m-report") == "Reports", detail=g.where("m-report"))
    s.check("but not before: today's is still in the inbox, to be read there",
            g.where("m-report-new") == "Inbox")
    s.check("every other letter of the app's goes to From the app",
            g.where("m-backup") == "From the app", detail=g.where("m-backup"))
    s.check("and so does a letter with no receipt in it to go by",
            g.where("m-nolink") == "From the app" and seen("m-nolink")["about_snap"] == 0,
            detail=g.where("m-nolink"))
    opened = list(g.opened)
    sort(g)
    s.check("a letter is opened once, never again every hour", g.opened == opened,
            detail=str(g.opened))
    set_snap(photo, vendor="Super U", total=12.5, spent_on="2026-12-03", read_error=None,
             checked_at=looked, pl_matched_at=looked)
    moved, flagged, unflagged, owners, refused = sort(g)
    s.check("once its receipt is on its line, the letter is unflagged and filed with it",
            g.where("m-letter") == "Reconciled/FY26-27" and g.flags.get("m-letter") == "notFlagged"
            and not seen("m-letter")["flagged_at"] and unflagged >= 1,
            detail=f"{g.where('m-letter')} {g.flags.get('m-letter')}")

    # ------------------------------------------------------------------
    s.section("What the owner moved is theirs")
    seen_row("m-owners", "read", "Facture 121", documents=1)
    snap("owners", mail_box=BOX, mail_id="m-owners", source="mail", pl_matched_at=looked)
    g.parent["m-owners"] = "folder-of-their-own"
    seen_row("m-deleted", "read", "Facture 122", documents=1)
    snap("deleted", mail_box=BOX, mail_id="m-deleted", source="mail", pl_matched_at=looked)
    g.gone.add("m-deleted")
    moved, flagged, unflagged, owners, refused = sort(g)
    s.check("an email the owner moved is left where they put it",
            g.parent["m-owners"] == "folder-of-their-own" and seen("m-owners")["filed_as"] == "owner"
            and owners == 1, detail=f"{g.parent['m-owners']} {owners}")
    s.check("one deleted is let go of, and is not an error",
            seen("m-deleted")["filed_as"] == "gone" and refused is None, detail=str(refused))
    g.parent["m-waits"] = "folder-of-their-own"
    set_snap(_sid("waits"), pl_matched_at=looked)
    sort(g)
    s.check("and one moved out of the folder this put it in is not taken back",
            g.parent["m-waits"] == "folder-of-their-own" and seen("m-waits")["filed_as"] == "owner")

    # ------------------------------------------------------------------
    s.section("Switched off, and the owner's settings")
    setting("receipts_mail_sort", "0")
    seen_row("m-later", "read", "Facture 123", documents=1)
    # May: the year from April is FY26-27, the year from July FY25-26.
    snap("later", mail_box=BOX, mail_id="m-later", source="mail", pl_matched_at=looked,
         spent_on="2026-05-10")
    before = list(g.moved)
    s.check("switched off, nothing is moved", sort(g)[0] == 0 and g.moved == before)
    form = {"receipts_email_to": "", "receipts_onedrive_user": "",
            "receipts_onedrive_folder": "Receipts", "receipts_bank_since": "",
            "receipts_days_before": "3", "receipts_days_after": "10", "receipts_wait_days": "7",
            "receipts_mail_boxes": BOX, "receipts_mail_since": "",
            "receipts_mail_sort": "1", "receipts_fy_start": "4"}
    oc.post("/admin/receipts/settings", data=form)
    conn = db()
    s.check("the owner switches it on and says the year starts in April",
            m.receipt_setting(conn, "receipts_mail_sort") == "1" and m.receipt_fy_start(conn) == 4,
            detail=m.receipt_setting(conn, "receipts_fy_start"))
    conn.close()
    sort(g)
    s.check("and the next run files by that year", g.where("m-later") == "Reconciled/FY26-27"
            and seen("m-later")["filed_as"] == "Reconciled/FY26-27", detail=g.where("m-later"))
    r = oc.post("/admin/receipts/settings", data=dict(form, receipts_fy_start="13"),
                follow_redirects=True)
    conn = db()
    s.check("a month that is not one is refused, and nothing saved",
            any("financial year" in f for f in flashes(r)) and m.receipt_fy_start(conn) == 4,
            detail=str(flashes(r)))
    conn.close()
    r = oc.post("/admin/receipts/settings", data={k: v for k, v in form.items()
                                                  if k not in ("receipts_mail_sort",
                                                               "receipts_fy_start")})
    conn = db()
    s.check("a post without the fields leaves both as they were",
            m.receipt_setting(conn, "receipts_mail_sort") == "1" and m.receipt_fy_start(conn) == 4)
    conn.close()
    page = oc.get("/admin/receipts").get_data(as_text=True)
    s.check("the receipts page says what the folders are",
            "Sort the accounts emails into folders" in page and "Unreconciled" in page
            and 'name="receipts_fy_start"' in page)
    s.check("which is not staff's", ec.post("/admin/receipts/settings", data=form).status_code
            in (302, 403))

    # ------------------------------------------------------------------
    s.section("The hourly job does it")
    seen_row("m-job", "read", "Facture 124", documents=1)
    snap("job", mail_box=BOX, mail_id="m-job", source="mail", pl_matched_at=looked)
    setting("receipts_mail_on", "1")
    setting("receipts_mail_boxes", BOX)
    conn = db()
    try:
        with Inboxes(g), HouseOn(), m.app.test_request_context("/"):
            said = m.run_receipt_mail_job(conn)
    finally:
        conn.close()
    s.check("the hourly read of the inbox files what is due, and says so",
            g.where("m-job").startswith("Reconciled/") and "filed in folders" in said,
            detail=said)

    # ------------------------------------------------------------------
    s.section("A receipt worker that stops is seen, and started again")
    release = threading.Event()
    stuck = threading.Thread(target=release.wait, daemon=True)
    stuck.start()
    held = _sid("job")
    saved = (m._RECEIPT_WORKER["thread"], dict(m._RECEIPT_WORKER["on"]),
             m._RECEIPT_WORKER["generation"], m.start_receipt_worker, m.note_site_error)
    started, noted = [], []
    try:
        m._RECEIPT_WORKER["thread"] = stuck
        m._RECEIPT_WORKER["on"][stuck.ident] = (held, "read", time.monotonic() - 5 * 60)
        s.check("a worker on one step for five minutes is left to it",
                m.watch_receipt_worker() is None)
        m._RECEIPT_WORKER["on"][stuck.ident] = (held, "read", time.monotonic() - 45 * 60)
        m.start_receipt_worker = lambda: started.append(1)
        m.note_site_error = lambda kind, place, exc: noted.append(str(exc))
        said = m.watch_receipt_worker()
        s.check("one on a step for 45 minutes is started again",
                started == [1] and said and f"#{held}" in said, detail=str(said))
        s.check("and where it stuck is written down, function and line",
                noted and "Where:" in noted[0] and "wait (threading.py:" in noted[0],
                detail=noted[0][:300] if noted else "")
        conn = db()
        row = conn.execute("SELECT next_try_at FROM receipt_snaps WHERE id = ?", (held,)).fetchone()
        conn.close()
        s.check("and the receipt it stuck on is put off, so the new one does not stick on it",
                row["next_try_at"] and row["next_try_at"] > m.datetime.now(m.timezone.utc).isoformat())
        m._RECEIPT_WORKER["on"].pop(stuck.ident, None)
        release.set()
        stuck.join(2)
        started.clear()
        s.check("a worker that has ended is started again too",
                m.watch_receipt_worker() and started == [1])
    finally:
        release.set()
        (m._RECEIPT_WORKER["thread"], on, m._RECEIPT_WORKER["generation"],
         m.start_receipt_worker, m.note_site_error) = saved
        m._RECEIPT_WORKER["on"].clear()
        m._RECEIPT_WORKER["on"].update(on)
    s.check("a replaced worker stops at its next receipt, so two never share the list",
            m.work_through_receipts(generation=m._RECEIPT_WORKER["generation"] + 1) == 0)

    s.section("A schema Anthropic calls too complex is asked again, keeping what joins a long receipt")
    asked, refuse_if = [], []

    class Refused(Exception):
        pass

    class Answer:
        stop_reason = "end_turn"

        def __init__(self, text):
            self.content = [type("Block", (), {"type": "text", "text": text})()]

    class Messages:
        def create(self, **request):
            words = m.json.dumps(request["output_config"]["format"]["schema"])
            asked.append(words)
            if any(f'"{name}"' in words for name in refuse_if):
                raise Refused("Error code: 400 - {'type': 'error', 'error': {'type': "
                              "'invalid_request_error', 'message': 'Schema is too complex.'}}")
            return Answer('{"vendor_name": "Super U", "amount": 66.78}')

    class Client:
        messages = Messages()

    def read_one():
        try:
            return m.receipt_claude_structured(
                Client(), schema=m.RECEIPT_SCHEMA, model="m", max_tokens=10,
                messages=[{"role": "user", "content": "Read this receipt."}])
        except Refused as e:
            return None, str(e)

    noted, was_noted = [], m.note_site_error
    m.note_site_error = lambda kind, place, exc: noted.append(place)
    refused_before = dict(m._RECEIPT_SCHEMA_REFUSED)
    try:
        m._RECEIPT_SCHEMA_REFUSED.clear()
        refuse_if[:] = ["time_printed"]
        parsed, why = read_one()
        s.check("refused as too complex, the receipt is still read",
                bool(parsed) and parsed.get("vendor_name") == "Super U" and len(asked) == 2,
                detail=f"{parsed} {why} {len(asked)}")
        s.check("and when leaving out the printed time is enough, whether the paper runs off "
                "the picture is still asked: that is how the second half of a long receipt "
                "is found", len(asked) == 2 and '"cut_off"' in asked[1]
                and '"time_printed"' not in asked[1])
        s.check("and the refusal is written down where the owner can see it",
                bool(noted) and "asked again without time_printed" in noted[0],
                detail=str(noted))

        m._RECEIPT_SCHEMA_REFUSED.clear()
        asked.clear()
        refuse_if[:] = ["time_printed", "cut_off"]
        parsed, why = read_one()
        s.check("refused again, it is asked as it was for weeks, and read",
                bool(parsed) and parsed.get("vendor_name") == "Super U" and len(asked) == 3,
                detail=f"{parsed} {why} {len(asked)}")
        s.check("that time without the printed time, the cut-off or the background, and "
                "with every other field",
                len(asked) == 3 and '"cut_off"' not in asked[2]
                and '"time_printed"' not in asked[2]
                and '"total_as_printed"' in asked[2] and '"vendor_name"' in asked[2])
        read_one()
        s.check("the next receipt is asked the way that worked, not refused every time",
                len(asked) == 4 and '"cut_off"' not in asked[3], detail=str(len(asked)))
        lean = m.receipt_schema_lean(m.RECEIPTS_IN_PHOTO_SCHEMA)
        item = lean["properties"]["receipts"]["items"]
        s.check("a photograph of several loses them inside each document too, required "
                "list and all", not set(item["required"]) & set(m.RECEIPT_SCHEMA_EXTRAS)
                and not set(item["properties"]) & set(m.RECEIPT_SCHEMA_EXTRAS)
                and "background" in m.json.dumps(m.RECEIPTS_IN_PHOTO_SCHEMA))
        try:
            m.receipt_claude_structured(
                type("C", (), {"messages": type("M", (), {
                    "create": lambda self, **r: (_ for _ in ()).throw(
                        Refused("Error code: 529 overloaded"))})()})(),
                schema=m.RECEIPT_SCHEMA, model="m", max_tokens=10,
                messages=[{"role": "user", "content": "x"}])
            other = "no error"
        except Refused as e:
            other = str(e)
        s.check("any other refusal is not hidden: it is the reader's to say",
                "overloaded" in other, detail=other)
    finally:
        m.note_site_error = was_noted
        m._RECEIPT_SCHEMA_REFUSED.clear()
        m._RECEIPT_SCHEMA_REFUSED.update(refused_before)

    s.section("No call to Claude in the receipt work waits ten minutes")
    # Read from app.py itself: the harness stands two of these down at import.
    import ast
    with open(m.__file__, encoding="utf-8") as fh:
        text = fh.read()
    lines = text.splitlines()
    wanted = ("read_receipt", "_receipt_listing", "ask_receipt_category",
              "ask_receipt_split", "triage_invoice_mail")
    defs = {n.name: "\n".join(lines[n.lineno - 1:n.end_lineno])
            for n in ast.parse(text).body
            if isinstance(n, ast.FunctionDef) and n.name in wanted}
    for name in wanted:
        source = defs.get(name) or ""
        if name in ("read_receipt", "_receipt_listing"):
            s.check(f"{name} asks through receipt_claude_structured",
                    "receipt_claude_structured(" in source)
        s.check(f"{name} gives up after RECEIPT_CLAUDE_TIMEOUT",
                "anthropic.Anthropic(" in source
                and source.count("timeout=RECEIPT_CLAUDE_TIMEOUT") == source.count("anthropic.Anthropic("))

    cleanup()
    return s


def _sid(name):
    conn = db()
    row = conn.execute("SELECT id FROM receipt_snaps WHERE sha256 = ?", (TAG + name,)).fetchone()
    conn.close()
    return row["id"]


if __name__ == "__main__":
    print(run().report())
