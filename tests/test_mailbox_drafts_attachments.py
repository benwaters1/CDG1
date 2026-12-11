"""Files on a draft left in a house inbox (11 Dec 2026).

THE GAP. "Draft in an Inbox" took text only, so a reply to a guest that
should carry a menu, a brochure or an invoice went without it, or somebody
added the file by hand in Outlook. On 11 Dec a reply about the New Year's Eve
dinner had the restaurant's menu typed into the body because the photograph
could not be attached.

What this holds:
  - a small file goes on in one request, its bytes exactly as chosen, its
    name (accents and all) as the guest will see it;
  - a large one goes through an upload session, in ranges that follow on
    from each other, each a multiple of 320 KiB but the last, and the house's
    token is NEVER sent to the session's address;
  - ALL OR NOTHING: if one file fails, at the first request or halfway
    through its upload, the draft is taken out again and the page names the
    file and Microsoft's words; if the taking out fails too, the page says
    which file the draft is missing and to delete it before it is sent;
  - programs and scripts are refused by name and by their bytes (a .pdf that
    is a program underneath, a zip with one inside, a name turned round with
    a direction character), before Microsoft is asked anything;
  - over 25 MB, one file or all together, is refused before Microsoft is
    asked anything -- and a 26 MB choice reaches the page to be refused in
    words, rather than Flask's bare 413 with the reply lost;
  - what was typed comes back on a refusal, and the page says the files need
    choosing again;
  - a file on an email in the same inbox can be ticked and is copied across;
    one that cannot go to a guest is shown but cannot be ticked, and a forged
    tick for it is still refused before anything is written;
  - staff cannot put a file in accounts@ (the drafting rule);
  - the audit line names the files and never holds their contents;
  - nothing is ever sent;
  - the page shows each chosen file's name and size in a real browser, marks
    a program, and stops a choice over the limit from being sent.

Every promise has a NEGATIVE CONTROL: the code with that promise broken must
fail the check, or the check proves nothing.

Nothing reaches Microsoft: tests/_graph_double.py plays its part.
"""
import base64
import html
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import zipfile

from _graph_double import FakeGraph, message
from _harness import Suite, clients, db, flashes
import _harness
from test_staff_header_on_a_phone import find_browser

m = _harness.m
TAG = "ZZMA"
RES = "reservations@zzma-house.invalid"
ACC = "accounts@zzma-house.invalid"
GUEST = "zzma.guest@example.invalid"
SUPPLIER = "zzma.supplier@example.invalid"
MSG = f"{TAG}-guest-0001"
SUP = f"{TAG}-supplier-0001"
MB = 1024 * 1024

PDF = b"%PDF-1.4\n" + bytes(range(256)) * 256          # 64 KB that is not a program
SUPPLIER_MENU = b"%PDF-1.7\n" + b"menu du reveillon " * 2000


def _pe():
    """The first bytes of a Windows program: MZ, and PE where it says."""
    head = bytearray(512)
    head[0:2] = b"MZ"
    head[60:64] = (128).to_bytes(4, "little")
    head[128:132] = b"PE\0\0"
    return bytes(head)


def _zip(names):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n in names:
            z.writestr(n, b"x" * 100)
    return buf.getvalue()


def _cleanup(conn):
    conn.execute("DELETE FROM mailbox_routing WHERE mailbox IN (?, ?)", (RES, ACC))
    conn.execute("DELETE FROM audit_log WHERE action = 'mailbox_draft' AND target IN (?, ?)",
                 (RES, ACC))
    conn.commit()


def _graph():
    g = FakeGraph(mailboxes=[RES, ACC])
    guest = message(MSG, frm=GUEST, to=[RES], subject=f"{TAG} New Year's Eve dinner?",
                    when="2026-12-10T10:00:00Z", preview="Could you send us the menu?")
    supplier = message(SUP, frm=SUPPLIER, to=[RES], subject=f"{TAG} Menu du réveillon",
                       when="2026-12-09T09:00:00Z", preview="Voici le menu.")
    supplier["hasAttachments"] = True
    supplier["attachments"] = [
        {"@odata.type": "#microsoft.graph.fileAttachment", "id": f"{TAG}-att-menu0001",
         "name": "Menu réveillon 2026.pdf", "contentType": "application/pdf",
         "size": len(SUPPLIER_MENU), "isInline": False,
         "contentBytes": base64.b64encode(SUPPLIER_MENU).decode()},
        {"@odata.type": "#microsoft.graph.fileAttachment", "id": f"{TAG}-att-logo0001",
         "name": "logo.png", "contentType": "image/png", "size": 2000, "isInline": True,
         "contentBytes": base64.b64encode(b"\x89PNG" + b"0" * 100).decode()},
        {"@odata.type": "#microsoft.graph.fileAttachment", "id": f"{TAG}-att-tool0001",
         "name": "Tarifs.exe", "contentType": "application/octet-stream", "size": 512,
         "isInline": False, "contentBytes": base64.b64encode(_pe()).decode()},
        {"@odata.type": "#microsoft.graph.itemAttachment", "id": f"{TAG}-att-mail0001",
         "name": "Fwd: an email", "size": 4000, "isInline": False},
    ]
    g.inbox[RES] = [guest, supplier]
    return g


def _sends(g):
    return [c for c in g.calls if re.search(r"/send(Mail)?$", c[1])]


def _post(oc, files=(), **form):
    data = {"mailbox": RES, "reply_to": MSG, "text": f"Bonjour,\n\n{TAG} the menu is attached."}
    data.update(form)
    if files:
        data["files"] = [(io.BytesIO(body), name) for name, body in files]
    return oc.post("/admin/mailbox-drafts", data=data, content_type="multipart/form-data",
                   follow_redirects=True)


def _drafts(g):
    return list(g.drafts.get(RES, {}).values())


def _attachment_posts(g):
    return [c for c in g.writes("POST") if c[1].endswith("/attachments")]


def _sessions(g):
    return [c for c in g.writes("POST") if c[1].endswith("/attachments/createUploadSession")]


def _page(r):
    return html.unescape(r.get_data(as_text=True))


PROBE = r"""<script>
window.addEventListener('load', function () {
  var out = {};
  try {
    var input = document.getElementById('md-files');
    var pick = function (files) {
      var dt = new DataTransfer();
      files.forEach(function (f) { dt.items.add(f); });
      input.files = dt.files;
      input.dispatchEvent(new Event('change'));
    };
    var listed = function () {
      return Array.prototype.map.call(document.querySelectorAll('[data-file-list] li'),
        function (li) { return li.textContent; });
    };
    var stopped = function () {
      var ev = new Event('submit', {cancelable: true});
      input.form.dispatchEvent(ev);
      return ev.defaultPrevented;
    };
    out.multipart = input.form.enctype;
    pick([new File([new Uint8Array(65536)], 'Menu Réveillon.pdf'),
          new File([new Uint8Array(10)], 'setup.exe')]);
    out.small = listed();
    out.smallStopped = stopped();
    pick([new File([new Uint8Array(26 * 1024 * 1024)], 'Brochure.pdf')]);
    out.big = listed();
    out.bigStopped = stopped();
  } catch (e) { out.error = String(e); }
  document.body.setAttribute('data-probe', JSON.stringify(out));
});
</script>"""


def _in_chrome(chrome, page):
    page = re.sub(r'<script[^>]*src="[^"]*"[^>]*></script>', "", page)
    page = page.replace("</body>", PROBE + "</body>", 1)
    work = tempfile.mkdtemp(prefix="gudanes_drafts_")
    try:
        path = os.path.join(work, "page.html")
        open(path, "w", encoding="utf-8").write(page)
        r = subprocess.run(
            [chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars",
             "--user-data-dir=" + os.path.join(work, "profile"),
             "--window-size=1280,900", "--virtual-time-budget=5000",
             "--dump-dom", "file:///" + path.replace("\\", "/")],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        found = re.search(r'data-probe="([^"]*)"', r.stdout)
        return json.loads(html.unescape(found.group(1))) if found else {"error": r.stderr[-300:]}
    finally:
        shutil.rmtree(work, ignore_errors=True)


def run():
    s = Suite("files on a draft left in a house inbox")
    oc, _ec, owner, _emp = clients()
    conn = db()
    _cleanup(conn)
    owner_row = conn.execute("SELECT * FROM users WHERE id = ?", (owner["id"],)).fetchone()
    staff_row = {"role": "employee"}
    ctx = m.app.test_request_context()
    ctx.push()

    with _graph() as g:
        s.section("The page")
        r = oc.get(f"/admin/mailbox-drafts?mailbox={RES}")
        page = _page(r)
        s.check("the form sends files", r.status_code == 200
                and 'enctype="multipart/form-data"' in page
                and re.search(r'<input id="md-files" type="file" name="files" multiple', page),
                detail=page[:200])
        s.check("the inbox was asked for each email's files",
                any(c[0] == "GET" and "attachments" in c[2].get("$expand", "") for c in g.calls))
        s.check("a supplier's file can be ticked, with its size",
                f'value="{SUP}:{TAG}-att-menu0001"' in page
                and "Attach Menu réveillon 2026.pdf · 35 KB" in page, detail=page[-3000:])
        s.check("the logo in somebody's signature is not offered", "logo.png" not in page)
        s.check("nor an attached email, which is not a file", "Fwd: an email" not in page)
        tool = re.search(rf'<input type="checkbox" name="house_files" value="{SUP}:{TAG}-att-tool0001"[^>]*>',
                         page)
        s.check("a program on an email is shown but cannot be ticked",
                tool and "disabled" in tool.group(0) and "a program or a script" in page,
                detail=tool.group(0) if tool else "not shown")

        real_get = m.graph_get

        def no_expand(path, token, params=None, headers=None):
            if params and "$expand" in params:
                m._GRAPH_ANSWER.error = "Microsoft answered 400 (BadRequest: $expand)"
                return None
            return real_get(path, token, params=params, headers=headers)
        m.graph_get = no_expand
        try:
            page = _page(oc.get(f"/admin/mailbox-drafts?mailbox={RES}"))
        finally:
            m.graph_get = real_get
        s.check("an inbox Microsoft will not list with its files is still listed, without them",
                f"{TAG} New Year's Eve dinner?" in page and "data-inbox-unread" not in page
                and f"{TAG}-att-menu0001" not in page)

        s.section("A small file: one request")
        n_drafts = len(_drafts(g))
        r = _post(oc, files=[("Menu Réveillon.pdf", PDF)])
        page = _page(r)
        made = _drafts(g)
        d = made[-1] if len(made) == n_drafts + 1 else {}
        on = d.get("attachments") or []
        s.check("the draft is left, with one file on it", len(on) == 1, detail=str(flashes(r)))
        s.check("in one request to the draft's attachments, no upload session",
                len(_attachment_posts(g)) == 1 and not _sessions(g) and not g.puts)
        first = on[0] if on else {}
        s.check("its bytes exactly as chosen",
                base64.b64decode(first.get("contentBytes", "")) == PDF)
        s.check("its name as the guest will see it, accent and all, and what it is",
                first.get("name") == "Menu Réveillon.pdf" and first.get("contentType") == "application/pdf"
                and first.get("@odata.type") == "#microsoft.graph.fileAttachment", detail=str(first)[:200])
        s.check("the page says it went on, and that nothing was sent",
                "with Menu Réveillon.pdf" in page and "Nothing was sent" in page
                and "With 1 file: Menu Réveillon.pdf." in page, detail=str(flashes(r)))
        audit = conn.execute("SELECT details FROM audit_log WHERE action = 'mailbox_draft' AND target = ? "
                             "ORDER BY id DESC LIMIT 1", (RES,)).fetchone()
        details = audit["details"] if audit else ""
        s.check("the audit line names the file",
                details == "a reply left in Drafts with 1 file (Menu Réveillon.pdf); not sent", detail=details)
        s.check("and holds nothing of what it says or what the file holds",
                TAG not in details and "PDF" not in details and "JVBER" not in details)

        s.section("A large file: an upload session, in pieces")
        chunk = m.MAILBOX_DRAFT_CHUNK_BYTES
        big = os.urandom(2 * chunk + 1000)
        r = _post(oc, files=[("Brochure Gudanes.pdf", big)])
        sess = _sessions(g)
        s.check("one upload session, for the file's name and size",
                len(sess) == 1 and sess[0][2]["AttachmentItem"]["size"] == len(big)
                and sess[0][2]["AttachmentItem"]["name"] == "Brochure Gudanes.pdf"
                and sess[0][2]["AttachmentItem"]["attachmentType"] == "file", detail=str(sess)[:300])
        s.check("and no single request carrying its bytes",
                len(_attachment_posts(g)) == 1, detail=str(len(_attachment_posts(g))))
        ranges = [p[2].get("Content-Range") for p in g.puts]
        want = [f"bytes 0-{chunk - 1}/{len(big)}", f"bytes {chunk}-{2 * chunk - 1}/{len(big)}",
                f"bytes {2 * chunk}-{len(big) - 1}/{len(big)}"]
        s.check("three PUTs, ranges following on, the last one short", ranges == want, detail=str(ranges))
        s.check("each piece a multiple of 320 KiB but the last, and under 4 MB",
                all(length % (320 * 1024) == 0 for _u, length, _h in g.puts[:-1])
                and all(length < 4 * 1000 * 1000 for _u, length, _h in g.puts))
        s.check("NO bearer token sent to the session's address",
                g.puts and not any(k.lower() == "authorization" for _u, _l, h in g.puts for k in h),
                detail=str([h for _u, _l, h in g.puts])[:300])
        s.check("to Microsoft's own address, over https",
                all(u.startswith("https://outlook.office.com/") for u, _l, _h in g.puts))
        landed = (_drafts(g)[-1].get("attachments") or [{}])[-1]
        s.check("and what arrived is the file, byte for byte", landed.get("data") == big)
        s.check("the page says it went on", "with Brochure Gudanes.pdf" in _page(r))

        s.section("Where one request stops and an upload session starts")
        limit = m.MAILBOX_DRAFT_ONE_REQUEST_BYTES
        posts, sessions = len(_attachment_posts(g)), len(_sessions(g))
        m.save_mailbox_draft(conn, owner_row, RES, "Edge", to=GUEST,
                             files=[{"name": "just-under.pdf", "data": b"%" * (limit - 1),
                                     "type": "application/pdf"}])
        s.check("just under the line: one request",
                len(_attachment_posts(g)) == posts + 1 and len(_sessions(g)) == sessions)
        m.save_mailbox_draft(conn, owner_row, RES, "Edge", to=GUEST,
                             files=[{"name": "at-the-line.pdf", "data": b"%" * limit,
                                     "type": "application/pdf"}])
        s.check("at it: an upload session",
                len(_attachment_posts(g)) == posts + 1 and len(_sessions(g)) == sessions + 1)
        s.check("and the line leaves one request under 4 MB once in base64",
                len(base64.b64encode(b"%" * (limit - 1))) + 500 < 4 * 1000 * 1000)

        s.section("All or nothing")
        n_drafts = len(_drafts(g))
        g.refuse_attachment_names = {"b-second.pdf"}
        r = _post(oc, files=[("a-first.pdf", PDF), ("b-second.pdf", PDF)])
        page = _page(r)
        s.check("a failure on the second of two files takes the draft out again",
                len(_drafts(g)) == n_drafts, detail=f"{n_drafts} -> {len(_drafts(g))}")
        s.check("and the page names the file and gives Microsoft's words",
                "b-second.pdf could not be attached" in page and "ErrorMessageSizeExceeded" in page
                and "taken out again" in page, detail=str(flashes(r)))
        s.check("what was written comes back", f"{TAG} the menu is attached." in page)
        s.check("and the page says the files need choosing again",
                "choose a-first.pdf and b-second.pdf again" in page and "data-choose-again" in page)
        g.refuse_attachment_names = {"Big second.pdf"}
        r = _post(oc, files=[("a-first.pdf", PDF), ("Big second.pdf", big)])
        s.check("halfway through a large file's upload: the draft is taken out too",
                len(_drafts(g)) == n_drafts and "Big second.pdf could not be attached" in _page(r)
                and "ErrorInternalServerError" in _page(r), detail=str(flashes(r)))
        g.refuse_attachment_names = {"b-second.pdf"}
        g.refuse_draft_delete = True
        r = _post(oc, files=[("a-first.pdf", PDF), ("b-second.pdf", PDF), ("c-third.pdf", PDF)])
        page = _page(r)
        s.check("if it cannot be taken out, the page says every file it is missing and to delete it",
                f"delete it from {RES}'s Drafts before anybody sends it, because it is missing "
                "b-second.pdf and c-third.pdf." in page, detail=str(flashes(r)))
        stuck = [d for d in _drafts(g)[n_drafts:]]
        g.refuse_draft_delete = False
        for d in stuck:
            g.drafts[RES].pop(d["id"], None)
        g.refuse_attachment_names = set()

        s.section("Programs and scripts: refused before Microsoft is asked anything")
        cases = [
            ("setup.exe", PDF, "setup.exe is a program or a script"),
            ("Tarifs.PS1", b"Write-Host hi", "Tarifs.PS1 is a program or a script"),
            ("Brochure.pdf.exe", PDF, "Brochure.pdf.exe is a program or a script"),
            ("menu.exe. . ", PDF, "menu.exe is a program or a script"),
            ("menu‮fdp.exe", PDF, "menufdp.exe is a program or a script"),
            ("Menu.pdf", _pe(), "Menu.pdf is a program underneath"),
            ("notes.txt", b"#!/bin/sh\nrm -rf ~\n", "notes.txt is a script underneath"),
            ("photos.zip", _zip(["IMG_001.jpg", "viewer/run.exe"]), "photos.zip has a program inside it (run.exe)"),
            ("blank.pdf", b"", "blank.pdf is empty"),
        ]
        for name, body, said in cases:
            before = len(g.calls)
            try:
                m.save_mailbox_draft(conn, owner_row, RES, "Hello", to=GUEST,
                                     files=[{"name": m.draft_file_name(name), "data": body,
                                             "type": "application/octet-stream"}])
                s.check(f"{name!r} is refused", False)
            except m.MailboxDraftError as e:
                s.check(f"{name!r} is refused, by name", said in str(e), detail=str(e))
            s.check(f"  and Microsoft was asked nothing for it", len(g.calls) == before,
                    detail=str(g.calls[before:])[:200])
        s.check("a Word document (a zip too) is not mistaken for one",
                m.draft_file_refusal("Contrat.docx", _zip(["[Content_Types].xml", "word/document.xml"])) is None)
        s.check("nor a photograph", m.draft_file_refusal("IMG_2041.HEIC", b"\0\0\0\x18ftypheic" + b"0" * 900)
                is None)
        writes = len(g.writes())
        r = _post(oc, files=[("setup.exe", _pe())])
        page = _page(r)
        s.check("through the page: refused, named, nothing written at Microsoft",
                "setup.exe is a program or a script" in page and len(g.writes()) == writes,
                detail=str(flashes(r)))
        s.check("what was typed comes back with it", f"{TAG} the menu is attached." in page)

        s.section("Over 25 MB: refused before Microsoft is asked anything")
        before = len(g.calls)
        try:
            m.save_mailbox_draft(conn, owner_row, RES, "Hello", to=GUEST,
                                 files=[{"name": "Film.mp4", "data": b"0" * (25 * MB + 1), "type": "video/mp4"}])
            s.check("one file over 25 MB is refused", False)
        except m.MailboxDraftError as e:
            s.check("one file over 25 MB is refused, named, with what to do instead",
                    "Film.mp4 is just over 25 MB" in str(e) and "OneDrive" in str(e), detail=str(e))
        s.check("  and Microsoft was asked nothing for it", len(g.calls) == before)
        try:
            m.save_mailbox_draft(conn, owner_row, RES, "Hello", to=GUEST,
                                 files=[{"name": f"part{i}.pdf", "data": b"%" * (9 * MB), "type": "application/pdf"}
                                        for i in range(3)])
            s.check("three 9 MB files together are refused", False)
        except m.MailboxDraftError as e:
            s.check("three 9 MB files together are refused", "Together the files come to 27 MB" in str(e),
                    detail=str(e))
        s.check("  and Microsoft was asked nothing for them", len(g.calls) == before)
        try:
            m.save_mailbox_draft(conn, owner_row, RES, "Hello", to=GUEST,
                                 files=[{"name": f"p{i}.pdf", "data": PDF, "type": "application/pdf"}
                                        for i in range(m.MAILBOX_DRAFT_MAX_FILES + 1)])
            s.check("too many files are refused", False)
        except m.MailboxDraftError as e:
            s.check("too many files are refused", f"a draft here carries up to {m.MAILBOX_DRAFT_MAX_FILES}"
                    in str(e), detail=str(e))
        huge = b"0" * (26 * MB)
        writes = len(g.writes())
        r = _post(oc, files=[("Brochure HD.pdf", huge)])
        page = _page(r)
        s.check("a 26 MB choice reaches the page (no bare 413) and is refused in words",
                r.status_code == 200 and "Brochure HD.pdf is 26 MB" in page, detail=f"{r.status_code} {flashes(r)}")
        s.check("with what was written kept, and nothing written at Microsoft",
                f"{TAG} the menu is attached." in page and len(g.writes()) == writes)

        s.section("Files on an email in the same inbox")
        n_drafts = len(_drafts(g))
        reads = len([c for c in g.calls if c[0] == "GET" and "/attachments/" in c[1]])
        r = _post(oc, house_files=f"{SUP}:{TAG}-att-menu0001")
        d = _drafts(g)[-1] if len(_drafts(g)) == n_drafts + 1 else {}
        on = d.get("attachments") or []
        s.check("a ticked file is read from the inbox the draft goes in",
                len([c for c in g.calls if c[0] == "GET" and "/attachments/" in c[1]]) == reads + 1
                and any(c[0] == "GET" and c[1] == f"/users/{m.quote(RES)}/messages/{SUP}/attachments/"
                        f"{TAG}-att-menu0001" for c in g.calls))
        s.check("and put on the draft, byte for byte, under its own name",
                len(on) == 1 and base64.b64decode(on[0]["contentBytes"]) == SUPPLIER_MENU
                and on[0]["name"] == "Menu réveillon 2026.pdf", detail=str(flashes(r)))
        s.check("the page names it", "with Menu réveillon 2026.pdf" in _page(r))
        writes = len(g.writes())
        r = _post(oc, house_files=f"{SUP}:{TAG}-att-tool0001")
        s.check("a forged tick for the program is refused before anything is written",
                "Tarifs.exe is a program or a script" in _page(r) and len(g.writes()) == writes,
                detail=str(flashes(r)))
        r = _post(oc, house_files=[f"{SUP}:{TAG}-att-menu0001", f"{SUP}:{TAG}-att-mail0001"])
        page = _page(r)
        s.check("an attached email is not copied as a file, and nothing is written",
                "Fwd: an email is an email or a link" in page and len(g.writes()) == writes,
                detail=str(flashes(r)))
        s.check("and the ticks come back on the refusal",
                re.search(rf'value="{SUP}:{TAG}-att-menu0001"\s+checked', page) is not None)
        r = _post(oc, house_files="../../sendMail:x")
        s.check("a tick that is not Microsoft's ids is refused", "could not be found" in _page(r))

        s.section("Only where this person may draft")
        before = len(g.calls)
        try:
            m.save_mailbox_draft(conn, staff_row, ACC, "Hello", to=GUEST,
                                 files=[{"name": "invoice.pdf", "data": PDF, "type": "application/pdf"}])
            s.check("staff cannot put a file in accounts@", False)
        except m.MailboxDraftError as e:
            s.check("staff cannot put a file in accounts@", "not one of" in str(e), detail=str(e))
        try:
            m.save_mailbox_draft(conn, staff_row, ACC, "Hello", to=GUEST,
                                 house_files=[f"{SUP}:{TAG}-att-menu0001"])
            s.check("nor copy one in from it", False)
        except m.MailboxDraftError as e:
            s.check("nor copy one in from it", "not one of" in str(e), detail=str(e))
        s.check("and nothing was asked of Microsoft for either", len(g.calls) == before)

        s.section("Nothing is ever sent")
        s.check("not one call to send, in this whole suite", not _sends(g), detail=str(_sends(g)))

        s.section("In a browser: what was chosen, before it goes")
        chrome = find_browser()
        if s.check("there is a browser to run the page in", chrome,
                   detail="none found -- set GUDANES_CHROME; nothing below was checked"):
            got = _in_chrome(chrome, oc.get(f"/admin/mailbox-drafts?mailbox={RES}").get_data(as_text=True))
            small = got.get("small") or []
            s.check("the page ran", not got.get("error") and small, detail=str(got)[:300])
            s.check("each chosen file is listed with its size",
                    any(x.startswith("Menu Réveillon.pdf · 64 KB") for x in small)
                    and any(x.startswith("setup.exe · 10 bytes") for x in small), detail=str(small))
            s.check("a program is marked before it is sent",
                    any("setup.exe" in x and "will be refused" in x for x in small))
            s.check("with the total", "2 files, 64 KB in all" in small, detail=str(small))
            s.check("a choice inside the limit is not stopped", got.get("smallStopped") is False)
            s.check("26 MB is stopped on the page, and says why",
                    got.get("bigStopped") is True
                    and any("Together these come to 26 MB" in x for x in got.get("big") or []),
                    detail=str(got.get("big")))

        s.section("Negative controls")
        g.refuse_attachment_names = {"b-second.pdf"}
        real_take_out = m._draft_take_out
        m._draft_take_out = lambda *a, **k: True
        n_drafts = len(_drafts(g))
        try:
            _post(oc, files=[("a-first.pdf", PDF), ("b-second.pdf", PDF)])
        finally:
            m._draft_take_out = real_take_out
        s.check("NEG: without the taking out, the half-finished draft would stay (so the check can fail)",
                len(_drafts(g)) == n_drafts + 1)
        for d in _drafts(g)[n_drafts:]:
            g.drafts[RES].pop(d["id"], None)
        g.refuse_attachment_names = set()

        real_chunk = m.graph_upload_chunk
        m.graph_upload_chunk = lambda url, piece, start, total: m._graph_put_bytes(url, piece, {
            "Authorization": "Bearer fake-mail-token", "Content-Length": str(len(piece)),
            "Content-Range": f"bytes {start}-{start + len(piece) - 1}/{total}"})
        g.puts.clear()
        try:
            _post(oc, files=[("Brochure Gudanes.pdf", big)])
        finally:
            m.graph_upload_chunk = real_chunk
        s.check("NEG: a token on the PUTs would be seen (so the no-token check can fail)",
                any(k.lower() == "authorization" for _u, _l, h in g.puts for k in h))

        real_blocked = m.DRAFT_BLOCKED_EXTENSIONS
        m.DRAFT_BLOCKED_EXTENSIONS = frozenset()
        before = len(g.calls)
        try:
            m.save_mailbox_draft(conn, owner_row, RES, "Hello", to=GUEST,
                                 files=[{"name": "setup.exe", "data": PDF, "type": "application/octet-stream"}])
        except m.MailboxDraftError:
            pass
        finally:
            m.DRAFT_BLOCKED_EXTENSIONS = real_blocked
        s.check("NEG: without the list, a .exe would reach Microsoft (so the refusal check can fail)",
                len(g.calls) > before)

        real_limit = m.MAILBOX_DRAFT_MAX_FILE_BYTES
        m.MAILBOX_DRAFT_MAX_FILE_BYTES = 10 ** 12
        before = len(g.calls)
        try:
            m.save_mailbox_draft(conn, owner_row, RES, "Hello", to=GUEST,
                                 files=[{"name": "Film.mp4", "data": b"0" * (25 * MB + 1), "type": "video/mp4"}])
        except m.MailboxDraftError:
            pass
        finally:
            m.MAILBOX_DRAFT_MAX_FILE_BYTES = real_limit
        s.check("NEG: without the limit, 25 MB and a byte would reach Microsoft (so the size check can fail)",
                len(g.calls) > before)

        room = m.UPLOAD_ROOM.pop("admin_mailbox_drafts")
        try:
            r = _post(oc, files=[("Brochure HD.pdf", huge)])
        finally:
            m.UPLOAD_ROOM["admin_mailbox_drafts"] = room
        s.check("NEG: without the page's room, 26 MB is Flask's bare 413 and the reply is lost",
                r.status_code == 413, detail=str(r.status_code))

        s.check("still not one call to send, controls included", not _sends(g), detail=str(_sends(g)))

    ctx.pop()
    _cleanup(conn)
    conn.close()
    return s


if __name__ == "__main__":
    print(run().report())
