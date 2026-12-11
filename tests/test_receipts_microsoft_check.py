# -*- coding: utf-8 -*-
"""Check with Microsoft: what the inbox reader and OneDrive still lack, asked now.

The owner, 10 December 2026: "yes to invoices from inbox". Everything for it is
built; what stands between it and working is a handful of grants in Microsoft
365, each a page deep in a portal, and until this button the only way to know
whether one had taken was to switch the reader on and wait an hour for it to
fail. WHAT IS WORTH TESTING, and why:

  IT SAYS WHAT IS MISSING, BY NAME, WITH THE STEP. "Not granted" alone sends
  the owner back to DEPLOY.md; each row that is not done carries the one step
  that makes it so, naming the permission or the mailbox.

  A PERMISSION GRANTED A MINUTE AGO READS AS GRANTED. A token is cached for
  up to an hour with the permissions of when it was issued. Asking the cached
  one would report a grant just made as still missing -- at exactly the
  moment the owner checks, which is the moment after they granted it.

  "CANNOT TELL" IS NOT "NOT GRANTED". Microsoft does not promise its tokens
  stay readable. If one cannot be read, the page must not send the owner off
  to grant what may already be granted.

  IT ONLY READS. It opens an inbox and a drive; it never writes into either.

NOTHING HERE REACHES MICROSOFT: every call is stood in and put back.
"""
import base64
import json

from _harness import Suite, clients, db, flashes
import _harness

m = _harness.m
BOX = "zzmscheck@example.invalid"
REFUSED_BOX = "zzmscheck-refused@example.invalid"
OD_USER = "zzmscheck-files@example.invalid"
KEYS = ("receipts_ms_check", "receipts_ms_checked_at", "receipts_mail_boxes",
        "receipts_onedrive_user", "receipts_onedrive_drive_id", "receipts_onedrive_item_id",
        "receipts_onedrive_library_name")


def token(roles=None, readable=True):
    """A token shaped like Microsoft's: header.claims.signature."""
    if not readable:
        return "not-a-token-at-all"
    claims = {"aud": "https://graph.microsoft.com"}
    if roles is not None:
        claims["roles"] = roles
    body = base64.urlsafe_b64encode(json.dumps(claims).encode()).rstrip(b"=").decode()
    return f"eyJhbGciOiJub25lIn0.{body}.sig"


def setting(key, value):
    conn = db()
    if value is None:
        conn.execute("DELETE FROM app_settings WHERE key = ?", (key,))
    else:
        conn.execute("INSERT INTO app_settings (key, value) VALUES (?, ?) "
                     "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
    conn.commit()
    conn.close()


class Microsoft:
    """Graph and the OneDrive door stood in. `mail_roles`/`files_roles` are
    what a NEW token carries; `stale` is put in both caches first, as a token
    issued before the grant."""

    def __init__(self, *, mail_roles=(), files_roles=(), mail_on=True, files_own_app=False,
                 files_on=True, refuse=(), drive_ok=True, readable=True):
        self.mail_roles, self.files_roles = list(mail_roles), list(files_roles)
        self.mail_on, self.files_on, self.files_own_app = mail_on, files_on, files_own_app
        self.refuse, self.drive_ok, self.readable = set(refuse), drive_ok, readable
        self.calls, self.cache_at_ask, self.writes = [], [], []
        self.last_error = None

    def __enter__(self):
        self._saved = {k: getattr(m, k) for k in (
            "graph_enabled", "get_graph_token", "graph_get", "graph_last_error",
            "graph_mailbox_write", "_graph_write", "onedrive_request", "MS_GRAPH_TENANT_ID",
            "MS_GRAPH_CLIENT_ID", "MS_GRAPH_CLIENT_SECRET", "MS_FILES_CLIENT_ID",
            "MS_FILES_CLIENT_SECRET")}
        self._caches = (dict(m._graph_token_cache), dict(m._onedrive_token_cache))
        stale = token(["Mail.Read"])
        m._graph_token_cache.update(token=stale, expires_at=9e18)
        m._onedrive_token_cache.update(token=stale, expires_at=9e18, error="")
        m.graph_enabled = lambda: self.mail_on
        m.graph_last_error = lambda: self.last_error

        def get_token():
            # What the real one would hand back: the cached token, if any.
            self.cache_at_ask.append(m._graph_token_cache["token"])
            if m._graph_token_cache["token"]:
                return m._graph_token_cache["token"]
            return token(self.mail_roles, self.readable)
        m.get_graph_token = get_token

        def get(path, tok, params=None, headers=None):
            self.calls.append(("GET", path))
            box = path.split("/")[2]
            if box in self.refuse:
                self.last_error = "Microsoft answered 403 (ErrorAccessDenied: Access is denied.)"
                return None
            self.last_error = None
            return {"id": "AAMk-inbox"}
        m.graph_get = get

        def write(*a, **k):
            self.writes.append(a)
            raise AssertionError("the check wrote into a mailbox")
        m.graph_mailbox_write = m._graph_write = write

        if self.files_on:
            m.MS_GRAPH_TENANT_ID = "zz-tenant"
            if self.mail_on or not self.files_own_app:
                m.MS_GRAPH_CLIENT_ID, m.MS_GRAPH_CLIENT_SECRET = "zz-mail-app", "zz-secret"
            if self.files_own_app:
                m.MS_FILES_CLIENT_ID, m.MS_FILES_CLIENT_SECRET = "zz-files-app", "zz-secret2"
            # The stale token is the very app's that will ask, so only
            # throwing it away -- not a change of app -- gets a new one.
            m._onedrive_token_cache["for"] = m.MS_FILES_CLIENT_ID or m.MS_GRAPH_CLIENT_ID

        def od(method, url, *, token=None, data=None, form=None, content_type=None):
            self.calls.append((method, url))
            if "login.microsoftonline.com" in url:
                return True, {"access_token": globals()["token"](self.files_roles, self.readable),
                              "expires_in": 3600}
            if method != "GET":
                self.writes.append(url)
                return False, "the check wrote into a drive"
            return (True, {"id": "drive"}) if self.drive_ok else (
                False, "Microsoft answered 404 (ResourceNotFound: User's mysite not found.)")
        m.onedrive_request = od
        return self

    def __exit__(self, *exc):
        for k, v in self._saved.items():
            setattr(m, k, v)
        m._graph_token_cache.clear()
        m._graph_token_cache.update(self._caches[0])
        m._onedrive_token_cache.clear()
        m._onedrive_token_cache.update(self._caches[1])
        return False


def row(found, what):
    return next((f for f in found if f["what"] == what), None)


def run():
    s = Suite("Check with Microsoft")
    conn = db()
    before = {k: (conn.execute("SELECT value FROM app_settings WHERE key = ?", (k,)).fetchone()
                  or [None])[0] for k in KEYS}
    conn.close()
    oc, ec, _owner, _emp = clients()
    try:
        _run(s, oc, ec)
    finally:
        for k, v in before.items():
            setting(k, v)
    return s


def _run(s, oc, ec):
    setting("receipts_mail_boxes", f"{BOX}, {REFUSED_BOX}")
    setting("receipts_onedrive_user", OD_USER)

    s.section("Reading the permissions out of a token")
    s.check("the roles Microsoft granted are read, sorted",
            m.graph_token_roles(token(["Mail.ReadWrite", "Files.ReadWrite.All"]))
            == ["Files.ReadWrite.All", "Mail.ReadWrite"])
    s.check("a token with none reads as none",
            m.graph_token_roles(token()) == [] and m.graph_token_roles(token([])) == [])
    s.check("one that cannot be read is 'cannot tell', not 'none'",
            m.graph_token_roles("not-a-token") is None and m.graph_token_roles(None) is None
            and m.graph_token_roles("a.!!!.c") is None)

    s.section("Nothing granted yet: each says what, and how")
    with Microsoft(mail_roles=["Mail.Read"], files_roles=[], refuse={REFUSED_BOX}) as ms:
        found = m.receipt_microsoft_check()
    rw = row(found, "Mail.ReadWrite")
    s.check("Mail.ReadWrite is not done, and says how to grant it",
            rw and not rw["ok"] and "Application permissions → Mail.ReadWrite" in rw["said"]
            and "Grant admin consent" in rw["said"] and "the mail app" in rw["said"],
            detail=str(rw))
    ms_row = row(found, "MailboxSettings.ReadWrite")
    s.check("so does MailboxSettings.ReadWrite", ms_row and not ms_row["ok"]
            and "MailboxSettings.ReadWrite" in ms_row["said"], detail=str(ms_row))
    s.check("an inbox Microsoft opens is done", (row(found, BOX) or {}).get("ok") is True)
    bad = row(found, REFUSED_BOX) or {}
    s.check("one it will not open says Microsoft's words and the group to put it in",
            bad.get("ok") is False and "ErrorAccessDenied" in bad["said"]
            and f'"GudanesInboxScanMailboxes" -Member {REFUSED_BOX}' in bad["said"],
            detail=str(bad))
    files = row(found, "Files.ReadWrite.All") or {}
    s.check("OneDrive's permission, on the mail app, says so", files.get("ok") is False
            and "the mail app" in files["said"] and "file each receipt in OneDrive" in files["said"],
            detail=str(files))
    s.check("it only read", not ms.writes
            and all(meth == "GET" or "login.microsoftonline.com" in url
                    for meth, url in ms.calls), detail=str(ms.calls))

    s.section("A grant made a minute ago reads as granted")
    with Microsoft(mail_roles=["Mail.ReadWrite", "MailboxSettings.ReadWrite"],
                   files_roles=["Files.ReadWrite.All"]) as ms:
        found = m.receipt_microsoft_check()
    s.check("the mail token was asked for afresh, not taken from the cache",
            ms.cache_at_ask == [None], detail=str(ms.cache_at_ask))
    s.check("so was OneDrive's", any("login.microsoftonline.com" in u for _x, u in ms.calls))
    s.check("and everything reads as done", found and all(f["ok"] for f in found),
            detail=str([f for f in found if not f["ok"]]))
    s.check("every inbox and the OneDrive were opened", row(found, BOX) and row(found, REFUSED_BOX)
            and row(found, f"{OD_USER}'s OneDrive"))

    s.section("A token that cannot be read")
    with Microsoft(readable=False) as ms:
        found = m.receipt_microsoft_check()
    rw = row(found, "Mail.ReadWrite") or {}
    s.check("says it cannot tell, rather than 'not granted'",
            rw.get("ok") is False and rw["said"].startswith("Could not tell")
            and "Not granted" not in rw["said"], detail=str(rw))
    s.check("and still tries the inboxes", (row(found, BOX) or {}).get("ok") is True)

    s.section("OneDrive")
    with Microsoft(mail_roles=["Mail.ReadWrite"], files_roles=["Files.ReadWrite.All"],
                   files_own_app=True, drive_ok=False) as ms:
        found = m.receipt_microsoft_check()
    files = row(found, "Files.ReadWrite.All") or {}
    s.check("on its own app registration, it names that one", files.get("ok") is True
            and "Granted" in files["said"], detail=str(files))
    drive = row(found, f"{OD_USER}'s OneDrive") or {}
    s.check("a drive Microsoft will not open says why and where to change the address",
            drive.get("ok") is False and "ResourceNotFound" in drive["said"]
            and "settings below" in drive["said"], detail=str(drive))
    # The house's library, when one is set, is what the receipts go to, so it
    # is what is opened -- and a refusal says to give its address again.
    setting("receipts_onedrive_drive_id", "b!zz-check-drive")
    setting("receipts_onedrive_item_id", "zz-check-folder")
    setting("receipts_onedrive_library_name", "Zz House - Documents")
    with Microsoft(mail_roles=["Mail.ReadWrite"], files_roles=["Files.ReadWrite.All"],
                   files_own_app=True, drive_ok=False) as ms:
        found = m.receipt_microsoft_check()
    for key in ("receipts_onedrive_drive_id", "receipts_onedrive_item_id",
                "receipts_onedrive_library_name"):
        setting(key, None)
    lib = row(found, "Zz House - Documents") or {}
    s.check("with the house's library set, the library is opened, and named as the owner knows it",
            any(u.endswith("/drives/b!zz-check-drive/items/zz-check-folder?$select=id")
                for _x, u in ms.calls)
            and row(found, f"{OD_USER}'s OneDrive") is None, detail=str(found))
    s.check("and one Microsoft will not open says to give its address again",
            lib.get("ok") is False and "give its address again" in lib.get("said", ""),
            detail=str(lib))
    with Microsoft(mail_roles=[], files_roles=[], files_own_app=True) as ms:
        found = m.receipt_microsoft_check()
    s.check("and the step for its permission names the files app",
            "the files app" in (row(found, "Files.ReadWrite.All") or {}).get("said", ""))
    with Microsoft(mail_on=False, files_on=False) as ms:
        found = m.receipt_microsoft_check()
    s.check("with nothing connected, OneDrive says so and where to look",
            "Receipts to OneDrive" in (row(found, "OneDrive") or {}).get("said", "")
            and (row(found, "The mail app") or {}).get("ok") is False, detail=str(found))

    s.section("The owner's button")
    with Microsoft(mail_roles=["Mail.Read"], files_roles=["Files.ReadWrite.All"],
                   refuse={REFUSED_BOX}):
        r = oc.post("/admin/receipts/microsoft-check", follow_redirects=True)
    page = r.get_data(as_text=True)
    said = flashes(r)
    s.check("asked, it names what is still to do", r.status_code == 200 and any(
        "Still to do" in f and "Mail.ReadWrite" in f and REFUSED_BOX in f for f in said),
        detail=str(said))
    s.check("and the page shows Microsoft's answer, row by row", "What Microsoft said" in page
            and "Check with Microsoft" in page and "GudanesInboxScanMailboxes" in page
            and page.count("status-overdue") >= 2, detail=str(r.status_code))
    with Microsoft(mail_roles=["Mail.ReadWrite", "MailboxSettings.ReadWrite"],
                   files_roles=["Files.ReadWrite.All"]):
        r = oc.post("/admin/receipts/microsoft-check", follow_redirects=True)
    s.check("everything granted, it says so", any("has granted everything" in f
                                                  for f in flashes(r)), detail=str(flashes(r)))
    conn = db()
    kept = json.loads(m.receipt_setting(conn, "receipts_ms_check") or "[]")
    conn.close()
    s.check("the answer is kept until it is asked again", kept and all(f["ok"] for f in kept))
    with Microsoft(mail_roles=["Mail.ReadWrite"]):
        r = oc.get("/admin/receipts")
    s.check("and shown when the page is opened later",
            "What Microsoft said" in r.get_data(as_text=True))
    with Microsoft(mail_on=False, files_on=False):
        r = oc.post("/admin/receipts/microsoft-check", follow_redirects=True)
    s.check("with nothing connected, there is nothing to ask",
            any("nothing to ask" in f for f in flashes(r)), detail=str(flashes(r)))
    s.check("and the button is not drawn", "Check with Microsoft" not in r.get_data(as_text=True))
    with Microsoft(mail_roles=["Mail.ReadWrite"]) as ms:
        r = ec.post("/admin/receipts/microsoft-check")
    s.check("which is the owner's, not staff's: refused, and Microsoft never asked",
            r.status_code == 403 and not ms.cache_at_ask and not ms.calls,
            detail=f"{r.status_code} {ms.calls}")


if __name__ == "__main__":
    print(run().report())
