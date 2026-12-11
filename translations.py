"""French and Spanish for the guest-facing site.

Why a dictionary and not Babel: Babel wants .po files compiled to .mo, which is
a build step. This app deliberately has none — it is cloned, `python app.py`,
and it runs. A dictionary keyed on the English source keeps that true, keeps
the translations reviewable in a normal diff, and needs no tooling to change a
word.

The cost of keying on the English string is that editing English copy silently
drops back to English rather than showing a stale translation. That is the safe
direction to fail, and tests/test_translations.py reports how much of each
language is filled in so the gap is visible rather than assumed.

Scope is the guest-facing site plus the screens a member of staff actually
opens on a shift — Today, their shifts, time off, announcements and the PIN
arrival screen. The château is in the Ariège and its staff are not all English
speakers, so those pages carry a real reader.

The owner's side is deliberately NOT translated: payroll, financials, the till,
reports and the HR record are read by one person, in one language, and every
string added there is a string to keep in three. Staff language is stored on
the account rather than the session (see current_language) because somebody who
opens the app every shift should not re-pick it each login.

Accents matter here and are written properly — "Château", "Ariège", "Señor".
A missing entry falls back to English, so a partial language is always safe to
ship.
"""

# Languages offered in the switcher. English is the source and needs no table.
LANGUAGES = {
    "en": "English",
    "fr": "Français",
    "es": "Español",
}

FR = {
    # The nav and its calls to action, from the final_25 handover.
    "See the rooms": "Voir les chambres",
    "Stay a night first": "Séjournez une nuit",
    "Your email": "Votre adresse e-mail",
    "Workshops & Retreats": "Séjours",
    "Dine at La Table": "Dîner à La Table",
    "Enquire": "Se renseigner",
    "Reserve": "Réserver",
    "See dates": "Voir les dates",
    # Booking confirmation, from the final_20 handover.
    'Your stay is booked': 'Votre séjour est réservé',
    'Save this link, or write down your reference code and the email you booked with — that is how you check in and manage this booking later.': "Conservez ce lien, ou notez votre code de référence et l'adresse e-mail utilisée — c'est ainsi que vous vous enregistrez et gérez cette réservation par la suite.",
    # The VAT working paper.
    'VAT': 'TVA',
    'VAT collected': 'TVA collectée',
    'Rates': 'Taux',
    'Source': 'Source',
    'Basis': 'Base',
    'Gross': 'Brut',
    'Net': 'Net',
    'estimate': 'estimation',
    'estimated': 'estimé',
    'sealed': 'scellé',
    'Nothing collected in this period.': 'Rien collecté sur cette période.',
    'The rates these figures used': 'Les taux utilisés pour ces chiffres',
    'This is a working paper, not your VAT return.': 'Ceci est un document de travail, pas votre déclaration de TVA.',
    'Nothing in this period is VAT to declare.': "Rien dans cette période n'est à déclarer à la TVA.",
    'The house is registered for VAT from {day}. Before then it charges none, so there is no working to show.': "La maison est assujettie à la TVA à partir du {day}. Avant cette date elle n'en facture pas, il n'y a donc rien à montrer.",
    'Change the date': 'Modifier la date',
    'The house is not registered for VAT, so its bills carry none and there is no working to show.': "La maison n'est pas assujettie à la TVA : ses factures n'en portent pas, il n'y a donc rien à montrer.",
    'Registered since? Say so on the rates page': 'Assujettie depuis ? Indiquez-le sur la page des taux',
    'Counted from {day}, when the house is registered for VAT.': "Compté à partir du {day}, date d'assujettissement de la maison à la TVA.",
    'The days before it are not in these figures: there was no VAT to declare on them.': "Les jours précédents ne sont pas dans ces chiffres : il n'y avait pas de TVA à déclarer.",
    '{n} Booking.com stays are not in the figures yet.': '{n} séjours Booking.com ne sont pas encore dans les chiffres.',
    "Booking.com's emails give no price; its reservations statement does. Upload the latest one and they are counted here.": 'Les e-mails de Booking.com ne donnent pas de prix ; son relevé des réservations, si. Importez le dernier et ils seront comptés ici.',
    'Booking.com stays': 'Séjours Booking.com',
    'Booking.com charged {amount} in commission on these stays. It is a purchase, not VAT collected, so it is not in the total. Booking.com invoices from the Netherlands without French VAT, so the VAT on it is normally reverse-charged: declared and deducted on the same return. Check this with your accountant.': "Booking.com a facturé {amount} de commission sur ces séjours. C'est un achat, pas de la TVA collectée, donc il n'est pas dans le total. Booking.com facture depuis les Pays-Bas sans TVA française : la TVA est normalement autoliquidée, déclarée et déduite sur la même déclaration. À vérifier avec votre comptable.",
    'Hand it to your accountant as a starting point. Two things to tell them:': 'À remettre à votre comptable comme point de départ. Deux choses à lui dire :',
    'The till figures are exact — each closed day seals its VAT per rate.': 'Les chiffres de la caisse sont exacts : chaque journée clôturée scelle sa TVA par taux.',
    'Rooms, ateliers and extras are estimated: the configured rate applied to revenue by service date. French VAT on services is normally due when payment is received, which is a different date.': "Chambres, ateliers et extras sont estimés : le taux configuré appliqué au chiffre d'affaires à la date de prestation. En France, la TVA sur les services est normalement due à l'encaissement, qui est une autre date.",
    'day in this period was never closed off.': "jour de cette période n'a jamais été clôturé.",
    'days in this period were never closed off.': "jours de cette période n'ont jamais été clôturés.",
    'Their takings are not in the till figures below. Close them on the Cash up page and this number will change.': 'Leurs recettes ne figurent pas dans les chiffres de caisse ci-dessous. Clôturez-les sur la page Clôture de caisse et ce nombre changera.',
    'closed day in this period could not be read.': "jour clôturé de cette période n'a pas pu être lu.",
    'closed days in this period could not be read.': "jours clôturés de cette période n'ont pas pu être lus.",
    'Their sealed VAT is not in the form the till writes, so it is left out of the till figures below rather than guessed at. Have it looked at before these figures go to your accountant.': "Leur TVA scellée n'est pas sous la forme qu'écrit la caisse : elle est donc laissée hors des chiffres de caisse ci-dessous plutôt que devinée. Faites-la vérifier avant de transmettre ces chiffres à votre comptable.",
    'Set on the Rates page. Only your accountant can confirm which apply here — a wrong rate is charged to every guest until somebody notices.': "Définis sur la page Taux. Seul votre comptable peut confirmer lesquels s'appliquent ici : un mauvais taux est facturé à chaque client jusqu'à ce que quelqu'un le remarque.",
    'Taxe de séjour is not on this page. It is collected for the commune rather than earned by the château, and it is held apart from room prices — so nothing here includes it.': "La taxe de séjour ne figure pas ici. Elle est collectée pour la commune et non gagnée par le château, et elle est tenue à part du prix des chambres : rien ici ne l'inclut.",
    # The till bar.
    'Service': 'Service',
    'open': 'ouvertes',
    'covers': 'couverts',
    'on tabs': 'en cours',
    'taken': 'encaissé',
    'to arrive': 'à venir',
    # The till's floor plan: the room, and seating somebody in it.
    'Floor plan': 'Plan de salle',
    'Back to service': 'Retour au service',
    'Add a table': 'Ajouter une table',
    'Number or name': 'Numéro ou nom',
    'Where': 'Où',
    'Seats': 'Couverts',
    'seats': 'couverts',
    'Table': 'Table',
    'Covers': 'Couverts',
    'Tap to seat': 'Toucher pour installer',
    'Seat them': 'Les installer',
    'Every table is occupied': 'Toutes les tables sont occupées',
    'Booked in tonight, not seated': 'Réservés ce soir, pas encore installés',
    'Off the floor plan': 'Hors plan de salle',
    'Open something off the plan': 'Ouvrir hors plan',
    'For tables pushed together, or a party somewhere the plan does not cover.': 'Pour des tables réunies, ou un groupe là où le plan ne prévoit rien.',
    'Call it': "L'appeler",
    'Terrace, two together': 'Terrasse, deux réunies',
    'Open it': 'Ouvrir',
    'No tables on the floor plan yet.': 'Aucune table au plan de salle.',
    'Lay out the room': 'Dessiner la salle',
    'No tables yet. Add the first one above.': 'Aucune table. Ajoutez la première ci-dessus.',
    'Take off the floor': 'Retirer de la salle',
    'off the floor': 'hors salle',
    'Put back': 'Remettre',
    'Cash up': 'Clôture de caisse',
    'The pass': 'Le passe',
    'Laying the room out once is what makes seating a single touch — the till takes the table name and the covers from here, so nobody types on a tablet during service.': "Dessiner la salle une fois rend l'installation immédiate : la caisse prend ici le nom de la table et le nombre de couverts, pour que personne ne tape sur une tablette en plein service.",
    'Salle': 'Salle',
    'Terrace': 'Terrasse',
    'Bar': 'Bar',
    'Private': 'Privé',
    'Private Retreats': 'Séjours privés',
    # -- Navigation and shell -------------------------------------------
    "Stay": "Chambres",  # owner, 26 Nov 2026: not "Séjourner" beside "Séjours", the retreats
    "Stay Now": "Réserver un séjour",
    "Workshops": "Séjours",
    # Site review 25 Nov: "Séjours", as the pages and "Séjours privés" say; "retraite" reads first as retirement.
    "Retreats": "Séjours",
    "Weddings & Events": "Mariages et événements",
    "Weddings & Celebrations": "Mariages et célébrations",
    "Weddings": "Mariages",
    "Photoshoots": "Séances photo",
    "Celebrations": "Célébrations",
    # /links, the Instagram page (23 November 2026): its third button, and the
    # small link to the newsletter at its foot. One word each, so the page
    # translator's memory, which files sentences, never asks for them.
    "Celebrate": "Célébrer",
    "Newsletter": "Lettre d’information",
    "Private Photo & Videoshoots": "Séances photo et vidéo privées",
    "Gallery & Story": "Galerie et histoire",
    "Inside the Château": "À l'intérieur du château",
    "The house as she stands today": "La maison telle qu'elle est aujourd'hui",
    "The Château & Its Grounds": "Le château et son parc",
    "The Restoration Story": "L'histoire de la restauration",
    "Life at the Château": "La vie au château",
    "Gallery Overview": "Aperçu de la galerie",
    "The Views": "Les vues",
    "About & History": "À propos et histoire",
    "Press": "Presse",
    "The family": "La famille",
    "Manage Booking": "Gérer ma réservation",
    "Menu": "Menu",
    "Close menu": "Fermer le menu",
    "Subscribe to our newsletter": "Abonnez-vous à notre lettre d'information",
    "The restoration as it happens, and the retreat dates. No more than a few times a year; unsubscribe in one click.": "La restauration au fil des travaux, et les dates des séjours. Quelques fois par an, pas davantage ; désabonnement en un clic.",
    "Subscribe": "S'abonner",
    "Email": "E-mail",
    "Email address": "Adresse e-mail",
    "Groups": "Groupes",
    "Change or cancel a reservation": "Modifier ou annuler une réservation",
    "Manage your booking": "Gérer ma réservation",
    "I need to cancel": "Je dois annuler",
    "Write to us first": "Écrivez-nous d'abord",
    "Cancel this booking anyway": "Annuler la réservation malgré tout",
    "Terms & Conditions": "Conditions générales",
    "Privacy Policy": "Politique de confidentialité",
    "Legal Notice": "Mentions légales",
    "Mentions légales": "Mentions légales",
    "Visit": "Visiter",
    "Nightly stays": "Séjours à la nuitée",
    "La Table": "La Table",
    "Dining": "La Table",
    "The restoration": "La restauration",
    "Gallery": "Galerie",
    "Follow": "Nous suivre",
    "Manage a booking": "Gérer une réservation",
    "Find an enquiry": "Retrouver une demande",
    "Photographs": "Photographies",
    "Stay the Night": "Passez la nuit",
    "Book": "Réserver",
    # The quick-booking heading in public_base, which arrived with a design
    # handover. A t() call with no entry renders the English on a French page.
    "Check dates": "Vérifier les dates",
    "Display currency": "Devise d'affichage",
    "Currency": "Devise",
    "Language": "Langue",
    "Password": "Mot de passe",
    "Change sign-in address": "Changer l'adresse de connexion",
    "Log out": "Déconnexion",
    # Beside the logo in the staff header.
    "Staff": "Équipe",
    # The back control in the staff header, shown only in the home-screen app.
    "Go back": "Retour",
    "Back to the home screen": "Retour à l'écran d'accueil",
    "charged in EUR": "débité en EUR",
    "Ariège · French Pyrénées · Restored since 2013":
        "Ariège · Pyrénées françaises · En restauration depuis 2013",
    # The dates under the engraving at the foot of every page, and the
    # History page's link (handover z22, 16 Oct 2026; wording from the
    # design side's FOR-CODE, item 8).
    "Eight centuries at Gudanes": "Huit siècles à Gudanes",
    "The fortress": "La forteresse",
    "The château, by Gabriel": "Le château, par Gabriel",
    "The History": "L'histoire",
    # The top bar's short name for What's On in the Ariège (z22).
    "What’s On": "Que faire",
    "In the Ariège": "En Ariège",
    # Occasions at Gudanes and Getting Here (24 Nov 2026).
    "At Gudanes": "À Gudanes",
    "What’s On at Gudanes": "Que faire à Gudanes",
    "Getting Here": "Venir au château",
    # Dinner at Gudanes and the home-page banner (25 Nov 2026).
    "Dinner at Gudanes": "Dîner à Gudanes",
    "Chef in residence": "Chef en résidence",
    "Book your stay": "Réservez votre séjour",
    "See the menu": "Voir le menu",
    "Dinner from": "Dîner à partir de",
    "a person": "par personne",
    "wine included": "vin compris",

    # -- Booking ---------------------------------------------------------
    "Your dates": "Vos dates",
    "Arrival": "Arrivée",
    "Departure": "Départ",
    "Guests": "Voyageurs",
    "Who is coming": "Qui séjourne",
    "Your name": "Votre nom",
    "Phone": "Téléphone",
    "Phone (optional)": "Téléphone (facultatif)",
    "Anything else we should know?": "Autre chose à nous signaler ?",
    "Book this room": "Réserver cette chambre",
    "Request to book": "Demander à réserver",
    "night": "nuit",
    "nights": "nuits",
    "per night": "par nuit",
    "Total": "Total",
    "Still to pay": "Reste à payer",
    "This was due on": "Cette somme était due le",
    "Or the surname it is under": "Ou le nom de famille de la réservation",
    "Either one will do, along with the reference.":
        "L'un ou l'autre suffit, avec la référence.",
    "The declaration for it is here.": "La déclaration se trouve ici.",

    "Pay part of it instead": "Payer une partie seulement",

    "How much would you like to pay now?": "Combien souhaitez-vous régler maintenant ?",

    "Continue": "Continuer",

    "The rest stays on your bill and can be paid any time, or on arrival.":

        "Le solde reste sur votre note et peut être réglé à tout moment, ou à votre arrivée.",
    "Paid in full — thank you.": "Intégralement réglé — merci.",
    "Reference": "Référence",
    "Reference code": "Code de réservation",
    "Status": "Statut",
    "Dates": "Dates",
    "Room": "Chambre",
    "Party size": "Nombre de personnes",

    # -- The availability calendar ---------------------------------------
    "Not available": "Non disponible",
    "Already booked": "Déjà réservé",
    "Booked on another channel": "Réservé sur un autre canal",
    "The château is full": "Le château est complet",
    "In the past": "Date passée",
    "Previous month": "Mois précédent",
    "Next month": "Mois suivant",
    "Now choose your departure day.": "Choisissez maintenant votre date de départ.",

    # -- Ateliers ---------------------------------------------------------
    "Register": "S'inscrire",
    "Room arrangement": "Type de chambre",
    "Per person, sharing a room.": "Par personne, en chambre partagée.",
    "Includes": "Comprend",
    "per person": "par personne",
    "places": "places",
    "Dates to be announced.": "Dates à venir.",

    # -- The guest's own account -----------------------------------------
    "Your château account": "Votre compte château",
    # Retreat, not workshop: the owner, 25 Nov 2026. In French a retreat is
    # "un séjour", never "une retraite", which first means retirement (the
    # owner, 26 Nov). So the room bookings on the same page are the nights.
    "Your stays": "Vos nuits au château",
    "Your retreats": "Vos séjours",
    "Retreat": "Séjour",
    "Your retreat": "Votre séjour",
    "The retreats": "Les séjours",
    "Your dinners": "Vos dîners",
    "Your account": "Votre compte",
    # The guest's statement of account.
    "Your statement": "Votre relevé",
    "Nothing charged or paid yet.": "Rien n'a encore été facturé ni payé.",
    "Pay for this stay": "Régler cette réservation",
    "Pay for this retreat": "Régler ce séjour",
    "Pay towards this event": "Régler une partie de cet événement",
    "Back to your account": "Retour à votre compte",
    "Print": "Imprimer",
    # What a guest may ask of us, from their own page.
    "Your details": "Vos données",
    "A copy of everything we hold about you": "Une copie de tout ce que nous conservons à votre sujet",
    "No more newsletter, offers or marketing texts": "Plus de lettre d'information, d'offres ni de SMS promotionnels",
    "Stop using my details for anything but my bookings": "N'utilisez mes données que pour mes réservations",
    "You asked us to stop using your details. We use them for nothing but the bookings you have with us.":
        "Vous nous avez demandé de cesser d'utiliser vos données. Nous ne les utilisons plus que pour les réservations que vous avez chez nous.",
    "Ask us to delete what we hold about you": "Nous demander de supprimer vos données",
    "Ask us to delete what we hold about you? It cannot be undone.":
        "Nous demander de supprimer ce que nous conservons à votre sujet ? C'est irréversible.",
    "Done. We will not send you the newsletter, offers or marketing texts.":
        "C'est fait. Nous ne vous enverrons plus la lettre d'information, les offres ni les SMS promotionnels.",
    "Recorded. We will use your details for nothing but the bookings you have with us.":
        "C'est noté. Nous n'utiliserons vos données que pour les réservations que vous avez chez nous.",
    "We have your request. It will be done within a month.":
        "Nous avons bien reçu votre demande. Elle sera traitée sous un mois.",
    "Your booking": "Votre réservation",
    "Your workshop": "Votre séjour",
    "Your table": "Votre table",
    "Your enquiry": "Votre demande",
    "Nothing booked at the moment.": "Aucune réservation pour le moment.",
    "Manage this stay": "Gérer ce séjour",
    "View this stay": "Voir ce séjour",
    "Manage this registration": "Gérer cette inscription",
    "Manage this booking": "Gérer cette réservation",
    "See everything you have with us →": "Voir toutes vos réservations →",
    "Facilities & Activities": "Ce que propose la maison",
    "Main": "Principal",
    "Events": "Événements",
    "The Estate": "Le domaine",
    "Restoration": "La restauration",
    "Find My Enquiry": "Retrouver ma demande",
    "Find My Registration": "Retrouver mon inscription",
    "Find My Reservation": "Retrouver ma réservation",
    "Find enquiry": "Retrouver la demande",
    "Find reservation": "Retrouver la réservation",
    "Find registration": "Retrouver l'inscription",
    "Add to calendar": "Ajouter au calendrier",
    "View your bill": "Voir votre facture",
    "paid": "payé",
    "Save this link, or write down your reference code and the email you booked with — that's how you check in and manage this booking later.": "Conservez ce lien, ou notez votre code de réservation et l'adresse e-mail utilisée — c'est ainsi que vous ferez votre arrivée et gérerez cette réservation par la suite.",
    "Contact": "Contact",
    "A room, your own dates": "Une chambre, à vos dates",
    "Dining only: a table at La Table": "Dîner seulement : une table à La Table",
    "Five rooms · from €{price} a night · breakfast included": "Cinq chambres · à partir de {price} € la nuit · petit-déjeuner compris",
    "Five rooms · breakfast included": "Cinq chambres · petit-déjeuner compris",
    # 17 Oct: a sixth room. The templates ask for "<count> rooms · ..." from house_rooms, so both are here.
    "Six rooms · breakfast included": "Six chambres · petit-déjeuner compris",
    "Six rooms · from one night": "Six chambres · dès une nuit",
    "Six rooms · from €{price} a night · breakfast included": "Six chambres · à partir de {price} € la nuit · petit-déjeuner compris",
    "A room and breakfast, your own dates": "Une chambre et le petit-déjeuner, à vos dates",
    "Five rooms · from one night": "Cinq chambres · dès une nuit",
    "Cooking, the brocantes, the restoration and more": "La cuisine, les brocantes, la restauration et bien plus encore",
    # 26 Oct: the Book menu's retreats line, its French words left in French (the deck, section 5).
    "Three to seven nights of": "Trois à sept nuits de",
    "Three to seven nights · full board · itinerary included": "De trois à sept nuits · pension complète · programme compris",
    "Fixed dates, a small group": "Dates fixes, en petit groupe",
    "Manage an existing booking": "Gérer une réservation existante",
    "Stay in Winter": "Séjourner en hiver",
    "In the Valley": "Dans la vallée",
    "Today": "Aujourd'hui",
    "Monday": "Lundi",
    "Tuesday": "Mardi",
    "Wednesday": "Mercredi",
    "Thursday": "Jeudi",
    "Friday": "Vendredi",
    "Saturday": "Samedi",
    "Sunday": "Dimanche",

    # -- Finding and confirming a booking ---------------------------------
    "Find My Booking": "Retrouver ma réservation",
    "Find booking": "Retrouver la réservation",
    "Reference code": "Code de réservation",
    "Email you booked with": "E-mail utilisé pour réserver",
    "Email you enquired with": "E-mail utilisé pour votre demande",
    "Thank you": "Merci",
    "Booking request received": "Demande de réservation reçue",
    "Add-ons": "Suppléments",
    "Check in / view my booking": "S'enregistrer / voir ma réservation",
    "Add to calendar (.ics)": "Ajouter au calendrier (.ics)",
    "Save this page's link, or write down your reference code and the email you booked with — that's your check-in link for later, and how you'll manage this booking.":
        "Conservez le lien de cette page, ou notez votre code de réservation et l'e-mail utilisé — c'est votre lien d'enregistrement et le moyen de gérer cette réservation.",

    # -- Managing a stay ---------------------------------------------------
    "Check In": "Enregistrement",
    "Estimated arrival time": "Heure d'arrivée estimée",
    "Add dates": "Ajouter des dates",
    'Your details': 'Vos coordonnées',
    'Name': 'Nom',
    'Mobile': 'Portable',
    'Booked under': 'Réservé au nom de',
    'If we have your mobile we will text you on the morning you arrive. A number we cannot read means we cannot do that.': "Si nous avons votre portable, nous vous enverrons un message le matin de votre arrivée. Un numéro que nous ne pouvons pas lire nous en empêche.",
    'If that address is wrong, send us a message below and we will change it.': 'Si cette adresse est incorrecte, écrivez-nous ci-dessous et nous la corrigerons.',
    "Let us know roughly when to expect you, so someone's ready.":
        "Dites-nous à peu près quand vous arriverez, pour que quelqu'un vous accueille.",
    "Save": "Enregistrer",
    "Stay longer": "Prolonger le séjour",
    "Extra nights": "Nuits supplémentaires",
    "Add them": "Ajouter",
    "Change your dates": "Modifier vos dates",
    "New arrival": "Nouvelle arrivée",
    "New departure": "Nouveau départ",
    "Update dates": "Mettre à jour",
    "Requests": "Demandes",
    "Send request": "Envoyer la demande",
    "Airport transfer": "Transfert aéroport",
    "Flight number": "Numéro de vol",
    "Notes": "Remarques",
    "Save transfer details": "Enregistrer les détails du transfert",
    "Your notes": "Vos remarques",
    "Add to your stay": "Ajouter à votre séjour",
    "Cancel this booking": "Annuler cette réservation",
    "Received": "Reçu",
    "Refunded to you": "Remboursé",
    "In credit": "Avoir en votre faveur",
    "Payment": "Paiement",

    # -- Searching for a room ---------------------------------------------
    "Check availability": "Vérifier les disponibilités",
    "Available": "Disponible",
    "Unavailable": "Non disponible",
    "Search": "Rechercher",
    "Sleeps": "Couchages",
    "View room": "Voir la chambre",
    "No rooms are available for those dates.": "Aucune chambre n'est disponible à ces dates.",
    # -- The employee's own screens ---------------------------------------
    "Clock out": "Pointer la sortie",
    "Clock in": "Pointer l'arrivée",
    "Home screen": "Écran d'accueil",
    "Nobody staying right now.": "Aucun client sur place actuellement.",
    "Rooms": "Chambres",
    "Occupied": "Occupée",
    "Needs turning over": "À remettre en état",
    "Ready, guest today": "Prête, arrivée aujourd'hui",
    "Ready": "Prête",
    "leaving today": "départ aujourd'hui",
    "Guest still in, leaving today": "Client encore là, départ aujourd'hui",
    "arriving today": "arrivée aujourd'hui",
    "booked through": "réservé via",
    "The front door": "La porte d'entrée",
    "The Front Door": "La Porte d'Entrée",
    "Your stay": "Votre séjour",
    "Open the front door": "Ouvrir la porte d'entrée",
    "The door locks itself again once it is shut.": "La porte se verrouille d'elle-même une fois refermée.",
    "Last opened from here": "Dernière ouverture depuis cette page",
    "The front door is usually open. If you find it locked, this link opens it — please keep it to your party. If it still does not open, use the remote we gave you, or telephone us.": "La porte d'entrée est habituellement ouverte. Si vous la trouvez fermée à clé, ce lien l'ouvre — merci de le garder pour votre groupe. Si elle ne s'ouvre toujours pas, utilisez la télécommande que nous vous avons remise, ou appelez-nous.",
    "It opens from your phone during your stay — there is no key or code.": "Elle s'ouvre depuis votre téléphone pendant votre séjour — il n'y a ni clé ni code.",
    # The house guide (house_guide.html, _house_card.html). Only the page's own
    # labels: every section on it is the owner's words in each language.
    "The House": "La Maison",
    "The house": "La maison",
    "Read about the house": "En savoir plus sur la maison",
    "Arrival from {time}": "Arrivée à partir de {time}",
    "Departure by {time}": "Départ au plus tard à {time}",
    "Dinner at {time}": "Dîner à {time}",
    "Network": "Réseau",
    "Code": "Code",
    "The code will show here from {date}.": "Le code s'affichera ici à partir du {date}.",
    "Nothing has been written here yet.": "Rien n'a encore été écrit ici.",
    "Back to your booking": "Retour à votre réservation",
    "Back to your stay": "Retour à votre séjour",
    "still to do": "encore à faire",
    "Mark ready": "Marquer prête",
    "Somebody arrives today and this room is not done.": "Quelqu'un arrive aujourd'hui et cette chambre n'est pas prête.",
    "Arriving today": "Arrivées aujourd'hui",
    "Leaving today": "Départs aujourd'hui",
    "Dietary": "Régime alimentaire",
    "Asked for": "Demandé",
    "Nothing else on file.": "Rien d'autre au dossier.",
    "Nothing on your list today.": "Rien sur votre liste aujourd'hui.",
    "urgent": "urgent",
    # A stay's checklist on Today, said once above its items (task_entries).
    "{room}: get it ready": "{room} : à préparer",
    "My list": "Ma liste",
    "{room}: turn it round": "{room} : à remettre en état",
    "{done} of {total} done": "{done} sur {total} fait",
    "from {day}": "depuis le {day}",
    "Open the booking": "Ouvrir la réservation",
    "Open the Booking.com stay": "Ouvrir le séjour Booking.com",
    "Open the enquiry": "Ouvrir la demande",
    "Open the meeting": "Ouvrir la réunion",
    "Open the work": "Ouvrir les travaux",
    "Open its checklist": "Ouvrir sa liste",
    "Extras to hand over today": "Extras à remettre aujourd'hui",
    "overdue": "en retard",
    "Handed over": "Remis",
    "Everything still to prepare": "Tout ce qui reste à préparer",
    "Your shift": "Votre service",
    "You're not rostered today.": "Vous n'êtes pas planifié aujourd'hui.",
    "Also on today": "Également aujourd'hui",
    "Who's arriving?": "Qui arrive ?",
    "Tap your name, enter your PIN, and you're clocked in.": "Touchez votre nom, saisissez votre code, et vous êtes pointé.",
    "Nobody on the team yet.": "Aucun membre de l'équipe pour le moment.",
    "already in": "déjà pointé",
    "no PIN set": "aucun code défini",
    "clear": "effacer",
    "Cancel": "Annuler",
    "My Shifts": "Mes services",
    "Offered to you": "Proposé à vous",
    "Accept": "Accepter",
    "Decline": "Refuser",
    "Your upcoming shifts": "Vos prochains services",
    "Nothing scheduled.": "Rien de planifié.",
    "Request swap": "Demander un échange",
    "Your swap requests": "Vos demandes d'échange",
    "Time Off": "Congés",
    "Request time off": "Demander un congé",
    "From": "Du",
    "Type": "Type",
    "Vacation": "Vacances",
    "Sick": "Maladie",
    "Personal": "Personnel",
    "Other": "Autre",
    "Reason (optional)": "Motif (facultatif)",
    "Submit request": "Envoyer la demande",
    "Your requests": "Vos demandes",
    "No time off requested yet.": "Aucun congé demandé pour le moment.",
    "Announcements": "Annonces",
    "No announcements right now.": "Aucune annonce pour le moment.",
    "Edit": "Modifier",
    "Show until (optional)": "Afficher jusqu'au (facultatif)",
    "Save changes": "Enregistrer les modifications",
    "Post an announcement": "Publier une annonce",
    "Post": "Publier",
    "Past Announcements": "Annonces passées",
    # -- The rest of the employee's screens ------------------------
    "Edit profile": "Modifier le profil",
    "Update phone / emergency contact": "Mettre à jour téléphone / contact d'urgence",
    "Arrival PIN": "Code d'arrivée",
    # Signing in: the copy has to be blunt in every language, because one
    # button stops somebody's password working.
    "Signing in": "Connexion",
    "Signs in as {email}.": "Se connecte avec {email}.",
    "Change it": "Le modifier",
    "Reset their password": "Réinitialiser son mot de passe",
    "Send the invite again": "Renvoyer l'invitation",
    "Their invitation hasn't been used yet. If the email didn't reach them, share this link directly:":
        "L'invitation n'a pas encore été utilisée. Si l'e-mail ne lui est pas parvenu, "
        "partagez ce lien directement :",
    "Send the invite again emails them a fresh link, and this one stops working.":
        "Renvoyer l'invitation lui envoie un nouveau lien par e-mail, et celui-ci cesse "
        "de fonctionner.",
    "They can reset their own password from the sign-in page.":
        "Il ou elle peut réinitialiser son mot de passe depuis la page de connexion.",
    "No email provider is configured, so nobody can reset their own password yet.":
        "Aucun service d'e-mail n'est configuré : personne ne peut encore réinitialiser "
        "son mot de passe.",
    "Reset their password voids the password they use now: it no longer works, and they are emailed a link to choose a new one.":
        "Réinitialiser son mot de passe annule celui utilisé aujourd'hui : il ne "
        "fonctionne plus, et un lien pour en choisir un nouveau lui est envoyé par e-mail.",
    "Remove it": "Le supprimer",
    "Stored hashed — nobody can read it back, so write it down for them or set a new one if they forget.": "Stocké sous forme hachée — personne ne peut le relire : notez-le pour la personne concernée, ou définissez-en un nouveau si elle l'oublie.",
    "+ Add": "Ajouter",
    "Contract & compliance": "Contrat et conformité",
    "Contract": "Contrat",
    "Trial period ends": "Fin de la période d'essai",
    "Fixed term ends": "Fin du contrat à durée déterminée",
    "Notice period": "Préavis",
    "Short of what this role requires": "Ne remplit pas encore les exigences du poste",
    "Currently holds": "Détient actuellement",
    "Equipment & Keys": "Matériel et clés",
    "Nothing issued yet.": "Rien de remis pour le moment.",
    "Log issued item": "Enregistrer un article remis",
    "Details": "Détails",
    "Role": "Poste",
    "Start date": "Date de début",
    "On the team since": "Dans l'équipe depuis",
    "Tasks completed (7d / 30d)": "Tâches terminées (7 j / 30 j)",
    "Open tasks now": "Tâches en cours",
    "Skills / certifications": "Compétences / certifications",
    "Emergency contact": "Contact d'urgence",
    "Reason for leaving": "Motif du départ",
    "Pay reference": "Référence de paie",
    "Reference only — actual payroll runs through your accountant. This is here so you have one place to check rate/type at a glance.": "Pour information seulement — la paie est traitée par votre comptable. C'est ici pour avoir le taux et le type sous les yeux.",
    "Rate": "Taux",
    "Pay history": "Historique de paie",
    "Check-in Notes": "Notes d'entretien",
    "No notes yet.": "Aucune note pour le moment.",
    "Add note": "Ajouter une note",
    "Timesheet": "Feuille de temps",
    "Full report": "Rapport complet",
    "No clock-ins yet.": "Aucun pointage pour le moment.",
    "still clocked in": "encore pointé",
    "auto-closed": "clôturé automatiquement",
    "Flag": "Signaler",
    "Send": "Envoyer",
    "Documents": "Documents",
    "View": "Voir",
    "No documents uploaded yet.": "Aucun document téléversé pour le moment.",
    "Expiry date (optional — for permits, certifications)": "Date d'expiration (facultatif — pour permis, certifications)",
    "Upload": "Téléverser",
    "PDF, image, or Word doc, up to 15MB.": "PDF, image ou document Word, jusqu'à 15 Mo.",
    "Reimbursements": "Remboursements",
    "All expenses": "Toutes les dépenses",
    "Personal expense claims only — separate from supplier invoices, which live on the main Expenses page.": "Notes de frais personnelles uniquement — distinctes des factures fournisseurs, qui figurent sur la page Dépenses.",
    "No expense claims yet.": "Aucune note de frais pour le moment.",
    "+ New claim": "+ Nouvelle note de frais",
    "Employee Manual": "Manuel de l'employé",
    "Please read it, then confirm below.": "Merci de le lire, puis de confirmer ci-dessous.",
    "This has changed since you last read it.": "Ce document a changé depuis votre dernière lecture.",
    "Read confirmations": "Confirmations de lecture",
    "not yet read": "pas encore lu",
    "Remove": "Supprimer",
    "Save section": "Enregistrer la section",
    "+ Add section": "+ Ajouter une section",
    "You haven't acknowledged this yet.": "Vous n'avez pas encore confirmé la lecture.",
    "I've read this": "J'ai lu ce document",
    "I've read the update": "J'ai lu la mise à jour",
    "Team": "Équipe",
    "Export CSV": "Exporter en CSV",
    "Pay History (CSV)": "Historique de paie (CSV)",
    "Shifts": "Services",
    "Timesheets": "Feuilles de temps",
    "+ Add employee": "+ Ajouter un employé",
    "All": "Tous",
    "Active": "Actif",
    "Inactive": "Inactif",
    "Filter": "Filtrer",
    "Clear": "Effacer",
    "on shift": "en service",
    "invite pending": "invitation en attente",
    "Who's on the team, and their phone number if you need to reach someone.": "Qui fait partie de l'équipe, et son numéro si vous devez joindre quelqu'un.",
    "Team Calendar": "Calendrier de l'équipe",
    "Shift Schedule": "Planning des services",
    "← Prev": "← Précédent",
    "Next →": "Suivant →",
    "No active employees yet.": "Aucun employé actif pour le moment.",
    "Employee": "Employé",
    "Dinner covers": "Couverts au dîner",
    "Workshop covers": "Couverts atelier",
    "Working": "En service",
    "Approved time off": "Congé approuvé",
    "Nothing scheduled": "Rien de planifié",
    "Dinner covers booked": "Couverts au dîner réservés",
    "Workshop covers booked": "Couverts atelier réservés",
    "My Availability": "Mes disponibilités",
    "A normal week": "Une semaine type",
    "Day": "Jour",
    "Usually free?": "Habituellement libre ?",
    "Until": "À",
    "available": "disponible",
    "Save my week": "Enregistrer ma semaine",
    "One-off dates": "Dates exceptionnelles",
    "Date": "Date",
    "not available": "non disponible",
    "Note (optional)": "Remarque (facultatif)",
    "No upcoming exceptions.": "Aucune exception à venir.",
    "Tell us when you're normally free. This doesn't book anything — it just means the rota gets built around you instead of guessing. For a specific date, add an exception below.": "Dites-nous quand vous êtes normalement libre. Cela ne réserve rien — le planning sera simplement construit autour de vous plutôt qu'au hasard. Pour une date précise, ajoutez une exception ci-dessous.",
    "Leave the times blank if you're free all day.": "Laissez les heures vides si vous êtes libre toute la journée.",
    "Overrides the week above — use it for a specific day you can't do, or one you unusually can.": "Remplace la semaine type — pour un jour précis où vous ne pouvez pas, ou où vous pouvez exceptionnellement.",
    "Contacts": "Contacts",
    "Plumber, electrician, insurance broker, anyone the team might need to call in a hurry.": "Plombier, électricien, courtier d'assurance — toute personne que l'équipe pourrait devoir appeler en urgence.",
    "Add": "Ajouter",
    "Add a contact": "Ajouter un contact",
    "Add contact": "Ajouter le contact",
    "Shopping List": "Liste de courses",
    "Clear bought items": "Effacer les articles achetés",
    "Item": "Article",
    "Category": "Catégorie",
    "Store": "Magasin",
    "Nothing on the list right now.": "Rien sur la liste pour le moment.",
    "Ask HR": "Contacter les RH",
    "Goes straight to the owner — nobody else on the team can see this.": "Va directement au propriétaire — personne d'autre dans l'équipe ne peut le voir.",
    "Goes straight to the owners, {names} — nobody else on the team can see this.": "Va directement aux propriétaires, {names} — personne d'autre dans l'équipe ne peut le voir.",
    "Send privately": "Envoyer en privé",
    "Reply from the owner": "Réponse du propriétaire",
    "What's on your mind?": "Qu'avez-vous en tête ?",
    "What you've sent": "Ce que vous avez envoyé",
    "My Reviews": "Mes évaluations",
    "acknowledged": "confirmée",
    "needs your confirmation": "attend votre confirmation",
    "Strengths:": "Points forts :",
    "Areas to improve:": "Axes de progrès :",
    "Goals:": "Objectifs :",
    "Your comments:": "Vos commentaires :",
    "You don't have any reviews yet.": "Vous n'avez pas encore d'évaluation.",
    "Anything you'd like to add? (optional)": "Souhaitez-vous ajouter quelque chose ? (facultatif)",
    "Confirming means you've seen it, not necessarily that you agree — add a comment if you see it differently.": "Confirmer signifie que vous l'avez lue, pas nécessairement que vous êtes d'accord — ajoutez un commentaire si votre avis diffère.",
    "Notifications": "Notifications",

    # ------------------------------------------------------------------
    # From the design side's fr.json, 88 strings this table did not have.
    # Only the ones that were MISSING: 34 of the 118 we both had are worded
    # differently — 'Célébrations' against 'Réceptions', 'par nuit' against
    # 'la nuit' — and both are good French. Overwriting a translation that
    # is already here would be a copy decision rather than a merge, so the
    # existing wording stands until somebody chooses.
    # ------------------------------------------------------------------
    'Adults': 'Adultes',
    'Alternate date': 'Date alternative',
    'Anything else?': 'Autre chose ?',
    'Anything we should know': 'Ce que nous devrions savoir',
    'Arrival date': "Date d'arrivée",
    'Back to top': 'Haut de page',
    'Balance': 'Solde',
    'Balance due': 'Solde à régler',
    'Book in': 'Réserver',
    'Cancelled': 'Annulée',
    'Confirmed': 'Confirmée',
    'Departure date': 'Date de départ',
    'Deposit': 'Acompte',
    'Dietary notes': 'Régime alimentaire',
    'Exclusive hire': 'Privatisation',
    'Expected guests': 'Nombre de personnes attendu',
    'Follow the Restoration': 'Suivre la restauration',
    'Full name': 'Nom complet',
    'Guest': 'Voyageur',
    'Home': 'Accueil',
    'How many nights': 'Nombre de nuits',
    'Manage a reservation': 'Gérer une réservation',
    'Medical notes': 'Informations médicales',
    'Message': 'Message',
    'More': 'Plus',
    'Need something for your stay?': 'Besoin de quelque chose pour votre séjour ?',
    'Next': 'Suivant',
    'Night': 'Nuit',
    'Nights': 'Nuits',
    'No': 'Non',
    'No more than a few times a year.': 'Quelques fois par an, pas davantage.',
    'One moment…': 'Un instant…',
    'Open menu': 'Ouvrir le menu',
    'Optional': 'Facultatif',
    'Our story': 'Notre histoire',
    'Overview': "Vue d'ensemble",
    'Party': 'Nombre de personnes',
    'Pending': 'En attente',
    'Per night': 'La nuit',
    'Phone optional': 'Téléphone (facultatif)',
    'Photography & film': 'Photographie et tournage',
    'Please choose': 'Veuillez choisir',
    'Preferred date': 'Date souhaitée',
    'Previous': 'Précédent',
    'Privacy': 'Confidentialité',
    'Read along': 'Suivre le journal',
    'Registration': 'Inscription',
    'Request': 'Demande',
    'Reserve a table': 'Réserver une table',
    'Reserved': 'Réservé',
    'Secure payment': 'Paiement sécurisé',
    'Select': 'Sélectionner',
    'Send enquiry': 'Envoyer la demande',
    'Send message': 'Envoyer le message',
    'Send this with my enquiry': 'Joindre ceci à ma demande',
    'Sending…': 'Envoi en cours…',
    'Sent when there is something worth sending.': "Envoyé lorsqu'il y a quelque chose à raconter.",
    'Skip to content': 'Aller au contenu',
    'Something else': 'Autre chose',
    'Something to eat': 'Quelque chose à manger',
    'Sorry': 'Désolés',
    'Special requests': 'Demandes particulières',
    'Stay the night': 'Passer la nuit',
    'Submit': 'Envoyer',
    'Tell us': 'Dites-nous',
    'Tell us about your event': 'Parlez-nous de votre réception',
    'Terms': 'Conditions',
    'The Journal': 'Le Journal',
    'This room': 'Cette chambre',
    'Time': 'Heure',
    'Under 18': 'Moins de 18 ans',
    'Unsubscribe': 'Se désabonner',
    'Unsubscribe in one click.': 'Désabonnement en un clic.',
    'Update': 'Mettre à jour',
    'View this workshop': 'Voir ce séjour',
    'Wedding': 'Mariage',
    'What can we arrange for you?': 'Que pouvons-nous organiser pour vous ?',
    'What kind of event?': 'Quel type de réception ?',
    'Where to Begin': 'Par où commencer',
    'Workshop': 'Séjour',
    'Write to us': 'Écrivez-nous',
    'Yes': 'Oui',
    'Your past stays': 'Vos séjours précédents',
    'Your room': 'Votre chambre',
    'a night': 'la nuit',
    'optional': 'facultatif',
    'total': 'au total',
    '— choose —': '— choisir —',
    # The eleventh handover's new strings. Enquiry is demande/solicitud and ateliers stay ateliers/talleres, as elsewhere in this table.
    'Date asked for': 'Date souhaitée',
    'Help': 'Aide',
    'Let us know roughly when to expect you, so someone is there to meet you.': "Dites-nous à peu près quand vous arriverez, afin que quelqu'un soit là pour vous accueillir.",
    'Manage this enquiry': 'Gérer cette demande',
    'Occasion': 'Occasion',
    'The ateliers': 'Les séjours',
    'Your events': 'Vos événements',
    'stays &amp; general': 'séjours et questions générales',
    'retreats and events': 'séjours et événements',
    'For now, the château is open only to its guests.': "Pour l'instant, le château n'est ouvert qu'à ses hôtes.",
    # Handover q, 7 October: new English on the nav and the
    # booking pages. t() falls back silently, so without these a
    # French guest gets one English phrase mid-sentence and
    # nothing says so.
    'Ask to move your dates': 'Demander à déplacer vos dates',
    'Find an Enquiry': 'Retrouver une demande',
    'Manage a Booking': 'Gérer une réservation',
    'Nightly Stays': 'Séjours à la nuitée',
    'Photoshoots & Filming': 'Photographie et tournages',
    'The Family': 'La famille',
    'The Restoration': 'La restauration',
    'general enquiries': 'demandes générales',
    'stays': 'séjours',
    # The months, and the expected-weather block. t() is called on a
    # variable there, so the key scanner never asks for these -- but it
    # looks them up at runtime all the same, and without them a French
    # guest reads English headings on a page that is otherwise French.
    # The twelve paragraphs are the owner's own writing and are not
    # translated here.
    "January": "Janvier",
    "February": "Février",
    "March": "Mars",
    "April": "Avril",
    "May": "Mai",
    "June": "Juin",
    "July": "Juillet",
    "August": "Août",
    "September": "Septembre",
    "October": "Octobre",
    "November": "Novembre",
    "December": "Décembre",
    "Your address on the booking": "Votre adresse sur la réservation",
    # The revised handover q, 7 October: the bill on the manage page,
    # which the owner's test payment showed was leaving the tourist
    # tax out of its total.
    "In full": "Intégralement",
    "Paid": "Payé",
    "Taxe de séjour": "Taxe de séjour",
    "The rest stays on your bill and can be paid any time before you arrive.": "Le solde reste sur votre note et peut être réglé à tout moment avant votre arrivée.",
    "What to expect": "À quoi s'attendre",
    "At the château right now": "Au château en ce moment",
    "The valley at 900 metres, written from here rather than from an average. Not a forecast.": "La vallée à 900 mètres, écrite d'ici plutôt que d'après une moyenne. Ce n'est pas une prévision.",
    # Handover z7 (12 Oct): the rebuilt side menu, the room page's own dates,
    # the booking page's last line, and What's On's new heading.
    "The Château": "Le Château",
    "Plan Your Visit": "Préparer votre visite",
    "Change dates": "Modifier les dates",
    "Continue to book": "Continuer la réservation",
    "See everything you have with us": "Voir tout ce que vous avez chez nous",
    "Under restoration since 2013": "En restauration depuis 2013",
    "What’s On in the Ariège": "Que faire en Ariège",
    # 23 Nov 2026 (owner): check-out moved to 11am. Every sentence that carries the
    # times, written here so French never falls back to English while the page
    # memory catches up. Times as house_guide_clock writes them in French: 15h, 11h.
    "Arrival and departure": "Arrivée et départ",
    "Check-in from 3pm, check-out by 11am.": "Arrivée à partir de 15h, départ avant 11h.",
    "Check-in from 3pm, check-out by 11am. Later arrivals by arrangement.":
        "Arrivée à partir de 15h, départ avant 11h. Arrivée plus tardive sur demande.",
    "Check-in from 3pm, check-out by 11am. Arriving earlier? Early check-in is on request: choose it above and we will do our best.":
        "Arrivée à partir de 15h, départ avant 11h. Vous arrivez plus tôt ? L’arrivée anticipée est possible sur demande : choisissez-la ci-dessus et nous ferons de notre mieux.",
    "From 3pm · by 11am": "À partir de 15h · avant 11h",
    "Arrival is from 3pm and departure by 11am, unless your confirmation says otherwise. Tell us if you expect to arrive late so that someone can be there to meet you.":
        "L’arrivée se fait à partir de 15h et le départ avant 11h, sauf indication contraire dans votre confirmation. Prévenez-nous si vous pensez arriver tard, afin que quelqu’un soit là pour vous accueillir.",
    # 25 Nov 2026 (owner): L'Ariégeoise, the evening it takes on Cooking in the
    # Cuisine (_ws_copy.html, OCC). The page translator reads text between tags,
    # so the line is three pieces round the race's name, which stays as it is.
    # The day's English heading is the gloss under its French one and is left
    # alone, as page_text.py leaves every gloss.
    "The evening of": "Le soir de",
    ": a barbecue, then a film under the stars": " : un barbecue, puis un film à la belle étoile",
    # 25 Nov: "the farewell banquet" on a last night (BRIEF-itinerary-wording), for
    # L'Ariégeoise and the Fête de la Musique, and an occasion the owner wrote.
    ": the farewell banquet in the Salon de Musique, then dancing": " : le banquet d’adieu dans le Salon de Musique, puis on danse",
    "Bastille Day: the farewell banquet in the Salon de Musique, then dancing":
        "Le 14 Juillet : le banquet d’adieu dans le Salon de Musique, puis on danse",
    # 25 Nov 2026 (owner: "The itinerary is good, but the wording is not elegant
    # and marketing enough"; BRIEF-itinerary-wording). Every new line of the
    # retreats' days (_ws_copy.html) and of /events/private, written here so
    # neither waits on the translation job, in the house's register: vous, no
    # exclamation. "The afternoon is yours" is one phrase everywhere. Each key is
    # one text node: a line with italics in it is the words either side of them.
    "The afternoon is yours": "L’après-midi est à vous",
    "Collected at midday from the Grand Hôtel de l’Opéra, Toulouse, and driven into the Pyrénées, to luncheon in the garden":
        "On vient vous chercher à midi au Grand Hôtel de l’Opéra, à Toulouse, pour vous conduire dans les Pyrénées, jusqu’au déjeuner au jardin",
    "The afternoon to settle in, and to wander the château and its grounds":
        "L’après-midi pour vous installer, et flâner dans le château et son parc",
    "as the mountains turn blue, then dinner": "à l’heure où les montagnes bleuissent, puis le dîner",
    "as the mountains turn blue, then dinner by candlelight":
        "à l’heure où les montagnes bleuissent, puis le dîner aux chandelles",
    "as the mountains turn blue, then the welcome dinner by candlelight":
        "à l’heure où les montagnes bleuissent, puis le dîner de bienvenue aux chandelles",
    ", then the welcome dinner by candlelight": ", puis le dîner de bienvenue aux chandelles",
    "A last, unhurried breakfast, then the drive back to Toulouse at eleven":
        "Un dernier petit-déjeuner, sans hâte, puis le retour vers Toulouse à onze heures",
    "A last, unhurried breakfast, and the journey home": "Un dernier petit-déjeuner, sans hâte, puis le voyage du retour",
    # Cooking in the Cuisine, 25 Nov (owner): a class every full day and no Saturday market with the chef.
    "The classics of the French table, in a cooking class with the château’s chefs":
        "Les classiques de la table française, lors d’un cours de cuisine avec les chefs du château",
    "Back from Mirepoix, a cooking class with the château’s chefs, from the morning’s market":
        "De retour de Mirepoix, un cours de cuisine avec les chefs du château, autour du marché du matin",
    "An afternoon of chocolate-making in the pastry kitchen": "Un après-midi à travailler le chocolat, en pâtisserie",
    "Uncovering the frescoes with the restorers, or the afternoon to yourself":
        "Dégager les fresques aux côtés des restaurateurs, ou l’après-midi rien qu’à vous",
    "A barbecue in the grounds, then a film beneath the stars": "Un barbecue dans le parc, puis un film à la belle étoile",
    "The pastry kitchen, at the elbow of the pastry chef": "La pâtisserie, aux côtés du chef pâtissier",
    "Lunch in the old town of Foix, then the castle above its rooftops":
        "Déjeuner dans la vieille ville de Foix, puis le château qui domine ses toits",
    "A tasting of the region’s wines, then dinner in the village of Les Cabannes":
        "Une dégustation des vins de la région, puis le dîner au village des Cabannes",
    "Mirepoix on market day, beneath its medieval arcades, then the brocantes":
        "Mirepoix un jour de marché, sous ses arcades médiévales, puis les brocantes",
    "Dinner in the village of Les Cabannes": "Le dîner au village des Cabannes",
    "Into the vast cave at Lombrives, then lunch in Ax-les-Thermes":
        "Dans l’immense grotte de Lombrives, puis le déjeuner à Ax-les-Thermes",
    "Chocolate-making, or the afternoon to yourself": "La fabrication du chocolat, ou l’après-midi rien qu’à vous",
    "The farewell banquet in the Salon de Musique, then dancing": "Le banquet d’adieu dans le Salon de Musique, puis on danse",
    "Morning yoga, then the château and its restoration, room by room":
        "Le yoga du matin, puis le château et sa restauration, pièce par pièce",
    "The pastry kitchen with the pastry chef, or the afternoon to yourself":
        "La pâtisserie avec le chef pâtissier, ou l’après-midi rien qu’à vous",
    "A morning beside the restorers, as the frescoes and painted beams return to the light":
        "Une matinée aux côtés des restaurateurs, tandis que les fresques et les poutres peintes reviennent à la lumière",
    "Down the river by canoe, or the afternoon to yourself": "La descente de la rivière en canoë, ou l’après-midi rien qu’à vous",
    "Dinner by candlelight at the château": "Le dîner aux chandelles au château",
    "A cooking class with the château’s chefs": "Un cours de cuisine avec les chefs du château",
    "Supper of everything you made, then games at the table":
        "Un souper de tout ce que vous avez préparé, puis des jeux autour de la table",
    "The castle at Foix, and lunch in the old town below it":
        "Le château de Foix, et le déjeuner dans la vieille ville, à ses pieds",
    "The château through its antiques, and the stories behind them":
        "Le château à travers ses antiquités, et les histoires qu’elles racontent",
    "Out early to the brocantes and the dealers, while the best pieces are still on the tables":
        "Tôt le matin, chez les brocanteurs et les marchands, quand les plus belles pièces sont encore sur les tables",
    "Supper, with the day’s finds laid out on the table": "Le souper, avec les trouvailles du jour étalées sur la table",
    # "A village <em>vide-grenier</em>, where ...": the French word stays in its
    # italics, so the words round it carry the French order.
    "A village": "Un village et son",
    ", where whole attics come out onto the street": ", où des greniers entiers se vident dans la rue",
    "Lunch in Foix, then a cooking class or the afternoon to yourself":
        "Déjeuner à Foix, puis un cours de cuisine ou l’après-midi rien qu’à vous",
    "A cooking class with the château’s chefs, or the afternoon to yourself":
        "Un cours de cuisine avec les chefs du château, ou l’après-midi rien qu’à vous",
    "A tasting of the region’s wines, then dinner by candlelight":
        "Une dégustation des vins de la région, puis le dîner aux chandelles",
    "The morning given to the retreat’s own theme": "La matinée consacrée au thème du séjour",
    "A last morning on the retreat’s theme": "Une dernière matinée sur le thème du séjour",
    "The afternoon to settle in, with the château dressed for Christmas":
        "L’après-midi pour vous installer, dans un château paré pour Noël",
    "The château and its restoration, room by room": "Le château et sa restauration, pièce par pièce",
    "The gingerbread château, built with the pastry chef": "Le château en pain d’épices, construit avec le chef pâtissier",
    "A tasting of the region’s wines by the fire, then a Christmas film":
        "Une dégustation des vins de la région au coin du feu, puis un film de Noël",
    "The grounds,": "Le parc,",
    ", or a hand in dressing the tree": ", ou un coup de main pour décorer le sapin",
    # /events/private: Choose Your Days, and A Sample Private Retreat.
    "A morning at the stove with the château’s chefs, and an afternoon in the pastry kitchen":
        "Une matinée aux fourneaux avec les chefs du château, et un après-midi en pâtisserie",
    "Mirepoix on market day, beneath its medieval arcades, and the brocantes of the valley":
        "Mirepoix un jour de marché, sous ses arcades médiévales, et les brocantes de la vallée",
    "A morning beside the restorers, as the painted beams return to the light":
        "Une matinée aux côtés des restaurateurs, tandis que les poutres peintes reviennent à la lumière",
    "The gingerbread château, Christmas baking, and the Christmas banquet in the Salon de Musique":
        "Le château en pain d’épices, les pâtisseries de Noël, et le banquet de Noël dans le Salon de Musique",
    "Down the river by canoe, long afternoons by the pool, and a film beneath the stars":
        "La descente de la rivière en canoë, de longs après-midi au bord de la piscine, et un film à la belle étoile",
    "Three nights from the retreats’ own days, shaped around your party. Every stay is drawn up with you.":
        "Trois nuits tirées des journées des séjours, façonnées autour de votre groupe. Chaque séjour se compose avec vous.",
    "Welcomed with a glass of crémant, and shown to your rooms":
        "Accueillis avec une coupe de crémant, puis conduits à vos chambres",
    "A morning at the stove with the château’s chefs": "Une matinée aux fourneaux avec les chefs du château",
    "A last, unhurried breakfast": "Un dernier petit-déjeuner, sans hâte",
    "A picnic bag each, packed by the kitchen, for the journey onward":
        "Un panier pique-nique pour chacun, préparé par la cuisine, pour la suite du voyage",
    # -- Second sweep, 26 Nov 2026: the naming rule and the brocante tour, on the pages with an id in
    #    their address (a retreat's own page, a guest's own pages) and the 404 page, which the
    #    page_text.py staleness check does not walk. --------------------------------------------
    'The full château experience, three to seven nights':
        'L’expérience complète du château, de trois à sept nuits',
    'One price for the full château experience: every meal, the chefs, the brocantes, the restoration, and everything below. A night’s stay is a room and breakfast.':
        'Un seul prix pour l’expérience complète du château : chaque repas, les chefs, les brocantes, la restauration, et tout ce qui suit. Une nuit, c’est une chambre et le petit-déjeuner.',
    'One price for the full château experience: every meal, the chefs, the restoration, and everything below. A night’s stay is a room and breakfast.':
        'Un seul prix pour l’expérience complète du château : chaque repas, les chefs, la restauration, et tout ce qui suit. Une nuit, c’est une chambre et le petit-déjeuner.',
    'The classes: the retreat’s own theme, the kitchen, morning yoga and more, all optional':
        'Les cours : le thème propre au séjour, la cuisine, le yoga du matin et plus encore, tout est facultatif',
    'A traditional French breakfast, then the morning’s class or outing':
        'Un petit-déjeuner traditionnel français, puis le cours ou la sortie du matin',
    'The classes and outings: the brocantes, the kitchen or the restoration':
        'Les cours et les sorties : les brocantes, la cuisine ou la restauration',
    'While a retreat runs, the château takes no other guests. Not a floor, not a wing — the building, the gardens, the pool, the salons and the kitchen, for the length of your stay.':
        'Le temps d’un séjour, le château ne reçoit personne d’autre. Pas un étage, pas une aile — le bâtiment, les jardins, la piscine, les salons et la cuisine, pour toute la durée de votre venue.',
    'A retreat rather than a stay':
        'Un séjour plutôt qu’une simple nuit',
    'A retreat has the château on these dates':
        'Un séjour occupe le château à ces dates',
    "Everything charged, paid and given back, across every stay, retreat, event and dinner deposit, with a running balance. Each booking's own bill is the authority; this adds them up, booking by booking.":
        'Tout ce qui a été facturé, payé et remboursé, pour chaque nuit, séjour, événement et acompte de dîner, avec un solde courant. La facture de chaque réservation fait foi ; cette page les additionne, réservation par réservation.',
    'Anything you would like to add — a table for dinner, a place on a retreat — is on':
        'Tout ce que vous souhaitez ajouter — une table pour le dîner, une place sur un séjour — se trouve sur',
    'You will still receive emails about your own bookings — confirmations, changes and anything to do with a stay, a dinner or a retreat you have reserved.':
        'Vous recevrez toujours les e-mails concernant vos propres réservations — confirmations, modifications et tout ce qui touche à une nuit, un dîner ou un séjour que vous avez réservé.',
    'You have already sent feedback for this retreat — thank you!':
        'Vous nous avez déjà envoyé votre avis sur ce séjour — merci !',
    'Arrive a day early or stay on after the retreat, in the same rooms: booked here and paid online, at the nightly rate.':
        'Arrivez un jour plus tôt ou restez après le séjour, dans les mêmes chambres : réservé ici et payé en ligne, au tarif de la nuit.',
    'Move to other dates':
        'Changer de dates',
    'Registrations are non-refundable, deposit included. Write to us before you cancel — we can usually move you to other dates instead.':
        'Les inscriptions ne sont pas remboursables, acompte compris. Écrivez-nous avant d’annuler — nous pouvons généralement vous proposer d’autres dates.',
    'A Brocante Tour & Château Retreat':
        'Un circuit des brocantes et un séjour au château',
    'Antique & French Finds · A Brocante Tour & Château Retreat — Château de Gudanes':
        'Antique & French Finds · Un circuit des brocantes et un séjour au château — Château de Gudanes',
    'A three-day brocante tour from the château, devoted to':
        'Un circuit des brocantes de trois jours au départ du château, pour',
    ': the French art of hunting, unhurried, for beautiful old things. Go out to the antique markets, the hidden dealers and the village':
        ' : l’art français de dénicher, sans se presser, les beaux objets anciens. Partez vers les marchés d’antiquités, les marchands cachés et les',
    # Staff side, back-end review of 27 November 2026.
    "Not after days off, just a day you cannot do?": "Pas des congés, seulement un jour où vous ne pouvez pas venir ?",
    "Tell the rota when you cannot work": "Dites au planning quand vous ne pouvez pas travailler",
    "and nobody puts a shift on you then.": "et personne ne vous mettra de service ce jour-là.",
    "waiting for an answer": "en attente de réponse",
    "Coming up": "À venir",
    "Nothing booked or waiting. Ask for time off above.": "Rien de prévu ni en attente. Demandez un congé ci-dessus.",
    "Already taken or closed": "Déjà pris ou clos",
    "My Hours": "Mes heures",
    "When you cannot work": "Quand vous ne pouvez pas travailler",
    "A stretch of days you cannot do, like a course or a family visit?": "Plusieurs jours où vous ne pouvez pas venir, pour une formation ou une visite de famille ?",
    # Early check-in on the guest's booking page, 28 November 2026.
    'Early check-in':
        'Arrivée anticipée',
    'Agreed: your room will be ready for you from {time} on the day you arrive.':
        'C’est entendu : votre chambre sera prête à partir de {time} le jour de votre arrivée.',
    'We are sorry: we cannot have your room ready early this time. It will be ready for you from {time}.':
        'Nous sommes désolés : nous ne pouvons pas préparer votre chambre plus tôt cette fois-ci. Elle sera prête à partir de {time}.',
    'You have asked to check in early. We will write to you once we know whether your room can be ready.':
        'Vous avez demandé une arrivée anticipée. Nous vous écrirons dès que nous saurons si votre chambre peut être prête.',
    'I no longer need it':
        'Je n’en ai plus besoin',
    'Check-in is from {time}. Arriving earlier? Ask, and we will do our best.':
        'L’arrivée se fait à partir de {time}. Vous arrivez plus tôt ? Demandez-le, et nous ferons de notre mieux.',
    'When would you like to arrive?':
        'À quelle heure aimeriez-vous arriver ?',
    'e.g. around midday':
        'par ex. vers midi',
    'Ask for an early check-in':
        'Demander une arrivée anticipée',
    'We have noted that you no longer need an early check-in.':
        'Nous avons noté que vous n’avez plus besoin d’une arrivée anticipée.',
    'Thank you. We will write to you once we know whether your room can be ready early.':
        'Merci. Nous vous écrirons dès que nous saurons si votre chambre peut être prête plus tôt.',
    'Your early check-in is already agreed.':
        'Votre arrivée anticipée est déjà acceptée.',
    # Owner or staff, on a person's page (28 Nov 2026).
    'What they can open': "Ce qu'ils peuvent ouvrir",
    '{name} is an owner: every page, every profile, pay and the owner home, the same as you.': "{name} est propriétaire : chaque page, chaque profil, la paie et l'accueil du propriétaire, comme vous.",
    'Make them staff': 'En faire un membre du personnel',
    'Staff, on the {level} access level.': "Personnel, au niveau d'accès {level}.",
    'Staff, with the staff menu: their own shifts, hours, time off and the day’s work.': 'Personnel, avec le menu du personnel : ses services, ses heures, ses congés et le travail du jour.',
    'Access level': "Niveau d'accès",
    'Staff menu only': 'Menu du personnel uniquement',
    'What each level opens': 'Ce que chaque niveau ouvre',
    'Make them an owner': 'En faire un propriétaire',
    'owner': 'propriétaire',
    # 9 Dec 2026 (owner's brief, the retreats' food): every line Cuisine du Terroir
    # adds or changes, on the retreat pages and /workshops, What's On's two tables,
    # the days, and what is included. The section's French (its labels, the
    # larder's names, the captions, the menu's dishes) stays French on every page,
    # held by translate="no"; its English glosses are left alone, as every gloss
    # is. A line with French in italics is the words either side of them.
    'Gourmet French cooking from the garden, the markets and the farms of the Ariège, with every meal of it included':
        'Une cuisine française gastronomique, du potager, des marchés et des fermes de l’Ariège, chaque repas compris',
    'Food is one of the great pleasures of a retreat at Gudanes, and every meal at the château is cooked here, in its own kitchens, by its own chefs. They cook in the classic French way, from what the valley gives: herbs and vegetables gathered from the kitchen garden, trout from the farm beside the château, and cheeses, charcuterie and fruit from the markets of the Ariège.':
        'La table est l’un des grands plaisirs d’un séjour à Gudanes, et chaque repas au château est préparé ici, dans ses propres cuisines, par ses propres chefs. Ils cuisinent à la française, dans la tradition, avec ce que donne la vallée : les herbes et les légumes cueillis au potager, la truite de la ferme voisine du château, et les fromages, la charcuterie et les fruits des marchés de l’Ariège.',
    'The day opens with baguettes and croissants from the village':
        'La journée commence avec les baguettes et les croissants de la',
    ', and luncheon is a long table carried out into the garden. As the light goes,':
        ' du village, et le déjeuner se prend à une longue table dressée au jardin. À l’heure où le jour décline,',
    '; then, on most evenings, several courses served by candlelight on old French china, with the wines of France and of the Ariège. On others,':
        ' ; puis, la plupart des soirs, plusieurs plats servis aux chandelles dans la vieille porcelaine française, avec les vins de France et de l’Ariège. Les autres soirs, la',
    'turns over the embers beneath the stars, or the day ends with a supper of everything you cooked yourselves.':
        'grille sur la braise à la belle étoile, ou la journée s’achève par un souper de tout ce que vous avez cuisiné vous-mêmes.',
    '. As the light goes,':
        ' du village. À l’heure où le jour décline,',
    'by the fire; then several courses served by candlelight on old French china, with the wines of France and of the Ariège.':
        'au coin du feu ; puis plusieurs plats servis aux chandelles dans la vieille porcelaine française, avec les vins de France et de l’Ariège.',
    'Every meal at the château, cooked in its own kitchens':
        'Chaque repas au château, préparé dans ses propres cuisines',
    'Herbs and vegetables from its own garden':
        'Les herbes et les légumes de son propre potager',
    'From the farms and markets of the Ariège':
        'Des fermes et des marchés de l’Ariège',
    'Every meal, every glass, every apéritif':
        'Chaque repas, chaque verre, chaque apéritif',
    'Herbs, salads and vegetables, gathered for the day’s table from the château’s own garden.':
        'Herbes, salades et légumes, cueillis pour la table du jour dans le potager du château.',
    'Trout from the farm beside the château, grilled over the embers on the terrace.':
        'La truite de la ferme voisine du château, grillée sur la braise en terrasse.',
    'Trout from the farm beside the château.':
        'La truite de la ferme voisine du château.',
    'Bethmale, the Ariège’s own mountain cheese, and the farmhouse cheeses of the valley.':
        'Le bethmale, le fromage de montagne de l’Ariège, et les fromages fermiers de la vallée.',
    'The South-West’s own sausage, coiled over the embers, with the saucisse de foie and charcuterie of the Ariège.':
        'La saucisse du Sud-Ouest, enroulée sur la braise, avec la saucisse de foie et la charcuterie de l’Ariège.',
    'Tarts, gâteaux and the desserts of every dinner, made by hand in the château’s own pastry kitchen.':
        'Tartes, gâteaux et desserts de chaque dîner, faits à la main dans la pâtisserie du château.',
    'Strawberries and berries at their peak, for tarts and the desserts of summer.':
        'Fraises et fruits rouges au meilleur de leur saison, pour les tartes et les desserts de l’été.',
    'Honey from Pyrenean hives, for the breakfast table.':
        'Le miel des ruches pyrénéennes, pour la table du petit-déjeuner.',
    'Wines of the Ariège, a local crémant, and the great wines of France.':
        'Les vins de l’Ariège, un crémant de la région, et les grands vins de France.',
    'As the mountains turn blue, everyone gathers in Le Bar or out on the terrace. A Kir Royale, a Lillet tonic, a coupe of crémant, or a cocktail shaken with the château’s own botanical syrups, and something just as lovely without alcohol for anyone not drinking.':
        'À l’heure où les montagnes bleuissent, chacun se retrouve au Bar ou en terrasse. Un kir royal, un Lillet tonic, une coupe de crémant ou un cocktail préparé avec les sirops botaniques du château, et, pour qui ne boit pas, quelque chose d’aussi délicieux sans alcool.',
    'As the mountains turn blue, everyone gathers in Le Bar. A Kir Royale, a Lillet tonic, a coupe of crémant, or a cocktail shaken with the château’s own botanical syrups, and something just as lovely without alcohol for anyone not drinking.':
        'À l’heure où les montagnes bleuissent, chacun se retrouve au Bar. Un kir royal, un Lillet tonic, une coupe de crémant ou un cocktail préparé avec les sirops botaniques du château, et, pour qui ne boit pas, quelque chose d’aussi délicieux sans alcool.',
    ': a sample dinner menu':
        ' : un exemple de menu du dîner',
    'One summer evening, by way of example. The menu is the chefs’ own, and follows the day and the season.':
        'Un soir d’été, à titre d’exemple. Le menu est celui des chefs, et suit le jour et la saison.',
    'Allergies and diets are designed into the menu from the start: tell us when you register, and the chefs cook for you as carefully as for everyone else.':
        'Allergies et régimes sont pris en compte dès la conception du menu : dites-le-nous à l’inscription, et les chefs cuisinent pour vous avec autant de soin que pour tous les autres.',
    'A retreat guest':
        'Hôte d’un séjour',
    'Three to seven nights at Gudanes, with every meal, every glass and every apéritif included.':
        'De trois à sept nuits à Gudanes, chaque repas, chaque verre et chaque apéritif compris.',
    'See the dates and reserve your place':
        'Voir les dates et réserver votre place',
    'A menu that follows the seasons and changes every week, served in three intimate rooms of a nineteenth-century presbytery.':
        'Un menu qui suit les saisons et change chaque semaine, servi dans les trois salles intimes d’un presbytère du XIXe siècle.',
    'A farming family’s own Gascon beef and pork, cooked over the grill in their house on the village square. Recommended by Gault & Millau.':
        'Le bœuf gascon et le porc d’une famille d’éleveurs, cuits au grill dans leur maison sur la place du village. Recommandé par Gault & Millau.',
    ', beside the church':
        ', à côté de l’église',
    'A tasting of the region’s wines in Le Bar':
        'Une dégustation des vins de la région, au Bar',
    'Dinner at Maison Beaucoup, in a nineteenth-century presbytery in the village':
        'Le dîner à la Maison Beaucoup, dans un presbytère du XIXe siècle au village',
    'Dinner at La Maison Lacube, a farming family’s table on the square':
        'Le dîner à La Maison Lacube, la table d’une famille d’éleveurs sur la place',
    'Lunch at a favourite table in Foix’s old town, then the castle':
        'Le déjeuner à une table que nous aimons, dans la vieille ville de Foix, puis le château',
    'Into the vast cave at Lombrives, then lunch at a favourite table in Ax':
        'Dans l’immense grotte de Lombrives, puis le déjeuner à une table que nous aimons, à Ax',
    'Several courses by candlelight, from the château’s kitchen garden':
        'Plusieurs plats aux chandelles, venus du potager du château',
    'The castle at Foix, then lunch at a favourite table below it':
        'Le château de Foix, puis le déjeuner à une table que nous aimons, à ses pieds',
    'Lunch at a favourite table in Foix, then a cooking class or the afternoon to yourself':
        'Le déjeuner à une table que nous aimons, à Foix, puis un cours de cuisine ou l’après-midi rien qu’à vous',
    'as the mountains turn blue, then several courses by candlelight':
        'à l’heure où les montagnes bleuissent, puis plusieurs plats aux chandelles',
    'A tasting of the region’s wines, then several courses by candlelight':
        'Une dégustation des vins de la région, puis plusieurs plats aux chandelles',
    'Several courses by candlelight, then a film':
        'Plusieurs plats aux chandelles, puis un film',
    ', then several courses by candlelight':
        ', puis plusieurs plats aux chandelles',
    'Several courses by candlelight':
        'Plusieurs plats aux chandelles',
    'Every meal from the château’s chefs: a French breakfast, a long luncheon, and dinners of several courses, from the kitchen garden, the markets and the farms of the Ariège':
        'Chaque repas par les chefs du château : un petit-déjeuner à la française, un long déjeuner et des dîners de plusieurs plats, du potager, des marchés et des fermes de l’Ariège',
    'Dinner out at Maison Beaucoup, the finer table of the valley, and at La Maison Lacube, a farming family’s table recommended by Gault & Millau':
        'Des dîners à la Maison Beaucoup, la table la plus raffinée de la vallée, et à La Maison Lacube, la table d’une famille d’éleveurs recommandée par Gault & Millau',
    'Lunch out at favourite tables in the old towns of Foix and Ax-les-Thermes':
        'Des déjeuners à des tables que nous aimons, dans les vieilles villes de Foix et d’Ax-les-Thermes',
    'The château’s own cuisine at every meal, from its garden and the markets and farms of the Ariège, with wine, cocktails and crémant included':
        'La cuisine du château à chaque repas, de son potager, des marchés et des fermes de l’Ariège, vin, cocktails et crémant compris',
    'Cuisine du terroir, by the château’s chefs':
        'La cuisine du terroir, par les chefs du château',
}

ES = {
    # The nav and its calls to action, from the final_25 handover.
    "See the rooms": "Ver las habitaciones",
    "Stay a night first": "Quédese una noche",
    "Your email": "Su correo electrónico",
    "Workshops & Retreats": "Retiros",
    "Dine at La Table": "Comer en La Table",
    "Enquire": "Consultar",
    "Reserve": "Reservar",
    "See dates": "Ver fechas",
    # Booking confirmation, from the final_20 handover.
    'Your stay is booked': 'Su estancia está reservada',
    'Save this link, or write down your reference code and the email you booked with — that is how you check in and manage this booking later.': 'Guarde este enlace, o apunte su código de referencia y el correo con el que reservó: así es como hace el check-in y gestiona esta reserva más adelante.',
    # The VAT working paper.
    'VAT': 'IVA',
    'VAT collected': 'IVA cobrado',
    'Rates': 'Tipos',
    'Source': 'Origen',
    'Basis': 'Base',
    'Gross': 'Bruto',
    'Net': 'Neto',
    'estimate': 'estimación',
    'estimated': 'estimado',
    'sealed': 'sellado',
    'Nothing collected in this period.': 'Nada cobrado en este período.',
    'The rates these figures used': 'Los tipos usados en estas cifras',
    'This is a working paper, not your VAT return.': 'Esto es un documento de trabajo, no su declaración de IVA.',
    'Nothing in this period is VAT to declare.': 'Nada en este periodo es IVA que declarar.',
    'The house is registered for VAT from {day}. Before then it charges none, so there is no working to show.': 'La casa está registrada para el IVA desde el {day}. Antes no lo cobra, así que no hay nada que mostrar.',
    'Change the date': 'Cambiar la fecha',
    'The house is not registered for VAT, so its bills carry none and there is no working to show.': 'La casa no está registrada para el IVA: sus facturas no lo llevan, así que no hay nada que mostrar.',
    'Registered since? Say so on the rates page': '¿Registrada ya? Indíquelo en la página de tipos',
    'Counted from {day}, when the house is registered for VAT.': 'Contado desde el {day}, cuando la casa queda registrada para el IVA.',
    'The days before it are not in these figures: there was no VAT to declare on them.': 'Los días anteriores no están en estas cifras: no había IVA que declarar.',
    '{n} Booking.com stays are not in the figures yet.': '{n} estancias de Booking.com aún no están en las cifras.',
    "Booking.com's emails give no price; its reservations statement does. Upload the latest one and they are counted here.": 'Los correos de Booking.com no dan precio; su extracto de reservas sí. Suba el último y se contarán aquí.',
    'Booking.com stays': 'Estancias de Booking.com',
    'Booking.com charged {amount} in commission on these stays. It is a purchase, not VAT collected, so it is not in the total. Booking.com invoices from the Netherlands without French VAT, so the VAT on it is normally reverse-charged: declared and deducted on the same return. Check this with your accountant.': 'Booking.com cobró {amount} de comisión por estas estancias. Es una compra, no IVA repercutido, así que no está en el total. Booking.com factura desde los Países Bajos sin IVA francés, por lo que normalmente se aplica la inversión del sujeto pasivo: se declara y se deduce en la misma declaración. Compruébelo con su contable.',
    'Hand it to your accountant as a starting point. Two things to tell them:': 'Entréguelo a su contable como punto de partida. Dos cosas que debe saber:',
    'The till figures are exact — each closed day seals its VAT per rate.': 'Las cifras de la caja son exactas: cada día cerrado sella su IVA por tipo.',
    'Rooms, ateliers and extras are estimated: the configured rate applied to revenue by service date. French VAT on services is normally due when payment is received, which is a different date.': 'Habitaciones, talleres y extras son estimados: el tipo configurado aplicado a los ingresos por fecha de servicio. En Francia el IVA de servicios se devenga normalmente al cobro, que es otra fecha.',
    'day in this period was never closed off.': 'día de este período nunca se cerró.',
    'days in this period were never closed off.': 'días de este período nunca se cerraron.',
    'Their takings are not in the till figures below. Close them on the Cash up page and this number will change.': 'Sus ingresos no están en las cifras de caja de abajo. Ciérrelos en la página de Cierre de caja y este número cambiará.',
    'closed day in this period could not be read.': 'día cerrado de este período no se pudo leer.',
    'closed days in this period could not be read.': 'días cerrados de este período no se pudieron leer.',
    'Their sealed VAT is not in the form the till writes, so it is left out of the till figures below rather than guessed at. Have it looked at before these figures go to your accountant.': 'Su IVA sellado no tiene la forma que escribe la caja, así que queda fuera de las cifras de caja de abajo en lugar de suponerse. Hágalo revisar antes de enviar estas cifras a su gestor.',
    'Set on the Rates page. Only your accountant can confirm which apply here — a wrong rate is charged to every guest until somebody notices.': 'Definidos en la página Tipos. Solo su contable puede confirmar cuáles aplican aquí: un tipo erróneo se cobra a cada huésped hasta que alguien lo note.',
    'Taxe de séjour is not on this page. It is collected for the commune rather than earned by the château, and it is held apart from room prices — so nothing here includes it.': 'La tasa turística no aparece aquí. Se recauda para el municipio y no la gana el château, y se mantiene aparte del precio de las habitaciones: nada aquí la incluye.',
    # The till bar.
    'Service': 'Servicio',
    'open': 'abiertas',
    'covers': 'comensales',
    'on tabs': 'en cuentas',
    'taken': 'cobrado',
    'to arrive': 'por llegar',
    # The till's floor plan: the room, and seating somebody in it.
    'Floor plan': 'Plano de sala',
    'Back to service': 'Volver al servicio',
    'Add a table': 'Añadir una mesa',
    'Number or name': 'Número o nombre',
    'Where': 'Dónde',
    'Seats': 'Plazas',
    'seats': 'plazas',
    'Table': 'Mesa',
    'Covers': 'Comensales',
    'Tap to seat': 'Tocar para sentar',
    'Seat them': 'Sentarlos',
    'Every table is occupied': 'Todas las mesas están ocupadas',
    'Booked in tonight, not seated': 'Reservados esta noche, sin sentar',
    'Off the floor plan': 'Fuera del plano',
    'Open something off the plan': 'Abrir fuera del plano',
    'For tables pushed together, or a party somewhere the plan does not cover.': 'Para mesas juntadas, o un grupo donde el plano no llega.',
    'Call it': 'Llámala',
    'Terrace, two together': 'Terraza, dos juntas',
    'Open it': 'Abrir',
    'No tables on the floor plan yet.': 'Todavía no hay mesas en el plano.',
    'Lay out the room': 'Organizar la sala',
    'No tables yet. Add the first one above.': 'Sin mesas. Añada la primera arriba.',
    'Take off the floor': 'Retirar de la sala',
    'off the floor': 'fuera de la sala',
    'Put back': 'Devolver',
    'Cash up': 'Cierre de caja',
    'The pass': 'El pase',
    'Laying the room out once is what makes seating a single touch — the till takes the table name and the covers from here, so nobody types on a tablet during service.': 'Organizar la sala una vez hace que sentar sea un solo toque: la caja toma de aquí el nombre de la mesa y los comensales, para que nadie escriba en una tableta durante el servicio.',
    'Salle': 'Sala',
    'Terrace': 'Terraza',
    'Bar': 'Barra',
    'Private': 'Privado',
    'Private Retreats': 'Retiros privados',
    # -- Navigation and shell -------------------------------------------
    "Stay": "Alojarse",
    "Stay Now": "Reservar estancia",
    "Workshops": "Retiros",
    "Retreats": "Retiros",
    "Weddings & Events": "Bodas y eventos",
    "Weddings & Celebrations": "Bodas y celebraciones",
    "Weddings": "Bodas",
    "Photoshoots": "Sesiones de fotos",
    "Celebrations": "Celebraciones",
    # /links, the Instagram page (23 November 2026).
    "Celebrate": "Celebrar",
    "Newsletter": "Boletín",
    "Private Photo & Videoshoots": "Sesiones privadas de foto y vídeo",
    "Gallery & Story": "Galería e historia",
    "Inside the Château": "El interior del château",
    "The house as she stands today": "La casa tal como está hoy",
    "The Château & Its Grounds": "El château y sus jardines",
    "The Restoration Story": "La historia de la restauración",
    "Life at the Château": "La vida en el château",
    "Gallery Overview": "Vista general de la galería",
    "The Views": "Las vistas",
    "About & History": "Historia",
    "Press": "Prensa",
    "The family": "La familia",
    "Check dates": "Consultar fechas",
    "Manage Booking": "Gestionar mi reserva",
    "Menu": "Menú",
    "Close menu": "Cerrar menú",
    "Subscribe to our newsletter": "Suscríbase a nuestro boletín",
    "The restoration as it happens, and the retreat dates. No more than a few times a year; unsubscribe in one click.": "La restauración a medida que avanza y las fechas de los retiros. Unas pocas veces al año; se da de baja con un clic.",
    "Subscribe": "Suscribirse",
    "Email": "Correo electrónico",
    "Email address": "Dirección de correo electrónico",
    "Groups": "Grupos",
    "Change or cancel a reservation": "Modificar o cancelar una reserva",
    "Manage your booking": "Gestionar mi reserva",
    "I need to cancel": "Necesito cancelar",
    "Write to us first": "Escríbanos primero",
    "Cancel this booking anyway": "Cancelar la reserva de todos modos",
    "Terms & Conditions": "Términos y condiciones",
    "Privacy Policy": "Política de privacidad",
    "Legal Notice": "Aviso legal",
    "Mentions légales": "Mentions légales",
    "Visit": "Visitar",
    "Nightly stays": "Estancias por noche",
    "La Table": "La Table",
    "Dining": "La Table",
    "The restoration": "La restauración",
    "Gallery": "Galería",
    "Follow": "Síganos",
    "Manage a booking": "Gestionar una reserva",
    "Find an enquiry": "Buscar una solicitud",
    "Photographs": "Fotografías",
    "Stay the Night": "Pase la noche",
    "Book": "Reservar",
    "Display currency": "Moneda",
    "Currency": "Moneda",
    "Language": "Idioma",
    "Password": "Contraseña",
    "Change sign-in address": "Cambiar la dirección de acceso",
    "Log out": "Cerrar sesión",
    # Beside the logo in the staff header.
    "Staff": "Equipo",
    # The back control in the staff header, shown only in the home-screen app.
    "Go back": "Volver",
    "Back to the home screen": "Volver a la pantalla de inicio",
    "charged in EUR": "cobrado en EUR",
    "Ariège · French Pyrénées · Restored since 2013":
        "Ariège · Pirineos franceses · En restauración desde 2013",
    # The dates under the engraving, and the History page's link (z22).
    "Eight centuries at Gudanes": "Ocho siglos en Gudanes",
    "The fortress": "La fortaleza",
    "The château, by Gabriel": "El castillo, de Gabriel",
    "The History": "La historia",
    "What’s On": "Qué hacer",
    "In the Ariège": "En el Ariège",
    "At Gudanes": "En Gudanes",
    "What’s On at Gudanes": "Qué hacer en Gudanes",
    "Getting Here": "Cómo llegar",
    # Dinner at Gudanes and the home-page banner (25 Nov 2026).
    "Dinner at Gudanes": "Cena en Gudanes",
    "Chef in residence": "Chef residente",
    "Book your stay": "Reserve su estancia",
    "See the menu": "Ver el menú",
    "Dinner from": "Cena desde",
    "a person": "por persona",
    "wine included": "vino incluido",

    # -- Booking ---------------------------------------------------------
    "Your dates": "Sus fechas",
    "Arrival": "Llegada",
    "Departure": "Salida",
    "Guests": "Huéspedes",
    "Who is coming": "Quién viene",
    "Your name": "Su nombre",
    "Phone": "Teléfono",
    "Phone (optional)": "Teléfono (opcional)",
    "Anything else we should know?": "¿Algo más que debamos saber?",
    "Book this room": "Reservar esta habitación",
    "Request to book": "Solicitar reserva",
    "night": "noche",
    "nights": "noches",
    "per night": "por noche",
    "Total": "Total",
    "Still to pay": "Pendiente de pago",
    "This was due on": "Este importe vencía el",
    "Or the surname it is under": "O el apellido de la reserva",
    "Either one will do, along with the reference.":
        "Cualquiera de los dos sirve, junto con la referencia.",
    "The declaration for it is here.": "La declaración está aquí.",

    "Pay part of it instead": "Pagar solo una parte",

    "How much would you like to pay now?": "¿Cuánto desea pagar ahora?",

    "Continue": "Continuar",

    "The rest stays on your bill and can be paid any time, or on arrival.":

        "El resto queda en su cuenta y puede pagarse en cualquier momento, o a su llegada.",
    "Paid in full — thank you.": "Pagado en su totalidad — gracias.",
    "Reference": "Referencia",
    "Reference code": "Código de reserva",
    "Status": "Estado",
    "Dates": "Fechas",
    "Room": "Habitación",
    "Party size": "Número de personas",

    # -- The availability calendar ---------------------------------------
    "Not available": "No disponible",
    "Already booked": "Ya reservado",
    "Booked on another channel": "Reservado en otro canal",
    "The château is full": "El château está completo",
    "In the past": "Fecha pasada",
    "Previous month": "Mes anterior",
    "Next month": "Mes siguiente",
    "Now choose your departure day.": "Ahora elija su fecha de salida.",

    # -- Ateliers ---------------------------------------------------------
    "Register": "Inscribirse",
    "Room arrangement": "Tipo de habitación",
    "Per person, sharing a room.": "Por persona, en habitación compartida.",
    "Includes": "Incluye",
    "per person": "por persona",
    "places": "plazas",
    "Dates to be announced.": "Fechas por confirmar.",

    # -- The guest's own account -----------------------------------------
    "Your château account": "Su cuenta del château",
    "Your stays": "Sus estancias",
    # Retreat, not workshop: the owner, 25 Nov 2026. "Retiro", as the retreat
    # days say it.
    "Your retreats": "Sus retiros",
    "Retreat": "Retiro",
    "The retreats": "Los retiros",
    "Your dinners": "Sus cenas",
    "Your account": "Su cuenta",
    # The guest's statement of account.
    "Your statement": "Su estado de cuenta",
    "Nothing charged or paid yet.": "Todavía no se ha cobrado ni pagado nada.",
    "Pay for this stay": "Pagar esta estancia",
    "Pay for this retreat": "Pagar este retiro",
    "Pay towards this event": "Pagar una parte de este evento",
    "Back to your account": "Volver a su cuenta",
    "Print": "Imprimir",
    # What a guest may ask of us, from their own page.
    "Your details": "Sus datos",
    "A copy of everything we hold about you": "Una copia de todo lo que conservamos sobre usted",
    "No more newsletter, offers or marketing texts": "Ni boletín, ni ofertas, ni mensajes promocionales",
    "Stop using my details for anything but my bookings": "Usen mis datos solo para mis reservas",
    "You asked us to stop using your details. We use them for nothing but the bookings you have with us.":
        "Nos pidió que dejáramos de usar sus datos. Solo los usamos para las reservas que tiene con nosotros.",
    "Ask us to delete what we hold about you": "Pedirnos que borremos sus datos",
    "Ask us to delete what we hold about you? It cannot be undone.":
        "¿Pedirnos que borremos lo que conservamos sobre usted? No se puede deshacer.",
    "Done. We will not send you the newsletter, offers or marketing texts.":
        "Hecho. No le enviaremos el boletín, ofertas ni mensajes promocionales.",
    "Recorded. We will use your details for nothing but the bookings you have with us.":
        "Anotado. Solo usaremos sus datos para las reservas que tiene con nosotros.",
    "We have your request. It will be done within a month.":
        "Hemos recibido su solicitud. Se atenderá en el plazo de un mes.",
    "Your booking": "Su reserva",
    "Your workshop": "Su retiro",
    "Your retreat": "Su retiro",
    "Your table": "Su mesa",
    "Your enquiry": "Su solicitud",
    "Nothing booked at the moment.": "No hay reservas por el momento.",
    "Manage this stay": "Gestionar esta estancia",
    "View this stay": "Ver esta estancia",
    "Manage this registration": "Gestionar esta inscripción",
    "Manage this booking": "Gestionar esta reserva",
    "See everything you have with us →": "Ver todas sus reservas →",
    "Facilities & Activities": "La casa y sus actividades",
    "Main": "Principal",
    "Events": "Eventos",
    "The Estate": "La finca",
    "Restoration": "La restauración",
    "Find My Enquiry": "Buscar mi consulta",
    "Find My Registration": "Buscar mi inscripción",
    "Find My Reservation": "Buscar mi reserva",
    "Find enquiry": "Buscar consulta",
    "Find reservation": "Buscar reserva",
    "Find registration": "Buscar inscripción",
    "Add to calendar": "Añadir al calendario",
    "View your bill": "Ver su factura",
    "paid": "pagado",
    "Save this link, or write down your reference code and the email you booked with — that's how you check in and manage this booking later.": "Guarde este enlace, o anote su código de reserva y el correo electrónico que utilizó — así es como hará su entrada y gestionará esta reserva más adelante.",
    "Contact": "Contacto",
    "A room, your own dates": "Una habitación, en sus fechas",
    "Dining only: a table at La Table": "Solo cena: una mesa en La Table",
    "Five rooms · from €{price} a night · breakfast included": "Cinco habitaciones · desde {price} € la noche · desayuno incluido",
    "Five rooms · breakfast included": "Cinco habitaciones · desayuno incluido",
    # 17 Oct: a sixth room (see FR).
    "Six rooms · breakfast included": "Seis habitaciones · desayuno incluido",
    "Six rooms · from one night": "Seis habitaciones · desde una noche",
    "Six rooms · from €{price} a night · breakfast included": "Seis habitaciones · desde {price} € la noche · desayuno incluido",
    "A room and breakfast, your own dates": "Habitación y desayuno, en sus fechas",
    "Five rooms · from one night": "Cinco habitaciones · desde una noche",
    "Cooking, the brocantes, the restoration and more": "La cocina, las brocantes, la restauración y mucho más",
    "Three to seven nights of": "De tres a siete noches de",
    "Three to seven nights · full board · itinerary included": "De tres a siete noches · pensión completa · programa incluido",
    "Fixed dates, a small group": "Fechas fijas, en grupo reducido",
    "Manage an existing booking": "Gestionar una reserva existente",
    "Stay in Winter": "Alojarse en invierno",
    "In the Valley": "En el valle",
    "Today": "Hoy",
    "Monday": "Lunes",
    "Tuesday": "Martes",
    "Wednesday": "Miércoles",
    "Thursday": "Jueves",
    "Friday": "Viernes",
    "Saturday": "Sábado",
    "Sunday": "Domingo",

    # -- Finding and confirming a booking ---------------------------------
    "Find My Booking": "Buscar mi reserva",
    "Find booking": "Buscar reserva",
    "Reference code": "Código de reserva",
    "Email you booked with": "Correo con el que reservó",
    "Email you enquired with": "Correo con el que hizo su consulta",
    "Thank you": "Gracias",
    "Booking request received": "Solicitud de reserva recibida",
    "Add-ons": "Extras",
    "Check in / view my booking": "Registrarse / ver mi reserva",
    "Add to calendar (.ics)": "Añadir al calendario (.ics)",
    "Save this page's link, or write down your reference code and the email you booked with — that's your check-in link for later, and how you'll manage this booking.":
        "Guarde el enlace de esta página, o anote su código de reserva y el correo con el que reservó — es su enlace de registro y la forma de gestionar esta reserva.",

    # -- Managing a stay ---------------------------------------------------
    "Check In": "Registro",
    "Estimated arrival time": "Hora estimada de llegada",
    "Add dates": "Añadir fechas",
    'Your details': 'Sus datos',
    'Name': 'Nombre',
    'Mobile': 'Móvil',
    'Booked under': 'Reservado a nombre de',
    'If we have your mobile we will text you on the morning you arrive. A number we cannot read means we cannot do that.': 'Si tenemos su móvil, le enviaremos un mensaje la mañana de su llegada. Un número que no podemos leer nos lo impide.',
    'If that address is wrong, send us a message below and we will change it.': 'Si esa dirección no es correcta, escríbanos abajo y la cambiaremos.',
    "Let us know roughly when to expect you, so someone's ready.":
        "Díganos aproximadamente cuándo llegará, para que alguien le reciba.",
    "Save": "Guardar",
    "Stay longer": "Alargar la estancia",
    "Extra nights": "Noches adicionales",
    "Add them": "Añadir",
    "Change your dates": "Cambiar sus fechas",
    "New arrival": "Nueva llegada",
    "New departure": "Nueva salida",
    "Update dates": "Actualizar",
    "Requests": "Peticiones",
    "Send request": "Enviar petición",
    "Airport transfer": "Traslado desde el aeropuerto",
    "Flight number": "Número de vuelo",
    "Notes": "Notas",
    "Save transfer details": "Guardar los datos del traslado",
    "Your notes": "Sus notas",
    "Add to your stay": "Añadir a su estancia",
    "Cancel this booking": "Cancelar esta reserva",
    "Received": "Recibido",
    "Refunded to you": "Reembolsado",
    "In credit": "Saldo a su favor",
    "Payment": "Pago",

    # -- Searching for a room ---------------------------------------------
    "Check availability": "Ver disponibilidad",
    "Available": "Disponible",
    "Unavailable": "No disponible",
    "Search": "Buscar",
    "Sleeps": "Capacidad",
    "View room": "Ver la habitación",
    "No rooms are available for those dates.": "No hay habitaciones disponibles en esas fechas.",
    # -- The employee's own screens ---------------------------------------
    "Clock out": "Fichar salida",
    "Clock in": "Fichar entrada",
    "Home screen": "Pantalla de inicio",
    "Nobody staying right now.": "Ningún huésped alojado ahora mismo.",
    "Rooms": "Habitaciones",
    "Occupied": "Ocupada",
    "Needs turning over": "Pendiente de preparar",
    "Ready, guest today": "Lista, llegada hoy",
    "Ready": "Lista",
    "leaving today": "salida hoy",
    "Guest still in, leaving today": "Huésped aún dentro, salida hoy",
    "arriving today": "llegada hoy",
    "booked through": "reservado a través de",
    "The front door": "La puerta principal",
    "The Front Door": "La Puerta Principal",
    "Your stay": "Su estancia",
    "Open the front door": "Abrir la puerta principal",
    "The door locks itself again once it is shut.": "La puerta se vuelve a cerrar sola al cerrarla.",
    "Last opened from here": "Última apertura desde aquí",
    "The front door is usually open. If you find it locked, this link opens it — please keep it to your party. If it still does not open, use the remote we gave you, or telephone us.": "La puerta principal suele estar abierta. Si la encuentra cerrada con llave, este enlace la abre — guárdelo solo para su grupo. Si aun así no se abre, use el mando que le dimos o llámenos.",
    "It opens from your phone during your stay — there is no key or code.": "Se abre desde su teléfono durante su estancia — no hay llave ni código.",
    # The house guide (house_guide.html, _house_card.html). Only the page's own
    # labels: every section on it is the owner's words in each language.
    "The House": "La Casa",
    "The house": "La casa",
    "Read about the house": "Saber más sobre la casa",
    "Arrival from {time}": "Llegada a partir de las {time}",
    "Departure by {time}": "Salida como muy tarde a las {time}",
    "Dinner at {time}": "Cena a las {time}",
    "Network": "Red",
    "Code": "Clave",
    "The code will show here from {date}.": "La clave aparecerá aquí a partir del {date}.",
    "Nothing has been written here yet.": "Todavía no hay nada escrito aquí.",
    "Back to your booking": "Volver a su reserva",
    "Back to your stay": "Volver a su estancia",
    "still to do": "aún por hacer",
    "Mark ready": "Marcar lista",
    "Somebody arrives today and this room is not done.": "Hoy llega alguien y esta habitación no está lista.",
    "Arriving today": "Llegadas de hoy",
    "Leaving today": "Salidas de hoy",
    "Dietary": "Dieta",
    "Asked for": "Ha pedido",
    "Nothing else on file.": "Nada más en el expediente.",
    "Nothing on your list today.": "Nada en su lista hoy.",
    "urgent": "urgente",
    # A stay's checklist on Today, said once above its items (task_entries).
    "{room}: get it ready": "{room}: preparar",
    "My list": "Mi lista",
    "{room}: turn it round": "{room}: dejar lista de nuevo",
    "{done} of {total} done": "{done} de {total} hecho",
    "from {day}": "desde el {day}",
    "Open the booking": "Abrir la reserva",
    "Open the Booking.com stay": "Abrir la estancia de Booking.com",
    "Open the enquiry": "Abrir la consulta",
    "Open the meeting": "Abrir la reunión",
    "Open the work": "Abrir la obra",
    "Open its checklist": "Abrir su lista",
    "Extras to hand over today": "Extras que entregar hoy",
    "overdue": "atrasado",
    "Handed over": "Entregado",
    "Everything still to prepare": "Todo lo que queda por preparar",
    "Your shift": "Su turno",
    "You're not rostered today.": "Hoy no está en el cuadrante.",
    "Also on today": "También hoy",
    "Who's arriving?": "¿Quién llega?",
    "Tap your name, enter your PIN, and you're clocked in.": "Toque su nombre, introduzca su PIN y quedará fichado.",
    "Nobody on the team yet.": "Todavía no hay nadie en el equipo.",
    "already in": "ya fichado",
    "no PIN set": "sin PIN asignado",
    "clear": "borrar",
    "Cancel": "Cancelar",
    "My Shifts": "Mis turnos",
    "Offered to you": "Ofrecido a usted",
    "Accept": "Aceptar",
    "Decline": "Rechazar",
    "Your upcoming shifts": "Sus próximos turnos",
    "Nothing scheduled.": "Nada programado.",
    "Request swap": "Solicitar cambio",
    "Your swap requests": "Sus solicitudes de cambio",
    "Time Off": "Vacaciones y ausencias",
    "Request time off": "Solicitar ausencia",
    "From": "Desde",
    "Type": "Tipo",
    "Vacation": "Vacaciones",
    "Sick": "Baja por enfermedad",
    "Personal": "Asuntos propios",
    "Other": "Otro",
    "Reason (optional)": "Motivo (opcional)",
    "Submit request": "Enviar solicitud",
    "Your requests": "Sus solicitudes",
    "No time off requested yet.": "Todavía no ha solicitado ninguna ausencia.",
    "Announcements": "Avisos",
    "No announcements right now.": "No hay avisos ahora mismo.",
    "Edit": "Editar",
    "Show until (optional)": "Mostrar hasta (opcional)",
    "Save changes": "Guardar cambios",
    "Post an announcement": "Publicar un aviso",
    "Post": "Publicar",
    "Past Announcements": "Avisos anteriores",
    # -- The rest of the employee's screens ------------------------
    "Edit profile": "Editar perfil",
    "Update phone / emergency contact": "Actualizar teléfono / contacto de emergencia",
    "Arrival PIN": "PIN de llegada",
    # Signing in: the copy has to be blunt in every language, because one
    # button stops somebody's password working.
    "Signing in": "Inicio de sesión",
    "Signs in as {email}.": "Inicia sesión con {email}.",
    "Change it": "Cambiarlo",
    "Reset their password": "Restablecer su contraseña",
    "Send the invite again": "Reenviar la invitación",
    "Their invitation hasn't been used yet. If the email didn't reach them, share this link directly:":
        "La invitación aún no se ha usado. Si el correo no le llegó, comparta este "
        "enlace directamente:",
    "Send the invite again emails them a fresh link, and this one stops working.":
        "Reenviar la invitación le envía un enlace nuevo por correo, y este deja de "
        "funcionar.",
    "They can reset their own password from the sign-in page.":
        "Puede restablecer su contraseña desde la página de inicio de sesión.",
    "No email provider is configured, so nobody can reset their own password yet.":
        "No hay proveedor de correo configurado, así que nadie puede restablecer su "
        "propia contraseña todavía.",
    "Reset their password voids the password they use now: it no longer works, and they are emailed a link to choose a new one.":
        "Restablecer su contraseña anula la que usa ahora: deja de funcionar, y se le "
        "envía por correo un enlace para elegir una nueva.",
    "Remove it": "Eliminarlo",
    "Stored hashed — nobody can read it back, so write it down for them or set a new one if they forget.": "Se guarda cifrado — nadie puede volver a leerlo: anótelo para la persona, o asigne uno nuevo si lo olvida.",
    "+ Add": "Añadir",
    "Contract & compliance": "Contrato y cumplimiento",
    "Contract": "Contrato",
    "Trial period ends": "Fin del periodo de prueba",
    "Fixed term ends": "Fin del contrato temporal",
    "Notice period": "Plazo de preaviso",
    "Short of what this role requires": "No cumple aún los requisitos del puesto",
    "Currently holds": "Posee actualmente",
    "Equipment & Keys": "Equipo y llaves",
    "Nothing issued yet.": "Nada entregado todavía.",
    "Log issued item": "Registrar artículo entregado",
    "Details": "Datos",
    "Role": "Puesto",
    "Start date": "Fecha de inicio",
    "On the team since": "En el equipo desde",
    "Tasks completed (7d / 30d)": "Tareas completadas (7 d / 30 d)",
    "Open tasks now": "Tareas abiertas ahora",
    "Skills / certifications": "Aptitudes / certificaciones",
    "Emergency contact": "Contacto de emergencia",
    "Reason for leaving": "Motivo de la salida",
    "Pay reference": "Referencia de nómina",
    "Reference only — actual payroll runs through your accountant. This is here so you have one place to check rate/type at a glance.": "Solo informativo — la nómina la gestiona su contable. Está aquí para consultar tarifa y tipo de un vistazo.",
    "Rate": "Tarifa",
    "Pay history": "Historial de nómina",
    "Check-in Notes": "Notas de seguimiento",
    "No notes yet.": "Ninguna nota todavía.",
    "Add note": "Añadir nota",
    "Timesheet": "Registro de horas",
    "Full report": "Informe completo",
    "No clock-ins yet.": "Ningún fichaje todavía.",
    "still clocked in": "aún fichado",
    "auto-closed": "cerrado automáticamente",
    "Flag": "Marcar",
    "Send": "Enviar",
    "Documents": "Documentos",
    "View": "Ver",
    "No documents uploaded yet.": "Ningún documento subido todavía.",
    "Expiry date (optional — for permits, certifications)": "Fecha de caducidad (opcional — para permisos, certificaciones)",
    "Upload": "Subir",
    "PDF, image, or Word doc, up to 15MB.": "PDF, imagen o documento Word, hasta 15 MB.",
    "Reimbursements": "Reembolsos",
    "All expenses": "Todos los gastos",
    "Personal expense claims only — separate from supplier invoices, which live on the main Expenses page.": "Solo gastos personales — aparte de las facturas de proveedores, que están en la página de Gastos.",
    "No expense claims yet.": "Ninguna solicitud de gasto todavía.",
    "+ New claim": "+ Nueva solicitud",
    "Employee Manual": "Manual del empleado",
    "Please read it, then confirm below.": "Léalo y confirme a continuación.",
    "This has changed since you last read it.": "Esto ha cambiado desde la última vez que lo leyó.",
    "Read confirmations": "Confirmaciones de lectura",
    "not yet read": "sin leer",
    "Remove": "Eliminar",
    "Save section": "Guardar sección",
    "+ Add section": "+ Añadir sección",
    "You haven't acknowledged this yet.": "Todavía no ha confirmado su lectura.",
    "I've read this": "He leído esto",
    "I've read the update": "He leído la actualización",
    "Team": "Equipo",
    "Export CSV": "Exportar CSV",
    "Pay History (CSV)": "Historial de nómina (CSV)",
    "Shifts": "Turnos",
    "Timesheets": "Registros de horas",
    "+ Add employee": "+ Añadir empleado",
    "All": "Todos",
    "Active": "Activo",
    "Inactive": "Inactivo",
    "Filter": "Filtrar",
    "Clear": "Borrar",
    "on shift": "en turno",
    "invite pending": "invitación pendiente",
    "Who's on the team, and their phone number if you need to reach someone.": "Quién está en el equipo, y su teléfono si necesita localizar a alguien.",
    "Team Calendar": "Calendario del equipo",
    "Shift Schedule": "Cuadrante de turnos",
    "← Prev": "← Anterior",
    "Next →": "Siguiente →",
    "No active employees yet.": "Ningún empleado activo todavía.",
    "Employee": "Empleado",
    "Dinner covers": "Comensales de cena",
    "Workshop covers": "Comensales de taller",
    "Working": "Trabajando",
    "Approved time off": "Ausencia aprobada",
    "Nothing scheduled": "Nada programado",
    "Dinner covers booked": "Comensales de cena reservados",
    "Workshop covers booked": "Comensales de taller reservados",
    "My Availability": "Mi disponibilidad",
    "A normal week": "Una semana normal",
    "Day": "Día",
    "Usually free?": "¿Normalmente libre?",
    "Until": "Hasta",
    "available": "disponible",
    "Save my week": "Guardar mi semana",
    "One-off dates": "Fechas puntuales",
    "Date": "Fecha",
    "not available": "no disponible",
    "Note (optional)": "Nota (opcional)",
    "No upcoming exceptions.": "Ninguna excepción próxima.",
    "Tell us when you're normally free. This doesn't book anything — it just means the rota gets built around you instead of guessing. For a specific date, add an exception below.": "Díganos cuándo suele estar libre. Esto no reserva nada — solo significa que el cuadrante se hace en torno a usted en lugar de a ciegas. Para una fecha concreta, añada una excepción abajo.",
    "Leave the times blank if you're free all day.": "Deje las horas en blanco si está libre todo el día.",
    "Overrides the week above — use it for a specific day you can't do, or one you unusually can.": "Anula la semana anterior — para un día concreto en que no puede, o en que sí puede excepcionalmente.",
    "Contacts": "Contactos",
    "Plumber, electrician, insurance broker, anyone the team might need to call in a hurry.": "Fontanero, electricista, corredor de seguros — cualquiera a quien el equipo pueda necesitar llamar con urgencia.",
    "Add": "Añadir",
    "Add a contact": "Añadir un contacto",
    "Add contact": "Añadir contacto",
    "Shopping List": "Lista de la compra",
    "Clear bought items": "Borrar artículos comprados",
    "Item": "Artículo",
    "Category": "Categoría",
    "Store": "Tienda",
    "Nothing on the list right now.": "Nada en la lista ahora mismo.",
    "Ask HR": "Consultar a RRHH",
    "Goes straight to the owner — nobody else on the team can see this.": "Va directamente al propietario — nadie más del equipo puede verlo.",
    "Goes straight to the owners, {names} — nobody else on the team can see this.": "Va directamente a los propietarios, {names} — nadie más del equipo puede verlo.",
    "Send privately": "Enviar en privado",
    "Reply from the owner": "Respuesta del propietario",
    "What's on your mind?": "¿Qué desea comentar?",
    "What you've sent": "Lo que ha enviado",
    "My Reviews": "Mis evaluaciones",
    "acknowledged": "confirmada",
    "needs your confirmation": "pendiente de su confirmación",
    "Strengths:": "Puntos fuertes:",
    "Areas to improve:": "Áreas de mejora:",
    "Goals:": "Objetivos:",
    "Your comments:": "Sus comentarios:",
    "You don't have any reviews yet.": "Todavía no tiene evaluaciones.",
    "Anything you'd like to add? (optional)": "¿Desea añadir algo? (opcional)",
    "Confirming means you've seen it, not necessarily that you agree — add a comment if you see it differently.": "Confirmar significa que la ha visto, no necesariamente que esté de acuerdo — añada un comentario si lo ve de otro modo.",
    "Notifications": "Notificaciones",
    # The eleventh handover's new strings. Enquiry is demande/solicitud and ateliers stay ateliers/talleres, as elsewhere in this table.
    'Date asked for': 'Fecha solicitada',
    'Help': 'Ayuda',
    'Let us know roughly when to expect you, so someone is there to meet you.': 'Indíquenos aproximadamente cuándo llegará, para que alguien esté allí para recibirle.',
    'Manage this enquiry': 'Gestionar esta solicitud',
    'Occasion': 'Ocasión',
    'Stay the night': 'Pasar la noche',
    'The ateliers': 'Los retiros',
    'Your events': 'Sus eventos',
    'stays &amp; general': 'estancias y consultas generales',
    'retreats and events': 'retiros y eventos',
    'For now, the château is open only to its guests.': 'Por ahora, el castillo solo está abierto a sus huéspedes.',
    # Handover q, 7 October. See the note on the French table.
    'Ask to move your dates': 'Solicitar un cambio de fechas',
    'Find an Enquiry': 'Buscar una consulta',
    'Manage a Booking': 'Gestionar una reserva',
    'Nightly Stays': 'Estancias por noche',
    'Photoshoots & Filming': 'Sesiones de fotos y rodajes',
    'The Family': 'La familia',
    'The Restoration': 'La restauración',
    'general enquiries': 'consultas generales',
    'stays': 'estancias',
    # See the note on the French table.
    "January": "Enero",
    "February": "Febrero",
    "March": "Marzo",
    "April": "Abril",
    "May": "Mayo",
    "June": "Junio",
    "July": "Julio",
    "August": "Agosto",
    "September": "Septiembre",
    "October": "Octubre",
    "November": "Noviembre",
    "December": "Diciembre",
    "Your address on the booking": "Su dirección en la reserva",
    # The revised handover q, 7 October: the bill on the manage page,
    # which the owner's test payment showed was leaving the tourist
    # tax out of its total.
    "In full": "Por completo",
    "Paid": "Pagado",
    "Taxe de séjour": "Tasa turística",
    "The rest stays on your bill and can be paid any time before you arrive.": "El resto queda en su cuenta y puede abonarse en cualquier momento antes de su llegada.",
    "What to expect": "Qué esperar",
    "At the château right now": "En el château en este momento",
    "The valley at 900 metres, written from here rather than from an average. Not a forecast.": "El valle a 900 metros, escrito desde aquí y no a partir de una media. No es una previsión.",
    # Handover z7 (12 Oct), as above.
    "The Château": "El Château",
    "Plan Your Visit": "Planifique su visita",
    "Change dates": "Cambiar las fechas",
    "Continue to book": "Continuar con la reserva",
    "See everything you have with us": "Ver todo lo que tiene con nosotros",
    "Under restoration since 2013": "En restauración desde 2013",
    "What’s On in the Ariège": "Qué hacer en Ariège",
    # 23 Nov 2026 (owner): check-out moved to 11am; the sentences that carry the
    # times. Times as house_guide_clock writes them in Spanish: 15:00, 11:00.
    "Arrival and departure": "Llegada y salida",
    "Check-in from 3pm, check-out by 11am.": "Entrada a partir de las 15:00, salida antes de las 11:00.",
    "Check-in from 3pm, check-out by 11am. Later arrivals by arrangement.":
        "Entrada a partir de las 15:00, salida antes de las 11:00. Llegadas más tardías, previo acuerdo.",
    "Check-in from 3pm, check-out by 11am. Arriving earlier? Early check-in is on request: choose it above and we will do our best.":
        "Entrada a partir de las 15:00, salida antes de las 11:00. ¿Llega antes? La entrada anticipada es bajo petición: elíjala arriba y haremos lo posible.",
    "From 3pm · by 11am": "Desde las 15:00 · antes de las 11:00",
    "Arrival is from 3pm and departure by 11am, unless your confirmation says otherwise. Tell us if you expect to arrive late so that someone can be there to meet you.":
        "La llegada es a partir de las 15:00 y la salida antes de las 11:00, salvo que su confirmación indique otra cosa. Avísenos si prevé llegar tarde, para que alguien pueda recibirle.",
    # 25 Nov 2026 (owner): L'Ariégeoise on Cooking in the Cuisine; see the French.
    "The evening of": "La noche de",
    ": a barbecue, then a film under the stars": ": una barbacoa y luego una película bajo las estrellas",
    # 25 Nov: "the farewell banquet" on a last night; see the French.
    ": the farewell banquet in the Salon de Musique, then dancing": ": el banquete de despedida en el Salon de Musique y luego baile",
    "Bastille Day: the farewell banquet in the Salon de Musique, then dancing":
        "El 14 de julio: el banquete de despedida en el Salon de Musique y luego baile",
    # 25 Nov 2026: the retreats' days and /events/private in their new words
    # (BRIEF-itinerary-wording); see the French. Usted, as the rest of the table.
    "The afternoon is yours": "La tarde es suya",
    "Collected at midday from the Grand Hôtel de l’Opéra, Toulouse, and driven into the Pyrénées, to luncheon in the garden":
        "Le recogemos a mediodía en el Grand Hôtel de l’Opéra, en Toulouse, y le llevamos a los Pirineos, a almorzar en el jardín",
    "The afternoon to settle in, and to wander the château and its grounds":
        "La tarde para instalarse y recorrer el castillo y sus jardines",
    "as the mountains turn blue, then dinner": "mientras las montañas se tiñen de azul, y luego la cena",
    "as the mountains turn blue, then dinner by candlelight":
        "mientras las montañas se tiñen de azul, y luego la cena a la luz de las velas",
    "as the mountains turn blue, then the welcome dinner by candlelight":
        "mientras las montañas se tiñen de azul, y luego la cena de bienvenida a la luz de las velas",
    ", then the welcome dinner by candlelight": ", y luego la cena de bienvenida a la luz de las velas",
    "A last, unhurried breakfast, then the drive back to Toulouse at eleven":
        "Un último desayuno sin prisas y, a las once, el regreso a Toulouse",
    "A last, unhurried breakfast, and the journey home": "Un último desayuno sin prisas, y el viaje de vuelta a casa",
    "The classics of the French table, in a cooking class with the château’s chefs":
        "Los clásicos de la mesa francesa, en una clase de cocina con los chefs del castillo",
    "Back from Mirepoix, a cooking class with the château’s chefs, from the morning’s market":
        "De vuelta de Mirepoix, una clase de cocina con los chefs del castillo, con lo comprado en el mercado",
    "An afternoon of chocolate-making in the pastry kitchen": "Una tarde de chocolate en el obrador de pastelería",
    "Uncovering the frescoes with the restorers, or the afternoon to yourself":
        "Descubrir los frescos junto a los restauradores, o la tarde para usted",
    "A barbecue in the grounds, then a film beneath the stars":
        "Una barbacoa en los jardines y luego una película bajo las estrellas",
    "The pastry kitchen, at the elbow of the pastry chef": "El obrador de pastelería, codo con codo con el chef pastelero",
    "Lunch in the old town of Foix, then the castle above its rooftops":
        "Almuerzo en el casco antiguo de Foix y, después, el castillo que domina sus tejados",
    "A tasting of the region’s wines, then dinner in the village of Les Cabannes":
        "Una cata de vinos de la región y luego la cena en el pueblo de Les Cabannes",
    "Mirepoix on market day, beneath its medieval arcades, then the brocantes":
        "Mirepoix en día de mercado, bajo sus soportales medievales, y luego las brocantes",
    "Dinner in the village of Les Cabannes": "La cena en el pueblo de Les Cabannes",
    "Into the vast cave at Lombrives, then lunch in Ax-les-Thermes":
        "La inmensa cueva de Lombrives y luego el almuerzo en Ax-les-Thermes",
    "Chocolate-making, or the afternoon to yourself": "Hacer chocolate, o la tarde para usted",
    "The farewell banquet in the Salon de Musique, then dancing":
        "El banquete de despedida en el Salon de Musique y luego baile",
    "Morning yoga, then the château and its restoration, room by room":
        "Yoga por la mañana y luego el castillo y su restauración, sala por sala",
    "The pastry kitchen with the pastry chef, or the afternoon to yourself":
        "El obrador con el chef pastelero, o la tarde para usted",
    "A morning beside the restorers, as the frescoes and painted beams return to the light":
        "Una mañana junto a los restauradores, mientras los frescos y las vigas pintadas vuelven a la luz",
    "Down the river by canoe, or the afternoon to yourself": "Río abajo en canoa, o la tarde para usted",
    "Dinner by candlelight at the château": "La cena a la luz de las velas en el castillo",
    "A cooking class with the château’s chefs": "Una clase de cocina con los chefs del castillo",
    "Supper of everything you made, then games at the table":
        "Una cena con todo lo que ha preparado y luego juegos alrededor de la mesa",
    "The castle at Foix, and lunch in the old town below it":
        "El castillo de Foix, y el almuerzo en el casco antiguo, a sus pies",
    "The château through its antiques, and the stories behind them":
        "El castillo a través de sus antigüedades, y las historias que esconden",
    "Out early to the brocantes and the dealers, while the best pieces are still on the tables":
        "Temprano, a las brocantes y a los anticuarios, cuando las mejores piezas aún están sobre las mesas",
    "Supper, with the day’s finds laid out on the table": "La cena, con los hallazgos del día dispuestos sobre la mesa",
    "A village": "Un pueblo y su",
    ", where whole attics come out onto the street": ", donde desvanes enteros salen a la calle",
    "Lunch in Foix, then a cooking class or the afternoon to yourself":
        "Almuerzo en Foix y luego una clase de cocina o la tarde para usted",
    "A cooking class with the château’s chefs, or the afternoon to yourself":
        "Una clase de cocina con los chefs del castillo, o la tarde para usted",
    "A tasting of the region’s wines, then dinner by candlelight":
        "Una cata de vinos de la región y luego la cena a la luz de las velas",
    "The morning given to the retreat’s own theme": "La mañana dedicada al tema del retiro",
    "A last morning on the retreat’s theme": "Una última mañana sobre el tema del retiro",
    "The afternoon to settle in, with the château dressed for Christmas":
        "La tarde para instalarse, con el castillo vestido para la Navidad",
    "The château and its restoration, room by room": "El castillo y su restauración, sala por sala",
    "The gingerbread château, built with the pastry chef":
        "El castillo de pan de jengibre, construido con el chef pastelero",
    "A tasting of the region’s wines by the fire, then a Christmas film":
        "Una cata de vinos de la región junto al fuego y luego una película navideña",
    "The grounds,": "Los jardines,",
    ", or a hand in dressing the tree": ", o echar una mano para decorar el árbol",
    # /events/private: Choose Your Days, and A Sample Private Retreat.
    "A morning at the stove with the château’s chefs, and an afternoon in the pastry kitchen":
        "Una mañana entre fogones con los chefs del castillo, y una tarde en el obrador de pastelería",
    "Mirepoix on market day, beneath its medieval arcades, and the brocantes of the valley":
        "Mirepoix en día de mercado, bajo sus soportales medievales, y las brocantes del valle",
    "A morning beside the restorers, as the painted beams return to the light":
        "Una mañana junto a los restauradores, mientras las vigas pintadas vuelven a la luz",
    "The gingerbread château, Christmas baking, and the Christmas banquet in the Salon de Musique":
        "El castillo de pan de jengibre, la repostería navideña y el banquete de Navidad en el Salon de Musique",
    "Down the river by canoe, long afternoons by the pool, and a film beneath the stars":
        "Río abajo en canoa, largas tardes junto a la piscina y una película bajo las estrellas",
    "Three nights from the retreats’ own days, shaped around your party. Every stay is drawn up with you.":
        "Tres noches tomadas de los días de los retiros, a la medida de su grupo. Cada estancia se diseña con usted.",
    "Welcomed with a glass of crémant, and shown to your rooms":
        "Recibidos con una copa de crémant y acompañados a sus habitaciones",
    "A morning at the stove with the château’s chefs": "Una mañana entre fogones con los chefs del castillo",
    "A last, unhurried breakfast": "Un último desayuno sin prisas",
    "A picnic bag each, packed by the kitchen, for the journey onward":
        "Una bolsa de pícnic para cada uno, preparada por la cocina, para el resto del viaje",
    # -- Second sweep, 26 Nov 2026: the naming rule and the brocante tour, on the pages with an id in
    #    their address (a retreat's own page, a guest's own pages) and the 404 page, which the
    #    page_text.py staleness check does not walk. --------------------------------------------
    'The full château experience, three to seven nights':
        'La experiencia completa del castillo, de tres a siete noches',
    'One price for the full château experience: every meal, the chefs, the brocantes, the restoration, and everything below. A night’s stay is a room and breakfast.':
        'Un solo precio para la experiencia completa del castillo: cada comida, los chefs, las brocantes, la restauración y todo lo que sigue. Una noche es una habitación y el desayuno.',
    'One price for the full château experience: every meal, the chefs, the restoration, and everything below. A night’s stay is a room and breakfast.':
        'Un solo precio para la experiencia completa del castillo: cada comida, los chefs, la restauración y todo lo que sigue. Una noche es una habitación y el desayuno.',
    'The classes: the retreat’s own theme, the kitchen, morning yoga and more, all optional':
        'Las clases: el tema propio del retiro, la cocina, el yoga matinal y más, todo opcional',
    'A traditional French breakfast, then the morning’s class or outing':
        'Un desayuno tradicional francés y, después, la clase o la salida de la mañana',
    'The classes and outings: the brocantes, the kitchen or the restoration':
        'Las clases y las salidas: las brocantes, la cocina o la restauración',
    'While a retreat runs, the château takes no other guests. Not a floor, not a wing — the building, the gardens, the pool, the salons and the kitchen, for the length of your stay.':
        'Mientras dura un retiro, el castillo no recibe a otros huéspedes. Ni una planta ni un ala — el edificio, los jardines, la piscina, los salones y la cocina, durante toda su estancia.',
    'A retreat rather than a stay':
        'Un retiro en lugar de una estancia',
    'A retreat has the château on these dates':
        'Un retiro ocupa el castillo en estas fechas',
    "Everything charged, paid and given back, across every stay, retreat, event and dinner deposit, with a running balance. Each booking's own bill is the authority; this adds them up, booking by booking.":
        'Todo lo cobrado, pagado y devuelto, en cada estancia, retiro, evento y depósito de cena, con un saldo acumulado. La factura de cada reserva es la referencia; aquí se suman, reserva por reserva.',
    'Anything you would like to add — a table for dinner, a place on a retreat — is on':
        'Todo lo que quiera añadir — una mesa para cenar, una plaza en un retiro — está en',
    'You will still receive emails about your own bookings — confirmations, changes and anything to do with a stay, a dinner or a retreat you have reserved.':
        'Seguirá recibiendo los correos sobre sus propias reservas — confirmaciones, cambios y todo lo relacionado con una estancia, una cena o un retiro que haya reservado.',
    'You have already sent feedback for this retreat — thank you!':
        'Ya nos ha enviado su opinión sobre este retiro — ¡gracias!',
    'Arrive a day early or stay on after the retreat, in the same rooms: booked here and paid online, at the nightly rate.':
        'Llegue un día antes o quédese después del retiro, en las mismas habitaciones: se reserva aquí y se paga en línea, a la tarifa por noche.',
    'Move to other dates':
        'Cambiar de fechas',
    'Registrations are non-refundable, deposit included. Write to us before you cancel — we can usually move you to other dates instead.':
        'Las inscripciones no son reembolsables, depósito incluido. Escríbanos antes de cancelar — normalmente podemos pasarle a otras fechas.',
    'A Brocante Tour & Château Retreat':
        'Una ruta de brocantes y un retiro en el castillo',
    'Antique & French Finds · A Brocante Tour & Château Retreat — Château de Gudanes':
        'Antique & French Finds · Una ruta de brocantes y un retiro en el castillo — Château de Gudanes',
    'A three-day brocante tour from the château, devoted to':
        'Una ruta de brocantes de tres días desde el castillo, dedicada a',
    ': the French art of hunting, unhurried, for beautiful old things. Go out to the antique markets, the hidden dealers and the village':
        ': el arte francés de buscar, sin prisa, objetos antiguos hermosos. Vaya a los mercados de antigüedades, a los anticuarios escondidos y a los',
    # Staff side, back-end review of 27 November 2026.
    "Not after days off, just a day you cannot do?": "¿No son vacaciones, solo un día que no puede venir?",
    "Tell the rota when you cannot work": "Diga al cuadrante cuándo no puede trabajar",
    "and nobody puts a shift on you then.": "y nadie le pondrá un turno ese día.",
    "waiting for an answer": "esperando respuesta",
    "Coming up": "Próximos",
    "Nothing booked or waiting. Ask for time off above.": "Nada previsto ni pendiente. Pida días libres arriba.",
    "Already taken or closed": "Ya disfrutados o cerrados",
    "My Hours": "Mis horas",
    "When you cannot work": "Cuándo no puede trabajar",
    "A stretch of days you cannot do, like a course or a family visit?": "¿Varios días que no puede venir, por un curso o una visita familiar?",
    # Early check-in on the guest's booking page, 28 November 2026.
    'Early check-in':
        'Entrada anticipada',
    'Agreed: your room will be ready for you from {time} on the day you arrive.':
        'De acuerdo: su habitación estará lista a partir de las {time} el día de su llegada.',
    'We are sorry: we cannot have your room ready early this time. It will be ready for you from {time}.':
        'Lo sentimos: esta vez no podemos tener su habitación lista antes. Estará lista a partir de las {time}.',
    'You have asked to check in early. We will write to you once we know whether your room can be ready.':
        'Ha solicitado una entrada anticipada. Le escribiremos en cuanto sepamos si su habitación puede estar lista.',
    'I no longer need it':
        'Ya no la necesito',
    'Check-in is from {time}. Arriving earlier? Ask, and we will do our best.':
        'La entrada es a partir de las {time}. ¿Llega antes? Pídalo y haremos lo posible.',
    'When would you like to arrive?':
        '¿A qué hora le gustaría llegar?',
    'e.g. around midday':
        'p. ej. hacia el mediodía',
    'Ask for an early check-in':
        'Solicitar una entrada anticipada',
    'We have noted that you no longer need an early check-in.':
        'Hemos tomado nota de que ya no necesita una entrada anticipada.',
    'Thank you. We will write to you once we know whether your room can be ready early.':
        'Gracias. Le escribiremos en cuanto sepamos si su habitación puede estar lista antes.',
    'Your early check-in is already agreed.':
        'Su entrada anticipada ya está confirmada.',
    # Owner or staff, on a person's page (28 Nov 2026).
    'What they can open': 'Lo que pueden abrir',
    '{name} is an owner: every page, every profile, pay and the owner home, the same as you.': '{name} es propietario: todas las páginas, todos los perfiles, la nómina y el inicio del propietario, igual que usted.',
    'Make them staff': 'Hacerle personal',
    'Staff, on the {level} access level.': 'Personal, con el nivel de acceso {level}.',
    'Staff, with the staff menu: their own shifts, hours, time off and the day’s work.': 'Personal, con el menú del personal: sus turnos, horas, días libres y el trabajo del día.',
    'Access level': 'Nivel de acceso',
    'Staff menu only': 'Solo el menú del personal',
    'What each level opens': 'Lo que abre cada nivel',
    'Make them an owner': 'Hacerle propietario',
    'owner': 'propietario',
    # 9 Dec 2026 (owner's brief, the retreats' food): every line Cuisine du Terroir
    # adds or changes, on the retreat pages and /workshops, What's On's two tables,
    # the days, and what is included. The section's French (its labels, the
    # larder's names, the captions, the menu's dishes) stays French on every page,
    # held by translate="no"; its English glosses are left alone, as every gloss
    # is. A line with French in italics is the words either side of them.
    'Gourmet French cooking from the garden, the markets and the farms of the Ariège, with every meal of it included':
        'Cocina francesa gastronómica del huerto, los mercados y las granjas del Ariège, con todas las comidas incluidas',
    'Food is one of the great pleasures of a retreat at Gudanes, and every meal at the château is cooked here, in its own kitchens, by its own chefs. They cook in the classic French way, from what the valley gives: herbs and vegetables gathered from the kitchen garden, trout from the farm beside the château, and cheeses, charcuterie and fruit from the markets of the Ariège.':
        'La comida es uno de los grandes placeres de un retiro en Gudanes, y cada comida del castillo se cocina aquí, en sus propias cocinas, por sus propios chefs. Cocinan a la manera clásica francesa, con lo que da el valle: hierbas y verduras recogidas en el huerto, trucha de la granja vecina al castillo, y quesos, embutidos y fruta de los mercados del Ariège.',
    'The day opens with baguettes and croissants from the village':
        'El día empieza con las baguettes y los cruasanes de la',
    ', and luncheon is a long table carried out into the garden. As the light goes,':
        ' del pueblo, y el almuerzo es una larga mesa llevada al jardín. Cuando cae la luz,',
    '; then, on most evenings, several courses served by candlelight on old French china, with the wines of France and of the Ariège. On others,':
        '; después, la mayoría de las noches, varios platos servidos a la luz de las velas en la antigua porcelana francesa, con los vinos de Francia y del Ariège. Otras noches, la',
    'turns over the embers beneath the stars, or the day ends with a supper of everything you cooked yourselves.':
        'se asa sobre las brasas bajo las estrellas, o el día termina con una cena de todo lo que ustedes mismos han cocinado.',
    '. As the light goes,':
        ' del pueblo. Cuando cae la luz,',
    'by the fire; then several courses served by candlelight on old French china, with the wines of France and of the Ariège.':
        'junto al fuego; después, varios platos servidos a la luz de las velas en la antigua porcelana francesa, con los vinos de Francia y del Ariège.',
    'Every meal at the château, cooked in its own kitchens':
        'Cada comida en el castillo, preparada en sus propias cocinas',
    'Herbs and vegetables from its own garden':
        'Hierbas y verduras de su propio huerto',
    'From the farms and markets of the Ariège':
        'De las granjas y los mercados del Ariège',
    'Every meal, every glass, every apéritif':
        'Cada comida, cada copa, cada aperitivo',
    'Herbs, salads and vegetables, gathered for the day’s table from the château’s own garden.':
        'Hierbas, ensaladas y verduras, recogidas para la mesa del día en el huerto del castillo.',
    'Trout from the farm beside the château, grilled over the embers on the terrace.':
        'Trucha de la granja vecina al castillo, asada sobre las brasas en la terraza.',
    'Trout from the farm beside the château.':
        'Trucha de la granja vecina al castillo.',
    'Bethmale, the Ariège’s own mountain cheese, and the farmhouse cheeses of the valley.':
        'El bethmale, el queso de montaña del Ariège, y los quesos de granja del valle.',
    'The South-West’s own sausage, coiled over the embers, with the saucisse de foie and charcuterie of the Ariège.':
        'La salchicha del Suroeste, enroscada sobre las brasas, con la saucisse de foie y los embutidos del Ariège.',
    'Tarts, gâteaux and the desserts of every dinner, made by hand in the château’s own pastry kitchen.':
        'Tartas, pasteles y los postres de cada cena, hechos a mano en el obrador del castillo.',
    'Strawberries and berries at their peak, for tarts and the desserts of summer.':
        'Fresas y frutos rojos en su mejor momento, para las tartas y los postres del verano.',
    'Honey from Pyrenean hives, for the breakfast table.':
        'Miel de colmenas pirenaicas, para la mesa del desayuno.',
    'Wines of the Ariège, a local crémant, and the great wines of France.':
        'Vinos del Ariège, un crémant de la zona y los grandes vinos de Francia.',
    'As the mountains turn blue, everyone gathers in Le Bar or out on the terrace. A Kir Royale, a Lillet tonic, a coupe of crémant, or a cocktail shaken with the château’s own botanical syrups, and something just as lovely without alcohol for anyone not drinking.':
        'Cuando las montañas se tiñen de azul, todos se reúnen en Le Bar o en la terraza. Un Kir Royale, un Lillet tonic, una copa de crémant o un cóctel preparado con los siropes botánicos del castillo, y algo igual de delicioso sin alcohol para quien no beba.',
    'As the mountains turn blue, everyone gathers in Le Bar. A Kir Royale, a Lillet tonic, a coupe of crémant, or a cocktail shaken with the château’s own botanical syrups, and something just as lovely without alcohol for anyone not drinking.':
        'Cuando las montañas se tiñen de azul, todos se reúnen en Le Bar. Un Kir Royale, un Lillet tonic, una copa de crémant o un cóctel preparado con los siropes botánicos del castillo, y algo igual de delicioso sin alcohol para quien no beba.',
    ': a sample dinner menu':
        ': un ejemplo de menú de cena',
    'One summer evening, by way of example. The menu is the chefs’ own, and follows the day and the season.':
        'Una noche de verano, a modo de ejemplo. El menú es de los chefs y sigue el día y la estación.',
    'Allergies and diets are designed into the menu from the start: tell us when you register, and the chefs cook for you as carefully as for everyone else.':
        'Las alergias y las dietas se tienen en cuenta desde el principio del menú: díganoslo al inscribirse y los chefs cocinarán para usted con el mismo cuidado que para todos los demás.',
    'A retreat guest':
        'Huésped de un retiro',
    'Three to seven nights at Gudanes, with every meal, every glass and every apéritif included.':
        'De tres a siete noches en Gudanes, con cada comida, cada copa y cada aperitivo incluidos.',
    'See the dates and reserve your place':
        'Ver las fechas y reservar su plaza',
    'A menu that follows the seasons and changes every week, served in three intimate rooms of a nineteenth-century presbytery.':
        'Un menú que sigue las estaciones y cambia cada semana, servido en tres salas íntimas de una antigua casa parroquial del siglo XIX.',
    'A farming family’s own Gascon beef and pork, cooked over the grill in their house on the village square. Recommended by Gault & Millau.':
        'La ternera gascona y el cerdo de una familia de ganaderos, hechos a la parrilla en su casa de la plaza del pueblo. Recomendado por Gault & Millau.',
    ', beside the church':
        ', junto a la iglesia',
    'A tasting of the region’s wines in Le Bar':
        'Una cata de vinos de la región en Le Bar',
    'Dinner at Maison Beaucoup, in a nineteenth-century presbytery in the village':
        'La cena en Maison Beaucoup, en una casa parroquial del siglo XIX en el pueblo',
    'Dinner at La Maison Lacube, a farming family’s table on the square':
        'La cena en La Maison Lacube, la mesa de una familia de ganaderos en la plaza',
    'Lunch at a favourite table in Foix’s old town, then the castle':
        'El almuerzo en una mesa favorita del casco antiguo de Foix, y luego el castillo',
    'Into the vast cave at Lombrives, then lunch at a favourite table in Ax':
        'La inmensa cueva de Lombrives y luego el almuerzo en una mesa favorita de Ax',
    'Several courses by candlelight, from the château’s kitchen garden':
        'Varios platos a la luz de las velas, del huerto del castillo',
    'The castle at Foix, then lunch at a favourite table below it':
        'El castillo de Foix, y luego el almuerzo en una mesa favorita a sus pies',
    'Lunch at a favourite table in Foix, then a cooking class or the afternoon to yourself':
        'El almuerzo en una mesa favorita de Foix y luego una clase de cocina o la tarde para usted',
    'as the mountains turn blue, then several courses by candlelight':
        'mientras las montañas se tiñen de azul, y luego varios platos a la luz de las velas',
    'A tasting of the region’s wines, then several courses by candlelight':
        'Una cata de vinos de la región y luego varios platos a la luz de las velas',
    'Several courses by candlelight, then a film':
        'Varios platos a la luz de las velas, y luego una película',
    ', then several courses by candlelight':
        ', y luego varios platos a la luz de las velas',
    'Several courses by candlelight':
        'Varios platos a la luz de las velas',
    'Every meal from the château’s chefs: a French breakfast, a long luncheon, and dinners of several courses, from the kitchen garden, the markets and the farms of the Ariège':
        'Cada comida de los chefs del castillo: un desayuno francés, un largo almuerzo y cenas de varios platos, del huerto, los mercados y las granjas del Ariège',
    'Dinner out at Maison Beaucoup, the finer table of the valley, and at La Maison Lacube, a farming family’s table recommended by Gault & Millau':
        'Cenas fuera en Maison Beaucoup, la mesa más refinada del valle, y en La Maison Lacube, la mesa de una familia de ganaderos recomendada por Gault & Millau',
    'Lunch out at favourite tables in the old towns of Foix and Ax-les-Thermes':
        'Almuerzos en mesas favoritas de los cascos antiguos de Foix y Ax-les-Thermes',
    'The château’s own cuisine at every meal, from its garden and the markets and farms of the Ariège, with wine, cocktails and crémant included':
        'La cocina del propio castillo en cada comida, de su huerto y de los mercados y granjas del Ariège, con vino, cócteles y crémant incluidos',
    'Cuisine du terroir, by the château’s chefs':
        'Cocina del terruño, de los chefs del castillo',
}

# The public pages' own prose, kept in its own file because it is 1,900
# sentences and would bury the strings above. Merged rather than looked up
# separately, so there is still ONE answer to what a word is in French: a
# string that is both a t() call and page prose cannot translate two ways.
#
# The entries here lose to the ones above on a clash. Those were written for
# a specific button or label and are the more deliberate of the two.
import page_text

FR = dict(page_text.FR, **FR)
ES = dict(page_text.ES, **ES)

TABLES = {"fr": FR, "es": ES}


def translate(text, lang):
    """The translated string, or the English one if there isn't a translation.

    Falling back rather than raising is deliberate: a half-translated site is
    readable, and a page that breaks because somebody added a sentence is not.
    """
    if not text or lang not in TABLES:
        return text
    return TABLES[lang].get(text, text)


def coverage(lang):
    """(translated, total) against the fullest table, for the tests to report."""
    table = TABLES.get(lang)
    if table is None:
        return 0, 0
    keys = set()
    for other in TABLES.values():
        keys |= set(other)
    return sum(1 for k in keys if table.get(k)), len(keys)
