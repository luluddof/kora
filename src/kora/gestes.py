"""LES GESTES : ce dont toute technique est faite (un seul arbre qui pousse, 2026-12-29 ; inventer.py en est le moteur).

Il n'y a PAS de liste de techniques ici. Il y a ce que le monde donne (SOURCES), ce qui change une chose en une autre (GESTES), ce dont
les gens ont besoin (USAGES) et ce que valent les matieres (MATIERES). Une technique est un ARBRE de gestes, d'un usage jusqu'aux sources.

Ajouter un geste = une ligne : ce qu'il prend, ce qu'il rend, ce qu'il gagne, ses PLACES (ce qui l'aide, et combien), ce qu'il veut, ce qu'il
donne, la matiere, la phrase. Il sert aussitot a tous les metiers qui acceptent ce qu'il rend. Module de simulation : jamais pygame.
"""
from __future__ import annotations

from typing import NamedTuple

# LES GRANDEURS qu'un peuple atteint (0 a 10) : jusqu'ou il sait chauffer, travailler fin, pousser fort, entamer dur, retenir, agir ensemble.
GRANDEURS = {
    "chaud": "la chaleur", "fin": "la finesse", "fort": "la force", "dur": "la dureté", "memoire": "la mémoire", "nombre": "agir à beaucoup",
}

# Ce que des mains nues et un feu de camp atteignent deja.
NU = {"chaud": 1.2, "fin": 0.8, "fort": 0.8, "dur": 0.8, "memoire": 0.6, "nombre": 0.8}


class Source(NamedTuple):
    """CE QUE LE MONDE DONNE. pays : ce qu'il faut autour de soi ("" : partout)."""

    sort: str
    niveau: float
    pays: str
    dit: str


SOURCES = {
    "*bras": Source("force", 1.0, "", "les bras"),
    "*main": Source("adresse", 1.0, "", "la main"),
    "*voix": Source("parole", 1.0, "", "la voix"),
    "*feu": Source("chaud", 1.0, "", "le feu"),  # partout (la steppe brule la bouse seche) ; c'est le charbon qui veut du bois
    "*soleil": Source("chaud", 0.7, "sec", "le soleil"),
    "*gibier": Source("sauvage", 1.0, "gibier", "les bêtes sauvages"),
    "*sol": Source("sol", 1.0, "terre", "la terre"),
    "*eau_vive": Source("courant", 1.3, "eau_vive", "l'eau qui court"),
    "*vent": Source("souffle", 1.2, "vent", "le vent"),
    "*ciel": Source("ciel", 1.0, "", "le ciel"),
}


class Geste(NamedTuple):
    """CE QUI CHANGE UNE CHOSE EN UNE AUTRE."""

    prend: tuple  # les sortes qu'il sait travailler
    rend: str
    gain: float
    places: dict  # {sorte: ce que vaut une aide de cette sorte} ; vides, le geste marche quand meme
    veut: dict  # {grandeur: seuil}
    donne: dict  # {grandeur: ce qu'atteint un peuple qui le maitrise}
    mat: str  # la propriete qu'il faut a une matiere ("" : aucune)
    dit: str
    exige: str = ""  # la place qui ne peut PAS rester vide
    pays: str = ""


G = Geste
GESTES = {
    # --- la chose dure et le tranchant
    "tailler": G("adresse", "piece", 0.8, {}, {}, {"fin": 1.2, "dur": 1.2}, "dur", "on taille un tranchant"),
    "os_pointe": G("adresse", "piece", 0.6, {}, {}, {"fin": 1.6}, "corne", "on tire une pointe d'un os"),
    "emmancher": G("piece", "piece", 0.5, {"fil": 0.25}, {"fin": 0.8}, {"fort": 1.4}, "bois", "on lui met un manche"),
    "polir": G("piece", "piece", 0.6, {"tour": 0.3}, {"fin": 1.0}, {"fin": 2.0, "dur": 2.0}, "dur", "on la polit"),
    "denteler": G("piece", "piece", 0.5, {}, {"fin": 1.8}, {"fin": 2.4}, "dur", "on lui fait des dents"),
    "aiguiser": G("metal", "piece", 1.6, {"tour": 0.3}, {"dur": 1.8}, {"fin": 2.6, "dur": 2.6}, "", "on en fait une lame"),
    # --- le metal
    "marteler": G("adresse", "metal", 1.2, {"force": 0.25}, {"dur": 1.8}, {"dur": 2.4, "fin": 2.0}, "malleable", "on martèle le métal"),
    "fondre": G("chaud", "metal", 1.5, {"vase": 0.25}, {"chaud": 3.4}, {"dur": 3.0}, "fusible", "on fond la roche"),
    "mouler": G("metal", "metal", 0.7, {"vase": 0.2}, {"chaud": 3.4, "fin": 1.8}, {"fin": 3.0}, "fusible", "on le coule dans un moule"),
    "allier": G("metal", "metal", 0.9, {}, {"chaud": 3.8, "dur": 2.6}, {"dur": 4.0}, "alliage", "on mêle deux métaux"),
    "tremper": G("metal", "metal", 1.2, {"force": 0.3}, {"chaud": 6.0, "dur": 3.0}, {"dur": 5.5}, "fer", "on le forge et on le trempe"),
    # --- la peau, le fil, la toile
    "ecorcher": G("adresse", "peau", 0.7, {"piece": 0.25}, {}, {"fin": 1.0}, "peau", "on prépare une peau"),
    "tanner": G("peau", "peau", 0.6, {"vase": 0.25}, {"memoire": 0.8}, {}, "bois", "on la tanne à l'écorce"),
    "coudre": G("peau", "toile", 0.6, {"piece": 0.25, "fil": 0.2}, {"fin": 0.8}, {"fin": 1.7}, "", "on la coud"),
    "tresser": G("adresse", "fil", 0.7, {}, {}, {"fin": 1.2}, "fibre", "on tresse des fibres"),
    "nouer": G("fil", "fil", 0.6, {}, {"fin": 0.8}, {"fin": 1.5}, "fibre", "on noue des mailles"),
    "filer": G("adresse", "fil", 1.0, {"tour": 0.45}, {"fin": 1.4}, {"fin": 2.6}, "laine", "on file"),
    "fouler": G("adresse", "toile", 1.1, {"force": 0.25, "bete": 0.15}, {"fin": 0.8}, {}, "poil", "on foule la laine en feutre"),
    "tisser": G("fil", "toile", 0.9, {"ouvrage": 0.15, "tour": 0.35}, {"fin": 1.6}, {"fin": 3.0}, "", "on tisse"),
    "teindre": G("toile", "toile", 0.5, {"vase": 0.25}, {"memoire": 1.0}, {}, "ocre", "on la teint"),
    # --- le vase
    "panier": G("fil", "vase", 0.4, {}, {}, {}, "fibre", "on en fait un panier"),
    "outre": G("peau", "vase", 0.6, {"fil": 0.2}, {"fin": 0.8}, {}, "peau", "on en fait une outre"),
    "evider": G("adresse", "vase", 0.5, {"piece": 0.35}, {}, {}, "bois", "on évide un tronc"),
    "modeler": G("adresse", "vase", 0.5, {}, {}, {"fin": 1.0}, "argile", "on modèle l'argile"),
    "cuire": G("vase", "vase", 0.6, {"chaud": 0.45}, {}, {"chaud": 2.6}, "argile", "on la cuit", "chaud"),
    "enduire": G("vase", "vase", 0.5, {}, {}, {}, "resine", "on l'enduit"),
    "monter_tour": G("vase", "vase", 0.4, {"tour": 0.45}, {"fin": 2.2}, {"fin": 2.8}, "argile", "on la monte au tour", "tour"),
    "cercler": G("vase", "vase", 0.7, {"metal": 0.3}, {"fin": 2.8, "dur": 2.4}, {}, "bois", "on cercle des planches"),
    # --- la chaleur
    "four": G("chaud", "chaud", 1.0, {"ouvrage": 0.25}, {"chaud": 1.8}, {"chaud": 3.4}, "argile", "on l'enferme dans un four"),
    "charbon": G("chaud", "chaud", 0.9, {"piece": 0.2}, {"chaud": 1.0}, {"chaud": 3.0}, "bois", "on brûle du charbon de bois"),
    "souffler": G("chaud", "chaud", 1.2, {"force": 0.3, "tour": 0.4, "peau": 0.2}, {"chaud": 2.6}, {"chaud": 6.2}, "peau", "un soufflet l'attise"),
    "roche_noire": G("chaud", "chaud", 1.8, {"charroi": 0.25}, {"chaud": 5.6}, {"chaud": 8.2}, "roche_noire", "on brûle la roche noire"),
    # --- ce qui se garde et se mange
    "secher": G("chaud", "vivres", 0.6, {"fil": 0.2, "ouvrage": 0.25}, {}, {}, "", "on sèche et on fume"),
    "saler": G("vivres", "vivres", 0.7, {"vase": 0.3}, {}, {}, "sel", "on sale"),
    "enfouir": G("force", "vivres", 0.4, {"vase": 0.4, "piece": 0.2}, {}, {}, "", "on enterre les réserves"),
    "cailler": G("bete", "vivres", 0.7, {"vase": 0.35}, {"memoire": 1.0}, {}, "", "on fait cailler le lait"),
    "bouillir": G("vivres", "vivres", 0.2, {"vase": 0.6}, {}, {}, "", "on cuit au pot", "vase"),
    "moudre": G("vivres", "vivres", 0.4, {"tour": 0.5, "force": 0.2}, {"dur": 1.2}, {}, "dur", "on moud le grain"),
    "engranger": G("ouvrage", "vivres", 0.7, {"signe": 0.35, "vase": 0.25}, {}, {"memoire": 1.6}, "", "on y serre la récolte"),
    # --- la force
    "lever": G("force", "force", 0.5, {}, {"fin": 0.8}, {"fort": 2.2}, "bois", "un levier la multiplie"),
    "atteler": G("bete", "force", 1.2, {"peau": 0.25, "fil": 0.2}, {"fin": 1.2}, {"fort": 3.2}, "trait", "on les attelle"),
    "corvee": G("accord", "force", 1.2, {"signe": 0.25}, {"nombre": 1.6}, {"fort": 4.0, "nombre": 2.2}, "", "tous tirent ensemble"),
    "treuil": G("force", "force", 0.9, {"fil": 0.25, "tour": 0.3}, {"fin": 2.2}, {"fort": 3.8}, "fibre", "un treuil enroule la corde"),
    # --- ce qui tourne
    "tourner": G("force", "tour", 0.6, {"piece": 0.2}, {"fin": 1.4}, {"fin": 2.4}, "bois", "un axe la fait tourner"),
    "pale": G("courant", "tour", 1.6, {"flot": 0.3, "ouvrage": 0.2}, {"fin": 2.4, "fort": 2.0}, {"fort": 5.0}, "bois", "elle pousse une roue"),
    "aile": G("souffle", "tour", 1.4, {"toile": 0.4}, {"fin": 2.4, "fort": 2.0}, {"fort": 5.0}, "bois", "il pousse des ailes", "toile"),
    "engrener": G("tour", "tour", 0.8, {"metal": 0.3}, {"fin": 3.4}, {"fin": 5.0}, "bois", "des dents se passent le mouvement"),
    "vapeur": G("chaud", "tour", 1.8, {"metal": 0.45}, {"chaud": 7.0, "fin": 4.6, "dur": 5.0}, {"fort": 7.5}, "fer", "la vapeur pousse un piston", "metal"),
    # --- l'elan
    "lancer": G("piece", "elan", 0.5, {}, {}, {}, "bois", "on la lance"),
    "fronder": G("adresse", "elan", 0.8, {}, {}, {}, "fibre", "une fronde jette la pierre"),
    "brandon": G("chaud", "elan", 0.6, {"fil": 0.2}, {}, {}, "resine", "on jette le feu"),
    "propulser": G("elan", "elan", 0.5, {}, {"fin": 1.0}, {}, "bois", "un crochet allonge le bras"),
    "plier": G("piece", "elan", 1.3, {"fil": 0.25}, {"fin": 1.0}, {"fin": 1.6}, "souple", "un bois plié la fait partir"),
    "lamer": G("elan", "elan", 0.8, {}, {"fin": 1.6}, {"fin": 2.4}, "corne", "on colle de la corne au bois"),
    "allonger": G("elan", "elan", 0.6, {}, {"dur": 1.4}, {}, "souple", "on l'allonge"),
    # Un cadre d'abord, des bras et des mains fines : « une catapulte au Néolithique, faite avec les bras » (le deuxieme joueur neuf, 2026-12-29).
    "contrepoids": G("force", "siege", 1.7, {"ouvrage": 0.3}, {"fort": 4.2, "fin": 3.2}, {"fort": 4.4}, "bois", "un grand poids tombe", "ouvrage"),
    "manivelle": G("elan", "elan", 0.8, {"metal": 0.3}, {"fin": 3.0, "dur": 2.4}, {}, "", "une manivelle le bande"),
    # --- ce qui flotte
    "radeau": G("force", "nage", 0.5, {"fil": 0.3}, {}, {}, "bois", "on assemble des troncs", "", "rive"),
    "coracle": G("peau", "nage", 0.6, {"fil": 0.2}, {"fin": 0.8}, {}, "peau", "on tend la peau sur des branches", "", "rive"),
    "coque": G("nage", "nage", 0.6, {"piece": 0.35}, {"dur": 1.0}, {}, "bois", "on creuse une coque"),
    "ramer": G("nage", "nage", 0.5, {"accord": 0.3}, {}, {}, "bois", "on rame ensemble"),
    "border": G("nage", "nage", 0.9, {"piece": 0.35, "metal": 0.2}, {"fin": 2.4, "dur": 2.0}, {"fin": 3.0}, "bois", "on la borde de planches"),
    "greer": G("nage", "nage", 0.8, {"toile": 0.5}, {}, {}, "bois", "une voile prend le vent", "toile", "vent"),
    "gouverner": G("nage", "nage", 0.6, {"signe": 0.4}, {"fin": 2.6}, {}, "bois", "on tient le cap"),
    "balancier": G("nage", "nage", 0.9, {"fil": 0.35}, {"fin": 1.2}, {}, "bois", "un flotteur la tient droite"),
    # --- CE QUI PREND TOUT SEUL (2026-12-29, le cinquieme joueur neuf : quinze ans de peche, et plus une invention de peche apres l'an 5)
    "collet": G("fil", "piege", 0.8, {}, {}, {}, "", "un nœud se resserre sur la bête"),
    "trappe": G("ouvrage", "piege", 0.8, {"piece": 0.25}, {}, {}, "", "la bête tombe dedans"),
    "hamecon": G("piece", "piege", 0.8, {"fil": 0.4}, {"fin": 1.2}, {"fin": 1.8}, "", "on la courbe au bout d'une ligne", "fil", "rive"),
    "nasse": G("vase", "piege", 0.9, {"fil": 0.2, "nage": 0.25}, {}, {}, "fibre", "le poisson y entre et n'en sort plus", "", "rive"),
    "claies": G("ouvrage", "piege", 1.1, {"accord": 0.3, "fil": 0.2}, {"nombre": 1.2}, {"nombre": 1.8}, "bois", "elle retient le poisson dans le courant", "", "rive"),
    "appater": G("piege", "piege", 0.6, {"vivres": 0.35}, {"memoire": 1.0}, {"memoire": 1.4}, "", "un appât l'attire"),
    "vivier": G("piege|flot", "vivres", 0.9, {"accord": 0.2}, {"memoire": 1.2}, {"memoire": 1.8}, "", "on y garde le poisson vivant", "", "rive"),
    # --- ce qui roule, ce que l'on charge
    "trainer": G("force", "charroi", 0.4, {"fil": 0.2}, {}, {}, "bois", "on le traîne"),
    "bater": G("bete", "charroi", 0.9, {"peau": 0.25, "fil": 0.2, "vase": 0.15}, {"fin": 0.8}, {}, "", "on les charge"),
    "rouler": G("charroi", "charroi", 0.6, {"tour": 0.45, "metal": 0.15}, {"fin": 1.8}, {}, "bois", "on le met sur des roues", "tour"),
    "aplanir": G("charroi", "charroi", 0.6, {"ouvrage": 0.3, "accord": 0.2}, {"nombre": 1.4}, {"nombre": 2.0}, "", "on aplanit un chemin"),
    "rail": G("charroi", "charroi", 0.8, {"metal": 0.5}, {"dur": 4.6, "nombre": 3.0}, {}, "", "on pose des rails", "metal"),
    # --- l'eau menee
    "rigole": G("force", "flot", 0.8, {"piece": 0.3}, {}, {"nombre": 1.4}, "", "on creuse une rigole", "", "eau"),
    "barrer": G("flot", "flot", 0.8, {"ouvrage": 0.35, "accord": 0.25}, {"fort": 2.0, "nombre": 1.4}, {"nombre": 3.0}, "", "une digue barre l'eau"),
    "monter_eau": G("force", "flot", 0.8, {"vase": 0.3, "tour": 0.4}, {"fin": 1.4}, {}, "", "on la monte", "vase", "eau"),
    # --- la plante
    "semer": G("sol", "pousse", 0.8, {}, {}, {"memoire": 1.0}, "graine", "on sème"),
    "bruler_champ": G("pousse", "pousse", 0.5, {"piece": 0.2}, {}, {}, "bois", "on brûle le bois avant"),
    "labourer": G("pousse", "pousse", 0.3, {"piece": 0.4, "force": 0.4}, {}, {}, "", "on ouvre la terre", "piece"),
    "arroser": G("pousse", "pousse", 0.2, {"flot": 0.65}, {}, {}, "", "on mène l'eau au champ", "flot"),
    "fumer_terre": G("pousse", "pousse", 0.3, {"bete": 0.45}, {}, {}, "", "les bêtes fument le champ", "bete"),
    "trier": G("pousse", "pousse", 0.5, {}, {}, {"memoire": 1.2}, "graine", "on garde les plus beaux grains"),
    "reposer": G("pousse", "pousse", 0.5, {}, {"memoire": 1.0}, {"memoire": 1.6}, "", "on laisse la terre se reposer"),
    "bon_jour": G("pousse", "pousse", 0.3, {"signe": 0.45}, {}, {}, "", "on sème au bon jour", "signe"),
    "planter": G("pousse", "pousse", 0.6, {}, {"memoire": 1.4}, {}, "bois", "on plante des arbres"),
    # --- la bete
    "suivre": G("sauvage", "bete", 0.4, {}, {}, {}, "", "on suit les troupeaux"),
    "apprivoiser": G("bete", "bete", 0.7, {"fil": 0.2}, {}, {}, "", "on garde les petits"),
    "parquer": G("bete", "bete", 0.4, {"ouvrage": 0.4}, {}, {}, "", "on les parque", "ouvrage"),
    "affourager": G("bete", "bete", 0.4, {"pousse": 0.4}, {}, {}, "", "on les nourrit l'hiver", "pousse"),
    "choisir": G("bete", "bete", 0.6, {"signe": 0.2}, {"memoire": 1.2}, {"memoire": 1.8}, "", "on choisit les portées"),
    "monter": G("bete", "bete", 1.0, {"peau": 0.25, "metal": 0.2}, {"fin": 1.2}, {"fort": 2.4}, "monture", "on monte dessus"),
    # --- l'ouvrage
    "pieux": G("force", "ouvrage", 0.6, {"piece": 0.35}, {}, {}, "bois", "on plante des pieux"),
    "fosse": G("force", "ouvrage", 0.5, {"piece": 0.3, "accord": 0.2}, {}, {}, "", "on creuse un fossé"),
    "terre_crue": G("adresse", "ouvrage", 0.6, {}, {}, {"fin": 1.0}, "argile", "on bâtit en terre"),
    "tente": G("peau|toile", "ouvrage", 0.6, {}, {}, {}, "bois", "on la tend sur des perches"),
    "dresser": G("force", "ouvrage", 0.7, {"accord": 0.35}, {}, {"fort": 2.0, "nombre": 1.6}, "dur", "on dresse des pierres"),
    "charpente": G("ouvrage", "ouvrage", 0.6, {"piece": 0.35}, {"fin": 1.6}, {"fin": 2.2}, "bois", "on assemble une charpente"),
    "pilotis": G("ouvrage", "ouvrage", 0.8, {"piece": 0.3}, {}, {}, "bois", "on la dresse au-dessus de l'eau", "", "rive"),
    "briques": G("ouvrage", "ouvrage", 0.6, {"chaud": 0.35}, {"nombre": 1.2}, {"nombre": 1.8}, "argile", "on moule des briques"),
    "ajuster": G("ouvrage", "ouvrage", 0.7, {"piece": 0.35, "force": 0.2}, {"dur": 2.0, "fin": 2.0}, {"fin": 2.8}, "dur", "on ajuste les pierres"),
    "vouter": G("ouvrage", "ouvrage", 0.9, {"signe": 0.35}, {"fin": 2.8, "memoire": 2.6}, {}, "", "on ferme une voûte"),
    # --- le signe
    "reciter": G("parole", "signe", 0.4, {}, {}, {"memoire": 1.2}, "", "on la répète mot pour mot"),
    "marquer": G("adresse", "signe", 0.5, {"piece": 0.2}, {}, {"memoire": 1.6}, "", "on fait des marques"),
    "peindre": G("adresse", "signe", 0.6, {"ouvrage": 0.25}, {}, {"memoire": 1.2}, "ocre", "on peint"),
    "cordelettes": G("fil", "signe", 0.6, {}, {"fin": 1.2}, {"memoire": 1.8}, "", "ses nœuds comptent"),
    "feux": G("chaud", "signe", 0.6, {"ouvrage": 0.25}, {}, {}, "", "sa fumée parle de loin"),
    "guetter_ciel": G("ciel", "signe", 0.7, {"ouvrage": 0.4}, {"memoire": 1.0}, {"memoire": 2.0}, "", "on suit les astres"),
    "lire_eau": G("parole|signe", "signe", 0.8, {"nage": 0.4}, {"memoire": 0.8}, {"memoire": 2.2}, "", "on apprend les vents et les courants", "", "rive"),
    "enfiler": G("adresse", "signe", 0.7, {"fil": 0.3}, {}, {"memoire": 1.2}, "", "on enfile des coquillages", "", "rive"),
    "compter": G("signe", "signe", 0.6, {}, {"memoire": 1.0}, {"memoire": 2.6}, "", "on compte"),
    "sceller": G("vase", "signe", 0.8, {}, {"fin": 1.8, "memoire": 1.6}, {"memoire": 3.0}, "argile", "un sceau le ferme"),
    "ecrire": G("signe", "signe", 1.0, {"peau": 0.25, "toile": 0.25}, {"memoire": 2.4, "nombre": 2.0}, {"memoire": 4.2}, "", "on écrit"),
    "mesurer": G("signe", "signe", 0.7, {"metal": 0.2, "lumiere": 0.4}, {"memoire": 2.2, "fin": 2.0}, {"fin": 4.0}, "", "on mesure"),
    "imprimer": G("signe", "signe", 1.0, {"tour": 0.4, "metal": 0.3}, {"fin": 4.4, "memoire": 4.0, "dur": 3.0}, {"memoire": 6.0}, "", "une presse le répète", "tour"),
    # --- l'accord
    "jurer": G("parole", "accord", 0.5, {}, {}, {"nombre": 1.2}, "", "on jure"),
    "chanter": G("parole", "accord", 0.5, {}, {}, {"nombre": 1.6}, "", "on chante ensemble"),
    "festoyer": G("vivres", "accord", 0.5, {"vase": 0.3}, {}, {"nombre": 1.8}, "", "on mange ensemble"),
    "donner_betes": G("bete", "accord", 0.6, {}, {}, {"nombre": 1.8}, "", "on se donne des bêtes"),
    "rassembler": G("ouvrage", "accord", 0.6, {"signe": 0.3}, {}, {"nombre": 2.2}, "", "on s'y rassemble"),
    "garder_feu": G("chaud", "accord", 0.6, {"ouvrage": 0.3}, {}, {}, "", "on ne le laisse jamais mourir"),
    "ranger": G("accord", "accord", 0.7, {"signe": 0.15}, {"nombre": 1.0}, {"nombre": 2.6}, "", "chaque groupe a son chef"),
    "part_due": G("accord", "accord", 0.4, {"signe": 0.45, "vivres": 0.2}, {"nombre": 1.4}, {"nombre": 3.2}, "", "chacun doit sa part", "signe", "village"),
    "peser": G("metal", "accord", 0.6, {"signe": 0.4}, {"memoire": 2.0}, {"nombre": 3.0, "memoire": 2.8}, "", "on le pèse pour payer", "signe"),
    "tirer_sort": G("accord", "accord", 0.6, {}, {"nombre": 1.4}, {"nombre": 3.0}, "", "chacun commande à son tour"),
    "loi": G("accord", "accord", 0.5, {"signe": 0.4}, {"memoire": 3.4, "nombre": 2.4}, {"nombre": 4.4}, "", "la règle est la même pour tous", "signe"),
    # D'autres facons de vivre ensemble (2026-12-29) : sans elles, tous finissaient a 600 habitants avec « la loi et l'impot ».
    "adopter": G("parole|accord", "accord", 0.5, {"vivres": 0.2}, {}, {"nombre": 2.0}, "", "l'étranger devient un parent", pays="voisins"),
    "juger": G("parole|accord", "accord", 0.6, {"signe": 0.35}, {"memoire": 1.4}, {"nombre": 2.8, "memoire": 1.8}, "", "les anciens jugent les querelles", "signe"),
    "heriter": G("accord", "accord", 0.6, {"signe": 0.2}, {"nombre": 1.4}, {"nombre": 3.0}, "", "la charge passe de parent à enfant"),
    "sacrer": G("accord", "accord", 0.7, {"signe": 0.3, "ouvrage": 0.2}, {"nombre": 1.6}, {"nombre": 3.4}, "", "un chef parle au nom du ciel"),
    "confrerie": G("accord", "accord", 0.6, {"vivres": 0.2, "signe": 0.2}, {"nombre": 1.8}, {"nombre": 3.6}, "", "ceux du même métier s'entraident"),
    "solder": G("accord", "accord", 0.7, {"metal": 0.35, "vivres": 0.3}, {"nombre": 2.2}, {"nombre": 4.0}, "", "on nourrit ceux qui servent", pays="village"),
    "voter": G("accord", "accord", 0.7, {"signe": 0.35}, {"nombre": 2.0, "memoire": 2.0}, {"nombre": 4.0}, "", "tous décident ensemble"),
    # --- plus tard : les memes regles, plus loin
    "ambre": G("tour", "ambre", 1.2, {"metal": 0.4}, {"fin": 4.8, "dur": 4.0}, {"fin": 6.0}, "fusible", "le fil de cuivre s'éveille près de l'aimant", "metal"),
    "moteur": G("ambre", "tour", 1.0, {"metal": 0.3}, {"fin": 5.6}, {"fort": 8.0}, "fusible", "il fait tourner sans feu"),
    "fil_parlant": G("ambre", "signe", 1.8, {"metal": 0.3}, {"fin": 5.6, "memoire": 4.0}, {"memoire": 6.4, "nombre": 5.5}, "fusible", "il porte la parole au loin"),
    "verre": G("chaud", "lumiere", 0.8, {"vase": 0.2}, {"chaud": 4.0}, {"fin": 3.4}, "sable", "le sable fondu laisse passer la lumière"),
    "lentille": G("lumiere", "signe", 1.2, {"tour": 0.3, "piece": 0.2}, {"fin": 3.4}, {"fin": 5.6, "memoire": 3.6}, "sable", "elle montre le lointain et le minuscule"),
    "portance": G("tour", "vol", 1.6, {"toile": 0.3, "metal": 0.3}, {"fort": 7.0, "fin": 5.6}, {}, "", "l'air le porte"),
    "froid": G("tour", "vivres", 1.6, {"metal": 0.3}, {"fort": 7.0, "fin": 5.0}, {}, "", "une machine fait du froid"),
    "calculer": G("signe", "signe", 1.6, {"ambre": 0.5, "lumiere": 0.3}, {"fin": 6.0, "memoire": 6.0}, {"memoire": 8.2, "fin": 8.0}, "sable", "une machine calcule", "ambre"),
    "regler_seul": G("tour", "force", 1.6, {"signe": 0.6}, {"memoire": 8.0, "fort": 7.0}, {"fort": 9.0}, "", "la machine se règle seule", "signe"),
    "capter": G("ciel", "ambre", 2.2, {"lumiere": 0.4}, {"fin": 7.6}, {"fort": 9.0}, "sable", "on capte la lumière du ciel"),
}
del G
GESTES = {k: g._replace(prend=tuple(g.prend.split("|"))) for k, g in GESTES.items()}


class Usage(NamedTuple):
    """CE DONT LES GENS ONT BESOIN : ce qui peut le faire, et ce qui peut l'aider."""

    nom: str
    verbe: str
    prend: dict  # {sorte: ce que cela y vaut}
    places: dict


USAGES = {
    "chasser": Usage("La chasse et la cueillette", "chasser", {"elan": 1.0, "piece": 0.7, "fil": 0.8, "piege": 0.9}, {"bete": 0.3, "piege": 0.25, "fil": 0.2, "signe": 0.2, "vase": 0.15, "accord": 0.2}),
    "pecher": Usage("La pêche", "pêcher", {"fil": 1.0, "elan": 0.8, "piece": 0.8, "nage": 0.7, "piege": 1.0}, {"nage": 0.4, "piege": 0.3, "fil": 0.25, "piece": 0.2, "signe": 0.15}),
    "cultiver": Usage("Les champs", "cultiver", {"pousse": 1.0}, {"accord": 0.2, "charroi": 0.15, "metal": 0.15}),
    "elever": Usage("Les troupeaux", "élever", {"bete": 1.0}, {"accord": 0.15, "charroi": 0.2, "piece": 0.1}),
    "garder": Usage("Les réserves", "garder", {"vivres": 1.0, "vase": 0.8}, {"chaud": 0.35, "vase": 0.25, "signe": 0.25, "ouvrage": 0.2}),
    "vetir": Usage("Le vêtement et le foyer", "avoir chaud", {"peau": 0.8, "toile": 1.0, "fil": 0.6}, {"chaud": 0.45, "peau": 0.2, "metal": 0.15}),
    "batir": Usage("Les maisons", "bâtir", {"ouvrage": 1.0}, {"chaud": 0.3, "charroi": 0.2, "force": 0.2, "metal": 0.15, "lumiere": 0.2, "ambre": 0.35}),
    "porter": Usage("Les chemins", "porter", {"charroi": 1.0, "nage": 1.0, "vol": 1.5, "bete": 0.7}, {"vase": 0.2, "signe": 0.2, "ouvrage": 0.15}),
    "frapper": Usage("Les armes", "se battre", {"elan": 1.0, "piece": 1.0, "siege": 0.8}, {"siege": 0.2, "metal": 0.2, "peau": 0.15, "bete": 0.35, "charroi": 0.25, "nage": 0.2, "accord": 0.3, "signe": 0.15}),
    "proteger": Usage("Les défenses", "se protéger", {"ouvrage": 1.0, "peau": 0.8, "toile": 0.7, "metal": 0.9, "accord": 0.7}, {"peau": 0.2, "metal": 0.2, "elan": 0.25, "siege": 0.2, "signe": 0.2, "flot": 0.25, "accord": 0.25}),
    "echanger": Usage("L'échange", "échanger", {"accord": 1.0, "signe": 0.9}, {"charroi": 0.35, "nage": 0.35, "vase": 0.2, "metal": 0.25, "toile": 0.25, "signe": 0.3}),
    "retenir": Usage("Le savoir", "se souvenir", {"signe": 1.0}, {"ouvrage": 0.2, "accord": 0.25, "lumiere": 0.3, "ambre": 0.3}),
    "accorder": Usage("L'accord", "s'accorder", {"accord": 1.0}, {"signe": 0.3, "ouvrage": 0.25, "piece": 0.1}),
    "croire": Usage("Les croyances", "croire", {"accord": 1.0, "ouvrage": 1.0, "signe": 1.0}, {"ouvrage": 0.3, "metal": 0.3, "bete": 0.3, "chaud": 0.25, "toile": 0.2, "signe": 0.3, "ambre": 0.2}),
}

# CE QUE VALENT LES MATIERES : {propriete: valeur}, et ou on les trouve ("" : partout).
MATIERES = {
    "pierre": ({"dur": 0.8}, ""),
    "silex": ({"dur": 1.2}, "silex"),
    "obsidienne": ({"dur": 1.4}, "obsidienne"),
    "os": ({"corne": 0.8}, "gibier"),
    "bois": ({"bois": 1.0, "souple": 0.8, "resine": 0.8}, "bois"),
    "roseau": ({"bois": 0.5, "fibre": 1.0}, "eau"),
    "herbes": ({"fibre": 0.8, "graine": 0.7}, "herbe"),
    "grain sauvage": ({"graine": 0.8}, "terre"),
    "céréales": ({"graine": 1.3}, "cereales"),  # la ou la carte en montre (le sixieme joueur neuf : « des graines poussent ici », et aucune cereale sur la carte)
    "racines": ({"graine": 1.1}, "racines"),
    "peau": ({"peau": 1.0}, "gibier"),
    "argile": ({"argile": 1.0}, "argile"),
    "laine": ({"laine": 1.2, "poil": 1.2}, "chevres"),
    "cornes": ({"corne": 1.0}, "chevres"),
    "lin": ({"laine": 0.8, "fibre": 1.0}, "terre"),
    "bœufs": ({"trait": 1.0, "corne": 0.9}, "aurochs"),
    "chevaux": ({"trait": 1.0, "monture": 1.2}, "chevaux"),
    "rennes": ({"trait": 0.7, "corne": 0.8, "peau": 1.1}, "rennes"),
    "sel": ({"sel": 1.0}, "sel"),
    "ocre": ({"ocre": 1.0}, "ocre"),
    "cuivre": ({"malleable": 1.0, "fusible": 1.0}, "cuivre"),
    "étain": ({"alliage": 1.0}, "etain"),
    "fer": ({"fer": 1.0, "fusible": 0.5}, "fer"),
    "roche noire": ({"roche_noire": 1.0}, "roche_noire"),
    "sable": ({"sable": 1.0}, "sable"),
}

# CE QUI NE SE FAIT QU'APRES (l'un de ceux-la, plus tot dans la meme chaine) : on ne cuit que l'argile, on n'attelle qu'une bete gardee.
_GARDEES = ("apprivoiser", "parquer", "affourager", "choisir")
# LA MATIERE QUE DONNENT LES BETES QUE L'ON GARDE (l'un de ces gestes, tenu) : une chevre sauvage ne se tond pas. (2026-12-29 : 57 peuples
# sur 69 portaient un manteau de feutre a l'an 21, et le joueur neuf, a l'an 1 : « on foule la laine : quelle laine ? »)
TENUES = {"laine": _GARDEES}
APRES = {
    "cuire": ("modeler",), "monter_tour": ("modeler",), "cercler": ("evider",), "sceller": ("modeler", "panier", "outre"),
    "four": ("*feu",), "charbon": ("*feu",), "souffler": ("*feu",), "roche_noire": ("*feu",), "garder_feu": ("*feu",), "feux": ("*feu",), "brandon": ("*feu",), "fondre": ("four", "charbon", "souffler"), "verre": ("four", "souffler"),
    "mouler": ("fondre",), "allier": ("fondre",), "tremper": ("fondre",),
    "propulser": ("lancer",), "lamer": ("plier",), "allonger": ("plier",), "manivelle": ("plier",),
    "atteler": _GARDEES, "monter": _GARDEES, "bater": _GARDEES, "cailler": _GARDEES, "donner_betes": _GARDEES,
    "border": ("coque", "coracle"), "balancier": ("coque",), "hamecon": ("os_pointe", "aiguiser"), "trappe": ("fosse",), "nasse": ("panier",), "claies": ("pieux",), "vivier": ("nasse", "claies", "rigole", "barrer"), "pilotis": ("pieux", "charpente"), "gouverner": ("coque", "coracle"), "greer": ("coque", "coracle", "radeau"),
    "briques": ("terre_crue",), "charpente": ("pieux", "tente", "terre_crue", "briques"), "ajuster": ("dresser", "fosse"), "vouter": ("ajuster", "briques"),
    "ecrire": ("marquer", "compter", "sceller", "cordelettes", "peindre"), "imprimer": ("ecrire",), "calculer": ("ecrire", "mesurer"), "nouer": ("tresser",), "teindre": ("tisser", "fouler", "coudre"),
    "denteler": ("tailler", "polir"), "rail": ("rouler",), "bouillir": ("secher", "engranger", "cailler", "enfouir"), "moudre": ("engranger", "enfouir", "secher"),
}
# CE QUI NE VIENT JAMAIS APRES (la fumee ne parle pas mieux au sortir d'un four), et CE QUI NE SERT PAS A CELA.
_FOYER = ("four", "charbon", "souffler", "roche_noire")
JAMAIS = {"hamecon": ("emmancher",), "collet": ("nouer",), "appater": ("claies",), "moudre": ("vivier",), "bouillir": ("vivier",), "saler": ("vivier",), "feux": _FOYER, "garder_feu": _FOYER, "brandon": _FOYER,
          # on commande a son tour, ou de parent a enfant ; tous decident, ou un seul parle pour le ciel
          "heriter": ("tirer_sort", "voter"), "tirer_sort": ("heriter", "sacrer"), "voter": ("heriter", "sacrer"), "sacrer": ("voter", "tirer_sort")}
# Une cle (hote, sorte) : dans cette place seulement.
PAS_POUR = {"pecher": {"collet", "trappe", "brandon", "contrepoids", "fronder", "lamer", "allonger", "manivelle"}, "croire": {"fosse", "pieux", "feux", "lire_eau"}, "chasser": {"hamecon", "nasse", "claies", "brandon", "sacrer", "solder"}, "vetir": {"corvee", "nouer"}, "retenir": {"fosse", "pieux", "tente", "feux"}, "porter": {"fosse"},
            "echanger": {"feux", "lire_eau"}, "garder": {"souffler", "roche_noire"},  # la fumee ne tient pas les comptes ; le soufflet ne va qu'aux feux de metier ; la colle
            # d'un arc a corne ne tient pas dans l'eau (il etait la facon principale de pecher : le joueur neuf, 2026-12-29) ; un filet n'habille pas
            "contrepoids": {"vouter", "briques", "fosse", "terre_crue", "ajuster", "dresser"}, "mesurer": {"fosse"}, "labourer": {"treuil"}, "fosse": {"loi"}}
# CE QUI NE SERT A CELA QU'AVEC CECI : a la guerre, une bete porte, tire ou se monte ; sur les chemins, seule une bete apprivoisee porte (« Pour
# transporter, on suit les troupeaux, puis on les garde en enclos » : le huitieme joueur neuf).
SEULEMENT = {("frapper", "bete"): {"monter", "atteler", "bater"}, ("porter", "bete"): {"apprivoiser", "monter", "atteler", "bater"}}
# CE QUI NE REMPLIT PAS CETTE PLACE, s'il est le DERNIER geste (ce que l'on tient a la fin) : on ne gere pas un grenier en lisant le ciel.
# Une regle par famille (2026-12-29 : le joueur neuf lisait « Paniers pour fondre le metal », « Enclos a charpentes », « Moulin a eau sous le chariot »).
PAS_AU_BOUT: dict = {}


def _non(sorte: str, hotes: str, gestes: str, partout: bool = False) -> None:
    """Ces gestes ne remplissent pas cette place de ces hotes. partout : ni au bout, ni avant (une pointe d'os reste d'os sous son manche)."""
    for h in hotes.split("|"):
        PAS_AU_BOUT.setdefault((h, sorte), set()).update(gestes.split("|"))
        if partout:
            PAS_POUR.setdefault((h, sorte), set()).update(gestes.split("|"))


# Le vase : ce qui est tresse, cousu, en bois ou enduit de resine brule ; un panier ne tient ni la teinture, ni l'ecorce a tanner, ni l'eau.
_non("vase", "fondre|mouler|verre|bouillir", "panier|outre|evider|enduire|cercler", True)
_non("vase", "mouler", "monter_tour")
_non("vase", "tanner|teindre", "panier|outre", True)
_non("vase", "monter_eau", "panier")
_non("vase", "festoyer", "enduire")
_non("vase", "chasser", "evider|cercler", True)
# Le lien : un filet attrape, porte ou etale ; il ne coud pas et n'attache rien.
_non("fil", "emmancher|coudre|outre|atteler|treuil|brandon|plier|radeau|coracle", "nouer")
# Ce qui vient de l'eau ne sert que la ou cela a un sens : les coquillages comptent et se donnent, la lecture des courants mene la barque.
def _seulement(sorte: str, geste: str, hotes: str) -> None:
    for h, x in [*GESTES.items(), *USAGES.items()]:
        if sorte in x.places and h not in hotes.split("|"):
            _non(sorte, h, geste)


_seulement("signe", "enfiler", "echanger|croire|accorder|peser|juger|heriter")
_seulement("signe", "lire_eau", "pecher|porter|gouverner")
_seulement("ouvrage", "pilotis", "garder|secher|porter|croire|accorder|rassembler|pale|retenir")
_seulement("vivres", "vivier", "appater|part_due|solder")
_non("fil", "hamecon|nasse|balancier|enfiler", "nouer")
_non("vivres", "appater", "froid|engranger|bouillir|moudre")
# La lame : une pointe d'os racle, creuse la terre et marque ; elle ne coupe rien. Une lame a dents scie et moissonne ; elle ne creuse pas.
_non("piece", "evider|charbon|tourner|coque|border|bruler_champ|pieux|charpente|ajuster|lentille|elever", "os_pointe", True)
_non("piece", "ecorcher|evider|tourner|coque|rigole|labourer|fosse|enfouir|ajuster|marquer|lentille", "denteler")
_non("piece", "coudre", "tailler|emmancher|polir|denteler")  # on coud a l'aiguille, d'os ou de metal
_non("piece", "accorder", "tailler|os_pointe|emmancher|denteler|aiguiser")  # une belle lame polie s'offre ; un outil, non
# L'ouvrage : un fosse, une tente, des pieux seulement la ou cela a un sens.
_non("ouvrage", "tisser|secher|pale|peindre|guetter_ciel|garder_feu|sacrer|accorder|barrer|feux", "fosse")
_non("ouvrage", "tisser|four|secher|garder_feu|accorder", "pieux")
_non("ouvrage", "four|pale|contrepoids|aplanir|barrer|parquer|feux|guetter_ciel", "tente")
_non("ouvrage", "four", "charpente")
_non("ouvrage", "aplanir", "terre_crue")
# La trace. Le ciel : ce qui suit les saisons, le cap ou le sacre. La fumee : se prevenir de loin (inventer._sert : rien ne vient apres elle).
_COMPTES, _REGLES = "engranger|garder|part_due|peser", "loi|juger|heriter|voter|accorder"
_non("signe", f"{_COMPTES}|{_REGLES}|corvee|choisir|vouter|ranger|confrerie|regler_seul|frapper|proteger|echanger", "guetter_ciel")
_non("signe", f"{_COMPTES}|{_REGLES}|corvee|choisir|vouter|ranger|confrerie|regler_seul|sacrer|bon_jour|pecher", "feux")
_non("signe", f"{_COMPTES}|juger|voter|accorder|corvee|ranger|regler_seul|proteger", "peindre")
_non("signe", "loi|sacrer|confrerie|regler_seul|chasser|pecher", "cordelettes")
_non("signe", "chasser|pecher|gouverner|bon_jour|choisir|vouter|rassembler|regler_seul|corvee|proteger", "sceller")
_non("signe", "chasser|pecher|rassembler|frapper|proteger|accorder|juger|heriter|sacrer|confrerie|voter|ranger|choisir", "mesurer")
_non("signe", f"{_COMPTES}|chasser|pecher|gouverner|bon_jour|choisir|vouter|loi|juger|heriter|sacrer|croire|corvee", "fil_parlant")
_non("signe", "garder|part_due|pecher|choisir|vouter|rassembler|ranger|loi|juger|heriter|sacrer|confrerie|voter|accorder|corvee", "lentille")
_non("signe", "rassembler|ranger|loi|juger|heriter|sacrer|accorder|chasser|pecher", "calculer")
_non("signe", "sacrer", "compter")
_non("signe", "regler_seul", "reciter|marquer")
# L'accord : on fait le feu la ou l'on se reunit ; un chef sacre n'a rien a faire a la rame.
_non("accord", "ramer|aplanir|barrer|fosse|dresser|cultiver|frapper", "garder_feu")
_non("accord", "ramer|aplanir|barrer|fosse|elever", "sacrer")
_non("accord", "ramer|elever|proteger", "festoyer")
_non("accord", "ramer", "rassembler|juger")
_non("accord", "fosse", "heriter|confrerie")
_non("accord", "chasser", "donner_betes|peser")  # on ne paie pas en betes celui qui en rapporte
# La force et ce qui tourne : ni bœufs ni treuil pour battre, pas de moulin sous un chariot.
_non("force", "marteler|tremper|fouler", "atteler")
_non("force", "marteler|tremper|fouler|souffler|moudre", "treuil")
_non("tour", "rouler", "pale|aile|engrener")
# La chaleur : le soufflet et la roche noire sont des feux de metier ; le soleil seche, il ne chauffe pas.
_non("chaud", "garder|vetir|batir|croire", "souffler")
_non("chaud", "garder|croire", "roche_noire")
_non("chaud", "cuire|vetir|batir", "*soleil")
# La bete : on chasse avec des chiens ou a cheval, pas avec un enclos ; une bete sauvage ne fume pas le champ.
_non("bete", "chasser", "parquer|affourager")
_non("bete", "fouler|fumer_terre", "suivre")
_non("bete", "fumer_terre", "monter")
# Le reste.
_non("metal", "rail", "marteler|fondre|mouler")  # trop mou
_non("vivres", "part_due|adopter|confrerie|solder", "froid")  # une machine ne se partage pas en portions
_non("vivres", "part_due", "bouillir")
_non("toile", "greer|aile|portance", "fouler|teindre")  # le feutre ne prend pas le vent, la teinture n'y fait rien
_non("toile", "ecrire", "coudre|fouler|teindre")
_non("flot", "pale|proteger", "monter_eau")  # le seau ne pousse pas une roue, ne remplit pas une douve
_non("pousse", "affourager", "bruler_champ|trier|bon_jour|semer|planter")  # on ne fane pas une cendre
# LE FEU TOUT NU N'Y EST PAS UNE INVENTION : le jeu commence avec lui (« Feu au foyer », ne l'an 7 : le joueur neuf, 2026-12-29).
FOYERS = {"vetir", "batir"}
assert not {h for h, _q in PAS_AU_BOUT} - set(GESTES) - set(USAGES) and not set().union(*PAS_AU_BOUT.values()) - set(GESTES) - set(SOURCES)
assert not (set(APRES) | set(JAMAIS) | set().union(*PAS_POUR.values(), *SEULEMENT.values())) - set(GESTES)
assert not {x if isinstance(x, str) else x[0] for x in PAS_POUR} - set(GESTES) - set(USAGES)

# L'UN CONTRE L'AUTRE : ce que vaut une arme contre la defense d'en face, et une defense contre son arme ({chez eux: {chez nous: fois}}).
# Rien n'est bon en soi : on s'arme contre quelqu'un, et il s'adapte.
CONTRE = {
    "frapper": {"ouvrage": {"siege": 1.7, "elan": 1.0, "piece": 0.7}, "peau": {"piece": 1.2, "elan": 0.9}, "toile": {"piece": 1.2, "elan": 0.9}, "metal": {"piece": 1.25, "elan": 0.75, "siege": 1.1}, "accord": {"elan": 1.3, "piece": 0.9}},
    "proteger": {"elan": {"ouvrage": 1.15, "metal": 1.3, "accord": 0.7}, "piece": {"peau": 1.25, "metal": 1.2, "accord": 1.25}, "siege": {"ouvrage": 0.6, "accord": 1.3, "metal": 0.9}},
}

# LE GENRE DE VIE : ce qu'un geste vaut de plus ou de moins selon la vie que l'on mene (un pot casse quand on demenage ; une digue ne sert
# qu'a qui reste). Cinq penchants, de -1 a 1 (inventer.vie_de) : bouger, se battre, echanger, prier et apprendre, vivre en foule ; et VIVRE DE L'EAU (de 0 a 1 : qui n'en vit pas n'est pas « contre »).
VIES = {"mobile": "la vie en marche", "guerre": "la guerre", "echange": "l'échange", "sacre": "le sacré", "foule": "la foule", "eau": "l'eau"}
PENCHANTS = {
    "os_pointe": {"mobile": 0.2, "eau": 0.3}, "emmancher": {"guerre": 0.6}, "polir": {"mobile": -0.4}, "denteler": {"mobile": -0.4}, "aiguiser": {"guerre": 0.3},
    "marteler": {"echange": 0.3, "sacre": 0.2}, "fondre": {"mobile": -0.4, "guerre": 0.2}, "mouler": {"echange": 0.3}, "allier": {"echange": 0.4, "guerre": 0.3}, "tremper": {"guerre": 0.5},
    "ecorcher": {"mobile": 0.3}, "tanner": {"mobile": 0.3, "guerre": 0.2}, "coudre": {"mobile": 0.3}, "filer": {"mobile": -0.2, "echange": 0.2}, "fouler": {"mobile": 0.8, "eau": -0.3},
    "tisser": {"mobile": -0.4, "echange": 0.3}, "teindre": {"echange": 0.5, "sacre": 0.4},
    "panier": {"mobile": 0.3}, "outre": {"mobile": 0.7}, "modeler": {"mobile": -0.7}, "cuire": {"mobile": -0.6}, "monter_tour": {"mobile": -0.5, "foule": 0.4, "echange": 0.3}, "cercler": {"echange": 0.5},
    "four": {"mobile": -0.5}, "roche_noire": {"foule": 0.5},
    "secher": {"mobile": 0.4, "eau": 0.2}, "saler": {"echange": 0.4, "eau": 0.5}, "enfouir": {"mobile": -0.3}, "cailler": {"mobile": 0.6, "eau": -0.4}, "moudre": {"mobile": -0.5}, "engranger": {"mobile": -0.7, "foule": 0.4},
    "atteler": {"mobile": -0.2, "eau": -0.5}, "corvee": {"foule": 0.6, "sacre": 0.4, "mobile": -0.3}, "treuil": {"foule": 0.2, "echange": 0.2},
    "pale": {"mobile": -0.5}, "aile": {"mobile": -0.3}, "engrener": {"mobile": -0.3}, "vapeur": {"foule": 0.5},
    "fronder": {"mobile": 0.3}, "brandon": {"guerre": 0.5}, "propulser": {"mobile": 0.3, "eau": 0.2}, "lamer": {"mobile": 0.7}, "allonger": {"mobile": -0.5, "guerre": 0.2},
    "contrepoids": {"guerre": 0.6, "mobile": -0.6}, "manivelle": {"mobile": -0.4, "foule": 0.4},
    "coracle": {"mobile": 0.4, "eau": 0.5}, "ramer": {"guerre": 0.5, "eau": 0.5}, "border": {"echange": 0.4, "guerre": 0.3, "eau": 0.5}, "greer": {"echange": 0.7, "eau": 0.7}, "gouverner": {"echange": 0.5, "eau": 0.5},
    "trainer": {"mobile": 0.3, "eau": -0.3}, "bater": {"echange": 0.4, "mobile": 0.4, "eau": -0.4}, "rouler": {"echange": 0.4, "eau": -0.4}, "aplanir": {"mobile": -0.5, "foule": 0.4, "guerre": 0.2}, "rail": {"foule": 0.6, "echange": 0.5},
    "rigole": {"mobile": -0.6}, "barrer": {"mobile": -0.7, "foule": 0.6}, "monter_eau": {"mobile": -0.5},
    "bruler_champ": {"mobile": 0.4}, "labourer": {"mobile": -0.5, "eau": -0.4}, "arroser": {"mobile": -0.5, "foule": 0.3}, "trier": {"mobile": -0.4}, "bon_jour": {"sacre": 0.6}, "planter": {"mobile": -0.7, "echange": 0.3},
    "suivre": {"mobile": 0.5, "eau": -0.4}, "parquer": {"mobile": -0.6, "eau": -0.4}, "affourager": {"mobile": -0.6, "eau": -0.4}, "choisir": {"mobile": 0.3, "eau": -0.3}, "monter": {"mobile": 0.5, "guerre": 0.5, "eau": -0.6},
    "pieux": {"guerre": 0.4}, "fosse": {"guerre": 0.4, "mobile": -0.2, "eau": -0.2}, "terre_crue": {"mobile": -0.6}, "tente": {"mobile": 0.9}, "dresser": {"sacre": 0.7}, "charpente": {"mobile": -0.4},
    "briques": {"mobile": -0.6, "foule": 0.5}, "ajuster": {"guerre": 0.3, "sacre": 0.4, "mobile": -0.5}, "vouter": {"sacre": 0.5, "foule": 0.4, "mobile": -0.6},
    "reciter": {"mobile": 0.4}, "peindre": {"sacre": 0.5}, "cordelettes": {"echange": 0.4, "eau": 0.2}, "feux": {"guerre": 0.5}, "guetter_ciel": {"sacre": 0.6, "mobile": 0.2, "eau": 0.3}, "compter": {"echange": 0.5},
    "sceller": {"echange": 0.6}, "ecrire": {"sacre": 0.4, "echange": 0.2, "foule": 0.3}, "mesurer": {"mobile": -0.4, "sacre": 0.2}, "imprimer": {"foule": 0.5},
    "jurer": {"guerre": 0.2}, "chanter": {"sacre": 0.4}, "donner_betes": {"mobile": 0.7, "eau": -0.5}, "rassembler": {"sacre": 0.5, "mobile": -0.3}, "garder_feu": {"sacre": 0.6}, "ranger": {"guerre": 0.8, "echange": -0.2},
    "part_due": {"foule": 0.5, "mobile": -0.4}, "peser": {"echange": 0.7}, "tirer_sort": {"echange": 0.3, "guerre": -0.3, "foule": -0.4}, "loi": {"foule": 0.6, "echange": 0.4, "guerre": -0.5, "sacre": -0.3, "mobile": -0.5},
    "adopter": {"mobile": 0.6, "foule": -0.4}, "juger": {"echange": 0.2, "mobile": 0.2, "guerre": -0.8}, "heriter": {"guerre": 0.7, "mobile": 0.2, "echange": -0.5}, "sacrer": {"sacre": 0.9, "echange": -0.3},
    "confrerie": {"echange": 0.4, "foule": 0.5, "mobile": -0.5}, "solder": {"guerre": 0.6, "foule": 0.5, "mobile": -0.4}, "voter": {"echange": 0.6, "guerre": -0.3, "foule": -0.3, "sacre": -0.2},
    # vivre de l'eau
    "radeau": {"eau": 0.4}, "coque": {"eau": 0.8}, "balancier": {"eau": 1.0}, "nouer": {"eau": 0.4}, "hamecon": {"eau": 0.8}, "nasse": {"mobile": -0.2, "eau": 0.8}, "claies": {"mobile": -0.5, "eau": 0.8}, "vivier": {"mobile": -0.4, "eau": 1.0}, "pilotis": {"mobile": -0.3, "eau": 1.0}, "lire_eau": {"eau": 0.9}, "enfiler": {"echange": 0.4, "eau": 0.8}, "appater": {"eau": 0.3}, "apprivoiser": {"eau": -0.4}, "trappe": {"mobile": -0.4, "eau": -0.3},
}
assert not set(PENCHANTS) - set(GESTES)
