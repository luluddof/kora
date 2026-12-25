"""LA FICHE DE LA BANDE, PETITE ET DEPLACABLE (2026-12-20 ; sa demande : « faut
pouvoir deplacer », puis « les pop up et interface de description prennent
trop de place [...] on dirait un site couvert de pub »).

  - repliee, elle couvre moins de 5 % de la carte (avant : 15 %) ; une ligne
    de plus seulement quand quelque chose menace ou bloque ;
  - elle s'attrape par son titre ; la place et le pli que le joueur lui donne
    restent : d'une bande a l'autre, fermee puis rouverte, d'une partie a
    l'autre (reglages.json), ramenee dans un ecran plus petit ; un double
    clic sur son titre la remet a sa place de depart ;
  - ses boutons ne bougent pas quand une ligne vient, meme contre le haut ;
  - ses bulles : deux lignes au plus ;
  - ce qui depend de sa place la suit : les clics, la colonne de gauche, les
    nouvelles, les onglets, le repere, la camera ; le tutoriel la montre
    depliee sans changer le choix du joueur.
Par la vraie boucle (Play._on_event, Play._frame), sur ce qui est dessine."""

import json
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.kora import app, fenetres, layout, objectifs, orders, partie, partie_carte, persist, render_fiche, theme, tutoriel
from src.kora.layout import BAND_BUTTONS, HUD_HEIGHT, MAP_BUTTON_H, band_card_box, band_card_layout, toast_box
from test_corrections_testeur import H, W, _click, _frames
from test_donnees_et_etiquettes import _pawn, _pawn_at, _two_bands

# La planete n'est qu'un fond pour ces essais (conftest._planete_simple).
pytestmark = pytest.mark.planete_simple

FREE = (W // 2 + 320, 150)  # un point de la carte, loin de tout


def _mid(rect):
    return (int(rect[0] + rect[2] / 2), int(rect[1] + rect[3] / 2))


def _mouse(play, kind, at, buttons=(0, 0, 0)):
    pygame.mouse.set_pos(at)
    if kind == pygame.MOUSEMOTION:
        play._on_event(pygame.event.Event(kind, pos=at, rel=(1, 1), buttons=buttons))
    else:
        play._on_event(pygame.event.Event(kind, pos=at, button=1))
    _frames(play, 1)


def _title(play):
    """Un point du titre de la fiche."""
    x, y, _w, _h = play.renderer.band_hits["head"]
    return (x + 60, y + 16)


def _drag(play, to, steps=4, release=True):
    """Le titre glisse jusqu'a poser le coin haut gauche de la fiche en `to`."""
    start = _title(play)
    box = play.renderer.band_hits["box"]
    end = (start[0] + to[0] - box[0], start[1] + to[1] - box[1])
    _mouse(play, pygame.MOUSEBUTTONDOWN, start)
    for i in range(1, steps + 1):
        _mouse(play, pygame.MOUSEMOTION, (start[0] + (end[0] - start[0]) * i // steps, start[1] + (end[1] - start[1]) * i // steps), (1, 0, 0))
    if release:
        _mouse(play, pygame.MOUSEBUTTONUP, end)
    return end


def _away(play, n=2):
    _mouse(play, pygame.MOUSEMOTION, FREE)
    _frames(play, n)


def _key(play, key, uni=""):
    play._on_event(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode=uni, scancode=0))
    _frames(play, 1)


def _reopened(play, size=(W, H)):
    """La meme partie rouverte (une autre partie lue : les memes reglages)."""
    r = play.renderer.__class__(pygame.display.set_mode(size))
    again = partie.Play(r, None, app._start_view(play.state, partie_carte.first_player_band(play.state), *size))
    _frames(again, 3)
    return again


def _game():
    st, play, band, other = _two_bands()
    _away(play)
    play.now += 2.0
    return st, play, band, other


# --- sa taille -----------------------------------------------------------------------------


def test_folded_it_takes_less_than_five_percent_of_the_map():
    """A 1536 x 864 (son ecran) : repliee, meme quand quelque chose menace,
    moins de 5 % de la carte ; depliee, moins des deux tiers d'avant (570 x
    335)."""
    st, play, band, other = _game()
    area = W * (H - HUD_HEIGHT)
    box = play.renderer.band_hits["box"]
    assert box[2] * box[3] < 0.04 * area, box
    worst = band_card_layout(W, H, slot=layout.CARD_SLOT_H)["box"]
    assert worst[2] * worst[3] < 0.05 * area, worst
    play.card_toggle()
    _frames(play, 2)
    box = play.renderer.band_hits["box"]
    assert box[2] * box[3] < 0.67 * 570 * 335, box


def test_its_layout_holds_together_folded_and_open():
    """Chaque ordre, « Arrêter » et la pointe dans la fiche, sans se toucher ;
    la pointe d'une fiche repliee est sous celle qui la replie : deux clics au
    meme endroit l'ouvrent et la ferment ; son bas et ses boutons ne bougent
    pas quand elle a plus de lignes ; elle se pose au-dessus du bouton des
    cartes."""
    button = layout.map_mode_layout(1280, 720)["button"]
    folded = band_card_layout(1280, 720)
    opened = band_card_layout(1280, 720, 3, open_=True, slot=18)
    for lay in (folded, opened):
        bx, by, bw, bh = lay["box"]
        assert bx == button[0] and by + bh == button[1] - 8
        rects = list(lay["buttons"].values()) + [lay["fold"]]
        assert set(lay["buttons"]) == {k for k, _l in BAND_BUTTONS} | {"halt"}
        for i, r in enumerate(rects):
            assert bx < r[0] and r[0] + r[2] < bx + bw and by < r[1] and r[1] + r[3] < by + bh, (r, lay["box"])
            assert not any(theme.overlap(r, q) for q in rects[i + 1:]), (r, rects)
        for key, r in lay["buttons"].items():
            assert layout.band_card_hit(lay, *_mid(r)) == key
        assert layout.band_card_hit(lay, *_mid(lay["fold"])) == "fold"
        assert layout.band_card_hit(lay, bx + 30, by + 12) == "card"
    assert layout.band_card_hit(opened, *_mid(folded["fold"])) == "fold"
    assert band_card_layout(1280, 720, slot=layout.CARD_SLOT_H)["buttons"] == folded["buttons"]
    assert band_card_layout(1280, 720, 6, open_=True, slot=42)["buttons"] == opened["buttons"]


def test_every_button_name_fits_with_its_icon():
    """Depliee : chaque libelle possible (une bande, un clan, une troupe, un
    campement), son icone et sa touche tiennent ; jamais coupe."""
    pygame.init()
    pygame.display.set_mode((W, H))
    f, hint = theme.font("bouton_petit"), theme.font("mini")
    lay = band_card_layout(W, H, 3, open_=True)
    names = {key: [label] for key, label in BAND_BUTTONS}
    names["split"] += ["Détacher [S]"]
    names["merge"] += ["Rentrer [F]"]
    names["camp"] += ["Lever le camp [C]", "Cesser [C]", "Ravager [C]", "Confirmer ? [C]"]
    names["honor"] += ["Ost [H]"]
    names["army"] += ["Dissoudre [L]"]
    names["halt"] = [layout.HALT_LABEL]
    for key, labels in names.items():
        w, h = lay["buttons"][key][2:]
        for label in labels:
            head, touch = layout.split_hint(label)
            room = w - 2 - (max(12, h - 10) + 6 if key != "halt" else 0) - (hint.size(touch)[0] + 8 if touch else 0)
            assert f.size(head)[0] * 0.85 <= room, (label, f.size(head)[0], room)


# --- la deplacer ------------------------------------------------------------------------


def test_it_moves_by_its_title_and_gives_no_order(monkeypatch):
    """Attrapee par son titre, elle suit la souris ; la carte ne tourne pas,
    aucun ordre ne part, ni a l'appui ni au relacher ; son corps ne l'attrape
    pas (ni ne fait glisser la carte)."""
    st, play, band, other = _game()
    r = play.renderer
    seen = []
    monkeypatch.setattr(play, "issue", lambda *a, **k: seen.append(a))
    monkeypatch.setattr(play, "click_map", lambda *a, **k: seen.append(a))
    cam = play.cam()
    _drag(play, (700, 300))
    assert r.band_hits["box"][:2] == (700, 300)
    assert r.windows["card"].box == r.band_hits["box"], "la fenetre et la fiche, une seule place"
    assert not seen and play.cam() == cam and play.selected == band.id and not play.dragging
    # Ses boutons l'ont suivie : Arreter arrete, Scinder scinde, la ou on les voit.
    play.now += 2.0
    _away(play)
    body = (r.band_hits["box"][0] + 200, r.band_hits["bars"][1] + r.band_hits["bars"][3] - 2)
    _mouse(play, pygame.MOUSEBUTTONDOWN, body)
    _mouse(play, pygame.MOUSEMOTION, (body[0] + 80, body[1] + 60), (1, 0, 0))
    _mouse(play, pygame.MOUSEBUTTONUP, (body[0] + 80, body[1] + 60))
    assert r.band_hits["box"][:2] == (700, 300) and play.cam() == cam and not seen


def test_its_place_stays_from_band_to_band_and_game_to_game():
    """Les autres fenetres reviennent a leur place quand on les rouvre ;
    celle-ci NON : une autre bande, fermee puis rouverte, une autre partie."""
    persist.save_prefs({"pause_famine": True})
    st, play, band, other = _game()
    r = play.renderer
    _drag(play, (820, 240))
    _away(play)
    place = r.band_hits["box"]
    assert place[:2] == (820, 240)
    play.selected = other.id
    _frames(play, 2)
    assert r.band_hits["box"] == place
    play.selected = None
    _frames(play, 3)
    assert not r.band_hits and "card" not in r.windows
    play.selected = band.id
    _frames(play, 2)
    assert r.band_hits["box"] == place
    saved = json.loads(persist.prefs_path().read_text(encoding="utf-8"))["fiche"]
    home = band_card_box(W, H, place[3])
    assert saved == {"place": [820 - home[0], 240 - home[1]]}, "son pli : pas encore choisi"
    again = _reopened(play)
    assert again.renderer.band_hits["box"] == place
    # Les autres reglages restent.
    assert persist.load_prefs()["pause_famine"] is True


def test_a_smaller_window_brings_it_back_without_forgetting():
    """Posee au bord d'un grand ecran, l'ecran suivant plus petit : elle est
    entiere dans l'ecran ; le grand ecran revenu, elle est ou il l'avait
    posee."""
    st, play, band, other = _game()
    _drag(play, (1060, 700))
    _away(play)
    place = play.renderer.band_hits["box"]
    small = _reopened(play, (1024, 600))
    x, y, w, h = small.renderer.band_hits["box"]
    assert 0 <= x and x + w <= 1024 and HUD_HEIGHT <= y and y + h <= 600
    edge = fenetres.right_edge(small.renderer)
    assert x + w <= edge, "pas sur le rail des onglets"
    assert _reopened(play).renderer.band_hits["box"] == place


def test_a_double_click_on_its_title_sends_it_home():
    """Deux clics sur le titre : sa place de depart, et c'est garde ; un clic
    seul, ou un clic qui tremble, ne la deplace pas."""
    st, play, band, other = _game()
    r = play.renderer
    home = r.band_hits["box"]
    at = _title(play)
    _mouse(play, pygame.MOUSEBUTTONDOWN, at)
    _mouse(play, pygame.MOUSEMOTION, (at[0] + 2, at[1] + 1), (1, 0, 0))
    _mouse(play, pygame.MOUSEBUTTONUP, (at[0] + 2, at[1] + 1))
    assert r.band_hits["box"] == home and "card" not in play.win_moves
    play.now += 2.0
    _drag(play, (600, 200))
    _away(play)
    play.now += 2.0
    assert r.band_hits["box"] != home
    at = _title(play)
    for _ in range(2):
        _mouse(play, pygame.MOUSEBUTTONDOWN, at)
        _mouse(play, pygame.MOUSEBUTTONUP, at)
    _away(play)
    assert r.band_hits["box"] == home
    assert persist.load_prefs()["fiche"]["place"] is None
    assert play.win_drag is None, "la souris est rendue"


def test_a_spoiled_settings_file_changes_nothing():
    for bad in ("x", {"place": "ici"}, {"place": [1]}, {"place": [None, 3], "depliee": 1}, {"place": [1e9, 0]}):
        persist.save_prefs(persist.load_prefs() | {"fiche": bad})
        st, play, band, other = _two_bands()
        assert "card" not in play.win_moves and play.card_open is False, bad
        assert play.renderer.band_hits["box"][0] == 12


def test_dropped_on_a_window_it_lands_beside_it():
    """Lachee sur Tribu (elle passerait dessous) : a cote, entiere ; lachee
    sur le bouton des cartes (elle le cacherait) : a cote de lui."""
    st, play, band, other = _game()
    r = play.renderer
    play.side_panel = "tribu"
    _frames(play, 3)
    panel = r.side_hits["box"]
    _drag(play, (panel[0] + 10, panel[1] + 60))
    _away(play)
    box = r.band_hits["box"]
    assert box[2] > 0 and not theme.overlap(box, panel), (box, panel)
    play.side_panel = None
    _frames(play, 2)
    assert r.band_hits["box"] == box, "Tribu fermée, elle reste là où il l'a mise"
    button = r.mode_hits["button"]
    _drag(play, (40, H - 108))
    _away(play)
    assert not theme.overlap(r.band_hits["box"], button), (r.band_hits["box"], button)


def test_held_over_a_panel_it_does_not_vanish():
    """Un panneau qui la couvrirait la range ; pas pendant qu'il la promene."""
    st, play, band, other = _game()
    r = play.renderer
    play.side_panel = "tribu"
    _frames(play, 3)
    panel = r.side_hits["box"]
    end = _drag(play, (panel[0] + 10, panel[1] + 60), release=False)
    assert r.band_hits.get("box") and theme.overlap(r.band_hits["box"], panel), "encore en main"
    _mouse(play, pygame.MOUSEBUTTONUP, end)
    assert r.band_hits.get("box")


# --- ce qui vient, ses boutons ne bougent pas ---------------------------------------------


@pytest.mark.parametrize("top", [False, True])
def test_a_threat_adds_one_line_and_moves_no_button(top):
    """Rien ne menace : pas de ligne. Un clan indocile, la faim : une ligne,
    les boutons au meme endroit, meme la fiche posee contre le haut (la ligne
    se met sous eux)."""
    st, play, band, other = _game()
    r = play.renderer
    play.selected = other.id
    other.loyalty = 90
    _frames(play, 2)
    if top:
        _drag(play, (500, 0))
        _away(play)
        assert r.band_hits["box"][1] == HUD_HEIGHT
    calm = dict(r.band_hits)
    assert calm["slot"][3] == 0
    other.loyalty = 30
    st.tick_count += 1
    _frames(play, 2)
    tense = r.band_hits
    assert render_fiche.short(st, other)["threat"]["text"].startswith("Indocile")
    assert tense["buttons"] == calm["buttons"] and tense["fold"] == calm["fold"]
    assert tense["box"][3] == calm["box"][3] + layout.CARD_SLOT_H
    assert tense["slot"][3] > 0
    bx, by, bw, bh = tense["box"]
    assert by >= HUD_HEIGHT and by + bh <= H


def test_the_hunger_line_says_the_loss_and_the_advice(monkeypatch):
    """La faim annoncee : les morts et le conseil, deux pastilles entieres ;
    un clic sur le conseil FAIT le conseil (2026-12-25, le deuxieme joueur neuf :
    « Scinder : une moitié au repère » glissait la carte, rien n'etait scinde),
    puis la camera montre son repere."""
    st, play, band, other = _game()
    r = play.renderer
    hx = other.position
    chips = [("pas", "arrivée : 12 sem.", "neutre"), ("danger", "−5 en route", "perte"), ("danger", "−17 là-bas", "perte"),
             ("scinder", "Scinder : une moitié à chaque repère", "conseil")]
    real = objectifs.band_food
    monkeypatch.setattr(objectifs, "band_food", lambda state, b: dict(real(state, b) or {}, tone="mauvais", chips=chips, advice_rows=[("Conseil : scindez-la", "info")]))
    monkeypatch.setattr(render_fiche.situations, "plan_of", lambda state, b: [{"kind": "scinder", "short": "x", "text": "x", "icon": "pas", "marks": [{"hex": hx, "weeks": 3}]}])
    st.tick_count += 1
    cut = []
    fit = theme.fit
    monkeypatch.setattr(theme, "fit", lambda f, text, width: cut.append(text) or fit(f, text, width) if fit(f, text, width) != text else text)
    _frames(play, 2)
    assert [c[2] for c in render_fiche.short(st, band)["threat"]["chips"]] == ["perte", "perte", "conseil"]
    assert r.band_hits["advice"] is not None and not [t for t in cut if "Scinder" in t or "−" in t], cut
    play.now += 2.0
    went, done = [], []
    monkeypatch.setattr(play, "look_advice_free", lambda *a: went.append(a))
    monkeypatch.setattr(play, "band_action", lambda *a, **k: done.append(a))
    _click(play, _mid(r.band_hits["advice"][0]))
    assert went == [(band.id, hx)] and done == [("split",)]


def test_a_march_to_a_deadly_place_is_told_folded(monkeypatch):
    """Joue : un clic, la bande part vers un lieu ou 24 mourront l'hiver
    d'apres ; loin, donc « neutre » (sans rouge), et la fiche repliee ne
    disait rien. Une marche se decide maintenant : elle le dit."""
    st, play, band, other = _game()
    real = objectifs.band_food
    chips = [("pas", "arrivée : 3 sem.", "neutre"), ("danger", "−24 là-bas", "neutre")]
    monkeypatch.setattr(objectifs, "band_food", lambda state, b: dict(real(state, b) or {}, tone="neutre", chips=chips))
    st.tick_count += 1
    assert render_fiche.short(st, band)["threat"] is None, "sur place, loin : rien"
    band.path = [other.position]
    st.tick_count += 1
    assert render_fiche.short(st, band)["threat"] == {"chips": chips[1:]}


def test_chips_that_do_not_fit_are_dropped_never_cut():
    pygame.init()
    pygame.display.set_mode((W, H))
    chips = [("pas", "arrivée : 12 sem.", "neutre"), ("danger", "−5 en route", "perte"), ("danger", "−17 là-bas", "perte"), ("scinder", "Scinder : une moitié à chaque repère", "conseil")]
    for width in (120, 200, 260, 320, 380, 600):
        got = render_fiche.fit_chips(chips, width)
        assert got and len(render_fiche.chip_rows(got, width)) == 1, (width, got)
        assert "perte" in [c[2] for c in got], "ce qui menace reste"
    assert render_fiche.fit_chips(chips, 600) == chips
    assert ("scinder", "Scinder", "conseil") in render_fiche.fit_chips(chips, 300)


# --- la deplier -------------------------------------------------------------------------


def test_the_arrow_and_the_key_unfold_it_and_it_is_kept():
    """La pointe (ou O) la deplie ; un double clic ne la replie pas ; la meme
    souris la replie ; le choix reste d'une partie a l'autre."""
    st, play, band, other = _game()
    r = play.renderer
    small = r.band_hits["box"]
    at = _mid(r.band_hits["fold"])
    _click(play, at)
    _click(play, at)
    assert play.card_open and r.band_hits["box"][3] > small[3], "un double clic : une fois"
    assert persist.load_prefs()["fiche"]["depliee"] is True
    play.now += 1.0
    _frames(play, 2)
    _click(play, at)
    assert not play.card_open and r.band_hits["box"] == small, "au même endroit, elle se replie"
    _key(play, pygame.K_o, "o")
    _frames(play, 1)
    assert play.card_open
    _key(play, pygame.K_o, "o")
    play.selected = None
    _frames(play, 2)
    _key(play, pygame.K_o, "o")
    assert not play.card_open, "sans fiche, O ne fait rien"
    play.selected = band.id
    _frames(play, 2)
    _key(play, pygame.K_o, "o")
    assert _reopened(play).card_open


def test_open_it_says_everything_and_nothing_twice(monkeypatch):
    """Depliee : les gens, ce qu'ils font, le chef, le lieu, la prevision ; ni
    ligne vide, ni phrase de mode d'emploi, ni le compte des bandes (la
    bulle du titre)."""
    st, play, band, other = _game()
    r = play.renderer
    said = []
    real = theme.text
    monkeypatch.setattr(theme, "text", lambda surf, text, *a, **k: said.append(str(text)) or real(surf, text, *a, **k))
    r.card_open = True
    r.draw_band_card(st, band.id)
    text = " | ".join(said)
    assert "personnes" in text and "enfants" in text and "à la chasse" in text and "Chef de la tribu" in text and "hiver" in text, said
    assert "Clic : aller" not in text and "Votre peuple" not in text, said
    assert all(t.strip() for t in said), said
    rows = [t for t in said if t]
    assert len(rows) == len(set(rows)), ("une chose, une fois", rows)


def test_after_the_tutorial_it_stays_open_until_he_folds_it():
    """Le tutoriel nomme ses boutons : elle y est depliee ; ferme, elle le
    reste (le testeur 1 de la 0.37 : elle se repliait seule en icones sans
    nom). Repliee par lui (O) : son choix tient, tutoriel ou non."""
    st, play, band, other = _game()
    r = play.renderer
    small = r.band_hits["box"]
    tutoriel.guide_open(play, 2)
    _frames(play, 3)
    assert r.band_hits["box"][3] > small[3] and not play.card_open
    assert not theme.overlap(r.band_hits["box"], r.tuto_hits["box"]), "elles ne se couvrent pas"
    assert "fiche" not in persist.load_prefs()
    tutoriel.guide_close(play)
    _frames(play, 3)
    assert r.band_hits["box"][3] > small[3] and persist.load_prefs()["fiche"]["depliee"] is True
    _key(play, pygame.K_o, "o")
    _frames(play, 2)
    assert r.band_hits["box"] == small and persist.load_prefs()["fiche"]["depliee"] is False
    tutoriel.guide_open(play, 2)
    _frames(play, 3)
    assert r.band_hits["box"][3] > small[3]
    tutoriel.guide_close(play)
    _frames(play, 3)
    assert r.band_hits["box"] == small, "il l'avait repliée"


def test_under_the_tutorial_card_it_goes_home_until_it_closes():
    """Posee en haut a gauche, la ou s'ouvre la fiche du tutoriel : a sa place
    de depart pendant le tutoriel, puis la ou il l'avait mise."""
    st, play, band, other = _game()
    r = play.renderer
    play.card_chosen = True
    _drag(play, (40, 120))
    _away(play)
    place = r.band_hits["box"]
    tutoriel.guide_open(play, 2)
    _frames(play, 4)
    assert not theme.overlap(r.band_hits["box"], r.tuto_hits["box"]), (r.band_hits["box"], r.tuto_hits["box"])
    tutoriel.guide_close(play)
    _frames(play, 4)
    assert r.band_hits["box"] == place


# --- ses bulles ---------------------------------------------------------------------------


@pytest.mark.parametrize("open_", [False, True])
def test_its_bubbles_have_two_lines_at_most(monkeypatch, open_):
    """Un bouton, une jauge, le titre, la pointe : deux lignes au plus, moins
    larges que la fiche, hors d'elle ; meme quand l'effet est tres long."""
    st, play, band, other = _game()
    r = play.renderer
    play.selected = other.id
    other.loyalty = 30
    st.tick_count += 1
    play.card_open = open_
    _frames(play, 2)
    long_ = "Votre civilisation est au complet : 12/12 bandes et villages (tous ses peuples), une longue précision, et une autre encore plus longue ; et puis une dernière, pour la route"
    real = orders.hints
    for hints, why in ((None, None), (long_, ""), (long_, long_)):
        if hints:
            monkeypatch.setattr(orders, "hints", lambda state, bid: {key: hints for key in real(state, bid)} | {key: hints for key, _l in BAND_BUTTONS})
            monkeypatch.setattr(orders, "band_actions", lambda state, bid: {key: why for key, _l in BAND_BUTTONS})
        spots = list(r.band_hits["buttons"].values()) + list(r.band_hits["gauges"]) + [r.band_hits["fold"], r.band_hits["head"]]
        for rect in spots:
            _mouse(play, pygame.MOUSEMOTION, _mid(rect))
            play.now += 1.0  # la souris posee (la bulle du titre attend)
            _frames(play, 2)
            tips = theme.tips_seen()
            assert tips, ("une bulle", rect)
            box, lines = tips[-1]
            assert 1 <= len(lines) <= 2, lines
            assert box[2] <= render_fiche.TIP_W < r.band_hits["box"][2], (box, lines)
            assert not theme.overlap(box, r.band_hits["box"]), (box, r.band_hits["box"], lines)


def test_the_note_under_a_gauge_is_never_cut():
    """Joue (2026-12-20) : « vide au printemps (52 se… » sous la jauge d'un
    clan (trois jauges). Les notes d'objectifs.empty_note et la largeur de la
    jauge dessinee."""
    st, play, band, other = _game()
    other.loyalty = 68.0
    play.selected = other.id
    play.card_toggle()
    _frames(play, 2)
    rects = play.renderer.band_hits["gauges"]
    assert len(rects) == 3, rects
    width = rects[0][2] - 8
    font = theme.font("mini")
    for note in (
        "passe l'hiver", "vide", "vide en chemin (52 sem.)", "vide en hiver (52 sem.)", "vide au printemps (52 sem.)",
        "de nouveau vide au printemps (52 sem.)", "de nouveau vide dans 52 sem.", "campement : encore 52 sem.",
        "l'hiver : 142 / sem.", "il manque 142 / sem.", "142 de plus / sem.",
    ):
        said = render_fiche.gauge_note(note, width)
        assert font.size(said)[0] <= width and "…" not in said, (note, said, width)
        assert "vide" not in note or "vide" in said, said
    assert render_fiche.gauge_note("vide en hiver (9 sem.)", width) == "vide en hiver (9 sem.)"


def test_the_split_bubble_keeps_the_advice_in_two_lines():
    """Le conseil dit ou vont les moities : sa bulle courte laisse « (les
    reperes sont sur la carte) », jamais le geste."""
    pygame.init()
    pygame.display.set_mode((W, H))
    for line in ("scindez-le : une moitié au repère, une reste ici", "scindez-la : une moitié au repère, l'autre à l'autre"):
        text = f"Deux moitiés, les vivres aussi. Le conseil : {line} (les repères sont sur la carte)."
        rows = [row[0] for row in render_fiche.button_tip("Scinder [S]", text, True)]
        assert len(rows) == 2 and line in " ".join(rows), rows


def test_the_folded_button_bubble_says_its_name_and_key():
    """Repliee, un bouton n'a que son icone : sa bulle dit son nom, sa touche,
    l'effet ; eteint, ce qui l'empeche."""
    st, play, band, other = _game()
    r = play.renderer
    _mouse(play, pygame.MOUSEMOTION, _mid(r.band_hits["buttons"]["split"]))
    _frames(play, 2)
    assert theme.tips_seen()[-1][1][0].startswith("Scinder [S]")
    _mouse(play, pygame.MOUSEMOTION, _mid(r.band_hits["buttons"]["halt"]))
    _frames(play, 2)
    assert theme.tips_seen()[-1][1] == ["Arrêter [Q]", "La bande ne marche pas."]


def test_the_title_bubble_tells_the_gesture(monkeypatch):
    """La souris posee sur le titre : les familles du pays a portee, et comment
    la deplacer ; deplacee, comment la remettre. Alt : vos bandes aussi."""
    st, play, band, other = _game()
    for said in (render_fiche.MOVE_HINT, render_fiche.HOME_HINT):
        _mouse(play, pygame.MOUSEMOTION, _title(play))
        play.now += 1.0
        _frames(play, 2)
        assert theme.tips_seen()[-1][1][-1].startswith(said)
        assert theme.tips_seen()[-1][1][0].startswith("Familles ")
        assert len(theme.tips_seen()[-1][1]) == 2
        with monkeypatch.context() as held:
            held.setattr(theme, "detail", lambda: True)
            _frames(play, 1)
            assert any("2 bandes" in row for row in theme.tips_seen()[-1][1])
        _frames(play, 1)
        # Posee en haut (joue : la bulle couvrait la date de la barre).
        assert theme.tips_seen()[-1][0][1] >= HUD_HEIGHT
        _drag(play, (640, 80))
        _away(play)


# --- ce qui depend de sa place ------------------------------------------------------------


@pytest.mark.parametrize("open_", [False, True])
def test_dropped_on_the_left_column_it_lands_beside_it(open_):
    """Lachee sur la colonne de gauche : a cote ou dessous, entieres toutes les
    deux ; la colonne s'arrete au-dessus d'elle. Joue : depliee, lachee en
    haut, elle se posait 18 pixels trop haut et pliait la colonne."""
    st, play, band, other = _game()
    play.card_open = open_
    _frames(play, 2)
    r = play.renderer
    goal = r.goal_box
    for to in ((goal[0] + 4, goal[1] + 2), (goal[0], goal[1] + goal[3] - 30), (goal[0] + 250, goal[1] + 40)):
        _drag(play, to)
        _away(play)
        assert r.goal_box == goal and not theme.overlap(r.band_hits["box"], goal), (to, r.band_hits["box"], goal)
        if r.band_hits["box"][0] < goal[0] + goal[2]:
            assert r.left_floor == r.band_hits["box"][1] - 8


def test_over_the_left_column_it_takes_the_clicks_first():
    """Sur la colonne de gauche (une place gardee, un ecran plus petit), elle
    est dessus : le clic est pour elle, jamais pour ce qui est dessous."""
    st, play, band, other = _game()
    r = play.renderer
    assert r.goal_box, "le chemin du premier village est à gauche"
    home = r.band_hits["box"]
    play.win_moves["card"] = (0, r.goal_box[1] + 2 - home[1])
    _frames(play, 2)
    _away(play)
    play.now += 2.0
    box = r.band_hits["box"]
    assert theme.overlap(box, r.goal_box), (box, r.goal_box)
    folded = play.ui.get("goal_folded")
    n = len(st.bands)
    _click(play, (box[0] + 100, box[1] + 50))
    assert play.ui.get("goal_folded") == folded and len(st.bands) == n, "le fond de la fiche ne fait rien"
    _click(play, _mid(r.band_hits["buttons"]["split"]))
    _frames(play, 2)
    assert len(st.bands) == n + 1 and play.ui.get("goal_folded") == folded


def test_the_open_map_list_stays_over_it():
    """La liste des cartes se deroule au-dessus de son bouton, donc sur la
    fiche a sa place de depart : un clic sur un mode choisit la carte, et la
    liste n'attrape pas le titre dessous."""
    st, play, band, other = _game()
    r = play.renderer
    _click(play, _mid(r.mode_hits["button"]))
    _frames(play, 2)
    box = r.band_hits["box"]
    name, rect = next((k, q) for k, q in r.mode_hits["items"].items() if theme.overlap(q, r.band_hits["head"]))
    at = (rect[0] + 60, max(rect[1], box[1]) + 5)
    assert fenetres.grab_at(r, *at) is None
    _click(play, at)
    assert r.map_mode == name and r.band_hits["box"] == box


def test_the_column_the_news_and_the_pinned_place_make_room_for_it():
    """A sa place de depart, la colonne de gauche s'arrete au-dessus d'elle ;
    posee ailleurs, la colonne reprend sa place. Dans la colonne des
    nouvelles : elles vont du cote le plus grand, jamais dessous."""
    st, play, band, other = _game()
    r = play.renderer
    assert r.left_floor == r.band_hits["box"][1] - 8
    _drag(play, (760, 500))
    _away(play)
    assert r.left_floor == H - MAP_BUTTON_H - 22
    for card in ((1040, 60, 400, 130), (1040, 620, 400, 130), (1100, 300, 360, 108)):
        news = toast_box(W, H, None, card)
        assert news[3] >= 150 and not theme.overlap(news, card), (card, news)
    play.selected = None
    play.pinned_hex = band.position
    play.selected = band.id
    _frames(play, 2)
    assert r.pin_rect and not theme.overlap(r.pin_rect, r.band_hits["box"])


def test_bands_under_it_have_their_tab_and_marker_wherever_it_is():
    """Une bande sous la fiche deplacee : son onglet a son bord ; la bande
    choisie dessous : son repere a cote ; une bande choisie qui serait
    dessous : la camera la sort."""
    st, play, band, other = _game()
    r = play.renderer
    _drag(play, (560, 380))
    box = r.band_hits["box"]
    _pawn_at(play, other, _mid(box))
    _away(play, 4)
    tabs = [t for t in r.under_tabs if t[1] == "band" and t[2] == other.id]
    assert tabs and not theme.overlap(tabs[0][0], box)
    _pawn_at(play, band, _mid(box))
    _away(play, 4)
    assert r.finder is not None and r.finder[1] == band.id and not theme.overlap(r.finder[0], box)
    play.selected = None
    _frames(play, 3)
    _pawn_at(play, other, (box[0] + 200, box[1] - 4))
    play.selected = other.id
    _frames(play, 2)
    assert play.cam_goal is not None
    _frames(play, 120)
    assert not layout.card_covers(r.band_hits["box"], _pawn(play, other))


def test_going_to_a_band_never_puts_it_where_the_card_will_grow():
    """« Voir », Tab : la bande se pose hors de la place que prendrait la ligne
    qui menace, la fiche ou qu'elle soit (render_fiche.reach)."""
    st, play, band, other = _game()
    r = play.renderer
    for to in (None, (560, 120), (500, 500)):
        if to is not None:
            _drag(play, to)
        _away(play)
        reach = render_fiche.reach(r)
        assert reach in play.frame_obstacles()
        sx, sy = play.frame_spot()
        assert not (reach[0] <= sx <= reach[0] + reach[2] and reach[1] <= sy <= reach[1] + reach[3]), (to, (sx, sy), reach)
        assert HUD_HEIGHT < sy < H and 0 < sx < W
    play.selected = None
    _frames(play, 3)
    seen = render_fiche.reach(r)
    play.selected = band.id
    _frames(play, 2)
    box = r.band_hits["box"]
    assert seen[0] == box[0] and seen[1] <= box[1] and seen[1] + seen[3] >= box[1] + box[3] - 1, "là où elle s'ouvrira"


def test_a_double_click_on_split_cuts_once_wherever_it_is():
    st, play, band, other = _game()
    r = play.renderer
    _drag(play, (700, 200))
    _away(play)
    play.now += 2.0
    n = len(st.bands)
    at = _mid(r.band_hits["buttons"]["split"])
    buttons = dict(r.band_hits["buttons"])
    _click(play, at)
    _click(play, at)
    _frames(play, 3)
    assert len(st.bands) == n + 1
    assert r.band_hits["buttons"] == buttons, "ses boutons n'ont pas bougé"


def test_the_tree_painted_ahead_leaves_the_bubble_and_the_click():
    """Joue (2026-12-20) : en pause, rien a l'etude, l'arbre se peint d'avance
    hors de l'ecran (Play._tree_ahead) ; la bulle du bouton survole
    s'eteignait, et un clic au meme instant etait avale."""
    st, play, band, other = _game()
    r = play.renderer
    at = _mid(r.band_hits["buttons"]["split"])
    _away(play)
    _mouse(play, pygame.MOUSEMOTION, at)
    _frames(play, 3)
    tips, wins = theme.tips_seen(), dict(r.windows)
    assert tips and not theme.tips_held()
    play.warm_screens()
    assert not theme.tips_held() and r.windows.keys() == wins.keys()
    assert fenetres.still_box(*at) is None
    _frames(play, 2)
    assert [t[1] for t in theme.tips_seen()] == [t[1] for t in tips]
