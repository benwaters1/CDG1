"""The backup that stops arriving has to say so.

run_backup_email_job records an audit line only on success. When the mail
account is missing it returns a string into the automation log and stops:
no exception, no flag, nothing red on any page. That is the failure this
guards — not a backup that errors, but one that quietly never happens.

The dashboard's own backup_stale flag is 30 days, which is a month of
silence on a job that runs nightly. These checks are about readiness, where
it should show up within two cycles.
"""
from datetime import datetime, timedelta, timezone

import _harness
from _harness import Suite

import app as m


def _readiness(conn):
    """The backup row out of the readiness checklist, or None."""
    for row in m.readiness_checks(conn):
        if row["label"] == "Backups arriving":
            return row
    return None


def _set_backup(conn, hours_ago=None, enabled=True, interval="24", onedrive=False,
                kind="backup_auto_sent"):
    """The email backup's switch and schedule, the OneDrive copy's switch, and
    one backup of `kind` that long ago. The OneDrive copy is off unless asked
    for: most of these checks are about the email, and the nightly copy sets
    its own pace whenever it is on."""
    conn.execute(f"DELETE FROM audit_log WHERE {_harness.BACKUP_RECORD}")
    for key, value in (("automation_backup_email_enabled", "1" if enabled else "0"),
                       ("automation_backup_interval_hours", interval),
                       ("automation_backup_onedrive_enabled", "1" if onedrive else "0")):
        conn.execute("INSERT INTO app_settings (key, value) VALUES (?, ?) "
                     "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
    if hours_ago is not None:
        stamp = (datetime.now(timezone.utc) - timedelta(hours=hours_ago)).isoformat()
        conn.execute("INSERT INTO audit_log (actor_user_id, action, target, created_at) "
                     "VALUES (NULL, ?, 'test', ?)", (kind, stamp))
    conn.commit()


def _set_last_run(conn, status=None, message="", fails=0, job="backup_email"):
    """What the scheduled job recorded about its own last attempt."""
    conn.execute("DELETE FROM automation_runs WHERE job_name = ?", (job,))
    if status is not None:
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """INSERT INTO automation_runs (job_name, last_ran_at, last_status,
                 last_message, consecutive_failures)
               VALUES (?, ?, ?, ?, ?)""", (job, now, status, message, fails))
    conn.commit()


def run():
    s = Suite("backup_alert")
    conn = m.get_db()
    # Every suite after this one reads the same backup record, job row and
    # schedule. Writing a fresh backup at the end is not leaving it as found:
    # it hid the missing-backup task from test_job_outcomes on any run that
    # did not happen to wipe the record in between.
    put_back = [
        _harness.keep_rows(conn, "audit_log", _harness.BACKUP_RECORD),
        _harness.keep_rows(conn, "automation_runs",
                           "job_name IN ('backup_email', 'backup_onedrive')"),
        _harness.keep_rows(conn, "app_settings",
                           "key IN ('automation_backup_email_enabled', "
                           "'automation_backup_interval_hours', "
                           "'automation_backup_onedrive_enabled')"),
    ]
    try:
        _checks(s, conn)
    finally:
        for restore in put_back:
            restore()
    return s


def _checks(s, conn):
    # The check has to exist at all. A readiness page that never mentions
    # backups reads as "nothing wrong with them".
    _set_backup(conn, hours_ago=2)
    row = _readiness(conn)
    s.check("readiness has a backup check", row is not None)
    if row is None:
        return

    s.check("a backup 2h ago is fine", row["ok"] is True)
    s.check("the healthy line says when", "2h ago" in row["detail"] or "0h ago" in row["detail"])

    # One missed night is not an alarm — the job runs on a cooldown, a
    # restart or a slow send can push it past 24h honestly.
    _set_backup(conn, hours_ago=30)
    s.check("one missed cycle is tolerated", _readiness(conn)["ok"] is True)

    # Two is. This is the real case: nothing errored, nothing was logged,
    # the volume is now the only copy of the business.
    _set_backup(conn, hours_ago=80)
    stale = _readiness(conn)
    s.check("two missed cycles is flagged", stale["ok"] is False)

    # It used to say the job was failing silently, which was true when that was
    # written: the job recorded only successes. It records every outcome now,
    # so the page can say WHY instead of guessing, and the three causes are
    # three different jobs for the owner.
    _set_last_run(conn, "failed", "send failed: SMTP auth rejected", 3)
    failed = _readiness(conn)
    s.check("a recorded failure is quoted, not guessed at",
            "SMTP auth rejected" in failed["detail"], detail=failed["detail"][:150])
    s.check("with how long it has been failing",
            "3 runs in a row" in failed["detail"], detail=failed["detail"][:150])

    # The worst of the three, and the one a human would never guess: the job
    # believes it worked, so a copy is being made and is not arriving.
    _set_last_run(conn, "ok", "sent to owner@example.invalid (412KB)")
    lying = _readiness(conn)
    s.check("a job that reports success but no backup arrived says so",
            "reports success" in lying["detail"], detail=lying["detail"][:150])
    s.check("and points at the address rather than the job",
            "address" in lying["detail"], detail=lying["detail"][:150])

    _set_last_run(conn, None)
    never_ran = _readiness(conn)
    s.check("a job that has never run says that instead",
            "never run" in never_ran["detail"], detail=never_ran["detail"][:150])
    s.check("it still points at where to look", "Automation" in never_ran["detail"],
            detail=never_ran["detail"][:150])

    # Never backed up at all is worse, not better, than an old one — the
    # empty case must not read as healthy just because nothing is stale.
    _set_backup(conn, hours_ago=None)
    never = _readiness(conn)
    s.check("never backed up is flagged", never["ok"] is False)
    s.check("never backed up says so", "ever been taken" in never["detail"])

    # Switched off is a decision, but the page still shouldn't imply cover.
    _set_backup(conn, hours_ago=2, enabled=False)
    off = _readiness(conn)
    s.check("backups switched off is flagged", off["ok"] is False)
    s.check("switched off says nothing is being copied", "switched off" in off["detail"])

    # The window follows the configured interval. Someone who moves the job
    # to weekly should not get a permanent red light for doing so.
    _set_backup(conn, hours_ago=80, interval="168")
    s.check("a weekly schedule tolerates 80h", _readiness(conn)["ok"] is True)
    _set_backup(conn, hours_ago=400, interval="168")
    s.check("a weekly schedule still catches 400h", _readiness(conn)["ok"] is False)

    # The nightly copy to OneDrive (11 Dec 2026) is a backup as much as the
    # email is: with it on, the email switched off is not "nothing is being
    # copied", and a copy it made is a backup that arrived.
    _set_backup(conn, hours_ago=2, enabled=False, onedrive=True, kind="backup_onedrive")
    nightly = _readiness(conn)
    s.check("a OneDrive copy 2h ago is a backup arriving, with the email off",
            nightly["ok"] is True, detail=nightly["detail"][:150])
    _set_backup(conn, hours_ago=2, enabled=False, onedrive=False, kind="backup_onedrive")
    s.check("and with both off, it is switched off",
            "switched off" in _readiness(conn)["detail"])
    # Nightly sets the pace, whatever the email's own schedule.
    _set_backup(conn, hours_ago=80, interval="168", onedrive=True, kind="backup_onedrive")
    s.check("with the nightly copy on, 80h without one is flagged even on a weekly email",
            _readiness(conn)["ok"] is False)
    _set_last_run(conn, "failed", "the database copy did not go up: Microsoft answered 507",
                  2, job="backup_onedrive")
    told = _readiness(conn)["detail"]
    s.check("and the OneDrive job's own failure is quoted", "answered 507" in told,
            detail=told[:150])
    _set_last_run(conn, "idle", "OneDrive is not connected (DEPLOY.md, Receipts to OneDrive)",
                  job="backup_onedrive")
    told = _readiness(conn)["detail"]
    s.check("a OneDrive job that cannot run says why, not that it failed",
            "could not run" in told and "not connected" in told, detail=told[:150])
    _set_last_run(conn, None, job="backup_onedrive")


if __name__ == "__main__":
    print(run().report())
