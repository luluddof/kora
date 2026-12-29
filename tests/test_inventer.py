"""Le moteur de l'arbre qui pousse (src/kora/inventer.py) : des regles, pas une liste."""
import json
import random

import pytest

from src.kora import inventer as iv
from src.kora.gestes import APRES, GESTES, SOURCES, USAGES
from tools.essai_universel import AN, PLUS, TERRES, direction


def vie(terre: str, dire: str, graine: int, ans: int = 12, n0: int = 60, n1: int = 200):
    pays = frozenset(TERRES[terre])
    s, d = iv.Savoir(), direction(dire, pays)
    rng = random.Random(f"{terre}:{dire}:{graine}")
    c = iv.Contexte(n0, d, pays, iv.matieres_de(pays))
    iv.origine(s, c)
    faits = []
    for m in range(1, ans * AN + 1):
        n = n0 + (n1 - n0) * m / (ans * AN)
        c = c._replace(gens=n, vie=iv.vie_de(d, n))
        faits += [(m, g, x.n) for g, x in iv.quinzaine(s, c, rng, m)]
    return s, c, faits


@pytest.fixture(scope="module")
def mondes():
    return {(t, d): vie(t, d, 1) for t in list(TERRES)[:3] for d in list(PLUS)[:3]}


def test_la_meme_graine_redonne_la_meme_histoire():
    t, d = list(TERRES)[0], list(PLUS)[0]
    a, b = vie(t, d, 7, ans=4), vie(t, d, 7, ans=4)
    assert a[0] == b[0] and a[2] == b[2]


def test_les_chaines_se_tiennent(mondes):
    """Chaque geste prend ce que donne le precedent ; jamais deux fois le meme ; la derniere etape rend ce que le metier demande."""
    for s, c, _f in mondes.values():
        for t in s.techniques:
            assert t.chaine[0] in SOURCES and len(t.chaine) <= iv.LONG + 1
            assert len(set(t.chaine)) == len(t.chaine), t.chaine
            assert iv.rend(t.chaine) in USAGES[t.usage].prend, t.chaine
            q = SOURCES[t.chaine[0]].sort
            for l in t.chaine[1:]:
                assert q in GESTES[l].prend, (t.chaine, l)
                q = GESTES[l].rend


def test_un_geste_ne_vient_pas_avant_ce_qu_il_demande(mondes):
    for s, _c, _f in mondes.values():
        for t in s.techniques:
            for k, l in enumerate(t.chaine):
                if l in APRES:
                    assert set(APRES[l]) & set(t.chaine[:k]), (l, t.chaine)


def test_les_parts_d_un_metier_font_un(mondes):
    for s, _c, _f in mondes.values():
        for u in USAGES:
            lot = [t.part for t in s.techniques if t.usage == u and not t.morte]
            if lot:
                assert 0.999 < sum(lot) < 1.0 + 3 * iv.NEUVE, (u, lot)  # une idee du jour s'ajoute, le pas suivant remet a un


def test_des_directions_differentes_donnent_des_arbres_differents(mondes):
    terres = {t for t, _d in mondes}
    for terre in terres:
        arbres = [{x.chaine for x in s.techniques if x.ne > 0} for (t, _d), (s, _c, _f) in mondes.items() if t == terre]
        for i, a in enumerate(arbres):
            for b in arbres[i + 1:]:
                assert len(a & b) < 0.7 * len(a | b)


def test_la_sauvegarde_rend_le_meme_arbre(mondes):
    for s, _c, _f in mondes.values():
        assert iv.de_json(json.loads(json.dumps(iv.en_json(s)))) == s


def test_copier_ne_touche_pas_l_original(mondes):
    s, c, _f = next(iter(mondes.values()))
    avant = json.dumps(iv.en_json(s), sort_keys=True)
    z = iv.copie(s)
    rng = random.Random(3)
    for m in range(1000, 1026):
        iv.quinzaine(z, c, rng, m)
    assert json.dumps(iv.en_json(s), sort_keys=True) == avant


def test_ce_qu_une_invention_change_ne_touche_pas_l_arbre(mondes):
    s, c, _f = next(iter(mondes.values()))
    avant = json.dumps(iv.en_json(s), sort_keys=True)
    neuves = [t for t in s.techniques if t.ne > 0 and not t.morte]
    assert neuves
    assert any(iv.change(s, c, t) for t in neuves)
    assert json.dumps(iv.en_json(s), sort_keys=True) == avant


def test_les_generations(mondes):
    """Un geste bien connu se refait meilleur : ses generations se suivent, dans la main de gens qui le font, et valent quelque chose."""
    vues = 0
    for s, c, _f in mondes.values():
        for l, lot in s.refaits.items():
            assert [x.gen for x in lot] == list(range(2, len(lot) + 2)) and s.maitrise.get(l, 0.0) > 0
            assert all(x.trait in iv.TRAITS and x.geste == l for x in lot)
            z = iv.copie(s)
            del z.refaits[l]
            assert iv._seul(s, c, l) > iv._seul(z, c, l)
            assert s.refaits[l] is lot  # la copie n'a pas touche l'original
            vues += len(lot)
    assert vues >= len(mondes)


def test_plusieurs_generations_ouvrent_un_chemin():
    """Refaire un geste pousse plus loin la grandeur qu'il donne : ce qui etait hors d'atteinte s'approche."""
    s = iv.Savoir(maitrise={"polir": 3.0})
    avant = iv.grandeurs(s)["fin"]
    s.refaits["polir"] = [iv.Generation(k, "polir", k + 1, "precis", "chasser", k) for k in range(1, 5)]
    assert iv.grandeurs(s)["fin"] > 1.3 * avant
