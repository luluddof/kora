"""L'arbre d'un AUTRE peuple (2026-12-29, « l'évolution technologique du monde ») : sa fiche dit comment il vit et ce qui le distingue de vous,
et son arbre s'ouvre a lire, sans aucun ordre."""
import ast
import inspect
import os
import re
import textwrap

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.kora import app, arbre, arbre_lu, diplo, fenetres, partie, partie_carte, render_arbre, render_peuples, tech
from src.kora import inventer as iv
from src.kora.layout import peoples_layout, panel_box
from src.kora.render import Renderer
from test_render_arbre import TAILLES, _clic, _Clock, _partie, _rien_ne_se_couvre, pose, textes  # noqa: F401  (pose, textes : des fixtures)

pytestmark = pytest.mark.planete_simple
A_VOUS = re.compile(r"\b(vous|votre|vos)\b", re.IGNORECASE)


@pytest.fixture(scope="module")
def monde():
    """Une partie dont les arbres ont huit ans, ou le peuple 1 en a rencontre un autre ; un troisieme reste inconnu."""
    st = _partie(8)
    autres = [t.id for t in st.tribes.values() if t.savoir is not None and t.id != 1]
    diplo.make_contact(st, 1, autres[0], quiet=True)
    return st, autres[0], next(t for t in autres[1:] if t not in diplo.contacts_of(st, 1))


# --- ce qui les distingue ---------------------------------------------------------------------------------------------------


def test_ce_qui_distingue_un_peuple_de_vous(monde):
    st, lui, inconnu = monde
    tous, lot = arbre_lu.ecarts(st, 1, lui, 14), arbre_lu.ecarts(st, 1, lui)
    assert tous and 0 < len(lot) <= 4, "huit ans apres, ils ne vivent plus pareil"
    a, b = st.tribes[lui].savoir, st.tribes[1].savoir
    for e in tous:
        x, y = iv.reine(a, e.usage), iv.reine(b, e.usage)
        assert e.eux != e.nous and iv.plat(x.chaine) != iv.plat(y.chaine) and e.n == x.n
        assert 0 < e.loin <= 1 and e.dit_eux and e.dit_nous
        # Les nombres sont ceux que montrent les deux arbres.
        chez = {t: next(m.effet for m in arbre_lu.lire(st, t).metiers if m.id == e.usage) for t in (1, lui)}
        assert e.val in chez[lui] and e.val_nous in chez[1]
    # Le plus different d'abord ; la meme chose (leur arc a la chasse, a la peche) ne prend pas deux lignes avant les autres.
    loin = max(tous, key=lambda e: e.loin)
    assert loin.eux in [e.eux for e in lot]
    noms = [e.eux for e in tous]
    uniques = len(set(noms))
    assert len(set(noms[:uniques])) == uniques
    # Personne ne se compare a un peuple jamais rencontre, ni a soi-meme.
    assert not arbre_lu.connu(st, 1, inconnu) and arbre_lu.ecarts(st, 1, inconnu) == []
    assert not arbre_lu.connu(st, 1, 1)


def test_ailleurs_on_fait_mieux_avec_les_nombres_du_jeu(monde):
    """« +171 % » a cote de « +21 attachement des clans » : ce qu'un voisin fait mieux se dit avec les nombres que montrent les arbres."""
    st, _lui, _inconnu = monde
    vues = {t.name: arbre_lu.lire(st, t.id) for t in st.tribes.values() if t.savoir is not None}
    trouve = 0
    for moi in [t.id for t in st.tribes.values() if t.savoir is not None and diplo.contacts_of(st, t.id)]:
        for qui, metier, eux, nous, mot, val, val_nous, tid in arbre_lu.ailleurs(st, moi, 14):
            la, ici = (next(m for m in v.metiers if m.nom == metier) for v in (vues[qui], arbre_lu.lire(st, moi)))
            assert la.effet == f"{mot.replace('chez eux', 'chez vous').replace('leurs', 'vos').replace('leur ', 'votre ')} {val}" and ici.effet.endswith(val_nous)
            assert val != val_nous and eux and nous and la.progres > ici.progres, "mieux dans le jeu, pas seulement au travail"
            assert st.tribes[tid].name == qui, "un clic ouvre SON arbre"
            trouve += 1
    assert trouve


def test_leurs_armes_se_disent_toujours_si_elles_different(monde, monkeypatch):
    st, lui, _inconnu = monde
    armes = arbre_lu.Ecart("frapper", "Les armes", "Arc", "Javelot", "a", "b", 1, "", "", "", 0.1)
    autres = [arbre_lu.Ecart(u, u, u, "x", "a", "b", 1, "", "", "", 0.9) for u in ("chasser", "pecher", "cultiver", "elever", "garder")]
    arbre_lu._GARDE.clear()
    monkeypatch.setattr(arbre_lu, "_ecarts", lambda *_a: [*autres, armes])
    assert [e.usage for e in arbre_lu.ecarts(st, 1, lui)] == ["chasser", "pecher", "cultiver", "frapper"]
    arbre_lu._GARDE.clear()


def test_ce_que_l_arbre_dit_d_un_autre_ne_dit_jamais_vous(monde):
    """« vos champs » se lit « leurs champs » chez un autre : toutes les raisons du jeu, pas seulement celles de cette partie."""
    st, lui, _inconnu = monde
    arbre_du_code = ast.parse(textwrap.dedent(inspect.getsource(arbre.situation)))
    fonction = arbre_du_code.body[0]
    mots = [n.value for n in ast.walk(ast.Module(fonction.body[1:], [])) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    mots += list(arbre_lu._NEE.values()) + [dit for _n, dit in arbre_lu._MOTS.values()]
    assert any(A_VOUS.search(m) for m in mots)
    assert [m for m in mots if A_VOUS.search(arbre_lu.a_eux(m))] == []
    for m in render_arbre._leur_vue(st, lui).metiers:
        assert not A_VOUS.search(" ".join([*m.pourquoi, m.effet])), m


# --- la fiche et l'arbre, dessines --------------------------------------------------------------------------------------------


def test_la_fiche_garde_la_place_de_ses_actions():
    for w, h in ((1280, 720), (1536, 864), (1920, 1080)):
        lay = peoples_layout(panel_box(w, h, "peuples", 66), True)
        _x, y, _w, haut = lay["know"]
        assert lay["cards"][0][1] + lay["cards"][0][3] <= y and y + haut <= lay["cols"][0][1]
        assert min(c[3] for c in lay["cols"]) >= 240, "quatre familles d'actions lisibles"


@pytest.mark.parametrize("taille", TAILLES, ids=lambda t: f"{t[0]}x{t[1]}")
def test_l_arbre_d_un_autre_se_dessine_sans_ordre(monde, pose, textes, taille):  # noqa: F811
    st, lui, inconnu = monde
    nom = st.tribes[lui].name
    r, lay = pose(st, taille, de=lui)
    dits = [s for _f, s, _r in textes]
    assert nom in dits and any(s.startswith(f"Les {nom} s'appliquent surtout à") for s in dits) and "Savoirs" not in dits
    assert "Ce qui les distingue de vous" in dits and not any("encourager" in s for s in dits)
    items = r.side_hits["items"]
    assert not any(k.startswith(("enc:", "ttab:")) or k == "learn" for k in items) and {"arbre_moi", "arbre_fiche"} <= set(items)
    assert set(lay["world"]["noeuds"]) == set(arbre_lu.lire(st, lui).noeuds)
    _rien_ne_se_couvre(textes)
    for n in list(lay["world"]["noeuds"])[:12]:
        textes.clear()
        pose(st, taille, pick=f"noeud:{n}", de=lui)
        assert any(arbre_lu.lire(st, lui).noeuds[n].nom[:10] in s for _f, s, _r in textes)
        assert [s for _f, s, _r in textes if A_VOUS.search(s) and not s.startswith(("La font aussi", "Chez vous"))] == []
    # Un peuple que l'on ne connait pas : le votre s'ouvre.
    textes.clear()
    pose(st, taille, de=inconnu)
    assert "Savoirs" in [s for _f, s, _r in textes]


def test_de_sa_fiche_a_son_arbre_et_retour(monkeypatch, tmp_path):
    """La vraie boucle : P, sa fiche, « Voir leur arbre », un point, Échap (la fiche de l'invention), Échap (sa fiche), l'arbre encore, « Votre arbre » ; la partie n'a pas bouge."""
    pygame.init()
    st, taille = _partie(4), (1536, 864)
    lui = next(t.id for t in st.tribes.values() if t.savoir is not None and t.id != 1 and any(b.tribe_id == t.id and b.population > 0 for b in st.bands.values()))
    diplo.make_contact(st, 1, lui, quiet=True)
    renderer = Renderer(pygame.display.set_mode(taille))
    pos, vu, avant = {"xy": (700, 700)}, [], st.tribes[1].encourage

    def touche(k):
        return [pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode="", scancode=0)]

    def bouton(r, cle):
        x, y, w, h = r.side_hits["items"][cle]
        return _clic(x + w / 2, y + h / 2)

    def note(r):
        lay = r.side_hits.get("tech") or {}
        vu.append((r.side_hits.get("panel"), lay.get("de"), "ttab:ramure" in r.side_hits["items"]))
        return []

    def point(r):
        return bouton(r, "metier:chasser:t")  # une branche de LEUR arbre : leur metier en grand, et leur fiche

    def ouvert(r):
        items = r.side_hits["items"]
        assert "arbre_liste:haut" in items and not any(k.startswith("enc:") for k in items), "leur métier s'ouvre, sans rien à encourager"
        return note(r)
    pas = iter([
        lambda r: [], lambda r: touche(pygame.K_p), lambda r: [], lambda r: bouton(r, f"people:{lui}"), lambda r: [], lambda r: bouton(r, "arbre_leur"), lambda r: [], note,
        point, lambda r: [], ouvert, lambda r: touche(pygame.K_ESCAPE), lambda r: [], note, lambda r: touche(pygame.K_ESCAPE), lambda r: [], note, lambda r: bouton(r, "arbre_leur"), lambda r: [], note,
        lambda r: bouton(r, "arbre_moi"), lambda r: [], note,
    ])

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
    assert vu == [("savoirs", lui, False), ("savoirs", lui, False), ("savoirs", lui, False), ("peuples", None, False), ("savoirs", lui, False), ("savoirs", None, True)], vu
    assert st.tribes[1].encourage == avant


# --- les noms de l'histoire allumee -------------------------------------------------------------------------------------------


def test_un_nom_allume_n_est_jamais_coupe(monde, pose, monkeypatch):  # noqa: F811
    """Choisie, une invention allume les noms de son histoire : aucun n'en touche un autre, et un trait allume n'en traverse un que s'il n'y a
    pas d'autre place (« Foin du champ semé au bon jour », coupe par une branche et par un autre nom)."""
    st, _lui, _inconnu = monde
    vrai, lots = render_arbre._noms_allumes, []

    def espion(mo, po, qui, droite, traits, *bord):
        out = vrai(mo, po, qui, droite, traits, *bord)
        lots.append((mo["noeuds"][qui[0]].nom, out, po))
        return out
    monkeypatch.setattr(render_arbre, "_noms_allumes", espion)
    _r, lay = pose(st)
    surf = pygame.Surface(TAILLES[0])
    for n in lay["world"]["noeuds"]:
        render_arbre._allume(surf, lay, n, True)
    assert len(lots) == len(lay["world"]["noeuds"])
    for nom, noms, _po in lots:
        assert noms and noms[0][0] == nom, "le sien toujours"
        for i, (mot, _f, _c, a, _la) in enumerate(noms):
            for autre, _g, _d, b, _lb in noms[i + 1:]:
                assert not render_arbre._touche((a[0], a[1], a[2], a[3] + 2), b), (mot, autre)


def test_le_memo_de_la_semaine_revient_intact(monde, monkeypatch):
    """L'ecran Peuples garde les bonus le temps d'une image, et rend le memo de la semaine comme il l'a trouve."""
    st, lui, _inconnu = monde
    pygame.init()
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (3, 500))
    r = Renderer(pygame.display.set_mode(TAILLES[0]))
    for memo in (None, {}):
        vieux = tech.swap_tick_memo(memo)
        try:
            fenetres.frame_start(r)
            r.windows = {}
            r.draw_side(st, "peuples", ui={"people_pick": lui})
            assert tech.tick_memo() is memo
        finally:
            tech.swap_tick_memo(vieux)
    assert "arbre_leur" in r.side_hits["items"] and render_peuples.known_peoples(st) == [lui]


def test_un_peuple_dont_on_ne_sait_rien_le_dit(monde, monkeypatch):
    """Un peuple tout neuf n'a pas encore d'arbre : sa fiche le dit, sans bouton, et rien ne s'ouvre."""
    st, lui, _inconnu = monde
    dits, vrai = [], render_peuples.theme.text
    monkeypatch.setattr(render_peuples.theme, "text", lambda s, t, *a, **k: dits.append(t) or vrai(s, t, *a, **k))
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (3, 500))
    monkeypatch.setattr(st.tribes[lui], "savoir", None)
    pygame.init()
    r = Renderer(pygame.display.set_mode(TAILLES[0]))
    fenetres.frame_start(r)
    r.windows = {}
    r.draw_side(st, "peuples", ui={"people_pick": lui})
    assert any(t.startswith("On ne le sait pas encore") for t in dits) and "arbre_leur" not in r.side_hits["items"]
    assert arbre_lu.ecarts(st, 1, lui) == [] and not arbre_lu.connu(st, 1, lui)


def test_chaque_ligne_d_ailleurs_mene_a_son_arbre(monde, pose, monkeypatch):  # noqa: F811
    """Le quatrieme joueur neuf (2026-12-29) a clique deux lignes de « Ailleurs, on fait mieux » : rien. Et le meme peuple peut y etre deux fois."""
    st, lui, _inconnu = monde
    ligne = ("Untel", "La pêche", "Filet", "Harpon", "vivres de la pêche", "+34 %", "+25 %", lui)
    monkeypatch.setattr(arbre_lu, "ailleurs", lambda *_a: [ligne, (*ligne[:1], "Les armes", *ligne[2:])])
    render_arbre._GARDE.clear()
    surf, out = pygame.Surface((1300, 170)), {"liens": [], "bulles": []}
    pose(st)
    render_arbre._approche(surf, st, 1300, 170, out)
    render_arbre._GARDE.clear()
    lot = [(r, k) for r, k in out["liens"] if k.startswith("arbre_de:")]
    assert [k.split(":")[1] for _r, k in lot] == [str(lui)] * 2 and len({k for _r, k in lot}) == 2, "une place chacune"
    assert not pygame.Rect(lot[0][0]).colliderect(lot[1][0])
