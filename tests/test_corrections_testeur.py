"""Les defauts trouves par le testeur qui ne connait pas le code (2026-12-02),
chacun garde ici par un test (le tutoriel : tests/test_tutoriel_gestes.py).

  - Savoirs : le bouton Apprendre apprend le savoir que la fiche MONTRE (il
    ne faisait rien tant qu'on n'avait pas clique la carte dans l'arbre) ;
  - la famine prevenue AVANT les morts (la partie neuve du testeur : vivres
    413 -> 0, la faim tue a l'an 1 semaine 52, "Risque : la disette" ne
    venait qu'apres) ;
  - les conseils vrais pour CE joueur (pas "achetez du grain" sans village,
    pas "tenir jusqu'au printemps" au printemps, pas "meurt de faim" quand
    la collecte suffit) ;
  - les morts de faim d'une bande dites sur sa fiche ;
  - la molette sur un panneau ne zoome jamais la carte, le journal defile ;
  - "Voir" pose la chose dans la carte libre, pas sous le panneau ;
  - les textes : l'accord ("1 mort"), l'elision ("d'Urraur"), la virgule
    ("-0,5"), les accents ("a frappé") ;
  - rien de coupe sans recours (le chemin du premier village va a la ligne).
"""

import inspect
import math
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.kora import (
    app, bands, decisions, events, francais, learning, log, objectifs, partie, partie_carte, planets,
    population, render_objectifs, sim, situations, theme,
)
from src.kora.globe import view_params
from src.kora.layout import HUD_HEIGHT, band_screen_positions
from src.kora.log import GameLog, LogKind
from src.kora.render import Renderer
from src.kora.sim import new_game
from src.kora.types import Terrain
from src.kora.world import make_filled_world

# La planete n'est qu'un fond pour ces essais (conftest._planete_simple).
pytestmark = pytest.mark.planete_simple

W, H = 1536, 864


# --- les textes ----------------------------------------------------------------------------


def test_numbers_agree_with_their_noun():
    assert francais.nombre(0, "mort") == "0 mort"
    assert francais.nombre(1, "mort") == "1 mort"
    assert francais.nombre(3, "mort") == "3 morts"
    assert francais.nombre(2, "lieu") == "2 lieux"
    assert francais.nombre(2, "lieu de collecte") == "2 lieux de collecte"
    assert francais.nombre(2.5, "semaine") == "2,5 semaines"
    assert francais.nombre("1,5", "lieue") == "1,5 lieue"
    assert francais.lieues(0) == "ici" and francais.lieues(1) == "1 lieue"
    assert francais.a_lieues(3) == "à 3 lieues"


def test_names_elide_before_a_vowel():
    assert francais.de("Urraur") == "d'Urraur"
    assert francais.de("Ilta") == "d'Ilta"
    assert francais.de("Kora") == "de Kora"
    assert francais.relire("Le clan de Urraur part.") == "Le clan d'Urraur part."
    assert francais.relire("La bande de Ilta a faim.") == "La bande d'Ilta a faim."


def test_decimals_use_a_comma():
    assert francais.decimal(-0.5) == "-0,5"
    assert francais.signe(0.5) == "+0,5"
    assert francais.signe(-1.25, 2) == "-1,25"
    assert events.EFFECT_TEXT["stock"]((-0.5,)) == "-0,5 sem. de vivres"


def test_the_journal_agrees_whatever_the_sentence():
    """La phrase faite ailleurs ("Famine : 1 morts", sim.py) : le journal la
    relit ; les lignes regroupees accordent leur somme."""
    journal = GameLog()
    entry = journal.add(LogKind.SURVIE, "Famine : 1 morts.", 1, 3)
    assert entry.text == "Famine : 1 mort."
    entry = journal.add(LogKind.SURVIE, "Le clan de Urraur est honoré.", 1, 3)
    assert entry.text == "Le clan d'Urraur est honoré."
    assert log.merged_text(["Famine : 1 mort.", "Famine : 1 mort.", "Famine : 1 mort."]) == "Famine : 3 morts."
    one = journal.add(LogKind.SURVIE, "Famine : 1 mort.", 1, 4)
    many = journal.add(LogKind.SURVIE, "Famine : 4 morts.", 1, 5)
    assert log.repeat_key(one) == log.repeat_key(many), "1 mort et 4 morts se regroupent"


def test_no_shown_text_lacks_its_accent():
    """Les participes du testeur ("a frappe", "On a sauve", "a moitie")."""
    import pathlib
    text = pathlib.Path(events.__file__).with_name("events_data.py").read_text(encoding="utf-8")
    for wrong in ("a frappe ", "On a sauve ", "a moitié mort", "est reste.", "a tranche.", "a emporte ", "l'a emporte "):
        assert wrong not in text, wrong


# --- les savoirs ---------------------------------------------------------------------------


def _play(world=None, size=(W, H)):
    pygame.init()
    renderer = Renderer(pygame.display.set_mode(size))
    st = new_game(world or make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    st.clock.paused = True
    boot = app._start_view(st, partie_carte.first_player_band(st), *size)
    play = partie.Play(renderer, None, boot)
    _frames(play, 2)
    return st, play


def _frames(play, n=1, dt=1 / 60):
    for _ in range(n):
        play.now += dt
        play._frame(dt)


def _click(play, at, button=1):
    pygame.mouse.set_pos(at)
    for e in (
        pygame.event.Event(pygame.MOUSEMOTION, pos=at, rel=(0, 0), buttons=(0, 0, 0)),
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=at, button=button),
        pygame.event.Event(pygame.MOUSEBUTTONUP, pos=at, button=button),
    ):
        play._on_event(e)
        _frames(play)


def _center(rect):
    return (rect[0] + rect[2] // 2, rect[1] + rect[3] // 2)


def test_learn_button_learns_the_tech_the_card_shows():
    st, play = _play(planets.load("velmire"))
    me = st.viewer
    tribe = st.tribes[me]
    for _ in range(30):
        if learning.available(st, me):
            break
        sim.tick(st)
    tribe.learning = None
    # La fiche montre le savoir que l'objectif demande s'il y en a un
    # (2026-12-03) : il faut qu'on puisse l'apprendre (un hiver traverse).
    tribe.practice["hivers"] = max(1, tribe.practice.get("hivers", 0))
    play.side_panel = "savoirs"
    play.tech_pick = None
    _frames(play, 3)
    shown = learning.shown(st, me, None, objectifs.goal_tech(st))
    assert shown == play.renderer.side_hits["tech"]["detail_shown"], "la fiche dessinee"
    assert shown is not None and learning.status(st, me, shown) == "disponible"
    _click(play, _center(play.renderer.side_hits["items"]["learn"]))
    _frames(play, 3)
    assert tribe.learning == shown, "Apprendre apprend le savoir montre, sans clic dans l'arbre"


def test_a_tech_that_cannot_be_learnt_says_why():
    st = new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    me = st.viewer
    known = next(iter(st.tribes[me].knowledge))
    assert "sait déjà" in learning.why_not(st, me, known)
    locked = next(t for t in learning.TECHS if learning.status(st, me, t) == "verrouille")
    assert learning.why_not(st, me, locked).startswith("Pas encore")


# --- la famine prevenue --------------------------------------------------------------------


def test_famine_is_announced_weeks_before_the_first_death():
    """La partie neuve du testeur (velmire, sa graine), jouee sans ordre :
    le risque (journal) et l'alerte (colonne de gauche) viennent au moins
    seize semaines avant le premier mort de faim (avant : trois semaines
    APRES ; a la vitesse 3, seize semaines font encore pres de trois
    secondes)."""
    st = new_game(planets.load("velmire"), setup={"seed": 388728755})
    st.clock.paused = False
    me = st.viewer
    # Les bouches de sa partie en hiver (2026-12-21, les ages) : sa bande en
    # gagnait une sur cinq d'ici la ; a 40, elle passe maintenant cet hiver.
    population.add(next(b for b in st.bands.values() if b.tribe_id == me), 10, "")
    warned = alerted = dead = None
    for _ in range(70):
        sim.tick(st)
        if warned is None and any(e.text.startswith(situations.DISETTE_HEAD) for e in st.log.entries):
            warned = st.tick_count
        st.__dict__.pop("_objectifs", None)
        if alerted is None and any(a["key"].startswith("faim:") for a in objectifs.alertes(st)):
            alerted = st.tick_count
        if dead is None and any(e.text.startswith("Famine") for e in st.log.entries):
            dead = st.tick_count
            break
    assert dead is not None, "la partie neuve sans ordre connaît sa première famine (sinon le test ne prouve rien)"
    assert warned is not None and dead - warned >= 16, (warned, dead)
    assert alerted is not None and dead - alerted >= 16, (alerted, dead)
    risk = dict(situations.risks_of(st, me))["disette"]
    assert "d'Ilta" in risk or "bande" in risk


def test_the_advice_is_true_for_this_player():
    """Pas d'achat de grain sans village ni vendeur ; la disette ne parle pas
    du printemps ; une bande qui mange de nouveau ne "meurt" plus de faim."""
    st = new_game(planets.load("velmire"), setup={"seed": 388728755})
    me = st.viewer
    for _ in range(40):
        sim.tick(st)
    st.__dict__.pop("_objectifs", None)
    food = objectifs.food_state(st, me)
    assert "grain" not in food["text"]
    assert "printemps" not in situations.SPECS["disette"].about
    band = next(b for b in st.bands.values() if b.tribe_id == me)
    band.famine_tick = st.tick_count  # des morts cette semaine...
    band.stock = 0.0
    st.__dict__.pop("_objectifs", None)
    texts = [a["text"] for a in objectifs.alertes(st) if a["key"] == f"faim:{band.id}"]
    if bands.forage_now(st, band) >= band.population:
        assert texts and "se remet" in texts[0]
    else:
        assert texts and "meurt de faim" in texts[0]


def test_the_warning_names_the_true_cause_and_only_possible_gestures():
    """Au desert, la collecte ne nourrit pas la bande des aujourd'hui : le
    conseil le dit (pas "si elle hiverne"). La grande chasse n'est conseillee
    que si elle se prend et nourrit cette bande ; un clan voisin y cueille
    aussi : la prevision le compte (sa part du lieu baisse)."""
    st = new_game(make_filled_world(40, 24, Terrain.DESERT, wrap_x=True))
    band = st.bands[partie_carte.first_player_band(st)]
    st.tick_count += 1
    warn = bands.food_warning(st, band)
    assert warn is not None and bands.short_now(band, warn)
    text = situations.food_warning_text(st, band, warn)
    assert "hiverne" not in text
    # La cause et les gestes : dans la bulle de la fiche et de l'alerte
    # (objectifs.food_rows ; 2026-12-09, tour 6 : la nouvelle tient en une phrase).
    rows = " ".join(t for t, _tone in objectifs.band_food(st, band)["rows"])
    # La cause fait son compte (2026-12-11, tour 8 bis : la reserve moins ce
    # qui manque a la collecte = le manque annonce) et dit d'ou il vient.
    assert "Cause : la collecte manque de" in rows and "(dès aujourd'hui)" in rows, rows
    assert ("grande chasse" in rows) == decisions.hunt_feeds(st, band.tribe_id, band), rows
    alone = bands.forage_now(st, band)
    other = next(b for b in st.bands.values() if b.id != band.id)
    old = other.position
    other.position = band.position
    try:
        assert bands.forage_now(st, band) < alone
    finally:
        other.position = old


def test_famine_deaths_show_on_the_band_card():
    st = new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    band = st.bands[partie_carte.first_player_band(st)]
    population.record_famine(band, st.tick_count, 5)
    population.record_famine(band, st.tick_count, 3)
    st.tick_count += 2
    # La bulle des vivres de la fiche (sa jauge, sa place fixe) les dit ; la
    # place fixe aussi pendant la faim (2026-12-04 : plus une ligne de la
    # fiche, qui la faisait grandir au premier mort ; test_nombres).
    tip = objectifs.band_food(st, band)["tip"]
    # Les derniers morts et quand (2026-12-12, tour 8 ter : « 15 morts depuis
    # un an » se lisait comme le nombre de la bande) ; ici tous la meme semaine.
    assert "aim : 8 morts il y a 1 sem." in tip, tip
    band.famine_tick = st.tick_count
    if sim.band_hunger(st, band) == "famine":
        assert "8 morts il y a 1 sem." in objectifs.band_food(st, band)["line"]
    st.tick_count += population.FAMINE_MEMORY
    assert "aim : " not in objectifs.band_food(st, band)["tip"]


# --- la molette et les boutons Voir ---------------------------------------------------------


def test_wheel_over_a_panel_never_zooms_and_scrolls_the_journal():
    st, play = _play()
    for i in range(80):
        st.log.add(LogKind.SURVIE, f"Ligne {i}", 1, 1 + i % 52)
    play.side_panel = "journal"
    _frames(play, 3)
    box = play.renderer.side_hits["box"]
    at = (box[0] + box[2] // 2, box[1] + box[3] // 2)
    assert play.wheel_ui(-1.0, *at), "la molette sur le journal est prise par le journal"
    assert play.ui["log_scroll"] > 0
    assert play.wheel_ui(1.0, *at) and play.ui["log_scroll"] == 0
    play.side_panel = "tribu"
    _frames(play, 3)
    box = play.renderer.side_hits["box"]
    assert play.wheel_ui(1.0, box[0] + 40, box[1] + 60), "sur le panneau Tribu : pas de zoom"
    assert not play.wheel_ui(1.0, 700, 300) or play.renderer.covered(700, 300)


@pytest.mark.skipif(
    "wheel_ui" not in inspect.getsource(partie.Play._on_event),
    reason="Play._on_event n'appelle pas encore wheel_ui (partie.py)",
)
def test_wheel_events_over_the_journal_leave_the_map_alone():
    st, play = _play()
    for i in range(80):
        # Des phrases differentes : "Ligne 1", "Ligne 2"... n'en font qu'une
        # (log.group_repeats), et un journal qui tient ne defile pas.
        st.log.add(LogKind.SURVIE, f"Le lac {chr(65 + i % 26)}{chr(97 + i // 26)} gele", 1, 1 + i % 52)
    play.side_panel = "journal"
    _frames(play, 3)
    box = play.renderer.side_hits["box"]
    at = (box[0] + box[2] // 2, box[1] + box[3] // 2)
    pygame.mouse.set_pos(at)
    zoom = play.zoom
    for _ in range(3):
        play._on_event(pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=-1, flipped=False, precise_x=0.0, precise_y=-1.0))
        _frames(play, 10)
    assert play.zoom == zoom and play.zoom_goal == zoom
    assert play.ui["log_scroll"] > 0


def test_see_puts_the_band_in_the_free_map_not_under_the_panel():
    """Tribu, "Voir" : le jeton se pose a gauche du panneau, au-dessus de la
    fiche de l'unite (avant : au centre de l'ecran, sous le panneau)."""
    st, play = _play()
    band = st.bands[partie_carte.first_player_band(st)]
    play.side_panel = "tribu"
    _frames(play, 3)
    play.side_click(f"tribe_see:{band.id}")
    _frames(play, 90)
    panel = play.renderer.side_hits["box"]
    cx, cy, f, d = view_params(play.zoom, W, H, HUD_HEIGHT)
    x, y = band_screen_positions(st, *play.cam(), cx, cy, f, d)[band.id][:2]
    assert x < panel[0] - 30, (x, panel)
    card = (play.renderer.band_hits or {}).get("box")
    if card and card[0] < x < card[0] + card[2]:
        assert y < card[1] - 10, (y, card)
    assert y > HUD_HEIGHT + 20


# --- rien de coupe sans recours ----------------------------------------------------------------


def test_goal_details_wrap_instead_of_being_cut():
    pygame.init()
    pygame.display.set_mode((W, H))
    f = theme.font("mini")
    long = "20 semaines près de céréales ou de racines sauvages, sur une terre qu'on peut cultiver"
    rows = render_objectifs._detail_rows(f, [(long, False)], render_objectifs.COL_W - 58)
    # DETAIL_ROWS lignes au plus (2026-12-04 : trois, la bulle de l'etape dit le reste).
    assert 2 <= len(rows) <= render_objectifs.DETAIL_ROWS and not rows[0][0].endswith("…")
    assert " ".join(r[0] for r in rows).replace("…", "") .startswith("20 semaines près de céréales")


def test_turnings_say_how_many_adopted_them_in_good_french():
    from src.kora import turning
    st = new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    tid = next(iter(turning.CRADLE))
    for n in (0, 1, 2):
        living = sorted(st.tribes)[:n]
        for t in st.tribes.values():
            t.knowledge.discard(tid)
        for t in living:
            st.tribes[t].knowledge.add(tid)
        n = len(turning.adopted_by(st, tid))
        assert turning.adopted_text(st, tid) == {0: "aucun peuple ne l'a adopté", 1: "1 peuple l'a adopté"}.get(n, f"{n} peuples l'ont adopté")
    assert francais.relire("1 peuples l'ont adopté") == "1 peuple l'a adopté"


# --- 2026-12-03 : le testeur de la 0.34 -----------------------------------------------------


def _drawn_log_rows(play):
    """Les lignes du journal VRAIMENT dessinees (leurs numeros), dans l'ordre."""
    items = play.renderer.side_hits["items"]
    return [int(k[4:]) for k, _r in sorted(((k, r) for k, r in items.items() if k.startswith("log_")), key=lambda kr: kr[1][1])]


def test_the_wheel_scrolls_the_drawn_journal():
    """La molette sur le journal fait defiler ce qu'on VOIT (avant, le
    nombre changeait et le dessin ne le lisait pas : rien ne bougeait) ; on
    descend jusqu'a la plus ancienne ligne, pas au-dela."""
    st, play = _play()
    where = next(iter(st.bands.values())).position
    for i in range(80):
        # Des phrases differentes (les lignes qui se repetent n'en font qu'une).
        name = chr(65 + i % 26) + chr(97 + i // 26)
        st.log.add(LogKind.SURVIE, f"Le lac {name} gele", 1 + i // 52, 1 + i % 52, where)
    play.side_panel = "journal"
    _frames(play, 3)
    first = _drawn_log_rows(play)
    assert len(first) >= 4
    box = play.renderer.side_hits["box"]
    at = (box[0] + box[2] // 2, box[1] + box[3] // 2)
    pygame.mouse.set_pos(at)
    wheel = lambda y: play._on_event(pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=y, flipped=False, precise_x=0.0, precise_y=float(y)))
    wheel(-1)
    _frames(play, 2)
    after = _drawn_log_rows(play)
    assert after != first and after[0] < first[0], (first[:3], after[:3])
    for _ in range(200):
        wheel(-1)
    _frames(play, 2)
    bottom = _drawn_log_rows(play)
    oldest = min(e.seq for e in st.log.entries if e.hex is not None)
    assert bottom[-1] == oldest, "tout en bas : la plus ancienne ligne"
    assert len(bottom) >= len(first) - 1, "la dernière page est pleine"
    for _ in range(200):
        wheel(1)
    _frames(play, 2)
    assert _drawn_log_rows(play) == first, "tout en haut : comme à l'ouverture"


def test_the_tree_wheel_is_quick_and_takes_touchpad_fractions():
    """L'arbre des savoirs : dix crans au plus de tout l'arbre au plus pres ;
    une fraction de cran (pave tactile, y = 0) zoome dans son sens (avant :
    y = 0 dezoomait toujours)."""
    from src.kora.layout import TREE_ZOOM_MAX, TREE_ZOOM_STEP

    assert math.log(TREE_ZOOM_MAX / 0.12) / math.log(TREE_ZOOM_STEP) <= 10.5
    st, play = _play()
    play.side_panel = "savoirs"
    _frames(play, 3)
    tlay = play.renderer.side_hits["tech"]
    view = tlay["view"]
    at = (view[0] + view[2] // 2, view[1] + view[3] // 2)
    pygame.mouse.set_pos(at)
    z0 = play.ui["tech_cam"][2]
    play._on_event(pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=0, flipped=False, precise_x=0.0, precise_y=0.5))
    z1 = play.ui["tech_cam"][2]
    assert z1 > z0 or z0 >= TREE_ZOOM_MAX, (z0, z1)


def test_escape_closes_the_map_list_before_anything_else():
    st, play = _play()
    play.renderer.mode_menu_open = True
    play._on_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0, unicode="\x1b", scancode=41))
    assert not play.renderer.mode_menu_open and not play.menu_open


def test_the_map_list_never_stays_over_the_tree():
    """Le onzieme joueur neuf (2026-12-30) : la liste des cartes, ouverte, restait par-dessus Savoirs et cachait des metiers."""
    _st, play = _play()
    play.renderer.mode_menu_open = True
    _frames(play, 1)
    assert play.renderer.mode_menu_open, "sur la carte, elle reste"
    play.side_panel = "savoirs"
    _frames(play, 1)
    assert not play.renderer.mode_menu_open and not play.renderer.mode_hits.get("items")


def test_a_clan_hibernates_where_he_is():
    """"Si le clan d'Urraur hiverne ou IL est" (le testeur : "ou elle est")."""
    st = new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    band = next(b for b in st.bands.values() if b.leader is not None)
    prov = {"out": 3, "short": 4, "now": 5.0, "need": 9.0, "winter": 2.0, "spring": 0}
    tribe = st.tribes[band.tribe_id]
    # (2026-12-09, tour 6 : la nouvelle tient en une phrase ; le genre se lit
    # dans "le clan", et dans le conseil : "-le". Les mots viennent de
    # bands.unit_word, qui lit la bande du chef de la tribu.)
    tribe.chief_band = -1
    text = situations.food_warning_text(st, band, prov)
    assert text.startswith("Le clan ") and " elle" not in text and "-la" not in text, text
    tribe.chief_band = band.id
    st.__dict__.pop("_winter_plan", None)
    text = situations.food_warning_text(st, band, prov)
    assert text.startswith("La bande ") and " il " not in text and "-le" not in text, text
