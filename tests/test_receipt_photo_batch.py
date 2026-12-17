# -*- coding: utf-8 -*-
"""Several photographs at once, chosen from the phone's own photos.

The owner, 11 December 2026: "make it so i can upload multiple images ive
taken at a time by selecting them on my iphone". WHAT IS WORTH TESTING, and
why:

  THE BUTTON SAYS WHAT IT DOES. Under the big camera button, "Choose from
  your photos -- Tick as many as you like", on an input that takes many.

  A BATCH SAYS HOW FAR IT HAS GOT, AT ONCE, AND THE FIRST GOES STRAIGHT
  AWAY. A dozen photographs take a while to make ready on a phone; before,
  nothing showed and nothing went until the last was done.

  A PHONE OUT OF ROOM HOLDS NOTHING UP. An iPhone has room for only so many
  canvases. Every one is let go as soon as it has given its picture up; and
  one the phone refuses sends that photograph as it was taken, where it
  used to throw inside the image's onload and leave the batch stuck there
  for good, with everything after it never sent.

  ONE CHOSEN AGAIN IS NOT A SECOND RECEIPT. Picking a batch from the photos
  sooner or later includes one sent before. The phone fingerprints each
  photograph as it came (before making it smaller), the house knows it by
  that even when the smaller copy differs, and the list says "Sent before,
  so not sent again" -- but not for the phone's own retry after a lost
  answer, which is one photograph arriving once.

  A DOUBTFUL ONE IN A BATCH IS HELD; THE REST GO.

The page's own script runs in a real browser: this suite fails rather than
skips without one (set GUDANES_CHROME).

NOTHING HERE READS A RECEIPT, OR REACHES ANYTHING OUTSIDE.
"""
import hashlib
import json
import os
import re
import shutil
import tempfile

from _harness import Suite, clients, db
import _harness
from test_staff_header_on_a_phone import find_browser
from test_receipts_from_a_phone import make_link, photo, send
from test_receipt_photo_check import chrome, drawn

m = _harness.m
TAG = "zzphotobatch"

# The order she ticks them in. Two are doubtful (held on the card); "dim"
# is one the house already has; "sharp-a4" comes back as the phone's own
# retry after a lost answer.
BATCH = ["sharp", "blurred", "sharp-a4", "dim", "faded", "dark"]
PASSING = ["sharp", "sharp-a4", "dim", "faded"]

STAND_IN = """<script>
try { Object.defineProperty(window, "indexedDB", { value: null, configurable: true }); } catch (e) {}
window.__errors = []; window.__posts = []; window.__recent = { items: [] }; window.__progress = [];
window.addEventListener("error", function (e) { window.__errors.push(String(e.message)); });
// Every canvas the page makes, to see that each is let go.
window.__canvases = [];
var __make = document.createElement.bind(document);
document.createElement = function (tag, o) {
  var el = __make(tag, o);
  if (String(tag).toLowerCase() === "canvas") window.__canvases.push(el);
  return el;
};
REFUSE
window.fetch = function (url, opts) {
  if (opts && opts.method === "POST") {
    var fd = opts.body, original = fd.get("original"), n = window.__posts.length + 1;
    var bar = document.getElementById("batch");
    window.__posts.push({ original: original, size: fd.get("photo").size,
                          batch: bar && !bar.hidden ? bar.textContent : null });
    var answer = { id: 9000 + n, already_had_it: false, received_ms: null };
    if (original && original === window.__known)
      answer = { id: 777, already_had_it: true, received_ms: Date.now() - 86400000 };
    if (original && original === window.__retry)
      answer = { id: 778, already_had_it: true, received_ms: Date.now() + 60000 };
    return Promise.resolve(new Response(JSON.stringify(answer), { status: 200 }));
  }
  return Promise.resolve(new Response(JSON.stringify(window.__recent), { status: 200 }));
};
</script>"""

# An iPhone out of room for canvases: a big one is refused.
REFUSE = """var __get = HTMLCanvasElement.prototype.getContext;
HTMLCanvasElement.prototype.getContext = function (kind, o) {
  if (this.height >= 1900) return null;
  return __get.call(this, kind, o);
};"""

PROBE = """<script>
(function () {
  function wait(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
  function load(name) {
    return new Promise(function (ok) {
      var x = new XMLHttpRequest(); x.open("GET", name + ".jpg"); x.responseType = "blob";
      x.onload = function () { ok(new File([x.response], name + ".jpg", { type: "image/jpeg" })); };
      x.send();
    });
  }
  var bar = document.getElementById("batch");
  new MutationObserver(function () {
    window.__progress.push(bar.hidden ? "(hidden)" : bar.textContent);
  }).observe(bar, { attributes: true, childList: true, characterData: true, subtree: true });
  function lines() {
    return Array.prototype.map.call(document.querySelectorAll("#list li"), function (li) {
      var im = li.querySelector("img");
      return { cls: li.className, words: li.textContent.trim(),
               pic: im ? im.getAttribute("src") : null };
    });
  }
  var out = {};
  (async function () {
    try {
      var files = [];
      for (var name of NAMES) files.push(await load(name));
      await wait(300);
      var input = document.getElementById("pick"), dt = new DataTransfer();
      files.forEach(function (f) { dt.items.add(f); });
      input.files = dt.files;
      input.dispatchEvent(new Event("change", { bubbles: true }));
      out.straightAway = bar.hidden ? null : bar.textContent;
      for (var t = 0; t < 160; t += 1) {
        await wait(250);
        if (bar.hidden && window.__posts.length >= WANT) break;
      }
      await wait(1500);
      out.posts = window.__posts;
      out.progress = window.__progress;
      out.barHidden = bar.hidden;
      out.gotSub = document.getElementById("got-sub").textContent;
      out.card = !document.getElementById("checked").hidden;
      out.cardHead = document.getElementById("checked-head").textContent;
      out.cardWords = document.getElementById("checked-words").textContent;
      out.lines = lines();
      out.canvases = window.__canvases.map(function (c) { return [c.width, c.height]; });
      window.__recent = { items: [
        { id: 777, state: "done", words: "Done \\u2713 Leclerc", taken: "09:10", thumb: "gone.jpg" },
        { id: 778, state: "reading", words: "Reading it\\u2026", taken: "10:42", thumb: "gone.jpg" }
      ] };
      document.dispatchEvent(new Event("visibilitychange"));
      await wait(2500);
      out.listed = lines();
    } catch (e) { out.crash = String(e && e.stack || e); }
    out.errors = window.__errors;
    var pre = document.createElement("pre"); pre.id = "result";
    pre.textContent = JSON.stringify(out); document.body.appendChild(pre);
  })();
})();
</script>"""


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


def count(token_link_label):
    conn = db()
    n = conn.execute("SELECT COUNT(*) FROM receipt_snaps WHERE link_id IN (SELECT id FROM "
                     "receipt_links WHERE label = ?)", (token_link_label,)).fetchone()[0]
    conn.close()
    return n


def fingerprint(body):
    return hashlib.sha256(body).hexdigest()


def run():
    s = Suite("Several photographs at once, from the phone's photos")
    cleanup()
    workdir = tempfile.mkdtemp(prefix="gudanes-photobatch-")
    try:
        _run(s, workdir)
    finally:
        cleanup()
        shutil.rmtree(workdir, ignore_errors=True)
    return s


def _run(s, workdir):
    oc, _ec, _owner, _emp = clients()
    anon = m.app.test_client()
    label = TAG + " Mum's iPhone"
    _r, token = make_link(oc, label)
    _r, other_token = make_link(oc, TAG + " the iPad")
    page = anon.get(f"/r/{token}").get_data(as_text=True)

    # ------------------------------------------------------------------
    s.section("The button")
    pick = re.search(r'<label class="pick" for="pick"[^>]*>(.*?)</label>', page, re.S)
    words = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", pick.group(1))).strip() if pick else ""
    s.check("under the camera button: choose from your photos, as many as you like",
            words == "Choose from your photos Tick as many as you like", detail=words)
    field = re.search(r'<input type="file" id="pick"[^>]*>', page)
    s.check("on a field that takes many, photographs and PDFs, without opening the camera",
            field and "multiple" in field.group(0) and 'accept="image/*,application/pdf"'
            in field.group(0) and "capture" not in field.group(0),
            detail=field.group(0) if field else "no field")
    s.check("and a line to say how far a batch has got, read out as it changes",
            re.search(r'<p class="note" id="batch" role="status" aria-live="polite" hidden>',
                      page))

    # ------------------------------------------------------------------
    s.section("The house knows one chosen again by its fingerprint")
    first_body = photo()
    fp = fingerprint(first_body)
    r = send(anon, token, first_body, original=fp)
    first = r.get_json()
    s.check("a new one is a new receipt, and says so",
            r.status_code == 200 and first["already_had_it"] is False
            and first["received_ms"] is None, detail=str(first))
    s.check("its fingerprint is kept with it", snap(first["id"])["original_sha256"] == fp,
            detail=str(snap(first["id"])["original_sha256"]))
    before = count(label)
    r = send(anon, token, photo(), original=fp)
    again = r.get_json()
    s.check("the same picture, made smaller a byte differently, is the receipt already made",
            r.status_code == 200 and again["id"] == first["id"]
            and again["already_had_it"] is True and count(label) == before, detail=str(again))
    when = m.datetime.fromisoformat(snap(first["id"])["received_at"]).timestamp() * 1000
    s.check("with when the house first had it, in milliseconds",
            isinstance(again["received_ms"], int) and abs(again["received_ms"] - when) < 1000,
            detail=f"{again['received_ms']} {when}")
    r = send(anon, token, photo(), original=fp.upper())
    s.check("a fingerprint is a fingerprint in capitals too",
            r.get_json()["id"] == first["id"] and r.get_json()["already_had_it"] is True)
    r = send(anon, other_token, photo(), original=fp)
    s.check("and the same photograph from another of her phones is still one receipt",
            r.get_json()["id"] == first["id"] and r.get_json()["already_had_it"] is True,
            detail=str(r.get_json()))
    r = send(anon, token, photo(), original="not a fingerprint <script>")
    odd = r.get_json()
    s.check("something that is not a fingerprint is none, and the photograph still counts",
            r.status_code == 200 and odd["already_had_it"] is False
            and snap(odd["id"])["original_sha256"] is None, detail=str(odd))
    r = send(anon, token, photo(), original="ab" * 31)
    s.check("nor one a little short of one", r.get_json()["already_had_it"] is False
            and snap(r.get_json()["id"])["original_sha256"] is None)
    plain_body = photo()
    plain = send(anon, token, plain_body).get_json()
    s.check("a phone that sends none is no different from before",
            plain["already_had_it"] is False and snap(plain["id"])["original_sha256"] is None)
    r = send(anon, token, plain_body)
    s.check("and the same bytes twice are still one receipt",
            r.get_json()["id"] == plain["id"] and r.get_json()["already_had_it"] is True
            and isinstance(r.get_json()["received_ms"], int))
    raw = photo()
    sid, had = m.receive_receipt_photo(raw, original=12345)
    s.check("a fingerprint that is not even words is none, from any caller",
            not had and snap(sid)["original_sha256"] is None)
    conn = db()
    conn.execute("UPDATE receipt_snaps SET link_id = (SELECT id FROM receipt_links WHERE label = ?) "
                 "WHERE id = ?", (label, sid))
    conn.commit()
    conn.close()

    # ------------------------------------------------------------------
    s.section("On the phone: six ticked at once")
    browser = find_browser()
    if not s.check("a browser to run the page in was found", browser,
                   detail="install Chrome or Chromium, or set GUDANES_CHROME -- this suite "
                          "runs the page's script and cannot without one"):
        return
    images = drawn()
    for name, (body, _v) in images.items():
        with open(os.path.join(workdir, name + ".jpg"), "wb") as fh:
            fh.write(body)
    prints = {name: fingerprint(images[name][0]) for name in images}

    def flow(names, want, refuse=False, known=None, retry=None):
        stand_in = STAND_IN.replace("REFUSE", REFUSE if refuse else "")
        probe = PROBE.replace("NAMES", json.dumps(names)).replace("WANT", str(want))
        setup = "<script>window.__known = %s; window.__retry = %s;</script>" % (
            json.dumps(known), json.dumps(retry))
        body = page.replace("<head>", "<head>" + stand_in + setup, 1).replace(
            "</body>", probe + "</body>", 1)
        path = os.path.join(workdir, "batch.html")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(body)
        return chrome(browser, path, workdir)

    got, proc = flow(BATCH, len(PASSING), known=prints["dim"], retry=prints["sharp-a4"])
    if not s.check("the page ran from start to finish without an error",
                   got and not got.get("crash") and not got.get("errors"),
                   detail=str(got and (got.get("crash") or got.get("errors")))
                   or (proc.stderr or "")[-400:]):
        return
    s.check("the moment they are chosen, it says how many and how far",
            got["straightAway"] == "Getting 6 photos ready: 0 of 6.", detail=str(got["straightAway"]))
    steps = [p for p in got["progress"] if p != "(hidden)"]
    s.check("and counts each one as it is made ready, to the last",
            steps[-6:] == [f"Getting 6 photos ready: {i} of 6." for i in range(1, 7)],
            detail=json.dumps(got["progress"]))
    s.check("then the line goes", got["barHidden"] and got["progress"][-1] == "(hidden)",
            detail=json.dumps(got["progress"][-3:]))
    posts = got["posts"]
    s.check("the first goes while the rest are still being made ready",
            posts and posts[0]["batch"] == "Getting 6 photos ready: 1 of 6.",
            detail=json.dumps(posts[:1]))
    s.check("every one that looked fine went, in the order she chose them, each with the "
            "fingerprint of the photograph as it came",
            [p["original"] for p in posts] == [prints[n] for n in PASSING],
            detail=json.dumps([p["original"] for p in posts]))
    s.check("the two doubtful ones are held on the card, one at a time",
            got["card"] and got["cardHead"] == "That one looks blurred"
            and got["cardWords"].endswith("(2 like this.)"),
            detail=f"{got['card']} {got['cardHead']!r} {got['cardWords']!r}")
    s.check("'Got it' counts what went", got["gotSub"] == "4 sent. Reading them now.",
            detail=got["gotSub"])
    canvases = got["canvases"]
    # One to measure each photograph. None to make it smaller since 12 Dec 2026:
    # a photograph goes whole, so its copy counts (COPIES THAT COUNT).
    s.check("every canvas the phone made is let go", len(canvases) >= len(BATCH)
            and all(c == [0, 0] for c in canvases), detail=json.dumps(canvases))
    lines = got["lines"]
    again = [ln for ln in lines if "Sent before" in ln["words"]]
    s.check("the one the house already had is said to be sent before, with its picture",
            len(again) == 1 and again[0]["words"] == "Sent before, so not sent again."
            and (again[0]["pic"] or "").startswith("blob:"), detail=json.dumps(lines))
    listed = got["listed"]
    s.check("once the house lists it, that line says so, and there is no second line",
            [ln["words"] for ln in listed if "Sent before" in ln["words"]]
            == ["Done ✓ Leclerc Sent before, so not sent again."], detail=json.dumps(listed))
    s.check("the phone's own retry after a lost answer is not called sent before",
            any(ln["words"] == "Reading it…" for ln in listed), detail=json.dumps(listed))

    # ------------------------------------------------------------------
    s.section("On a phone out of room for canvases")
    three = ["sharp", "sharp-a4", "faded"]
    got, proc = flow(three, 3, refuse=True)
    if not s.check("the page ran without an error",
                   got and not got.get("crash") and not got.get("errors"),
                   detail=str(got and (got.get("crash") or got.get("errors")))
                   or (proc.stderr or "")[-400:]):
        return
    s.check("a photograph it cannot make smaller goes as it was taken, and the rest follow",
            [p["size"] for p in got["posts"]] == [len(images[n][0]) for n in three],
            detail=json.dumps(got["posts"]))
    s.check("and the batch finishes", got["barHidden"] and got["gotSub"] == "3 sent. Reading them now.",
            detail=f"{got['barHidden']} {got['gotSub']!r}")


if __name__ == "__main__":
    print(run().report())
