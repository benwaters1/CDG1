# -*- coding: utf-8 -*-
"""A real page that nothing links to — the other half of test_links.

test_links checks every link points at a real page. Nothing checked the
reverse: a real page nothing points at. It renders, it answers, its tests
pass, and the only way anybody reaches it is by knowing the address, which
nobody does, because nobody has been told it is there. A feature the house
paid for and cannot use, invisible precisely because everything about it
works.

Of 430 pages, 82 had no literal url_for anywhere. Eighty of those are right
and are listed below with the reason each is reached another way. Twenty-
seven more were reachable after all — through the reports index and the
section pages, which build their links from a catalogue, so the endpoint name
never appears as a literal and a source sweep cannot see it. This suite
therefore asks the RENDERED pages what addresses they hand out.

Two were simply lost:

  /events/find looks up an event enquiry by its reference and the address it
  came from — the wedding equivalent of "Manage a booking", which sits in the
  footer of every page. Somebody who had enquired about a wedding had nowhere
  to go, and no way to learn this existed.

  /social exists, by its own docstring, because "the house's own photographs
  are the strongest thing it has and they were reachable only by leaving the
  site". The footer offered Instagram and Facebook and not the page written
  to keep people here.
"""
import glob
import io
import os
import re

from _harness import Suite, clients
import _harness

m = _harness.m

# Pages reached without anything linking to them, and how each is reached.
# A dictionary rather than a list so the reason travels with the name: an
# unexplained allow-list is where a genuine orphan hides.
NOT_LINKED_ON_PURPOSE = {
    # Old addresses from the site the house published for a decade are not
    # listed here: they are every path register_legacy_paths wired, read
    # from m.LEGACY_WIRED in run(), so the list cannot go stale when the next
    # one is added. Reached by an inbound link or a bookmark; linking them
    # would be circular. test_old_addresses checks each lands on a page.
    #
    # Typed on purpose, and the reason is the whole point of the page: it is
    # for when nobody can log in, so a link from inside the app would be
    # behind the very door that is shut. Reached by typing /status, which is
    # exactly how it was meant to be used.
    "status_page": "typed when you cannot get in",
    # Where a page was before it was merged into another: a bookmark lands on
    # the section it became. Nothing should link here any more.
    "management_debtors": "old address, merged into What we are owed",
    "management_money_due": "old address, merged into Money ahead",
    "management_outlook": "old address, merged into Money ahead",

    # Stripe sends the guest back to these.
    "booking_stripe_success": "Stripe returns here",
    "stripe_success": "Stripe returns here",
    "stripe_cancel": "Stripe returns here",
    "share_payment_success": "Stripe returns here",
    "party_payment_success": "Stripe returns here",
    "restaurant_stripe_success": "Stripe returns here",
    "restaurant_stripe_cancel": "Stripe returns here",
    "workshop_stripe_success": "Stripe returns here",
    "workshop_stripe_cancel": "Stripe returns here",
    "event_stripe_success": "Stripe returns here",
    # Reached by a link in an email, which is the whole point of the token.
    "onboard": "link in an email", "workshop_feedback": "link in an email",
    "instructor_page": "link in an email",
    "newsletter_confirm": "link in an email",
    "newsletter_unsubscribe": "link in an email",
    "campaign_unsubscribe": "link in an email",
    # reset_password was here, "link in an email", from the day the reset
    # became a CODE on 30 August -- after which no email linked to it and
    # nothing else did either. This entry is what let a page nobody could
    # reach pass as one reached by email, until the owner was locked out on
    # 10 October. The asking page links to it now.
    # A Booking.com guest's online check-in: reached from the message
    # Booking.com sends a week before arrival, whose words the Booking.com
    # Stays page prints for the owner to paste into the extranet. Not cover
    # in the way reset_password once was: run() checks that page still
    # prints the address, so the day it stops, this entry goes red.
    "channel_checkin_find": "link in Booking.com's own message",
    "room_ics_feed": "subscribed to in a calendar app",
    # Fetched by software, not clicked by anybody.
    "robots": "fetched by crawlers", "sitemap": "fetched by crawlers",
    "service_worker": "registered by the browser",
    "api_palette": "fetched by the command palette",
    "api_owner_digest": "fetched by the digest job",
    "api_sync_ical": "fetched by the sync job",
    "api_guest_lookup": "fetched by a form as somebody types",
    "api_draft_reply": "fetched by the add-in",
    "api_check_send_conflict": "fetched by the add-in",
    "api_addin_history": "fetched by the add-in",
    "api_addin_summarise": "fetched by the add-in",
    "api_addin_session": "fetched by the add-in when it signs in",
    "api_addin_recipient_note": "fetched by the add-in's compose events",
    "api_addin_create_profile": "fetched by the add-in",
    "api_addin_send_check_failed": "fetched by the add-in when a check on Send cannot run",
    "office_addins_allowed": "read by classic Outlook on Windows before the send check may ask anything",
    "house_calendar_ics": "subscribed to in a calendar app",
    "notifications_unread_count": "polled by the page",
    "admin_overview_status": "polled by the overview",
    "mirrored_photo": "served in place of a hotlinked image",
    "house_icon_favicon_ico": "asked for by every browser at the root, whatever a page links (24 Nov 2026)",
    "house_icon_apple_touch_icon_png": "asked for by iPhones saving the site to a home screen",
    "house_icon_apple_touch_icon_precomposed_png": "the older iPhones' name for the same icon",
    "design_page": "the picture designs, for the owner only (image layout brief, 27 Oct): hidden on purpose",
    "links_page": "the Instagram bio's page (owner's website brief, 23 Nov 2026): linked from Instagram, never from the site",
    "outlook_addin_manifest": "loaded by Outlook",
    "outlook_addin_taskpane": "loaded by Outlook",
    "outlook_addin_compose": "loaded by Outlook",
    "outlook_addin_launchevent_html": "loaded by Outlook",
    "outlook_addin_launchevent_js": "loaded by Outlook",
}

# The pages that build their links from a catalogue rather than a literal, so
# a source sweep cannot see them. Asked of the rendered page instead.
INDEXES = (
    "/", "/reports", "/management", "/admin/restaurant", "/admin/overview",
    "/admin/hr", "/admin/rooms", "/admin/bookings", "/guests", "/admin/shifts",
    "/pos", "/admin/workshops", "/admin/events", "/admin/finance",
    "/admin/settings", "/book", "/workshops", "/events", "/contact",
)


def run():
    s = Suite("Pages nothing links to")
    oc, _ec, _owner, _emp = clients()

    served = set()
    for path in INDEXES:
        try:
            page = oc.get(path).get_data(as_text=True)
        except Exception:
            continue
        served.update(h.split("?")[0] for h in re.findall(r'href="([^"#?]+)', page))
    try:
        palette = oc.get("/api/palette").get_data(as_text=True)
        served.update(h.split("?")[0] for h in
                      re.findall(r'"(?:url|href|path)"\s*:\s*"([^"]+)"', palette))
    except Exception:
        pass
    # And every page the sidebar offers. Since the 15 October rebuild the
    # menus are data in app.py rather than url_for literals in base.html, and
    # the staff menu (My Hours, Time Off, Ask HR...) is never drawn for the
    # owner whose pages are read above.
    for menu in (m.OWNER_MENU, m.STAFF_MENU):
        for _k, _l, _i, _o, _b, sections in menu:
            for _h, items in sections:
                for item in items:
                    try:
                        with m.app.test_request_context("/"):
                            served.add(m.url_for(item["endpoint"]))
                    except Exception:
                        pass
    # And every address a template writes as a literal. Both signals are
    # needed: the section pages build their links from a catalogue, so the
    # endpoint name never appears in the source, while a page linked only
    # from a list this suite does not load would look orphaned when it is
    # not. Neither alone is the truth.
    for path in sorted(glob.glob(os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "templates", "*.html"))):
        src = io.open(path, encoding="utf-8", errors="replace").read()
        for name in re.findall(r"url_for\(\s*['\"]([a-z_][a-z0-9_]*)['\"]", src):
            try:
                with m.app.test_request_context("/"):
                    served.add(m.url_for(name))
            except Exception:
                pass
    s.check("the section pages and templates hand out plenty of addresses",
            len(served) > 250, detail="%d found" % len(served))

    orphans = []
    for r in m.app.url_map.iter_rules():
        if "GET" not in (r.methods or set()):
            continue
        rule = str(r.rule)
        if rule.startswith("/static") or r.endpoint in ("logout", "login"):
            continue
        if r.endpoint in NOT_LINKED_ON_PURPOSE:
            continue
        # An address from the old site, which is reached from outside it.
        # Only the ones the app actually wired: a real page that happens to
        # share a name with an old address is still owed a link.
        if rule in m.LEGACY_WIRED and r.endpoint.startswith("legacy"):
            continue
        # A page behind an id is reached from the list that owns it; only the
        # addresses with no arguments can be compared literally.
        if r.arguments:
            continue
        if rule in served:
            continue
        orphans.append("%s (%s)" % (r.endpoint, rule))

    s.check("no page can only be reached by typing its address",
            not orphans,
            detail="%s — it renders, it answers, its tests pass, and nobody "
                   "knows it is there" % orphans[:6])

    # Both of the ones this found, by name, so the sweep above cannot go
    # quiet and take them with it.
    footer = oc.get("/book").get_data(as_text=True)
    s.check("the footer points at the house's own photographs",
            "/social" in footer,
            detail="the page exists because the photographs were reachable "
                   "only by leaving the site")
    s.check("and an event enquiry can be looked up the way a booking can",
            "/events/find" in footer and "/book/manage" in footer)

    # The Booking.com check-in is listed as reached from Booking.com's
    # message; that holds only while the Stays page prints the address for
    # the owner to paste. Read as the owner.
    stays = oc.get("/admin/channel-stays").get_data(as_text=True)
    with m.app.test_request_context("/"):
        find = m.url_for("channel_checkin_find", _external=True)
    s.check("the Booking.com check-in's address is printed for the owner to paste",
            find in stays, detail="%s not on /admin/channel-stays" % find)

    # And the allow-list is checked in the other direction too, so a page
    # that gains a link is taken off it rather than left as cover.
    stale = []
    for name in NOT_LINKED_ON_PURPOSE:
        try:
            with m.app.test_request_context("/"):
                rule = m.url_for(name)
        except Exception:
            continue
        if rule in served:
            stale.append(name)
    s.check("and nothing on the allow-list is linked after all",
            not stale,
            detail="%s — linked now, so it should come off the list; one that "
                   "only grows is a list nobody reads twice" % stale)
    return s
