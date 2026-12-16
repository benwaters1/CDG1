"""Shared test setup. Import this BEFORE anything imports app.

Two things matter here.

First, safety: these tests write rows. They must never touch the real
database, which holds staff records, guest addresses and password hashes.
So the harness copies the live file to a throwaway one and points the app at
that via GUDANES_DB_PATH. The copy uses SQLite's backup API rather than a
file copy because the dev server may well have the database open, and a
plain copy taken mid-transaction can be corrupt.

Second, isolation: CSRF and Stripe are pinned off. Real Stripe keys in .env
would otherwise mean a test run creates live sandbox objects, and a test that
depends on whether .env happens to exist is a test that fails on a colleague's
machine for no reason.
"""
import atexit
import html as htmllib
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import time
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

REAL_DB = os.path.join(ROOT, "gudanes_hr.db")


def _scratch_db():
    fd, path = tempfile.mkstemp(prefix="gudanes_test_", suffix=".db")
    os.close(fd)
    os.remove(path)          # let the app create and seed it if there's no source
    if os.path.exists(REAL_DB):
        src = sqlite3.connect(f"file:{REAL_DB}?mode=ro", uri=True)
        dst = sqlite3.connect(path)
        try:
            src.backup(dst)  # consistent even while the dev server holds it open
        finally:
            src.close()
            dst.close()
    return path


SCRATCH_DB = _scratch_db()
os.environ["GUDANES_DB_PATH"] = SCRATCH_DB

# UPLOADS GET THE SAME TREATMENT AS THE DATABASE, and for the same reason.
#
# app.py falls back to DATA_DIR/uploads when GUDANES_UPLOAD_DIR is unset, and
# nothing here was setting it -- so every run wrote its test documents into one
# shared directory and never cleared it. Seven thousand files later, suites
# started tripping over each other: the backup drill would find a file on disk
# that no row referenced, or a row whose file another suite had removed, and
# WHICH of those you got depended on the order the suites happened to run in.
# Two runs of the same code disagreed, which makes the whole suite worth less
# than it looks.
#
# A fresh directory per run, torn down at exit like the database copy. It also
# stops the tests littering a directory the app itself uses.
SCRATCH_UPLOADS = tempfile.mkdtemp(prefix="gudanes_test_uploads_")
os.environ["GUDANES_UPLOAD_DIR"] = SCRATCH_UPLOADS

# The mirrored photographs get it too, for the reason above and one more: the
# copies are the ONLY copy. A test writing a stub file under the name of a real
# photograph would silently replace it, the coverage page would go on saying
# the house holds that picture, and the page would show eighteen bytes of
# nothing where the salon used to be.
SCRATCH_MIRROR = tempfile.mkdtemp(prefix="gudanes_test_mirror_")
os.environ["GUDANES_MIRROR_DIR"] = SCRATCH_MIRROR
# An occasion's menus and banner photographs (Dinner at Gudanes, 25 Nov 2026):
# the menus suites upload go here, never beside the house's real ones.
SCRATCH_OCCASION_FILES = tempfile.mkdtemp(prefix="gudanes_test_occasion_files_")
os.environ["GUDANES_OCCASION_FILES_DIR"] = SCRATCH_OCCASION_FILES
# Never let a test reach the payment provider, whatever is in .env.
for _k in ("STRIPE_SECRET_KEY", "STRIPE_PUBLISHABLE_KEY", "STRIPE_WEBHOOK_SECRET"):
    os.environ.pop(_k, None)


@atexit.register
def _cleanup():
    for suffix in ("", "-journal", "-wal", "-shm"):
        try:
            os.remove(SCRATCH_DB + suffix)
        except OSError:
            pass
    # The run's uploads go with it. Best-effort: a file the app still has open
    # on Windows is not worth failing a finished run over, and the directory is
    # under the system temp folder either way.
    shutil.rmtree(SCRATCH_UPLOADS, ignore_errors=True)
    shutil.rmtree(SCRATCH_MIRROR, ignore_errors=True)
    shutil.rmtree(SCRATCH_OCCASION_FILES, ignore_errors=True)


import app as m  # noqa: E402  — must follow the env setup above
import jinja2.compiler  # noqa: E402
import jinja2.nodes  # noqa: E402
from flask import request  # noqa: E402

m.app.config["WTF_CSRF_ENABLED"] = False

# The public forms refuse a post sent sooner after the page was drawn than a
# person could fill it in (bot_guard_refusal). Suites that read a form off the
# page and post it back are a person typing in no time at all, so the minimum
# is nothing here. test_form_bot_guard puts it back while it checks it.
m.PUBLIC_FORM_MIN_SECONDS = 0

# ---------------------------------------------------------------------------
# Outbound isolation.
#
# Stripping the keys out of os.environ above is NOT enough on its own, and for
# a long time this file claimed it was. Importing app runs _load_dotenv(),
# which reads .env and puts every one of those keys straight back — so by the
# time app.py reaches `if STRIPE_SECRET_KEY: stripe.api_key = STRIPE_SECRET_KEY`
# the real credential is there, and it gets wired into the client library.
# Blanking the app's own flag afterwards does not unwire it.
#
# That left `stripe_enabled()` returning False as the ONLY thing between this
# suite and the real Stripe account, checked separately at every call site. A
# deliberately broken control that removed one of those checks reached the
# network and came back with a genuine Stripe request id.
#
# The same shape applies to the other two outbound channels, and they are
# worse: the Pennylane token is live rather than test-mode, and it was
# protected by one suite patching _pennylane_request for itself. Email is
# inert only while no provider is configured — the moment one is, a test run
# would send real messages to the real guest addresses in the copied database.
#
# So neutralise the credentials themselves and make the transports raise.
# Anything that genuinely needs one stands its own in and puts it back
# afterwards (see test_autocharge and test_refunds).
# ---------------------------------------------------------------------------
m.STRIPE_SECRET_KEY = ""
m.STRIPE_PUBLISHABLE_KEY = ""
m.STRIPE_WEBHOOK_SECRET = ""
m.stripe.api_key = None          # no key -> the library refuses before any request

m.PENNYLANE_API_TOKEN = None
m.RESEND_API_KEY = None
m.SMTP_HOST = m.SMTP_USERNAME = m.SMTP_PASSWORD = None
m.MS_GRAPH_CLIENT_SECRET = m.MS_GRAPH_TENANT_ID = m.MS_GRAPH_CLIENT_ID = None
# The receipts' own app registration for OneDrive, if one is set (9 Dec 2026).
m.MS_FILES_CLIENT_ID = m.MS_FILES_CLIENT_SECRET = ""


def _refuse(what, remedy):
    def _blocked(*_a, **_kw):
        raise AssertionError(
            f"a test tried to reach {what}. The suite must never do that — "
            f"{remedy}"
        )
    return _blocked


# Kept before it is replaced, because the "Pennylane isn't connected" guard
# lives INSIDE this function -- so blocking it wholesale means the branch every
# press of that button takes today cannot be reached, and the route 500s in the
# harness where the owner would see a sentence. A suite that wants to test the
# guard puts this back for a few lines and blocks urlopen underneath it, which
# is the only arrangement where the guard is the thing answering. The module
# global stays the raiser, so nothing reaches Pennylane by accident.
REAL_PENNYLANE_REQUEST = m._pennylane_request

m._pennylane_request = _refuse(
    "Pennylane", "the token is live; stand in for _pennylane_request in the test")

# Guest emails: off (26 Oct 2026) holds every letter the house writes by itself
# until the owner approves it. Hundreds of suites check that a letter is
# written when something happens, and that is still the thing worth checking;
# so here the gate lets everything through, and test_guest_emails puts the
# real one back to test the gate itself. Nothing reaches a guest either way:
# send_email is stood in for below.
REAL_GUEST_LETTER_HELD_WHY = m.guest_letter_held_why
m.guest_letter_held_why = lambda key: None

# Texting, blocked before there is anything to leak rather than after. There
# are no credentials for it yet, so nothing could go out today — which is
# exactly why this belongs here now: the Stripe hole existed because the block
# was added once the key already worked, and every run in between was covered
# by nothing but a conditional.
m.SMS_PROVIDER_SID = m.SMS_PROVIDER_TOKEN = m.SMS_FROM_NUMBER = None
# WhatsApp goes out through the same account and the same function, so the
# stand-in below covers the send either way -- but whatsapp_enabled() reads
# this number rather than the three above, and a suite that left it set would
# have every guest text CHOOSE the WhatsApp path. Cleared so the default in a
# test is the same default a house without WhatsApp has.
m.WHATSAPP_FROM_NUMBER = ""
m.sms_provider_send = _refuse(
    "the SMS provider",
    "every message costs money; stand in for sms_provider_send in the test")
# Kept first, as the forecast is below: a suite can read what the real one
# would send -- its payload, its attachments -- with urlopen stood in under it.
REAL_SEND_EMAIL_VIA_RESEND = m.send_email_via_resend
m.send_email_via_resend = _refuse(
    "Resend", "mock send_email, or let it fall through to the held outbox")

# Open-Meteo. It needs no key and costs nothing, which is exactly why it would
# have been left out -- and a suite that reaches the network is a suite that
# fails on an aeroplane and passes on a desk, which is worse than one that
# fails everywhere. The page reads a cached value and never calls this, so
# nothing but the job should ever reach it.
m.fetch_weather = _refuse(
    "Open-Meteo",
    "the page reads a cached reading; stand in for fetch_weather in the test")
# And its forecast, for the outdoor jobs. A second call to the same service,
# written later, is exactly the one that would be left out of this list. Kept
# first, so a suite can read a canned reply through the real parser with
# urlopen stood in underneath it.
REAL_FETCH_FORECAST = m.fetch_forecast
m.fetch_forecast = _refuse(
    "Open-Meteo, for the forecast",
    "the jobs read a cached forecast; write one with a fixed set of hours, or "
    "stand in for fetch_forecast in the test")

# Frankfurter, for exactly the reason above. It needs no key and costs nothing,
# which is the category that gets left out -- and the whole point of moving
# this call off the guest's browser was that the house makes it, so a suite
# that reached it would be making it from a laptop several hundred times a run.
m.fetch_exchange_rates = _refuse(
    "Frankfurter",
    "the page reads cached rates; stand in for fetch_exchange_rates in the test")

# The French company register (16 Dec 2026), for the same reason again: free,
# no key, and the receipts' worker would ask it about every test shop. Off,
# so no other suite takes the step at all; and refused underneath, so a suite
# that turns it on must stand its own register in.
m.COMPANY_REGISTER_ON = False
m.company_register_fetch = _refuse(
    "the French company register",
    "set COMPANY_REGISTER_ON and stand in for company_register_fetch in the test")

# Anthropic, for the same reason texting is here and one the file already
# learned the hard way. Three routes build a real client - reading a supplier
# invoice, reading a menu, drafting a reply - and each is guarded only by
# `if not claude_configured()`, which is a conditional at the call site with a
# live module global behind it. That is the exact shape of the Stripe hole:
# stripe_enabled() returning False was doing all the work while stripe.api_key
# stayed real through every run.
#
# ANTHROPIC_API_KEY is not set today, so nothing could go out this morning.
# That is the argument for doing it now rather than against it - it is on the
# owner's list to set, and the moment it is, a run that reaches any of those
# three would spend money and hand a supplier's invoice, or a guest's email, to
# a third party. Blocked before there is anything to leak.
m.ANTHROPIC_API_KEY = None

# And the camera roll's vision call by name, not only by the key. This file
# argues two paragraphs up that a live module global behind a call-site
# conditional is exactly how the Stripe hole survived every run, so a new
# third-party call written the same afternoon gets the same treatment rather
# than an exception for being new. It is also the one that would be reached
# in bulk: assessing a card is four hundred requests, not one.
REAL_ASSESS_MEDIA = m.assess_media_with_claude
m.assess_media_with_claude = _refuse(
    "Anthropic, to look at a photograph",
    "stand in for assess_media_with_claude in the test; a card is four "
    "hundred frames and each one is a paid request")

# And the receipt reader, added the same afternoon and blocked for the same
# reason. A scanner on a desk at the house is a bulk source by design: a
# morning of receipts is a morning of paid requests, and the suite runs
# against a COPY OF THE REAL expenses table, so "it would only read test
# data" is never true in here.
REAL_READ_RECEIPT = m.read_receipt
m.read_receipt = _refuse(
    "Anthropic, to read a receipt",
    "stand in for read_receipt in the test; a scanner feeds these in bulk "
    "and each one is a paid request")
# Its sibling for a photograph of several receipts at once (9 Dec 2026), the
# same paid request with a box round each.
m.read_receipts_in_photo = _refuse(
    "Anthropic, to find the receipts in a photograph",
    "stand in for read_receipts_in_photo in the test; each one is a paid request")

# Browser push, for the same reason and at the same stage as the two above.
# A staff member who turns notifications on has handed us an endpoint at a
# browser vendor's push service and a key to sign for it, and notify_user
# reads those straight out of push_subscriptions — which, in here, is a copy
# of the REAL table. There are no rows in it today; that is the argument for
# blocking it now rather than the argument against, because the first person
# to enable it on their phone would otherwise start receiving a test run.
m.webpush = _refuse(
    "the browser push service",
    "stand in for notify_user in the test; a push goes to somebody's real phone")
m.anthropic.Anthropic = _refuse(
    "the Anthropic API",
    "every call costs money and ships the document off this machine; stand in "
    "for the helper the route calls, not for claude_configured")

# The photograph mirror. This one needs no key and costs nothing, which is the
# category that gets left out -- the same argument as the weather, and it is
# worse here: a run that reached it would pull ninety-three images down and
# write them to the data volume as a side effect of testing a coverage figure.
m.fetch_one_image = _refuse(
    "the Squarespace CDN",
    "stand in for fetch_one_image in the test; a real run downloads 93 images")
# Receipts from a phone (9 Dec 2026). Their OneDrive filing goes through one
# function so it can be stood in by name: a run that reached it would file a
# test photograph in the house's real OneDrive, beside the real receipts.
REAL_ONEDRIVE_REQUEST = m.onedrive_request
m.onedrive_request = _refuse(
    "Microsoft, to file a receipt on OneDrive",
    "stand in for onedrive_request in the test")
# Their bank-line read runs on a thread of its own from the button; a suite
# runs it in the request, with Pennylane stood in. And no pause between
# Pennylane requests: nothing in here is Pennylane.
m.RECEIPT_SYNC_IN_BACKGROUND = False
m.PENNYLANE_MIN_GAP = 0
# A campaign queued by a route is sent by a thread started from that route,
# which in a test would be sending in the background while the suite reads the
# result. A suite sends the queue itself, with send_queued_campaigns() below.
m.CAMPAIGN_DRAIN_ON_SEND = False
# The What's On reader reads three tourism sites every night: a suite hands it
# pages through run_whats_on_reader_job(fetch=...) instead.
m.whats_on_fetch = _refuse(
    "the tourism sites What's On reads",
    "pass fetch= to run_whats_on_reader_job with the pages the test needs")

# Meta, which is the newest of these and the one with the loudest failure.
# publish_social_post puts a photograph and a caption on the house's real
# Instagram and its real Page, and the copied database is full of real posts
# with real captions on them -- a run that reached it would not cost money, it
# would PUBLISH. There is no undo for that beyond deleting it afterwards and
# hoping nobody was looking.
#
# Stood down at meta_request rather than at meta_configured, for the reason
# the Stripe hole taught this file: a conditional at the call site with a live
# credential behind it is one `if` away from going out.
m.meta_request = _refuse(
    "the Meta Graph API",
    "a real call PUBLISHES to the house's Instagram and Page; stand in for "
    "meta_request in the test, not for meta_configured")

# Tuya, the cloud behind the front door's lock. Of everything here this is the
# one whose mistake is physical: a run that reached it would OPEN THE HOUSE'S
# FRONT DOOR, with nobody there, as many times as a suite pressed the button.
# The credentials are cleared as well, and it is stood down at tuya_request --
# the one function every call goes through -- rather than at tuya_configured,
# for the reason the Stripe hole taught this file.
m.TUYA_ACCESS_ID = m.TUYA_ACCESS_SECRET = None
m.tuya_request = _refuse(
    "Tuya, the front door's cloud",
    "a real call OPENS THE FRONT DOOR; stand in for tuya_request in the test")

# Cloudflare Turnstile, the contact forms' human check. No keys exist yet, and
# that is the argument for blocking it now: the day the owner adds them to
# .env, every run would ask Cloudflare about every enquiry a suite posts, and
# would fail on an aeroplane. Keys cleared, so the forms work as they do
# without them; a suite testing the switch stands both in for a few lines.
m.TURNSTILE_SITEKEY = m.TURNSTILE_SECRET = ""
m.turnstile_siteverify = _refuse(
    "Cloudflare Turnstile",
    "stand in for turnstile_siteverify in the test")

# GitHub, asked every quarter of an hour where main is. It only reads, which is
# the category that gets left out -- and a suite that reached it would spend the
# token's hourly allowance from a laptop and pass or fail on what was pushed
# that afternoon. Token cleared, stood down at github_request (the one way out),
# and the deployed commit taken away, so no suite is a Railway deployment
# unless it says so by setting the variable itself.
m.GITHUB_READ_TOKEN = ""
# Kept, as the Pennylane one is, so the suite can run the real one with urlopen
# stood in underneath it: the headers and the refusals are the request's own.
REAL_GITHUB_REQUEST = m.github_request
m.github_request = _refuse(
    "GitHub", "stand in for github_request in the test")
os.environ.pop("RAILWAY_GIT_COMMIT_SHA", None)

# Proof, rather than the assumption this file used to make. Each of these was
# true only by accident of what happens to be in .env on one machine.
assert not m.turnstile_enabled(), "Turnstile has keys under test"
assert m.turnstile_siteverify.__name__ == "_blocked", (
    "the Turnstile check is not blocked under test")
assert not m.stripe_enabled(), "Stripe is still enabled under test"
assert not getattr(m.stripe, "api_key", None), (
    "stripe.api_key still holds a real key — app.py wired it in at import and "
    "blanking STRIPE_SECRET_KEY afterwards does not undo that")
assert not m.PENNYLANE_API_TOKEN, "the live Pennylane token is still set under test"
assert not m.sms_enabled(), "a texting provider is configured under test"
assert not m.whatsapp_enabled(), "a WhatsApp sender is configured under test"
assert m.fetch_exchange_rates.__name__ == "_blocked", (
    "the exchange rate fetch is not blocked under test")
assert m.fetch_weather.__name__ == "_blocked", (
    "the weather fetch is not blocked under test — it needs no key and costs "
    "nothing, which is why it is the one that gets forgotten")
assert m.fetch_forecast.__name__ == "_blocked", (
    "the forecast fetch is not blocked under test")
assert m.webpush.__name__ == "_blocked", (
    "the browser push send is not blocked under test")
assert m.company_register_fetch.__name__ == "_blocked" and not m.COMPANY_REGISTER_ON, (
    "the company register can still be reached under test")
assert m.fetch_one_image.__name__ == "_blocked", (
    "the photograph mirror is not blocked under test — it needs no key, which "
    "is why it is the kind that gets forgotten")
assert m.read_receipt.__name__ == "_blocked", (
    "the receipt reader is not blocked under test — a scanner feeds these in "
    "bulk and the suite reads a copy of the real expenses table")
m.read_receipts_in_pdf = _refuse(
    "Anthropic, to find the receipts in a PDF",
    "stand in for read_receipts_in_pdf in the test; each one is a paid request")
assert m.read_receipts_in_pdf.__name__ == "_blocked", (
    "the receipt PDF reader is not blocked under test")
assert m.read_receipts_in_photo.__name__ == "_blocked", (
    "the receipt photograph reader is not blocked under test")
# Invoices from the inboxes (9 Dec 2026): the sorter that asks whether an
# email holds an invoice is a paid request for every email in a mailbox, and
# the reading of the mail itself goes through Microsoft, whose credentials are
# cleared above -- asserted here as well, because a run that reached a real
# inbox would tag and move the house's real mail.
m.triage_invoice_mail = _refuse(
    "Anthropic, to sort an email for invoices",
    "stand in for triage_invoice_mail in the test; every email in a mailbox is a paid request")
assert m.triage_invoice_mail.__name__ == "_blocked", (
    "the invoice mail sorter is not blocked under test")
assert not m.graph_enabled() and m.get_graph_token() is None, (
    "Microsoft is reachable under test — the invoice reader would tag and move real mail")
# Files on a draft in a house inbox (11 Dec 2026) go up in pieces to an
# address Microsoft hands back, which needs no token -- so clearing the
# credentials above is not what keeps a run off it. Stood down by name;
# tests/_graph_double.py plays the upload session in its place.
REAL_GRAPH_PUT_BYTES = m._graph_put_bytes
m._graph_put_bytes = _refuse(
    "Microsoft, to upload a file onto a draft",
    "use tests/_graph_double.FakeGraph, which plays the upload session")
assert m._graph_put_bytes.__name__ == "_blocked", (
    "the draft upload is not blocked under test — its address needs no token")
assert m.onedrive_request.__name__ == "_blocked" and not m.onedrive_configured(), (
    "the OneDrive filing is not blocked under test, or its credentials are "
    "still set — a run would file test photographs among the real receipts")
assert m.assess_media_with_claude.__name__ == "_blocked", (
    "the camera roll's vision call is not blocked under test — assessing one "
    "card is four hundred paid requests, and the suite reads a copy of the "
    "real database")
assert not m.claude_configured(), (
    "ANTHROPIC_API_KEY is still set under test — app.py read it into a module "
    "global at import, and _load_dotenv puts the environment variable back, so "
    "clearing os.environ before the import does not undo it")
assert m.meta_request.__name__ == "_blocked", (
    "the Meta Graph call is not blocked under test — reaching it would post "
    "to the house's real Instagram, not merely spend money")
assert m.tuya_request.__name__ == "_blocked" and not m.tuya_configured(), (
    "the Tuya call is not blocked under test — reaching it would open the "
    "house's front door")
assert m.github_request.__name__ == "_blocked" and not m.GITHUB_READ_TOKEN, (
    "the GitHub call is not blocked under test, or its token is still set")
assert not m.running_commit(), (
    "RAILWAY_GIT_COMMIT_SHA is set under test, so every suite would be checking a "
    "deployment against main")
assert not (m.email_enabled() or m.resend_enabled()), (
    "an email provider is configured under test — a run would send real mail "
    "to the real guest addresses in the copied database")

# ---------------------------------------------------------------------------
# ONE DAY FOR THE WHOLE RUN.
#
# On 22 October 2026 twelve checks went red on a main nobody had touched, and
# test_booking_page crashed. Not one of them was a fault in the code. Each test
# reached its dates by counting days from today, and today had moved onto
# something whose date is fixed -- the Immersive Artisan Workshops holding the
# house from the 23rd, Noël at Gudanes over 5-9 December -- so the house
# refused the booking, as it should, and the test read the refusal as a bug.
# The same suites had passed the week before. A check whose answer depends on
# the day it is run teaches people to run it again until it passes.
#
# So the suite runs on one day, whatever the calendar on the wall says:
# Thursday 22 October 2026, from ten in the morning at the house, the day the
# whole suite was last green on both databases. GUDANES_TEST_TODAY moves it
# (an ISO date). That is also how to go looking for the next of these on
# purpose: run the booking suites on a few other days, and anything whose
# answer changes is counting days -- found before the calendar finds it.
#
# THE DAY IS PINNED, THE CLOCK STILL RUNS. Every reading is the real clock
# moved by one fixed amount, so a run starts at 10:00 and a 45-minute run ends
# at 10:45 on the same day. A stopped clock would be wrong here: every row a
# run writes would carry the same created_at, and "newest first" is ORDER BY
# created_at all over this app.
#
# BEFORE init_db(), because a fresh seed places some of what it writes from
# today (the default opening, six weeks out) beside ateliers whose dates are
# fixed. Seeded after the pin, the two stay where they were on the day this
# was set -- and those two drifting past each other is exactly what broke.
#
# THE TESTS' CLOCK AS WELL AS THE APP'S. 211 suites read the time themselves,
# datetime.now(timezone.utc) 455 times and datetime.now(m.LOCAL_TZ) 64, to
# stamp the rows they insert and to work out the dates they ask about. Pin
# only app.py's and on any day but the pinned one the suite and the app
# disagree about what day it is, which is this failure made worse. So the
# stdlib's datetime module hands out the same pinned classes from here on,
# and every suite imported after this gets them from its own
# `from datetime import datetime`. Modules imported before keep what they
# have, which is why app.py's own names are replaced as well, and the script
# being run directly is caught at the bottom of this block.
#
# A pinned class only ever makes REAL datetimes: __new__ hands back the stdlib
# type, so a stamp is indistinguishable from any other and sqlite3 adapts it as
# before. The metaclass makes isinstance() say yes to a real one --
# house_date() asks `isinstance(stamp, datetime)`, and a real datetime failing
# that check would be parsed as though it were a string.
#
# The suites that move the clock themselves (test_house_day, test_service_day,
# test_extras_at_booking and others) subclass m.datetime and put back what
# they found, so they now step off this day and back onto it.
#
# NOT PINNED, on purpose: time.time(), which the form timer, the signatures and
# the rate limits use to count elapsed seconds and which must therefore be
# real; SQLite's own 'now', which stamps the changes log (read by id, never by
# day); and the browser's clock in the headless-Chrome suites.
import datetime as _stdlib_datetime  # noqa: E402

_REAL_DATETIME = _stdlib_datetime.datetime
_REAL_DATE = _stdlib_datetime.date
_UTC = _stdlib_datetime.timezone.utc

PINNED_DAY = _REAL_DATE.fromisoformat(
    os.environ.get("GUDANES_TEST_TODAY") or "2026-10-22")
PINNED_START = _REAL_DATETIME(PINNED_DAY.year, PINNED_DAY.month, PINNED_DAY.day,
                              10, 0, tzinfo=m.LOCAL_TZ)
_CLOCK_SHIFT = PINNED_START - _REAL_DATETIME.now(_UTC)


class _RealOnesCount(type):
    """isinstance(x, datetime) stays true of the real thing."""

    def __instancecheck__(cls, obj):
        return isinstance(obj, cls._real)

    def __subclasscheck__(cls, sub):
        return issubclass(sub, cls._real)


class PinnedDatetime(_REAL_DATETIME, metaclass=_RealOnesCount):
    _real = _REAL_DATETIME

    def __new__(cls, *args, **kwargs):
        return _REAL_DATETIME(*args, **kwargs)

    @classmethod
    def now(cls, tz=None):
        moment = _REAL_DATETIME.now(_UTC) + _CLOCK_SHIFT
        return moment.astimezone(tz) if tz else moment.astimezone().replace(tzinfo=None)

    @classmethod
    def utcnow(cls):
        return (_REAL_DATETIME.now(_UTC) + _CLOCK_SHIFT).replace(tzinfo=None)

    @classmethod
    def today(cls):
        return cls.now()


class PinnedDate(_REAL_DATE, metaclass=_RealOnesCount):
    _real = _REAL_DATE

    def __new__(cls, *args, **kwargs):
        return _REAL_DATE(*args, **kwargs)

    @classmethod
    def today(cls):
        return PinnedDatetime.now().date()


m.datetime, m.date = PinnedDatetime, PinnedDate
_stdlib_datetime.datetime, _stdlib_datetime.date = PinnedDatetime, PinnedDate
# `python tests/test_x.py` runs the suite as __main__, and most of them import
# datetime a line or two before they import this file.
_main = sys.modules.get("__main__")
for _name, _real, _pinned in (("datetime", _REAL_DATETIME, PinnedDatetime),
                              ("date", _REAL_DATE, PinnedDate)):
    if getattr(_main, _name, None) is _real:
        setattr(_main, _name, _pinned)
del _main, _name, _real, _pinned

# Proved, as the stood-down providers are above. Every one of these is a way
# the pin could be installed and still not hold.
assert m.house_today() == PINNED_DAY, (
    f"the app thinks today is {m.house_today()}, not the pinned {PINNED_DAY}")
assert m.house_today_iso() == PINNED_DAY.isoformat()
assert m.service_day() == PINNED_DAY, (
    "the till's day is not the pinned day -- the run must start after the "
    f"{m.POS_SERVICE_ROLLOVER_HOUR}:00 rollover")
assert abs(m.datetime.now(m.timezone.utc) - PINNED_START) < _stdlib_datetime.timedelta(minutes=1), (
    "the app's clock does not start at the pinned moment")
try:
    _as_a_moment = m.house_date(_REAL_DATETIME.now(_UTC) + _CLOCK_SHIFT)
except TypeError:
    _as_a_moment = None
assert _as_a_moment == PINNED_DAY, (
    "house_date() does not take a real datetime as a moment -- isinstance() "
    "against the pinned class is saying no")
del _as_a_moment
assert type(m.datetime(2026, 1, 1)) is _REAL_DATETIME and type(m.date(2026, 1, 1)) is _REAL_DATE, (
    "the pinned classes are making instances of themselves, not real dates")
from datetime import date as _suite_date, datetime as _suite_datetime  # noqa: E402
# date.today() is the day where the MACHINE is, which may be either side of
# the house's at ten in the morning -- hence a day's slack, and only there.
assert (_suite_datetime.now(m.LOCAL_TZ).date() == PINNED_DAY
        and abs((_suite_date.today() - PINNED_DAY).days) <= 1), (
    "a suite importing datetime after this line would read the real clock")
del _suite_date, _suite_datetime

# On a machine with no database — a fresh clone, or CI — there is nothing to
# copy, and importing app.py does not create the schema: init_db() only runs
# under `python app.py` or wsgi.py. Without this, eight of nine suites died on
# "no such table: users", which would make the suite useless as a gate on
# exactly the checkout a deploy is built from.
#
# Nothing above may open a connection first. init_db() decides whether to seed
# the owner account from whether the file exists, and sqlite3.connect CREATES
# it — so a single probe query beforehand makes a fresh database look
# established, and the suite then dies on "no owner in the test database".
# Idempotent either way, and on a copied database it usefully applies any
# migration that copy predates.
m.init_db()

# WRITE TO GUESTS, PINNED ON. The copy is of a house that may have the switch
# either way -- it was off on 9 October 2026, the house not being live -- and a
# suite about WhatsApp, or the texting page, or a test deployment's redirect,
# must not pass or fail on how somebody left a switch on another machine. That
# is the .env argument at the top of this file, for a setting rather than a
# key. The suites about the switch set it themselves and put it back.
_pin = sqlite3.connect(SCRATCH_DB)
_pin.execute("INSERT INTO app_settings (key, value) VALUES ('guest_mail_live', '1') "
             "ON CONFLICT(key) DO UPDATE SET value = excluded.value")
_pin.commit()
_pin.close()
del _pin

assert m.DB_PATH == SCRATCH_DB, (
    f"tests would have run against {m.DB_PATH} — refusing. "
    "The GUDANES_DB_PATH override in app.py is missing or was overwritten."
)

assert m.UPLOAD_DIR == SCRATCH_UPLOADS, (
    f"tests would have written uploads into {m.UPLOAD_DIR} — refusing. "
    "The GUDANES_UPLOAD_DIR override in app.py is missing or was overwritten."
)

assert m.OCCASION_FILES_DIR == SCRATCH_OCCASION_FILES, (
    f"tests would have written menus into {m.OCCASION_FILES_DIR} — refusing. "
    "The GUDANES_OCCASION_FILES_DIR override in app.py is missing or was overwritten."
)

assert m.MIRROR_DIR == SCRATCH_MIRROR, (
    f"tests would have written into {m.MIRROR_DIR} — refusing. That directory "
    "holds the only copy of the site's photographs."
)


# Which endpoints the suite actually reaches. Measured rather than asserted,
# because "we have tests" is not the same claim as "this page is tested", and
# only one of them is checkable. run.py prints the gap at the end.
EXERCISED = set()

# And which of those actually ANSWERED. before_request fires before the view
# runs, so EXERCISED alone counts the knock rather than the reply: a page a
# test only ever got a 403 or a login redirect from would be counted as
# covered. RENDERED is filled after the view has produced something.
RENDERED = set()

# What each endpoint actually replied, kept so the report can say WHY a page
# counts as unanswered. A name on its own does not tell a missing test from a
# mistake in the measure.
ANSWERS = {}

# Turned away at the door. A plain 302 is not on this list -- post-redirect-get
# is how most forms here answer, and calling that a refusal would erase real
# coverage. A redirect to the login page is a refusal, and it is checked by
# where it points rather than by its code.
# 400 belongs here for the same reason 403 does: it is the app saying no.
_REFUSAL_CODES = {400, 401, 403, 404, 405, 500, 502, 503}

# PAGES WHOSE SUCCESS IS BAD NEWS, AND THE ONE THING THAT UN-NAMES THEM.
#
# The flash rule below reads an "error" category as the app refusing. That is
# right for a form and wrong for a page that exists to deliver bad news: there
# the error flash is the page working, and there is no second branch to miss.
#
# logout was the first of these. Its success IS a redirect to the login page,
# so the redirect rule above would call the only thing it does a refusal. The
# three Stripe cancel routes are the same shape: Stripe returns a guest who
# abandoned checkout, the route says nothing was booked, and sends them back.
# One branch, already driven -- test_abandoned_checkout takes the room_id
# path, test_payments the room and restaurant ones, test_public_writes the
# workshop one with a real manage token.
#
# The alternative was flashing "success" at a guest whose payment just failed.
# That buys a coverage tick and costs the guest a green tick on bad news, so
# the name is written down here instead, with why.
#
# CHECKED BOTH WAYS, like COVERAGE_KNOWN_GAPS. An exemption is a claim that a
# page has no success branch, and a claim that goes stale quietly is the whole
# failure this file exists to stop. So the moment one of these flashes
# success, it is recorded and run.py reds until the name comes off.
_SUCCESS_IS_BAD_NEWS = {
    "logout": "its success IS a redirect to the login page",
    "stripe_cancel": "tells a guest their room payment was cancelled",
    "restaurant_stripe_cancel": "the same, for a table",
    "workshop_stripe_cancel": "the same, for a place on an atelier",
}

# Names above that turned out to have a success branch after all.
EXEMPTION_OUTGROWN = set()

# What each answer FLASHED, which is the only thing that separates a form
# that worked from one that was refused. Both answer 302 back to a page, so
# the status code cannot tell them apart -- but every one of the app's 742
# flashes carries a category, and there are only two of them in the whole
# file. The app already says which happened, on every form, every time.
def _flash_categories():
    """The categories flashed by THIS request, not ones left over.

    A flash survives until something renders it, so a redirect chain can
    carry one request's message into the next request's bookkeeping. Read as
    a delta against what was already there.
    """
    from flask import g as _g, session as _sess
    before = getattr(_g, "_flash_mark", 0)
    return {c for c, _msg in list(_sess.get("_flashes", []))[before:]}


@m.app.before_request
def _record_endpoint():          # pragma: no cover - bookkeeping, not behaviour
    from flask import g as _g, session as _sess
    _g._flash_mark = len(_sess.get("_flashes", []))
    if request.endpoint:
        EXERCISED.add(request.endpoint)


@m.app.after_request
def _record_answer(response):    # pragma: no cover - bookkeeping, not behaviour
    if not request.endpoint:
        return response
    code = response.status_code
    where = (response.headers.get("Location") or "").split("?")[0]
    ANSWERS.setdefault(request.endpoint, set()).add(
        (request.method, code, where[-40:]))

    said = _flash_categories()
    refused = code in _REFUSAL_CODES
    if code in (301, 302, 303, 307, 308):
        trimmed = where.rstrip("/")
        refused = trimmed.endswith("/login") or trimmed == "/login"
    # The app declined and said so. A form that answers "Enter both dates"
    # has tested the sentence, not the booking -- and every route in here
    # answers an empty post exactly that way, which is why almost every POST
    # counted as covered on the strength of tests/test_empty_form_crashes
    # sweeping it and nothing else ever posting anything real.
    if "error" in said and "success" not in said:
        refused = True
        ANSWERS.setdefault(request.endpoint, set()).add(
            (request.method, code, "declined"))
    # A page whose only correct outcome is bad news, named with its reason in
    # _SUCCESS_IS_BAD_NEWS above. Named rather than handled by loosening the
    # rule, which would excuse every page that quietly sends people to log in
    # or quietly refuses and says so.
    if request.endpoint in _SUCCESS_IS_BAD_NEWS:
        refused = False
        # And the other direction: it just said something worked, so it has a
        # success branch and the exemption is now covering for it.
        if "success" in said:
            EXEMPTION_OUTGROWN.add(request.endpoint)

    if not refused:
        RENDERED.add(request.endpoint)
    return response


# ---------------------------------------------------------------------------
# A STORED MOMENT, ASKED ABOUT WITH A BARE DATE.
#
# Every *_at column holds an instant in UTC. Compared with '2026-09-01', the
# date is read as midnight UTC -- an hour or two into the house's day -- so
# whatever happened in that hour lands on the wrong side of the line: a shift
# started at half past midnight on the 1st paid in the month before, a refund
# issued then taken off the wrong month's takings.
#
# Reading the code for it found ten. Measuring found forty-nine, because the
# date is nearly always in a variable and only the running query knows what
# it held. So it is MEASURED, on every run: SQLite hands each statement over
# with its values filled in, and any that compares a *_at column with a bare
# date is recorded under the app.py function that asked. run.py names them at
# the end against its known list, in both directions.
BARE_DATE_SEEN = {}
_APP_FILE = os.path.abspath(m.__file__)
_BARE = r"'\d{4}-\d{2}-\d{2}'"
_BARE_DATE = [
    re.compile(r"\b((?:\w+\.)?\w+_at)\s*(?:>=|<=|>|<|=)\s*" + _BARE, re.I),
    re.compile(_BARE + r"\s*(?:>=|<=|>|<)\s*((?:\w+\.)?\w+_at)\b", re.I),
    re.compile(r"\b((?:\w+\.)?\w+_at)\s+BETWEEN\s+" + _BARE, re.I),
]


def _moment_against_date(sql):
    columns = {col.lower() for rx in _BARE_DATE for col in rx.findall(sql)}
    if not columns:
        return
    import traceback
    for frame in reversed(traceback.extract_stack()[:-1]):
        if os.path.abspath(frame.filename) == _APP_FILE:
            for col in columns:
                key = (frame.name, col)
                BARE_DATE_SEEN[key] = BARE_DATE_SEEN.get(key, 0) + 1
            return


_real_connect = sqlite3.connect


def _connect_watched(*args, **kwargs):
    conn = _real_connect(*args, **kwargs)
    conn.set_trace_callback(_moment_against_date)
    return conn


sqlite3.connect = _connect_watched


# ---------------------------------------------------------------------------
# A STORED MOMENT, CUT TO ITS FIRST TEN CHARACTERS IN A TEMPLATE.
#
# `stamp[:10]` reads UTC's day, so from midnight to 02:00 in the Ariege it
# prints yesterday. test_utc_slices greps the templates for it, but only on a
# name ending _at, and a moment is not always called that: the manual printed
# `last_updated[:10]` and the guest account `expires[:10]|date_short`, and
# the grep walked past both. What a value is called proves nothing. What it
# HOLDS does, and only the running page knows that.
#
# Jinja writes a slice as plain Python slicing, straight past
# environment.getitem, so there is no hook to wrap. This hands the app's
# environment a code generator that writes every slice as a call instead,
# which looks at the value, records the template and line when it cuts a
# moment to ten characters, and returns exactly what the slice would have.
# run.py names them at the end of a full run, both ways, as it does MOMENTS.
#
# A moment is what house_date() reads as one: a date and a time, taken as
# UTC when it carries no zone, since that is how the house stores them. One
# already in the house's own offset is left alone -- its first ten characters
# ARE the house's day. A plain date is not a moment, and slicing one is fine.
DAY_CUTS_SEEN = {}
_MOMENT_TEXT = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}")


def _cuts_a_moment_to_its_day(value, part):
    if not (isinstance(value, str) and isinstance(part, slice)):
        return False
    if part.start not in (None, 0) or part.stop != 10 or part.step not in (None, 1):
        return False
    if not _MOMENT_TEXT.match(value):
        return False
    when = m.parse_datetime_iso(value)
    return (when is not None
            and when.utcoffset() != when.astimezone(m.LOCAL_TZ).utcoffset())


def _watched_slice(value, part):
    if _cuts_a_moment_to_its_day(value, part):
        caller = sys._getframe(1)
        template = caller.f_globals.get("__jinja_template__")
        if template is not None:
            where = (template.name or "<string>",
                     template.get_corresponding_lineno(caller.f_lineno))
            DAY_CUTS_SEEN[where] = DAY_CUTS_SEEN.get(where, 0) + 1
    return value[part]


class _SliceWatchingCodeGenerator(jinja2.compiler.CodeGenerator):
    """Jinja's own code generator, except that a slice becomes a call."""

    def visit_Getitem(self, node, frame):
        if not isinstance(node.arg, jinja2.nodes.Slice):
            return super().visit_Getitem(node, frame)
        self.write("environment.watched_slice(")
        self.visit(node.node, frame)
        self.write(", slice(")
        for i, bound in enumerate((node.arg.start, node.arg.stop, node.arg.step)):
            if i:
                self.write(", ")
            if bound is None:
                self.write("None")
            else:
                self.visit(bound, frame)
        self.write("))")


m.app.jinja_env.watched_slice = _watched_slice
m.app.jinja_env.code_generator_class = _SliceWatchingCodeGenerator
if m.app.jinja_env.cache is not None:
    m.app.jinja_env.cache.clear()       # nothing compiled before this is watched
# Proved at import, as the stood-down providers are: a watcher that quietly
# failed to install would report a clean run over pages it never looked at.
_probe = m.app.jinja_env.from_string("{{ s[:10] }}")
assert "watched_slice" in m.app.jinja_env.compile("{{ s[:10] }}", raw=True), (
    "the template slice watcher is not installed")
assert _probe.render(s="2026-09-04T22:30:00+00:00") == "2026-09-04"
assert DAY_CUTS_SEEN.pop(("<string>", 1), 0) == 1, (
    "the template slice watcher did not see a moment cut to its day")
del _probe


def coverage_report():
    """(exercised, untested, by_area) for every page a person can open.

    Excludes the machinery nobody navigates to — static files, webhooks, the
    JSON polled by the nav badge — because counting those as untested pages
    would make the number less honest, not more.

    EXERCISED IS NOT THE MEASURE. A page counts here only if the view actually
    answered: a test that got a login redirect, a 403, or a 405 on a POST-only
    route reached the endpoint without testing anything, and counting that is
    how a coverage figure starts overstating. Anything reached but never
    answered is returned separately so run.py can name it rather than quietly
    fold it into either column.
    """
    skip_exact = {"static", "notifications_unread_count", "stripe_webhook"}
    pages = {}
    for rule in m.app.url_map.iter_rules():
        ep = rule.endpoint
        if ep in skip_exact or ep.startswith("static"):
            continue
        if "webhook" in ep:
            continue
        pages[ep] = str(rule)

    area_of = getattr(m, "ENDPOINT_AREA", {})
    by_area = {}
    for ep in sorted(pages):
        area = area_of.get(ep) or ("public/other")
        hit = ep in RENDERED
        entry = by_area.setdefault(area, {"hit": [], "miss": []})
        entry["hit" if hit else "miss"].append(ep)
    return set(pages) & RENDERED, set(pages) - RENDERED, by_area


def coverage_knocked_only():
    """Endpoints a test reached but never got an answer out of.

    Every one is a page the old figure counted as covered. Named rather than
    counted: "three pages are only ever refused" is a number nobody acts on,
    and the names say which.
    """
    skip_exact = {"static", "notifications_unread_count", "stripe_webhook"}
    pages = set()
    for rule in m.app.url_map.iter_rules():
        ep = rule.endpoint
        if ep in skip_exact or ep.startswith("static") or "webhook" in ep:
            continue
        pages.add(ep)
    return [(ep, sorted(ANSWERS.get(ep, ())))
            for ep in sorted((pages & EXERCISED) - RENDERED)]


# WHAT THE PUBLIC BOOKING FORMS NOW INSIST ON.
#
# PATCH_guest_details (7 October) made the guest's address required on /book
# and on the workshop registration, "as on Booking.com", and added an
# estimated arrival time to the room form. A post without them is refused,
# which is right -- and which turned every hand-written booking in this suite
# into a booking that never happened, failing thirty-eight checks and
# crashing four suites in ways that said nothing about the field that caused
# it.
#
# Kept here so the next required field is one line rather than a morning of
# grep. Spread into a post: data={..., **BOOKING_DETAILS}.
BOOKING_DETAILS = {
    "guest_address": "1 Rue de l'Eglise",
    "guest_city": "Chateau-Verdun",
    "guest_postcode": "09310",
    "guest_country": "France",
    "estimated_arrival_time": "16:00",
    # Required since 9 November 2026, as the page always said (PHONE_REQUIRED).
    "guest_phone": "+33 6 12 34 56 78",
}

# The registration asks for the address but not the arrival time.
WORKSHOP_DETAILS = {k: v for k, v in BOOKING_DETAILS.items()
                    if k != "estimated_arrival_time"}


def db():
    return m.get_db()


def send_queued_campaigns(conn=None):
    """Send every campaign letter waiting in the queue, now and all at once.

    What the automation thread does over days, for a suite that has queued a
    handful through a route and stood send_email in: no pace, no gap between
    letters, and the holds put aside -- the harness connects no provider, so
    asked, every send would wait for one. A suite testing the holds or the
    pace calls drain_campaign_queue itself."""
    own = conn is None
    conn = conn or m.get_db()

    def still_to_go():
        return conn.execute(
            "SELECT COUNT(*) FROM campaign_queue JOIN campaign_runs "
            "ON campaign_runs.send_id = campaign_queue.send_id "
            "WHERE campaign_queue.state = 'queued' AND campaign_runs.state = 'going'"
        ).fetchone()[0]
    try:
        # Run after run, as the thread would: a run stops at the first letter
        # the provider refuses, and the next run tries again.
        said, before = [], None
        while still_to_go() and still_to_go() != before:
            before = still_to_go()
            said.append(m.drain_campaign_queue(conn, budget=10 ** 6, sleep=None,
                                               mind_the_holds=False))
        return "; ".join(said)
    finally:
        if own:
            conn.close()


def keep_rows(conn, table, where, params=()):
    """Copy the rows a suite is about to rewrite, and return what puts them back.

    For state that is shared rather than tagged: the backup record is one row
    of history that every suite reading the owner home or the watch tasks sees.
    Three suites rewrote it and none put it back, and the fourth passed only
    because one of the three happened to run before it -- on its own it failed.
    Call the returned function in a `finally`, so an early return still
    restores. Rows go back with their own ids: the tables this is for are
    AUTOINCREMENT or keyed by name, so an id once deleted is never reissued.
    """
    rows = [dict(r) for r in conn.execute(f"SELECT * FROM {table} WHERE {where}", params)]

    def put_back():
        conn.execute(f"DELETE FROM {table} WHERE {where}", params)
        for r in rows:
            conn.execute(f"INSERT INTO {table} ({', '.join(r)}) "
                         f"VALUES ({', '.join('?' * len(r))})", tuple(r.values()))
        conn.commit()
    return put_back


def as_registered_for_vat(conn):
    """The house taken as registered for VAT, for a suite about the figures.

    The house is not registered until the owner ticks it on the rates page
    and says from when (vat_registered_from), and until then the VAT working
    has nothing to declare and a bill carries no VAT -- so a suite that sells
    something today and reads the working, or a bill's VAT, would find none,
    and be testing the switch rather than what it was written for. Ticks it,
    from 2020. Returns what puts both settings back; call it in a `finally`.
    """
    put_back = keep_rows(conn, "app_settings",
                         "key IN ('tax_vat_registered_from', 'tax_vat_registered')")
    for key, value in (("tax_vat_registered_from", "2020-01-01"), ("tax_vat_registered", "1")):
        conn.execute("""INSERT INTO app_settings (key, value) VALUES (?, ?)
                        ON CONFLICT(key) DO UPDATE SET value = excluded.value""", (key, value))
    conn.commit()
    return put_back


def write_guest_text(conn, kind, words="Bonjour {guest_name}. {manage_url}"):
    """Put the owner's wording in for one guest text, and return what takes it
    back out. Neither text has a default any more, so a suite that wants one
    sent has to write it first, the way the house does."""
    key = m.GUEST_TEXTS[kind]["setting"]
    put_back = keep_rows(conn, "app_settings", "key = ?", (key,))
    conn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES (?, ?)",
                 (key, words))
    conn.commit()
    return put_back


# The rows that say a backup left the building, as backup_age_hours() reads them.
# The app's own list, so a new kind of backup is cleared here too.
BACKUP_RECORD = m.BACKUP_TAKEN_SQL


# ---------------------------------------------------------------------------
# Reading a page the way a browser roughly would.
#
# Every booking test in this suite posts the field names the ROUTE expects,
# which is right for testing the route and proves nothing about the form. These
# read the form out of the rendered HTML instead, so a template that renames or
# drops a field fails the way it would for a guest.
#
# They live here rather than in the suite that first needed them because two
# suites need them now, and two copies of a parser is two things to keep in
# step. Stdlib html.parser: this app has no build step and no third-party HTML
# library, and a test is not a reason to acquire one.
# ---------------------------------------------------------------------------

class FormReader(HTMLParser):
    """Every <form> on a page, with the fields it actually renders.

    Deliberately forgiving about malformed markup: the job is to see roughly
    what a browser would, not to validate. test_links and the template checks
    own whether the markup itself is correct.
    """

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.forms = []
        self._open = None
        self._textarea = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form":
            self._open = {"action": a.get("action"),
                          "method": (a.get("method") or "get").lower(),
                          "id": a.get("id"), "fields": []}
            self.forms.append(self._open)
        elif self._open is not None and tag in ("input", "select", "textarea"):
            if not a.get("name"):
                return
            self._open["fields"].append({
                "tag": tag, "name": a["name"],
                "type": (a.get("type") or ("select" if tag == "select" else "text")).lower(),
                "value": a.get("value", ""), "required": "required" in a,
                "options": [],
            })
            if tag == "textarea":
                self._textarea = self._open["fields"][-1]
        elif self._open is not None and tag == "option" and self._open["fields"]:
            self._open["fields"][-1]["options"].append(a.get("value", ""))

    def handle_endtag(self, tag):
        if tag == "form":
            self._open = None
        elif tag == "textarea":
            self._textarea = None

    def handle_data(self, data):
        if self._textarea is not None:
            self._textarea["value"] = (self._textarea["value"] or "") + data


def forms_on(html):
    """Every form on a page, in document order."""
    p = FormReader()
    p.feed(html)
    return p.forms


def links_on(html, pattern):
    """Every href on the page matching a pattern, in document order."""
    return [h for h in re.findall(r'href="([^"]+)"', html) if re.match(pattern, h)]


def fill(form, answers):
    """What a browser would submit for this form, given answers by field name.

    Only fields the form RENDERS are sent. That is the whole point: if a route
    needs something the template never draws, nothing supplies it here either,
    and the submission fails the way it would for a guest.
    """
    data = {}
    for f in form["fields"]:
        name = f["name"]
        if f["type"] in ("submit", "button", "image", "reset"):
            continue
        if f["type"] in ("checkbox", "radio"):
            if name in answers:          # an unchecked box sends nothing at all
                data[name] = answers[name]
            continue
        if name in answers:
            data[name] = answers[name]
        elif f["type"] == "select":
            picks = [o for o in f["options"] if o]
            if picks:
                data[name] = picks[0]
        elif f["value"]:
            data[name] = f["value"]      # hidden fields, and anything prefilled
        elif f["required"]:
            data[name] = ""              # rendered, required, and unanswered
    return data


def visible_text(html):
    """The words a person can read on a RENDERED page, on one line.

    Scripts, styles and comments go, then the tags, then the entities are
    decoded -- so "Pay &amp; book" reads as it does on screen. Every tag
    becomes a space rather than nothing, or a <dt> runs into its <dd> and
    "Free cancellation" and "Up to 30 days" read as one word.
    """
    text = re.sub(r"(?is)<script.*?</script>|<style.*?</style>|<!--.*?-->", " ", html)
    text = htmllib.unescape(re.sub(r"<[^>]+>", " ", text))
    return " ".join(text.split())


def flashes(response):
    """The user-facing messages on a rendered page.

    Worth reading on failure: it tells apart 'the app broke' from 'the app
    correctly refused', which look identical from a status code alone.
    """
    html = response.get_data(as_text=True)
    return [" ".join(x.split())
            for x in re.findall(r'class="flash flash-\w+"[^>]*>(.*?)</div>', html, re.S)]


def contact_form_fields(seconds_ago=60):
    """What a person's post to /contact carries besides their answers: the
    honeypot left empty, and the moment the form was drawn, a minute ago.

    Without these a post is a machine's and is turned away quietly -- thanked,
    and nothing saved -- so a suite that forgot them would read as a form
    that saves nothing, not as a forgotten field."""
    return {m.BOT_HONEYPOT_FIELD: "", m.BOT_STAMP_FIELD: form_stamp(seconds_ago)}


def form_stamp(seconds_ago=60):
    """A drawn-at stamp for a public form, signed as bot_guard() signs one."""
    ts = str(int(time.time() - seconds_ago))
    return f"{ts}.{m._form_stamp_signature(ts)}"


def ensure_owner():
    """An owner to act as, created if the database has none.

    app.py decides whether to bootstrap the first owner with
    `fresh = not os.path.exists(DB_PATH)`. The scratch copy always exists by
    the time the app imports, so a SOURCE database that has a schema but no
    owner produces a test database with no owner either -- and every suite
    then dies on `clients()` with "no owner", which says nothing about why.

    That is not hypothetical. A single `python -c "import app"` run outside
    this harness creates an empty gudanes_hr.db in the working tree, and from
    then on every test run in that clone copies it and fails the same way.
    Rather than depend on nobody ever doing that, make the owner a thing the
    harness guarantees, exactly as it already does for the employee below.
    """
    conn = db()
    try:
        row = conn.execute(
            "SELECT id, name FROM users WHERE role='owner' ORDER BY id LIMIT 1").fetchone()
        if row:
            return row
        from werkzeug.security import generate_password_hash
        conn.execute(
            """INSERT INTO users (email, password_hash, role, name, job_role, status, created_at)
               VALUES (?, ?, 'owner', 'Test Owner', 'Owner', 'active', ?)""",
            ("test.owner@example.invalid",
             generate_password_hash(secrets_token()), datetime_now()),
        )
        conn.commit()
        return conn.execute(
            "SELECT id, name FROM users WHERE email = 'test.owner@example.invalid'"
        ).fetchone()
    finally:
        conn.close()


def ensure_employee():
    """An employee to act as, created if the database has none.

    A fresh database seeds only the owner, so on CI — or any clean clone —
    every suite that needs a second person had nothing to use and crashed.
    Borrowing whatever employee happens to exist is also how suites end up
    depending on each other's leftovers.
    """
    conn = db()
    try:
        row = conn.execute(
            "SELECT id, name FROM users WHERE role='employee' ORDER BY id LIMIT 1").fetchone()
        if row:
            return row
        from werkzeug.security import generate_password_hash
        conn.execute(
            """INSERT INTO users (email, password_hash, role, name, job_role, status, created_at)
               VALUES (?, ?, 'employee', 'Test Employee', 'General', 'active', ?)""",
            ("test.employee@example.invalid",
             generate_password_hash(secrets_token()), datetime_now()),
        )
        conn.commit()
        return conn.execute(
            "SELECT id, name FROM users WHERE email = 'test.employee@example.invalid'"
        ).fetchone()
    finally:
        conn.close()


def ensure_room(min_occupancy=1):
    """A bookable room that sleeps at least min_occupancy, created if none does.

    The size is a parameter because the ROOMS ARE LIVE DATA. This used to
    hand back the first active room and leave the caller to hope: the
    house-capacity suite took it with the note "Tour Nord Suite, sleeps 4",
    and when the catalogue was renamed the first active room became one that
    sleeps 2 -- so that suite started failing on the room's own limit before
    it reached the house limit it was written to test. It stayed green in the
    whole run, because something earlier happened to leave things in a state
    that suited it, which is a green belonging to another suite.

    The default is what it always returned, so nothing that does not care
    changes.
    """
    conn = db()
    try:
        row = conn.execute(
            "SELECT id, name FROM rooms WHERE active=1 AND "
            "COALESCE(max_occupancy, 0) >= ? ORDER BY id LIMIT 1",
            (min_occupancy,)).fetchone()
        if row:
            return row
        # rooms has no created_at — it is not a log, it is a catalogue.
        name = "Test Room" if min_occupancy <= 4 else f"Test Room {min_occupancy}"
        conn.execute(
            """INSERT INTO rooms (name, export_token, active, max_occupancy,
               price_per_night, sort_order) VALUES (?, ?, 1, ?, 250.0, 99)""",
            (name, secrets_token(), max(4, min_occupancy)),
        )
        conn.commit()
        return conn.execute(
            "SELECT id, name FROM rooms WHERE name = ?", (name,)).fetchone()
    finally:
        conn.close()


def free_window(room_id, nights, after_days=30, clear_of_ateliers=False,
                clear_of_rate_overrides=False):
    """The first arrival from today+after_days with `nights` genuinely free.

    ASKED, NOT COUNTED, and that is the whole point. A suite that writes
    `house_today() + timedelta(days=40)` is not choosing a date, it is
    choosing an OFFSET -- and what sits at that offset changes every day the
    calendar moves, because the seeded ateliers are placed relative to today
    as well. Both then drift, at different speeds, until one lands on the
    other.

    That is exactly what happened: two suites picked +40 days, an atelier was
    seeded across the same window, and the booking they posted was refused
    with "those dates are held for a workshop". Nothing about either suite had
    changed. The calendar had. Four checks went red on a morning when nobody
    had touched the code they test, which is the worst kind of red there is --
    it teaches people that a failure means nothing.

    `clear_of_ateliers` is for suites that assert what is ON during a stay: a
    seeded atelier overlapping the window is not a bug, it is another atelier,
    and a test that says "nothing else is offered" needs a window with nothing
    else in it.

    `clear_of_rate_overrides` is the same argument about MONEY, and it is the
    half that free-and-available does not cover. A seasonal rate sitting over
    the window leaves the nights perfectly bookable and silently changes what
    they cost, so a suite that writes its expected figures as "two nights at
    200" needs nights the rate card alone prices. One night of margin past the
    stay is included, because a suite that extends a booking buys the night
    after it too. Ask for this rather than hardcoding a total the calendar can
    move out from under: test_price_agreed read 400 and was handed 1199.
    """
    from datetime import timedelta
    conn = db()
    try:
        day = house_today() + timedelta(days=after_days)
        for _ in range(900):
            end = day + timedelta(days=nights)
            with m.app.test_request_context("/"):
                ok, _why = m.is_range_available(conn, room_id, day, end)
            if ok and clear_of_ateliers:
                clash = conn.execute(
                    """SELECT 1 FROM workshop_sessions
                        WHERE start_date < ? AND end_date >= ? LIMIT 1""",
                    (end.isoformat(), day.isoformat())).fetchone()
                ok = not clash
            if ok and clear_of_rate_overrides:
                # `end` rather than the last night, so the margin night counts.
                priced = conn.execute(
                    """SELECT 1 FROM room_rate_overrides
                        WHERE room_id = ? AND start_date <= ? AND end_date >= ?
                        LIMIT 1""",
                    (room_id, end.isoformat(), day.isoformat())).fetchone()
                ok = not priced
            if ok:
                return day
            day += timedelta(days=1)
    finally:
        conn.close()
    raise AssertionError(
        "no free %d-night window for room %s within 900 days" % (nights, room_id))


def secrets_token():
    import secrets
    return secrets.token_urlsafe(16)


def datetime_now():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()


STANDING_MENU = "ZTEST A standing dinner menu"


def standing_menu(conn):
    """A built Dinner at Gudanes menu any suite can give an occasion: since 27
    November 2026 a dinner cannot go on sale without a menu. One course, made
    once per run's database and reused."""
    row = conn.execute("SELECT id FROM dinner_menus WHERE name = ?", (STANDING_MENU,)).fetchone()
    if row:
        conn.execute("UPDATE dinner_menus SET status = 'active' WHERE id = ?", (row["id"],))
        conn.commit()
        return row["id"]
    now = datetime_now()
    menu_id = conn.execute(
        "INSERT INTO dinner_menus (name, price, wine_included, service_time, created_at, updated_at) "
        "VALUES (?, 65, 1, '19:30', ?, ?)", (STANDING_MENU, now, now)).lastrowid
    conn.execute(
        "INSERT INTO dinner_menu_courses (menu_id, position, course_fr, course_en, dish_fr, dish_en, "
        "origin_fr, origin_en, country_fr, country_en, allergens, fait_maison) "
        "VALUES (?, 0, 'Plat', 'Main course', 'Truite de l’Ariège, beurre blanc', "
        "'Ariège trout, beurre blanc', 'Truite', 'Trout', 'France', 'France', 'fish,milk', 1)", (menu_id,))
    conn.commit()
    return menu_id


def give_menu(conn, occ_id):
    """The standing menu, as an occasion's menu for all its nights."""
    conn.execute("UPDATE stay_occasions SET dinner_menu_id = ? WHERE id = ?", (standing_menu(conn), occ_id))
    conn.commit()


def library_dish(conn):
    """A dish in the menus' library (27 Nov 2026), for a page that shows one:
    the standing menu's dish, put there once per run's database."""
    standing_menu(conn)
    dish = "Truite de l’Ariège, beurre blanc"
    row = conn.execute("SELECT id FROM dinner_dishes WHERE dish_fr = ?", (dish,)).fetchone()
    if row:
        return row["id"]
    dish_id = conn.execute(
        "INSERT INTO dinner_dishes (dish_fr, dish_en, origin_fr, origin_en, country_fr, country_en, allergens, "
        "fait_maison, uses, updated_at) VALUES (?, 'Ariège trout, beurre blanc', 'Truite', 'Trout', 'France', "
        "'France', 'fish,milk', 1, 1, ?)", (dish, datetime_now())).lastrowid
    conn.commit()
    return dish_id


def house_today():
    """What day it is AT THE HOUSE.

    Not date.today(), which is the day on whatever machine is running the
    tests. The Ariege and a developer's laptop disagree for part of every
    day, and two suites went red at midnight because of it -- asking about
    "today" while the app answered about a different one.

    Every date this app cares about is a French calendar date. A suite
    built on the local clock is testing where the developer is sitting.

    Delegates rather than repeating the expression: app.py now has one
    definition of what day it is here, and a suite that spelled it out again
    could drift from the thing it is meant to be checking. It still answers
    to a frozen clock, because house_today() reads m.datetime too.
    """
    return m.house_today()


def _signed_in_like_the_app(original):
    """A test that puts user_id in a session signs that person in, so it gets
    what sign_in_session gives a real sign-in: the account's generation of
    sign-ins at that moment (28 Nov 2026).

    Without it every test session carried none and read as 0, and the first
    suite to change or reset somebody's password moved that person on to 1 --
    after which every later suite's client for them was signed out, and the
    run filled with redirects to /login from pages that work. The app is not
    loosened to suit the tests: a session it did not sign in still has to match.
    A test that sets "epoch" itself keeps what it set.
    """
    from contextlib import contextmanager

    @contextmanager
    def session_transaction(self, *args, **kwargs):
        with original(self, *args, **kwargs) as sess:
            yield sess
            uid = sess.get("user_id")
            if uid is not None and "epoch" not in sess:
                conn = db()
                try:
                    row = conn.execute("SELECT session_epoch FROM users WHERE id = ?",
                                       (uid,)).fetchone()
                finally:
                    conn.close()
                sess["epoch"] = (row[0] or 0) if row else 0
    return session_transaction


from flask.testing import FlaskClient  # noqa: E402
FlaskClient.session_transaction = _signed_in_like_the_app(FlaskClient.session_transaction)


def clients():
    """Logged-in test clients: (owner, employee)."""
    ensure_owner()
    ensure_employee()
    conn = db()
    owner = conn.execute("SELECT id, name FROM users WHERE role='owner' LIMIT 1").fetchone()
    emp = conn.execute("SELECT id, name FROM users WHERE role='employee' LIMIT 1").fetchone()
    conn.close()
    if not owner:
        raise RuntimeError("no owner in the test database")
    oc, ec = m.app.test_client(), m.app.test_client()
    with oc.session_transaction() as s:
        s["user_id"] = owner["id"]
    if emp:
        with ec.session_transaction() as s:
            s["user_id"] = emp["id"]
    return oc, ec, owner, emp


def _print_safely(line):
    """Print a result line even when it quotes the app's own copy.

    The console here is cp1252, and user-facing strings are full of characters
    it cannot encode -- the arrow in "Admin > Backup", the em dashes everywhere.
    A detail containing one raised UnicodeEncodeError from inside check(),
    which crashed the suite and took every check after it down with it. That
    happened only on failure, i.e. only ever at the moment a suite most needed
    to report, so it read as "the tests broke" rather than "the code did".
    """
    try:
        print(line)
    except UnicodeEncodeError:
        enc = sys.stdout.encoding or "ascii"
        print(line.encode(enc, "replace").decode(enc, "replace"))


class Suite:
    """Collects results so one failure doesn't hide the rest of the run."""

    def __init__(self, name):
        self.name = name
        self.results = []

    def section(self, title):
        print(f"\n  -- {title}")

    def check(self, name, ok, response=None, detail=""):
        self.results.append((name, bool(ok)))
        line = f"    {'PASS' if ok else 'FAIL'}  {name}"
        if not ok:
            if detail:
                line += f"   {detail}"
            if response is not None and flashes(response):
                line += f"   app said: {flashes(response)[:1]}"
        _print_safely(line)
        return bool(ok)

    @property
    def passed(self):
        return sum(1 for _, ok in self.results if ok)

    @property
    def failed(self):
        return [n for n, ok in self.results if not ok]

    def report(self):
        """The last line when a suite is run on its own.

        Every suite file ends `print(run().report())` and this did not exist,
        so running one directly printed its checks and then raised. The checks
        have already printed themselves by the time this is called; all that
        is left to say is the count, and which ones failed.
        """
        total = len(self.results)
        head = f"\n{self.passed}/{total} passed in {self.name!r}"
        if not self.failed:
            return head
        return head + "\n  failed:\n" + "\n".join(
            f"    {n}" for n in self.failed)
