"""Evenements en chaines (voir la spec 2026-09-24, section 8).

Un evenement (events_data.EVENTS) a des conditions, un texte et des
options. Une option applique des effets, OU tire une issue parmi
plusieurs (chances modifiees par les savoirs, les traits, les forces).
Elle peut programmer des suites : (evenement, probabilite, delai). Une
suite n'est jamais sure : elle est tiree au sort, puis ses conditions
sont revues le jour ou elle arrive. Les drapeaux (Tribe.flags) gardent
la memoire d'un choix pour plus tard.

Declencheurs :
  - tirage mensuel par peuple (avec un delai minimum entre deux) ;
  - crochets de la simulation : hook("contact"), hook("clan_depart"),
    hook("succession"), hook("cache_trouvee"), propositions de l'IA...
Le joueur voit une carte "A decider" ; le temps continue (partie.
PAUSE_DEFAULT), sauf pendant qu'il la lit (Play.window_hold) ; a
l'echeance, l'option par defaut (la plus sage) est prise.
L'IA vit les memes evenements et choisit seule, tout de suite.

Le texte des effets affiche est tire des donnees (summarize), comme pour
les savoirs. N'importe ni pygame ni render ; sim est importe a la demande.
"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field

from src.kora import francais
from src.kora import points
from src.kora.log import LogKind
from src.kora.world import (
    axial_to_offset,
    enter_cost_for,
    food_production,
    local_winter_weeks,
    offset_to_axial,
)
from src.kora.gamestate import PLAYER_TRIBE_ID, note
from src.kora.types import Hex, Season, stay_order
from src.kora.vision import vision_of
from src.kora import bands as _bands
from src.kora import chiefdom, chiefs, confed, diplo, draws, familles, goods, grain, places, population, sites, systems, tech, villages
from src.kora.bands import gain_prestige, max_bands_of, set_goto, split_band, stock_max, tribe_band_count
from src.kora.path import MOVE_POINTS_PER_WEEK, astar, astar_steps, search_limits
from src.kora.peoples import civ_of
from src.kora import guerre
from src.kora import battle as _battle

# Semaines minimum entre deux evenements "au hasard" pour un peuple.
PLAYER_GAP = 16
# Un meneur qui a RIVAL_RENOWN de renommee de plus que le chef peut lui
# disputer sa place (le lexique le dit au joueur).
RIVAL_RENOWN = 10
AI_GAP = 30
# Au plus cette chance par mois de tirer un evenement au hasard.
PULSE_CAP = 0.45
# Huit (2026-12-20) : une carte attend un an ; a quatre, la cinquieme faisait
# decider la plus ancienne bien avant le delai ecrit dessus (le testeur 2 de
# la 0.37 : « 8 sem. », decidee la semaine d'apres).
MAX_PENDING = 8

MOOD_COLORS = {
    "danger": (200, 90, 70),
    "chance": (120, 190, 110),
    "esprit": (150, 130, 210),
    "peuple": (90, 160, 220),
    "neutre": (210, 180, 90),
}


@dataclass(frozen=True)
class Follow:
    event: str
    prob: float
    delay: tuple = (2, 6)
    # "" : meme bande ; "other_band" : une autre bande du meme peuple.
    retarget: str = ""


@dataclass(frozen=True)
class Outcome:
    chance: float
    effects: tuple = ()
    follow: tuple = ()
    text: str = ""
    # (condition, +chance) : les savoirs et les traits changent les chances.
    mods: tuple = ()


@dataclass(frozen=True)
class Option:
    label: str
    effects: tuple = ()
    outcomes: tuple = ()
    follow: tuple = ()
    requires: tuple = ()
    ai: float = 1.0
    text: str = ""
    # CE QU'ON EN ESPERE quand le gain vient d'une suite (follow) : une
    # pastille, avec sa chance (2026-12-11, huitieme tour, le testeur A :
    # « Le soigner » ne montrait que son cout) ; "" : la suite reste une
    # surprise (« Des suites possibles »).
    hope: str = ""


@dataclass(frozen=True)
class Event:
    id: str
    title: str
    text: str
    scope: str = "band"  # "band" ou "tribe"
    trigger: str = "pulse"  # "pulse", "follow", ou le nom d'un crochet
    weight: float = 0.0
    conds: tuple = ()
    options: tuple = ()
    mood: str = "neutre"
    once: bool = False
    cooldown: int = 0
    player_only: bool = False
    deadline: int = 16
    # Options fabriquees a la volee (succession : un choix par candidat).
    special: str = ""


@dataclass
class Instance:
    uid: int
    event_id: str
    tribe_id: int
    band_id: int = 0
    other: int = 0
    site_id: int = 0
    rival: int = 0
    deadline: int = 0
    data: dict = field(default_factory=dict)


@dataclass
class Book:
    pending: list = field(default_factory=list)
    # (semaine, evenement, portee) : suites programmees.
    scheduled: list = field(default_factory=list)
    last: dict = field(default_factory=dict)
    fired: dict = field(default_factory=dict)
    next_uid: int = 1


def _book(state) -> Book:
    if not isinstance(state.events, Book):
        state.events = Book()
    return state.events


def _events():
    # paresseux : les donnees des evenements importent le moteur (Event, Option...).
    from src.kora.events_data import EVENTS as data

    return data


class _Lazy(dict):
    """EVENTS charge events_data a la premiere lecture (pas d'import croise)."""

    def _fill(self):
        if not dict.__len__(self):
            dict.update(self, _events())

    def get(self, key, default=None):
        self._fill()
        return dict.get(self, key, default)

    def __getitem__(self, key):
        self._fill()
        return dict.__getitem__(self, key)

    def __contains__(self, key):
        self._fill()
        return dict.__contains__(self, key)

    def values(self):
        self._fill()
        return dict.values(self)

    def items(self):
        self._fill()
        return dict.items(self)

    def __iter__(self):
        self._fill()
        return dict.__iter__(self)

    def __len__(self):
        self._fill()
        return dict.__len__(self)


EVENTS = _Lazy()


# --- portee ---------------------------------------------------------------------


def _band(state, inst):
    band = state.bands.get(inst.band_id)
    if band is None or band.population <= 0 or band.tribe_id != inst.tribe_id:
        return None
    return band


def place_of(state, inst):
    """OU SE PASSE UNE CARTE (2026-12-08, troisieme tour, le testeur : « La
    source chaude » disait « un campement ici », pres du clan de Maesen, loin
    de l'ecran ; et apres le choix, le campement etait introuvable) : (la
    bande, sa case) quand elle porte sur une de vos bandes, (None, la case) sur
    un lieu, sinon (None, None). La dalle a alors un bouton « Voir »."""
    band = _band(state, inst)
    if band is not None:
        return band, band.position
    site = state.sites.get(inst.site_id) if inst.site_id else None
    if site is not None:
        return None, site.hex
    return None, None


def _alive(state, tid: int) -> bool:
    return any(b.tribe_id == tid and b.population > 0 for b in state.bands.values())


def names(state, inst) -> dict:
    tribe = state.tribes.get(inst.tribe_id)
    band = _band(state, inst)
    chief = chiefs.chief_of(state, inst.tribe_id)
    other = state.tribes.get(inst.other)
    rival = state.bands.get(inst.rival)
    leader = band.leader.name if band is not None and band.leader is not None else "le chef de bande"
    count = sum(1 for b in state.bands.values() if b.tribe_id == inst.tribe_id and b.population > 0)
    # Le village de la bande, par son nom (une carte qui parle d'un village) ;
    # jamais « votre bande » d'un village (2026-12-21, le deuxieme testeur).
    site = state.sites.get(band.village) if band is not None and band.village else None
    if band is None:
        band_txt = "la tribu"
    elif site is not None:
        band_txt = site.name or "votre village"
    elif band.kind == "armee":
        band_txt = f"la troupe {francais.de(leader)}"
    elif count <= 1:
        band_txt = "votre bande"
    elif chiefs.is_chief_band(state, band):
        band_txt = "la bande du chef"
    else:
        band_txt = f"le clan {francais.de(leader)}"
    if rival is not None and rival.leader is not None:
        leader_rival = rival.leader.name
    else:
        leader_rival = leader
    return {
        "band": band_txt,
        "Band": band_txt[:1].upper() + band_txt[1:],
        "village": (site.name or "votre village") if site is not None else "votre village",
        "leader": leader,
        "rival": leader_rival,
        "chief": chief.name if chief is not None else "le chef",
        "tribe": tribe.name if tribe is not None else "?",
        "other": other.name if other is not None else "étrangers",
        "pop": str(band.population) if band is not None else "?",
        **{k: str(v) for k, v in inst.data.items()},
    }


# Le mot d'un texte que l'effet devait remplir, quand il n'a rien fait
# (2026-12-08 : « Son idee fait son chemin : {savoir} avance. », l'accolade nue
# dans le journal ; une cache videe avant la reponse : « ({butin}) »).
MISSING_WORDS = {"savoir": "un savoir", "butin": "rien", "soleil": "vers des terres à l'hiver plus court"}


class _Words(dict):
    def __missing__(self, key):
        if key in MISSING_WORDS:
            return MISSING_WORDS[key]
        raise KeyError(key)


def _fmt(state, inst, text: str) -> str:
    # francais.relire : "le clan de {leader}" devant Urraur devient "le clan
    # d'Urraur" (2026-12-02).
    try:
        return francais.relire(text.format_map(_Words(names(state, inst))))
    except (KeyError, IndexError, ValueError):
        return text


# --- conditions -------------------------------------------------------------------


# --- les conditions (events.check) --------------------------------------------------


def _cond_chance(state, inst, tribe, band, *args) -> bool:
    return state.story_rng.random() < args[0]


def _cond_knows(state, inst, tribe, band, *args) -> bool:
    return args[0] in tribe.knowledge


def _cond_not_knows(state, inst, tribe, band, *args) -> bool:
    return args[0] not in tribe.knowledge


def _cond_flag(state, inst, tribe, band, *args) -> bool:
    return args[0] in tribe.flags


def _cond_no_flag(state, inst, tribe, band, *args) -> bool:
    return args[0] not in tribe.flags


def _cond_prestige_ge(state, inst, tribe, band, *args) -> bool:
    return tribe.prestige >= args[0]


def _cond_prestige_lt(state, inst, tribe, band, *args) -> bool:
    return tribe.prestige < args[0]


def _cond_week_between(state, inst, tribe, band, *args) -> bool:
    return args[0] <= state.clock.week <= args[1]


def _cond_bands_ge(state, inst, tribe, band, *args) -> bool:
    return tribe_band_count(state, tribe.id) >= args[0]


def _cond_can_split(state, inst, tribe, band, *args) -> bool:
    return band is not None and tribe_band_count(state, tribe.id) < max_bands_of(state, tribe.id)


def _cond_other_alive(state, inst, tribe, band, *args) -> bool:
    return inst.other in state.tribes and _alive(state, inst.other)


def _cond_other_teaches(state, inst, tribe, band, *args) -> bool:
    other = state.tribes.get(inst.other)
    return other is not None and bool(other.knowledge - tribe.knowledge)


def _cond_has_rival(state, inst, tribe, band, *args) -> bool:
    return _rival_band(state, inst.tribe_id) is not None


def _cond_chief_trait(state, inst, tribe, band, *args) -> bool:
    chief = chiefs.chief_of(state, tribe.id)
    return chief is not None and args[0] in chief.traits


def _cond_learning(state, inst, tribe, band, *args) -> bool:
    # L'arbre pousse toujours : une idee neuve y a sa place, s'il en reste une que personne n'a eue (demande pour un joueur : 9 ms par peuple).
    return bool(tribe.learning) or systems.fn("arbre.allume")(state) and (not tribe.is_player or bool(systems.fn("arbre.idee")(state, tribe)[0]))


def _cond_season(state, inst, tribe, band, *args) -> bool:
    world = state.world
    return world.hex_season(band.position).value in args


def _cond_terrain(state, inst, tribe, band, *args) -> bool:
    world = state.world
    return world.terrain(band.position).value in args


def _cond_stock_lt(state, inst, tribe, band, *args) -> bool:
    return band.stock < args[0] * band.population


def _cond_stock_ge(state, inst, tribe, band, *args) -> bool:
    return band.stock >= args[0] * band.population


def _cond_grain_spare(state, inst, tribe, band, *args) -> bool:
    """Le village a du grain de trop, args[0] semaines par personne : ce qu'il
    vendrait (grain._can_give : jamais son creux sous ce qu'il lui faut)."""
    return bool(band.village) and grain._can_give(state, band) >= args[0] * band.population


def _cond_record_harvest(state, inst, tribe, band, *args) -> bool:
    """La derniere recolte du village est la plus grande de sa memoire
    (VillageData.history) : « jamais on n'a vu pareille récolte »."""
    site = places.site_of(state, band)
    history = list(getattr(getattr(site, "data", None), "history", None) or [])
    if not history or history[-1][1] <= 0:
        return False
    return all(history[-1][1] >= crop for _year, crop in history[:-1])


def _cond_pop_ge(state, inst, tribe, band, *args) -> bool:
    return band.population >= args[0]


def _cond_pop_lt(state, inst, tribe, band, *args) -> bool:
    return band.population < args[0]


def _cond_winter_long(state, inst, tribe, band, *args) -> bool:
    world = state.world
    return local_winter_weeks(world, band.position) >= args[0]


def _cond_chief_band(state, inst, tribe, band, *args) -> bool:
    return chiefs.is_chief_band(state, band)


def _cond_not_chief_band(state, inst, tribe, band, *args) -> bool:
    return not chiefs.is_chief_band(state, band)


def _cond_at_camp(state, inst, tribe, band, *args) -> bool:
    return sites.camp_at(state, band) is not None


def _cond_crowded(state, inst, tribe, band, *args) -> bool:
    world = state.world
    mates = [
        b
        for b in state.bands.values()
        if b.id != band.id and b.tribe_id == band.tribe_id and points.lieux(world, b, band) <= 3
    ]
    return len(mates) >= args[0]


def _cond_leader_trait(state, inst, tribe, band, *args) -> bool:
    return band.leader is not None and args[0] in band.leader.traits


def _cond_leader_not_trait(state, inst, tribe, band, *args) -> bool:
    return band.leader is None or args[0] not in band.leader.traits


def _cond_loyalty_lt(state, inst, tribe, band, *args) -> bool:
    return band.loyalty < args[0]


def _cond_near_chief(state, inst, tribe, band, *args) -> bool:
    world = state.world
    heart = chiefs.chief_band(state, tribe.id)
    return heart is not None and points.lieux(world, heart, band) <= args[0]


def _cond_chief_stronger(state, inst, tribe, band, *args) -> bool:
    heart = chiefs.chief_band(state, tribe.id)
    return heart is not None and heart.id != band.id and heart.population > band.population


def _cond_site_alive(state, inst, tribe, band, *args) -> bool:
    return inst.site_id in state.sites


def _cond_is_rival(state, inst, tribe, band, *args) -> bool:
    rival = _rival_band(state, tribe.id)
    return rival is not None and rival.id == band.id


def _cond_village(state, inst, tribe, band, *args) -> bool:
    return bool(band.village)


def _cond_not_village(state, inst, tribe, band, *args) -> bool:
    return not band.village


def _cond_army_moving(state, inst, tribe, band, *args) -> bool:
    return band.kind == "armee" and bool(band.path)


def _cond_crafts(state, inst, tribe, band, *args) -> bool:
    return goods.total_teams(places.site_of(state, band)) > 0


def _cond_trade_partner(state, inst, tribe, band, *args) -> bool:
    active = sorted(
        (r.importer if r.exporter == tribe.id else r.exporter)
        for r in goods.routes_of(state, tribe.id)
        if r.units > 0
    )
    if not active:
        return False
    inst.other = active[0]
    return True


def _cond_no_trade(state, inst, tribe, band, *args) -> bool:
    return not any(
        diplo.has_pact(state, tribe.id, other, "commerce") for other in state.tribes if other != tribe.id
    )


def _cond_foreign_near(state, inst, tribe, band, *args) -> bool:
    """DES NOMADES ETRANGERS pres d'ici (la carte « Des nomades rôdent ») : ni
    un peuple qui a son village, ni un ancien clan ou un peuple frere."""
    world = state.world
    civ = civ_of(state, tribe)
    near = [
        b
        for b in state.bands.values()
        if b.tribe_id != tribe.id
        and b.population > 0
        # La distance d'abord (elle ecarte presque tout le monde), la paix ensuite.
        and points.lieux(world, b, band) <= args[0]
        and state.tribes[b.tribe_id].settled_at < 0
        and civ_of(state, state.tribes[b.tribe_id]) != civ
        and not guerre.at_peace(state, b.tribe_id, tribe.id)
    ]
    if not near:
        return False
    near.sort(key=lambda b: (points.lieux(world, b, band), b.id))
    inst.other = near[0].tribe_id
    return True


# Les conditions qui ne regardent que le peuple.
_TRIBE_CONDITIONS = {
    "chance": _cond_chance,
    "knows": _cond_knows,
    "not_knows": _cond_not_knows,
    "flag": _cond_flag,
    "no_flag": _cond_no_flag,
    "prestige_ge": _cond_prestige_ge,
    "prestige_lt": _cond_prestige_lt,
    "week_between": _cond_week_between,
    "bands_ge": _cond_bands_ge,
    "can_split": _cond_can_split,
    "other_alive": _cond_other_alive,
    "other_teaches": _cond_other_teaches,
    "has_rival": _cond_has_rival,
    "chief_trait": _cond_chief_trait,
    "learning": _cond_learning,
}


# Celles qui regardent la bande de l'evenement (il en faut une).
_BAND_CONDITIONS = {
    "season": _cond_season,
    "terrain": _cond_terrain,
    "stock_lt": _cond_stock_lt,
    "stock_ge": _cond_stock_ge,
    "grain_spare": _cond_grain_spare,
    "record_harvest": _cond_record_harvest,
    "pop_ge": _cond_pop_ge,
    "pop_lt": _cond_pop_lt,
    "winter_long": _cond_winter_long,
    "chief_band": _cond_chief_band,
    "not_chief_band": _cond_not_chief_band,
    "at_camp": _cond_at_camp,
    "crowded": _cond_crowded,
    "leader_trait": _cond_leader_trait,
    "leader_not_trait": _cond_leader_not_trait,
    "loyalty_lt": _cond_loyalty_lt,
    "near_chief": _cond_near_chief,
    "chief_stronger": _cond_chief_stronger,
    "site_alive": _cond_site_alive,
    "is_rival": _cond_is_rival,
    "village": _cond_village,
    "not_village": _cond_not_village,
    "army_moving": _cond_army_moving,
    "crafts": _cond_crafts,
    "trade_partner": _cond_trade_partner,
    "no_trade": _cond_no_trade,
    "foreign_near": _cond_foreign_near,
}


def check(state, inst, cond) -> bool:
    """Une condition (nom, arguments...) sur la portee de l'evenement.
    Les conditions du moteur : _TRIBE_CONDITIONS (le peuple suffit), puis,
    s'il y a une bande, _BAND_CONDITIONS et celles des systemes
    (systems.EVENT_VOCABULARY)."""
    kind, *args = cond
    tribe = state.tribes.get(inst.tribe_id)
    if tribe is None:
        return False
    band = _band(state, inst)
    fn = _TRIBE_CONDITIONS.get(kind)
    if fn is not None:
        return fn(state, inst, tribe, band, *args)
    if band is None:
        return False
    fn = _BAND_CONDITIONS.get(kind) or vocabulary()[0].get(kind)
    if fn is not None:
        return fn(state, inst, tribe, band, *args)
    return False


def _rival_band(state, tid: int):
    chief = chiefs.chief_of(state, tid)
    if chief is None:
        return None
    # Les bandes du peuple d'abord, puis le tri (le meme ordre : par id) :
    # trier toutes les bandes du monde a chaque question coutait cher.
    mine = [b for b in state.bands.values() if b.tribe_id == tid and b.leader is not None]
    for b in sorted(mine, key=lambda b: b.id):
        if chiefs.is_chief_band(state, b):
            continue
        if b.leader.renown >= chief.renown + RIVAL_RENOWN and "fidele" not in b.leader.traits:
            return b
    return None


def conds_ok(state, inst, conds) -> bool:
    return all(check(state, inst, c) for c in conds)


# --- effets ---------------------------------------------------------------------


def _deaths(state, band, lo: int, hi: int) -> int:
    """Des morts (un nombre negatif), ou une famille qui arrive."""
    n = state.story_rng.randint(min(lo, hi), max(lo, hi))
    n = max(-band.population, n)
    if n < 0:
        population.kill(band, -n, why=population.MISHAP)
    else:
        familles.come(state, band, n)
    return n


# --- les effets (events.apply) -----------------------------------------------------


def _eff_prestige(state, inst, tribe, band, *args) -> None:
    if args[0] > 0:
        gain_prestige(state, tribe, args[0])
    else:
        tribe.prestige = max(0, min(100, tribe.prestige + args[0]))


def _eff_flag(state, inst, tribe, band, *args) -> None:
    weeks = args[1] if len(args) > 1 else -1
    tribe.flags[args[0]] = -1 if weeks < 0 else state.tick_count + weeks


def _eff_unflag(state, inst, tribe, band, *args) -> None:
    tribe.flags.pop(args[0], None)


def _eff_loyalty_all(state, inst, tribe, band, *args) -> None:
    for b in state.bands.values():
        if b.tribe_id == tribe.id and not chiefs.is_chief_band(state, b):
            b.loyalty = max(0.0, min(100.0, b.loyalty + args[0]))


def _eff_loyalty_near(state, inst, tribe, band, *args) -> None:
    if band is not None:
        for b in state.bands.values():
            if b.tribe_id == tribe.id and points.lieux(state.world, b, band) <= 3:
                if not chiefs.is_chief_band(state, b):
                    b.loyalty = max(0.0, min(100.0, b.loyalty + args[0]))


def _eff_stock_all(state, inst, tribe, band, *args) -> None:
    for b in state.bands.values():
        if b.tribe_id == tribe.id:
            b.stock = max(0.0, min(stock_max(b, state), b.stock + args[0] * b.population))


def _eff_stock_near(state, inst, tribe, band, *args) -> None:
    if band is not None:
        for b in state.bands.values():
            if b.tribe_id == tribe.id and points.lieux(state.world, b, band) <= 3:
                b.stock = max(0.0, min(stock_max(b, state), b.stock + args[0] * b.population))


def _eff_chief_renown(state, inst, tribe, band, *args) -> None:
    chief = chiefs.chief_of(state, tribe.id)
    if chief is not None:
        chief.renown = max(0, chief.renown + args[0])


def _eff_chief_trait(state, inst, tribe, band, *args) -> None:
    chief = chiefs.chief_of(state, tribe.id)
    if chief is not None and args[0] not in chief.traits:
        chief.traits = chief.traits + (args[0],)


# La raison que pose une carte (une cle de diplo.MOD_TEXT) : "accueil" ou
# "chasses" par defaut, la sienne quand elle en a une (un present, l'entraide,
# un pillage). Deux gestes de meme raison S'ADDITIONNENT, bornes
# (RELATION_BOUNDS, comme les raisons qui s'additionnent dans diplo) : avant,
# diplo.add_mod gardait la plus forte et une carte "relation +12" ne faisait
# rien apres un premier accueil de +15 (revue du 2026-11-27).
RELATION_KEYS = {
    "nomades": "cadeau",
    "represailles": "cadeau",
    "porteurs_perdus": "entraide",
    "cache_trouvee": "pillage",
}
RELATION_BOUNDS = (-60.0, 40.0)


def relation_key(event_id: str, value: float) -> str:
    key = RELATION_KEYS.get(event_id, "")
    if key == "pillage":
        return key if value < 0 else "accueil"
    if key and value > 0:
        return key
    return "accueil" if value > 0 else "chasses"


def _eff_relation(state, inst, tribe, band, *args) -> None:
    if inst.other in state.tribes:
        value = float(args[0])
        key = relation_key(inst.event_id, value)
        diplo.make_contact(state, tribe.id, inst.other, quiet=True)
        mods = diplo.of(state).mods.get(diplo.pair(tribe.id, inst.other), [])
        same = next((m for m in mods if m.key == key and m.actor == tribe.id), None)
        if same is None:
            diplo.add_mod(state, tribe.id, inst.other, key, value, actor=tribe.id)
        else:
            lo, hi = RELATION_BOUNDS
            same.value = max(lo, min(hi, same.value + value))
            same.year = state.clock.year


def _eff_pact(state, inst, tribe, band, *args) -> None:
    if inst.other in state.tribes and _alive(state, inst.other):
        what = args[0]
        if what == "treve":
            # La paix des deux pays, comme a l'ecran Peuples (guerre.make_peace).
            guerre.make_peace(state, tribe.id, inst.other)
        elif what == "alliance":
            diplo.add_pact(state, tribe.id, inst.other, "alliance")
            diplo.add_mod(state, tribe.id, inst.other, "mariage", 15)
        elif what == "tribut_paye":
            # En guerre declaree : le tribut finit la guerre.
            guerre.tribute_peace(state, tribe.id, inst.other)
            diplo.add_pact(state, tribe.id, inst.other, "tribut", diplo.TRIBUTE_WEEKS, payer=tribe.id)
        elif what == "commerce":
            diplo.add_pact(state, tribe.id, inst.other, "commerce")
            diplo.add_mod(state, tribe.id, inst.other, "echanges", 5)
        elif what == "protection":
            chiefdom.make_vassal(state, inst.other, tribe.id, "protection")
            diplo.add_mod(state, inst.other, tribe.id, "protection", 5)
        elif what == "confederation":
            if not confed.block(state, inst.other, tribe.id):
                confed.form(state, inst.other, tribe.id)
        elif what == "soumission":
            guerre.submit(state, inst.other, tribe.id)


def _eff_conquest(state, inst, tribe, band, *args) -> None:
    if inst.other in state.tribes:
        chiefdom.conquer(state, tribe.id, inst.other, inst.site_id, args[0])


def _eff_casus(state, inst, tribe, band, *args) -> None:
    if inst.other in state.tribes:
        state.diplo.casus[(inst.other, tribe.id)] = state.tick_count + 52
        diplo.add_mod(state, inst.other, tribe.id, "tribut_refuse", -10, actor=tribe.id)


def _teach_pool(state, tribe, other) -> list:
    """Les savoirs qu'un autre peuple peut vous faire avancer (tech_progress) :
    ceux qu'il connait et pas vous ; jamais un savoir que le sort a ecarte
    (draws), un grand tournant (il arrive par sa presence : turning) ni un
    savoir d'une voie fermee : des points n'y servent a rien (learning.status ;
    revue du 2026-11-27). Ceux dont vous avez les prerequis d'abord."""
    pool = sorted(other.knowledge - tribe.knowledge) if other is not None else []
    pool = [
        t for t in pool
        if t in tech.TECHS and not tech.TECHS[t].turning and not tech.closed(tribe, tech.TECHS[t]) and not draws.absent(state, tribe.id, t)
    ]
    if systems.fn("arbre.allume")(state):
        # Ce que vos gens peuvent en prendre (la matiere, le savoir-faire d'avant).
        return [t for t in pool if systems.fn("arbre_lu.exemple")(state, tribe.id, t)[0]]
    return [t for t in pool if not [p for p in tech.TECHS[t].prereqs if p not in tribe.knowledge]] or pool


def _montre(state, tribe, tid: str, share: float) -> None:
    """Un savoir avance de `share`. Quand l'arbre pousse tout seul (arbre.allume), rien ne s'etudie : c'est un exemple sous les yeux,
    vos gens en prennent le geste a la quinzaine (arbre.avancer : a partir de 45 % ; arbre_lu.exemple dit lequel)."""
    cost = tech.TECHS[tid].cost
    share = max(share, 0.5) if systems.fn("arbre.allume")(state) else share
    tribe.progress[tid] = min(cost - 1.0, tribe.progress.get(tid, 0.0) + cost * share)


def _son_nom(state, tid: str) -> str:
    """Son nom pour le joueur : le savoir, ou le geste dont il vient quand l'arbre pousse tout seul."""
    return systems.fn("arbre_lu.vient_de")(tid, 1) if systems.fn("arbre.allume")(state) else tech.TECHS[tid].name


def _eff_tech_progress(state, inst, tribe, band, *args) -> None:
    pool = _teach_pool(state, tribe, state.tribes.get(inst.other))
    if pool:
        tid = state.story_rng.choice(pool)
        _montre(state, tribe, tid, args[0])
        inst.data["savoir"] = _son_nom(state, tid)


def _eff_tech_progress_id(state, inst, tribe, band, *args) -> None:
    tid, share = args
    if tid in tech.TECHS and tid not in tribe.knowledge:
        _montre(state, tribe, tid, share)


def _eff_reveal(state, inst, tribe, band, *args) -> None:
    _reveal(state, inst, args[0])


def _eff_crown(state, inst, tribe, band, *args) -> None:
    target = state.bands.get(args[0]) if args else band
    if target is not None and target.tribe_id == tribe.id:
        chiefs.crown(state, tribe.id, target.id, quiet=True)


def _eff_learn_boost(state, inst, tribe, band, *args) -> None:
    tid = tribe.learning
    if systems.fn("arbre.allume")(state):
        if l := systems.fn("arbre.enseigner")(state, tribe, inst.data.get("idee", ())):
            # « Vos gens apprennent le don de bêtes » : ni ce que c'est, ni a quoi il sert (le huitieme joueur neuf).
            dit = systems.fn("noms.fait")(l)
            inst.data["savoir"] = f"{systems.fn('noms.geste')(l)} ({dit[:1].lower() + dit[1:]})"
    elif tid and tid in tech.TECHS:
        cost = tech.TECHS[tid].cost
        tribe.progress[tid] = min(cost - 1.0, tribe.progress.get(tid, 0.0) + cost * args[0])
        inst.data["savoir"] = tech.TECHS[tid].name


def _eff_rival_loyalty(state, inst, tribe, band, *args) -> None:
    rival = state.bands.get(inst.rival)
    if rival is not None and rival.tribe_id == tribe.id:
        rival.loyalty = max(0.0, min(100.0, rival.loyalty + args[0]))


def _eff_stock(state, inst, tribe, band, *args) -> None:
    band.stock = max(0.0, min(stock_max(band, state), band.stock + args[0] * band.population))


def _eff_good(state, inst, tribe, band, *args) -> None:
    tribe.goods[args[0]] = min(goods.CAP, tribe.goods.get(args[0], 0.0) + args[1])


def _eff_lose_goods(state, inst, tribe, band, *args) -> None:
    if tribe.goods:
        good = max(sorted(tribe.goods), key=lambda g: tribe.goods[g])
        left = tribe.goods[good] - args[0]
        if left > 1e-6:
            tribe.goods[good] = left
        else:
            del tribe.goods[good]


def _eff_craft_bonus(state, inst, tribe, band, *args) -> None:
    site = places.site_of(state, band)
    for cid, n in sorted(goods.teams(site).items()):
        craft = goods.CRAFTS.get(cid)
        if n and craft is not None and craft.good:
            tribe.goods[craft.good] = min(goods.CAP, tribe.goods.get(craft.good, 0.0) + args[0])


def _eff_pop(state, inst, tribe, band, *args) -> None:
    if args[0] > 0:
        # Ceux qui arrivent viennent du pays (familles.py) : jamais plus qu'il
        # n'y en a.
        familles.come(state, band, state.story_rng.randint(args[0], args[1]))
        return
    _deaths(state, band, args[0], args[1])


def _eff_pop_pct(state, inst, tribe, band, *args) -> None:
    n = int(round(band.population * args[0]))
    if n > 0:
        familles.come(state, band, n)
    else:
        population.kill(band, min(-n, band.population - 1), why=population.MISHAP)


def _eff_loyalty(state, inst, tribe, band, *args) -> None:
    if not chiefs.is_chief_band(state, band):
        band.loyalty = max(0.0, min(100.0, band.loyalty + args[0]))


def _eff_loyalty_set(state, inst, tribe, band, *args) -> None:
    if not chiefs.is_chief_band(state, band):
        band.loyalty = float(args[0])


def _eff_renown(state, inst, tribe, band, *args) -> None:
    if band.leader is not None:
        band.leader.renown = max(0, band.leader.renown + args[0])


def _eff_trait(state, inst, tribe, band, *args) -> None:
    if band.leader is not None and args[0] not in band.leader.traits:
        band.leader.traits = band.leader.traits + (args[0],)


def _eff_heir(state, inst, tribe, band, *args) -> None:
    chiefs.set_heir(state, band.id)


def _eff_stop(state, inst, tribe, band, *args) -> None:
    if not band.retreating:
        band.path = []
        band.order = stay_order()


def _eff_goto_far(state, inst, tribe, band, *args) -> None:
    # Vos bandes : le lieu que la carte promettait (far_target : ou, en
    # combien de semaines, ce qu'on y trouve ; jamais chez une autre de vos
    # bandes). Un peuple de l'IA : un lieu tire a args[0]..args[1] lieues ou
    # un chemin mene (_far_spot). La nouvelle dit ou, et y mene (resolve :
    # "vers", "ou").
    if tribe.is_player:
        target = _far_of(state, band, args[0], args[1])
        heart = heart_words(state, inst, target) if target is not None else ""
        if target is not None and set_goto(state, band.id, target["hex"], max_nodes=target["max_nodes"], max_cost=target["max_cost"]):
            h = target["hex"]
            inst.data["vers"] = f"{h.q},{h.r}"
            inst.data["ou"] = far_words(target) + heart
        return
    spot = _far_spot(state, band, args[0], args[1])
    if spot is not None and set_goto(state, band.id, spot, max_nodes=FAR_LIMITS[0], max_cost=FAR_LIMITS[1]):
        inst.data["vers"] = f"{spot.q},{spot.r}"
        inst.data["ou"] = _far_words(state, band, spot)


def _eff_goto_warm(state, inst, tribe, band, *args) -> None:
    # Le lieu que la carte promettait (warm_target : un hiver plus court qui
    # nourrit mieux) ; la nouvelle dit ou, et mene au lieu (resolve : "vers").
    target = _warm_of(state, band, args[0])
    if target is None:
        return
    h = target["hex"]
    heart = heart_words(state, inst, target)
    if set_goto(state, band.id, h, max_nodes=target["max_nodes"], max_cost=target["max_cost"]):
        inst.data["soleil"] = warm_words(target) + heart
        inst.data["vers"] = f"{h.q},{h.r}"


def _eff_split(state, inst, tribe, band, *args) -> None:
    if tribe.is_player and len(args) >= 2:
        # Le lieu que la carte promettait au clan qui part (far_target, le
        # clan avant qu'il naisse : _child_of), cherche avant la scission.
        target = _far_of(state, band, args[0], args[1], SPLIT_LIMITS, split=True)
        nid = split_band(state, band.id)
        if nid is not None and target is not None:
            h = target["hex"]
            if set_goto(state, nid, h, max_nodes=target["max_nodes"], max_cost=target["max_cost"]):
                inst.data["vers"] = f"{h.q},{h.r}"
                inst.data["ou"] = far_words(target)
        return
    nid = split_band(state, band.id)
    if nid is not None and len(args) >= 2:
        child = state.bands[nid]
        spot = _far_spot(state, child, args[0], args[1], SPLIT_LIMITS)
        if spot is not None and set_goto(state, nid, spot, max_nodes=SPLIT_LIMITS[0], max_cost=SPLIT_LIMITS[1]):
            inst.data["vers"] = f"{spot.q},{spot.r}"
            inst.data["ou"] = _far_words(state, child, spot)


def _eff_camp_back(state, inst, tribe, band, *args) -> None:
    """Ceux qui campaient au loin reviennent (la carte « Ils reviennent du
    camp » d'une partie d'avant 2026-12-21, qui n'en gardait que le nombre :
    des gens comme ceux du village ; depuis, ils reviennent seuls,
    villages.update_steps)."""
    n = int(inst.data.get("campeurs", 0) or 0)
    if n > 0:
        who = inst.data.pop("qui", None)
        if who and population.size(who) == n:
            population.join(band, who)
        else:
            population.add(band, n, "")
        inst.data["campeurs"] = 0


def _eff_secede(state, inst, tribe, band, *args) -> None:
    chiefs.secede(state, band.id, hostile=bool(args and args[0]))


def _eff_camp(state, inst, tribe, band, *args) -> None:
    sites.make_camp(state, band.id)


def _eff_stock_pct(state, inst, tribe, band, *args) -> None:
    band.stock = max(0.0, band.stock * (1.0 + args[0]))


def _eff_seed_pct(state, inst, tribe, band, *args) -> None:
    site = places.site_of(state, band)
    if site is not None:
        site.data.seed = max(0.0, site.data.seed * (1.0 + args[0]))


def _eff_eat_seed(state, inst, tribe, band, *args) -> None:
    inst.data["butin"] = int(villages.eat_seed(state, band))


def _eff_lean(state, inst, tribe, band, *args) -> None:
    """Rien ne change : le grenier reste trop court (lean_chips le dit)."""


def _village_low(state, band) -> float | None:
    """Le creux du village de cette bande (villages.food_low), en semaines."""
    site = places.site_of(state, band) if band is not None and band.village else None
    return None if site is None else villages.food_low(state, site, band)[1]


def lean_chips(state, inst, tribe, band, *args) -> list:
    """CE QUE COUTE DE NE RIEN FAIRE (joue, 2026-12-22 : « Garder les
    semences : Rien de plus », puis 6 morts de faim au village) : « il
    manquera 3 sem. de vivres avant la récolte »."""
    low = _village_low(state, band)
    if low is None:
        return []
    return [Chip(f"{villages.weeks_left(low)} avant la récolte", "perte" if low < 0 else "neutre", "vivres")]


def eat_seed_chips(state, inst, tribe, band, *args) -> list:
    """Manger les semences : combien de vivres, et ce que ca coute (la
    pastille ne disait que le cout)."""
    site = places.site_of(state, band) if band is not None and band.village else None
    seed = int(site.data.seed) if site is not None else 0
    out = [Chip(f"+{seed} vivres", "gain", "vivres")] if seed > 0 else []
    return out + [Chip("pas de champs au printemps", "perte", "ble")]


# Les pastilles que le moteur donne lui-meme a un effet (avant celles des
# systemes : EVENT_CHIPS).
_OWN_CHIPS = {"lean": lean_chips, "eat_seed": eat_seed_chips}


def _eff_burn(state, inst, tribe, band, *args) -> None:
    villages.pillaged(state, band)


def _eff_steal_cache(state, inst, tribe, band, *args) -> None:
    site = state.sites.get(inst.site_id)
    if site is not None and site.store >= 1:
        take = min(site.store, max(0.0, stock_max(band, state) - band.stock))
        band.stock += take
        site.store -= take
        inst.data["butin"] = int(take)


# Les effets qui ne touchent que le peuple.
_TRIBE_EFFECTS = {
    "prestige": _eff_prestige,
    "flag": _eff_flag,
    "unflag": _eff_unflag,
    "loyalty_all": _eff_loyalty_all,
    "loyalty_near": _eff_loyalty_near,
    "stock_all": _eff_stock_all,
    "stock_near": _eff_stock_near,
    "chief_renown": _eff_chief_renown,
    "chief_trait": _eff_chief_trait,
    "relation": _eff_relation,
    "pact": _eff_pact,
    "conquest": _eff_conquest,
    "casus": _eff_casus,
    "tech_progress": _eff_tech_progress,
    "tech_progress_id": _eff_tech_progress_id,
    "reveal": _eff_reveal,
    "crown": _eff_crown,
    "learn_boost": _eff_learn_boost,
    "rival_loyalty": _eff_rival_loyalty,
}


# Ceux qui touchent la bande de l'evenement (il en faut une).
_BAND_EFFECTS = {
    "stock": _eff_stock,
    "good": _eff_good,
    "lose_goods": _eff_lose_goods,
    "craft_bonus": _eff_craft_bonus,
    "pop": _eff_pop,
    "pop_pct": _eff_pop_pct,
    "loyalty": _eff_loyalty,
    "loyalty_set": _eff_loyalty_set,
    "renown": _eff_renown,
    "trait": _eff_trait,
    "heir": _eff_heir,
    "stop": _eff_stop,
    "goto_far": _eff_goto_far,
    "goto_warm": _eff_goto_warm,
    "split": _eff_split,
    "camp_back": _eff_camp_back,
    "secede": _eff_secede,
    "camp": _eff_camp,
    "stock_pct": _eff_stock_pct,
    "seed_pct": _eff_seed_pct,
    "eat_seed": _eff_eat_seed,
    "lean": _eff_lean,
    "burn": _eff_burn,
    "steal_cache": _eff_steal_cache,
}


# UN EFFET SANS OBJET (2026-12-08, le testeur : « Une idee neuve » promettait
# « le savoir en cours avance de 30 % », et ce choix se faisait d'office, alors
# qu'aucun savoir n'etait plus en cours : les 30 % se perdaient). Une carte
# attend la reponse du joueur des semaines ; ce sur quoi porte un effet peut
# manquer quand il choisit (le savoir appris, la bande partie, la cache vide).
# void_reason le dit ; la pastille le montre (summary_chips) ; une option dont
# TOUS les effets sont sans objet ne se choisit pas (options_for : bloquee, et
# jamais faite d'office) ; elle redevient possible quand l'objet revient.
def _void_teach(state, inst, tribe, band, *args) -> str:
    # Chaque raison suit le garde de son effet, ni plus ni moins.
    other = state.tribes.get(inst.other)
    if other is None:
        return "ce peuple n'est plus"
    return "" if _teach_pool(state, tribe, other) else "ils n'ont plus rien à vous apprendre"


def _void_tech_id(state, inst, tribe, band, *args) -> str:
    t = tech.TECHS.get(args[0])
    if t is None:
        return "ce savoir n'existe pas"
    if t.id in tribe.knowledge:
        return f"{t.name} : déjà connu"
    return systems.fn("arbre_lu.exemple")(state, tribe.id, t.id)[1] if systems.fn("arbre.allume")(state) else ""


def _void_crafts(state, inst, tribe, band, *args) -> str:
    site = places.site_of(state, band)
    made = [cid for cid, n in sorted(goods.teams(site).items()) if n and goods.CRAFTS.get(cid) is not None and goods.CRAFTS[cid].good]
    return "" if made else "aucun métier du village ne fait de biens"


def _void_cache(state, inst, tribe, band, *args) -> str:
    site = state.sites.get(inst.site_id)
    return "" if site is not None and site.store >= 1 else "la cache est vide"


def _void_chief(state, inst, tribe, band, *args) -> str:
    return "" if chiefs.chief_of(state, tribe.id) is not None else "vous n'avez pas de chef"


def _void_chief_trait(state, inst, tribe, band, *args) -> str:
    chief = chiefs.chief_of(state, tribe.id)
    if chief is None:
        return "vous n'avez pas de chef"
    return f"le chef est déjà {_trait_name(args[0]).lower()}" if args[0] in chief.traits else ""


def _void_leader(state, inst, tribe, band, *args) -> str:
    return "" if band.leader is not None else "la bande n'a pas de chef"


def _void_trait(state, inst, tribe, band, *args) -> str:
    if band.leader is None:
        return "la bande n'a pas de chef"
    return f"son chef est déjà {_trait_name(args[0]).lower()}" if args[0] in band.leader.traits else ""


def _void_rival(state, inst, tribe, band, *args) -> str:
    rival = state.bands.get(inst.rival)
    return "" if rival is not None and rival.tribe_id == tribe.id else "son clan n'est plus là"


def _void_goods(state, inst, tribe, band, *args) -> str:
    return "" if tribe.goods else "vous n'avez pas de charge à perdre"


def _void_camp(state, inst, tribe, band, *args) -> str:
    # 2026-12-08, troisieme tour (la meme famille que « la source chaude ») :
    # « S'y installer pour l'hiver » ne faisait RIEN quand la bande ne pouvait
    # pas camper (sans Huttes et campements, trop de campements, un des siens
    # tout pres), et rien ne le disait. La raison est celle du bouton Camper.
    why = sites.camp_block(state, band.id)
    return why[:1].lower() + why[1:] if why else ""


def _warm_of(state, band, walk: int):
    """warm_target, une fois par lecture de carte (options_for : la partie ne
    change pas pendant qu'on la lit) ; ailleurs, calcule a chaque appel. Pour
    un peuple de l'IA, WARM_LOOK_AI essais."""
    tribe = state.tribes.get(band.tribe_id)
    tries = WARM_LOOK if tribe is not None and tribe.is_player else WARM_LOOK_AI
    if not _SCOPE:
        return warm_target(state, band, walk, tries)
    memo = _SCOPE[-1]
    # La bande telle qu'elle est (un effet d'avant, dans le meme choix, a pu
    # la changer).
    key = ("warm", band.id, walk, band.position, band.fu, band.fv, band.population, band.stock)
    if key not in memo:
        memo[key] = warm_target(state, band, walk, tries)
    return memo[key]


def _void_pop(state, inst, tribe, band, *args) -> str:
    # Des gens promis, et plus une famille dans le pays (familles.py).
    return "" if args[0] <= 0 or familles.found(state, band, max(1, int(args[0]))) else "plus personne aux alentours"


def _void_warm(state, inst, tribe, band, *args) -> str:
    # 2026-12-08, cinquieme tour : jamais une promesse fausse ; sans lieu qui
    # la tienne, le choix le dit (et ne se fait pas d'office). Un peuple de
    # l'IA ne lit pas la carte : il ne cherche le lieu que s'il part (le
    # calcul, la semaine du monde) ; sans lieu, il reste.
    if not tribe.is_player or _warm_of(state, band, args[0]) is not None:
        return ""
    return f"aucune terre à l'hiver plus court et plus nourricier à moins de {francais.nombre(args[0], 'semaine')} de marche"


def _void_far(state, inst, tribe, band, *args) -> str:
    # La marche promise : un lieu a cette distance ou un chemin mene, hors des
    # terres de vos autres bandes (far_target). Un peuple de l'IA ne lit pas
    # la carte.
    if not tribe.is_player or band is None or _far_of(state, band, args[0], args[1]) is not None:
        return ""
    return f"aucun lieu praticable à {args[0]} à {args[1]} lieues{_mates_said(state, band)}"


def _void_idee(state, tribe) -> str:
    if systems.fn("arbre.allume")(state):
        return "" if systems.fn("arbre_lu.idee")(state, tribe.id) else "vos gens savent déjà faire tout ce qui est à leur portée"
    return "" if tribe.learning in tech.TECHS else "aucun savoir en cours"


VOID = {
    "learn_boost": lambda state, inst, tribe, band, *a: _void_idee(state, tribe),
    "tech_progress": _void_teach,
    "tech_progress_id": _void_tech_id,
    "craft_bonus": _void_crafts,
    "steal_cache": _void_cache,
    "chief_renown": _void_chief,
    "chief_trait": _void_chief_trait,
    "renown": _void_leader,
    "trait": _void_trait,
    "rival_loyalty": _void_rival,
    "lose_goods": _void_goods,
    "camp": _void_camp,
    "pop": _void_pop,
    "pop_pct": _void_pop,
    "goto_warm": _void_warm,
    "goto_far": _void_far,
}
# Ce que dit une option dont l'effet est sans objet : quoi faire pour qu'il en
# ait un (sinon : "Sans effet aujourd'hui : <raison>.").
VOID_HINT = {
    "learn_boost": lambda a: f"Aucun savoir en cours : choisissez-en un dans l'arbre (touche T), et son idée le fera avancer de {round(a[0] * 100)} %.",
}


def void_reason(state, inst, effect) -> str:
    """Pourquoi cet effet ne ferait rien aujourd'hui ("" : il porte). Un
    effet de bande sans sa bande (partie, reunie, morte) n'a pas d'objet :
    apply l'ignore."""
    kind, *args = effect
    tribe = state.tribes.get(inst.tribe_id)
    if tribe is None:
        return ""
    band = _band(state, inst)
    if kind not in _TRIBE_EFFECTS and band is None and (kind in _BAND_EFFECTS or kind in vocabulary()[1]):
        return "la bande n'est plus là"
    fn = VOID.get(kind)
    return fn(state, inst, tribe, band, *args) if fn is not None else ""


# Une option sans objet, en pastilles (_void_chips) : le pourquoi court,
# en donnees ; la phrase entiere (_void_option) va dans la bulle.
VOID_CHIPS = {
    "goto_warm": lambda a: [Chip("aucune terre plus douce", "neutre", "hiver"), Chip(f"à moins de {francais.nombre(a[0], 'semaine')} de marche", "neutre")],
    "goto_far": lambda a: [Chip("aucun lieu praticable", "neutre"), Chip(f"à {a[0]} à {a[1]} lieues", "neutre")],
    "learn_boost": lambda a: [Chip("aucun savoir en cours", "neutre", "savoir"), Chip("touche T : en choisir un", "neutre")],
}


def _void_chips(state, inst, opt) -> list:
    """Les pastilles d'une option sans objet (_void_option) : « sans effet
    aujourd'hui », puis son pourquoi."""
    kind = opt.effects[0][0]
    make = VOID_CHIPS.get(kind) if kind != "learn_boost" or not systems.fn("arbre.allume")(state) else None
    why = make(opt.effects[0][1:]) if make is not None else [(void_reason(state, inst, opt.effects[0]), "neutre")]
    return [("sans effet aujourd'hui", "perte")] + why


def _void_option(state, inst, opt) -> str:
    """Le texte d'une option dont TOUS les effets sont sans objet (et rien
    d'autre : ni issues, ni suites) ; "" sinon."""
    if not opt.effects or opt.outcomes or opt.follow:
        return ""
    reasons = [void_reason(state, inst, e) for e in opt.effects]
    if not all(reasons):
        return ""
    hint = VOID_HINT.get(opt.effects[0][0]) if not systems.fn("arbre.allume")(state) else None  # rien ne s'y choisit
    return hint(opt.effects[0][1:]) if hint is not None else f"Sans effet aujourd'hui : {reasons[0]}."


# UN GAIN BORNE (2026-12-08, troisieme tour, le testeur : « Grande chasse :
# +6 sem. de vivres », et la reserve du clan d'Urraur passait de 237 a 240 :
# elle etait presque pleine, et la carte ne le disait pas ; « +2 sem. » ne
# donnait rien a une reserve pleine). La meme famille que VOID : ce sur quoi
# porte l'effet le BORNE quand on repond (une reserve pleine, un attachement
# ou un prestige au plus haut, un savoir presque fini). short_reason le dit,
# en mots et en nombre ; la pastille et le detail le montrent. Le jeu ne
# change pas : une option bornee reste possible (elle porte souvent d'autres
# effets) ; chaque raison refait le calcul de son effet, ni plus ni moins.
# La fin d'une raison quand l'effet ne donnera RIEN (sa pastille devient
# neutre, comme celle d'un effet sans objet).
NOTHING = "rien de plus"


# Presque tout arrive (9 vivres sur 10 au moins) : rien a dire (joue le
# 2026-12-08 : « +6 sem. de vivres (sa reserve est presque pleine : +114
# vivres seulement) » pour 120 promis chargeait la pastille pour rien).
FOOD_ENOUGH = 0.9


# DES VIVRES, EN VIVRES (2026-12-10, tour 7, le testeur : « +6 sem. de vivres
# (sa reserve est presque pleine : +3 vivres seulement) », et la bulle redisait
# la phrase ; le joueur ne savait pas ce qu'il gagnait). La pastille dit UN
# nombre, celui qui arrive vraiment, en vivres comme la fiche (food_gain) ; la
# raison en peu de mots ; la bulle l'explique sans le redire.
FOOD_KINDS = ("stock", "stock_all", "stock_near")


def _food_bands(state, inst, effect) -> list | None:
    """Les bandes que nourrit un effet de vivres de cette carte, ou None."""
    tribe = state.tribes.get(inst.tribe_id)
    band = _band(state, inst)
    if tribe is None:
        return None
    if effect[0] == "stock":
        return [band] if band is not None else None
    if effect[0] == "stock_all":
        return [b for b in state.bands.values() if b.tribe_id == tribe.id]
    if band is None:
        return None
    return [b for b in state.bands.values() if b.tribe_id == tribe.id and points.lieux(state.world, b, band) <= 3]


def food_gain(state, inst, effect) -> tuple[float, float] | None:
    """(ce qui arrive vraiment, ce que ses semaines promettent), en vivres, pour
    un effet de vivres (FOOD_KINDS) : le calcul de _eff_stock, ni plus ni
    moins ; None sans bande."""
    if effect[0] not in FOOD_KINDS or len(effect) < 2:
        return None
    bands = _food_bands(state, inst, effect)
    if not bands:
        return None
    weeks = effect[1]
    got = sum(max(0.0, min(stock_max(b, state), b.stock + weeks * b.population)) - b.stock for b in bands)
    return got, sum(weeks * b.population for b in bands)


def _food_short(state, bands, weeks: float) -> str:
    gain = sum(weeks * b.population for b in bands)
    got = sum(max(0.0, min(stock_max(b, state), b.stock + weeks * b.population) - b.stock) for b in bands)
    if weeks <= 0 or got >= min(gain - 0.5, FOOD_ENOUGH * gain):
        return ""
    one = len(bands) == 1
    if got < 0.5:
        return "sa réserve est pleine : rien de plus" if one else "les réserves sont pleines : rien de plus"
    return "sa réserve est presque pleine" if one else "des réserves presque pleines"


def _short_stock(state, inst, tribe, band, *args) -> str:
    return _food_short(state, [band], args[0]) if band is not None else ""


def _short_stock_all(state, inst, tribe, band, *args) -> str:
    return _food_short(state, [b for b in state.bands.values() if b.tribe_id == tribe.id], args[0])


def _short_stock_near(state, inst, tribe, band, *args) -> str:
    if band is None:
        return ""
    return _food_short(state, [b for b in state.bands.values() if b.tribe_id == tribe.id and points.lieux(state.world, b, band) <= 3], args[0])


def _short_cache(state, inst, tribe, band, *args) -> str:
    site = state.sites.get(inst.site_id)
    if band is None or site is None or site.store < 1:
        return ""
    take = min(site.store, max(0.0, stock_max(band, state) - band.stock))
    if take >= site.store - 0.5:
        return ""
    if take < 0.5:
        return f"sa réserve est pleine : {NOTHING}"
    return f"sa réserve est presque pleine : +{take:.0f} vivres seulement"


def _goods_words(got: float, gain: float) -> str:
    if gain <= 0 or got >= gain - 0.05:
        return ""
    if got < 0.05:
        return "la réserve du peuple est pleine : rien de plus"
    return f"la réserve du peuple est presque pleine : +{francais.decimal(got)} seulement"


def _short_good(state, inst, tribe, band, *args) -> str:
    have = tribe.goods.get(args[0], 0.0)
    return _goods_words(max(0.0, min(goods.CAP, have + args[1]) - have), args[1])


def _short_crafts(state, inst, tribe, band, *args) -> str:
    if band is None:
        return ""
    site = places.site_of(state, band)
    made = [goods.CRAFTS[cid].good for cid, n in sorted(goods.teams(site).items()) if n and goods.CRAFTS.get(cid) is not None and goods.CRAFTS[cid].good]
    have = {g: tribe.goods.get(g, 0.0) for g in made}
    got = 0.0
    for g in made:
        new = min(goods.CAP, have[g] + args[0])
        got += max(0.0, new - have[g])
        have[g] = new
    words = _goods_words(got, args[0] * len(made))
    # Plusieurs biens : ce qui viendra est un total (« +0,5 en tout »), pas
    # « de chaque » (_bounded_chip).
    return words.replace(" seulement", " en tout seulement") if len(made) > 1 else words


def _loyalty_words(have: float, n: float, who: str) -> str:
    got = min(100.0, have + n) - have
    if n <= 0 or got >= n - 0.5:
        return ""
    if got < 0.5:
        return f"{who} est au plus haut : rien de plus"
    return f"{who} est à {have:.0f} : +{got:.0f} seulement"


def _short_loyalty(state, inst, tribe, band, *args) -> str:
    if band is None or args[0] <= 0:
        return ""
    if chiefs.is_chief_band(state, band):
        return f"la bande du chef n'a pas d'attachement : {NOTHING}"
    return _loyalty_words(band.loyalty, args[0], "son attachement")


def _short_rival(state, inst, tribe, band, *args) -> str:
    rival = state.bands.get(inst.rival)
    if rival is None or rival.tribe_id != tribe.id or args[0] <= 0:
        return ""
    return _loyalty_words(rival.loyalty, args[0], "l'attachement de son clan")


def _clans_short(state, clans, n: float) -> str:
    if n <= 0:
        return ""
    if not clans:
        return f"aucun clan hors de la bande du chef : {NOTHING}"
    got = sum(min(100.0, b.loyalty + n) - b.loyalty for b in clans)
    if got >= n * len(clans) - 0.5:
        return ""
    if got < 0.5:
        return "les clans sont au plus haut : rien de plus"
    return f"des clans déjà au plus haut : +{got:.0f} en tout seulement"


def _short_loyalty_all(state, inst, tribe, band, *args) -> str:
    return _clans_short(state, [b for b in state.bands.values() if b.tribe_id == tribe.id and not chiefs.is_chief_band(state, b)], args[0])


def _short_loyalty_near(state, inst, tribe, band, *args) -> str:
    if band is None:
        return ""
    near = [b for b in state.bands.values() if b.tribe_id == tribe.id and points.lieux(state.world, b, band) <= 3 and not chiefs.is_chief_band(state, b)]
    return _clans_short(state, near, args[0])


def _short_prestige(state, inst, tribe, band, *args) -> str:
    amount = args[0]
    if amount <= 0:
        return ""
    mult = tech.bonuses(tribe).prestige_gain
    if mult != 1.0:
        amount = max(1, round(amount * mult))
    got = min(100, tribe.prestige + amount) - tribe.prestige
    if got >= amount:
        return ""
    if got <= 0:
        return "votre prestige est au plus haut : rien de plus"
    return f"votre prestige est à {tribe.prestige} : +{got} seulement"


def _tech_words(tribe, tid: str, share: float) -> str:
    t = tech.TECHS.get(tid)
    if t is None or tid in tribe.knowledge or not t.cost:
        return ""
    have = tribe.progress.get(tid, 0.0)
    got = max(0.0, min(t.cost - 1.0, have + t.cost * share) - have)
    if got >= t.cost * share - 0.5:
        return ""
    if got < 0.5:
        return f"{t.name} est presque appris : rien de plus"
    return f"{t.name} est presque appris : +{round(100 * got / t.cost)} % seulement"


def _short_pop_pct(state, inst, tribe, band, *args) -> str:
    if band is None or args[0] <= 0 or state.familles is None:
        return ""
    want, got = int(round(band.population * args[0])), familles.around(state, band)
    return f"peu de familles aux alentours : +{francais.nombre(got, 'personne')} seulement" if got < want else ""


def _short_split(state, inst, tribe, band, *args) -> str:
    # Le nouveau clan qui doit partir au loin (split, lo, hi) : sans lieu
    # praticable a cette distance, il reste pres (la scission se fait).
    if band is None or len(args) < 2 or not tribe.is_player:
        return ""
    if _far_of(state, band, args[0], args[1], SPLIT_LIMITS, split=True) is not None:
        return ""
    return f"aucun lieu praticable à {args[0]} à {args[1]} lieues : le clan restera près"


SHORT = {
    "stock": _short_stock,
    "stock_all": _short_stock_all,
    "stock_near": _short_stock_near,
    "steal_cache": _short_cache,
    "good": _short_good,
    "craft_bonus": _short_crafts,
    "loyalty": _short_loyalty,
    "rival_loyalty": _short_rival,
    "loyalty_all": _short_loyalty_all,
    "loyalty_near": _short_loyalty_near,
    "prestige": _short_prestige,
    "learn_boost": lambda state, inst, tribe, band, *a: _tech_words(tribe, tribe.learning, a[0]) if tribe.learning else "",
    "tech_progress_id": lambda state, inst, tribe, band, *a: "" if systems.fn("arbre.allume")(state) else _tech_words(tribe, a[0], a[1]),
    "split": _short_split,
    "pop_pct": _short_pop_pct,
}


def short_reason(state, inst, effect) -> str:
    """Ce que cet effet ne donnera pas, aujourd'hui ("" : il donne tout) ;
    un effet sans objet (void_reason) n'est pas borne : il ne fait rien."""
    kind, *args = effect
    tribe = state.tribes.get(inst.tribe_id)
    fn = SHORT.get(kind)
    if tribe is None or fn is None or void_reason(state, inst, effect):
        return ""
    return fn(state, inst, tribe, _band(state, inst), *args)


def apply(state, inst, effect) -> None:
    """Un effet (nom, arguments...) sur la portee de l'evenement : ceux du
    moteur (_TRIBE_EFFECTS, puis, s'il y a une bande, _BAND_EFFECTS) et ceux
    des systemes (systems.EVENT_VOCABULARY)."""
    kind, *args = effect
    tribe = state.tribes.get(inst.tribe_id)
    band = _band(state, inst)
    if tribe is None:
        return
    fn = _TRIBE_EFFECTS.get(kind)
    if fn is None:
        if band is None:
            return
        fn = _BAND_EFFECTS.get(kind) or vocabulary()[1].get(kind)
    if fn is not None:
        fn(state, inst, tribe, band, *args)


# LA MARCHE PROMISE (2026-12-08, cinquieme tour ; la meme famille que le
# soleil) : « la bande part (6 à 12 lieues) ». Le lieu tire n'etait pas
# toujours a 6 a 12 lieues (la distance des cases, pas celle de la fiche), ni
# toujours atteignable (une eau, une montagne : set_goto refusait, la bande
# restait, et la nouvelle disait « s'en va ») ; mesure sur la partie de l'an
# 6 : 41 promesses sur 350 non tenues. Le lieu tire (le meme tirage) n'est
# garde que s'il est a lo a hi lieues (points.lieux, la distance de la
# fiche) et qu'un chemin y mene ; sinon le suivant (FAR_TRIES), puis le plus
# nourricier qui tient la promesse, sans tirage (_far_sure, celui que la
# carte a verifie) ; sans aucun, l'effet est sans objet et le dit.
FAR_TRIES = 4
FAR_LIMITS = (600, 1200)
SPLIT_LIMITS = (800, 1500)


def _far_ranked(state, band, lo: int, hi: int, draw: bool) -> list:
    # Les lieux a lo..hi cases, du plus nourricier au moins (un tirage par
    # lieu si draw : celui d'avant, dans le meme ordre).
    return systems.drive(_far_ranked_steps(state, band, lo, hi, draw))


# Tant de lieux classes par morceau (_far_ranked_steps).
RANK_SLICE = 250


def _far_ranked_steps(state, band, lo: int, hi: int, draw: bool):
    """_far_ranked en morceaux (le disque : world.hexes_and_distances_steps,
    puis RANK_SLICE lieux par morceau) : la meme liste, les memes tirages."""
    world = state.world
    around, dists = yield from world.hexes_and_distances_steps(band.position, hi)
    tribe = state.tribes.get(band.tribe_id)
    water = bool(tribe and tribe.cabotage)
    out = []
    for i, (h, d) in enumerate(zip(around[::3], dists[::3])):
        if i and i % RANK_SLICE == 0:
            yield
        if d < lo or enter_cost_for(world, h, water) is None:
            continue
        v = food_production(world, h, world.hex_season(h))
        if draw:
            v += state.story_rng.random() * 0.3
        out.append((-v, len(out), h))
    out.sort(key=lambda x: x[:2])
    return [x[2] for x in out]


def _far_ok(state, band, h, lo: int, hi: int, limits) -> bool:
    """Ce lieu tient-il la promesse : a lo..hi lieues, un chemin y mene (celui
    que set_goto trouvera, aux memes plafonds) ?"""
    return bool(_far_path(state, band, h, lo, hi, limits))


def _far_path(state, band, h, lo: int, hi: int, limits) -> list:
    """Le chemin de la bande jusqu'a ce lieu, s'il est a lo..hi lieues ([] :
    trop pres, trop loin, ou aucun chemin aux plafonds de set_goto)."""
    world = state.world
    if not lo <= points.lieux(world, band, h) <= hi:
        return []
    water = _bands._water_ok(state, band.tribe_id)
    return astar(world, band.position, h, max_cost=limits[1], max_nodes=limits[0], water_ok=water, costs=_bands.costs_of(state, band.tribe_id)) or []


def _far_path_steps(state, band, h, lo: int, hi: int, limits):
    """_far_path en morceaux (astar_steps) : le meme chemin."""
    world = state.world
    if not lo <= points.lieux(world, band, h) <= hi:
        return []
    water = _bands._water_ok(state, band.tribe_id)
    path = yield from astar_steps(world, band.position, h, limits[1], limits[0], water, _bands.costs_of(state, band.tribe_id))
    return path or []


def _far_sure(state, band, lo: int, hi: int, limits=FAR_LIMITS):
    """Le lieu le plus nourricier qui tient la promesse, sans tirage (la carte
    le verifie : _void_far)."""
    for h in _far_ranked(state, band, lo, hi, False)[: 2 * FAR_TRIES]:
        if _far_ok(state, band, h, lo, hi, limits):
            return h
    return None


def _far_spot(state, band, lo: int, hi: int, limits=FAR_LIMITS):
    # Le tirage d'abord (le meme qu'avant), puis la reponse de la carte :
    # sans lieu sur (_far_sure : la carte a dit « aucun lieu praticable »),
    # la bande reste ; sinon le premier lieu tire qui tient la promesse, ou
    # le lieu sur.
    ranked = _far_ranked(state, band, lo, hi, True)
    sure = _far_sure(state, band, lo, hi, limits)
    if sure is None:
        return None
    for h in ranked[:FAR_TRIES]:
        if _far_ok(state, band, h, lo, hi, limits):
            return h
    return sure


def _far_words(state, band, h) -> str:
    """ « au nord-est, à 9 lieues » : ou part la bande."""
    world = state.world
    return f"{francais.au_cap(points.heading8(world, band, h))}, {francais.a_lieues(points.lieux(world, band, h))}".strip(" ,")


# --- la marche promise se cherche (2026-12-09, sixieme tour) ------------------------
# Le testeur, la partie de l'an 6 : « Le grand troupeau » disait « la bande
# part (10 à 16 lieues) », sans dire ou, en combien de semaines, ni ce qu'on y
# trouverait ; le clan a marche jusque sur les terres de son autre clan
# (Diar), et il y est devenu « vide en hiver ». Le lieu se tirait au hasard
# (le plus nourricier a l'oeil, plus un tirage), sans regarder les autres
# bandes du peuple ni ce que la bande y vivrait. COMME LE SOLEIL (warm_target)
# : pour vos bandes, le lieu SE CHERCHE quand on lit la carte, sans tirage :
# a lo..hi lieues, un chemin y mene (aux plafonds de set_goto), JAMAIS sur les
# lieux que cueille une autre bande de votre peuple (la ou elle est, la ou
# elle va : _mates_land) ; parmi les FAR_LOOK premiers, celui ou elle vivra le
# mieux (bands.forecast, la bande posee la-bas : ce qui manquera, la reserve
# au plus bas, puis la collecte). La pastille dit ou, en combien de semaines,
# et ce qu'on y trouve (far_said) ; la bande y va ; la nouvelle le dit et y
# mene. Un peuple de l'IA ne lit pas la carte : son lieu se tire comme avant
# (_far_spot).
FAR_LOOK = 4
# Deux bandes cueillent les memes lieux quand leurs cercles de cueillette
# (bands.FORAGE_RADIUS autour de leur point) se touchent : leurs centres a
# moins de deux rayons, plus un (le point d'une bande n'est pas au centre de
# sa case).
MATES_GAP = 2 * _bands.FORAGE_RADIUS + 1


def _mates_land(state, band, also=()) -> list:
    """Les centres des lieux que cueillent les AUTRES bandes du peuple de
    `band` (vivantes) : la ou elles sont, et le bout de leur marche (une bande
    en marche y cueillera) ; also : d'autres centres (la bande qui reste, quand
    un clan part)."""
    out = list(also)
    for b in state.bands.values():
        if b.tribe_id != band.tribe_id or b.id == band.id or b.population <= 0:
            continue
        out.append(b.position)
        if b.path:
            out.append(b.path[-1])
    return out


def _mates_said(state, band) -> str:
    """« , hors des terres de vos autres bandes » quand le peuple en a
    d'autres (sinon rien : il n'y a rien a eviter)."""
    return ", hors des terres de vos autres bandes" if _mates_land(state, band) else ""


def _on_mates(world, h, mates) -> bool:
    return any(world.distance(h, m) <= MATES_GAP for m in mates)


def _walker(band, who):
    """La bande qui marche : `who` (le nouveau clan d'un split, une copie) ou
    la bande elle-meme."""
    return who if who is not None else band


def far_target(state, band, lo: int, hi: int, limits=FAR_LIMITS, who=None, look: int = FAR_LOOK) -> dict | None:
    """OU MENE UNE MARCHE PROMISE (« la bande part », le clan qui part au
    loin) : {"hex", "walk" (semaines de marche), "lieues", "cap", "now" et
    "here_now" (ce qu'elle cueille par semaine, la-bas et ici), "short" et
    "here_short" (les vivres qui lui manqueront d'ici la fin de l'hiver), "low"
    (sa reserve au plus bas, la-bas), "max_cost", "max_nodes"} ; None : aucun
    lieu ne tient la promesse. who : celle qui part (le nouveau clan : une
    copie de `band`, sa moitie) ; elle part du point de `band`. Calcule a
    chaque appel (la simulation n'en garde rien). D'une traite :
    far_target_steps mene jusqu'au bout."""
    return systems.drive(far_target_steps(state, band, lo, hi, limits, who, look))


def far_target_steps(state, band, lo: int, hi: int, limits=FAR_LIMITS, who=None, look: int = FAR_LOOK):
    """far_target en morceaux (ses chemins : astar_steps) ; sa valeur est
    celle de far_target, la meme (2026-12-11 : la lecture d'une carte,
    d'avance, entre deux images : reading_steps)."""
    if band is None or band.population <= 0 or band.village:
        return None
    walker = _walker(band, who)
    world = state.world
    tid = band.tribe_id
    water = _bands._water_ok(state, tid)
    costs = _bands.costs_of(state, tid)
    start = (band.position, (band.fu, band.fv))
    mates = _mates_land(state, band, (band.position,) if who is not None else ())
    here = None
    best = None
    tried = 0
    ranked = yield from _far_ranked_steps(state, band, lo, hi, False)
    for h in ranked[: 6 * look]:
        if tried >= look:
            break
        if _on_mates(world, h, mates):
            continue
        path = yield from _far_path_steps(state, band, h, lo, hi, limits)
        if not path:
            continue
        tried += 1
        route = points.walk_along(world, band.position, path, MOVE_POINTS_PER_WEEK, water, costs, points.point_of(world, band), None, most=LEAN_WALK)
        if not route:
            continue
        yield
        there = _bands.forecast(state, _placed(walker, route[-1]))
        yield
        score = (round(there["short"] or 0), -round(there["low"] or 0), -round(float(there["now"] or 0.0)), len(route), h.q, h.r)
        if best is None or score < best[0]:
            best = (score, h, route, there)
    if best is None:
        return None
    _score, h, route, there = best
    here = _bands.forecast(state, _placed(walker, start))
    return {
        "hex": h, "walk": len(route), "lieues": points.lieux(world, band, h), "cap": points.heading8(world, band, h),
        "now": float(there["now"] or 0.0), "here_now": float(here["now"] or 0.0),
        "weeks": local_winter_weeks(world, h), "here_weeks": local_winter_weeks(world, band.position),
        "food": float(there["winter"] or 0.0), "here_food": float(here["winter"] or 0.0),
        "short": round(there["short"] or 0), "here_short": round(here["short"] or 0), "low": round(there["low"] or 0),
        "need": walker.population, "max_cost": limits[1], "max_nodes": limits[0],
    }


# Au plus tant de semaines de marche comptees (une marche promise de 30
# lieues en fait une dizaine).
LEAN_WALK = 52


def _child_of(band):
    """Le clan qui partirait d'une scission (split_band) : une copie de la
    bande, sa moitie et la part de ses vivres."""
    child = copy.copy(band)
    moved = band.population // 2
    child.stock = band.stock * moved / band.population if band.population else 0.0
    population.sized(child, moved)
    return child


def _far_of(state, band, lo: int, hi: int, limits=FAR_LIMITS, split: bool = False):
    """far_target, une fois par lecture de carte (_SCOPE) ; split : pour le
    clan qui partirait (_child_of)."""
    who = _child_of(band) if split else None
    if not _SCOPE:
        return far_target(state, band, lo, hi, limits, who)
    memo = _SCOPE[-1]
    key = ("far+", band.id, band.position, band.fu, band.fv, band.population, band.stock, lo, hi, limits, split)
    if key not in memo:
        memo[key] = far_target(state, band, lo, hi, limits, who)
    return memo[key]


def _winter_words(short: int, here_short: int) -> str:
    """Ce que l'hiver laissera manquer, la-bas et ici."""
    if short <= 0 and here_short <= 0:
        return "rien n'y manquera l'hiver, comme ici"
    if short <= 0:
        return f"rien n'y manquera l'hiver (ici, il manquerait {here_short} vivres)"
    if here_short <= 0:
        return f"il y manquerait {short} vivres l'hiver (ici, rien)"
    return f"il y manquerait {short} vivres l'hiver ({here_short} ici)"


def far_said(target: dict) -> str:
    """La bulle d'une marche promise (la pastille, elle, est en donnees :
    march_chips) : « part au sud-ouest, à 15 lieues (4 semaines de marche) :
    l'hiver y dure 10 semaines (12 ici) et y donne 24 vivres par semaine (6
    ici) ; elle y passe l'hiver, comme ici »."""
    return f"part {warm_words(target)} ; {_winter_words(target['short'], target['here_short'])}"


def far_words(target: dict) -> str:
    """La nouvelle : « au sud-ouest, à 15 lieues (4 semaines de marche) »."""
    cap = francais.au_cap(target["cap"])
    return f"{cap}, {francais.a_lieues(target['lieues'])} ({francais.nombre(target['walk'], 'semaine')} de marche)".strip(" ,")


# --- partir vers le soleil (2026-12-08, cinquieme tour) ------------------------------
# Le testeur, une partie de l'an 7 : « Partir vers le soleil (la bande part vers
# un hiver plus court) » ; la bande du chef marchait 5 semaines, et la-bas
# l'hiver durait 12 semaines comme au depart, et donnait 8 vivres par semaine
# au lieu de 9 : 18 morts. L'ancien but : 20 rangees vers l'equateur, sans
# regarder l'hiver de la-bas ; sur un monde de 768 rangees, l'hiver ne
# raccourcit que d'une semaine toutes les 25 a 50 rangees, par paliers (le
# palier etait a 24 rangees). LE BUT TIENT LA PROMESSE : a WARM_WALK semaines
# de marche au plus, un lieu ou l'hiver est PLUS COURT et NOURRIT MIEUX la
# bande (au moins WARM_BETTER fois, et un vivre de plus par semaine), lus dans
# la prevision des vivres (bands.forecast : ce que la fiche dira a
# l'arrivee), et ou le voyage ne fait pas manquer plus de vivres que de rester.
# Sinon rien : le choix est sans objet et le dit (VOID).
WARM_WALK = 8
# Les lieux examines de pres (un chemin et deux previsions chacun : 30 a 100
# ms) : les meilleurs a l'oeil (la nourriture d'hiver du lieu), a WARM_SPREAD
# lieux l'un de l'autre au moins ; un peuple de l'IA n'en essaie que
# WARM_LOOK_AI (la semaine du monde ne doit pas se figer).
WARM_LOOK = 5
WARM_LOOK_AI = 2
WARM_SPREAD = 4
WARM_BETTER = 1.1


def _placed(band, where, path=()):
    """Une copie de la bande posee en `where` (lieu, point), avec cette marche."""
    spot = copy.copy(band)
    spot.position = where[0]
    spot.fu, spot.fv = where[1]
    spot.path = list(path)
    spot.aim_u, spot.aim_v = -1, -1
    return spot


def warm_target(state, band, walk_max: int = WARM_WALK, tries: int = WARM_LOOK) -> dict | None:
    """OU MENE « PARTIR VERS LE SOLEIL » : {"hex", "walk" (semaines de
    marche), "weeks" et "food" (l'hiver la-bas : sa duree, ce qu'il donne a
    la bande par semaine), "here_weeks", "here_food", "need" (ses bouches),
    "cap" (le cap en huit directions, points.heading8)} ; None : aucun lieu ne
    tient la promesse. Calcule a chaque appel (la simulation n'en garde rien).
    D'une traite : warm_target_steps mene jusqu'au bout."""
    return systems.drive(warm_target_steps(state, band, walk_max, tries))


def warm_target_steps(state, band, walk_max: int = WARM_WALK, tries: int = WARM_LOOK):
    """warm_target en morceaux (ses chemins : astar_steps) ; la meme valeur."""
    if band is None or band.population <= 0 or band.village:
        return None
    world = state.world
    tid = band.tribe_id
    water = _bands._water_ok(state, tid)
    costs = _bands.costs_of(state, tid)
    know = _bands.bonus_of(state, tid)
    herd = _bands._herd_ok(state, tid)
    start = (band.position, (band.fu, band.fv))
    here = _bands.forecast(state, _placed(band, start))
    here_weeks = local_winter_weeks(world, band.position)
    here_food = float(here["winter"] or 0.0)
    if here_weeks <= 0:
        return None
    # Au plus loin, a vol d'oiseau : la marche la moins chere de ce peuple
    # (la plaine : 10 points par lieu, MOVE_POINTS_PER_WEEK par semaine) ; la
    # marche vraie (points.walk_along) juge ensuite.
    cheapest = max(1, min((c for c in costs.values() if c), default=10)) if costs else 10
    reach = max(2, walk_max * MOVE_POINTS_PER_WEEK // cheapest)
    around, dists = yield from world.hexes_and_distances_steps(band.position, reach)
    # Jamais sur les terres d'une autre de vos bandes (2026-12-09, sixieme
    # tour : « le grand troupeau » menait le clan chez Diar ; la meme regle
    # pour toutes les marches promises au joueur ; les peuples de l'IA
    # gardent leur marche, comme _far_spot).
    owner = state.tribes.get(tid)
    mates = _mates_land(state, band) if owner is not None and owner.is_player else []
    seen = []
    for i, (h, d) in enumerate(zip(around[::3], dists[::3])):
        if i and i % RANK_SLICE == 0:
            yield
        weeks = local_winter_weeks(world, h)
        if d < 2 or weeks >= here_weeks:
            continue
        if mates and _on_mates(world, h, mates):
            continue
        if enter_cost_for(world, h, water, costs) is None:
            continue
        food = food_production(world, h, Season.HIVER, herd=herd, bonus=know)
        if food > 0:
            # A l'oeil : les semaines d'hiver par vivre de la case (le plus
            # court et le plus nourricier d'abord), puis le plus pres.
            seen.append((weeks / food, d, h.q, h.r, h))
    # Les meilleurs a l'oeil d'abord, a WARM_SPREAD
    # lieux l'un de l'autre ; le premier qui tient la promesse est le but
    # (au plus WARM_LOOK essais : un chemin chacun, borne a la marche permise
    # plus un quart, la marche vraie redressant le chemin).
    seen.sort(key=lambda s: s[:4])
    budget = walk_max * MOVE_POINTS_PER_WEEK * 5 // 4
    tried: list = []
    for _v, _d, _q, _r, h in seen:
        if len(tried) >= tries:
            break
        if any(world.distance(h, p) < WARM_SPREAD for p in tried):
            continue
        tried.append(h)
        max_cost, max_nodes = search_limits(points.lieux(world, band, h))
        max_cost = min(max_cost, budget)
        path = yield from astar_steps(world, band.position, h, max_cost, max_nodes, water, costs)
        if not path:
            continue
        yield
        route = points.walk_along(world, band.position, path, MOVE_POINTS_PER_WEEK, water, costs, points.point_of(world, band), None, most=walk_max + 1)
        if not route or len(route) > walk_max:
            continue
        yield
        there = _bands.forecast(state, _placed(band, route[-1]))
        food = float(there["winter"] or 0.0)
        if there["winter_weeks"] >= here_weeks or food < max(here_food * WARM_BETTER, here_food + 1.0):
            continue
        # Le voyage compris (on cueille en marchant, l'hiver peut tomber en
        # route) : jamais plus de vivres manquants qu'en restant.
        yield
        go = _bands.forecast(state, _placed(band, start, path))
        if go["short"] > here["short"]:
            continue
        # CE QUE LA MARCHE COUTERA (2026-12-09, tour 6, le testeur : la marche
        # de 8 semaines s'est faite a 0 vivre en plein hiver, 4 morts que la
        # carte ne disait pas) : les morts que la prevision compte en chemin
        # (bands.forecast "dead_walk" : la meme que la fiche de la bande).
        return {
            "hex": h, "walk": len(route), "weeks": there["winter_weeks"], "food": food,
            "here_weeks": here_weeks, "here_food": here_food, "need": band.population,
            "cap": points.heading8(world, band, h), "max_cost": max_cost, "max_nodes": max_nodes,
            "dead_walk": go.get("dead_walk", 0), "dead": go.get("dead", 0),
        }
    return None


def warm_words(target: dict) -> str:
    """Ou va la bande, en mots : « au nord, à environ 6 semaines de marche :
    l'hiver y dure 10 semaines (12 ici) et y donne environ 14 vivres par
    semaine (9 ici) »."""
    cap = francais.au_cap(target["cap"])
    walk = francais.environ(target["walk"], "semaine")
    return (
        f"{cap}, à {walk} de marche : l'hiver y dure {francais.nombre(target['weeks'], 'semaine')} "
        f"({target['here_weeks']} ici) et y donne environ {target['food']:.0f} vivres par semaine "
        f"({target['here_food']:.0f} ici)"
    ).strip(" ,")


def _reveal(state, inst, radius: int) -> None:
    tribe = state.tribes.get(inst.tribe_id)
    vision = vision_of(state, inst.tribe_id) if tribe is not None and tribe.is_player else None
    if vision is None:
        return
    band = _band(state, inst)
    if band is None:
        return
    world = state.world
    # Un pays lointain : le peuple inconnu le plus proche, sinon au hasard.
    unknown = [
        b for b in state.bands.values()
        if b.tribe_id != tribe.id and b.population > 0 and b.position not in vision.explored
    ]
    unknown.sort(key=lambda b: (points.lieux(world, b, band), b.id))
    if unknown:
        center = unknown[0].position
    else:
        center = offset_to_axial(state.story_rng.randrange(world.width), world.height // 2)
    vision.explored |= set(world.hexes_in_radius(center, radius))
    inst.data["lieu"] = "vers le soleil levant" if center.q > band.position.q else "vers le couchant"


# --- options ---------------------------------------------------------------------


def _chance(state, inst, outcome: Outcome) -> float:
    c = outcome.chance
    for cond, delta in outcome.mods:
        if check(state, inst, cond):
            c += delta
    return max(0.0, c)


def _roll(state, inst, outcomes: tuple) -> Outcome:
    weights = [_chance(state, inst, o) for o in outcomes]
    total = sum(weights) or 1.0
    pick = state.story_rng.random() * total
    for o, w in zip(outcomes, weights):
        pick -= w
        if pick <= 0:
            return o
    return outcomes[-1]


# UNE LECTURE DE CARTE (options_for ; le choix, d'office ou de l'IA, qui la
# relit puis l'applique, sans que la partie change entre-temps) : les calculs
# lourds d'un effet (le lieu du soleil, warm_target) ne s'y font qu'une fois
# pour toutes ses pastilles. Rien n'est garde d'une lecture a l'autre : la
# simulation ne lit jamais ce que l'ecran a calcule.
_SCOPE: list = []


class _Reading:
    def __init__(self, memo: dict | None = None):
        # memo : une lecture deja commencee, par la simulation elle-meme, sur
        # la meme partie (choice_steps) ; sinon, une neuve.
        self.memo = {} if memo is None else memo

    def __enter__(self):
        self.own = not _SCOPE
        if self.own:
            _SCOPE.append(self.memo)

    def __exit__(self, *exc):
        if self.own:
            _SCOPE.pop()
        return False


def reading_steps(state, inst, memo: dict):
    """LA LECTURE D'UNE CARTE, D'AVANCE ET EN MORCEAUX (2026-12-11, tour 8 ;
    le testeur A : 100 a 500 ms d'image figee a l'ouverture d'une carte, sa
    premiere image lisant ses choix d'un bloc : les marches promises,
    far_target et warm_target, des chemins et des previsions). Les marches
    promises de ses choix (et de leurs issues) se cherchent en morceaux et se
    rangent dans memo, sous les cles de _far_of et _warm_of : une lecture
    faite ensuite avec ce memo (read_with) ne les refait pas. Rien de la
    partie ne change ; le memo n'est la que le temps d'un morceau
    (_SCOPE) : la simulation ne le lit jamais (Play._card_reading_frame le
    jette des que la partie bouge)."""
    ev = EVENTS.get(inst.event_id)
    band = _band(state, inst)
    tribe = state.tribes.get(inst.tribe_id)
    if ev is None or band is None or tribe is None or not tribe.is_player:
        return
    # Les effets des choix, comme options_for les lit (_void_option, les
    # pastilles) : jamais ceux des issues (appliques plus tard, la partie
    # ayant change : la lecture faite ici ne vaudrait plus).
    effects = [e for opt in ev.options for e in opt.effects]
    for effect in effects:
        yield from _march_steps(state, band, effect, memo)


def _march_steps(state, band, effect, memo: dict):
    """La marche promise d'un effet (goto_far, split au loin, goto_warm), en
    morceaux, rangee dans memo sous la cle de _far_of ou de _warm_of ; rien
    pour un autre effet."""
    kind, *args = effect
    if kind == "goto_far" and len(args) >= 2:
        lo, hi, limits, split = args[0], args[1], FAR_LIMITS, False
    elif kind == "split" and len(args) >= 2:
        lo, hi, limits, split = args[0], args[1], SPLIT_LIMITS, True
    elif kind == "goto_warm" and args:
        key = ("warm", band.id, args[0], band.position, band.fu, band.fv, band.population, band.stock)
        if key not in memo:
            memo[key] = yield from warm_target_steps(state, band, args[0], WARM_LOOK)
        return
    else:
        return
    key = ("far+", band.id, band.position, band.fu, band.fv, band.population, band.stock, lo, hi, limits, split)
    if key not in memo:
        memo[key] = yield from far_target_steps(state, band, lo, hi, limits, _child_of(band) if split else None)
    yield


# LE CHOIX D'UNE CARTE SE PREPARE EN MORCEAUX (2026-12-12, tour 8 quater ; le
# testeur A, partie_an6 : 193 ms d'image figee au clic sur « Les envoyer
# explorer au loin », 153 ms ici, dont 130 dans far_target : le lieu promis au
# clan qui part, des chemins et des previsions, cherche d'un bloc dans le
# clic). Les marches promises que choose chercherait d'un bloc, AVANT que rien
# ne change : celle du premier effet du choix (resolve commence par lui) et
# celles que light_options lit (le premier effet des choix sans issue ni
# suite, goto_far et goto_warm : _void_option) ; far_target_steps et
# warm_target_steps, les memes valeurs que far_target et warm_target. La
# partie ne bouge pas entre deux morceaux (sim.TickRunner.job ; commands.
# apply_steps) : choose(..., memo) donne la meme reponse qu'en un bloc. Le
# lieu d'un effet qui suit un autre (« +3 sem. de vivres », puis la marche)
# se cherche encore dans le choix : la bande a change.
MARCH_KINDS = ("goto_far", "goto_warm", "split")


def choice_heavy(state, uid: int, index: int) -> bool:
    """Le choix d'une carte du joueur cherche-t-il une marche promise d'un
    bloc (choice_steps) ? index -1 : la lecture des choix seule
    (light_options)."""
    inst = find(state, uid)
    ev = EVENTS.get(inst.event_id) if inst is not None else None
    tribe = state.tribes.get(inst.tribe_id) if inst is not None else None
    if ev is None or ev.special or tribe is None or not tribe.is_player or _band(state, inst) is None:
        return False
    return any(kind in MARCH_KINDS and (kind != "split" or len(args) >= 2) for kind, *args in _choice_marches(ev, index))


def _choice_marches(ev, index: int) -> list:
    """Les premiers effets que choose lirait avant tout changement : celui du
    choix, ceux des choix sans issue ni suite (light_options)."""
    out = []
    for i, opt in enumerate(ev.options):
        if not opt.effects:
            continue
        first = opt.effects[0]
        if i == index:
            out.append(first)
        elif not opt.outcomes and not opt.follow and first[0] in ("goto_far", "goto_warm"):
            out.append(first)
    return out


def choice_steps(state, uid: int, index: int, memo: dict):
    """Les marches promises d'un choix, en morceaux, dans memo (choice_heavy)."""
    inst = find(state, uid)
    ev = EVENTS.get(inst.event_id) if inst is not None else None
    if ev is None or not choice_heavy(state, uid, index):
        return
    band = _band(state, inst)
    for effect in _choice_marches(ev, index):
        yield from _march_steps(state, band, effect, memo)


def reading_heavy(state, inst) -> bool:
    """Sa lecture cherche-t-elle des marches promises (reading_steps : des
    chemins, 30 a 300 ms d'un bloc) ?"""
    ev = EVENTS.get(inst.event_id)
    tribe = state.tribes.get(inst.tribe_id)
    if ev is None or tribe is None or not tribe.is_player or _band(state, inst) is None:
        return False
    for opt in ev.options:
        for kind, *args in opt.effects:
            if kind in ("goto_far", "goto_warm") or (kind == "split" and len(args) >= 2):
                return True
    return False


def read_with(memo: dict, fn, *args):
    """fn(*args) dans une lecture de carte qui part de ce memo (reading_steps)."""
    own = not _SCOPE
    if own:
        _SCOPE.append(memo)
    try:
        return fn(*args)
    finally:
        if own:
            _SCOPE.pop()


def options_for(state, inst) -> list[dict]:
    """Options pour l'affichage : libelle, raison si bloquee, resume des
    effets, details (issues et chances)."""
    with _Reading():
        return _options_for(state, inst)


def _options_for(state, inst) -> list[dict]:
    ev = EVENTS.get(inst.event_id)
    if ev is None:
        return []
    if ev.special == "succession":
        return _succession_options(state, inst)
    out = []
    for opt in ev.options:
        blocked = ""
        for cond in opt.requires:
            if not check(state, inst, cond):
                blocked = _why_not(state, inst, cond)
                break
        chips_blocked = [(blocked, "perte")] if blocked else []
        if not blocked:
            blocked = _void_option(state, inst, opt)
            chips_blocked = _void_chips(state, inst, opt) if blocked else []
        out.append(
            {
                "label": _fmt(state, inst, opt.label),
                "blocked": blocked,
                # Le pourquoi en pastilles (la phrase entiere dans la bulle) :
                # « Partir vers le soleil » ne se lisait pas, coupe par « ... »
                # (2026-12-10, septieme tour, le testeur).
                "blocked_chips": chips_blocked,
                "summary": summarize(state, inst, opt),
                "chips": summary_chips(state, inst, opt),
                "details": details(state, inst, opt),
                "aim": march_aim(state, inst, opt),
            }
        )
    return out


def light_options(state, inst) -> list[dict]:
    """LES CHOIX SANS CE QUE L'ECRAN EN MONTRE (2026-12-11, tour 8 bis ; le
    testeur B : une image figee au clic sur un choix, 65 ms, 74 ici, dont 53
    dans le clic : choose relisait la carte entiere, les pastilles de tous
    ses choix et leurs marches promises, des chemins et des previsions, pour
    savoir seulement si le choix etait permis). [{"label", "blocked"}], dans
    l'ordre des choix : ce que lisent choose, la reponse de l'IA et le choix
    d'office. Les memes textes que options_for (les memes conditions, le
    meme « sans effet »)."""
    ev = EVENTS.get(inst.event_id)
    if ev is None:
        return []
    if ev.special == "succession":
        return _succession_options(state, inst)
    out = []
    for opt in ev.options:
        blocked = ""
        for cond in opt.requires:
            if not check(state, inst, cond):
                blocked = _why_not(state, inst, cond)
                break
        if not blocked:
            blocked = _void_option(state, inst, opt)
        out.append({"label": _fmt(state, inst, opt.label), "blocked": blocked})
    return out


def _why_not(state, inst, cond) -> str:
    """Pourquoi ce choix est ferme : la raison du systeme (EVENT_WHY), avec ses
    nombres, sinon _require_text."""
    fn = extras("EVENT_WHY").get(cond[0])
    tribe, band = state.tribes.get(inst.tribe_id), _band(state, inst)
    if fn is not None and tribe is not None and band is not None:
        return fn(state, inst, tribe, band, *cond[1:])
    return _require_text(cond)


def _require_text(cond) -> str:
    kind, *args = cond
    return {
        "prestige_ge": f"Il faut {args[0] if args else ''} de prestige",
        "not_chief_band": "Pas pour la bande du chef",
        "chief_band": "Seulement pour la bande du chef",
        "stock_ge": f"Il faut {francais.nombre(args[0], 'semaine') if args else 'des semaines'} de vivres",
        "grain_spare": "Le grenier n'a pas de grain de trop",
        "can_split": "Trop de bandes déjà",
        "knows": "Il faut un savoir",
        "can_sortie": "Il faut des hommes à lever",
    }.get(kind, "Impossible pour l'instant")


def _pop_text(a) -> str:
    """« 1 à 3 morts », « 2 morts », « +4 à 7 personnes », « +1 personne »
    (2026-12-11, huitieme tour, le testeur A : « +1 à 1 personne »)."""
    if a[0] < 0:
        lo, hi = -a[1], -a[0]
        return francais.nombre(hi, "mort") if lo == hi else f"{lo} à {francais.nombre(hi, 'mort')}"
    lo, hi = a[0], a[1]
    return "+" + francais.nombre(hi, "personne") if lo == hi else f"+{lo} à {francais.nombre(hi, 'personne')}"


EFFECT_TEXT = {
    "prestige": lambda a: f"{'+' if a[0] >= 0 else ''}{a[0]} prestige",
    # La virgule francaise (2026-12-02, le testeur : "-0.5 sem.") : francais.signe.
    "stock": lambda a: f"{francais.signe(a[0], 2)} sem. de vivres",
    "stock_all": lambda a: f"{francais.signe(a[0], 2)} sem. de vivres pour toute la tribu",
    "stock_near": lambda a: f"{francais.signe(a[0], 2)} sem. de vivres pour les clans présents",
    "pop": lambda a: _pop_text(a),
    "pop_pct": lambda a: f"{round(-a[0] * 100)} % de la bande meurt" if a[0] < 0 else f"+{round(a[0] * 100)} % de monde",
    "loyalty": lambda a: f"attachement {'+' if a[0] >= 0 else ''}{a[0]}",
    "loyalty_set": lambda a: f"attachement ramené à {a[0]}",
    "loyalty_all": lambda a: f"attachement de tous les clans {'+' if a[0] >= 0 else ''}{a[0]}",
    "loyalty_near": lambda a: f"attachement des clans présents {'+' if a[0] >= 0 else ''}{a[0]}",
    "rival_loyalty": lambda a: f"attachement de son clan {'+' if a[0] >= 0 else ''}{a[0]}",
    "renown": lambda a: f"renommée {'+' if a[0] >= 0 else ''}{a[0]}",
    "chief_renown": lambda a: f"renommée du chef {'+' if a[0] >= 0 else ''}{a[0]}",
    "relation": lambda a: f"relation {'+' if a[0] >= 0 else ''}{a[0]}",
    "stop": lambda a: "la bande s'arrête",
    "goto_far": lambda a: f"la bande part ({a[0]} à {a[1]} lieues)",
    "goto_warm": lambda a: "la bande part vers un hiver plus court",
    "split": lambda a: "une partie de la bande part fonder un clan",
    "camp_back": lambda a: "ceux du camp reviennent au village",
    "secede": lambda a: "le clan quitte la tribu",
    "heir": lambda a: "il devient l'héritier",
    "crown": lambda a: "il devient chef",
    # La ou est la bande de la carte (_chip_text la nomme : « ici » ne
    # disait pas ou, 2026-12-08).
    "camp": lambda a: "un campement là où est la bande",
    "steal_cache": lambda a: "les vivres de la cache",
    "tech_progress": lambda a: f"un de leurs savoirs avance de {round(a[0] * 100)} %",
    "tech_progress_id": lambda a: f"{_tech_name(a[0])} avance de {round(a[1] * 100)} %",
    "learn_boost": lambda a: f"le savoir en cours avance de {round(a[0] * 100)} %",
    "reveal": lambda a: "une contrée lointaine apparaît sur la carte",
    "pact": lambda a: {"treve": "trêve de 2 ans", "alliance": "alliance", "tribut_paye": "vous payez un tribut (2 ans)", "commerce": "accord commercial : échanges chaque mois", "protection": "vous devenez leurs tributaires (une part de vos réserves chaque mois ; vous les suivez à la guerre)", "confederation": "confédération : un seul pays au dehors (paix et guerre partagées), chacun maître chez soi", "soumission": "vous devenez leurs tributaires (et quittez votre suzerain) ; la guerre finit"}.get(a[0], a[0]),
    "conquest": lambda a: {"soumettre": "ils deviennent vos tributaires : une part de leurs réserves chaque mois, ils vous suivent à la guerre", "piller": "champs brûlés, grain pris, un bâtiment peut-être perdu"}.get(a[0], a[0]),
    "casus": lambda a: "ils pourront vous raider sans trahir",
    "stock_pct": lambda a: f"{round(a[0] * 100)} % du grenier" if a[0] < 0 else f"+{round(a[0] * 100)} % au grenier",
    "seed_pct": lambda a: f"{round(a[0] * 100)} % des semences",
    "eat_seed": lambda a: "on mange les semences : pas de champs au printemps",
    "lean": lambda a: "le grenier ne tiendra pas jusqu'à la récolte",
    "burn": lambda a: "la prochaine récolte sera maigre",
    "good": lambda a: f"+{a[1]} {_good_name(a[0])} à la réserve du peuple",
    "craft_bonus": lambda a: f"+{a[0]} de chaque bien que fait le village",
    "lose_goods": lambda a: f"-{francais.nombre(a[0], 'charge')} de votre réserve",
}

_VOCAB: list = []


def vocabulary() -> tuple[dict, dict, dict]:
    """(conditions, effets, textes) que les systemes ajoutent aux
    evenements : chaque module de systems.EVENT_VOCABULARY porte ses
    EVENT_CONDITIONS, EVENT_EFFECTS et EVENT_TEXTS. Une condition ou un
    effet : (state, inst, tribe, band, *args) ; un texte : (args) -> str."""
    if not _VOCAB:
        import importlib

        conds, effects, texts = {}, {}, {}
        for name in systems.EVENT_VOCABULARY:
            mod = importlib.import_module(f"src.kora.{name}")
            for target, attr in ((conds, "EVENT_CONDITIONS"), (effects, "EVENT_EFFECTS"), (texts, "EVENT_TEXTS")):
                for key, fn in getattr(mod, attr, {}).items():
                    assert key not in target, f"{key} : deux systemes le definissent"
                    target[key] = fn
        _VOCAB.append((conds, effects, texts))
    return _VOCAB[0]


_EXTRAS: dict = {}


def extras(attr: str) -> dict:
    """CE QU'UN SYSTEME DIT DE SA CARTE AVEC LES NOMBRES DU MOMENT (facultatif,
    a cote de son vocabulaire) : EVENT_CHIPS, les pastilles d'un effet
    ((state, inst, tribe, band, *args) -> [(texte, sens)]) ; EVENT_WHY, la
    raison d'une condition qui manque (-> str)."""
    if attr not in _EXTRAS:
        import importlib

        _EXTRAS[attr] = {}
        for name in systems.EVENT_VOCABULARY:
            _EXTRAS[attr].update(getattr(importlib.import_module(f"src.kora.{name}"), attr, {}))
    return _EXTRAS[attr]


def _system_chips(state, inst, effect):
    """Les pastilles qu'un systeme donne a son effet (EVENT_CHIPS) ; None : il
    n'en donne pas."""
    fn = _OWN_CHIPS.get(effect[0]) or extras("EVENT_CHIPS").get(effect[0])
    tribe, band = state.tribes.get(inst.tribe_id), _band(state, inst)
    if fn is None or tribe is None or band is None:
        return None
    return fn(state, inst, tribe, band, *effect[1:])


def effect_kinds() -> set:
    """Tous les effets connus : du moteur et des systemes."""
    return set(_TRIBE_EFFECTS) | set(_BAND_EFFECTS) | set(vocabulary()[1])


def condition_kinds() -> set:
    """Toutes les conditions connues : du moteur et des systemes."""
    return set(_TRIBE_CONDITIONS) | set(_BAND_CONDITIONS) | set(vocabulary()[0])


def _good_name(good: str) -> str:
    return goods.GOOD_NAMES.get(good, good).lower()


def _tech_name(tid: str) -> str:
    t = tech.TECHS.get(tid)
    return t.name if t else tid


def _trait_name(tid: str) -> str:
    t = chiefs.TRAITS.get(tid)
    return t.name if t else tid


def effect_text(effect) -> str:
    kind, *args = effect
    if kind in ("trait", "chief_trait"):
        who = "le chef de bande" if kind == "trait" else "le chef"
        return f"{who} devient {_trait_name(args[0])}"
    if kind == "flag":
        # Un drapeau que le jeu lit dit ce qu'il fait ; les autres (un
        # souvenir, une carte deja vue) ne se montrent pas.
        fn = FLAG_TEXT.get(args[0]) if args else None
        return fn(args[1:]) if fn else ""
    if kind == "unflag":
        return ""
    fn = EFFECT_TEXT.get(kind) or vocabulary()[2].get(kind)
    return fn(args) if fn else ""


def _guard_text(args) -> str:
    weeks = f" {args[0]} sem." if args and args[0] > 0 else ""
    return f"sur vos gardes{weeks} : moral +{_battle.GUARD_MORALE:.0f} si l'on vous attaque"


# Les drapeaux d'evenement que lit le jeu (le combat : battle, "sur_gardes" ;
# les savoirs : la condition "tame" des Chiens de chasse) : leur texte.
FLAG_TEXT = {
    "sur_gardes": _guard_text,
    "louveteaux": lambda a: "des louveteaux apprivoisés : la condition des Chiens de chasse est remplie",
}


def _effects_text(effects) -> str:
    parts = [effect_text(e) for e in effects]
    return ", ".join(p for p in parts if p)


# Le SENS d'un effet pour le joueur (2026-11-19, les pastilles des cartes) :
# "gain" (vert), "perte" (rouge), "neutre". Les effets a nombre suivent le
# signe de leur nombre ; les autres sont dits ici.
_SIGNED = {
    "prestige", "stock", "stock_all", "stock_near", "pop", "pop_pct", "loyalty", "loyalty_all",
    "loyalty_near", "rival_loyalty", "renown", "chief_renown", "relation", "stock_pct",
    "seed_pct", "tech_progress", "learn_boost", "good", "craft_bonus",
}
_GAINS = {
    "camp", "steal_cache", "reveal", "tech_progress_id", "conquest", "craft_bonus",
    # Une equipe de metier de plus (goods), un grand tournant ou une voie qui
    # arrive plus vite (turning), ceux du camp qui reviennent.
    "craft_team", "tournant", "voie", "camp_back",
}
# Payer le tribut de guerre (ravage : "Payer pour qu'ils partent"), une
# vengeance possible (ai_war : "provoke").
_LOSSES = {"secede", "eat_seed", "burn", "lose_goods", "casus", "war_tribute", "provoke"}
_PACT_LOSSES = {"tribut_paye", "protection", "soumission"}
_FLAG_GAINS = {"sur_gardes", "louveteaux"}


def effect_tone(effect) -> str:
    kind, *args = effect
    if kind == "flag":
        return "gain" if args and args[0] in _FLAG_GAINS else "neutre"
    if kind == "pact":
        return "perte" if args and args[0] in _PACT_LOSSES else "gain"
    if kind == "good":
        return "gain" if len(args) < 2 or args[1] >= 0 else "perte"
    if kind in _SIGNED and args and isinstance(args[0], (int, float)):
        if kind == "pop" and len(args) > 1:
            return "perte" if args[0] < 0 else "gain"
        return "gain" if args[0] > 0 else "perte" if args[0] < 0 else "neutre"
    if kind in _GAINS:
        return "gain"
    if kind in _LOSSES:
        return "perte"
    text = effect_text(effect).strip()
    if text.startswith("+"):
        return "gain"
    if text[:1] in ("-", "−") and text[1:2].isdigit():
        return "perte"
    return "neutre"


def _chip_text(state, inst, effect) -> str:
    """Le texte d'une pastille : celui de l'effet (_said), et ce qu'il ne
    donnera pas aujourd'hui (short_reason) ; sans objet, il le dit."""
    void = void_reason(state, inst, effect)
    if void and effect_text(effect):
        return f"sans effet : {void}"
    said = _said(state, inst, effect, chip=True)
    short = short_reason(state, inst, effect) if said else ""
    if not short:
        return said
    if effect[0] in FOOD_KINDS:
        # UN NOMBRE, CELUI QUI ARRIVE, en vivres (2026-12-10, tour 7, le
        # testeur : "+6 sem. de vivres (... : +3 vivres seulement)" : 6
        # semaines ou 3 vivres ?) ; le pourquoi en deux mots, la phrase dans
        # la bulle (details) ; une pastille, pas une phrase (l'arbre, tour 7).
        one = short.startswith("sa ")
        if short.endswith(NOTHING):
            return "rien (réserve pleine)" if one else "rien (réserves pleines)"
        return f"{said} (réserve presque pleine)" if one else f"{said} (réserves presque pleines)"
    # BORNE (short_reason) : ce que la carte promet, puis ce qu'il en vient
    # vraiment ; le pourquoi dans la bulle (details). Une pastille, pas une
    # phrase (2026-12-10, septieme tour, le testeur).
    real = short.split(" : ", 1)[1] if " : " in short else short
    real = real.removesuffix(" seulement")
    if real == NOTHING:
        # RIEN, ET POURQUOI, EN DEUX MOTS (2026-12-11, huitieme tour, le
        # testeur A : « attachement +2 → rien », on ne comprenait pas) :
        # « attachement : sans effet (bande du chef) » ; la phrase dans la
        # bulle (details).
        noun = re.sub(r"\s*[+−-]?\d+(?:,\d+)?\s*", " ", said).strip() or said
        return f"{noun} : sans effet ({_why_short(short.split(' : ', 1)[0])})"
    return _bounded_chip(said, short.split(" : ", 1)[0], real)


# Un nombre d'une pastille, son signe et son % compris (« +21 % », « 30 % »).
_CHIP_NUMBER = re.compile(r"[+−-]?\d+(?:[.,]\d+)?(?:\s?%)?")


def _bounded_chip(said: str, why: str, real: str) -> str:
    """CE QU'UN EFFET DONNERA VRAIMENT, DANS SES PROPRES MOTS (2026-12-12, tour
    8 quater, le testeur A : « Pêche au harpon avance de 30 % → +21 % » se
    lisait « 30 % devient 21 % » ; ailleurs « +2 → +4 en tout » voulait dire
    « par clan → en tout ») : le nombre promis est remplace par celui qui
    viendra, et le pourquoi en deux mots suit (« Pêche au harpon avance de
    21 % (presque appris) », « +2 prestige (déjà à 98) ») ; un compte d'un
    autre genre (« en tout ») se dit apres le nom (« attachement de tous les
    clans : +5 en tout (certains au plus haut) ») ; sans nombre : « ..., mais
    le clan restera près ». Jamais de fleche ; la promesse entiere est dans
    la bulle (details)."""
    m, r = _CHIP_NUMBER.search(said), _CHIP_NUMBER.match(real)
    if r is None:
        return f"{said}, mais {real}"
    reason = _why_short(why)
    tail = real[r.end():].strip()
    if m is not None and not tail:
        number = r.group(0) if said[m.start()] in "+−-" else r.group(0).lstrip("+")
        return f"{said[:m.start()]}{number}{said[m.end():]} ({reason})"
    noun = re.sub(r"^de ", "", _CHIP_NUMBER.sub("", said).replace("  ", " ").strip()) or said
    # « de chaque bien que fait le village » : ce sont des biens, comptes ensemble.
    noun = re.sub(r"^chaque (\w+) que fait (.+)$", r"\1s que fait \2", noun)
    return f"{noun} : {real} ({reason})"


def _why_short(why: str) -> str:
    """Le pourquoi d'un effet qui ne donnera rien (short_reason), en deux
    mots pour sa pastille."""
    if why.startswith("des clans"):
        return "certains au plus haut"
    if why.endswith("au plus haut"):
        return "au plus haut"
    if why.startswith("aucun clan"):
        return "aucun clan"
    if "bande du chef" in why:
        return "bande du chef"
    if why.endswith("presque appris"):
        return "presque appris"
    if why.endswith("presque pleine"):
        return "réserve presque pleine"
    at = re.search(r"est à (\d+)$", why)
    if at:
        return f"déjà à {at.group(1)}"
    return why


def _said(state, inst, effect, chip: bool = False) -> str:
    """Le texte d'un effet pour CETTE carte : le savoir en cours par son nom,
    la bande par son nom (un campement « là où est le clan de Maesen »),
    combien partent camper, combien reviennent, ou va la bande qui part vers
    le soleil (le cap, la marche, l'hiver de la-bas)."""
    kind = effect[0]
    own = _system_chips(state, inst, effect)
    if own is not None:
        return ", ".join(text for text, _tone in own)
    if kind == "goto_warm" and _band(state, inst) is not None:
        target = _warm_of(state, _band(state, inst), effect[1])
        if target is not None:
            # Le prix de la marche (bands.forecast "dead_walk") : une pastille a
            # part (summary_chips), ici dans la phrase du detail.
            cost = f", environ {francais.nombre(target['dead_walk'], 'perdu')} en route" if target.get("dead_walk") and not chip else ""
            # Un clan, une troupe : leur mot (bands.unit_word ; joue le
            # 2026-12-10, tour 7 : "la bande part" pour le clan d'Urraur).
            heart = "" if chip else heart_words(state, inst, target)
            return f"{_bands.unit_word(state, _band(state, inst))[0]} part {warm_words(target)}{cost}{heart}"
    tribe = state.tribes.get(inst.tribe_id)
    band = _band(state, inst)
    if kind == "goto_far" and band is not None and tribe is not None and tribe.is_player:
        target = _far_of(state, band, effect[1], effect[2])
        if target is not None:
            heart = "" if chip else heart_words(state, inst, target)
            return f"{_bands.unit_word(state, band)[0]} {far_said(target)}{heart}"
    if kind == "split" and len(effect) >= 3 and band is not None and tribe is not None and tribe.is_player:
        target = _far_of(state, band, effect[1], effect[2], SPLIT_LIMITS, split=True)
        if target is not None:
            return f"un clan de {francais.nombre(target['need'], 'personne')} {far_said(target)}"
    if kind in FOOD_KINDS:
        got = food_gain(state, inst, effect)
        if got is not None:
            whom = {"stock_all": " pour tout le peuple", "stock_near": " pour les clans présents"}.get(kind, "")
            return (f"+{got[0]:.0f}" if got[0] >= 0 else f"−{-got[0]:.0f}") + f" vivres{whom}"
    if kind == "camp" and _band(state, inst) is not None:
        return francais.relire(f"un campement là où est {names(state, inst)['band']}")
    if kind in ("tech_progress", "tech_progress_id") and systems.fn("arbre.allume")(state):
        if kind == "tech_progress":
            return "vos gens prennent un geste qu'ils font"
        geste = systems.fn("arbre_lu.exemple")(state, inst.tribe_id, effect[1])[0]
        return f"vos gens avancent vers {geste}" if geste else ""
    if kind == "learn_boost" and systems.fn("arbre.allume")(state):
        geste = systems.fn("arbre_lu.idee")(state, inst.tribe_id, inst.data.get("idee", ()))
        return f"vos gens apprennent {geste}" if geste else ""
    if kind == "learn_boost":
        tribe = state.tribes.get(inst.tribe_id)
        if tribe is not None and tribe.learning in tech.TECHS:
            return f"{tech.TECHS[tribe.learning].name} avance de {round(effect[1] * 100)} %"
    if kind == "camp_back":
        n = int(inst.data.get("campeurs", 0) or 0)
        if n > 0:
            return f"+{francais.nombre(n, 'personne')} de retour au village"
    said = effect_text(effect)
    band = _band(state, inst)
    if band is not None and "la bande" in said:
        # Un clan, une troupe : leur mot (2026-12-09, le testeur : "La bande
        # s'arrête" pour un clan ; bands.unit_word).
        word = _bands.unit_word(state, band)[0]
        said = said.replace("de la bande", francais.de_le(word)).replace("la bande", word)
    return said


def _said_all(state, inst, effects) -> str:
    return ", ".join(p for p in (_said(state, inst, e) for e in effects) if p)


class Chip(tuple):
    """UNE PASTILLE DE DONNEES (2026-12-09, sixieme tour, le joueur : « pas
    des paves d'information, des donnees, et dire si elles montent ou
    descendent ») : se deballe comme (texte, sens) ; dit aussi une icone de
    la charte (icon : "hiver", "vivres"...), le sens ou va le chiffre
    (arrow : "haut", "bas" ; None : celui du sens, gain en haut, perte en
    bas) et un cap (cap : 0 l'est, 2 le nord... 7 le sud-est : une fleche
    vers ou l'on va). theme.effect_row la dessine."""

    def __new__(cls, label: str, tone: str = "neutre", icon: str | None = None, arrow: str | None = None, cap: int | None = None):
        self = super().__new__(cls, (label, tone))
        self.icon, self.arrow, self.cap = icon, arrow, cap
        return self


def _versus(there: float, here: float) -> tuple[str, str | None]:
    """(sens, fleche) d'un chiffre de la-bas contre celui d'ici, quand plus
    est mieux : la fleche dit s'il monte ou descend, le sens s'il est
    meilleur ; les deux s'accordent (winter_chips : quand moins est mieux,
    les mots le disent, sans pointe)."""
    there, here = round(there), round(here)
    if there == here:
        return "neutre", None
    up = there > here
    return ("gain" if up else "perte"), ("haut" if up else "bas")


def march_chips(target: dict, kind: str) -> list:
    """LA MARCHE PROMISE EN DONNEES (le soleil, « la bande part », le clan qui
    part au loin) : le cap et les semaines de marche, puis ce qu'on trouve
    la-bas contre ici : la duree de l'hiver et sa collecte par semaine
    (winter_chips), vert si c'est mieux. La
    phrase entiere est dans la bulle (details). CE QUE LA MARCHE COUTE
    (2026-12-09, tour 6 : une bande partie sans vivres en plein hiver meurt en
    route) : les morts que la prevision compte en chemin (bands.forecast
    "dead_walk", la meme que la fiche et "-4" au bout du chemin), en rouge,
    juste apres la marche."""
    out = [Chip(f"marche {target['walk']} sem.", "neutre", cap=target["cap"])]
    if target.get("dead_walk"):
        out.append(Chip(f"−{francais.nombre(target['dead_walk'], 'perdu')} en route", "perte", "danger"))
    out.extend(winter_chips(target))
    return out


def village_away(state, band, where) -> int | None:
    """Les lieues de `where` (une case, une bande) au plus proche village du
    peuple de cette bande ; None : il n'en a pas."""
    near = [points.lieux(state.world, where, b) for b in state.bands.values() if b.village and b.tribe_id == band.tribe_id and b.population > 0]
    return min(near) if near else None


def heart_chips(state, inst, target: dict) -> list:
    """CE QU'UNE MARCHE COUTE A UN CLAN (2026-12-21, le troisieme testeur :
    « Fuir », la carte n'annoncait que -72 vivres ; le clan est alle a 9
    lieues du village, son attachement est tombe de 100 a 51) : « 9 lieues
    du village (ici 2) », et l'attachement ou il se tiendra la-bas, a la
    longue (heart_of) : « attachement vers 51 (ici 100) », rouge s'il baisse,
    « il préparera son départ » s'il passe sous chiefs.FAITHFUL."""
    band = _band(state, inst)
    if band is None:
        return []
    out = []
    far = village_away(state, band, target["hex"])
    if far is not None:
        here = village_away(state, band, band)
        tone = "perte" if far > here else "gain" if far < here else "neutre"
        out.append(Chip(f"{francais.lieues(far)} du village (ici {here})" if far else "au village", tone, "village"))
    heart = heart_of(state, inst, target)
    if heart is not None:
        there, here_l = round(heart[0]), round(heart[1])
        if there != here_l:
            tone, arrow = _versus(there, here_l)
            out.append(Chip(f"attachement vers {there} (ici {here_l})", tone, "chef", arrow))
        if heart[0] < chiefs.FAITHFUL <= heart[1]:
            out.append(Chip("il préparera son départ", "perte", "danger"))
    return out


def heart_words(state, inst, target: dict | None) -> str:
    """La meme chose en mots, pour la bulle et la nouvelle : « ; à 9 lieues
    du village, son attachement ira vers 51 (100 aujourd'hui) : il préparera
    son départ » ; "" : rien ne change."""
    band = _band(state, inst)
    heart = heart_of(state, inst, target)
    if band is None or heart is None:
        return ""
    there, here = round(heart[0]), round(heart[1])
    far = village_away(state, band, target["hex"])
    where = f"à {francais.lieues(far)} du village, " if far else ""
    if there == here:
        return f" ; {where}son attachement restera à {here}" if where else ""
    said = f" ; {where}son attachement ira vers {there} ({here} aujourd'hui)"
    if heart[0] < chiefs.FAITHFUL <= heart[1]:
        said += ", et il préparera son départ"
    return said


def winter_chips(target: dict) -> list:
    """L'HIVER DE LA-BAS CONTRE CELUI D'ICI, EN MOTS QUI DISENT DE QUOI ILS
    PARLENT (2026-12-11, tour 8 bis ; les testeurs : « ▼ 20/sem. (ici 24) »
    sur « Le grand troupeau », la fiche du clan disant « Collecte 54/21 » :
    rien ne disait que 24 etait la collecte d'HIVER ; « ▼ 10 sem. (ici 12) »
    en vert, un gain avec la pointe vers le bas a cote de « ▲ 22/sem. » ;
    « La grande louve », Partir : 4 semaines de marche pour « 12 sem. (ici
    12) » et « 10/sem. (ici 10) », rien de mieux, sans le dire).
    - « hiver plus court : 10 sem. au lieu de 12 », vert, SANS pointe : moins
      y est mieux, les mots disent ou va le nombre (le code de partout : une
      pointe vers le haut pour un gain, vers le bas pour une perte, n'a pas
      de contre-exemple) ;
    - « collecte d'hiver 20/sem. au lieu de 24 » : le mot de la fiche
      (« Collecte »), et l'hiver ; plus y est mieux, la pointe et la couleur
      s'accordent ;
    - rien de mieux ni de pire : « l'hiver comme ici : 12 sem., 10/sem. ».
    LE NOMBRE COMPARE DIT D'OU IL VIENT (2026-12-12, tour 8 quater, le testeur
    A : « collecte d'hiver 19/sem. au lieu de 4 », au lieu de quoi ?) :
    « collecte d'hiver 19/sem. (ici 4) », « hiver plus court : 10 sem. (ici
    12) », comme « comme ici » ; les mots (plus court, plus long) et la
    pointe disent toujours si c'est mieux. 40 signes au plus (une pastille
    qui tient : test_donnees_et_etiquettes)."""
    weeks, here_weeks = round(target["weeks"]), round(target["here_weeks"])
    food, here_food = round(target["food"]), round(target["here_food"])
    if weeks == here_weeks and food == here_food:
        return [Chip(f"l'hiver comme ici : {weeks} sem., {food}/sem.", "neutre", "hiver")]
    if weeks < here_weeks:
        out = [Chip(f"hiver plus court : {weeks} sem. (ici {here_weeks})", "gain", "hiver")]
    elif weeks > here_weeks:
        out = [Chip(f"hiver plus long : {weeks} sem. (ici {here_weeks})", "perte", "hiver")]
    else:
        out = [Chip(f"hiver de {weeks} sem., comme ici", "neutre", "hiver")]
    tone, arrow = _versus(food, here_food)
    if food == here_food:
        out.append(Chip(f"collecte d'hiver {food}/sem., comme ici", "neutre", "vivres"))
    else:
        out.append(Chip(f"collecte d'hiver {food}/sem. (ici {here_food})", tone, "vivres", arrow))
    return out


def _march_of(state, inst, effect):
    """(genre, lieu promis) d'un effet de marche de vos bandes, ou None."""
    kind = effect[0]
    band = _band(state, inst)
    tribe = state.tribes.get(inst.tribe_id)
    if band is None or tribe is None or not tribe.is_player:
        return None
    if kind == "goto_warm":
        target = _warm_of(state, band, effect[1])
    elif kind == "goto_far":
        target = _far_of(state, band, effect[1], effect[2])
    elif kind == "split" and len(effect) >= 3:
        target = _far_of(state, band, effect[1], effect[2], SPLIT_LIMITS, split=True)
    else:
        return None
    return (kind, target) if target is not None else None


def march_aim(state, inst, opt: Option):
    """Ou mene cette option (le lieu promis d'une marche de vos bandes, pour
    le marquer sur la carte au survol) : {"hex", "walk", "band"} ou None."""
    for e in list(opt.effects) + [e for o in opt.outcomes for e in o.effects]:
        got = _march_of(state, inst, e)
        if got is not None:
            return {"hex": got[1]["hex"], "walk": got[1]["walk"], "band": inst.band_id}
    return None


def summary_chips(state, inst, opt: Option) -> list[tuple[str, str]]:
    """Le resume d'une option en pastilles : (texte, sens). Une option a
    issues : "60 %" (le sens "chance") puis ses effets, issue par issue. Une
    marche promise : ses donnees (march_chips)."""
    def chips_of(effects):
        out = []
        for e in effects:
            march = _march_of(state, inst, e)
            if march is not None and not void_reason(state, inst, e):
                if march[0] == "split":
                    out.append(Chip(f"un clan de {march[1]['need']}", "neutre", "scinder"))
                # Le depart du clan juste apres la marche (joue, la carte du
                # troupeau : « il préparera son départ », la 7e pastille,
                # tombait derriere « … » ; l'hiver la-bas se lit ensuite).
                walk = march_chips(march[1], march[0])
                cut = 2 if march[1].get("dead_walk") else 1
                heart = heart_chips(state, inst, march[1]) if march[0] != "split" else []
                out.extend(walk[:cut] + heart + walk[cut:])
                continue
            own = _system_chips(state, inst, e)
            if own is not None:
                out.extend(own)
                continue
            text = _chip_text(state, inst, e)
            if text:
                none = void_reason(state, inst, e) or short_reason(state, inst, e).endswith(NOTHING)
                out.append((text, "neutre" if none else effect_tone(e)))
        return out

    if opt.outcomes:
        out = chips_of(opt.effects)
        weights = [_chance(state, inst, o) for o in opt.outcomes]
        total = sum(weights) or 1.0
        for o, w in zip(opt.outcomes, weights):
            out.append((f"{round(100 * w / total)} %", "chance"))
            out.extend(chips_of(o.effects) or [("rien de plus", "neutre")])
        return out
    out = chips_of(opt.effects)
    if opt.hope and opt.follow:
        out += [(f"{round(100 * opt.follow[0].prob)} %", "chance"), (opt.hope, "gain")]
    if not out:
        return [("Qui sait ce qui suivra...", "neutre")] if opt.follow else [("Rien de plus", "neutre")]
    return out


def summarize(state, inst, opt: Option) -> str:
    if opt.outcomes:
        chunks = []
        weights = [_chance(state, inst, o) for o in opt.outcomes]
        total = sum(weights) or 1.0
        for o, w in zip(opt.outcomes, weights):
            what = _effects_text(o.effects) or "rien de plus"
            chunks.append(f"{round(100 * w / total)} % : {what}")
        head = _effects_text(opt.effects)
        return (head + " ; " if head else "") + " / ".join(chunks)
    text = _effects_text(opt.effects)
    if opt.follow and not text:
        return "Qui sait ce qui suivra..."
    return text or "Rien de plus"


def details(state, inst, opt: Option) -> list[str]:
    out = []
    if opt.outcomes:
        weights = [_chance(state, inst, o) for o in opt.outcomes]
        total = sum(weights) or 1.0
        for o, w in zip(opt.outcomes, weights):
            out.append(f"{round(100 * w / total)} % : {_said_all(state, inst, o.effects) or 'rien de plus'}")
            for cond, delta in o.mods:
                if check(state, inst, cond):
                    out.append(f"    {_mod_text(cond)} : {'+' if delta >= 0 else ''}{round(delta * 100)} %")
    elif opt.effects:
        out.append(_said_all(state, inst, opt.effects))
    for e in list(opt.effects) + [e for o in opt.outcomes for e in o.effects]:
        void = void_reason(state, inst, e)
        if void and effect_text(e):
            out.append(f"Sans effet aujourd'hui ({void}) : {effect_text(e)}.")
        short = short_reason(state, inst, e)
        if short and e[0] in FOOD_KINDS:
            # La pastille dit deja le nombre (food_gain) : la bulle dit
            # pourquoi, sans le redire (2026-12-10, tour 7).
            full = short.endswith(NOTHING)
            many = not short.startswith("sa ")
            if full:
                out.append("Les réserves sont pleines : rien n'y entrera." if many else "Sa réserve est pleine : rien n'y entrera.")
            else:
                out.append("Des réserves presque pleines : elles n'en prendront pas plus." if many else "Sa réserve est presque pleine : elle n'en prendra pas plus.")
        elif short:
            out.append(f"Moins que promis aujourd'hui : {_said(state, inst, e)} ({short}).")
    if opt.follow or any(o.follow for o in opt.outcomes):
        out.append("Cela pourrait avoir des suites.")
    return out


def _mod_text(cond) -> str:
    kind, *args = cond
    if kind == "knows":
        return f"Vous connaissez {_tech_name(args[0])}"
    if kind in ("leader_trait", "chief_trait"):
        who = "Chef de bande" if kind == "leader_trait" else "Chef"
        return f"{who} {_trait_name(args[0]).lower()}"
    if kind == "near_chief":
        return "Le chef est tout près"
    if kind == "chief_stronger":
        return "La bande du chef est plus nombreuse"
    return kind


def _succession_options(state, inst) -> list[dict]:
    out = []
    for bid in inst.data.get("candidates", []):
        band = state.bands.get(bid)
        if band is None or band.leader is None or band.tribe_id != inst.tribe_id:
            continue
        traits = ", ".join(chiefs.TRAITS[t].name for t in band.leader.traits if t in chiefs.TRAITS) or "sans trait"
        out.append(
            {
                "label": f"{band.leader.name} ({chiefs.age(state, band.leader)} ans, {traits})",
                "blocked": "",
                "summary": f"Mène un clan de {band.population} personnes · renommée {band.leader.renown}",
                "details": [line for t in band.leader.traits if t in chiefs.TRAITS for line in chiefs.trait_lines(chiefs.TRAITS[t])],
                "band": bid,
            }
        )
    return out


# --- tirer, choisir -----------------------------------------------------------------


def _new_instance(state, ev: Event, tribe_id: int, band_id: int = 0, scope: dict | None = None) -> Instance:
    scope = scope or {}
    book = _book(state)
    inst = Instance(
        uid=book.next_uid,
        event_id=ev.id,
        tribe_id=tribe_id,
        band_id=int(band_id or 0),
        other=int(scope.get("other", 0) or 0),
        site_id=int(scope.get("site_id", 0) or 0),
        rival=int(scope.get("rival", 0) or 0),
        data=dict(scope.get("data", {})),
    )
    book.next_uid += 1
    return inst


def _eligible(state, ev: Event, inst: Instance) -> bool:
    book = _book(state)
    tribe = state.tribes.get(inst.tribe_id)
    if tribe is None:
        return False
    if ev.player_only and not tribe.is_player:
        return False
    key = f"{inst.tribe_id}:{ev.id}"
    last = book.fired.get(key)
    if ev.once and last is not None:
        return False
    if ev.cooldown and last is not None and state.tick_count - last < ev.cooldown:
        return False
    return conds_ok(state, inst, ev.conds)


# LE TEMPS DE LA LIRE (2026-12-20 : le temps ne s'arrete plus seul pour une
# carte, "la pause par event c'est juste frustrant"). A la vitesse 5, dix
# semaines passent par seconde : une carte de 16 semaines etait decidee
# d'office en 1,6 s, un village conquis (4 semaines) en 0,4 s, et le joueur ne
# choisissait plus rien. Une carte du joueur l'attend un an (5 s a la vitesse
# 5, 13 s a la vitesse 2) ; une carte pressee (moins de CARD_PRESSED semaines
# dans events_data), une demi-annee. Les autres peuples choisissent aussitot.
# UNE CARTE GRAVE NE SE FERME PAS ENTRE DEUX REGARDS (2026-12-21, le deuxieme
# testeur : une fievre ouverte et fermee, 8 morts ; « Manger les semences ? »
# 1,5 s a la vitesse 3). Le compte est en secondes, a la vitesse la plus
# rapide ; la simulation ne lit pas l'horloge : ce sont des semaines, les memes
# sur toutes les machines. Pressee ET un danger (Event.mood), CARD_GRAVE_WEEKS :
# 3,9 s a la vitesse 5, 6,5 s a la 3, 10 s a la 2 ; et aucune question a
# plusieurs choix sous CARD_PRESSED_WEEKS (2,6 s a la vitesse 5), meme au bout
# de sa saison. Attendre ne coute rien : rien n'arrive avant le choix.
CARD_WEEKS = 52
CARD_PRESSED = 16
CARD_PRESSED_WEEKS = 26
CARD_GRAVE_WEEKS = 39


def card_weeks(ev, week: int = 0) -> int:
    """Combien de semaines une carte attend le joueur avant le choix
    d'office (CARD_WEEKS, CARD_PRESSED_WEEKS), dit des son arrivee : le delai
    ecrit est le vrai. Deux cartes n'attendent pas un an (2026-12-20, le
    testeur 2 de la 0.37 : « Manger les semences ? » des mois apres la
    recolte ; vingt personnes dehors tant qu'un choix unique n'etait pas
    clique) : un seul choix, son delai a elle ; une question de saison (sa
    condition "season"), jusqu'a la fin de cette saison (week : la semaine de
    l'annee, 0 a 51), jamais moins que CARD_PRESSED_WEEKS."""
    if len(ev.options) == 1:
        return ev.deadline
    most = CARD_WEEKS
    if ev.deadline < CARD_PRESSED:
        most = CARD_GRAVE_WEEKS if ev.mood == "danger" else CARD_PRESSED_WEEKS
    # Une question pressee (une fievre d'ete) dure ce qu'elle dure : sa saison
    # est celle ou elle arrive, pas celle ou elle se repond.
    seasons = () if ev.deadline < CARD_PRESSED else next((tuple(c[1:]) for c in ev.conds if c[0] == "season"), ())
    if seasons:
        left, at = 0, week % 52
        while left < most and season_of_week((at + left) % 52) in seasons:
            left += 1
        most = max(CARD_PRESSED_WEEKS, min(most, left))
    return max(ev.deadline, most)


def _waits(state, ev, inst) -> int:
    """Combien de semaines cette carte-ci attend : card_weeks ; et « Manger les
    semences ? » jusqu'aux semailles de ce village, ou elles ne sont plus la
    (villages.famine_near la pose assez tot)."""
    weeks = card_weeks(ev, state.clock.week - 1)
    if ev.id == "semences":
        site = state.sites.get(inst.site_id) or places.site_of(state, state.bands.get(inst.band_id))
        if site is not None:
            return max(1, villages.sow_in(state, site.hex) - 1)
    return weeks


def season_of_week(week: int) -> str:
    return ("printemps", "ete", "automne", "hiver")[week // 13 % 4]


def fire(state, inst: Instance) -> bool:
    """L'evenement arrive. Joueur : carte a decider (True). IA : choix
    immediat (False)."""
    ev = EVENTS.get(inst.event_id)
    tribe = state.tribes.get(inst.tribe_id)
    if ev is None or tribe is None:
        return False
    book = _book(state)
    book.fired[f"{inst.tribe_id}:{ev.id}"] = state.tick_count
    if tribe.is_player:
        mine = [p for p in book.pending if p.tribe_id == tribe.id]
        if len(mine) >= MAX_PENDING:
            # Trop de cartes : on decide d'office la plus ancienne.
            decide_default(state, mine[0].uid)
        inst.deadline = state.tick_count + _waits(state, ev, inst)
        if any(e[0] == "learn_boost" for o in ev.options for e in o.effects) and systems.fn("arbre.allume")(state):
            inst.data["idee"] = list(systems.fn("arbre.idee")(state, tribe))  # la sienne, tant que la carte attend
        book.pending.append(inst)
        # La nouvelle mene ou se passe la carte (place_of, 2026-12-08) : un
        # clic sur elle, au journal, pose la camera sur la bande.
        _log(state, tribe.id, LogKind.DECOUVERTE, f"À décider : {ev.title}.", place_of(state, inst)[1])
        return True
    with _Reading():
        return _ai_answers(state, ev, inst)


def _ai_answers(state, ev, inst) -> bool:
    """Un peuple de l'IA repond tout de suite (une lecture : light_options,
    puis resolve)."""
    opts = light_options(state, inst)
    choices = [i for i, o in enumerate(opts) if not o["blocked"]]
    if not choices:
        return False
    if ev.special:
        index = choices[0]
    else:
        weights = [ev.options[i].ai for i in choices]
        total = sum(weights) or 1.0
        pick = state.story_rng.random() * total
        index = choices[-1]
        for i, w in zip(choices, weights):
            pick -= w
            if pick <= 0:
                index = i
                break
    resolve(state, inst, index)
    return False


def resolve(state, inst: Instance, index: int) -> str:
    """Applique l'option choisie ; rend le texte du resultat."""
    ev = EVENTS.get(inst.event_id)
    tribe = state.tribes.get(inst.tribe_id)
    if ev is None or tribe is None:
        return ""
    if ev.special == "succession":
        opts = _succession_options(state, inst)
        if not opts:
            return ""
        index = max(0, min(index, len(opts) - 1))
        bid = opts[index]["band"]
        apply(state, inst, ("crown", bid))
        band = state.bands.get(bid)
        text = f"{band.leader.name} mène désormais la tribu." if band is not None and band.leader else ""
        if tribe.is_player and text:
            _log(state, tribe.id, LogKind.POLITIQUE, text)
        # Un ambitieux ecarte peut contester.
        for other in inst.data.get("candidates", []):
            ob = state.bands.get(other)
            if ob is None or other == bid or ob.leader is None:
                continue
            if "ambitieux" in ob.leader.traits and state.story_rng.random() < 0.6:
                _schedule(state, Follow("succession_contestee", 1.0, (3, 10)), inst, band_id=other, rival=other)
                break
        return text
    options = ev.options
    if not options:
        return ""
    index = max(0, min(index, len(options) - 1))
    opt = options[index]
    # Ce que les effets font vraiment aux comptes du peuple (le joueur : sa
    # ligne du journal le dit, _tally_words).
    got: dict = {}
    for effect in opt.effects:
        _apply_counted(state, inst, effect, tribe, got)
    follow = list(opt.follow)
    text = opt.text
    if opt.outcomes:
        outcome = _roll(state, inst, opt.outcomes)
        for effect in outcome.effects:
            _apply_counted(state, inst, effect, tribe, got)
        follow.extend(outcome.follow)
        text = outcome.text or text
    # Une bande envoyee quelque part (le soleil : _eff_goto_warm) : la
    # nouvelle mene au lieu ou elle va, celui dont elle parle (pas aux suites).
    aim = str(inst.data.pop("vers", ""))
    where_words = str(inst.data.pop("ou", ""))
    for f in follow:
        if state.story_rng.random() < f.prob:
            _schedule(state, f, inst)
    shown = _fmt(state, inst, text) if text else ""
    if shown and where_words and where_words not in shown:
        # Ou part la bande (goto_far, split) : la nouvelle le dit.
        shown = f"{shown.rstrip('.')}, {where_words}."
    if not shown and got.get("morts"):
        # Un choix sans texte ne tait pas ses morts.
        shown = f"{ev.title}."
    told = _tally_words(got, shown) if tribe.is_player and shown else ""
    if told:
        shown = f"{shown[:-1]} : {told}." if shown.endswith(".") else f"{shown} ({told})"
    if tribe.is_player and shown:
        where = None
        band = state.bands.get(inst.band_id)
        if band is not None:
            where = band.position
        if aim.count(",") == 1:
            q, r = aim.split(",")
            where = Hex(int(q), int(r))
        _log(state, tribe.id, LogKind.DECOUVERTE, shown, where)
    other = state.tribes.get(inst.other)
    if ev.trigger in OFFERS and other is not None and other.is_player and other.id != tribe.id:
        # La proposition venait d'un autre joueur : il apprend la reponse.
        _log(state, other.id, LogKind.POLITIQUE, f"Les {tribe.name} ont répondu à votre proposition : {options[index].label.lower()}.")
    return shown


# Les propositions d'un peuple a un autre (diplo) : si elles viennent d'un
# joueur, il apprend la reponse.
OFFERS = ("offre_treve", "offre_paix_blanche", "offre_alliance", "offre_commerce", "exige_tribut", "offre_protection", "offre_confederation")


def _log(state, tid: int, kind, text: str, where=None) -> None:
    note(state, kind, text, where, to=tid)


# CE QUI EST ARRIVE SE DIT EN NOMBRES (2026-12-12, tour 8 quater ; le testeur
# B : « Le feu a tout pris, et des gens avec. », ni combien de gens (1) ni
# combien de vivres (237) ; de meme « La meute s'enfuit avec une part des
# vivres », « La fievre a emporte beaucoup de monde », « Une nuit, le coffre
# est vide »). La ligne d'une carte decidee (resolve, celle du journal et de
# la nouvelle) dit apres son texte ce que ses effets ont VRAIMENT fait aux
# comptes du peuple : les vivres, les morts (ou les gens en plus), le
# prestige, les sicles, les biens. Chaque compte n'est mesure qu'autour des
# effets qui le touchent (un clan qui part emporte ses vivres et ses gens : ce
# ne sont ni des vivres perdus ni des morts) ; un nombre deja dans le texte
# (le butin) ne se redit pas. Le joueur seulement ; rien ne change au monde.
# LES MORTS ET LES PARTIS SE COMPTENT AUTOUR DE CHAQUE EFFET (2026-12-21, le
# deuxieme testeur : « La fièvre recule : −400 vivres » taisait 8 morts, un
# effet d'un systeme que _TALLIED ne connaissait pas) : le compte de l'annee
# (population.year_row), celui que dit la bulle des gens ; un camp au loin n'est
# ni mort ni parti.
_TALLIED = {
    "stock": "vivres", "stock_all": "vivres", "stock_near": "vivres", "stock_pct": "vivres", "steal_cache": "vivres",
    "prestige": "prestige",
    "money": "sicles", "money_pct": "sicles",
    "good": "biens", "lose_goods": "biens", "craft_bonus": "biens",
}


def _tally(state, tribe, what: str) -> float:
    """Un compte du peuple (_TALLIED)."""
    if what == "vivres":
        return sum(b.stock for b in state.bands.values() if b.tribe_id == tribe.id)
    if what == "prestige":
        return float(tribe.prestige)
    if what == "sicles":
        return float(getattr(tribe, "money", 0.0))
    return float(sum(tribe.goods.values()))


def _apply_counted(state, inst, effect, tribe, got: dict) -> None:
    """apply, et ce que l'effet a change aux comptes du peuple (got, le joueur)."""
    if not tribe.is_player:
        apply(state, inst, effect)
        return
    what = _TALLIED.get(effect[0])
    before = _tally(state, tribe, what) if what is not None else 0.0
    gens = population.year_row(state, tribe.id)
    gain = food_gain(state, inst, effect) if effect[0] in FOOD_KINDS and len(effect) > 1 and effect[1] > 0 else None
    if gain is not None and gain[0] < FOOD_ENOUGH * gain[1]:
        # La reserve n'a pas tout pris : la nouvelle le dit (le troisieme
        # testeur : « +72 vivres » annonce, « +14 » recu, sans un mot).
        got["plein"] = True
    apply(state, inst, effect)
    if what is not None:
        got[what] = got.get(what, 0.0) + _tally(state, tribe, what) - before
    now = population.year_row(state, tribe.id)
    for key, count in (("morts", population.DEAD), ("arrives", population.CAME), ("partis", population.LEFT)):
        got[key] = got.get(key, 0) + now[count] - gens[count]


def _tally_words(got: dict, text: str) -> str:
    """« 1 mort, −237 vivres » : ce qu'une carte a fait (got), dans l'ordre
    morts, partis, arrives, vivres, prestige, sicles, biens (les morts d'abord :
    la fin d'une ligne se coupe) ; ce qui n'a pas bouge, ou dont le nombre est
    deja dans le texte, ne se dit pas. Un mort se dit toujours."""
    said = set(re.findall(r"\d+", text))
    out = []
    for what in ("morts", "partis", "arrives", "vivres", "prestige", "sicles", "biens"):
        d = got.get(what, 0.0)
        n = round(abs(d)) if what != "biens" else round(abs(d), 1)
        if n == 0 or (what not in ("biens", "morts") and str(n) in said):
            continue
        sign = "+" if d > 0 else "−"
        if what == "vivres":
            out.append(f"{sign}{n} vivres" + (" (la réserve est pleine)" if d > 0 and got.get("plein") else ""))
        elif what == "morts":
            out.append(francais.nombre(n, "mort"))
        elif what == "partis":
            out.append(f"{francais.nombre(n, 'personne')} parti{'es' if n > 1 else 'e'}")
        elif what == "arrives":
            out.append(f"+{francais.nombre(n, 'personne')}")
        elif what == "prestige":
            out.append(f"{sign}{n} prestige")
        elif what == "sicles":
            out.append(f"{sign}{francais.nombre(n, 'sicle')}")
        else:
            out.append(f"{sign}{francais.nombre(n, 'charge')} de biens")
    return ", ".join(out)


def _schedule(state, f: Follow, inst: Instance, band_id: int | None = None, rival: int | None = None) -> None:
    lo, hi = f.delay
    when = state.tick_count + state.story_rng.randint(min(lo, hi), max(lo, hi))
    scope = {
        "tribe_id": inst.tribe_id,
        "band_id": inst.band_id if band_id is None else band_id,
        "other": inst.other,
        "site_id": inst.site_id,
        "rival": inst.rival if rival is None else rival,
        "retarget": f.retarget,
        "data": {k: v for k, v in inst.data.items() if isinstance(v, (int, str, float))},
    }
    _book(state).scheduled.append([when, f.event, scope])


def choose(state, uid: int, index: int, memo: dict | None = None) -> str:
    """Le joueur choisit une option d'une carte en attente ; memo : ses
    marches promises deja cherchees sur cette partie (choice_steps)."""
    book = _book(state)
    inst = find(state, uid)
    if inst is None:
        return ""
    with _Reading(memo):
        opts = light_options(state, inst)
        if 0 <= index < len(opts) and opts[index]["blocked"]:
            return opts[index]["blocked"]
        book.pending = [p for p in book.pending if p.uid != uid]
        return resolve(state, inst, index)


# LE CHOIX D'OFFICE (2026-12-21, le deuxieme testeur : la carte disait « le
# choix 1 sera fait d'office », les vivres ont manque, et le jeu a fait le choix
# 2, 30 % de risque de 16 morts, quand le 3 en coutait 4) : jamais le suivant
# de la liste. C'EST LE PLUS PRUDENT DES CHOIX OUVERTS, DANS LA SITUATION
# (2026-12-21, le troisieme testeur : d'office « Veiller et nourrir », 300
# vivres et 6 morts pendant une disette, quand le choix 3 coutait 4 morts et
# aucun vivre ; « Les accueillir », 73 vivres quand il en restait 73 ;
# « Grande chasse », deux fois, et deux fois un mort ; « Qu'ils partent en
# freres », 31 personnes perdues) : le moins de gens perdus au pire (morts et
# partis, option_risk), puis en moyenne, puis le moins de morts ; a egalite,
# le choix prevu (Option.ai) ; puis le moins cher (toll).


def _lost(a, i: int = 0) -> float:
    return max(0.0, -float(a[i]))


# Ce que coute un effet, en semaines de vivres de la bande, a peu pres (les
# pertes seulement : un choix d'office ne cherche pas le gain).
COSTS = {
    "stock": lambda state, band, a: _lost(a),
    "stock_all": lambda state, band, a: 2.0 * _lost(a),
    "stock_near": lambda state, band, a: 1.5 * _lost(a),
    "stock_pct": lambda state, band, a: _lost(a) * band.stock / max(1, band.population),
    "seed_pct": lambda state, band, a: 10.0 * _lost(a),
    "eat_seed": lambda state, band, a: 20.0,
    "burn": lambda state, band, a: 10.0,
    "prestige": lambda state, band, a: _lost(a) / 5.0,
    "chief_renown": lambda state, band, a: _lost(a) / 10.0,
    "renown": lambda state, band, a: _lost(a) / 10.0,
    "loyalty": lambda state, band, a: _lost(a) / 10.0,
    "loyalty_near": lambda state, band, a: _lost(a) / 10.0,
    "loyalty_all": lambda state, band, a: _lost(a) / 5.0,
    "rival_loyalty": lambda state, band, a: _lost(a) / 10.0,
    "relation": lambda state, band, a: _lost(a) / 20.0,
    "lose_goods": lambda state, band, a: float(a[0]) / 2.0,
    "good": lambda state, band, a: _lost(a, 1) / 2.0 if len(a) > 1 else 0.0,
    "craft_bonus": lambda state, band, a: _lost(a) / 2.0,
    "casus": lambda state, band, a: 5.0,
    "pact": lambda state, band, a: {"tribut_paye": 10.0, "protection": 5.0, "soumission": 20.0}.get(a[0] if a else "", 0.0),
    # Changer de terre : une marche, et l'inconnu.
    "goto_far": lambda state, band, a: 1.0,
    "goto_warm": lambda state, band, a: 1.0,
    # Un clan entier de moins (ses gens : toll).
    "secede": lambda state, band, a: 5.0,
}


def toll(state, inst, effect) -> tuple[float, float, float]:
    """(morts au pire, partis, cout) d'un effet : le moteur (ici, COSTS), ou le
    systeme qui le porte (EVENT_TOLLS, a cote de ses EVENT_EFFECTS)."""
    kind, *args = effect
    band, tribe = _band(state, inst), state.tribes.get(inst.tribe_id)
    if band is None or tribe is None:
        return 0.0, 0.0, 0.0
    fn = extras("EVENT_TOLLS").get(kind)
    if fn is not None:
        dead, gone, cost = fn(state, inst, tribe, band, *args)
        return float(dead), float(gone), float(cost)
    dead = gone = 0.0
    if kind == "pop":
        dead = min(float(band.population), _lost([min(args)]))
    elif kind == "pop_pct":
        dead = float(min(round(band.population * _lost(args)), band.population - 1))
    elif kind == "secede":
        gone = float(band.population)
    cost = COSTS.get(kind)
    return dead, gone, cost(state, band, args) if cost is not None else 0.0


def option_toll(state, inst, opt: Option) -> tuple[float, float, float, float]:
    """(morts au pire, morts en moyenne, partis en moyenne, cout moyen) d'un
    choix : ses effets surs, puis ses issues, chacune a sa chance."""
    sure = [toll(state, inst, e) for e in opt.effects]
    base = [sum(t[i] for t in sure) for i in range(3)]
    if not opt.outcomes:
        return base[0], base[0], base[1], base[2]
    odds = [_chance(state, inst, o) for o in opt.outcomes]
    total = sum(odds) or 1.0
    each = [[sum(t[i] for t in (toll(state, inst, e) for e in o.effects)) for i in range(3)] for o in opt.outcomes]
    worst = max((t[0] for t, w in zip(each, odds) if w > 0), default=0.0)
    mean = [sum(t[i] * w for t, w in zip(each, odds)) / total for i in range(3)]
    return base[0] + worst, base[0] + mean[0], base[1] + mean[1], base[2] + mean[2]


def food_room(state, inst, more: int = 0) -> dict | None:
    """CE QUE LA BANDE DE LA CARTE PEUT DEPENSER SANS MANQUER : {"spare" : les
    vivres au-dessus de TIGHT_WEEKS semaines au plus bas d'ici la recolte (un
    village : villages.food_low) ou la fin de sa saison maigre (une bande :
    bands.forecast) ; negatif : il en manque deja ; "more" : more} ; None : pas
    de bande. more : AVEC TANT DE GENS DE PLUS, qui mangent ET qui cueillent
    (2026-12-22, joue : on les comptait comme des bouches seules jusqu'au creux ;
    un clan de 30 avec 406 vivres et le double de sa collecte « perdrait 12
    personnes » a en accueillir 7, et le jeu renvoyait toute famille d'office ;
    la vraie prevision : 8 semaines de marge)."""
    band = _band(state, inst)
    if band is None or band.population <= 0 or band.kind == "armee":
        return None
    if more > 0:
        band = population.sized(copy.copy(band), band.population + more)
    tight = _bands.TIGHT_WEEKS
    if band.village:
        site = places.site_of(state, band)
        if site is None:
            return None
        _at, low = villages.food_low(state, site, band)
        return {"spare": (low - tight) * band.population, "more": more}
    prov = _bands.forecast(state, band)
    need = max(1.0, prov["need"])
    return {"spare": (_bands.margin_weeks(prov) - tight) * need, "more": more}


def _spent(band, effect) -> float:
    """Les vivres que cet effet prend a la reserve de la bande (0 : aucun)."""
    kind, *a = effect
    if kind in ("stock", "stock_all", "stock_near") and a and a[0] < 0:
        return min(band.stock, -a[0] * band.population)
    if kind == "stock_pct" and a and a[0] < 0:
        return band.stock * min(1.0, -a[0])
    return 0.0


def _mouths(effect) -> int:
    """Ceux qui arrivent (et mangent) avec cet effet."""
    kind, *a = effect
    return max(a) if kind == "pop" and a and a[0] > 0 else 0


def hunger_dead(room: dict | None, spent: float, before: dict | None = None) -> float:
    """LES MORTS QUE DES VIVRES DEPENSES FERAIENT : ce qui passe sous ce qu'il
    faut (room["spare"]) compte comme la faim le compte (population.
    FAMINE_RATE par vivre qui manque, un mort au moins) ; before : la marge
    sans ceux qui arrivent (room : avec eux) : ce qu'ils font manquer de plus
    compte aussi."""
    if room is None:
        return 0.0
    over = spent - max(0.0, room["spare"])
    if before is not None and room["spare"] < 0.0:
        over += max(0.0, min(0.0, before["spare"]) - room["spare"])
    if over < 1.0:
        return 0.0
    return max(1.0, population.FAMINE_RATE * over)


def march_risk(state, inst, opt: Option) -> dict:
    """CE QUE COUTENT LES MARCHES PROMISES D'UN CHOIX (ses effets surs ; les
    issues n'en ont pas) : {"walk" : les morts en route (bands.forecast,
    « -4 morts en route ») et ceux de la faim la-bas, s'il y manque plus de
    vivres qu'ici (far_target "short" ; le troisieme testeur : « Fuir », puis
    -14 en hiver), "drift" : les gens d'un clan qu'elle eloigne au
    point qu'il preparera son depart (son attachement a la longue la-bas sous
    chiefs.FAITHFUL, ici non : heart_of), "cost" : l'attachement qu'il perd,
    au cout}. Lit le lieu promis (_far_of, _warm_of : la lecture de la carte
    le garde)."""
    out = {"walk": 0.0, "drift": 0.0, "cost": 0.0}
    band = _band(state, inst)
    for effect in opt.effects:
        if effect[0] not in ("goto_far", "goto_warm"):
            continue
        march = _march_of(state, inst, effect)
        if march is None:
            continue
        out["walk"] += float(march[1].get("dead_walk") or 0)
        worse = float(march[1].get("short") or 0) - float(march[1].get("here_short") or 0)
        if worse >= 1.0:
            out["walk"] += max(1.0, population.FAMINE_RATE * worse)
        heart = heart_of(state, inst, march[1])
        if heart is None:
            continue
        there, here = heart
        if there < chiefs.FAITHFUL <= here:
            out["drift"] = float(band.population)
        out["cost"] += max(0.0, here - there) / 10.0
    return out


def heart_of(state, inst, target: dict | None) -> tuple[float, float] | None:
    """(l'attachement la-bas, ici) d'un clan que cette marche emmene, a la
    longue (chiefs.steady_at) ; None : pas un clan (la bande du chef, un
    village, une troupe)."""
    band = _band(state, inst)
    if band is None or target is None or not chiefs.gains_autonomy(state, band):
        return None
    return chiefs.steady_at(state, band, target["hex"]), chiefs.steady(state, band)


def office_marches(state, inst) -> list[dict] | None:
    """Les march_risk de tous les choix d'une carte (dans sa lecture : les
    lieux promis y sont deja) ; l'ecran les garde avec elle."""
    ev = EVENTS.get(inst.event_id)
    if ev is None or ev.special:
        return None
    return [march_risk(state, inst, opt) for opt in ev.options]


def option_risk(state, inst, opt: Option, room: dict | None = None, march: dict | None = None) -> dict:
    """CE QU'UN CHOIX RISQUE DANS LA SITUATION : {"lost" : les gens perdus au
    pire (morts et partis), "mean" : en moyenne, "dead" : les morts au pire,
    "hunger" : ceux de la faim au pire, "drift" : un clan eloigne qui
    preparera son depart, "cost"}. Chaque chemin (les effets surs, puis
    chaque issue) : ses morts et ses partis (toll), la faim que ses vivres
    depenses feraient (hunger_dead, room : food_room), et ses marches
    (march_risk)."""
    band = _band(state, inst)
    if march is None:
        march = march_risk(state, inst, opt)
    sure = [toll(state, inst, e) for e in opt.effects]
    spent = sum(_spent(band, e) for e in opt.effects) if band is not None else 0.0
    mouths = sum(_mouths(e) for e in opt.effects)
    paths = []
    if opt.outcomes:
        odds = [_chance(state, inst, o) for o in opt.outcomes]
        total = sum(odds) or 1.0
        paths = [(o.effects, w / total) for o, w in zip(opt.outcomes, odds) if w > 0]
    paths = paths or [((), 1.0)]
    base = [sum(t[i] for t in sure) for i in range(3)]
    worst = {"lost": 0.0, "dead": 0.0, "hunger": 0.0}
    mean = cost = 0.0
    for extra, w in paths:
        tolls = [toll(state, inst, e) for e in extra]
        dead = base[0] + sum(t[0] for t in tolls) + march["walk"]
        gone = base[1] + sum(t[1] for t in tolls) + march["drift"]
        more = sum(_spent(band, e) for e in extra) if band is not None else 0.0
        guests = mouths + sum(_mouths(e) for e in extra)
        if room is not None and guests:
            hunger = hunger_dead(food_room(state, inst, guests), spent + more, room)
        else:
            hunger = hunger_dead(room, spent + more)
        dead += hunger
        worst["lost"] = max(worst["lost"], dead + gone)
        worst["dead"] = max(worst["dead"], dead)
        worst["hunger"] = max(worst["hunger"], hunger)
        mean += w * (dead + gone)
        cost += w * (base[2] + sum(t[2] for t in tolls))
    return {**worst, "mean": mean, "drift": march["drift"], "cost": cost + march["cost"]}


def default_index(state, inst, opts: list | None = None, marches: list | None = None) -> int:
    """Le choix fait d'office s'il se faisait maintenant ; opts : les options
    deja lues (options_for ou light_options) ; marches : leurs march_risk deja
    lus (office_marches)."""
    ev = EVENTS.get(inst.event_id)
    if opts is None:
        opts = light_options(state, inst)
    choices = [i for i, o in enumerate(opts) if not o["blocked"]]
    if not choices:
        return 0
    if ev is None or ev.special:
        return choices[0]
    wanted = planned_index(ev)
    if len(choices) == 1:
        return choices[0]
    room = food_room(state, inst)
    risks = {i: option_risk(state, inst, ev.options[i], room, marches[i] if marches else None) for i in choices}

    def key(i):
        r = risks[i]
        return (round(r["lost"], 2), round(r["mean"], 2), round(r["dead"], 2), i != wanted, round(r["cost"], 2), -ev.options[i].ai, i)

    return min(choices, key=key)


def office_why(state, inst, chosen: int, wanted: int) -> str:
    """Pourquoi le choix fait d'office n'est pas le choix prevu, quand celui-ci
    se prenait : ce qu'il risquait de plus (« jusqu'à 6 morts », « les vivres
    manqueraient », « le clan s'éloignerait du village »)."""
    ev = EVENTS.get(inst.event_id)
    if ev is None:
        return ""
    room = food_room(state, inst)
    a = option_risk(state, inst, ev.options[wanted], room)
    b = option_risk(state, inst, ev.options[chosen], room)
    if a["hunger"] > b["hunger"]:
        return "les vivres manqueraient"
    if a["drift"] > b["drift"]:
        return "le clan s'éloignerait de vos villages et préparerait son départ"
    if a["dead"] > b["dead"]:
        return f"jusqu'à {francais.nombre(max(1, round(a['dead'])), 'mort')}"
    if a["lost"] > b["lost"]:
        return f"{francais.nombre(max(1, round(a['lost'])), 'personne')} perdues" if round(a["lost"]) >= 2 else "une personne perdue"
    return "plus dangereux"


def planned_index(ev) -> int:
    """Le choix d'office prevu par la carte (Option.ai), ferme ou non."""
    return max(range(len(ev.options)), key=lambda i: (ev.options[i].ai, -i))


def locks(state, inst) -> tuple:
    """Quels choix se prennent maintenant, a leurs conditions seules (sans
    chercher les marches : quelques nombres). L'ecran qui garde une lecture la
    refait quand cela change : le choix d'office annonce est celui du moment."""
    ev = EVENTS.get(inst.event_id)
    return tuple(all(check(state, inst, c) for c in opt.requires) for opt in ev.options) if ev is not None else ()


def decide_default(state, uid: int, memo: dict | None = None) -> None:
    """Le choix fait d'office (l'echeance, trop de cartes) ; memo : ses
    marches promises deja cherchees sur cette partie (default_steps)."""
    with _Reading(memo):
        _decide_default(state, uid)


def default_steps(state, uid: int, memo: dict):
    """LE CHOIX D'OFFICE SE PREPARE EN MORCEAUX (2026-12-12, tour 8 quater ; le
    testeur B, sa partie, l'an 4 : 86 ms d'image figee a un Espace, la
    semaine qui repartait decidant d'office une carte dont un choix promettait
    une marche, « L'hiver rude » : warm_target d'un bloc au milieu de la
    semaine, 30 a 80 ms ici). Ce que decide_default chercherait d'un bloc,
    avant que rien ne change : la marche du premier effet de CHAQUE choix (le
    choix retenu n'est connu qu'en lisant la carte, et la relire tirerait
    peut-etre au sort : les conditions « chance ») ; rangees dans memo, les
    memes valeurs (far_target_steps, warm_target_steps)."""
    inst = find(state, uid)
    ev = EVENTS.get(inst.event_id) if inst is not None else None
    if ev is None or ev.special:
        return
    for index in range(len(ev.options)):
        if choice_heavy(state, uid, index):
            yield from choice_steps(state, uid, index, memo)
    # La prudence lit les marches promises de tous les choix (march_risk).
    yield from reading_steps(state, inst, memo)


def _decide_default(state, uid: int) -> None:
    inst = find(state, uid)
    if inst is None:
        return
    ev = EVENTS.get(inst.event_id)
    opts = light_options(state, inst)
    index = default_index(state, inst, opts)
    if opts and all(o["blocked"] for o in opts):
        # Plus rien a choisir (ce sur quoi elle portait a disparu) : la carte
        # s'en va, et le journal le dit (jamais une carte qui ne part plus).
        book = _book(state)
        book.pending = [p for p in book.pending if p.uid != uid]
        if ev is not None:
            _log(state, inst.tribe_id, LogKind.DECOUVERTE, f"{ev.title} : plus rien à décider ({opts[0]['blocked'].rstrip('.')}).")
        return
    label = opts[index]["label"] if index < len(opts) else "?"
    if ev is not None:
        said = f"Décidé d'office ({ev.title}) : {label}."
        wanted = planned_index(ev) if ev.options and not ev.special else index
        if wanted != index and wanted < len(opts):
            # Pourquoi pas le choix prevu : ferme, ou plus risque (le plus
            # prudent l'emporte).
            why = opts[wanted]["blocked"].rstrip(".")
            if why:
                said += f" Impossible : « {opts[wanted]['label']} » ({why[:1].lower()}{why[1:]})."
            else:
                said += f" Plus prudent que « {opts[wanted]['label']} » ({office_why(state, inst, index, wanted)})."
        _log(state, inst.tribe_id, LogKind.DECOUVERTE, said)
    choose(state, uid, index)


def find(state, uid) -> Instance | None:
    if not isinstance(state.events, Book):
        return None
    return next((p for p in state.events.pending if p.uid == uid), None)


def pending(state, tid: int | None = None) -> list:
    """Les cartes qui attendent la decision du joueur `tid` (par defaut le
    joueur solo ; l'interface passe state.viewer)."""
    if not isinstance(state.events, Book):
        return []
    if tid is None:
        tid = PLAYER_TRIBE_ID
    return [p for p in state.events.pending if p.tribe_id == tid]


def text_for(state, inst) -> str:
    ev = EVENTS.get(inst.event_id)
    return _fmt(state, inst, ev.text) if ev is not None else ""


def who_line(state, inst) -> str:
    """QUELLE BANDE (2026-12-08, cinquieme tour, le testeur : « Un hiver
    terrible s'annonce » ne disait pas quelle bande partirait ou
    s'arreterait ; il y en avait deux, et seul « Voir » le montrait) : une
    carte qui touche une de vos bandes la nomme, par son chef, quand vous en
    avez plusieurs et que son recit ne le dit pas. EN DONNEES (2026-12-09,
    sixieme tour, le joueur : pas de paves) : « Bande du chef Ilta · 47 »,
    une ligne que la dalle pose a cote du jeton de la bande ("" sinon ; les
    autres bandes portent deja le nom de leur chef : « Clan de Diar · 27 »)."""
    band = _band(state, inst)
    if band is None or band.tribe_id != inst.tribe_id or band.population <= 0:
        return ""
    if sum(1 for b in state.bands.values() if b.tribe_id == inst.tribe_id and b.population > 0) <= 1:
        return ""
    who = names(state, inst)["band"]
    leader = band.leader.name if band.leader is not None and not band.village else ""
    told = text_for(state, inst)
    if who.lower() in told.lower() and (not leader or leader in told):
        return ""
    if leader and leader not in who:
        who = f"{who} {leader}"
    who = francais.relire(who)
    return f"{who[:1].upper()}{who[1:]} · {band.population}"


# --- declencheurs -----------------------------------------------------------------


def hook(state, name: str, **scope) -> bool:
    """La simulation signale un moment ; rend True si un evenement du joueur
    attend sa decision (la simulation n'applique pas son choix par defaut)."""
    if not getattr(state, "story", False):
        return False
    tid = scope.get("tribe_id")
    if tid not in state.tribes:
        return False
    book = _book(state)
    band_id = scope.get("band_id", 0)
    if any(p.event_id == name and p.band_id == band_id and p.tribe_id == tid for p in book.pending):
        return True  # deja une carte ouverte pour ce moment
    fired = False
    for ev in sorted(EVENTS.values(), key=lambda e: e.id):
        if ev.trigger != name:
            continue
        if name == "succession":
            scope = dict(scope)
            ranked = chiefs.candidates(state, tid)
            scope["data"] = {
                "dead": scope.get("dead", "Le chef"),
                "cause": scope.get("cause", ""),
                "candidates": [b.id for b in ranked[:3]],
            }
        inst = _new_instance(state, ev, tid, scope.get("band_id", 0), scope)
        if not _eligible(state, ev, inst):
            continue
        fired = fire(state, inst)
        break
    return fired


def waits_for(state, event_id: str, band_id: int = 0, tribe_id: int = 0) -> bool:
    """Une carte de ce genre attend une reponse (pour cette bande, ou pour ce
    peuple)."""
    if not isinstance(state.events, Book):
        return False
    return any(
        p.event_id == event_id and (not band_id or p.band_id == band_id) and (not tribe_id or p.tribe_id == tribe_id)
        for p in state.events.pending
    )


def _rival_id(state, tid: int) -> int:
    band = _rival_band(state, tid)
    return band.id if band is not None else 0


def _band_scopes(state, tid: int) -> list:
    # Les histoires de clan (familles, camps, chasse) ne visent pas les troupes.
    bands = [b for b in state.bands.values() if b.tribe_id == tid and b.population > 0 and b.kind != "armee"]
    bands.sort(key=lambda b: b.id)
    state.story_rng.shuffle(bands)
    return bands


def monthly(state) -> None:
    """Tirage au hasard : au plus un evenement par peuple et par mois, avec
    un delai minimum entre deux."""
    systems.drive(monthly_steps(state))


# Les histoires regardees par morceau (monthly_steps), et les bandes d'un
# peuple pour une histoire (l'an 48 : 6 histoires d'un coup, 134 ms).
PULSES_PER_PIECE = 6
BANDS_PER_PIECE = 4


def monthly_steps(state):
    """monthly en morceaux (sim._week_steps) : un peuple a la fois, et ses
    histoires par paquets de PULSES_PER_PIECE."""
    if not getattr(state, "story", False):
        return
    book = _book(state)
    # Poids 0 : devenu une decision (decisions.py : on choisit son moment).
    pulses = [e for e in sorted(EVENTS.values(), key=lambda e: e.id) if e.trigger == "pulse" and e.weight > 0]
    for tid in sorted(state.tribes):
        tribe = state.tribes[tid]
        if not _alive(state, tid):
            continue
        gap = PLAYER_GAP if tribe.is_player else AI_GAP
        if state.tick_count - book.last.get(tid, -1000) < gap:
            continue
        if not tribe.is_player and (state.tick_count // 4 + tid) % 2:
            continue  # l'IA tire un mois sur deux : moins de calcul
        yield
        found = []
        bands = _band_scopes(state, tid)
        # Le rival du chef : le meme pour toutes les histoires du peuple ce
        # mois-ci (rien ne change pendant le tirage) ; une fois, pas une fois
        # par histoire et par bande (il parcourt toutes les bandes du monde).
        rival = _rival_id(state, tid)
        # Les troupes en marche : seulement pour les histoires qui les visent.
        marching = sorted(
            (b for b in state.bands.values() if b.tribe_id == tid and b.population > 0 and b.kind == "armee" and b.path),
            key=lambda b: b.id,
        )
        for n, ev in enumerate(pulses):
            if n and n % PULSES_PER_PIECE == 0:
                # Quelques histoires a la fois (2026-12-02, sa partie : un
                # peuple, toutes ses histoires, jusqu'a 70 ms d'une traite).
                yield
            if ev.scope == "tribe":
                inst = _new_instance(state, ev, tid, bands[0].id if bands else 0, {"rival": rival})
                if _eligible(state, ev, inst):
                    found.append((ev, inst))
                continue
            pool = marching if ("army_moving",) in ev.conds else bands
            for k, band in enumerate(pool):
                if k and k % BANDS_PER_PIECE == 0:
                    yield
                inst = _new_instance(state, ev, tid, band.id, {"rival": rival})
                if _eligible(state, ev, inst):
                    found.append((ev, inst))
                    break
        if not found:
            continue
        total = sum(ev.weight for ev, _i in found)
        if state.story_rng.random() >= min(PULSE_CAP, total):
            continue
        pick = state.story_rng.random() * total
        chosen = found[-1]
        for item in found:
            pick -= item[0].weight
            if pick <= 0:
                chosen = item
                break
        book.last[tid] = state.tick_count
        fire(state, chosen[1])


def weekly(state) -> None:
    """Suites programmees qui arrivent, echeances des cartes du joueur (la
    premiere, preparee en morceaux par due_steps), drapeaux qui expirent."""
    for tribe in state.tribes.values():
        if tribe.flags:
            gone = [k for k, until in tribe.flags.items() if 0 <= until <= state.tick_count]
            for k in gone:
                del tribe.flags[k]
    if not isinstance(state.events, Book):
        return
    book = state.events
    due = [s for s in book.scheduled if s[0] <= state.tick_count]
    if due:
        book.scheduled = [s for s in book.scheduled if s[0] > state.tick_count]
        for _when, event_id, scope in due:
            ev = EVENTS.get(event_id)
            if ev is None:
                continue
            tid = scope.get("tribe_id")
            band_id = scope.get("band_id", 0)
            if scope.get("retarget") == "other_band":
                band_id = _other_band(state, tid, band_id)
                if not band_id:
                    continue
            inst = _new_instance(state, ev, tid, band_id, scope)
            if _eligible(state, ev, inst):
                fire(state, inst)
    _withdraw_over(state, book)
    for inst in list(book.pending):
        if inst.deadline <= state.tick_count:
            # La premiere echeance, preparee juste avant (due_steps).
            ready = _DUE.get("state") is state and _DUE.get("key") == (state.tick_count, inst.uid)
            memo = _DUE.get("memo") if ready else None
            _DUE.clear()
            decide_default(state, inst.uid, memo)
        elif inst.band_id and inst.band_id not in state.bands and EVENTS.get(inst.event_id, None) and EVENTS[inst.event_id].scope == "band":
            # La bande n'existe plus : l'evenement n'a plus d'objet.
            book.pending = [p for p in book.pending if p.uid != inst.uid]


# UNE CARTE S'EN VA QUAND SA RAISON EST FINIE (2026-12-20). Une carte attend
# un an : ce qu'elle raconte peut finir avant elle (le testeur 2 de la 0.37 :
# une offre d'alliance d'avant la guerre, acceptee d'office, annulait sa
# guerre sans le dire ; le testeur 3 : « Ils ravagent nos champs » quatorze
# semaines apres le ravage, « Manger les semences ? » le grenier plein, en
# rouge, donc pressees). Chaque semaine, over_reason dit si elle a encore un
# sens ; sinon elle quitte la colonne, et une nouvelle dit pourquoi.
FRIENDLY_OFFERS = ("offre_alliance", "offre_protection", "offre_confederation", "mariage_propose")
# Semaines sans mort de faim : elle est passee (« Manger les semences ? »,
# si le grenier tient aussi : villages.food_low).
FED_WEEKS = 4


def over_reason(state, inst) -> str:
    """Pourquoi la carte n'a plus d'objet ("" : elle attend toujours)."""
    ev, me, other = EVENTS.get(inst.event_id), inst.tribe_id, inst.other
    if ev is None:
        return ""
    if ("other_alive",) in ev.conds and not _cond_other_alive(state, inst, None, None):
        return "ce peuple n'est plus"
    kind = inst.event_id
    if kind in FRIENDLY_OFFERS or kind == "offre_commerce":
        if guerre.declared_war(state, me, other):
            return "la guerre a commencé"
    if kind in FRIENDLY_OFFERS or kind == "exige_tribut":
        if any(diplo.has_pact(state, me, other, pact) for pact in ("alliance", "vassal", confed.KIND)):
            return "vous êtes déjà liés"
    if kind == "offre_commerce" and diplo.has_pact(state, me, other, "commerce"):
        return "l'accord existe déjà"
    if kind in ("offre_treve", "offre_paix_blanche") and guerre.at_peace(state, me, other):
        return "la paix est faite"
    if kind == "exige_soumission" and not guerre.declared_war(state, me, other):
        return "la guerre est finie"
    if kind == "ravage_subi":
        site = state.sites.get(inst.site_id)
        data = getattr(site, "data", None)
        if data is None or not data.ravage or data.ravager != other:
            return "ils sont partis"
    if kind == "clan_depart":
        band = _band(state, inst)
        if band is None or not chiefs.gains_autonomy(state, band):
            return "ce clan n'est plus à part"
        if band.autonomy < 100.0 or _bands.going_home(state, band):
            return "le clan reste, pour l'instant"
    if kind == "semences":
        band = state.bands.get(inst.band_id)
        site = places.site_of(state, band)
        if site is None:
            return "le village n'est plus"
        if site.data.seed <= 0:
            return "les semences ne sont plus au grenier"
        if state.tick_count - band.famine_tick > FED_WEEKS and villages.food_low(state, site, band)[1] >= 0:
            return "le grenier tiendra"
    return ""


def recheck(state) -> None:
    """Un geste vient de changer la raison d'une carte, en pause (2026-12-22,
    le quatrieme testeur : les clans ont verse, « Manger les semences ? Le
    grenier sera vide », et dessous « il restera 32 sem. ») : elle s'en va tout
    de suite, pas la semaine d'apres."""
    if state.events is not None:
        _withdraw_over(state, state.events)


def _withdraw_over(state, book) -> None:
    for inst in list(book.pending):
        why = over_reason(state, inst)
        if not why:
            continue
        book.pending = [p for p in book.pending if p.uid != inst.uid]
        _log(state, inst.tribe_id, LogKind.DECOUVERTE, f"{EVENTS[inst.event_id].title} : plus rien à décider ({why}).")


# LE CHOIX D'OFFICE DE LA SEMAINE SE PREPARE AVANT ELLE, EN MORCEAUX (2026-12-12,
# tour 8 quater ; 86 ms a un Espace, sa partie : la carte decidee d'office
# cherchait sa marche promise d'un bloc au milieu de la semaine). sim._week_
# steps fait due_steps juste avant weekly : la premiere carte que weekly
# decidera d'office cherche ses marches (default_steps) entre deux images ;
# weekly les reprend (_DUE). Rien ne change la partie entre les deux : les
# drapeaux qui expirent ne sont pas lus par ces recherches, et une semaine ou
# une suite programmee arrive (fire) ne prepare rien (weekly cherche alors
# d'un bloc). La suivante d'une meme semaine (rare) aussi : la premiere a
# change la partie. Ce qui est prepare vaut pour CETTE partie, cette semaine,
# cette carte (la partie elle-meme est gardee, pas son adresse) ; weekly
# l'oublie des qu'il l'a lu. weekly reste la seule porte des cartes de la
# semaine (les tests la remplacent).
_DUE: dict = {}


def due_steps(state):
    """Prepare, en morceaux, la premiere carte que weekly decidera d'office
    cette semaine (_DUE) ; rien si une suite programmee arrive."""
    _DUE.clear()
    book = state.events
    if not isinstance(book, Book) or any(s[0] <= state.tick_count for s in book.scheduled):
        return
    inst = next((p for p in book.pending if p.deadline <= state.tick_count), None)
    if inst is None:
        return
    memo: dict = {}
    yield from default_steps(state, inst.uid, memo)
    _DUE.update(state=state, key=(state.tick_count, inst.uid), memo=memo)


def _other_band(state, tid, band_id) -> int:
    band = state.bands.get(band_id)
    others = [b for b in state.bands.values() if b.tribe_id == tid and b.id != band_id and b.population > 0]
    if band is not None:
        others = [b for b in others if points.lieux(state.world, b, band) <= 25]
    others.sort(key=lambda b: b.id)
    return others[0].id if others else 0


# --- sauvegarde ------------------------------------------------------------------------


def copy_book(book):
    return copy.deepcopy(book) if isinstance(book, Book) else None


def to_json(book) -> dict:
    if not isinstance(book, Book):
        return {}
    return {
        "pending": [
            {
                "uid": p.uid,
                "event": p.event_id,
                "tribe": p.tribe_id,
                "band": p.band_id,
                "other": p.other,
                "site": p.site_id,
                "rival": p.rival,
                "deadline": p.deadline,
                "data": p.data,
            }
            for p in book.pending
        ],
        "scheduled": book.scheduled,
        "last": {str(k): v for k, v in book.last.items()},
        "fired": dict(book.fired),
        "next_uid": book.next_uid,
    }


def from_json(data):
    if not isinstance(data, dict) or not data:
        return None
    book = Book()
    for raw in data.get("pending", []):
        try:
            book.pending.append(
                Instance(
                    uid=int(raw["uid"]),
                    event_id=str(raw["event"]),
                    tribe_id=int(raw["tribe"]),
                    band_id=int(raw.get("band", 0)),
                    other=int(raw.get("other", 0)),
                    site_id=int(raw.get("site", 0)),
                    rival=int(raw.get("rival", 0)),
                    deadline=int(raw.get("deadline", 0)),
                    data=dict(raw.get("data", {})),
                )
            )
        except (KeyError, TypeError, ValueError):
            continue
    book.scheduled = [[int(s[0]), str(s[1]), dict(s[2])] for s in data.get("scheduled", []) if len(s) == 3]
    book.last = {int(k): int(v) for k, v in data.get("last", {}).items()}
    book.fired = {str(k): int(v) for k, v in data.get("fired", {}).items()}
    book.next_uid = int(data.get("next_uid", 1))
    return book
