"""Ce qu'on voit est ce qu'on clique (2026-12-11, tour 8 bis). Deux testeurs
qui ne connaissent pas le code ont rejoue la fusion du tour 8 :

  - un double clic sur « Scinder » a coupe un clan de 47 en trois (12, 12 et
    23) : la moitie choisie apres la scission etait la meme bande, encore
    assez grande, et la garde du double clic ne jouait que si la fiche
    changeait de bande. Un double clic ne fait jamais deux fois une action de
    la fiche ; deux scissions differentes ne se disent pas « 24 et 23 (2
    fois) » ;
  - la fiche effacee laissait voir le but de la marche, et le clic sur lui a
    leve le campement, sans question : la fiche ne s'efface plus, ce qui est
    a elle dessous se voit par une fenetre, un clic dans la fenetre va a la
    carte ; lever le camp se confirme ; une carte qui s'ouvre sous la souris
    ne prend pas le clic qui suit.

Chaque test se juge sur ce que le joueur voit et fait (l'ecran dessine, les
gestes joues par la vraie boucle), et echoue sur le code d'avant."""

import os
import types

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.kora import log, partie_carte, situations, sites, theme
from src.kora.log import LogEntry, LogKind
from test_corrections_testeur import W, H, _frames
from test_donnees_et_etiquettes import _pawn, _pawn_at, _two_bands


def _ev(play, kind, at, button=1):
    pygame.mouse.set_pos(at)
    if kind == "move":
        play._on_event(pygame.event.Event(pygame.MOUSEMOTION, pos=at, rel=(0, 0), buttons=(0, 0, 0)))
    else:
        play._on_event(pygame.event.Event(kind, pos=at, button=button))


def _click(play, at, frames=20):
    """Un clic de main (la souris s'y pose, appuie, relache), puis des images."""
    _ev(play, "move", at)
    _frames(play, 2)
    _ev(play, pygame.MOUSEBUTTONDOWN, at)
    _frames(play, 4)
    _ev(play, pygame.MOUSEBUTTONUP, at)
    _frames(play, frames)


def _double(play, at):
    """Un double clic comme celui du testeur (tools/partie_pilotee : appuyer,
    4 images, relacher, 4 images, appuyer, relacher)."""
    _ev(play, "move", at)
    _frames(play, 2)
    for _ in range(2):
        _ev(play, pygame.MOUSEBUTTONDOWN, at)
        _frames(play, 4)
        _ev(play, pygame.MOUSEBUTTONUP, at)
        _frames(play, 4)
    _frames(play, 20)


def _middle(rect):
    return (rect[0] + rect[2] // 2, rect[1] + rect[3] // 2)


# --- I1 : un double clic ne fait jamais deux fois une action de la fiche ------------------


def test_a_double_click_on_split_splits_once_even_when_the_same_band_stays_chosen(monkeypatch):
    """Le testeur A : le conseil « Scinder : une moitie au repere » choisit,
    apres la scission, la moitie que le conseil envoie ; c'etait la bande
    elle-meme (47 -> 24), encore assez grande, et le second clic du double
    clic l'a scindee de nouveau (12 et 12). Un double clic : une scission."""
    st, play, band, other = _two_bands()
    band.population = 90
    real = situations

    def plan_of(state, b):
        # Le conseil envoie la moitie qui garde la bande (goes 0).
        return [{"kind": "scinder", "goes": [0], "marks": []}] if b.id == band.id else real.plan_of(state, b)

    monkeypatch.setattr(partie_carte, "situations", types.SimpleNamespace(plan_of=plan_of, plan_rev=real.plan_rev, _split_steps=real._split_steps, split_orders=real.split_orders))
    r = play.renderer
    pygame.mouse.set_pos((W // 2, 160))
    _frames(play, 3)
    play.now += 2.0
    n = len(st.bands)
    split = r.band_hits["buttons"]["split"]
    _double(play, _middle(split))
    assert play.selected == band.id, "la moitié que le conseil envoie : la bande elle-même"
    assert len(st.bands) == n + 1, ("un double clic, une scission", len(st.bands) - n)
    # Plus tard, un clic voulu scinde encore (la garde ne dure qu'un instant).
    play.now += 1.0
    _click(play, _middle(split))
    assert len(st.bands) == n + 2


def test_a_double_click_on_camp_does_not_camp_then_lift():
    """Le testeur A : « Camper C » devient « Lever le camp C » a la meme
    place ; un double clic posait puis levait le campement."""
    st, play, band, other = _two_bands()
    st.tribes[st.viewer].knowledge.add("huttes")
    r = play.renderer
    pygame.mouse.set_pos((W // 2, 160))
    _frames(play, 3)
    play.now += 2.0
    camp = r.band_hits["buttons"]["camp"]
    _double(play, _middle(camp))
    here = sites.own_site_at(st, band)
    assert here is not None and here.kind == "camp", "un double clic : le camp pose, pas leve"


def test_two_different_splits_are_never_one_line():
    """La nouvelle disait « Le clan se scinde : 24 et 23 (2 fois) », le
    journal « semaines 17 a 17 · 2 fois : Le clan se scinde : 12 et 12 » :
    deux scissions differentes, deux lignes. Les morts d'une famine (un
    nombre) se regroupent toujours."""
    a = LogEntry(1, 17, LogKind.POLITIQUE, "Le clan se scinde : 24 et 23.", seq=1)
    b = LogEntry(1, 17, LogKind.POLITIQUE, "Le clan se scinde : 12 et 12.", seq=2)
    assert log.repeat_key(a) != log.repeat_key(b)
    assert len(log.group_repeats([b, a])) == 2
    same = LogEntry(1, 17, LogKind.POLITIQUE, "Le clan se scinde : 24 et 23.", seq=3)
    assert log.repeat_key(a) == log.repeat_key(same)
    d1 = LogEntry(1, 17, LogKind.SURVIE, "Famine : 1 mort dans le clan de Diar.", seq=4)
    d2 = LogEntry(1, 17, LogKind.SURVIE, "Famine : 2 morts dans le clan de Diar.", seq=5)
    assert log.repeat_key(d1) == log.repeat_key(d2)
    assert log.group_repeats([d2, d1])[0]["text"].startswith("Famine : 3 morts")


# --- I2 : ce qu'on voit est ce qu'on clique --------------------------------------------------


def _goal_under(play, band, rect):
    """La camera tournee pour que le but de la marche de la bande tombe sur
    rect (un bouton de la fiche), la bande au-dessus de la fiche."""
    from src.kora import bands as bands_
    from src.kora.world import axial_to_offset, offset_to_axial
    st, r = play.state, play.renderer
    col, row = axial_to_offset(band.position)
    assert bands_.set_goto(st, band.id, offset_to_axial(col, row + 4))
    box = r.band_hits["box"]
    target = _middle(rect)
    best = None
    for k in range(60):
        _pawn_at(play, band, (target[0], box[1] - 20 - 6 * k))
        things = list(getattr(r, "card_things", ()))
        for t in things:
            d = abs(t[0] + t[2] / 2 - target[0]) + abs(t[1] + t[3] / 2 - target[1])
            if best is None or d < best[0]:
                best = (d, k, t)
    assert best is not None, "le but de la marche n'est jamais dessine"
    _pawn_at(play, band, (target[0], box[1] - 20 - 6 * best[1]))
    return best[2]


def test_a_click_on_the_goal_seen_through_the_card_never_lifts_the_camp():
    """Le testeur A (sa_partie, an 5 sem. 18) : la carte glissee sous la
    fiche, le but de la marche se voyait au travers, pose sur le bouton
    « Lever le camp » ; un clic sur ce but a leve le campement (« Campement
    abandonne », l'etape 3 du chemin a refaire). Le but se voit par une
    fenetre de la fiche ; un clic sur lui est un clic sur la carte."""
    st, play, band, other = _two_bands()
    st.tribes[st.viewer].knowledge.add("huttes")
    assert sites.make_camp(st, band.id) is not None
    r = play.renderer
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 3)
    camp_btn = r.band_hits["buttons"]["camp"]
    goal = _goal_under(play, band, camp_btn)
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 40)
    at = _middle(goal)
    _click(play, at)
    here = sites.own_site_at(st, band)
    assert here is not None and here.kind == "camp", "le clic sur le but vu ne leve pas le camp"
    # DEPUIS LE TOUR 8 QUATER (2026-12-12) : la fiche reste pleine, le clic
    # est pour son bouton (lever le camp se confirme d'abord) ; le but
    # dessous a un onglet a son bord.
    assert any(t[1] == "goal" for t in r.under_tabs), ("un onglet pour le but sous la fiche", r.under_tabs)


def test_a_band_passing_under_a_button_never_changes_it():
    """Une bande qui marche sous les boutons de la fiche. Au tour 8 bis, la
    fenetre de son jeton s'ouvrait sous la souris qui allait cliquer
    « Scinder », et le clic n'etait plus pour le bouton. DEPUIS LE TOUR 8
    QUATER (2026-12-12) : la fiche reste pleine, le bouton reste un bouton ;
    le clic scinde (une fois), la bande choisie le reste."""
    st, play, band, other = _two_bands()
    r = play.renderer
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 3)
    play.now += 2.0
    split = r.band_hits["buttons"]["split"]
    at = _middle(split)
    pygame.mouse.set_pos(at)
    _frames(play, 30)
    n = len(st.bands)
    _pawn_at(play, other, at)
    _ev(play, pygame.MOUSEBUTTONDOWN, at)
    _ev(play, pygame.MOUSEBUTTONUP, at)
    _frames(play, 3)
    assert len(st.bands) == n + 1, "le bouton scinde"


def test_lifting_a_camp_asks_first():
    """Une action qui perd un progres se confirme : le premier appui sur
    « Lever le camp » (clic ou C) le dit et arme le bouton (« Confirmer ? ») ;
    le second le leve."""
    st, play, band, other = _two_bands()
    st.tribes[st.viewer].knowledge.add("huttes")
    assert sites.make_camp(st, band.id) is not None
    r = play.renderer
    pygame.mouse.set_pos((W // 2, 160))
    _frames(play, 3)
    play.now += 2.0
    camp_btn = r.band_hits["buttons"]["camp"]
    _click(play, _middle(camp_btn))
    assert sites.own_site_at(st, band) is not None, "le premier appui demande"
    assert any("Lever le camp ?" in t["text"] for t in play.toasts)
    assert r.camp_armed == band.id
    play.now += 1.0
    _click(play, _middle(camp_btn))
    assert sites.own_site_at(st, band) is None, "le second le leve"
    # La touche C, de meme.
    play.now += 1.0
    assert sites.make_camp(st, band.id) is not None
    for _ in range(2):
        play._on_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_c, mod=0, unicode="c", scancode=0))
        _frames(play, 3)
        if _ == 0:
            assert sites.own_site_at(st, band) is not None
    assert sites.own_site_at(st, band) is None


def test_an_event_card_opening_under_the_mouse_takes_no_reflex_click():
    """Le testeur A : une carte remise « Plus tard » se rouvre a sa derniere
    semaine, son « Plus tard » exactement sous la souris ; un clic par
    reflexe la decidait. Une carte qui vient de s'ouvrir seule ne prend pas
    le clic d'une souris restee immobile ; la souris bougee, si (2026-12-12,
    tour 8 ter : plus de limite de temps). Ouverte par le joueur (E), le
    clic suivant est pour elle."""
    from src.kora import events
    st, play, band, other = _two_bands()
    inst = events._new_instance(st, events.EVENTS["loups"], st.viewer, band.id)
    assert events.fire(st, inst)
    uid = inst.uid
    play.open_event(uid)
    _frames(play, 3)
    lay = play.renderer.event_hits["modal"]
    at = _middle(lay["close"])
    play.ui["event_open"] = None
    pygame.mouse.set_pos(at)
    play.open_event(uid)
    _ev(play, pygame.MOUSEBUTTONDOWN, at)
    _frames(play, 2)
    assert play.ui["event_open"] == uid, "le clic par reflexe ne la ferme pas"
    _ev(play, "move", (at[0] + 12, at[1]))
    _ev(play, "move", at)
    _frames(play, 2)
    _ev(play, pygame.MOUSEBUTTONDOWN, at)
    _frames(play, 2)
    assert play.ui["event_open"] != uid, "plus tard, « Plus tard » la ferme"
    play.ui["answered"].discard(uid)
    play.ui["event_open"] = None
    pygame.mouse.set_pos(at)
    play._on_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_e, mod=0, unicode="e", scancode=0))
    _frames(play, 2)
    assert play.ui["event_open"] == uid, "E l'ouvre"
    _ev(play, pygame.MOUSEBUTTONDOWN, at)
    _frames(play, 2)
    # DEPUIS LE TOUR 8 QUATER (2026-12-12, le testeur A : ouverte par E sous
    # la souris immobile, un choix allume, le clic sans bouger pris) :
    # ouverte par E aussi, elle attend que la souris bouge.
    assert play.ui["event_open"] == uid, "ouverte par E sous la souris immobile : le clic sans bouger ne la touche pas"


# --- I3 : le repere du conseil et la bande, jamais caches --------------------------------------


class _Plan:
    """situations, vu du dessin (render._situations), avec un conseil qui
    nomme un lieu pour la bande donnee (le repere « ½ · 3 sem. »)."""

    def __init__(self, band_id, where):
        self.band_id, self.where = band_id, where

    def plan_of(self, state, b):
        if b.id == self.band_id:
            return [{"kind": "scinder", "goes": [1], "marks": [{"hex": self.where, "weeks": 3, "half": True}]}]
        return situations.plan_of(state, b)

    def __getattr__(self, name):
        return getattr(situations, name)


def test_the_advice_marker_at_the_screen_edge_comes_inside_and_a_click_goes_there(monkeypatch):
    """Le testeur A (sa_partie, an 5 sem. 18, sans geste de la camera) : le
    repere « ½ · 3 sem. » colle au bord bas, son rond coupe par l'ecran. Un
    repere dont le rond sortirait se pose en dedans, sa pointe vers le lieu ;
    un clic dessus mene la camera, sans ordre."""
    from src.kora import render
    from src.kora.globe import hex_to_globe_screen
    from src.kora.world import axial_to_offset, offset_to_axial
    st, play, band, other = _two_bands()
    r = play.renderer
    col, row = axial_to_offset(band.position)
    where = offset_to_axial(col + 1, row + 3)
    monkeypatch.setattr(render, "_situations", _Plan(band.id, where))
    pygame.mouse.set_pos((W // 2, 160))
    # Le lieu du conseil juste au-dessus du bord bas (son rond coupe).
    _pawn_at(play, band, (W // 2 + 200, H // 2))
    yaw, pitch, roll, gcx, gcy, focal, dist = r.globe_view
    at = hex_to_globe_screen(where, st.world, yaw, pitch, roll, gcx, gcy, focal, dist)
    gap = at[1] - H // 2
    assert gap > 20, ("le lieu sous la bande", at)
    _pawn_at(play, band, (W // 2 + 200, int(H - 7 - gap)))
    yaw, pitch, roll, gcx, gcy, focal, dist = r.globe_view
    at = hex_to_globe_screen(where, st.world, yaw, pitch, roll, gcx, gcy, focal, dist)
    assert at is not None and H - 16 <= at[1] <= H + 2, ("le lieu au bord bas", at)
    _frames(play, 3)
    edge = getattr(r, "advice_edge", None)
    assert edge is not None, "le repere au bord se pose en dedans"
    rect = edge[0]
    assert 0 <= rect[0] and rect[0] + rect[2] <= W and rect[1] + rect[3] <= H - 4, rect
    path = list(band.path)
    play.now += 2.0
    _click(play, (rect[0] + rect[2] // 2, rect[1] + rect[3] // 2), frames=3)
    assert play.cam_goal is not None, "la camera y va"
    assert list(band.path) == path, "aucun ordre de marche"


def test_going_to_see_a_band_keeps_its_marker_out_of_the_news():
    """Le testeur B : un clic sur l'alerte de faim posait la bande au milieu
    et le repere du conseil sous la nouvelle « Disette » en bas a droite.
    Aller voir une bande compte les nouvelles a l'ecran comme une fenetre."""
    st, play, band, other = _two_bands()
    r = play.renderer
    play.toasts.append({"text": "Disette : la bande d'Ilta, réserve à la limite.", "age": 0.0, "seq": -1, "hex": band.position,
                        "combat": False, "kind": "survie", "key": None, "texts": ["x"], "life": 60.0})
    pygame.mouse.set_pos((W // 2, 160))
    _frames(play, 40)
    assert r.toast_hits, "la nouvelle est à l'écran"
    obstacles = play.frame_obstacles()
    for rect, _t in r.toast_hits:
        assert any(o[0] <= rect[0] and o[1] <= rect[1] and o[0] + o[2] >= rect[0] + rect[2] and o[1] + o[3] >= rect[1] + rect[3] for o in obstacles), rect
    # Un repere qui tomberait sous la nouvelle : la place choisie l'evite.
    rect = r.toast_hits[0][0]
    sx, sy = play.frame_spot()
    off = (rect[0] + rect[2] // 2 - sx, rect[1] + rect[3] // 2 - sy)
    x, y = play.frame_spot([off])
    mark = (x + off[0] - 30, y + off[1] - 32, 128, 64)
    assert not theme.overlap(mark, rect), (mark, rect)


def test_your_band_under_the_news_shows_through_and_a_click_takes_it():
    """Le testeur A : les nouvelles en bas a droite cachaient une de ses
    bandes (on ne voyait que le haut de son jeton). DEPUIS LE TOUR 8 QUATER
    (2026-12-12 : une fenetre percee dans une nouvelle cachait ses mots) :
    la nouvelle reste entiere, la bande dessous a un onglet a son bord ; un
    clic sur l'onglet la choisit."""
    st, play, band, other = _two_bands()
    r = play.renderer
    play.toasts.append({"text": "Une nouvelle d'essai, assez longue pour couvrir un jeton.", "age": 0.0, "seq": -1, "hex": band.position,
                        "combat": False, "kind": "survie", "key": None, "texts": ["x"], "life": 60.0})
    pygame.mouse.set_pos((W // 2, 160))
    _frames(play, 40)
    rect = r.toast_hits[0][0]
    spot = (rect[0] + rect[2] // 2, rect[1] + rect[3] // 2)
    _pawn_at(play, other, spot)
    _frames(play, 40)
    tab = next((t for t in r.under_tabs if t[1] == "band" and t[2] == other.id), None)
    assert tab is not None, ("un onglet pour la bande sous la nouvelle", r.under_tabs)
    assert not theme.overlap(tab[0], rect), "l'onglet est hors de la nouvelle"
    play.now += 2.0
    _click(play, _middle(tab[0]))
    assert play.selected == other.id, "le clic sur l'onglet la choisit"


def test_the_news_under_the_mouse_never_leave_holes(monkeypatch):
    """Le testeur B : la souris posee sur la pile, les nouvelles qui
    partaient laissaient des trous (de 500 a 605), puis la pile redescendait.
    La pile tenue, aucune ne part ; la souris partie, elles s'en vont."""
    st, play, band, other = _two_bands()
    r = play.renderer
    for text in ("Première nouvelle.", "Deuxième nouvelle.", "Troisième nouvelle."):
        # Sans genre : elles vieillissent meme en pause (une reponse a un geste).
        play.toasts.append({"text": text, "age": 0.0, "seq": -1, "hex": None, "combat": False, "kind": None,
                            "key": None, "texts": [text], "life": 2.0})
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (W // 2, 160))
    _frames(play, 20)
    mine = ("Première nouvelle.", "Deuxième nouvelle.", "Troisième nouvelle.")
    rects = sorted(tuple(t[0]) for t in r.toast_rects)
    assert sum(1 for t in r.toast_rects if t[1]["text"] in mine) == 3
    top = min(rects, key=lambda q: q[1])
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (top[0] + 20, top[1] + 8))
    _frames(play, 200)
    assert sum(1 for t in r.toast_rects if t[1]["text"] in mine) == 3, "la pile tenue : aucune ne part"
    assert sorted(tuple(t[0]) for t in r.toast_rects) == rects, "ni trou, ni pas"
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (W // 2, 160))
    _frames(play, 300)
    assert not any(t[1]["text"] in mine for t in r.toast_rects), "la souris partie, elles s'en vont"


# --- I9 : le moment de deposer se voit --------------------------------------------------------


def test_the_moment_to_deposit_is_shown_on_the_card_and_in_the_news(monkeypatch):
    """Le testeur A : le conseil « sa réserve pleine, déposez le reste au
    campement (Déposer) » ; rien ne disait quand la reserve l'etait. Avant :
    la pastille dit ou en est la reserve, le bouton est eteint ; pleine : la
    pastille dit « maintenant », le bouton Deposer s'allume, une nouvelle le
    dit une fois (et y mene)."""
    from src.kora import objectifs
    from src.kora.bands import stock_max
    st, play, band, other = _two_bands()
    st.tribes[st.viewer].knowledge.add("huttes")
    assert sites.make_camp(st, band.id) is not None
    text = "sa réserve pleine, déposez le reste au campement (Déposer) : environ 40 vivres de plus pour l'hiver"
    tip = {"kind": "aide", "text": text, "short": situations.tip_head(text), "icon": "camp", "marks": []}
    real = situations.plan_of
    monkeypatch.setattr(situations, "plan_of", lambda state, b: [tip] if b.id == band.id else real(state, b))
    top = stock_max(band, st)
    band.stock = top * 0.6
    play.selected = band.id
    _frames(play, 3)
    play._deposit_news()
    words = objectifs.deposit_words(st, band, tip)
    assert "une fois pleine" in words and f"/{top:.0f}" in words, words
    assert not objectifs.deposit_now(st, band)
    before = len(play.toasts)
    band.stock = top
    play._deposit_news()
    assert objectifs.deposit_now(st, band)
    assert "maintenant" in objectifs.deposit_words(st, band, tip)
    news = play.toasts[before:]
    assert len(news) == 1 and "Réserve pleine" in news[0]["text"] and news[0]["hex"] == band.position, news
    play._deposit_news()
    assert len(play.toasts) == before + 1, "une fois"
    # Le bouton Deposer s'allume (theme.button active) : il change de couleur.
    seen = {}
    for full in (False, True):
        band.stock = top if full else top * 0.6 + 50
        _frames(play, 3)
        rect = play.renderer.band_hits["buttons"]["deposit"]
        seen[full] = play.renderer.screen.get_at((rect[0] + 6, rect[1] + rect[3] // 2))[:3]
    assert seen[True] != seen[False], seen


# --- I4 : les bulles ne cachent pas ce qu'on veut lire ----------------------------------------


def test_a_place_bubble_never_lands_on_your_band_when_a_free_place_is_near():
    """Le testeur B (tutoriel, etape 7) : la souris en (345, 363), la bulle
    « Savane » de 363 a 733 sur 308 a 484, la bande (688, 378) dessous ; une
    place libre etait au-dessus. Pres de la souris, une place libre passe
    avant une place qui couvre une bande."""
    # La fiche du tutoriel au-dessus et a droite de la souris, la bande en
    # dessous : les places d'avant, collees a la souris, couvrent l'une ou
    # l'autre ; une place libre est a cote de la bande.
    band = (300, 400, 80, 60)
    tuto = (12, 70, 520, 250)
    x, y = theme.place_near(370, 176, 345, 363, W, H, (), [band], 68, [tuto], theme.MAP_CARD_BOTTOM)
    box = (x, y, 370, 176)
    assert not theme.overlap(box, band), box
    assert not theme.overlap(box, tuto), box
    assert not (x <= 345 < x + 370 and y <= 363 < y + 176), "jamais sur la souris"


def test_after_an_order_the_place_bubble_waits_for_the_mouse_to_move(monkeypatch):
    """Le testeur A : apres chaque clic d'ordre, la souris restee sur le but,
    la bulle du lieu (treize lignes) s'ouvrait sur la bande ou sa fiche. Le
    clic a fait son oeuvre : pas de bulle tant que la souris ne bouge pas ;
    elle bougee, la bulle revient (et ne couvre ni la bande ni sa fiche)."""
    st, play, band, other = _two_bands()
    r = play.renderer
    play.selected = band.id
    _pawn_at(play, band, (W // 2, H // 2))
    _frames(play, 3)
    at = (W // 2 + 150, H // 2 - 40)
    _click(play, at, frames=30)
    assert band.path, "l'ordre est donne"
    assert r.hover_rect is None, "pas de bulle sur le but qu'on vient de cliquer"
    _ev(play, "move", (at[0] + 30, at[1] + 10))
    _frames(play, 30)
    assert r.hover_rect is not None, "la souris bougee, la bulle revient"
    assert not theme.overlap(r.hover_rect, r.band_hits["box"]), (r.hover_rect, r.band_hits["box"])
    from src.kora.layout import pawn_rect
    assert not theme.overlap(r.hover_rect, pawn_rect(_pawn(play, band))), r.hover_rect


def test_a_choice_bubble_never_covers_its_own_choice(monkeypatch):
    """Le testeur A (« Le grand troupeau », choix 1) : la bulle s'ouvrait sur
    la seconde ligne de pastilles du meme choix et cachait « 1 à 2 morts »,
    le risque a lire avant de choisir. Elle ne couvre aucun choix."""
    from test_arbre_et_textes_coupes import _event
    from src.kora import events
    st, play, band, other = _two_bands()
    r = play.renderer
    inst = _event(st, "troupeau", band.id)
    play.ui["event_open"] = inst.uid
    _frames(play, 3)
    lay = r.event_hits["modal"]
    opts = events.options_for(st, inst)
    drawn = []
    real = theme.tooltip
    monkeypatch.setattr(theme, "tooltip", lambda surf, lines, *a, **k: drawn.append(real(surf, lines, *a, **k)) or drawn[-1])
    seen = 0
    for i, _opt in enumerate(opts):
        x, y, w, h = lay["options"][i]
        for spot in ((x + 120, y + 14), (x + 60, y + h - 10)):
            drawn.clear()
            monkeypatch.setattr(pygame.mouse, "get_pos", lambda spot=spot: spot)
            _frames(play, 2)
            if not drawn or drawn[-1] is None:
                continue
            seen += 1
            for j in range(len(opts)):
                assert not theme.overlap(drawn[-1], lay["options"][j]), (i, j, spot, drawn[-1], lay["options"][j])
    assert seen, "au moins une bulle de choix"


@pytest.mark.parametrize("open_", [False, True])
def test_the_advice_bubble_never_hides_the_food_gauge(monkeypatch, open_):
    """Le testeur A : la bulle du conseil (sept lignes) cachait la jauge des
    vivres de la fiche. Elle ne couvre ni les jauges ni sa pastille, et fait
    quatre lignes au plus (deux, la fiche repliee : 2026-12-20)."""
    from src.kora import objectifs
    st, play, band, other = _two_bands()
    r = play.renderer
    long = "menez-la au repère (13 lieues au sud-ouest, environ 4 semaines de marche) : elle y passe l'hiver sans perte"
    tips = [{"kind": "lieu", "text": long, "short": "Au repère : 4 semaines", "icon": "pas", "marks": []},
            {"kind": "aide", "text": "sa réserve pleine, déposez le reste dans une cache, ici (Déposer) : environ 40 vivres de plus", "short": "x", "icon": "camp", "marks": []},
            {"kind": "savoir", "text": "apprenez Fumage et séchage (Savoirs) : la réserve tient deux semaines de plus par personne", "short": "y", "icon": "savoir", "marks": []}]
    rows = objectifs.advice_rows(tips)
    assert len(rows) == 2 and rows[1][0].startswith("Ou : sa réserve pleine") and "Fumage" not in str(rows), rows
    real_food = objectifs.band_food
    chip = [("pas", "Au repère : 4 semaines", "conseil")]
    monkeypatch.setattr(objectifs, "band_food", lambda state, b: dict(real_food(state, b) or {}, advice_rows=rows, chips=chip, tone="mauvais") if b.id == band.id else real_food(state, b))
    monkeypatch.setattr(situations, "plan_of", lambda state, b: tips if b.id == band.id else [])
    play.selected = band.id
    play.card_open = open_
    st.tick_count += 1
    _frames(play, 3)
    gauges = r.band_hits["gauges"]
    drawn = []
    real = theme.tooltip
    monkeypatch.setattr(theme, "tooltip", lambda surf, lines, *a, **k: drawn.append((lines, real(surf, lines, *a, **k))) or drawn[-1][1])
    # La pastille du conseil : la derniere de la rangee (objectifs.food_chips).
    slot = r.band_hits["slot"]
    found = None
    for x in range(slot[0] + 6, slot[0] + slot[2] - 6, 12):
        drawn.clear()
        monkeypatch.setattr(pygame.mouse, "get_pos", lambda x=x: (x, slot[1] + 8))
        _frames(play, 2)
        hit = [d for d in drawn if d[1] and any("Conseil" in str(row[0]) for row in d[0])]
        if hit:
            found = hit[-1]
            break
    assert found is not None, "la bulle du conseil s'ouvre au survol de sa pastille"
    lines, rect = found
    assert len(lines) <= (4 if open_ else 2), [row[0] for row in lines]
    for g in gauges:
        assert not theme.overlap(rect, g), (rect, g)


def test_the_promised_place_of_a_choice_is_never_drawn_on_the_band_card(monkeypatch):
    """Le testeur B : le survol du choix 2 dessinait le but de la marche SUR
    la fiche de la bande. Un lieu sous la fiche : la pointe se pose a son
    bord, hors d'elle, et dit « sous la fiche »."""
    from src.kora import render_panels
    from src.kora.globe import pixel_to_hex_globe, view_params
    from src.kora.layout import HUD_HEIGHT
    st, play, band, other = _two_bands()
    r = play.renderer
    play.selected = band.id
    _frames(play, 3)
    card = r.band_hits["box"]
    spot = (card[0] + card[2] // 2, card[1] + card[3] // 2)
    gcx, gcy, focal, dist = view_params(play.zoom, play.sw, play.sh, HUD_HEIGHT)
    hx = pixel_to_hex_globe(spot[0], spot[1], st.world, *play.cam(), gcx, gcy, focal, dist)
    assert hx is not None
    modal = (W // 2 - 200, 120, 400, 300)
    render_panels._mark_aim(r, st, {"hex": hx, "walk": 3, "band": band.id}, modal)
    assert r.aim_tag is not None and r.aim_arrow is not None, "une pointe, pas l'anneau sur la fiche"
    assert not theme.overlap(r.aim_arrow, card), (r.aim_arrow, card)
    assert not theme.overlap(r.aim_tag, card), (r.aim_tag, card)


# --- I7 : chaque chose sur une ligne qui tient ---------------------------------------------


def test_the_lines_the_testers_found_cut_now_fit():
    """Les deux testeurs : les Reglages (« ...arrête toujours le te… »), la
    liste des Decisions (« Prestige 80 a… »), la fiche (« ...au printemps
    … »), la bulle d'un lieu (« campem… »). Chaque ligne tient entiere ; ce
    qui ne tient pas perd ses precisions ou se compte (« et 2 autres »)."""
    from src.kora import render, render_decisions, render_menu
    pygame.init()
    pygame.display.set_mode((W, H))
    mini = theme.font("mini")
    room = render_menu.settings_layout(W, H)["box"][2] - 80
    for _key, _kind, _label, always in render_menu.PAUSE_ROWS:
        assert mini.size(always)[0] <= room, always
    missing = ["Un village (la troupe s'y lève)", "Un village à prendre à moins de 15 lieues", "Un peuple cordial : relation 20 au moins", "Prestige 80 au moins"]
    line = render_decisions.needs_line(mini, missing, render_decisions.LIST_W - 90)
    assert mini.size(line)[0] <= render_decisions.LIST_W - 90 and "…" not in line, line
    assert line.startswith("Un village · ") and "autre" in line and "(" not in line, line
    small = theme.font("petit")
    said = "À la limite : sa réserve tomberait à zéro dans environ 52 semaines, au printemps, pour les 35 bouches de la bande et ses deux clans."
    got = theme.fit_clauses(small, said, 400)
    assert small.size(got)[0] <= 400 and "…" not in got and got.startswith("À la limite : sa réserve tomberait à zéro"), got
    go = [("pas", "2 sem.", "neutre"), ("danger", "−14 là-bas", "perte"), ("danger", "pire que rester (−3)", "perte"), ("camp", "campement levé : −120 vivres", "perte")]
    rows = render.chip_rows(go, 300)
    assert len(rows) >= 2 and [c for row in rows for c in row] == go
    f = theme.font("mini_gras")
    for row in rows:
        assert sum(f.size(c[1])[0] + 30 for c in row) + 6 * (len(row) - 1) <= 300 or len(row) == 1, row


# --- I8 : de petites choses qui genent ----------------------------------------------------


def _settle(play, n=90):
    pygame.mouse.set_pos((W // 2, 120))
    _frames(play, n)


def test_a_click_on_the_chosen_band_keeps_it_chosen():
    """Le testeur A : un clic sur la bande deja choisie la deselectionnait,
    sa fiche partie ; qui la reclique pour la reprendre en main la perdait.
    Elle reste choisie (Echap la deselectionne)."""
    st, play, band, other = _two_bands()
    _pawn_at(play, band, (W // 2, H // 2))
    pawn = _pawn(play, band)
    play.now += 2.0
    _click(play, (int(pawn[0]), int(pawn[1])))
    assert play.selected == band.id
    assert play.renderer.band_hits, "sa fiche reste"


def test_tribu_follows_the_band_tab_goes_to_and_shows_its_neighbours():
    """Le testeur A : Tribu ouverte, Tab allait a la bande suivante, la ligne
    eclairee restait sur l'ancienne ; apres « Voir », deux autres clans a
    moitie sous le bord de Tribu. La ligne suit la bande choisie, et aller
    voir une bande pose aussi ses voisines dans la carte libre."""
    st, play, band, other = _two_bands()
    play.side_panel = "tribu"
    play.ui["tribe_pick"] = band.id
    _frames(play, 3)
    play.band_action("next")
    _settle(play)
    assert play.selected == other.id
    assert play.ui["tribe_pick"] == other.id, "la ligne de Tribu suit Tab"
    panel = play.renderer.side_hits["box"]
    from src.kora.layout import pawn_rect
    for b in (band, other):
        assert not theme.overlap(pawn_rect(_pawn(play, b)), panel), (b.id, _pawn(play, b), panel)


def test_f3_keeps_quiet_over_a_screen_that_stops_time():
    """Les deux testeurs : F3 posee sur le titre de la decision choisie ; le
    but d'un choix de carte coince sous elle. Sous un grand ecran ou une
    carte (le temps y est arrete), F3 ne se dessine pas ; fermes, elle
    revient."""
    st, play, band, other = _two_bands()
    play.show_engine = True
    _frames(play, 3)
    assert play.renderer.engine_box is not None
    play.open_screen("decisions")
    _frames(play, 3)
    assert play.renderer.engine_box is None, "pas sur Décisions"
    from src.kora import screens
    screens.close_all(play.ui)
    _frames(play, 3)
    assert play.renderer.engine_box is not None
    play.menu_open = True
    _frames(play, 3)
    assert play.renderer.engine_box is None, "pas sous le menu (Échap)"
    play.menu_open = False
    _frames(play, 3)
    assert play.renderer.engine_box is not None


def test_a_panel_let_go_on_the_tutorial_card_lands_beside_it():
    """Le testeur B : Peuples posee contre la fiche du tutoriel passait
    dessous (« ...PLES »). Lachee sur elle, elle se pose a cote."""
    from src.kora import fenetres
    from test_arbre_et_textes_coupes import _guided
    st, play = _guided("bande")
    r = play.renderer
    _frames(play, 2)
    box = tuple(r.tuto_hits["box"])
    play.side_panel = "peuples"
    _frames(play, 2)
    panel = r.side_hits["box"]
    off = (box[0] + box[2] - 40 - panel[0], box[1] + 20 - panel[1])
    got = fenetres.release(r, "panel:peuples", off)
    play.win_moves["panel:peuples"] = got
    _frames(play, 3)
    assert not theme.overlap(r.side_hits["box"], box), (r.side_hits["box"], box)


def test_a_card_that_reopens_under_a_still_mouse_waits_for_it_to_move():
    """Le testeur A : une carte remise « Plus tard » se rouvre a la meme
    place, son « Plus tard » exactement sous la souris. Ouverte seule sous
    la souris, elle ne prend pas un clic sans que la souris ait bouge (un
    reflexe), le temps d'un regard ; la souris bougee, si."""
    from src.kora import events
    st, play, band, other = _two_bands()
    inst = events._new_instance(st, events.EVENTS["loups"], st.viewer, band.id)
    assert events.fire(st, inst)
    uid = inst.uid
    play.open_event(uid)
    _frames(play, 3)
    at = _middle(play.renderer.event_hits["modal"]["close"])
    play.ui["event_open"] = None
    _frames(play, 2)
    pygame.mouse.set_pos(at)
    play.open_event(uid)
    play.now += 1.0
    _frames(play, 2)
    _ev(play, pygame.MOUSEBUTTONDOWN, at)
    _frames(play, 2)
    assert play.ui["event_open"] == uid, "un clic sans bouger, une seconde apres : rien"
    near = (at[0] + 9, at[1])
    _ev(play, "move", near)
    _ev(play, pygame.MOUSEBUTTONDOWN, near)
    _frames(play, 2)
    assert play.ui["event_open"] != uid, "la souris bougee, « Plus tard » la ferme"
