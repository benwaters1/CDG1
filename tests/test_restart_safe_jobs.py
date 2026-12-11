"""A restart cannot lose a job's run.

WHAT WENT WRONG (found 11 Dec 2026, on the live site).

Every push to main restarts the site: five times between seven and eight that
evening. Railway stops the old copy before it starts the new one, and gives it
no time, so whatever a background job was doing simply stopped. claim_job_run
writes last_ran_at as a run STARTS, so the run that was cut off counted as a
run. The translation job sat ten minutes doing nothing while 700 labels
waited; a once-a-day job (the morning summary, the letters, the health-notes
purge) would have waited until the next day; and the job page went on showing
the previous run's "Worked". Nothing errored and nothing said so.

WHAT IS HELD HERE.
- A claim marks the run in hand; however the run ends, the mark goes.
- At start-up, a run still marked was cut off: it is put back as though it had
  not started, so it runs again at once, and the audit log says so. A run
  that had never run before goes back to never.
- Cut off three times in a row, it is left to its usual timetable and shows as
  failed, in case it is what is stopping the site.
- Every caller of claim_job_run says when its run ends (read from app.py), and
  the tick does so whether the job worked, failed or could not run.
- Asked to stop, the site starts nothing new, waits for the job in hand, and
  writes the stop down; the translations hand back what is left between
  batches.
- /status says whether the last copy stopped cleanly, and the job page and the
  backup warning say "cut off by a restart" rather than "worked" or "failed".
"""
import ast
import collections
import threading
import time
from datetime import timedelta

from _harness import Suite, db, keep_rows, clients
import _harness

m = _harness.m

TAG = "test_restart_"


def _row(conn, name):
    return conn.execute("SELECT * FROM automation_runs WHERE job_name = ?", (name,)).fetchone()


def _days_ago(n):
    return (m.datetime.now(m.timezone.utc) - timedelta(days=n)).isoformat()


def _start_at(conn, name, when):
    conn.execute("DELETE FROM automation_runs WHERE job_name = ?", (name,))
    if when is not None:
        conn.execute("INSERT INTO automation_runs (job_name, last_ran_at) VALUES (?, ?)",
                     (name, when))
    conn.commit()


def _killed(name):
    """What a restart does to this process's own memory of the run."""
    m._JOBS_IN_HAND.discard(name)


def _in_hand(s, conn):
    s.section("A run is in hand from its claim to its end")
    name = TAG + "plain"
    _start_at(conn, name, _days_ago(2))
    s.check("a claim marks it in hand", m.claim_job_run(conn, name, 600)
            and _row(conn, name)["running_since"] and name in m._JOBS_IN_HAND)
    m.record_job_run(conn, name, True, "fine")
    r = _row(conn, name)
    s.check("and recording how it went unmarks it",
            r["running_since"] is None and name not in m._JOBS_IN_HAND,
            detail=str(dict(r)))
    _start_at(conn, name, _days_ago(2))
    m.claim_job_run(conn, name, 600)
    m.job_done(conn, name)
    s.check("as does job_done, for a job that records nothing",
            _row(conn, name)["running_since"] is None and name not in m._JOBS_IN_HAND)
    _start_at(conn, name, _days_ago(2))
    m.claim_job_run(conn, name, 600, track=False)
    s.check("a pass that comes round every few seconds is not tracked",
            _row(conn, name)["running_since"] is None and name not in m._JOBS_IN_HAND)


def _cut_off(s, conn):
    s.section("A run a restart cut off is run again when the site starts")
    name = TAG + "cut"
    before = _days_ago(2)
    _start_at(conn, name, before)
    m.claim_job_run(conn, name, 600)
    _killed(name)
    s.check("before the start-up, the run looks done: it may not run again",
            m.claim_job_run(conn, name, 600) is False)
    s.check("and a once-a-day job counts as run today",
            m.job_window_open(conn, name, (0, 24)) is False)
    found = m.note_this_start(conn)
    r = _row(conn, name)
    s.check("the start-up finds it", name in found, detail=str(found))
    s.check("puts it back to when it last really ran",
            r["last_ran_at"] == before and r["running_since"] is None,
            detail=str(dict(r)))
    s.check("so a once-a-day job is due again today",
            m.job_window_open(conn, name, (0, 24)) is True)
    s.check("the job page says a restart cut it off",
            r["last_status"] == "cut_off" and "Cut off by a restart" in (r["last_message"] or ""),
            detail=str(dict(r)))
    s.check("and the audit log has it",
            conn.execute("""SELECT 1 FROM audit_log WHERE action = 'job_cut_off_by_restart'
                             AND target = ?""", (name,)).fetchone() is not None)
    s.check("the first tick runs it again, though its usual wait has not passed",
            m.claim_job_run(conn, name, 600) is True)
    m.record_job_run(conn, name, True, "fine")
    s.check("and once it has run, nothing is left of the cut-off",
            _row(conn, name)["cut_offs"] == 0 and _row(conn, name)["last_status"] == "ok")

    s.section("A first-ever run cut off goes back to never having run")
    name = TAG + "first"
    _start_at(conn, name, None)
    m.claim_job_run(conn, name, 600)
    _killed(name)
    m.note_this_start(conn)
    s.check("its last run is 'never'", _row(conn, name)["last_ran_at"] == m.NEVER_RAN,
            detail=str(dict(_row(conn, name))))
    s.check("and it runs again", m.claim_job_run(conn, name, 24 * 3600) is True)
    m.job_done(conn, name)

    s.section("Cut off three times in a row, it waits its usual turn")
    name = TAG + "thrice"
    _start_at(conn, name, _days_ago(2))
    for _ in range(m.RESTART_CUT_OFF_LIMIT):
        m.claim_job_run(conn, name, 600)
        _killed(name)
        m.note_this_start(conn)
    r = _row(conn, name)
    s.check("it is not put back a third time", m.claim_job_run(conn, name, 600) is False,
            detail=str(dict(r)))
    s.check("and shows as failed, saying why",
            r["last_status"] == "failed" and "3 times in a row" in (r["last_message"] or "")
            and r["consecutive_failures"] == 1 and r["running_since"] is None,
            detail=str(dict(r)))


def _every_caller(s):
    s.section("Every caller of claim_job_run says when its run ends")
    with open(m.__file__, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    callers, missing = [], []
    for fn in ast.walk(tree):
        if not isinstance(fn, ast.FunctionDef) or fn.name == "claim_job_run":
            continue
        calls = [c for c in ast.walk(fn) if isinstance(c, ast.Call)
                 and getattr(c.func, "id", None) in ("claim_job_run", "job_done")]
        claims = [c for c in calls if c.func.id == "claim_job_run"]
        if not claims:
            continue
        callers.append(fn.name)
        done = {ast.unparse(c.args[1]) for c in calls if c.func.id == "job_done"}
        for c in claims:
            untracked = any(k.arg == "track" and isinstance(k.value, ast.Constant)
                            and k.value.value is False for k in c.keywords)
            if not untracked and ast.unparse(c.args[1]) not in done:
                missing.append(f"{fn.name}: {ast.unparse(c.args[1])}")
    s.check("the tick and the calendar pass are among them",
            {"automation_tick", "house_calendar_tick"} <= set(callers), detail=str(callers))
    s.check("each claim has its job_done, or is a pass not tracked", not missing,
            detail="left marked for ever, so 'cut off' at every start: " + ", ".join(missing))


def _the_tick(s, conn):
    s.section("The tick unmarks a job however it ends")

    def works(c):
        return "did it"

    def breaks(c):
        raise RuntimeError("deliberate")

    def not_set_up(c):
        raise m.JobNotSetUp("nothing to do it with")

    def stops(c):
        raise m.StoppedForRestart("3 of 9 done")

    jobs = {"works": works, "breaks": breaks, "idle": not_set_up, "stops": stops}
    before = _days_ago(2)
    for k in jobs:
        _start_at(conn, TAG + k, before)
    original, was_settings = m.AUTOMATION_JOBS, m.get_automation_settings
    settings = collections.defaultdict(lambda: "0", {TAG + "on": "1"})
    try:
        m.AUTOMATION_JOBS = [(TAG + k, TAG + "on", None, 600, fn) for k, fn in jobs.items()]
        m.get_automation_settings = lambda c: settings
        m.automation_tick()
    finally:
        m.AUTOMATION_JOBS, m.get_automation_settings = original, was_settings
    rows = {k: _row(conn, TAG + k) for k in jobs}
    s.check("worked, failed, could not run: none is left marked",
            all(rows[k]["running_since"] is None for k in jobs)
            and not any(TAG + k in m._JOBS_IN_HAND for k in jobs),
            detail=str({k: rows[k]["running_since"] for k in jobs}))
    s.check("and each says how it went",
            [rows[k]["last_status"] for k in ("works", "breaks", "idle")] == ["ok", "failed", "idle"])
    r = rows["stops"]
    s.check("a job that stopped for a restart is put back to run again",
            r["last_status"] == "cut_off" and r["last_ran_at"] == before
            and "Stopped for a restart with 3 of 9 done" in (r["last_message"] or ""),
            detail=str(dict(r)))


def _stopping(s, conn):
    s.section("Asked to stop, the site starts nothing new and waits for the job in hand")
    name = TAG + "late"
    before = _days_ago(2)
    _start_at(conn, name, before)
    ran = []
    original, was_settings = m.AUTOMATION_JOBS, m.get_automation_settings
    settings = collections.defaultdict(lambda: "0", {TAG + "on": "1"})
    # Runs other suites claimed and never ended are in this process's memory
    # too (test_nightly_machinery's), and the stop would wait for them as well.
    # Set aside while the stop is measured, and put back after.
    others = set(m._JOBS_IN_HAND)
    m._JOBS_IN_HAND.clear()
    try:
        m._AUTOMATION_STOPPING.set()
        m.AUTOMATION_JOBS = [(name, TAG + "on", None, 600, lambda c: ran.append(1))]
        m.get_automation_settings = lambda c: settings
        m.automation_tick()
        s.check("a tick after the stop starts no job",
                not ran and _row(conn, name)["last_ran_at"] == before)

        m._JOBS_IN_HAND.add(name)
        threading.Timer(0.5, lambda: m._JOBS_IN_HAND.discard(name)).start()
        began = time.monotonic()
        left = m.stop_background_work(wait_seconds=10)
        took = time.monotonic() - began
        s.check("the stop waits for the job in hand to finish", left == [] and 0.4 < took < 5,
                detail=f"left {left}, took {took:.1f}s")
        m._JOBS_IN_HAND.add(name)
        left = m.stop_background_work(wait_seconds=0.5)
        kept = dict(conn.execute("""SELECT key, value FROM app_settings
                                     WHERE key LIKE 'restart_last_stop_%'""").fetchall())
        s.check("and, out of time, says which it left running",
                left == [name] and kept.get("restart_last_stop_left") == name
                and kept.get("restart_last_stop_at"), detail=f"{left} {kept}")
    finally:
        m._AUTOMATION_STOPPING.clear()
        _killed(name)
        m._JOBS_IN_HAND.update(others)
        m.AUTOMATION_JOBS, m.get_automation_settings = original, was_settings

    s.section("The translations hand back what is left between batches")
    calls = []

    def one_batch(chunk, lang):
        calls.append(len(chunk))
        m._AUTOMATION_STOPPING.set()      # the stop arrives during the first batch
        return {}, [], None

    # Enough of its own for two batches, whatever the suites before it left
    # waiting (test_page_translation empties the queue). created_at is NOT
    # NULL: without it INSERT OR IGNORE quietly wrote nothing, and the job
    # found nothing to do.
    stamp = m.datetime.now(m.timezone.utc).isoformat()
    for i in range(m.TRANSLATION_BATCH + 5):
        conn.execute("""INSERT OR IGNORE INTO page_translations
                          (source_text, lang, status, created_at)
                        VALUES (?, 'fr', 'wanted', ?)""", (f"Restart test line {i}", stamp))
    conn.commit()
    s.check("there is work for two batches",
            conn.execute("""SELECT COUNT(*) FROM page_translations WHERE status = 'wanted'
                             AND source_text LIKE 'Restart test line %'""").fetchone()[0]
            == m.TRANSLATION_BATCH + 5)
    was_configured, was_batch = m.claude_configured, m.translate_batch_with_claude
    raised = None
    try:
        m.claude_configured = lambda: True
        m.translate_batch_with_claude = one_batch
        try:
            m.run_page_translation_job(conn)
        except m.StoppedForRestart as e:
            raised = str(e)
    finally:
        m._AUTOMATION_STOPPING.clear()
        m.claude_configured, m.translate_batch_with_claude = was_configured, was_batch
    s.check("it stops after the batch in hand, and says how far it got",
            len(calls) == 1 and raised and " done" in raised,
            detail=f"batches {calls}, raised {raised!r}")


def _said(s, conn):
    s.section("/status says whether the last copy stopped cleanly")
    anon = m.app.test_client()
    earlier, later = _days_ago(1), _days_ago(0)
    for stop, clean in ((later, True), (_days_ago(2), False)):
        m._set_setting_value(conn, "restart_booted_at", earlier)
        m._set_setting_value(conn, "restart_last_stop_at", stop)
        conn.commit()
        m.note_this_start(conn)
        got = anon.get("/status").get_json().get("restarts") or {}
        s.check(("it stopped after it started: cleanly" if clean
                 else "no stop written since it started: it was killed"),
                got.get("previous_copy_stopped_cleanly") is clean, detail=str(got))
    name = TAG + "counted"
    _start_at(conn, name, _days_ago(2))
    m.claim_job_run(conn, name, 600)
    _killed(name)
    m.note_this_start(conn)
    got = anon.get("/status").get_json().get("restarts") or {}
    s.check("and how many runs it put back, never which", got.get("jobs_cut_off") == 1
            and name not in str(got), detail=str(got))

    s.section("The job page and the backup warning say it")
    oc, _ec, _owner, _emp = clients()
    conn.execute("""UPDATE automation_runs SET last_status = 'cut_off', last_message = ?
                     WHERE job_name = 'watch_tasks'""", ("Cut off by a restart. Test.",))
    if not _row(conn, "watch_tasks"):
        conn.execute("""INSERT INTO automation_runs (job_name, last_ran_at, last_status, last_message)
                        VALUES ('watch_tasks', ?, 'cut_off', 'Cut off by a restart. Test.')""",
                     (_days_ago(1),))
    conn.commit()
    page = oc.get("/admin/automation").get_data(as_text=True)
    s.check("Admin, Automation: 'Cut off by a restart', not 'Worked' or 'Failed'",
            "<strong style=\"color:var(--rust);\">Cut off by a restart</strong>" in page)
    src = open(m.__file__, encoding="utf-8").read()
    s.check("the backup warning has its own sentence for it",
            "elif run and run[\"last_status\"] == \"cut_off\":" in src)


def run():
    s = Suite("A restart cannot lose a job's run")
    conn = db()
    put_back = [
        keep_rows(conn, "automation_runs", "job_name LIKE ? OR job_name = 'watch_tasks'",
                  (TAG + "%",)),
        keep_rows(conn, "audit_log", "action = 'job_cut_off_by_restart'"),
        keep_rows(conn, "app_settings", "key LIKE 'restart_%'"),
        keep_rows(conn, "page_translations", "source_text LIKE 'Restart test line %'"),
    ]
    try:
        _in_hand(s, conn)
        _cut_off(s, conn)
        _every_caller(s)
        _the_tick(s, conn)
        _stopping(s, conn)
        _said(s, conn)
    finally:
        for name in list(m._JOBS_IN_HAND):
            if name.startswith(TAG):
                _killed(name)
        for restore in put_back:
            restore()
        conn.close()
    return s


if __name__ == "__main__":
    print(run().report())
