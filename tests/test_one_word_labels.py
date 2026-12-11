"""The French and Spanish pages: a label of one word is translated too.

WHAT WENT WRONG (found 11 Dec 2026, on the live site).

worth_translating() asked for two words or more before it would file a line for
the translation job. So a label that is a single word was never filed, and so
never translated, and nothing said so. A French reader of /fr/book read "Sleeps
2", "Size", "Beds", "Bathroom" and "Breakfast" on the room cards; on a room's
booking page "Total", "Telephone", "Postcode", "Cancellation", and every one of
some 230 countries, twice. The page was French around English labels. Across
the booking pages, about 440 lines a reader could never have in their language.

WHAT IS HELD HERE.
- One word is enough to be filed, if it is a word (three letters or more); a
  size, a temperature, a currency code, a brand and the masthead's "Château"
  are still never sent.
- Short dates ("Fri 11", " Dec", the forecast's nights) are written by rule in
  localise_figures, as the full dates are, and never filed: one row a night of
  the year would be work for the model with an answer the rule already has.
- On the real pages: /fr/book and a room's booking page file their one-word
  labels, and once the job has answered, the page says them in French.
- The model is told what a lone label is, and that a country is translated.
"""
import re

from _harness import Suite, db, keep_rows
import _harness

m = _harness.m

ROOM_LABELS = ("Size", "Beds", "Bathroom", "Breakfast")
FORM_LABELS = ("Telephone", "Postcode", "Germany", "Germany +49")


def _keys(html):
    return {m.translation_key(t) for _a, _b, t in m.page_text_spans(html)} - {""}


def _filed(conn, keys, lang):
    rows = conn.execute(
        "SELECT source_text FROM page_translations WHERE lang = ? AND source_text IN (%s)"
        % ",".join("?" * len(keys)), (lang, *keys)).fetchall()
    return {r["source_text"] for r in rows}


def _rules(s):
    s.section("One word is enough, if it is a word")
    w = m.worth_translating
    labels = ("Size", "Beds", "Breakfast", "Total", "Telephone", "Sleeps 2", "1 night",
              "Germany", "Germany +49", "Monday")
    s.check("a label of one word is filed for the job", all(w(x) for x in labels),
            detail=str([x for x in labels if not w(x)]))
    never = ("70 m²", "10°C", "EUR €", "GBP £", "Château", "Visa", "Instagram",
             "ariege@chateaugudanes.com", "OK")
    s.check("a size, a temperature, a currency, a brand and the masthead are not",
            not any(w(x) for x in never), detail=str([x for x in never if w(x)]))
    s.check("nor is a sentence that was already filed, which is unchanged",
            w("Your own private bathroom") and w("Breakfast included"))

    s.section("Short dates are written by rule, and never sent")
    f = m.localise_figures
    s.check("French: a night of the forecast", f("Fri 11", "fr") == "ven. 11"
            and f(" Dec", "fr") == " déc." and f("Fri 1", "fr") == "ven. 1er",
            detail=repr((f("Fri 11", "fr"), f(" Dec", "fr"), f("Fri 1", "fr"))))
    s.check("Spanish: the same", f("Fri 11", "es") == "vie 11" and f(" Dec", "es") == " dic"
            and f("Fri 11 Dec", "es") == "vie 11 dic", detail=repr(f("Fri 11 Dec", "es")))
    s.check("in one piece too", f("Fri 11 Dec", "fr") == "ven. 11 déc." and f("11 Sep", "fr") == "11 sept.")
    s.check("English is left as it is", f("Fri 11", "en") == "Fri 11" and f(" Dec", "en") == " Dec")
    s.check("a month inside a sentence is the sentence's business",
            f("Open from May", "fr") == "Open from May")
    dates = ("Fri 11", "Dec", "Fri 11 Dec", "16–18 July 2027", "Friday 1 January 2027")
    s.check("and a date is never filed for the model", not any(w(x) for x in dates),
            detail=str([x for x in dates if w(x)]))
    snippet = ('<li class="g-typwx__night"><span class="g-typwx__d">Fri 11'
               '<span data-mon> Dec</span></span></li>')
    s.check("the forecast's markup comes out French, its spaces kept",
            "ven. 11<span data-mon> déc.</span>" in m.translate_page(snippet, "fr"),
            detail=m.translate_page(snippet, "fr"))

    s.section("The model is told what a label on its own is")
    told = m.TRANSLATION_SYSTEM
    s.check("a lone label, 'Sleeps 2', and a country by its own name",
            "Sleeps 2" in told and "Pour 2 personnes" in told and "Allemagne" in told)


def _on_the_pages(s):
    anon = m.app.test_client()
    conn = db()
    room = conn.execute(
        "SELECT id, amenities, max_adults, max_occupancy FROM rooms WHERE active = 1 "
        "AND COALESCE(one_off, 0) = 0 AND name NOT LIKE '%Family%' ORDER BY id LIMIT 1").fetchone()
    s.check("there is a room to book", room is not None)
    if room is None:
        conn.close()
        return
    # Set up as the rooms are live: no free-text amenities, so the card builds
    # its own lines, "Sleeps 2" among them. Another suite in the same run may
    # have left text there (the full run found one), and then no card says
    # "Sleeps" at all. Put back as found, column by column: a room row is never
    # deleted and re-made, because bookings point at it.
    was = (room["amenities"], room["max_adults"], room["max_occupancy"], room["id"])
    conn.execute("UPDATE rooms SET amenities = NULL, max_adults = 2, max_occupancy = 2 WHERE id = ?",
                 (room["id"],))
    conn.commit()
    try:
        _read_the_pages(s, conn, anon, "/book/%d" % room["id"])
    finally:
        conn.execute("UPDATE rooms SET amenities = ?, max_adults = ?, max_occupancy = ? WHERE id = ?", was)
        conn.commit()
        conn.close()


def _read_the_pages(s, conn, anon, form):
    english = _keys(anon.get("/book").get_data(as_text=True))
    english_form = _keys(anon.get(form).get_data(as_text=True))
    sleeps = sorted(k for k in english if re.fullmatch(r"Sleeps \d+", k))
    s.section("The pages carry labels of one word (else the rest proves nothing)")
    s.check("/book: its room cards and comparison table",
            set(ROOM_LABELS) <= english and sleeps,
            detail="missing %s; Sleeps: %s" % (sorted(set(ROOM_LABELS) - english), sleeps))
    s.check("%s: its booking form and both country lists" % form, set(FORM_LABELS) <= english_form,
            detail="missing %s" % sorted(set(FORM_LABELS) - english_form))

    wanted = tuple(ROOM_LABELS) + tuple(sleeps[:1]) + FORM_LABELS
    marks = ",".join("?" * len(wanted))
    put_back = keep_rows(conn, "page_translations",
                         "lang IN ('fr', 'es') AND source_text IN (%s)" % marks, wanted)
    try:
        conn.execute("DELETE FROM page_translations WHERE lang IN ('fr', 'es') "
                     "AND source_text IN (%s)" % marks, wanted)
        conn.commit()
        m.translation_memory(force=True)
        s.section("A French and a Spanish reader file them")
        for lang in ("fr", "es"):
            a = anon.get("/%s/book" % lang)
            b = anon.get("/%s%s" % (lang, form))
            s.check("/%s/book and /%s%s answer" % (lang, lang, form),
                    a.status_code == 200 and b.status_code == 200)
            got = _filed(conn, wanted, lang)
            s.check("%s: every one of them is waiting for the job" % lang, got == set(wanted),
                    detail="never filed: %s" % sorted(set(wanted) - got))

        s.section("Once the job has answered, the page says them")
        french = {"Size": "Taille", "Breakfast": "Petit-déjeuner", "Telephone": "Téléphone",
                  "Germany": "Allemagne", "Germany +49": "Allemagne +49"}
        if sleeps:
            french[sleeps[0]] = "Pour %s personnes" % sleeps[0].split()[1]
        for src, said in french.items():
            conn.execute("UPDATE page_translations SET translated = ?, status = 'machine' "
                         "WHERE lang = 'fr' AND source_text = ?", (said, src))
        conn.commit()
        m.translation_memory(force=True)
        card = _keys(anon.get("/fr/book").get_data(as_text=True))
        page = _keys(anon.get("/fr" + form).get_data(as_text=True))
        s.check("/fr/book: 'Taille', 'Petit-déjeuner' and the room's people, not the English",
                {"Taille", "Petit-déjeuner", french.get(sleeps[0] if sleeps else "", "Taille")} <= card
                and not ({"Size", "Breakfast"} | set(sleeps[:1])) & card,
                detail="left in English: %s" % sorted(({"Size", "Breakfast"} | set(sleeps[:1])) & card))
        s.check("/fr%s: 'Téléphone' and 'Allemagne' in both lists" % form,
                {"Téléphone", "Allemagne", "Allemagne +49"} <= page
                and not {"Telephone", "Germany", "Germany +49"} & page,
                detail="left in English: %s" % sorted({"Telephone", "Germany", "Germany +49"} & page))
    finally:
        put_back()
        m.translation_memory(force=True)


def _view_heading(s):
    """The comparison table's "View" is the view from the room, not "to see".

    Found the day one-word labels went live (11 Dec 2026): the hand-written list
    turns a lone "View" into "Voir" / "Ver" for the buttons on a guest's account
    page, and the table's heading is the same word, so the French table read
    "Lits, Couchages, Superficie, Salle de bain, Voir"."""
    s.section("The rooms side by side: 'View' is the view from the room")
    anon = m.app.test_client()
    want = {"": "View", "/fr": "Vue", "/es": "Vistas"}
    for prefix, word in want.items():
        page = anon.get(prefix + "/book").get_data(as_text=True)
        table = re.search(r'<table class="g-rcmp">(.*?)</table>', page, re.S)
        body = table.group(1) if table else ""
        heads = [h.strip() for h in re.findall(r'<th scope="col"[^>]*>([^<]*)</th>', body)]
        labels = set(re.findall(r'<span class="g-rc__k"[^>]*>([^<]*)</span>', body))
        s.check("%s/book: the heading says %s" % (prefix, word), word in heads, detail=str(heads))
        s.check("%s/book: and so does each room's label on a phone" % prefix,
                word in labels and not {"Voir", "Ver"} & labels if prefix else word in labels,
                detail=str(sorted(labels)))
    s.check("the buttons keep their word: a lone 'View' is still 'Voir' and 'Ver'",
            m.translations.TABLES["fr"].get("View") == "Voir"
            and m.translations.TABLES["es"].get("View") == "Ver")


def run():
    s = Suite("French and Spanish: a label of one word is translated too")
    _rules(s)
    _on_the_pages(s)
    _view_heading(s)
    return s
