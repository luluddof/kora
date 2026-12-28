"""La nature et les sociétés, en données. Aucune date, aucune liste de prérequis entre inventions.

Un EFFET dit seulement : ce qu'il prend, ce qu'il rend, jusqu'où, à quel prix, avec combien de métiers.
Ce qu'il prend est écrit (port, niveau, quantité). Un port est ce qui passe d'un bloc à l'autre : une puissance
(« chaleur » au moins 3), une qualité de matière (« coupe » au moins 2), une matière, un service.
Qui le fournit n'est JAMAIS écrit : le moteur cherche le fournisseur le moins cher.
"""

# ---------------------------------------------------------------- les sept puissances, et ce que vaut un échelon
AXES = {
    "chaleur":  dict(nom="Chaleur", art="la chaleur", max=12),
    "force":    dict(nom="Force", art="la force", max=9),
    "finesse":  dict(nom="Finesse", art="la finesse du geste", max=9),
    "vitesse":  dict(nom="Vitesse", art="la vitesse", max=8.3),
    "purete":   dict(nom="Pureté", art="la pureté", max=10),
    "signes":   dict(nom="Signes gardés", art="les signes gardés", max=12),
    "ensemble": dict(nom="Ensemble", art="le nombre de gens qui s'entendent", max=10),
}
# Chaque pas vaut dix fois le précédent, SAUF pour la chaleur : du pot de terre au fer qui coule il n'y a pas un facteur 2.
# Ses échelons sont donc posés à la main sur ce que le feu sait faire (écrit dans RESULTATS : c'est un écart avec l'idée).
DEGRES = [20, 600, 900, 1100, 1300, 1550, 2000, 3500, 10_000, 1e6, 1e7, 1e8, 1e9]

CHOSES = ["matière", "mouvement", "chaleur", "lumière", "courant", "vivant", "signes", "gens"]
VERBES = ["prendre", "séparer", "changer", "assembler", "garder", "porter", "mesurer", "copier", "commander"]

# ---------------------------------------------------------------- les matières : 18 trouvées, 24 faites
# qualités : coupe, tient (solide), feu (résiste), conduit, clair, souple, leger, etanche, aimant, brule, commute, isole
M = {}


def mat(id, nom, prix=0.0, prof=0.0, **q):
    M[id] = dict(id=id, nom=nom, prix=prix, prof=prof, q=q)


# trouvées : prix pour un pays très riche, profondeur où elles attendent
mat("bois", "le bois", .10, tient=1.0, brule=1.0, leger=2.0, isole=1.0)
mat("herbe", "les fibres d'herbe", .10, souple=1.0, brule=.8)
mat("peau", "les peaux", .20, souple=1.2, etanche=1.0, leger=1.5, support=1.0)
mat("silex", "la pierre qui coupe", .12, coupe=1.2)
mat("pierre", "la pierre dure", .15, coupe=.8, tient=1.3, feu=2.4)
mat("argile", "l'argile", .06, support=1.0)
mat("sable", "le sable", .06)
mat("sel", "le sel", .15)
mat("calcaire", "la pierre blanche", .12, tient=1.1)
mat("gomme", "la gomme des arbres", .30, souple=1.6, etanche=2.0, isole=2.0)
mat("minerai_cuivre", "la pierre verte", .30, .2)
mat("minerai_etain", "la pierre d'étain", .45, .3)
mat("minerai_fer", "la pierre rouge", .22, .3)
mat("charbon_terre", "le charbon de terre", .16, .5, brule=3.2)
mat("huile_terre", "l'huile de terre", .20, 1.0, brule=3.6)
mat("terre_grise", "la terre à métal léger", .25, .6)
mat("terres_rares", "les terres rares", .60, 1.3)
mat("pierre_aimant", "la pierre d'aimant", .40, .3, aimant=1.0)
# faites
mat("charbon_bois", "le charbon de bois", brule=2.5)
mat("terre_cuite", "la terre cuite", etanche=2.0, feu=2.8, isole=1.5)
mat("brique", "la brique", tient=1.4, feu=4.3)
mat("mortier", "le mortier", colle=1.0)
mat("cuivre", "le cuivre", coule=1.0, coupe=1.9, tient=2.0, conduit=4.0, souple=2.0, feu=2.9)
mat("bronze", "le bronze", coule=1.2, coupe=2.6, tient=2.6, feu=2.8)
mat("fer", "le fer", coupe=3.0, tient=3.0, conduit=2.0, souple=2.0, feu=4.4)
mat("acier", "l'acier", coupe=4.2, tient=4.0, souple=2.2, feu=4.6)
mat("fonte", "la fonte", coule=1.4, tient=2.9, feu=4.5)
mat("acier_coule", "l'acier coulé", coupe=4.0, tient=4.1, feu=4.6)
mat("verre", "le verre", etanche=3.0, clair=1.5, feu=2.8, isole=3.0)
mat("verre_clair", "le verre clair", etanche=3.0, clair=3.0, feu=2.8, isole=3.0)
mat("tissu", "le tissu", souple=1.5, leger=2.2)
mat("papier", "le papier", papier=1.0, support=1.0)
mat("fil_metal", "le fil de métal", fil=1.0)
mat("metal_leger", "le métal léger", tient=3.4, leger=4.0, conduit=3.0)
mat("matiere_huile", "la matière d'huile", souple=3.0, etanche=4.0, isole=4.0, leger=2.5)
mat("pierre_signes", "la pierre à signes", commute=3.0)
mat("aimant_fort", "l'aimant fort", aimant=3.0)
mat("fil_verre", "le fil de verre", clair=5.0)

# ce qui ne s'use pas quand on s'en sert, ou qui repousse
SOURCES = {"riviere": "une rivière", "mer": "la mer", "vent": "le vent", "soleil": "un grand soleil", "betes": "des bêtes à élever",
           "grain": "une herbe à grain", "gibier": "du gibier", "cueillette": "des fruits et des racines", "poisson": "du poisson",
           "lourdes": "des pierres lourdes"}
TROUVEES = [m for m in M if M[m]["prix"] > 0]

# ---------------------------------------------------------------- les besoins : les mêmes au premier feu et entre les étoiles
# (poids dans la journée, ce qu'on veut au départ, ce que l'ensemble ajoute, ce que les autres besoins mieux servis ajoutent)
BESOINS = {
    "S:nourrir":  dict(nom="se nourrir", poids=3.0, veut=.10, ens=.05, autres=.3),
    "S:garder":   dict(nom="garder les vivres", poids=1.0, veut=.15, ens=.18, autres=.5),
    "S:chaud":    dict(nom="se chauffer et cuire", poids=1.2, veut=.05, ens=.10, autres=.6),
    "S:abri":     dict(nom="s'abriter", poids=1.0, veut=.10, ens=.15, autres=.6),
    "S:vetir":    dict(nom="se vêtir", poids=1.0, veut=.10, ens=.10, autres=.7),
    "S:outil":    dict(nom="façonner", poids=1.4, veut=.20, ens=.15, autres=.7),
    "S:travail":  dict(nom="moudre, pomper, scier", poids=1.2, veut=.05, ens=.20, autres=.8),
    "S:charge":   dict(nom="porter les charges", poids=1.0, veut=.05, ens=.30, autres=.7),
    "vitesse":    dict(nom="aller loin", poids=.6, veut=.05, ens=.18, autres=.6),
    "S:dire":     dict(nom="se parler de loin", poids=.6, veut=.00, ens=.40, autres=.6),
    "signes":     dict(nom="retenir", poids=.7, veut=.05, ens=.45, autres=.7),
    "S:compter":  dict(nom="compter", poids=.5, veut=.00, ens=.35, autres=.7),
    "S:mesurer":  dict(nom="mesurer le temps et les choses", poids=.5, veut=.05, ens=.25, autres=.7),
    "ensemble":   dict(nom="s'entendre à plusieurs", poids=.9, veut=.10, ens=1.0, autres=.0),
    "S:voir":     dict(nom="y voir la nuit", poids=.4, veut=.05, ens=.10, autres=.6),
}
# ce que pèse la qualité face au prix quand on choisit (en puissances de dix) ; la nourriture suit une autre règle (la terre)
QUALITE = {"vitesse": .9, "S:dire": .9, "signes": 1.0, "ensemble": 1.5, "S:compter": .9, "S:mesurer": .9}

# ---------------------------------------------------------------- les effets
EFFETS = {}


def E(id, nom, phrase, case, prend, rend, prix=.1, metiers=1, depart=False, **k):
    """nom avec son article ; case « verbe chose » ; rend = [(port, au début, à la limite)] ou une matière."""
    v, c = case.split()
    if isinstance(rend, str):
        rend = [(rend, 0, 0)]
    assert id not in EFFETS, id
    EFFETS[id] = dict(id=id, nom=nom, phrase=phrase, verbe=v, chose=c, prend=prend, rend=rend, prix=prix, metiers=metiers,
                      depart=depart, dif=k.pop("dif", 1.0), rendement=k.pop("rendement", None), use=k.pop("use", {}),
                      options=k.pop("options", []), profond=False, **k)


def D(*a, **k):
    k.setdefault("metiers", 0)
    E(*a, depart=True, **k)


# ===== les blocs de départ (ce que sait une bande autour de son feu) =====
D("bras", "les bras", "Une personne pousse, tire et porte.", "prendre mouvement", [], [("force", 0, 0)], 1.0)
D("levier", "le levier", "Un long bâton soulève plus que la main.", "changer mouvement", [("bois", 0, .1), ("force", 0, 1.1)], [("force", .3, .3)], .05)
D("main", "la main", "La main sait faire à un centimètre près.", "assembler matière", [], [("finesse", 0, .2)], .3)
D("percer", "le bâton qui perce", "Une pointe qui tourne fait un trou net.", "changer matière", [("coupe", .7, .1)], [("finesse", .4, .6)], .35)
D("trier", "le tri à la main", "On garde le bon, on jette le reste.", "séparer matière", [], [("purete", .4, .6)], .4)
D("creuser_main", "le bâton à fouir", "Un bâton dur ouvre la terre.", "prendre matière", [("bois", 0, .1)], [("creuse", .5, .5)], .25)
D("feu", "le feu gardé", "Un feu que l'on nourrit ne meurt pas.", "garder chaleur", [("brule", .8, 1.0)], [("chaleur", 1, 1)], .06, rendement=("combustible", "chaleur", .3))
D("corde", "la corde tressée", "Des fibres tordues ensemble tiennent mieux qu'une seule.", "assembler matière", [("herbe", 0, .5)], [("lien", 1, 1)], .15)
D("cueillir", "la cueillette", "La terre donne sans qu'on lui demande.", "prendre vivant", [("cueillette", 0, .1)], [("S:nourrir", -1.0, -.8)], .80)
D("chasser", "la chasse", "Le gibier passe toujours au même gué.", "prendre vivant", [("gibier", 0, .1)], [("S:nourrir", -1.2, -1.0)], .76)
D("pecher", "la pêche", "L'eau donne toute l'année.", "prendre vivant", [("poisson", 0, .1)], [("S:nourrir", -.4, .0)], .66, options=[("flotte", .15)], sur="poisson")
D("secher", "la viande séchée", "Sans eau, la viande ne pourrit pas.", "garder vivant", [("chaleur", 1, .2)], [("S:garder", 0, .2)], .5)
D("braise", "la braise", "On cuit et on se chauffe au feu du camp.", "changer vivant", [("chaleur", 1, .6)], [("S:chaud", 0, 0)], .1)
D("hutte", "la hutte", "Des branches et des peaux coupent le vent.", "assembler matière", [("bois", 0, 1.0), ("lien", 1, .5)], [("S:abri", 0, 0)], .4)
D("hutte_peau", "la tente de peaux", "Des peaux tendues coupent le vent.", "assembler matière", [("peau", 0, 1.2), ("lien", 1, .5)], [("S:abri", 0, 0)], .4)
D("hutte_pierre", "l'abri de pierres", "Des pierres posées coupent le vent.", "assembler matière", [("pierre", 0, 2.0)], [("S:abri", 0, 0)], .7)
D("peaux", "les peaux cousues", "Une peau garde la chaleur de celui qui la porte.", "assembler vivant", [("peau", 0, .8)], [("S:vetir", 0, 0)], .5)
D("pagne", "les fibres nouées", "Des fibres nouées couvrent un peu.", "assembler matière", [("herbe", 0, 1.2)], [("S:vetir", 0, 0)], .6)
D("eclat", "l'éclat emmanché", "Une pierre cassée coupe.", "changer matière", [("coupe", .7, .6), ("finesse", 0, .5)], [("S:outil", 0, 0)], .3)
D("broyer", "la pierre à broyer", "Deux pierres écrasent le grain.", "changer matière", [("force", 0, .8), ("pierre", 0, .1)], [("S:travail", 0, 0)], .15)
D("dos", "la charge à dos", "Un dos porte vingt kilos par jour.", "porter matière", [("force", 0, .8)], [("S:charge", 0, 0)], .1)
D("marcher", "la marche", "Un marcheur fait trente kilomètres par jour.", "porter gens", [("force", 0, .8)], [("vitesse", 0, 0)], .1)
D("messager", "le messager à pied", "Quelqu'un court et répète.", "porter signes", [("force", 0, .8)], [("S:dire", 0, 0)], .1)
D("anciens", "la mémoire des anciens", "Les vieux savent, tant qu'ils vivent.", "garder signes", [], [("signes", 0, .3)], .8)
D("traits", "les traits gravés", "Un trait sur l'os compte un jour.", "garder signes", [("coupe", .7, .1), ("finesse", 0, .2)], [("marque", .4, .4)], .3)
D("doigts", "les doigts", "On compte ce que l'on peut montrer.", "mesurer signes", [], [("S:compter", 0, 0)], .8)
D("ciel", "le ciel de nuit", "La lune revient toutes les vingt-neuf nuits.", "mesurer lumière", [], [("S:mesurer", 0, .3)], .8)
D("ancien", "l'ancien que l'on écoute", "Trente personnes s'entendent autour d'un feu.", "commander gens", [], [("ensemble", 0, .4)], .8)
D("eleve", "l'élève", "On apprend en regardant faire.", "copier signes", [], [("copie", 0, 0)], .8)
D("torche", "la torche", "Une branche qui brûle éclaire un moment.", "porter lumière", [("brule", .8, .5), ("chaleur", 1, .1)], [("S:voir", 0, 0)], .3)

D("houe", "la houe", "On ouvre la terre à la main.", "changer matière", [("force", 0, .9), ("bois", 0, .1)], [("terre_ouverte", 0, 0)], .05)

# ===== la chaleur =====
E("four", "le four de terre", "Une boîte de terre garde la chaleur.", "garder chaleur", [("chaleur", 1, .2), ("argile", 0, .4), ("brule", .8, 1.2)], [("chaleur", 1.6, 2.7)], .12, rendement=("combustible", "chaleur", .4))
E("charbonniere", "la charbonnière", "Du bois qui brûle presque sans air devient un combustible plus fort.", "changer matière", [("chaleur", 1, .2), ("bois", 0, 1.6)], "charbon_bois", .08, rendement=("combustible", "combustible", .55))
E("souffle", "le four soufflé", "L'air que l'on pousse rend le feu plus fort.", "porter chaleur", [("chaleur", 2, .2), ("etanche", 1, .1), ("brule", 2.2, 1.0), ("force", 0, .3), ("argile", 0, .3)], [("chaleur", 2.9, 4.3)], .2, rendement=("combustible", "chaleur", .5))
E("haut_four", "le haut four", "Une haute tour et un souffle sans repos : le feu ne faiblit jamais.", "garder chaleur", [("chaleur", 4, .1), ("feu", 4, .4), ("force", 1.2, .6), ("brule", 2.2, 1.2)], [("chaleur", 4.7, 5.8)], .15, 2, rendement=("combustible", "chaleur", .6))
E("miroir", "le miroir qui brûle", "Un miroir creux rassemble la lumière du soleil en un point.", "assembler lumière", [("clair", 1.4, .5), ("finesse", 1.8, .3), ("soleil", 0, .3)], [("chaleur", 2.8, 6.2)], 2.2, 2, rendement=("lumière", "chaleur", .6))
E("eclair", "le four à éclair", "Le courant saute dans l'air et fait un éclair sans fin.", "changer courant", [("courant", 2, 1.5), ("feu", 4.4, .3)], [("chaleur", 6.4, 7.9)], .2, 3, rendement=("courant", "chaleur", .85))
E("feu_aimants", "le feu tenu par des aimants", "Un gaz trop chaud pour tout mur : des aimants le tiennent en l'air.", "garder chaleur", [("courant", 3.2, 6), ("aimant", 2.8, .5), ("chaleur", 7.4, .1), ("signes", 6.4, 0), ("finesse", 4.4, .2), ("purete", 4.6, .2)], [("chaleur", 9, 10.6)], 1.0, 8, rendement=("courant", "chaleur", .5))
E("pierres_lourdes", "la chaleur des pierres lourdes", "Certaines pierres très lourdes donnent de la chaleur pendant des années.", "prendre chaleur", [("lourdes", 0, .05), ("signes", 5.9, 0), ("ensemble", 5.8, 0), ("tient", 4, .3)], [("brule", 5.5, 5.5)], .05, 9, use={"lourdes": .3})
E("froid", "la pompe à chaleur", "Un gaz que l'on serre chauffe ; relâché, il devient glacé.", "changer chaleur", [("force", 1.5, .5), ("finesse", 2.7, .2), ("etanche", 3, .2), ("tient", 2.9, .2)], [("froid", 1, 2.6), ("S:garder", 2.0, 2.9), ("S:chaud", 1.4, 2.3)], .15, 3)

# ===== la matière =====
E("poterie", "le pot de terre cuite", "Dans le four, la terre devient une pierre creuse.", "changer matière", [("chaleur", 1.6, .4), ("argile", 0, .6)], "terre_cuite", .12)
E("briques", "la brique cuite", "La terre cuite très fort ne craint plus le feu.", "changer matière", [("chaleur", 2.3, .4), ("argile", 0, .8)], "brique", .10)
E("chaux", "le mortier", "La pierre blanche brûlée, puis mouillée, recolle les pierres.", "changer matière", [("chaleur", 2, .4), ("calcaire", 0, .6)], "mortier", .10)
E("cuivre", "le cuivre fondu", "À 1 100 degrés, sans air, la pierre verte devient un métal qui coule.", "séparer matière", [("chaleur", 3, .5), ("minerai_cuivre", 0, .8), ("feu", 2.4, .1)], "cuivre", .15)
E("bronze", "le bronze", "Un peu d'étain rend le cuivre bien plus dur.", "assembler matière", [("chaleur", 3, .4), ("cuivre", 0, .7), ("minerai_etain", 0, .3)], "bronze", .10)
E("fer", "le fer forgé", "À 1 300 degrés, la pierre rouge devient une éponge de métal que l'on frappe.", "séparer matière", [("chaleur", 3.8, .8), ("minerai_fer", 0, .8), ("brule", 2.4, .6), ("force", 0, .3)], "fer", .22, 2)
E("acier", "l'acier", "Du fer gardé longtemps dans le charbon devient dur et souple.", "changer matière", [("chaleur", 4, .8), ("fer", 0, 1), ("brule", 2.4, .6), ("purete", 1.5, .2)], "acier", .30, 2)
E("fonte", "la fonte", "À 1 550 degrés, le fer coule comme de l'eau.", "changer matière", [("chaleur", 4.8, .4), ("minerai_fer", 0, .8), ("brule", 2.4, .4)], "fonte", .06, 2)
E("acier_coule", "l'acier coulé", "De l'air soufflé dans la fonte brûle ses saletés.", "changer matière", [("chaleur", 5.6, .3), ("fonte", 0, 1), ("force", 1.6, .3), ("purete", 2.2, .1), ("feu", 4.2, .1)], "acier_coule", .04, 3)
E("verre", "le verre", "Au fond du four, le sable a coulé.", "changer matière", [("chaleur", 3.0, .6), ("sable", 0, .8), ("sel", 0, .1)], "verre", .20)
E("verre_clair", "le verre clair", "Un sable bien lavé donne un verre que l'on ne voit plus.", "changer matière", [("chaleur", 3.6, .6), ("sable", 0, .8), ("purete", 2.0, .4)], "verre_clair", .25)
E("filer", "le métier à tisser", "Un fil tordu, puis croisé, devient une étoffe.", "assembler matière", [("herbe", 0, .6), ("finesse", .5, .5)], [("tissu", 0, 0), ("S:vetir", .3, .7)], .45)
E("papier", "le papier", "Des fibres battues dans l'eau sèchent en feuille.", "changer matière", [("herbe", 0, .4), ("force", 0, .2), ("purete", 1.0, .1), ("finesse", 1.0, .2)], "papier", .10)
E("tirer_fil", "le fil de métal", "Tiré par un trou, le métal s'allonge.", "changer matière", [("conduit", 3, .4), ("souple", 1.9, .1), ("finesse", 1.7, .2), ("coupe", 2.5, .1)], "fil_metal", .10)
E("metal_leger", "le métal léger", "Beaucoup de courant arrache un métal léger à la terre grise.", "séparer matière", [("terre_grise", 0, .8), ("courant", 2.3, 2), ("chaleur", 3, .2), ("purete", 3.0, .2)], "metal_leger", .08, 3)
E("matiere_huile", "la matière d'huile", "Les petits morceaux de l'huile s'accrochent en longues chaînes.", "assembler matière", [("huile_terre", 0, .6), ("purete", 3.2, .2), ("chaleur", 2, .1), ("tient", 2.9, .1)], "matiere_huile", .04, 4)
E("pierre_signes", "la pierre à signes", "Le sable, presque sans saleté, laisse passer le courant ou l'arrête.", "séparer matière", [("sable", 0, .5), ("purete", 6.6, .4), ("chaleur", 5, .2)], "pierre_signes", .3, 5)
E("aimant_fort", "l'aimant fort", "Des terres rares, bien séparées, tirent mille fois plus fort.", "assembler matière", [("terres_rares", 0, .3), ("purete", 3.8, .3), ("courant", 2, .5), ("chaleur", 4, .1)], "aimant_fort", .2, 4)
E("fil_verre", "le fil de verre", "Un verre très pur, tiré en fil, garde la lumière sur cent kilomètres.", "porter lumière", [("sable", 0, .2), ("purete", 6, .3), ("chaleur", 5, .2), ("finesse", 4, .2)], "fil_verre", .1, 4)

# ===== ouvrir la terre =====
E("galerie", "la mine à galerie", "Une pointe de métal ouvre la roche, du bois tient le toit.", "prendre matière", [("coupe", 1.8, .3), ("bois", 0, .3), ("force", .3, .5), ("lien", 1, .1)], [("creuse", .9, 2.1)], .25, 2)
E("mine_seche", "la mine que l'on pompe", "Une machine sort l'eau sans dormir : on descend plus bas.", "prendre matière", [("coupe", 2.9, .2), ("force", 1.5, .8), ("tient", 2.8, .2)], [("creuse", 2.2, 4.0)], .15, 3)

# ===== la pureté =====
E("laver", "le lavage", "L'eau emporte le léger et laisse le lourd.", "séparer matière", [("etanche", 1, .1)], [("purete", .8, 1.6)], .3)
E("ecumer", "le métal écumé", "Quand le métal coule, les saletés montent.", "séparer matière", [("chaleur", 3, .3), ("feu", 2.4, .1)], [("purete", 1.4, 2.3)], .3)
E("distiller", "l'alambic", "Ce qui bout le premier part le premier.", "séparer matière", [("chaleur", 1, .4), ("etanche", 2.0, .3), ("finesse", 1.4, .2), ("purete", 1.2, .1)], [("purete", 2.0, 3.4)], .3, 2)
E("vide", "le vide", "On peut ôter l'air d'une bouteille.", "séparer matière", [("etanche", 3, .3), ("finesse", 2.2, .3), ("tient", 2.6, .2)], [("vide", 1, 2.6)], .3, 2)
E("courant_separe", "le courant qui sépare", "Dans l'eau, le courant tire chaque matière de son côté.", "séparer matière", [("courant", 1, 1), ("purete", 2.4, .1), ("etanche", 2, .1)], [("purete", 3.2, 5.0)], .2, 3)
E("fondre_tranche", "la fonte par tranches", "Un anneau brûlant passe : les saletés suivent la partie qui coule.", "séparer matière", [("courant", 2, 1), ("chaleur", 5, .3), ("finesse", 3.4, .3), ("purete", 4.4, .2), ("vide", 2, .2), ("signes", 5.6, 0)], [("purete", 6, 9)], .3, 5)

# ===== la finesse =====
E("polir", "la pierre polie", "La pierre use la pierre.", "changer matière", [("pierre", 0, .2), ("force", 0, .3)], [("finesse", .7, 1.0)], .3)
E("lime", "le ciseau et la lime", "Un métal dur en taille un autre.", "changer matière", [("coupe", 1.8, .3), ("finesse", .7, .2)], [("finesse", 1.1, 2.0)], .3)
E("tour", "le tour", "Ce qui tourne se taille rond.", "changer matière", [("coupe", 2.4, .2), ("force", .3, .3), ("finesse", 1.2, .2), ("roule", .4, .1)], [("finesse", 1.7, 2.5)], .25, 2)
E("machine_outil", "la machine à tailler", "Une vis guide l'outil mieux que la main.", "commander matière", [("coupe", 3.8, .2), ("force", 1.3, .3), ("finesse", 2.1, .2), ("tient", 2.8, .2)], [("finesse", 2.6, 3.8)], .12, 4)
E("lumiere_regle", "la règle de lumière", "Deux lumières qui se croisent mesurent mieux que l'acier.", "mesurer lumière", [("clair", 2.8, .2), ("finesse", 3.4, .2), ("signes", 5.2, 0), ("loupe", 1.6, .1)], [("finesse", 3.9, 5.2)], .15, 4)
E("graver_lumiere", "la gravure par la lumière", "Une ombre très fine grave une pierre très pure.", "copier signes", [("clair", 3, .2), ("finesse", 4.8, .2), ("purete", 6, .3), ("commute", 2.5, .2), ("signes", 5.8, 0)], [("finesse", 5.3, 7.0), ("grave", 1, 3)], .2, 7)
E("pointe_atome", "la pointe d'un atome", "Une pointe si fine qu'elle sent les atomes un par un.", "mesurer matière", [("finesse", 5.4, .2), ("purete", 6, .1), ("vide", 2.2, .1), ("signes", 6.4, 0), ("calcul", 3, .1)], [("finesse", 6.6, 8.0)], .8, 6)

# ===== le mouvement =====
E("trait", "les bêtes de trait", "Une bête élevée tire huit fois plus qu'un bras.", "prendre mouvement", [("betes", 0, 2.0), ("herbe", 0, .3), ("troupeau", 0, .05), ("lien", 1, .1)], [("force", .6, 1.0)], .22, rendement=("vivant", "mouvement", .2))
E("roue", "la roue", "Ce qui roule ne frotte presque pas.", "porter mouvement", [("finesse", .8, .3), ("tient", .9, .2)], [("roule", .4, 1.0)], .2)
E("roue_eau", "la roue à eau", "L'eau qui descend fait tourner une roue sans dormir.", "prendre mouvement", [("riviere", 0, 1.0), ("roule", .6, .1), ("finesse", 1.1, .1), ("tient", .9, .15)], [("force", 1.0, 1.9)], .05, 2)
E("moulin_vent", "le moulin à vent", "Des ailes de toile prennent le vent.", "prendre mouvement", [("vent", 0, 1.2), ("roule", .7, .1), ("finesse", 1.4, .1), ("tissu", 0, .08), ("bois", 0, .2)], [("force", 1.0, 1.8)], .06, 2)
E("vapeur", "la machine à vapeur", "L'eau qui bout prend mille fois plus de place, et pousse.", "changer chaleur", [("chaleur", 1, .1), ("brule", 1, .5), ("finesse", 2.2, .1), ("tient", 2.8, .12), ("etanche", 1, .05)], [("force", 1.6, 3.1)], .05, 4, rendement=("chaleur", "mouvement", .2))
E("turbine_vapeur", "la turbine à vapeur", "La vapeur souffle sur mille petites pales.", "changer chaleur", [("brule", 3, .24), ("chaleur", 2, .1), ("finesse", 3.2, .2), ("tient", 3.9, .2)], [("force", 3.0, 4.3)], .015, 6, rendement=("chaleur", "mouvement", .42))
E("feu_dedans", "le moteur à feu", "Le feu brûle dans le cylindre même : le moteur devient léger.", "changer chaleur", [("brule", 3.4, .31), ("finesse", 3.0, .2), ("tient", 3.8, .2), ("courant", .4, .1)], [("force", 1.8, 2.8), ("force_legere", 1.8, 2.9)], .03, 5, rendement=("chaleur", "mouvement", .32))
E("moteur_courant", "le moteur à courant", "Le courant fait tourner un fil près d'un aimant.", "changer courant", [("courant", 1.5, 1.09), ("fil", 1, .2), ("aimant", .9, .1), ("finesse", 2.4, .1)], [("force", 1.5, 3.6)], .02, 4, rendement=("courant", "mouvement", .92))
E("souffle_feu", "le souffle de feu", "Le feu sort par l'arrière et pousse vers l'avant.", "changer chaleur", [("brule", 3.4, .29), ("finesse", 3.5, .2), ("feu", 4.5, .2), ("tient", 3.9, .2), ("signes", 5.5, 0)], [("force_legere", 3.0, 4.2)], .05, 7, rendement=("chaleur", "mouvement", .35))

# ===== le courant =====
E("pile", "la pile", "Deux métaux dans l'eau salée poussent quelque chose dans le fil.", "prendre courant", [("cuivre", 0, .4), ("purete", 2.2, .3), ("sel", 0, .3), ("tient", 2.8, .1), ("finesse", 1.6, .1)], [("courant", .4, 1.2)], .6, 2, rendement=("matière", "courant", .4))
E("dynamo", "le fil qui tourne", "Un fil qui tourne près d'un aimant pousse du courant.", "changer mouvement", [("fil", 1, .3), ("aimant", .9, .2), ("force", 1.3, 1.1), ("finesse", 2.3, .2), ("courant", .4, .02)], [("courant", 1.3, 4.2)], .03, 4, rendement=("mouvement", "courant", .93))
E("ligne", "la ligne à courant", "Poussé très fort, le courant voyage loin : chaque main a son petit moteur.", "porter courant", [("courant", 1.8, 1.08), ("fil", 1, .2), ("isole", 2.8, .1), ("signes", 4.6, 0)], [("reseau", 1, 3), ("S:travail", 2.0, 2.9)], .02, 4, rendement=("courant", "courant", .9))
E("lumiere_courant", "la plaque de soleil", "La lumière, sur une pierre très pure, pousse du courant.", "changer lumière", [("commute", 2.5, .1), ("clair", 1.4, .1), ("soleil", 0, .1)], [("courant", 1.5, 4.0)], .06, 4, rendement=("lumière", "courant", .24))

# ===== la lumière =====
E("lampe_huile", "la lampe à huile", "Une mèche boit l'huile et brûle toute la nuit.", "changer lumière", [("etanche", 1.8, .1), ("brule", .8, .3)], [("S:voir", .5, .9)], .15)
E("lampe_courant", "la lampe à courant", "Dans le vide, un fil brûlant éclaire sans se consumer.", "changer courant", [("courant", 1.3, .2), ("vide", 1.6, .2), ("verre", 0, .1), ("fil", 1, .05)], [("S:voir", 1.8, 2.8)], .03, 3, rendement=("courant", "lumière", .15))
E("loupe", "la loupe", "Un verre bombé montre ce que l'œil ne voit pas.", "mesurer lumière", [("clair", 1.4, .2), ("finesse", 1.5, .3)], [("loupe", .8, 2.0)], .3)
E("lumiere_droite", "la lumière droite", "Une lumière dont toutes les vagues marchent ensemble ne s'étale pas.", "assembler lumière", [("clair", 2.8, .1), ("purete", 4.6, .2), ("courant", 1.5, .3), ("finesse", 4.2, .2), ("signes", 5.6, 0)], [("droite", 1, 3)], .15, 5, rendement=("courant", "lumière", .3))

# ===== le vivant : élever, semer, choisir les graines =====
E("troupeau", "le troupeau", "Une bête née près des gens n'a plus peur d'eux.", "garder vivant", [("betes", 0, .2), ("lien", 1, .1)], [("S:nourrir", .1, .5), ("troupeau", 0, 0)], .58, dif=2.0, options=[("cavale", .1)], sur="herbage")
E("champ", "le champ", "Un grain mis en terre en rend cinq.", "copier vivant", [("grain", 0, .1), ("coupe", .7, .05), ("terre_ouverte", 0, .45)], [("S:nourrir", .7, 1.0), ("champ_connu", 0, 0)], .28, dif=2.0, sur="grain", options=[("graine", .1), ("eau_champ", .1), ("sol", .1)])
E("graines", "les graines choisies", "On garde les plus gros grains pour l'an prochain.", "copier vivant", [("grain", 0, .1), ("champ_connu", 0, 0)], [("graine", .15, .6)], .2)
E("charrue", "la charrue", "Une bête et une pointe retournent la terre lourde.", "changer matière", [("force", .5, .8), ("tient", .9, .1), ("champ_connu", 0, 0), ("lien", 1, .05)], [("terre_ouverte", .1, .3)], .08)
E("canal_champ", "l'eau menée aux champs", "Un fossé bien en pente porte la rivière dans les champs.", "porter matière", [("riviere", 0, .2), ("creuse", .4, .4), ("ensemble", .9, 0), ("champ_connu", 0, 0)], [("eau_champ", .3, .7)], .5, use={"sol": .35})
E("fumure", "la terre nourrie", "Ce qui sort des bêtes et des feux rend la terre plus riche.", "changer vivant", [("troupeau", 0, .2), ("champ_connu", 0, 0), ("S:charge", .3, .1)], [("sol", .2, .5)], .3, use={"sol": -.3})
E("engrais", "la terre nourrie d'air", "Avec beaucoup de force et de chaleur, l'air lui-même nourrit la terre.", "prendre matière", [("force", 2.8, .3), ("chaleur", 3, .1), ("purete", 3.2, .1), ("tient", 4, .1), ("champ_connu", 0, 0)], [("sol", .8, 1.2)], .1, 5, use={"sol": .12})
E("machine_champ", "la machine aux champs", "Un moteur léger laboure pour cent personnes.", "changer matière", [("force_legere", 1.8, .06), ("tient", 3.8, .05), ("roule", .8, .02), ("champ_connu", 0, 0)], [("terre_ouverte", .3, .5)], .03, 4)

E("verger", "le jardin d'arbres", "Un arbre planté nourrit trois générations.", "copier vivant", [("cueillette", 0, .6), ("coupe", .7, .05), ("force", 0, .3)], [("S:nourrir", .5, 1.0)], .34, dif=2.0, sur="arbres")

# ===== garder les vivres =====
E("jarre", "la jarre", "On y garde le grain au sec, on y cuit la soupe.", "garder vivant", [("etanche", 1.8, .3)], [("S:garder", .5, .8), ("S:chaud", .25, .45)], .25)
E("grenier", "le grenier commun", "Un grand toit, un gardien, une part pour chacun.", "garder vivant", [("ensemble", .8, 0), ("tient", 1, .3), ("marque", .4, .1)], [("S:garder", .8, 1.3)], .25)

# ===== maison, chaleur, habits =====
E("maison_terre", "la maison de terre", "Des murs épais gardent la chaleur du jour.", "assembler matière", [("argile", 0, 1), ("bois", 0, .3)], [("S:abri", .4, .7)], .4)
E("maison_bois", "la grande maison de bois", "Des troncs dressés portent un toit pour dix familles.", "assembler matière", [("bois", 0, 1.6), ("coupe", 1.0, .1), ("lien", 1, .3)], [("S:abri", .5, 1.0)], .3)
E("maison_pierre", "la maison maçonnée", "Le mortier tient des murs plus hauts.", "assembler matière", [("mortier", 0, .4), ("tient", 1.05, .6), ("finesse", .8, .2)], [("S:abri", .8, 1.4)], .4)
E("tour_metal", "la maison à os de métal", "Un squelette de métal porte vingt étages.", "assembler matière", [("tient", 4, .2), ("mortier", 0, .4), ("force", 1.5, .3)], [("S:abri", 1.9, 2.7)], .15, 4)
E("cheminee", "la cheminée", "La fumée part, la chaleur reste.", "garder chaleur", [("tient", 1.05, .3), ("brule", .8, .5), ("chaleur", 1, .1)], [("S:chaud", .3, .6)], .08)
E("filature", "la machine à filer", "Une roue file cent fils à la fois.", "copier matière", [("herbe", 0, .5), ("force", 1.0, .2), ("finesse", 1.9, .2), ("roule", .7, .1)], [("S:vetir", 1.2, 1.9)], .10, 3)

# ===== façonner, copier des objets =====
E("lame", "l'outil à lame", "Une lame dure, un manche, et la main va dix fois plus vite.", "changer matière", [("coupe", 1.0, .4), ("finesse", .6, .3), ("tient", .9, .1)], [("S:outil", .3, .5)], .2, options=[("coupe", .08)])
E("moule", "le moule", "Un creux donne cent fois la même pièce.", "copier matière", [("coupe", 1.8, .3), ("chaleur", 2.9, .3), ("terre_cuite", 0, .2), ("coule", 0, .2)], [("S:outil", .8, 1.2)], .15, 2, options=[("coupe", .08)])
E("pieces_pareilles", "les pièces pareilles", "Des pièces toutes égales s'assemblent sans être retouchées.", "copier matière", [("finesse", 2.5, .2), ("tient", 2.8, .2), ("force", 1.3, .2), ("signes", 4.2, 0), ("S:mesurer", 1.4, .05)], [("S:outil", 1.6, 2.4)], .06, 4, options=[("coupe", .05)])
E("bras_machine", "le bras de métal", "Un calcul guide un bras qui ne se fatigue pas.", "commander mouvement", [("calcul", 2.5, .1), ("finesse", 3.6, .1), ("force", 1.5, .1), ("signes", 6, 0)], [("S:outil", 3.3, 4.1), ("bras_seul", 1, 1.8)], .02, 7)

# ===== le travail =====
E("moudre", "le moulin", "Une pierre qui tourne écrase, pompe et scie.", "changer matière", [("force", .5, .5), ("roule", .4, .1), ("pierre", 0, .1)], [("S:travail", .5, 1.4)], .06)

# ===== porter, aller =====
E("bateau", "le bateau", "L'eau porte ce que personne ne peut porter.", "porter matière", [("eau_ouverte", 0, .1), ("bois", 0, .4), ("finesse", .6, .1), ("force", 0, .3)], [("S:charge", .6, .8), ("vitesse", .1, .2), ("flotte", 0, 1)], .15)
E("chariot", "le chariot", "Deux roues et une bête portent une maison.", "porter matière", [("roule", .5, .3), ("force", .5, .4), ("bois", 0, .2)], [("S:charge", .7, 1.0)], .1)
E("voile", "la voile", "Un tissu tendu prend le vent du large.", "prendre mouvement", [("flotte", .4, .3), ("vent", 0, .05), ("tissu", 0, .3), ("lien", 1, .2)], [("S:charge", 1.0, 1.5), ("vitesse", .4, .7), ("flotte", 1, 2)], .1, 2)
E("monter", "la bête que l'on monte", "Une bête rapide porte un homme.", "porter gens", [("betes", 0, .3), ("troupeau", 0, .2), ("lien", 1, .1)], [("vitesse", .6, .9), ("cavale", .3, .6)], .3)
E("canal", "le canal", "On creuse une rivière là où il n'y en a pas.", "porter matière", [("ensemble", 2.8, 0), ("creuse", 1.2, .3), ("mortier", 0, .2), ("riviere", 0, .1), ("force", .5, .1)], [("S:charge", 1.4, 1.8)], .1, 2)
E("navire", "le navire de haute mer", "Trois mâts et une aiguille : on perd la côte de vue.", "porter gens", [("flotte", 1.4, .3), ("vent", 0, .05), ("tissu", 0, .3), ("S:mesurer", .9, .1), ("tient", 2.4, .1)], [("S:charge", 1.6, 2.0), ("vitesse", .8, 1.1), ("flotte", 2, 3)], .15, 4)
E("rail", "le chemin de fer", "Une roue de fer sur une barre de fer ne frotte presque plus.", "porter matière", [("tient", 2.8, .4), ("force", 1.9, .3), ("roule", .8, .1), ("finesse", 2.3, .1)], [("S:charge", 2.0, 2.6), ("vitesse", 1.0, 1.7)], .05, 5)
E("voiture", "la voiture", "Un moteur léger, des roues souples : chacun part quand il veut.", "porter gens", [("force_legere", 1.8, .3), ("gomme", 0, .1), ("tient", 3.8, .2), ("roule", .8, .1)], [("vitesse", 1.2, 1.6), ("S:charge", 2.1, 2.5)], .08, 5)
E("aile", "l'aile", "Une aile qui va vite est portée par l'air.", "porter gens", [("force_legere", 2.2, .5), ("leger", 2.1, .3), ("tient", 3.3, .2), ("finesse", 2.8, .2), ("signes", 4.6, 0)], [("vitesse", 1.8, 3.0)], .2, 6)
E("sortir_ciel", "la porte du ciel", "Assez vite, on ne retombe plus.", "porter matière", [("force_legere", 3.9, 2), ("leger", 3.8, .3), ("tient", 4, .3), ("finesse", 3.8, .2), ("signes", 6, 0), ("ensemble", 6, 0), ("calcul", 1.8, .1), ("purete", 3.6, .1)], [("vitesse", 3.9, 4.4), ("orbite", 1, 2)], .8, 12)
E("poussee_courant", "la poussée de courant", "Un petit souffle très rapide, pendant des mois, va plus loin qu'un grand feu.", "changer courant", [("orbite", 1, .2), ("courant", 1.5, 1), ("purete", 5, .2), ("vide", 2, .1), ("aimant", 2.8, .1)], [("vitesse", 4.6, 5.6)], .4, 7, rendement=("courant", "mouvement", .6))

# ===== les signes =====
E("comptes", "les marques de compte", "Une marque pour chaque jarre : personne ne peut plus mentir.", "garder signes", [("marque", .4, .2), ("ensemble", .8, 0)], [("signes", .5, 1.1), ("S:compter", .4, .7)], .25)
E("ecriture", "l'écriture", "Un signe pour un mot : ce qui est dit reste.", "garder signes", [("signes", .8, .1), ("ensemble", 1.6, 0), ("finesse", .6, .1), ("support", 0, .2)], [("signes", 1.5, 3.2)], .25, 1)
E("livre", "le livre", "Des feuilles cousues voyagent dans une poche.", "copier signes", [("papier", 0, .4), ("signes", 2.1, .1)], [("signes", 2.8, 3.8)], .15)
E("presse", "la presse", "Des lettres de métal copient un livre mille fois.", "copier signes", [("papier", 0, .2), ("signes", 2.8, .1), ("coule", 0, .1), ("coupe", 2.4, .1), ("finesse", 1.8, .2)], [("signes", 3.9, 5.7), ("copie", 2, 3)], .05, 2)
E("nombres", "les nombres écrits", "Dix signes et un vide suffisent pour tous les nombres.", "mesurer signes", [("signes", 2.0, .1), ("contact", .4, 0)], [("S:compter", 1.0, 2.0)], .2)
E("preuve", "l'essai et la preuve", "On ne croit plus celui qui parle : on recommence devant lui.", "mesurer signes", [("signes", 3.9, .1), ("S:compter", 1.2, .1), ("loupe", 1, .1), ("S:mesurer", 1.2, .1)], [("methode", 1, 1), ("signes", 4.0, 4.8)], .2, 1)
E("fil_parle", "le fil qui parle", "Un courant ouvert et fermé porte un mot en un instant.", "porter signes", [("courant", .5, .1), ("fil", 1, .3), ("signes", 4, 0), ("aimant", .9, .02)], [("S:dire", 3.6, 4.4)], .15, 3)
E("onde", "l'onde", "Le courant qui tremble pousse une vague invisible, à la vitesse de la lumière.", "porter signes", [("courant", 1.5, .2), ("fil", 1, .1), ("signes", 5, 0), ("finesse", 2.6, .1), ("vide", 1.6, .05)], [("S:dire", 4.6, 5.4)], .08, 4)
E("aimant_courant", "l'aimant que l'on allume", "Un fil enroulé où passe du courant devient un aimant.", "changer courant", [("courant", .4, .2), ("fil", 1, .3), ("tient", 2.8, .1)], [("aimant", 1.0, 2.0)], .1, 2)
E("valve", "la valve à courant", "Un petit courant en commande un grand.", "commander courant", [("courant", 1.3, .2), ("vide", 1.8, .3), ("finesse", 2.7, .2), ("signes", 5, 0)], [("commute", 1, 1.6)], .3, 4)
E("calculateur", "la machine qui calcule", "Des milliers de portes ouvertes ou fermées font un calcul.", "changer signes", [("commute", 1.3, .6), ("courant", 1.5, .2), ("signes", 5.4, 0), ("S:compter", 1.6, .1)], [("calcul", 1.8, 2.8), ("S:compter", 3.0, 4.0), ("signes", 5.6, 6.6)], .2, 5)
E("puce", "la pierre qui calcule", "Un milliard de portes tiennent sur un ongle.", "changer signes", [("grave", 1.2, .2), ("commute", 2.5, .1), ("courant", 1, .02), ("signes", 6, 0)], [("calcul", 3.0, 4.4), ("S:compter", 4.4, 6.0), ("signes", 6.4, 8.0)], .05, 8)
E("toile", "la toile des machines", "Toutes les machines se parlent, et gardent tout.", "assembler signes", [("clair", 4.5, .1), ("droite", 1, .1), ("calcul", 2.8, .1), ("signes", 6, 0)], [("S:dire", 5.8, 6.8), ("signes", 7.2, 8.4)], .05, 8)
E("machine_apprend", "la machine qui apprend", "On ne lui dit pas la règle : elle la trouve dans les exemples.", "copier signes", [("calcul", 3.9, .5), ("signes", 7.4, 0), ("courant", 3, .5)], [("calcul", 4.2, 5.2), ("methode", 1.5, 2)], .2, 9)

# ===== mesurer =====
E("aiguille", "l'aiguille qui montre le nord", "Une aiguille d'aimant montre toujours le même côté.", "mesurer mouvement", [("pierre_aimant", 0, .1), ("finesse", 1.1, .1)], [("S:mesurer", 1.0, 1.4), ("aiguille", 1, 1)], .2)
E("horloge", "l'horloge", "Une roue dentée avance d'un cran à la fois.", "mesurer mouvement", [("finesse", 2.0, .3), ("roule", .6, .1), ("tient", 2.4, .1)], [("S:mesurer", 1.5, 2.4)], .2, 2)

# ===== les gens =====
E("serment", "le serment des clans", "Des cavaliers jurent de venir quand un seul appelle.", "commander gens", [("cavale", .35, .2), ("troupeau", 0, .1), ("ensemble", .8, 0)], [("ensemble", 1.5, 3.3)], .35, 1)
E("ligue", "la ligue des ports", "Des ports jurent les mêmes poids et les mêmes règles.", "assembler gens", [("flotte", 1.0, .2), ("contact", .3, .1), ("S:compter", .5, .1), ("ensemble", 1.0, 0)], [("ensemble", 1.8, 4.0), ("contact", .6, .9)], .35, 1)
E("relais", "les relais", "Une bête fraîche attend à chaque étape.", "porter signes", [("cavale", .3, .3), ("ensemble", 1.8, 0)], [("S:dire", .7, 1.3)], .2, 1)
E("fete", "la grande fête", "Une fois l'an, tous les clans mangent ensemble et échangent.", "assembler gens", [("S:garder", .1, .2), ("ensemble", .1, 0)], [("ensemble", .6, 1.2), ("contact", .3, .3)], .5)
E("chef", "le chef qui partage", "Celui qui garde le grenier décide.", "commander gens", [("S:garder", .8, .2), ("ensemble", .8, 0)], [("ensemble", 1.2, 2.1)], .4)
E("loi", "la loi écrite", "La même règle pour ceux que l'on ne connaît pas.", "commander gens", [("signes", 1.6, .1), ("ensemble", 1.6, 0)], [("ensemble", 2.2, 3.4)], .35, 1)
E("monnaie", "la monnaie", "Une pièce pesée vaut la même chose pour deux inconnus.", "mesurer gens", [("coule", 0, .2), ("finesse", .9, .1), ("marque", .4, .1), ("ensemble", 1.4, 0)], [("contact", .5, .8), ("S:mesurer", .5, 1.0)], .25, 1)
E("bureau", "le bureau", "Des gens qui écrivent gouvernent ceux que le chef ne voit pas.", "commander gens", [("signes", 2.7, .2), ("ensemble", 2.8, 0), ("S:compter", .6, .1)], [("ensemble", 3.2, 4.5)], .3, 2)
E("tours_feu", "les tours à signaux", "Un feu, puis un autre : la nouvelle court de colline en colline.", "porter lumière", [("tient", 1.05, .2), ("signes", 1.5, 0), ("ensemble", 1.8, 0), ("brule", .8, .1)], [("S:dire", 1.1, 2.0)], .3, 1)
E("peuple", "le pays qui décide", "Des gens qui lisent veulent choisir qui commande.", "commander gens", [("signes", 4.4, .1), ("ensemble", 3.8, 0), ("S:charge", 1.4, .1)], [("ensemble", 4.4, 5.8)], .25, 2)
E("accord", "l'accord des peuples", "Des peuples qui se parlent chaque jour écrivent une loi commune.", "commander gens", [("S:dire", 4.5, .1), ("ensemble", 5.4, 0), ("signes", 5, 0)], [("ensemble", 5.9, 7.6)], .2, 4)

# le nom de l'âge que porte un effet, quand c'est lui qui porte le plus de vie
AGES = dict(champ="des champs", troupeau="des troupeaux", bateau="des bateaux", voile="des voiles", poterie="du pot de terre", cuivre="du cuivre",
            bronze="du bronze", fer="du fer", acier="de l'acier", trait="des bêtes de trait", roue_eau="des moulins à eau", moulin_vent="des moulins à vent",
            vapeur="de la vapeur", fonte="de la fonte", acier_coule="de l'acier coulé", turbine_vapeur="des turbines", feu_dedans="des moteurs", moteur_courant="du courant",
            miroir="des miroirs", verre="du verre", four="des fours", souffle="du feu soufflé", calculateur="du calcul", puce="de la pierre qui calcule", lumiere_courant="de la plaque de soleil",
            pierres_lourdes="des pierres lourdes", bras_machine="des bras de métal", briques="de la brique", matiere_huile="de l'huile de terre", metal_leger="du métal léger",
            machine_apprend="des machines qui apprennent", filer="de l'étoffe", chaux="de la pierre bâtie")
for _e, _n in AGES.items():
    EFFETS[_e]["age"] = _n
