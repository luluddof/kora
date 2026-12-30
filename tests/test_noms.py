"""LES NOMS (src/kora/noms.py) : courts, en bon francais, et jamais deux fois le meme dans une liste."""
import functools
import random
import re
import subprocess
import sys

import pytest

from src.kora import inventer as iv
from src.kora import noms
from src.kora.gestes import GESTES, GRANDEURS, SOURCES, USAGES

PAYS = {
    "fleuve": {"voisins", "village", "bois", "eau", "eau_vive", "rive", "terre", "herbe", "gibier", "argile", "sec", "aurochs", "sable", "sel"},
    "steppe": {"voisins", "village", "herbe", "gibier", "vent", "chevaux", "chevres", "terre", "silex", "cuivre", "ocre"},
    "cote": {"voisins", "village", "bois", "eau", "rive", "vent", "gibier", "terre", "obsidienne", "chevres", "sable", "argile", "sel"},
    "partout": {"voisins", "village", "bois", "eau", "eau_vive", "rive", "terre", "herbe", "gibier", "argile", "sable", "sel", "vent", "chevaux", "chevres", "cuivre", "etain", "fer", "roche_noire", "rennes"},
}
MATS = {k: iv.matieres_de(p) for k, p in PAYS.items()}
FAUTE = re.compile(r"\b(?:de|le|la|que|se) [aâàeéèêiîoôuûœ]|\b(?:du|au) [aâeéèêiîoôuœ]|\b[dl]'[^aâeéèêiîoôuœhy]|  |[{}|]|\bde les?\b(?! \w+(?:er|ir|re)\b)|\bà les?\b(?! \w+(?:er|ir|re)\b)|\bde des\b", re.I)


@functools.cache
def _suites(n, graine=1):
    """Des chaines tirees au hasard parmi toutes celles que le moteur accepte : bien plus variees que ce qu'un peuple trouve."""
    rng = random.Random(graine)
    out = []
    while len(out) < n:
        ch = (rng.choice(sorted(SOURCES)),)
        for _ in range(rng.randint(1, iv.LONG)):
            suite = [l for l, x in GESTES.items() if iv.rend(ch) in x.prend and l not in ch and iv.droit(ch + (l,))]
            if not suite:
                break
            ch += (rng.choice(suite),)
            usages = [u for u, x in USAGES.items() if iv.rend(ch) in x.prend]
            if usages:
                out.append(iv.Technique(len(out) + 1, rng.choice(usages), ch, quoi=rng.choice(ch[1:]), d_ou=rng.choice(("geste", "source", "moins", "naissance")), ne=len(out)))
    return out[:n]


@functools.cache
def _possibles():
    """Toutes les facons que le moteur laisse naitre, chaque bout avec ses chaines courtes : [(hote, sorte, chaine)]."""
    par, file = {}, [(x,) for x in SOURCES]
    for _ in range(4):
        for ch in file:
            par.setdefault(iv.rend(ch), {})[iv.ordonne(ch)] = 1
        file = [ch + (l,) for ch in file for l, x in GESTES.items() if iv.rend(ch) in x.prend and l not in ch and iv.droit(ch + (l,))]
    return [(h, q, ch) for h, places in iv.HOTES.items() for q in places for ch in par.get(q, ()) if h not in ch and iv._sert(h, q, ch)]


@functools.cache
def _facons(n, graine=2):
    rng = random.Random(graine)
    par = {}
    for t in _suites(4 * n, graine):
        for i in range(1, len(t.chaine) + 1):
            par.setdefault(iv.rend(t.chaine[:i]), []).append(t.chaine[:i])
    places = [(h, q) for h, p in iv.HOTES.items() for q in p if q in par]
    out = []
    for i in range(n):
        h, q = rng.choice(places)
        ch, avant = rng.choice(par[q]), rng.choice([()] + par[q][:200])
        out.append(iv.Facon(i, h, q, ch, avant if avant != ch else (), quoi=ch[-1]))
    return out


def _savoir(**facons):
    s = iv.Savoir()
    for hote, places in facons.items():
        s.facons[hote] = {q: iv.Facon(1, hote, q, ch, part=1.0) for q, ch in places.items()}
    return s


BETE = ("*gibier", "suivre", "apprivoiser", "atteler")


def test_chaque_geste_a_ses_mots():
    for l in GESTES:
        assert re.match(r"(le|la|les) \S|l'\S", noms.geste(l)), l
    assert len({noms.geste(l) for l in GESTES}) == len(GESTES)
    assert len({noms.grandeur(g) for g in GRANDEURS}) == len(GRANDEURS)


@pytest.mark.parametrize("terre", [None, *MATS])
def test_courts_et_sans_faute(terre):
    mat = MATS.get(terre)
    for t in _suites(1500):
        x, e = noms.technique(t, None, mat), noms.effet(t, mat)
        assert 0 < len(x) <= 30 and x[0].isupper(), (x, t.chaine)
        assert 0 < len(e) <= 90 and e[0].isupper(), (e, t.chaine)
        assert not FAUTE.search(x) and not FAUTE.search(e), (x, e, t.usage, t.chaine)
    for f in _facons(1500):
        x, e = noms.facon(f, mat), noms.effet(f, mat)
        assert 0 < len(x) <= 36 and x[0].isupper(), (x, f)
        assert 0 < len(e) <= 90 and e[0].isupper(), (e, f)
        assert not FAUTE.search(x) and not FAUTE.search(e), (x, e, f)


def test_les_noms_disent_ce_que_c_est():
    def nom(usage, *ch, s=None, terre="fleuve"):
        return noms.technique(iv.Technique(1, usage, ch), s, MATS[terre])
    assert nom("cultiver", "*sol", "semer", "labourer", s=_savoir(labourer={"force": BETE})) == "Charrue à bœufs"
    assert nom("cultiver", "*sol", "semer", "labourer", s=_savoir(labourer={"piece": ("*main", "tailler")}), terre="steppe") == "Labour à la houe de silex"
    assert nom("cultiver", "*sol", "semer", "arroser") == "Champ irrigué"
    assert nom("garder", "*bras", "dresser", "engranger", s=_savoir(engranger={"signe": ("*main", "modeler", "sceller")})) == "Grenier scellé de pierre"
    assert nom("proteger", "*main", "charpente") == "Rempart de bois"  # la tour de guet est un batiment du jeu
    assert nom("frapper", "*main", "tailler", "plier", terre="steppe") == "Arc à flèches de silex"
    assert nom("frapper", "*main", "tailler", "plier", terre="cote") == "Arc à flèches d'obsidienne"
    assert nom("porter", "*gibier", "suivre", "apprivoiser", "atteler", "trainer", "rouler", terre="steppe") == "Chariot à chevaux"
    assert nom("porter", "*feu", "vapeur", "regler_seul", "trainer", "rouler") == "Chariot automatique"
    # Un meme geste, deux usages, deux mots.
    assert len({nom(u, "*voix", "jurer", "part_due") for u in ("echanger", "accorder", "croire", "proteger")}) == 4


def test_les_facons_disent_ce_qui_change():
    m = MATS["fleuve"]
    f = iv.Facon(1, "labourer", "force", BETE, ("*bras", "corvee"), quoi="atteler")
    assert noms.facon(f, m) == "Bœufs attelés à la charrue"
    assert noms.effet(f, m) == "On laboure la terre avec des bœufs attelés ; avant : labour à plusieurs"
    assert noms.facon(iv.Facon(1, "garder", "signe", ("*main", "modeler", "sceller")), m) == "Sceaux sur les jarres"
    assert noms.facon(iv.Facon(1, "frapper", "bete", ("*gibier", "suivre", "apprivoiser", "monter")), MATS["steppe"]) == "Cavalerie"


def test_une_liste_n_a_jamais_deux_fois_le_meme_nom():
    lot = list(_suites(400, 5))
    lot += [iv.Technique(1000 + i, t.usage, t.chaine, ne=900) for i, t in enumerate(lot[:40])]  # la meme chaine, oubliee puis retrouvee
    a, b, c, d = "affourager", "parquer", "choisir", "apprivoiser"
    lot += [iv.Technique(2000 + i, "elever", ("*gibier", "suivre") + x, ne=i) for i, x in enumerate(((a, b), (b, a), (a, b, c), (b, a, c), (a, c, b), (c, a, b), (d, a, b), (d, b, a)))]
    for m in (None, MATS["steppe"]):
        x = noms.distingue(lot, None, m)
        assert len({n.casefold() for n in x}) == len(lot) and all(0 < len(n) <= 30 for n in x)
        assert not any("(" in n for n in x)
        assert x == noms.distingue(lot, None, m)
    assert noms.distingue([]) == []


def test_la_simulation_sans_pygame():
    code = "import sys; import src.kora.noms; sys.exit('pygame' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode == 0


def test_les_moyens_se_disent_comme_on_parle():
    """Une entente, une trace, une bete : « Impôt pour la chasse » ne disait rien (vu en jouant, 2026-12-29)."""
    m = MATS["fleuve"]

    def nom(hote, sorte, *ch):
        return noms.facon(iv.Facon(1, hote, sorte, ch, (), quoi=ch[-1]), m)
    assert nom("chasser", "accord", "voix", "jurer", "part_due") == "Grande chasse obligatoire"
    assert nom("retenir", "accord", "voix", "garder_feu") == "Enseignement autour du feu"
    assert nom("cultiver", "accord", "voix", "donner_betes") == "Travail des champs payé en bêtes"
    assert nom("echanger", "signe", "voix", "reciter") == "Mémoire des dettes"
    assert nom("pecher", "signe", "voix", "guetter_ciel") == "Pêche selon la lune"


def test_ce_qui_ne_remplit_pas_une_place():
    """On ne gere pas un grenier en lisant le ciel ; un couteau n'aide pas une assemblee, une belle lame polie s'offre."""
    assert not iv._sert("engranger", "signe", ("ciel", "guetter_ciel")) and iv._sert("engranger", "signe", ("ciel", "guetter_ciel", "compter"))
    assert not iv._sert("accorder", "piece", ("*main", "tailler")) and iv._sert("accorder", "piece", ("*main", "tailler", "polir"))


def test_chaque_facon_possible_a_un_vrai_nom():
    """« Lames de pierre » dans les champs, « Vivres séchés » pour l'accord : le nom dit ce que les gens font (le joueur neuf, 2026-12-29)."""
    nus = {noms._haut(noms._dit(m.chose, m.genre, MATS["fleuve"])) for m in noms.MOTS.values()} | {"Lames de pierre", "Vivres séchés", "Peaux raclées", "Selles de peaux", "Tentes au relais"}
    vus = {}
    for h, q, ch in _possibles():
        f = iv.Facon(1, h, q, ch, (), quoi=ch[-1])
        x, e = noms.facon(f, MATS["fleuve"]), noms.effet(f, MATS["fleuve"])
        assert len(x) <= 36 and len(e) <= 90, (x, e, h, q, ch)
        assert not FAUTE.search(x) and not FAUTE.search(e), (x, e, h, q, ch)
        assert x not in nus, (x, e, h, q, ch)
        assert not x.endswith(("…", "...", " à", " de", " en", " et")) and not e.endswith(("…", "...", " à", " de", " en")), (x, e, h, q, ch)
        vus.setdefault((x, h), set()).add((q, ch[-1] if q != "vase" else ""))
    assert len({x for x, _h in vus}) > 900
    # Un meme nom, sous un meme geste, ne couvre jamais deux places.
    assert not {k: v for k, v in vus.items() if len({q for q, _l in v}) > 1}


def test_ce_qui_ne_peut_pas_servir_ne_nait_pas():
    """Une regle par famille : « Paniers pour fondre le métal », « Moulin sous le chariot », « Lecture du ciel pour l'impôt », « Chantier à bras »."""
    bouts = {}
    for h, q, ch in _possibles():
        bouts.setdefault((h, q), set()).add(ch[-1])
    non = {
        ("fondre", "vase"): "panier|outre|evider|cercler", ("bouillir", "vase"): "evider|cercler", ("teindre", "vase"): "panier", ("coudre", "fil"): "nouer", ("plier", "fil"): "nouer",
        ("coudre", "piece"): "tailler", ("border", "piece"): "os_pointe", ("rigole", "piece"): "denteler", ("four", "ouvrage"): "tente|charpente|pieux", ("part_due", "signe"): "guetter_ciel|feux",
        ("ramer", "accord"): "garder_feu", ("rouler", "tour"): "pale|aile", ("marteler", "force"): "atteler|treuil|*bras", ("garder", "chaud"): "souffler", ("part_due", "vivres"): "froid", ("greer", "toile"): "fouler",
    }
    for k, x in non.items():
        assert bouts[k] and not bouts[k] & set(x.split("|")), (k, bouts[k] & set(x.split("|")))
    assert not any(ch == ("*bras",) for _h, _q, ch in _possibles())
    # Un arc a corne ne va pas a l'eau ; et chaque place garde plus d'une facon de se remplir, sauf ce qui n'en a qu'une par nature.
    assert "lamer" in iv.PAS_POUR["pecher"]
    seuls = {k for k in ((h, q) for h, p in iv.HOTES.items() for q in p) if len(bouts.get(k, ())) < 2}
    assert {q for _h, q in seuls} <= {"lumiere", "siege", "toile", "bete", "piece"} and len(seuls) <= 10, seuls


def test_la_phrase_dit_a_quoi_cela_sert():
    """« Peaux raclées » chez les pecheurs, « Voile en feutre » pour l'echange : la phrase rattache la facon au metier ou on la lit."""
    f = iv.Facon(1, "coracle", "peau", ("*gibier", "ecorcher"), (), usage="pecher", quoi="ecorcher")
    assert "pêche" in noms.effet(f, MATS["fleuve"]) or "barque" in noms.effet(f, MATS["fleuve"]), noms.effet(f, MATS["fleuve"])


def test_un_rang_plutot_qu_un_nom_vide():
    """Beaucoup de freres : « Pot, 6e recette », « Long javelot de chasse à » ne disaient pas ce que c'est."""
    for u, ch in (("chasser", ("*main", "tailler", "emmancher", "lancer", "propulser")), ("garder", ("*bras", "dresser", "engranger", "bouillir")), ("accorder", ("*voix", "tirer_sort")), ("porter", ("*gibier", "suivre", "apprivoiser", "bater"))):
        lot = noms.distingue([iv.Technique(i, u, ch) for i in range(9)], None, MATS["steppe"])
        assert len(set(lot)) == 9 and len({x.split(" ")[0].strip(",") for x in lot}) == 1, lot
        assert not any(x.endswith((" à", " de", " en", " et")) or "|" in x or x.startswith(("Pot", "Tour de")) for x in lot), lot


def test_deux_remparts_pareils_disent_qui_les_fait():
    """« Rempart de bois, 11e modèle » : seuls changeaient les gens qui le batissaient ; leur nom le dit avant de compter."""
    ch = [("*voix", "jurer", "corvee", "pieux", "charpente")] + [("*voix", "jurer", l, "corvee", "pieux", "charpente") for l in ("juger", "confrerie", "sacrer", "voter")]
    lot = noms.distingue([iv.Technique(i, "proteger", x) for i, x in enumerate(ch)], None, MATS["fleuve"])
    assert {"Rempart de bois des confréries", "Rempart de bois voulu par tous", "Rempart de bois du chef sacré"} <= set(lot), lot


def test_des_maitres_de_ce_que_l_on_fait_encore():
    """« Les maîtres du radeau et du balancier », chez des pecheurs en pirogue (le septieme joueur neuf)."""
    assert noms.specialite("radeau+coque+balancier") == "Les maîtres de la pirogue et du balancier"
    assert noms.specialite("radeau+coque") == "Les maîtres de la pirogue"


def test_la_deuxieme_du_meme_nom_est_nouvelle_pas_datee():
    """« Lecture de l'eau de l'an 25 », « Barrage à poissons de l'an 44 » : trois joueurs neufs l'ont dit absurde (2026-12-30)."""
    vieux = iv.Technique(1, "elever", ("*gibier", "suivre", "parquer"), ne=1, nom="Enclos à bœufs")
    neuf = iv.Technique(2, "elever", ("*gibier", "suivre", "apprivoiser", "parquer"), ne=400)
    nom = noms.distingue([vieux, neuf], None, {"bete_mat": (1.0, "bœufs")}, lambda d: 16)[-1]
    assert nom != vieux.nom and "de l'an" not in nom, nom
    noms_ = [next(x for x in noms._separe(iv.Technique(3, u, ch, ne=9), vieux, None, {}, lambda d: 9) if x and x.startswith("Nouve")) for u, ch in (("elever", ("*gibier", "suivre", "parquer")), ("chasser", ("*main", "tailler", "plier")), ("porter", ("*bras", "radeau", "coque")))]
    assert noms_[0].startswith("Nouvel enclos") and noms_[1].startswith("Nouvel arc") and noms_[2].startswith("Nouvelle pirogue"), noms_
