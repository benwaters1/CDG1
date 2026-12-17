# -*- coding: utf-8 -*-
"""The camera in the page: photograph after photograph.

The owner, 11 December 2026: "I want to be able to take photo after photo
after photo." The phone's own camera closes after every photograph, and a
page cannot open it again without a tap, so a pile of receipts was tap,
shoot, Use Photo, back, tap -- for every one. On a phone whose browser lets
a page use the camera, the big button now opens the camera IN THE PAGE: the
view stays open, and every tap of the shutter is a receipt. WHAT IS WORTH
TESTING, and why:

  EVERY TAP IS A RECEIPT, AND THE CAMERA STAYS OPEN. Three taps, three
  photographs sent, the view still there for the fourth -- and the phone's
  own camera never opened on the way.

  WHAT IS SENT IS THE CAMERA'S WHOLE FRAME, MEASURED. The house is told it
  came from the camera in the page and how big the frame was, because the
  page gets frames of a moving picture rather than the camera app's
  photograph, and if those read worse on her phone, that is the first thing
  to look at.

  A DOUBTFUL ONE STOPS THE SHUTTER. Blurred, it is shown on a card while
  that receipt is still under the phone, and nothing more can be taken until
  she says: "Take it again" throws it away, "It is fine, send it" sends it
  and the house keeps that she was warned. A shutter that kept going would
  leave her to find a blurred one later in a pile of fifty.

  ONE THE HOUSE COULD NOT READ IS SHOWN IN THE VIEW, and the next
  photograph replaces it -- without closing the camera.

  DONE LETS THE CAMERA GO. A view closed with the camera still running keeps
  the phone's camera light on and its battery draining.

  A CAMERA REFUSED IS NOT A DEAD END. Not allowed, it says so, the phone's
  own camera is one tap away, and the big button goes straight to it for the
  rest of the visit instead of asking again at every tap.

  ON A COMPUTER NOTHING CHANGES: the button chooses files.

  ONE LONG RECEIPT, A PIECE AT A TIME (12 Dec 2026). "Long receipt?" takes
  it in parts from the top; nothing goes until Finished, and then the parts
  go TOGETHER, as one receipt -- a piece sent alone would be a receipt with
  no total. Undo drops the last part, the shutter stops at the most one
  receipt can be, Done sends what was taken rather than losing it, and a
  blurred part is said at once without stopping the rest. Photographs
  already taken can be chosen as one long receipt the same way.

These run in a real browser, at real speed, against a stand-in camera that
films a drawn receipt (Chrome's own, fed a picture): the browser's fast clock
does not run a camera at all. A browser is needed; this suite fails rather
than skips without one (set GUDANES_CHROME).

NOTHING HERE READS A RECEIPT, OR REACHES ANYTHING OUTSIDE: the page's network
is stood in (STAND_IN), and the browser can resolve nothing but itself.
"""
import functools
import http.server
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading

from PIL import Image

from _harness import Suite, clients, db
import _harness
from test_staff_header_on_a_phone import find_browser
from test_receipts_from_a_phone import make_link, photo, send
from test_receipt_photo_check import STAND_IN, drawn

m = _harness.m
TAG = "zzlivecamera"


# --- a stand-in camera, filming one picture ----------------------------------------------

def y4m(jpeg_bytes, path, frames=2):
    """The picture as a raw video file, which Chrome's stand-in camera plays
    on a loop as if it were filming it -- in grey, and in the 16-235 range
    the browser reads such a file in. Written 0-255, the browser stretched
    it: the paper's grain was cut off at white, and a receipt blurred past
    reading measured sharp (65 against a line of 36). Written this way the
    frame comes back as the picture was. A receipt is black on white; grey
    loses nothing that is measured."""
    img = Image.open(io.BytesIO(jpeg_bytes)).convert("L")
    w, h = img.size
    img = img.crop((0, 0, w - w % 2, h - h % 2))
    w, h = img.size
    y = img.point(lambda v: 16 + round(v * 219 / 255))
    cb = cr = Image.new("L", (w // 2, h // 2), 128)
    with open(path, "wb") as fh:
        fh.write(f"YUV4MPEG2 W{w} H{h} F10:1 Ip A1:1 C420jpeg\n".encode())
        for _ in range(frames):
            fh.write(b"FRAME\n")
            fh.write(y.tobytes())
            fh.write(cb.tobytes())
            fh.write(cr.tobytes())
    return w, h


class _Pages(http.server.SimpleHTTPRequestHandler):
    """The page and its pictures, from the work folder; what the probe found
    comes back as a POST."""

    def log_message(self, *_a):
        pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        self.server.result = self.rfile.read(n).decode("utf-8", "replace")
        self.send_response(204)
        self.end_headers()
        self.server.got.set()


def in_chrome(browser, workdir, page_html, camera=None, phone=True, timeout=120):
    """The page in a real browser at real speed, with a stand-in camera
    filming `camera` (a .y4m) when given. What the probe posted back, or
    None, and the end of what the browser said."""
    with open(os.path.join(workdir, "page.html"), "w", encoding="utf-8") as fh:
        fh.write(page_html)
    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(_Pages, directory=workdir))
    server.got, server.result = threading.Event(), None
    threading.Thread(target=server.serve_forever, daemon=True).start()
    profile = tempfile.mkdtemp(prefix="profile-", dir=workdir)
    cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run",
           "--no-default-browser-check", "--disable-extensions",
           "--user-data-dir=" + profile,
           "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
           "--autoplay-policy=no-user-gesture-required",
           "--use-fake-ui-for-media-stream"]
    if camera:
        cmd += ["--use-fake-device-for-media-stream", "--use-file-for-fake-video-capture=" + camera]
    if phone:
        cmd.append("--blink-settings=primaryPointerType=2,availablePointerTypes=2,"
                   "primaryHoverType=1,availableHoverTypes=1")
    if sys.platform.startswith("linux"):
        cmd.insert(1, "--no-sandbox")
    cmd.append(f"http://127.0.0.1:{server.server_address[1]}/page.html")
    said = os.path.join(profile, "said.txt")
    with open(said, "w", encoding="utf-8") as err:
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=err)
        try:
            server.got.wait(timeout)
        finally:
            # The whole browser, helpers and all: only the one started here.
            if sys.platform == "win32":
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                               capture_output=True)
            else:
                proc.kill()
            proc.wait(timeout=30)
            server.shutdown()
            server.server_close()
    with open(said, encoding="utf-8", errors="replace") as fh:
        tail = fh.read()[-400:]
    return (json.loads(server.result) if server.result else None), tail


# What the page shows, read the same way after every step.
SEEN = """<script>
window.__camClicks = 0; window.__pickClicks = 0; window.__streams = [];
(function () {
  function $(id) { return document.getElementById(id); }
  function shown(id) {
    var e = $(id);
    return !!e && !e.hidden && getComputedStyle(e).display !== "none";
  }
  window.__wait = function (ms) { return new Promise(function (r) { setTimeout(r, ms); }); };
  window.__until = async function (fn, ms) {
    var t = Date.now();
    while (Date.now() - t < (ms || 8000)) { if (fn()) return true; await window.__wait(50); }
    return false;
  };
  window.__shown = shown;
  window.__seen = function () {
    return {
      live: shown("live"), shutter: !$("live-shutter").disabled,
      count: $("live-count").textContent, hintShown: shown("live-hint"),
      doubt: shown("live-doubt"), doubtHead: $("live-doubt-head").textContent,
      doubtImg: ($("live-doubt-img").getAttribute("src") || "").slice(0, 5),
      held: $("checked-words").textContent,
      strip: shown("live-retake"), stripWords: $("live-retake-words").textContent,
      stripImg: $("live-retake-img").getAttribute("src") || "",
      last: shown("live-last"), failed: shown("live-failed"),
      failedWords: $("live-failed-words").textContent, retry: shown("live-retry"),
      light: shown("live-light"),
      posts: window.__posts.map(function (p) { return { check: p.check, replaces: p.replaces }; }),
      camClicks: window.__camClicks, pickClicks: window.__pickClicks,
      words: $("shoot-words").textContent, native: shown("native-words"),
      got: $("got").classList.contains("on"), gotSub: $("got-sub").textContent,
      streams: window.__streams.length,
      ended: window.__streams.every(function (s) {
        return s.getVideoTracks().every(function (t) { return t.readyState === "ended"; });
      })
    };
  };
  document.addEventListener("DOMContentLoaded", function () {
    $("cam").addEventListener("click", function () { window.__camClicks += 1; });
    $("pick").addEventListener("click", function () { window.__pickClicks += 1; });
  });
  // An upload that takes its time, when asked: the network stood in answers
  // at once, and some things are only true while one is on its way.
  var answered = window.fetch; window.__slow = 0;
  window.fetch = function (url, opts) {
    var p = answered(url, opts), slow = window.__slow;
    if (!slow || !opts || opts.method !== "POST") return p;
    return p.then(function (r) { return window.__wait(slow).then(function () { return r; }); });
  };
  // Every camera the page is given, kept, to see that each is let go.
  if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
    var real = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
    navigator.mediaDevices.getUserMedia = function (c) {
      return real(c).then(function (s) { window.__streams.push(s); return s; });
    };
  }
})();
</script>"""

REFUSED = """<script>
navigator.mediaDevices.getUserMedia = function () {
  return Promise.reject(new DOMException("Permission denied", "NotAllowedError"));
};
</script>"""


def probe(body):
    return """<script>
(async function () {
  var $ = function (id) { return document.getElementById(id); }, out = { steps: {} };
  var seen = window.__seen, until = window.__until, wait = window.__wait, shown = window.__shown;
  async function shoot() {
    var before = window.__posts.length, doubts = $("live-doubt").hidden;
    $("live-shutter").click();
    await until(function () {
      return (window.__posts.length > before && !$("live-shutter").disabled) || !$("live-doubt").hidden;
    }, 10000);
    await wait(150);
  }
  try {
    await wait(300);
""" + body + """
  } catch (e) { out.crash = String(e && e.stack || e); }
  out.errors = window.__errors;
  var x = new XMLHttpRequest(); x.open("POST", "/result"); x.send(JSON.stringify(out));
})();
</script>"""


SHARP_STEPS = """
    out.steps.start = seen();
    $("shoot").click();
    await until(function () { return !$("live-shutter").disabled; }, 15000);
    out.steps.open = seen();
    await shoot(); await shoot(); await shoot();
    out.steps.three = seen();
    window.__recent = { items: [
      { id: 701, state: "retake", words: "Could not read this one.", taken: "09:12", thumb: "t701.jpg" }
    ] };
    document.dispatchEvent(new Event("visibilitychange"));
    await until(function () { return shown("live-retake"); }, 8000);
    out.steps.houseSays = seen();
    $("live-retake-go").click();
    out.steps.armed = seen();
    window.__slow = 1500;
    await shoot();
    out.steps.retakeGoing = seen();
    window.__slow = 0;
    await wait(2000);
    out.steps.retaken = seen();
    $("live-done").click();
    await wait(300);
    out.steps.done = seen();
    out.wholes = window.__bodies.map(function (b) { return b.whole; });
"""

BLURRED_STEPS = """
    $("shoot").click();
    await until(function () { return !$("live-shutter").disabled; }, 15000);
    await shoot();
    out.steps.doubted = seen();
    $("live-shutter").click(); await wait(800);
    out.steps.pressedAnyway = seen();
    $("live-doubt-again").click();
    out.steps.again = seen();
    await shoot();
    out.steps.doubtedAgain = seen();
    $("live-doubt-send").click();
    await until(function () { return window.__posts.length > 0; }, 5000);
    await wait(200);
    out.steps.sent = seen();
    $("live-done").click();
    await wait(300);
    out.steps.done = seen();
"""

REFUSED_STEPS = """
    out.steps.start = seen();
    $("shoot").click();
    await until(function () { return shown("live-failed"); }, 8000);
    out.steps.refused = seen();
    $("live-failed-close").click();
    await wait(200);
    out.steps.closed = seen();
    $("shoot").click();
    await wait(300);
    out.steps.nextTap = seen();
"""

COMPUTER_STEPS = """
    out.steps.start = seen();
    $("shoot").click();
    await wait(400);
    out.steps.tapped = seen();
"""

# What goes, and as what: a long receipt's parts, or one photograph.
PARTS_SEEN = """<script>
window.__sent = [];
(function () {
  var inner = window.fetch;
  window.fetch = function (url, opts) {
    if (opts && opts.method === "POST") {
      var fd = opts.body;
      window.__sent.push({ parts: fd.getAll("part").length, photo: !!fd.get("photo") });
    }
    return inner(url, opts);
  };
})();
</script>"""

# The parts, read the same way after every step.
LONG_LOOK = """
    var count = function () { return $("live-part-count").textContent; };
    function look() {
      return { long: shown("live-long"), undo: shown("live-part-undo"),
               finish: shown("live-part-done"), finishWords: $("live-part-done").textContent,
               count: count(), countShown: shown("live-part-count"),
               hint: $("live-hint").textContent, hintShown: shown("live-hint"),
               warn: $("live-hint").classList.contains("warn"),
               shutter: !$("live-shutter").disabled, live: shown("live"), last: shown("live-last"),
               doubt: shown("live-doubt"), sent: JSON.parse(JSON.stringify(window.__sent)),
               batch: shown("batch") ? $("batch").textContent : "",
               streams: window.__streams.length,
               ended: window.__streams.every(function (s) {
                 return s.getVideoTracks().every(function (t) { return t.readyState === "ended"; });
               }) };
    }
    async function part() {
      var before = count();
      $("live-shutter").click();
      // The count moves and the shutter comes back in the same moment -- except
      // at the most one receipt can be, where it stays stopped.
      await until(function () { return count() !== before; }, 10000);
      await wait(150);
    }
    async function sentMore(before) {
      await until(function () { return window.__sent.length > before; }, 10000);
      await wait(200);
    }
    $("shoot").click();
    await until(function () { return !$("live-shutter").disabled; }, 15000);
"""

LONG_STEPS = LONG_LOOK + """
    out.steps.open = look();
    $("live-long").click();
    out.steps.started = look();
    await part(); await part(); await part();
    out.steps.three = look();
    $("live-part-undo").click();
    out.steps.undone = look();
    await part();
    $("live-part-done").click();
    await sentMore(0);
    out.steps.finished = look();
    $("live-shutter").click();
    await sentMore(1);
    out.steps.ordinary = look();
    $("live-long").click(); await part();
    $("live-part-done").click();
    await sentMore(2);
    out.steps.onePart = look();
    $("live-long").click();
    $("live-part-done").click();
    await wait(600);
    out.steps.cancelled = look();
    $("live-long").click();
    for (var i = 0; i < 6; i += 1) await part();
    out.steps.full = look();
    $("live-done").click();
    await sentMore(3);
    out.steps.closed = look();
    function load(name) {
      return new Promise(function (ok) {
        var x = new XMLHttpRequest(); x.open("GET", name); x.responseType = "blob";
        x.onload = function () { ok(new File([x.response], name, { type: "image/jpeg" })); };
        x.send();
      });
    }
    function choose(files) {
      var input = $("pick-parts"), dt = new DataTransfer();
      files.forEach(function (f) { dt.items.add(f); });
      input.files = dt.files;
      input.dispatchEvent(new Event("change", { bubbles: true }));
    }
    var files = await Promise.all(["p1.jpg", "p2.jpg", "p3.jpg"].map(load));
    choose(files);
    await sentMore(4);
    out.steps.chosen = look();
    choose([0, 1, 2, 0, 1, 2, 0].map(function (n) { return files[n]; }));
    await wait(800);
    out.steps.tooMany = look();
    out.wholes = window.__bodies.map(function (b) { return b.whole; });
"""

# One photograph chosen from the phone's photos: what went, beside what was chosen.
PICK_WHOLE_STEPS = """
    var file = await new Promise(function (ok) {
      var x = new XMLHttpRequest(); x.open("GET", "whole.jpg"); x.responseType = "blob";
      x.onload = function () { ok(new File([x.response], "whole.jpg", { type: "image/jpeg" })); };
      x.send();
    });
    var input = $("pick"), dt = new DataTransfer();
    dt.items.add(file); input.files = dt.files;
    input.dispatchEvent(new Event("change", { bubbles: true }));
    await until(function () { return window.__bodies.length > 0; }, 15000);
    await wait(300);
    var b = window.__bodies[0] || {};
    var sent = b.photo ? new Uint8Array(await b.photo.arrayBuffer()) : new Uint8Array(0);
    var chosen = new Uint8Array(await file.arrayBuffer());
    var same = sent.length === chosen.length && sent.every(function (v, i) { return v === chosen[i]; });
    out.pick = { whole: b.whole || null, same: same, sent: sent.length, chosen: chosen.length,
                 bodies: window.__bodies.length };
"""

LONG_BLURRED_STEPS = LONG_LOOK + """
    $("live-long").click();
    await part();
    out.steps.blurred = look();
    $("live-part-undo").click();
    out.steps.undone = look();
"""


def cleanup():
    conn = db()
    conn.execute("DELETE FROM receipt_snaps WHERE link_id IN (SELECT id FROM receipt_links "
                 "WHERE label LIKE ?)", (TAG + "%",))
    conn.execute("DELETE FROM receipt_links WHERE label LIKE ?", (TAG + "%",))
    conn.commit()
    conn.close()


def snap(snap_id):
    conn = db()
    row = conn.execute("SELECT * FROM receipt_snaps WHERE id = ?", (snap_id,)).fetchone()
    conn.close()
    return row


def run():
    s = Suite("The camera in the page: photograph after photograph")
    cleanup()
    workdir = tempfile.mkdtemp(prefix="gudanes-livecam-")
    try:
        _run(s, workdir)
    finally:
        cleanup()
        shutil.rmtree(workdir, ignore_errors=True)
    return s


def _run(s, workdir):
    oc, _ec, _owner, _emp = clients()
    anon = m.app.test_client()
    _r, token = make_link(oc, TAG + " Mum's iPhone")

    # ------------------------------------------------------------------
    s.section("What the house keeps of a photograph from the camera in the page")
    sid = send(anon, token, photo(), check=json.dumps(
        {"sharp": 140, "even": 66, "light": 220, "verdict": None, "live": True,
         "width": 3024, "height": 4032})).get_json()["id"]
    kept = json.loads(snap(sid)["phone_check"] or "null")
    s.check("that it came from the camera in the page, and the size of the frame",
            kept == {"sharp": 140, "even": 66, "light": 220, "live": True,
                     "width": 3024, "height": 4032}, detail=str(kept))
    odd = send(anon, token, photo(), check=json.dumps(
        {"live": "yes", "width": 3024.5, "height": True})).get_json()["id"]
    s.check("and nothing of it that is not what it says it is",
            snap(odd)["phone_check"] is None, detail=str(snap(odd)["phone_check"]))
    page = oc.get(f"/admin/receipts/{sid}").get_data(as_text=True)
    s.check("the owner's page says it was taken with the camera in the page, and how big",
            "Taken with the camera in the page, 3024 × 4032 pixels." in page)
    words = m.receipt_phone_check_words
    s.check("with the phone's doubt first when it had one",
            words({"phone_check": json.dumps({"verdict": "blurred", "sent_anyway": True,
                                              "live": True})})
            == "The phone thought it looked blurred, and it was sent anyway. "
               "Taken with the camera in the page.")

    # ------------------------------------------------------------------
    s.section("On a phone, in a browser, with a stand-in camera")
    browser = find_browser()
    if not s.check("a browser to run it in was found", browser,
                   detail="install Chrome or Chromium, or set GUDANES_CHROME -- this suite "
                          "runs the page and cannot without one"):
        return
    page = anon.get(f"/r/{token}").get_data(as_text=True)
    images = drawn()
    sharp_cam = os.path.join(workdir, "sharp.y4m")
    width, height = y4m(images["sharp"][0], sharp_cam)
    blurred_cam = os.path.join(workdir, "blurred.y4m")
    y4m(images["blurred"][0], blurred_cam)
    Image.new("RGB", (240, 320), (250, 250, 250)).save(os.path.join(workdir, "t701.jpg"))

    def flow(steps, extra=""):
        return page.replace("<head>", "<head>" + STAND_IN + extra + SEEN, 1).replace(
            "</body>", probe(steps) + "</body>", 1)

    got, said = in_chrome(browser, workdir, flow(SHARP_STEPS), camera=sharp_cam)
    if not s.check("the page ran from start to finish without an error",
                   got and not got.get("crash") and not got.get("errors"),
                   detail=str(got and (got.get("crash") or got.get("errors"))) or said):
        return
    st = got["steps"]
    a = st["start"]
    s.check("the big button says photographs, one after another, and the phone's own "
            "camera is still offered",
            a["words"] == "Take photos of receipts" and a["native"] and not a["live"],
            detail=json.dumps(a)[:300])
    o = st["open"]
    s.check("one tap opens the camera in the page, not the phone's own",
            o["live"] and o["shutter"] and o["camClicks"] == 0 and o["streams"] == 1
            and not o["failed"], detail=json.dumps(o)[:300])
    s.check("with no light button where the camera has no light", not o["light"])
    t = st["three"]
    s.check("three taps, three photographs sent, and the camera still open for the next",
            len(t["posts"]) == 3 and t["live"] and t["shutter"] and t["streams"] == 1,
            detail=json.dumps(t)[:400])
    checks = [p["check"] or {} for p in t["posts"]]
    s.check("each is the camera's whole frame, said to be from the camera in the page",
            all(c.get("live") is True and c.get("width") == width and c.get("height") == height
                for c in checks), detail=json.dumps(checks))
    s.check("and each was measured, and passed", all(
        isinstance(c.get("sharp"), int) and c.get("verdict") is None for c in checks),
        detail=json.dumps(checks))
    s.check("every frame from the camera in the page goes whole, so its copy counts",
            got.get("wholes") and all(w == "1" for w in got["wholes"]),
            detail=json.dumps(got.get("wholes")))
    s.check("the top says how many, and the last one is shown in the corner",
            t["count"] == "3 photos" and t["last"] and not t["hintShown"],
            detail=f"{t['count']!r} {t['last']} {t['hintShown']}")
    h = st["houseSays"]
    s.check("one the house could not read is shown in the view, with its picture and when",
            h["strip"] and h["stripImg"] == "t701.jpg"
            and h["stripWords"] == "Could not read this one, taken at 09:12." and h["live"],
            detail=json.dumps(h)[:300])
    s.check("'Take it again now' says the next photograph replaces it",
            st["armed"]["stripWords"].startswith("Take that one again now"),
            detail=st["armed"]["stripWords"])
    rg = st["retakeGoing"]
    s.check("while it is on its way, the house's word on the old one is not shown again",
            len(rg["posts"]) == 4 and not rg["strip"] and rg["shutter"],
            detail=f"strip={rg['strip']} posts={len(rg['posts'])} shutter={rg['shutter']}")
    rt = st["retaken"]
    s.check("and the next photograph goes in its place, without closing the camera",
            len(rt["posts"]) == 4 and rt["posts"][3]["replaces"] == "701" and rt["live"]
            and not rt["strip"], detail=json.dumps(rt["posts"][-1:]) + f" strip={rt['strip']}")
    d = st["done"]
    s.check("Done closes it and lets the camera go",
            not d["live"] and d["streams"] >= 1 and d["ended"], detail=json.dumps(d)[:300])
    s.check("and says how many went", d["got"] and d["gotSub"].startswith("4 sent"),
            detail=f"{d['got']} {d['gotSub']!r}")

    got, said = in_chrome(browser, workdir, flow(BLURRED_STEPS), camera=blurred_cam)
    if not s.check("a blurred camera: the page ran without an error",
                   got and not got.get("crash") and not got.get("errors"),
                   detail=str(got and (got.get("crash") or got.get("errors"))) or said):
        return
    st = got["steps"]
    b = st["doubted"]
    s.check("a blurred one is shown on a card over the view, and nothing has gone",
            b["doubt"] and b["doubtHead"] == "That one looks blurred" and b["doubtImg"] == "blob:"
            and b["posts"] == [] and b["live"], detail=json.dumps(b)[:300])
    s.check("and the shutter stops until she says", not b["shutter"]
            and st["pressedAnyway"]["posts"] == [] and st["pressedAnyway"]["doubt"])
    g = st["again"]
    s.check("'Take it again' takes the card away and the shutter back",
            not g["doubt"] and g["shutter"], detail=json.dumps(g)[:200])
    da = st["doubtedAgain"]
    s.check("taken again, still blurred: the first is thrown away, not kept beside it",
            da["doubt"] and "like this" not in da["held"] and da["posts"] == [],
            detail=f"{da['held']!r} {da['posts']}")
    sent = st["sent"]
    sent_check = (sent["posts"] or [{}])[0].get("check") or {}
    s.check("'It is fine, send it' sends it, said to be doubted and sent anyway",
            len(sent["posts"]) == 1 and sent_check.get("verdict") == "blurred"
            and sent_check.get("sent_anyway") is True and sent_check.get("live") is True
            and not sent["doubt"] and sent["shutter"] and sent["count"] == "1 photo",
            detail=json.dumps(sent)[:300])
    s.check("and Done lets that camera go too", not st["done"]["live"] and st["done"]["ended"])

    got, said = in_chrome(browser, workdir, flow(REFUSED_STEPS, REFUSED))
    if not s.check("a camera not allowed: the page ran without an error",
                   got and not got.get("crash") and not got.get("errors"),
                   detail=str(got and (got.get("crash") or got.get("errors"))) or said):
        return
    st = got["steps"]
    f = st["refused"]
    s.check("not allowed, it says so, with the phone's own camera one tap away",
            f["live"] and f["failed"] and "not allowed" in f["failedWords"]
            and not f["retry"] and not f["shutter"], detail=json.dumps(f)[:300])
    s.check("Close goes back to the page", not st["closed"]["live"])
    n = st["nextTap"]
    s.check("and the next tap goes straight to the phone's own camera, not asking again",
            not n["live"] and n["camClicks"] == 1 and n["words"] == "Take a photo of a receipt"
            and not n["native"], detail=json.dumps(n)[:300])

    got, said = in_chrome(browser, workdir, flow(COMPUTER_STEPS), phone=False)
    if not s.check("on a computer: the page ran without an error",
                   got and not got.get("crash") and not got.get("errors"),
                   detail=str(got and (got.get("crash") or got.get("errors"))) or said):
        return
    c = got["steps"]["tapped"]
    s.check("on a computer the button chooses files, as before, and no camera opens",
            not c["live"] and c["pickClicks"] == 1 and c["streams"] == 0
            and got["steps"]["start"]["words"] == "Drop receipts here, or click to choose"
            and not got["steps"]["start"]["native"], detail=json.dumps(c)[:300])

    # ------------------------------------------------------------------
    s.section("One long receipt, a piece at a time, in the camera")
    for n, size in ((1, (700, 1000)), (2, (700, 900)), (3, (700, 500))):
        Image.new("RGB", size, (250, 250, 250)).save(os.path.join(workdir, f"p{n}.jpg"))
    got, said = in_chrome(browser, workdir, flow(LONG_STEPS, PARTS_SEEN), camera=sharp_cam)
    if not s.check("a long receipt: the page ran from start to finish without an error",
                   got and not got.get("crash") and not got.get("errors"),
                   detail=str(got and (got.get("crash") or got.get("errors"))) or said):
        return
    st = got["steps"]
    o, b = st["open"], st["started"]
    s.check("the camera offers 'Long receipt?', and nothing else of it until asked",
            o["long"] and not o["undo"] and not o["finish"] and not o["countShown"],
            detail=json.dumps(o)[:300])
    s.check("asked, it says to start at the top, with Cancel and no Undo yet",
            not b["long"] and b["finish"] and b["finishWords"] == "Cancel" and not b["undo"]
            and b["hintShown"] and b["hint"].startswith("Start at the top") and b["shutter"],
            detail=json.dumps(b)[:300])
    t = st["three"]
    s.check("three taps are three parts, and nothing has gone yet",
            t["count"] == "3 parts" and t["undo"] and t["finishWords"] == "Finished"
            and t["sent"] == [] and t["last"] and t["live"], detail=json.dumps(t)[:300])
    s.check("Undo drops the last part", st["undone"]["count"] == "2 parts"
            and st["undone"]["sent"] == [], detail=json.dumps(st["undone"])[:200])
    f = st["finished"]
    s.check("Finished sends the parts together, as one receipt",
            f["sent"] == [{"parts": 3, "photo": False}], detail=json.dumps(f["sent"]))
    s.check("and the camera goes back to one receipt a tap, still open",
            f["long"] and not f["countShown"] and not f["finish"] and f["live"] and f["shutter"],
            detail=json.dumps(f)[:300])
    s.check("the next tap is an ordinary photograph, as before",
            st["ordinary"]["sent"][-1] == {"parts": 0, "photo": True},
            detail=json.dumps(st["ordinary"]["sent"]))
    s.check("a long receipt of one part goes as an ordinary photograph",
            st["onePart"]["sent"][-1] == {"parts": 0, "photo": True}
            and len(st["onePart"]["sent"]) == 3, detail=json.dumps(st["onePart"]["sent"]))
    s.check("Cancel with no parts sends nothing", len(st["cancelled"]["sent"]) == 3
            and st["cancelled"]["long"], detail=json.dumps(st["cancelled"])[:300])
    u = st["full"]
    s.check(f"at {m.RECEIPT_PARTS_MAX} parts the shutter stops, and says to finish",
            u["count"] == f"{m.RECEIPT_PARTS_MAX} parts" and not u["shutter"]
            and "most for one receipt" in u["hint"], detail=json.dumps(u)[:300])
    c = st["closed"]
    s.check("Done with a long receipt half taken sends what was taken, and lets the camera go",
            c["sent"][-1] == {"parts": m.RECEIPT_PARTS_MAX, "photo": False} and not c["live"]
            and c["ended"], detail=json.dumps(c)[:300])
    s.check("photographs already taken, chosen as one long receipt, go together",
            st["chosen"]["sent"][-1] == {"parts": 3, "photo": False}
            and len(st["chosen"]["sent"]) == 5, detail=json.dumps(st["chosen"]["sent"]))
    s.check(f"more than {m.RECEIPT_PARTS_MAX} chosen is said at once, and nothing goes",
            len(st["tooMany"]["sent"]) == 5
            and f"at most {m.RECEIPT_PARTS_MAX}" in st["tooMany"]["batch"],
            detail=json.dumps(st["tooMany"])[:300])
    s.check("a long receipt's parts go whole, from the camera and from the phone's photos alike",
            got.get("wholes") == ["1"] * 5, detail=json.dumps(got.get("wholes")))

    s.section("Chosen from the phone's photos, sent whole")
    with open(os.path.join(workdir, "whole.jpg"), "wb") as fh:
        fh.write(images["sharp"][0])
    got, said = in_chrome(browser, workdir, flow(PICK_WHOLE_STEPS))
    p = (got or {}).get("pick") or {}
    s.check("a photograph chosen from the phone's photos goes exactly as it was, byte for byte, "
            "and says so", p.get("whole") == "1" and p.get("same") and p.get("bodies") == 1,
            detail=json.dumps(got)[:300] if got else said)
    biggest = f"var WHOLE_MAX = {m.RECEIPT_MAX_BYTES};"
    s.check("the page is told the biggest photograph the house takes whole",
            page.count(biggest) == 1, detail=biggest)
    small = page.replace(biggest, "var WHOLE_MAX = 1000;", 1)
    got, said = in_chrome(browser, workdir, small.replace(
        "<head>", "<head>" + STAND_IN + SEEN, 1).replace(
        "</body>", probe(PICK_WHOLE_STEPS) + "</body>", 1))
    p = (got or {}).get("pick") or {}
    s.check("one too big to send whole is made smaller, and goes without saying it is whole",
            p.get("bodies") == 1 and p.get("whole") is None and not p.get("same")
            and 0 < p.get("sent", 0), detail=json.dumps(got)[:300] if got else said)

    got, said = in_chrome(browser, workdir, flow(LONG_BLURRED_STEPS, PARTS_SEEN),
                          camera=blurred_cam)
    if not s.check("a long receipt, blurred: the page ran without an error",
                   got and not got.get("crash") and not got.get("errors"),
                   detail=str(got and (got.get("crash") or got.get("errors"))) or said):
        return
    bl = got["steps"]["blurred"]
    s.check("a blurred part is said at once, with Undo, and does not stop the receipt",
            bl["count"] == "1 part" and bl["warn"] and "Tap Undo" in bl["hint"]
            and not bl["doubt"] and bl["sent"] == [], detail=json.dumps(bl)[:300])
    s.check("and Undo takes it away", got["steps"]["undone"]["count"] == ""
            and not got["steps"]["undone"]["warn"], detail=json.dumps(got["steps"]["undone"])[:300])


if __name__ == "__main__":
    print(run().report())
