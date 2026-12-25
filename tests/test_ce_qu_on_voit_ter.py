"""Ce qu'on voit est ce qu'on clique, troisieme tour (2026-12-12, tour 8 ter).
Deux testeurs qui ne connaissent pas le code ont rejoue la fusion du tour 8
bis :

  - un clic sur sa bande EN MARCHE (vue par sa fenetre sous la fiche, pour la
    verifier) l'arretait, sans rien demander : la marche qui la sauvait de la
    faim etait defaite. Un simple clic sur une bande ne defait jamais un
    ordre ; arreter, c'est Q ou le bouton ;
  - une carte remise « Plus tard » qui se rouvrait seule sous la souris
    prenait le clic donne sans bouger, 1 a 2 s puis 25 a 30 s apres : la
    garde ne durait que 1,5 s. Une souris immobile depuis l'ouverture n'a
    pas vise la carte, quel que soit le temps ;
  - et les autres defauts de l'interface du tour (le repere hors de l'ecran
    pris pour un vrai, les fenetres de la fiche, ce qui se pose sur ce qu'on
    lit, le journal coupe a l'an neuf).

Chaque test se juge sur ce que le joueur voit et fait (l'ecran dessine, les
gestes joues par la vraie boucle), et echoue sur le code d'avant (d0a5867)."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.kora import bands as bands_
from test_ce_qu_on_voit import _click, _ev, _middle
from test_corrections_testeur import W, H, _frames
from test_donnees_et_etiquettes import _pawn, _pawn_at, _two_bands

# La planete n'est qu'un fond pour ces essais (conftest._planete_simple).
pytestmark = pytest.mark.planete_simple


def _march(st, band, dcol=0, drow=6):
    from src.kora.world import axial_to_offset, offset_to_axial
    col, row = axial_to_offset(band.position)
    assert bands_.set_goto(st, band.id, offset_to_axial(col + dcol, row + drow))
    assert band.path


# --- 1 : un simple clic sur sa bande ne defait jamais un ordre ---------------------------------


def test_a_click_on_your_marching_band_never_stops_it():
    """Le testeur A (sa_partie, an 5 sem. 18) : la moitie qui part envoyee au
    repere (elle passe l'hiver la-bas), la carte glissee, la bande vue par
    sa fenetre sous la fiche ; un clic sur elle pour la verifier : « Le clan
    s'arrete la ou il est », l'alerte de faim revient. Le clic la garde
    choisie, la marche continue, aucun ordre ne part."""
    st, play, band, other = _two_bands()
    r = play.renderer
    _march(st, band)
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 3)
    box = r.band_hits["box"]
    # Sous la fiche, dans sa fenetre (le cas du testeur).
    _pawn_at(play, band, (box[0] + box[2] - 120, box[1] + 150))
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 40)
    pawn = _pawn(play, band)
    at = (int(pawn[0]), int(pawn[1]))
    # DEPUIS LE TOUR 8 QUATER : la fiche reste pleine (plus de fenetre) ; le
    # clic tombe sur la fiche, il ne defait rien non plus.
    path = list(band.path)
    play.now += 2.0
    _click(play, at)
    _frames(play, 3)
    assert play.selected == band.id, "elle reste choisie"
    assert list(band.path) == path, "un clic sur elle ne defait pas sa marche"
    assert not any("s'arrête" in t["text"] for t in play.toasts), [t["text"] for t in play.toasts]
    # Sur la carte (pas sous la fiche), de meme.
    _pawn_at(play, band, (W // 2 + 100, H // 2))
    pawn = _pawn(play, band)
    play.now += 2.0
    _click(play, (int(pawn[0]), int(pawn[1])))
    assert list(band.path) == path and play.selected == band.id
    # Q l'arrete, lui.
    play._on_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_q, mod=0, unicode="q", scancode=0))
    _frames(play, 3)
    assert not band.path, "Q arrête"


# --- 2 : une carte ouverte seule sous une souris immobile -------------------------------------


def _card_under_mouse(play, band):
    """Une carte a decider ouverte seule (sa derniere semaine), son « Plus
    tard » sous la souris restee la : rend (uid, le point de « Plus tard »)."""
    from src.kora import events
    st = play.state
    inst = events._new_instance(st, events.EVENTS["loups"], st.viewer, band.id)
    assert events.fire(st, inst)
    uid = inst.uid
    play.open_event(uid)
    _frames(play, 3)
    at = _middle(play.renderer.event_hits["modal"]["close"])
    play.ui["event_open"] = None
    pygame.mouse.set_pos(at)
    play.open_event(uid)
    _frames(play, 3)
    return uid, at


def _still_click(play, at):
    """Le clic de l'outil de pilotage (tools/partie_pilotee : « clic ») avant
    sa correction : six mouvements de distance nulle, puis appuyer et
    relacher au meme point. Une vraie souris immobile n'envoie aucun
    mouvement : la garde doit juger sur la position."""
    for _ in range(6):
        _ev(play, "move", at)
        _frames(play, 1)
    _ev(play, pygame.MOUSEBUTTONDOWN, at)
    _frames(play, 4)
    _ev(play, pygame.MOUSEBUTTONUP, at)
    _frames(play, 3)


def test_a_card_reopened_under_a_still_mouse_waits_for_the_mouse_to_move():
    """Les testeurs A (2 fois sur 2) et B : une carte remise « Plus tard »
    se rouvre seule a sa derniere semaine, « Plus tard » sous la souris ; un
    clic donne sans bouger, 1 a 2 s puis 25 a 30 s apres, l'a remise de
    nouveau (elle s'est decidee d'office). La garde ne durait que 1,5 s. Une
    souris immobile depuis l'ouverture n'a pas vise la carte, quel que soit
    le temps : son bouton ne s'allume pas, le clic ne la touche pas, une
    nouvelle dit de bouger la souris ; bougee, le clic est pour elle. (Et
    2026-12-24 : prevenu, il reclique au meme endroit, c'est voulu ; voir le
    test suivant.)"""
    st, play, band, other = _two_bands()
    uid, at = _card_under_mouse(play, band)
    play.now += 30.0
    _frames(play, 3)
    _still_click(play, at)
    assert play.ui["event_open"] == uid, "un clic sans bouger, 30 s apres : la carte reste"
    # DEPUIS LE TOUR 8 QUATER (le testeur A : la nouvelle arrivait a 500
    # pixels de la carte) : une note a la souris, la ou on regarde.
    from src.kora import theme as theme_
    _frames(play, 1)
    assert theme_.mouse_note_shown() and "Cliquez encore" in theme_._NOTE["text"], "une note, à la souris, dit pourquoi"
    assert theme_._gap(theme_.mouse_note_rect(), *at) <= 40
    # La souris bougee (au-dela de quelques pixels), puis revenue : le clic est pour elle.
    _ev(play, "move", (at[0] + 20, at[1] + 4))
    _frames(play, 2)
    _click(play, at)
    assert play.ui["event_open"] != uid, "la souris bougee : « Plus tard » la ferme"


def test_a_second_click_on_a_card_opened_under_the_mouse_is_wanted():
    """2026-12-24 (le testeur du pays qui coule : un clic voulu, refuse sans
    qu'il le voie, lui a coute un an et demi de recherche) : le premier clic
    previent ; le second, au meme endroit, compte (jamais la fin d'un double
    clic : STILL_AGAIN)."""
    st, play, band, other = _two_bands()
    uid, at = _card_under_mouse(play, band)
    _still_click(play, at)
    play.now += 0.2
    _still_click(play, at)
    assert play.ui["event_open"] == uid, "un double clic : la carte reste"
    play.now += 0.9
    _still_click(play, at)
    assert play.ui["event_open"] != uid, "prevenu, il reclique : c'est voulu"


def test_a_card_reopened_under_a_still_mouse_lights_nothing_under_it():
    """Ce qu'on voit est ce qu'on clique : tant que la souris n'a pas bouge,
    le bouton sous elle ne s'allume pas (il ne prend pas le clic) ; bougee
    dessus, il s'allume."""
    from src.kora import theme as theme_
    st, play, band, other = _two_bands()
    uid, at = _card_under_mouse(play, band)
    seen = []
    real = theme_.button

    def spy(surf, rect, label, *a, **k):
        if label == "Plus tard":
            seen.append(a[2] if len(a) > 2 else k.get("hover"))
        return real(surf, rect, label, *a, **k)

    theme_.button = spy
    try:
        _frames(play, 2)
        assert seen and not seen[-1], "souris immobile : « Plus tard » ne s'allume pas"
        _ev(play, "move", (at[0] + 10, at[1]))
        _frames(play, 2)
        assert seen[-1], "la souris bougee dessus : il s'allume"
    finally:
        theme_.button = real



def test_a_card_reopened_under_a_still_mouse_opens_no_word_bubble_under_it():
    """Joue (2026-12-12, partie_an6 en 1920x1080) : la querelle de chasseurs
    remise « Plus tard » se rouvre seule a sa derniere semaine, la souris
    restee sur la pastille « attachement des clans présents » ; la bulle du
    mot « Attachement » s'ouvrait aussitot et cachait le titre des choix 1
    et 2. Rien ne s'ouvre sous une souris qui n'a pas bouge ; bougee, si."""
    from src.kora import events, theme as theme_
    st, play, band, other = _two_bands()
    inst = events._new_instance(st, events.EVENTS["querelle"], st.viewer, band.id)
    assert events.fire(st, inst)
    play.open_event(inst.uid)
    play.ui["event_still"] = None
    pygame.mouse.set_pos((5, H - 5))
    _frames(play, 3)
    # La souris sur la pastille « attachement des clans présents » du choix
    # 2 (son second rang), point par point, jusqu'a la bulle du mot entier.
    rect = play.renderer.event_hits["modal"]["options"][1]
    at = None
    for dx in range(8, int(rect[2]) - 4, 16):
        pt = (int(rect[0] + dx), int(rect[1] + rect[3] - 18))
        pygame.mouse.set_pos(pt)
        _ev(play, "move", pt)
        _frames(play, 1)
        if any(str(line).startswith("Attachement") for _r, lines in theme_.tips_seen() for line in lines):
            at = pt
            break
    assert at is not None, "la bulle du mot s'ouvre au survol, la souris bougee"
    # Remise, puis rouverte seule sous la souris restee la.
    play.ui["event_open"] = None
    pygame.mouse.set_pos(at)
    play.open_event(inst.uid)
    _frames(play, 4)
    assert not theme_.tips_seen(), ("souris immobile : aucune bulle", theme_.tips_seen())
    _frames(play, 30)
    assert not theme_.tips_seen(), "ni une demi-seconde apres"
    _ev(play, "move", (at[0] + 8, at[1]))
    pygame.mouse.set_pos((at[0] + 8, at[1]))
    _frames(play, 2)
    _ev(play, "move", at)
    pygame.mouse.set_pos(at)
    _frames(play, 3)
    assert theme_.tips_seen(), "la souris bougee : la bulle revient"


def _place_bubble(play) -> bool:
    """La bulle du lieu sous la souris est-elle a l'ecran ?"""
    return play.renderer.hover_rect is not None


def test_what_leaves_from_under_a_still_mouse_opens_no_place_bubble(monkeypatch):
    """Le testeur B : une alerte partie de sous la souris, la bulle du lieu
    s'ouvrait aussitot, posee sur les alertes de gauche ; au depart, la
    souris restee sur « Tutoriel » ouvrait une bulle sur la fiche. La souris
    n'a pas bouge : elle ne visait pas la carte dessous. Pas de bulle avant
    qu'elle bouge ; bougee, la bulle revient."""
    from src.kora import objectifs
    st, play, band, other = _two_bands()
    r = play.renderer
    fake = [{"key": "savoir", "text": "Aucun savoir à l'étude", "tone": "alerte", "icon": "savoir", "action": "tab_savoirs", "tip": ""}]
    monkeypatch.setattr(objectifs, "alertes", lambda state, *a, **k: list(fake))
    _frames(play, 3)
    assert r.alert_hits, "une alerte à gauche"
    rect = r.alert_hits[-1][0]
    at = (rect[0] + rect[2] // 2, rect[1] + rect[3] // 2)
    # La bande pres de la, la carte connue sous l'alerte.
    pygame.mouse.set_pos((W // 2, 160))
    _pawn_at(play, band, (at[0] + 60, at[1] + 70))
    _frames(play, 3)
    pygame.mouse.set_pos(at)
    _ev(play, "move", at)
    _frames(play, 3)
    # L'alerte part (sa cause reglee) ; la souris ne bouge pas.
    monkeypatch.setattr(objectifs, "alertes", lambda state, *a, **k: [])
    _frames(play, 90)
    assert not r.alert_hits, "partie"
    assert not _place_bubble(play), "la souris n'a pas bouge : pas de bulle du lieu"
    moved = (at[0] + 12, at[1])
    pygame.mouse.set_pos(moved)
    _ev(play, "move", moved)
    _frames(play, 40)
    assert _place_bubble(play), "bougee : la bulle du lieu"
    # La partie qui s'ouvre sous la souris restee la (app.play : still_start).
    spot = (at[0] + 220, at[1] + 40)
    pygame.mouse.set_pos(spot)
    play.still_start(spot)
    _frames(play, 40)
    assert not _place_bubble(play), "au départ, la souris restee la : pas de bulle"
    pygame.mouse.set_pos((spot[0] + 12, spot[1]))
    _ev(play, "move", (spot[0] + 12, spot[1]))
    _frames(play, 40)
    assert _place_bubble(play), "bougee : la bulle"

# --- 6 : le journal ne coupe pas un hiver au passage de l'an ----------------------------------


def test_the_journal_keeps_one_winter_famine_on_one_line_across_the_new_year():
    """Les testeurs A et B : Raan, « an 9, semaines 50 à 52 · 14 morts » puis
    « an 10, semaines 1 à 3 · 12 morts », quand la nouvelle disait « Famine :
    26 morts dans le clan de Raan, en 6 fois » ; la ligne du calendrier « Le
    printemps commence... » (an 10, semaine 1) etait entre les deux. Le
    meme hiver : une ligne, la somme, les dates de bout en bout. Deux hivers
    differents restent deux lignes ; une autre histoire entre les deux, aussi."""
    from src.kora import log
    from src.kora.log import LogEntry, LogKind
    seq = iter(range(1, 100))
    raan = "Famine : {} morts dans le clan de Raan."
    rows = []
    for year, week, n in ((9, 50, 4), (9, 51, 5), (9, 52, 5)):
        rows.append(LogEntry(year, week, LogKind.SURVIE, raan.format(n), seq=next(seq)))
    rows.append(LogEntry(10, 1, LogKind.SAISON, "Printemps commence.", seq=next(seq)))
    for year, week, n in ((10, 1, 4), (10, 2, 4), (10, 3, 4)):
        rows.append(LogEntry(year, week, LogKind.SURVIE, raan.format(n), seq=next(seq)))
    rows.append(LogEntry(10, 3, LogKind.SURVIE, "Famine : 5 morts dans le clan de Nearsen.", seq=next(seq)))
    for newest in (True, False):
        shown = log.group_repeats(sorted(rows, key=lambda e: e.seq, reverse=newest))
        famine = [g for g in shown if "Raan" in g["text"]]
        assert len(famine) == 1, [(g["text"], g["count"]) for g in shown]
        g = famine[0]
        assert g["text"] == "Famine : 26 morts dans le clan de Raan.", g["text"]
        assert g["count"] == 6
        assert log.log_span(g["first"], g["entry"]) == "an 9 sem. 50 à an 10 sem. 3"
        assert any(g["text"].startswith("Le printemps") for g in shown), "la ligne du calendrier reste"
    # Deux hivers : la meme phrase, un an d'ecart, le calendrier seul entre les deux.
    far = [
        LogEntry(9, 50, LogKind.SURVIE, raan.format(3), seq=1),
        LogEntry(10, 1, LogKind.SAISON, "Printemps commence.", seq=2),
        LogEntry(10, 14, LogKind.SAISON, "Été commence.", seq=3),
        LogEntry(10, 50, LogKind.SURVIE, raan.format(2), seq=4),
    ]
    assert sum(1 for g in log.group_repeats(far) if "Raan" in g["text"]) == 2, "deux hivers, deux lignes"
    # Le Journal filtre « Survie » (2026-12-13, le testeur de la 0.36.0) : le
    # calendrier n'y est pas, rien ne separe les deux hivers ; ils restent
    # deux lignes (log.REPEAT_GAP), et chacune dit SES morts.
    survie = [e for e in far if e.kind == LogKind.SURVIE]
    for newest in (True, False):
        shown = log.group_repeats(sorted(survie, key=lambda e: e.seq, reverse=newest))
        assert [g["text"] for g in shown if "Raan" in g["text"]] == (
            ["Famine : 2 morts dans le clan de Raan.", "Famine : 3 morts dans le clan de Raan."] if newest
            else ["Famine : 3 morts dans le clan de Raan.", "Famine : 2 morts dans le clan de Raan."]
        ), "deux hivers, deux lignes, sans le calendrier entre eux"
    # Le meme hiver, filtre : une ligne (les semaines 50 a 3, une pause de deux semaines comprise).
    same = [e for e in rows if e.kind == LogKind.SURVIE and "Raan" in e.text]
    assert len(log.group_repeats(same)) == 1


# --- 3 : le repere hors de l'ecran ne ressemble pas au repere ----------------------------------


def test_an_advice_marker_off_screen_is_a_tab_at_the_screen_edge_not_a_marker_on_the_card(monkeypatch):
    """Le testeur A (sa_partie, an 5 sem. 18, la carte glissee) : la bande
    sous la fiche, son repere hors de l'ecran plus bas ; le rond du repere,
    « 2 sem. » et une petite pointe poses contre le bord haut de la fiche : il
    l'a pris pour un troisieme repere. Le repere hors de l'ecran est un onglet
    AU BORD DE L'ECRAN, dans sa direction, qui dit ce que fait son clic
    (« Voir le repère ») ; jamais contre la fiche ; un clic mene la camera."""
    from src.kora import situations
    from src.kora.world import axial_to_offset, offset_to_axial
    from test_ce_qu_on_voit import _Plan
    st, play, band, other = _two_bands()
    r = play.renderer
    col, row = axial_to_offset(band.position)
    where = offset_to_axial(col, row + 14)
    monkeypatch.setattr(situations, "plan_of", _Plan(band.id, where).plan_of)
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 3)
    box = r.band_hits["box"]
    # A gauche, au-dessus du bouton des cartes (le cas du testeur : le bord
    # bas, sous le lieu, est pris ; l'ancien repere remontait vers la bande
    # jusqu'au bord haut de la fiche).
    _pawn_at(play, band, (box[0] + 150, box[1] + 60))
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 4)
    edge = r.advice_edge
    assert edge is not None, "le repere hors de l'écran se signale"
    rect = edge[0]
    box = r.band_hits["box"]
    gap_to_card = box[1] - (rect[1] + rect[3])
    assert not (0 <= gap_to_card <= 30 and rect[0] < box[0] + box[2]), ("pas contre le bord haut de la fiche", rect, box)
    assert rect[1] + rect[3] >= H - 40, ("au bord bas de l'écran, dans sa direction", rect)
    assert not any(rect[0] < c[0] + c[2] and c[0] < rect[0] + rect[2] and rect[1] < c[1] + c[3] and c[1] < rect[1] + rect[3] for c in r.cover_rects() if tuple(c) != tuple(rect)), "ni sur la fiche ni sur les nouvelles"
    # Il dit ce que fait son clic : sa bulle au survol.
    pygame.mouse.set_pos((rect[0] + rect[2] // 2, rect[1] + rect[3] // 2))
    _frames(play, 3)
    assert r.advice_edge_tip is not None and "hors de l'écran" in r.advice_edge_tip[0][0][0]
    path = list(band.path)
    play.now += 2.0
    _click(play, (rect[0] + rect[2] // 2, rect[1] + rect[3] // 2), frames=3)
    assert play.cam_goal is not None, "la camera y va"
    assert list(band.path) == path, "aucun ordre"


# --- 4 : une fenetre se lit comme une fenetre ; toutes vos bandes ------------------------------


def test_things_under_a_slab_get_tabs_outside_it_that_never_overlap():
    """DEPUIS LE TOUR 8 QUATER (2026-12-12 ; les fenetres percees dans la
    fiche cachaient son texte) : chaque chose dont le milieu est sous une
    dalle a un onglet hors d'elle, a son bord ; deux onglets ne se touchent
    pas ; une chose hors de la dalle n'en a pas."""
    from src.kora.layout import under_tabs
    slab = (12, 480, 570, 330)
    things = [("but", (300, 709), (120, 22)), ("duree", (330, 712), (90, 22)), ("loin", (900, 100), (60, 22))]
    tabs = under_tabs([slab], things, (6, 60, 1460, 858))
    keys = [t[0] for t in tabs]
    assert "loin" not in keys and "but" in keys and "duree" in keys, keys
    from src.kora import theme
    for _k, rect, _side, _s in tabs:
        assert not theme.overlap(rect, slab), rect
    assert not theme.overlap(tabs[0][1], tabs[1][1]), tabs


def test_every_band_of_yours_under_the_card_has_a_tab():
    """Le testeur A : seule la bande choisie se voyait ; un autre clan passe
    sous la fiche, pas du tout. DEPUIS LE TOUR 8 QUATER : chacune de vos
    bandes sous la fiche a son onglet a son bord."""
    st, play, band, other = _two_bands()
    r = play.renderer
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 3)
    box = r.band_hits["box"]
    # La bande choisie hors de la fiche, l'autre dessous.
    _pawn_at(play, other, (box[0] + box[2] // 2, box[1] + box[3] // 2))
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 4)
    pawn = _pawn(play, other)
    at = (int(pawn[0]), int(pawn[1]))
    box = r.band_hits["box"]
    assert box[0] <= at[0] <= box[0] + box[2] and box[1] <= at[1] <= box[1] + box[3], "l'autre clan est sous la fiche"
    assert any(t[1] == "band" and t[2] == other.id for t in r.under_tabs), ("son onglet", r.under_tabs)


# --- 5 : une bulle ne se pose pas sur ce qu'on lit a cote -------------------------------------


def test_a_bubble_beside_its_thing_leaves_the_other_slabs_alone_when_it_can():
    """Le testeur B, au depart : la souris restee sur « 4. Fonder le village
    [V] », sa bulle couvrait la fiche de la bande. Une bulle posee a cote de
    ce qu'elle explique ne couvre pas une autre dalle de l'image (la fiche,
    les nouvelles) ni vos bandes, s'il y a une place pres de la souris."""
    from src.kora import theme
    from src.kora.theme import C
    pygame.display.set_mode((W, H))
    surf = pygame.Surface((W, H))
    column = (10, 300, 286, 175)
    step = (20, 445, 270, 20)
    card = (12, 492, 570, 313)
    theme.set_slabs([column, card])
    pygame.mouse.set_pos((290, 458))
    rows = [("Fonder le village [V]", C.os, "petit_gras")] + [("Une bande de 20 personnes au moins, sur un de vos campements près d'une terre à cultiver.", C.lin, "mini")] * 3
    rect = theme.tooltip(surf, rows, step[0], step[1] + step[3] + 4, 360, avoid=step)
    theme.end_frame(surf, (0, 0))
    assert theme.overlap(rect, card) == 0, ("pas sur la fiche", rect)
    assert theme.overlap(rect, step) == 0
    assert theme._gap(rect, 290, 458) <= theme.NEAR_MOUSE, "près de la souris"


def test_the_help_strip_of_a_card_button_leaves_the_column_and_your_band(monkeypatch):
    """Le testeur B : l'aide de « Scinder », posee au-dessus de la fiche,
    cachait les lignes 3 et 4 du chemin du premier village ; celle de
    « Réunir », la bande choisie. Elle se pose ou elle ne cache ni la
    colonne ni vos bandes ; sinon vos bandes se voient par une fenetre."""
    st, play, band, other = _two_bands()
    r = play.renderer
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 3)
    box = r.band_hits["box"]
    # La bande juste au-dessus de la fiche (le cas de « Réunir »).
    _pawn_at(play, band, (box[0] + 200, box[1] - 30))
    split = r.band_hits["buttons"]["split"]
    pygame.mouse.set_pos((split[0] + split[2] // 2, split[1] + 10))
    _frames(play, 4)
    from src.kora import theme
    assert theme.tips_seen(), "l'aide de Scinder"
    strip = theme.tips_seen()[-1][0]
    pawn = _pawn(play, band)
    seen = (int(pawn[0]) - 8, int(pawn[1]) - 8, 16, 16)
    covered = theme_overlap(strip, seen)
    assert not covered, ("la bande se voit", strip, pawn)
    column = r.goal_box
    if column:
        assert theme_overlap(strip, column) == 0, ("pas sur la colonne", strip, column)


def theme_overlap(a, b):
    from src.kora import theme
    return theme.overlap(a, b)


def test_the_path_of_a_leaving_half_starts_at_its_own_token_and_passes_under_the_other():
    """Le testeur A, deux fois : apres Scinder, les deux moities au meme
    point, ecartees a l'ecran ; le chemin pointille de celle qui part
    partait du point commun et passait sur le jeton de l'autre : « on croit
    que c'est l'autre qui part ». Aucun point du chemin sur un autre jeton."""
    st, play, band, other = _two_bands()
    r = play.renderer
    other.position = band.position
    other.fu, other.fv = band.fu, band.fv
    _march(st, band, dcol=0, drow=-6)
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _pawn_at(play, band, (W // 2, H // 2 - 40))
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 3)
    boxes = r.pawn_boxes
    mine = boxes[band.id]
    theirs = boxes[other.id]
    assert mine != theirs, "les deux jetons ecartes"
    from src.kora.theme import C
    bone = tuple(C.os[:3])
    hits = 0
    for x in range(theirs[0] + 3, theirs[0] + theirs[2] - 3):
        for y in range(theirs[1] + 3, theirs[1] + theirs[3] - 3):
            if tuple(r.screen.get_at((x, y))[:3]) == bone:
                hits += 1
    assert hits == 0, ("un point du chemin sur l'autre jeton", hits)


def test_the_engine_panel_sits_where_the_bar_bubbles_do_not_open():
    """Le testeur B : la bulle de la vitesse 5 se posait sur la fiche du
    moteur (F3) ; le testeur A : F3 couvrait le titre de Tribu. F3 se pose
    en bas, entre la fiche de la bande et les nouvelles, loin des bulles de
    la barre et des panneaux de droite."""
    st, play, band, other = _two_bands()
    r = play.renderer
    play._on_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F3, mod=0, unicode=""))
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 3)
    box = r.engine_box
    assert box is not None
    assert box[1] > H // 2, ("en bas", box)
    card = r.band_hits.get("box")
    assert card is None or theme_overlap(box, card) == 0, (box, card)


# --- 7 : les petits -----------------------------------------------------------------------------


def test_a_list_on_one_line_keeps_whole_names():
    """Le testeur B : « Ouvre : Pistes et repères, Récits autour du feu, P… »
    sur la carte du grand tournant « Le clan ». Une liste sur une ligne garde
    ses noms entiers, puis « et 2 autres »."""
    from src.kora import theme
    pygame.display.set_mode((W, H))
    f = theme.font("mini")
    names = ["Pistes et repères", "Récits autour du feu", "Parures et pigments", "Premières sépultures"]
    width = f.size("Ouvre : Pistes et repères, Récits autour du feu, Par")[0]
    line = theme.fit_list(f, "Ouvre : ", names, width)
    assert "…" not in line, line
    assert f.size(line)[0] <= width
    assert line.endswith("autres") or line.endswith("autre"), line
    shown = line[len("Ouvre : "):].rsplit(" et ", 1)[0]
    for part in shown.split(", "):
        assert part in names, (part, line)


def test_a_new_toast_never_shows_its_text_out_of_its_box():
    """Le testeur B (une image) : la nouvelle qui arrive, glissee depuis le
    bord droit du bloc et coupee a ce bord : son cadre droit manquait, son
    texte semblait deborder. Elle vient a sa place : a chaque image, la
    dalle entiere est dans le bloc."""
    st, play, band, other = _two_bands()
    r = play.renderer
    play.toasts.append({"text": "L'été commence à l'équateur ; il gagne les pôles semaine après semaine.", "age": 0.0, "seen": 0.0, "seq": -1, "hex": None,
                        "combat": False, "kind": "survie", "key": None, "texts": ["x"], "life": 60.0})
    pygame.mouse.set_pos((W // 2, 160))
    _frames(play, 1)
    from src.kora.layout import toast_box
    assert r.toast_rects, "la nouvelle est à l'écran"
    seen = r.toast_rects[-1][0]
    layer_w = r._toast_card(__import__("src.kora.theme", fromlist=["font"]).font("petit"), r.toast_rects[-1][2], "survie", False, 10_000, seen[3]).get_width() - 12
    assert seen[2] >= layer_w, ("la dalle entiere se voit dès la première image", seen, layer_w)


def test_the_band_card_keeps_its_size_when_the_camp_line_comes():
    """Le testeur B : la fiche grandissait vers le haut quand la ligne du
    campement venait (son haut de 495 a 475). Elle garde la place de cette
    ligne : camper ne change pas sa taille."""
    st, play, band, other = _two_bands()
    r = play.renderer
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 3)
    before = tuple(r.band_hits["box"])
    from src.kora import sites, tech
    tech.grant(st.tribes[band.tribe_id], "huttes")
    assert sites.make_camp(st, band.id) is not None, sites.camp_block(st, band.id)
    _frames(play, 3)
    from src.kora.render import card_view
    lines = card_view(st, band)[1]
    assert any(line.startswith("Ici : Campement") for line in lines), ("la ligne du campement est la", lines)
    after = tuple(r.band_hits["box"])
    assert before == after, (before, after)


def test_going_to_see_a_band_with_tribu_open_frames_it_above_the_card_and_no_neighbour_straddles():
    """Le testeur A (partie_an6, Tribu ouverte, de tres loin) : « Voir » sur
    le clan de Diar le posait tout contre le bord haut de la fiche, et le
    clan de Nearsen a moitie sous le bord gauche de Tribu, son nombre coupe
    (« 3 »). Tribu ouverte, la fiche prend presque toute la largeur libre :
    la bande se pose au milieu de la place au-dessus d'elle ; et aucune autre
    de vos bandes n'est a cheval sur le bord d'une fenetre."""
    from src.kora import theme
    st, play, band, other = _two_bands()
    play._on_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_b, mod=0, unicode="b"))
    pygame.mouse.set_pos((W // 2, 160))
    _frames(play, 4)
    assert play.side_panel == "tribu"
    r = play.renderer
    card = r.band_hits["box"]
    panel = play.panel_box_now(W, H)
    sx, sy = play.frame_spot()
    assert sy + 48 <= card[1] - 20, ("pas contre le bord haut de la fiche", sy, card)
    for off in ((215, -110), (230, 40), (-200, -60)):
        sx, sy = play.frame_spot([], [], [off])
        rect = (sx + off[0] - 16, sy + off[1] - 16, 64, 32)
        cut = theme.overlap(rect, panel)
        assert cut == 0 or cut == rect[2] * rect[3], ("a cheval sur le bord de Tribu", off, (sx, sy), panel)
