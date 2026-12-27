"""ESSAI DES MATIERES : ce qui ne colle pas, et ce que cinq pays tres differents peuvent avoir (cout_matieres)."""
import sys

from base import CAPS, GESTES, PROPS, cherche, cout_matieres
from matieres import MATIERES, TERRES
from procedes import PROCEDES

M = {m.id: m for m in MATIERES}

# Cinq ateliers, du campement a la grande forge.
ATELIER = {
    "feu de camp": dict(chaleur=750, air=.3, coulee=0, finesse=.5, purete=.3, precision=.3, mesure=.3, force=.075, assemblage=.7, entente=30),
    "village de potiers": dict(chaleur=1050, air=.8, coulee=1, finesse=1, purete=.8, precision=.8, mesure=.7, force=.075, assemblage=1.3, entente=200),
    "ville de bronze": dict(chaleur=1150, air=1.5, coulee=30, finesse=2, purete=1.5, precision=1.2, mesure=1.5, force=.4, assemblage=2.2, entente=2000),
    "royaume de fer": dict(chaleur=1300, air=2, coulee=60, finesse=2.5, purete=2, precision=1.7, mesure=2, force=3, assemblage=3, entente=8000),
    "pays de hauts fours": dict(chaleur=1550, air=2.8, coulee=800, finesse=3.5, purete=3.5, precision=3, mesure=3, force=15, assemblage=3.5, entente=30000),
}
PAYS = {
    "grand fleuve sec": {"plaine", "riviere", "desert", "papyrus", "palmeraie", "calcaire", "gypse", "natron", "troupeaux", "gisement_cuivre", "gisement_or", "granit", "oleagineux", "cote_seche", "silex"},
    "steppe": {"steppe", "troupeaux", "gibier", "sel", "riviere", "gisement_cuivre"},
    "île volcanique": {"cote", "volcan", "foret_chaude", "palmeraie", "bambou", "riviere"},
    "forêt froide": {"foret_froide", "marais", "tourbe", "cote", "gibier", "troupeaux", "silex", "granit"},
    "grande plaine au bambou": {"plaine", "riviere", "foret_temperee", "bambou", "murier", "kaolin", "houille", "gisement_fer", "gisement_cuivre", "gisement_etain", "calcaire", "troupeaux", "sel", "oleagineux", "pays_a_poudre"},
    "montagne des Andes": {"montagne", "troupeaux", "gisement_cuivre", "gisement_etain", "gisement_or", "sel", "cote", "steppe", "cotonnier", "gisement_plomb"},
}
MONTRE = ("cuivre", "bronze", "fer_doux", "fonte", "acier", "verre", "porcelaine", "brique_cuite", "mortier", "beton_de_cendre", "toile", "papier", "cuir", "sel", "charbon_de_bois", "huile", "farine", "viande_salee", "corde", "caoutchouc")


def controle():
    out = [f"{m.id} : propriete inconnue {k}" for m in MATIERES for k in m.props if k not in PROPS]
    out += [f"{m.id} : terre inconnue {b}" for m in MATIERES for b in m.brute if b not in TERRES]
    faites = {p.sortie for p in PROCEDES}
    out += [f"{m.id} : ni brute ni faite" for m in MATIERES if not m.brute and m.id not in faites]
    if len({p.id for p in PROCEDES}) < len(PROCEDES):
        out.append("un procede a deux fois le meme id")
    for p in PROCEDES:
        out += [f"{p.id} : entree inconnue {s}" for s, _k in p.entree if not cherche(s, M)]
        out += [f"{p.id} : geste inconnu {g}" for g in p.voisins if g not in GESTES]
        out += [f"{p.id} : capacite inconnue {k}" for k in p.demande if k not in CAPS]
        if p.sortie not in M:
            out.append(f"{p.id} : sortie inconnue {p.sortie}")
    out += [f"{pays} : terre inconnue {t}" for pays, ts in PAYS.items() for t in ts - set(TERRES)]
    return out


def prix(pays, atelier):
    return cout_matieres(M, PROCEDES, PAYS[pays] if pays in PAYS else pays, ATELIER[atelier])


def main():
    bad = controle()
    print(len(MATIERES), "matieres,", len(PROCEDES), "transformations,", len(TERRES), "terres ;", "tout colle" if not bad else bad)
    print("\nPRIX en heures de travail par kilo (- : on ne peut pas l'avoir ici)")
    for at in ATELIER:
        print(f"\n== {at}")
        print(f"{'':24}" + "".join(f"{m[:9]:>10}" for m in MONTRE))
        for pays in PAYS:
            pr = prix(pays, at)
            print(f"{pays[:23]:24}" + "".join(f"{pr[m]:10.2f}" if m in pr else f"{'-':>10}" for m in MONTRE) + f"   {len(pr)} en tout")
    print("\nCE QUI MANQUE A CHACUN, meme avec le meilleur atelier")
    for pays in PAYS:
        pr = prix(pays, "pays de hauts fours")
        print(f"{pays} : " + ", ".join(m.nom for m in MATIERES if m.id not in pr and m.famille not in ("minerai", "poudre", "aliment", "liquide")))
    return bad


if __name__ == "__main__":
    sys.exit(bool(main()))
