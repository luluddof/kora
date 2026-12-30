"""L'arbre des savoirs dessine (src/kora/render_ramure.py) : ses noms ne se touchent pas, chaque clic mene ou il dit, un metier s'ouvre en grand."""
import pygame
import pytest

from src.kora import arbre_lu, layout, render_ramure, theme
from src.kora.render import Renderer
from tests.test_render_arbre import _partie

TAILLES = ((1536, 793), (1280, 720), (1920, 1009))


@pytest.fixture(scope="module", params=[0, 1, 5, 15], ids=lambda a: f"an{a}")
def partie(request):
    pygame.init()
    return _partie(request.param)


def _ouvre(st, taille, pick=None):
    r = Renderer(pygame.display.set_mode(taille))
    r.draw_hud(st)
    r.draw_side(st, "savoirs", tech_pick=pick, ui={"tech_tab": "ramure", "tech_cam": None, "arbre_de": None})
    return r


def _metiers(vue, cles) -> set:
    return {c.split(":")[1] for c in cles if c.startswith("metier:")}


@pytest.mark.parametrize("taille", TAILLES)
def test_ses_noms_ne_se_touchent_pas_et_restent_dans_le_cadre(partie, taille):
    render_ramure.forget()
    pygame.display.set_mode(taille)
    vue, (w, h) = arbre_lu.lire(partie, partie.viewer), (taille[0] - 110, taille[1] - 135)
    po = render_ramure.placer(partie, vue, w, h)
    rects = []
    for mot, police, _c, x, y in po["mots"]:
        f = theme.font(police)
        rects.append((pygame.Rect(int(x), int(y) + 3, f.size(mot)[0], 11), mot))
    for k, (a, mot) in enumerate(rects):
        assert a.x >= 0 and a.right <= w and 0 <= a.y and a.bottom <= h, mot
        for b, autre in rects[k + 1:]:
            assert not a.colliderect(b), f"{mot} / {autre}"


@pytest.mark.parametrize("taille", TAILLES)
def test_tous_les_metiers_et_toutes_les_inventions_se_cliquent(partie, taille):
    r = _ouvre(partie, taille)
    vue, items = arbre_lu.lire(partie, partie.viewer), r.side_hits["items"]
    assert _metiers(vue, items) == {m.id for m in vue.metiers}
    for m in vue.metiers:
        for n in m.ids_vivants(vue.noeuds)[:20]:
            assert f"noeud:{n}" in items, vue.noeuds[n].nom
    for cle, (x, y, w, h) in items.items():
        if cle.startswith("metier:") and cle.endswith(":t"):
            assert layout.side_hit(r.side_hits, int(x + w / 2), int(y + h / 2)).startswith(cle[:-2]), cle


def test_une_branche_plus_grosse_pour_ce_qu_ils_font_le_plus(partie):
    vue = arbre_lu.lire(partie, partie.viewer)
    po = render_ramure.placer(partie, vue, 1420, 660)
    lot = sorted(po["branches"], key=lambda b: b[4].part)
    assert [b[1] for b in lot] == sorted(b[1] for b in lot) and lot[-1][1] > lot[0][1]


def test_une_branche_reste_a_sa_hauteur():
    """La peche montait de 60 pixels en trois ans : le joueur neuf (2026-12-30) a clique dans le vide."""
    pygame.display.set_mode(TAILLES[0])
    hauteurs = []
    for an in (0, 5, 15):
        st = _partie(an)
        po = render_ramure.placer(st, arbre_lu.lire(st, st.viewer), 1420, 660)
        hauteurs.append({b[4].id: b[0][-1][1] for b in po["branches"]})
    assert hauteurs[0] == hauteurs[1] == hauteurs[2]


def test_ce_qui_approche_dit_quand_ou_ce_qui_manque(partie):
    """« Bientôt », dix fois sur douze : ni quand, ni comment (le joueur neuf). Et ce que la terre n'a pas n'approche pas."""
    vue = arbre_lu.lire(partie, partie.viewer)
    par, sans = render_ramure.bourgeons(partie, vue)
    for u, lot in par.items():
        for e in lot:
            dit = render_ramure._raison(e, u)
            assert dit and dit != "bientôt" and "absent" not in dit, (e.geste, dit)
    assert all(e.ouvert and e.marque for e in sans)


def test_ce_qui_est_neuf_se_marque():
    st = _partie(1)
    pygame.display.set_mode(TAILLES[0])
    vue = arbre_lu.lire(st, st.viewer)
    mots = [m[0] for m in render_ramure.placer(st, vue, 1420, 660)["mots"]]
    assert any(render_ramure._neuf(n, vue) for n in vue.noeuds.values()) and {"neuf", "à l'essai"} & set(mots)


def test_un_metier_s_ouvre_en_grand_et_l_on_revient(partie):
    vue = arbre_lu.lire(partie, partie.viewer)
    for m in vue.metiers:
        if n := arbre_lu.principale(partie, partie.viewer, m.id):
            r = _ouvre(partie, TAILLES[1], f"noeud:{n}")
            items = r.side_hits["items"]
            for cle in ("arbre_liste:haut", "arbre_liste", f"enc:{m.id}"):  # chacun a sa place, et y repond
                x, y, w, h = items[cle]
                assert layout.side_hit(r.side_hits, int(x + w / 2), int(y + h / 2)) == cle
            assert f"enc:{m.id}" in items and "arbre_liste" in items and _metiers(vue, items) == {x.id for x in vue.metiers}
