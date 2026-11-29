"""The way back in the home-screen app, run in a browser.

WHAT WAS WRONG. The staff side is installed on the owner's phone as a
home-screen app: static/manifest.json says "display": "standalone" and
base.html carries apple-mobile-web-app-capable. That takes the browser away
from round the page, and its back button with it, and on an iPhone a home-
screen app has no swipe back that can be relied on. Nothing in the staff
header gave one back. In the owner's words: "theres no backspace when u use
the app".

WHAT IS THERE NOW. A back control at the left of the header, drawn hidden on
every staff page and shown by a script only when the page runs as the
installed app -- `display-mode: standalone`, or navigator.standalone, which
is how an iPhone said so before it knew the media query. In a browser tab it
never shows, because the browser's own back button is right there. With a
page of this app behind the current one it goes back through history; with
nothing behind (opened from a notification) it is a link to /app, the page
the app opens on; on /app itself with nothing behind it is not shown. The
sign-in page is not somewhere to go back to.

HOW IT IS RUN. The pages are rendered through the test client and served from
a small HTTP server on 127.0.0.1, because history, the referrer and the
Navigation API all depend on a real origin and file:// has none. Each page
reports what it drew to that server, so the browser can be:

    a tab          headless Chrome opened on the page, as anyone's browser
    the app        Chrome's own app window (--app=), which is what an
                   installed web app runs in. display-mode really IS
                   standalone there: Chrome says so itself, nothing is stood
                   in, and every report carries what the page was told.
    an old iPhone  a tab with navigator.standalone made true and the
                   Navigation API taken away, as on an iPhone from before
                   either changed -- so the referrer route is the one that
                   has to work. Chrome has no navigator.standalone of its
                   own, so this one is stood in, first thing in <head>.

A journey that goes back and forth runs in a window of its own: history in a
page of many frames is shared between them, and going back in one would go
back in whichever moved last.

THE HEADER. test_staff_header_on_a_phone measures the header in a tab, where
this control never shows, so this suite measures it again as the app, at the
same widths, in the same three languages, with the same long name, and holds
it to the tab's own layout: the control is a 44px target on the screen, sits
on nothing, takes no row of its own, and pushes nothing off.

THE MEASURING IS CHECKED TOO. Every report from the app window must say the
page was told standalone, and every one from a tab that it was not; and a tab
page with the control forced on must be reported as showing it, or "not shown
in a tab" means nothing.

NO BROWSER IS A FAILURE, not a skip, as in every suite that needs one.
"""
import html as htmllib
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse

import _harness
from _harness import Suite, clients, db
from test_staff_header_on_a_phone import (CONTROLS as HEADER_CONTROLS, LONG_NAME,
                                          NARROWEST_DESK, PHONES, find_browser,
                                          overlap, rows)

ROOT = _harness.ROOT
TAG = "ZZBACKAPP"
WIDTHS = PHONES + (NARROWEST_DESK,)
LANGS = ("en", "fr", "es")
LANG_NAMES = {"en": "English", "fr": "French", "es": "Spanish"}
CONTROLS = [("back", "#app-back")] + HEADER_CONTROLS
NAME_AT_LEAST = 40
WAIT = 120          # seconds for a batch of windows to report; a hang is a failure
BATCH = 4           # windows open at once

# An iPhone from before display-mode and the Navigation API, put first in <head>.
OLD_IPHONE = """<script>
Object.defineProperty(Navigator.prototype, 'standalone',
                      {get: function () { return true; }, configurable: true});
Object.defineProperty(window, 'navigation', {value: undefined, configurable: true});
</script>"""

# Reports what the page drew, then does the next step of its journey: a
# journey is carried in window.name, which survives a window's navigations.
PROBE = r"""
<script>
(function () {
  var CONTROLS = %s, COLLECT = '__COLLECT__';
  var st = {};
  // A journey's state is kept in sessionStorage, which belongs to the window
  // and survives its navigations; a frame's id is its name. Not window.name
  // for a journey: a page brought back from the back-forward cache comes back
  // with the name it had when it was left, replayed the step it was on, and
  // tapped its way to a fifth page. Read afresh at every report, for the
  // same reason.
  function journey() {
    var kept = null;
    try { kept = sessionStorage.getItem('journey'); } catch (e) {}
    try { st = JSON.parse(kept || window.name || '{}'); } catch (e) { st = {}; }
  }
  function keep() {
    try {
      if (sessionStorage.getItem('journey')) {
        sessionStorage.setItem('journey', JSON.stringify(st)); return;
      }
    } catch (e) {}
    window.name = JSON.stringify(st);
  }
  function box(el) {
    var r = el.getBoundingClientRect();
    return {l: r.left, r: r.right, t: r.top, b: r.bottom, w: r.width, h: r.height};
  }
  function shown(el) {
    var r = el.getBoundingClientRect(), cs = getComputedStyle(el);
    return r.width >= 1 && r.height >= 1 && cs.visibility === 'visible'
        && parseFloat(cs.opacity) > 0;
  }
  function look() {
    var de = document.documentElement, nav = window.navigation;
    var out = {id: st.id, step: st.step || 0, path: location.pathname + location.search,
               vw: de.clientWidth, docW: de.scrollWidth,
               coarse: matchMedia('(pointer: coarse)').matches,
               told: matchMedia('(display-mode: standalone)').matches,
               inApp: de.classList.contains('in-app'),
               histLen: history.length,
               navIndex: nav && nav.currentEntry ? nav.currentEntry.index : null,
               navCount: nav && nav.entries ? nav.entries().length : null,
               hasNavApi: !!nav, controls: {}};
    var tb = document.querySelector('.topbar');
    out.topbar = tb ? getComputedStyle(tb).display : null;
    var back = document.getElementById('app-back');
    if (back) out.back = {hidden: back.hidden, way: back.getAttribute('data-way'),
                          label: back.getAttribute('aria-label'),
                          href: back.getAttribute('href')};
    CONTROLS.forEach(function (c) {
      var el = document.querySelector(c[1]);
      if (!el) return;
      var b = box(el); b.shown = shown(el); out.controls[c[0]] = b;
    });
    var brand = document.querySelector('.topbar .brand');
    if (brand) { out.brand = box(brand); out.brand.shown = shown(brand); }
    var nm = document.querySelector('.topbar .who-name');
    if (nm) {
      out.name = box(nm); out.name.shown = shown(nm);
      var free = document.createElement('span');
      free.textContent = nm.textContent;
      free.style.cssText = 'position:absolute;visibility:hidden;white-space:nowrap';
      nm.parentNode.appendChild(free);
      out.name.natural = free.getBoundingClientRect().width;
      free.remove();
    }
    return out;
  }
  function next() {
    var plan = st.plan || [], act = plan[st.step || 0];
    if (!act) return;
    st.step = (st.step || 0) + 1;
    keep();
    setTimeout(function () {
      if (act.indexOf('go:') === 0) location.assign(act.slice(3));
      else if (act === 'tap') document.getElementById('app-back').click();
    }, 50);
  }
  var DOC = Math.random().toString(36).slice(2);
  // An ordinary request, tried again until the server has answered it, and
  // only then the journey's next step. Not sendBeacon: Chrome lets only so
  // many be in flight from one window and drops the rest, and one it took
  // could still go unheard -- a third of the app window's frames, then three
  // of the tab's, never reported.
  function send(data, then, tries) {
    tries = tries || 0;
    fetch(COLLECT, {method: 'POST', body: data, mode: 'no-cors', cache: 'no-store'})
      .then(function () { if (then) then(); },
            function () {
              if (tries < 100) setTimeout(function () { send(data, then, tries + 1); }, 200);
            });
  }
  function report(via) {
    journey();
    var out = look();
    out.doc = DOC; out.via = via;
    send(JSON.stringify(out), next);
  }
  // On load, and no later: the web fonts are taken out, and a frame off the
  // screen of a window running in real time never gets as far as
  // document.fonts.ready -- most of them never reported. Asking for a box
  // lays the page out whether it is on the screen or not.
  window.addEventListener('load', function () { report('load'); });
  // Brought back whole from the back-forward cache, the page does not load
  // again; it is still a page arrived at, and must say so.
  window.addEventListener('pageshow', function (e) { if (e.persisted) report('restored'); });
})();
</script>
""" % json.dumps(CONTROLS)

# The measuring's own control: a tab page with the control switched on by
# hand after the page's script has run. It must be reported as showing.
FORCED = """<script>
document.documentElement.classList.add('in-app');
document.documentElement.setAttribute('data-back', 'home');
document.getElementById('app-back').hidden = false;
</script>"""

# Where a journey starts: puts the journey in sessionStorage and replaces itself
# with the first page, so it leaves no entry in history behind it -- and no
# referrer either, as a launch from the home screen has none.
START = """<!doctype html><meta charset="utf-8">
<meta name="referrer" content="no-referrer"><script>
var q = new URLSearchParams(location.search);
sessionStorage.setItem('journey', q.get('state'));
location.replace(q.get('to'));
</script>"""

WRAPPER = """<!doctype html><html><head><meta charset="utf-8"></head>
<body style="margin:0">
%s
</body></html>"""


def offline(page):
    """The page with its stylesheets inline and the web fonts taken out."""
    def inline(match):
        tag = match.group(0)
        href = re.search(r'href="([^"]+)"', tag)
        if not href or "stylesheet" not in tag:
            return tag
        url = href.group(1)
        if "fonts.googleapis" in url:
            return ""
        if url.startswith("/static/"):
            path = os.path.join(ROOT, "static", url[len("/static/"):].split("?")[0])
            with open(path, encoding="utf-8") as fh:
                return "<style>\n" + fh.read() + "\n</style>"
        return tag
    page = re.sub(r"<link\b[^>]*>", inline, page)
    return re.sub(r'<link rel="preconnect"[^>]*>', "", page)


class Server(http.server.ThreadingHTTPServer):
    # socketserver queues five connections and refuses the sixth. Four windows
    # of frames open far more than that at once, and a refused frame is an
    # error page that never reports: a handful went missing on every run, each
    # one a page never fetched.
    request_queue_size = 256
    daemon_threads = True


class Site:
    """The house's pages as one kind of browser gets them, on a port of its own.

    kind "plain" serves them as rendered, "iphone" with OLD_IPHONE first in
    <head>, and "host" takes the reports. `raw` are pages served as they are:
    the frame pages, from the same origin as their frames, because Chrome
    holds back a cross-origin frame that is off the screen and most of them
    were never measured.
    """

    def __init__(self, kind, pages, collect=None, raw=None):
        self.kind, self.pages, self.collect = kind, pages, collect
        self.raw = raw if raw is not None else {}     # filled in after: keep the same dict
        self.heard, self.lock = [], threading.Condition()
        self.asked = {}         # path -> times fetched, to say why a frame was silent
        site = self

        class Handler(http.server.BaseHTTPRequestHandler):
            # Connections kept open, so a window's requests do not queue
            # behind one another six at a time; every answer says its length.
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                self.send_response(204)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Content-Length", "0")
                self.end_headers()
                if site.kind == "host" and self.path == "/report":
                    with site.lock:
                        try:
                            site.heard.append(json.loads(body.decode("utf-8")))
                        except ValueError:
                            site.heard.append({"unreadable": body[:200].decode("utf-8", "replace")})
                        site.lock.notify_all()

            def do_GET(self):
                with site.lock:
                    site.asked[self.path] = site.asked.get(self.path, 0) + 1
                body, ctype = site.answer(self.path.split("#")[0])
                if body is None:
                    self.send_response(404)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                # What the app sends, so the referrer is what a phone would see.
                self.send_header("Referrer-Policy", "same-origin")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

        self.server = Server(("127.0.0.1", 0), Handler)
        self.origin = "http://127.0.0.1:%d" % self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def answer(self, path):
        html = "text/html; charset=utf-8"
        if path.startswith("/static/"):
            local = os.path.join(ROOT, "static", path[len("/static/"):].split("?")[0])
            if os.path.isfile(local) and local.endswith((".js", ".css")):
                with open(local, "rb") as fh:
                    return fh.read(), ("text/javascript" if local.endswith(".js") else "text/css")
            return None, None
        if path.startswith("/start?"):
            return START.encode("utf-8"), html
        if path in self.raw:
            return self.raw[path].encode("utf-8"), html
        page = self.pages.get(path)
        if page is None or self.kind == "host":
            return None, None
        if self.kind == "iphone":
            page = page.replace("<head>", "<head>" + OLD_IPHONE, 1)
        extra = FORCED if path.startswith("/forced/") else ""
        probe = PROBE.replace("__COLLECT__", self.collect)
        return page.replace("</body>", extra + probe + "</body>", 1).encode("utf-8"), html

    def wait(self, enough, seconds):
        """Until enough(heard) is true or the time runs out; what was heard."""
        end = time.time() + seconds
        with self.lock:
            while not enough(self.heard) and time.time() < end:
                self.lock.wait(max(0.1, end - time.time()))
            return list(self.heard)

    def close(self):
        self.server.shutdown()
        self.server.server_close()


def open_window(browser, url, workdir, tag, app, size):
    """A headless Chrome window that is a touch phone: a tab, or an app window."""
    cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run",
           "--no-default-browser-check", "--disable-extensions",
           "--user-data-dir=" + os.path.join(workdir, "profile-" + tag),
           "--hide-scrollbars", "--window-size=%d,%d" % size,
           # A phone: a coarse pointer and no hover, as a touch screen reports.
           "--blink-settings=primaryPointerType=2,availablePointerTypes=2,"
           "primaryHoverType=1,availableHoverTypes=1",
           "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"]
    if sys.platform.startswith("linux"):
        cmd.insert(1, "--no-sandbox")
    cmd.append(("--app=" + url) if app else url)
    log = open(os.path.join(workdir, tag + ".log"), "w")
    return subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT), log


def close_window(proc, log):
    proc.terminate()
    try:
        proc.wait(10)
    except subprocess.TimeoutExpired:
        proc.kill()
    log.close()


def frame(src, width, name):
    return ('<iframe src="%s" name="%s" style="display:block;border:0;width:%dpx;height:700px">'
            '</iframe>' % (src, htmllib.escape(name), width))


def run():
    s = Suite("the way back in the home-screen app")
    oc, ec, owner, emp = clients()

    s.section("Drawn on every staff page, hidden until the app asks for it")
    page = oc.get("/today")
    today = page.get_data(as_text=True)
    tag = re.search(r'<a\b[^>]*\bid="app-back"[^>]*>', today)
    s.check("the owner's Today page draws the back control in the header",
            page.status_code == 200 and tag is not None
            and today.index('id="app-back"') < today.index('class="sidebar-toggle"'),
            page, detail="no #app-back before the menu button")
    s.check("drawn hidden, so a page whose script has not run never shows it",
            tag is not None and re.search(r"\shidden[\s>]", tag.group(0)) is not None,
            detail=tag.group(0) if tag else "")
    s.check("as a link to the page the app opens on, so it is never a dead control",
            tag is not None and 'href="/app"' in tag.group(0),
            detail=tag.group(0) if tag else "")
    s.check("with a name a screen reader can say",
            tag is not None and 'aria-label="Go back"' in tag.group(0))
    s.check("an employee's pages have it too", 'id="app-back"' in ec.get("/today").get_data(as_text=True))
    s.check("and the app's own front page", 'id="app-back"' in oc.get("/app").get_data(as_text=True))
    css = open(os.path.join(ROOT, "static", "style.css"), encoding="utf-8").read()
    s.check("the stylesheet shows it only on a page the app has marked as the app",
            re.search(r"(?m)^\.app-back\{\s*display:none;\s*\}", css)
            and re.search(r'html\.in-app\[data-back="history"\] \.app-back,\s*'
                          r'html\.in-app\[data-back="home"\] \.app-back\{[^}]*display:inline-flex', css),
            detail='want `.app-back{ display:none; }` and the shown rule under '
                   'html.in-app[data-back="history"|"home"]')
    # Decided at the foot, a phone could paint a long page first and the
    # header would jump as the control arrived and the crest shortened.
    head = today.split("</head>", 1)[0]
    s.check("whether it shows is decided in <head>, before the header is drawn",
            "display-mode: standalone" in head and "data-back" in head
            and "navigator.standalone" in head,
            detail="the script that decides is not in <head>")

    browser = find_browser()
    if not s.check("a browser to run it in was found", browser,
                   detail="install Chrome or Chromium, or set GUDANES_CHROME -- "
                          "nothing below was checked"):
        return s

    # Every page the journeys and the measuring need, rendered once.
    conn = db()
    saved = {r["id"]: (r["name"], r["language"]) for r in conn.execute(
        "SELECT id, name, language FROM users WHERE id IN (?, ?)", (owner["id"], emp["id"]))}
    # A two-figure count on the bell, as a real morning has.
    for uid in saved:
        conn.executemany(
            "INSERT INTO notifications (user_id, kind, title, created_at) VALUES (?,?,?,?)",
            [(uid, TAG, "%s %d" % (TAG, n), _harness.datetime_now()) for n in range(12)])
    conn.commit()
    pages, measured = {}, []
    try:
        pages["/app"] = offline(oc.get("/app").get_data(as_text=True))
        pages["/today"] = offline(today)
        pages["/pass?wall=1"] = offline(oc.get("/pass?wall=1").get_data(as_text=True))
        signin = _harness.m.app.test_client().get("/login")
        pages["/login"] = offline(signin.get_data(as_text=True))
        pages["/forced/today"] = pages["/today"]
        for role, client, who in (("owner", oc, owner), ("employee", ec, emp)):
            for long_name in (False, True):
                for lang in LANGS:
                    conn.execute("UPDATE users SET name = ?, language = ? WHERE id = ?",
                                 (LONG_NAME if long_name else saved[who["id"]][0], lang, who["id"]))
                    conn.commit()
                    r = client.get("/today")
                    if r.status_code != 200:
                        s.check("/today renders for the %s in %s" % (role, LANG_NAMES[lang]),
                                False, r)
                        continue
                    path = "/m/%d" % len(measured)
                    pages[path] = offline(r.get_data(as_text=True))
                    measured.append({"path": path, "role": role, "lang": lang, "long": long_name})
    finally:
        for uid, (name, lang) in saved.items():
            conn.execute("UPDATE users SET name = ?, language = ? WHERE id = ?", (name, lang, uid))
        conn.execute("DELETE FROM notifications WHERE kind = ?", (TAG,))
        conn.commit()
        conn.close()
    french = next((pages[m["path"]] for m in measured
                   if m["role"] == "owner" and m["lang"] == "fr" and not m["long"]), "")
    s.check("its name is in the reader's language", 'aria-label="Retour"' in french,
            detail="the French Today page's control is not labelled Retour")

    frames_html = {}
    host = Site("host", {})
    collect = host.origin + "/report"
    sites = {"plain": Site("plain", pages, collect, raw=frames_html),
             "iphone": Site("iphone", pages, collect)}
    workdir = tempfile.mkdtemp(prefix="gudanes_back_")
    # Every window to open: (tag, address, app window?, size, {report id: how many}).
    plan_of_windows, expected = [], {}
    try:
        # THE JOURNEYS, a window each. A plan is what the page does after it
        # has reported: go somewhere as a tap on a link would, or tap back.
        journeys = [
            ("tab-history", "plain", False, "/app", ["go:/today"]),
            ("app-history", "plain", True, "/app", ["go:/today", "tap"]),
            ("app-direct", "plain", True, "/today", ["tap"]),
            ("iphone-history", "iphone", False, "/app", ["go:/today", "tap"]),
            ("iphone-direct", "iphone", False, "/today", []),
            ("after-signin", "plain", True, "/login", ["go:/today"]),
        ]
        for jid, kind, app, start, plan in journeys:
            url = sites[kind].origin + "/start?" + urllib.parse.urlencode(
                {"state": json.dumps({"id": jid, "plan": plan}), "to": start})
            plan_of_windows.append((jid, url, app, (390, 844), {jid: len(plan) + 1}))

        # THE MEASURING: every page at every width, in a tab and in the app.
        # None of these frames moves, so they share a window -- one per kind,
        # person and name, fifteen frames or so each. All of them in one
        # window was too much for it: a third of the frames were never even
        # fetched before the time ran out.
        frames = []
        for app in (False, True):
            for role in ("owner", "employee"):
                for long_name in (False, True):
                    cells, ids = [], {}
                    for m in measured:
                        if m["role"] != role or m["long"] != long_name:
                            continue
                        for w in WIDTHS:
                            fid = "m%d" % len(frames)
                            frames.append(dict(m, app=app, width=w, id=fid))
                            cells.append(frame(sites["plain"].origin + m["path"], w,
                                               json.dumps({"id": fid})))
                            ids[fid] = 1
                    if role == "owner" and not long_name:
                        extra = (("wall", "/pass?wall=1") if app else ("forced", "/forced/today"))
                        frames.append({"id": extra[0], "app": app, "width": 390})
                        cells.append(frame(sites["plain"].origin + extra[1], 390,
                                           json.dumps({"id": extra[0]})))
                        ids[extra[0]] = 1
                    name = "measure-%s-%s%s" % ("app" if app else "tab", role,
                                                "-long" if long_name else "")
                    frames_html["/" + name] = WRAPPER % "\n".join(cells)
                    plan_of_windows.append((name, sites["plain"].origin + "/" + name, app,
                                            (1200, 900), ids))
        for *_ignored, ids in plan_of_windows:
            expected.update(ids)

        def count(heard, key):
            return sum(1 for h in heard if h.get("id") == key)

        # A few windows at a time, each batch closed once all of it has
        # reported, so no window waits on a machine busy with the others.
        heard = []
        for start in range(0, len(plan_of_windows), BATCH):
            batch = plan_of_windows[start:start + BATCH]
            want = {}
            for *_ignored, ids in batch:
                want.update(ids)
            opened = [open_window(browser, url, workdir, tag, app, size)
                      for tag, url, app, size, _ids in batch]
            try:
                heard = host.wait(lambda got: all(count(got, k) >= n for k, n in want.items()),
                                  WAIT)
            finally:
                for proc, log in opened:
                    close_window(proc, log)
    finally:
        for site in list(sites.values()) + [host]:
            site.close()
        logs = ""
        try:
            for fn in sorted(os.listdir(workdir)):
                if fn.endswith(".log"):
                    with open(os.path.join(workdir, fn), encoding="utf-8", errors="replace") as fh:
                        logs += " | ".join(fh.read().strip().splitlines()[-2:])
        except OSError:
            pass
        shutil.rmtree(workdir, ignore_errors=True)

    trips = {jid: sorted((h for h in heard if h.get("id") == jid), key=lambda h: h["step"])
             for jid, *_ in journeys}
    seen = {h["id"]: h for h in heard if h.get("id") in {f["id"] for f in frames}}
    kind_of = {f["id"]: f["app"] for f in frames}
    kind_of.update({jid: app for jid, _kind, app, *_ in journeys})

    def shown(h):
        return bool(h and (h.get("controls") or {}).get("back", {}).get("shown"))

    def where(h):
        if not h:
            return "no report"
        b = h.get("back") or {}
        return "%s: shown %s, way %r, label %r, history %s, index %s (%s, page %s)" % (
            h.get("path"), shown(h), b.get("way"), b.get("label"), h.get("histLen"),
            h.get("navIndex"), h.get("via"), h.get("doc"))

    s.section("The measuring")
    short = sorted(k for k, n in expected.items()
                   if sum(1 for h in heard if h.get("id") == k) < n)
    path_of = {f["id"]: f.get("path") for f in frames}
    garbled = [h["unreadable"] for h in heard if "unreadable" in h]
    s.check("every window and frame reported back (%d reports)" % len(heard), not short,
            detail=("nothing, or too little, from " + ", ".join(
                "%s (%s fetched %d times)" % (k, path_of.get(k), sites["plain"].asked.get(
                    path_of.get(k), 0)) if path_of.get(k) else k for k in short[:10])
                + "; %d reports unreadable" % len(garbled)
                + " -- the browser said: " + logs[-300:]) if short else "")
    told = sorted({"%s (%s)" % (h.get("id"), "app" if kind_of.get(h.get("id")) else "tab")
                   for h in heard if h.get("id") in kind_of
                   and not h["id"].startswith("iphone")
                   and h.get("told") != kind_of[h["id"]]})
    s.check("Chrome's app window really is standalone, and a tab really is not",
            heard and not told, detail="told the wrong thing: " + ", ".join(told[:8]))
    s.check("a tab page with the control forced on is reported as showing it",
            shown(seen.get("forced")), detail=where(seen.get("forced")))
    wrong = ["%s %s at %d: frame %spx, coarse pointer %s" % (
                "app" if f["app"] else "tab", f.get("role"), f["width"], d["vw"], d["coarse"])
             for f in frames for d in [seen.get(f["id"])]
             if d and (d["vw"] != f["width"] or not d["coarse"])]
    s.check("each frame is a touch screen at the width asked for", not wrong,
            detail="; ".join(wrong[:6]))

    s.section("In a browser tab: never, even with a page behind")
    j = trips["tab-history"]
    s.check("the journey ran: the front page, then Today",
            [h["path"] for h in j] == ["/app", "/today"], detail=" -> ".join(where(h) for h in j))
    s.check("on Today, with the front page behind it, the control is not shown",
            len(j) == 2 and not shown(j[1]) and not j[1]["inApp"] and j[1]["navIndex"] == 1,
            detail=where(j[1] if len(j) > 1 else None))
    tabs = [(f, seen[f["id"]]) for f in frames if not f["app"] and f["id"] in seen
            and "path" in f]
    bad = ["%s %s at %d" % (f["role"], f["lang"], f["width"]) for f, d in tabs if shown(d)]
    s.check("nor on any staff page, at any width, in any language (%d pages)" % len(tabs),
            tabs and not bad, detail=", ".join(bad[:8]))

    s.section("In the app, with a page of the app behind")
    j = trips["app-history"]
    s.check("the journey ran: the front page, Today, the back control, the front page",
            [h["path"] for h in j] == ["/app", "/today", "/app"],
            detail=" -> ".join(where(h) for h in j))
    if len(j) == 3:
        s.check("on the front page, with nothing behind it, there is no way back to offer",
                j[0]["inApp"] and not shown(j[0]), detail=where(j[0]))
        s.check("on Today it is shown, and goes back through history",
                shown(j[1]) and j[1]["back"]["way"] == "history"
                and j[1]["back"]["label"] == "Go back", detail=where(j[1]))
        s.check("tapping it went BACK to the front page -- not a new visit to it",
                j[2]["navIndex"] == 0 and j[2]["navCount"] == 2
                and j[2]["histLen"] == j[1]["histLen"], detail=where(j[2]))

    s.section("In the app, opened straight on a page (from a notification, say)")
    j = trips["app-direct"]
    s.check("the journey ran: Today, the back control, the front page",
            [h["path"] for h in j] == ["/today", "/app"], detail=" -> ".join(where(h) for h in j))
    if len(j) == 2:
        s.check("with nothing behind, it is shown as the way to the front page",
                shown(j[0]) and j[0]["back"]["way"] == "home" and j[0]["back"]["href"] == "/app"
                and j[0]["back"]["label"] == "Back to the home screen", detail=where(j[0]))
        s.check("and tapping it opens the front page", j[1]["navIndex"] == 1, detail=where(j[1]))

    s.section("On an older iPhone: navigator.standalone, no Navigation API")
    j = trips["iphone-history"]
    s.check("the journey ran: the front page, Today, the back control, the front page",
            [h["path"] for h in j] == ["/app", "/today", "/app"]
            and not any(h["hasNavApi"] for h in j), detail=" -> ".join(where(h) for h in j))
    if len(j) == 3:
        s.check("the page knows it is the app from navigator.standalone alone",
                j[1]["inApp"] and not j[1]["told"], detail=where(j[1]))
        s.check("the referrer is evidence enough of a page behind: it goes back",
                shown(j[1]) and j[1]["back"]["way"] == "history", detail=where(j[1]))
        s.check("and it went back rather than opening the front page again",
                j[2]["histLen"] == j[1]["histLen"], detail=where(j[2]))
    j = trips["iphone-direct"]
    s.check("opened straight on Today there, it is the way to the front page",
            len(j) == 1 and shown(j[0]) and j[0]["back"]["way"] == "home",
            detail=" -> ".join(where(h) for h in j))

    s.section("Signed in again after a session ran out")
    j = trips["after-signin"]
    s.check("with only the sign-in page behind, it goes to the front page, not back to sign in",
            len(j) == 2 and j[1]["path"] == "/today" and shown(j[1])
            and j[1]["back"]["way"] == "home" and j[1]["navIndex"] == 1,
            detail=" -> ".join(where(h) for h in j))

    s.section("On the wall, nobody taps")
    w = seen.get("wall")
    s.check("the pass on the wall (?wall=1) in the app shows no back control: "
            "the header goes, and the control with it",
            w is not None and w.get("inApp") and w.get("topbar") == "none" and not shown(w),
            detail=where(w))

    tab_of = {(f["path"], f["width"]): seen[f["id"]] for f in frames
              if not f["app"] and f["id"] in seen and "path" in f}
    apps = [(f, seen[f["id"]]) for f in frames if f["app"] and f["id"] in seen and "path" in f]

    def label(f):
        return LANG_NAMES[f["lang"]] + (", long name" if f["long"] else "")

    def appears(f, d):
        if not shown(d):
            return "not shown"

    def target(f, d):
        b = d["controls"]["back"]
        if b["w"] < 43.5 or b["h"] < 43.5:
            return "%.0fx%.0f" % (b["w"], b["h"])

    def on_screen(f, d):
        b = d["controls"]["back"]
        if b["l"] < -0.5 or b["r"] > d["vw"] + 0.5:
            return "from %.0f to %.0f in %d" % (b["l"], b["r"], d["vw"])

    def sits_on_nothing(f, d):
        b = d["controls"]["back"]
        others = [(k, c) for k, c in d["controls"].items() if k != "back" and c["shown"]]
        others += [("the brand", d["brand"])] if d.get("brand", {}).get("shown") else []
        others += [("the name", d["name"])] if d.get("name", {}).get("shown") else []
        hits = [k for k, c in others if overlap(b, c)]
        if hits:
            return "on " + ", ".join(hits)

    def no_overlap(f, d):
        on = [(k, c) for k, c in d["controls"].items() if c["shown"]]
        hits = ["%s and %s" % (a, b) for n, (a, ca) in enumerate(on)
                for b, cb in on[n + 1:] if overlap(ca, cb)]
        if hits:
            return ", ".join(hits)

    def page_width(f, d):
        if d["docW"] > d["vw"]:
            return "%dpx wide in %dpx" % (d["docW"], d["vw"])

    def nothing_lost(f, d):
        t = tab_of.get((f["path"], f["width"]))
        if not t:
            return "no tab frame to compare with"
        gone = [k for k, c in t["controls"].items() if c["shown"]
                and not d["controls"].get(k, {}).get("shown")]
        nm = d.get("name") or {}
        if nm.get("w", 0) < min(nm.get("natural", 0), NAME_AT_LEAST) - 0.5:
            gone.append("the name (%.0fpx showing)" % nm.get("w", 0))
        if gone:
            return "lost " + ", ".join(gone)

    def no_new_row(f, d):
        t = tab_of.get((f["path"], f["width"]))
        if not t:
            return "no tab frame to compare with"
        before, after = rows(t["controls"]), rows(d["controls"])
        if after > before:
            return "%d rows, %d in a tab" % (after, before)

    checks = [
        ("the control is shown", appears),
        ("it is at least 44x44", target),
        ("it is wholly on the screen", on_screen),
        ("it sits on no control, the brand or the name", sits_on_nothing),
        ("no control sits on another", no_overlap),
        ("the page is no wider than the screen", page_width),
        ("everything shown in a tab is still shown, the name included", nothing_lost),
        ("the header takes no more rows than in a tab", no_new_row),
    ]
    for role in ("owner", "employee"):
        for w in WIDTHS:
            group = [(f, d) for f, d in apps if f["role"] == role and f["width"] == w]
            s.section("The %s's header in the app at %dpx (English, French, Spanish; "
                      "their own name and a long one)" % (role, w))
            if not group:
                s.check("measured at all", False, detail="no frame reported")
                continue
            for name, test in checks:
                bad = []
                for f, d in group:
                    why = test(f, d) if (test is appears or shown(d)) else "not shown"
                    if why:
                        bad.append("%s: %s" % (label(f), why))
                s.check(name, not bad, detail="; ".join(bad))
    return s


if __name__ == "__main__":
    print(run().report())
