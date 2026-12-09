"""A draft left in a house mailbox's own Drafts folder (9 Dec 2026).

THE GAP. A reply drafted away from Outlook -- by Claude for the owner -- could
only be saved in the owner's own Drafts: Microsoft's connector has no other
mailbox to put it in. A reply meant for reservations@ sat in benw@, where
Karina and Jasmine could not see it, and went out from the wrong address
unless somebody changed From.

What this holds:
  - a reply is Outlook's own (createReply), so it is threaded and addressed
    back, and what was written goes ABOVE the quoted email;
  - what was typed is escaped: typed text is never markup;
  - a new email needs somebody to go to, and an address that is not one is
    refused rather than quietly dropped;
  - accounts@ is the owner's: nobody else may leave a draft there (the same
    rule as reading), and staff cannot open the page at all;
  - Microsoft's refusal before Mail.ReadWrite is granted reaches the page in
    Microsoft's words, with what to do, and what was written comes back;
  - a reply Outlook started and then refused to fill is taken out again, and
    if that fails too the page says to delete it by hand;
  - NOTHING IS EVER SENT: no call to /send at all, counted;
  - the audit trail says who left a draft where, never what it says.

Every promise has a NEGATIVE CONTROL: the code with that promise broken must
fail the check, or the check proves nothing.

Nothing reaches Microsoft: tests/_graph_double.py plays its part.
"""
import html
import re

from _graph_double import FakeGraph, message
from _harness import Suite, clients, db, flashes
import _harness

m = _harness.m
TAG = "ZZMD"
RES = "reservations@zzmd-house.invalid"
ACC = "accounts@zzmd-house.invalid"
GUEST = "zzmd.guest@example.invalid"


def _cleanup(conn):
    conn.execute("DELETE FROM mailbox_routing WHERE mailbox IN (?, ?)", (RES, ACC))
    conn.execute("DELETE FROM audit_log WHERE action = 'mailbox_draft' AND target IN (?, ?)",
                 (RES, ACC))
    conn.commit()


def _graph():
    g = FakeGraph(mailboxes=[RES, ACC])
    g.inbox[RES] = [message(f"{TAG}-guest-0001", frm=GUEST, to=[RES],
                            subject=f"{TAG} Two nights in March?", when="2026-12-08T10:00:00Z",
                            preview="Bonjour, do you have the Family Suite on 12 March?")]
    return g


def _sends(g):
    return [c for c in g.calls if re.search(r"/send(Mail)?$", c[1])]


def run():
    s = Suite("drafts left in a house mailbox")
    oc, ec, owner, _emp = clients()
    conn = db()
    _cleanup(conn)
    owner_row = conn.execute("SELECT * FROM users WHERE id = ?", (owner["id"],)).fetchone()
    staff_row = {"role": "employee"}

    with _graph() as g:
        s.section("Which inboxes")
        mine = m.draft_mailboxes(conn, owner_row)
        theirs = m.draft_mailboxes(conn, staff_row)
        s.check("the owner may leave a draft in every watched inbox",
                RES in mine and ACC in mine, detail=str(mine))
        s.check("anybody else: not in accounts@", RES in theirs and ACC not in theirs,
                detail=str(theirs))
        try:
            m.save_mailbox_draft(conn, staff_row, ACC, "Hello")
            s.check("a draft in accounts@ for staff is refused", False)
        except m.MailboxDraftError as e:
            s.check("a draft in accounts@ for staff is refused", "not one of" in str(e), detail=str(e))
        s.check("and nothing was asked of Microsoft for it", not g.writes(), detail=str(g.writes()))
        s.check("staff cannot open the page", ec.get("/admin/mailbox-drafts").status_code in (302, 403))

        s.section("The page")
        r = oc.get(f"/admin/mailbox-drafts?mailbox={RES}")
        body = r.get_data(as_text=True)
        s.check("it opens for the owner", r.status_code == 200)
        s.check("and lists the inbox's emails to answer", f"{TAG} Two nights in March?" in body)
        s.check("newest first when not searching",
                any(c[0] == "GET" and c[2].get("$orderby") == "receivedDateTime desc" for c in g.calls))
        oc.get(f"/admin/mailbox-drafts?mailbox={RES}&find=Family%20Suite")
        s.check("a search goes to Microsoft as a search, without $orderby beside it",
                any(c[0] == "GET" and c[2].get("$search") == '"Family Suite"'
                    and "$orderby" not in c[2] for c in g.calls))
        r = oc.get("/admin/mailbox-drafts?mailbox=someone@elsewhere.invalid")
        s.check("an inbox that is not the house's is not offered, the first one is",
                r.status_code == 200 and f'value="{RES}"' in r.get_data(as_text=True))

        s.section("A reply, above the quoted email")
        typed = "Bonjour,\n\nOui, the Family Suite is free <b>then</b> & we'd love to have you.\nÀ bientôt"
        r = oc.post("/admin/mailbox-drafts", data={
            "mailbox": RES, "reply_to": f"{TAG}-guest-0001", "text": typed}, follow_redirects=True)
        page = r.get_data(as_text=True)
        drafts = list(g.drafts.get(RES, {}).values())
        s.check("one draft is in reservations@'s Drafts", len(drafts) == 1, detail=str(len(drafts)))
        d = drafts[0] if drafts else {}
        s.check("it is Outlook's own reply to the guest's email",
                any(c[1].endswith(f"/messages/{TAG}-guest-0001/createReply") for c in g.writes("POST")))
        s.check("addressed back to the guest",
                ((d.get("toRecipients") or [{}])[0].get("emailAddress") or {}).get("address") == GUEST)
        content = (d.get("body") or {}).get("content", "")
        s.check("what was written comes first, the quote after",
                content.find("Family Suite is free") != -1
                and content.find("Family Suite is free") < content.find('id="quoted"'), detail=content[:200])
        s.check("paragraphs and line breaks kept",
                content.startswith("<p>Bonjour,</p><p>Oui,") and "<br>À bientôt" in content,
                detail=content[:120])
        guard = m.ADDIN_SIGNATURE_GUARD
        s.check("signed with the inbox's own signature (reservations@: the Château Team)",
                m.draft_signature_html(conn, RES) != "" and m.draft_signature_html(conn, RES) in content)
        s.check("under what was written and above the quote, once",
                content.find("À bientôt") < content.find(guard) < content.find('id="quoted"')
                and content.count(guard) == 1, detail=content[:300])
        s.check("each inbox its own: ariege@ is Karina's, a strange inbox none",
                m.draft_signature_html(conn, "ariege@zzmd-house.invalid")
                == m.addin_signature_html(conn, "ariege")[0]
                and m.draft_signature_html(conn, "nobody@zzmd-house.invalid") == "")
        s.check("typed markup is escaped, never markup",
                "&lt;b&gt;then&lt;/b&gt; &amp; we'd" in content and "<b>then" not in content, detail=content[:200])
        s.check("the page says it is in Drafts and was not sent",
                "is in reservations@zzmd-house.invalid's Drafts" in page and "not been sent" in page,
                detail=str(flashes(r)))
        s.check("with a link to open it", "https://outlook.office.com/mail/drafts/" in page)
        audit = conn.execute("SELECT * FROM audit_log WHERE action = 'mailbox_draft' AND target = ?",
                             (RES,)).fetchall()
        s.check("the audit says who left one where", len(audit) == 1
                and audit[0]["actor_user_id"] == owner["id"])
        s.check("and never what it says", audit and "Family" not in (audit[0]["details"] or ""),
                detail=audit[0]["details"] if audit else "")

        s.section("A new email")
        r = oc.post("/admin/mailbox-drafts", data={"mailbox": RES, "reply_to": "", "text": "Hello",
                                                   "subject": f"{TAG} Your stay", "to": ""},
                    follow_redirects=True)
        s.check("with nobody to go to is refused", "needs somebody to go to" in r.get_data(as_text=True))
        r = oc.post("/admin/mailbox-drafts", data={"mailbox": RES, "text": "Hello",
                                                   "to": f"{GUEST}, not-an-address"}, follow_redirects=True)
        s.check("an address that is not one is refused, not dropped",
                "'not-an-address' is not an email address" in html.unescape(r.get_data(as_text=True)))
        before = len(g.drafts.get(RES, {}))
        oc.post("/admin/mailbox-drafts", data={"mailbox": RES, "text": "Dear guest",
                                               "subject": f"{TAG} Your stay", "to": GUEST,
                                               "cc": "zzmd.other@example.invalid"})
        new = [d for d in g.drafts.get(RES, {}).values() if d.get("subject") == f"{TAG} Your stay"]
        s.check("one new draft, to and cc as written",
                len(g.drafts.get(RES, {})) == before + 1 and new
                and new[0]["toRecipients"][0]["emailAddress"]["address"] == GUEST
                and new[0]["ccRecipients"][0]["emailAddress"]["address"] == "zzmd.other@example.invalid")

        s.section("When Microsoft says no")
        g.refuse_draft_writes = 403
        r = oc.post("/admin/mailbox-drafts", data={
            "mailbox": RES, "reply_to": f"{TAG}-guest-0001", "text": "Kept text ZZMD-1"},
            follow_redirects=True)
        page = r.get_data(as_text=True)
        s.check("before Mail.ReadWrite: Microsoft's words, and what to do",
                "ErrorAccessDenied" in page and "Mail.ReadWrite" in page, detail=str(flashes(r)))
        s.check("and what was written comes back", "Kept text ZZMD-1" in page)
        g.refuse_draft_writes = None
        g.refuse_draft_patch = True
        n = len(g.drafts.get(RES, {}))
        r = oc.post("/admin/mailbox-drafts", data={
            "mailbox": RES, "reply_to": f"{TAG}-guest-0001", "text": "Second try"}, follow_redirects=True)
        s.check("a reply started then refused is taken out again",
                len(g.drafts.get(RES, {})) == n and "taken out again" in r.get_data(as_text=True))
        g.refuse_draft_delete = True
        r = oc.post("/admin/mailbox-drafts", data={
            "mailbox": RES, "reply_to": f"{TAG}-guest-0001", "text": "Third try"}, follow_redirects=True)
        s.check("and if that fails too, the page says to delete it by hand",
                "delete it from reservations@zzmd-house.invalid's Drafts"
                in html.unescape(r.get_data(as_text=True)))
        g.refuse_draft_patch = g.refuse_draft_delete = False
        r = oc.post("/admin/mailbox-drafts", data={"mailbox": RES, "reply_to": "../../send", "text": "x"},
                    follow_redirects=True)
        s.check("an id that is not Microsoft's is refused before anything is asked",
                "could not be found" in r.get_data(as_text=True))

        s.section("Nothing is ever sent")
        s.check("not one call to send, in this whole suite", not _sends(g), detail=str(_sends(g)))

        s.section("Negative controls")
        ctx = m.app.test_request_context()
        ctx.push()
        real_html = m.draft_text_to_html
        m.draft_text_to_html = lambda t: t
        try:
            m.save_mailbox_draft(conn, owner_row, RES, "<b>bold</b>", reply_to=f"{TAG}-guest-0001")
            last = list(g.drafts[RES].values())[-1]["body"]["content"]
            s.check("NEG: unescaped text would reach the draft as markup (so the check can fail)",
                    "<b>bold</b>" in last)
        finally:
            m.draft_text_to_html = real_html
        real_boxes = m.draft_mailboxes
        m.draft_mailboxes = lambda c, u: [RES, ACC]
        try:
            m.save_mailbox_draft(conn, staff_row, ACC, "Hello", to=GUEST)
            s.check("NEG: without the owner-only rule staff could write in accounts@", True)
        except m.MailboxDraftError:
            s.check("NEG: without the owner-only rule staff could write in accounts@", False)
        finally:
            m.draft_mailboxes = real_boxes
        real_send = m.graph_send
        m.graph_send = lambda *a, **k: (real_send("POST", f"/users/{RES}/sendMail", "t"), real_send(*a, **k))[1]
        try:
            m.save_mailbox_draft(conn, owner_row, RES, "Hello", to=GUEST)
        except m.MailboxDraftError:
            pass
        finally:
            m.graph_send = real_send
        s.check("NEG: a send slipped in is counted (so the never-sent check can fail)", len(_sends(g)) >= 1)
        ctx.pop()

    _cleanup(conn)
    conn.close()
    return s


if __name__ == "__main__":
    print(run().report())
