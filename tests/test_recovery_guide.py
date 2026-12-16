"""The recovery guide goes from the server every Monday, as it stands that day.

WHY (owner, 15 Dec 2026). A guide to getting the site and its data back, sent
to ariege@ once a week, "in case anything happens to me". It was sent by a
scheduled task on the owner's own computer, which runs only while that
computer is on and its app is open -- so in exactly the case it is for, it
stops. run_recovery_guide_job sends it from the server instead.

WHAT IS HELD HERE.
- The words are RECOVERY-GUIDE.md, read when it goes: editing the file changes
  the next email, and no copy of the guide lives in app.py.
- One line on how fresh the backups are, from the audit log and the backup
  jobs' own last word. Older than BACKUP_STALE_HOURS (or none ever), it is a
  warning and comes before everything; fresh, it sits under the title. A
  download to somebody's own computer does not make the copies look fresh.
- No attachment, and no secret: no value of a key, token or password from
  the environment reaches the email, even when a backup job's error message
  quotes one; a guide file holding one is not sent at all.
- Monday morning on the house's clock, once; a Monday missed goes the next
  morning; a failed send is tried again the next morning; switched off,
  nothing goes. The run ends however it went (restart-safe jobs).
- The recipient is a setting, ariege@ by default, checked with EMAIL_RE when
  saved and again when read.

send_email is stood in for: nothing is sent. The database is the harness's
throwaway copy, and every row this suite writes is put back.
"""
import collections
import os
import shutil
import tempfile
from datetime import timedelta

from _harness import Suite, clients, db, flashes, keep_rows
import _harness

m = _harness.m

TAG = "ZZRG"
JOB = "recovery_guide"
SWITCH = "automation_recovery_guide_enabled"
SENTINEL_NAME = "ZZRG_PROVIDER_API_KEY"
SENTINEL = "zzrg-sentinel-9f8e7d6c5b4a3210"


class Mail:
    """send_email, stood in for: every letter kept here, nothing sent."""

    def __init__(self, works=True):
        self.sent, self.works = [], works

    def __call__(self, to_address, subject, body, *args, **kw):
        self.sent.append({"to": to_address, "subject": subject, "body": body,
                          "args": args, "kw": kw})
        if not self.works and kw.get("report") is not None:
            kw["report"]["why"] = f"{TAG} the provider said no"
        return self.works


def _send(conn, mail):
    """Run the job once with `mail` standing in for send_email, inside the
    stand-in request the automation tick gives every job."""
    real = m.send_email
    m.send_email = mail
    try:
        with m.app.test_request_context():
            return m.run_recovery_guide_job(conn)
    finally:
        m.send_email = real


def _backups(conn, **ago):
    """Leave exactly these backups in the audit log: action=hours ago."""
    conn.execute(f"DELETE FROM audit_log WHERE {_harness.BACKUP_RECORD}")
    for action, hours in ago.items():
        stamp = (m.datetime.now(m.timezone.utc) - timedelta(hours=hours)).isoformat()
        conn.execute("INSERT INTO audit_log (actor_user_id, action, target, created_at) "
                     "VALUES (NULL, ?, ?, ?)", (action, TAG, stamp))
    conn.commit()


def _job_says(conn, job, status=None, message="", fails=0):
    conn.execute("DELETE FROM automation_runs WHERE job_name = ?", (job,))
    if status:
        conn.execute("""INSERT INTO automation_runs (job_name, last_ran_at, last_status,
                          last_message, consecutive_failures)
                        VALUES (?, ?, ?, ?, ?)""",
                     (job, m.datetime.now(m.timezone.utc).isoformat(), status, message, fails))
    conn.commit()


def _setting(conn, key, value):
    if value is None:
        conn.execute("DELETE FROM app_settings WHERE key = ?", (key,))
    else:
        conn.execute("INSERT INTO app_settings (key, value) VALUES (?, ?) "
                     "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
    conn.commit()


def _guide_file(words):
    """A guide of the suite's own, where the job reads it from."""
    folder = tempfile.mkdtemp(prefix="zzrg-")
    path = os.path.join(folder, "RECOVERY-GUIDE.md")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(words)
    return folder, path


def _letter(mail):
    """(plain, html) of the last letter sent."""
    last = mail.sent[-1]
    return last["body"], last["kw"].get("html") or ""


# --- the house's clock, stood still ------------------------------------------

def _local(y, mo, d, h, mi=0):
    """A moment on the house's clock, as UTC."""
    return m.datetime(y, mo, d, h, mi, tzinfo=m.LOCAL_TZ).astimezone(m.timezone.utc)


def _tick_at(conn, moment, mail):
    """One pass of the real automation tick at `moment`, with only this job
    in its list and every other switch off, its own read from the house's
    settings. The job's work, the claim, the window and the week are all the
    real code's."""
    real_dt, real_jobs, real_settings, real_send = (
        m.datetime, m.AUTOMATION_JOBS, m.get_automation_settings, m.send_email)

    class Frozen(real_dt):
        @classmethod
        def now(cls, tz=None):
            return moment.astimezone(tz) if tz else moment.astimezone(m.LOCAL_TZ).replace(tzinfo=None)

    ours = [j for j in real_jobs if j[0] == JOB]
    try:
        m.AUTOMATION_JOBS = ours
        m.get_automation_settings = lambda c: collections.defaultdict(
            lambda: "0", {SWITCH: real_settings(c)[SWITCH]})
        m.send_email = mail
        m.datetime = Frozen
        m.automation_tick()
    finally:
        m.datetime, m.AUTOMATION_JOBS, m.get_automation_settings, m.send_email = (
            real_dt, real_jobs, real_settings, real_send)
    return len(ours)


def _last_went(conn, moment):
    """The job last worked (and last ran) at `moment`."""
    stamp = moment.isoformat()
    conn.execute("DELETE FROM automation_runs WHERE job_name = ?", (JOB,))
    conn.execute("""INSERT INTO automation_runs (job_name, last_ran_at, last_ok_at, last_status)
                    VALUES (?, ?, ?, 'ok')""", (JOB, stamp, stamp))
    conn.commit()


def _run_row(conn):
    return conn.execute("SELECT * FROM automation_runs WHERE job_name = ?", (JOB,)).fetchone()


# --- the checks ---------------------------------------------------------------

def _registered(s):
    s.section("It is a job of the house's, on by default, to ariege@")
    entry = [j for j in m.AUTOMATION_JOBS if j[0] == JOB]
    s.check("it is in the automation loop, beside the backup by email",
            len(entry) == 1 and entry[0][1] == SWITCH and entry[0][4] is m.run_recovery_guide_job,
            detail=str(entry))
    s.check("switched on unless somebody switches it off",
            m.AUTOMATION_SETTING_DEFAULTS.get(SWITCH) == "1")
    s.check("on the Automation page, with its address beside it",
            any(e["key"] == SWITCH and e["job"] == JOB
                and ("automation_recovery_guide_to", "Send it to", "email") in e.get("fields", ())
                for e in m.AUTOMATION_SWITCHES))
    s.check("to ariege@ by default",
            m.RECOVERY_GUIDE_TO_DEFAULT == "ariege@chateaugudanes.com"
            and m.AUTOMATION_SETTING_DEFAULTS["automation_recovery_guide_to"]
            == "ariege@chateaugudanes.com")
    s.check("on Mondays", m.JOB_WEEKDAYS.get(JOB) == 0, detail=str(m.JOB_WEEKDAYS))
    window = m.JOB_HOURS.get(JOB)
    s.check("in the morning, on the house's clock",
            bool(window) and 6 <= window[0] < window[1] <= 12, detail=str(window))
    s.check("with the subject it was asked for",
            m.RECOVERY_GUIDE_SUBJECT == "Château de Gudanes: how to recover the website "
                                        "and its data (weekly copy)")
    s.check("and the mail log names the letter",
            m.LETTERS_IN_CODE.get("run_recovery_guide_job", "").startswith("To the house"))


def _the_file_is_the_words(s, conn):
    s.section("The words are RECOVERY-GUIDE.md, read when it goes")
    s.check("the guide is in the repository beside app.py",
            os.path.isfile(m.RECOVERY_GUIDE_PATH)
            and os.path.dirname(m.RECOVERY_GUIDE_PATH) == m.BASE_DIR,
            detail=m.RECOVERY_GUIDE_PATH)
    with open(m.RECOVERY_GUIDE_PATH, encoding="utf-8") as fh:
        guide = fh.read()
    with open(m.__file__, encoding="utf-8") as fh:
        source = fh.read()
    # Past its title, which is also the email's subject, as the brief set it.
    copied = [line for line in (l.strip("#-*0123456789. ").strip()
                                for l in guide.splitlines()[1:])
              if len(line) > 50 and line in source]
    s.check("and no sentence of it is kept in app.py as well", not copied, detail=str(copied[:2]))

    _backups(conn, backup_onedrive=3)
    mail = Mail()
    _send(conn, mail)
    plain, html = _letter(mail)
    s.check("the real guide goes as it stands",
            "If data is lost or damaged" in plain and "If data is lost or damaged" in html
            and "Gudanes backups" in html, detail=plain[:200])

    real_path = m.RECOVERY_GUIDE_PATH
    folder, path = _guide_file(f"# {TAG} guide\n\nFirst wording: the blue door.\n")
    try:
        m.RECOVERY_GUIDE_PATH = path
        mail = Mail()
        _send(conn, mail)
        first, first_html = _letter(mail)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(f"# {TAG} guide\n\nSecond wording: the green gate.\n")
        _send(conn, mail)
        second, second_html = _letter(mail)
        s.check("what the file says is what goes",
                "the blue door" in first and "the blue door" in first_html, detail=first)
        s.check("and editing the file changes the next email",
                "the green gate" in second and "the green gate" in second_html
                and "the blue door" not in second + second_html, detail=second)

        os.remove(path)
        mail = Mail()
        try:
            _send(conn, mail)
            failed = None
        except m.JobFailed as e:
            failed = str(e)
        s.check("no file, no email, and the job says why",
                not mail.sent and failed and "not on the server" in failed, detail=failed)
    finally:
        m.RECOVERY_GUIDE_PATH = real_path
        shutil.rmtree(folder, ignore_errors=True)


def _drawn(s, conn):
    s.section("Drawn as HTML, and the file is never markup")
    _backups(conn, backup_onedrive=3)
    mail = Mail()
    _send(conn, mail)
    _plain, html = _letter(mail)
    s.check("headings, lists and bold come through",
            "<h1" in html and "<h2" in html and "<ul" in html and "<ol" in html
            and "<strong>Gudanes backups</strong>" in html and "<code" in html,
            detail=html[:300])
    s.check("and every list it opens, it closes",
            all(html.count(f"<{t}") == html.count(f"</{t}>") for t in ("ul", "ol", "li")),
            detail=str({t: (html.count(f"<{t}"), html.count(f"</{t}>")) for t in ("ul", "ol", "li")}))
    s.check("a list inside a list stays inside it",
            "Each one is deleted after 30 days" in html.split("</ul>")[0], detail="")

    real_path = m.RECOVERY_GUIDE_PATH
    folder, path = _guide_file(f"# {TAG}\n\nA line with <script>alert(1)</script> in it.\n")
    try:
        m.RECOVERY_GUIDE_PATH = path
        _send(conn, mail)
        _plain, html = _letter(mail)
        s.check("anything in the file that looks like markup is shown, not run",
                "<script>" not in html and "&lt;script&gt;" in html, detail=html[-200:])
    finally:
        m.RECOVERY_GUIDE_PATH = real_path
        shutil.rmtree(folder, ignore_errors=True)


def _freshness(s, conn):
    s.section("One line on how fresh the backups are")
    title = "# Château de Gudanes: how to recover the website and its data"

    _backups(conn, backup_onedrive=3, backup_auto_sent=20)
    _job_says(conn, "backup_onedrive")
    _job_says(conn, "backup_email")
    mail = Mail()
    _send(conn, mail)
    plain, html = _letter(mail)
    s.check("fresh: it says so", "The backups are up to date" in plain
            and "The backups are up to date" in html, detail=plain[:300])
    s.check("names where each copy is", "in OneDrive" in plain and "by email" in plain,
            detail=plain[:300])
    s.check("and is no warning", "WARNING" not in plain and "WARNING" not in html)
    s.check("it sits under the guide's title",
            plain.startswith(title) and plain.find("up to date") > len(title)
            and -1 < html.find("<h1") < html.find("up to date"), detail=plain[:200])

    _backups(conn, backup_onedrive=m.BACKUP_STALE_HOURS - 1)
    _send(conn, mail)
    plain, _html = _letter(mail)
    s.check(f"an hour inside {m.BACKUP_STALE_HOURS} hours is still fresh",
            "WARNING" not in plain, detail=plain[:200])

    for label, ago in ((f"an hour past {m.BACKUP_STALE_HOURS} hours", m.BACKUP_STALE_HOURS + 1),
                       ("sixty hours", 60)):
        _backups(conn, backup_auto_sent=ago)
        _send(conn, mail)
        plain, html = _letter(mail)
        s.check(f"stale at {label}: it is a warning", plain.startswith("WARNING")
                and "WARNING" in html, detail=plain[:200])
        s.check(f"stale at {label}: and it comes before the guide's title",
                "WARNING" in html and "WARNING" in plain
                and html.find("WARNING") < html.find("<h1")
                and plain.find("WARNING") < plain.find(title), detail=html[:300])

    _backups(conn)
    _send(conn, mail)
    plain, _html = _letter(mail)
    s.check("none ever: a warning that says so",
            plain.startswith("WARNING") and "no record of a backup ever" in plain,
            detail=plain[:200])

    _backups(conn, backup_downloaded=1)
    _send(conn, mail)
    plain, _html = _letter(mail)
    s.check("a download to somebody's own computer does not make the copies fresh",
            plain.startswith("WARNING"), detail=plain[:200])

    _backups(conn, backup_onedrive=3)
    _job_says(conn, "backup_email", "failed", f"{TAG} the mailbox is full", fails=3)
    _send(conn, mail)
    plain, html = _letter(mail)
    s.check("a backup job that is failing says so, in its own words",
            "The backup by email has failed 3 runs in a row" in plain
            and f"{TAG} the mailbox is full" in plain and f"{TAG} the mailbox is full" in html,
            detail=plain[:400])
    _job_says(conn, "backup_email")


def _nothing_secret(s, conn):
    s.section("No attachment, and nothing secret")
    os.environ[SENTINEL_NAME] = SENTINEL
    real_path = m.RECOVERY_GUIDE_PATH
    folder = None
    try:
        _backups(conn, backup_onedrive=3)
        _job_says(conn, "backup_onedrive", "failed",
                  f"Microsoft said: bad request for key {SENTINEL}", fails=2)
        mail = Mail()
        _send(conn, mail)
        letter = mail.sent[-1]
        plain, html = _letter(mail)
        s.check("one letter, with no attachment and no calendar file",
                len(mail.sent) == 1 and not letter["args"]
                and not letter["kw"].get("attachments") and not letter["kw"].get("ics_content")
                and not letter["kw"].get("pictures"), detail=str(letter["kw"].keys()))
        s.check("and not kept in the outbox to arrive twice", letter["kw"].get("keep") is False)
        s.check("a key a backup job's error quotes is left out of it",
                SENTINEL not in plain and SENTINEL not in html
                and "[a key, left out]" in plain, detail=plain[:400])
        secrets = {k: v for k, v in os.environ.items()
                   if m.SECRET_ENV_NAME.search(k) and v and len(v.strip()) >= 8}
        leaked = sorted(k for k, v in secrets.items() if v in plain or v in html)
        s.check(f"no value of any of the {len(secrets)} keys, tokens or passwords in the "
                "environment is in it", not leaked and SENTINEL_NAME in secrets,
                detail=str(leaked))
        flask_key = m.app.secret_key if isinstance(m.app.secret_key, str) else ""
        s.check("nor the site's own signing key",
                not flask_key or (flask_key not in plain and flask_key not in html))

        folder, path = _guide_file(f"# {TAG}\n\nThe vault key is {SENTINEL}.\n")
        m.RECOVERY_GUIDE_PATH = path
        mail = Mail()
        try:
            _send(conn, mail)
            failed = None
        except m.JobFailed as e:
            failed = str(e)
        s.check("a guide file holding a key is not sent at all", not mail.sent and failed,
                detail=failed)
        s.check("and the job names the key, never what it is",
                failed and SENTINEL_NAME in failed and SENTINEL not in failed, detail=failed)
    finally:
        os.environ.pop(SENTINEL_NAME, None)
        m.RECOVERY_GUIDE_PATH = real_path
        if folder:
            shutil.rmtree(folder, ignore_errors=True)
        _job_says(conn, "backup_onedrive")


def _who_gets_it(s, conn, oc):
    s.section("Who gets it: a setting, checked as the technical address is")
    key = m.RECOVERY_GUIDE_TO_KEY
    _setting(conn, key, None)
    s.check("nothing set: ariege@", m.recovery_guide_to(conn) == "ariege@chateaugudanes.com")
    _setting(conn, key, "zzrg.guide@example.invalid")
    s.check("set: there", m.recovery_guide_to(conn) == "zzrg.guide@example.invalid")
    mail = Mail()
    _backups(conn, backup_onedrive=3)
    _send(conn, mail)
    s.check("and the email goes there", mail.sent[-1]["to"] == "zzrg.guide@example.invalid")
    _setting(conn, key, "ariege@@chateaugudanes")
    s.check("a row edited by hand into a typo goes back to ariege@ rather than nowhere",
            m.recovery_guide_to(conn) == "ariege@chateaugudanes.com")

    _setting(conn, key, "zzrg.kept@example.invalid")
    r = oc.post("/admin/automation/settings",
                data={SWITCH: "on", key: "not an address"}, follow_redirects=True)
    said = " ".join(flashes(r))
    s.check("saving something that is not an address keeps the one there",
            conn.execute("SELECT value FROM app_settings WHERE key = ?",
                         (key,)).fetchone()["value"] == "zzrg.kept@example.invalid")
    s.check("and says so", "is not an email address" in said
            and "zzrg.kept@example.invalid" in said, response=r, detail=said)
    r = oc.post("/admin/automation/settings",
                data={SWITCH: "on", key: "zzrg.new@example.invalid"}, follow_redirects=True)
    s.check("saving an address saves it", m.recovery_guide_to(conn) == "zzrg.new@example.invalid",
            response=r)
    r = oc.post("/admin/automation/settings", data={SWITCH: "on"}, follow_redirects=True)
    s.check("a form without the field leaves it alone",
            m.recovery_guide_to(conn) == "zzrg.new@example.invalid"
            and "is not an email address" not in " ".join(flashes(r)))

    page = oc.get("/admin/automation").get_data(as_text=True)
    row = page[page.find(f'id="{SWITCH}"'):]
    row = row[:row.find('<div class="auto-row', 10)]
    s.check("the Automation page shows it beside the switch, as an address",
            f'name="{key}"' in row and 'type="email"' in row
            and 'value="zzrg.new@example.invalid"' in row, detail=row[:600])
    routes = dict(m.email_health(conn)["house_mail"])
    s.check("and the Guest email page lists it with the house's own mail",
            routes.get("The weekly recovery guide") == "zzrg.new@example.invalid",
            detail=str(routes))


def _mondays(s, conn):
    s.section("Monday morning, once; a missed Monday goes the next morning")
    _backups(conn, backup_onedrive=3)
    _setting(conn, SWITCH, "1")
    monday, tuesday = (2027, 1, 4), (2027, 1, 5)
    _last_went(conn, _local(2026, 12, 28, 9, 5))

    mail = Mail()
    ran = _tick_at(conn, _local(*monday, 7, 30), mail)
    s.check("(the tick ran this job alone)", ran == 1)
    s.check("not before the morning window", not mail.sent)
    _tick_at(conn, _local(*monday, 9, 0), mail)
    s.check("Monday at nine, it goes", len(mail.sent) == 1, detail=str(len(mail.sent)))
    row = _run_row(conn)
    s.check("and the run is over, not left in hand",
            row["running_since"] is None and JOB not in m._JOBS_IN_HAND
            and row["last_status"] == "ok", detail=str(dict(row)))
    _tick_at(conn, _local(*monday, 10, 30), mail)
    _tick_at(conn, _local(*tuesday, 9, 0), mail)
    s.check("not again that morning, nor on Tuesday", len(mail.sent) == 1,
            detail=str(len(mail.sent)))
    _tick_at(conn, _local(2027, 1, 11, 9, 0), mail)
    s.check("and again the next Monday", len(mail.sent) == 2, detail=str(len(mail.sent)))

    _last_went(conn, _local(2026, 12, 28, 9, 5))
    mail = Mail()
    _tick_at(conn, _local(*tuesday, 9, 30), mail)
    s.check("Monday missed (the site was down): it goes Tuesday morning",
            len(mail.sent) == 1, detail=str(len(mail.sent)))
    _tick_at(conn, _local(2027, 1, 6, 9, 30), mail)
    s.check("and not again on Wednesday", len(mail.sent) == 1)

    s.section("A failed send is tried again the next morning")
    _last_went(conn, _local(2026, 12, 28, 9, 5))
    broken = Mail(works=False)
    recorded = conn.execute("SELECT COUNT(*) FROM audit_log "
                            "WHERE action = 'recovery_guide_sent'").fetchone()[0]
    _tick_at(conn, _local(*monday, 9, 0), broken)
    row = _run_row(conn)
    s.check("it shows as failed, and why", row["last_status"] == "failed"
            and f"{TAG} the provider said no" in (row["last_message"] or ""),
            detail=str(dict(row)))
    s.check("and the run is over", row["running_since"] is None and JOB not in m._JOBS_IN_HAND)
    s.check("nothing is recorded as sent",
            broken.sent and conn.execute(
                "SELECT COUNT(*) FROM audit_log WHERE action = 'recovery_guide_sent'"
            ).fetchone()[0] == recorded)
    mail = Mail()
    _tick_at(conn, _local(*monday, 10, 0), mail)
    s.check("not hammered again the same morning", not mail.sent)
    _tick_at(conn, _local(*tuesday, 9, 0), mail)
    s.check("tried again on Tuesday morning, and goes", len(mail.sent) == 1)

    s.section("Switched off, nothing goes")
    _last_went(conn, _local(2026, 12, 28, 9, 5))
    _setting(conn, SWITCH, "0")
    mail = Mail()
    _tick_at(conn, _local(*monday, 9, 0), mail)
    _tick_at(conn, _local(*tuesday, 9, 0), mail)
    s.check("not on Monday, nor any morning after", not mail.sent, detail=str(len(mail.sent)))
    _setting(conn, SWITCH, "1")
    _tick_at(conn, _local(*tuesday, 10, 0), mail)
    s.check("(and switched back on, it goes: the check above is not passing by accident)",
            len(mail.sent) == 1)


def _sent_is_recorded(s, conn):
    s.section("What went is written down")
    _backups(conn, backup_onedrive=3)
    _setting(conn, m.RECOVERY_GUIDE_TO_KEY, None)
    said = _send(conn, Mail())
    row = conn.execute("SELECT * FROM audit_log WHERE action = 'recovery_guide_sent' "
                       "ORDER BY id DESC LIMIT 1").fetchone()
    s.check("in the audit log, with where it went",
            row is not None and row["target"] == "ariege@chateaugudanes.com",
            detail=str(dict(row)) if row else "")
    s.check("and in the job's own words", said == "sent to ariege@chateaugudanes.com",
            detail=said)


def run():
    s = Suite("The recovery guide goes every Monday")
    oc, _ec, _o, _e = clients()
    conn = db()
    put_back = [
        keep_rows(conn, "audit_log", _harness.BACKUP_RECORD),
        keep_rows(conn, "audit_log", "action = 'recovery_guide_sent'"),
        keep_rows(conn, "automation_runs",
                  "job_name IN ('backup_email', 'backup_onedrive', 'recovery_guide')"),
    ]
    # The whole settings table, as test_automation_switches keeps it: the
    # form this suite posts sets every switch it does not carry to off.
    every_setting = {r["key"]: r["value"] for r in conn.execute(
        "SELECT key, value FROM app_settings").fetchall()}
    try:
        _registered(s)
        _the_file_is_the_words(s, conn)
        _drawn(s, conn)
        _freshness(s, conn)
        _nothing_secret(s, conn)
        _who_gets_it(s, conn, oc)
        _mondays(s, conn)
        _sent_is_recorded(s, conn)
    finally:
        for undo in put_back:
            undo()
        for key, value in every_setting.items():
            conn.execute("INSERT INTO app_settings (key, value) VALUES (?, ?) "
                         "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
        for (key,) in conn.execute("SELECT key FROM app_settings").fetchall():
            if key not in every_setting:
                conn.execute("DELETE FROM app_settings WHERE key = ?", (key,))
        conn.commit()
        conn.close()
    return s


if __name__ == "__main__":
    print(run().report())
