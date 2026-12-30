"""Villages : une bande qui s'installe.

Un village n'est pas une case. C'est une bande "installee" (Band.village)
qui ne marche plus, et un lieu (Site "village") qui porte ce qui ne bouge
pas : ses champs, repartis sur les meilleures cases autour du centre
(fertilite du terrain, cereales et racines sauvages, eau), le sol de
chaque champ, les semences mises de cote, ses batiments, son serment.

Fonder est un tournant (fenetre "Fonder un village", render_village.py) :
on choisit le serment du village (OATHS), un trait definitif. Le premier
village d'un peuple ouvre l'age des villages : les villages levent des
troupes, les premieres armees (Band.kind == "armee").

Le rythme est celui des saisons LOCALES :
  - au printemps, on seme : un champ par 25 habitants (12 au plus), sur
    les cases ou le sol est le meilleur. Sans semences, pas de champs ;
  - a l'automne, on recolte dans le grenier (le stock de la bande, plus
    grand dans un village), et l'on garde les semences de l'an prochain.
    Il faut des bras : un village vide par ses troupes perd une part de sa
    recolte ;
  - chaque recolte epuise le sol ; un champ laisse en repos se refait :
    le village deplace ses champs de lui-meme.
Semailles et recolte se font en debut de semaine (turn_seasons, avant les
repas). Prevoir les vivres : food_outlook (ce qui restera le jour de la
recolte : l'ecran), food_low (LE CREUX avant la recolte : ceux qui
decident) ; la date des champs : harvest_in, sow_in, next_step.
Ses batiments, ses chantiers, le grand monument : batiments.py ; ses
troupes (levee, milice, retour) : troupes.py. Un village ne fuit pas : pille, il perd son grain,
ses champs brulent, parfois un batiment. Les fievres de la promiscuite et
les crues des vallees le menacent (evenements).
N'importe ni pygame ni render.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from src.kora import annees, francais
from src.kora import chiefdom, chiefs, events, familles, goods, population, production, sites, systems, tech
from src.kora import points
from src.kora.log import LogKind
from src.kora.types import Band, Season, Terrain, stay_order
from src.kora.resources import LABELS, NAMES, PRESENT
from src.kora.world import offset_to_axial
from src.kora.places import VillageData
from src.kora.gamestate import PLAYER_TRIBE_ID, is_human, note
from src.kora.peoples import CULTURES, civ_of, culture_of, make_name
from src.kora.bands import (
    _ai_caches_changed,
    civ_band_cap,
    civ_band_count,
    gain_prestige,
    new_band_id,
    stock_max,
    unit_word,
)
from src.kora.places import (  # noqa: F401
    RANKS,
    band_of,
    built,
    has,
    monument_stages,
    name,
    oath_of,
    rank_name,
    site_of,
    watch_spots,
    works,
)

from src.kora.population import ACTIVE_NORM, CRAFT_SEX, CRAFT_WORKERS, _craft_take, fit_men, fit_women
from src.kora.places import (  # noqa: F401
    NEAR,
    influence_radius,
)
from src.kora import troupes
from src.kora import batiments
from src.kora import guerre

FIELD_WORKERS = 25
MAX_FIELDS = 12
FIELD_RADIUS = 3
# Recolte d'un champ seme en entier, fertilite 1, sol neuf (vivres) : la
# moitie de ce que mangent ses 25 travailleurs. Le reste
# vient encore de la chasse et de la cueillette (transition difficile).
# (2026-12-21 : 700 avant ; un village avait 25 semaines de grenier au pire
# moment de l'annee.)
FIELD_FOOD = 650.0
SEED = 120.0
LATE_SOW = 0.5
STORE_WEEKS = 20
SOIL_LOSS = 0.08
SOIL_REST = 0.12
GRAIN_ROT = 0.003
BURNED = 0.6
DISEASE_POP = 80
FLOOD_CHANCE = 0.06
MIN_FOUND_POP = 20
# Bras pour la recolte : habitants par champ (sinon une part est perdue).
FIELD_HANDS = 0.6 * FIELD_WORKERS
HISTORY = 8
FIRST_VILLAGE_PRESTIGE = 10
LOSE_BUILDING = 0.35
ALERT_RANGE = 5
ALERT_EVERY = 8

_T = Terrain
FERTILITY = {
    _T.VALLEE: 1.0,
    _T.PLAINE: 0.85,
    _T.COTE: 0.6,
    _T.STEPPE: 0.5,
    _T.FORET: 0.5,
    _T.COLLINE: 0.4,
    _T.DESERT: 0.15,
    # 0.20 : la savane se cultive, la jungle seulement defrichee (comme la
    # foret), le marais pas (il faudrait l'assecher), la toundra a peine.
    _T.SAVANE: 0.55,
    _T.JUNGLE: 0.45,
    _T.TOUNDRA: 0.1,
}


@dataclass(frozen=True)
class Oath:
    id: str
    name: str
    text: str
    lines: tuple


OATHS = {
    o.id: o
    for o in (
        Oath(
            "grenier",
            "Le grenier d'abord",
            "Avant les maisons, on élève le grenier : ici, on ne manquera jamais.",
            ("Grenier du village +25 %", "Le grain se gâte x0,7"),
        ),
        Oath(
            "champs",
            "Les champs d'abord",
            "Chaque bras va à la terre : les champs seront les plus beaux de la vallée.",
            ("Récolte +10 %", "Croissance du village x1,1"),
        ),
        Oath(
            "pieux",
            "Les pieux d'abord",
            "On plante les pieux avant de semer : nul ne prendra ce village.",
            ("Palissade 2x plus vite, moitié prix", "Défense du village x1,15"),
        ),
        Oath(
            "feu",
            "Le feu des anciens",
            "Le feu du clan brûle au centre du village : tous les clans y reviennent.",
            (f"Attachement +8 des clans à {NEAR} lieues ou moins", "+1 prestige à chaque fin d'hiver"),
        ),
    )
}
OATH_ORDER = ("grenier", "champs", "pieux", "feu")
# Serment de l'IA selon sa culture.
AI_OATH = {"steppe": "pieux", "collines": "pieux", "nord": "pieux", "vallee": "champs", "cote": "champs", "foret": "feu", "desert": "grenier"}


def _bonus(state, tribe_id: int):
    tribe = state.tribes.get(tribe_id)
    return tech.bonuses(tribe) if tribe is not None else tech.NO_BONUS


def _key(col: int, row: int) -> str:
    return f"{col},{row}"


# --- batiments ---------------------------------------------------------------------


# --- effets des batiments et du serment ------------------------------------------------


def stock_weeks(state, band) -> int:
    """Le grenier compte dans la reserve d'une bande installee
    (systems.STOCK_WEEKS)."""
    return store_weeks(state, band) if band.village else 0


def store_weeks(state, band) -> float:
    """Semaines de reserve propres au village (stock_max) : grenier de base,
    savoirs, Grenier sureleve, serment."""
    site = site_of(state, band)
    weeks = STORE_WEEKS + _bonus(state, band.tribe_id).granary + goods.store_weeks(state, band.tribe_id)
    if site is not None:
        weeks += batiments.value(site, "grenier", "reserve") + batiments.value(site, "fosses", "reserve")
        if oath_of(site) == "grenier":
            weeks *= 1.25
    return weeks


def rot_mult(state, site) -> float:
    mult = _bonus(state, site.tribe_id).grain_rot * goods.rot_mult(state, site.tribe_id)
    mult *= batiments.value(site, "grenier", "gate", 1.0) * batiments.value(site, "sechoir", "gate", 1.0)
    if oath_of(site) == "grenier":
        mult *= 0.7
    return mult


# Les naissances suivent les vivres a venir : toutes si le grenier tiendra
# jusqu'a la prochaine recolte avec BIRTH_FULL_WEEKS semaines de marge (un
# quart d'annee ; 6 avant les annees maigres) ; FOOD_LOW_GROWTH d'entre elles
# s'il sera juste vide ; moins si la faim vient, aucune s'il manque
# FOOD_SAFE_WEEKS semaines. UN VILLAGE NOURRI NE SE VIDE PAS
# (2026-12-21) : on nait et on meurt a l'age vrai, les trois quarts des
# naissances le font encore grandir ; aucune, il perdait 2,5 % de ses gens
# par an sans jamais avoir faim.
FOOD_SAFE_WEEKS = 6.0
BIRTH_FULL_WEEKS = 13.0
FOOD_LOW_GROWTH = 0.75
# CE QUI AIDE LES NAISSANCES (les savoirs, le campement, la maison longue, un
# village stable, le serment des champs) : +15 % au plus, toutes ensemble. Au-
# dela, un peuple depasserait 2,5 % par an, plus que ce que l'on connait.
BIRTH_HELP = 1.15
# Un village qui mange fait au moins de quoi remplacer ses morts (0,55 : le
# point mort de la table des ages), meme instable, entasse et le grenier
# juste : ses freins ensemble ne descendent pas dessous.
BIRTH_KEEP = 0.6
# Le rationnement de la soudure (decisions.py) : la part de chacun.
RATION = 0.75
FORAGE_MEMORY = 0.1


_NEXT_SEASON = {Season.HIVER: Season.PRINTEMPS, Season.PRINTEMPS: Season.ETE, Season.ETE: Season.AUTOMNE, Season.AUTOMNE: Season.HIVER}


# La semaine ou l'automne commence au calendrier (Clock.season) : il part
# des poles et gagne l'equateur rangee par rangee (World.season_lag).
AUTUMN_WEEK = 27


def harvest_in(state, site) -> int:
    """Les semaines (les pas du jeu) jusqu'a la prochaine recolte : l'automne
    arrive ici AUTUMN_WEEK + son retard de latitude (1 a 52)."""
    return _season_in(state, site.hex, AUTUMN_WEEK, True)


def sow_in(state, h) -> int:
    """Les semaines jusqu'aux prochaines semailles sur ce lieu : le
    printemps part de l'equateur a la semaine 1 et gagne les poles
    (World.season_lag) (1 a 52)."""
    return _season_in(state, h, 1, False)


def _season_in(state, h, week: int, from_poles: bool) -> int:
    at = week + state.world.season_lag(h, from_poles)
    left = (at - state.clock.week) % 52
    return left or 52


def _to_harvest(state, site) -> list:
    """[(saison, semaines)] jusqu'a la prochaine recolte (debut de l'automne
    local). Les saisons locales ne durent pas 13 semaines pile (le front
    avance par latitudes) : le total est celui de harvest_in, la derniere
    saison avant l'automne prend ce qui reste."""
    season = state.world.hex_season(site.hex)
    since = site.data.season_at
    if since is None:
        left = 13 - (state.clock.week - 1) % 13
    else:
        left = max(1, 13 - (state.tick_count - since))
    out = [(season, left)]
    nxt = _NEXT_SEASON[season]
    while nxt is not Season.AUTOMNE:
        out.append((nxt, 13))
        nxt = _NEXT_SEASON[nxt]
    total = harvest_in(state, site)
    while len(out) > 1 and sum(w for _s, w in out[:-1]) >= total:
        out.pop()
    done = sum(w for _s, w in out[:-1])
    out[-1] = (out[-1][0], max(1, total - done))
    return out


def weeks_to_harvest(state, site) -> int:
    return sum(w for _s, w in _to_harvest(state, site))


def note_forage(state, site, take: float) -> None:
    """Collecte de la semaine (sim.collect_food) : une moyenne par saison,
    pour prevoir l'hiver en ete. CELLE D'UNE ANNEE ORDINAIRE (l'annee du lieu
    otee : annees.wild) ; qui prevoit y remet l'annee qu'il connait
    (_forage_in)."""
    key = state.world.hex_season(site.hex).value
    take /= annees.wild(state, site.hex)
    memo = site.data.forage
    if not isinstance(memo, dict):
        memo = site.data.forage = {}
    old = memo.get(key)
    memo[key] = round(take if old is None else old + FORAGE_MEMORY * (take - old), 2)
    # Les hotes de la semaine passee (sites.eat_larder les recompte).
    site.data.guests = 0.0


def _forage_in(state, site, pop: float):
    """CE QUE LA CUEILLETTE DU VILLAGE DONNE PAR SEMAINE, saison par saison,
    d'ici la recolte : une fonction a appeler dans l'ordre de _to_harvest.
    L'annee du lieu (annees.wild) compte jusqu'au prochain printemps ;
    au-dela, une annee ordinaire (personne ne la connait encore)."""
    memo = site.data.forage
    memo = memo if isinstance(memo, dict) else {}
    now = state.world.hex_season(site.hex)
    here = memo.get(now.value, float(pop))
    year = [annees.wild(state, site.hex)]

    def gain(season) -> float:
        if season is Season.PRINTEMPS and season is not now:
            year[0] = 1.0
        return memo.get(season.value, here) * year[0]

    return gain


def food_outlook(state, site, band) -> tuple[int, float]:
    """(semaines avant la recolte, semaines de vivres qui resteront alors)."""
    pop = max(1, band.population)
    forage = _forage_in(state, site, pop)
    fish = goods.output(state, site, "pecheurs")
    food = band.stock
    total = 0
    drift = month_drift(state, band)
    # Le rationnement (decisions.py) : chacun mange RATION de sa part.
    tribe = state.tribes.get(band.tribe_id)
    rationed = max(0, tribe.ration_until - state.tick_count) if tribe is not None else 0
    for season, weeks in _to_harvest(state, site):
        lean = min(weeks, rationed)
        rationed -= lean
        # Les bouches au milieu de cette saison (les naissances, les morts).
        mouths = pop * (1.0 + drift * (total + weeks / 2) / 4)
        food += weeks * (forage(season) + fish) - mouths * (weeks - lean + lean * RATION)
        total += weeks
    return total, food / pop


# UN CLAN AFFAME MANGE AU GRENIER DE SON VILLAGE (2026-12-21 ; le testeur : 43
# personnes mouraient de faim a quatre lieues d'un village plein) : ce que le
# village a de trop, GUEST_KEEP semaines de vivres gardees au creux d'avant la
# recolte (spare ; sites.larder le donne).
GUEST_KEEP = 2.0


def spare(state, site, band) -> float:
    """CE QUE LE GRENIER PEUT DONNER sans que le village manque : ce qui
    restera au creux (food_low, sans ses hotes), au-dela de GUEST_KEEP
    semaines."""
    left = (_low(state, site, band)[1] - GUEST_KEEP) * max(1, band.population)
    return max(0.0, min(band.stock, left))


def food_low(state, site, band) -> tuple[int, float]:
    """LE CREUX avant la recolte, SES HOTES COMPRIS (_low) : les clans qui
    mangent au grenier (VillageData.guests : ce qu'ils ont pris cette semaine)
    y mangeront encore, sans jamais le faire descendre sous GUEST_KEEP
    semaines (spare)."""
    at, low = _low(state, site, band)
    if site.data.guests <= 0 or low <= GUEST_KEEP:
        return at, low
    return at, max(GUEST_KEEP, low - site.data.guests * max(1, at) / max(1, band.population))


def low_if_rationed(state, site, band) -> float:
    """Le creux si l'on rationnait des maintenant jusqu'a la recolte (ce que
    Rationner change : l'alerte de la disette le dit)."""
    return _low(state, site, band, ration_weeks(state, site, band))[1]


def ration_weeks(state, site, band) -> int:
    """Les semaines de rationnement si l'on rationnait maintenant : jusqu'a la
    recolte, ou plus si c'est deja decide."""
    tribe = state.tribes.get(band.tribe_id)
    already = tribe.ration_until - state.tick_count if tribe is not None else 0
    return max(already, harvest_in(state, site))


def low_unrationed(state, site, band) -> float:
    """Le creux si chacun mangeait sa part entiere : ce que le village a de
    trop se compte ainsi (grain.py : on ne vend pas ce dont on se prive)."""
    return _low(state, site, band, 0)[1]


def low_with(state, site, band, guests) -> float:
    """Le creux si ces bandes venaient vivre au village des maintenant, leurs
    vivres au grenier (2026-12-21, mesure : tous les clans appeles au village
    neuf, 279 gens, 124 deux ans apres ; le jeu disait « grenier 13 -> 16
    semaines »). Des bouches de plus, pas plus de cueillette : la terre
    d'alentour donne autant (sim.collect_food_steps)."""
    return _low(state, site, band, guests=guests)[1]


def weeks_left(low: float) -> str:
    """ "il manquera 6 sem. de vivres", "il restera 2 sem. de vivres", "juste
    de quoi tenir" : un creux, en mots."""
    n = max(1, round(abs(low)))
    return f"il {'manquera' if low < 0 else 'restera'} {n} sem. de vivres" if low < 0 or low >= 0.5 else "juste de quoi tenir"


def _low(state, site, band, ration: int | None = None, guests=()) -> tuple[int, float]:
    at, low, _empty, _lost = _walk(state, site, band, ration, guests, toll=False)
    return at, low


def hunger_toll(state, site, band, ration: int | None = None) -> tuple[int, int]:
    """CE QUE LA FAIM COUTERA D'ICI LA RECOLTE (2026-12-21, le troisieme
    testeur : « il manquera 1 sem. », puis 12 morts et 12 partis ; il attendait
    un ou deux) : (semaines avant que le grenier ne suffise plus, gens perdus,
    morts ou partis), la regle de la semaine (sim.collect_food_steps :
    population.famine_loss, chaque semaine qui manque). (-1, 0) : il suffit."""
    _at, _low_, empty, lost = _walk(state, site, band, ration, ())
    return empty, lost


def _walk(state, site, band, ration: int | None = None, guests=(), toll: bool = True) -> tuple[int, float, int, int]:
    """LE CREUX avant la recolte : (semaines jusqu'au point le plus bas du
    grenier, semaines de vivres qui resteront alors ; negatif : il en
    manquera, la faim). food_outlook dit ce qui restera LE JOUR de la
    recolte : un hiver vide que l'ete rattrape y passait pour sur (68 % des
    semaines de faim avaient une marge positive la veille). Ici, semaine par
    semaine : la collecte de chaque saison (note_forage), la peche, le
    rationnement, les semailles du printemps prises au grenier, le grain qui
    se gate et le grenier qui deborde. La recolte se fait avant le repas de
    sa semaine (turn_seasons) : le dernier repas compte est celui de la
    veille. Les bouches changent chaque mois (month_drift : les naissances et
    les morts en paix). 0 semaine : le creux est maintenant. ration : tant de
    semaines de rationnement (None : ce qui est decide) ; guests : des bandes qui
    viendraient y vivre. Rend aussi la premiere semaine ou le grenier ne
    suffit plus (-1 : jamais) et les gens que la faim prendrait (hunger_toll :
    le grenier vide ne se creuse pas, il se vide ; chaque semaine qui manque
    prend sa part, comme la vraie ; toll False : personne ne le lit, on ne le
    calcule pas). Ceux qui DECIDENT le lisent (rationnement, achat de grain, secours du chef, metiers, chantiers et
    levees de l'IA, croissance, la disette en vue de grain.shortfall)."""
    pop = max(1, band.population)
    now = state.world.hex_season(site.hex)
    forage = _forage_in(state, site, pop)
    pop += sum(b.population for b in guests)
    fish = goods.output(state, site, "pecheurs")
    tribe = state.tribes.get(band.tribe_id)
    rationed = max(0, tribe.ration_until - state.tick_count) if tribe is not None else 0
    if ration is not None:
        rationed = ration
    cap = stock_max(band, state) * pop / max(1, band.population)
    keep = 1.0 - GRAIN_ROT * rot_mult(state, site)
    # Les semences qui manqueront au printemps : prises au grenier (sow), qui
    # garde SOW_KEEP_WEEKS semaines de vivres.
    lack = max(0.0, SEED * min(MAX_FIELDS, max(1, math.ceil(pop / FIELD_WORKERS))) - site.data.seed)
    meals = harvest_in(state, site) - 1
    food = low = band.stock + sum(b.stock for b in guests)
    week = at = 0
    mouths, drift = float(pop), month_drift(state, band)
    # Ceux qui campent au loin (une fievre) reviendront manger (2026-12-21, le
    # testeur : 39 partis camper, et l'alerte s'eteignait).
    away, home = population.camped(band), band.away_until - state.tick_count
    real, alive, lost, empty = food, float(pop), 0, -1
    # Ce que ses clans proches lui donneraient, le grenier vide.
    given = None
    for season, weeks in _to_harvest(state, site):
        if week >= meals:
            break
        if season is Season.PRINTEMPS and season is not now and lack > 0:
            food -= min(lack, max(0.0, food - SOW_KEEP_WEEKS * pop))
            real -= min(lack, max(0.0, real - SOW_KEEP_WEEKS * pop))
        gain = forage(season) + fish
        for _w in range(min(weeks, meals - week)):
            week += 1
            if away and week >= home:
                mouths, pop, cap, away = mouths + away, pop + away, cap * (pop + away) / pop, 0
            eat = RATION if rationed > 0 else 1.0
            food += gain - mouths * eat
            if toll:
                # Le grenier reel : vide, il ne se creuse pas ; ce qui manque tue.
                need = alive * eat
                real += gain - need
                if real < 0 and given is None:
                    given = sum(more for more, _b in sites.givers(state, site))
                if real < 0 and given > 0:
                    part = min(given, -real)
                    real, given = real + part, given - part
                if real < 0 and need > 0:
                    gone = population.famine_loss(round(alive), -real / need)
                    lost, alive, real = lost + gone, alive - gone, 0.0
                    if empty < 0:
                        empty = week
            if (state.tick_count + week) % 4 == 0:
                mouths += mouths * drift
                alive += alive * drift
            rationed -= 1
            if food < low:
                low, at = food, week
            if food > 0:
                food = min(cap, food) * keep
            if real > 0:
                real = min(cap, real) * keep
    return at, low / pop, empty, lost


def granary_growth(state, band) -> float:
    site = site_of(state, band)
    if site is None:
        return 1.0
    # Le creux avant la recolte (food_low), pas la marge du jour de la recolte.
    _at, margin = food_low(state, site, band)
    if margin >= 0:
        return FOOD_LOW_GROWTH + (1.0 - FOOD_LOW_GROWTH) * min(1.0, margin / BIRTH_FULL_WEEKS)
    return max(0.0, FOOD_LOW_GROWTH * (1.0 + margin / FOOD_SAFE_WEEKS))


def _birth_mults(state, band) -> tuple[float, float]:
    """(les aides, bornees, et les freins du peuple ; les freins du village
    sans son grenier) : growth_mult."""
    know = _bonus(state, band.tribe_id)
    helps, soft = know.growth, 1.0
    site = site_of(state, band) if band.village else None
    if site is not None:
        calm = stability_growth(state, band)
        helps *= know.village_growth * batiments.value(site, "maison_longue", "croissance", 1.0) * max(1.0, calm)
        if oath_of(site) == "champs":
            helps *= 1.1
        soft = min(1.0, calm) * crowd_growth(state, site, band)
    elif know.camp_growth != 1.0 and sites.sheltered(state, band):
        helps *= know.camp_growth
    return min(BIRTH_HELP, helps) * know.births, soft


def growth_mult(state, band, granary: bool = True) -> float:
    """Ce que les savoirs, le lieu et l'etat d'une bande font a ses
    naissances (1 : rien). Les aides, +15 % au plus ensemble (BIRTH_HELP) ;
    les freins du village (instable, entasse, un grenier qui sera court :
    granary) laissent de quoi remplacer les morts tant qu'on y mange
    (BIRTH_KEEP) ; le rationnement et les fievres (Bonuses.births), entiers."""
    fixed, soft = _birth_mults(state, band)
    return _births_from(fixed, soft, granary_growth(state, band) if granary and band.village else None)


def _births_from(fixed: float, soft: float, food: float | None) -> float:
    """La regle de growth_mult, en nombres (food None : sans le grenier) ;
    growth_causes la relit sans un frein, puis sans un autre."""
    if food is None:
        return fixed * max(BIRTH_KEEP, soft)
    return fixed * max(BIRTH_KEEP * min(1.0, food / FOOD_LOW_GROWTH), soft * food)


def births_due(state, band, granary: bool = True) -> float:
    """LES NAISSANCES ATTENDUES CE MOIS (systems.BIRTHS) : par les femmes de
    15 a 44 ans (population.mothers). LA MEME REGLE POUR FAIRE ET POUR
    PREVOIR : sim.update_population_steps les fait, la prevision des vivres
    (bands), le creux du grenier et l'ecran les lisent."""
    if band.kind == "armee" or band.population <= 0:
        return 0.0
    rate = population.BIRTHS_VILLAGE if band.village else population.BIRTHS_NOMAD
    return population.mothers(band) * rate * growth_mult(state, band, granary) / population.MONTHS


def year_due(state, tid: int) -> tuple[float, float]:
    """(naissances, morts en paix) qu'attend en un an la regle (births_due,
    population.deaths_due), pour tout ce peuple. LA BARRE DU HAUT LE DIT A
    UNE PARTIE QUI N'A PAS ENCORE UN AN DE COMPTE (2026-12-21, le troisieme
    testeur : une vieille partie ouverte, la bulle des gens ne disait que
    « comptées depuis l'ouverture de cette partie »)."""
    bands = [b for b in state.bands.values() if b.tribe_id == tid]
    return (
        population.MONTHS * sum(births_due(state, b) for b in bands),
        population.MONTHS * sum(population.deaths_due(b) for b in bands),
    )


def month_drift(state, band) -> float:
    """La part de gens qu'un village gagne par mois sans la faim : les
    naissances moins les morts en paix. Lue par le creux du grenier (food_low,
    des centaines de fois par semaine) : elle compte les naissances sans les
    aides ni les freins (le grenier lit lui-meme ce creux ; les autres
    changent moins d'une bouche sur cent d'ici la recolte)."""
    return population.month_drift(band, population.BIRTHS_VILLAGE if band.village else population.BIRTHS_NOMAD)


def year_growth(state, band) -> float:
    """Ce que la bande gagne en un an sans la faim, en % (l'ecran). Les
    nouveau-nes d'un an : un sur cinq meurt avant le suivant ; compte sur les
    naissances, et non sur ceux de ce mois-ci (aucun au jour de l'an, deux
    fois plus en decembre : le nombre affiche sautait)."""
    return _year(band, births_due(state, band), population.deaths_due(band, infants=False))


def _year(band, born: float, older: float) -> float:
    """year_growth, de tant de naissances et de morts (sans les nouveau-nes) par mois."""
    dying = older + born * population.yearly_risk(0)
    month = (born - dying) / max(1, band.population)
    return ((1.0 + month) ** population.MONTHS - 1.0) * 100


# LES CAUSES DE LA CROISSANCE (growth_causes) : ce qui pese moins que
# CAUSE_LEAST % par an ne se dit pas ; CAUSES_SAID au plus.
CAUSE_LEAST = 0.1
CAUSES_SAID = 4


def growth_causes(state, band) -> dict:
    """POURQUOI CE VILLAGE GRANDIT OU DIMINUE (2026-12-21, le deuxieme testeur :
    « environ -2,3 % par an sans famine », un village florissant, et aucune
    raison) : {"born", "dying" (en un an), "causes" : [(ce que la cause change,
    en % par an ; sa phrase)], la plus lourde d'abord, "do" : le geste contre
    le plus lourd des freins, ou ""}. LA MEME REGLE QUE LES NAISSANCES
    (_births_from, population.deaths_due) : chaque frein, chaque aide, pese ce
    que year_growth gagnerait ou perdrait sans lui."""
    site = site_of(state, band)
    fixed, soft = _birth_mults(state, band)
    food = granary_growth(state, band)
    rate = population.BIRTHS_VILLAGE / population.MONTHS
    mothers, older = population.mothers(band), population.deaths_due(band, infants=False)
    born = mothers * rate * _births_from(fixed, soft, food)
    now = _year(band, born, older)
    know = _bonus(state, band.tribe_id)
    pop = max(1, band.population)
    rows: list = []

    def weigh(text: str, do: str = "", fixed=fixed, soft=soft, food=food, mothers=mothers, older=older) -> None:
        other = _year(band, mothers * rate * _births_from(fixed, soft, food), older)
        if abs(now - other) >= CAUSE_LEAST:
            rows.append((now - other, text, do))

    _at, margin = food_low(state, site, band)
    # Chaque phrase tient sur UNE ligne de la bulle (six lignes en tout).
    left = weeks_left(margin)
    weigh(
        f"avant la récolte, {left}" if margin < 0.5 else f"avant la récolte, il restera {round(margin)} sem. (il en faut {BIRTH_FULL_WEEKS:.0f})",
        "remplir le grenier (champs, pêche)", food=1.0,
    )
    for what, mult in tech.sources_of(state.tribes[band.tribe_id], "births"):
        weigh(what[:1].lower() + what[1:], "", fixed=fixed / mult)
    calm, crowd = stability_growth(state, band), crowd_growth(state, site, band)
    if crowd < 1.0:
        weigh(f"on s'entasse : {batiments.crowding(state, site, band)} sans toit", "bâtir des maisons", soft=soft / crowd)
    if calm < 1.0:
        weigh(f"stabilité {stability(state, site, band):.0f}", "la stabilité (sa bulle dit comment)", soft=soft / calm)
    helps = fixed / know.births
    if helps != 1.0:
        # Seulement ce qui y est (le joueur neuf, 2026-12-29 : « maison longue », et il n'en avait pas).
        dits = [mot for mot, oui in (
            ("vos inventions" if systems.fn("arbre.allume")(state) else "savoirs", know.growth * know.village_growth > 1.004),
            ("maison longue", batiments.value(site, "maison_longue", "croissance", 1.0) > 1.0), ("village stable", calm > 1.0), ("serment des champs", oath_of(site) == "champs"),
        ) if oui]
        weigh((", ".join(dits) or "savoirs") + (" (au plus)" if helps >= BIRTH_HELP else ""), fixed=know.births)
    usual_mothers, usual_deaths = population.ordinary_rates()
    _kids, men, women, _elders = (population.counts(band)[k] for k in population.CLASSES)
    if population.WIVES * men < women:
        weigh(f"trop peu d'hommes : {men} pour {women} femmes", "accueillir des familles", mothers=usual_mothers * pop)
    else:
        weigh(
            f"{'moins' if mothers < usual_mothers * pop else 'plus'} de mères : {100 * mothers / pop:.0f} sur 100 (d'ordinaire {100 * usual_mothers:.0f})",
            "accueillir des familles", mothers=usual_mothers * pop,
        )
    weigh(
        "beaucoup d'anciens : on y meurt plus" if older > usual_deaths * pop else "peu d'anciens : on y meurt moins",
        "", older=usual_deaths * pop,
    )
    rows.sort(key=lambda row: (-abs(row[0]), row[1]))
    rows = rows[:CAUSES_SAID]
    return {
        "born": born * population.MONTHS, "dying": (older + born * population.yearly_risk(0)) * population.MONTHS,
        "causes": [(value, text) for value, text, _do in rows],
        "do": next((do for value, _text, do in rows if value < 0 and do), ""),
    }


# L'ENTASSEMENT (batiments.housing : les logements) : au-dela, les familles
# s'entassent ; moins de naissances (CROWD_GROWTH par part de trop : le moins,
# CROWD_GROWTH_MIN, a 10 % de gens sans toit : il remplace ses morts), la stabilite
# baisse (stability_parts), les fievres montent (CROWD_FEVER au plus).
CROWD_GROWTH = 4.0
CROWD_GROWTH_MIN = BIRTH_KEEP
CROWD_FEVER = 2.0
# LES FIEVRES (2026-12-21, avec des ages reels : 41 personnes prises en deux
# ans, plus que toutes les naissances ; elle revenait tous les trois ans) :
# dans un village de 100 personnes, une tous les huit ans environ, douze avec
# un puits (FEVER_MONTH par mois), un peu plus dans un gros village, deux fois
# plus quand on s'entasse, moins avec un puits et des savoirs ; et jamais dans
# les FEVER_REST semaines qui suivent (on ne la prend pas deux fois).
FEVER_MONTH = 1.0 / 78.0
FEVER_REST = 104


def crowd_share(state, site, band=None) -> float:
    """La part de trop (0 : chacun a son toit ; 0,1 : 10 % de trop)."""
    cap = batiments.housing(site)
    return batiments.crowding(state, site, band) / max(1, cap)


def fever_risk(state, site, band, well: float | None = None) -> float:
    """La chance qu'une fievre prenne ce village ce mois-ci (0 : trop peu de
    monde) ; well : ce que ferait un autre puits."""
    if band.population < DISEASE_POP:
        return 0.0
    if well is None:
        well = batiments.value(site, "puits", "fievres", 1.0)
    crowd = 1.0 + (CROWD_FEVER - 1.0) * min(1.0, 4.0 * crowd_share(state, site, band))
    return FEVER_MONTH * (0.6 + 0.4 * band.population / 100.0) * _bonus(state, band.tribe_id).disease * well * crowd


def fever_years(state, site, band, well: float | None = None) -> int:
    """Une fievre tous les combien d'annees, dans ce village (0 : aucune)."""
    risk = fever_risk(state, site, band, well)
    return round(FEVER_REST / 52.0 + 1.0 / (13.0 * risk)) if risk else 0


def fever_line(state, site, band, well: float | None = None) -> str:
    """« Une fièvre tous les 10 ans environ » ; "" : trop peu de monde."""
    years = fever_years(state, site, band, well)
    return f"Une fièvre tous les {years} ans environ" if years else ""


def crowd_growth(state, site, band=None) -> float:
    return max(CROWD_GROWTH_MIN, 1.0 - CROWD_GROWTH * crowd_share(state, site, band))


# Les troupeaux pres de leurs betes sauvages (0.20, C6) : chevres et
# moutons pres des chevres sauvages, boeufs pres des aurochs : on y renouvelle
# les betes, on y trouve leurs paturages.
WILD_HERD = (("chevres", "chevres", 1.05), ("bovins", "aurochs", 1.05))
# Les champs au bord d'une riviere (0.20, C3) : l'eau et le limon.
RIVER_FIELDS = 1.25
RIVER_IRRIGATION = 1.1


def herd_mult(state, site) -> float:
    if site is None:
        return 1.0
    knows = state.tribes[site.tribe_id].knowledge
    found = goods.riches(state.world, site.hex)
    mult = 1.0
    for tid, res, m in WILD_HERD:
        if tid in knows and found.get(res):
            mult *= m
    return mult


def food_mult(state, band) -> float:
    site = site_of(state, band)
    mult = _bonus(state, band.tribe_id).village_food
    mult *= batiments.value(site, "enclos", "vivres", 1.0)
    if site is not None:
        mult *= herd_mult(state, site)
        mult *= goods.forage_mult(site, band)
        mult *= production.of(state, band.tribe_id, "collecte")
        # Un village assiege ne sort plus de ses murs (siege.py).
        mult = systems.apply_mult(mult, systems.VILLAGE_FOOD, state, site)
        # Des champs ravages, un troupeau vole (ravage.py) : la cueillette
        # seulement (la recolte perdue est dans VillageData.ravaged).
        mult = systems.apply_mult(mult, systems.VILLAGE_FORAGE, state, site)
    return mult


def winter_famine_mult(state, band) -> float:
    """Sel et etoffes : l'hiver tue moins au village."""
    return goods.winter_famine(state, band.tribe_id) if band.village else 1.0


def yield_parts(state, site) -> list[tuple[str, float]]:
    """D'OU VIENT LA RECOLTE (le joueur neuf, 2026-12-29 : « x3,07 est juste, mais il faut trois ecrans et une calculette ») : [(la cause, fois)]."""
    tid = site.tribe_id
    pousse = systems.fn("arbre.allume")(state)
    return [
        ("vos inventions aux champs" if pousse else "vos savoirs", _bonus(state, tid).field_yield), ("vos haches", goods.yield_mult(state, tid)),
        ("l'habitude des champs", production.of(state, tid, "agriculture")), ("le serment des champs", 1.1 if oath_of(site) == "champs" else 1.0),
    ]


def yield_mult(state, site) -> float:
    mult = 1.0
    for _dit, m in yield_parts(state, site):
        mult *= m
    return systems.apply_mult(mult, systems.VILLAGE_FOOD, state, site)


def wall_parts(state, band) -> list[tuple[str, float]]:
    """Les murs du village : palissade, tour, pieux du serment, enceintes."""
    site = site_of(state, band)
    if site is None:
        return []
    out = []
    if has(site, "palissade"):
        out.append((batiments.building_name(site, "palissade"), batiments.value(site, "palissade", "defense", 1.0)))
    if has(site, "tour"):
        out.append(("Tour de guet", batiments.value(site, "tour", "defense", 1.0)))
    if oath_of(site) == "pieux":
        out.append(("Serment des pieux", 1.15))
    wall = _bonus(state, band.tribe_id).village_defense
    if wall != 1.0:
        # Pas le nom de l'invention : « Palissade x1,60, Palissade x1,43 », le batiment et le savoir-faire (le joueur neuf, 2026-12-29).
        out.append(("savoir-faire de vos gens" if systems.fn("arbre.fait")(state.tribes[band.tribe_id], "proteger") else "Enceintes et fossés", wall))
    return out


def defense_parts(state, band, by: int = 0) -> list[tuple[str, float]]:
    """Les murs, et ce que les systemes y changent (le siege : siege.py,
    systems.VILLAGE_DEFENSE) ; by : le peuple qui attaque, s'il est connu."""
    if site_of(state, band) is None:
        return []
    return wall_parts(state, band) + systems.parts(systems.VILLAGE_DEFENSE, state, band, by)


def defense_mult(state, band) -> float:
    mult = 1.0
    for _label, m in defense_parts(state, band):
        mult *= m
    return mult


def winter_prestige(state, tribe_id: int) -> int:
    gain = goods.winter_prestige(state, tribe_id) if goods.has_village(state, tribe_id) else 0
    for site in state.sites.values():
        if site.kind != "village" or site.tribe_id != tribe_id or band_of(state, site) is None:
            continue
        gain += batiments.value(site, "autel", "prestige") + batiments.value(site, "pierre", "prestige")
        gain += batiments.value(site, "conseil", "prestige")
        if has(site, "monument"):
            # Seul le monument du vainqueur reste debout.
            gain += 2
        if oath_of(site) == "feu":
            gain += 1
    return gain


def loyalty_parts(state, band) -> list[tuple[str, float]]:
    """Autel des ancetres, feu des anciens : les clans proches y tiennent."""
    out = []
    for site in state.sites.values():
        if site.kind != "village" or site.tribe_id != band.tribe_id:
            continue
        v = float(batiments.value(site, "autel", "attachement") + batiments.value(site, "conseil", "attachement")) + (8.0 if oath_of(site) == "feu" else 0.0)
        if v and points.lieux(state.world, site, band) <= NEAR:
            out.append((f"Près de {name(site)} (autel, conseil, feu)", v))
    return out[:2]


def nearest_village(state, band, radius: int):
    """Village vivant du peuple de la bande a `radius` cases au plus."""
    best, best_d = None, radius + 1
    for site in state.sites.values():
        if site.kind != "village" or site.tribe_id != band.tribe_id:
            continue
        d = points.lieux(state.world, site, band)
        if d < best_d or (d == best_d and best is not None and site.id < best.id):
            best, best_d = site, d
    return best


# --- stabilite ----------------------------------------------------------------------
# Un village tient ensemble ou se defait : savoirs du neolithique, batiments,
# serment, chef present, prestige ; la faim, le pillage, la foule le minent.
# Stable, il grandit mieux et se bat mieux ; sous 30, des familles s'en vont
# (un clan nomade de plus, qui s'emancipera a son tour).
STABILITY_BASE = 50.0
# La croissance d'un village selon sa stabilite : x0,85 a 0, x1,15 a 100.
STABILITY_GROWTH = (0.85, 1.15)
UNREST = 30.0
UNREST_SHARE = 0.15
UNREST_MIN_POP = 40
# Civilisation au complet : les familles d'un village agite rejoignent un
# village de leur civilisation a UNREST_JOIN_RANGE cases au plus.
UNREST_JOIN_RANGE = 40


def stability_parts(state, site, band=None) -> list[tuple[str, float]]:
    band = band or band_of(state, site)
    if band is None:
        return []
    tribe = state.tribes[band.tribe_id]
    parts: list[tuple[str, float]] = [("Base", STABILITY_BASE)]
    know = _bonus(state, band.tribe_id).stability
    if know:
        parts.append(("Savoirs du néolithique", float(know)))
    for bid in ("autel", "pierre", "puits", "grenier", "maison_longue", "foyer", "conseil"):
        v = batiments.value(site, bid, "stabilite")
        if v:
            parts.append((batiments.building_name(site, bid), float(v)))
    if oath_of(site) == "feu":
        parts.append(("Serment du feu", 10.0))
    # Ce que chaque systeme fait a la stabilite (systems.STABILITY).
    parts.extend(systems.parts(systems.STABILITY, state, band.tribe_id))
    if chiefs.is_chief_band(state, band):
        parts.append(("Le chef y gouverne", 10.0))
    else:
        heart = chiefs.chief_band(state, band.tribe_id)
        if heart is not None:
            d = points.lieux(state.world, heart, band)
            if d > 8:
                parts.append(("Loin du chef", -min(20.0, 0.5 * d)))
    p = (tribe.prestige - 40) * 0.2
    if abs(p) >= 1:
        parts.append(("Prestige", round(p)))
    if state.tick_count - band.famine_tick <= 8:
        parts.append(("Famine récente", -20.0))
    if site.data.burned:
        parts.append(("Champs brûlés", -10.0))
    crowd = batiments.crowding(state, site, band)
    if crowd > 0:
        parts.append((f"Trop de monde ({crowd} sans toit)", -min(20.0, crowd / 10.0)))
    return [(label, round(v, 1)) for label, v in parts]


def stability(state, site, band=None) -> float:
    return max(0.0, min(100.0, sum(v for _l, v in stability_parts(state, site, band))))


def stability_word(value: float) -> str:
    """Le mot de la stabilite : le CALME du village, rien d'autre. « Soude »
    et non plus « florissant » (2026-12-21, le troisieme testeur : « Stabilité
    77 (florissant) » pendant que ses gens mouraient de faim ; la faim se lit
    au grenier, la croissance a sa ligne)."""
    if value >= 75:
        return "soudé"
    if value >= 50:
        return "stable"
    if value >= UNREST:
        return "fragile"
    return "agité"


def stability_growth(state, band) -> float:
    site = site_of(state, band)
    if site is None:
        return 1.0
    low, high = STABILITY_GROWTH
    return low + (high - low) * stability(state, site, band) / 100.0


def _unrest(state, site, band) -> None:
    """Village agite : des familles s'en vont former un clan nomade."""
    if band.population < UNREST_MIN_POP:
        return
    value = stability(state, site, band)
    if value >= UNREST or state.story_rng.random() >= (UNREST - value) / 100.0:
        return
    moved = max(10, int(band.population * UNREST_SHARE))
    stock = band.stock * moved / band.population
    civ = civ_of(state, state.tribes[band.tribe_id])
    if civ_band_count(state, civ) >= civ_band_cap(state, civ):
        # La civilisation est au complet : pas de nouvelle tribu. Les familles
        # rejoignent un autre village de leur civilisation, sinon se dispersent.
        homes = [
            other
            for s2 in sorted(state.sites.values(), key=lambda s2: s2.id)
            if s2.kind == "village" and s2.id != site.id
            for other in [band_of(state, s2)]
            if other is not None and civ_of(state, state.tribes[other.tribe_id]) == civ
        ]
        band.stock -= stock
        target = min(homes, key=lambda o: (points.lieux(state.world, o, band), o.id)) if homes else None
        if target is not None and points.lieux(state.world, target, band) <= UNREST_JOIN_RANGE:
            population.split(band, target, moved)
            target.stock = min(stock_max(target, state), target.stock + stock)
            where = name(site_of(state, target))
            for me in sorted({band.tribe_id, target.tribe_id}):
                if state.tribes[me].is_player:
                    _note(state, LogKind.POLITIQUE, f"{name(site)} est agité : " + ("une famille part" if moved == 1 else f"{moved} personnes partent") + f" vivre à {where}.", site.hex, to=me)
        else:
            # Elles vivent dans le pays, d'aucun peuple (familles.py).
            familles.leave(state, band, moved)
            if state.tribes[band.tribe_id].is_player:
                _note(state, LogKind.POLITIQUE, f"{name(site)} est agité : " + ("une personne s'en va" if moved == 1 else f"{moved} personnes s'en vont") + " et se disperse" + ("" if moved == 1 else "nt") + ".", site.hex, to=band.tribe_id)
        return
    band.stock -= stock
    nid = new_band_id(state)
    clan = Band(nid, band.tribe_id, band.position, 0, stock, famine_in_period=band.famine_in_period)
    population.split(band, clan, moved)
    state.bands[nid] = clan
    chiefs.on_split(state, band, clan)
    clan.loyalty = min(clan.loyalty, 50.0)
    _ai_caches_changed(state)
    if state.tribes[band.tribe_id].is_player:
        _note(state, LogKind.POLITIQUE, f"{name(site)} est agité : " + ("une personne s'en va, lasse" if moved == 1 else f"{moved} personnes s'en vont, lasses") + " du désordre.", site.hex, to=band.tribe_id)
    # Elles ne deviennent pas une tribu errante : elles partent fonder leur
    # propre village, sous leur propre chef (un proto-pays de la meme
    # civilisation).
    chiefs.emancipate(state, nid)


# --- fertilite et champs -----------------------------------------------------------


def fertility(state, tribe_id: int, h) -> float:
    world = state.world
    terrain = world.terrain(h)
    base = FERTILITY.get(terrain, 0.0)
    if terrain in (_T.FORET, _T.JUNGLE) and not _bonus(state, tribe_id).clearing:
        return 0.0
    if base <= 0:
        return 0.0
    wild = max(world.resource(h, "cereales"), world.resource(h, "racines")) if world.resources else 0.3
    fert = base * (0.6 + 0.8 * wild)
    idx = world._index(h)
    if idx is not None and world.flow_at(*idx):
        # Au bord de l'eau : le limon et l'eau des crues.
        fert *= RIVER_FIELDS
        if "irrigation" in state.tribes[tribe_id].knowledge:
            fert *= RIVER_IRRIGATION
    return fert


def land_profile(world, h) -> tuple:
    """Terrains et ressources presentes (0,4) des terres d'un village : les
    cases a FIELD_RADIUS ou moins. La carte ne change pas : memorise."""
    memo = getattr(world, "_lands", None)
    if memo is None:
        memo = world._lands = {}
    key = world._index(h)
    hit = memo.get(key)
    if hit is not None:
        return hit
    terrains, found = set(), set()
    for x in world.hexes_in_radius(h, FIELD_RADIUS):
        terrains.add(world.terrain(x))
        if world.resources:
            found.update(n for n in NAMES if world.resource(x, n) >= PRESENT)
    hit = (frozenset(terrains), frozenset(found))
    memo[key] = hit
    return hit


def _taken_by_others(state, site) -> set:
    taken = set()
    for other in state.sites.values():
        if other.kind == "village" and other.id != site.id:
            taken.update(tuple(f) for f in other.data.fields)
    return taken


def choose_fields(state, site, band) -> list:
    """Les meilleures cases autour du village, sol compris."""
    world = state.world
    want = min(MAX_FIELDS, max(1, math.ceil(band.population / FIELD_WORKERS)))
    soil = site.data.soil
    taken = _taken_by_others(state, site)
    scored = []
    # Les terres autour du POINT du village (points.around).
    for h in points.around(world, site, FIELD_RADIUS):
        idx = world._index(h)
        if idx is None or idx in taken:
            continue
        fert = fertility(state, site.tribe_id, h)
        if fert <= 0.1:
            continue
        s = soil.get(_key(*idx), 1.0)
        scored.append((fert * s, idx))
    scored.sort(key=lambda it: (-it[0], it[1]))
    return [list(idx) for _v, idx in scored[:want]]


def hands_mult(band, fields: int, busy: int = 0) -> float:
    """Assez de bras pour rentrer la recolte ? (les troupes sont loin, les
    gens de metier a leur ouvrage)."""
    need = fields * FIELD_HANDS
    hands = population.labor_pop(band) - busy
    if need <= 0 or hands >= need:
        return 1.0
    return max(0.3, hands / need)


def field_hands_mult(site, band, state=None, teams=None) -> float:
    """Assez de bras aux champs ? Les adultes valides qui ne sont pas aux
    metiers (occupations ; teams : d'autres equipes que les siennes) ; les
    hommes partis a la guerre manquent."""
    fields = len(site.data.fields)
    need = fields * FIELD_HANDS * population.ACTIVE_NORM
    if need <= 0:
        return 1.0
    men, women = population.fit_men(band), population.fit_women(band)
    for cid, n in sorted((goods.teams(site) if teams is None else teams).items()):
        if n > 0 and cid in goods.CRAFTS:
            m, w = population._craft_take(cid, goods.TEAM * n, men, women)
            men -= m
            women -= w
    hands = men + women
    return 1.0 if hands >= need else max(0.3, hands / need)


def hands_gain(state, site, band) -> float:
    """CE QUE LA RECOLTE GAGNERAIT (vivres) si les equipes de metier allaient
    aux champs, sauf les pecheurs, qui nourrissent (0 : rien de seme, ou assez
    de bras). La regle de la moisson (field_hands_mult)."""
    fishers = {cid: n for cid, n in goods.teams(site).items() if cid == "pecheurs"}
    more = field_hands_mult(site, band, teams=fishers) / field_hands_mult(site, band) - 1.0
    return expected_harvest(state, site, band) * more


def expected_harvest(state, site, band=None) -> float:
    band = band or band_of(state, site)
    if band is None:
        return 0.0
    soil = site.data.soil
    total = 0.0
    fields = site.data.fields
    for col, row in fields:
        h = offset_to_axial(col, row)
        total += fertility(state, site.tribe_id, h) * soil.get(_key(col, row), 1.0)
    ratio = site.data.sown_ratio
    burned = BURNED if site.data.burned else 1.0
    # Les champs ravages par une troupe ennemie (ravage.py).
    burned *= 1.0 - site.data.ravaged
    # L'ANNEE DE LA REGION (annees.crop) : connue des le printemps, comptee
    # par qui prevoit comme par la moisson (harvest).
    return total * FIELD_FOOD * ratio * yield_mult(state, site) * burned * field_hands_mult(site, band) * annees.crop(state, site.hex)


def crop_needed(state, site, band) -> float:
    """LA RECOLTE QU'IL FAUT A CE VILLAGE : ce qu'il mange en un an, moins ce
    que la chasse, la cueillette et la peche lui donnent (note_forage, une
    annee ordinaire). Le graphe des recoltes montrait ce qu'il mange, et sous
    cette ligne huit ans de suite, le quatrieme testeur croyait son village
    perdu (2026-12-22)."""
    memo = site.data.forage if isinstance(site.data.forage, dict) else {}
    wild = sum(memo.values()) / len(memo) if memo else float(band.population)
    return max(0.0, 52.0 * (band.population - wild - goods.output(state, site, "pecheurs")))


def crop_weeks(state, band) -> tuple | None:
    """La recolte attendue, en vivres et en semaines de ce que mange le
    village ; None : pas de village, ou rien de seme."""
    site = site_of(state, band) if band.village else None
    if site is None or not site.data.fields:
        return None
    crop = expected_harvest(state, site, band)
    return round(crop), round(crop / max(1, band.population))


# Semailles : faute de semences gardees, on seme le grain du grenier (en
# gardant SOW_KEEP_WEEKS semaines de vivres) ; sans rien, les graines
# sauvages des terres (cereales, racines) donnent de quoi semer un champ :
# un village qui a mange ses semences n'est pas condamne a la cueillette.
SOW_KEEP_WEEKS = 4


def _wild_seed(state, site) -> float:
    found = goods.riches(state.world, site.hex)
    return SEED if found.get("cereales") or found.get("racines") else 0.0


def sow(state, site, band, late: bool = False) -> None:
    fields = choose_fields(state, site, band)
    need = SEED * len(fields)
    seed = site.data.seed
    from_granary = 0.0
    wild = 0.0
    if seed < need:
        from_granary = min(need - seed, max(0.0, band.stock - SOW_KEEP_WEEKS * band.population))
        band.stock -= from_granary
        seed += from_granary
    if seed < SEED and fields:
        wild = min(_wild_seed(state, site), need - seed)
        seed += wild
    sown = min(seed, need)
    site.data.seed = seed - sown
    # Ce qui reste des semences retourne au grenier.
    if site.data.seed > 0:
        band.stock = min(stock_max(band, state), band.stock + site.data.seed)
        site.data.seed = 0.0
    site.data.fields = fields if sown > 0 else []
    site.data.champs = len(site.data.fields)
    ratio = (sown / need) if need > 0 else 0.0
    site.data.sown_ratio = ratio * (LATE_SOW if late else 1.0)
    site.data.burned = False
    site.data.ravaged = 0.0
    if state.tribes[band.tribe_id].is_player:
        if sown <= 0:
            _note(state, LogKind.SURVIE, f"{name(site)} : pas de semences, les champs restent vides cette année.", site.hex, to=band.tribe_id)
        else:
            extra = ""
            if from_granary >= 1:
                extra += f" ({from_granary:.0f} vivres du grenier semés"
                extra += ", et des graines sauvages)" if wild else ")"
            elif wild:
                extra = " (des graines sauvages, faute de semences)"
            _note(state, LogKind.SURVIE, f"{name(site)} : semailles sur {len(fields)} champs{extra}.", site.hex, to=band.tribe_id)


# Le hasard d'une moisson a l'autre (2026-12-21 : 20 % avant les annees).
HARVEST_LUCK = 0.06


def harvest(state, site, band) -> float:
    bonus = _bonus(state, site.tribe_id)
    # Le hasard d'un champ a l'autre : petit ; ce qui fait une bonne ou une
    # mauvaise recolte, c'est l'annee (expected_harvest : annees.crop).
    luck = state.story_rng.uniform(1.0 - HARVEST_LUCK, 1.0 + HARVEST_LUCK)
    crop = expected_harvest(state, site, band) * luck
    short = field_hands_mult(site, band)
    # Le sol des champs s'epuise ; celui des cases au repos se refait.
    soil = site.data.soil
    fields = {tuple(f) for f in site.data.fields}
    for key in list(soil):
        col, row = (int(x) for x in key.split(","))
        if (col, row) not in fields:
            soil[key] = min(1.0, soil[key] + SOIL_REST)
            if soil[key] >= 1.0:
                del soil[key]
    for col, row in fields:
        k = _key(col, row)
        soil[k] = max(0.2, soil.get(k, 1.0) - SOIL_LOSS * bonus.soil_loss)
    # Semences de l'an prochain d'abord, le reste au grenier.
    want = SEED * min(MAX_FIELDS, max(1, math.ceil(band.population / FIELD_WORKERS)))
    keep = min(crop, want)
    site.data.seed = site.data.seed + keep
    # La part du chef part au grenier commun (chiefdom.py), SAUF SI LA RECOLTE
    # NE SUFFIRA PAS (2026-12-21) : il la prenait puis la rendait au village
    # affame deux mois plus tard.
    cap = stock_max(band, state)
    left = crop - keep
    held = band.stock
    band.stock = min(cap, held + left)
    site.data.champs = max(site.data.champs, len(site.data.fields))  # une partie d'avant l'arbre ne les avait pas comptes aux semailles
    site.data.fields = []
    if _low(state, site, band)[1] >= chiefdom.RELIEF_WEEKS:
        left = chiefdom.take_from_harvest(state, band, left)
    band.stock = held
    # Ce qui ne tient pas dans le grenier plein est perdu : le journal le dit.
    spilled = max(0.0, band.stock + left - cap)
    band.stock = min(cap, band.stock + left)
    ravaged = site.data.ravaged
    site.data.fields = []
    site.data.sown_ratio = 0.0
    site.data.ravaged = 0.0
    site.data.last_harvest = round(crop)
    history = site.data.history
    history.append([state.clock.year, round(crop)])
    del history[:-HISTORY]
    if state.tribes[band.tribe_id].is_player and crop > 0:
        text = f"{name(site)} : récolte de {crop:.0f} vivres."
        if short < 1.0:
            text += " Il manquait des bras : une part est restée aux champs."
        if ravaged > 0:
            text += f" Les champs ravagés ont donné {round(100 * ravaged)} % de moins."
        if spilled >= 1:
            text += f" Le grenier est plein : {spilled:.0f} vivres n'y ont pas tenu, perdus."
        _note(state, LogKind.SURVIE, text, site.hex, to=band.tribe_id)
    if crop > 0 and annees.kind(state, site.hex) == annees.BONNE:
        events.hook(state, "bonne_recolte", tribe_id=band.tribe_id, band_id=band.id)
    return crop


# --- fonder, quitter ----------------------------------------------------------------


def found_block(state, band_id: int) -> str:
    band = state.bands.get(band_id)
    if band is None:
        return "Pas de bande"
    if band.village:
        return ""
    if band.kind == "armee":
        return "Une troupe ne fonde pas de village"
    know = _bonus(state, band.tribe_id)
    if know.villages <= 0:
        # Le savoir connu, c'est le grand tournant qui manque (2026-12-21,
        # joue : « Il faut connaitre Premieres semailles », deja connu).
        known = "semis" in state.tribes[band.tribe_id].knowledge
        if systems.fn("arbre.allume")(state):
            return systems.fn("learning.il_faut")(state, "sedentarite" if known else "semis", band.tribe_id)
        return "Il faut adopter la sédentarité (Savoirs)" if known else "Il faut connaître Premières semailles"
    if not chiefs.obeys(state, band):
        return "Ce clan n'obéit plus"
    if band.retreating:
        return f"{francais.maj(unit_word(state, band)[0])} est en repli"
    camp = sites.own_site_at(state, band)
    if camp is None or camp.kind != "camp":
        return "Il faut être sur un de vos campements"
    if sites.of_tribe(state, band.tribe_id, "village"):
        # En cet age, un chef ne tient qu'un village : les autres sont ses
        # tributaires, ou des villages freres independants.
        return "Votre peuple a son village : un chef n'en tient qu'un (les autres lui sont tributaires, ou frères)"
    if band.population < MIN_FOUND_POP:
        return f"Il faut {MIN_FOUND_POP} personnes"
    if not farmland_near(state, band.tribe_id, camp):
        return "Aucune terre à cultiver autour"
    return ""


# UNE TERRE A CULTIVER : une fertilite au-dessus de GOOD_FIELD (fertility), a
# FIELD_RADIUS lieues au plus du campement. La regle de la fondation
# (found_block), et ce que l'objectif et la fiche d'un lieu montrent
# (objectifs.farmland_spot, sim.inspect_lines).
GOOD_FIELD = 0.35


def farmland_near(state, tid: int, where) -> bool:
    """Une terre a cultiver a FIELD_RADIUS lieues au plus de ce point (un
    campement, une bande)."""
    return any(fertility(state, tid, h) > GOOD_FIELD for h in points.around(state.world, where, FIELD_RADIUS))


def propose_name(state, band_id: int) -> str:
    """Nom propose dans la fenetre de fondation : stable tant qu'elle est
    ouverte, sans toucher au hasard du recit."""
    band = state.bands[band_id]
    camp = sites.own_site_at(state, band)
    tribe = state.tribes[band.tribe_id]
    rng = random.Random((camp.id if camp else 0) * 7919 + band.tribe_id * 131 + 17)
    taken = [s.name for s in state.sites.values() if s.name]
    culture = culture_of(tribe) if culture_of(tribe).syllables else CULTURES["vallee"]
    return make_name(rng, culture, taken)


def found(state, band_id: int, oath: str = "", name_: str | None = None):
    """La bande s'installe : son campement devient un village."""
    if found_block(state, band_id) or state.bands[band_id].village:
        return None
    band = state.bands[band_id]
    camp = sites.own_site_at(state, band)
    tribe = state.tribes[band.tribe_id]
    first = not sites.of_tribe(state, band.tribe_id, "village") and "age_villages" not in tribe.flags
    camp.kind = "village"
    if name_:
        camp.name = name_
    else:
        taken = [s.name for s in state.sites.values() if s.name]
        camp.name = make_name(state.story_rng, culture_of(tribe) if culture_of(tribe).syllables else CULTURES["vallee"], taken)
    band.position = camp.hex
    # Le village est au point de son campement, la bande avec lui.
    band.fu, band.fv = camp.u, camp.v
    band.path = []
    band.order = stay_order()
    band.village = camp.id
    band.autonomy = 0.0
    camp.founded = state.clock.year
    # L'etat du village (places.VillageData) : sa bande, son serment ; ce que
    # le campement savait (sa saison) est garde.
    data = camp.data
    data.band = band.id
    data.fields, data.soil, data.seed, data.sown_ratio = [], {}, 0.0, 0.0
    data.buildings, data.build, data.queue, data.history = {}, None, [], []
    data.oath = oath if oath in OATHS else ""
    # Les reserves du campement et une part du stock deviennent semences.
    band.stock = min(stock_max(band, state), band.stock + camp.store)
    camp.store = 0.0
    need = SEED * min(MAX_FIELDS, max(1, math.ceil(band.population / FIELD_WORKERS)))
    seed = min(need, band.stock * 0.5)
    band.stock -= seed
    camp.data.seed = seed
    season = state.world.hex_season(camp.hex)
    camp.data.season = season.value
    if season in (Season.PRINTEMPS, Season.ETE):
        sow(state, camp, band, late=season is Season.ETE)
    if first:
        # L'age des villages : prestige, les premieres troupes, et les clans
        # restes nomades qui s'eloignent (chiefs.loyalty_parts).
        tribe.flags["age_villages"] = -1
        gain_prestige(state, tribe, FIRST_VILLAGE_PRESTIGE)
    if tribe.settled_at < 0:
        tribe.settled_at = state.tick_count
    if (state.research or {}).get("vivant"):
        # Ses terres, des le premier jour : « Autour : céréales sauvages », puis, la semaine meme, « ni céréales ni racines près de vos gens » (le
        # neuvieme joueur neuf, 2026-12-29).
        systems.fn("arbre.vu")(tribe, *land_profile(state.world, camp.hex), state.tick_count)
    # Les familles montent leurs huttes : chacun a un toit (batiments.housing).
    batiments.house_everyone(state, camp)
    if first:
        _chief_takes_the_village(state, tribe, band)
    if tribe.is_player:
        # Ou vont les vivres (2026-12-21, le troisieme testeur : 728 vivres, 368
        # au grenier, le reste sans un mot) : une part devient semences.
        kept = f" Grenier : {band.stock:.0f} vivres ; {seed:.0f} mis de côté pour les semences." if seed >= 1 else ""
        _note(state, LogKind.SURVIE, f"Le village de {camp.name} est fondé.{kept}", camp.hex, to=tribe.id)
        if first:
            _note(
                state,
                LogKind.POLITIQUE,
                f"L'âge des villages commence (+{FIRST_VILLAGE_PRESTIGE} prestige) : vos villages lèvent des troupes, vos clans nomades s'éloigneront peu à peu.",
                camp.hex,
                to=tribe.id,
            )
    return camp


def seat_chiefs(state) -> None:
    """Chaque peuple qui a un village : son chef gouverne le plus grand."""
    for tribe in state.tribes.values():
        heart = chiefs.chief_band(state, tribe.id)
        if heart is None or heart.village:
            continue
        homes = [band_of(state, s) for s in state.sites.values() if s.kind == "village" and s.tribe_id == tribe.id]
        homes = [b for b in homes if b is not None]
        if homes:
            seat = max(homes, key=lambda b: (b.population, -b.id))
            _chief_takes_the_village(state, tribe, seat, quiet=True)


def _chief_takes_the_village(state, tribe, band, quiet: bool = False) -> None:
    """Le premier village devient le siege du chef : s'il menait une autre
    bande, il vient y gouverner (les deux chefs de bande echangent)."""
    heart = chiefs.chief_band(state, tribe.id)
    if heart is None or heart.id == band.id:
        return
    chief, local = heart.leader, band.leader
    band.leader, heart.leader = chief, local
    tribe.chief_band = band.id
    band.loyalty = 100.0
    heart.loyalty = min(heart.loyalty, 70.0)
    if tribe.is_player and chief is not None and not quiet:
        # Un clan porte le nom de qui le mene : dire qui prend l'autre (2026-12-21,
        # le deuxieme testeur : deux clans semblaient echanger leurs noms).
        after = f" ; {local.name} mène maintenant son ancienne bande" if local is not None else ""
        _note(state, LogKind.POLITIQUE, f"{chief.name} s'installe au village et y gouverne{after}.", band.position, to=tribe.id)


def ai_oath(state, tribe_id: int) -> str:
    return AI_OATH.get(culture_of(state.tribes[tribe_id]).id, "grenier")


def found_preview(state, band_id: int) -> dict:
    """Ce que la fenetre de fondation montre : le lieu, ses terres, ses
    dangers, le nom propose, et si c'est le premier village du peuple."""
    band = state.bands[band_id]
    camp = sites.own_site_at(state, band)
    world = state.world
    center = camp.hex if camp is not None else band.position
    lands = points.around(world, camp if camp is not None else band, FIELD_RADIUS)
    ferts = []
    forest = 0
    for h in lands:
        f = fertility(state, band.tribe_id, h)
        if f > 0.1:
            ferts.append(f)
        elif world.terrain(h) is _T.FORET:
            forest += 1
    ferts.sort(reverse=True)
    want = min(MAX_FIELDS, max(1, math.ceil(band.population / FIELD_WORKERS)))
    best = ferts[:want]
    # Les semences comme found puis sow les comptent : la moitie du stock
    # (SEED par champ voulu, au plus), rapportee aux champs qu'on aura (pas a
    # ceux qu'on voudrait), completee du grenier puis des graines sauvages.
    stock = band.stock + (camp.store if camp else 0.0)
    seed = min(SEED * want, stock * 0.5)
    need = SEED * len(best)
    if seed < need:
        seed += min(need - seed, max(0.0, stock - seed - SOW_KEEP_WEEKS * band.population))
    if seed < SEED and best:
        found_here = goods.riches(world, center)
        seed += min(SEED if found_here.get("cereales") or found_here.get("racines") else 0.0, need - seed)
    sown = min(1.0, seed / need) if need else 0.0
    # Ce que found fera : au printemps on seme ; en ete on seme tard (LATE_SOW,
    # la moitie de la recolte) ; en automne et en hiver, rien avant le
    # printemps : la premiere recolte est celle de l'an prochain.
    season = world.hex_season(center)
    sow_now = season in (Season.PRINTEMPS, Season.ETE)
    late = season is Season.ETE
    harvest_guess = sum(best) * FIELD_FOOD * _bonus(state, band.tribe_id).field_yield * sown * (LATE_SOW if late else 1.0)
    if sow_now:
        # Seme cette annee : l'annee qu'il fait ici (annees).
        harvest_guess *= annees.crop(state, center)
    first_in = _season_in(state, center, AUTUMN_WEEK, True)
    res = {}
    for h in lands:
        for rname in ("cereales", "racines", "argile", "silex", "sel", "chevres", "aurochs", "poisson"):
            if world.resources and world.resource(h, rname) >= PRESENT:
                res[rname] = res.get(rname, 0) + 1
    risks = []
    if sow_now and annees.bad(state, center):
        risks.append(f"{francais.maj(annees.word(state, center))} ici : la première récolte sera petite")
    if world.terrain(center) is _T.VALLEE:
        risks.append("Vallée : les crues du printemps peuvent noyer les champs")
    if forest and not _bonus(state, band.tribe_id).clearing:
        risks.append(f"{francais.nombre(forest, 'lieu')} de forêt à défricher (il faut {systems.fn('learning.nom_exige')(state, 'haches', band.tribe_id)})")
    foes = {
        b.tribe_id
        for b in state.bands.values()
        if b.tribe_id != band.tribe_id
        and b.population > 0
        and not guerre.at_peace(state, b.tribe_id, band.tribe_id)
        and points.lieux(world, b, center) <= 12
    }
    if foes:
        names = ", ".join(sorted(state.tribes[t].name for t in foes if t in state.tribes))
        risks.append(f"Voisins sans pacte à moins de 12 lieues : {names}")
    if band.population >= DISEASE_POP:
        risks.append("Beaucoup de monde : les fièvres guettent les gros villages")
    tribe = state.tribes[band.tribe_id]
    first = not sites.of_tribe(state, band.tribe_id, "village") and "age_villages" not in tribe.flags
    heart = chiefs.chief_band(state, band.tribe_id)
    swap = first and heart is not None and heart.id != band.id and heart.leader is not None and band.leader is not None
    return {
        "name": propose_name(state, band_id),
        "hex": center,
        "fields": len(best),
        "fields_max": want,
        "fertility": (sum(best) / len(best)) if best else 0.0,
        "harvest": harvest_guess,
        "seed_ratio": sown,
        # La premiere recolte : dans combien de semaines ; semee des la
        # fondation (printemps, ete) ou pas avant le printemps ; semee tard
        # (l'ete : la moitie) ; l'an prochain (au calendrier).
        "harvest_in": first_in,
        "sow_now": sow_now,
        "late_sow": late,
        "next_year": state.clock.week + first_in > 52,
        "resources": [LABELS[k] for k, _n in sorted(res.items(), key=lambda it: -it[1])][:5],
        "risks": risks,
        "first": first,
        # Le chef vient gouverner le premier village : (lui, qui prend sa bande)
        # (_chief_takes_the_village) ; None : il y est deja.
        "chief_comes": (heart.leader.name, band.leader.name) if swap else None,
        "villages": len(sites.of_tribe(state, band.tribe_id, "village")),
        "villages_max": _bonus(state, band.tribe_id).villages,
        "population": band.population,
        # D'autres clans restent nomades : ils s'eloigneront (chiefs).
        "clans": sum(1 for b in state.bands.values() if b.tribe_id == band.tribe_id and b.id != band.id and b.population > 0 and not b.village and b.kind != "armee"),
    }


def leave_block(state, band_id: int) -> str:
    band = state.bands.get(band_id)
    if band is None or not band.village:
        return "Pas un village"
    return ""


def leave(state, band_id: int) -> bool:
    """Le village est abandonne : la bande reprend la route, le lieu redevient
    un campement (avec ce qui ne tient pas dans le stock). Batiments perdus."""
    band = state.bands.get(band_id)
    site = site_of(state, band)
    if site is None:
        return False
    band.village = 0
    population.camp_back(band)
    cap = stock_max(band, state)
    extra = max(0.0, band.stock - cap) + site.data.seed
    band.stock = min(band.stock, cap)
    site.kind = "camp"
    site.store = extra
    site.data = VillageData()
    if state.tribes[band.tribe_id].is_player:
        _note(state, LogKind.SURVIE, f"{name(site)} est abandonné.", site.hex, to=band.tribe_id)
    return True


# --- palissade (le batiment "palissade") ---------------------------------------------------


# --- l'alerte : des etrangers pres du village ------------------------------------------


def _alert(state, site, band) -> None:
    """Tour de guet : on voit venir l'ennemi."""
    if not state.tribes[band.tribe_id].is_player or not has(site, "tour"):
        return
    if state.tick_count - site.data.alert < ALERT_EVERY:
        return
    for foe in state.bands.values():
        if foe.tribe_id == band.tribe_id or foe.population <= 0:
            continue
        if guerre.at_peace(state, foe.tribe_id, band.tribe_id):
            continue
        if points.lieux(state.world, foe, site) <= ALERT_RANGE:
            site.data.alert = state.tick_count
            who = state.tribes[foe.tribe_id].name if foe.tribe_id in state.tribes else "étrangers"
            what = "une troupe" if foe.kind == "armee" else f"{foe.population} personnes"
            _note(state, LogKind.COMBAT, f"Tour de guet de {name(site)} : des {who} approchent ({what}) !", foe.position, to=band.tribe_id)
            return


# --- chaque semaine --------------------------------------------------------------------


def turn_seasons(state) -> None:
    """LES SAISONS DES CHAMPS (sim._week, une phase a part juste apres la
    propagation des saisons, AVANT les repas de collect_food) : la saison
    locale qui change seme (printemps) ou recolte (automne). On mangeait
    d'abord : un village au grenier vide mourait de faim la semaine meme de
    sa moisson (351 morts en deux ans dans sa partie de l'an 48)."""
    systems.drive(turn_seasons_steps(state))


def turn_seasons_steps(state):
    """turn_seasons en morceaux (sim._week_steps) : un village a la fois."""
    for site in sorted(state.sites.values(), key=lambda s: s.id):
        yield
        if site.kind != "village":
            continue
        band = band_of(state, site)
        if band is None:
            continue
        site.tribe_id = band.tribe_id
        _turn_season(state, site, band)


def _turn_season(state, site, band) -> None:
    season = state.world.hex_season(site.hex)
    if site.data.season == season.value:
        return
    site.data.season = season.value
    site.data.season_at = state.tick_count
    if season is Season.PRINTEMPS:
        sow(state, site, band)
        # Une annee seche n'a pas de crue (annees).
        if state.world.terrain(site.hex) is _T.VALLEE and state.story_rng.random() < FLOOD_CHANCE and not annees.dry(state, site.hex):
            events.hook(state, "crue", tribe_id=band.tribe_id, band_id=band.id)
    elif season is Season.AUTOMNE:
        harvest(state, site, band)


def update(state) -> None:
    """Grain qui se perd, chantiers, semences en temps de famine, fievres,
    crues, troupes, tours de guet. Les saisons des champs (semailles,
    recolte) se font avant, dans turn_seasons ; un village qui ne les a pas
    eues (une partie relue, un essai qui n'appelle que update) les a ici."""
    systems.drive(update_steps(state))


def update_steps(state):
    """update en morceaux (sites.update_steps) : un village a la fois."""
    for site in sorted(state.sites.values(), key=lambda s: s.id):
        yield
        if site.kind != "village":
            continue
        band = band_of(state, site)
        if band is None:
            continue
        site.tribe_id = band.tribe_id
        tribe = state.tribes.get(band.tribe_id)
        if tribe is not None and tribe.settled_at < 0:
            # Ancienne sauvegarde, clan parti avec son village : l'age des
            # villages commence maintenant pour ce peuple.
            tribe.settled_at = state.tick_count
        bonus = _bonus(state, site.tribe_id)
        _turn_season(state, site, band)
        if band.stock > 0:
            band.stock *= 1.0 - GRAIN_ROT * rot_mult(state, site)
        batiments.advance_works(state, site, band)
        # Une fois par hiver (joue : a l'automne, puis encore en janvier) :
        # l'annee du lieu, d'un printemps a l'autre.
        year = annees.year_at(state, site.hex)
        if site.data.seed > 0 and site.data.asked != year and famine_near(state, site, band):
            site.data.asked = year
            if not events.hook(state, "semences", tribe_id=band.tribe_id, band_id=band.id):
                if not state.tribes[band.tribe_id].is_player and state.story_rng.random() < 0.5:
                    eat_seed(state, band)
        if state.tick_count % 4 == 0:
            _unrest(state, site, band)
        if band.away and state.tick_count >= band.away_until:
            back = population.camp_back(band)
            if tribe is not None and tribe.is_player:
                _note(state, LogKind.SURVIE, f"La fièvre est passée : {francais.nombre(back, 'personne')} de retour à {name(site)}.", site.hex, to=band.tribe_id)
        if state.tick_count % 4 == 0 and state.tick_count - site.data.fever >= FEVER_REST:
            risk = fever_risk(state, site, band)
            if risk and state.story_rng.random() < risk:
                site.data.fever = state.tick_count
                events.hook(state, "fievre_village", tribe_id=band.tribe_id, band_id=band.id)
        _alert(state, site, band)
    goods.update(state)
    troupes.update_armies(state)


# MANGER LES SEMENCES ? se demande quand la faim est EN VUE (2026-12-21 ; le
# testeur : 24 morts, puis la question) : le grenier ne tiendra pas jusqu'a la
# recolte (le creux), et il ne lui reste que SEED_ASK_WEEKS semaines de vivres.
# UN JOUEUR L'APPREND PLUS TOT (le deuxieme testeur : 1,5 s pour repondre) :
# SEED_ASK_PLAYER, et jamais a moins de SEED_ASK_LEAST semaines des semailles
# (la carte dure jusqu'a elles, events._waits ; apres, « Décisions » le permet
# toujours).
SEED_ASK_WEEKS = 8
SEED_ASK_PLAYER = 26
SEED_ASK_LEAST = 13


def famine_near(state, site, band) -> bool:
    """La faim, bientot (SEED_ASK_WEEKS). Le creux coute : chaque semaine
    chez un joueur, une fois par mois chez les autres, et seulement quand le
    grenier est bas."""
    human = is_human(state, band.tribe_id)
    if band.stock > (SEED_ASK_PLAYER if human else SEED_ASK_WEEKS) * band.population:
        return False
    if human and sow_in(state, site.hex) < SEED_ASK_LEAST:
        return False
    if not human and (state.tick_count + site.id) % 4:
        return False
    return food_low(state, site, band)[1] < 0


def eat_seed(state, band) -> float:
    site = site_of(state, band)
    if site is None:
        return 0.0
    seed = site.data.seed
    band.stock = min(stock_max(band, state) + seed, band.stock + seed)
    site.data.seed = 0.0
    return seed


def pillaged(state, band, rng=None) -> str:
    """Village battu : les champs brulent (recolte x0,6), et parfois un
    batiment (jamais la palissade). Rend le nom du batiment perdu."""
    site = site_of(state, band)
    if site is None:
        return ""
    site.data.burned = True
    rng = rng or state.story_rng
    lost = [b for b in built(site) if b not in ("palissade", "monument")]
    if lost and rng.random() < LOSE_BUILDING:
        gone = lost[int(rng.random() * len(lost)) % len(lost)]
        named = batiments.building_name(site, gone)
        batiments.lose_level(site, gone)
        return named
    return ""


def lost(state, band) -> None:
    """La bande du village a disparu : il n'en reste que des ruines."""
    site = site_of(state, band)
    if site is not None:
        state.sites.pop(site.id, None)
        tribe = state.tribes.get(band.tribe_id)
        if tribe is not None and tribe.is_player:
            _note(state, LogKind.COMBAT, f"{name(site)} n'est plus que ruines.", site.hex, to=tribe.id)


# --- la carte de la fievre (events.vocabulary) --------------------------------------------
# Les morts en nombre, pas en part ; ce que coute le camp au loin : l'hiver,
# le froid tue plus (FEVER_COLD fois) ; des bras manquent aux semailles et a
# la recolte (field_hands_mult).
FEVER_COLD = 2.5


def _fever_dead(band, share: float) -> int:
    return max(0, min(band.population - 1, max(1, round(band.population * share)))) if band.population > 4 else 0


def _camp_dead(state, band, share: float) -> int:
    winter = state.world.hex_season(band.position) is Season.HIVER
    return _fever_dead(band, share * (FEVER_COLD if winter else 1.0))


def _ev_fever_dead(state, inst, tribe, band, share) -> None:
    population.kill(band, _fever_dead(band, share), why=population.SICK)


def _ev_fever_camp(state, inst, tribe, band, share, weeks, dead) -> None:
    population.kill(band, _camp_dead(state, band, dead), why=population.SICK)
    if band.village:
        population.camp_out(band, max(1, round(band.population * share)), state.tick_count + weeks)


def _chips_fever_dead(state, inst, tribe, band, share) -> list:
    return [(francais.nombre(_fever_dead(band, share), "mort"), "perte")]


def _chips_fever_camp(state, inst, tribe, band, share, weeks, dead) -> list:
    out = [(francais.nombre(_camp_dead(state, band, dead), "mort") + (" (le froid)" if _camp_dead(state, band, dead) > _fever_dead(band, dead) else ""), "perte")]
    gone = max(1, round(band.population * share))
    out.append((f"{francais.nombre(gone, 'personne')} au loin {weeks} sem.", "neutre"))
    site = site_of(state, band)
    if site is not None and site.data.fields:
        step, left = next_step(state, site)
        if left <= weeks:
            out.append((f"absents {'à la récolte' if step.startswith('R') else 'aux semailles'}", "perte"))
    return out


EVENT_CONDITIONS: dict = {}
EVENT_EFFECTS = {"fievre_morts": _ev_fever_dead, "fievre_camp": _ev_fever_camp}
EVENT_TEXTS = {
    "fievre_morts": lambda a: f"{round(a[0] * 100)} % de la bande meurt",
    "fievre_camp": lambda a: f"{round(a[0] * 100)} % du village vit au loin {a[1]} sem., {round(a[2] * 100)} % meurt",
}
EVENT_CHIPS = {"fievre_morts": _chips_fever_dead, "fievre_camp": _chips_fever_camp}
# Ce qu'ils coutent (events.toll) : (morts, partis, semaines de vivres).
EVENT_TOLLS = {
    "fievre_morts": lambda state, inst, tribe, band, share: (_fever_dead(band, share), 0, 0),
    # Des bras de moins, le temps du camp.
    "fievre_camp": lambda state, inst, tribe, band, share, weeks, dead: (_camp_dead(state, band, dead), 0, share * weeks),
}


# --- lecture ----------------------------------------------------------------------------


def field_site(state, h):
    """Le village dont cette case est un champ (ou None)."""
    idx = state.world._index(h)
    if idx is None:
        return None
    for site in state.sites.values():
        if site.kind == "village" and list(idx) in site.data.fields:
            return site
    return None


def soil_avg(site) -> float:
    soil = site.data.soil
    fields = site.data.fields
    if not fields:
        return 1.0
    return sum(soil.get(_key(c, r), 1.0) for c, r in fields) / len(fields)


def next_step(state, site) -> tuple[str, int]:
    """Prochaine etape des champs (semailles ou recolte) et dans combien de
    semaines : la saison LOCALE (la recolte : harvest_in ; les semailles :
    sow_in, le retard de latitude du printemps), jamais 13 semaines par
    saison au calendrier (2 a 7 semaines trop tot, regle 4.1)."""
    season = state.world.hex_season(site.hex)
    if season in (Season.PRINTEMPS, Season.ETE):
        return "Récolte à l'automne", harvest_in(state, site)
    return "Semailles au printemps", sow_in(state, site.hex)


def lines(state, band) -> list[str]:
    """Lignes de la fiche d'une bande installee."""
    site = site_of(state, band)
    if site is None:
        return []
    fields = site.data.fields
    seed = site.data.seed
    levels = sum(n for b, n in site.data.buildings.items() if b != "monument")
    out = [f"Village de {name(site)}  ·  champs {len(fields)}  ·  semences {seed:.0f}  ·  bâtiments {levels}  ·  logés {band.population}/{batiments.housing(site)}"]
    season = state.world.hex_season(site.hex)
    crop = expected_harvest(state, site, band)
    if fields:
        year = annees.word(state, site.hex)
        out.append(f"Récolte attendue à l'automne : environ {crop:.0f}  ·  " + (year or f"sol {100 * soil_avg(site):.0f} %"))
    elif season in (Season.ETE, Season.AUTOMNE, Season.HIVER):
        last = site.data.last_harvest
        out.append(f"Dernière récolte : {last}  ·  semailles au printemps" if last is not None else "Semailles au printemps")
    job = works(site)
    if job:
        more = f" (+{len(site.data.queue)} en file)" if site.data.queue else ""
        out.append(f"Chantier : {batiments.BUILDINGS[job[0]].name} (encore {job[1]} sem.){more}  ·  [V] pour gérer le village")
    elif batiments.palisade_state(site) == "built":
        wall = batiments.building_name(site, "palissade")
        mult = f"{batiments.value(site, 'palissade', 'defense', 1.0):.1f}".replace(".", ",")
        out.append(f"{wall} : défense x{mult}  ·  [V] pour gérer le village")
    else:
        out.append("[V] pour gérer le village : bâtiments, troupes")
    return out


def _note(state, kind, text: str, where=None, to: int | None = None) -> None:
    """Au journal du joueur `to` (par defaut le joueur solo)."""
    note(state, kind, text, where, to=PLAYER_TRIBE_ID if to is None else to)


def occupations(state, band) -> dict:
    """Qui fait quoi dans une bande : {"chasse", "cueillette", "champs",
    "metiers" (metier -> gens), "soldats" (partis a la guerre), "valides"}."""
    men, women = fit_men(band), fit_women(band)
    out = {"chasse": 0, "cueillette": 0, "champs": 0, "metiers": {}, "soldats": 0, "valides": men + women}
    if band.kind == "armee":
        out["soldats"] = men
        return out
    if band.village:
        site = site_of(state, band)
        if site is not None:
            for cid, n in sorted(goods.teams(site).items()):
                if n <= 0 or cid not in goods.CRAFTS:
                    continue
                m, w = _craft_take(cid, goods.TEAM * n, men, women)
                men -= m
                women -= w
                out["metiers"][cid] = m + w
            fields = len(site.data.fields)
            need = int(round(fields * FIELD_HANDS * ACTIVE_NORM))
            free = men + women
            take = min(need, free)
            if take > 0 and free > 0:
                m = int(round(take * men / free))
                w = take - m
                men -= m
                women -= w
                out["champs"] = take
            out["soldats"] = sum(troupes.men_away(state, site).values())
    out["chasse"] = men
    out["cueillette"] = women
    return out


def free_for_craft(state, band, cid: str) -> int:
    """Combien de gens du bon sexe pourraient encore entrer a ce metier."""
    men, women = fit_men(band), fit_women(band)
    site = site_of(state, band)
    if site is not None:
        for other, n in sorted(goods.teams(site).items()):
            if n <= 0 or other not in goods.CRAFTS:
                continue
            m, w = _craft_take(other, goods.TEAM * n, men, women)
            men -= m
            women -= w
    sex = CRAFT_SEX.get(cid, "")
    return men if sex == "hommes" else women if sex == "femmes" else men + women


def occupation_lines(state, band) -> list[str]:
    o = occupations(state, band)
    parts = []
    # Ceux qui pechent, quand l'arbre pousse : il disait 27 % des efforts, et cette ligne ne parlait que de chasse et de cueillette (2026-12-29).
    parts_dehors, tous = systems.fn("arbre.dehors")(state, band), o["chasse"] + o["cueillette"]
    for u, mot in (("pecher", "à la pêche"), ("elever", "près des bêtes"), ("cultiver", "aux semis")):
        n = round(parts_dehors.get(u, 0.0) * tous)
        if n:
            m = min(o["chasse"], round(n * o["chasse"] / max(1, o["chasse"] + o["cueillette"])))
            o = {**o, "chasse": o["chasse"] - m, "cueillette": max(0, o["cueillette"] - (n - m))}
            parts.append(f"{n} {mot}")
    if o["chasse"]:
        parts.append(f"{o['chasse']} à la chasse")
    if o["cueillette"]:
        parts.append(f"{o['cueillette']} à la cueillette")
    if o["champs"]:
        parts.append(f"{o['champs']} aux champs")
    for cid, n in o["metiers"].items():
        parts.append(f"{n} {CRAFT_WORKERS.get(cid, cid)}")
    if o["soldats"] and band.kind != "armee":
        parts.append(f"{o['soldats']} à la guerre")
    return [" · ".join(parts)] if parts else []
