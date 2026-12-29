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
FAUTE = re.compile(r"\b(?:de|le|la|que|se) [aâàeéèêiîoôuûœ]|\b(?:du|au) [aâeéèêiîoôuœ]|\b[dl]'[^aâeéèêiîoôuœhy]|  |[{}|]|\b(?:de|à) les?\b|\bde des\b", re.I)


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
    assert nom("vetir", "*feu", "souffler", "four") == "Four à soufflet"
    assert nom("frapper", "*main", "tailler", "plier", terre="steppe") == "Arc à flèches de silex"
    assert nom("frapper", "*main", "tailler", "plier", terre="cote") == "Arc à flèches d'obsidienne"
    assert nom("porter", "*gibier", "suivre", "apprivoiser", "atteler", "trainer", "rouler", terre="steppe") == "Chariot à chevaux apprivoisés"
    assert nom("porter", "*feu", "vapeur", "regler_seul", "trainer", "rouler") == "Chariot automatique"
    # Un meme geste, deux usages, deux mots.
    assert len({nom(u, "*voix", "jurer", "part_due") for u in ("echanger", "accorder", "croire", "proteger")}) == 4


def test_les_facons_disent_ce_qui_change():
    m = MATS["fleuve"]
    f = iv.Facon(1, "labourer", "force", BETE, ("*bras",), quoi="atteler")
    assert noms.facon(f, m) == "Bœufs attelés à la charrue"
    assert noms.effet(f, m) == "On laboure la terre avec des bœufs attelés, au lieu des bras"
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
    assert nom("pecher", "signe", "voix", "guetter_ciel") == "Pêche selon le ciel"


def test_ce_qui_ne_remplit_pas_une_place():
    """On ne gere pas un grenier en lisant le ciel ; un couteau n'aide pas une assemblee, une belle lame polie s'offre."""
    assert not iv._sert("engranger", "signe", ("ciel", "guetter_ciel")) and iv._sert("engranger", "signe", ("ciel", "guetter_ciel", "compter"))
    assert not iv._sert("accorder", "piece", ("*main", "tailler")) and iv._sert("accorder", "piece", ("*main", "tailler", "polir"))
