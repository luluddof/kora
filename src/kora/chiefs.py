"""Chefs, clans et emprise.

Chaque bande a un chef de bande (nom, age, traits, renommee). Le chef de
la tribu est le chef d'UNE de ces bandes : sa bande est le coeur de la
tribu. Les autres clans lui sont plus ou moins attaches (Band.loyalty) :
chaque mois l'attachement va vers une cible (distance au chef, zone
d'influence, prestige, traits, famine, savoirs...). UNE SEULE ECHELLE, avant
comme apres le premier village : sous OBEY, il n'obeit plus ; sous FAITHFUL,
a partir du premier village du peuple, un clan prepare son depart
(Band.autonomy) ; pret, il part : il fonde son village. Un clan reste nomade
d'un peuple fixe S'ELOIGNE, et cela se lit dans le meme attachement
(HEART_*, borne et dite). UNE SEULE VERITE pour l'ecran, l'IA et la
simulation : clan_view. Le clan du joueur qui est pret POSE LA QUESTION (la
carte « Un clan veut son village », vocabulaire en bas du module ; « Le clan
veut partir » vient d'un affront, events_data).
Le monde plein (peoples.MAX_LIVING_TRIBES), un clan pret a fonder son
peuple ATTEND une place (Band.waits_since, waiting_clans, has_room) : le
plus ancien part le premier quand une place se libere (releve.py).
Les chefs vieillissent et meurent ; l'heritier (ou le plus renomme)
succede. N'importe ni pygame ni render.
"""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field

from src.kora import francais
from src.kora import points
from src.kora import bands, batiments, chiefdom, diplo, events, influence, peoples, places, population, sites, systems, tech, villages
from src.kora.log import LogKind
from src.kora.types import Person, Tribe, stay_order
from src.kora.gamestate import PLAYER_TRIBE_ID, note, shown_between_weeks
from src.kora.peoples import (
    CULTURES,
    civ_of,
    culture_for_place,
    culture_of,
    free_color,
    kin_color,
    living_tribe_ids,
    make_name,
)

OBEY = 40.0
VISIT_RANGE = 3
VISIT_GAIN = 10.0
HONOR_COST = 5
HONOR_GAIN = 20.0
HONOR_EVERY = 26
DRIFT = 0.25
PRESTIGE_WEIGHT = 0.2
FAITHFUL = 60.0
# Ou il vit : au coeur des terres du peuple, dans ses terres (influence).
CORE_PART = 15.0
ZONE_PART = 10.0
# APRES LE PREMIER VILLAGE (2026-12-21 : UNE SEULE VERITE, L'ATTACHEMENT). Le
# chef vit au village ; un clan reste nomade s'eloigne de coeur, d'annee en
# annee, et cela se lit dans son attachement : la raison « Le chef vit au
# village depuis N ans » (HEART_BASE, puis HEART_YEAR par an, HEART_MAX au
# plus ; HEART_NEAR fois cela a NEAR lieues d'un de ses villages). Chaque
# village de plus de la civilisation l'eloigne encore (HEART_VILLAGE).
# Un clan FIDELE (FAITHFUL et plus) ne part JAMAIS. Dessous, il prepare son
# depart (Band.autonomy, 0 a 100 : AUTONOMY_MONTH par mois, plus AUTONOMY_GAP
# par point d'attachement qui manque) ; redevenu fidele, il y renonce peu a
# peu (AUTONOMY_BACK). Avant, l'independance etait un second compteur, qui
# montait meme a 100 d'attachement : un clan « 100 fidele » s'en allait.
# LA RAISON A SA BORNE, ET ELLE EST DITE (2026-12-21, le troisieme testeur :
# « Le chef vit au village depuis N ans », -28 a l'an 11, -54 a l'an 20, sans
# fin visible ; tous les clans glissaient vers le depart) : « À l'écart du
# village (11 ans, au plus −54) ». C'EST LA VIE DU CLAN, PAS LE LIEU DU CHEF
# (2026-12-22, le quatrieme testeur : un chef nomade a une lieue du clan, et
# « Chef loin, au village »). HEART_MAX (90, -54 pres
# d'un village) atteint en neuf ans. Elle reste forte : c'est elle qui fait
# partir les clans des peuples fixes, et leurs villages font ceux du monde
# (la vision, P3). Mesure (2026-12-22, graines 11 et 23, 30 ans) : a 40, 43
# et 52 villages a l'an 30 au lieu de 70 ; a 90, ceux d'avant.
# UNE ECHELLE, AVANT COMME APRES LE VILLAGE (2026-12-21, le troisieme
# testeur : « sous 20, le clan peut partir » avant, « sous 60, il prepare son
# depart » apres) : sous OBEY il n'obeit plus, partout ; sous FAITHFUL il
# prepare son depart, a partir du premier village du peuple (settled). Avant,
# aucun clan ne prepare son depart : la meme regle pour tous les peuples
# fondait 5 peuples de plus aux ans 5 a 8 et retardait les villages du monde.
HEART_BASE = 8.0
HEART_YEAR = 9.0
HEART_MAX = 90.0
HEART_NEAR = 0.6
HEART_VILLAGE = (4.0, 20.0)
AUTONOMY_MONTH = 2.0
AUTONOMY_GAP = 0.2
AUTONOMY_BACK = 3.0
# UN CLAN DU JOUEUR QUI PART EST UNE DECISION (la carte « clan_depart ») : une
# a la fois, et ASK_EVERY semaines au moins entre deux (le drapeau ASKED du
# peuple). Le retenir : du prestige (events_data) ; son attachement revient a
# STAY_LOYALTY, et STAY_YEARS ans d'eloignement s'oublient.
ASKED = "clan_demande"
ASK_EVERY = 26
STAY_LOYALTY = 80.0
STAY_YEARS = 3
# Un clan de l'IA trop petit pour fonder un village (villages.MIN_FOUND_POP)
# va vivre au sien, s'il est a HOME_CALL lieues, avec un toit pour tous et
# tant de semaines de vivres.
AI_HOME_FOOD = 8.0
HONOR_AUTONOMY = 15.0

NEAR_VILLAGE = 5.0
# « Beaucoup de clans » : tant par clan de plus que CLANS_FREE, a chacun.
CLANS_FREE, CLAN_COST = 4, 2.0
# Un depart se prevoit a tant de mois au plus (departure_months) ; plus loin,
# il ne se dit pas. LEAVING : il part bientot (sa couleur, son alerte).
FORESEE = 13 * 15
LEAVING = 12
MAX_NOTABLES = 3
AMBITIOUS_NOTABLE = -6.0
BATTLE_DEATH = 0.08
START_LOYALTY = 80.0


@dataclass(frozen=True)
class Trait:
    id: str
    name: str
    weight: float
    effects: dict = field(default_factory=dict)


TRAITS: dict[str, Trait] = {
    t.id: t
    for t in (
        Trait("chasseur", "Grand chasseur", 1.0, {"food": 1.08}),
        Trait("guerrier", "Guerrier", 1.0, {"combat": 1.10}),
        Trait("sage", "Sage", 0.8, {"learn": 1.10}),
        Trait("rassembleur", "Rassembleur", 0.7, {"loyalty_all": 10, "loyalty_own": 5}),
        Trait("genereux", "Généreux", 0.8, {"loyalty_own": 5, "gifts": 1.25, "relations": 3}),
        Trait("prudent", "Prudent", 0.9, {"famine": 0.85}),
        Trait("ambitieux", "Ambitieux", 0.8, {"loyalty_own": -15, "winter_prestige": 1}),
        Trait("querelleur", "Querelleur", 0.5, {"loyalty_all": -5, "relations": -5}),
        Trait("robuste", "Robuste", 0.8, {"death": 0.5}),
        Trait("fragile", "De santé fragile", 0.5, {"death": 2.0}),
        Trait("conteur", "Conteur", 0.6, {"winter_prestige": 1, "loyalty_all": 3}),
        Trait("fidele", "Fidèle", 0.8, {"loyalty_own": 15}),
        Trait("tueur_loups", "Tueur de loups", 0.0, {"loyalty_own": 5}),
    )
}


def trait_lines(trait: Trait) -> list[str]:
    e = trait.effects
    out = []
    if "food" in e:
        out.append(f"Sa bande : {tech._pct(e['food'])} de nourriture")
    if "combat" in e:
        out.append(f"Sa bande : {tech._pct(e['combat'])} de force au combat")
    if "famine" in e:
        out.append(f"Sa bande : {tech._pct(e['famine'])} de morts de faim")
    if "loyalty_own" in e:
        v = e["loyalty_own"]
        out.append(f"Son clan : {'+' if v >= 0 else ''}{v} d'attachement")
    if "death" in e:
        out.append("Vit plus longtemps" if e["death"] < 1 else "Risque de mourir plus tôt")
    if "learn" in e:
        out.append(f"Chef de la tribu : {tech._pct(e['learn'])} d'apprentissage")
    if "loyalty_all" in e:
        v = e["loyalty_all"]
        out.append(f"Chef de la tribu : {'+' if v >= 0 else ''}{v} d'attachement pour tous les clans")
    if "gifts" in e:
        out.append(f"Chef de la tribu : cadeaux {tech._pct(e['gifts'])}")
    if "relations" in e:
        v = e["relations"]
        out.append(f"Chef de la tribu : {'+' if v >= 0 else ''}{v} de relation avec tous les peuples")
    if "winter_prestige" in e:
        out.append(f"Chef de la tribu : +{e['winter_prestige']} prestige à la fin de l'hiver")
    return out


# --- personnes ----------------------------------------------------------------


def _new_pid(state) -> int:
    pid = max(getattr(state, "next_person_id", 1), 1)
    state.next_person_id = pid + 1
    return pid


def new_person(state, tribe, age: int | None = None, traits: tuple | None = None, renown: int | None = None) -> Person:
    rng = state.story_rng
    taken = [b.leader.name for b in state.bands.values() if b.leader is not None and b.tribe_id == tribe.id]
    name = make_name(rng, culture_of(tribe), taken)
    if age is None:
        age = rng.randint(20, 38)
    if traits is None:
        traits = _roll_traits(rng)
    if renown is None:
        renown = rng.randint(3, 15)
    return Person(_new_pid(state), name, state.clock.year - age, tuple(traits), renown)


def _roll_traits(rng) -> tuple:
    pool = [t for t in TRAITS.values() if t.weight > 0]
    count = 1 if rng.random() < 0.7 else 2
    out: list[str] = []
    for _ in range(count):
        total = sum(t.weight for t in pool if t.id not in out)
        pick = rng.random() * total
        for t in pool:
            if t.id in out:
                continue
            pick -= t.weight
            if pick <= 0:
                out.append(t.id)
                break
    # Deux traits contraires : on garde le premier.
    clash = ({"robuste", "fragile"}, {"fidele", "ambitieux"}, {"genereux", "querelleur"})
    for pair in clash:
        if pair <= set(out):
            out = out[:1]
    return tuple(out)


def age(state, person: Person) -> int:
    return state.clock.year - person.born


def describe(state, person: Person | None) -> str:
    if person is None:
        return "?"
    traits = ", ".join(TRAITS[t].name for t in person.traits if t in TRAITS)
    base = f"{person.name} ({age(state, person)} ans)"
    return f"{base} · {traits}" if traits else base


def _trait(person: Person | None, key: str, default):
    if person is None:
        return default
    value = default
    for t in person.traits:
        e = TRAITS.get(t)
        if e is None or key not in e.effects:
            continue
        v = e.effects[key]
        value = value * v if isinstance(default, float) else value + v
    return value


# --- qui est chef --------------------------------------------------------------


def chief_band(state, tid: int):
    tribe = state.tribes.get(tid)
    if tribe is None or not tribe.chief_band:
        return None
    band = state.bands.get(tribe.chief_band)
    if band is None or band.tribe_id != tid or band.population <= 0:
        return None
    return band


def chief_of(state, tid: int) -> Person | None:
    band = chief_band(state, tid)
    return band.leader if band is not None else None


def is_chief_band(state, band) -> bool:
    tribe = state.tribes.get(band.tribe_id)
    return tribe is not None and tribe.chief_band == band.id


def obeys(state, band) -> bool:
    """Le joueur (ou l'IA de la tribu) peut donner des ordres a cette bande."""
    if is_chief_band(state, band):
        return True
    tribe = state.tribes.get(band.tribe_id)
    if tribe is None or not tribe.chief_band:
        return True
    return band.loyalty >= OBEY


def helps(state, band) -> bool:
    """Vient en renfort de ses soeurs (un clan indocile ne vient pas)."""
    return obeys(state, band)


def mood(state, band) -> str:
    """UN MOT pour un clan, et il dit vrai : « fidèle » ne part pas ;
    « s'éloigne », encore attache, partira si rien ne change ; « distant »
    prepare son depart (seulement chez un peuple fixe : avant le village,
    aucun clan ne le prepare) ; « indocile » n'obeit plus ; « au départ ».
    « en route » : il va vivre au village."""
    if is_chief_band(state, band):
        return "bande du chef"
    if bands.going_home(state, band):
        return "en route"
    if band.autonomy >= 100.0 and gains_autonomy(state, band):
        return "au départ"
    if band.loyalty < OBEY:
        return "indocile"
    if band.loyalty < FAITHFUL and gains_autonomy(state, band):
        return "distant"
    return "fidèle" if departure_months(state, band) is None else "s'éloigne"


# Le mot -> le risque (0 : aucun, a 3 : il part) : la couleur de sa jauge, de
# son jeton et de l'onglet Tribu.
RISKS = {"fidèle": 0, "bande du chef": 0, "en route": 0, "s'éloigne": 1, "distant": 1, "indocile": 2, "au départ": 3}


def risk(state, band) -> int:
    """Le vrai risque de perdre ce clan (RISKS ; dans l'annee : 3)."""
    r = RISKS[mood(state, band)]
    if r in (1, 2):
        months = departure_months(state, band)
        if months is not None and months <= LEAVING:
            return 3
    return r


# --- effets des traits ------------------------------------------------------------


def band_food(band) -> float:
    return _trait(band.leader, "food", 1.0)


def forage_mult(state, band, h) -> float:
    """systems.FORAGE_MULT : le trait du chef de la bande (Grand chasseur),
    comme sim.collect_food_steps."""
    return band_food(band)


def band_combat(band) -> float:
    return _trait(band.leader, "combat", 1.0)


def band_famine(band) -> float:
    return _trait(band.leader, "famine", 1.0)


def learn_mult(state, tid: int) -> float:
    return _trait(chief_of(state, tid), "learn", 1.0)


def gifts_mult(state, tid: int) -> float:
    return _trait(chief_of(state, tid), "gifts", 1.0)


def winter_prestige(state, tid: int) -> int:
    return _trait(chief_of(state, tid), "winter_prestige", 0)


# --- attachement --------------------------------------------------------------------


def apart_since(state, band) -> int:
    """La semaine depuis laquelle ce clan vit loin du chef : le premier
    village, ou le jour ou il a quitte un village (Band.apart)."""
    return max(state.tribes[band.tribe_id].settled_at, band.apart)


def settled(state, band) -> bool:
    """Le peuple de ce clan a son premier village."""
    tribe = state.tribes.get(band.tribe_id)
    return tribe is not None and tribe.settled_at >= 0


def heart_away(weeks: int, near: bool) -> float:
    """« Le chef vit au village » apres tant de semaines a l'ecart, borne
    (HEART_MAX), moins pres d'un village (HEART_NEAR)."""
    return min(HEART_MAX, HEART_BASE + HEART_YEAR * weeks / 52.0) * (HEART_NEAR if near else 1.0)


# Les mois apres lesquels « Le chef vit au village » ne grandit plus.
HEART_MONTHS = math.ceil((HEART_MAX - HEART_BASE) / HEART_YEAR * 13.0)


def _apart_parts(state, band, near=None, months: int = 0) -> list[tuple[str, float]]:
    """CE QUI ELOIGNE UN CLAN RESTE NOMADE d'un peuple fixe (HEART_*) ; dans
    `months` mois, si l'on veut le prevoir."""
    if not gains_autonomy(state, band) or not settled(state, band):
        return []
    if near is None:
        near = villages.nearest_village(state, band, villages.NEAR) or 0
    parts = []
    weeks = max(0, state.tick_count - apart_since(state, band)) + 4 * months
    # (un clan ne depuis n'a pas vecu ces annees : il les tient de sa bande)
    years = weeks // 52 if band.born <= apart_since(state, band) else 0
    since = f"{francais.nombre(years, 'an')}, " if years else ""
    away = heart_away(weeks, bool(near))
    most = heart_away(4 * HEART_MONTHS, bool(near))
    # Jusqu'ou elle ira (la ligne du clan dit ou il va a la longue :
    # target_later) ; elle se dit toujours, atteinte ou non (le testeur :
    # -54 a l'an 20, il croyait qu'elle ne s'arretait jamais). Courte : la
    # colonne de Tribu coupait « (au plus » (joue, 2026-12-22).
    parts.append((f"À l'écart du village ({since}au plus −{most:.0f})", -away))
    if near:
        parts.append((f"Près {francais.de(places.name(near))}", NEAR_VILLAGE))
    own = len(sites.of_tribe(state, band.tribe_id, "village"))
    count = own + chiefdom.kin_villages(state, band.tribe_id) if own else 0
    if count > 1:
        parts.append((f"{count} villages dans votre civilisation : il veut le sien", -min(HEART_VILLAGE[1], HEART_VILLAGE[0] * (count - 1))))
    return parts


def loyalty_parts(state, band, near=None, months: int = 0) -> list[tuple[str, float]]:
    """Raisons de la cible d'attachement d'un clan, lisibles."""
    tribe = state.tribes.get(band.tribe_id)
    if tribe is None:
        return []
    bonus = tech.bonuses(tribe)
    parts: list[tuple[str, float]] = [("Base", 70.0)]
    heart = chief_band(state, band.tribe_id)
    chief = heart.leader if heart is not None else None
    if heart is None:
        parts.append(("Pas de chef", -15.0))
    else:
        reach = bonus.chief_reach
        d = points.lieux(state.world, band, heart)
        if d > reach:
            parts.append((f"Loin du chef ({francais.lieues(d)}, emprise {reach})", -min(40.0, 0.8 * (d - reach))))
        if band.population > heart.population:
            parts.append(("Plus nombreux que le clan du chef", -10.0))
    world, here = state.world, points.point_of(state.world, band)
    ours = influence.part_au_point(world, here, band.tribe_id)
    if ours >= influence.CORE_MIN:
        parts.append(("Ici, on vous suit", CORE_PART))
    elif ours >= influence.ZONE_MIN:
        parts.append(("Ici, on vous suit un peu", ZONE_PART))
    other = influence.chez_un_autre(world, here, band.tribe_id)
    if other and other in state.tribes:
        parts.append((f"Chez les {state.tribes[other].name}", -10.0))
    parts.append(("Prestige de la tribu", (tribe.prestige - 40) * PRESTIGE_WEIGHT))
    if chief is not None:
        v = _trait(chief, "loyalty_all", 0)
        if v:
            parts.append((f"Chef {', '.join(TRAITS[t].name.lower() for t in chief.traits if t in TRAITS)}", float(v)))
    own = _trait(band.leader, "loyalty_own", 0)
    if own:
        names = ", ".join(TRAITS[t].name.lower() for t in band.leader.traits if t in TRAITS)
        parts.append((f"Chef de bande {names}", float(own)))
    if state.tick_count - band.famine_tick <= 8:
        parts.append(("Famine récente", -10.0))
    if state.sites:
        parts.extend(villages.loyalty_parts(state, band))
    parts.extend(_apart_parts(state, band, near=near, months=months))
    for notable in band.notables:
        if "ambitieux" in notable.traits:
            parts.append((f"Un ancien ambitieux ({notable.name})", AMBITIOUS_NOTABLE))
            break
    count = clans(state, band.tribe_id)
    if count > CLANS_FREE:
        parts.append((f"Beaucoup de clans ({count})", -CLAN_COST * (count - CLANS_FREE)))
    if bonus.loyalty:
        parts.append(("Savoirs (rites, chefferie...)", float(bonus.loyalty)))
    if band.village and state.sites:
        site = places.site_of(state, band)
        if site is not None:
            s = (villages.stability(state, site, band) - villages.STABILITY_BASE) * 0.3
            if abs(s) >= 1:
                parts.append(("Stabilité du village", s))
    if band.leader is not None and tribe.heir == band.leader.pid:
        parts.append(("Héritier désigné", 10.0))
    if sites.camp_at(state, band) is not None:
        parts.append(("Au campement", 5.0))
    return [(label, round(v, 1)) for label, v in parts if abs(v) >= 0.5]


def loyalty_target(state, band) -> float:
    return max(0.0, min(100.0, sum(v for _l, v in loyalty_parts(state, band))))


def target_later(state, band, extra: float = 0.0) -> float:
    """OU IL VA A LA LONGUE : la cible d'attachement quand « Le chef vit au
    village » ne grandira plus (HEART_MONTHS) ; la cible d'aujourd'hui pour un
    clan d'un peuple nomade (2026-12-21, le troisieme testeur : « attachement
    97, monte vers 100 ; il part dans environ 12 ans », la raison qui grandit
    ne se disait pas). extra : une raison de plus, avant les bornes 0 et 100
    (steady_at)."""
    if not gains_autonomy(state, band) or not settled(state, band):
        return max(0.0, min(100.0, loyalty_target(state, band) + extra))
    return max(0.0, min(100.0, sum(v for _l, v in loyalty_parts(state, band, months=HEART_MONTHS)) + extra))


def steady(state, band, extra: float = 0.0) -> float:
    """OU SON ATTACHEMENT SE TIENT A LA LONGUE, s'il reste ou il est : sa
    cible (target_later), plus haut si le chef passe le voir (VISIT_GAIN par
    mois contre DRIFT : VISIT_GAIN / DRIFT de plus), 100 au plus."""
    level = target_later(state, band, extra)
    if _visited(state, band, chief_band(state, band.tribe_id)):
        level += VISIT_GAIN / DRIFT
    return max(0.0, min(100.0, level))


def steady_at(state, band, h) -> float:
    """steady s'il vivait en `h` (une marche promise : events.march_risk, la
    pastille « attachement », la nouvelle). A LA LONGUE, le lieu ou vit un
    clan devient le coeur des terres du peuple (sa presence : influence,
    meme un clan de 10 y depasse CORE_MIN) : compte comme tel (joue, le
    troupeau : la carte disait « vers 44 », le clan s'est tenu a 59, le coeur
    des terres en plus)."""
    spot, extra = _there(state, band, h)
    return steady(state, spot, extra)


def _there(state, band, h) -> tuple:
    """(ce clan s'il vivait en `h`, ce que ses terres y ajouteront : steady_at)."""
    spot = copy.copy(band)
    spot.position = h
    spot.fu = spot.fv = -1
    spot.aim_u = spot.aim_v = -1
    spot.path = []
    ours = influence.part_au_point(state.world, points.center(h), band.tribe_id)
    if ours >= influence.CORE_MIN:
        return spot, 0.0
    return spot, CORE_PART - (ZONE_PART if ours >= influence.ZONE_MIN else 0.0)


# Un lieu n'explique un depart que s'il coute au moins tant d'attachement.
FAR_COST = 5.0
# La regle, en mots (sous Alt) : ses vrais nombres.
FAR_RULE = f"À plus de {places.NEAR} lieues d'un village, un clan perd peu à peu {HEART_MAX:.0f} d'attachement ({HEART_MAX * HEART_NEAR:.0f} plus près)"


def lives_at(state, band, h, more: int = 0) -> dict:
    """CE QUE DEVIENDRAIT SON ATTACHEMENT S'IL VIVAIT EN `h`, AVANT DE L'Y
    ENVOYER (2026-12-25, le deuxieme joueur neuf : le conseil « envoyez-le
    vivre plus loin » suivi, un clan a 2 semaines du village perd 90
    d'attachement et part dans l'annee ; la bulle du lieu ne disait que la
    marche et l'hiver) : la regle elle-meme (steady_at, departure_months), pas
    une autre. more : des clans de plus (une scission : -2 chacun, passe
    quatre). {"now", "then" : a la longue la-bas, "leaves" : il s'y detachera
    (sous FAITHFUL chez un peuple fixe, sous OBEY sinon), "months" : il part
    (None : non), "why" : ce qui l'y detache, en mots ; "" si ce n'est pas le
    lieu}."""
    spot, extra = _there(state, band, h)
    if more:
        extra -= CLAN_COST * more if clans(state, band.tribe_id) >= CLANS_FREE else 0.0
    then = steady(state, spot, extra)
    fixed = gains_autonomy(state, band)
    out = {"now": band.loyalty, "then": then, "leaves": False, "months": None, "why": ""}
    if is_chief_band(state, band) or band.village or band.kind == "armee" or then >= (FAITHFUL if fixed else OBEY):
        return out
    out["leaves"] = True
    out["months"] = departure_months(state, spot, extra=extra)
    # Ce que ce lieu lui coute, la plus grande raison.
    costs = []
    homes = sites.of_tribe(state, band.tribe_id, "village")
    if fixed and homes and villages.nearest_village(state, spot, villages.NEAR) is None:
        near = min(homes, key=lambda s: (points.lieux(state.world, s, spot), s.id))
        costs.append((HEART_MAX * (1.0 - HEART_NEAR), f"trop loin {francais.de(places.name(near))}"))
    heart = chief_band(state, band.tribe_id)
    if heart is not None:
        over = points.lieux(state.world, spot, heart) - tech.bonuses(state.tribes[band.tribe_id]).chief_reach
        costs.append((min(40.0, 0.8 * over), "trop loin du chef"))
    other = influence.chez_un_autre(state.world, points.center(h), band.tribe_id)
    if other and other in state.tribes:
        costs.append((10.0, f"chez les {state.tribes[other].name}"))
    cost, why = max(costs, default=(0.0, ""))
    out["why"] = why if cost >= FAR_COST else ""
    return out


def far_words(state, band, h, more: int = 0) -> str:
    """AVANT L'ENVOI, CE LIEU LE DETACHE (lives_at) : « trop loin d'Anmae :
    attachement 70 → 9, départ en 10 mois » ; "" : il y reste fidele, ou ce
    n'est pas ce lieu. Les memes mots partout : la bulle du lieu, les conseils
    de vivres (situations)."""
    got = lives_at(state, band, h, more)
    if not got["leaves"] or not got["why"] or got["then"] >= got["now"]:
        return ""
    end = f", départ en {when_short(got['months'])}" if got["months"] is not None else "" if gains_autonomy(state, band) else ", il n'obéira plus"
    return f"{got['why']} : attachement {got['now']:.0f} → {got['then']:.0f}{end}"


def clans(state, tid: int) -> int:
    """Les bandes d'un peuple qui comptent dans « Beaucoup de clans »."""
    return sum(1 for b in state.bands.values() if b.tribe_id == tid and b.population > 0 and b.kind != "armee")


def apart_words(state, band) -> str:
    """Ou vit ce clan qui veut son village : « à 14 lieues d'Anmae », « tout
    près d'Anmae ». Plus de duree (2026-12-21, « depuis 10 ans » pour un clan ne
    27 semaines plus tot ; 2026-12-25, « depuis 12 ans » pour un clan qu'on
    venait de scinder : le compte part du premier village du peuple, personne
    ne l'a vecu ainsi) ; la distance se voit, et elle est la cause."""
    homes = sites.of_tribe(state, band.tribe_id, "village")
    if not homes:
        return "loin de tout"
    near = min(homes, key=lambda s: (points.lieux(state.world, s, band), s.id))
    d = points.lieux(state.world, near, band)
    return f"{francais.a_lieues(d) if d > 1 else 'tout près'} {francais.de(places.name(near))}"


def monthly(state) -> None:
    """Attachement des clans, visites du chef, departs ; morts des chefs."""
    systems.drive(monthly_steps(state))


def monthly_steps(state):
    """monthly en morceaux (sim._week_steps, systems.run_steps) : un peuple
    a la fois, et le depart d'un clan emancipe (sa recherche d'une terre :
    ai.head_for_new_land_steps ; 2026-12-02, l'an 48 : 330 ms d'une traite)."""
    for tid in sorted(state.tribes):
        yield
        tribe = state.tribes[tid]
        bands = [b for b in state.bands.values() if b.tribe_id == tid and b.population > 0]
        if not bands:
            continue
        heart = chief_band(state, tid)
        if heart is None:
            _succession(state, tid, dead=None)
            heart = chief_band(state, tid)
        for band in sorted(bands, key=lambda b: b.id):
            if (heart is not None and band.id == heart.id) or band.kind == "armee":
                # Une troupe obeit : c'est ce qui la fait troupe.
                band.loyalty = 100.0
                continue
            target = loyalty_target(state, band)
            band.loyalty += (target - band.loyalty) * DRIFT
            if _visited(state, band, heart):
                band.loyalty = min(100.0, band.loyalty + VISIT_GAIN)
            band.loyalty = max(0.0, min(100.0, band.loyalty))
        for band in sorted(bands, key=lambda b: b.id):
            if band.id not in state.bands or is_chief_band(state, band) or band.kind == "armee":
                continue
            if (
                not tribe.is_player
                # Un peuple fixe laisse partir ses clans : ils fonderont leurs
                # villages (_apart_parts ; un ancien comme les autres). Avant
                # son village, l'IA honore un clan qui n'obeit plus (il ne
                # fonderait pas : villages.found_block).
                and tribe.settled_at < 0
                and not band.village
                and band.loyalty < OBEY
                and tribe.prestige >= 20
                and not can_honor(state, band.id)
                and state.story_rng.random() < 0.5
            ):
                # L'IA tient ses clans : elle honore celui qui s'eloigne.
                honor(state, band.id)
        yield from _grow_autonomy_steps(state, tribe)
    yield
    _deaths(state)


def _visited(state, band, heart) -> bool:
    """Le chef passe voir ce clan (il est tout pres). Un chef qui vit au
    village ne court plus les clans : etre pres du village compte autrement
    (_apart_parts)."""
    return heart is not None and not (heart.village and gains_autonomy(state, band)) and points.lieux(state.world, band, heart) <= VISIT_RANGE


def gains_autonomy(state, band) -> bool:
    """Un clan nomade d'un peuple fixe (ni village, ni troupe, ni la bande du
    chef) : sous FAITHFUL, il prepare son depart. Avant le premier village du
    peuple, aucun (la mesure : HEART_*)."""
    tribe = state.tribes.get(band.tribe_id)
    return (
        tribe is not None
        and tribe.settled_at >= 0
        and not band.village
        and band.kind != "armee"
        and band.population > 0
        and not is_chief_band(state, band)
    )


def autonomy_rate(state, band, loyalty: float | None = None) -> float:
    """CE QUE LE CLAN PREPARE SON DEPART par mois : rien tant qu'il est
    fidele (il y renonce), d'autant plus qu'il s'est detache."""
    if not gains_autonomy(state, band):
        return 0.0
    return _autonomy_rate(band.loyalty if loyalty is None else loyalty)


def _autonomy_rate(loyalty: float) -> float:
    if loyalty >= FAITHFUL:
        return -AUTONOMY_BACK
    return AUTONOMY_MONTH + AUTONOMY_GAP * (FAITHFUL - loyalty)


def departure_months(state, band, loyalty: float | None = None, autonomy: float | None = None, back: int = 0, spent: int = 0, extra: float = 0.0) -> int | None:
    """DANS COMBIEN DE MOIS CE CLAN PARTIRA SI RIEN NE CHANGE (None : il ne
    part pas, ou pas avant FORESEE mois) : les memes mois que la simulation
    (monthly_steps, _grow_autonomy_steps), joues d'avance avec les raisons
    d'aujourd'hui et le temps qui passe. loyalty, autonomy, back (des
    semaines d'eloignement oubliees), spent (le prestige que le geste coute),
    extra (une raison de plus : lives_at) : et si (honor_effect, _chips_stay)."""
    if not gains_autonomy(state, band) or bands.going_home(state, band):
        return None
    mine = band.loyalty if loyalty is None else loyalty
    ready = band.autonomy if autonomy is None else autonomy
    # Un clan a la fois (ASK_EVERY) : pret, il attend que l'autre soit parti ;
    # sa carte posee, c'est maintenant.
    wait = max(0, state.tribes[band.tribe_id].flags.get(ASKED, 0) - state.tick_count) // 4
    if ready >= 100.0:
        return 0 if asked(state, band) else wait
    near = villages.nearest_village(state, band, villages.NEAR) or 0
    # Les raisons d'aujourd'hui, sans celles du chef au village, qui
    # grandissent avec les mois (_apart_parts ; rien avant le village).
    apart = max(0, state.tick_count - apart_since(state, band))
    weeks = max(0, apart - back)
    fixed = settled(state, band)

    def away(months: int) -> float:
        return heart_away(weeks + 4 * months, bool(near)) if fixed else 0.0

    base = sum(v for _l, v in loyalty_parts(state, band, near=near)) + (heart_away(apart, bool(near)) if fixed else 0.0)
    base += extra - PRESTIGE_WEIGHT * spent
    visit = VISIT_GAIN if _visited(state, band, chief_band(state, band.tribe_id)) else 0.0
    steady = HEART_MONTHS if fixed else 0
    for month in range(1, FORESEE + 1):
        target = max(0.0, min(100.0, base - away(month)))
        mine = max(0.0, min(100.0, min(100.0, mine + (target - mine) * DRIFT + visit)))
        ready = max(0.0, min(100.0, ready + _autonomy_rate(mine)))
        if ready >= 100.0:
            return max(month, wait)
        if month > steady and mine >= FAITHFUL and target >= FAITHFUL:
            return None
    return None


def asked(state, band) -> bool:
    """La carte de son depart attend le joueur (avant le village : « Le clan
    veut partir » ; apres : « Un clan veut son village »)."""
    return events.waits_for(state, "clan_depart", band.id) or events.waits_for(state, "clan_part", band.id)


def departure_text(state, band) -> str:
    """LE DELAI, POUR TOUTES SES FICHES (la bande, l'onglet Tribu) : « part
    dans environ 3 ans » (la phrase dit « il » devant) ; ou sa place dans la
    file si le monde est plein ; "" : il ne part pas."""
    if not gains_autonomy(state, band):
        return ""
    if band.autonomy >= 100.0 and band.waits_since >= 0:
        months = max(0, (state.tick_count - band.waits_since) // 4)
        return f"attend une place pour partir ({rank_text(queue_rank(state, band))} de la file, depuis {months} mois)"
    if asked(state, band):
        return "attend votre réponse pour partir"
    return when_text(departure_months(state, band))


def when_short(months: int | None) -> str:
    """Le meme delai, tres court : « 3 ans », « 14 mois »."""
    if months is None:
        return ""
    return f"{max(1, months)} mois" if months < 24 else f"{round(months / 13)} ans"


def clan_view(state, band) -> dict:
    """CE QUE SES FICHES DISENT D'UN CLAN (la fiche, l'onglet Tribu, son
    jeton, l'alerte, la bulle d'Honorer) : le mot et le risque (mood, risk),
    le delai s'il part ; pris entre deux semaines, comme les autres nombres de
    l'ecran. Garde tant que rien n'a change (son jeton le lit a chaque
    image)."""
    return shown_between_weeks(state, f"clan:{band.id}", lambda: _clan_memo(state, band))


def _clan_memo(state, band) -> dict:
    if state.__dict__.get("_mid_step"):
        # Lue au milieu d'une semaine, elle ne se garde pas.
        return _clan_view(state, band)
    tribe = state.tribes[band.tribe_id]
    now = (
        state.tick_count, band.loyalty, band.autonomy, band.waits_since, band.position, band.village, band.population,
        tribe.id, tribe.prestige, tribe.heir, tribe.settled_at, tribe.chief_band,
        # Une reponse donnee en pause (sa carte, « viennent vivre au village »).
        band.apart, band.order.kind, band.order.target_band_id, tribe.flags.get(ASKED, 0), asked(state, band),
    )
    box = state.__dict__.setdefault("_clan_views", {})
    hit = box.get(band.id)
    if hit is None or hit[0] != now:
        hit = box[band.id] = (now, _clan_view(state, band))
    return hit[1]


def _clan_view(state, band) -> dict:
    months = departure_months(state, band)
    # Sa carte posee, il attend la reponse, pas un mois (joue, 2026-12-22 :
    # « 58 au départ · 1 mois », la carte « Le clan veut partir » a 34 sem.).
    waiting = months == 0 and asked(state, band)
    return {
        "loyalty": band.loyalty, "word": mood(state, band), "risk": risk(state, band), "months": months,
        "when": departure_text(state, band), "short": "" if waiting else when_short(months),
    }


def win_back(state, band) -> str:
    """Le geste qui ramene un clan indocile : le chef d'un peuple fixe vit au
    village, il ne va plus le chercher. Un chef nomade deja a portee
    (« Loin du chef » n'est pas une de ses raisons) n'y change rien non plus
    (2026-12-22, le quatrieme testeur : a une lieue, « rapprochez le chef »)."""
    heart = chief_band(state, band.tribe_id)
    if heart is not None and gains_autonomy(state, band) and (
        heart.village or points.lieux(state.world, band, heart) <= tech.bonuses(state.tribes[band.tribe_id]).chief_reach
    ):
        return _honor_when(state, band)
    return f"rapprochez le chef ou {_honor_when(state, band)}"


def _honor_when(state, band) -> str:
    """« honorez-le », et quand, si c'est encore trop tot (2026-12-22, le
    quatrieme testeur : le conseil, et le bouton gris)."""
    wait = HONOR_EVERY - (state.tick_count - band.honored)
    return f"honorez-le dans {wait} sem." if wait > 0 else "honorez-le"


def when_text(months: int | None) -> str:
    if months is None:
        return ""
    if months <= 1:
        return "part ce mois-ci"
    if months < 24:
        return f"part dans environ {months} mois"
    return f"part dans environ {round(months / 13)} ans"


def _grow_autonomy(state, tribe) -> None:
    systems.drive(_grow_autonomy_steps(state, tribe))


def _grow_autonomy_steps(state, tribe):
    ready = []
    for band in sorted((b for b in state.bands.values() if b.tribe_id == tribe.id), key=lambda b: b.id):
        if not gains_autonomy(state, band) or bands.going_home(state, band):
            continue
        band.autonomy = max(0.0, min(100.0, band.autonomy + autonomy_rate(state, band)))
        if tribe.is_player and band.autonomy < 100.0:
            _warn_leaving(state, tribe, band)
        if band.autonomy >= 100.0:
            ready.append(band)
    if ready:
        # Un depart par peuple et par mois : les clans s'en vont l'un apres
        # l'autre, pas tous le meme jour. Le monde plein, ils attendent une
        # place (le plus ancien part le premier : has_room ; la releve des
        # peuples en libere, releve.py) ; on ne les fait plus rebondir sur
        # secede chaque mois (117 a 130 refus par an dans sa partie).
        first = min(ready, key=lambda b: (b.waits_since < 0, b.waits_since, -b.autonomy, b.id))
        if has_room(state, first):
            yield
            stays = yield from _settles_otherwise_steps(state, tribe, first)
            if not stays:
                yield from emancipate_steps(state, first.id)
        for band in ready:
            # Seuls ceux qui n'auraient pas de place attendent (les autres
            # partiront le mois prochain, comme avant).
            if band.tribe_id == tribe.id and band.id in state.bands and not has_room(state, band):
                _waits(state, band)


def _settles_otherwise_steps(state, tribe, band):
    """Ce clan pret a partir ne part pas aujourd'hui : le joueur decide (sa
    carte « Un clan veut son village », une a la fois, jamais pendant « Le
    clan veut partir ») ; un petit clan de l'IA va vivre a son village."""
    if not tribe.is_player:
        return _ai_goes_home(state, band)
    if tribe.flags.get(ASKED, 0) > state.tick_count:
        return True
    if any(events.waits_for(state, card, tribe_id=tribe.id) for card in ("clan_depart", "clan_part")):
        return True
    # Le chemin du village se cherche ici, par morceaux : la carte s'ouvre
    # sans figer l'ecran (110 ms a 68 lieues).
    home = bands.home_of(state, band)
    path = None
    if home is not None:
        path = yield from bands.pursuit_path_steps(state, band, home)
    posed = events.hook(
        state, "clan_depart", tribe_id=tribe.id, band_id=band.id, data={"depuis": apart_words(state, band), "chemin": int(path is not None)},
    )
    if posed:
        tribe.flags[ASKED] = state.tick_count + ASK_EVERY
    return posed


def _ai_goes_home(state, band) -> bool:
    if band.population >= villages.MIN_FOUND_POP:
        return False
    home = bands.home_of(state, band, bands.HOME_CALL)
    if home is None or room_at(state, band, home) < 0 or home.stock < AI_HOME_FOOD * home.population:
        return False
    return bands.set_march_to_band(state, band.id, home.id)


def room_at(state, band, home) -> int:
    """Les toits libres de ce village une fois ce clan arrive (negatif : il en
    manque)."""
    site = places.site_of(state, home)
    return (batiments.housing(site) if site is not None else 0) - home.population - band.population


def _warn_leaving(state, tribe, band) -> None:
    """Une ligne au Journal quand un clan se met a preparer son depart ; une
    fois (un drapeau, le temps qu'il redevienne fidele et l'oublie)."""
    key = f"clan_distant:{band.id}"
    if band.loyalty >= FAITHFUL:
        return
    if key in tribe.flags:
        return
    tribe.flags[key] = state.tick_count + 156
    months = departure_months(state, band)
    when = f" : il {when_text(months)} si rien ne change" if months is not None else ""
    _note(
        state,
        LogKind.POLITIQUE,
        f"Le clan {francais.de(_name(band))} n'écoute plus guère le village{when}.",
        band.position,
        to=tribe.id,
    )


def waiting_clans(state) -> list:
    """Les clans a 100 % d'independance qui attendent une place dans un monde
    plein, du plus ancien au plus recent."""
    out = [
        b
        for b in state.bands.values()
        if b.waits_since >= 0 and b.autonomy >= 100.0 and gains_autonomy(state, b)
    ]
    return sorted(out, key=lambda b: (b.waits_since, b.id))


def has_room(state, band) -> bool:
    """Un peuple de plus peut naitre de ce clan : le monde n'est pas plein
    (peoples.MAX_LIVING_TRIBES), et il reste une place apres les clans qui
    attendent depuis plus longtemps que lui. Sans personne qui attend : la
    regle d'avant (des places libres)."""
    free = peoples.MAX_LIVING_TRIBES - len(living_tribe_ids(state))
    if free <= 0:
        return False
    mine = (band.waits_since if band.waits_since >= 0 else state.tick_count + 1, band.id)
    ahead = sum(1 for b in waiting_clans(state) if b.id != band.id and (b.waits_since, b.id) < mine)
    return ahead < free


def queue_rank(state, band) -> int:
    """Sa place dans la file des clans qui attendent (1 : le prochain)."""
    return 1 + sum(1 for b in waiting_clans(state) if b.id != band.id and (b.waits_since, b.id) < (band.waits_since, band.id))


def rank_text(n: int) -> str:
    return f"{n}{'er' if n == 1 else 'e'}"


def _waits(state, band) -> None:
    """Le clan pret a partir n'a pas de place : il attend son tour (il
    n'obeit plus guere) ; le joueur l'apprend une fois."""
    band.loyalty = min(band.loyalty, 30.0)
    if band.waits_since >= 0:
        return
    band.waits_since = state.tick_count
    tribe = state.tribes.get(band.tribe_id)
    if tribe is not None and tribe.is_player:
        _note(
            state,
            LogKind.POLITIQUE,
            f"Le clan {francais.de(_name(band))} veut fonder son village, mais le monde est plein : il attend qu'une place se libère "
            f"({rank_text(queue_rank(state, band))} de la file ; le plus ancien part le premier).",
            band.position,
            to=tribe.id,
        )


def emancipate(state, band_id: int) -> int:
    """Le clan prend son independance : un peuple de la meme civilisation,
    sous son propre chef (secede sans rancune). Il s'en va chercher sa terre,
    loin des villages (ai.find_new_land, par systems.EMANCIPATED) : il ne s'installe pas au pied du
    village qu'il quitte."""
    return systems.drive(emancipate_steps(state, band_id))


def emancipate_steps(state, band_id: int):
    """emancipate en morceaux (la recherche de sa terre) ; sa valeur est
    celle d'emancipate."""
    new = secede(state, band_id, independence=True)
    if new:
        # Ou il part (systems.EMANCIPATED : l'IA lui cherche une terre).
        for path in systems.EMANCIPATED:
            yield from systems.run_steps(path, state, state.bands[band_id])
    return new


# --- actions -------------------------------------------------------------------


def can_honor(state, band_id: int) -> str:
    band = state.bands.get(band_id)
    if band is None:
        return "Pas de bande"
    tribe = state.tribes[band.tribe_id]
    if is_chief_band(state, band):
        return "C'est la bande du chef"
    if tribe.prestige < HONOR_COST:
        return f"Il faut {HONOR_COST} de prestige"
    wait = HONOR_EVERY - (state.tick_count - band.honored)
    if wait > 0:
        return f"Déjà honoré (encore {wait} sem.)"
    return ""


def honor_effect(state, band) -> dict:
    """CE QU'HONORER FERA (2026-12-21, le testeur : le clan honore est parti
    quand meme, et la bulle ne disait que « +20 ») : l'attachement avant et
    apres, le depart avant et apres (les memes comptes que la fiche)."""
    after = min(100.0, band.loyalty + HONOR_GAIN)
    out = {"before": band.loyalty, "after": after, "leaves": departure_months(state, band), "then": None}
    if out["leaves"] is not None:
        out["then"] = departure_months(state, band, after, max(0.0, band.autonomy - HONOR_AUTONOMY), spent=HONOR_COST)
    return out


def honor_text(state, band) -> str:
    """L'effet d'Honorer, en une ou deux lignes (la bulle du bouton)."""
    e = honor_effect(state, band)
    text = f"{HONOR_COST} de prestige : attachement {e['before']:.0f} → {e['after']:.0f}"
    if e["leaves"] is None:
        return text + "."
    # Deux delais qui s'arrondissent au meme nombre d'annees se disent en mois
    # (2026-12-22, le quatrieme testeur : « 3 ans → 3 ans »).
    short = when_short
    if e["then"] is not None and e["then"] != e["leaves"] and when_short(e["then"]) == when_short(e["leaves"]):
        short = lambda n: f"{max(1, n)} mois"  # noqa: E731
    then = "il ne part plus" if e["then"] is None else f"dans {short(e['then'])}"
    now = f"dans {short(e['leaves'])}" if e["leaves"] else "maintenant"
    return f"{text} ; départ : {now} → {then}."


def honor(state, band_id: int) -> bool:
    if can_honor(state, band_id):
        return False
    band = state.bands[band_id]
    tribe = state.tribes[band.tribe_id]
    tribe.prestige -= HONOR_COST
    band.loyalty = min(100.0, band.loyalty + HONOR_GAIN)
    band.autonomy = max(0.0, band.autonomy - HONOR_AUTONOMY)
    band.honored = state.tick_count
    if band.leader is not None:
        band.leader.renown += 3
    if tribe.is_player:
        who = band.leader.name if band.leader else "ce clan"
        _note(state, LogKind.POLITIQUE, f"Le clan de {who} est honoré (+{HONOR_GAIN:.0f} attachement).", band.position, to=tribe.id)
    return True


def can_move_chief(state, band_id: int) -> str:
    band = state.bands.get(band_id)
    if band is None:
        return "Pas de bande"
    heart = chief_band(state, band.tribe_id)
    if heart is None or heart.id == band.id:
        return "Le chef est déjà ici"
    if points.lieux(state.world, heart, band) > 1:
        return "La bande du chef doit être au même endroit"
    return ""


def move_chief(state, band_id: int) -> bool:
    """Le chef rejoint cette bande (les deux chefs de bande echangent)."""
    if can_move_chief(state, band_id):
        return False
    band = state.bands[band_id]
    heart = chief_band(state, band.tribe_id)
    band.leader, heart.leader = heart.leader, band.leader
    heart.loyalty = band.loyalty
    band.loyalty = 100.0
    state.tribes[band.tribe_id].chief_band = band.id
    return True


def can_promote(state, band_id: int, pid: int) -> str:
    band = state.bands.get(band_id)
    if band is None:
        return "Pas de bande"
    if is_chief_band(state, band):
        return "Le chef de la tribu mène ce clan"
    if not any(p.pid == pid for p in band.notables):
        return "Pas un ancien de ce clan"
    return ""


def promote(state, band_id: int, pid: int) -> bool:
    """Confier le clan a un de ses anciens (l'ancien chef rejoint les anciens)."""
    if can_promote(state, band_id, pid):
        return False
    band = state.bands[band_id]
    new = next(p for p in band.notables if p.pid == pid)
    band.notables.remove(new)
    add_notable(band, band.leader)
    band.leader = new
    if state.tribes[band.tribe_id].is_player:
        _note(state, LogKind.POLITIQUE, f"{new.name} mène désormais son clan.", band.position, to=band.tribe_id)
    return True


def set_heir(state, band_id: int) -> bool:
    band = state.bands.get(band_id)
    if band is None or band.leader is None or is_chief_band(state, band):
        return False
    tribe = state.tribes[band.tribe_id]
    tribe.heir = band.leader.pid
    band.loyalty = min(100.0, band.loyalty + 10.0)
    for other in state.bands.values():
        if other.tribe_id == tribe.id and other.id != band.id and other.leader is not None:
            if "ambitieux" in other.leader.traits:
                other.loyalty = max(0.0, other.loyalty - 5.0)
    if tribe.is_player:
        _note(state, LogKind.POLITIQUE, f"{band.leader.name} est désigné héritier.", band.position, to=tribe.id)
    return True


# --- depart d'un clan ------------------------------------------------------------------


def secede(state, band_id: int, hostile: bool = False, independence: bool = False, brothers: bool = False) -> int:
    """Le clan quitte sa tribu. Rend le peuple qu'il rejoint ou fonde (0 :
    il reste, faute de place). Independance (apres les villages) : il ne
    rejoint pas un peuple etranger, il fonde le sien, de la meme
    civilisation (le monde plein : il attend, sans perdre sa marche, et le
    plus ancien des clans qui attendent part le premier : has_room).
    brothers : on s'est quittes en freres (pas de rancune, un pacte)."""
    band = state.bands.get(band_id)
    if band is None or is_chief_band(state, band):
        # Le chef ne quitte pas son peuple (une carte "le clan veut partir"
        # decidee apres coup peut viser la bande devenue celle du chef).
        return 0
    parent = state.tribes[band.tribe_id]
    if parent.settled_at >= 0:
        # Un peuple fixe : le clan qui part fonde le sien, de la meme
        # civilisation ; il ne passe pas chez un voisin.
        independence = True
    host = 0 if independence else influence.chez_un_autre(state.world, points.point_of(state.world, band), band.tribe_id)
    joined = 0
    civ = civ_of(state, parent)
    joins = bool(
        host
        and host in state.tribes
        and state.tribes[host].prestige >= parent.prestige - 10
        and not diplo.relation(state, host, parent.id) <= -50
    )
    if not joins and not has_room(state, band):
        # Le monde est plein (ou d'autres clans attendent depuis plus
        # longtemps) : le clan attend d'avoir la place de partir (son
        # independance reste a 100, il n'obeit plus guere). Il garde sa
        # marche : on ne l'arrete plus chaque mois (2026-12-02).
        band.loyalty = min(band.loyalty, 30.0)
        return 0
    band.order = stay_order()
    band.path = []
    band.intent_prey = 0
    band.retreating = False
    band.waits_since = -1
    if joins:
        joined = host
        influence.suivre(state, band, host)
        population.change_people(state, band, host)
        band.loyalty = 60.0
        diplo.add_mod(state, host, parent.id, "debauchage", -20, actor=host)
        text = f"Le clan {francais.de(_name(band))} a rejoint les {state.tribes[host].name} !"
    else:
        tid = max(state.next_tribe_id, max(state.tribes) + 1)
        state.next_tribe_id = tid + 1
        if parent.culture == "joueur":
            culture = "souche"
        else:
            culture = parent.culture if parent.culture else culture_for_place(state.world, band.position)
        name = make_name(state.story_rng, CULTURES[culture], [t.name for t in state.tribes.values()])
        tribe = Tribe(
            tid,
            name,
            max(5, parent.prestige // 2),
            False,
            knowledge=set(parent.knowledge),
            practice=dict(parent.practice),
            culture=culture,
            color=kin_color(state, civ) if independence else free_color(state.tribes.values()),
            minor=True,
            origin=parent.id,
            founded=state.clock.year,
            cabotage=parent.cabotage,
            troupeau=parent.troupeau,
            shore_seen=parent.shore_seen,
            steppe_seen=parent.steppe_seen,
            civ=civ,
        )
        state.tribes[tid] = tribe
        influence.suivre(state, band, tid)
        population.change_people(state, band, tid)
        tribe.chief_band = band.id
        band.loyalty = 100.0
        band.autonomy = 0.0
        diplo.make_contact(state, tid, parent.id, quiet=True)
        diplo.add_mod(state, tid, parent.id, "meme_souche", 25)
        if brothers:
            diplo.add_mod(state, tid, parent.id, "en_freres", BROTHERS)
            diplo.add_pact(state, tid, parent.id, *brothers_pact(parent))
        else:
            diplo.add_mod(state, tid, parent.id, "separation", -35 if hostile else -15, actor=tid)
        joined = tid
        if brothers:
            text = (
                f"Le clan {francais.de(_name(band))} ({band.population} personnes) prend son indépendance en paix : "
                f"les {name}, un peuple frère{', vos alliés' if diplo.allied(state, tid, parent.id) else ''}."
            )
        elif parent.settled_at >= 0:
            text = (
                f"Le clan {francais.de(_name(band))} ({band.population} personnes) prend son indépendance : "
                f"les {name}, de votre civilisation, fonderont leurs propres villages sous leur propre chef."
            )
        else:
            text = (
                f"Le clan {francais.de(_name(band))} ({band.population} personnes) s'en va "
                f"et fonde son propre peuple : les {name}."
            )
    if parent.heir and band.leader is not None and parent.heir == band.leader.pid:
        parent.heir = 0
    if parent.is_player:
        _note(state, LogKind.POLITIQUE, text, band.position, to=parent.id)
    if state.tribes[joined].is_player and joined != parent.id:
        _note(state, LogKind.POLITIQUE, f"Le clan de {_name(band)} quitte les {parent.name} et vous rejoint !", band.position, to=joined)
    return joined


# Partir en freres : la relation en plus, et le pacte (une alliance si l'on
# sait en faire, sinon une treve de deux ans).
BROTHERS = 20


def brothers_pact(parent) -> tuple:
    return ("alliance",) if tech.bonuses(parent).alliance else ("treve", 104)


def _name(band) -> str:
    return band.leader.name if band.leader is not None else f"la bande {band.id}"


# --- morts et successions ------------------------------------------------------------------


def _death_risk(state, person: Person) -> float:
    """Un chef meurt comme ses gens : la table de tous (population.DEATHS ;
    2026-12-21, la sienne etait deux a trois fois plus dure), et son trait."""
    return population.yearly_risk(age(state, person)) * _trait(person, "death", 1.0) / 13.0


def _deaths(state) -> None:
    for band in sorted(state.bands.values(), key=lambda b: b.id):
        if band.leader is None or band.population <= 0:
            continue
        if state.story_rng.random() < _death_risk(state, band.leader):
            # La meme borne que le compte de l'annee (population.OLD).
            leader_dies(state, band, "de vieillesse" if age(state, band.leader) >= population.ELDER else "de maladie")


def leader_dies(state, band, cause: str, counted: bool = False) -> None:
    """Le chef de bande meurt ; un proche le remplace. Si c'etait le chef de
    la tribu : succession. Il etait l'un des siens : une personne de son age
    en moins (population.die_at) ; counted : deja parmi les morts comptes
    (la bataille)."""
    tribe = state.tribes.get(band.tribe_id)
    if tribe is None or band.leader is None:
        return
    dead = band.leader
    if not counted:
        population.die_at(band, age(state, dead))
    was_chief = tribe.chief_band == band.id
    if band.notables:
        # Un des anciens du clan prend la tete.
        band.leader = band.notables.pop(0)
    else:
        heir_age = state.story_rng.randint(18, 30)
        band.leader = new_person(state, tribe, age=heir_age, renown=max(3, dead.renown // 3))
    if tribe.heir == dead.pid:
        tribe.heir = 0
    if was_chief:
        _succession(state, tribe.id, dead=dead, cause=cause)
    elif tribe.is_player:
        _note(
            state,
            LogKind.POLITIQUE,
            f"{dead.name}, chef de clan, est mort {cause}. {band.leader.name} mène le clan.",
            band.position,
            to=tribe.id,
        )


def candidates(state, tid: int, old_band: int = 0) -> list:
    """Bandes dont le chef peut succeder, du plus au moins legitime."""
    tribe = state.tribes[tid]
    bands = [b for b in state.bands.values() if b.tribe_id == tid and b.population > 0 and b.leader is not None]

    def score(b) -> float:
        s = b.leader.renown + b.population * 0.1
        if tribe.heir and b.leader.pid == tribe.heir:
            s += 40
        if b.id == old_band:
            s += 15
        return s

    return sorted(bands, key=lambda b: (-score(b), b.id))


def _succession(state, tid: int, dead: Person | None, cause: str = "") -> None:
    tribe = state.tribes[tid]
    old = tribe.chief_band
    ranked = candidates(state, tid, old)
    if not ranked:
        tribe.chief_band = 0
        return
    if tribe.is_player and dead is not None:
        # Le joueur choisit parmi les meilleurs ; en attendant, le premier.
        crown(state, tid, ranked[0].id, quiet=True)
        if events.hook(state, "succession", tribe_id=tid, band_id=ranked[0].id, dead=dead.name, cause=cause):
            return
        _note(state, LogKind.POLITIQUE, f"{dead.name}, votre chef, est mort {cause}. {ranked[0].leader.name} lui succède.", to=tid)
        return
    crown(state, tid, ranked[0].id, quiet=True)
    if dead is not None:
        for me in _players_knowing(state, tid):
            _note(state, LogKind.POLITIQUE, f"Les {tribe.name} ont un nouveau chef : {ranked[0].leader.name}.", to=me)


def crown(state, tid: int, band_id: int, quiet: bool = False) -> None:
    """band_id devient la bande du chef ; les ambitieux ecartes se detachent."""
    tribe = state.tribes[tid]
    band = state.bands.get(band_id)
    if band is None or band.tribe_id != tid:
        return
    previous = tribe.chief_band
    tribe.chief_band = band.id
    band.loyalty = 100.0
    if tribe.heir and band.leader is not None and band.leader.pid == tribe.heir:
        tribe.heir = 0
    for other in state.bands.values():
        if other.tribe_id != tid or other.id == band.id or other.leader is None:
            continue
        if other.id == previous:
            other.loyalty = min(other.loyalty, 75.0)
        if "ambitieux" in other.leader.traits and other.leader.renown >= band.leader.renown - 5:
            other.loyalty = max(0.0, other.loyalty - 15.0)
    if not quiet and tribe.is_player:
        _note(state, LogKind.POLITIQUE, f"{band.leader.name} mène désormais la tribu.", band.position, to=tribe.id)


def _players_knowing(state, tid: int) -> list[int]:
    """Les joueurs qui connaissent ce peuple."""
    return [t.id for t in sorted(state.tribes.values(), key=lambda t: t.id) if t.is_player and t.id != tid and diplo.in_contact(state, t.id, tid)]


# --- mise en place -----------------------------------------------------------------------


def ensure(state) -> None:
    """Chaque bande a un chef, chaque tribu vivante un chef (nouvelle partie,
    ancienne sauvegarde, bande ajoutee par un test)."""
    for band in sorted(state.bands.values(), key=lambda b: b.id):
        if band.leader is None and band.tribe_id in state.tribes:
            band.leader = new_person(state, state.tribes[band.tribe_id])
    for tid in sorted(state.tribes):
        tribe = state.tribes[tid]
        if chief_band(state, tid) is not None:
            continue
        bands = [b for b in state.bands.values() if b.tribe_id == tid and b.population > 0]
        if not bands:
            continue
        heart = max(bands, key=lambda b: (b.population, -b.id))
        tribe.chief_band = heart.id
        heart.loyalty = 100.0
        if heart.leader is not None:
            heart.leader.renown = max(heart.leader.renown, 30)


def add_notable(band, person) -> None:
    """Un ancien de plus dans le clan (les plus renommes restent)."""
    if person is None:
        return
    band.notables.append(person)
    band.notables.sort(key=lambda p: (-p.renown, p.pid))
    del band.notables[MAX_NOTABLES:]


def on_split(state, parent, child) -> None:
    tribe = state.tribes.get(parent.tribe_id)
    if tribe is None:
        return
    # Un ancien du clan mene ceux qui partent (sinon, un nouveau chef).
    child.leader = parent.notables.pop(0) if parent.notables else new_person(state, tribe)
    child.autonomy = 0.0 if parent.village else parent.autonomy
    # Il quitte le village aujourd'hui : c'est aujourd'hui qu'il commence a
    # s'en eloigner (apart_since).
    child.apart = state.tick_count if parent.village else parent.apart
    # Il nait aujourd'hui (apart_words : depuis quand il vit a l'ecart).
    child.born = state.tick_count
    child.loyalty = parent.loyalty if not is_chief_band(state, parent) else max(70.0, START_LOYALTY)


def on_merge(state, keep, gone) -> None:
    """Deux bandes reunies (keep.population compte deja celle de gone) : le
    chef de keep mene, celui de gone devient un ancien ; l'attachement est
    la moyenne ponderee par les gens."""
    tribe = state.tribes.get(keep.tribe_id)
    if tribe is None:
        return
    before = max(0, keep.population - gone.population)
    if tribe.chief_band == gone.id:
        add_notable(keep, keep.leader)
        keep.leader = gone.leader
        tribe.chief_band = keep.id
        keep.loyalty = 100.0
    else:
        if not is_chief_band(state, keep):
            total = max(1, before + gone.population)
            keep.loyalty = (keep.loyalty * before + gone.loyalty * gone.population) / total
        if not keep.village:
            total = max(1, before + gone.population)
            keep.autonomy = (keep.autonomy * before + gone.autonomy * gone.population) / total
            keep.apart = (apart_since(state, keep) * before + apart_since(state, gone) * gone.population) // total
        if tribe.heir and gone.leader is not None and tribe.heir == gone.leader.pid:
            tribe.heir = 0
        if keep.kind != "armee" and gone.kind != "armee":
            add_notable(keep, gone.leader)
    for person in gone.notables:
        add_notable(keep, person)


def on_band_lost(state, band) -> None:
    """Bande detruite : son chef meurt avec elle."""
    tribe = state.tribes.get(band.tribe_id)
    if tribe is None:
        return
    if tribe.heir and band.leader is not None and tribe.heir == band.leader.pid:
        tribe.heir = 0
    if tribe.chief_band == band.id:
        tribe.chief_band = 0
        dead = band.leader
        others = [b for b in state.bands.values() if b.tribe_id == tribe.id and b.id != band.id and b.population > 0]
        if others:
            _succession(state, tribe.id, dead=dead, cause="au combat")


def after_absorb(state, actor: int, target: int) -> None:
    ensure(state)
    tribe = state.tribes.get(target)
    if tribe is not None:
        tribe.chief_band = 0


def marriage_note(state, a: int, b: int) -> None:
    ca, cb = chief_of(state, a), chief_of(state, b)
    if ca is None or cb is None:
        return
    for x, y in ((a, b), (b, a)):
        if state.tribes[x].is_player:
            other = state.tribes[y]
            _note(state, LogKind.POLITIQUE, f"Des enfants de {ca.name if x == a else cb.name} épousent ceux de {cb.name if x == a else ca.name}, chef des {other.name}.", to=x)


def battle_death(state, band) -> bool:
    """Apres une defaite, le chef de bande peut tomber."""
    if band.leader is None or band.population <= 0:
        return False
    if state.story_rng.random() >= BATTLE_DEATH:
        return False
    leader_dies(state, band, "au combat", counted=True)
    return True


def band_lines_extra(state, band) -> list[str]:
    """Lignes de la fiche de bande : chef, attachement. Ses morts de faim de
    l'annee (population.famine_line) n'y sont plus : la place fixe de la
    fiche les dit pendant la faim, la bulle des vivres ensuite
    (objectifs.band_food ; 2026-12-04, la fiche grandissait au premier mort)."""
    if band.leader is None:
        return []
    lead = describe(state, band.leader)
    if is_chief_band(state, band):
        return [f"Chef de la tribu : {lead}"]
    if band.kind == "armee":
        return [f"Chef de guerre : {lead}"]
    # L'attachement d'un clan du joueur : sa jauge le dit (render.band_gauges),
    # la ligne ne le redit pas (2026-12-08 : "Attachement 80" deux fois).
    gauge = band.tribe_id == state.viewer
    parts = [] if gauge else [f"Attachement : {band.loyalty:.0f} ({mood(state, band)})"]
    if gains_autonomy(state, band):
        # Un monde plein : il attend son tour (releve.py libere des places). Le
        # delai d'un clan du joueur : sa jauge le dit deja.
        when = departure_text(state, band)
        if when and not (gauge and when == when_text(departure_months(state, band))):
            parts.append(when)
    if band.notables:
        parts.append("anciens : " + ", ".join(p.name for p in band.notables))
    out = [f"Clan {francais.de(lead)}"]
    if parts:
        out.append("  ·  ".join(parts))
    return out


# --- la carte d'un clan qui part (events.vocabulary) ------------------------------------
# Trois reponses : qu'ils partent en freres, qu'ils viennent vivre au village
# (un toit pour chacun), qu'ils restent (un prix, du temps gagne).


def _ev_nomad(state, inst, tribe, band) -> bool:
    return tribe.settled_at < 0


def _ev_place(state, inst, tribe, band) -> bool:
    return has_room(state, band)


def _home_block(state, inst, tribe, band) -> str:
    """Pourquoi ce clan ne peut pas venir vivre au village ("" : il peut)."""
    home = bands.home_of(state, band)
    if home is None:
        return "Vous n'avez plus de village"
    room = room_at(state, band, home)
    if room < 0:
        return f"Il manque {francais.nombre(-room, 'toit')} à {places.name(places.site_of(state, home))}"
    if not inst.data.get("chemin", 1):
        return "Aucun chemin ne mène au village"
    return ""


def _ev_housed(state, inst, tribe, band) -> bool:
    return not _home_block(state, inst, tribe, band)


def _eff_brothers(state, inst, tribe, band) -> None:
    secede(state, band.id, independence=True, brothers=True)


def _eff_home(state, inst, tribe, band) -> None:
    home = bands.home_of(state, band)
    if home is not None and bands.set_march_to_band(state, band.id, home.id):
        inst.data["home"] = places.name(places.site_of(state, home))


def _eff_keep(state, inst, tribe, band, gain) -> None:
    """Le clan reste (« Le clan veut partir », avant le village) : son
    attachement monte, et il ne prepare plus son depart (il le reprendra s'il
    se detache encore ; sinon la carte revenait le mois d'apres)."""
    if is_chief_band(state, band):
        return
    band.loyalty = max(0.0, min(100.0, band.loyalty + gain))
    band.autonomy = 0.0


def _chips_keep(state, inst, tribe, band, gain) -> list:
    after = max(0.0, min(100.0, band.loyalty + gain))
    months = departure_months(state, band, after, 0.0)
    then = "il ne part plus" if months is None else f"départ : dans {when_short(months)}"
    out = [(f"attachement {band.loyalty:.0f} → {after:.0f}", "gain")] if gain else []
    return out + [(then, "gain")]


def _eff_stay(state, inst, tribe, band, price) -> None:
    tribe.prestige = max(0, tribe.prestige - price)
    band.loyalty = max(band.loyalty, STAY_LOYALTY)
    band.autonomy = 0.0
    band.apart = min(state.tick_count, apart_since(state, band) + 52 * STAY_YEARS)


def _chips_brothers(state, inst, tribe, band) -> list:
    ally = brothers_pact(tribe)[0] == "alliance"
    return [
        (f"{francais.nombre(band.population, 'personne')} s'en vont", "perte"),
        ("un peuple frère, votre allié" if ally else "un peuple frère, 2 ans de trêve", "gain"),
    ]


def _chips_home(state, inst, tribe, band) -> list:
    home = bands.home_of(state, band)
    if home is None:
        return []
    after = home.population + band.population
    # QUEL VILLAGE, ET OU (2026-12-21, le troisieme testeur : « 9 lieues de
    # marche » pour un clan ne a 2 lieues de son village ; le plus proche
    # aujourd'hui, bands.home_of, etait un autre, et rien ne le nommait).
    name = places.name(places.site_of(state, home))
    out = [(f"{name} : {home.population} → {after} habitants", "gain")]
    low = villages.low_with(state, places.site_of(state, home), home, [band])
    out.append((f"avant la récolte, {villages.weeks_left(low)}", "perte" if low < 0 else "neutre"))
    away = points.lieux(state.world, band, home)
    if away > 0:
        out.append((f"{francais.a_lieues(away)} d'ici", "neutre"))
    return out


def _chips_stay(state, inst, tribe, band, price) -> list:
    months = departure_months(state, band, max(band.loyalty, STAY_LOYALTY), 0.0, back=52 * STAY_YEARS, spent=price)
    then = "il ne part plus" if months is None else f"départ : dans {when_short(months)}"
    return [(f"-{price} prestige", "perte"), (f"attachement {band.loyalty:.0f} → {max(band.loyalty, STAY_LOYALTY):.0f}", "gain"), (then, "gain")]


EVENT_CONDITIONS = {"clan_nomade": _ev_nomad, "clan_place": _ev_place, "clan_loge": _ev_housed}
EVENT_EFFECTS = {"clan_freres": _eff_brothers, "clan_village": _eff_home, "clan_reste": _eff_stay, "clan_garde": _eff_keep}
EVENT_TEXTS = {
    "clan_freres": lambda a: "le clan fonde un peuple frère",
    "clan_village": lambda a: "le clan vient vivre au village",
    "clan_reste": lambda a: f"-{a[0]} prestige, attachement {STAY_LOYALTY:.0f}, il part plus tard",
    "clan_garde": lambda a: (f"attachement +{a[0]}, " if a[0] else "") + "il ne prépare plus son départ",
}
EVENT_CHIPS = {"clan_freres": _chips_brothers, "clan_village": _chips_home, "clan_reste": _chips_stay, "clan_garde": _chips_keep}


def _toll_home(state, inst, tribe, band) -> tuple:
    """Ceux que la faim prendrait au village si ce clan y venait (le creux avec
    lui, villages.low_with) : une bouche par demi-annee qui manque."""
    home = bands.home_of(state, band)
    if home is None:
        return 0, 0, 0
    low = villages.low_with(state, places.site_of(state, home), home, [band])
    return round((home.population + band.population) * max(0.0, -low) / 26.0), 0, 0


# Ce qu'ils coutent (events.toll) : (morts, partis, semaines de vivres).
EVENT_TOLLS = {
    "clan_freres": lambda state, inst, tribe, band: (0, band.population, 0),
    "clan_village": _toll_home,
    "clan_reste": lambda state, inst, tribe, band, price: (0, 0, price / 5.0),
}
EVENT_WHY = {
    "clan_place": lambda state, inst, tribe, band: "Le monde est plein : pas de place pour un peuple de plus",
    "clan_loge": _home_block,
}


def _note(state, kind, text: str, where=None, to: int | None = None) -> None:
    """Au journal du joueur `to` (par defaut le joueur solo)."""
    note(state, kind, text, where, to=PLAYER_TRIBE_ID if to is None else to)
