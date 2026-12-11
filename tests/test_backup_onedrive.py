"""The nightly copy to OneDrive (11 Dec 2026).

THE GAP. The emailed backup stops at 15 MB and then sends the database alone,
and it never carried the occasion files or the site's own photographs at all.
So the copy leaving the building each night got smaller as the house grew.

What this holds:
  - only the live server sends; a copy of the app on a PC refuses before
    Microsoft is asked anything, as it does with OneDrive not connected;
  - the database goes once a house day, from two in the morning, as a zip
    holding a database that opens and is the one the house has now;
  - every file kept beside it goes too, in its own folder, once: a run with
    nothing new sends nothing, a changed file replaces its copy (the old one
    deleted for good first, so OneDrive keeps no earlier version), and the
    folders the site makes again by itself are left out;
  - a large file goes through an upload session, in ranges that follow on,
    and the house's token is NEVER sent to the session's address; one whose
    address is not Microsoft's is not sent at all;
  - THIRTY DAYS: a night's database copy is deleted when it is thirty days
    old -- found by asking OneDrive, so one the table here does not know is
    found too -- and a file deleted here leaves OneDrive within thirty days;
    PERMANENTLY, never to the recycle bin;
  - a file Microsoft refuses is named, the rest still go, and the run counts
    as failed; a run with more to send than its minute says how many are left;
  - a OneDrive copy counts as a backup arriving on the owner home and in the
    watch tasks, and a failing OneDrive job is quoted there;
  - every folder kept on the volume is either copied or named as made again,
    so a new one cannot be missed quietly;
  - the privacy notice says what this does, in the number this keeps to;
  - the switch is on the Automation page and Run now runs it.

Every promise has a NEGATIVE CONTROL: the code with that promise broken must
fail the check, or the check proves nothing.

Nothing reaches Microsoft: FakeOneDrive below plays its part, standing in for
onedrive_request and _graph_put_bytes, which _harness.py blocks at import.
"""
import inspect
import io
import os
import re
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime, timedelta, timezone
from urllib.parse import unquote, urlsplit

from _harness import Suite, clients, db, flashes
import _harness

m = _harness.m
TAG = "ZZBK"
USER = "zzbk.backups@zzbk-house.invalid"
OLD_USER = "zzbk.before@zzbk-house.invalid"
TOKEN = "zz-backup-token"
UPLOAD_HOST = "https://zzbk-my.sharepoint.com/personal/zzbk/_api/v2.0/drive/uploadSession?guid="


class FakeOneDrive:
    """As much of a OneDrive as the backup uses: put a file, open an upload
    session, list a folder, delete for good. Anything else is refused, so a
    call the backup should not make shows up as a failure."""

    def __init__(self):
        self.items = {}              # id -> {"user", "path", "data", "versions"}
        self.calls = []              # (method, decoded path, token)
        self.puts = []               # (url, headers, length, path) to upload sessions
        self.sessions = {}
        self.refuse_names = set()
        self.refuse_midway = set()
        self.refuse_delete = set()
        self.upload_host = UPLOAD_HOST
        self.permanently_deleted = []
        self._n = 0

    def _id(self):
        self._n += 1
        return f"{TAG}-item-{self._n}"

    def _store(self, user, path, data):
        for iid, it in self.items.items():
            if it["user"] == user and it["path"] == path:
                it["versions"] += 1          # "replace" keeps the old one as a version
                it["data"] = bytes(data)
                return {"id": iid, "name": path.rsplit("/", 1)[-1]}
        iid = self._id()
        self.items[iid] = {"user": user, "path": path, "data": bytes(data), "versions": 0}
        return {"id": iid, "name": path.rsplit("/", 1)[-1]}

    def at(self, path, user=USER):
        return next((dict(it, id=iid) for iid, it in self.items.items()
                     if it["user"] == user and it["path"] == path), None)

    def files(self, user=USER):
        prefix = f"{m.BACKUP_ONEDRIVE_FOLDER}/Files/"
        return {it["path"][len(prefix):]: it["data"] for it in self.items.values()
                if it["user"] == user and it["path"].startswith(prefix)}

    def put_item(self, path, data=b"x", user=USER):
        return self._store(user, path, data)["id"]

    def request(self, method, url, *, token=None, data=None, form=None, content_type=None):
        path = unquote(urlsplit(url).path)
        self.calls.append((method, path, token))
        if token != TOKEN:
            return False, "Microsoft answered 401 (InvalidAuthenticationToken: no token)"
        found = re.match(r"^/v1\.0/users/([^/]+)/drive/root:/(.+):/"
                         r"(content|createUploadSession|children)$", path)
        if found:
            user, where, verb = found.groups()
            name = where.rsplit("/", 1)[-1]
            if verb == "content" and method == "PUT":
                if name in self.refuse_names:
                    return False, "Microsoft answered 400 (invalidRequest: The name is not allowed)"
                return True, self._store(user, where, data or b"")
            if verb == "createUploadSession" and method == "POST":
                if name in self.refuse_names:
                    return False, "Microsoft answered 400 (invalidRequest: The name is not allowed)"
                sid = f"{TAG}-session-{len(self.sessions) + 1}"
                self.sessions[sid] = {"user": user, "path": where, "data": bytearray()}
                return True, {"uploadUrl": self.upload_host + sid}
            if verb == "children" and method == "GET":
                kids = [{"id": iid, "name": it["path"].rsplit("/", 1)[-1]}
                        for iid, it in self.items.items()
                        if it["user"] == user and it["path"].rsplit("/", 1)[0] == where]
                if not kids:
                    return False, "Microsoft answered 404 (itemNotFound: The resource could not be found.)"
                return True, {"value": kids}
        found = re.match(r"^/v1\.0/users/([^/]+)/drive/items/([^/]+)/permanentDelete$", path)
        if found and method == "POST":
            iid = found.group(2)
            if iid in self.refuse_delete:
                return False, "Microsoft answered 423 (resourceLocked: The resource is locked.)"
            if iid not in self.items:
                return False, "Microsoft answered 404 (itemNotFound: The resource could not be found.)"
            del self.items[iid]
            self.permanently_deleted.append(iid)
            return True, {}
        return False, f"Microsoft answered 400 (the stand-in does not know {method} {path})"

    def put(self, url, data, headers):
        sid = url[len(self.upload_host):] if url.startswith(self.upload_host) else None
        sess = self.sessions.get(sid)
        self.puts.append((url, dict(headers), len(data), (sess or {}).get("path", "")))
        if not sess:
            return 404, None, "Microsoft answered 404 (no such upload session)"
        rng = re.match(r"^bytes (\d+)-(\d+)/(\d+)$", headers.get("Content-Range", ""))
        if not rng or int(headers.get("Content-Length", -1)) != len(data):
            return 400, None, "Microsoft answered 400 (bad range)"
        start, end, total = (int(x) for x in rng.groups())
        if start != len(sess["data"]) or end - start + 1 != len(data):
            return 416, None, "Microsoft answered 416 (range does not follow on)"
        if start > 0 and sess["path"].rsplit("/", 1)[-1] in self.refuse_midway:
            return 500, None, "Microsoft answered 500 (generalException: try again)"
        sess["data"] += data
        if end + 1 < total:
            return 202, {"nextExpectedRanges": [f"{end + 1}-"]}, None
        return 201, self._store(sess["user"], sess["path"], sess["data"]), None


def _folders(root):
    """The four folders the house keeps, as scratch copies with a file or two."""
    names = {"uploads": os.path.join(root, "uploads"),
             "room_photos": os.path.join(root, "room_photos"),
             "occasion_files": os.path.join(root, "occasion_files"),
             "mirrored": os.path.join(root, "mirrored")}
    for p in names.values():
        os.makedirs(p, exist_ok=True)
    sized = os.path.join(names["mirrored"], "sized")
    os.makedirs(sized, exist_ok=True)
    os.makedirs(os.path.join(names["uploads"], "contracts"), exist_ok=True)
    return names, sized


def _write(path, data):
    with open(path, "wb") as fh:
        fh.write(data)


def run():
    s = Suite("backup to OneDrive")
    conn = db()
    root = tempfile.mkdtemp(prefix="gudanes_test_backup_")
    saved = {name: getattr(m, name) for name in (
        "onedrive_request", "_graph_put_bytes", "onedrive_token", "onedrive_configured",
        "backup_onedrive_user", "backup_file_folders", "BACKUP_DATABASE_HOUR",
        "BACKUP_ONE_REQUEST_BYTES", "BACKUP_CHUNK_BYTES", "BACKUP_FILES_SECONDS",
        "graph_upload_chunk", "backup_remove", "BACKUP_KEEP_DAYS")}
    saved_env = {k: os.environ.get(k) for k in ("RAILWAY_VOLUME_MOUNT_PATH",
                                                "RAILWAY_GIT_COMMIT_SHA")}
    put_back = [
        _harness.keep_rows(conn, "audit_log", _harness.BACKUP_RECORD),
        _harness.keep_rows(conn, "automation_runs", "job_name IN ('backup_onedrive', 'backup_email')"),
        _harness.keep_rows(conn, "offsite_files", "1 = 1"),
        _harness.keep_rows(conn, "offsite_database_copies", "1 = 1"),
    ]
    try:
        _checks(s, conn, root)
    finally:
        for name, value in saved.items():
            setattr(m, name, value)
        for k, v in saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        conn.execute("DELETE FROM app_settings WHERE key = 'zzbk_marker'")
        conn.commit()
        for restore in put_back:
            restore()
        conn.close()
        shutil.rmtree(root, ignore_errors=True)
    return s


def _checks(s, conn, root):
    names, sized = _folders(root)
    fake = FakeOneDrive()

    def stand_in(f):
        """A fresh OneDrive, and the app pointed at it and at the scratch folders."""
        m.onedrive_request = f.request
        m._graph_put_bytes = f.put
        m.onedrive_token = lambda: TOKEN
        m.onedrive_configured = lambda: True
        m.backup_onedrive_user = lambda c: USER
        m.backup_file_folders = lambda: (
            ("uploads", names["uploads"], ()), ("room_photos", names["room_photos"], ()),
            ("occasion_files", names["occasion_files"], ()),
            ("mirrored", names["mirrored"], (sized,)))

    def job():
        """(worked, what it said, how it was refused or None)."""
        try:
            return True, m.run_backup_onedrive_job(conn), None
        except m.JobNotSetUp as e:
            return False, str(e), "not set up"
        except m.JobFailed as e:
            return False, str(e), "failed"

    def clean_slate():
        conn.execute("DELETE FROM offsite_files")
        conn.execute("DELETE FROM offsite_database_copies")
        conn.execute("DELETE FROM audit_log WHERE action = 'backup_onedrive'")
        conn.commit()

    stand_in(fake)
    m.BACKUP_DATABASE_HOUR = 0                  # any hour the suite happens to run at
    m.BACKUP_ONE_REQUEST_BYTES = 100 * 1024     # so a file of 700 KB takes a session
    m.BACKUP_CHUNK_BYTES = 320 * 1024
    clean_slate()
    today = m.house_today()
    db_name = f"{m.BACKUP_ONEDRIVE_FOLDER}/Database/gudanes-database-{today.isoformat()}.zip"

    contract = os.path.join(names["uploads"], "contracts", "Contrat Élodie.pdf")
    _write(contract, b"%PDF-1.4 contrat " * 50)
    big = os.path.join(names["room_photos"], "roll_big.mp4")
    big_bytes = bytes(range(256)) * 2734 + b"end"      # 699,907 bytes: three pieces
    _write(big, big_bytes)
    menu = os.path.join(names["occasion_files"], "menu-reveillon.pdf")
    _write(menu, b"%PDF-1.7 menu")
    photo = os.path.join(names["mirrored"], "hero.jpg")
    _write(photo, b"\xff\xd8\xff photo")
    _write(os.path.join(sized, "hero-800.jpg"), b"\xff\xd8\xff small")

    # ---------------------------------------------------------------------
    s.section("Only the live server sends, and only with OneDrive connected")
    for k in ("RAILWAY_VOLUME_MOUNT_PATH", "RAILWAY_GIT_COMMIT_SHA"):
        os.environ.pop(k, None)
    worked, said, how = job()
    s.check("a copy of the app with no Railway volume refuses",
            how == "not set up" and "live server" in said, detail=said)
    s.check("and asks Microsoft nothing", fake.calls == [] and fake.puts == [],
            detail=str(fake.calls[:3]))
    os.environ["RAILWAY_VOLUME_MOUNT_PATH"] = "/data"
    m.onedrive_configured = lambda: False
    worked, said, how = job()
    s.check("on the live server with OneDrive not connected, it says so",
            how == "not set up" and "not connected" in said and fake.calls == [], detail=said)
    m.onedrive_configured = lambda: True

    # ---------------------------------------------------------------------
    s.section("The first run: tonight's database, and every file")
    conn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('zzbk_marker', ?)",
                 (TAG + " written just now",))
    conn.commit()
    worked, said, how = job()
    s.check("it worked", worked, detail=said)
    s.check("and says where it went and what it sent",
            USER in (said or "") and "4 files sent" in (said or ""), detail=said)
    zipped = fake.at(db_name)
    s.check("the database is in Database/, named for the house's day", zipped is not None,
            detail=str(sorted(it["path"] for it in fake.items.values())))
    held = None
    if zipped:
        with zipfile.ZipFile(io.BytesIO(zipped["data"])) as zf:
            names_in = zf.namelist()
            s.check("the zip holds the database and a README",
                    "gudanes_hr.db" in names_in and "README.txt" in names_in, detail=str(names_in))
            readme = zf.read("README.txt").decode("utf-8")
            s.check("the README says how to put it back, and about the vault key",
                    "GUDANES_DB_PATH" in readme and "VAULT_ENCRYPTION_KEY" in readme)
            tmp = os.path.join(root, "restored.db")
            with open(tmp, "wb") as fh:
                fh.write(zf.read("gudanes_hr.db"))
        restored = sqlite3.connect(tmp)
        try:
            held = restored.execute(
                "SELECT value FROM app_settings WHERE key = 'zzbk_marker'").fetchone()
            users = restored.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        finally:
            restored.close()
        s.check("and the database in it opens, and is the house's as it is now",
                held is not None and held[0] == TAG + " written just now" and users > 0,
                detail=str(held))
    copies = conn.execute("SELECT * FROM offsite_database_copies WHERE onedrive_user = ?",
                          (USER,)).fetchall()
    s.check("the copy is written down, with where it went",
            len(copies) == 1 and copies[0]["house_day"] == today.isoformat()
            and copies[0]["item_id"] == (zipped or {}).get("id"), detail=str([dict(c) for c in copies]))
    s.check("and it counts as a backup leaving the building",
            m.backup_age_hours(conn) is not None and m.backup_age_hours(conn) < 1,
            detail=str(m.backup_age_hours(conn)))

    sent = fake.files()
    s.check("every file went, under Files/ in its own folder",
            set(sent) == {"uploads/contracts/Contrat Élodie.pdf", "room_photos/roll_big.mp4",
                          "occasion_files/menu-reveillon.pdf", "mirrored/hero.jpg"},
            detail=str(sorted(sent)))
    s.check("byte for byte", sent.get("room_photos/roll_big.mp4") == big_bytes
            and sent.get("uploads/contracts/Contrat Élodie.pdf") == open(contract, "rb").read())
    s.check("the sizes the site makes again by itself are left out",
            not any(p.startswith("mirrored/sized") for p in sent), detail=str(sorted(sent)))
    pieces = [n for _u, _h, n, at in fake.puts if at.endswith("roll_big.mp4")]
    s.check("the big file went in three pieces that follow on",
            pieces == [327680, 327680, 699907 - 655360], detail=str(pieces))
    s.check("and the house's token never went with a piece, the database's included",
            len(fake.puts) > 3 and not any(k.lower() == "authorization"
                                           for _u, h, _n, _a in fake.puts for k in h),
            detail=str([h for _u, h, _n, _a in fake.puts][:1]))

    # ---------------------------------------------------------------------
    s.section("The next run sends only what is new")
    fake.calls.clear()
    fake.puts.clear()
    worked, said, how = job()
    sends = [c for c in fake.calls if c[0] in ("PUT", "POST") and "permanentDelete" not in c[1]]
    s.check("nothing new, nothing sent", worked and sends == [] and fake.puts == [],
            detail=f"{said} {sends[:2]}")
    s.check("and the database is not taken twice in one night",
            "went up earlier" in (said or ""), detail=said)
    m.BACKUP_DATABASE_HOUR = 24                  # an hour that never comes
    conn.execute("DELETE FROM offsite_database_copies")
    conn.commit()
    worked, said, how = job()
    s.check("before two in the morning, the night's copy waits",
            worked and "goes after" in (said or "")
            and not any("Database" in c[1] for c in fake.calls if c[0] != "GET"), detail=said)
    m.BACKUP_DATABASE_HOUR = 0
    conn.execute("INSERT INTO offsite_database_copies VALUES (?, ?, ?, ?, 1, ?)",
                 (USER, today.isoformat(), db_name.rsplit("/", 1)[-1], (zipped or {}).get("id", "x"),
                  datetime.now(timezone.utc).isoformat()))
    conn.commit()

    s.section("A changed file replaces its copy, and leaves no earlier version")
    old_id = next(i for i, it in fake.items.items() if it["path"].endswith("menu-reveillon.pdf"))
    _write(menu, b"%PDF-1.7 menu, with the dessert changed")
    worked, said, how = job()
    now_at = fake.at(f"{m.BACKUP_ONEDRIVE_FOLDER}/Files/occasion_files/menu-reveillon.pdf")
    s.check("the new one is there", worked and now_at is not None
            and now_at["data"] == b"%PDF-1.7 menu, with the dessert changed", detail=said)
    s.check("the old one was deleted for good first, so OneDrive keeps no version of it",
            old_id in fake.permanently_deleted and now_at and now_at["versions"] == 0,
            detail=f"{fake.permanently_deleted} versions={now_at and now_at['versions']}")

    # ---------------------------------------------------------------------
    s.section("Thirty days: a file deleted here leaves OneDrive")
    os.remove(photo)
    worked, said, how = job()
    row = conn.execute("SELECT * FROM offsite_files WHERE path = 'mirrored/hero.jpg'").fetchone()
    s.check("a file gone from the server is noted, not deleted at once",
            row is not None and row["missing_since"]
            and fake.at(f"{m.BACKUP_ONEDRIVE_FOLDER}/Files/mirrored/hero.jpg") is not None)
    _write(photo, b"\xff\xd8\xff photo")
    os.utime(photo, (row["mtime"], row["mtime"]))
    job()
    back = conn.execute("SELECT missing_since FROM offsite_files "
                        "WHERE path = 'mirrored/hero.jpg'").fetchone()
    s.check("and if it comes back, it is no longer counted as gone",
            back is not None and back["missing_since"] is None)
    os.remove(photo)
    job()

    def age_missing(days):
        stamp = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        conn.execute("UPDATE offsite_files SET missing_since = ? WHERE path = 'mirrored/hero.jpg'",
                     (stamp,))
        conn.commit()

    age_missing(28)
    job()
    s.check("gone 28 days: still kept",
            fake.at(f"{m.BACKUP_ONEDRIVE_FOLDER}/Files/mirrored/hero.jpg") is not None)
    hero_id = fake.at(f"{m.BACKUP_ONEDRIVE_FOLDER}/Files/mirrored/hero.jpg")["id"]
    age_missing(29.01)
    worked, said, how = job()
    s.check("gone 29 days: deleted, so it is out inside the thirty",
            fake.at(f"{m.BACKUP_ONEDRIVE_FOLDER}/Files/mirrored/hero.jpg") is None
            and "1 file deleted from OneDrive" in (said or ""), detail=said)
    s.check("for good, not to the recycle bin", hero_id in fake.permanently_deleted
            and not any(c[0] == "DELETE" for c in fake.calls), detail=str(fake.permanently_deleted))
    s.check("and no longer written down",
            conn.execute("SELECT 1 FROM offsite_files WHERE path = 'mirrored/hero.jpg'").fetchone()
            is None)

    # ---------------------------------------------------------------------
    s.section("Thirty days: a night's database copy is deleted when it is thirty days old")
    folder = f"{m.BACKUP_ONEDRIVE_FOLDER}/Database"
    d30 = fake.put_item(f"{folder}/gudanes-database-{(today - timedelta(days=30)).isoformat()}.zip")
    d29 = fake.put_item(f"{folder}/gudanes-database-{(today - timedelta(days=29)).isoformat()}.zip")
    other = fake.put_item(f"{folder}/notes for the accountant.txt")
    # One sent to the OneDrive the house used before, which only the table knows.
    before = fake.put_item(f"{folder}/gudanes-database-{(today - timedelta(days=40)).isoformat()}.zip",
                           user=OLD_USER)
    conn.execute("INSERT INTO offsite_database_copies VALUES (?, ?, ?, ?, 1, ?)",
                 (OLD_USER, (today - timedelta(days=40)).isoformat(), "x.zip", before,
                  datetime.now(timezone.utc).isoformat()))
    conn.commit()
    worked, said, how = job()
    s.check("thirty days old: deleted, though only OneDrive knew of it",
            d30 in fake.permanently_deleted and d30 not in fake.items, detail=said)
    s.check("twenty-nine days old: kept", d29 in fake.items)
    s.check("anything else in the folder is left alone", other in fake.items)
    s.check("one sent to the OneDrive used before is found by the table and deleted too",
            before in fake.permanently_deleted and conn.execute(
                "SELECT 1 FROM offsite_database_copies WHERE onedrive_user = ?",
                (OLD_USER,)).fetchone() is None)
    s.check("and the run says so", "database copies 30 days old deleted" in (said or ""),
            detail=said)

    # ---------------------------------------------------------------------
    s.section("What Microsoft refuses is named, and the rest still go")
    bad = os.path.join(names["uploads"], "zz-refused.pdf")
    _write(bad, b"%PDF refused")
    fine = os.path.join(names["uploads"], "zz-fine.pdf")
    _write(fine, b"%PDF fine")
    fake.refuse_names = {"zz-refused.pdf"}
    worked, said, how = job()
    s.check("the run counts as failed", how == "failed", detail=said)
    s.check("and names the file and Microsoft's words",
            "uploads/zz-refused.pdf" in (said or "") and "not allowed" in (said or ""), detail=said)
    s.check("the other file still went", "uploads/zz-fine.pdf" in fake.files())
    fake.refuse_names = set()
    os.remove(bad)

    fake.refuse_midway = {"roll_big2.mp4"}
    big2 = os.path.join(names["room_photos"], "roll_big2.mp4")
    _write(big2, big_bytes)
    worked, said, how = job()
    s.check("a large file that fails halfway is named too, and not written down as sent",
            how == "failed" and "roll_big2.mp4" in (said or "")
            and "room_photos/roll_big2.mp4" not in fake.files()
            and conn.execute("SELECT 1 FROM offsite_files WHERE path = 'room_photos/roll_big2.mp4'"
                             ).fetchone() is None, detail=said)
    fake.refuse_midway = set()
    os.remove(big2)

    fake.upload_host = "https://zzbk.example.invalid/upload?session="
    _write(big2, big_bytes)
    fake.puts.clear()
    worked, said, how = job()
    s.check("an upload address that is not Microsoft's is not sent to",
            how == "failed" and "not one of its own" in (said or "")
            and not any(u.startswith("https://zzbk.example.invalid") for u, _h, _n, _a in fake.puts),
            detail=said)
    fake.upload_host = UPLOAD_HOST
    os.remove(big2)
    job()

    s.section("A run with more than its minute's worth says how many are left")
    for i in range(3):
        _write(os.path.join(names["uploads"], f"zz-batch-{i}.pdf"), b"%%PDF batch %d" % i)
    m.BACKUP_FILES_SECONDS = 0
    worked, said, how = job()
    s.check("one file, and the rest left for the next run",
            worked and "1 file sent, 2 still to send" in (said or ""), detail=said)
    m.BACKUP_FILES_SECONDS = 60
    job()
    s.check("which sends them", all(f"uploads/zz-batch-{i}.pdf" in fake.files() for i in range(3)))

    s.section("Two at once: the second leaves the first to finish")
    fake.calls.clear()
    m._BACKUP_ONEDRIVE_LOCK.acquire()
    try:
        worked, said, how = job()
    finally:
        m._BACKUP_ONEDRIVE_LOCK.release()
    s.check("it says so and asks Microsoft nothing",
            worked and "already being made" in (said or "") and fake.calls == [], detail=said)

    # ---------------------------------------------------------------------
    s.section("The owner home and the watch tasks count it")
    conn.execute(f"DELETE FROM audit_log WHERE {_harness.BACKUP_RECORD}")
    conn.commit()
    m.log_audit(conn, "backup_onedrive", today.isoformat(), "test copy", actor=None)
    conn.commit()
    with m.app.test_request_context("/"):
        blockers = [w["title"] for w in m.owner_home_warnings(conn, today)]
        found, _dropped = m.watch_task_findings(conn)
    s.check("a copy to OneDrive alone is a backup arriving on the owner home",
            "No backup is arriving" not in blockers, detail=str(blockers[:6]))
    s.check("and in the watch tasks", not any(k == "backup" for k, *_ in found))
    m.record_job_run(conn, "backup_onedrive", False, "Microsoft answered 507 (quotaLimitReached)")
    m.record_job_run(conn, "backup_onedrive", False, "Microsoft answered 507 (quotaLimitReached)")
    with m.app.test_request_context("/"):
        found, _dropped = m.watch_task_findings(conn)
    s.check("a failing OneDrive job behind a copy that still arrives is its own task",
            any(k == "job" and "backup_onedrive" in t for k, t, *_ in found),
            detail=str([t for k, t, *_ in found if k == "job"]))
    conn.execute(f"DELETE FROM audit_log WHERE {_harness.BACKUP_RECORD}")
    conn.commit()
    with m.app.test_request_context("/"):
        found, _dropped = m.watch_task_findings(conn)
    note = next((n for k, _t, n, _d, _p in found if k == "backup"), "")
    s.check("with no copy arriving, the backup task quotes the OneDrive job",
            "The backup to OneDrive has failed 2 runs in a row" in note
            and "quotaLimitReached" in note, detail=note[:200])
    s.check("and does not raise it a second time as a job task",
            not any(k == "job" and "backup_onedrive" in t for k, t, *_ in found))
    conn.execute("DELETE FROM automation_runs WHERE job_name = 'backup_onedrive'")
    conn.commit()

    # ---------------------------------------------------------------------
    s.section("Every folder kept on the volume is copied, or made again by itself")
    # Read from app.py itself, so a folder added beside the database next
    # month is found here without anybody remembering to list it.
    with open(m.__file__, encoding="utf-8") as fh:
        lines = fh.read().split("\n")
    kept = {}                                  # constant -> the folder name it joins on
    for i, line in enumerate(lines):
        named = re.match(r"^([A-Z][A-Z_]*_DIR) = ", line)
        if not named:
            continue
        statement = line
        while ((statement.rstrip().endswith("\\") or statement.count("(") > statement.count(")"))
               and i + 1 < len(lines)):
            i += 1
            statement += "\n" + lines[i]
        joined = re.search(r'os\.path\.join\(\s*(DATA_DIR|MIRROR_DIR),\s*"([^"]+)"\)', statement)
        if joined:
            kept[named.group(1)] = joined.group(2)
    copied = set(re.findall(r"\b([A-Z][A-Z_]*_DIR)\b", inspect.getsource(REAL_FOLDERS)))
    s.check("the folders on the volume are found at all",
            {"UPLOAD_DIR", "ROOM_PHOTO_DIR", "OCCASION_FILES_DIR", "MIRROR_DIR",
             "PIC_DIR", "PHOTO_DERIVED_DIR"} <= set(kept), detail=str(sorted(kept)))
    s.check("and each is copied or named as made again",
            set(kept) - copied - set(m.BACKUP_REMADE_FOLDERS) == set(),
            detail=str(sorted(set(kept) - copied - set(m.BACKUP_REMADE_FOLDERS))))
    anywhere = set(re.findall(r'os\.path\.join\(\s*DATA_DIR,\s*"([^"]+)"\)', "\n".join(lines)))
    s.check("and nothing else is kept beside the database under a name of its own",
            anywhere <= set(kept.values()), detail=str(sorted(anywhere - set(kept.values()))))

    # ---------------------------------------------------------------------
    s.section("The privacy notice says what this does")
    page = m.app.test_client().get("/privacy").get_data(as_text=True)
    ms = re.search(r"<dt>Microsoft</dt><dd>(.*?)</dd>", page, re.S)
    said_ms = ms.group(1) if ms else ""
    s.check("Microsoft's entry says it keeps the nightly copy, in OneDrive",
            "Each night it also keeps a copy" in said_ms and "OneDrive" in said_ms,
            detail=said_ms[-300:])
    s.check("and the thirty days, which is the number the code keeps to",
            m.BACKUP_KEEP_DAYS == 30 and "deleted when it is thirty days old" in said_ms
            and "deleted from OneDrive within thirty days" in said_ms)
    switch = next((e for e in m.AUTOMATION_SWITCHES if e["key"] == "automation_backup_onedrive_enabled"), {})
    s.check("the Automation page's words say thirty days too", "thirty days" in switch.get("what", ""))

    # ---------------------------------------------------------------------
    s.section("The switch, and Run now")
    s.check("it is on by default",
            m.AUTOMATION_SETTING_DEFAULTS.get("automation_backup_onedrive_enabled") == "1")
    s.check("it runs every hour",
            any(n == "backup_onedrive" and c == 3600 for n, _e, _i, c, _f in m.AUTOMATION_JOBS))
    oc, _ec, _owner, _emp = clients()
    page = oc.get("/admin/automation").get_data(as_text=True)
    s.check("the Automation page has it", "Backup to OneDrive" in page)
    r = oc.post("/admin/automation/run/backup_onedrive", follow_redirects=True)
    said = " ".join(flashes(r))
    s.check("Run now runs it and says what it did", r.status_code == 200
            and "Ran now" in said and USER in said, detail=said[:200])

    # ---------------------------------------------------------------------
    s.section("Negative controls")
    # Recycle bin instead of gone for good.
    clean_slate()
    f2 = FakeOneDrive()
    stand_in(f2)
    job()
    os.remove(menu)
    job()
    age = (datetime.now(timezone.utc) - timedelta(days=29.01)).isoformat()
    conn.execute("UPDATE offsite_files SET missing_since = ? WHERE path LIKE 'occasion_files/%'",
                 (age,))
    conn.commit()
    real_remove = m.backup_remove

    def to_the_bin(token, user, item_id):
        f2.calls.append(("DELETE", item_id, token))
        f2.items.pop(item_id, None)
        return None
    m.backup_remove = to_the_bin
    try:
        job()
    finally:
        m.backup_remove = real_remove
    s.check("NEG: a delete to the recycle bin would be seen (so the for-good check can fail)",
            any(c[0] == "DELETE" for c in f2.calls) and not f2.permanently_deleted)

    # The made-again sizes not left out.
    clean_slate()
    f3 = FakeOneDrive()
    stand_in(f3)
    m.backup_file_folders = lambda: (("mirrored", names["mirrored"], ()),)
    job()
    s.check("NEG: without leaving sized/ out, its files would go (so the check can fail)",
            any(p.startswith("mirrored/sized") for p in f3.files()))

    # A token on the pieces.
    clean_slate()
    f4 = FakeOneDrive()
    stand_in(f4)
    real_chunk = m.graph_upload_chunk
    m.graph_upload_chunk = lambda url, piece, start, total: m._graph_put_bytes(url, piece, {
        "Authorization": f"Bearer {TOKEN}", "Content-Length": str(len(piece)),
        "Content-Range": f"bytes {start}-{start + len(piece) - 1}/{total}"})
    try:
        job()
    finally:
        m.graph_upload_chunk = real_chunk
    s.check("NEG: a token on the pieces would be seen (so the no-token check can fail)",
            any(k.lower() == "authorization" for _u, h, _n, _a in f4.puts for k in h))

    # Thirty-one days kept instead of thirty.
    clean_slate()
    f5 = FakeOneDrive()
    stand_in(f5)
    old = f5.put_item(f"{m.BACKUP_ONEDRIVE_FOLDER}/Database/gudanes-database-"
                      f"{(today - timedelta(days=30)).isoformat()}.zip")
    m.BACKUP_KEEP_DAYS = 31
    try:
        job()
    finally:
        m.BACKUP_KEEP_DAYS = 30
    s.check("NEG: kept a day longer, the thirty-day-old copy would stay (so the check can fail)",
            old in f5.items)

    # Not on the live server, and sending anyway.
    for k in ("RAILWAY_VOLUME_MOUNT_PATH", "RAILWAY_GIT_COMMIT_SHA"):
        os.environ.pop(k, None)
    real_here = m.backup_runs_here
    m.backup_runs_here = lambda: True
    clean_slate()
    f6 = FakeOneDrive()
    stand_in(f6)
    try:
        job()
    finally:
        m.backup_runs_here = real_here
    s.check("NEG: without the live-server check, a PC would send (so the refusal check can fail)",
            f6.calls != [])
    clean_slate()


REAL_FOLDERS = m.backup_file_folders


if __name__ == "__main__":
    print(run().report())
