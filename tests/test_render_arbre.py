"""L'ecran Savoirs quand l'arbre pousse tout seul (src/kora/render_arbre.py) : il se lit a tous les ages, chaque invention se clique,
aucun texte n'en couvre un autre, son seul ordre est « encourager », et l'ancien ecran reste quand l'arbre est eteint."""
import copy
import dataclasses
import os
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.kora import app, arbre, arbre_lu, commands, fenetres, inventer as iv, learning, objectifs, partie, partie_carte, planets, render_arbre, sim, tech, theme
from src.kora.gestes import GESTES, USAGES
from src.kora.layout import side_hit
from src.kora.render import Renderer
from src.kora.theme import C

pytestmark = pytest.mark.planete_simple

TAILLES = [(1536, 864), (1920, 1080), (1280, 720)]


def _partie(ans: float = 0, graine: int = 11, vivant: bool = True):
    """Une partie neuve ; puis ses arbres seuls vieillissent (le monde, lui, attend : c'est l'ecran que l'on juge ici)."""
    st = sim.new_game(planets.load("ondesie"), setup={"seed": graine, "vivant": vivant})
    gens = [t for t in st.tribes.values() if t.savoir is not None][:4]
    if st.tribes[1] not in gens and vivant:
        gens.append(st.tribes[1])
    for _ in range(round(26 * ans)):
        for _s in range(arbre.PAS):
            st.clock.advance_week()
            st.tick_count += 1
        for t in gens:
            arbre.avancer(st, t)
    st.clock.paused = True
    return st


@pytest.fixture(scope="module", params=[0, 1, 5, 15], ids=lambda a: f"an{a}")
def agee(request):
    return _partie(request.param)


@pytest.fixture
def pose(monkeypatch):
    """dessine(st, taille, pick, cam) : l'ecran Savoirs dessine ; la souris loin."""
    pygame.init()
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (3, 500))

    def dessine(st, taille=TAILLES[0], pick=None, cam=None, tab="arbre", de=None):
        r = Renderer(pygame.display.set_mode(taille))
        fenetres.frame_start(r)
        r.windows = {}
        r.draw_hud(st)
        r.draw_side(st, "savoirs", tech_pick=pick, ui={"tech_tab": tab, "tech_cam": cam, "arbre_de": de})
        return r, r.side_hits["tech"]
    return dessine


def _coupe(rc, clip):
    x, y = max(rc[0], clip[0]), max(rc[1], clip[1])
    return x, y, min(rc[0] + rc[2], clip[0] + clip[2]) - x, min(rc[1] + rc[3], clip[1] + clip[3]) - y


def _touchent(a, b) -> bool:
    return min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]) > 1 and min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]) > 5


@pytest.fixture
def textes(monkeypatch):
    """Tout ce que l'ecran ecrit, sauf les noms de la toile : [(la surface, le texte, son rectangle visible)]."""
    lot = []
    vrai = render_arbre._ecrit

    def ecrit(surf, f, s, color, x, y, w=None, droite=False, bulles=None):
        large = vrai(surf, f, s, color, x, y, w, droite, bulles)
        haut = (render_arbre.theme.font(f) if isinstance(f, str) else f).get_height()
        rc = _coupe((int(x - large) if droite else int(x), int(y), large, haut), surf.get_clip())
        if s.strip() and rc[2] > 0 and rc[3] > 0:
            lot.append((id(surf), s, rc))
        return large
    monkeypatch.setattr(render_arbre, "_ecrit", ecrit)
    return lot


def _rien_ne_se_couvre(lot) -> None:
    for i, (sa, a, ra) in enumerate(lot):
        for sb, b, rb in lot[i + 1:]:
            assert sa != sb or not _touchent(ra, rb), (a, ra, b, rb)


@pytest.mark.parametrize("taille", TAILLES, ids=lambda t: f"{t[0]}x{t[1]}")
def test_l_ecran_se_dessine_a_tous_les_ages(agee, pose, textes, taille):
    r, lay = pose(agee, taille)
    vue = arbre_lu.lire(agee, 1)
    assert lay["arbre"] and [m.id for m in vue.metiers] == list(USAGES) == list(lay["world"]["rangs"])
    hauts = [lay["world"]["rangs"][u][0] for u in USAGES]
    assert hauts == sorted(hauts), "l'ordre des rangees ne change jamais"
    parts = sorted(vue.metiers, key=lambda m: m.part)
    assert lay["world"]["rangs"][parts[-1].id][1] >= lay["world"]["rangs"][parts[0].id][1], "ce qu'ils font beaucoup prend de la place"
    dits = " ".join(s for _f, s, _r in textes)
    for m in vue.metiers:
        assert m.nom[:6] in dits and f"{round(100 * m.part)} %" in dits
    _rien_ne_se_couvre(textes)


@pytest.mark.parametrize("z", [1.0, 1.7, 3.0])
def test_aucun_nom_n_en_touche_un_autre(agee, pose, z):
    _r, lay = pose(agee)
    po = render_arbre._pose(lay["world"], z)
    noms = sorted([*po["noms"].items(), *((-1 - i, rc) for i, (rc, _mot, _n) in enumerate(po["metiers"]))])
    for i, (n, a) in enumerate(noms):
        for m, b in noms[i + 1:]:
            assert not render_arbre._touche(a, b), (n, m)
        for m, (x, y, rayon) in po["points"].items():
            assert m == n or m in po["caches"] or not render_arbre._touche(a, (x - rayon, y - rayon, 2 * rayon, 2 * rayon)), (n, m)
    reines = [n for n, nd in lay["world"]["noeuds"].items() if nd.etat == "reine"]
    assert sum(n in po["noms"] for n in reines) >= 0.8 * len(reines), "ce qu'un métier fait surtout se lit sans survol"


def test_de_loin_l_ecran_reste_leger(agee, pose):
    """Trois moyens nommes par rangee au plus, ceux qui changent le plus le metier ; un moyen laisse n'a jamais de nom, et ne se voit que de pres."""
    _r, lay = pose(agee)
    mo, vue = lay["world"], lay["world"]["vue"]
    loin, pres = render_arbre._pose(mo, 1.0), render_arbre._pose(mo, 3.0)
    for m in vue.metiers:
        moyens = [vue.noeuds[n] for n in m.noeuds if vue.noeuds[n].genre != "filiere"]
        assert sum(nd.n in loin["noms"] for nd in moyens) <= 3, m.nom
        for nd in moyens:
            if nd.etat == "abandonnee":
                assert nd.n not in loin["noms"] and nd.n not in pres["noms"]
                assert render_arbre._cache(nd, 1.0) and not render_arbre._cache(nd, 3.0)
    assert len(pres["noms"]) >= len(loin["noms"]), "de près, davantage de noms"
    # Un joueur neuf devant 84 inventions : « une trentaine de points sans nom ». Ce qui ne sert plus, ou pas encore, se nomme ou attend le zoom.
    assert not pres["caches"], "de près, tout se voit"
    portent = {mo["porte"].get(n) for n, nd in vue.noeuds.items() if nd.genre != "filiere" and nd.etat == "vive"}
    for n, nd in vue.noeuds.items():
        if nd.etat in ("essai", "abandonnee") and n not in portent:
            assert (n in loin["noms"]) != (n in loin["caches"]), nd.nom


def _nd(n: int, **k):
    return dataclasses.replace(arbre_lu.Noeud(n, "filiere", "chasser", "Arc", "on tire", 1, "vive", 0.5, 1, 0, 0, False, []), **k)


def test_une_chose_reprise_tient_sur_une_ligne(agee):
    """« Voile en peaux cousues » abandonnee puis reprise quatre fois : une invention, ses reprises ; jamais deux points de meme nom."""
    fois = [SimpleNamespace(n=k, ne=ne, morte=fin, nom=nom) for k, ne, fin, nom in ((1, 10, 20, "voile"), (2, 20, 26, "voile"), (3, 22, 0, "rame"), (4, 40, 0, "voile"), (5, 50, 0, "voile"))]
    lignees = arbre_lu._lignees(fois, lambda x: x.nom, lambda x: x.morte)
    assert [[x.n for x in xs] for xs in lignees] == [[3], [1, 2, 4], [5]], "deux que l'on fait en même temps restent deux"
    assert len(arbre_lu._reprises(agee, lignees[1], lambda x: x.morte)) == 1, "laissée et refaite le même jour, elle ne s'est pas arrêtée"
    for t in agee.tribes:
        if (vue := arbre_lu.lire(agee, t)) is not None:
            for m in vue.metiers:
                noms = [vue.noeuds[n].nom for n in m.noeuds if vue.noeuds[n].genre != "filiere"]
                assert len(noms) == len(set(noms)), (m.nom, sorted(noms))
            for n, montre in vue.une.items():
                assert montre in vue.noeuds and arbre_lu.detail(agee, t, montre).noeud.n == montre
    assert render_arbre._reprise(_nd(1, quand=5.0, reprises=[(8.2, 11.4)])) == "laissée l'an 8, reprise l'an 11"
    assert render_arbre._reprise(_nd(1, quand=5.0, reprises=[(8.2, 11.4), (12.0, 33.9)])) == "reprise 2 fois, la dernière l'an 33"


def test_ce_qui_sert_encore_ne_se_dessine_pas_mort(agee):
    """« La branche finit par une croix, la fiche dit : 100 % du metier s'en sert » (le deuxieme joueur neuf, 2026-12-29)."""
    pygame.init()
    for t in agee.tribes:
        vue = arbre_lu.lire(agee, t)
        if vue is None:
            continue
        render_arbre._GARDE.pop("monde", None)
        mo = render_arbre.monde(vue, 930, 500)
        po = render_arbre._pose(mo, 1.0)
        po["zx"] = 1.0
        for n, nd in vue.noeuds.items():
            h = mo["porte"].get(n)
            if h and nd.etat in ("vive", "essai"):
                assert render_arbre.bout(mo, po, h) >= mo["x_jour"] - 1, (nd.nom, vue.noeuds[h].nom)
        assert all(vue.noeuds[h].fin for h in mo["suite"])
        # Ce qu'une invention exigeait se lit une fois, la ou cela sert (« Foin du pre engraisse », range dans les defenses).
        muets = [nd.nom for nd in vue.noeuds.values() if nd.genre != "filiere" and not nd.effet]
        assert not set(muets) & {nd.nom for nd in vue.noeuds.values() if nd.genre != "filiere" and nd.effet}, muets
    render_arbre._GARDE.pop("monde", None)


def test_des_efforts_pas_des_mains(agee, pose, textes):
    """« Peche 8 %, et personne ne peche au village » : ce nombre est la part des EFFORTS ; et la bulle dit ce qu'ils rendent."""
    render_arbre.forget()
    pose(agee)
    dits = [s for _f, s, _r in textes]
    assert "À quoi vos gens s'appliquent" in dits and "la part des efforts" in dits and any(s.startswith("Vos gens s'appliquent surtout à : ") for s in dits)
    m = dataclasses.replace(arbre_lu.lire(agee, 1).metiers[3], part=0.15, avant=0.12, soin=1.35, ordinaire=0.06)
    lignes = [t for t, *_ in render_arbre.bulle_metier(m)]
    assert lignes[1] == "15 % de vos efforts (un peuple ordinaire : 6 %) : vos gens y donnent plus que lui, ce métier rend plus" and lignes[2] == f"C'était 12 % {m.depuis}."
    assert render_arbre.bulle_metier(dataclasses.replace(m, soin=0.8), eux=True)[1][0].endswith("de leurs efforts (un peuple ordinaire : 6 %) : ils y donnent moins que lui, ce métier rend moins")
    assert render_arbre.bulle_metier(dataclasses.replace(m, soin=1.03))[1][0] == "15 % de vos efforts"
    assert "(un peuple qui a des champs : 6 %)" in render_arbre.bulle_metier(dataclasses.replace(m, id="cultiver"))[1][0]
    assert not any("mains" in t for x in (m, dataclasses.replace(m, encourage=True)) for t, *_ in render_arbre.bulle_feu(x) + render_arbre.bulle_metier(x))


@pytest.mark.parametrize("nom", ["Étrangers adoptés sur serment", "Écriture gravée", "Pêche groupée"])
def test_un_lien_ne_mange_pas_son_nom(agee, nom):
    """Les liens en « É » descendaient de deux pixels, et leur trait leur mangeait le bas : meme ligne que les autres, trait dessous, boite entiere."""
    pygame.init()
    pygame.display.set_mode((400, 100))
    vue, boites = SimpleNamespace(noeuds={1: _nd(1, nom=nom)}, metiers=arbre_lu.lire(agee, 1).metiers), {"liens": [], "bulles": []}
    surf = pygame.Surface((400, 60))
    render_arbre._lien(surf, vue, 1, 10, 20, 380, boites, (255, 255, 255))
    f = theme.font("mini_gras")
    encre = f.render(nom, True, (255, 255, 255)).get_bounding_rect()
    (x, y, w, h), _clic = boites["liens"][0]
    haut = 20 - theme.monte(f, nom) + encre.top
    trait = next(b for b in range(59, 0, -1) if surf.get_at((12, b))[:3] != (0, 0, 0))
    assert y <= haut and trait < y + h and x <= 10 + encre.left and w >= encre.w
    assert haut + encre.bottom - encre.top <= trait + 1, "le trait passe sous les lettres"
    nu, dit = (f.render(s, True, (255, 255, 255)).get_bounding_rect().bottom - theme.monte(f, s) for s in ("Etg", "Étg"))
    assert nu == dit, "la même ligne, avec ou sans accent"


def test_la_facon_principale_a_toujours_un_nom(agee, pose):
    """Ce qu'un metier fait surtout se lit de loin, meme serre entre deux losanges (Manteau de peau, 2026-12-29)."""
    _r, lay = pose(agee)
    vue, noms = lay["world"]["vue"], render_arbre._pose(lay["world"], 1.0)["noms"]
    for nd in vue.noeuds.values():
        assert nd.etat != "reine" or nd.genre != "filiere" or nd.n in noms, (nd.metier, nd.nom)


def test_son_point_sorti_a_gauche_la_facon_principale_garde_son_nom(agee, pose):
    """Le troisieme joueur neuf (2026-12-29) : « la ligne principale n'a plus de nom », douze ans apres son invention. Ou que l'on glisse."""
    _r, lay = pose(agee)
    mo, (cx, cy, z) = lay["world"], lay["cam"]
    noms = render_arbre._pose(mo, z)["noms"]
    for k in range(9):
        ox = k / 8 * max(0.0, mo["size"][0] - lay["view"][2] / z)
        la = {**lay, "cam": (ox, cy, z)}
        coins = render_arbre.epingles(la)
        for n, nd in mo["noeuds"].items():
            if nd.etat == "reine" and nd.genre == "filiere" and mo["places"][n][0] < ox:
                assert n in coins or n in noms and noms[n][0] >= ox * z - 1, (nd.nom, ox)
        rects = list(coins.values())
        assert not any(render_arbre._touche(a, b) for i, a in enumerate(rects) for b in rects[i + 1:])


@pytest.mark.parametrize("taille", [(1536, 864), (1280, 720)], ids=lambda t: f"{t[0]}x{t[1]}")
def test_un_nom_touche_son_point_et_un_point_sans_nom_est_un_grain(agee, pose, taille):
    """Le joueur neuf (2026-12-29) : « beaucoup de points sans nom, noms poses loin de leur point ou a cheval sur deux lignes »."""
    _r, lay = pose(agee, taille)
    mo = lay["world"]
    po, lot = render_arbre._pose(mo, 1.0), mo["noeuds"]
    po["zx"] = 1.0
    nommes = [po["points"][n][2] for n in po["noms"]]
    for n, (x, y, r) in po["points"].items():
        if n in po["caches"]:
            continue
        reine = lot[n].etat == "reine" and lot[n].genre == "filiere"
        assert (n in po["muets"]) == (n not in po["noms"] and not reine)
        reine = reine or lot[n].genre == "filiere" and lot[n] == arbre_lu.derniere(mo["vue"])  # la derniere invention aussi se nomme, plus loin sur sa branche s'il le faut
        if n in po["muets"]:
            assert r < min(nommes), "un point sans nom est plus petit que tout point nomme"
        elif n in po["noms"]:
            a, b, w, h = po["noms"][n]
            loin = max(a - x, x - a - w, 0, max(b - y, y - b - h, 0)) - r
            assert loin <= 6 or reine and b < y < b + h, (lot[n].nom, loin)  # loin de son point : la facon principale seulement, sur sa branche
            for o in lot.values():
                yo = po["points"][o.n][1]
                if not reine and o.genre == "filiere" and abs(yo - y) > 1 and po["points"][o.n][0] < a + w and a < render_arbre.bout(mo, po, o.n):
                    assert not b + 1 < yo < b + h - 1, (lot[n].nom, "a cheval sur", o.nom)


def test_un_nombre_qui_bouge_a_sa_fleche_et_sa_raison(agee, pose, monkeypatch):
    """« Mes nombres baissent sans un mot » : une fleche a cote du nombre (rouge si c'est moins bien), la valeur d'avant et la cause au survol."""
    vraie, vues = arbre_lu.lire(agee, 1), []
    metiers = [dataclasses.replace(m, sens=0) for m in vraie.metiers]
    metiers[8] = dataclasses.replace(metiers[8], effet="force au combat +47 %", sens=-1, hier="+66 %", cause="moins de mains y travaillent")
    metiers[4] = dataclasses.replace(metiers[4], effet="semaines de réserve +4", sens=1, hier="+2", cause="")
    metiers[2] = dataclasses.replace(metiers[2], effet="", sens=0)
    monkeypatch.setattr(arbre_lu, "lire", lambda *_a, vue=dataclasses.replace(vraie, metiers=metiers): vue)
    monkeypatch.setattr(render_arbre.theme, "_arrow", lambda _s, x, y, haut, col: vues.append((x, y, haut, col)))
    _r, lay = pose(agee)
    droite = [(haut, col) for x, y, haut, col in vues if x >= lay["droite"][0] - lay["box"][0] and y > 60]  # (la barre du haut a les siennes)
    assert sorted(droite) == [(False, C.mauvais), (True, C.bon)]
    dits = [t for t, *_ in render_arbre.bulle_metier(metiers[8])]
    quand = metiers[4].depuis[:1].upper() + metiers[4].depuis[1:]
    assert f"{quand} : +66 %. Ce qui a changé : moins de mains y travaillent." in dits[:4]
    assert f"{quand} : +2." in [t for t, *_ in render_arbre.bulle_metier(metiers[4])]
    assert "Vos gens n'y font pas mieux, aujourd'hui, que n'importe quel peuple." in [t for t, *_ in render_arbre.bulle_metier(metiers[2])]


def test_le_compte_du_titre_est_simple(agee):
    vue = arbre_lu.lire(agee, 1)
    vives = sum(1 for n in vue.noeuds.values() if n.quand > 0 and n.etat != "abandonnee")
    s = render_arbre.compte(vue)
    assert (s == "Aucune invention encore") if not any(n.quand > 0 for n in vue.noeuds.values()) else s.startswith(f"{vives} invention")
    assert "abandonn" not in s and "sans suite" not in s


def test_chaque_invention_se_clique_et_dit_sa_fiche(agee, pose, textes):
    r, lay = pose(agee)
    (vx, vy, _vw, _vh), (cx, cy, z) = lay["view"], lay["cam"]
    po = render_arbre._pose(lay["world"], z)
    noeuds = arbre_lu.lire(agee, 1).noeuds
    points = {n: p for n, p in po["points"].items() if n not in po["caches"]}
    vus = {n: (vx + x - cx * z, vy + y - cy * render_arbre.zy(z)) for n, (x, y, _r) in points.items()}
    vus = {n: p for n, p in vus.items() if vx <= p[0] < vx + lay["view"][2] and vy <= p[1] < vy + lay["view"][3]}
    assert len(vus) == len(points) and {n for n, nd in noeuds.items() if not render_arbre._discret(nd, z)} <= set(points), "de loin, l'arbre entier tient dans la vue"
    for n, p in vus.items():
        assert render_arbre.sous(lay, *p) == n
        assert side_hit(r.side_hits, *p) == "tview"
    for n in list(vus)[:: max(1, len(vus) // 12)]:
        textes.clear()
        r, lay = pose(agee, pick=f"noeud:{n}")
        assert any(arbre_lu.lire(agee, 1).noeuds[n].nom[:12] in s for _f, s, _r in textes)
        _rien_ne_se_couvre(textes)


def test_le_premier_jour_dit_quoi_faire(pose, textes):
    pose(_partie(0))
    dits = " ".join(s for _f, s, _r in textes)
    assert "Aucune invention encore" in dits and "Rien de neuf encore." in dits
    assert "Ce qui approche" in dits or "CE QUI APPROCHE" in dits.upper()


def test_la_fiche_du_tutoriel_ne_pousse_pas_le_conseil_sur_les_noms(monkeypatch):
    """La fiche du tutoriel retrecit la vue : la carte « Rien de neuf encore » se serre a cote des noms, ou se tait."""
    pygame.init()
    ecran = pygame.display.set_mode(TAILLES[0])
    st, cartes = _partie(0), []
    monkeypatch.setattr(render_arbre.theme, "panel", lambda _s, rc, *_a: cartes.append(rc))
    for cote in (0, 300, 422, 600):
        cartes.clear()
        lay = render_arbre.panneau(st, *TAILLES[0], 70, None, "arbre", cote)
        render_arbre._conseil(ecran, lay, 0, 0)
        (vx, vy, vw, _vh), (cx, cy, z) = lay["view"], lay["cam"]
        noms = [(vx + x - cx * z, vy + y - cy * z, w, h) for x, y, w, h in render_arbre._pose(lay["world"], z)["noms"].values()]
        assert cote or cartes
        for rc in cartes:
            assert rc[0] + rc[2] <= vx + vw and not any(_touchent(rc, n) for n in noms), (cote, rc)


def test_un_savoir_d_avant_dit_ce_qui_le_donne(agee, pose, textes):
    """Une fiche du jeu renvoie a « Poterie » : l'arbre dit les gestes qui la donnent, et rien ne s'apprend."""
    r, _lay = pose(agee, pick="poterie")
    dits = " ".join(s for _f, s, _r in textes)
    assert "La poterie cuite" in dits and "Poterie " not in dits  # jamais le nom d'une deuxieme liste
    assert not any(k.startswith(("learn", "tnode")) for k in r.side_hits["items"])


def test_l_ancien_ecran_reste_quand_l_arbre_est_eteint(pose):
    r, lay = pose(_partie(0, vivant=False))
    assert not lay.get("arbre") and render_arbre.barre(_partie(0, vivant=False)) is None


def test_personne_n_etudie_plus(agee):
    """L'ordre « learn » (une vieille touche, un ami en ligne) : refuse, avec une phrase ; rien ne le reclame non plus."""
    for tid in ("poterie", "semis", "feu"):
        assert commands.apply(agee, commands.make(1, "learn", tid))["msg"]
    assert agee.tribes[1].learning is None and not objectifs.research_idle(agee, 1)
    assert "Il faut savoir faire : " in learning.il_faut(agee, "poterie") and "connaître" in learning.il_faut(_partie(0, vivant=False), "poterie")


def test_l_ecran_ne_change_rien_a_la_partie(agee, pose):
    avant = repr(agee.tribes[1].savoir)
    for pick in (None, "noeud:1", "semis"):
        pose(agee, pick=pick)
    pose(agee, tab="nombres")
    assert repr(agee.tribes[1].savoir) == avant


class _Clock:
    def tick(self, fps=0) -> int:
        return 16


def _clic(x, y):
    return [pygame.event.Event(k, pos=(int(x), int(y)), button=1) for k in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP)]


def test_a_la_souris_encourager_cliquer_fermer(monkeypatch, tmp_path):
    """La vraie boucle : T ouvre l'arbre, une flamme encourage (la recliquer l'arrete), un point ouvre sa fiche, le vide la ferme."""
    pygame.init()
    st, taille = _partie(3), (1536, 864)
    renderer = Renderer(pygame.display.set_mode(taille))
    pos = {"xy": (700, 700)}
    vu: list = []

    def va(r, cle):
        x, y, w, h = r.side_hits["items"][cle]
        return _clic(x + w / 2, y + h / 2)

    neuf: list = []  # l'arbre dessine (render_ramure) : sa branche, le metier en grand, sa flamme deux fois, le retour ; puis la frise des annees

    def flamme(r, u):
        x, y, w, h = r.side_hits["items"][f"enc:{u}"]
        return _clic(x + w / 2, y + h / 2)

    def point(r):
        lay = r.side_hits["tech"]
        (vx, vy, _w, _h), (cx, cy, z) = lay["view"], lay["cam"]
        x, y, _r = render_arbre._pose(lay["world"], z)["points"][max(lay["world"]["noeuds"])]
        bas, *reste = _clic(vx + x - cx * z, vy + y - cy * render_arbre.zy(z))
        # La main hesite de cinq pixels en cliquant : c'est un clic, comme sur la carte (partie_carte.CLICK_SLOP), pas un glisser.
        return [bas, pygame.event.Event(pygame.MOUSEMOTION, pos=(bas.pos[0] + 4, bas.pos[1] + 3), rel=(4, 3), buttons=(1, 0, 0)), *reste]

    def retour(r):
        x, y, w, h = r.side_hits["items"]["arbre_liste"]
        return _clic(x + w / 2, y + h / 2)

    pas = iter([
        lambda r: [], lambda r: [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_t, mod=0, unicode="t", scancode=0)], lambda r: [],
        lambda r: va(r, "metier:chasser:t"), lambda r: [],
        lambda r: neuf.append("enc:chasser" in r.side_hits["items"]) or va(r, "enc:chasser"), lambda r: [],
        lambda r: neuf.append(st.tribes[1].encourage) or va(r, "enc:chasser"), lambda r: [],
        lambda r: neuf.append(st.tribes[1].encourage) or va(r, "arbre_liste"), lambda r: [],
        lambda r: neuf.append("metier:chasser:t" in r.side_hits["items"]) or va(r, "ttab:arbre"), lambda r: [],
        lambda r: neuf.append("enc:chasser" in r.side_hits["items"] and "arbre_liste" not in r.side_hits["items"]) or flamme(r, "garder"), lambda r: vu.append(st.tribes[1].encourage) or [],
        lambda r: flamme(r, "porter"), lambda r: vu.append(st.tribes[1].encourage) or [],
        lambda r: flamme(r, "porter"), lambda r: vu.append(st.tribes[1].encourage) or [],
        lambda r: point(r), lambda r: [],
        # Echap ferme la fiche, pas l'ecran ; « Revenir à la liste » aussi (le septieme joueur neuf).
        lambda r: vu.append(any(k == "arbre_liste" for k in r.side_hits["items"])) or [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0, unicode="", scancode=0)], lambda r: [],
        lambda r: vu.append(("ttab:arbre" in r.side_hits["items"], "arbre_liste" in r.side_hits["items"])) or point(r), lambda r: [],
        lambda r: retour(r), lambda r: [],
        lambda r: vu.append(("ttab:arbre" in r.side_hits["items"], "arbre_liste" in r.side_hits["items"])) or [], lambda r: [],
    ])
    ouverte: list = []
    vraie = render_arbre._fiche
    monkeypatch.setattr(render_arbre, "_fiche", lambda *a, **k: ouverte.append(1) or vraie(*a, **k))

    def get(*_a, **_k):
        try:
            ev = next(pas)(renderer) or []
        except StopIteration:
            return [pygame.event.Event(pygame.QUIT)]
        for e in ev:
            if hasattr(e, "pos"):
                pos["xy"] = e.pos
        return ev
    monkeypatch.setattr(pygame.event, "get", get)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: pos["xy"])
    monkeypatch.setattr(partie, "default_save_path", lambda: tmp_path / "kora.json")
    app.play(renderer, _Clock(), app._start_view(st, partie_carte.first_player_band(st), *taille))
    assert neuf == [True, "chasser", "", True, True]
    assert vu[:3] == ["garder", "porter", ""], vu
    assert ouverte, "un clic d'une main qui hésite ouvre la fiche"
    assert vu[3:] == [True, (True, False), (True, False)], vu


def test_la_barre_du_haut_dit_la_derniere_invention(agee):
    nd = render_arbre.barre(agee)
    vue = arbre_lu.lire(agee, 1)
    nees = [x for x in vue.noeuds.values() if x.quand > 0]
    assert (nd is None) == (not nees)
    if nd is not None:
        bulle = render_arbre.barre_bulle(agee)
        assert nd.nom in bulle[0][0] and any("Vos gens s'appliquent surtout à" in l[0] for l in bulle)
    tech.invalidate()


def test_ce_que_le_jeu_va_ouvrir_se_lit_dans_l_arbre(agee, pose):
    """Le joueur neuf (2026-12-29) : sa flamme ouvrait bientot le commerce, et l'arbre n'en disait rien."""
    assert set(arbre.OUVRIRA) <= set(arbre.MARQUES)
    assert not {t for t in arbre.MARQUES if arbre.ouvre_mots(tech.TECHS[t])} - set(arbre.OUVRIRA) - {"reperes", "conte", "semis", "horde", "kourganes"}
    for e in arbre_lu.prochains(agee, 1, 9):
        assert e.marque not in agee.tribes[1].knowledge and e.monte and e.manque and 0.0 <= e.a < 1.0
    r, lay = pose(agee)
    bas = render_arbre._GARDE["bas"]
    # Une terre qui s'epuise prend une ligne : ce que le jeu ouvre en garde une au moins.
    jeu = arbre_lu.prochains(agee, 1, 1 if arbre_lu.epuise(agee, 1) else 2)
    if not render_arbre.noeud_de(None) and jeu:
        assert {f"tech:{e.marque}" for e in jeu} <= {a for _r, a in bas["liens"]}


def test_le_nom_d_un_metier_se_clique(agee, pose):
    """« Clic sur un nombre de droite, sur un nom de métier : rien ne s'ouvre » (le huitieme joueur neuf)."""
    r, lay = pose(agee)
    vus = 0
    for cle, (x, y, w, h) in lay["rangees"].items():
        assert (k := side_hit(r.side_hits, x + w // 2, y + h // 2)) == "metier:" + cle, (k, cle)
        n = arbre_lu.principale(agee, 1, cle.split(":")[0])
        vus += n in lay["world"]["noeuds"]
    assert len(lay["rangees"]) >= 20 and vus >= 20
    for u, (x, y, w, h) in lay["feux"].items():
        assert side_hit(r.side_hits, x + w // 2, y + h // 2) == "enc:" + u


def _sans(st, matiere: str, semaines: int):
    """La meme partie, chez un peuple qui n'a plus vu cette matiere depuis tant de semaines."""
    st = copy.deepcopy(st)
    t = st.tribes[1]
    t.terre = {**t.terre, matiere: st.tick_count - semaines}
    t.savoir = iv.copie(t.savoir)
    render_arbre.forget()
    return st


def test_une_matiere_qui_s_epuise_se_dit_avant(agee, pose):
    """Une bande partie dans une terre sans bois : un an plus tard, cinq nombres tombaient le meme jour, « d'autres terres » (le huitieme joueur neuf)."""
    tot = _sans(agee, "bois", 10)
    assert not [p for p in arbre.pertes(tot, tot.tribes[1]) if p.mat == "bois"]
    st = _sans(agee, "bois", 30)
    lot = [p for p in arbre.pertes(st, st.tribes[1]) if p.mat == "bois"]
    assert lot and lot[0].touche, "le bois sert toujours a quelque chose"
    st.tribes[1].terre = {m: (t if m == "bois" else st.tick_count) for m, t in st.tribes[1].terre.items()}  # lui seul s'epuise
    render_arbre.forget()
    pose(st)
    bulles = [" ".join(t for t, *_ in lignes) for _r, lignes in render_arbre._GARDE["bas"]["bulles"]]
    assert any("Bientôt plus de bois" in b and "Une seule de vos bandes suffit" in b for b in bulles), bulles


def test_ce_que_l_ecran_a_montre_ne_s_en_va_pas_sans_un_mot(agee, pose):
    """« La fronde : rien n'y manque », puis plus un mot pendant trois ans (le huitieme joueur neuf)."""
    render_arbre.forget()
    render_arbre._VUS.clear()
    pose(agee)
    vus = next(iter(render_arbre._VUS.values()))["vus"]
    l = next((l for l in sorted(vus) if GESTES[l].mat == "bois" or GESTES[l].pays == "bois"), None)
    if l is None:
        return  # rien, a cet age-la, ne demande de bois
    st = _sans(agee, "bois", arbre.MEMOIRE + 4)
    st.tribes[1].terre.pop("bois")
    if arbre_lu.plus_en_vue(st, 1, l):
        r, _lay = pose(st)
        # Ou la ligne est encore la, et dit ce que la terre n'a plus.
        assert l in next(iter(render_arbre._VUS.values()))["partis"] or f"geste:{l}" in r.side_hits["items"]


def test_chaque_ligne_de_ce_qui_approche_ouvre_sa_fiche(agee, pose):
    """« Je clique La fronde, la fiche du javelot s'ouvre, et le mot fronde a disparu de l'ecran » (le septieme joueur neuf)."""
    render_arbre.forget()
    r, _lay = pose(agee)
    lignes = [k for k in r.side_hits["items"] if k.startswith("geste:")]
    assert lignes, "aucun geste n'approche : la partie de l'essai ne montre rien"
    for k in lignes:
        e = arbre_lu.a_venir(agee, 1, k[6:])
        assert e.dit and dict(e.effet)[e.metier] > 0  # ce que ce serait, et ce que son metier y gagne
        r, _lay = pose(agee, pick=k)
        assert any(x.startswith("noeud:") for x in r.side_hits["items"]) or not e.avant
    pose(agee, pick="geste:tailler")  # deja su : la liste revient, sans erreur


def test_une_ligne_verte_s_ouvre_aussi(agee, pose):
    """« Une ligne verte n'ouvre rien » (le septieme joueur neuf) : ce que l'on vient d'apprendre mene a l'invention qui l'a donne."""
    st = copy.deepcopy(agee)
    t = st.tribes[1]
    t.savoir = iv.copie(t.savoir)
    vue = arbre_lu.lire(st, 1)
    x = next((x for x in t.savoir.techniques if x.quoi in GESTES and not x.morte and arbre_lu._nee_de(t.savoir, x.quoi).n in vue.une and t.savoir.maitrise.get(x.quoi, 0.0) > 0.0), None)
    if x is None:
        return  # le premier jour, rien n'est encore ne
    t.savoir.ouverts = ((x.quoi, arbre.date_de(st)),)
    render_arbre.forget()
    r, _lay = pose(st)
    assert any(k.startswith("noeud:") for k in r.side_hits["items"])


def test_ce_que_l_on_va_laisser_a_sa_ligne(agee, pose, textes, monkeypatch):
    """« En danger », pourquoi, et la bulle dit que faire (le dixieme joueur neuf : « personne ne m'a prévenu »)."""
    lot = [iv.Facon(8200 + k, "tailler", "bete", ("*main", "monter"), usage="frapper", ne=1, effet=(("frapper", 9 - k),), nom=f"Cavalerie {k}") for k in range(7)]
    monkeypatch.setattr(arbre_lu, "epuise", lambda *a: [])
    monkeypatch.setattr(arbre_lu, "menaces", lambda *a: ("plus de champs", lot, ["elever", "chasser"]))
    render_arbre.forget()
    pose(agee)
    dits = [s for _f, s, _r in textes]
    assert "En danger" in dits and "votre vie change : plus de champs" in dits
    bulle = next([x for x, *_ in b] for _r, b in render_arbre._GARDE["bas"]["bulles"] if not isinstance(b, str) and b[0][0].startswith("Vos gens risquent"))
    assert bulle[1].startswith(lot[0].nom + " : ") and bulle[-1].endswith("Pour le garder : encourager les troupeaux ou la chasse et la cueillette.")
    render_arbre.forget()
