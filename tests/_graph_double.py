"""A stand-in for Microsoft Graph, for the suites that read mailboxes and
write the house calendar.

Nothing in the suite may reach Microsoft (the harness clears the credentials
at import). This plays Microsoft's part instead: it answers the handful of
Graph calls the app makes -- a mailbox search, a message's text, a sent
folder, a calendar, its events, its permissions, the category list -- from
dictionaries a test fills in, records every call so a test can say what was
asked, and can be told to refuse, so the failure branches run too.

It replaces graph_get and graph_send (the only two functions that talk to
Graph) and the two token functions, and puts every one of them back on exit.
The invoice reader writes through graph_mailbox_write, which checks the
address and hands it to _graph_write: that is replaced too, so the check still
runs and what passes it comes here.
"""
import re
import threading
from urllib.parse import unquote

import _harness

m = _harness.m

KEY_PROP = None   # set from the app on first use


class FakeGraph:
    def __init__(self, mailboxes=(), calendar_mailbox=None):
        self.mailboxes = [mb.lower() for mb in mailboxes]
        self.calendar_mailbox = calendar_mailbox
        self.calls = []
        self.messages = {}          # mailbox -> [message dict as Graph returns it]
        # The inbox folder, for the unanswered-email scan: mailbox -> [message].
        # Kept apart from `messages`, which the add-in's search reads.
        self.inbox = {}
        # False plays Microsoft as it was found on 11 Nov 2026: the inbox
        # listing comes back without the headers it was asked for, and only
        # one message asked on its own gives them.
        self.list_headers = True
        self.bodies = {}            # message id -> text
        self.sent = {}              # mailbox -> [sent message dicts]
        self.refuse_mailboxes = {}  # mailbox -> status code to answer with
        # Every mailbox has a default calendar, as Microsoft's do; it is the
        # one Outlook's "From directory" adds, and the one the app writes.
        self.default_calendar = "calDefault"
        self.calendars = {          # calendar id -> {"name", "events": {id: body}}
            self.default_calendar: {"name": "Calendar", "events": {}}}
        self.categories = []
        self.permissions = {        # calendar id -> [permission dicts]
            self.default_calendar: [{"id": "orgperm", "role": "freeBusyRead",
                                     "emailAddress": {"name": "My Organization"}}]}
        self.refuse_subjects = set()   # substrings of a subject whose writes are refused
        # As Microsoft does: an event that ends before it begins, or an all-day
        # one that ends on the day it begins, is refused with "at least one
        # property failed validation". Off unless a suite asks for it.
        self.check_times = False
        self.refuse_categories = False
        # Drafts left in a mailbox (test_mailbox_drafts): mailbox -> {id: message}.
        self.drafts = {}
        self.refuse_draft_writes = None   # a status, e.g. 403 before Mail.ReadWrite
        self.refuse_draft_patch = False   # createReply works, the edit is refused
        self.refuse_draft_delete = False
        # Files on a draft (test_mailbox_drafts_attachments). A name here is
        # refused when it is attached, in one request or in its upload session.
        self.refuse_attachment_names = set()
        self.uploads = {}                 # session id -> what has come in
        self.puts = []                    # (url, length, headers) of every PUT
        self._next = 0
        self._lock = threading.Lock()
        self._saved = []

    # -- bookkeeping ------------------------------------------------------
    def _id(self, prefix):
        with self._lock:
            self._next += 1
            return f"{prefix}{self._next:04d}"

    def _fail(self, status, code="ErrorItemNotFound", message="not found"):
        m._GRAPH_ANSWER.error = f"Microsoft answered {status} ({code}: {message})"
        return None

    def writes(self, method=None):
        return [c for c in self.calls if c[0] != "GET" and (method is None or c[0] == method)]

    def event_bodies(self):
        return [ev for cal in self.calendars.values() for ev in cal["events"].values()]

    # -- graph_get ----------------------------------------------------------
    def get(self, path, token, params=None, headers=None):
        params = dict(params or {})
        with self._lock:
            self.calls.append(("GET", path, params, dict(headers or {})))
        m._GRAPH_ANSWER.error = None
        hit = re.match(r"^/users/([^/]+)/(.*)$", path)
        if not hit:
            return self._fail(400, "BadRequest", "unknown path")
        mailbox, rest = unquote(hit.group(1)).lower(), hit.group(2)
        if mailbox in self.refuse_mailboxes:
            status = self.refuse_mailboxes[mailbox]
            return self._fail(status, "ErrorAccessDenied", "Access to OData is disabled: "
                              "RAOP")
        if rest == "messages" and "$search" in params:
            wanted = set(re.findall(r"participants:([^\s\"]+)", params["$search"]))
            out = []
            for msg in self.messages.get(mailbox, []):
                people = {((msg.get("from") or {}).get("emailAddress") or {}).get("address", "").lower()}
                for r in (msg.get("toRecipients") or []) + (msg.get("ccRecipients") or []):
                    people.add(((r.get("emailAddress") or {}).get("address") or "").lower())
                if people & wanted:
                    out.append(msg)
            return {"value": out[: int(params.get("$top", "50"))]}
        hit = re.match(r"^messages/([^/]+)/attachments/([^/]+)$", rest)
        if hit:
            # One file on an email, with its bytes, as a draft copies it.
            for msg in self.inbox.get(mailbox, []) + self.messages.get(mailbox, []):
                if msg["id"] == hit.group(1):
                    for a in msg.get("attachments") or []:
                        if a["id"] == hit.group(2):
                            return dict(a)
            return self._fail(404)
        hit = re.match(r"^messages/([^/]+)$", rest)
        if hit:
            # One message's headers, as the scan asks for an older flag's.
            if "internetMessageHeaders" in params.get("$select", ""):
                for msg in self.inbox.get(mailbox, []):
                    if msg["id"] == hit.group(1):
                        return {"id": msg["id"], "internetMessageId": msg.get("internetMessageId"),
                                "internetMessageHeaders": msg.get("internetMessageHeaders") or []}
                return self._fail(404)
            text = self.bodies.get(hit.group(1))
            if text is None:
                return self._fail(404)
            return {"uniqueBody": {"contentType": "text", "content": text},
                    "body": {"contentType": "text", "content": text}}
        if rest == "mailFolders/sentitems/messages":
            return {"value": list(self.sent.get(mailbox, []))}
        if rest == "mailFolders/inbox/messages":
            value = [dict(msg) for msg in self.inbox.get(mailbox, [])]
            # As Microsoft does: an email's files come with it only when
            # $expand asks for them, and without their bytes when the
            # expand's own $select leaves contentBytes out.
            expand = params.get("$expand", "")
            for msg in value:
                if "attachments" not in expand:
                    msg.pop("attachments", None)
                elif "$select=" in expand and "contentBytes" not in expand:
                    msg["attachments"] = [{k: v for k, v in a.items() if k != "contentBytes"}
                                          for a in msg.get("attachments") or []]
                if not self.list_headers:
                    msg["internetMessageHeaders"] = []
            return {"value": value}
        if rest == "calendars":
            return {"value": [{"id": cid, "name": c["name"]} for cid, c in self.calendars.items()]}
        if rest == "calendar":
            if self.default_calendar not in self.calendars:
                return self._fail(404)
            return {"id": self.default_calendar}
        hit = re.match(r"^calendars/([^/]+)$", rest)
        if hit:
            if hit.group(1) not in self.calendars:
                return self._fail(404)
            return {"id": hit.group(1), "name": self.calendars[hit.group(1)]["name"]}
        hit = re.match(r"^calendars/([^/]+)/events$", rest)
        if hit:
            cal = self.calendars.get(hit.group(1))
            if cal is None:
                return self._fail(404)
            value = []
            for eid, body in cal["events"].items():
                props = body.get("singleValueExtendedProperties") or []
                value.append({"id": eid, "subject": body["subject"],
                              "start": body["start"], "end": body["end"],
                              "isAllDay": body.get("isAllDay"),
                              "singleValueExtendedProperties": props})
            return {"value": value}
        hit = re.match(r"^calendars/([^/]+)/calendarPermissions$", rest)
        if hit:
            return {"value": list(self.permissions.get(hit.group(1), []))}
        if rest == "outlook/masterCategories":
            if self.refuse_categories:
                return self._fail(403, "ErrorAccessDenied", "MailboxSettings.ReadWrite missing")
            return {"value": [{"displayName": c} for c in self.categories]}
        return self._fail(400, "BadRequest", f"the double does not know {rest}")

    # -- graph_send ---------------------------------------------------------
    def send(self, method, path, token, body=None, headers=None):
        with self._lock:
            self.calls.append((method, path, body, dict(headers or {})))
        hit = re.match(r"^/users/([^/]+)/(.*)$", path)
        rest = hit.group(2) if hit else ""
        subject = (body or {}).get("subject") or ""
        if any(bad in subject for bad in self.refuse_subjects):
            return 400, None, "Microsoft answered 400 (ErrorInvalidRequest: refused by the double)"
        if self.check_times and body and "start" in body and "end" in body:
            begins = (body["start"] or {}).get("dateTime") or ""
            ends = (body["end"] or {}).get("dateTime") or ""
            if ends < begins or (body.get("isAllDay") and ends[:10] <= begins[:10]):
                return 400, None, ("Microsoft answered 400 (ErrorPropertyValidationFailure: "
                                   "At least one property failed validation.)")
        attached = self._attachments(method, hit, rest, body)
        if attached is not None:
            return attached
        drafted = self._drafts(method, hit, rest, body)
        if drafted is not None:
            return drafted
        if method == "POST" and rest == "calendars":
            cid = self._id("cal")
            self.calendars[cid] = {"name": body["name"], "events": {}}
            self.permissions[cid] = [{"id": "orgperm", "role": "freeBusyRead",
                                      "emailAddress": {"name": "My Organization"}}]
            return 201, {"id": cid, "name": body["name"]}, None
        hit2 = re.match(r"^calendars/([^/]+)/events$", rest)
        if method == "POST" and hit2:
            cal = self.calendars.get(hit2.group(1))
            if cal is None:
                return 404, None, "Microsoft answered 404 (ErrorItemNotFound: no calendar)"
            eid = self._id("ev")
            cal["events"][eid] = dict(body)
            return 201, {"id": eid}, None
        hit2 = re.match(r"^events/([^/]+)$", rest)
        if hit2 and method in ("PATCH", "DELETE"):
            for cal in self.calendars.values():
                if hit2.group(1) in cal["events"]:
                    if method == "DELETE":
                        del cal["events"][hit2.group(1)]
                        return 204, None, None
                    cal["events"][hit2.group(1)].update(body)
                    return 200, {"id": hit2.group(1)}, None
            return 404, None, "Microsoft answered 404 (ErrorItemNotFound: gone)"
        if method == "POST" and rest == "outlook/masterCategories":
            self.categories.append(body["displayName"])
            return 201, body, None
        hit2 = re.match(r"^calendars/([^/]+)/calendarPermissions/([^/]+)$", rest)
        if method == "PATCH" and hit2:
            for p in self.permissions.get(hit2.group(1), []):
                if p["id"] == hit2.group(2):
                    p.update(body)
                    return 200, p, None
            return 404, None, "Microsoft answered 404"
        return 400, None, f"Microsoft answered 400 (the double does not know {method} {rest})"

    def _drafts(self, method, hit, rest, body):
        """Microsoft's part for a draft left in a mailbox: Outlook's own reply
        (createReply), a new message, an edit, a delete. None when the call is
        not one of these. Anything to /send is refused loudly -- the app must
        never ask, and test_mailbox_drafts counts the attempts."""
        if not hit:
            return None
        mailbox = unquote(hit.group(1)).lower()
        if re.search(r"(^|/)send(Mail)?$", rest):
            return 400, None, "Microsoft answered 400 (the double refuses every send)"
        reply = re.match(r"^messages/([^/]+)/createReply$", rest)
        one = re.match(r"^messages/([^/]+)$", rest)
        if not (reply and method == "POST") and not (rest == "messages" and method == "POST") \
                and not (one and method in ("PATCH", "DELETE")):
            return None
        if self.refuse_draft_writes:
            return (self.refuse_draft_writes, None,
                    f"Microsoft answered {self.refuse_draft_writes} (ErrorAccessDenied: "
                    "Access is denied. Check credentials and try again.)")
        box = self.drafts.setdefault(mailbox, {})
        if reply:
            original = None
            for msg in self.inbox.get(mailbox, []) + self.messages.get(mailbox, []):
                if msg["id"] == reply.group(1):
                    original = msg
            if original is None:
                return 404, None, "Microsoft answered 404 (ErrorItemNotFound: not found)"
            did = self._id("draft")
            sender = (original.get("from") or {}).get("emailAddress") or {}
            box[did] = {"id": did, "isDraft": True, "subject": "RE: " + (original.get("subject") or ""),
                        "toRecipients": [{"emailAddress": dict(sender)}], "ccRecipients": [],
                        "conversationId": original.get("conversationId"),
                        "replyTo": original["id"],
                        "body": {"contentType": "html",
                                 "content": "<hr><div id=\"quoted\">" + (original.get("bodyPreview") or "")
                                            + "</div>"},
                        "webLink": f"https://outlook.office.com/mail/drafts/{did}"}
            return 201, dict(box[did]), None
        if rest == "messages":
            did = self._id("draft")
            box[did] = dict(body or {}, id=did, isDraft=True,
                            webLink=f"https://outlook.office.com/mail/drafts/{did}")
            return 201, dict(box[did]), None
        if one.group(1) not in box:
            return 404, None, "Microsoft answered 404 (ErrorItemNotFound: gone)"
        if method == "DELETE":
            if self.refuse_draft_delete:
                return 500, None, "Microsoft answered 500 (ErrorInternalServerError: try again)"
            del box[one.group(1)]
            return 204, None, None
        if self.refuse_draft_patch:
            return 400, None, "Microsoft answered 400 (ErrorInvalidRequest: refused by the double)"
        box[one.group(1)].update(body or {})
        return 200, dict(box[one.group(1)]), None

    def _attachments(self, method, hit, rest, body):
        """Microsoft's part for a file put on a draft: one request with its
        bytes, or an upload session whose address the PUTs go to. None when
        the call is not one of these."""
        if not hit or method != "POST":
            return None
        one = re.match(r"^messages/([^/]+)/attachments$", rest)
        session = re.match(r"^messages/([^/]+)/attachments/createUploadSession$", rest)
        if not (one or session):
            return None
        mailbox = unquote(hit.group(1)).lower()
        did = (one or session).group(1)
        draft = self.drafts.get(mailbox, {}).get(did)
        if draft is None:
            return 404, None, "Microsoft answered 404 (ErrorItemNotFound: not found)"
        if one:
            if body.get("name") in self.refuse_attachment_names:
                return 413, None, ("Microsoft answered 413 (ErrorMessageSizeExceeded: "
                                   "the double refused this file)")
            draft.setdefault("attachments", []).append(dict(body))
            return 201, dict(body, id=self._id("att")), None
        item = body.get("AttachmentItem") or {}
        sid = self._id("upl")
        self.uploads[sid] = {"mailbox": mailbox, "draft": did, "item": dict(item),
                             "data": bytearray(), "ranges": []}
        return 201, {"uploadUrl": f"https://outlook.office.com/api/v2.0/AttachmentSessions('{sid}')"
                                  f"?authtoken=fake-session-{sid}",
                     "nextExpectedRanges": ["0-"]}, None

    def put(self, url, data, headers):
        """A PUT of one range to an upload session's address."""
        with self._lock:
            self.calls.append(("PUT", url, None, dict(headers)))
            self.puts.append((url, len(data), dict(headers)))
        hit = re.search(r"AttachmentSessions\('([^']+)'\)", url)
        up = self.uploads.get(hit.group(1)) if hit else None
        if up is None:
            return 404, None, "Microsoft answered 404 (ErrorItemNotFound: no such session)"
        rng = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", headers.get("Content-Range") or "")
        if not rng:
            return 400, None, "Microsoft answered 400 (InvalidRange: no Content-Range)"
        start, end, total = (int(x) for x in rng.groups())
        if start != len(up["data"]) or end - start + 1 != len(data) \
                or total != up["item"].get("size") or headers.get("Content-Length") != str(len(data)):
            return 416, None, "Microsoft answered 416 (InvalidRange: the range does not follow on)"
        if up["item"].get("name") in self.refuse_attachment_names and start > 0:
            return 500, None, "Microsoft answered 500 (ErrorInternalServerError: the double gave up)"
        up["data"] += data
        up["ranges"].append((start, end, total))
        if len(up["data"]) < total:
            return 200, {"nextExpectedRanges": [f"{len(up['data'])}-"]}, None
        draft = self.drafts.get(up["mailbox"], {}).get(up["draft"])
        if draft is None:
            return 404, None, "Microsoft answered 404 (ErrorItemNotFound: the draft is gone)"
        draft.setdefault("attachments", []).append(
            {"name": up["item"].get("name"), "contentType": up["item"].get("contentType"),
             "data": bytes(up["data"])})
        return 201, None, None

    # -- installing ---------------------------------------------------------
    def _swap(self, owner, name, value):
        self._saved.append((owner, name, getattr(owner, name)))
        setattr(owner, name, value)

    def __enter__(self):
        self._swap(m, "graph_get", self.get)
        self._swap(m, "graph_send", self.send)
        self._swap(m, "_graph_write", self.send)
        self._swap(m, "_graph_put_bytes", self.put)
        self._swap(m, "get_graph_token", lambda: "fake-mail-token")
        self._swap(m, "get_calendar_graph_token", lambda: "fake-calendar-token")
        self._swap(m, "graph_enabled", lambda: bool(self.mailboxes))
        self._swap(m, "MS_GRAPH_MAILBOXES", list(self.mailboxes))
        if self.calendar_mailbox:
            self._swap(m, "house_calendar_configured", lambda: True)
            self._swap(m, "HOUSE_CALENDAR_MAILBOX", self.calendar_mailbox)
        m.email_cache_forget()
        return self

    def __exit__(self, *exc):
        while self._saved:
            owner, name, value = self._saved.pop()
            setattr(owner, name, value)
        m.email_cache_forget()
        return False


def message(mid, *, frm, to, subject, when, preview="", conversation="conv-1",
            internet_id=None, draft=False, headers=None):
    """One message as Graph's list call returns it. `headers` is {name: value}
    for internetMessageHeaders -- List-Unsubscribe, Precedence and the like."""
    return {
        "id": mid, "internetMessageId": internet_id or f"<{mid}@example.invalid>",
        "conversationId": conversation, "subject": subject,
        "from": {"emailAddress": {"address": frm, "name": frm.split("@")[0].title()}},
        "toRecipients": [{"emailAddress": {"address": a}} for a in to],
        "ccRecipients": [], "receivedDateTime": when, "sentDateTime": when,
        "bodyPreview": preview or subject, "webLink": f"https://outlook.office.com/mail/{mid}",
        "isDraft": draft,
        "internetMessageHeaders": [{"name": k, "value": v} for k, v in (headers or {}).items()],
    }
