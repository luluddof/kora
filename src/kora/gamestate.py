"""L'ETAT DE LA PARTIE (GameState) et ses joueurs.

Tout ce qui est la partie a un instant : le monde, le temps, les peuples,
les bandes, les lieux, la diplomatie, les evenements, les situations... (les
regles qui la font avancer sont ailleurs : sim.py et chaque systeme). Et les
peuples joueurs : qui est humain, son journal, ce qu'il a vu.
Le module le plus bas apres types.py : tout le monde peut l'importer en tete.
N'importe pas pygame.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from src.kora.clock import Clock
from src.kora.log import GameLog, LogKind
from src.kora.types import Band, Diplomacy, Hex, Tribe
from src.kora.world import World

PLAYER_TRIBE_ID = 1
AI_STEPPE_ID = 2
AI_FOREST_ID = 3
AI_COAST_ID = 4


@dataclass
class GameState:
    world: World
    clock: Clock
    tribes: dict[int, Tribe]
    bands: dict[int, Band]
    tick_count: int = 0
    rng: random.Random = field(default_factory=lambda: random.Random(1))
    last_error: str | None = None
    # La trace de cette erreur (sim.tick_steps) ; l'interface l'ecrit dans
    # kora_erreur.txt (partie.Play) puis la vide. Jamais sauvee.
    last_trace: str | None = None
    player_dead: bool = False
    last_pressure: dict[Hex, float] = field(default_factory=dict)
    vision: object | None = None
    log: GameLog = field(default_factory=GameLog)
    seen_enemy_tribes: set[int] = field(default_factory=set)
    fights: list = field(default_factory=list)
    next_band_id: int = 0
    # Positions deja examinees pour "rivage / steppe en vue" (la carte ne
    # change pas) : cache, pas sauvegarde.
    scan_memo: set = field(default_factory=set)
    # Hasard du recit (noms, evenements, chefs), separe de celui de l'IA :
    # ajouter une histoire ne change pas les choix de marche des bandes.
    story_rng: random.Random = field(default_factory=lambda: random.Random(7))
    next_tribe_id: int = 0
    # L'INFLUENCE (influence.py) : les points de chaque bande depuis son
    # dernier mois {bande: (points)} ; le poids de chaque peuple, lieu par
    # lieu {peuple: {lieu: poids}} ; ses sentiers (la meme forme, 0 a 1) ; les
    # chemins deja cherches {(lieu, lieu): (derniere fois, lieux)} ; les comptes
    # de l'annee {peuple: [mois]} et ou vivent les gens des joueurs {peuple:
    # [foyer]} (terres.py) ; les terres que deux peuples se partagent,
    # {(a, b): etendue}. Rien n'y est modifie sur place : ce qui change est
    # remplace (sim.snapshot garde l'ancien sans le recopier).
    presence: dict = field(default_factory=dict)
    poids: dict = field(default_factory=dict)
    sentiers: dict = field(default_factory=dict)
    voies: dict = field(default_factory=dict)
    suivi: dict = field(default_factory=dict)
    foyers: dict = field(default_factory=dict)
    overlap: dict = field(default_factory=dict)
    # Caches, campements, villages (sites.py).
    sites: dict = field(default_factory=dict)
    next_site_id: int = 1
    # Relations et pactes entre peuples (diplo.py).
    diplo: Diplomacy = field(default_factory=Diplomacy)
    next_person_id: int = 1
    # Evenements en attente du joueur, suites prevues (events.py). story :
    # les evenements tournent (vraie partie) ; les etats montes a la main
    # par les tests n'en ont pas.
    events: object | None = None
    story: bool = False
    # Caches de l'IA, le temps de decide_ai (ni sauvegardes ni copies) :
    # bandes rangees par carreaux de la carte, forces deja calculees.
    band_grid: object | None = None
    force_memo: object | None = None
    # Relations deja calculees, le temps d'une phase ou elles ne changent pas
    # (diplo.frozen_relations) : ni sauvegardees ni copiees.
    rel_memo: object | None = None
    # Multijoueur : ce que voit et lit chaque autre peuple joueur (Pov) ; le
    # joueur solo (PLAYER_TRIBE_ID) garde log, vision et seen_enemy_tribes.
    povs: dict = field(default_factory=dict)
    # Le joueur de CET ecran : l'interface seulement, la simulation ne le lit
    # jamais (sinon deux machines calculeraient deux parties differentes).
    viewer: int = PLAYER_TRIBE_ID
    # Crises et conjonctures (situations.py), leur numero, leurs dernieres
    # fins ("sid:peuple" -> semaine) pour ne pas les repeter trop vite.
    situations: list = field(default_factory=list)
    next_situation_uid: int = 1
    situation_last: dict = field(default_factory=dict)
    # Les crises qui menacent chaque joueur (situations._risks, chaque mois ;
    # calcule, pas sauvegarde).
    situation_risks: dict = field(default_factory=dict)
    # Les batailles en cours (battle.py), le jour de la semaine (le temps
    # passe en jours pendant une bataille d'un joueur) et le nombre de pas.
    battles: list = field(default_factory=list)
    next_battle_uid: int = 1
    day: int = 0
    step: int = 0
    # La recherche : la graine des tirages (draws.py), les berceaux des
    # grands tournants (turning.py) ; du JSON simple, sauve tel quel.
    research: dict = field(default_factory=dict)
    # Les familles du pays (familles.Reserve) : les gens qui ne sont d'aucun
    # peuple ; un etat monte a la main (les essais) n'en a pas.
    familles: object | None = None


@dataclass
class Pov:
    """Ce qui est a un joueur : son journal, sa vue, les peuples apercus."""

    log: GameLog = field(default_factory=GameLog)
    vision: object | None = None
    seen: set = field(default_factory=set)


# --- les peuples joueurs -------------------------------------------------------------
# Un peuple is_player est mene par un humain : en solo, PLAYER_TRIBE_ID seul ;
# en multijoueur, un par joueur. Les messages vont au journal du peuple
# concerne (note(..., to=tid)) ; ce que tous peuvent voir va a chacun de ceux
# qui le voient (note_seen).


def humans(state: GameState) -> list[int]:
    """Les peuples menes par un joueur (le joueur solo compte toujours)."""
    out = [tid for tid, t in state.tribes.items() if t.is_player and tid != PLAYER_TRIBE_ID]
    out.sort()
    return [PLAYER_TRIBE_ID] + out


def is_human(state: GameState, tid: int) -> bool:
    if tid == PLAYER_TRIBE_ID:
        return True
    tribe = state.tribes.get(tid)
    return bool(tribe is not None and tribe.is_player)


def pov_of(state: GameState, tid: int) -> Pov:
    pov = state.povs.get(tid)
    if pov is None:
        pov = state.povs[tid] = Pov()
    return pov


def log_of(state: GameState, tid: int) -> GameLog:
    """Le journal d'un peuple joueur."""
    if tid == PLAYER_TRIBE_ID:
        return state.log
    return pov_of(state, tid).log


def seen_of(state: GameState, tid: int) -> set:
    """Les peuples qu'un joueur a deja apercus."""
    if tid == PLAYER_TRIBE_ID:
        return state.seen_enemy_tribes
    return pov_of(state, tid).seen


def human_dead(state: GameState, tid: int) -> bool:
    """Le peuple de ce joueur n'a plus personne."""
    if tid == PLAYER_TRIBE_ID:
        return state.player_dead
    return not any(b.tribe_id == tid and b.population > 0 for b in state.bands.values())


def between(state: GameState) -> int:
    """LE MOMENT D'ENTRE DEUX SEMAINES que l'ecran a vu : le nombre de pas
    finis par sim.TickRunner. Ce que l'ecran garde pour le milieu d'une semaine
    (state "_mid_step" : bands.provisions, objectifs._memo, la fiche, la
    barre, le journal) porte ce numero, et ne sert au milieu d'un pas que
    s'il a ete pris juste avant lui (jamais une valeur gardee il y a des
    semaines, pour une bande qu'on n'avait pas regardee depuis). Seulement
    l'ecran : la simulation ne le lit jamais."""
    return state.__dict__.get("_between", 0)


def screen_held(state: GameState) -> bool:
    """L'IMAGE DE LA SEMAINE FINIE SE PREND EN MORCEAUX (2026-12-08,
    cinquieme tour : prise d'un coup a la fin de chaque semaine, elle coutait
    25 a 50 ms dans une seule image, une saccade toutes les semaines a la
    vitesse 3 ou 5). Play._week_done la confie a sim.TickRunner (un travail,
    Renderer.remember_week_steps) : en attendant qu'elle soit prise, chaque
    chose a l'ecran (la barre, la colonne de gauche, la fiche, la prevision)
    garde sa derniere valeur, au lieu de se refaire dans l'image. Seulement
    l'ecran : la simulation ne le lit jamais."""
    return "_screen_hold" in state.__dict__


# Les memoires de ce que l'ecran lit (objectifs._memo, bands.provisions,
# shown_between_weeks), figees pendant que l'image de la semaine se
# prend (hold_screen).
SCREEN_MEMOS = ("_objectifs", "_forecast_shown", "_screen_view", "_winter_plan", "_march_hover")


def hold_screen(state: GameState) -> None:
    """Fige ce que l'ecran lit (screen_held) : une copie de chaque memoire
    de l'ecran. Les morceaux de l'image de la semaine ecrivent dans les
    vraies ; l'ecran lit les copies jusqu'a la fin (Play._week_taken) : tout
    change dans la meme image, jamais la barre avant la fiche."""
    state.__dict__["_screen_hold"] = {name: dict(state.__dict__.get(name) or {}) for name in SCREEN_MEMOS}


def held_hit(state: GameState, memo: str, key):
    """Ce que la memoire `memo` gardait pour `key` quand l'ecran a ete fige
    (hold_screen) ; None : rien."""
    hold = state.__dict__.get("_screen_hold")
    if not isinstance(hold, dict):
        return None
    return hold.get(memo, {}).get(key)


def shown_between_weeks(state: GameState, key: str, make):
    """CE QUE L'ECRAN LIT, PRIS ENTRE DEUX SEMAINES (2026-12-08). La semaine
    se fait par morceaux et l'ecran dessine entre deux (sim.TickRunner, state
    "_mid_step") : au milieu, une reserve deja mangee cote a cote avec une
    prevision d'avant la collecte faisait dire a la barre 515 vivres et a sa
    bulle 593. Au milieu d'une semaine, la valeur d'entre deux semaines
    reste (la barre, la fiche de l'unite) ; entre deux semaines, elle se
    refait a chaque image."""
    box = state.__dict__.setdefault("_screen_view", {})
    now = between(state)
    if state.__dict__.get("_mid_step"):
        # Seulement ce qui a ete pris juste avant ce pas (gamestate.between) :
        # une fiche qu'on ouvre au milieu d'une semaine se fait sans etre gardee.
        hit = box.get(key)
        return hit[1] if hit is not None and hit[0] == now else make()
    if screen_held(state):
        # L'image de la semaine se prend en morceaux : la valeur d'avant,
        # jusqu'a la fin (gamestate.hold_screen).
        frozen = held_hit(state, "_screen_view", key)
        if frozen is not None:
            return frozen[1]
    value = make()
    if len(box) > 256:
        # Trop de choses gardees (l'arbre des savoirs ouvert : une par savoir) :
        # celles d'un autre moment s'en vont, jamais celles de ce moment-ci
        # (la date, deja prise dans cette image, doit rester pour le milieu
        # de la semaine qui suit).
        for old in [k for k, hit in box.items() if hit[0] != now]:
            del box[old]
        if len(box) > 1024:
            box.clear()
    box[key] = (now, value)
    return value


def shown_tick(state: GameState) -> int:
    """LA SEMAINE MONTREE (2026-12-10, tour 7 ; le testeur : la carte
    « L'orage » disait « encore 16 sem. » puis « 15 sem. » juste apres la
    reprise, la date restant a la semaine 29) : le compte des semaines
    (tick_count) pris entre deux semaines, comme la date de la barre
    (render.hud_date). Au milieu d'un pas, tick_count a deja avance (sim :
    apres la collecte) ; l'ecran compte d'ici les semaines qui restent (les
    cartes, les savoirs, les alertes, les chantiers). Seulement l'ecran."""
    return shown_between_weeks(state, "tick", lambda: state.tick_count)


def note(state: GameState, kind: LogKind, text: str, where: Hex | None = None, to: int = PLAYER_TRIBE_ID, detail: str = "") -> None:
    log_of(state, to).add(kind, text, state.clock.year, state.clock.week, where=where, detail=detail)


def note_all(state: GameState, kind: LogKind, text: str, where: Hex | None = None) -> None:
    """A tous les joueurs (les saisons...)."""
    for tid in humans(state):
        note(state, kind, text, where, to=tid)
