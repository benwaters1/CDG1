"""A light polish of the site's headings and openers (BRIEF-copy-polish-29-nov-for-Claude-Code.md).

The owner, comparing the site's writing with another house's: "a little bit" of their discipline -- one clear line
per section, nothing said twice. Deliberately small: nine strings on six pages, no fact changed, nothing else on the
pages moved. Each string is checked here in all three languages, new words in and old words out. That nothing ELSE
moved is test_copy_unchanged's job: it renders every public page against COPY_BASE, and against the commit before
this one it listed these nine strings and nothing more.

Why every language is checked and not just English: the French and Spanish are keyed on the English sentence
(page_text.py). Change the English and forget the table, and the French page goes quietly back to English for that
paragraph, with nothing red anywhere. That is the failure this guards.

Negative control: take the French "Candlelight and Long Tables" out of page_text.py and the /fr/events/weddings
check goes red; put "Weddings at Gudanes" back in events_weddings.html and both the new-words and old-words checks
for English go red.
"""
from _harness import Suite, visible_text
import _harness

m = _harness.m

# (page, the English now, the French now, the Spanish now, the English that is gone). The English carries its
# neighbour where that places it in its section. The French and Spanish carry only the brief's own words: the
# sentences around them are translated by the job into the live database's memory, which a test copy may not hold.
CHANGES = [
    ("/",
     "No two rooms are alike, and every one looks out over the Pyrénées. We take no more than five rooms of guests "
     "at a time. Breakfast is included every morning.",
     "Aucune chambre ne ressemble à une autre, et toutes donnent sur les Pyrénées. Nous ne recevons jamais plus de "
     "cinq chambres d’hôtes à la fois. Le petit-déjeuner est compris chaque matin.",
     "No hay dos habitaciones iguales, y todas dan a los Pirineos. No acogemos más de cinco habitaciones de huéspedes "
     "a la vez. El desayuno está incluido cada mañana.",
     "Each room has its own character"),
    ("/events/weddings",
     "The meals, the drinks and the flowers, for every day of your wedding.",
     "Les repas, les boissons et les fleurs, pour chaque jour de votre mariage.",
     "Las comidas, las bebidas y las flores, para cada día de su boda.",
     "All inclusive, for every day of your wedding."),
    ("/events/weddings",
     "Say your vows in a château the world has watched come back to life, with the Pyrénées all around. The setting",
     "Échangez vos vœux dans un château que le monde a vu renaître, les Pyrénées tout autour.",
     "Pronuncien sus votos en un castillo que el mundo ha visto volver a la vida, con los Pirineos alrededor.",
     "no other celebration under its roof"),
    ("/events/weddings",
     "Candlelight and Long Tables Candlelight in the salons",
     "Chandelles et longues tables",
     "Luz de velas y mesas largas",
     "Weddings at Gudanes Candlelight"),
    ("/events/private",
     "If There Is a Reason A birthday, an anniversary, a reunion, or no reason at all: the château is yours for the "
     "length of your stay, and no other party shares its roof.",
     "Un anniversaire, un anniversaire de mariage, des retrouvailles, ou aucune raison du tout : le château est à "
     "vous pour toute la durée de votre séjour, et aucun autre groupe n’en partage le toit.",
     "Un cumpleaños, un aniversario, un reencuentro o ningún motivo en absoluto: el castillo es suyo durante toda su "
     "estancia, y ningún otro grupo comparte su techo.",
     "If There Is a Reason The château is yours"),
    # The brief ended this line "the restoration and the valley."; it ends open instead, "the valley and more", because
    # the owner asked on 24 Nov that every description of what a retreat holds does (test_retreats_end_open).
    ("/workshops",
     "A night: a room and breakfast. A retreat: every meal from the château’s chefs, drinks included, and days "
     "given to the brocantes, the restoration, the valley and more.",
     "Une nuit : une chambre et le petit-déjeuner. Un séjour : chaque repas préparé par les chefs du château, "
     "boissons comprises, et des journées consacrées aux brocantes, à la restauration, à la vallée et bien plus encore.",
     "Una noche: una habitación y el desayuno. Un retiro: cada comida de los chefs del castillo, bebidas incluidas, "
     "y días dedicados a las brocantes, la restauración, el valle y mucho más.",
     "with its gourmet chefs, every meal, and drinks included"),
    ("/workshops",
     "What Retreat Guests Say In their own words, after a few days at the château.",
     "Avec leurs propres mots, après quelques jours au château.",
     "En sus propias palabras, tras unos días en el castillo.",
     "From guests who spent a few days"),
    ("/events/photoshoots",
     "Shoots at the Château Fashion, bridal and editorial work",
     "Séances photo au château",
     "Sesiones fotográficas en el castillo",
     "At Gudanes Fashion"),
    ("/restoration",
     "The Family’s Own Work The restoration is the family’s own, room by room.",
     "Le travail de la famille",
     "El trabajo de la propia familia",
     "Restoring the Château"),
]

# The French and Spanish the pages served before, for the words that changed. Gone too, or a stale row in the
# translation memory is still answering for a sentence the English no longer says.
OLD_ELSEWHERE = {
    "fr": ["Chaque chambre a son caractère propre", "Tout compris, pour chaque jour de votre mariage",
           "aucune autre fête sous son toit", "Mariages à Gudanes", "Restaurer le château",
           "Des hôtes qui ont passé quelques jours", "avec ses chefs gastronomiques"],
    "es": ["Cada habitación tiene su propio carácter", "Todo incluido, para cada día de su boda",
           "ninguna otra celebración bajo su techo", "Bodas en Gudanes", "Restaurar el castillo",
           "De huéspedes que pasaron unos días", "con sus chefs gastronómicos"],
}


def _page(path, lang):
    address = path if lang == "en" else "/" + lang + ("/" if path == "/" else path)
    # A client of its own for each: the language chosen sticks to the visitor.
    r = m.app.test_client().get(address, follow_redirects=True)
    return address, r.status_code, visible_text(r.get_data(as_text=True))


def run():
    s = Suite("Copy polish, 29 November 2026")
    texts = {}
    for path in dict.fromkeys(p for p, *_ in CHANGES):
        for lang in ("en", "fr", "es"):
            address, status, text = _page(path, lang)
            s.check(f"{address} answers", status == 200, detail=str(status))
            texts[(path, lang)] = (address, text)

    s.section("Each new line, in all three languages")
    for path, en, fr, es, _old in CHANGES:
        for lang, said in (("en", en), ("fr", fr), ("es", es)):
            address, text = texts[(path, lang)]
            s.check(f"{address}: {said[:60]}", said in text,
                    detail=text[max(0, text.find(said[:20]) - 40):][:240] if said[:20] in text else "not on the page")

    s.section("And the old ones gone")
    for path, en, _fr, _es, old in CHANGES:
        for lang in ("en", "fr", "es"):
            address, text = texts[(path, lang)]
            s.check(f"{address}: no {old[:50]!r}", old not in text)
    for lang, olds in OLD_ELSEWHERE.items():
        for old in olds:
            hits = [texts[k][0] for k in texts if k[1] == lang and old in texts[k][1]]
            s.check(f"{lang}: no {old!r}", not hits, detail=", ".join(hits))

    s.section("What the polish left alone")
    # The other places these words live, which the brief did not ask to change.
    wed = texts[("/events/weddings", "en")][1]
    s.check("the weddings slider is still named for the wedding photographs",
            'aria-label="Weddings at Gudanes"' in m.app.test_client().get("/events/weddings").get_data(as_text=True))
    s.check("All Inclusive is still the section's heading", "All Inclusive The meals, the drinks" in wed)
    s.check("At Gudanes is still the What's On menu's name for the occasions",
            "At Gudanes" in texts[("/events/photoshoots", "en")][1])
    return s


if __name__ == "__main__":
    raise SystemExit(0 if run().report() else 1)
