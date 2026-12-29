"""Les SITUATIONS : crises et conjonctures (spec 2026-10-02-profondeur-
epoques-situations.txt), inspirees d'EU5 (situations, catastrophes) et de
Stellaris (crises).

  CRISE : un malheur qui frappe un peuple ou une region. Une jauge de
  resolution (0 a 100) que les peuples touches font monter (leur facon de
  vivre, leurs actions) ; des etapes qui s'aggravent. Resolue : tout revient
  comme avant (ses effets s'eteignent). Ratee : des pertes durables.
  CONJONCTURE : un moment du monde qui met des peuples en concurrence. Un
  score par peuple ; a la fin, le premier gagne un prix s'ils etaient au
  moins deux.

Une situation nait d'un CONTEXTE (saison, terrain, foule, voisins, savoirs),
la part de hasard (_rand : son propre hasard, tire de la semaine et de la
situation, le meme sur chaque machine, qui ne touche pas a celui du recit)
dit seulement quand. Elle a un lieu
(centre, rayon ; ou tout un peuple ; ou la moitie du monde), des etapes aux
effets chiffres (les memes leviers que les savoirs, tech.situation_effect),
des actions (commands.py : "situation"), une duree.

Tout est dans state.situations (sauvegarde : persist) ; les effets actifs
d'un peuple sont dans Tribe.situation_effects ([id, jusqu'a], -1 : tant que
la situation dure). N'importe pas pygame.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field

from src.kora import annees, francais
from src.kora import points
from src.kora import chiefdom, chiefs, diplo, goods, places, population, production, systems, tech, villages
from src.kora.clock import WEEKS_PER_SECOND
from src.kora.log import LogKind
from src.kora.types import Hex, Season, Terrain
from src.kora.gamestate import held_hit, humans, is_human, note, screen_held
from src.kora.world import axial_to_offset, enter_cost_for, food_production, hex_distance_wrapped, local_winter_weeks
from src.kora.path import astar, astar_steps, search_limits
from src.kora.bands import (
    FORAGE_RADIUS, FULL_SHARE, PRESSURE_PER, RECOVERY, WORN, _herd_ok, _water_ok, bonus_of, can_split, costs_of, emptied, food_verdict,
    forage_hexes, forecast, forecast_steps, gain_prestige, margin_weeks, merge_plan, provisions, provisions_steps, risk_forecast,
    risk_forecast_steps, roads_of, set_goto, share_forecast,
    SPLIT_MIN_POP, max_bands_of, stock_max, tribe_band_count, unit_word,
)
from src.kora import batiments
from src.kora import guerre

MONTH = 4
YEAR = 52
CRISE = "crise"
CONJONCTURE = "conjoncture"
# Une situation finie reste dans la liste (le journal, l'ecran) ce temps-la.
KEEP_ENDED = YEAR
ALL_TERRAINS = tuple(Terrain)


def _food(mult: float, terrains=ALL_TERRAINS) -> dict:
    return {t: mult for t in terrains}


@dataclass
class Situation:
    uid: int
    sid: str
    started: int
    until: int
    center: Hex | None = None
    radius: int = 0  # 0 : tout le peuple ; -1 : une moitie du monde (data["moitie"])
    stage: int = 0
    progress: float = 0.0
    # tid -> {"score": float, "joined": tick, "acted": {action: tick}, "pop0": int}
    participants: dict = field(default_factory=dict)
    data: dict = field(default_factory=dict)
    outcome: str = ""  # "" en cours, "resolue", "ratee", "gagnee", "finie"
    ended: int = -1
    winner: int = 0


@dataclass(frozen=True)
class Action:
    id: str
    label: str
    about: str
    prestige: int = 0
    vivres: int = 0
    cooldown: int = 3 * MONTH
    progress: float = 0.0
    score: float = 0.0


class Spec:
    """Une situation : son contexte, ses etapes, ses actions, sa fin."""

    id = ""
    name = ""
    kind = CRISE
    era = None  # 0 : age tribal, 1 : age des villages, None : les deux
    icon = "crise"
    about = ""
    goal = ""  # comment on en sort (crise) ou comment on gagne (conjoncture)
    fail = ""  # ce que coute une crise ratee
    stages: tuple = ()  # (nom, recit, effets)
    actions: tuple = ()
    months = 12
    cooldown = 4 * YEAR
    natural = 0.0  # jauge gagnee chaque mois sans rien faire (une crise s'use)
    risk_every = 2 * YEAR  # le risque au journal : pas plus souvent (_risks)

    # --- a definir -------------------------------------------------------------
    def candidates(self, state) -> list:
        """Les situations qui pourraient naitre : [(centre, rayon, peuples, data)]."""
        return []

    def chance(self, state) -> float:
        return 0.3

    def month(self, state, inst) -> None:
        """Le mois de la situation : jauge, score, effets directs."""

    def end(self, state, inst) -> None:
        """La fin (inst.outcome est connu)."""

    def risk(self, state, tid: int) -> str:
        """Une crise qui menace ce peuple : ce qui la fait venir et comment
        l'eviter ("" : rien). Les conjonctures ne previennent pas."""
        return ""

    # --- communs ---------------------------------------------------------------
    def effect_id(self, stage: int) -> str:
        return f"sit:{self.id}:{stage}"

    def stage_name(self, inst) -> str:
        return self.stages[min(inst.stage, len(self.stages) - 1)][0] if self.stages else ""

    def stage_text(self, inst) -> str:
        return self.stages[min(inst.stage, len(self.stages) - 1)][1] if self.stages else ""


# --- outils ---------------------------------------------------------------------


def _rand(state, *keys) -> float:
    """Le hasard des situations : tire de la semaine et de ces cles (une
    chaine -> SHA-512 : le meme sur chaque machine, quelle que soit la graine
    de hachage), sans toucher au hasard du recit (state.story_rng)."""
    import random

    return random.Random("kora-situation:" + str(state.tick_count) + ":" + ":".join(str(k) for k in keys)).random()


def _alive(state, tid: int) -> bool:
    return any(b.tribe_id == tid and b.population > 0 for b in state.bands.values())


def _bands(state, tid: int, village=None):
    out = [b for b in state.bands.values() if b.tribe_id == tid and b.population > 0 and b.kind != "armee"]
    if village is True:
        out = [b for b in out if b.village]
    elif village is False:
        out = [b for b in out if not b.village]
    return sorted(out, key=lambda b: b.id)


def _has_village(state, tid: int) -> bool:
    return any(s.kind == "village" and s.tribe_id == tid for s in state.sites.values())


def _era_of(state, tid: int) -> int:
    return 1 if _has_village(state, tid) else 0


def in_zone(state, inst, h) -> bool:
    if inst.radius == 0:
        return True
    if inst.radius < 0:
        _col, row = axial_to_offset(state.world.canonicalize(h) or h)
        north = row < state.world.height // 2
        return north == (inst.data.get("moitie") == "nord")
    return inst.center is not None and state.world.distance(h, inst.center) <= inst.radius


def zone_bands(state, inst, tid: int, village=None) -> list:
    return [b for b in _bands(state, tid, village) if in_zone(state, inst, b.position)]


def _note(state, tid: int, kind, text: str, where=None, detail: str = "") -> None:
    if is_human(state, tid):
        note(state, kind, text, where, to=tid, detail=detail)


def _deaths(state, bands, share: float, why: int) -> int:
    """La part de ces gens qui meurt ; why : de quoi (population.SICK...)."""
    lost = 0
    for b in bands:
        n = min(b.population - 1, max(1, round(b.population * share))) if b.population > 4 else 0
        lost += population.kill(b, n, why=why)
    return lost


def _pay_vivres(state, tid: int, amount: float, bands=None) -> bool:
    bands = bands if bands is not None else _bands(state, tid)
    have = sum(max(0.0, b.stock - b.population) for b in bands)
    if have < amount:
        return False
    left = amount
    for b in sorted(bands, key=lambda b: -b.stock):
        take = min(left, max(0.0, b.stock - b.population))
        b.stock -= take
        left -= take
        if left <= 0:
            break
    return True


def _season(state) -> Season:
    return state.clock.season()


def _mean_weeks(bands) -> float:
    pop = sum(b.population for b in bands)
    return sum(b.stock for b in bands) / max(1, pop)


# --- AGE TRIBAL -------------------------------------------------------------------


class Disette(Spec):
    id = "disette"
    goal = "Refaire des réserves : la jauge monte quand il y a plus de deux semaines de vivres, et vite à la belle saison."
    fail = "Ratée : encore des morts de faim, prestige -10."
    name = "La disette"
    kind = CRISE
    icon = "famine"
    # Vrai en toute saison (2026-12-02, le testeur la lisait au printemps :
    # "Il faut tenir jusqu'au printemps").
    about = "La collecte ne nourrit plus les bandes et les réserves fondent : il faut des vivres, ou moins de bouches au même endroit."
    risk_every = YEAR
    stages = (
        ("Les ventres creux", "On mange moins, on fait moins d'enfants ; les clans grondent.", {"births": 0.6, "loyalty": -3}),
        ("La faim", "Les plus faibles meurent. Les clans regardent vers ceux qui ont encore de quoi.", {"births": 0.3, "loyalty": -6}),
    )
    actions = (
        Action("rationner", "Rationner", "Chaque bouche reçoit moins : on tient plus longtemps, mais les clans le prennent mal.", progress=20, cooldown=3 * MONTH),
        Action("battue", "Grande battue", "Tous les chasseurs ensemble, pour remplir les caches.", prestige=10, progress=15, cooldown=4 * MONTH),
        Action("partager", "Partager entre clans", "Les vivres des mieux lotis vont aux affamés.", progress=10, cooldown=6 * MONTH),
    )
    months = 12
    cooldown = 6 * YEAR
    natural = 0.0

    def candidates(self, state):
        if _season(state) not in (Season.HIVER, Season.PRINTEMPS):
            return []
        out = []
        for tid in sorted(state.tribes):
            bands = _bands(state, tid, village=False)
            pop = sum(b.population for b in bands)
            if pop < 30:
                continue
            # Une vraie famine : la moitie du peuple a eu faim ces deux derniers
            # mois, et plus rien en reserve.
            hungry = sum(b.population for b in bands if state.tick_count - b.famine_tick <= 2 * MONTH)
            if hungry * 2 >= pop and _mean_weeks(bands) < 1.0:
                out.append((None, 0, [tid], {}))
        return out

    def chance(self, state):
        return 0.25

    def month(self, state, inst):
        tid = next(iter(inst.participants))
        bands = _bands(state, tid, village=False)
        weeks = _mean_weeks(bands)
        gain = max(-5.0, min(25.0, (weeks - 2.0) * 9.0))
        if _season(state) in (Season.ETE, Season.AUTOMNE):
            gain += 12.0
        inst.progress += gain
        months = (state.tick_count - inst.started) // MONTH
        if inst.stage == 0 and months >= 2 and inst.progress < 30:
            inst.stage = 1
            _note(state, tid, LogKind.SURVIE, "La disette s'aggrave : la faim tue.")
        if inst.stage >= 1:
            lost = _deaths(state, bands, 0.02, population.STARVED)
            if lost:
                _note(state, tid, LogKind.SURVIE, f"La faim : {francais.nombre(lost, 'mort')} ce mois-ci.")

    def act(self, state, inst, tid, action):
        if action == "rationner":
            for b in _bands(state, tid):
                b.loyalty = max(0.0, b.loyalty - 3.0)
        elif action == "battue":
            for b in _bands(state, tid, village=False):
                b.stock += b.population * 2.5
        elif action == "partager":
            bands = _bands(state, tid)
            total = sum(b.stock for b in bands)
            pop = sum(b.population for b in bands)
            for b in bands:
                b.stock = total * b.population / max(1, pop)

    def end(self, state, inst):
        tid = next(iter(inst.participants))
        if inst.outcome == "ratee":
            lost = _deaths(state, _bands(state, tid), 0.05, population.STARVED)
            tribe = state.tribes.get(tid)
            if tribe is not None:
                tribe.prestige = max(0, tribe.prestige - 10)
            _note(state, tid, LogKind.SURVIE, f"La disette laisse des traces : {francais.nombre(lost, 'mort')} de plus, prestige -10.")


class MalQuiCourt(Spec):
    id = "mal"
    goal = "Le mal s'use seul, lentement ; isoler les malades, les rites et la fuite le font reculer plus vite."
    fail = "Ratée : le mal emporte encore des clans entiers."
    name = "Le mal qui court"
    kind = CRISE
    icon = "epidemie"
    about = "Une fièvre passe de bande en bande. Elle prend ceux qui vivent serrés, et voyage avec eux."
    stages = (
        ("Les premiers malades", "Des enfants toussent, des anciens ne se lèvent plus.", {"learn": 0.9}),
        ("L'épidémie", "Le mal est partout dans le pays. On n'ose plus se réunir.", {"learn": 0.8, "births": 0.6}),
        ("Le reflux", "Ceux qui ont survécu ne tombent plus malades. Le mal recule.", {"births": 0.8}),
    )
    actions = (
        Action("isoler", "Isoler les malades", "Les malades vivent à part ; les bandes ne se réunissent plus un temps.", progress=20, cooldown=3 * MONTH),
        Action("rites", "Rites de guérison", "Les anciens connaissent des plantes, des chants.", prestige=8, progress=15, cooldown=3 * MONTH),
        Action("fuir", "Fuir le mal", "Les bandes saines s'éloignent du lieu du mal.", progress=8, cooldown=4 * MONTH),
    )
    months = 12
    cooldown = 4 * YEAR
    natural = 4.0

    def candidates(self, state):
        return systems.drive(self.candidates_steps(state))

    def candidates_steps(self, state):
        """candidates en morceaux (monthly_steps) : chaque grosse bande et
        ses voisines (toutes les bandes du monde : 20 ms d'une traite sur
        une partie de l'an 48)."""
        if _season(state) not in (Season.ETE, Season.AUTOMNE):
            return []
        out = []
        bands = [b for b in state.bands.values() if b.population >= 90 and b.kind != "armee"]
        for b in sorted(bands, key=lambda b: b.id):
            yield
            near = [o for o in state.bands.values() if o.id != b.id and o.population > 0 and points.lieux(state.world, o, b) <= 3]
            if near:
                tids = sorted({b.tribe_id} | {o.tribe_id for o in near})
                out.append((b.position, 8, tids, {}))
        # Tous les foyers possibles : monthly prend le premier qui n'est pas
        # au repos (avant : le premier seul ; au repos, plus rien au monde).
        return out

    def chance(self, state):
        return 0.12

    def month(self, state, inst):
        # Le mal s'etend aux bandes voisines (de tous les peuples).
        world = state.world
        sick = [b for t in inst.participants for b in zone_bands(state, inst, t)]
        if inst.radius < 16:
            for o in sorted(state.bands.values(), key=lambda b: b.id):
                if o.population <= 0 or o.kind == "armee" or o.tribe_id in inst.participants:
                    continue
                if any(points.lieux(world, o, s) <= 4 for s in sick) and _rand(state, inst.uid, "mal", o.id) < 0.5:
                    join(state, inst, o.tribe_id)
                    inst.radius = min(16, inst.radius + 2)
        share = {0: 0.02, 1: 0.04, 2: 0.01}[min(inst.stage, 2)]
        for t in sorted(inst.participants):
            lost = _deaths(state, zone_bands(state, inst, t), share, population.SICK)
            if lost:
                _note(state, t, LogKind.SURVIE, f"Le mal qui court : {francais.nombre(lost, 'mort')}.")
        months = (state.tick_count - inst.started) // MONTH
        if inst.stage == 0 and months >= 2:
            inst.stage = 1
        if inst.stage == 1 and inst.progress >= 55:
            inst.stage = 2

    def act(self, state, inst, tid, action):
        tribe = state.tribes.get(tid)
        if action == "isoler" and tribe is not None:
            tribe.flags["isoles"] = state.tick_count + 3 * MONTH
        elif action == "rites" and _rand(state, inst.uid, "rites", tid) < 0.5:
            inst.progress += 10
        elif action == "fuir":
            # « Les bandes saines s'éloignent » : le lieu le plus loin du mal ou
            # un chemin mene (2026-12-08, cinquieme tour : le plus loin seul
            # etait parfois sans chemin, et la bande restait en silence).
            for b in zone_bands(state, inst, tid, village=False):
                for spot in _away_all(state, b.position, inst.center, 8)[:4]:
                    if set_goto(state, b.id, spot, max_nodes=300, max_cost=600):
                        break

    def end(self, state, inst):
        if inst.outcome == "ratee":
            for tid in sorted(inst.participants):
                lost = _deaths(state, _bands(state, tid), 0.04, population.SICK)
                _note(state, tid, LogKind.SURVIE, f"Le mal n'a pas été arrêté à temps : {francais.nombre(lost, 'mort')} de plus.")


def _away(state, h, center, dist):
    """Une case praticable a `dist` cases, a l'oppose de `center`."""
    spots = _away_all(state, h, center, dist)
    return spots[0] if spots else None


def _away_all(state, h, center, dist) -> list:
    """Les cases praticables a `dist` cases, de la plus loin de `center` a la
    plus proche (a egalite, dans l'ordre du disque)."""
    world = state.world
    out = []
    for c in world.hexes_in_radius(h, dist)[::3]:
        if enter_cost_for(world, c, False) is None:
            continue
        d = world.distance(c, center) if center is not None else 0
        out.append((-d, len(out), c))
    out.sort(key=lambda x: x[:2])
    return [x[2] for x in out]


class GibierEpuise(Spec):
    id = "gibier"
    goal = "Quitter le pays épuisé : la jauge monte avec la part des bandes qui chassent ailleurs, et quand la terre se refait."
    fail = "Ratée : la chasse rapporte moins pendant 2 ans, prestige -5."
    name = "Le gibier s'épuise"
    kind = CRISE
    era = 0
    icon = "cerf"
    about = "On a trop chassé, trop cueilli au même endroit : le pays ne nourrit plus. Il faut laisser la terre se refaire."
    stages = (
        ("Le pays maigrit", "Les pièges restent vides, les baies se font rares.", {"food": _food(0.85)}),
        ("La terre est vide", "Plus rien autour des camps : il faut partir ou mourir.", {"food": _food(0.7)}),
    )
    actions = (
        Action("laisser", "Laisser la terre", "Les bandes partent chasser plus loin et ne reviennent qu'au printemps.", progress=15, cooldown=6 * MONTH),
        Action("rites", "Rites du gibier", "On demande pardon aux bêtes ; on promet de ne plus tuer les mères.", prestige=6, progress=12, cooldown=4 * MONTH),
    )
    months = 18
    cooldown = 5 * YEAR
    natural = 4.0

    def candidates(self, state):
        out = []
        for tid in sorted(state.tribes):
            if _has_village(state, tid):
                continue
            heart = chiefs.chief_band(state, tid)
            if heart is None or heart.village:
                continue
            hexes = state.world.hexes_in_radius(heart.position, 5)
            mean = sum(state.world.exhaustion(h) for h in hexes) / max(1, len(hexes))
            # Une mauvaise annee, le gibier manque plus vite (annees).
            if mean < (0.86 if annees.bad(state, heart.position) else 0.78):
                out.append((heart.position, 9, [tid], {"mean": round(mean, 3)}))
        return out

    def chance(self, state):
        return 0.3

    def month(self, state, inst):
        tid = next(iter(inst.participants))
        bands = _bands(state, tid, village=False)
        inside = [b for b in bands if in_zone(state, inst, b.position)]
        out_share = 1.0 - len(inside) / max(1, len(bands))
        inst.progress += 25.0 * out_share
        hexes = state.world.hexes_in_radius(inst.center, 5)
        mean = sum(state.world.exhaustion(h) for h in hexes) / max(1, len(hexes))
        if mean > max(0.85, inst.data.get("mean", 0.7) + 0.1):
            # La terre s'est refaite.
            inst.progress += 15
        months = (state.tick_count - inst.started) // MONTH
        if inst.stage == 0 and months >= 3 and inst.progress < 35:
            inst.stage = 1
            _note(state, tid, LogKind.SURVIE, "La terre est vide : partez chasser ailleurs.", inst.center)

    def act(self, state, inst, tid, action):
        if action == "laisser":
            tribe = state.tribes.get(tid)
            if tribe is not None:
                tribe.prestige = max(0, tribe.prestige - 2)

    def end(self, state, inst):
        if inst.outcome == "ratee":
            for tid in sorted(inst.participants):
                tribe = state.tribes[tid]
                tribe.prestige = max(0, tribe.prestige - 5)
                grant_effect(tribe, "sit:gibier:maigre", state.tick_count + 2 * YEAR)
                _note(state, tid, LogKind.SURVIE, "Le pays est resté vide : la chasse rapporte moins (2 ans), prestige -5.")


class GrandHiver(Spec):
    id = "grand_hiver"
    goal = "Tenir : le ciel s'éclaircit après l'hiver sans fin. Les vallées, les abris et les réserves sauvent."
    fail = "Celui qui perd le moins de monde en sort grandi."
    name = "Le grand hiver"
    kind = CRISE
    icon = "froid"
    about = "Le ciel s'est voilé : une montagne a craché sa cendre très loin. L'hiver sera long, pour tous les peuples de cette moitié du monde."
    stages = (
        ("Le ciel voilé", "Le soleil est pâle ; l'automne est froid, les baies ne mûrissent pas.", {"food": _food(0.85)}),
        ("L'hiver sans fin", "La neige ne part plus. Seuls les abris, les réserves et les vallées sauvent.", {"food": _food(0.75), "winter_famine": 1.5}),
        ("Le ciel s'éclaircit", "Le soleil revient, la terre se réveille lentement.", {"food": _food(0.9)}),
    )
    actions = (
        Action("terrer", "Se terrer dans les vallées", "Les bandes descendent dans les vallées abritées, près des feux.", progress=15, cooldown=12 * MONTH),
        Action("fumer", "Fumer et sécher", "Tout ce qui se chasse est fumé et caché : on tiendra.", progress=10, cooldown=6 * MONTH),
    )
    months = 18
    cooldown = 25 * YEAR
    natural = 5.0

    def candidates(self, state):
        if state.clock.week not in range(34, 40) or state.clock.year < 4:
            return []
        half = "nord" if _rand(state, self.id, "moitie") < 0.5 else "sud"
        return [(None, -1, None, {"moitie": half})]

    def chance(self, state):
        return 1.0 / 30.0

    def start(self, state, inst):
        for tid in sorted(state.tribes):
            if any(in_zone(state, inst, b.position) for b in _bands(state, tid)):
                join(state, inst, tid)

    def month(self, state, inst):
        months = (state.tick_count - inst.started) // MONTH
        if inst.stage == 0 and _season(state) is Season.HIVER:
            inst.stage = 1
        if inst.stage == 1 and months >= 10:
            inst.stage = 2
        if inst.stage == 2:
            inst.progress += 15

    def act(self, state, inst, tid, action):
        until = state.tick_count + 6 * MONTH
        if action == "terrer":
            grant_effect(state.tribes[tid], "sit:grand_hiver:abri", until)
        elif action == "fumer":
            grant_effect(state.tribes[tid], "sit:grand_hiver:fume", until)

    def end(self, state, inst):
        # Ceux qui ont le mieux tenu : un peu de prestige (on raconte leur hiver).
        losses = {}
        for tid, p in inst.participants.items():
            now = sum(b.population for b in _bands(state, tid))
            losses[tid] = 1.0 - now / max(1, p.get("pop0", now))
        if len(losses) >= 2:
            best = min(sorted(losses), key=lambda t: losses[t])
            tribe = state.tribes.get(best)
            if tribe is not None:
                # Tout prestige gagne passe par gain_prestige (ses bonus).
                got = gain_prestige(state, tribe, 5)
                for t in inst.participants:
                    _note(state, t, LogKind.DECOUVERTE, f"Le grand hiver est fini. Les {tribe.name} sont ceux qui l'ont le mieux traversé (prestige +{got}).")


PASSAGE_MEAT = 300.0


class GrandPassage(Spec):
    id = "passage"
    goal = "Avoir le plus de chasseurs dans le couloir des troupeaux, mois après mois : il avance, il faut le suivre."
    name = "Le grand passage"
    kind = CONJONCTURE
    era = 0
    icon = "bison"
    about = "Les grands troupeaux traversent la plaine. Qui chassera le plus avant qu'ils ne soient passés ?"
    stages = (("Le passage", "Le sol tremble sous les sabots ; les chasseurs de plusieurs peuples sont là.", {}),)
    actions = (
        Action("battue", "Battue au passage", "Rabattre les bêtes vers les pièges : beaucoup de viande, d'un coup.", prestige=5, score=0.3, cooldown=MONTH),
        Action("partager", "Partager la chasse", "Laisser les autres chasser aussi : ils s'en souviendront.", score=-0.1, cooldown=3 * MONTH),
    )
    months = 3
    cooldown = 3 * YEAR

    def candidates(self, state):
        if state.clock.week not in (10, 11, 12, 36, 37, 38):
            return []
        world = state.world
        out = []
        for b in sorted(state.bands.values(), key=lambda b: b.id):
            if b.population <= 0 or world.terrain(b.position) not in (Terrain.STEPPE, Terrain.PLAINE):
                continue
            tids = sorted({o.tribe_id for o in state.bands.values() if o.population > 0 and not o.village and points.lieux(world, o, b) <= 18})
            if len(tids) >= 2 and not any(_has_village(state, t) for t in tids[:1]):
                dirs = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, -1), (-1, 1))
                dq, dr = dirs[int(_rand(state, self.id, "dir", b.id) * len(dirs)) % len(dirs)]
                out.append((b.position, 6, tids, {"dq": dq, "dr": dr}))
        # Tous les lieux possibles : monthly prend le premier qui n'est pas au
        # repos (avant : le premier seul).
        return out

    def chance(self, state):
        return 0.2

    def month(self, state, inst):
        # Le passage avance.
        c = inst.center
        inst.center = Hex(c.q + 4 * inst.data.get("dq", 1), c.r + 4 * inst.data.get("dr", 0))
        inst.center = state.world.canonicalize(inst.center) or c
        present = []
        hunters = []
        for tid in sorted(inst.participants):
            bands = [b for b in zone_bands(state, inst, tid, village=False) if b.order.kind.value != "march_to_band"]
            inst.participants[tid]["score"] += sum(b.population for b in bands)
            hunters.extend(bands)
            if bands:
                present.append(tid)
        # Un troupeau ne nourrit qu'un nombre fini de chasseurs : la viande du
        # mois se partage entre les bandes qui chassent dans le couloir.
        total = sum(b.population for b in hunters)
        for b in hunters:
            b.stock += PASSAGE_MEAT * b.population / max(1, total)
        for i, a in enumerate(present):
            for b in present[i + 1:]:
                diplo.add_mod(state, a, b, "passage", -2)

    def act(self, state, inst, tid, action):
        p = inst.participants[tid]
        if action == "battue":
            p["score"] = p["score"] * 1.3 + 20
        elif action == "partager":
            p["score"] *= 0.9
            for other in inst.participants:
                if other != tid:
                    diplo.add_mod(state, tid, other, "chasse_partagee", 8, actor=tid)

    def end(self, state, inst):
        win = inst.winner
        if not win:
            return
        tribe = state.tribes[win]
        gain_prestige(state, tribe, 8)
        grant_effect(tribe, "sit:passage:prix", state.tick_count + 5 * YEAR)
        for t in inst.participants:
            _note(state, t, LogKind.DECOUVERTE, f"Le grand passage est fini : les {tribe.name} ont été les meilleurs chasseurs (Maîtres de la chasse, 5 ans).")


class Rassemblement(Spec):
    id = "rassemblement"
    goal = "Venir nombreux près des grands feux, offrir, raconter : le plus grand hôte l'emporte."
    name = "Le rassemblement des clans"
    kind = CONJONCTURE
    era = 0
    icon = "feu"
    about = "À la fin de l'été, les peuples voisins se retrouvent autour des grands feux : on échange, on se marie, on raconte."
    stages = (("Les grands feux", "Les bandes arrivent de partout ; chacun veut être celui qu'on écoute.", {}),)
    actions = (
        Action("presents", "Offrir des présents", "Viande séchée, peaux, colliers : celui qui donne le plus est le plus grand.", vivres=100, score=20, cooldown=MONTH),
        Action("recits", "Danses et récits", "Vos conteurs font revivre les ancêtres devant tous.", prestige=4, score=12, cooldown=MONTH),
    )
    months = 2
    cooldown = 3 * YEAR

    def candidates(self, state):
        if state.clock.week not in range(30, 34):
            return []
        out = []
        for tid in sorted(state.tribes):
            if not _alive(state, tid) or _has_village(state, tid):
                continue
            friends = [o for o in diplo.contacts_of(state, tid) if guerre.at_peace(state, tid, o) and _alive(state, o)]
            if len(friends) >= 2:
                bands = _bands(state, tid, village=False)
                if bands:
                    host = max(bands, key=lambda b: (b.population, -b.id))
                    near = [t for t in friends if any(points.lieux(state.world, b, host) <= 25 for b in _bands(state, t))]
                    if len(near) >= 2:
                        out.append((host.position, 10, sorted([tid] + near), {}))
        # Tous les hotes possibles : monthly prend le premier qui n'est pas au
        # repos (avant : le premier seul).
        return out

    def chance(self, state):
        return 0.4

    def month(self, state, inst):
        for tid in sorted(inst.participants):
            inst.participants[tid]["score"] += sum(b.population for b in zone_bands(state, inst, tid)) / 10.0

    def end(self, state, inst):
        win = inst.winner
        tids = sorted(inst.participants)
        for i, a in enumerate(tids):
            for b in tids[i + 1:]:
                diplo.add_mod(state, a, b, "rassemblement", 15 if win in (a, b) else 5)
        if not win:
            return
        tribe = state.tribes[win]
        grant_effect(tribe, "sit:rassemblement:prix", state.tick_count + 3 * YEAR)
        for t in tids:
            _note(state, t, LogKind.POLITIQUE, f"Fin du rassemblement : les {tribe.name} en ont été les hôtes (relations, mariages et savoirs qui passent mieux, 3 ans).")


# --- AGE DES VILLAGES ---------------------------------------------------------------


def _villages(state, tid=None):
    out = [s for s in state.sites.values() if s.kind == "village" and (tid is None or s.tribe_id == tid)]
    return sorted(out, key=lambda s: s.id)


def _villages_by_people(state) -> dict:
    """Les villages de chaque peuple (une seule lecture des lieux : les
    conjonctures qui cherchent TOUS leurs groupes possibles)."""
    out: dict = {}
    for s in _villages(state):
        out.setdefault(s.tribe_id, []).append(s)
    return out


def _villages_near(state, by: dict, tid: int, peoples, reach: int) -> list:
    """Les peuples (parmi `peoples`) qui ont un village a `reach` lieues ou
    moins d'un village de `tid`."""
    mine = by.get(tid, [])
    return [t for t in peoples if t != tid and any(points.lieux(state.world, a, b) <= reach for a in mine for b in by.get(t, []))]


def _village_band(state, site):
    return places.band_of(state, site)


class Rouille(Spec):
    id = "rouille"
    goal = "Brûler, changer de semences, prier : la rouille recule peu à peu d'elle-même."
    fail = "Ratée : des sols usés, qui s'épuisent plus vite (5 ans)."
    name = "La rouille des blés"
    kind = CRISE
    era = 1
    icon = "ble"
    about = "Les épis se couvrent de taches rousses. Le mal saute de champ en champ, de village en village."
    stages = (
        ("Les épis tachés", "Un champ sur deux est touché ; la récolte sera maigre.", {"field_yield": 0.5}),
        ("Les champs perdus", "Le mal a tout pris : il faudra des semences saines.", {"field_yield": 0.35}),
    )
    actions = (
        Action("bruler", "Brûler les champs malades", "On perd la récolte de l'année, mais le mal brûle avec.", progress=35, cooldown=12 * MONTH),
        Action("semences", "Changer de semences", "Acheter des graines saines aux voisins.", vivres=150, progress=25, cooldown=6 * MONTH),
        Action("prier", "Prier les ancêtres", "Des offrandes au bord des champs.", prestige=6, progress=10, cooldown=4 * MONTH),
    )
    months = 18
    cooldown = 3 * YEAR
    natural = 3.0

    def candidates(self, state):
        if not 14 <= state.clock.week <= 26:
            return []
        out = []
        for site in _villages(state):
            tribe = state.tribes.get(site.tribe_id)
            if tribe is None or "jachere" in tribe.knowledge:
                continue
            # La rouille aime l'humide : jamais une annee seche (annees), qui
            # a deja pris sa part de la recolte.
            if len(site.data.fields) >= 4 and not annees.dry(state, site.hex):
                out.append((site.hex, 10, [site.tribe_id], {"site": site.id}))
        return out

    def chance(self, state):
        return 0.05

    def start(self, state, inst):
        for site in _villages(state):
            if in_zone(state, inst, site.hex):
                join(state, inst, site.tribe_id)

    def month(self, state, inst):
        if inst.radius < 22:
            for site in _villages(state):
                if site.tribe_id in inst.participants:
                    continue
                if points.lieux(state.world, site, inst.center) <= inst.radius + 6 and _rand(state, inst.uid, "rouille", site.id) < 0.35:
                    join(state, inst, site.tribe_id)
                    inst.radius += 3
        months = (state.tick_count - inst.started) // MONTH
        if inst.stage == 0 and months >= 3 and inst.progress < 30:
            inst.stage = 1

    def act(self, state, inst, tid, action):
        if action == "bruler":
            for b in zone_bands(state, inst, tid, village=True):
                b.stock *= 0.8

    def end(self, state, inst):
        if inst.outcome == "ratee":
            for tid in inst.participants:
                grant_effect(state.tribes[tid], "sit:rouille:sol", state.tick_count + 5 * YEAR)
                _note(state, tid, LogKind.SURVIE, "La rouille a usé les sols : ils s'épuiseront plus vite (5 ans).")


class MalDesBetes(Spec):
    id = "mal_betes"
    goal = "Fermer les routes, abattre les bêtes malades : le mal ne vit que s'il voyage."
    fail = "Ratée : des troupeaux décimés, les villages mangent moins (3 ans)."
    name = "Le mal des bêtes"
    kind = CRISE
    era = 1
    icon = "boeuf"
    about = "Le mal est venu des enclos : les bêtes toussent, puis les gens. Il voyage avec les porteurs, de village en village."
    stages = (
        ("Les enclos malades", "Les bêtes meurent ; les enfants qui les gardent aussi.", {"stability": -10, "village_food": 0.9}),
        ("La fièvre des villages", "Les morts se comptent chaque semaine ; on accuse les étrangers.", {"stability": -15, "village_food": 0.85, "births": 0.6}),
    )
    actions = (
        Action("routes", "Fermer les routes", "Plus de porteurs, plus d'étrangers : le mal ne viendra plus d'ailleurs.", progress=30, cooldown=6 * MONTH),
        Action("abattre", "Abattre les bêtes malades", "On perd des bêtes, mais le mal n'a plus où vivre.", progress=25, cooldown=12 * MONTH),
        Action("rites", "Rites de purification", "On brûle des herbes, on chante autour des enclos.", prestige=6, progress=10, cooldown=4 * MONTH),
    )
    months = 15
    cooldown = 4 * YEAR
    natural = 3.0

    def candidates(self, state):
        out = []
        for site in _villages(state):
            band = _village_band(state, site)
            if band is not None and band.population >= 110 and places.has(site, "enclos"):
                out.append((site.hex, 6, [site.tribe_id], {"site": site.id}))
        return out

    def chance(self, state):
        return 0.015

    def month(self, state, inst):
        # Le mal voyage avec les routes commerciales.
        for tid in sorted(inst.participants):
            for r in goods.routes_of(state, tid):
                other = r.importer if r.exporter == tid else r.exporter
                if other not in inst.participants and r.units > 0 and _rand(state, inst.uid, "betes", other) < 0.4:
                    join(state, inst, other)
                    _note(state, other, LogKind.SURVIE, "Le mal des bêtes arrive avec les porteurs.")
        for tid in sorted(inst.participants):
            lost = _deaths(state, _bands(state, tid, village=True), 0.02 if inst.stage == 0 else 0.035, population.SICK)
            if lost:
                _note(state, tid, LogKind.SURVIE, f"Le mal des bêtes : {francais.nombre(lost, 'mort')} dans vos villages.")
        months = (state.tick_count - inst.started) // MONTH
        if inst.stage == 0 and months >= 3 and inst.progress < 35:
            inst.stage = 1

    def act(self, state, inst, tid, action):
        if action == "routes":
            for r in list(goods.routes_of(state, tid)):
                goods.close_route(state, tid, r)
        elif action == "abattre":
            grant_effect(state.tribes[tid], "sit:mal_betes:abattage", state.tick_count + YEAR)

    def end(self, state, inst):
        if inst.outcome == "ratee":
            for tid in inst.participants:
                grant_effect(state.tribes[tid], "sit:mal_betes:troupeaux", state.tick_count + 3 * YEAR)
                _note(state, tid, LogKind.SURVIE, "La moitié des bêtes est morte : les villages mangeront moins (3 ans).")


class Crue(Spec):
    id = "crue"
    goal = "Relever les digues, rebâtir plus haut : l'eau finit toujours par redescendre."
    fail = "Ratée : des champs envasés, la récolte baisse (2 ans)."
    name = "La crue"
    kind = CRISE
    era = 1
    icon = "inondation"
    about = "La rivière est sortie de son lit. Les champs sont sous l'eau, les greniers mouillés."
    stages = (("Les eaux hautes", "Les champs noyés, les maisons basses détruites.", {"field_yield": 0.6, "stability": -8}),)
    actions = (
        Action("digues", "Relever les digues", "Des talus de terre et de pieux le long de l'eau.", vivres=120, progress=30, cooldown=3 * MONTH),
        Action("hauteurs", "Rebâtir sur les hauteurs", "Les maisons montent sur la colline ; on garde les champs en bas.", prestige=5, progress=20, cooldown=6 * MONTH),
    )
    months = 8
    cooldown = 4 * YEAR
    natural = 6.0

    def candidates(self, state):
        if not 4 <= state.clock.week <= 12:
            return []
        out = []
        for site in _villages(state):
            # Pas de crue une annee seche (annees).
            if state.world.terrain(site.hex) in (Terrain.VALLEE, Terrain.COTE) and not annees.dry(state, site.hex):
                out.append((site.hex, 4, [site.tribe_id], {"site": site.id}))
        return out

    def chance(self, state):
        return 0.04

    def start(self, state, inst):
        for site in _villages(state):
            if in_zone(state, inst, site.hex):
                join(state, inst, site.tribe_id)
                band = _village_band(state, site)
                if band is not None:
                    band.stock *= 0.7

    def end(self, state, inst):
        if inst.outcome == "ratee":
            for tid in inst.participants:
                grant_effect(state.tribes[tid], "sit:crue:boue", state.tick_count + 2 * YEAR)


class GrandsTravaux(Spec):
    id = "travaux"
    goal = "Élever le grand monument dans ses villages (écran du village, Bâtiments), étape après étape : le peuple qui a le plus d'étapes à la fin l'emporte."
    name = "Les grands travaux"
    kind = CONJONCTURE
    era = 1
    icon = "dolmen"
    about = "Les peuples voisins élèvent chacun un grand monument à leurs ancêtres. Le plus haut dira qui est le plus grand peuple : les monuments des autres seront abattus."
    stages = (("Les pierres se dressent", "On traîne des blocs sur des rondins ; chaque village veut son tertre.", {}),)
    actions = (
        Action("corvee", "Corvée des clans", "Tous les bras du peuple au chantier : chaque monument en cours avance d'un mois.", prestige=6, cooldown=4 * MONTH),
        Action("fete", "Fête des bâtisseurs", "Un festin au pied du monument : les voisins y viennent et vous regardent autrement.", vivres=150, cooldown=6 * MONTH),
    )
    months = 6 * 12
    cooldown = 15 * YEAR

    def candidates(self, state):
        return systems.drive(self.candidates_steps(state))

    def candidates_steps(self, state):
        """candidates en morceaux (monthly_steps) : un peuple a la fois."""
        if not 17 <= state.clock.week <= 20:
            return []
        peoples = sorted({
            s.tribe_id for s in _villages(state)
            if "ancetres" in state.tribes[s.tribe_id].knowledge and not state.tribes[s.tribe_id].flags.get("monument")
        })
        out = []
        by = _villages_by_people(state)
        for tid in peoples:
            yield
            others = _villages_near(state, by, tid, peoples, 40)
            if others:
                out.append((by[tid][0].hex, 40, sorted([tid] + others), {}))
        # Tous les groupes : monthly prend le premier dont personne n'est au
        # repos (avant : le premier seul, au repos 15 ans, et plus rien).
        return out

    def chance(self, state):
        return 0.25

    def month(self, state, inst):
        # Le score : les etapes du monument dans les villages du lieu, et
        # l'etape en cours (au prorata de ce qui est fait).
        for tid in sorted(inst.participants):
            score = 0.0
            for site in _villages(state, tid):
                if not in_zone(state, inst, site.hex):
                    continue
                score += places.monument_stages(site)
                job = places.works(site)
                if job and job[0] == "monument":
                    total = max(1, batiments.build_weeks(site, "monument", places.monument_stages(site) + 1))
                    score += 1.0 - job[1] / total
            inst.participants[tid]["score"] = round(score, 3)

    def act(self, state, inst, tid, action):
        if action == "corvee":
            for site in _villages(state, tid):
                job = places.works(site)
                if job and job[0] == "monument":
                    site.data.build = [job[0], max(1, job[1] - MONTH)]
        elif action == "fete":
            for other in sorted(inst.participants):
                if other != tid:
                    diplo.add_mod(state, tid, other, "monument", 5, actor=tid)

    def end(self, state, inst):
        win = inst.winner
        if not win:
            for t in inst.participants:
                _note(state, t, LogKind.DECOUVERTE, "Les grands travaux sont finis, sans vainqueur : chacun garde ce qu'il a élevé.")
            return
        tribe = state.tribes[win]
        tribe.flags["monument"] = -1
        grant_effect(tribe, "sit:travaux:prix", state.tick_count + 30 * YEAR)
        for t in sorted(inst.participants):
            if t == win:
                continue
            gone = sum(1 for site in _villages(state, t) if batiments.pull_down_monument(state, site))
            if gone:
                _note(state, t, LogKind.DECOUVERTE, f"Les grands travaux sont perdus : nos monuments sont abattus ({gone}).")
        for t in inst.participants:
            _note(state, t, LogKind.DECOUVERTE, f"Les grands travaux sont finis : le grand monument est celui des {tribe.name}. Il reste debout ; leur prestige grandit plus vite (30 ans).")


class RouteDuSel(Spec):
    id = "sel"
    goal = "Faire passer le plus de marchandises par ses routes de commerce, et envoyer des porteurs."
    name = "La route du sel"
    kind = CONJONCTURE
    era = 1
    icon = "sel"
    about = "Le sel, les haches polies, les étoffes voyagent d'un peuple à l'autre : un carrefour des échanges est en train de naître."
    stages = (("Les porteurs se croisent", "Qui sera le passage obligé des routes ?", {}),)
    actions = (
        Action("porteurs", "Envoyer des porteurs", "Plus de convois, plus loin, plus souvent.", prestige=4, score=15, cooldown=3 * MONTH),
    )
    months = 4 * 12
    cooldown = 10 * YEAR

    def candidates(self, state):
        if not 29 <= state.clock.week <= 32:
            return []
        traders = sorted({t for t in state.tribes if _has_village(state, t)})
        out = []
        for tid in traders:
            linked = [o for o in traders if o != tid and diplo.has_pact(state, tid, o, "commerce")]
            if len(linked) >= 2:
                out.append((_villages(state, tid)[0].hex, 0, sorted([tid] + linked), {}))
        # Tous les carrefours : monthly prend le premier libre (avant : le
        # premier seul).
        return out

    def chance(self, state):
        return 0.3

    def month(self, state, inst):
        for tid in sorted(inst.participants):
            inst.participants[tid]["score"] += sum(r.units for r in goods.routes_of(state, tid))

    def end(self, state, inst):
        win = inst.winner
        if not win:
            return
        tribe = state.tribes[win]
        gain_prestige(state, tribe, 12)
        grant_effect(tribe, "sit:sel:prix", state.tick_count + 5 * YEAR)
        for t in inst.participants:
            if t != win:
                diplo.add_mod(state, win, t, "carrefour", 10)
            _note(state, t, LogKind.POLITIQUE, f"La route du sel passe par les {tribe.name} : ils sont le carrefour des échanges (5 ans).")


class Chefferies(Spec):
    id = "chefferies"
    goal = "Avoir le plus de villages, de prestige et de victoires ; montrer sa force ou marier les fils des chefs."
    name = "L'essor des chefferies"
    kind = CONJONCTURE
    era = 1
    icon = "couronne"
    about = "Les villages se multiplient dans la vallée ; les terres manquent. Un peuple va s'imposer aux autres."
    stages = (("La vallée disputée", "Chaque chef veut être celui qu'on écoute, et à qui l'on paie.", {}),)
    actions = (
        Action("force", "Montrer sa force", "Des guerriers en armes aux limites des autres villages.", prestige=8, score=20, cooldown=6 * MONTH),
        Action("mariage", "Marier les fils des chefs", "Une alliance de familles : on vous respecte, sans la guerre.", prestige=5, score=10, cooldown=6 * MONTH),
    )
    months = 5 * 12
    cooldown = 12 * YEAR

    def candidates(self, state):
        return systems.drive(self.candidates_steps(state))

    def candidates_steps(self, state):
        """candidates en morceaux (monthly_steps) : un peuple a la fois
        (2026-12-02, l'an 48 : 40 ms d'une traite)."""
        if not 25 <= state.clock.week <= 28:
            return []
        peoples = sorted({s.tribe_id for s in _villages(state)})
        out = []
        by = _villages_by_people(state)
        for tid in peoples:
            yield
            # Trois peuples a villages ou plus dans la meme vallee (30 cases).
            rivals = _villages_near(state, by, tid, peoples, 30)
            if len(rivals) >= 2:
                out.append((by[tid][0].hex, 30, sorted([tid] + rivals), {}))
        # Toutes les vallees : monthly prend la premiere libre (avant : la
        # premiere seule).
        return out

    def chance(self, state):
        return 0.25

    def month(self, state, inst):
        for tid in sorted(inst.participants):
            p = inst.participants[tid]
            n = sum(1 for s in _villages(state, tid) if in_zone(state, inst, s.hex))
            wins = sum(1 for m in state.fights if m.winner_tribe == tid and m.tick >= state.tick_count - MONTH and in_zone(state, inst, m.hex))
            p["score"] += 2 * n + state.tribes[tid].prestige / 10.0 + 10 * wins

    def act(self, state, inst, tid, action):
        others = [t for t in inst.participants if t != tid]
        if action == "force":
            for t in others:
                diplo.add_mod(state, tid, t, "intimidation", -5, actor=tid)
        elif action == "mariage" and others:
            rival = max(others, key=lambda t: (inst.participants[t]["score"], -t))
            diplo.add_mod(state, tid, rival, "mariage", 10)

    def end(self, state, inst):
        win = inst.winner
        if not win:
            return
        tribe = state.tribes[win]
        gain_prestige(state, tribe, 15)
        grant_effect(tribe, "sit:chefferies:prix", state.tick_count + 10 * YEAR)
        for t in inst.participants:
            if t != win:
                diplo.add_mod(state, win, t, "domination", 10)
            _note(state, t, LogKind.POLITIQUE, f"La vallée a trouvé son maître : les {tribe.name} sont la chefferie dominante (10 ans).")


class Surproduction(Spec):
    id = "surproduction"
    name = "La surproduction"
    kind = CRISE
    era = 1
    icon = "balance"
    about = "Les artisans font bien plus qu'on n'en use et qu'on n'en vend : les réserves débordent, plus personne n'en veut, les gens de métier ne savent plus de quoi vivre."
    goal = "Faire redescendre la réserve et la production du bien : moins d'artisans, des ventes, des offrandes. Quand la réserve passe sous les deux tiers, la jauge monte vite."
    fail = "Ratée : le métier perd son savoir-faire (-15 %) et l'effondrement du commerce gagne vos partenaires."
    stages = (
        ("Les réserves débordent", "Les jarres s'entassent, les porteurs n'en veulent plus ; on brade.", {"stability": -4}),
        ("Les artisans sans ouvrage", "Des familles entières n'ont plus rien à échanger ; elles grondent contre le chef.", {"stability": -8, "loyalty": -2}),
    )
    actions = (
        Action("renvoyer", "Renvoyer des artisans aux champs", "Une équipe de moins à ce métier dans chaque village.", progress=25, cooldown=4 * MONTH),
        Action("brader", "Brader aux voisins", "La moitié de la réserve part chez vos partenaires, presque pour rien : ils s'en souviendront.", progress=15, cooldown=3 * MONTH),
        Action("offrandes", "Offrir aux ancêtres", "On brûle et on enterre le surplus : la réserve fond, les anciens sont contents.", progress=10, cooldown=3 * MONTH),
    )
    months = 12
    cooldown = 4 * YEAR
    natural = 0.0

    def candidates(self, state):
        out = []
        for tid in sorted(state.tribes):
            tribe = state.tribes[tid]
            mine = _villages(state, tid)
            if not mine or not tribe.glut:
                continue
            for good in goods.GOODS:
                if tribe.glut.get(good, 0) >= production.GLUT_CRISIS:
                    out.append((mine[0].hex, 0, [tid], {"good": good}))
                    break
        return out

    def chance(self, state):
        return 0.35

    def risk(self, state, tid):
        tribe = state.tribes.get(tid)
        if tribe is None or not tribe.glut:
            return ""
        for good in goods.GOODS:
            if tribe.glut.get(good, 0) >= production.GLUT_RISK:
                return (f"{goods.GOOD_NAMES[good]} : la réserve déborde et l'on en fait bien plus qu'on n'en use ou vend. "
                        "Moins d'artisans, ou plus de routes de vente, avant que les prix ne s'effondrent.")
        return ""

    def _good(self, inst) -> str:
        return inst.data.get("good", "")

    def stage_name(self, inst):
        base = super().stage_name(inst)
        good = goods.GOOD_NAMES.get(self._good(inst), "")
        return f"{base} ({good.lower()})" if good else base

    def month(self, state, inst):
        tid = next(iter(inst.participants))
        good = self._good(inst)
        have = goods.stock(state, tid, good)
        made = goods.made(state, tid, good)
        use, _unmet = production.demand(state, tid, good)
        if have < goods.CAP * 0.66:
            inst.progress += 20
        elif made <= 1.2 * max(use, 0.05):
            inst.progress += 10
        months = (state.tick_count - inst.started) // MONTH
        if inst.stage == 0 and months >= 3 and inst.progress < 30:
            inst.stage = 1
            _note(state, tid, LogKind.POLITIQUE, "La surproduction s'aggrave : les artisans sont sans ouvrage.")

    def act(self, state, inst, tid, action):
        good = self._good(inst)
        cid = goods.GOOD_CRAFT.get(good)
        tribe = state.tribes[tid]
        if action == "renvoyer" and cid:
            for site in _villages(state, tid):
                n = goods.teams_of(site, cid)
                if n > 0:
                    goods.set_teams(state, site, cid, n - 1)
        elif action == "brader":
            have = tribe.goods.get(good, 0.0)
            give = have / 2.0
            friends = goods.partners(state, tid)
            if give > 0:
                tribe.goods[good] = have - give
                for other in friends:
                    o = state.tribes[other]
                    o.goods[good] = min(goods.CAP, o.goods.get(good, 0.0) + give / len(friends))
                    diplo.add_mod(state, tid, other, "brade", 3, actor=tid)
        elif action == "offrandes":
            have = tribe.goods.get(good, 0.0)
            if have > 0:
                tribe.goods[good] = have * 0.4
            gain_prestige(state, tribe, 1)

    def end(self, state, inst):
        tid = next(iter(inst.participants), None)
        if tid is None:
            return
        tribe = state.tribes[tid]
        good = self._good(inst)
        tribe.glut.pop(good, None)
        if inst.outcome != "ratee":
            return
        cid = goods.GOOD_CRAFT.get(good)
        if cid:
            production.adjust(tribe, production.craft_kind(cid), -0.15)
        _note(state, tid, LogKind.POLITIQUE, f"La surproduction n'a pas été enrayée : le métier perd son savoir-faire ({goods.GOOD_NAMES.get(good, good).lower()}).")
        friends = [t for t in goods.partners(state, tid) if not _busy(state, "effondrement", [t])]
        if friends and not _busy(state, "effondrement", [tid]):
            depth = {str(tid): 0}
            depth.update({str(t): 1 for t in friends})
            _start(state, SPECS["effondrement"], inst.center, 0, [tid] + friends, {"good": good, "origin": tid, "depth": depth})


EFFONDREMENT_DEPTH = 2


class Effondrement(Spec):
    id = "effondrement"
    name = "L'effondrement du commerce"
    kind = CONJONCTURE
    era = 1
    icon = "commerce"
    about = "Un peuple a trop produit : plus personne n'achète, les prix s'effondrent sur les routes et le mal gagne, de partenaire en partenaire. Qui saura le mieux tenir ?"
    goal = "Tenir : chaque mois, chaque bien encore pourvu et chaque route qui porte comptent. Le peuple qui a le mieux tenu devient le marché refuge. En attendant, les routes portent à bas prix et les artisans perdent la main."
    stages = (("Les marchés s'effondrent", "Les porteurs reviennent chargés ; les artisans perdent la main.", {}),)
    actions = (
        Action("soutenir", "Soutenir les partenaires", "Des vivres aux villages de vos partenaires qui ne vendent plus : ils ne l'oublieront pas.", vivres=150, score=15, cooldown=3 * MONTH),
        Action("fermer", "Fermer ses marchés", "Toutes vos routes fermées : le mal ne vous touche plus, mais vous ne pouvez plus l'emporter.", score=-1.0, cooldown=12 * MONTH),
    )
    months = 12
    cooldown = 6 * YEAR

    def candidates(self, state):
        # Seulement d'une surproduction ratee (Surproduction.end).
        return []

    def month(self, state, inst):
        depth = inst.data.setdefault("depth", {})
        # Le mal gagne les partenaires des partenaires, jusqu'a EFFONDREMENT_DEPTH.
        for tid in sorted(inst.participants):
            d = int(depth.get(str(tid), 0))
            if d >= EFFONDREMENT_DEPTH:
                continue
            for other in goods.partners(state, tid):
                if other in inst.participants or str(other) in depth:
                    continue
                if _rand(state, inst.uid, "cascade", tid, other) < 0.4:
                    depth[str(other)] = d + 1
                    join(state, inst, other)
        for tid in sorted(inst.participants):
            tribe = state.tribes.get(tid)
            if tribe is None:
                continue
            for kind in production.active_kinds(state, tid):
                if kind not in ("collecte", "agriculture", "peche"):
                    production.adjust(tribe, kind, -0.006)
            supplied = sum(1 for g in goods.GOODS if goods.supplied(state, tid, g))
            running = sum(1 for r in goods.routes_of(state, tid) if r.units > 0)
            inst.participants[tid]["score"] += 2 * supplied + 3 * running

    def act(self, state, inst, tid, action):
        if action == "soutenir":
            for other in sorted(inst.participants):
                if other != tid:
                    diplo.add_mod(state, tid, other, "soutien", 5, actor=tid)
        elif action == "fermer":
            for r in list(goods.routes_of(state, tid)):
                goods.close_route(state, tid, r)
            inst.participants.pop(tid, None)
            _note(state, tid, LogKind.POLITIQUE, "Vos marchés sont fermés : l'effondrement du commerce ne vous touche plus.")

    def end(self, state, inst):
        win = inst.winner
        if win:
            tribe = state.tribes[win]
            grant_effect(tribe, "sit:effondrement:prix", state.tick_count + 5 * YEAR)
        for t in inst.participants:
            text = "Les marchés reprennent." + (f" Les {state.tribes[win].name} sont devenus le marché refuge (prix de vente +15 %, 5 ans)." if win else "")
            _note(state, t, LogKind.POLITIQUE, text)


class Revolte(Spec):
    id = "revolte"
    name = "La révolte des cultivateurs"
    kind = CRISE
    era = 1
    icon = "faucille"
    about = "Le chef prend trop : les cultivateurs cachent le grain, les familles murmurent, on parle de partir."
    goal = "Rendre au peuple ce qu'on lui prend : baisser le prélèvement, distribuer le grenier du chef, ou mater la révolte par la force. La jauge monte quand le prélèvement est léger et les villages calmes."
    fail = "Ratée : le chef est renversé (un nouveau chef, le prélèvement aboli, prestige -15)."
    stages = (
        ("Le grain caché", "On cache des jarres sous les maisons ; la part du chef arrive moins pleine.", {"stability": -8, "field_yield": 0.9}),
        ("La révolte ouverte", "Des villages refusent de payer ; les familles se rangent d'un côté ou de l'autre.", {"stability": -15, "field_yield": 0.8}),
    )
    actions = (
        Action("baisser", "Baisser le prélèvement", "Le chef ne prend plus que 10 % au plus : la colère retombe.", progress=40, cooldown=6 * MONTH),
        Action("distribuer", "Distribuer le grenier", "La moitié du grenier du chef revient aux villages.", progress=35, cooldown=6 * MONTH),
        Action("mater", "Mater la révolte", "Les guerriers du chef font des exemples : la peur tient le peuple, pour un temps.", prestige=10, progress=30, cooldown=6 * MONTH),
    )
    months = 10
    cooldown = 5 * YEAR

    def _calm(self, state, tid) -> float:
        sites = _villages(state, tid)
        vals = [villages.stability(state, s) for s in sites if _village_band(state, s) is not None]
        return sum(vals) / len(vals) if vals else 50.0

    def candidates(self, state):
        out = []
        for tid in sorted(state.tribes):
            tribe = state.tribes[tid]
            mine = _villages(state, tid)
            if not mine or getattr(tribe, "levy_rate", 0) < 20:
                continue
            angry = any(f.get("favour", 50) < 25 for f in tribe.families or [])
            if self._calm(state, tid) < 45 or angry:
                out.append((mine[0].hex, 0, [tid], {}))
        return out

    def chance(self, state):
        return 0.25

    def risk(self, state, tid):
        tribe = state.tribes.get(tid)
        if tribe is None or getattr(tribe, "levy_rate", 0) < 20 or not _villages(state, tid):
            return ""
        if self._calm(state, tid) < 55 or any(f.get("favour", 50) < 30 for f in tribe.families or []):
            return "Le prélèvement du chef pèse et les villages grondent. Baissez-le, donnez une fête, ou contentez les familles."
        return ""

    def month(self, state, inst):
        tid = next(iter(inst.participants))
        tribe = state.tribes[tid]
        if tribe.levy_rate <= 10:
            inst.progress += 25
        if self._calm(state, tid) >= 50:
            inst.progress += 10
        months = (state.tick_count - inst.started) // MONTH
        if inst.stage == 0 and months >= 3 and inst.progress < 30:
            inst.stage = 1
            _note(state, tid, LogKind.POLITIQUE, "La révolte éclate : des villages refusent de payer le chef.")

    def act(self, state, inst, tid, action):
        tribe = state.tribes[tid]
        if action == "baisser":
            tribe.levy_rate = min(tribe.levy_rate, 10)
        elif action == "distribuer":
            bands = [_village_band(state, s) for s in _villages(state, tid)]
            bands = [b for b in bands if b is not None]
            give = tribe.granary / 2.0
            pop = sum(b.population for b in bands) or 1
            for b in bands:
                b.stock += give * b.population / pop
            tribe.granary -= give
        elif action == "mater":
            lost = 0
            for s in _villages(state, tid):
                b = _village_band(state, s)
                if b is not None:
                    lost += population.kill(b, max(1, round(b.population * 0.02)), why=population.FOUGHT)
            if lost:
                # Un ordre qui tue le dit (2026-12-21), comme les cartes.
                _note(state, tid, LogKind.POLITIQUE, f"La révolte est matée : {francais.nombre(lost, 'mort')}.")
            for fam in tribe.families or []:
                fam["favour"] = max(0.0, fam["favour"] - 10.0)

    def end(self, state, inst):
        if inst.outcome != "ratee":
            return
        tid = next(iter(inst.participants), None)
        if tid is None:
            return
        # Un peuple n'a qu'un village en cet age : le chef est renverse
        # (une vieille partie a plusieurs villages : le plus grand s'en va).
        if not chiefdom.village_secedes(state, tid):
            chiefdom.overthrow(state, tid)


class RevolteTributaires(Spec):
    id = "tributaires"
    name = "Les tributaires grondent"
    kind = CRISE
    era = 1
    icon = "balance"
    about = "Un peuple qui vous paie le tribut se sent assez fort, ou assez maltraité, pour rejeter votre joug."
    goal = "Le tenir : montrer vos guerriers près de ses villages, lui faire des présents, ou le menacer. Un tributaire tenu ne gronde plus. Ou l'affranchir de bonne grâce : il part libre, sans guerre."
    fail = "Ratée : il se révolte et ne paie plus ; votre pays lui fait la guerre pour le soumettre à nouveau."
    stages = (("Le tribut arrive en retard", "Les porteurs viennent les mains moins pleines ; les anciens du tributaire parlent haut.", {"diplo": -5}),)
    actions = (
        Action("presents", "Faire des présents", "Des vivres au chef tributaire : il se souvient de ce que vous valez.", vivres=150, progress=30, cooldown=4 * MONTH),
        Action("menacer", "Menacer", "Vos envoyés rappellent ce qu'il en coûte de vous trahir.", prestige=6, progress=25, cooldown=4 * MONTH),
        # L'IA ne le choisit pas au hasard (score < 0) : elle affranchit
        # seulement quand elle perdrait la guerre d'independance (month).
        Action("affranchir", "L'affranchir", "Le délier de son serment, de bonne grâce : il part libre, sans guerre, et s'en souviendra (relation +15).", progress=100, score=-1.0, cooldown=YEAR),
    )
    months = 8
    cooldown = 3 * YEAR
    natural = 5.0
    # L'IA suzeraine affranchit plutot que de perdre la guerre : apres
    # FREE_AFTER mois de crise, si le tributaire est au moins aussi fort que
    # le reste de son pays (guerre.revolt_odds).
    FREE_AFTER = 4
    FREE_ODDS = 1.0

    def candidates(self, state):
        return systems.drive(self.candidates_steps(state))

    def candidates_steps(self, state):
        """candidates en morceaux (monthly_steps) : un seigneur a la fois
        (7 ms d'une traite a l'an 48)."""
        out = []
        for lord in sorted(state.tribes):
            yield
            for vassal in chiefdom.vassals_of(state, lord):
                # Un serment encore frais tient (guerre.oath_left).
                if (
                    vassal in state.tribes
                    and not state.tribes[vassal].is_player
                    and guerre.oath_left(state, vassal, lord) == 0
                    and chiefdom.unrest(state, vassal, lord) >= chiefdom.REVOLT_UNREST
                ):
                    mine = _villages(state, vassal)
                    out.append((mine[0].hex if mine else None, 0, [lord], {"vassal": vassal}))
        return out

    def chance(self, state):
        return 0.3

    def risk(self, state, tid):
        for vassal in chiefdom.vassals_of(state, tid):
            if vassal in state.tribes and not state.tribes[vassal].is_player and chiefdom.unrest(state, vassal, tid) >= 25:
                return f"Les {state.tribes[vassal].name}, vos tributaires, se sentent assez forts pour se révolter. Approchez une troupe de leurs villages, ou faites-leur des présents."
        return ""

    def stage_name(self, inst):
        return super().stage_name(inst)

    def month(self, state, inst):
        lord = next(iter(inst.participants))
        vassal = inst.data.get("vassal", 0)
        if vassal not in state.tribes or chiefdom.overlord_of(state, vassal) != lord:
            inst.progress = 100.0
            return
        if chiefdom.unrest(state, vassal, lord) < chiefdom.REVOLT_UNREST:
            inst.progress += 15
        elif (
            not state.tribes[lord].is_player
            and (state.tick_count - inst.started) // MONTH >= self.FREE_AFTER
            and guerre.revolt_odds(state, vassal, lord)[1] >= self.FREE_ODDS
        ):
            guerre.free(state, lord, vassal)
            inst.progress = 100.0

    def act(self, state, inst, tid, action):
        vassal = inst.data.get("vassal", 0)
        if vassal not in state.tribes:
            return
        if action == "presents":
            diplo.add_mod(state, tid, vassal, "cadeau", 10, actor=tid)
        elif action == "menacer":
            diplo.add_mod(state, tid, vassal, "intimidation", -3, actor=tid)
        elif action == "affranchir" and chiefdom.overlord_of(state, vassal) == tid:
            guerre.free(state, tid, vassal)

    def end(self, state, inst):
        if inst.outcome != "ratee":
            return
        lord = next(iter(inst.participants), None)
        vassal = inst.data.get("vassal", 0)
        if lord is not None and vassal in state.tribes and chiefdom.overlord_of(state, vassal) == lord:
            guerre.rebel(state, vassal, lord)


def price_mult(state, tid: int, good: str) -> float:
    """Les prix que font les situations : un bien en surproduction ne vaut
    presque plus rien chez son peuple."""
    for inst in getattr(state, "situations", ()):
        if not inst.outcome and inst.sid == "surproduction" and tid in inst.participants and inst.data.get("good") == good:
            return 0.6
    return 1.0


def route_mult(state, route) -> float:
    """Les routes d'un peuple pris dans l'effondrement du commerce portent a
    bas prix."""
    for inst in getattr(state, "situations", ()):
        if not inst.outcome and inst.sid == "effondrement" and (route.exporter in inst.participants or route.importer in inst.participants):
            return 0.6
    return 1.0


# --- les risques : une crise que l'on voit venir -------------------------------------------


def _risk_disette(self, state, tid):
    """LA DISETTE PREVUE (2026-12-02, le testeur : vivres 413 -> 0, la famine
    tue des la semaine 2 de l'hiver et "Risque : la disette" ne vient qu'a
    la semaine 5, apres les morts). Avant : une reserve de moins de deux
    semaines, a l'automne ou l'hiver du calendrier, regardee une fois par
    mois. Maintenant : la prevision (bands.risk_forecast) rejoue les semaines
    a venir de chaque bande, saison locale par saison locale, et le risque le
    dit des que la reserve ne passera pas l'hiver (au plus WARN_WEEKS
    semaines avant) AVEC DES MORTS PREVUES (menaced ; « à la limite », sans
    un mort, n'est pas une disette : 2026-12-12, tour 8 quater, le testeur de
    non-regression : en 0.35.0, « Disette » voulait toujours dire des morts),
    chaque semaine, A LA FIN DE LA SEMAINE (week_end : la semaine faite ; sa
    prevision est celle que la fiche montre, partagee avec l'ecran ;
    2026-12-10, tour 6 quater). Au milieu d'une semaine ("_risk_pending" : la
    collecte pas encore faite), la semaine en cours serait rejouee d'abord
    (2026-12-08 : il sautait une semaine de manque). Le texte nomme la bande, dit quand et
    combien, et ne conseille que ce qu'elle peut faire."""
    pending = bool(state.__dict__.get("_risk_pending"))
    seen = state.__dict__.get("_risk_seen") or {}

    def forecast_of(b):
        # Faite juste avant, en morceaux (_risks_steps) : la meme, lue une fois.
        got = seen.pop(b.id, None)
        if got is not None and got[0] == pending:
            return got[1]
        return risk_forecast(state, b, pending)

    hits = disette_hits(state, tid, forecast_of)
    head, text = disette_parts(state, tid, forecast_of, hits)
    # La ligne du journal (_risks) : un nombre et son sens ; le texte, dans la
    # bulle ; les bandes nommees (_risks : une bande menacee de nouveau se dit).
    state.__dict__["_risk_head"] = head
    state.__dict__["_risk_bands"] = tuple(b.id for b, _prov in hits)
    return text


# LA NOUVELLE DE LA DISETTE EN UNE LIGNE (2026-12-10, tour 7, le testeur :
# cinq lignes dans les nouvelles comme dans le journal ; sa consigne : "une
# ligne au plus : un nombre, son sens, une icone ; le detail dans la bulle") :
# "Disette : le clan de Diar, -13 en hiver" ; la phrase entiere
# (food_warning_text : quand, combien, le conseil) est le detail.
DISETTE_HEAD = "Disette : "

_WHO_WORDS = __import__("re").compile(r"^(Disette : )?(?:[Ll]e clan|[Ll]a bande|[Ll]a troupe) (?:de |d')")
_MORE_WHO = __import__("re").compile(r"; (?:le clan|la bande|la troupe) (?:de |d')")


def short_who(text: str) -> str:
    """LA LIGNE QUI NE TIENT PAS, SANS "LE CLAN DE" (2026-12-11, tour 7, joue :
    "Le clan de Nemaemae : -15 cette semaine" coupe dans la colonne ; un nom
    de 9 lettres et le moment le plus long debordaient, l'alerte comme la
    nouvelle) : "Nemaemae : -15 cette semaine", "Disette : Nemaemae, -15 ..." ;
    la ligne entiere dans la bulle. L'ecran choisit (render_objectifs, render.
    draw_toasts) : seulement quand la ligne ne tient pas. Chaque bande d'une
    disette qui en nomme plusieurs (disette_parts : « ... ; la bande d'Urar,
    −32 en hiver »)."""
    return _MORE_WHO.sub("; ", _WHO_WORDS.sub(lambda m: m.group(1) or "", text, count=1))


def disette_shown_parts(state, tid: int) -> tuple[str, str]:
    """(la ligne, le detail) du risque de disette tel que l'ecran le montre
    (disette_shown) ; ("", "") sans risque."""
    return disette_parts(state, tid, lambda b: provisions(state, b))


def disette_shown(state, tid: int) -> str:
    """Le risque de disette tel que l'ecran le montre (le medaillon du
    bandeau : render_situations) : la prevision de l'ecran (bands.provisions),
    la MEME que la fiche, la colonne de gauche et la barre ; "" s'il n'y a
    plus de risque (une bande partie vers une terre plus riche)."""
    return disette_text(state, tid, lambda b: provisions(state, b))


def disette_text(state, tid: int, forecast_of) -> str:
    """Le risque de disette d'un peuple : les bandes menacees (disette_hits,
    la plus pressee d'abord), d'apres forecast_of(bande) (la prevision du
    monde ou celle de l'ecran) ; sinon la faim deja la."""
    return disette_parts(state, tid, forecast_of)[1]


def menaced(prov: dict | None) -> bool:
    """DES MORTS DE FAIM PREVUES BIENTOT, a la prevision seule (bands.
    food_verdict "vide", des morts comptes) : ce que la nouvelle « Disette »
    dit. L'ecran y ajoute le plan d'hiver (objectifs.alarm_of : une bande
    qui passe quand les autres suivent leur fiche n'est pas une alarme) ; le
    monde ne lit jamais le plan de l'ecran."""
    return food_verdict(prov) == "vide" and (prov.get("dead") or 0) > 0


def disette_hits(state, tid: int, forecast_of) -> list:
    """LES BANDES QUE LA DISETTE MENACE, la plus pressee d'abord (le vide le
    plus proche) : [(bande, prevision)]. CHACUNE (2026-12-12, tour 8 quater,
    le testeur A : deux bandes menacees, « −31 » et « −32 en hiver », la
    nouvelle ne nommait que la pire ; le Journal gardait de l'autre « à la
    limite »)."""
    hits = []
    for b in _bands(state, tid, village=False):
        prov = forecast_of(b)
        if menaced(prov):
            hits.append(((prov["out"], -prov["short"], b.id), b, prov))
    return [(b, prov) for _rank, b, prov in sorted(hits, key=lambda h: h[0])]


def disette_parts(state, tid: int, forecast_of, hits=None) -> tuple[str, str]:
    """(la ligne, la phrase) du risque de disette (disette_text : la phrase) ;
    ("", "") sans risque. SEULEMENT DES MORTS PREVUES (2026-12-12, tour 8
    quater, le testeur A : « Disette : le clan d'Urraur, à la limite » au
    Journal, quand sa fiche disait « au plus bas 27 » et que personne ne
    devait mourir ; la limite se dit dans la colonne et la barre, pas en
    disette) : chaque bande menacee (disette_hits), ses morts et leur
    saison : « le clan d'Urraur, −31 en hiver ; la bande d'Urar, −32 en
    hiver »."""
    bands = _bands(state, tid, village=False)
    if hits is None:
        hits = disette_hits(state, tid, forecast_of)
    if hits:
        head = " ; ".join(food_warning_head(state, b, prov) for b, prov in hits)
        return head, " ".join(food_warning_text(state, b, prov) for b, prov in hits)
    pop = sum(b.population for b in bands)
    # Des morts recents ET une reserve vide (2026-12-08, troisieme tour : une
    # bande reunie a une autre, ou qui a refait sa reserve, n'a plus "les
    # reserves vides").
    starving = [b for b in bands if state.tick_count - b.famine_tick <= 2 * MONTH and b.stock < b.population]
    hungry = sum(b.population for b in starving)
    if pop and hungry * 4 >= pop:
        # Ce qui sert a la plus grosse d'entre elles (winter_tips ; 2026-12-08,
        # tour 5 : "Changez de terre" quand aucune n'etait a portee).
        worst = max(starving, key=lambda b: (b.population, -b.id))
        tips = winter_tips(state, worst, forecast_of(worst))
        more = f" Conseil : {tip_head(tips[0])}." if tips else ""
        return "la faim a déjà tué, réserves vides", f"La faim a déjà tué ces dernières semaines : les réserves sont vides.{more}"
    return "", ""


# QUAND TOMBENT LES MORTS, EN UN MOT (2026-12-10, tour 7, le testeur : "vide
# apres l'hiver" sous la jauge et "-3 cet hiver" a cote : les morts tombaient au
# printemps). La note de la jauge, la pastille des morts, l'alerte et la
# nouvelle disent le meme moment (dead_moment).
MOMENTS = {
    ", en plein hiver": "en hiver", ", à la fin de l'hiver": "en hiver", ", à l'entrée de l'hiver": "en hiver",
    ", au printemps maigre": "au printemps", ", avant même l'hiver": "avant l'hiver",
}


def dead_moment(prov: dict) -> str:
    """Quand la reserve se vide, en un mot : "en hiver", "au printemps", "avant l'hiver", "en chemin", "cette semaine", ou "dans N
    sem." (pas d'hiver prevu) ; "" : elle ne se vide pas."""
    out = prov.get("out")
    if out is None:
        return ""
    walk = prov.get("walk") or 0
    if walk and out <= walk:
        return "en chemin"
    # Vide a l'entree de l'hiver (when_empty) : ses morts se disent avec lui.
    season = MOMENTS.get(when_empty(prov, True, short=True))
    if out <= 1:
        # Vide cette semaine, en hiver ou au printemps maigre : les morts
        # tombent semaine apres semaine jusqu'a ce que la collecte nourrisse
        # (2026-12-12, tour 8 bis, sa_partie, la bande d'Ilta : « -3 cette
        # semaine », 1 mort par semaine pendant trois semaines).
        return season if season in ("en hiver", "au printemps") else "cette semaine"
    return season or f"dans {out} sem."


def _short_into_winter(prov: dict) -> bool:
    """Le manque dure jusque dans l'hiver (bands.provisions : "lack",
    les semaines ou la collecte ne la nourrit pas, dont l'hiver ; le compte
    "count" va jusqu'a la derniere semaine du manque)."""
    start = prov.get("winter_in")
    count = prov.get("count") or {}
    lack = prov.get("lack") or {}
    if start is None:
        return False
    return (count.get("end") == "short" and count.get("weeks", 0) > start) or lack.get("winter", 0) > 0


def low_when(prov: dict, short: bool = True) -> str:
    """QUAND VIENT LE PLUS BAS, LES MEMES MOTS PARTOUT (2026-12-12, tour 8
    ter, le testeur B : la bulle « au plus bas 210 (dans 1 sem.) », la fiche
    « 210 vivres (maintenant) », la meme semaine) : "maintenant" (le plus
    bas est la reserve d'aujourd'hui), "dans 3 sem." (short) ou "dans 3
    semaines"."""
    at = prov.get("low_at") or 0
    if at < 1:
        return "maintenant"
    return f"dans {at} sem." if short else f"dans {francais.nombre(at, 'semaine')}"


def starving_moment(prov: dict) -> str:
    """Quand tombent les morts d'une bande qui meurt de faim : celles d'une
    saison (l'hiver qui vient, le printemps maigre en cours) se disent avec
    elle ("en hiver", "au printemps") ; les autres "a venir" (ses morts
    continuent). La pastille de la fiche (objectifs.food_chips) et la bulle de
    l'arret du temps (partie._pause_hint) le disent pareil (2026-12-12, tour 8
    bis, la bande d'Ilta : « -27 a venir », les morts de l'hiver suivant, 44
    semaines plus loin)."""
    when = dead_moment(prov)
    return when if when in ("en hiver", "au printemps") else "à venir"


def when_empty(prov: dict, clan: bool, short: bool = False) -> str:
    """OU TOMBE LE VIDE, par rapport a l'hiver d'ici (2026-12-08, le testeur :
    "epuises dans environ 24 semaines" et "l'hiver vient dans environ 10
    semaines, pour 12 semaines", dans la meme bulle : le vide tombait APRES
    l'hiver, au printemps qui ne nourrit pas encore, et rien ne le disait) :
    ", en plein hiver", ", à la fin de l'hiver", ", au printemps, avant que la
    collecte ne la nourrisse de nouveau", ou "" (pas d'hiver prevu) ; short :
    ", au printemps maigre" (la fiche : deux lignes)."""
    out, start, end = prov.get("out"), prov.get("winter_in"), prov.get("winter_end")
    it = "le" if clan else "la"
    if out is not None and start is None and prov.get("lean_end") is not None:
        # La saison maigre en cours (bands._provisions_steps, lean_now : la
        # derniere semaine de l'hiver, le printemps qui ne nourrit pas encore).
        return ", au printemps maigre" if short else f", au printemps, avant que la collecte ne {it} nourrisse de nouveau"
    if out is None or start is None:
        return ""
    if out <= start and not (out >= start - 1 and _short_into_winter(prov)):
        return ", avant même l'hiver"
    if out <= start + 1:
        # LES MORTS D'UN MANQUE QUI DURE L'HIVER (2026-12-12, tour 8 ter, le
        # testeur B : « −43 avant l'hiver » la semaine 20, « −43 en hiver »
        # la semaine 21, pour le meme manque) : vide la derniere semaine de
        # l'automne, elle meurt de faim l'hiver. LE VIDE ET SES MORTS, LES
        # MEMES MOTS (2026-12-12, tour 8 quater : « Vide dans 6 sem., avant
        # même l'hiver » dans la bulle, « −54 en hiver » sur la fiche ; la
        # regle etait dans dead_moment seulement) : « à l'entrée de l'hiver ».
        # LA PREMIERE SEMAINE DE L'HIVER (2026-12-12, tour 8 ter, le testeur
        # B : « vide dans 25 sem., en plein hiver », vide une semaine plus
        # tot, encore en automne) : a une semaine pres, c'est l'entree de
        # l'hiver, pas son plein.
        return ", à l'entrée de l'hiver"
    if end is None or out <= end - 2:
        return ", en plein hiver"
    if out <= end:
        return ", à la fin de l'hiver"
    if short:
        return ", au printemps maigre"
    return f", au printemps, avant que la collecte ne {it} nourrisse de nouveau"


# --- LA VRAIE CAUSE ET LES CONSEILS VRAIS DES VIVRES (2026-12-08, tour 5) -----------
# Le testeur aveugle : chaque hiver tuait le quart du peuple (sa partie : 105,
# puis 47, 58, 42, 52 personnes en quatre ans) ; la fiche disait "a la limite"
# et "hivernez sur une terre plus riche", quand les terres voisines donnaient
# 0,4 a 1,1 l'hiver ; la vraie cause n'etait ecrite que dans l'arbre (Fumage
# et sechage : 10 semaines de reserve par personne, pour un hiver de 12).
# Mesure sur ses deux parties (spec 2026-12-04, section 9) : une bande de plus
# de 40 a 50 bouches trop cueille ses lieux l'hiver (ils donnent moitie
# moins) et sa reserve, meme pleine, ne suffit plus ; le joueur-robot de
# l'equilibrage (scinder a 30, ecarter les bandes) n'a perdu personne. La
# fiche, l'alerte et la barre disent la cause (objectifs.food_cause) et seulement des
# gestes qui servent ICI, a CETTE bande (winter_tips) ; une terre a conseiller
# se cherche, et se nomme (better_land), sinon on n'en parle pas.

# Ou chercher une terre ou passer l'hiver : a LAND_LOOK lieues au plus, une
# case sur LAND_EVERY ; les LAND_TRIES plus proches qui semblent passer sont
# verifiees par le vrai chemin et la vraie prevision (bands.forecast).
LAND_LOOK = 16
LAND_EVERY = 3
LAND_TRIES = 4
# Les lieux comptes entre deux morceaux du plan (le compte rapide : lack ;
# 8, 15 avant : chacun lit le disque de collecte du lieu, 0,3 a 1 ms la
# premiere fois ; 2026-12-10, l'essai du joueur, la machine chargee : un
# morceau de 19 ms, ce compte puis le debut du premier chemin).
LAND_CHUNK = 8


def drain(steps):
    """Un generateur fait d'un coup : sa valeur de retour."""
    while True:
        try:
            next(steps)
        except StopIteration as stop:
            return stop.value


def cap_weeks(prov: dict) -> int:
    """Les semaines de vivres par personne que garde sa reserve (bands.
    stock_max : 10, plus les savoirs)."""
    return prov.get("cap_weeks") or round(prov.get("cap", 0) / max(1.0, prov["need"]))


def full_reserve(prov: dict | None) -> bool:
    """La reserve deborde avant le manque (bands.provisions "spill"), ou est
    deja presque pleine (FULL_SHARE)."""
    if prov is None:
        return False
    cap = prov.get("cap") or 0
    return prov.get("spill", 0) >= 1 or (cap > 0 and prov.get("stock", 0) >= FULL_SHARE * cap)


def better_land(state, band, prov: dict | None) -> dict | None:
    """LA TERRE QUE LE PLAN D'HIVER DU PEUPLE CONSEILLE A CETTE BANDE
    (winter_plan : un lieu ou elle passerait l'hiver, nomme), ou None : aucune
    (alors on n'en conseille pas), ou dans la semaine du monde (le risque de
    disette ne cherche pas de lieu : elle coute, et le monde ne lit jamais
    ce que l'ecran a garde)."""
    if prov is None or state.__dict__.get("_risk_pending") or state.__dict__.get("_risk_quick"):
        return None
    for tip in plan_of(state, band):
        if tip["kind"] in ("lieu", "site") and tip["marks"]:
            return tip["land"]
    return None


def _land_search(state, band, prov: dict, reserved=()) -> dict | None:
    """_land_search_steps d'un coup."""
    return drain(_land_search_steps(state, band, prov, reserved))


def _land_search_steps(state, band, prov: dict, reserved=(), prefer=()):
    """UNE TERRE OU CETTE BANDE PASSERAIT L'HIVER, A PORTEE : la plus proche, a
    LAND_LOOK lieues au plus, ou la vraie prevision (bands.forecast, la
    marche comprise, et les marches des autres bandes : bands.movers) dit
    qu'elle passe, un campement ou une cache de son peuple d'abord ; jamais a
    moins de PLAN_SPREAD lieux d'un lieu deja promis a une autre (reserved),
    ni la ou elle ferait manquer une bande de son peuple qui passait (_harms).
    {"hex", "lieues", "cap" (en mots), "weeks" (de marche), "winter_weeks",
    "winter" (sa collecte d'hiver), "dead" (les morts en chemin), "path" ;
    "site", "store" : le campement ou la cache, ses vivres}, ou None.
    state peut etre une partie virtuelle (_virtual) : rien n'y est ecrit.
    EN MORCEAUX (un generateur : yield apres chaque prevision, chaque
    chemin, chaque paquet de lieux comptes ; le resultat est sa valeur de
    retour) : le plan ne fige jamais une image (plan_steps).
    prefer : les lieux du conseil d'avant (_old_aims) ; essayes d'abord
    parmi les lieux comptes : le repere ne bouge pas tant qu'il vaut."""
    world = state.world
    tid = band.tribe_id
    know = bonus_of(state, tid)
    herd = _herd_ok(state, tid)
    water = _water_ok(state, tid)
    costs = costs_of(state, tid)
    pop = float(band.population)
    wait = prov.get("winter_in") or 0
    crowd: dict = {}
    for other in state.bands.values():
        if other.id == band.id or other.population <= 0:
            continue
        # La ou elle sera : le bout de sa marche (une bande deja envoyee).
        where = other.path[-1] if other.path else other.position
        if hex_distance_wrapped(where, band.position, world.width, world.wrap_x) > LAND_LOOK + 2 * FORAGE_RADIUS + 2:
            continue
        hexes = world.hexes_in_radius(where, FORAGE_RADIUS) if other.path else forage_hexes(state, other)
        for h in set(hexes):
            crowd[h] = crowd.get(h, 0.0) + other.population
    cell: dict = {}
    prods = _winter_prods(world, herd, know)

    def winter_food(h) -> float:
        # Sa part d'un lieu l'hiver, refait d'ici la, trop cueilli s'il y a
        # trop de bouches (comme bands.provisions).
        got = cell.get(h)
        if got is None:
            full = prods.get(h)
            if full is None:
                mine = food_production(world, h, Season.HIVER, herd=herd, exhaustion=1.0, bonus=know)
                full = prods[h] = (mine, max(food_production(world, h, Season.HIVER, exhaustion=1.0), mine))
            mine, top = full
            others = crowd.get(h, 0.0)
            w = min(1.0, world.exhaustion(h) + RECOVERY * wait)
            if top > 0 and (others + pop) / PRESSURE_PER > 2.0 * top:
                w = WORN
            got = cell[h] = mine * w * pop / (others + pop) * annees.wild(state, h) if mine > 0 else 0.0
        return got

    get = cell.get

    def lack(h) -> tuple[float, float]:
        # (le manque d'un hiver la-bas, sa collecte d'une semaine d'hiver).
        # La meme somme (sum : ses additions compensees, les memes
        # flottants), sans un appel par lieu deja compte (un plan en fait
        # dix-sept mille).
        food = sum([got if (got := get(x)) is not None else winter_food(x) for x in world.hexes_in_radius(h, FORAGE_RADIUS)])
        return local_winter_weeks(world, h) * max(0.0, pop - food), food

    home, _food = lack(band.position)
    carry = max(prov.get("stock", 0), prov.get("cap", 0) if wait > LAND_LOOK // 4 + 4 else 0)
    taken = list(reserved)

    def free(h) -> bool:
        return all(world.distance(h, r) >= PLAN_SPREAD for r in taken)

    def walk_to(h, d, food, site=None):
        # Le vrai chemin, et la vraie prevision de la bande qui le prend (la
        # reserve du lieu d'arrivee comprise : bands.provisions "larder").
        # Un generateur (yield entre le chemin, la prevision, chaque voisine).
        cost, nodes = search_limits(d)
        path = yield from _plan_path_steps(world, band.position, h, cost, nodes, water, costs)
        if not path:
            return None
        spot = copy.copy(band)
        spot.path = list(path)
        spot.aim_u = spot.aim_v = -1
        there = yield from forecast_steps(state, spot)
        yield
        if there["out"] is not None and there["short"] >= 1:
            return None
        if (yield from _harms_steps(state, band, spot)):
            return None
        out = {
            "hex": h, "lieues": d, "cap": francais.au_cap(points.heading8(world, band, h)), "weeks": there["walk"],
            "winter_weeks": local_winter_weeks(world, h), "winter": food, "dead": there.get("dead_walk", 0),
            "path": list(path), "low": there["low"], "verdict": food_verdict(there),
        }
        if site is not None:
            out["site"], out["store"] = site.kind, round(site.store)
        return out

    # D'abord un campement ou une cache de son peuple, a portee (2026-12-08,
    # tour 5, en jouant : un orage fait fuir la bande du chef, son campement
    # reste en cache avec 329 vivres a quatre lieues, et rien ne le disait).
    own = []
    for site in state.sites.values():
        if site.tribe_id == tid and site.kind in ("camp", "cache") and site.store >= 1 and site.hex != band.position and free(site.hex):
            d = points.lieux(world, band, site.hex)
            if d <= LAND_LOOK:
                own.append((d, site.id, site))
    for d, _sid, site in sorted(own)[:LAND_TRIES]:
        found = yield from walk_to(site.hex, d, lack(site.hex)[1], site)
        if found is not None:
            return found
    seen = []
    for k, h in enumerate(world.hexes_in_radius(band.position, LAND_LOOK)[::LAND_EVERY]):
        if k % LAND_CHUNK == LAND_CHUNK - 1:
            yield
        if h == band.position or enter_cost_for(world, h, water, costs) is None or not free(h):
            continue
        need, food = lack(h)
        # Un compte rapide : l'hiver la-bas ne manque pas plus qu'ici, et la
        # reserve (pleine, si l'hiver est loin) le couvre. Il ne voit pas ce
        # que l'automne y rapporte d'ici l'hiver (un pays frais remplit la
        # reserve, un pays trop cueilli non : 2026-12-09, tour 6, la vallee a
        # une semaine a l'ouest, "aussi maigre" a ce compte, ou la bande
        # passait) : la vraie prevision juge.
        if need <= 0.9 * carry and need <= home:
            seen.append((round(need / max(1.0, pop)), points.lieux(world, band, h), h.q, h.r, h, food))
    # Un morceau : la fin du compte ; le premier chemin dans le suivant.
    yield
    # Les moins maigres d'abord (en semaines de manque d'un hiver), puis les
    # plus proches ; LAND_TRIES essais au plus, a LAND_APART lieux l'un de
    # l'autre (2026-12-09, tour 6 : les trois essais tombaient sur trois
    # cases voisines d'une meme terre trompeuse, et la vallee a une semaine
    # a l'ouest n'etait jamais essayee).
    seen.sort()
    if prefer:
        # LE REPERE NE BOUGE PAS TANT QU'IL VAUT (2026-12-11, tour 8 bis ; le
        # testeur B : le rond du conseil a glisse de deux lieux entre deux
        # semaines, la bande immobile ; l'epuisement des lieux change un peu
        # chaque semaine, et l'ordre des plus maigres avec lui). Le lieu du
        # conseil d'avant, s'il est encore compte, est essaye le premier ;
        # la vraie prevision juge comme pour les autres.
        seen.sort(key=lambda row: row[4] not in prefer)
    tried: list = []
    for _lack, d, _q, _r, h, food in seen:
        if len(tried) >= LAND_TRIES:
            break
        if any(world.distance(h, t) < LAND_APART for t in tried):
            continue
        tried.append(h)
        found = yield from walk_to(h, d, food)
        if found is not None:
            return found
    return None


def _harms(state, band, spot) -> bool:
    """_harms_steps d'un coup."""
    return drain(_harms_steps(state, band, spot))


def _harms_steps(state, band, spot):
    """La bande menee la (spot : sa marche) ferait-elle manquer une bande de
    son peuple qui passait l'hiver, la ou elle arrive (2026-12-09, tour 6 :
    un conseil se juge sur tout le peuple) ?"""
    world = state.world
    end = spot.path[-1] if spot.path else spot.position
    after = None
    for other in sorted(state.bands.values(), key=lambda b: b.id):
        if other.id == band.id or other.tribe_id != band.tribe_id or other.population <= 0 or other.village or other.kind == "armee":
            continue
        where = other.path[-1] if other.path else other.position
        if hex_distance_wrapped(where, end, world.width, world.wrap_x) > 2 * FORAGE_RADIUS + 2:
            continue
        passed = _passes((yield from forecast_steps(state, other)))
        yield
        if not passed:
            continue
        if after is None:
            after = _virtual(state, put=[spot])
        passed = _passes((yield from forecast_steps(after, after.bands[other.id])))
        yield
        if not passed:
            return True
    return False


# --- LE PLAN D'HIVER DU PEUPLE (2026-12-09, tour 6) ---------------------------------
# Le testeur aveugle, tour 5 : les conseils tournaient en rond. "Reunissez-le a
# la bande d'Ilta" : reunie, elle manquait de 85 vivres, et plus rien n'etait
# conseille (une vallee a une semaine a l'ouest l'aurait sauvee) ; "Scindez" :
# chaque moitie manquait encore, et l'alerte reproposait "Reunissez" ; les deux
# moities envoyees "a 5 lieues au sud-est", ou elles manquaient de nouveau ;
# "Eloignez" sans lieu ; l'alerte et la fiche ne disaient pas la meme chose.
# Chaque bande etait conseillee seule, et chaque ecran cherchait a son heure.
# LE PLAN SE FAIT POUR TOUT LE PEUPLE, UNE FOIS, ET TOUT LE LIT (la fiche,
# l'alerte, la barre, le risque, la carte) : les bandes qui manquent, la plus
# pressee d'abord ; pour chacune, le premier geste qui la fait passer l'hiver
# A LA VRAIE PREVISION, la ou les autres seront (leurs marches, et les gestes
# deja conseilles aux autres : une partie virtuelle, _virtual) :
#   - Reunir, si la bande reunie passe l'hiver (jamais une reunion qui fait
#     manquer les deux ; jamais la boucle Reunir <-> Scinder : deux moities
#     reunies sont la bande qui manquait) ;
#   - une terre nommee (un campement ou une cache du peuple d'abord), a
#     PLAN_SPREAD lieux au moins de celle promise a une autre, et qui ne fait
#     pas manquer une bande qui y passait (_harms) ;
#   - scinder, en disant ou va chaque moitie, seulement si les deux passent ;
#   - ce qui garde de quoi passer (systems.FOOD_ADVICE : un savoir, le
#     campement, deposer), puis ce qui aide sans suffire.
# Une bande qui passe des que les autres suivent leur conseil : "gardez-la
# ici". Ce que l'ecran conseille, la simulation ne le lit jamais.
PLAN_SPREAD = 2 * FORAGE_RADIUS + 1
LAND_APART = 3


def _passes(f: dict | None) -> bool:
    """Aucun mort prevu (a la limite comprise). Un clan du joueur qui n'obeit
    plus suit la meme regle (ai._unruly_steps)."""
    return f is not None and (f["out"] is None or f["short"] < 1)


def _safe(f: dict | None) -> bool:
    """ELLE PASSE, ET L'ECRAN LE DIRA (bands.food_verdict "tient" : pas « à la
    limite »). LE CONSEIL COMPTE CE QUE LA BANDE QUI RESTE VIVRA (2026-12-12,
    tour 8 quater, le testeur B : « une moitie a chaque repere », le clan
    qui restait au campement « passait » pour le plan, a moins d'une semaine
    de vivres ; sa fiche disait « à la limite », et la semaine d'apres
    « −2 au printemps » et « Pause : faim » de nouveau) : une bande que le
    plan laisse ou elle est doit passer avec sa marge ; a la limite, le plan
    cherche mieux (une terre, scinder), et sinon le dit (_stay_tip, la
    moitie qui reste : « à la limite »)."""
    return f is not None and _passes(f) and food_verdict(f) not in ("juste", "vide", "loin")


def _winter_prods(world, herd: bool, know) -> dict:
    """CE QUE CHAQUE LIEU DONNE L'HIVER, PLEIN (food_production, l'epuisement
    a 1) : {lieu : (a ce peuple, le meilleur des deux)}, que _land_search_steps
    remplit. Il ne depend que du pays (il ne change pas), des troupeaux et
    des savoirs (tech.bonuses_of : le meme objet pour les memes savoirs) :
    garde sur le monde d'une recherche et d'un plan a l'autre (2026-12-10,
    tour 6 quater : trois recherches par plan en recomptaient trois mille).
    Les memes nombres."""
    memo = world.__dict__.get("_winter_prods")
    if memo is None:
        memo = world.__dict__["_winter_prods"] = {}
    key = (bool(herd), id(know))
    got = memo.get(key)
    if got is None or got[0] is not know:
        if len(memo) >= 8:
            memo.clear()
        got = memo[key] = (know, {})
    return got[1]


# Les chemins du plan gardes d'un plan a l'autre (_plan_path_steps).
PLAN_PATHS = 512
_NO_PATH = object()


def _plan_path_steps(world, start, goal, cost, nodes, water, costs):
    """path.astar_steps, GARDE D'UN PLAN A L'AUTRE (2026-12-10, tour 6 quater :
    un plan en cherche six, le cinquieme de son temps, les memes chaque mois
    quand les bandes n'ont pas bouge). Le chemin ne depend que du pays (il
    ne change pas), du depart, du but, des plafonds et des couts du peuple :
    le meme chemin, garde sur le monde (comme path.weeks_on_path)."""
    memo = world.__dict__.get("_plan_paths")
    if memo is None:
        memo = world.__dict__["_plan_paths"] = {}
    key = (start, goal, cost, nodes, bool(water), None if costs is None else tuple(costs.items()))
    hit = memo.get(key, _NO_PATH)
    if hit is not _NO_PATH:
        return list(hit) if hit is not None else None
    path = yield from astar_steps(world, start, goal, cost, nodes, water, costs)
    if len(memo) >= PLAN_PATHS:
        memo.clear()
    memo[key] = tuple(path) if path is not None else None
    return path


def _virtual(state, drop=(), put=()):
    """Une partie virtuelle : la meme, ses bandes changees (drop : parties ;
    put : des copies, a leur place). Rien n'y est ecrit de la vraie."""
    vs = copy.copy(state)
    bands = dict(state.bands)
    for bid in drop:
        bands.pop(bid, None)
    for b in put:
        bands[b.id] = b
    vs.bands = bands
    return vs


def _walking(band, path):
    spot = copy.copy(band)
    spot.path = list(path)
    spot.aim_u = spot.aim_v = -1
    return spot


def _name(state, band) -> tuple[str, str, str]:
    """(qui : "la bande d'Ilta", "le clan de Diar" ; "la"/"le" ; "elle"/"il") :
    les mots de bands.unit_word, ceux des ordres et de la fiche."""
    lead = band.leader.name if band.leader is not None else ""
    if not lead:
        return "une bande de votre peuple", "la", "elle"
    word, fem = unit_word(state, band)
    return f"{word} {francais.de(lead)}", ("la" if fem else "le"), ("elle" if fem else "il")


def _to(who: str) -> str:
    """"à la bande d'Ilta", "au clan de Diar" (jamais "à le clan" : 2026-12-09,
    tour 6, le testeur)."""
    return "au " + who[3:] if who.startswith("le ") else "à " + who


def _trouble(state, band, prov) -> tuple | None:
    """Le rang d'une bande qui manquera (la plus pressee d'abord), ou None."""
    if prov is None or band.retreating:
        return None
    verdict = food_verdict(prov)
    if band.path and not band.homebound and prov.get("walk") and _passes(prov) and not emptied(prov):
        # EN MARCHE LA OU ELLE PASSE (2026-12-12, tour 8 ter) : le conseil
        # suivi (Scinder sur conseil : situations.split_orders) ou la marche du
        # joueur ; un autre geste propose en route (« réunissez-la », un autre
        # repere) defaisait celui qu'on venait de faire. Sa marche le dit.
        return None
    if emptied(prov) or (band.stock < band.population and state.tick_count - band.famine_tick <= 2):
        return (0, 0.0, -prov["short"])
    if verdict == "vide":
        return (1, float(prov["out"]), -prov["short"])
    if verdict == "juste" and prov["out"] is None and not prov.get("low_at") and prov.get("next", 0) >= prov["need"]:
        # A LA LIMITE MAINTENANT, ET ELLE NE FAIT QUE MONTER (2026-12-12, tour
        # 8 ter, joue sur sa_partie : apres Scinder sur conseil, la moitie qui
        # reste, 12 vivres pour 22 et une collecte de 27, recevait un autre
        # repere a deux semaines ; aucune marche ne refait le present) : rien a
        # conseiller ; la fiche dit « au plus bas (maintenant) ».
        return None
    if verdict == "juste":
        return (2, float(margin_weeks(prov)), -prov["short"])
    if verdict == "loin":
        return (3, float(prov["out"] or 0), -prov["short"])
    return None


def plan_of(state, band) -> list:
    """Les conseils du plan d'hiver pour CETTE bande ([] : aucun). LE
    CONSEIL SUIVI SE TAIT (2026-12-11, tour 8, le testeur A : une moitie en
    marche vers son repere, la fiche disait « arrivée : 2 sem. » et « Au
    repère : 2 semaines », et sur la carte « 2 sem. » et « 2 semaines » se
    chevauchaient au but ; le plan d'avant l'ordre restait le temps que le
    nouveau se fasse) : un lieu conseille ou la bande marche deja n'est plus
    un conseil ; sa marche le dit."""
    tips = winter_plan(state, band.tribe_id).get(band.id, [])
    if not band.path or not tips:
        return tips
    goal = band.path[-1]
    return [t for t in tips if not (t["kind"] in ("lieu", "site") and t["marks"] and all(m["hex"] == goal for m in t["marks"]))]


def winter_plan(state, tid: int) -> dict:
    """LE PLAN D'HIVER DU PEUPLE (voir plus haut) : {bande : [conseil]}, un
    conseil = {"kind" ("arreter", "reunir", "site", "lieu", "scinder", "rester",
    "savoir", "aide"), "text" (la phrase entiere : la nouvelle), "short" (le
    geste en peu de mots : la pastille de la fiche), "line" (le geste en une
    ligne : la bulle ; son repere dit le reste ; absent : tip_head), "icon", "marks" (les lieux a montrer
    sur la carte : {"hex", "weeks", "dead", "who"}), "land" (le lieu, pour
    better_land)}. Garde pour l'ecran : refait des qu'un ordre change une
    bande du peuple ; quand le temps tourne, a chaque marche finie, chaque
    savoir, et sinon une fois par plan_weeks (un mois a la vitesse 1, une
    saison a la vitesse 5 : il coute des chemins et des previsions). Dans la
    semaine du monde : {}
    (sauf pour la nouvelle du risque qui le dit : _risks_steps)."""
    if state.__dict__.get("_risk_pending") or state.__dict__.get("_risk_quick"):
        return {}
    box = state.__dict__.setdefault("_winter_plan", {})
    hit = box.get(tid)
    if state.__dict__.get("_mid_step"):
        # Au milieu d'une semaine : celui d'entre deux semaines.
        return hit[2] if hit is not None else {}
    if screen_held(state):
        frozen = held_hit(state, "_winter_plan", tid)
        if frozen is not None:
            return frozen[2]
    if not plan_due(state, tid):
        return hit[2]
    if state.__dict__.get("_plan_later") and hit is not None:
        # L'ECRAN NE LE FAIT JAMAIS D'UN COUP (2026-12-09, tour 6 : 125 a 180
        # ms, des images figees) : il garde l'ancien plan et le demande ;
        # Play le fait en morceaux entre deux images (Play._plan_frame), et
        # l'image de la semaine finie aussi (Renderer.remember_week_steps).
        state.__dict__.setdefault("_plan_wanted", set()).add(tid)
        if tid in (state.__dict__.get("_plan_hidden") or ()):
            # Trop vieux pour etre dit (hide_old_plan) : aucun conseil.
            return {}
        return hit[2]
    if state.__dict__.get("_plan_later"):
        # Pas encore de plan (la partie s'ouvre) : rien, le temps qu'il se fasse.
        state.__dict__.setdefault("_plan_wanted", set()).add(tid)
        return {}
    return drain(plan_steps(state, tid, True))


# LE PLAN QUAND LE TEMPS TOURNE (2026-12-10, tour 6 quater : refait chaque
# mois a la vitesse 5, il coutait le sixieme du calcul de chaque semaine, et
# la vitesse 5 restait sous celle de la 0.34) : refait a chaque ordre, chaque
# marche finie, chaque savoir (plan_keys), et sinon environ toutes les
# PLAN_REFRESH_S secondes de jeu a l'allure de la vitesse (clock.
# WEEKS_PER_SECOND), jamais moins d'une fois par mois : un mois aux vitesses
# 1 et 2, une saison (13 semaines) a la vitesse 5. En pause, il est exact.
PLAN_REFRESH_S = 1.3


def plan_weeks(state) -> int:
    """Les semaines entre deux plans quand le temps tourne et que rien ne
    change (PLAN_REFRESH_S)."""
    return max(4, round(WEEKS_PER_SECOND.get(state.clock.speed, 2) * PLAN_REFRESH_S))


def plan_keys(state, tid: int) -> tuple:
    """(exacte, grossiere) : ce qui change le plan. Exacte : la semaine, les
    marches, les lieux, l'etude ; grossiere (le temps tourne) : la meme
    periode (plan_weeks : un mois a la vitesse 1, une saison a la vitesse
    5), les memes bandes, les memes marches, le meme savoir."""
    tribe = state.tribes.get(tid)
    roads = roads_of(state, tid)
    sites = tuple(sorted((s.id, s.kind, round(s.store)) for s in state.sites.values() if s.tribe_id == tid))
    learn = (tribe.learning, len(tribe.knowledge)) if tribe is not None else ()
    exact = (state.step, state.tick_count, roads, sites, learn)
    every = plan_weeks(state)
    coarse = (state.tick_count // every, every, tuple((r[0], r[6]) for r in roads), learn)
    return exact, coarse


def plan_due(state, tid: int) -> bool:
    """Le plan garde ne vaut plus (plan_keys) : a refaire."""
    hit = state.__dict__.get("_winter_plan", {}).get(tid)
    if hit is None:
        return True
    exact, coarse = plan_keys(state, tid)
    if hit[0] == exact:
        return False
    return state.clock.paused or hit[1] != coarse


def hide_old_plan(state, tid: int) -> None:
    """L'ANCIEN PLAN SE TAIT (2026-12-10, apres le tour 6 : "en pause, un
    conseil faux ne reste jamais plus d'une demi-seconde"). En pause, apres
    un ordre, l'ecran garde l'ancien plan le temps que le nouveau se fasse
    (Play._plan_frame) ; si le dessin est lourd (un glisser de la carte sur
    une machine chargee), il peut tarder : passe Play.PLAN_STALE_S, l'ancien
    ne se dit plus (winter_plan : aucun conseil, ni repere) jusqu'au nouveau
    (plan_steps). L'ecran seulement : la partie ne le lit jamais."""
    hidden = state.__dict__.setdefault("_plan_hidden", set())
    if tid not in hidden:
        hidden.add(tid)
        state.__dict__["_plan_rev"] = plan_rev(state) + 1


def plan_rev(state) -> int:
    """Le numero du dernier plan fait (les memoires de l'ecran qui le lisent
    le gardent dans leur cle : objectifs.band_food, objectifs._stamp)."""
    return state.__dict__.get("_plan_rev", 0)


def plan_steps(state, tid: int, steady: bool = False):
    """LE PLAN, EN MORCEAUX (2026-12-09, tour 6 : fait d'un coup, 125 a 180 ms,
    il figeait l'image) : un generateur, yield apres chaque prevision, chaque
    chemin, chaque paquet de lieux comptes (quelques millisecondes) ; a la
    fin, il est garde (winter_plan le lit) et rendu. La partie ne doit pas
    bouger entre deux morceaux (Play._plan_frame verifie plan_keys ; un
    travail de sim.TickRunner, lui, lit une partie immobile).
    steady : l'ecran seulement (le repere ne bouge pas tant qu'il vaut :
    _old_aims lit le plan garde) ; la nouvelle du monde (_risks_steps) fait
    le sien sans lui : la partie ne lit jamais ce que l'ecran a garde."""
    keys = plan_keys(state, tid)
    plan = yield from _plan_steps(state, tid, steady)
    state.__dict__.setdefault("_winter_plan", {})[tid] = (keys[0], keys[1], plan)
    (state.__dict__.get("_plan_hidden") or set()).discard(tid)
    state.__dict__["_plan_rev"] = plan_rev(state) + 1
    return plan


def _winter_plan(state, tid: int) -> dict:
    """Le plan d'un coup (plan_steps sans le garder)."""
    return drain(_plan_steps(state, tid))


def _plan_steps(state, tid: int, steady: bool = False):
    mine = [
        b for b in sorted(state.bands.values(), key=lambda b: b.id)
        if b.tribe_id == tid and b.population > 0 and not b.village and b.kind != "armee"
    ]
    views = {}
    for b in mine:
        views[b.id] = yield from provisions_steps(state, b)
        yield
    trouble = []
    for b in mine:
        rank = _trouble(state, b, views[b.id])
        if rank is not None:
            trouble.append((rank, b.id, b))
    trouble.sort(key=lambda t: t[:2])
    vs = _virtual(state)
    # Les lieux deja promis : les marches en cours, puis les conseils.
    reserved = [b.path[-1] for b in mine if b.path]
    moves: dict = {}
    plan: dict = {}
    old = (state.__dict__.get("_winter_plan") or {}).get(tid) if steady else None
    before = old[2] if old is not None else {}
    for _rank, _bid, b in trouble:
        if b.id not in vs.bands:
            # Reunie a une autre par le conseil de celle-ci.
            continue
        prov = views[b.id]
        tight = None
        if moves:
            f = yield from forecast_steps(vs, vs.bands[b.id])
            yield
            if _safe(f):
                plan[b.id] = [_stay_tip(state, b, moves)]
                continue
            if _passes(f):
                # A LA LIMITE, LES AUTRES PARTIS : elle cherche mieux d'abord ;
                # sinon « gardez-la ici », a la limite, dit (_stay_tip).
                tight = f
        tips, vs = yield from _band_plan_steps(state, vs, b, prov, reserved, moves, _old_aims(before.get(b.id)))
        if tight is not None and b.id not in moves:
            tips = [_stay_tip(state, b, moves, tight)] + tips
        plan[b.id] = tips
    return plan


def _old_aims(tips) -> tuple:
    """Les lieux ou le conseil d'avant d'une bande l'envoyait (une terre, un
    campement, les moities d'une scission) : _land_search_steps les essaie
    d'abord."""
    return tuple(m["hex"] for t in tips or () if t.get("kind") in ("lieu", "site", "scinder") for m in t.get("marks") or ())


def _band_plan_steps(state, vs, b, prov, reserved, moves, prefer=()):
    """Les conseils d'une bande, et la partie virtuelle ou son premier geste
    est fait (pour les bandes d'apres) ; en morceaux."""
    tips: list = []
    move = None
    if b.path and not b.retreating and not b.homebound:
        # RESTER ICI D'ABORD (2026-12-12, tour 8 ter, le testeur B : un clan
        # envoye par erreur dans la savane ; il passait l'hiver sans bouger,
        # et le conseil ne proposait jamais le plus simple, Arreter [Q]) :
        # une bande en marche vers la faim, arretee la ou elle est, passe-
        # t-elle l'hiver ?
        stopped = _walking(vs.bands[b.id], ())
        if _passes((yield from forecast_steps(_virtual(vs, put=[stopped]), stopped))):
            move = _halt_tip(state, b, stopped)
        yield
    if move is None:
        move = yield from _reunite_steps(state, vs, b)
        yield
    if move is None:
        land = yield from _land_search_steps(vs, vs.bands[b.id], prov, reserved, prefer)
        if land is not None:
            move = _land_tip(state, b, land)
    # En morceaux (systems.parts_steps ; 2026-12-10 : la grande chasse
    # cherchait le gibier le plus proche, 25 a 30 ms d'un bloc).
    advice = list((yield from systems.parts_steps(systems.FOOD_ADVICE, state, b, prov)))
    yield
    alone = [_advice_tip(text, True) for text, ok in advice if ok]
    partial = [_advice_tip(text, False) for text, ok in advice if not ok]
    if move is None and not alone:
        move = yield from _split_steps(state, vs, b, prov, reserved, prefer)
    if move is None:
        # Rien ne la sauve pres d'ici, et l'annee y est mauvaise : fuir.
        partial = _flee_tips(state, b) + partial
    if move is not None:
        tips.append(move)
        vs = _virtual(vs, drop=move.get("drop", ()), put=move.get("put", ()))
        for mark in move["marks"]:
            reserved.append(mark["hex"])
        moves[b.id] = move
    tips += alone + partial
    return tips, vs


# Au plus loin, en lieues, d'un pays ou fuir (2026-12-22, le quatrieme testeur :
# « menez-le à 42 lieues » a un clan sans un vivre : treize semaines de marche,
# et l'attachement perdu en route).
FLEE_REACH = 20


def _flee_tips(state, b) -> list:
    """FUIR UNE MAUVAISE ANNEE (2026-12-21, annees.better) : la region la plus
    proche ou elle est meilleure, sa distance et son cap ; sans promettre que
    cela suffit."""
    found = annees.better(state, b.position)
    if found is None or found[1] > FLEE_REACH:
        return []
    _who, it, _she = _name(state, b)
    where = f"à {francais.environ(found[1], 'lieue')} {francais.au_cap(points.heading8(state.world, b, found[0]))}"
    return [{
        "kind": "aide", "icon": "pas", "marks": [],
        "text": f"menez-{it} {where} : l'année y est meilleure{_apart_cost(state, b, [{'hex': found[0]}])}", "short": f"Fuir l'{annees.word(state, b.position)}",
        "line": f"menez-{it} {where}",
    }]


def _halt_tip(state, b, stopped) -> dict:
    """ARRETER : la bande en marche passerait l'hiver la ou elle est (le
    bouton « Arrêter [Q] » de sa fiche, la touche Q)."""
    _who, it, she = _name(state, b)
    return {
        "kind": "arreter", "icon": "camp", "marks": [], "put": [stopped],
        "text": f"arrêtez-{it} là où {she} est (Q) : {she} y passerait l'hiver ; là où {she} va, la faim",
        "short": "Arrêter ici [Q]",
        "line": f"arrêtez-{it} là où {she} est (Q)",
    }


def split_orders(state, tip: dict, pair: tuple) -> list:
    """LE GESTE DU CONSEIL « SCINDER », EN ORDRES (2026-12-12, tour 8 ter ;
    le testeur B : touche S sur un clan en marche, la moitie choisie gardait
    l'ANCIEN ordre ; le testeur A, sa_partie, an 5 : le repere « ½ · 3 sem. »
    a l'ouest, et apres Scinder la moitie qui part avait un repere « 2 sem. »
    au SUD : le plan refait apres ne la connaissait pas). Ce que le conseil
    compte (_split_steps : les deux moities arretees, celles de "goes" a
    leur repere) : [(bande, lieu)] ; lieu None : elle s'arrete la ou elle
    est (la moitie qui reste, si elle marchait). pair : (la bande scindee,
    la moitie nouvelle), split_band. Les ordres passent par commands
    "goto", comme un clic sur le repere."""
    out = []
    goes = list(tip.get("goes") or ())
    for idx, mark in zip(goes, tip.get("marks") or ()):
        if 0 <= idx < len(pair) and pair[idx] in state.bands:
            out.append((pair[idx], mark["hex"]))
    for idx, bid in enumerate(pair):
        band = state.bands.get(bid)
        if idx not in goes and band is not None and band.path:
            out.append((bid, None))
    return out


def _advice_tip(text: str, alone: bool) -> dict:
    head = tip_head(text)
    icon = "savoir" if "(Savoirs)" in text else ("camp" if "Camper" in text or "Déposer" in text else ("chasse" if "chasse" in text else "vivres"))
    return {"kind": "savoir" if alone else "aide", "text": text, "short": head, "icon": icon, "marks": []}


def _reunite_steps(state, vs, b):
    """REUNIR (merge_plan : celle qui reste, et les bandes tout pres qui la
    rejoignent) si la bande reunie passe l'hiver, a la vraie prevision ; en
    morceaux, sa valeur de retour est le conseil (None : pas de Reunir)."""
    if b.village or b.retreating or b.homebound:
        return None
    keep, near, far, _away = merge_plan(state, b)
    if keep is not b or not near:
        return None
    group = [m for m in near + far if m.id in vs.bands]
    if not group:
        return None
    merged = copy.copy(vs.bands[b.id])
    population.sized(merged, b.population + sum(m.population for m in group))
    merged.stock = min(stock_max(merged, state), b.stock + sum(m.stock for m in group))
    drop = [m.id for m in group]
    after = _virtual(vs, drop=drop, put=[merged])
    if not _passes((yield from forecast_steps(after, merged))):
        return None
    mate = max(near, key=lambda m: (m.stock, -m.id))
    who_m, _it, _she = _name(state, mate)
    _who, it, _s = _name(state, b)
    many = len(group) > 1
    return {
        "kind": "reunir", "icon": "reunir", "marks": [], "drop": drop, "put": [merged],
        "text": f"réunissez-{it} {_to(who_m)}, tout près ({mate.stock:.0f} vivres) : la bande réunie passerait l'hiver"
        + (f" (Réunir prend aussi {francais.nombre(len(group) - 1, 'autre bande', 'autres bandes')} proches)" if many else ""),
        "short": f"Réunir {_to(who_m)}",
        "line": f"réunissez-{it} {_to(who_m)}",
    }


def _where(world, band, land) -> str:
    """"au repère (3 lieues à l'ouest, 1 semaine de marche, environ 2 morts
    en route)" : le repere est sur la carte (render.draw_advice_marks)."""
    weeks = francais.nombre(max(1, land["weeks"]), "semaine")
    cost = f", environ {francais.nombre(land['dead'], 'perdu')} en route" if land.get("dead") else ""
    return f"au repère ({francais.lieues(land['lieues'])} {land['cap']}, {weeks} de marche{cost})"


def _apart_cost(state, b, lands, more: int = 0) -> str:
    """CE QUE S'ELOIGNER COUTE A UN CLAN (2026-12-22, le quatrieme testeur : le
    conseil suivi, l'attachement tombe de 65 a 21 et les deux moities s'en
    vont ; rien ne l'avait dit) : le repere qui l'eloigne le plus, les mots et
    les nombres de la bulle du lieu (chiefs.far_words ; 2026-12-25 : elle ne
    disait que l'ecart au village, « attachement −44 », ni ou il tomberait, ni
    le depart). more : les clans de plus d'une scission. "" : aucun."""
    said = [(chiefs.lives_at(state, b, land["hex"], more)["then"], chiefs.far_words(state, b, land["hex"], more)) for land in lands]
    return min(((then, f" ; {text}") for then, text in said if text), default=(0.0, ""))[1]


def _land_tip(state, b, land) -> dict:
    _who, it, she = _name(state, b)
    weeks = francais.nombre(max(1, land["weeks"]), "semaine")
    mark = {"hex": land["hex"], "weeks": max(1, land["weeks"]), "dead": land.get("dead", 0), "who": b.id}
    walker = _walking(copy.copy(b), land["path"])
    if land.get("site"):
        where = "au campement" if land["site"] == "camp" else "à la cache"
        text = f"ramenez-{it} {where} de votre peuple, {_where(state.world, b, land)} ; {land['store']} vivres) : {she} y passerait l'hiver"
        text = text.replace(" de marche) ;", " de marche ;").replace(" en route) ;", " en route ;")
        kind = "site"
    else:
        text = f"menez-{it} {_where(state.world, b, land)} : {she} y passerait l'hiver{_apart_cost(state, b, [land])}"
        kind = "lieu"
    goes = f"ramenez-{it} {where}" if land.get("site") else f"menez-{it} au repère"
    return {"kind": kind, "icon": "camp" if kind == "site" else "pas", "marks": [mark], "put": [walker], "land": land,
            "gain": f"{she} y passerait l'hiver{_apart_cost(state, b, [land])}",
            "text": text, "short": f"Au repère : {weeks}",
            "line": f"{goes} ({francais.lieues(land['lieues'])} {land['cap']}, {weeks})"}


def _split(state, vs, b, prov, reserved) -> dict | None:
    """_split_steps d'un coup."""
    return drain(_split_steps(state, vs, b, prov, reserved))


def _split_steps(state, vs, b, prov, reserved, prefer=(), deep: bool = False):
    """SCINDER, EN DISANT OU VA CHAQUE MOITIE (split_band : la plus grande
    garde la bande, l'autre est un clan nouveau, au meme point), seulement si
    ainsi menees les deux passent l'hiver : la grande d'abord (comme le plan
    les prendra une fois scindees : la plus pressee, puis la plus ancienne),
    puis l'autre, qui reste si elle passe une fois la premiere partie.
    Chaque moitie : elle reste si elle y passe avec sa marge (_safe) ; sinon
    une terre ; sinon, une fois, ELLE SE SCINDE A SON TOUR (deep : un quart a
    chaque repere) ; sinon elle reste si elle passe a la limite (dit) ; sinon
    rien. SCINDER EN TROIS (2026-12-12, tour 8 quater, le testeur B : une
    bande de 79, « −55 en hiver », quinze semaines sans un conseil ; coupee
    en deux, aucune moitie ne trouvait de terre, et le plan s'arretait la ;
    coupee en trois a la main, elle passait) : le conseil dit les deux
    gestes, "again" (la moitie a scinder encore : l'ecran la choisit apres
    le premier, partie_carte.MapInput.band_action), et le plan refait apres
    le premier propose le second (le meme calcul, sur la meme partie)."""
    if deep:
        if b.population < SPLIT_MIN_POP:
            return None
    elif not can_split(state, b.id):
        return None
    moved = b.population // 2
    share = b.stock * moved / b.population
    # LES DEUX MOITIES S'ARRETENT LA OU ELLE EST (2026-12-12, tour 8 ter, le
    # testeur B : un clan en marche vers la savane, « Scinder : une moitie au
    # repere », touche S : la moitie choisie gardait l'ANCIEN ordre ; le
    # conseil les croyait toutes deux en marche, et disait « l'autre reste
    # ici »). Le geste du conseil (split_orders) arrete celle qui reste et
    # envoie l'autre au repere : le conseil compte ce que fait le geste.
    one = _walking(vs.bands[b.id], ())
    population.sized(one, b.population - moved).stock = b.stock - share
    two = _walking(vs.bands[b.id], ())
    # Le clan nouveau : mene par le premier ancien (chiefs.on_split), sinon
    # par un inconnu (sans trait). Une moitie de moitie : un autre numero
    # (jamais celui d'une vraie bande).
    two.id = -1 - b.id if not deep else -100000 - b.id
    population.sized(two, moved).stock = share
    two.leader = b.notables[0] if b.notables else None
    two.notables = list(b.notables[1:])
    after = _virtual(vs, put=[one, two])
    taken = list(reserved)
    # Dans l'ordre ou le plan les prendra une fois scindees (_trouble : la
    # plus pressee ; a egalite, la plus ancienne, celle qui garde le nom).
    ranks = {}
    for h in (one, two):
        ranks[h.id] = (_trouble(state, h, (yield from forecast_steps(after, h))) or (9,), 0 if h is one else 1)
        yield
    halves = sorted((one, two), key=lambda h: ranks[h.id])
    # Scinder encore : une bande de plus pour le peuple, chaque fois (son
    # plafond).
    room = 0 if deep else max_bands_of(state, b.tribe_id) - tribe_band_count(state, b.tribe_id) - 1
    # QUELLE MOITIE PART (2026-12-10, tour 7, le testeur : apres Scinder, la
    # fiche montrait la moitie qui reste, quatre fois sur quatre) : "goes",
    # 0 la moitie qui garde la bande, 1 le clan nouveau (split_band), dans
    # l'ordre du plan ; l'ecran choisit la premiere (Play.band_action).
    goes, fates, again, subs = [], {}, [], {}
    for half in halves:
        idx = 0 if half is one else 1
        f = yield from forecast_steps(after, after.bands[half.id])
        yield
        if _safe(f):
            fates[idx] = "reste"
            continue
        land = yield from _land_search_steps(after, after.bands[half.id], f, taken, prefer)
        if land is not None:
            taken.append(land["hex"])
            fates[idx] = land
            goes.append(idx)
            after = _virtual(after, put=[_walking(after.bands[half.id], land["path"])])
            continue
        if room > len(again):
            got = yield from _split_steps(state, after, after.bands[half.id], f, taken, prefer, deep=True)
            if got is not None:
                again.append(idx)
                subs[idx] = got
                fates[idx] = "encore"
                taken += [m["hex"] for m in got["marks"]]
                after = _virtual(after, put=got["put"])
                continue
        if _passes(f):
            # Elle passe, a la limite, et rien ne fait mieux : dit.
            fates[idx] = "limite"
            continue
        return None
    if not goes and not again:
        return None
    _who, it, _she = _name(state, b)
    # Les reperes : ceux des moities qui partent d'abord (split_orders les
    # lit dans l'ordre de "goes"), puis ceux des quarts.
    marks = []
    for idx in goes:
        land = fates[idx]
        # "verdict" : l'hiver de la moitie la-bas, ce que le survol du repere
        # promet (objectifs.advice_chips).
        marks.append({"hex": land["hex"], "weeks": max(1, land["weeks"]), "dead": land.get("dead", 0), "who": b.id, "half": True, "verdict": land.get("verdict")})
    for idx in again:
        for mark in subs[idx]["marks"]:
            marks.append({**mark, "who": b.id, "half": False, "quarter": True})
    # Les parts, la ou le conseil les met (les bandes d'apres du plan les
    # voient la : _band_plan_steps).
    ids = []
    for idx, h in enumerate((one, two)):
        ids += [x.id for x in subs[idx]["put"]] if idx in subs else [h.id]
    tip = {"kind": "scinder", "icon": "scinder", "marks": marks, "put": [after.bands[i] for i in ids], "goes": goes}
    if deep:
        # La moitie d'une moitie : ses mots, ceux du conseil d'en haut.
        tip["fates"] = [fates[0 if h is one else 1] for h in halves]
        return tip
    # "again" : la premiere moitie a scinder encore (l'ecran la choisit apres
    # le premier geste) ; "agains" : toutes.
    tip["again"] = again[0] if again else None
    tip["agains"] = list(again)
    tip.update(_split_words(state, b, it, halves, one, fates, subs))
    return tip


def _split_words(state, b, it: str, halves, one, fates: dict, subs: dict) -> dict:
    """LES MOTS D'UN CONSEIL DE SCINDER (_split_steps) : "text", "short",
    "line". Chaque part dit ou elle va (le premier repere « au repère », les
    autres « à un autre repère ») ; « à la limite » quand une part reste a
    moins d'une semaine de vivres (_safe) ; scinder en trois ou en quatre
    dit les gestes."""
    world = state.world
    marked = [0]

    def where(fate) -> str:
        if fate in ("reste", "limite"):
            return "reste ici" + (", à la limite" if fate == "limite" else "")
        w = _where(world, b, fate)
        if marked[0]:
            w = w.replace("au repère", "à un autre repère" if len(subs) else "à l'autre repère", 1)
        marked[0] += 1
        return w

    order = [(0 if h is one else 1) for h in halves]
    tight = any(fates[i] == "limite" for i in order) or any("limite" in sub["fates"] for sub in subs.values())
    if not subs:
        lands = [fates[i] for i in order if isinstance(fates[i], dict)]
        stays = [fates[i] for i in order if not isinstance(fates[i], dict)]
        parts = [f"une moitié {where(lands[0])}"] + [f"l'autre {where(lands[1] if len(lands) > 1 else stays[0])}"]
        end = "celle qui part passerait l'hiver" if tight else "les deux passeraient l'hiver"
        short = "Scinder : une moitié à chaque repère" if len(lands) > 1 else "Scinder : une moitié au repère"
        line = f"scindez-{it} : une moitié au repère" + (", l'autre à l'autre" if len(lands) > 1 else ", l'autre reste ici")
        gain = f"{end}{_apart_cost(state, b, lands, 1)}"
        return {"text": f"scindez-{it} : {', '.join(parts)} ; {gain}", "gain": gain, "short": short, "line": line}
    # SCINDER EN TROIS OU EN QUATRE : les moities a scinder encore d'abord.
    parts = []
    groups = 0
    for i in order:
        if i in subs:
            groups += 2
            parts += [f"un quart {where(fate)}" for fate in subs[i]["fates"]]
    for i in order:
        if i not in subs:
            groups += 1
            parts.append(f"l'autre moitié {where(fates[i])}")
    many = marked[0]
    word = "trois" if groups == 3 else "quatre"
    again = "une moitié" if len(subs) == 1 else "chaque moitié"
    end = "les autres passeraient l'hiver" if tight else "toutes passeraient l'hiver"
    away = [f for f in [fates[i] for i in order if i not in subs] + [f for sub in subs.values() for f in sub["fates"]] if isinstance(f, dict)]
    stays = any(fates[i] in ("reste", "limite") for i in order if i not in subs) or any(
        f in ("reste", "limite") for sub in subs.values() for f in sub["fates"])
    gain = f"{end}{_apart_cost(state, b, away, groups - 1)}"
    return {
        "text": f"scindez-{it} en {word} (Scinder, puis Scinder encore {again}) : {', '.join(parts)} ; {gain}",
        "gain": gain,
        "short": f"Scinder en {word} : " + (f"{many} repères" if many > 1 else "un repère"),
        "line": f"scindez-{it} en {word} : " + ("une part à chaque repère" if many > 1 else "une part au repère") + (", une reste ici" if stays else ""),
    }


def _stay_tip(state, b, moves, tight: dict | None = None) -> dict:
    """Une bande qui passe l'hiver des que les autres suivent leur conseil ;
    tight : sa prevision, les autres partis, A LA LIMITE (_safe : aucun
    geste ne fait mieux ; le conseil le dit, et son plus bas)."""
    _who, it, she = _name(state, b)
    world = state.world
    reach = 2 * FORAGE_RADIUS + 2
    others = [
        state.bands[i] for i in sorted(moves)
        if i in state.bands and i != b.id and hex_distance_wrapped(state.bands[i].position, b.position, world.width, world.wrap_x) <= reach
    ]
    names = " et ".join(_name(state, o)[0] for o in others[:2]) or "les autres bandes"
    after = f"quand {names} aur{'ont' if len(others) > 1 else 'a'} suivi {'leurs fiches' if len(others) > 1 else 'sa fiche'}"
    if tight is not None:
        # A LA LIMITE (2026-12-12, tour 8 quater) : le plan ne la dit jamais
        # « passera l'hiver » quand sa fiche dira « à la limite ».
        text = f"gardez-{it} ici : {she} sera à la limite {after} (au plus bas environ {tight['low']} vivres) ; aucun geste ne fait mieux"
    else:
        text = f"gardez-{it} ici : {she} passera l'hiver {after}"
    return {
        # Qui doit suivre sa fiche pour qu'elle passe (objectifs.waiting_on :
        # la fiche le dit au lieu des morts d'une bande qui resterait seule).
        "names": names, "many": len(others) != 1, "tight": tight is not None, "low": tight["low"] if tight is not None else None,
        "kind": "rester", "icon": "camp", "marks": [],
        "text": text,
        "short": "Rester ici",
        "line": f"gardez-{it} ici : les autres suivent leur fiche" if len(others) > 1 else f"gardez-{it} ici : {names} suit sa fiche",
    }


def winter_tips(state, band, prov: dict | None) -> list[str]:
    """CE QUI SERT A CETTE BANDE (la fiche, l'alerte, la barre, le risque) :
    les conseils du plan d'hiver du peuple (winter_plan), en phrases. Dans la
    semaine du monde (le risque de disette, "_risk_pending") et le texte du
    risque qui ne se dit pas au journal ("_risk_quick" : _risks) : seulement
    ce qui ne cherche pas de lieu (systems.FOOD_ADVICE)."""
    if prov is None:
        return []
    if state.__dict__.get("_risk_pending") or state.__dict__.get("_risk_quick"):
        advice = list(systems.parts(systems.FOOD_ADVICE, state, band, prov))
        return [text for text, ok in advice if ok] + [text for text, ok in advice if not ok]
    return [tip["text"] for tip in plan_of(state, band)]


def tip_head(tip: str) -> str:
    """Un conseil en peu de mots (la place fixe de la fiche : deux lignes) :
    le geste, sans son explication apres " : " ("apprenez Fumage et sechage
    (Savoirs)", "menez-la a 14 lieues au nord (environ 4 semaines de
    marche)"). Scinder garde ou va chaque moitie (2026-12-09, tour 6 : "Conseil
    : scindez-le." ne disait pas ou) : "scindez-le : une moitie au repere (5
    lieues au sud, ...), l'autre reste ici"."""
    cut = tip.find(" ; ") if tip.startswith("scindez-") else tip.find(" : ")
    return tip[:cut] if cut > 0 else tip


def advice_line(tips: list[str]) -> str:
    """Des conseils en une phrase : "a, b, ou c" ; "" sans conseil. Des
    conseils qui ont eux-memes des virgules se separent par " ; " (en jouant,
    2026-12-08 : "..., environ 145 vivres de plus pour l'hiver, apprenez
    Huttes et campements..." ne se lisait plus)."""
    if not tips:
        return ""
    sep = " ; " if any("," in tip for tip in tips) else ", "
    advice = sep.join(tips[:-1]) + sep + "ou " + tips[-1] if len(tips) > 1 else tips[0]
    return advice[:1].upper() + advice[1:] + "."


def loss_words(prov: dict) -> str:
    """LE RISQUE D'UNE RESERVE EN DONNEES (la ligne d'une nouvelle, d'une
    alerte ; 2026-12-10, tour 7 : une ligne au plus, mesuree a la largeur des
    nouvelles et de la colonne) : "-13 en hiver", "-3 au printemps", "-2 en
    chemin", "-1 cette semaine", "a la limite". Le moment
    est celui de la fiche (dead_moment) ; les semaines sont sur la fiche et
    dans la bulle. "a la limite" : aucun mort prevu."""
    out, dead = prov.get("out"), prov.get("dead", 0)
    if out is None:
        # A LA LIMITE : aucun mort prevu (bands.food_verdict "juste" ; un
        # manque, si petit soit-il, se dit avec ses morts : 2026-12-12, tour
        # 8 quater).
        return "à la limite" if food_verdict(prov) == "juste" else ""
    if emptied(prov):
        return f"−{dead} cette semaine" if dead else "réserve vide"
    moment = dead_moment(prov)
    return f"−{dead} {moment}" if dead else f"vide {moment}"


def food_warning_head(state, band, prov: dict) -> str:
    """La ligne du risque d'une bande (DISETTE_HEAD) : "le clan de Diar, -13
    en hiver"."""
    lead = band.leader.name if band.leader is not None else ""
    word = unit_word(state, band)[0] if lead else "une de vos bandes"
    who = f"{word} {francais.de(lead)}" if lead else word
    return francais.relire(f"{who}, {loss_words(prov)}")


def food_warning_text(state, band, prov: dict) -> str:
    """LE RISQUE D'UNE BANDE EN UNE PHRASE (la prevision : "vide" ou "juste") :
    qui, quand, combien de morts, et le premier conseil (le plan d'hiver :
    winter_tips). COURTE (2026-12-09, le joueur : "le but c'est pas d'inonder
    l'UI de paves d'information" ; la nouvelle du risque faisait dix lignes) :
    la nouvelle du risque, le medaillon, le journal la disent ; le detail
    (la cause, les nombres, tous les conseils) est dans la bulle de la fiche
    et de l'alerte (objectifs.food_rows)."""
    lead = band.leader.name if band.leader is not None else ""
    word, fem = unit_word(state, band) if lead else ("une bande", True)
    clan = not fem
    who = f"{word[:1].upper()}{word[1:]} {francais.de(lead)}" if lead else "Une de vos bandes"
    il = "elle" if fem else "il"
    out = prov["out"]
    walk = prov.get("walk") or 0
    if out is None:
        what = f"à la limite (au plus bas environ {prov['low']} vivres, {low_when(prov, short=False)})"
    elif emptied(prov):
        what = "réserve vide, la faim vient cette semaine" + (" (en chemin)" if walk else "")
    elif walk and out <= walk:
        what = f"vide en chemin, dans environ {francais.nombre(out, 'semaine')}"
    elif walk:
        what = f"là où {il} va, vide dans environ {francais.nombre(out, 'semaine')}{when_empty(prov, clan, short=True)}"
    else:
        what = f"vide dans environ {francais.nombre(out, 'semaine')}{when_empty(prov, clan, short=True)}"
    dead = prov.get("dead", 0)
    cost = f" (environ {population.lost_words(dead, band)})" if dead else ""
    tips = winter_tips(state, band, prov)
    todo = f" Conseil : {tip_head(tips[0])}." if tips else ""
    return francais.relire(f"{who} : {what}{cost}.{todo}")


def larder_words(prov: dict | None) -> str:
    """D'OU VIENNENT SES VIVRES (2026-12-08, tour 5) : " (et ceux du
    campement, 183)" quand la prevision mange la reserve du lieu ou elle est
    (bands.provisions "larder_used") ; "" sinon."""
    if prov is None or prov.get("larder_used", 0) < 1:
        return ""
    where = places.larder_word(prov.get("larder_kind"), places.OF_LARDER)
    if prov.get("larder_mates", 0) >= 1:
        # Partage avec d'autres bandes de son peuple : sa part (sites.larder_food).
        return f" (et sa part {where}, {prov['larder']} sur {prov['larder_all']})"
    return f" (et ceux {where}, {prov['larder']})"


def low_words(prov: dict) -> str:
    """Le plus bas de la prevision, en mots : "386 vivres", et ", campement
    compris" quand la reserve du lieu y est comptee (bands.provisions
    "larder" ; 2026-12-08, tour 5, en jouant : la jauge disait 157 et la
    ligne "au plus bas, environ 386 vivres (maintenant)"). Partage avec
    d'autres bandes : sa part (larder_share) ; QUI D'AUTRE Y MANGE se dit a
    la suite (sharers_line)."""
    words = f"{prov['low']} vivres"
    if prov.get("larder", 0) >= 1:
        words += ", " + places.larder_word(prov.get("larder_kind"), places.WITH_LARDER)
    return words


def sharers_line(state, prov: dict | None) -> str:
    """PARTAGE, QUI D'AUTRE Y MANGE (2026-12-12, tour 8 quater ; le testeur A
    : « au plus bas 277 vivres, sa part de la cache comprise », qui d'autre
    a une part ? ; le testeur B : Deposer faisait tomber le plus bas de 40 a
    19, et rien ne disait que le clan voisin mangeait aussi au campement) :
    " Le clan de Raar y mange aussi." quand la prevision compte un lieu
    partage (bands.provisions "larder_with") ; "" sinon."""
    who = sharers_words(state, prov) if prov is not None and prov.get("larder", 0) >= 1 else ""
    if not who:
        return ""
    many = " et " in who or who[:1].isdigit()
    return f" {who[:1].upper()}{who[1:]} y {'mangent' if many else 'mange'} aussi."


def sharers_words(state, prov: dict | None) -> str:
    """LES AUTRES BANDES QUI MANGENT LA RESERVE DU LIEU (bands.provisions
    "larder_with") : "le clan de Raar", "la bande d'Ilta et le clan de
    Raar", "3 autres bandes" ; "" : personne (ou pas de partie). Une bande
    qui s'en va (une marche : son chemin) n'y mange pas (2026-12-12, tour 8
    quater, joue sur la bande de 78 du testeur B : scindee en quatre, celle
    qui reste lisait « 3 autres bandes y mangent aussi », les trois en route
    vers leur repere ; la prevision, elle, ne leur donnait rien : rien ne
    leur manque la ou elles vont)."""
    if state is None or prov is None:
        return ""
    ids = [i for i in prov.get("larder_with") or () if i in state.bands and state.bands[i].population > 0 and not state.bands[i].path]
    if not ids:
        return ""
    if len(ids) > 2:
        return francais.nombre(len(ids), "autre bande", "autres bandes")
    return " et ".join(_name(state, state.bands[i])[0] for i in ids)


def _risk_mal(self, state, tid):
    for b in _bands(state, tid):
        if b.population < 75:
            continue
        if any(o.id != b.id and o.population > 0 and points.lieux(state.world, o, b) <= 3 for o in state.bands.values()):
            return "Des bandes nombreuses vivent serrées : une fièvre pourrait courir, surtout l'été. Scindez les grosses bandes, écartez-les."
    return ""


def _risk_gibier(self, state, tid):
    if _has_village(state, tid):
        return ""
    heart = chiefs.chief_band(state, tid)
    if heart is None or heart.village:
        return ""
    hexes = state.world.hexes_in_radius(heart.position, 5)
    mean = sum(state.world.exhaustion(h) for h in hexes) / max(1, len(hexes))
    if mean < 0.86:
        return "Le pays du chef s'épuise (gibier, baies). Partez chasser ailleurs avant qu'il ne soit vide."
    return ""


def _risk_rouille(self, state, tid):
    if not 10 <= state.clock.week <= 26 or "jachere" in state.tribes[tid].knowledge:
        return ""
    if any(len(s.data.fields) >= 3 and not annees.dry(state, s.hex) for s in _villages(state, tid)):
        remede = "le savoir Jachère l'éloigne"
        if systems.fn("arbre.allume")(state):
            remede = "ce qui l'éloigne : " + (systems.fn("arbre_lu.vient_de")("jachere") or "laisser reposer la terre")
        return f"Beaucoup de champs jamais mis au repos : la rouille des blés guette ({remede})."
    return ""


def _risk_mal_betes(self, state, tid):
    for site in _villages(state, tid):
        band = _village_band(state, site)
        if band is not None and band.population >= 100 and places.has(site, "enclos"):
            return "Un gros village vit serré avec ses bêtes : le mal des bêtes peut naître et voyager par vos routes."
    return ""


def _risk_crue(self, state, tid):
    if not 1 <= state.clock.week <= 12:
        return ""
    if any(state.world.terrain(s.hex) in (Terrain.VALLEE, Terrain.COTE) and not annees.dry(state, s.hex) for s in _villages(state, tid)):
        return "Au printemps, l'eau peut sortir de son lit près de vos villages : gardez des vivres pour relever les digues."
    return ""


Disette.risk = _risk_disette
MalQuiCourt.risk = _risk_mal
GibierEpuise.risk = _risk_gibier
Rouille.risk = _risk_rouille
MalDesBetes.risk = _risk_mal_betes
Crue.risk = _risk_crue


SPECS: dict[str, Spec] = {s.id: s for s in (Disette(), MalQuiCourt(), GibierEpuise(), GrandHiver(), GrandPassage(), Rassemblement(), Rouille(), MalDesBetes(), Crue(), GrandsTravaux(), RouteDuSel(), Chefferies(), Surproduction(), Effondrement(), Revolte(), RevolteTributaires())}

# Les effets qui ne sont pas des etapes : actions et prix (tech.SITUATION_EFFECTS).
EXTRA_EFFECTS = {
    "sit:grand_hiver:abri": ("Réfugiés dans les vallées", {"winter_famine": 0.75}),
    "sit:grand_hiver:fume": ("Viande fumée", {"stock_weeks": 4}),
    "sit:gibier:maigre": ("Un pays maigre", {"food": _food(0.92)}),
    "sit:passage:prix": ("Maîtres de la chasse", {"food": _food(1.10, (Terrain.PLAINE, Terrain.STEPPE))}),
    "sit:rassemblement:prix": ("Hôtes du rassemblement", {"diplo": 10, "diffusion": 0.2}),
    "sit:rouille:sol": ("Sols usés par la rouille", {"soil_loss": 1.3}),
    "sit:mal_betes:abattage": ("Bêtes abattues", {"village_food": 0.85}),
    "sit:mal_betes:troupeaux": ("Troupeaux décimés", {"village_food": 0.8}),
    "sit:crue:boue": ("Champs envasés", {"field_yield": 0.85}),
    "sit:travaux:prix": ("Le grand monument", {"prestige_gain": 1.3, "stability": 5}),
    "sit:effondrement:prix": ("Marché refuge", {"trade_price": 1.15, "diplo": 5}),
    "sit:sel:prix": ("Carrefour des échanges", {"diplo": 8, "gifts": 1.3}),
    "sit:chefferies:prix": ("Chefferie dominante", {"diplo": 15, "loyalty": 5}),
}


def effect_ids(tribe) -> list:
    """Les effets en cours, lus par tech.bonuses (systems.EFFECT_FIELDS)."""
    return [e[0] for e in (getattr(tribe, "situation_effects", None) or [])]


def effect_specs() -> dict:
    """id -> (nom, effets) : les etapes de chaque situation, et les autres."""
    out = dict(EXTRA_EFFECTS)
    for spec in SPECS.values():
        for i, (name, _text, eff) in enumerate(spec.stages):
            if eff:
                out[spec.effect_id(i)] = (f"{spec.name} : {name.lower()}", eff)
    return out


# --- le cycle -----------------------------------------------------------------------------


def active(state) -> list:
    return [s for s in getattr(state, "situations", []) if not s.outcome]


def of_tribe(state, tid: int, ended: bool = False) -> list:
    out = [s for s in getattr(state, "situations", []) if tid in s.participants and (ended or not s.outcome)]
    return sorted(out, key=lambda s: (bool(s.outcome), s.started, s.uid))


def find(state, uid: int):
    return next((s for s in getattr(state, "situations", []) if s.uid == uid), None)


def grant_effect(tribe, effect_id: str, until: int) -> None:
    """Un effet de situation (une action, un prix) jusqu'a la semaine until."""
    effects = [e for e in tribe.situation_effects if e[0] != effect_id]
    effects.append([effect_id, int(until)])
    tribe.situation_effects = effects
    tech.invalidate()


def join(state, inst, tid: int) -> None:
    if tid in inst.participants or tid not in state.tribes:
        return
    inst.participants[tid] = {"score": 0.0, "joined": state.tick_count, "acted": {}, "pop0": sum(b.population for b in _bands(state, tid))}
    spec = SPECS[inst.sid]
    if inst.outcome == "":
        what = "Une crise commence" if spec.kind == CRISE else "Une conjoncture commence"
        _note(state, tid, LogKind.DECOUVERTE, f"{what} : {spec.name}. {spec.about}", inst.center)


def _busy(state, sid: str, tids) -> bool:
    """Ce peuple vit deja cette situation, ou l'a vecue il y a peu."""
    spec = SPECS[sid]
    for s in getattr(state, "situations", []):
        if s.sid != sid:
            continue
        if not s.outcome and (tids is None or any(t in s.participants for t in tids)):
            return True
    last = getattr(state, "situation_last", {})
    for t in (tids or [0]):
        if state.tick_count - last.get(f"{sid}:{t}", -10 ** 6) < spec.cooldown:
            return True
    return False


def _start(state, spec, center, radius, tids, data) -> Situation:
    uid = state.next_situation_uid
    state.next_situation_uid += 1
    inst = Situation(uid, spec.id, state.tick_count, state.tick_count + spec.months * MONTH, center, radius, data=dict(data))
    state.situations.append(inst)
    for t in tids or []:
        join(state, inst, t)
    starter = getattr(spec, "start", None)
    if starter is not None:
        starter(state, inst)
    return inst


def monthly(state) -> None:
    """Chaque mois : de nouvelles situations naissent de leur contexte, celles
    en cours avancent (jauge, score, etapes, effets), certaines finissent ;
    l'IA agit dans les siennes."""
    systems.drive(monthly_steps(state))


def monthly_steps(state):
    """monthly en morceaux (sim._week_steps) : chaque sorte de situation,
    chaque situation en cours (candidates_steps quand une sorte en a)."""
    if not getattr(state, "story", False):
        return
    for sid in sorted(SPECS):
        spec = SPECS[sid]
        yield
        many = getattr(spec, "candidates_steps", None)
        found = (yield from many(state)) if many is not None else spec.candidates(state)
        for center, radius, tids, data in found:
            if _busy(state, sid, tids):
                continue
            if _rand(state, sid, "debut") < spec.chance(state):
                _start(state, spec, center, radius, tids, data)
                break
    for inst in sorted(active(state), key=lambda s: s.uid):
        yield
        spec = SPECS[inst.sid]
        for tid in [t for t in inst.participants if not _alive(state, t)]:
            del inst.participants[tid]
        if not inst.participants:
            _finish(state, inst, "finie")
            continue
        spec.month(state, inst)
        if spec.kind == CRISE:
            inst.progress += spec.natural
        inst.progress = max(0.0, min(100.0, inst.progress))
        _ai(state, inst)
        if not inst.participants:
            _finish(state, inst, "finie")
        elif spec.kind == CRISE and inst.progress >= 100.0:
            _finish(state, inst, "resolue")
        elif state.tick_count >= inst.until:
            _finish(state, inst, "ratee" if spec.kind == CRISE else "finie")
    _sync_effects(state)
    _prune(state)
    # Les risques du mois ; la disette, elle, se regarde a la fin de chaque
    # semaine (week_end). Le plan d'hiver ne se fait plus ici chaque mois
    # (2026-12-10, tour 6 quater : la semaine du mois coutait trois fois
    # celle de la 0.34, la vitesse 5 reculait) : seulement quand la nouvelle
    # du risque va le dire au journal (_risks_steps) ; l'ecran fait le sien
    # (Renderer.remember_week_steps, Play._plan_frame).
    yield from _risks_steps(state, only=tuple(sid for sid in sorted(SPECS) if sid not in WEEKLY_RISKS))


# Les risques qui se regardent chaque semaine (week_end) : ceux qui viennent
# vite (la disette : quelques semaines d'hiver suffisent a vider une reserve).
WEEKLY_RISKS = ("disette",)


def week_end(state) -> None:
    """week_end_steps d'un coup."""
    systems.drive(week_end_steps(state))


def week_end_steps(state):
    """A LA FIN DE CHAQUE SEMAINE (systems.WEEK_END, sim.tick_steps : la
    semaine faite, son pas compte) : les risques de WEEKLY_RISKS, d'apres la
    prevision d'entre deux semaines, CELLE QUE L'ECRAN MONTRE : faite ici une
    fois et partagee avec lui (bands.share_forecast ; 2026-12-10, tour 6
    quater : le monde la faisait au milieu de la semaine, "_risk_pending",
    puis l'ecran la refaisait a la fin ; deux previsions par bande et par
    semaine, la vitesse 5 reculait). Le risque dit exactement ce que la fiche
    dit. En morceaux (_risks_steps)."""
    if getattr(state, "story", False):
        yield from _risks_steps(state, only=WEEKLY_RISKS, share=True)


def _risks_steps(state, only: tuple | None = None, pending: bool = False, share: bool = False):
    """_risks EN MORCEAUX (2026-12-09, tour 6, aucune image figee par le
    plan ni par la prevision : 14 a 20 ms d'un bloc dans la semaine du monde,
    une prevision par bande du joueur) : les previsions de la disette d'abord,
    en morceaux (bands.risk_forecast_steps : celles que _risk_disette ferait,
    sur la meme partie, rien ne bouge entre deux morceaux d'une semaine),
    gardees le temps de _risks ("_risk_seen" : chacune lue une fois, sinon
    refaite) ; puis _risks. pending : au milieu de la semaine (la prevision
    rejoue d'abord la semaine en cours ; "_risk_pending" n'est pose que
    pendant _risks : l'ecran qui dessine entre deux morceaux ne le voit
    jamais). share : a la fin de la semaine (week_end), chaque prevision est
    aussi celle de l'ecran (bands.share_forecast)."""
    seen = {}
    spec = SPECS.get("disette")
    watched = []
    if spec is not None and spec.kind == CRISE and (only is None or "disette" in only):
        for tid in humans(state):
            if tid not in state.tribes or not _alive(state, tid):
                continue
            if any(s.sid == "disette" for s in of_tribe(state, tid)):
                continue
            watched.append(tid)
            for b in _bands(state, tid, village=False):
                prov = yield from risk_forecast_steps(state, b, pending)
                seen[b.id] = (pending, prov)
                if share and prov is not None and not pending:
                    share_forecast(state, b, prov)
                yield
    # LE PLAN D'HIVER SEULEMENT POUR LA NOUVELLE QUI LE DIT (2026-12-10, tour 6
    # quater : fait chaque mois dans la semaine du monde, il coutait le quart
    # de la semaine, et la vitesse 5 reculait sous celle de la 0.34) : le
    # risque se dit au journal une fois par risk_every ; son conseil est
    # alors le premier du plan, fait ici, en morceaux, sur la partie de cet
    # instant (le meme plan qu'avant : la meme nouvelle). Le reste du temps,
    # le texte garde au bandeau (situation_risks, que l'ecran ne montre pas :
    # il dit disette_shown) donne les conseils qui ne cherchent pas de lieu
    # ("_risk_quick" : winter_tips).
    if not pending:
        for tid in watched:
            ids = [b.id for b in _bands(state, tid, village=False) if b.id in seen and menaced(seen[b.id][1])]
            if not _note_due(state, "disette", tid) and not _new_menaced(state, tid, ids):
                continue
            state.__dict__["_risk_quick"] = True
            try:
                said = disette_text(state, tid, lambda b: seen[b.id][1] if b.id in seen else risk_forecast(state, b, False))
            finally:
                state.__dict__.pop("_risk_quick", None)
            if said:
                yield from plan_steps(state, tid)
    state.__dict__["_risk_seen"] = seen
    if pending:
        state.__dict__["_risk_pending"] = True
    try:
        _risks(state, only)
    finally:
        state.__dict__.pop("_risk_seen", None)
        if pending:
            state.__dict__.pop("_risk_pending", None)


def _risks(state, only: tuple | None = None) -> None:
    """Les crises qui menacent chaque joueur (Spec.risk) : au bandeau
    (state.situation_risks), et une fois au journal (pas plus d'une fois
    par Spec.risk_every pour la meme). Les conjonctures ne previennent pas.
    only : ces risques-la seulement (les autres gardent leur texte)."""
    old = getattr(state, "situation_risks", {}) or {}
    out = {}
    last = state.situation_last
    for tid in humans(state):
        if tid not in state.tribes or not _alive(state, tid):
            continue
        living = {s.sid for s in of_tribe(state, tid)}
        found = [r for r in old.get(tid, []) if only is not None and r[0] not in only]
        for sid in sorted(SPECS):
            spec = SPECS[sid]
            if spec.kind != CRISE or sid in living or (only is not None and sid not in only):
                continue
            due = _note_due(state, sid, tid)
            if sid in WEEKLY_RISKS and not due:
                # UNE BANDE MENACEE DE NOUVEAU SE DIT (2026-12-12, tour 8
                # quater, le testeur A : a l'an 5, Urraur menace apres Urar,
                # et la nouvelle ne le nommait pas ; le testeur B : le clan
                # de Maeeta retombait dans la faim, le temps s'arretait, et
                # rien au Journal) : chaque bande a sa memoire, comme la
                # faim qui arrete le temps (partie.Play._hunger_warning).
                seen = state.__dict__.get("_risk_seen") or {}
                ids = [b.id for b in _bands(state, tid, village=False) if b.id in seen and menaced(seen[b.id][1])]
                due = _new_menaced(state, tid, ids)
            if not due:
                # Pas de nouvelle : le texte du bandeau, sans le plan d'hiver
                # (_risks_steps ; l'ecran dit le sien : disette_shown).
                state.__dict__["_risk_quick"] = True
            state.__dict__.pop("_risk_head", None)
            try:
                text = spec.risk(state, tid)
            finally:
                state.__dict__.pop("_risk_quick", None)
            head = state.__dict__.pop("_risk_head", None)
            named = state.__dict__.pop("_risk_bands", ())
            if sid in WEEKLY_RISKS:
                # La memoire de chaque bande s'efface la semaine ou elle n'est
                # plus menacee : quand elle le redevient, elle se dit.
                mark = f"risque:{sid}:{tid}:"
                for key in [k for k in last if k.startswith(mark) and int(k[len(mark):]) not in named]:
                    last.pop(key)
            if not text:
                if sid in WEEKLY_RISKS:
                    # UNE FAIM QUI REVIENT SE DIT DE NOUVEAU (2026-12-12, tour 8
                    # ter, le testeur B : a l'an 5, la faim du clan d'Ilta
                    # revenait apres une semaine ou une marche la sauvait ; le
                    # temps s'arretait de nouveau, mais ni « Disette » ni la
                    # ligne du journal : dits une fois par an et par peuple).
                    # La semaine ou plus aucune bande n'est menacee, le risque
                    # se reveille : quand il revient, il se dit, comme l'arret
                    # du temps (partie.HUNGER_GONE_WEEKS). Les risques du mois
                    # (epidemie...) gardent risk_every : un risque qui va et
                    # vient d'un mois a l'autre remplirait le journal.
                    last.pop(f"risque:{sid}:{tid}", None)
                continue
            found.append([sid, text])
            if due:
                last[f"risque:{sid}:{tid}"] = state.tick_count
                for bid in named:
                    last[f"risque:{sid}:{tid}:{bid}"] = state.tick_count
                # UNE LIGNE, LE DETAIL DANS LA BULLE (2026-12-10, tour 7, le
                # testeur : cinq lignes dans les nouvelles et le journal) : la
                # disette dit qui, combien et quand (DISETTE_HEAD) ; les
                # autres risques, leur nom ; la phrase est le detail.
                line = f"{DISETTE_HEAD}{head}" if head else f"Risque : {spec.name.lower()}."
                _note(state, tid, LogKind.SURVIE, line, detail=text)
        if found:
            out[tid] = sorted(found)
    state.situation_risks = out


def _new_menaced(state, tid: int, ids) -> bool:
    """Une de ces bandes menacees (menaced) n'a pas ete nommee par la
    nouvelle « Disette » depuis qu'elle l'est (_risks)."""
    last = state.situation_last
    return any(f"risque:disette:{tid}:{bid}" not in last for bid in ids)


def _note_due(state, sid: str, tid: int) -> bool:
    """Le risque sid de ce peuple se dirait au journal s'il menace (pas plus
    d'une fois par Spec.risk_every : _risks)."""
    spec = SPECS[sid]
    return state.tick_count - state.situation_last.get(f"risque:{sid}:{tid}", -10 ** 6) >= getattr(spec, "risk_every", 2 * YEAR)


def risks_of(state, tid: int) -> list:
    """[[sid, texte]] : les crises qui menacent ce peuple (calcule chaque mois)."""
    return list(getattr(state, "situation_risks", {}).get(tid, []))


def _finish(state, inst, outcome: str) -> None:
    spec = SPECS[inst.sid]
    inst.outcome = outcome
    inst.ended = state.tick_count
    if spec.kind == CONJONCTURE:
        ranked = sorted(inst.participants.items(), key=lambda kv: (-kv[1]["score"], kv[0]))
        scored = [t for t, p in ranked if p["score"] > 0]
        if len(inst.participants) >= 2 and scored:
            inst.winner = scored[0]
            inst.outcome = "gagnee"
    last = state.situation_last
    for t in inst.participants:
        last[f"{inst.sid}:{t}"] = state.tick_count
    last[f"{inst.sid}:0"] = state.tick_count
    if spec.kind == CRISE and not inst.participants:
        # Le peuple qui la vivait a disparu (la disette l'a tue) : plus
        # personne a qui rendre ses comptes, et end lisait son premier peuple
        # (2026-12-28, un petit monde de steppe : la semaine s'arretait la).
        return
    spec.end(state, inst)
    if spec.kind == CRISE:
        text = {"resolue": f"La crise est surmontée : {spec.name.lower()} est derrière vous. Tout redevient comme avant.", "ratee": f"{spec.name} : la crise n'a pas été surmontée à temps."}.get(outcome, f"{spec.name} : c'est fini.")
        for t in inst.participants:
            _note(state, t, LogKind.DECOUVERTE, text, inst.center)


def _sync_effects(state) -> None:
    """Les effets des etapes en cours sur leurs peuples ; les effets dates
    (actions, prix) jusqu'a leur echeance."""
    stage_of: dict[int, set] = {}
    for inst in active(state):
        spec = SPECS[inst.sid]
        if not spec.stages:
            continue
        eff = spec.stages[min(inst.stage, len(spec.stages) - 1)][2]
        if not eff:
            continue
        for tid in inst.participants:
            # Une situation a lieu : seuls les peuples qui y sont la vivent.
            if inst.radius > 0 and not any(in_zone(state, inst, b.position) for b in _bands(state, tid)):
                continue
            stage_of.setdefault(tid, set()).add(spec.effect_id(min(inst.stage, len(spec.stages) - 1)))
    changed = False
    for tid in sorted(state.tribes):
        tribe = state.tribes[tid]
        old = [list(e) for e in tribe.situation_effects]
        dated = [e for e in old if e[1] >= 0 and e[1] > state.tick_count]
        live = [[e, -1] for e in sorted(stage_of.get(tid, ()))]
        new = dated + live
        if new != old:
            tribe.situation_effects = new
            changed = True
    if changed:
        tech.invalidate()


def _prune(state) -> None:
    state.situations = [s for s in state.situations if not s.outcome or state.tick_count - s.ended < KEEP_ENDED]


# --- les actions ------------------------------------------------------------------------------


def action_block(state, inst, tid: int, action_id: str) -> str:
    """Pourquoi ce peuple ne peut pas faire cette action ("" : il peut)."""
    if inst is None or inst.outcome:
        return "Cette situation est finie"
    if tid not in inst.participants:
        return "Votre peuple n'y est pas"
    spec = SPECS[inst.sid]
    action = next((a for a in spec.actions if a.id == action_id), None)
    if action is None:
        return "?"
    last = inst.participants[tid]["acted"].get(action_id, -10 ** 6)
    wait = action.cooldown - (state.tick_count - last)
    if wait > 0:
        return f"Encore {wait} semaine{'s' if wait > 1 else ''} avant de recommencer"
    tribe = state.tribes[tid]
    if action.prestige and tribe.prestige < action.prestige:
        return f"Il faut {action.prestige} de prestige"
    if action.vivres:
        have = sum(max(0.0, b.stock - b.population) for b in _bands(state, tid))
        if have < action.vivres:
            return f"Il faut {action.vivres} vivres en réserve"
    return ""


def act(state, uid: int, tid: int, action_id: str) -> str:
    """Faire une action ; rend le texte du resultat (ou pourquoi pas)."""
    inst = find(state, uid)
    why = action_block(state, inst, tid, action_id)
    if why:
        return why
    spec = SPECS[inst.sid]
    action = next(a for a in spec.actions if a.id == action_id)
    tribe = state.tribes[tid]
    tribe.prestige -= action.prestige
    if action.vivres:
        _pay_vivres(state, tid, action.vivres)
    inst.participants[tid]["acted"][action_id] = state.tick_count
    inst.progress = max(0.0, min(100.0, inst.progress + action.progress))
    p = inst.participants[tid]
    if action.score:
        p["score"] = max(0.0, p["score"] + (action.score if action.score >= 1 else p["score"] * action.score))
    hook = getattr(spec, "act", None)
    if hook is not None:
        hook(state, inst, tid, action_id)
    if spec.kind == CRISE and inst.progress >= 100.0:
        _finish(state, inst, "resolue")
        _sync_effects(state)
    return f"{action.label} : fait."


def _ai(state, inst) -> None:
    """L'IA prend ses actions : la premiere qu'elle peut, souvent."""
    spec = SPECS[inst.sid]
    for tid in sorted(inst.participants):
        tribe = state.tribes.get(tid)
        if tribe is None or tribe.is_player:
            continue
        if _rand(state, inst.uid, "ia", tid) >= 0.35:
            continue
        for action in spec.actions:
            if action.score < 0:
                continue
            if not action_block(state, inst, tid, action.id):
                act(state, inst.uid, tid, action.id)
                break


# --- pour l'ecran -------------------------------------------------------------------------------


def ranking(inst) -> list:
    return sorted(inst.participants.items(), key=lambda kv: (-kv[1]["score"], kv[0]))


def months_left(state, inst) -> int:
    return max(0, -(-(inst.until - state.tick_count) // MONTH))


def effect_lines(inst) -> list:
    spec = SPECS[inst.sid]
    if not spec.stages:
        return []
    eff = spec.stages[min(inst.stage, len(spec.stages) - 1)][2]

    class _Shim:
        id = spec.effect_id(inst.stage)
        effects = eff

    return tech.effect_lines(_Shim) if eff else []


# --- sauvegarde ---------------------------------------------------------------------------------


def to_json(inst) -> dict:
    return {
        "uid": inst.uid,
        "sid": inst.sid,
        "started": inst.started,
        "until": inst.until,
        "center": None if inst.center is None else [inst.center.q, inst.center.r],
        "radius": inst.radius,
        "stage": inst.stage,
        "progress": inst.progress,
        "participants": [[tid, p] for tid, p in sorted(inst.participants.items())],
        "data": inst.data,
        "outcome": inst.outcome,
        "ended": inst.ended,
        "winner": inst.winner,
    }


def from_json(d: dict):
    if d.get("sid") not in SPECS:
        return None
    parts = {}
    for tid, p in d.get("participants", []):
        parts[int(tid)] = {
            "score": float(p.get("score", 0.0)),
            "joined": int(p.get("joined", 0)),
            "acted": {str(k): int(v) for k, v in p.get("acted", {}).items()},
            "pop0": int(p.get("pop0", 0)),
        }
    c = d.get("center")
    return Situation(
        int(d["uid"]), str(d["sid"]), int(d["started"]), int(d["until"]),
        None if c is None else Hex(int(c[0]), int(c[1])), int(d.get("radius", 0)), int(d.get("stage", 0)),
        float(d.get("progress", 0.0)), parts, dict(d.get("data", {})), str(d.get("outcome", "")), int(d.get("ended", -1)), int(d.get("winner", 0)),
    )


def copy_all(situations) -> list:
    import copy

    return copy.deepcopy(situations)
