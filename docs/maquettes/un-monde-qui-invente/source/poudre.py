"""LA POUDRE, EN NOTES DE JEU (2026-12-27). Expres : aucune composition, aucune fabrication, aucun calcul d'ingenieur.
La poudre a un NIVEAU de 0 a 5, qui monte quand on s'en sert. Un contenant TIENT de 1 a 5. La force est la plus petite des
deux notes. Le reste sont des nombres d'equilibre de jeu, comme les fiches d'unites d'un jeu de strategie.
Le moteur decide seul qui la voit, quand, la forme qu'elle prend, et ce qu'elle change."""
from base import Place, Schema
from schemas_guerre import _de, _fini

TIENT = {"papier": 1, "fibre": 1, "peau": 1, "terre": 1, "bois": 2, "pierre": 2}
METAL = {"cuivre": 3, "bronze": 4, "laiton": 4, "fer_doux": 3, "fonte": 3, "acier": 4, "acier_fin": 5, "etain": 2, "argent": 2, "plomb": 1, "or": 1}


MOUS = {"roseau", "osier", "saule", "palmier"}  # se fendent au premier feu


def _tient(M, m):
    if m in MOUS:
        return 1
    return METAL.get(m, 0) if M[m].famille == "metal" else TIENT.get(M[m].famille, 1)


def _obj(besoin, f, tient=0):
    def mesures(c, d, v, caps, M):
        q = caps.get("poudre", 0)
        return None if q < besoin or c.get("corps") and _tient(M, c["corps"]) < tient else f(q, _tient(M, c["corps"]) if c.get("corps") else 2, d.get("taille", 1), caps)
    return mesures


def _prix(caps, dose):
    return dose * caps.get("prix_poudre", 40)


FORMES = {
    "petard": _obj(0, lambda q, t, n, k: _fini(poids=.2, bruit=min(1, .55 + .09 * q), eclat=.5, entendu=900, vu=500, mots=.3, peur=.2 + .06 * q, cout=2 + _prix(k, .05), vie=.5, pluie=.4)),
    "feu_volant": _obj(1, lambda q, t, n, k: _fini(poids=1, portee=50 + 45 * q, arret=30 + 14 * q, perce=.3 + .25 * q, cadence=1.6, apprentissage=10, zone=.3, bruit=.7, peur=.5, vu=1500, mots=.6, eclat=.8, cout=8 + _prix(k, .5), vie=1, pluie=.35, longueur=1)),
    "lance_a_feu": _obj(1, lambda q, t, n, k: _fini(poids=2.5, portee=4, allonge=2, arret=60 + 18 * q, perce=.4 + .3 * min(q, t), cadence=1, apprentissage=6, bruit=.6, peur=.7, cout=6 + _prix(k, .4), vie=1, pluie=.4, longueur=1.8)),
    "pot_qui_eclate": _obj(2, lambda q, t, n, k: _fini(poids=1.5, portee=20, arret=50 + 22 * min(q, t + 1), perce=.4 + .45 * min(q, t + 1), cadence=2, zone=1.2, apprentissage=12, bruit=.8, peur=.7, danger=.03, cout=5 + _prix(k, .4), vie=1, pluie=.45, longueur=.3)),
    "tube_a_main": _obj(2.5, lambda q, t, n, k: _fini(poids=5, portee=20 + 32 * min(q, t), arret=50 + 38 * min(q, t), perce=.6 + 1.25 * min(q, t), cadence=.35 + .34 * k.get("precision", 0), apprentissage=9, bruit=.9, peur=.5, danger=.01 * max(0, q - t), cout=60 + _prix(k, .5), vie=6, pluie=.25 + .1 * k.get("precision", 0), longueur=1.2) if t >= 2 else None, 2),
    "gros_tube": _obj(2.5, lambda q, t, n, k: _fini(poids=260 * n ** 2, portee=80 + 70 * min(q, t), arret=600, perce=9, cadence=.16 / n ** .7, equipe=3 + 3 * n, zone=.5, mur=15 * min(q, t) * n ** 1.6, apprentissage=20, bruit=1, peur=.9, danger=.02 * max(0, n + q - t - 2), cout=150 * n ** 2 + _prix(k, 3 * n), vie=8, pluie=.4, echelle=400 * n) if t >= 2 and n <= 1 + k.get("coulee", 0) / 40 + k.get("assemblage", 0) * .5 else None, 2),
    "sape": _obj(2.5, lambda q, t, n, k: _fini(poids=250, contact=True, mur=40 * q, cadence=.012, equipe=35, apprentissage=25, danger=.08, cout=250 + _prix(k, 40), vie=1, echelle=600)),
    "roche_ouverte": _obj(2, lambda q, t, n, k: _fini(poids=5, m_jour=.4 + .3 * q, monte=60 + 40 * q, jours=200, apprentissage=40, danger=.05, cout=2500 / (1 + q) + _prix(k, 25), vie=20, echelle=300)),
}


def _s(i, metier, sert, corps, dims, nom, creux=False):
    pl = (Place("corps", corps, lambda p: p.get("traction", 0) >= .4 and (not creux or p.get("creux", 0) or p.get("souplesse", 0) >= .9)),) if corps else ()  # ni sable ni terre battue : il faut que cela tienne
    return Schema(i, "la_poudre_qui_brule", metier, sert, pl, dims, {}, FORMES[i], lambda c, d, v, m, M: nom.format(_de(M[c["corps"]].nom) if c.get("corps") else "", {1: "petit ", 2: "", 3: "gros ", 4: "très gros ", 5: "énorme "}.get(d.get("taille", 2), "")), ())


SCHEMAS = [
    _s("petard", ("jouer_de_la_musique", "offrir_au_feu", "cuisiner"), ("feter", "effrayer", "signaler"), ("papier", "bois"), {"sorte": (1, 2)}, "pétards {0}", True),
    _s("feu_volant", ("offrir_au_feu", "se_battre", "corder"), ("tuer_au_loin", "effrayer", "signaler", "feter"), ("papier", "bois", "metal"), {"sorte": (1, 2)}, "flèches à feu {0}"),
    _s("lance_a_feu", ("se_battre", "charpenter"), ("rompre_une_ligne", "effrayer", "percer_l_armure"), ("bois", "metal", "papier"), {"sorte": (1, 2)}, "lance à feu {0}"),
    _s("pot_qui_eclate", ("potier", "se_battre", "fondre"), ("rompre_une_ligne", "tuer_au_loin", "effrayer"), ("terre", "metal"), {"sorte": (1, 2)}, "pot qui éclate {0}"),
    _s("tube_a_main", ("forger", "fondre", "se_battre"), ("tuer_au_loin", "percer_l_armure", "tirer_en_marche", "effrayer"), ("metal", "bois"), {"sorte": (1, 2)}, "tube à main {0}"),
    _s("gros_tube", ("fondre", "assieger", "macon"), ("briser_un_mur", "effrayer"), ("metal", "pierre", "bois"), {"taille": (1, 2, 3, 4, 5)}, "{1}canon {0}"),
    _s("sape", ("miner", "assieger"), ("briser_un_mur",), ("bois",), {"sorte": (1, 2)}, "poudre sous le mur"),
    _s("roche_ouverte", ("miner", "macon"), ("percer_la_terre",), ("pierre", "metal"), {"sorte": (1, 2)}, "poudre dans la roche"),
]
PRINCIPES = {"la_poudre_qui_brule": ("Un mélange du temple a brûlé d'un coup, avec un grand bruit", {"offrir_au_feu": .003, "chercher_l_immortalite": .003, "teindre": .0004, "saler": .0002, "fondre": .0004},
                                     lambda monde, p: "terre_a_poudre" in p.terres and p.caps.get("purete", 0) >= 1.6 and p.caps.get("mesure", 0) >= 1.5)}
ORDRE = tuple(FORMES)
