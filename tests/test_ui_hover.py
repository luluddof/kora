"""La souris partout : chaque ecran se dessine sans erreur quel que soit ce
qu'elle survole (les fiches au survol n'apparaissent qu'ainsi ; une erreur
dans l'une d'elles faisait planter le jeu, ecran Peuples, 0.5.0).

UN ESSAI PAR ECRAN (2026-12-25 ; avant, un seul essai les dessinait tous a la
suite) : un changement dans un ecran ne relance que cet ecran. La partie (six
ans de jeu) ne se prepare qu'une fois par programme de tests ; chaque ecran en
recoit une copie. UN NOUVEL ECRAN : une ligne dans SCREENS."""

import copy
import functools
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.kora import battle, session, situations
from src.kora.app import _start_view
from src.kora.partie import fresh_ui as _fresh_ui
from src.kora.partie_carte import first_player_band as _first_player_band
from src.kora.render import Renderer
from src.kora.gamestate import PLAYER_TRIBE_ID
from test_ui_pure import _advanced

# La planete n'est qu'un fond pour ces essais (conftest._planete_simple).
pytestmark = pytest.mark.planete_simple

W, H = 1280, 720
STEP = 72

# {ecran: (panneau, ce qui est ouvert)} ; @... : voir _open. Dans l'ordre ou ils
# se suivent : chacun s'ouvre apres le precedent (les fenetres se souviennent de
# l'image d'avant).
SCREENS = {
    "nombres": ("savoirs", {"tech_tab": "nombres"}),
    "tresor": (None, {"treasury_open": True}),
    "pays": (None, {"country_open": True, "law_confirm": ("base", "12")}),
    "suzerains": ("suzerains", {}),
    "tournants": ("tournants", {}),
    "arbre_de_loin": ("savoirs", {"tech_cam": (0.0, 0.0, 0.5)}),
    "peuples_1": ("peuples", {"people_pick": "@autre 0"}),
    "peuples_2": ("peuples", {"people_pick": "@autre 1"}),
    "tribu": ("tribu", {}),
    "savoirs": ("savoirs", {}),
    "journal": ("journal", {}),
    # L'armee et les guerres : un seul grand ecran (le volet de l'armee).
    "armee": (None, {"wars_open": True, "war_pick": "armee"}),
    # Les decisions : la liste, une fiche avec cible, un filtre.
    "decision": (None, {"decisions_open": True, "dec_pick": "razzia"}),
    "decisions_filtrees": (None, {"decisions_open": True, "dec_pick": "mariage", "dec_filter": "manque"}),
    "village": (None, {"village_open": "@village", "village_page": "village"}),
    "batiments": (None, {"village_open": "@village", "village_page": "batiments"}),
    "metiers": (None, {"village_open": "@village", "village_page": "metiers"}),
    "chef": (None, {"village_open": "@village", "village_page": "chef"}),
    "commerce": (None, {"trade_open": True, "trade_partner": "@autre 0"}),
    "situation": (None, {"situation_open": "@situation"}),
    "combat": ("battle", {}),
    # Le tutoriel ouvert (une etape a geste, une etape a lire), par-dessus un
    # panneau et sous un grand ecran ; le combat dure encore.
    "tutoriel_sur_les_savoirs": ("savoirs", {"tuto": {"open": True, "step": 6, "mark": {}, "wait": None}}),
    "tutoriel_sous_le_village": (None, {"tuto": {"open": True, "step": 4, "mark": {}, "wait": None}, "village_open": "@village"}),
}


@functools.lru_cache(maxsize=1)
def _prepared():
    """La partie de test_ui_pure, et de quoi remplir chaque ecran. Rend (la
    partie, ce que designent les @...). Personne ne la change : _game."""
    st = _advanced()
    st.story = True
    mine = [s for s in st.sites.values() if s.kind == "village" and s.tribe_id == PLAYER_TRIBE_ID]
    others = sorted(t for t in st.tribes if t != PLAYER_TRIBE_ID)[:3]
    home = next(b for b in st.bands.values() if b.tribe_id == PLAYER_TRIBE_ID)
    inst = situations._start(st, situations.SPECS["passage"], home.position, 6, [PLAYER_TRIBE_ID] + others[:1], {"dq": 1, "dr": 0})
    # Les nombres et l'argent (0.7.0) : une base, des operations, un tresor
    # qui a deja un mois de comptes.
    from src.kora import money, numbers, tech

    me = st.tribes[PLAYER_TRIBE_ID]
    me.knowledge.update(("comptage", "nombres", "valeurs", "argent_pese", "peages"))
    tech.invalidate()
    numbers.monthly(st)
    numbers.choose(st, PLAYER_TRIBE_ID, 60)
    me.operations = ["add", "sub"]
    me.math_progress = 12.0
    me.money = 42.0
    money.set_budget(st, PLAYER_TRIBE_ID, "impot", 4)
    money.set_budget(st, PLAYER_TRIBE_ID, "solde", 1.5)
    money.set_budget(st, PLAYER_TRIBE_ID, "chantiers", 1.0)
    # Une confederation et un tributaire (0.9.0) : les couleurs des pays.
    from src.kora import chiefdom, diplo

    diplo.add_pact(st, others[0], others[1], "confederation", payer=others[0])
    chiefdom.make_vassal(st, others[1], others[2], "force")
    money.monthly(st)
    money.earn(st, PLAYER_TRIBE_ID, "mines", 3.0)
    money.monthly(st)
    # La recherche refaite : un tournant ne, en chemin chez vous ; un tirage.
    st.research["births"] = {"clan": [others[0], 3]}
    st.tribes[others[0]].knowledge.add("clan")
    me.tournants["clan"] = 40.0
    return st, {"@autre 0": others[0], "@autre 1": others[1], "@village": mine[0].id, "@situation": inst.uid}


def _game():
    """Une copie de la partie preparee (la carte, que rien ne change, est la meme)."""
    from src.kora import tech

    st, who = _prepared()
    tech.invalidate()
    return copy.deepcopy(st, {id(st.world): st.world}), who


def _start_battle(st) -> None:
    foe = next(b for b in st.bands.values() if b.tribe_id != PLAYER_TRIBE_ID and not b.village and b.population > 0)
    mine_band = next(b for b in st.bands.values() if b.tribe_id == PLAYER_TRIBE_ID and not b.village and b.kind != "armee")
    foe.position = mine_band.position
    bt = battle.start(st, foe, mine_band, mine_band.position, True)
    battle.day(st, bt)


@pytest.mark.parametrize("name", SCREENS)
def test_every_screen_survives_the_mouse_everywhere(monkeypatch, name):
    st, who = _game()
    pygame.init()
    r = Renderer(pygame.display.set_mode((W, H)))
    _s, sel, cx, cy, zoom, yaw, pitch = _start_view(st, _first_player_band(st), W, H)
    pos = {"xy": (0, 0)}
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: pos["xy"])

    def show(screen, spots):
        """Cet ecran, dessine la souris a chacune de ces places ; la partie n'a pas change."""
        panel, extra = SCREENS[screen]
        if panel == "battle" and not fighting:
            _start_battle(st)
        before = session.sync_digest(st)
        ui = _fresh_ui()
        ui.update({k: who.get(v, v) if isinstance(v, str) else v for k, v in copy.deepcopy(extra).items()})
        r.map_mode = panel if panel in ("suzerains", "tournants") else "zones"
        shown = None if panel in ("suzerains", "tournants", "battle") else panel
        for spot in spots:
            pos["xy"] = spot
            r.draw(st, cx, cy, zoom, sel, False, yaw, pitch, shown, ui=ui)
        assert session.sync_digest(st) == before

    spots = [(x, y) for x in range(4, W, STEP) for y in range(4, H, STEP)]
    assert len(spots) == 180
    order = list(SCREENS)
    at = order.index(name)
    fighting = at > order.index("combat")
    if fighting:
        _start_battle(st)
    if at:
        show(order[at - 1], spots[-1:])
    show(name, spots)
