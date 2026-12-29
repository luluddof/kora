"""Batailles : un combat simule en passes d'armes.

Deux camps : la bande engagee (et, a portee de renfort, ses clans soeurs
obeissants et les bandes de ses allies) contre l'autre. Chaque camp a :
  - des combattants : une troupe (villages.py) se bat tout entiere, un clan
    seulement a 40 % (le reste, ce sont les familles, bands.CLAN_SHARE) ;
  - une valeur par combattant : prestige, savoirs, chef, troupe aguerrie
    (band_quality) ;
  - un abri, pour le defenseur : terrain, palissade, pays connu ;
  - un moral de depart : troupe, familles a defendre, village, faim...
A chaque passe (ROUNDS au plus), chacun tue selon sa puissance ; le moral
baisse avec les pertes et le rapport de force. Sous ROUT : deroute. Apres
la derniere passe sans deroute, le moins solide se retire en ordre.
Une deroute se paie a la poursuite : terrain ouvert, poursuivant aguerri,
et sans chemin de repli c'est l'encerclement. Il reste moins de WIPE_MIN
personnes (ou une troupe brisee) : ANEANTIE. Un village ne fuit pas : il
est pille (champs brules, grain pris, un batiment peut-etre perdu), ou
rase si ses defenseurs tombent.
Chaque combat a son propre hasard (tour, bandes) : rejouable, et il n'use
pas celui du reste du jeu.
QUI SE BAT (resolve_raids, _meetings ; le monde sans grille, 0.30.0) : deux
bandes ennemies qui se RENCONTRENT, a la vraie distance (points.MEET) ou en
se croisant dans la semaine (points.crossed : quand l'une poursuit l'autre,
ou est une troupe) ; un village est un lieu ou l'on entre. L'attaquant
vient au contact ; la bataille est la ou est l'autre.
N'importe ni pygame ni render.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from src.kora import (
    chiefdom,
    chiefs,
    diplo,
    familles,
    influence,
    places,
    population,
    sites,
    systems,
    tech,
    units,
    villages,
)
from src.kora.log import LogKind, terrain_fr
from src.kora.types import Band, FightMark, Hex, OrderKind, Terrain, stay_order
from src.kora.bands import (
    _herd_ok,
    _water_ok,
    bands_near,
    bonus_of,
    fighters,
    gain_prestige,
    is_shielded,
    set_goto_steps,
    stock_max,
)
from src.kora.gamestate import GameState, PLAYER_TRIBE_ID, humans, is_human, note
from src.kora.vision import is_explored, is_visible
from src.kora.world import enter_cost_for, food_production
from src.kora import troupes
from src.kora import guerre
from src.kora import points

ROUNDS = 6
# La renommee d'un meneur : +RENOWN_WIN a une victoire (+RENOWN_WIPE si
# l'ennemi est aneanti) ; +1 au combat tous les RENOWN_STEP points,
# +RENOWN_SKILL_MAX au plus (le lexique le dit au joueur).
RENOWN_WIN = 5
RENOWN_WIPE = 10
RENOWN_STEP = 40
RENOWN_SKILL_MAX = 2
KILL = 0.12
ROUT = 25.0
SHOCK = 150.0
PRESSURE = 5.0
MAX_RATIO = 8.0
MORALE_BASE = 60.0
ARMY_MORALE = 20.0
KIN_MORALE = 15.0
VILLAGE_MORALE = 25.0
HOME_MORALE = 5.0
HUNGER_MORALE = -20.0
GUARD_MORALE = 10.0
MARCH_MORALE = -10.0
LEADER_MORALE = 5.0
WELD_MORALE = -8.0
_T = Terrain
COVER = {_T.COLLINE: 1.2, _T.FORET: 1.15, _T.MONTAGNE: 1.35, _T.SOMMET: 1.35, _T.JUNGLE: 1.25, _T.MARAIS: 1.1}
# Facilite de la poursuite : terrain ouvert, on rattrape ; bois et collines,
# on s'echappe.
ESCAPE = {
    _T.PLAINE: 1.2,
    _T.STEPPE: 1.25,
    _T.DESERT: 1.2,
    _T.FORET: 0.6,
    _T.COLLINE: 0.7,
    _T.MONTAGNE: 0.5,
    _T.SOMMET: 0.5,
    _T.SAVANE: 1.2,
    _T.TOUNDRA: 1.15,
    _T.JUNGLE: 0.5,
    _T.MARAIS: 0.6,
}
PURSUIT = 0.15
ARMY_PURSUIT = 1.5
CLAN_PURSUIT = 0.6
ORDERLY = 0.3
ENCIRCLED = 0.35
# Un clan aneanti : ses derniers survivants rejoignent la bande de leur
# peuple la plus proche, a cette distance au plus (une troupe, non).
SCATTER_RANGE = 16
WIPE_MIN = 6
ARMY_BROKEN = 0.3
LOOT = 0.5
VILLAGE_SHIELD = 6
PLACE = {
    _T.PLAINE: "dans la plaine",
    _T.VALLEE: "dans la vallée",
    _T.STEPPE: "dans la steppe",
    _T.FORET: "en forêt",
    _T.COLLINE: "sur les collines",
    _T.MONTAGNE: "dans la montagne",
    _T.SOMMET: "sur les hauteurs",
    _T.COTE: "sur la côte",
    _T.DESERT: "dans le désert",
    _T.EAU: "sur l'eau",
    _T.TOUNDRA: "dans la toundra",
    _T.GLACE: "sur la glace",
    _T.MARAIS: "dans les marais",
    _T.JUNGLE: "dans la jungle",
    _T.SAVANE: "dans la savane",
}


@dataclass
class Side:
    main: Band
    bands: list
    start: dict
    now: dict
    quality: dict
    cover: float
    morale: float
    mods: list
    attacker: bool
    # Par bande (units.py) : attaque, tenue, tir ; un clan : 1, 1, 0.
    attack: dict = field(default_factory=dict)
    guard: dict = field(default_factory=dict)
    ranged: dict = field(default_factory=dict)

    def total(self) -> float:
        return sum(self.now.values())

    def total_start(self) -> float:
        return sum(self.start.values())

    def power(self, volley: float = 0.0) -> float:
        raw = sum(
            self.now[b.id] * self.quality[b.id] * (self.attack.get(b.id, 1.0) + volley * self.ranged.get(b.id, 0.0))
            for b in self.bands
        )
        return raw * math.sqrt(self.cover)

    def toughness(self) -> float:
        """Tenue moyenne : les pertes subies en sont divisees."""
        total = self.total()
        if total <= 0:
            return 1.0
        return sum(self.now[b.id] * self.guard.get(b.id, 1.0) for b in self.bands) / total


@dataclass
class Result:
    winner: Band
    loser: Band
    winner_before: int
    loser_before: int
    winner_loss: int
    loser_loss: int
    loot: float
    wiped: bool
    outcome: str
    report: dict
    building: str = ""
    engaged: set = field(default_factory=set)


def _fmt(x: float) -> str:
    return f"{x:.2f}".rstrip("0").rstrip(".").replace(".", ",")


# --- ce que chaque camp apporte ------------------------------------------------------


def cover_parts(state, band: Band, h, by: int = 0, spot=None) -> list[tuple[str, float]]:
    """Abri du defenseur : terrain, pays connu (Guetteurs), palissade... ;
    by : le peuple qui attaque (les torches, siege.py) ; spot : la ou l'on se
    bat, au point exact (une bande, une bataille ; sans lui, la bande)."""
    out = []
    terrain = state.world.terrain(h)
    c = COVER.get(terrain)
    if c:
        out.append((terrain_fr(terrain), c))
    know = bonus_of(state, band.tribe_id)
    if know.home_defense != 1.0 and _at_home(state, band, h, spot):
        out.append(("Pays connu (guetteurs)", know.home_defense))
    if band.village:
        out.extend(villages.defense_parts(state, band, by))
    return out


def _at_home(state, band: Band, h, spot=None) -> bool:
    """Se bat-elle chez elle, au point du combat (influence.chez_soi) ? Sans
    `spot` : a son point si elle est sur ce lieu, sinon au milieu du lieu."""
    if spot is None:
        spot = band if band.position == h else h
    return influence.chez_soi(state.world, points.where(state.world, spot), band.tribe_id)


def start_morale(state, band: Band, attacker: bool, h, spot=None) -> tuple[float, list[tuple[str, float]]]:
    parts: list[tuple[str, float]] = []
    tribe = state.tribes[band.tribe_id]
    if band.kind == "armee":
        parts.append(("Troupe aguerrie", ARMY_MORALE + troupes.army_morale(state, band)))
    elif not attacker:
        parts.append(("Défend les siens", KIN_MORALE))
    if band.village and not attacker:
        parts.append(("Défend son village", VILLAGE_MORALE))

        site = places.site_of(state, band)
        if site is not None:
            s = round((villages.stability(state, site, band) - villages.STABILITY_BASE) / 5.0)
            if s:
                parts.append(("Village stable" if s > 0 else "Village agité", s))
    if _at_home(state, band, h, spot):
        parts.append(("Sur ses terres", HOME_MORALE))
    # Le prestige compte deja dans la valeur des combattants : ici, un peu.
    p = max(-5.0, min(8.0, (tribe.prestige - 40) / 6.0))
    if abs(p) >= 1:
        parts.append(("Prestige", round(p)))
    if band.famine_in_period:
        parts.append(("Affamés", HUNGER_MORALE))
    if not attacker and "sur_gardes" in tribe.flags:
        # Evenement "Ils n'ont pas oublie" : la tribu veille.
        parts.append(("Sur ses gardes", GUARD_MORALE))
    if not attacker and band.path and not band.village and not band.retreating:
        parts.append(("Surpris en marche", MARCH_MORALE))
    if band.leader is not None and "guerrier" in band.leader.traits:
        parts.append(("Chef guerrier", LEADER_MORALE))
    if band.kind == "armee":
        m = units.profile(band)["morale"]
        if m >= 1:
            parts.append(("Boucliers", round(m)))
    if state.tick_count < band.welded_until:
        parts.append(("Pas encore soudes", WELD_MORALE))
    return MORALE_BASE + sum(v for _l, v in parts), parts


def fighters_in(band: Band, attacker: bool) -> float:
    """Combattants d'une bande dans cette bataille (fighters_now)."""
    return fighters_now(band, attacker)


def _side(state, main: Band, attacker: bool, h, by: int = 0, foe: int = 0, skip=(), spot=None) -> Side:
    """Un camp : la bande et ses renforts (helpers_of contre foe), sauf ceux
    de `skip` et ceux qui livrent deja une autre bataille."""
    bands = [main] + [b for b in helpers_of(state, main, foe) if b.id not in skip and not in_battle(state, b)]
    start = {b.id: fighters_in(b, attacker) for b in bands}
    quality = {b.id: band_quality(state, b) for b in bands}
    mods: list[tuple[str, str]] = []
    cover = 1.0
    if not attacker:
        for label, mult in cover_parts(state, main, h, by, spot):
            cover *= mult
            mods.append((f"{label} x{_fmt(mult)}", "+" if mult >= 1.0 else "-"))
    morale, parts = start_morale(state, main, attacker, h, spot)
    for label, v in parts:
        mods.append((f"{label} {'+' if v >= 0 else ''}{v:.0f} moral", "+" if v >= 0 else "-"))
    helpers = len(bands) - 1
    if helpers:
        mods.append((f"Renforts : {helpers} bande{'s' if helpers > 1 else ''}", "+"))
    terrain = state.world.terrain(h)
    attack, guard, ranged = {}, {}, {}
    for b in bands:
        prof = units.profile(b)
        attack[b.id] = units.attack_mult(b, terrain)
        guard[b.id] = prof["defense"]
        ranged[b.id] = prof["ranged"]
    if main.kind == "armee":
        prof = units.profile(main)
        if prof["ranged"] > 0:
            mods.append(("Tireurs : volee d'ouverture", "+"))
        if prof["defense"] > 1.05:
            mods.append((f"Tenue x{_fmt(prof['defense'])}", "+"))
    return Side(main, bands, start, dict(start), quality, cover, morale, mods, attacker, attack, guard, ranged)


def _seed(state, a: Band, b: Band) -> int:
    return (state.tick_count * 1_000_003 + a.id * 7919 + b.id * 104_729) & 0x7FFFFFFF


def _spread(side: Side, hit: float, lost: dict) -> None:
    """Pertes d'une passe, reparties selon la part de chaque bande."""
    weights = {b.id: side.now[b.id] * side.quality[b.id] for b in side.bands}
    total = sum(weights.values())
    if total <= 0:
        return
    for bid, w in weights.items():
        take = min(side.now[bid], hit * w / total)
        side.now[bid] -= take
        lost[bid] = lost.get(bid, 0.0) + take


# --- la bataille ----------------------------------------------------------------------


def pursuit_rate(state, winner: Side, loser: Side, h, outcome: str, encircled: bool) -> float:
    esc = ESCAPE.get(state.world.terrain(h), 1.0)
    chase = ARMY_PURSUIT * units.profile(winner.main)["pursuit"] if winner.main.kind == "armee" else CLAN_PURSUIT
    ratio = max(0.5, min(9.0, winner.power() / max(0.1, loser.power())))
    rate = PURSUIT * chase * esc * math.sqrt(ratio)
    if outcome == "retraite":
        rate *= ORDERLY
    if encircled:
        rate += ENCIRCLED
    return min(0.9, rate)


# --- la bataille : jour apres jour ------------------------------------------------------
#
# Une bataille DURE : chaque jour (day), chaque camp frappe l'autre selon sa
# puissance - ses combattants (les hommes valides, population.py), leur
# valeur (prestige, savoirs, chef, troupe), leurs armes sur ce terrain
# (units.attack_mult), son general (general) et, pour le defenseur, l'abri
# du terrain ou des murs - multipliee par la FORTUNE du jour (0,8 a 1,2) :
# le hasard pese sur les pertes, il ne decide jamais seul. Les coups
# tuent (KILLED_SHARE) ou blessent ; pertes et rapport de force usent le
# moral. Sous ROUT : deroute. Un camp qui demande le repli se retire en
# ordre ; au bout de MAX_DAYS, le moins solide se retire.
# Quand une bataille touche un joueur, le temps passe en jours (sim.tick) ;
# sinon, une semaine fait jusqu'a sept jours de bataille.

DAY_KILL = 0.07
KILLED_SHARE = 0.35
MAX_DAYS = 8
FORTUNE = 0.4
# Les familles d'un clan battu : quelques-unes sont prises dans la fuite.
FAMILIES_CAUGHT = 0.15
# Les blesses d'un camp battu restent sur le terrain : une part est perdue
# (deroute / retraite en ordre).
WOUNDED_LOST = {"deroute": 0.5, "retraite": 0.15}
# Au mur d'un village attaque : les hommes valides, et une part des femmes.
WALL_WOMEN = 0.3
GENERAL_STEP = 0.06
# Sous ce moral, des combattants fuient (une part, jamais tous, pas chaque
# jour pareil) : une troupe perd ses deserteurs (ils rentrent au village),
# un clan ses hommes qui ne se battent plus.
FLEE_MORALE = 50.0
FLEE_RATE = 0.08
# L'IA se replie quand elle perd et n'a rien a perdre : loin de chez elle,
# interceptee, ou une troupe qui se brise.
AI_LOSING = 0.8
AI_FAR = 12


@dataclass
class Battle:
    uid: int
    hex: object
    attackers: list
    defenders: list
    started: int
    hunted: bool = False
    village: bool = False
    day: int = 0
    morale_a: float = 0.0
    morale_d: float = 0.0
    start_a: float = 0.0
    start_d: float = 0.0
    pop0: dict = field(default_factory=dict)
    killed: dict = field(default_factory=dict)
    hurt: dict = field(default_factory=dict)
    days: list = field(default_factory=list)
    mods_a: list = field(default_factory=list)
    mods_d: list = field(default_factory=list)
    general_a: list = field(default_factory=list)
    general_d: list = field(default_factory=list)
    retreat: str = ""
    outcome: str = ""
    morale0_a: float = 0.0
    morale0_d: float = 0.0
    units0: dict = field(default_factory=dict)
    fled: dict = field(default_factory=dict)
    intercepted: str = ""
    # LE POINT de la bataille (le monde sans grille, 0.31.0) : la ou le
    # defenseur a ete rejoint ; -1 : le centre de son lieu (une bataille
    # d'avant). hex : le lieu sous ce point (le releve du monde).
    u: int = -1
    v: int = -1


def battles(state) -> list:
    return getattr(state, "battles", [])


def battle_of(state, band_id: int):
    for bt in battles(state):
        if not bt.outcome and (band_id in bt.attackers or band_id in bt.defenders):
            return bt
    return None


def in_battle(state, band) -> bool:
    return band is not None and battle_of(state, band.id) is not None


def involves_human(state, bt) -> bool:
    tids = {state.bands[b].tribe_id for b in bt.attackers + bt.defenders if b in state.bands}
    return any(is_human(state, t) for t in tids)


def slow(state) -> bool:
    """Une bataille en cours touche un joueur : le temps passe en jours."""
    return any(not bt.outcome and involves_human(state, bt) for bt in battles(state))


def general(state, bands) -> tuple[str, int]:
    """Le general d'un camp : le chef de sa bande menee (ses traits, sa
    renommee), et le chef de guerre du peuple (chiefdom.py). Sa competence
    (0 a 6) fait GENERAL_STEP de puissance par point."""
    if not bands:
        return "", 0
    main = bands[0]
    lead = main.leader
    skill = 0
    name = ""
    if lead is not None:
        name = lead.name
        skill = 1 + (2 if "guerrier" in lead.traits else 0) + min(RENOWN_SKILL_MAX, lead.renown // RENOWN_STEP)

    skill += chiefdom.war_chief_bonus(state, main.tribe_id)
    return name, min(6, skill)


def fighters_now(band: Band, attacker: bool) -> float:
    """Combattants d'une bande : ses hommes valides ; au mur de son village,
    une part des femmes aussi."""
    men = population.men_force(band)
    if band.village and not attacker and band.kind != "armee":
        return men + WALL_WOMEN * population.women_force(band)
    return men


def _alive(state, ids) -> list:
    return [state.bands[b] for b in ids if b in state.bands and state.bands[b].population > 0]


def _now(state, bt, attacker: bool) -> Side:
    """Un camp tel qu'il est ce jour-la (ses bandes vivantes)."""
    bands = _alive(state, bt.attackers if attacker else bt.defenders)
    h = bt.hex
    terrain = state.world.terrain(h)
    start = {b.id: max(0.0, fighters_now(b, attacker) - bt.fled.get(b.id, 0)) for b in bands}
    quality = {b.id: band_quality(state, b) for b in bands}
    cover = 1.0
    if not attacker and bands:
        foes = _alive(state, bt.attackers)
        for _label, mult in cover_parts(state, bands[0], h, foes[0].tribe_id if foes else 0, bt):
            cover *= mult
    attack, guard, ranged = {}, {}, {}
    for b in bands:
        prof = units.profile(b)
        attack[b.id] = units.attack_mult(b, terrain)
        guard[b.id] = prof["defense"]
        ranged[b.id] = prof["ranged"]
    morale = bt.morale_a if attacker else bt.morale_d
    main = bands[0] if bands else None
    return Side(main, bands, start, dict(start), quality, cover, morale, [], attacker, attack, guard, ranged)


def start(state, attacker: Band, defender: Band, h, hunted: bool = False) -> Battle:
    """La bataille commence : deux camps (la bande et ses renforts), leur
    moral, leurs generaux. Les bandes sur la case ne marchent plus. Une
    bande n'est jamais dans les deux camps : le defenseur et ses renforts
    d'abord, l'attaquant ne prend que les autres."""
    # On se bat au point du defenseur : c'est la que chacun est chez soi, ou pas.
    d = _side(state, defender, False, h, attacker.tribe_id, foe=attacker.tribe_id, skip={attacker.id}, spot=defender)
    a = _side(state, attacker, True, h, foe=defender.tribe_id, skip={b.id for b in d.bands}, spot=defender)
    for side in (a, d):
        for b in side.bands:
            side.start[b.id] = fighters_now(b, side.attacker)
            side.now[b.id] = side.start[b.id]
    uid = getattr(state, "next_battle_uid", 1)
    state.next_battle_uid = uid + 1
    ga, gd = general(state, a.bands), general(state, d.bands)
    mods_a, mods_d = list(a.mods), list(d.mods)
    if ga[1]:
        mods_a.append((f"Général {ga[0]} : {ga[1]} (puissance x{_fmt(1 + GENERAL_STEP * ga[1])})", "+"))
    if gd[1]:
        mods_d.append((f"Général {gd[0]} : {gd[1]} (puissance x{_fmt(1 + GENERAL_STEP * gd[1])})", "+"))
    bt = Battle(
        uid=uid, hex=h, attackers=[b.id for b in a.bands], defenders=[b.id for b in d.bands], started=state.tick_count,
        hunted=hunted, village=bool(defender.village), morale_a=a.morale, morale_d=d.morale,
        start_a=max(1e-6, a.total_start()), start_d=max(1e-6, d.total_start()),
        pop0={b.id: b.population for b in a.bands + d.bands},
        mods_a=[list(m) for m in mods_a], mods_d=[list(m) for m in mods_d],
        general_a=[ga[0], ga[1]], general_d=[gd[0], gd[1]],
        morale0_a=a.morale, morale0_d=d.morale,
        units0={b.id: [list(u) for u in b.units] for b in a.bands + d.bands if b.kind == "armee"},
    )
    # La bataille est la ou est le defenseur (son point).
    bt.u, bt.v = points.point_of(state.world, defender)
    # Intercepte : le defenseur marchait lui-meme a l'attaque (ou une troupe
    # loin de chez elle).
    if defender.order.kind is OrderKind.MARCH_TO_BAND or (defender.kind == "armee" and not defender.homebound):
        bt.intercepted = "d"
    for b in a.bands + d.bands:
        if b.position == h and not b.village:
            b.path = []
            b.order = stay_order()
    state.battles.append(bt)
    return bt


def join(state, bt, band: Band, attacker: bool) -> None:
    """Des renforts arrivent sur la case : ils entrent dans la bataille."""
    side = bt.attackers if attacker else bt.defenders
    if band.id in bt.attackers or band.id in bt.defenders:
        return
    side.append(band.id)
    bt.pop0[band.id] = band.population
    if attacker:
        bt.start_a += fighters_now(band, True)
    else:
        bt.start_d += fighters_now(band, False)
    band.path = []
    band.order = stay_order()


def _seed_day(state, bt) -> int:
    return (bt.started * 1_000_003 + bt.uid * 7919 + bt.day * 104_729 + 17) & 0x7FFFFFFF


def _hits(state, bt, side: Side, hit: float, prudent: bool) -> tuple[int, int]:
    """Les coups recus par un camp : morts et blesses, repartis entre ses
    bandes selon leur part du combat."""
    if prudent:
        hit *= 0.9
    weights = {b.id: side.now[b.id] * side.quality[b.id] for b in side.bands}
    total = sum(weights.values())
    if total <= 0 or hit <= 0:
        return 0, 0
    dead_all = hurt_all = 0
    for b in side.bands:
        share = hit * weights[b.id] / total
        share = min(share, side.now[b.id])
        dead = int(math.floor(share * KILLED_SHARE + 0.5))
        hurt = int(math.floor(share - dead + 0.5))
        dead = population.kill_fighters(b, dead)
        hurt = population.wound(b, hurt)
        bt.killed[b.id] = bt.killed.get(b.id, 0) + dead
        bt.hurt[b.id] = bt.hurt.get(b.id, 0) + hurt
        dead_all += dead
        hurt_all += hurt
    return dead_all, hurt_all


def day(state, bt) -> bool:
    """Un jour de bataille. Rend True si elle est finie."""
    return systems.drive(day_steps(state, bt))


def day_steps(state, bt):
    """day en morceaux (advance_steps) : la fin de la bataille (le repli
    des vaincus, ses chemins) rend la main entre deux recherches."""
    if bt.outcome:
        return True
    a, d = _now(state, bt, True), _now(state, bt, False)
    if not a.bands or not d.bands or a.total() <= 0 or d.total() <= 0:
        yield from _end_steps(state, bt, a, d, a if (not a.bands or a.total() <= 0) else d, "deroute")
        return True
    rng = random.Random(_seed_day(state, bt))
    volley = units.VOLLEY if bt.day == 0 else units.VOLLEY_LATER
    ga, gd = 1.0 + GENERAL_STEP * bt.general_a[1], 1.0 + GENERAL_STEP * bt.general_d[1]
    pa, pd = a.power(volley) * ga, d.power(volley) * gd
    fa = 1.0 - FORTUNE / 2 + FORTUNE * rng.random()
    fd = 1.0 - FORTUNE / 2 + FORTUNE * rng.random()
    hit_d = min(d.total(), pa * DAY_KILL * fa / (math.sqrt(d.cover) * d.toughness()))
    hit_a = min(a.total(), pd * DAY_KILL * fd / (math.sqrt(a.cover) * a.toughness()))
    prudent_a = a.main.leader is not None and "prudent" in a.main.leader.traits
    prudent_d = d.main.leader is not None and "prudent" in d.main.leader.traits
    kd, wd = _hits(state, bt, d, hit_d, prudent_d)
    ka, wa = _hits(state, bt, a, hit_a, prudent_a)
    bt.morale_d = max(0.0, bt.morale_d - SHOCK * (kd + wd) / bt.start_d - PRESSURE * max(0.0, min(MAX_RATIO, pa / max(0.1, pd)) - 1.0))
    bt.morale_a = max(0.0, bt.morale_a - SHOCK * (ka + wa) / bt.start_a - PRESSURE * max(0.0, min(MAX_RATIO, pd / max(0.1, pa)) - 1.0))
    # Les demoralises fuient.
    ra = _flee(state, bt, _now(state, bt, True), bt.morale_a, rng)
    rd = _flee(state, bt, _now(state, bt, False), bt.morale_d, rng)
    bt.day += 1
    bt.days.append({"ka": ka, "wa": wa, "kd": kd, "wd": wd, "ma": round(bt.morale_a, 1), "md": round(bt.morale_d, 1),
                    "fa": round(fa, 2), "fd": round(fd, 2), "ra": ra, "rd": rd})
    a, d = _now(state, bt, True), _now(state, bt, False)
    _ai_retreat(state, bt, a, d)
    if bt.morale_a < ROUT or bt.morale_d < ROUT or a.total() <= 0 or d.total() <= 0:
        broken = a if (a.total() <= 0 or (d.total() > 0 and bt.morale_a <= bt.morale_d)) else d
        yield from _end_steps(state, bt, a, d, broken, "deroute")
        return True
    if bt.retreat:
        yield from _end_steps(state, bt, a, d, a if bt.retreat == "a" else d, "retraite")
        return True
    if bt.day >= MAX_DAYS:
        broken = a if a.power() * max(1.0, bt.morale_a) <= d.power() * max(1.0, bt.morale_d) else d
        yield from _end_steps(state, bt, a, d, broken, "retraite")
        return True
    return False


def _flee(state, bt, side: Side, morale: float, rng) -> int:
    """Sous FLEE_MORALE, une part des combattants s'enfuit (plus le moral est
    bas, plus ils sont nombreux ; jamais tous, pas chaque jour pareil)."""
    if morale >= FLEE_MORALE or not side.bands:
        return 0
    share = FLEE_RATE * (FLEE_MORALE - morale) / FLEE_MORALE * (0.5 + rng.random())
    gone = 0
    for b in side.bands:
        # Ce qui retient les hommes, ou les fait partir (systems.FLEE).
        n = int(math.floor(systems.apply_mult(side.now[b.id] * share, systems.FLEE, state, b.tribe_id)))
        if n <= 0:
            continue
        if b.kind == "armee":
            # Des deserteurs : ils rentrent chez eux.
            n = min(n, b.population - b.wounded - 1)
            if n <= 0:
                continue
            home = troupes.home_of(state, b)
            band = places.band_of(state, home) if home is not None else None
            n = population.take_men(b, n, to=band)
        else:
            bt.fled[b.id] = bt.fled.get(b.id, 0) + n
        gone += n
    return gone


def _side_tribes(state, ids) -> set:
    return {state.bands[b].tribe_id for b in ids if b in state.bands}


def _ai_retreat(state, bt, a: Side, d: Side) -> None:
    """L'IA se replie quand elle perd et n'a rien a perdre : elle n'est pas
    au mur de son village, et elle est loin de chez elle, ou interceptee,
    ou c'est une troupe ; ou son moral s'effondre."""
    if bt.retreat or bt.outcome:
        return
    for side, key, ids in ((a, "a", bt.attackers), (d, "d", bt.defenders)):
        if not side.bands or any(is_human(state, t) for t in _side_tribes(state, ids)):
            continue
        if any(b.village for b in side.bands):
            continue
        other = d if side is a else a
        mine_m = bt.morale_a if key == "a" else bt.morale_d
        their_m = bt.morale_d if key == "a" else bt.morale_a
        ratio = side.power() * max(1.0, mine_m) / max(0.1, other.power() * max(1.0, their_m))
        if ratio >= AI_LOSING:
            continue
        main = side.bands[0]
        homes = [s.hex for s in sites.of_tribe(state, main.tribe_id) if s.kind in ("village", "camp")]
        far = not homes or min(points.lieux(state.world, h, main) for h in homes) > AI_FAR
        # Rien a perdre : l'attaquant (il peut renoncer), une troupe, une bande
        # interceptee en marche, ou loin de chez elle sans familles a couvrir.
        families = main.kind != "armee" and key == "d"
        nothing = key == "a" or main.kind == "armee" or bt.intercepted == key or (far and not families)
        # Un clan qui couvre ses familles ne cede qu'au bord de la deroute.
        if nothing or mine_m < ROUT + 7:
            bt.retreat = key
            return


def advance(state, days: int, humans: bool) -> None:
    """Faire avancer les batailles de `days` jours (humans : aussi celles
    d'un joueur)."""
    systems.drive(advance_steps(state, days, humans))


def advance_steps(state, days: int, humans: bool):
    """advance en morceaux (sim._week_steps) : un jour de bataille a la fois."""
    for bt in sorted(battles(state), key=lambda b: b.uid):
        if bt.outcome or (not humans and involves_human(state, bt)):
            continue
        for _ in range(days):
            yield
            if (yield from day_steps(state, bt)):
                break
    state.battles = [bt for bt in battles(state) if not bt.outcome]


def ask_retreat(state, tid: int, band_id: int) -> str:
    """Un joueur demande le repli de son camp (a la fin du jour)."""
    bt = battle_of(state, band_id)
    if bt is None:
        return "Pas de bataille ici"
    a_tribe = state.bands[bt.attackers[0]].tribe_id if bt.attackers and bt.attackers[0] in state.bands else 0
    side = "a" if any(state.bands[b].tribe_id == tid for b in bt.attackers if b in state.bands) else "d"
    if side == "d" and bt.village and any(state.bands[b].village for b in bt.defenders if b in state.bands):
        return "Un village ne se replie pas"
    bt.retreat = side
    del a_tribe
    return "Repli ordonné : les vôtres se retirent à la fin du jour."


def _end(state, bt, a: Side, d: Side, broken: Side, outcome: str) -> None:
    """La fin de la bataille : poursuite, repli, butin, village pris."""
    systems.drive(_end_steps(state, bt, a, d, broken, outcome))


def _end_steps(state, bt, a: Side, d: Side, broken: Side, outcome: str):
    """_end en morceaux : le repli de chaque bande vaincue (_retreat_steps)."""
    h = bt.hex
    lose, win = (a, d) if broken is a else (d, a)
    winner = win.main or _alive(state, bt.defenders if broken is a else bt.attackers)[:1] or None
    if isinstance(winner, list):
        winner = winner[0] if winner else None
    loser = lose.main or next(iter(_alive(state, bt.attackers if broken is a else bt.defenders)), None)
    bt.outcome = outcome
    if winner is None or loser is None:
        return
    before = dict(bt.pop0)
    on_hex = [b for b in lose.bands if b.position == h and b.population > 0]
    encircled = False
    pursuit = 0
    village = bool(loser.village)
    for b in on_hex:
        if b.village:
            continue
        fled = yield from _retreat_steps(state, b, winner)
        if b is loser:
            encircled = not fled
    if not village and lose.bands:
        rate = pursuit_rate(state, win, lose, h, outcome, encircled)
        still = lose.now.get(loser.id, 0.0)
        caught = int(math.floor(rate * still + 0.5))
        caught = population.kill_fighters(loser, caught)
        if loser.kind != "armee":
            civilians = max(0, loser.population - int(population.men_force(loser)))
            taken = int(math.floor(rate * FAMILIES_CAUGHT * civilians + 0.5))
            caught += population.kill(loser, taken, population.FAMILIES, population.FOUGHT)
        pursuit = caught
    # Les blesses laisses sur le terrain.
    for b in lose.bands:
        if b.position != h or b.wounded <= 0:
            continue
        gone = population.lose_wounded(b, int(math.floor(b.wounded * WOUNDED_LOST.get(outcome, 0.3) + 0.5)))
        if b is loser:
            pursuit += gone
    wiped = loser.population < WIPE_MIN
    fit = loser.population - loser.wounded
    if loser.kind == "armee" and outcome == "deroute" and fit < ARMY_BROKEN * before.get(loser.id, loser.population):
        wiped = True
    if loser.kind != "armee" and not village and population.men_force(loser) < 1 and loser.population < 3 * WIPE_MIN:
        wiped = True
    loot = loser.stock if (wiped and not village) else float(math.floor(loser.stock * LOOT))
    loser.stock -= loot
    winner.stock = min(stock_max(winner, state), winner.stock + loot)
    building = ""
    scattered = 0
    final = outcome
    if wiped and not village:
        if loser.kind != "armee" and loser.population > 0:
            kin = _nearest_kin(state, loser)
            if kin is not None:
                scattered = loser.population
                population.mix(kin, loser)
            else:
                # Aucun parent proche : les derniers se perdent dans le pays.
                familles.leave(state, loser, loser.population)
        elif loser.population > 0:
            population.kill(loser, loser.population, why=population.FOUGHT)
        population.vanish(loser)
        loser.retreating = False
        loser.path = []
        final = "aneanti"
    elif village:
        # Le village est pris : on ne tue pas ses familles. Le vainqueur
        # choisit : le soumettre (tributaire) ou le piller (chiefdom.py).
        loser.shield_until = state.tick_count + VILLAGE_SHIELD
        chiefs.battle_death(state, loser)
        final = "pris"
        site_id = loser.village
        if winner.tribe_id in state.tribes and loser.tribe_id in state.tribes:
            building = chiefdom.village_taken(state, winner, loser, site_id)
    else:
        chiefs.battle_death(state, loser)
    if loser.population <= 0:
        loser.shield_until = state.tick_count + RETREAT_MIN_SHIELD
    # Le journal, le prestige, les relations, la marque de bataille.
    attacker = state.bands.get(bt.attackers[0]) if bt.attackers else None
    defender = state.bands.get(bt.defenders[0]) if bt.defenders else None
    report = _battle_report(state, bt, a, d, before, win is a, final, wiped, encircled, pursuit, loot, building)
    if scattered:
        side = report["attacker" if lose is a else "defender"]
        side["lost"] -= scattered
        report["scattered"] = scattered
        report["headline"] = f"La bande des {side['name']} est dispersée"
    w_loss = sum(before.get(b, 0) - (state.bands[b].population if b in state.bands else 0) for b in (bt.attackers if win is a else bt.defenders))
    l_loss = sum(before.get(b, 0) - (state.bands[b].population if b in state.bands else 0) for b in (bt.defenders if win is a else bt.attackers)) - scattered
    res = Result(
        winner=winner, loser=loser,
        winner_before=sum(before.get(b, 0) for b in (bt.attackers if win is a else bt.defenders)),
        loser_before=sum(before.get(b, 0) for b in (bt.defenders if win is a else bt.attackers)),
        winner_loss=w_loss, loser_loss=l_loss, loot=loot, wiped=wiped, outcome=final, report=report, building=building,
        engaged={b for b in bt.attackers + bt.defenders},
    )
    bt.result = res
    if attacker is not None and defender is not None:
        after_battle(state, attacker, defender, h, res, bt.hunted, points.where(state.world, bt), since=bt.started)


def fight(state, attacker: Band, defender: Band, h) -> Result:
    """Toute une bataille d'un coup, jour apres jour (essais, et ce que la
    semaine resout sans joueur)."""
    bt = start(state, attacker, defender, h, _hunts(attacker, defender))
    while not day(state, bt):
        pass
    state.battles = [b for b in battles(state) if not b.outcome]
    return bt.result


def _nearest_kin(state, band: Band):
    best, best_d = None, SCATTER_RANGE + 1
    for other in state.bands.values():
        if other.id == band.id or other.tribe_id != band.tribe_id or other.population <= 0 or other.kind == "armee":
            continue
        d = points.lieux(state.world, other, band)
        if d < best_d or (d == best_d and best is not None and other.id < best.id):
            best, best_d = other, d
    return best


# --- le rapport -------------------------------------------------------------------------


def _kind(band: Band) -> str:
    if band.kind == "armee":
        return "troupe"
    if band.village:
        return "village"
    return "clan"


def place_of(state, h) -> str:
    best = None
    for site in state.sites.values():
        if site.kind != "village":
            continue
        dist = points.lieux(state.world, site, h)
        if dist <= 3 and (best is None or dist < best[0]):
            best = (dist, places.name(site))
    if best is not None:
        return f"près de {best[1]}" if best[0] else f"à {best[1]}"
    return PLACE.get(state.world.terrain(h), "")


def _side_report(state, bt, side: Side, ids: list, before: dict, pursuit: int, key: str) -> dict:
    first = next((state.bands[b] for b in ids if b in state.bands), None)
    main = side.main or first
    tid = main.tribe_id if main is not None else 0
    tribe = state.tribes.get(tid)
    lead = main.leader.name if main is not None and main.leader is not None else ""
    now = {b: state.bands[b].population if b in state.bands else 0 for b in ids}
    general = bt.general_a if key == "a" else bt.general_d
    out = {
        "tribe": tid,
        "name": tribe.name if tribe else "?",
        "kind": _kind(main) if main is not None else "clan",
        "leader": lead,
        "general": list(general),
        "bands": len(ids),
        "fighters": round(bt.start_a if key == "a" else bt.start_d),
        "fighters_left": round(sum(fighters_now(state.bands[b], key == "a") for b in ids if b in state.bands and state.bands[b].population > 0)),
        "pop": before.get(ids[0], 0) if ids else 0,
        "left": now.get(ids[0], 0) if ids else 0,
        "lost": sum(before.get(b, 0) - now[b] for b in ids),
        "killed": sum(bt.killed.get(b, 0) for b in ids),
        "wounded": sum(bt.hurt.get(b, 0) for b in ids),
        "fled": sum(d.get("r" + key, 0) for d in bt.days),
        "pursuit": pursuit,
        "power": round(sum(side.start[b.id] * side.quality[b.id] for b in side.bands) * math.sqrt(side.cover), 1) if side.bands else 0.0,
        "hits": [d["k" + key] + d["w" + key] for d in bt.days],
        "dead": [d["k" + key] for d in bt.days],
        "fortune": [d["f" + key] for d in bt.days],
        "mods": [list(m) for m in (bt.mods_a if key == "a" else bt.mods_d)],
    }
    out["morale"] = [round(bt.morale0_a if key == "a" else bt.morale0_d, 1)] + [d["m" + key] for d in bt.days]
    old = bt.units0.get(main.id) if main is not None else None
    if old:
        live = {(u[0], u[2]): u[1] for u in main.units} if main.population > 0 else {}
        out["units"] = [[units.UNITS[t].name if t in units.UNITS else t, men, live.get((t, home), 0)] for t, men, home in old]
    return out


def _battle_report(state, bt, a, d, before, attacker_won, outcome, wiped, encircled, pursuit, loot, building) -> dict:
    loser = d if attacker_won else a
    rep = {
        "place": place_of(state, bt.hex),
        "attacker": _side_report(state, bt, a, bt.attackers, before, 0 if attacker_won else pursuit, "a"),
        "defender": _side_report(state, bt, d, bt.defenders, before, pursuit if attacker_won else 0, "d"),
        "rounds": bt.day,
        "days": bt.day,
        "winner": "attacker" if attacker_won else "defender",
        "outcome": outcome,
        "wiped": wiped,
        "encircled": encircled,
        "loot": round(loot),
        "building": building,
    }
    rep["headline"] = headline(rep, loser.main)
    return rep


def headline(rep: dict, loser: Band | None = None) -> str:
    side = rep["defender"] if rep["winner"] == "attacker" else rep["attacker"]
    name = side["name"]
    what = {"troupe": "La troupe", "village": "Le village", "clan": "La bande"}.get(side["kind"], "La bande")
    out = rep["outcome"]
    if out == "aneanti":
        return f"{what} des {name} est anéantie"
    if out == "rase":
        return f"Le village des {name} est rasé"
    if out == "pris":
        return f"Le village des {name} est pris"
    if out == "pille":
        return f"Le village des {name} est pillé"
    if out == "retraite":
        return f"Les {name} se retirent en bon ordre"
    return f"Déroute des {name}"


def log_suffix(state, res: Result, me: int | None = None) -> str:
    """Ce que le journal du joueur `me` ajoute au texte du raid."""
    if res.outcome == "aneanti":
        mine = res.loser.tribe_id == (PLAYER_TRIBE_ID if me is None else me)
        left = res.report.get("scattered", 0)
        if left:
            return " La bande est dispersée ; " + ("un survivant rejoint les siens." if left == 1 else f"{left} survivants rejoignent les leurs.")
        what = "troupe" if res.loser.kind == "armee" else "bande"
        return f" Votre {what} est anéantie." if mine else " Ils sont anéantis !"
    if res.outcome == "rase":
        return " Le village est rasé."
    if res.outcome == "pris":
        return " Le village est pris."
    if res.report.get("encircled"):
        return " Encerclés, ils ont été massacrés dans la fuite."
    return ""


# --- sauvegarde -----------------------------------------------------------------------------


def to_json(bt) -> dict:
    return {
        "uid": bt.uid, "hex": [bt.hex.q, bt.hex.r], "attackers": list(bt.attackers), "defenders": list(bt.defenders),
        "started": bt.started, "hunted": bt.hunted, "village": bt.village, "day": bt.day,
        "morale_a": bt.morale_a, "morale_d": bt.morale_d, "start_a": bt.start_a, "start_d": bt.start_d,
        "pop0": [[k, v] for k, v in sorted(bt.pop0.items())],
        "killed": [[k, v] for k, v in sorted(bt.killed.items())],
        "hurt": [[k, v] for k, v in sorted(bt.hurt.items())],
        "days": list(bt.days), "mods_a": list(bt.mods_a), "mods_d": list(bt.mods_d),
        "general_a": list(bt.general_a), "general_d": list(bt.general_d), "retreat": bt.retreat,
        "morale0_a": bt.morale0_a, "morale0_d": bt.morale0_d,
        "units0": [[k, v] for k, v in sorted(bt.units0.items())],
        "fled": [[k, v] for k, v in sorted(bt.fled.items())], "intercepted": bt.intercepted,
        "u": bt.u, "v": bt.v,
    }


def from_json(d: dict):
    try:
        return Battle(
            uid=int(d["uid"]), hex=Hex(int(d["hex"][0]), int(d["hex"][1])),
            attackers=[int(x) for x in d.get("attackers", [])], defenders=[int(x) for x in d.get("defenders", [])],
            started=int(d.get("started", 0)), hunted=bool(d.get("hunted", False)), village=bool(d.get("village", False)),
            day=int(d.get("day", 0)), morale_a=float(d.get("morale_a", 0.0)), morale_d=float(d.get("morale_d", 0.0)),
            start_a=float(d.get("start_a", 1.0)), start_d=float(d.get("start_d", 1.0)),
            pop0={int(k): int(v) for k, v in d.get("pop0", [])},
            killed={int(k): int(v) for k, v in d.get("killed", [])},
            hurt={int(k): int(v) for k, v in d.get("hurt", [])},
            days=[dict(x) for x in d.get("days", [])],
            mods_a=[list(m) for m in d.get("mods_a", [])], mods_d=[list(m) for m in d.get("mods_d", [])],
            general_a=list(d.get("general_a", ["", 0])), general_d=list(d.get("general_d", ["", 0])),
            retreat=str(d.get("retreat", "")),
            morale0_a=float(d.get("morale0_a", 0.0)), morale0_d=float(d.get("morale0_d", 0.0)),
            units0={int(k): [list(u) for u in v] for k, v in d.get("units0", [])},
            fled={int(k): int(v) for k, v in d.get("fled", [])}, intercepted=str(d.get("intercepted", "")),
            u=int(d.get("u", -1)), v=int(d.get("v", -1)),
        )
    except (KeyError, ValueError, TypeError):
        return None


COMBAT_MARK_WEEKS = 26


COMBAT_MARK_MAX = 8


REINFORCE_RADIUS = 2


# Repli apres une defaite : la bande marche (pas de teleportation) vers
# une bande amie, sinon vers une case sure et nourriciere. Pendant le
# repli elle n'obeit plus et ne peut pas etre attaquee.
RETREAT_ALLY_RANGE = 30


RETREAT_SEARCH_RADIUS = 12


RETREAT_SAFE_DIST = 16


RETREAT_MIN_SHIELD = 4


def band_quality(state: GameState, band: Band) -> float:
    """Valeur d'un combattant : prestige, savoirs, chef, troupe aguerrie."""
    tribe = state.tribes[band.tribe_id]
    q = (1.0 + tribe.prestige / 200.0) * tech.bonuses(tribe).combat
    if band.leader is not None:
        q *= chiefs.band_combat(band)
    if band.kind == "armee":
        q *= troupes.army_quality(state, band)
    return q


def band_force(state: GameState, band: Band) -> float:
    force = fighters(band) * band_quality(state, band)
    if band.kind == "armee":
        # Estimation d'une pile (units.py) : attaque, tenue, volee.
        p = units.profile(band)
        force *= p["attack"] * math.sqrt(p["defense"]) + 0.3 * p["ranged"]
    return force


def friends_of(state: GameState, tid: int) -> set:
    """Les peuples qui viennent en renfort de tid : lui-meme, ses allies, son
    pays (confederes, suzerain, tributaires : chiefdom.country) et, avec
    Villages freres, ses freres (chiefdom.kin_of)."""
    friends = {tid}
    for a, b in state.diplo.pacts:
        if tid in (a, b) and diplo.allied(state, a, b):
            friends.add(b if a == tid else a)
    # Les tributaires suivent leur suzerain a la guerre ; avec Villages
    # freres, les villages de sa civilisation viennent aussi.
    friends.update(chiefdom.vassals_of(state, tid))
    friends.update(chiefdom.kin_of(state, tid))
    # Tout le pays se soutient a la guerre : les confederes, le suzerain et
    # ses tributaires (chiefdom.country).
    friends.update(chiefdom.country(state, tid))
    return friends


def may_help(state: GameState, helper: int, tid: int, foe: int = 0, friends=None, foes=None) -> bool:
    """QUI AIDE QUI, une seule regle (le depart d'une bataille : helpers_of ;
    les renforts qui arrivent : resolve_raids ; l'apercu) : un ami de tid
    (friends_of), jamais du pays de l'ennemi `foe` ni en guerre declaree avec
    tid ; un autre peuple que tid ne vient que s'il se battrait lui-meme
    contre l'ennemi (pas en paix avec lui : un pacte, ou la diplomatie sans
    guerre declaree). foe 0 : l'ennemi n'est pas connu (une estimation).
    friends, foes : friends_of(tid) et le pays de foe, deja calcules."""
    if helper == tid:
        return True
    if helper not in (friends if friends is not None else friends_of(state, tid)):
        return False
    if guerre.declared_war(state, helper, tid):
        return False
    if not foe:
        return True
    if helper in (foes if foes is not None else chiefdom.country(state, foe) | {foe}):
        return False
    return not guerre.at_peace(state, helper, foe)


def helpers_of(state: GameState, band: Band, foe: int = 0) -> list[Band]:
    """Bandes qui viendraient en renfort : les clans soeurs obeissants et les
    bandes des peuples amis (may_help), a portee de renfort. foe : le peuple
    qu'elle combat (0 : une estimation, sans ennemi connu)."""
    out = []
    tid = band.tribe_id
    reach = bonus_of(state, tid).reinforce
    friends = friends_of(state, tid)
    foes = chiefdom.country(state, foe) | {foe} if foe else set()
    world = state.world
    pool = bands_near(state, band.position, reach) if state.band_grid is not None else state.bands.values()
    for ally in pool:
        if ally.tribe_id not in friends or ally.id == band.id or ally.population <= 0:
            continue
        if points.lieux(world, ally, band) > reach:
            continue
        if ally.tribe_id == tid and not chiefs.helps(state, ally):
            continue
        if not may_help(state, ally.tribe_id, tid, foe, friends, foes):
            continue
        out.append(ally)
    return out


def side_force(state: GameState, band: Band, foe: int = 0) -> float:
    # La bande + les bandes amies (rayon de renfort) ; foe : contre qui
    # (helpers_of). Seule la bande engagee subit les pertes.
    memo = state.force_memo
    key = (band.id, foe) if foe else band.id
    if memo is not None:
        hit = memo.get(key)
        if hit is not None:
            return hit
    force = band_force(state, band)
    for ally in helpers_of(state, band, foe):
        force += band_force(state, ally)
    if memo is not None:
        memo[key] = force
    return force


def defense_force(state: GameState, band: Band, by: int = 0) -> float:
    """Force estimee d'une bande attaquee chez elle (pour l'IA) : renforts,
    abri (terrain, palissade, pays connu) et moral ; by : qui attaque."""
    force = side_force(state, band, by)
    if band.village and band.kind != "armee":
        # Au mur : les hommes valides, et une part des femmes (WALL_WOMEN).
        force += WALL_WOMEN * population.women_force(band) * band_quality(state, band)
    cover = 1.0
    for _label, mult in cover_parts(state, band, band.position, by):
        cover *= mult
    morale, _parts = start_morale(state, band, attacker=False, h=band.position)
    return force * cover * morale / (MORALE_BASE + KIN_MORALE)


# Les cases de repli examinees par morceau (_retreat_sites_steps).
RETREAT_PER_PIECE = 16


def _retreat_sites(state: GameState, band: Band, winner: Band) -> list[Hex]:
    return systems.drive(_retreat_sites_steps(state, band, winner))


def _retreat_sites_steps(state: GameState, band: Band, winner: Band):
    # Cases candidates, meilleures d'abord : loin des autres tribus ET
    # nourricieres. Le joueur ne se replie que sur des cases explorees.
    world = state.world
    herd = _herd_ok(state, band.tribe_id)
    bonus = bonus_of(state, band.tribe_id)
    water_ok = _water_ok(state, band.tribe_id)
    player = is_human(state, band.tribe_id)
    # Seuls les etrangers assez proches peuvent changer le score d'une case.
    span = RETREAT_SEARCH_RADIUS + RETREAT_SAFE_DIST
    foes = [
        b.position
        for b in state.bands.values()
        if b.tribe_id != band.tribe_id
        and b.population > 0
        and not guerre.at_peace(state, b.tribe_id, band.tribe_id)
        and points.lieux(world, b, band) <= span
    ]
    scored: list[tuple[float, Hex]] = []
    for n, h in enumerate(points.around(world, band, RETREAT_SEARCH_RADIUS)[::2]):
        if n % RETREAT_PER_PIECE == RETREAT_PER_PIECE - 1:
            yield
        if h == band.position or enter_cost_for(world, h, water_ok) is None:
            continue
        if player and not is_explored(state, h, band.tribe_id):
            continue
        near = min((world.distance(h, f) for f in foes), default=RETREAT_SAFE_DIST)
        if near < 3 or points.lieux(world, h, winner) < 4:
            continue
        safety = min(near, RETREAT_SAFE_DIST) / RETREAT_SAFE_DIST
        food = sum(
            food_production(world, x, world.hex_season(x), herd=herd, bonus=bonus)
            for x in world.hexes_in_radius(h, 2)
        )
        scored.append((food * safety - 0.5 * points.lieux(world, band, h), h))
    scored.sort(key=lambda it: it[0], reverse=True)
    return [h for _score, h in scored[:6]]


def _retreat(state: GameState, loser: Band, winner: Band) -> bool:
    """Le vaincu part a pied vers ses soeurs, un de ses lieux, sinon une case
    sure. Rend False s'il n'a nulle part ou aller (encercle)."""
    return systems.drive(_retreat_steps(state, loser, winner))


def _retreat_steps(state: GameState, loser: Band, winner: Band):
    """_retreat en morceaux : les cases sures, puis un chemin par but."""
    loser.order = stay_order()
    loser.path = []
    loser.shield_until = state.tick_count + RETREAT_MIN_SHIELD
    allies = sorted(
        (
            b
            for b in state.bands.values()
            if b.id != loser.id
            and b.tribe_id == loser.tribe_id
            and b.population > 0
            and not b.retreating
            and points.lieux(state.world, b, winner) >= 2
            and points.lieux(state.world, b, loser) <= RETREAT_ALLY_RANGE
        ),
        key=lambda b: points.lieux(state.world, b, loser),
    )
    camps = sorted(
        (
            s.hex
            for s in sites.of_tribe(state, loser.tribe_id)
            if s.kind in ("camp", "village")
            and points.lieux(state.world, s, winner) >= 4
            and points.lieux(state.world, s, loser) <= RETREAT_ALLY_RANGE
        ),
        key=lambda h: points.lieux(state.world, h, loser),
    )
    safe = yield from _retreat_sites_steps(state, loser, winner)
    for goal in [a.position for a in allies] + camps + safe:
        yield
        yield from set_goto_steps(state, loser.id, goal)
        if loser.path:
            loser.retreating = True
            return True
    return False


def prune_fight_marks(state: GameState) -> None:
    keep = [
        m
        for m in state.fights
        if state.tick_count - m.tick < COMBAT_MARK_WEEKS
    ]
    if len(keep) > COMBAT_MARK_MAX:
        keep = keep[-COMBAT_MARK_MAX:]
    state.fights = keep


def add_fight_mark(state: GameState, mark: FightMark) -> None:
    state.fights = [m for m in state.fights if m.hex != mark.hex]
    state.fights.append(mark)
    for tid in (mark.winner_tribe, mark.loser_tribe):
        if tid in state.tribes:
            state.tribes[tid].terre["combat"] = mark.tick  # un peuple s'en souvient trois ans (arbre.situation)
    prune_fight_marks(state)


def _raid_sides(a: Band, b: Band) -> tuple[Band, Band]:
    # L'attaquant est celui qui marchait vers l'autre. A defaut
    # (rencontre fortuite) : jamais un village, plutot une troupe, sinon la
    # bande d'id le plus bas.
    a_hunts = a.order.kind is OrderKind.MARCH_TO_BAND and a.order.target_band_id == b.id
    b_hunts = b.order.kind is OrderKind.MARCH_TO_BAND and b.order.target_band_id == a.id
    if b_hunts and not a_hunts:
        return b, a
    if a_hunts:
        return a, b
    if a.village and not b.village:
        return b, a
    if b.kind == "armee" and a.kind != "armee" and not b.village:
        return b, a
    return a, b


def _raid_text(state: GameState, attacker: Band, defender: Band, winner: Band, me: int = PLAYER_TRIBE_ID, hunted: bool | None = None) -> str:
    """Le raid raconte au joueur `me` (hunted : l'attaquant etait venu
    l'attaquer ; par defaut, son ordre de marche le dit)."""

    def name(band: Band) -> str:
        tribe = state.tribes.get(band.tribe_id)
        return tribe.name if tribe else "ennemi"

    if hunted is None:
        hunted = attacker.order.kind is OrderKind.MARCH_TO_BAND
    player_won = winner.tribe_id == me
    if me not in (attacker.tribe_id, defender.tribe_id):
        return f"Un raid a été aperçu : {name(attacker)} contre {name(defender)}."
    if not hunted:
        other = defender if attacker.tribe_id == me else attacker
        result = "vous l'emportez" if player_won else "vous perdez"
        return f"Accrochage avec {name(other)} : {result}."
    if attacker.tribe_id == me:
        result = "victoire" if player_won else "échec"
        return f"Raid contre {name(defender)} : {result}."
    result = "repoussé" if player_won else "vous perdez"
    return f"Raid de {name(attacker)} contre vous : {result}."


def resolve_raids(state: GameState) -> None:
    """Combats de la semaine : deux bandes ennemies qui se RENCONTRENT
    (_meetings : a la vraie distance, plus "sur la meme case") COMMENCENT
    une bataille, qui dure des jours. Les bandes d'un camp (ou de ses
    allies) qui arrivent sur le lieu d'une bataille en cours, ou tout pres
    de ceux qui s'y battent, la rejoignent. Une bande ne livre qu'une
    bataille a la fois."""
    from collections import defaultdict
    by_hex: dict[Hex, list[Band]] = defaultdict(list)
    for band in state.bands.values():
        if band.population <= 0:
            continue
        by_hex[band.position].append(band)
    busy = {b for bt in battles(state) if not bt.outcome for b in bt.attackers + bt.defenders}
    world = state.world
    # Les renforts : sur le lieu de la bataille, ou a points.MEET de ceux qui
    # s'y battent (ils les rejoignent).
    for bt in sorted(battles(state), key=lambda b: b.uid):
        if bt.outcome:
            continue
        # Qui aide qui : la meme regle qu'au depart (may_help, contre le
        # peuple de l'autre camp).
        a_main = next((state.bands[b].tribe_id for b in bt.attackers if b in state.bands), 0)
        d_main = next((state.bands[b].tribe_id for b in bt.defenders if b in state.bands), 0)
        if not a_main or not d_main:
            continue
        a_friends, d_friends = friends_of(state, a_main), friends_of(state, d_main)
        a_foes, d_foes = chiefdom.country(state, a_main) | {a_main}, chiefdom.country(state, d_main) | {d_main}
        # Le point de la bataille (points.where) : les renforts la
        # rejoignent a trois quarts de lieu.
        ref = points.where(world, bt)
        arrived = {b.id: b for b in by_hex.get(bt.hex, [])}
        for h in world.neighbors(bt.hex):
            for b in by_hex.get(h, []):
                if not b.village and points.length(world, points.point_of(world, b), ref) <= points.MEET:
                    arrived[b.id] = b
        for band in sorted(arrived.values(), key=lambda b: b.id):
            if band.id in busy or is_shielded(state, band) or band.retreating:
                continue
            if may_help(state, band.tribe_id, a_main, d_main, a_friends, d_foes):
                side = True
            elif may_help(state, band.tribe_id, d_main, a_main, d_friends, a_foes):
                side = False
            else:
                continue
            if band.position != bt.hex:
                band.position = bt.hex
                band.fu, band.fv = ref
            join(state, bt, band, side)
            busy.add(band.id)
    # LES RENCONTRES A LA DISTANCE (points.py) : celle qui est venue attaquer
    # livre sa bataille d'abord (sinon une bande soeur toute proche la
    # livrerait a sa place), puis les autres, dans l'ordre des bandes.
    for a, foe in _meetings(state, by_hex, busy):
        # Une bande en repli (ou dans son repit) ne se bat pas : c'est ce qui
        # empeche d'attaquer plusieurs fois la meme bande.
        if a.id in busy or foe.id in busy or a.population <= 0 or foe.population <= 0:
            continue
        attacker, defender = _raid_sides(a, foe)
        h = defender.position
        if not attacker.village and (attacker.position != h or points.point_of(world, attacker) != points.point_of(world, defender)):
            # L'attaquant vient au contact : la bataille est la ou est l'autre.
            attacker.fu, attacker.fv = points.point_of(world, defender)
            attacker.position = h
        bt = start(state, attacker, defender, h, _hunts(attacker, defender))
        busy.update(bt.attackers)
        busy.update(bt.defenders)
        for me in humans(state):
            if me in (attacker.tribe_id, defender.tribe_id):
                them = defender if attacker.tribe_id == me else attacker
                other = state.tribes.get(them.tribe_id)
                note(state, LogKind.COMBAT, f"Bataille contre les {other.name if other else 'ennemis'} : le temps passe en jours.", where=h, to=me)


# Une troupe croise ceux qui passent a CROSS_REACH lieux d'elle (ce qu'on
# marche en une semaine, des deux cotes).
CROSS_REACH = 8


def _meetings(state: GameState, by_hex: dict, busy: set) -> list:
    """LES RENCONTRES de la semaine : les paires de bandes ennemies qui se
    battront. Deux bandes se rencontrent quand leurs POINTS sont a
    points.MEET ou moins (plus "dans le meme lieu") ; un village est un
    lieu : on ne le rencontre qu'en y entrant, ou en marchant sur lui. Deux
    bandes qui se sont CROISEES pendant la semaine (points.crossed) se
    rencontrent aussi quand l'une poursuivait l'autre, ou que l'une est une
    troupe (deux clans qui errent ne se cherchent pas). Les paires : celles
    ou l'on poursuit d'abord, puis par id."""
    world = state.world
    free = sorted(
        (b for b in state.bands.values() if b.population > 0 and b.id not in busy and not is_shielded(state, b)),
        key=lambda b: b.id,
    )
    ok = {b.id for b in free}
    spot = {b.id: points.point_of(world, b) for b in free}
    pairs: dict = {}

    def add(a: Band, b: Band) -> None:
        if a.id > b.id:
            a, b = b, a
        if (a.id, b.id) not in pairs and a.tribe_id != b.tribe_id and _will_fight(state, a, b):
            pairs[(a.id, b.id)] = (a, b)

    def crossing(a: Band, b: Band) -> bool:
        if a.pu < 0 and b.pu < 0:
            return False
        return points.crossed(world, points.before(world, a), spot[a.id], points.before(world, b), spot[b.id], points.MEET)

    for a in free:
        # A la fin de la semaine : tout pres l'une de l'autre ; un village
        # est un lieu (on y entre).
        for b in by_hex.get(a.position, ()):
            if b.id > a.id and b.id in ok and (a.village or b.village or points.length(world, spot[a.id], spot[b.id]) <= points.MEET):
                add(a, b)
        if not a.village:
            for h in world.neighbors(a.position):
                for b in by_hex.get(h, ()):
                    if b.id in ok and not b.village and b.id > a.id and points.length(world, spot[a.id], spot[b.id]) <= points.MEET:
                        add(a, b)
        # En chemin : celle qu'elle poursuivait.
        if a.order.kind is OrderKind.MARCH_TO_BAND:
            prey = state.bands.get(a.order.target_band_id)
            if prey is not None and prey.id in ok and prey.tribe_id != a.tribe_id:
                if not prey.village and (points.length(world, spot[a.id], spot[prey.id]) <= points.MEET or crossing(a, prey)):
                    add(a, prey)
        # Une troupe : ceux qu'elle a croises.
        if a.kind == "armee" and not a.village:
            for b in free:
                if b.id == a.id or b.village or b.tribe_id == a.tribe_id:
                    continue
                if points.lieux(world, a, b) > CROSS_REACH:
                    continue
                if crossing(a, b):
                    add(a, b)
    found = sorted(pairs.values(), key=lambda p: (not (_hunts(*p) or _hunts(p[1], p[0])), p[0].id, p[1].id))
    return found


def after_battle(state: GameState, attacker: Band, defender: Band, h: Hex, res, hunted: bool, spot=None, since: int | None = None) -> None:
    """La fin d'une bataille (_end) : le journal des joueurs, le
    prestige, les relations (diplo.on_fight ; since : la semaine ou elle a
    commence), la marque sur la carte."""
    a_t, d_t = attacker.tribe_id, defender.tribe_id
    told = [t for t in humans(state) if t in (a_t, d_t) or is_visible(state, h, t)]
    winner, loser = res.winner, res.loser
    for me in told:
        note(state, LogKind.COMBAT, _raid_text(state, attacker, defender, winner, me, hunted) + log_suffix(state, res, me), where=h, to=me)
    wt = state.tribes[winner.tribe_id]
    lt = state.tribes[loser.tribe_id]
    gain_prestige(state, wt, 10 if res.wiped else 5)
    lt.prestige = max(0, lt.prestige - (8 if res.wiped else 4))
    winner.last_raid_tick = state.tick_count
    loser.last_raid_tick = state.tick_count
    diplo.on_fight(state, a_t, d_t, winner is attacker, hunted, since)
    if winner.leader is not None:
        winner.leader.renown += RENOWN_WIPE if res.wiped else RENOWN_WIN
    if winner.order.kind is OrderKind.MARCH_TO_BAND:
        winner.order = stay_order()
        winner.path = []
    if told:
        add_fight_mark(
            state,
            FightMark(
                hex=h,
                tick=state.tick_count,
                year=state.clock.year,
                week=state.clock.week,
                winner_tribe=winner.tribe_id,
                loser_tribe=loser.tribe_id,
                winner_name=wt.name,
                loser_name=lt.name,
                winner_before=res.winner_before,
                loser_before=res.loser_before,
                winner_loss=res.winner_loss,
                loser_loss=res.loser_loss,
                loot=res.loot,
                report=res.report,
                u=spot[0] if spot else -1,
                v=spot[1] if spot else -1,
            ),
        )
    if res.building and is_human(state, loser.tribe_id):
        note(state, LogKind.COMBAT, f"Le village a perdu : {res.building}.", where=h, to=loser.tribe_id)


def _hunts(a: Band, b: Band) -> bool:
    return a.order.kind is OrderKind.MARCH_TO_BAND and a.order.target_band_id == b.id


def _will_fight(state: GameState, a: Band, b: Band) -> bool:
    """Deux bandes etrangeres sur la meme case se battent, sauf pacte
    (treve, alliance, tribut) - a moins que l'une ne soit venue attaquer."""
    if chiefdom.parleys(state, a.tribe_id, b.tribe_id):
        return False
    if diplo.hostile_intent(state, a.tribe_id, b.tribe_id):
        return True
    if guerre.needs_declaration(state, a.tribe_id, b.tribe_id) and not guerre.declared_war(state, a.tribe_id, b.tribe_id):
        # Entre peuples qui ont la diplomatie : pas de combat sans guerre.
        return False
    return _hunts(a, b) or _hunts(b, a)
