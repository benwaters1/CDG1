"""Who somebody is to the house, and what that lets them open (28 Nov 2026).

The owner's mother was added on the Team page with "Owner" typed into a box
labelled "Role". That box was the job title. She signed in as a member of staff
on a guessed access level whose Accommodation menu held one link, Extras Due,
and nothing in the app could make her an owner. A review of the rest found the
owner could be locked out of Access Levels by a member of staff on the full
level, a password reset that left the phone it was meant to stop signed in, and
an invitation link that outlived the password it was meant to set.

Every check here was broken in the code before that day.
"""
from werkzeug.security import generate_password_hash

from _harness import Suite, clients, db, flashes, visible_text
import _harness

m = _harness.m
TAG = "zzusermgmt"


def _person(name, role="employee", preset=None, claimed=1, status="active", token=None):
    conn = db()
    email = f"{TAG}.{name.lower().replace(' ', '.')}@example.invalid"
    conn.execute("DELETE FROM users WHERE email = ?", (email,))
    conn.execute(
        """INSERT INTO users (email, password_hash, role, name, job_role, status,
                              account_claimed, invite_token, access_preset, created_at)
           VALUES (?, ?, ?, ?, 'Owner', ?, ?, ?, ?, ?)""",
        (email, generate_password_hash("a-long-password"), role, name, status,
         claimed, token, preset, _harness.datetime_now()))
    conn.commit()
    row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    conn.close()
    return row


def _row(user_id):
    conn = db()
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return row


def _client_for(user):
    c = m.app.test_client()
    with c.session_transaction() as s:
        s["user_id"] = user["id"]
        s["epoch"] = user["session_epoch"] or 0
    return c


def _cleanup():
    """Everything pointing at this suite's people, then the people. Read from
    the schema rather than listed, so a table added later cannot strand one."""
    conn = db()
    ids = [r["id"] for r in conn.execute(
        "SELECT id FROM users WHERE email LIKE ?", (f"{TAG}.%",)).fetchall()]
    if ids:
        marks = ",".join("?" * len(ids))
        tables = [r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()]
        for table in tables:
            for fk in conn.execute(f'PRAGMA foreign_key_list("{table}")').fetchall():
                if fk[2] == "users" and table != "users":
                    conn.execute(f'DELETE FROM "{table}" WHERE "{fk[3]}" IN ({marks})', ids)
        conn.execute(f"DELETE FROM users WHERE id IN ({marks})", ids)
    conn.commit()
    conn.close()


def run():
    s = Suite("User management")
    _cleanup()
    oc, _ec, owner, _emp = clients()
    try:
        _run(s, oc, owner)
    finally:
        _cleanup()
    return s


def _run(s, oc, owner):
    s.section("An owner can make somebody an owner, from their page")
    mum = _person("Karina Test", preset="karina")
    page = oc.get(f"/directory/{mum['id']}").get_data(as_text=True)
    s.check("their page offers it", "Make them an owner" in page)
    r = oc.post(f"/directory/{mum['id']}/role", data={"role": "owner"}, follow_redirects=True)
    now = _row(mum["id"])
    s.check("and it makes them one", now["role"] == "owner", r, detail=f"role {now['role']!r}")
    s.check("their old narrow level goes with it", now["access_preset"] is None,
            detail=f"level {now['access_preset']!r}")
    mc = _client_for(now)
    code = mc.get("/admin/access-levels").status_code
    s.check("and they open what an owner opens", code == 200, detail=f"HTTP {code}")
    conn = db()
    logged = conn.execute("SELECT 1 FROM audit_log WHERE action = 'role_changed' AND target = ?",
                          (mum["name"],)).fetchone()
    conn.close()
    s.check("the change is in the audit log", bool(logged))

    s.section("The job title is only a title")
    form = oc.get("/directory/new").get_data(as_text=True)
    s.check("the add form calls it Job title", ">Job title<" in form)
    s.check("and no longer Role", ">Role<" not in form)

    s.section("Owner or staff is a dropdown on the edit form")
    # The owner asked for it after "Owner" typed into a text box gave nothing.
    pick = _person("Dropdown Test")
    form = oc.get(f"/directory/{pick['id']}/edit").get_data(as_text=True)
    s.check("the edit form has an Owner or staff list", 'name="account_role"' in form)
    s.check("showing what they are now",
            '<option value="employee" selected>Staff</option>' in form)
    r = oc.post(f"/directory/{pick['id']}/edit",
                data={"name": pick["name"], "job_role": "Owner", "account_role": "owner"},
                follow_redirects=True)
    s.check("choosing Owner makes them one", _row(pick["id"])["role"] == "owner", r)
    s.check("and the page says so",
            any("is now an owner" in f for f in flashes(r)), detail=str(flashes(r)))
    form = oc.get(f"/directory/{owner['id']}/edit").get_data(as_text=True)
    s.check("an owner's own form has no such list", 'name="account_role"' not in form)
    away = _person("Gone Dropdown Test", status="inactive")
    r = oc.post(f"/directory/{away['id']}/edit",
                data={"name": away["name"], "status": "inactive", "account_role": "owner"},
                follow_redirects=True)
    s.check("somebody inactive is not made an owner",
            _row(away["id"])["role"] == "employee", r)
    s.check("and the page says why",
            any("Saved, except owner or staff" in f for f in flashes(r)),
            detail=str(flashes(r)))
    full_dd = _person("Full Dropdown Test", preset="owner")
    target = _person("Target Dropdown Test")
    _client_for(full_dd).post(f"/directory/{target['id']}/edit",
                              data={"name": target["name"], "account_role": "owner"})
    s.check("staff on the full level cannot use it to make an owner",
            _row(target["id"])["role"] == "employee")

    s.section("Nobody but an owner makes an owner")
    full = _person("Full Level Test", preset="owner")
    fc = _client_for(full)
    r = fc.post(f"/directory/{full['id']}/role", data={"role": "owner"})
    s.check("staff on the full level cannot make themselves one",
            _row(full["id"])["role"] == "employee", detail=f"HTTP {r.status_code}")
    # On somebody else, too: on themselves the "not your own" refusal would
    # stop it whatever the role check did.
    other = _person("Somebody Else Test")
    fc.post(f"/directory/{other['id']}/role", data={"role": "owner"})
    s.check("nor make anybody else one", _row(other["id"])["role"] == "employee")
    r = oc.post(f"/directory/{owner['id']}/role", data={"role": "employee"}, follow_redirects=True)
    s.check("an owner cannot change their own", _row(owner["id"])["role"] == "owner", r)

    s.section("Two owners, and one made staff again")
    r = oc.post(f"/directory/{mum['id']}/role", data={"role": "employee"}, follow_redirects=True)
    s.check("an owner can make another owner staff", _row(mum["id"])["role"] == "employee", r)
    # An owner is made staff first; the Team page's switch is for staff only.
    r = oc.post(f"/directory/{owner['id']}/toggle-status")
    s.check("an owner is never marked inactive from the Team page",
            _row(owner["id"])["status"] == "active" and r.status_code == 404,
            detail=f"HTTP {r.status_code}")

    s.section("The basics: a first level for somebody learning the app")
    conn = db()
    basics = conn.execute("SELECT * FROM access_presets WHERE slug = 'basics'").fetchone()
    conn.close()
    s.check("there is a level called The basics", bool(basics) and basics["name"] == "The basics")
    learner = _row(_person("Learner Test", preset="basics")["id"])
    opens = {ep: m.can_reach(learner, ep) for ep in (
        "admin_bookings", "admin_workshops", "event_guest_list_page", "admin_transactions",
        "directory", "admin_settings", "export_payroll_csv")}
    s.check("it opens the room bookings, workshops, events and the money",
            all(opens[ep] for ep in ("admin_bookings", "admin_workshops",
                                     "event_guest_list_page", "admin_transactions")),
            detail=str(opens))
    s.check("and not the team, the settings or pay",
            not any(opens[ep] for ep in ("directory", "admin_settings", "export_payroll_csv")),
            detail=str(opens))
    menu = _client_for(learner).get("/admin/bookings")
    s.check("their page opens", menu.status_code == 200, detail=f"HTTP {menu.status_code}")

    s.section("Staff on the full level cannot lock the owner out")
    # The hole: the last-full-access check counted the member of staff as the
    # full account left, so the owner could be set to Employee and had nothing
    # to open Access Levels with again.
    r = fc.post("/admin/access-levels/assign",
                data={"user_id": str(owner["id"]), "access_preset": "employee"},
                follow_redirects=True)
    s.check("setting the owner's level is refused",
            _row(owner["id"])["access_preset"] is None, r,
            detail=f"owner level now {_row(owner['id'])['access_preset']!r}")
    s.check("and says why", any("reach more of the app" in f for f in flashes(r)),
            detail=f"flashes {flashes(r)}")
    team = _person("Team Holder Test", preset="karina")
    tc = _client_for(team)
    r = tc.post("/admin/access-levels/assign",
                data={"user_id": str(team["id"]), "access_preset": "owner"})
    s.check("nor can anybody give themselves more",
            _row(team["id"])["access_preset"] == "karina", detail=f"HTTP {r.status_code}")

    s.section("An owner gives somebody a level from their page")
    page = oc.get(f"/directory/{team['id']}").get_data(as_text=True)
    s.check("their page has the level picker", 'name="access_preset"' in page)
    r = oc.post("/admin/access-levels/assign", data={
        "user_id": str(team["id"]), "access_preset": "jasmine", "back": "profile"})
    s.check("the level is set", _row(team["id"])["access_preset"] == "jasmine",
            detail=f"got {_row(team['id'])['access_preset']!r}")
    s.check("and it comes back to their page",
            r.headers.get("Location", "").endswith(f"/directory/{team['id']}"),
            detail=r.headers.get("Location", ""))
    oc.post("/admin/access-levels/assign", data={
        "user_id": str(team["id"]), "access_preset": "karina"})

    s.section("A level never takes away the staff menu")
    html = tc.get("/today").get_data(as_text=True)
    s.check("their own shifts are in the menu", 'href="/shifts/mine"' in html)
    s.check("their own time off is in the menu", "Time Off" in html)
    s.check("Breakfast is under Accommodation, not only Extras Due",
            'href="/breakfast"' in html)

    s.section("The Team page")
    housemaid = _person("Left Housemaid Test", status="inactive")
    html = tc.get("/directory").get_data(as_text=True)
    s.check("whoever holds Team sees somebody who has left", housemaid["name"] in html)
    s.check("and the buttons to manage them", "Mark active" in html)
    # Their name card, not the word: the test owner may be called "Owner".
    card = f'class="profile-card-name">{owner["name"]}<'
    s.check("owners are on it", card in html)
    colleague = _client_for(_person("Plain Colleague Test"))
    html = colleague.get("/directory").get_data(as_text=True)
    s.check("a colleague can find the owner", card in html)
    s.check("but not somebody who has left", housemaid["name"] not in html)

    s.section("A password reset ends the sessions and spends the invite")
    pending = _person("Pending Reset Test", claimed=0, token="zzusermgmt-token")
    pc = _client_for(pending)
    s.check("signed in before", pc.get("/today").status_code == 200)
    conn = db()
    conn.execute("""UPDATE users SET reset_code = ?, reset_code_attempts = 0,
                    reset_token_expires_at = ? WHERE id = ?""",
                 (generate_password_hash("123456"),
                  "2999-01-01T00:00:00+00:00", pending["id"]))
    conn.commit()
    conn.close()
    r = m.app.test_client().post("/reset-password", data={
        "email": pending["email"], "code": "123456",
        "password": "another-long-one", "confirm_password": "another-long-one"})
    after = _row(pending["id"])
    s.check("the reset went through", r.status_code == 302, detail=f"HTTP {r.status_code}")
    s.check("the account is no longer an invitation", after["account_claimed"] == 1)
    s.check("the old invite link is dead",
            m.app.test_client().get("/onboard/zzusermgmt-token").status_code == 404)
    code = pc.get("/today").status_code
    s.check("the phone signed in before is signed out", code == 302, detail=f"HTTP {code}")

    s.section("A fresh invitation ends the sessions too; your own password change does not")
    worker = _person("Worker Test")
    wc = _client_for(worker)
    oc.post(f"/directory/{worker['id']}/regenerate-invite")
    s.check("their phone is signed out", wc.get("/today").status_code == 302)
    keeper = _person("Keeper Test")
    kc, other = _client_for(keeper), _client_for(keeper)
    kc.post("/change-password", data={"current_password": "a-long-password",
                                      "new_password": "a-new-long-pass",
                                      "confirm_password": "a-new-long-pass"})
    s.check("changing your own keeps you signed in", kc.get("/today").status_code == 200)
    s.check("and signs out your other browsers", other.get("/today").status_code == 302)

    s.section("Marking somebody inactive spends their invitation")
    invited = _person("Invited Then Gone Test", claimed=0, token="zzusermgmt-gone")
    oc.post(f"/directory/{invited['id']}/toggle-status")
    s.check("the link is gone", _row(invited["id"])["invite_token"] is None)

    s.section("A new person is given a level as they are added")
    email = f"{TAG}.new.hire@example.invalid"
    oc.post("/directory/new", data={"name": "New Hire Test", "email": email,
                                    "access_preset": "karina"})
    conn = db()
    hired = conn.execute("SELECT access_preset FROM users WHERE email = ?", (email,)).fetchone()
    conn.close()
    s.check("the level is kept", hired and hired["access_preset"] == "karina",
            detail=f"got {hired['access_preset'] if hired else None!r}")
    email2 = f"{TAG}.too.much@example.invalid"
    tc.post("/directory/new", data={"name": "Too Much Test", "email": email2,
                                    "access_preset": "manager"})
    conn = db()
    too = conn.execute("SELECT 1 FROM users WHERE email = ?", (email2,)).fetchone()
    conn.close()
    s.check("nobody gives a level wider than their own", not too)

    s.section("Two owners: work can be handed to either, and HR says who reads it")
    oc.post(f"/directory/{mum['id']}/role", data={"role": "owner"})
    conn = db()
    sheet = m.build_task_sheet(conn, "week", m.house_today())
    conn.close()
    ids = {e["id"] for e in sheet["employees"]}
    s.check("a second owner can be handed a task", mum["id"] in ids)
    s.check("somebody who has left is not offered", housemaid["id"] not in ids)
    html = colleague.get("/hr/ask").get_data(as_text=True)
    s.check("Ask HR names both owners",
            f"{owner['name']} & {mum['name']}" in visible_text(html),
            detail=visible_text(html)[:200])

    s.section("An owner is never put on a narrow level")
    # It took everything else away from them while the role still said owner.
    r = oc.post("/admin/access-levels/assign",
                data={"user_id": str(mum["id"]), "access_preset": "karina"}, follow_redirects=True)
    s.check("giving an owner less is refused", _row(mum["id"])["access_preset"] is None, r)

    s.section("What staff are told only the owners read")
    code = fc.get("/admin/hr-notes").status_code
    s.check("HR notes refuse staff on the full level", code == 403, detail=f"HTTP {code}")
