# -*- coding: utf-8 -*-
"""The camera page: which receipt to take again, and a bad photograph caught before it goes.

The owner, 10 December 2026, choosing from what the camera link could do
next: "Show which to retake" and "Blur check on the phone". WHAT IS WORTH
TESTING, and why:

  "COULD NOT READ THAT ONE" SAYS WHICH. With five receipts photographed, a
  card saying one of them could not be read sends her through the pile
  guessing. The card now carries the photograph itself -- a piece cut from
  a shared photograph shows the piece -- and when it was taken; each line of
  the list has its own picture. The pictures are hers and only hers: one
  link can never fetch another's, nor anything older than its own list.

  A BAD PHOTOGRAPH IS SAID TO BE BAD BEFORE IT GOES. Blurred, shaken or too
  dark, the phone says so at once with the photograph on the card, while
  the receipt is still in her hand -- not a minute later after the house has
  tried. It must never hold up a good one: sharp, faded and dim receipts
  pass. "Take it again" throws the doubtful one away; "It is fine, send it"
  sends it, and the house keeps that she was warned.

  The measuring is tested in a real browser, with the page's own script, on
  receipts drawn and spoiled by measured amounts. A browser is needed: this
  suite fails rather than skips without one (set GUDANES_CHROME).

NOTHING HERE READS A RECEIPT, OR REACHES ANYTHING OUTSIDE.
"""
import base64
import html as htmllib
import io
import json
import os
import random
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import zlib

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from _harness import Suite, clients, db
import _harness
from test_staff_header_on_a_phone import find_browser
from test_receipts_from_a_phone import make_link, photo, real_pdf, send

m = _harness.m
TAG = "zzphotocheck"
W, H = 1500, 2000          # a phone photograph, smaller: the check scales to 1280 anyway


# --- receipts drawn as a phone photographs them ----------------------------------------

def _font(names, size):
    for name in names:
        for base in (r"C:\Windows\Fonts", "/usr/share/fonts/truetype/dejavu",
                     "/System/Library/Fonts/Supplemental", "/Library/Fonts"):
            path = os.path.join(base, name)
            if os.path.exists(path):
                return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)


MONO = ("consola.ttf", "DejaVuSansMono.ttf", "Courier New.ttf")
SANS = ("arial.ttf", "DejaVuSans.ttf", "Arial.ttf")


def _grain(size, sigma, name):
    """Camera grain drawn from a seed, so every run measures the same
    photographs. (Drawn afresh each run, a heavily blurred photograph reads
    18-35 against a line of 36 -- the measure levels out near 33 however
    blurred it is -- and one run in a few dozen would go red for nothing.
    Twenty fresh draws of every photograph here were all judged right on
    10 Dec 2026; the seed is the name, not a chosen lucky one.)"""
    r = random.Random(zlib.crc32(name.encode()))
    n = size[0] * size[1]
    a, b, c, d = (Image.frombytes("L", size, r.randbytes(n)) for _ in range(4))
    mean = Image.blend(Image.blend(a, b, 0.5), Image.blend(c, d, 0.5), 0.5)
    k = sigma / 36.9   # the spread of a mean of four even bytes
    return mean.point([max(0, min(255, round(128 + (v - 127.5) * k))) for v in range(256)])


def _table():
    bg = Image.new("RGB", (W, H), (118, 92, 66))
    grain = _grain((W // 8, H // 8), 18, "table").resize((W, H), Image.BILINEAR)
    return ImageChops.add(bg, Image.merge("RGB", [grain] * 3), scale=1.0, offset=-128)


def _till(ink=30, paper=238):
    rw = int(W * 0.45)
    mm = rw / 80
    size = int(2.6 * mm)
    font = _font(MONO, size)
    lines = ["CARREFOUR MARKET", "12 AV. DE FOIX 09000", "", "11/12/2026  10:42  CAISSE 04",
             "-" * 32] + [f"{w:<24}{p:>7.2f}" for w, p in (
                 ("PAIN DE CAMPAGNE", 4.9), ("LAIT ENTIER 1L", 1.31), ("BEURRE DOUX", 3.11),
                 ("OEUFS PLEIN AIR", 4.89), ("TOMATES GRAPPE", 3.04), ("COMTE 18 MOIS", 8.82),
                 ("CAFE MOULU 250G", 3.19), ("ESSUIE-TOUT X4", 4.41), ("VIN ROUGE IGP", 5.48),
                 ("PATES FUSILLI", 1.75))] + ["-" * 32, f"{'TOTAL TTC':<24}{40.90:>7.2f}"]
    sheet = Image.new("RGB", (rw, int(size * 1.3 * (len(lines) + 4))), (paper, paper, paper - 6))
    d = ImageDraw.Draw(sheet)
    for i, ln in enumerate(lines):
        d.text((int(4 * mm), size * 2 + int(i * size * 1.3)), ln, font=font, fill=(ink,) * 3)
    return sheet


def _a4():
    rw = int(W * 0.9)
    mm = rw / 210
    sheet = Image.new("RGB", (rw, int(297 * mm)), (246, 246, 242))
    d = ImageDraw.Draw(sheet)
    f = _font(SANS, int(3.4 * mm))
    y = int(40 * mm)
    for i in range(18):
        d.line([(18 * mm, y + 6 * mm), (rw - 18 * mm, y + 6 * mm)], fill=(200,) * 3, width=2)
        d.text((18 * mm, y), f"Ref {1000 + i}  Planche chene 27x200 mm, longueur {2 + i % 3} m",
               font=f, fill=(30,) * 3)
        y += int(9 * mm)
    return sheet


def _scene(sheet, angle=2.0):
    bg = _table()
    rot = sheet.rotate(angle, expand=True, resample=Image.BICUBIC)
    mask = Image.new("L", sheet.size, 255).rotate(angle, expand=True)
    bg.paste(rot, ((W - rot.width) // 2, (H - rot.height) // 2), mask)
    return bg


def _shaken(img, length):
    """A hand moving while the shutter is open: a smooth smear, one pixel at
    a time. (A few copies some pixels apart is not shake -- each copy is
    sharp, and reads as sharp.)"""
    out = img
    for k in range(1, length + 1):
        out = Image.blend(out, ImageChops.offset(img, k, k // 3), 1.0 / (k + 1))
    return out


def _camera(img, name):
    n = _grain((W, H), 7, name)
    return ImageChops.add(img, Image.merge("RGB", [n] * 3), scale=1.0, offset=-128)


def drawn():
    """name -> (JPEG bytes, what the phone should make of it)."""
    till, a4 = _scene(_till()), _scene(_a4(), angle=1.0)
    faded = _scene(_till(ink=150, paper=236))
    made = {
        "sharp": (till, None),
        "sharp-a4": (a4, None),
        "faded": (faded, None),
        "dim": (ImageEnhance.Brightness(till).enhance(0.45), None),
        # Out of focus, past reading: as blurred as a 12-megapixel photograph
        # blurred by 14 pixels, which no reader could make out.
        "blurred": (till.filter(ImageFilter.GaussianBlur(7)), "blurred"),
        "shaken": (_shaken(a4, 32), "shaken"),
        "dark": (ImageEnhance.Brightness(till).enhance(0.1), "dark"),
    }
    out = {}
    for name, (img, verdict) in made.items():
        buf = io.BytesIO()
        _camera(img, name).save(buf, "JPEG", quality=88)
        out[name] = (buf.getvalue(), verdict)
    return out


# --- a browser --------------------------------------------------------------------------

def chrome(browser, page_path, workdir, phone=True):
    cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run",
           "--no-default-browser-check", "--disable-extensions",
           "--allow-file-access-from-files",
           "--user-data-dir=" + os.path.join(workdir, "profile"),
           "--host-resolver-rules=MAP * ~NOTFOUND",
           "--virtual-time-budget=60000", "--dump-dom",
           "file:///" + page_path.replace("\\", "/").lstrip("/")]
    if phone:
        cmd.insert(-3, "--blink-settings=primaryPointerType=2,availablePointerTypes=2,"
                       "primaryHoverType=1,availableHoverTypes=1")
    if sys.platform.startswith("linux"):
        cmd.insert(1, "--no-sandbox")
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=300)
    found = re.search(r'<pre id="result">(.*?)</pre>', proc.stdout, re.S)
    return (json.loads(htmllib.unescape(found.group(1))) if found else None), proc


# The network stood in, before the page's own script runs: what the house
# says about this phone's photographs is whatever the probe puts in
# __recent, and every photograph sent is kept in __posts.
STAND_IN = """<script>
// Headless Chrome's clock jumps ahead of real storage, so a photograph put
// in the phone's store would still be on its way when the probe looked.
// Without the store the page keeps its queue in memory, as it does on a
// phone that will not keep anything -- the same path, minus the wait.
try { Object.defineProperty(window, "indexedDB", { value: null, configurable: true }); } catch (e) {}
window.__errors = []; window.__posts = []; window.__recent = { items: [] };
// What each sending carried, as sent: whether it said the photograph went whole,
// and the photograph itself, to compare with the one chosen.
window.__bodies = [];
window.addEventListener("error", function (e) { window.__errors.push(String(e.message)); });
window.fetch = function (url, opts) {
  if (opts && opts.method === "POST") {
    var fd = opts.body, check = fd.get("check");
    window.__posts.push({ check: check ? JSON.parse(check) : null, replaces: fd.get("replaces") });
    window.__bodies.push({ whole: fd.get("whole"), photo: fd.get("photo"), parts: fd.getAll("part") });
    return Promise.resolve(new Response(JSON.stringify({ id: 9000 + window.__posts.length }),
                                        { status: 200 }));
  }
  return Promise.resolve(new Response(JSON.stringify(window.__recent), { status: 200 }));
};
</script>"""

# A phone whose browser will not let a page use the camera: the big button
# and "Take it again" open the phone's own, as they always did. The camera
# in the page has its own suite (test_receipt_live_camera).
NO_CAMERA_IN_PAGE = """<script>
try { Object.defineProperty(navigator, "mediaDevices", { value: undefined, configurable: true }); } catch (e) {}
</script>"""

# What a person does, step by step, and what the page shows after each.
PROBE = """<script>
(function () {
  function wait(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
  function load(name) {
    return new Promise(function (ok) {
      var x = new XMLHttpRequest(); x.open("GET", name); x.responseType = "blob";
      x.onload = function () { ok(new File([x.response], name, { type: "image/jpeg" })); };
      x.send();
    });
  }
  function take(file) {
    var input = document.getElementById("cam"), dt = new DataTransfer();
    dt.items.add(file); input.files = dt.files;
    input.dispatchEvent(new Event("change", { bubbles: true }));
  }
  function shown(el) { return getComputedStyle(el).display !== "none"; }
  function seen() {
    var card = document.getElementById("checked"), re = document.getElementById("retake");
    return {
      checked: shown(card), head: document.getElementById("checked-head").textContent,
      again: document.getElementById("checked-again").textContent,
      checkedImg: document.getElementById("checked-img").getAttribute("src") || "",
      retake: shown(re), retakeHead: document.getElementById("retake-head").textContent,
      retakeWhich: document.getElementById("retake-which").textContent,
      retakeImg: document.getElementById("retake-img").hidden ? "" :
        document.getElementById("retake-img").getAttribute("src"),
      posts: JSON.parse(JSON.stringify(window.__posts)),
      lines: document.querySelectorAll("#list li").length,
      pictures: Array.prototype.map.call(document.querySelectorAll("#list li img"),
                                         function (i) { return i.getAttribute("src"); }),
      dots: document.querySelectorAll("#list li .dot").length,
      redLines: document.querySelectorAll("#list li.retake").length
    };
  }
  var out = { steps: {} };
  (async function () {
    try {
      var f = {};
      for (var name of NAMES) f[name] = await load(name + ".jpg");
      await wait(500);
      take(f.blurred); await wait(2500); out.steps.blurred = seen();
      document.getElementById("checked-send").click(); await wait(2500);
      out.steps.sentAnyway = seen();
      take(f.dark); await wait(2500); out.steps.dark = seen();
      document.getElementById("checked-again").click();
      take(f.sharp); await wait(2500); out.steps.takenAgain = seen();
      take(f.faded); await wait(2500); out.steps.faded = seen();
      window.__recent = { items: [
        { id: 502, state: "retake", words: "Could not read this one.", taken: "14:35", thumb: "t502.jpg" },
        { id: 501, state: "retake", words: "Could not read this one.", taken: "14:32", thumb: "t501.jpg" },
        { id: 503, state: "done", words: "Done \\u2713 Leclerc", taken: "14:30", thumb: "gone.jpg" },
        { id: 9001, state: "done", words: "Got it", taken: "14:40", thumb: "t9001.jpg" }
      ] };
      document.dispatchEvent(new Event("visibilitychange")); await wait(3000);
      out.steps.houseSays = seen();
      document.getElementById("retake-go").click();
      take(f["sharp-a4"]); await wait(2500); out.steps.retaken = seen();
      take(f.dark); await wait(2500); out.steps.oneAtATime = seen();
      document.getElementById("checked-send").click(); await wait(2500);
      out.steps.backAgain = seen();
    } catch (e) { out.crash = String(e && e.stack || e); }
    out.errors = window.__errors;
    var pre = document.createElement("pre"); pre.id = "result";
    pre.textContent = JSON.stringify(out); document.body.appendChild(pre);
  })();
})();
</script>"""

MEASURE = """<!doctype html><meta charset="utf-8"><body>
<script>{check}</script>
<script>
var names = {names}, out = {{}}, left = names.length;
names.forEach(function (n) {{
  var im = new Image();
  im.onload = function () {{
    var q = window.receiptPhotoCheck.measure(im);
    out[n] = {{ q: q, verdict: window.receiptPhotoCheck.verdict(q) }}; done();
  }};
  im.onerror = function () {{ out[n] = "error"; done(); }};
  im.src = n + ".jpg";
}});
function done() {{
  left -= 1;
  if (!left) {{ var p = document.createElement("pre"); p.id = "result";
    p.textContent = JSON.stringify(out); document.body.appendChild(p); }}
}}
</script></body>"""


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
    s = Suite("The camera page: which to retake, and the photo check")
    cleanup()
    workdir = tempfile.mkdtemp(prefix="gudanes-photocheck-")
    try:
        _run(s, workdir)
    finally:
        cleanup()
        shutil.rmtree(workdir, ignore_errors=True)
    return s


def _run(s, workdir):
    oc, _ec, _owner, _emp = clients()
    anon = m.app.test_client()
    r, token = make_link(oc, TAG + " Mum's iPhone")
    _r, other_token = make_link(oc, TAG + " another phone")
    page = anon.get(f"/r/{token}").get_data(as_text=True)

    # ------------------------------------------------------------------
    s.section("The house hands each photograph's own picture back")
    first_bytes = photo()
    sent = send(anon, token, first_bytes, check=json.dumps(
        {"sharp": 31, "even": 70, "light": 201, "verdict": "blurred", "sent_anyway": True,
         "evil": "<script>alert(1)</script>"}))
    first = sent.get_json()["id"]
    second = send(anon, token, photo(), check=json.dumps(
        {"sharp": "lots", "light": 999999, "verdict": "bogus"})).get_json()["id"]
    plain = send(anon, token, photo()).get_json()["id"]
    theirs = send(anon, other_token, photo()).get_json()["id"]
    items = anon.get(f"/r/{token}/recent").get_json()["items"]
    by_id = {i["id"]: i for i in items}
    s.check("each line of the list has its picture and when it was taken",
            all(by_id[i]["thumb"] == f"/r/{token}/thumb/{i}" and
                re.fullmatch(r"\d\d:\d\d", by_id[i]["taken"]) for i in (first, second, plain)),
            detail=str(items[:2]))
    r = anon.get(f"/r/{token}/thumb/{first}")
    pic = Image.open(io.BytesIO(r.data)) if r.status_code == 200 else None
    s.check("the picture is a small JPEG of that photograph",
            pic is not None and r.mimetype == "image/jpeg" and max(pic.size) <= 320
            and abs(pic.size[0] / pic.size[1] - 1400 / 1000) < 0.02,
            detail=f"{r.status_code} {pic.size if pic else ''}")
    s.check("kept on the phone privately, never indexed, never passed on in a Referer",
            r.headers.get("Cache-Control") == "private, max-age=86400"
            and "noindex" in r.headers.get("X-Robots-Tag", "")
            and r.headers.get("Referrer-Policy") == "no-referrer", detail=str(dict(r.headers)))
    r = anon.get(f"/r/{token}/thumb/{theirs}")
    s.check("one link can never fetch another's", r.status_code == 404
            and not r.data, detail=str(r.status_code))
    s.check("nor one that is not there", anon.get(f"/r/{token}/thumb/99999999").status_code == 404)
    conn = db()
    conn.execute("UPDATE receipt_snaps SET received_at = ? WHERE id = ?",
                 ((m.datetime.now(m.timezone.utc) - m.timedelta(days=m.RECEIPT_PHONE_DAYS,
                                                               hours=1)).isoformat(), plain))
    conn.commit()
    conn.close()
    s.check("nor one older than its own list", anon.get(f"/r/{token}/thumb/{plain}").status_code
            == 404 and plain not in {i["id"] for i in
                                     anon.get(f"/r/{token}/recent").get_json()["items"]})
    piece = f"receipt_{secrets.token_hex(8)}.jpg"
    Image.new("RGB", (300, 900), (250, 250, 250)).save(os.path.join(m.UPLOAD_DIR, piece), "JPEG")
    conn = db()
    cur = conn.execute(
        "INSERT INTO receipt_snaps (link_id, filename, sha256, received_at, parent_id, source) "
        "SELECT link_id, ?, ?, received_at, id, source FROM receipt_snaps WHERE id = ?",
        (piece, f"{snap(first)['sha256']}:1", first))
    piece_id = cur.lastrowid
    conn.commit()
    conn.close()
    r = anon.get(f"/r/{token}/thumb/{piece_id}")
    pic = Image.open(io.BytesIO(r.data)) if r.status_code == 200 else None
    s.check("a piece cut from a shared photograph shows the piece, not the whole",
            pic is not None and pic.size[1] > pic.size[0] * 2, detail=str(pic.size if pic else r.status_code))
    pdf_id = send(anon, token, real_pdf(1), name="facture.pdf").get_json()["id"]
    pdf_item = {i["id"]: i for i in anon.get(f"/r/{token}/recent").get_json()["items"]}[pdf_id]
    if m.pdf_library():
        r = anon.get(pdf_item["thumb"] or "/none")
        s.check("a PDF shows its first page", r.status_code == 200 and r.mimetype == "image/jpeg")
    else:
        s.check("a PDF, with nothing here to draw one, has a dot instead", pdf_item["thumb"] is None)
    conn = db()
    conn.execute("UPDATE receipt_links SET revoked_at = ? WHERE id = (SELECT link_id FROM "
                 "receipt_snaps WHERE id = ?)", (m.datetime.now(m.timezone.utc).isoformat(), first))
    conn.commit()
    conn.close()
    s.check("a link switched off shows nothing", anon.get(f"/r/{token}/thumb/{first}").status_code
            == 404)
    conn = db()
    conn.execute("UPDATE receipt_links SET revoked_at = NULL WHERE id = (SELECT link_id FROM "
                 "receipt_snaps WHERE id = ?)", (first,))
    conn.commit()
    conn.close()

    # ------------------------------------------------------------------
    s.section("What the phone measured is kept, and only that")
    kept = json.loads(snap(first)["phone_check"] or "null")
    s.check("the numbers and its word are kept, with whether she sent it anyway",
            kept == {"sharp": 31, "even": 70, "light": 201, "verdict": "blurred",
                     "sent_anyway": True}, detail=str(kept))
    kept = json.loads(snap(second)["phone_check"] or "null")
    s.check("a word that is not its own, and figures that are not figures, are not",
            kept is None, detail=str(kept))
    again = send(anon, token, first_bytes, check=json.dumps({"sharp": 150, "verdict": "dark"}))
    s.check("a photograph sent twice keeps what was said the first time",
            again.get_json().get("already_had_it") is True
            and json.loads(snap(first)["phone_check"])["verdict"] == "blurred",
            detail=str(again.get_json()))
    r = oc.get(f"/admin/receipts/{first}")
    s.check("the owner's page says the phone doubted it and she sent it anyway",
            "The phone thought it looked blurred, and it was sent anyway." in r.get_data(as_text=True),
            detail=str(r.status_code))
    s.check("and says nothing when the phone had no doubt",
            "The phone thought" not in oc.get(f"/admin/receipts/{second}").get_data(as_text=True))
    words = m.receipt_phone_check_words
    s.check("too dark is said as such, and a doubt not overridden as a doubt",
            words({"phone_check": json.dumps({"verdict": "dark"})})
            == "The phone thought it looked too dark."
            and words({"phone_check": "not json"}) is None and words({"phone_check": None}) is None)

    # ------------------------------------------------------------------
    s.section("The phone's own measuring, in a browser, on drawn receipts")
    browser = find_browser()
    if not s.check("a browser to run it in was found", browser,
                   detail="install Chrome or Chromium, or set GUDANES_CHROME -- this suite "
                          "runs the page's script and cannot without one"):
        return
    check_js = re.search(r'<script[^>]*id="photo-check"[^>]*>(.*?)</script>', page, re.S)
    s.check("the page carries the check as a script of its own", check_js,
            detail=f"{token} {len(page)} {re.findall(r'<script[^>]*>', page)} {page[:200]!r}")
    images = drawn()
    for name, (body, _v) in images.items():
        with open(os.path.join(workdir, name + ".jpg"), "wb") as fh:
            fh.write(body)
    measure_page = os.path.join(workdir, "measure.html")
    with open(measure_page, "w", encoding="utf-8") as fh:
        fh.write(MEASURE.format(check=check_js.group(1) if check_js else "",
                                names=json.dumps(sorted(images))))
    got, proc = chrome(browser, measure_page, workdir)
    if not s.check("the browser measured every photograph", got and all(
            isinstance(got.get(n), dict) for n in images),
            detail=(proc.stderr or "")[-300:] if not got else str(got)):
        return
    for name, (_b, verdict) in images.items():
        said = got[name]["verdict"]
        s.check(f"{name}: {'passes' if verdict is None else verdict}", said == verdict,
                detail=json.dumps(got[name]))

    # ------------------------------------------------------------------
    s.section("On the phone, step by step")
    for n in ("t501", "t502", "t9001"):
        Image.new("RGB", (240, 320), (250, 250, 250)).save(os.path.join(workdir, n + ".jpg"))
    flow = page.replace("<head>", "<head>" + STAND_IN + NO_CAMERA_IN_PAGE, 1).replace(
        "</body>", PROBE.replace("NAMES", json.dumps(sorted(images))) + "</body>", 1)
    flow_page = os.path.join(workdir, "page.html")
    with open(flow_page, "w", encoding="utf-8") as fh:
        fh.write(flow)
    got, proc = chrome(browser, flow_page, workdir)
    if not s.check("the page ran from start to finish without an error",
                   got and not got.get("crash") and not got.get("errors"),
                   detail=str(got and (got.get("crash") or got.get("errors")))
                   or (proc.stderr or "")[-400:]):
        return
    st = got["steps"]
    b = st["blurred"]
    s.check("a blurred one is held, on a card with the photograph itself",
            b["checked"] and b["head"] == "That one looks blurred" and b["again"] == "Take it again"
            and b["checkedImg"].startswith("blob:"), detail=json.dumps(b)[:300])
    s.check("and nothing has gone yet", b["posts"] == [], detail=str(b["posts"]))
    a = st["sentAnyway"]
    s.check("'It is fine, send it' sends it, saying she was warned",
            not a["checked"] and len(a["posts"]) == 1
            and a["posts"][0]["check"]["verdict"] == "blurred"
            and a["posts"][0]["check"]["sent_anyway"] is True, detail=json.dumps(a["posts"]))
    d = st["dark"]
    s.check("a dark one is said to be too dark", d["checked"] and d["head"] == "That one is too dark"
            and len(d["posts"]) == 1, detail=json.dumps(d)[:300])
    t = st["takenAgain"]
    s.check("'Take it again' throws the dark one away and sends the new one",
            not t["checked"] and len(t["posts"]) == 2 and t["posts"][1]["check"]
            and t["posts"][1]["check"]["verdict"] is None and "sent_anyway" not in t["posts"][1]["check"],
            detail=json.dumps(t["posts"]))
    f = st["faded"]
    s.check("a sharp but faded one goes straight away", not f["checked"] and len(f["posts"]) == 3,
            detail=json.dumps(f)[:300])
    h = st["houseSays"]
    s.check("told two could not be read, the card says so and shows the first of them",
            h["retake"] and h["retakeHead"] == "Could not read 2 of them"
            and h["retakeImg"] == "t501.jpg"
            and h["retakeWhich"] == "This one first, taken at 14:32.", detail=json.dumps(h)[:400])
    s.check("every line has its picture, the two to take again marked",
            "t501.jpg" in h["pictures"] and "t502.jpg" in h["pictures"] and h["redLines"] == 2,
            detail=json.dumps(h["pictures"]))
    s.check("the phone shows its own copy of one it sent, rather than fetch it",
            "t9001.jpg" not in h["pictures"] and any(p.startswith("blob:") for p in h["pictures"]),
            detail=json.dumps(h["pictures"]))
    s.check("a picture that will not come is a dot, not a broken image",
            "gone.jpg" not in h["pictures"] and h["dots"] >= 1, detail=f"{h['dots']} {h['pictures']}")
    rt = st["retaken"]
    s.check("taking it again sends the new one in place of that one",
            len(rt["posts"]) == 4 and rt["posts"][3]["replaces"] == "501",
            detail=json.dumps(rt["posts"][-1:]))
    s.check("and the card moves on to the other, as the only one now",
            rt["retake"] and rt["retakeHead"] == "Could not read that one"
            and rt["retakeImg"] == "t502.jpg", detail=json.dumps(rt)[:300])
    o, back = st["oneAtATime"], st["backAgain"]
    s.check("one card at a time: a photograph just taken comes before an earlier one",
            o["checked"] and not o["retake"], detail=f"{o['checked']} {o['retake']}")
    s.check("and the earlier one comes back once it is dealt with",
            not back["checked"] and back["retake"] and len(back["posts"]) == 5,
            detail=f"{back['checked']} {back['retake']} {len(back['posts'])}")

    with open(flow_page, "w", encoding="utf-8") as fh:
        fh.write(flow.replace(PROBE.replace("NAMES", json.dumps(sorted(images))), """<script>
(function () {
  var x = new XMLHttpRequest(); x.open("GET", "blurred.jpg"); x.responseType = "blob";
  x.onload = function () {
    var input = document.getElementById("pick"), dt = new DataTransfer();
    dt.items.add(new File([x.response], "b.jpg", { type: "image/jpeg" }));
    input.files = dt.files; input.dispatchEvent(new Event("change", { bubbles: true }));
    setTimeout(function () {
      var p = document.createElement("pre"); p.id = "result";
      p.textContent = JSON.stringify({ again: document.getElementById("checked-again").textContent,
        shown: !document.getElementById("checked").hidden, errors: window.__errors });
      document.body.appendChild(p);
    }, 3000);
  };
  x.send();
})();
</script>"""))
    got, _proc = chrome(browser, flow_page, workdir, phone=False)
    s.check("on a computer, the same card offers to choose another file",
            got and got["shown"] and got["again"] == "Choose another" and not got["errors"],
            detail=str(got))


if __name__ == "__main__":
    print(run().report())
