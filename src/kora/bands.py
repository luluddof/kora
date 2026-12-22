"""LES BANDES ET LEURS PEUPLES : les outils que tous les systemes partagent.

Les bandes proches (grille de l'IA), un nouvel id, les reserves (stock_max),
le prestige gagne (gain_prestige), les savoirs d'un peuple (bonus_of), les
chemins (set_goto, set_march_to_band, pursuit_path : aux plafonds de
path.search_limits ; ils rendent False quand l'ordre n'est pas donne),
combien de bandes un peuple peut
avoir (max_bands_of), se scinder (split_band), se reunir (merge_bands), les
combattants d'une bande (fighters).
LES VIVRES JUSQU'AU PRINTEMPS (provisions, 2026-12-02 ; 2026-12-04) : les
semaines a venir d'une bande nomade (ou d'une troupe, pour sa fiche)
rejouees comme sim les jouera : la collecte de chaque saison LOCALE
(local_season : World.season_lag), l'epuisement des lieux trop cueillis, la
croissance du mois, le trait du chef et les pistes du pays
(systems.FORAGE_MULT), le plafond de la reserve ; jusqu'a ce que, l'hiver
passe, la collecte nourrisse de nouveau la bande. UNE prevision, UN mot
(food_verdict : "vide", "loin", "juste", "tient") : la fiche de la bande,
l'alerte, la bulle des vivres de la barre et le risque de disette la lisent
(objectifs.band_food, situations) ; jamais l'IA, ni la simulation.
Etage 5 (tools/dependances.py) : il n'importe que plus bas ; ce que les
systemes y ajoutent passe par systems.py (systems.STOCK_WEEKS,
systems.FORAGE_MULT).
N'importe pas pygame.
"""

from __future__ import annotations

import copy

from src.kora import annees, francais, population, systems, tech, units
from src.kora import points
from src.kora.gamestate import GameState, between, held_hit, is_human, note, screen_held
from src.kora.log import LogKind
from src.kora.path import MOVE_POINTS_PER_WEEK, astar, astar_steps, search_limits
from src.kora.peoples import MINOR_BAND_CUT, civ_of, civ_villages
from src.kora.types import Band, Hex, Order, OrderKind, Season, stay_order
from src.kora.world import enter_cost_for, food_production, hex_distance_wrapped, local_winter_weeks


FORAGE_RADIUS = 2
STOCK_MAX_FACTOR = 10
SPLIT_MIN_POP = 20
MAX_BANDS_PER_TRIBE = 8
GRID = 8


def build_band_grid(state: GameState) -> dict:
    grid: dict = {}
    world = state.world
    for b in state.bands.values():
        if b.population <= 0:
            continue
        idx = world._index(b.position)
        if idx is None:
            continue
        grid.setdefault((idx[0] // GRID, idx[1] // GRID), []).append(b)
    return grid


def bands_near(state: GameState, h: Hex, radius: int) -> list[Band]:
    """Bandes vivantes a `radius` cases ou moins de h (grille pendant l'IA,
    sinon parcours complet). Ordre : par id."""
    world = state.world
    grid = state.band_grid
    if grid is None:
        found = [b for b in state.bands.values() if b.population > 0 and points.lieux(world, b, h) <= radius]
        found.sort(key=lambda b: b.id)
        return found
    idx = world._index(h)
    if idx is None:
        return []
    col, row = idx
    nbx = -(-world.width // GRID)
    found = []
    # Les rangees sont plus serrees que les colonnes (racine de 3 sur 2) : un
    # cercle de `radius` lieux (arrondis), autour d'une bande dont le point
    # est a 0,58 lieu au plus du centre de sa case, s'etend sur
    # (radius + 1,08) / 0,866 rangees (revue du 2026-11-27 : la grille n'en
    # cherchait que radius, l'IA ne voyait pas le haut et le bas du cercle ;
    # le meme defaut que la vue, corrige en 0.31 : world._radius_deltas).
    rows = (2 * radius + 3) * 1000 // 1732
    for by in range((row - rows) // GRID, (row + rows) // GRID + 1):
        if by < 0 or by * GRID >= world.height:
            continue
        seen_x = set()
        for bx in range((col - radius - 1) // GRID, (col + radius + 1) // GRID + 1):
            key_x = bx % nbx if world.wrap_x else bx
            if key_x in seen_x:
                continue
            seen_x.add(key_x)
            for b in grid.get((key_x, by), ()):
                if points.lieux(world, b, h) <= radius:
                    found.append(b)
    found.sort(key=lambda b: b.id)
    return found


def unit_word(state: GameState, band: Band) -> tuple[str, bool]:
    """CE QU'EST UNE BANDE, EN MOTS, pour une phrase (2026-12-09, sixieme
    tour, le testeur : "La bande s'arrête" pour un clan) : ("la troupe",
    True), ("le village", False) (2026-12-21, le deuxieme testeur : « votre
    bande » d'un village), ("la bande", True) (celle du chef de la tribu),
    ("le clan", False) ; le booleen : feminin (elle, il). Les memes mots que la
    fiche (render.band_who_fr) et la colonne (objectifs)."""
    if band.kind == "armee":
        return "la troupe", True
    if band.village:
        return "le village", False
    tribe = state.tribes.get(band.tribe_id)
    if tribe is not None and tribe.chief_band == band.id:
        return "la bande", True
    return "le clan", False


def new_band_id(state: GameState) -> int:
    # Jamais reutiliser l'id d'une bande morte : un ordre "marcher vers"
    # ou un marqueur de combat pourrait viser la mauvaise bande.
    nid = max(state.next_band_id, max(state.bands, default=0) + 1)
    state.next_band_id = nid + 1
    return nid


def is_shielded(state: GameState, band: Band) -> bool:
    return band.retreating or state.tick_count < band.shield_until


def _water_ok(state: GameState, tribe_id: int) -> bool:
    tribe = state.tribes.get(tribe_id)
    return bool(tribe and tribe.cabotage)


def _herd_ok(state: GameState, tribe_id: int) -> bool:
    tribe = state.tribes.get(tribe_id)
    return bool(tribe and tribe.troupeau)


def gain_prestige(state, tribe, amount: int) -> int:
    """Un peuple gagne du prestige (plafond 100) ; le bonus prestige_gain
    (le grand monument) le multiplie. Rend ce qui a ete gagne."""
    if tribe is None or amount <= 0:
        return 0
    mult = tech.bonuses(tribe).prestige_gain
    if mult != 1.0:
        amount = max(1, round(amount * mult))
    before = tribe.prestige
    tribe.prestige = min(100, tribe.prestige + amount)
    return tribe.prestige - before


def bonus_of(state: GameState, tribe_id: int) -> tech.Bonuses:
    tribe = state.tribes.get(tribe_id)
    return tech.bonuses(tribe) if tribe is not None else tech.NO_BONUS


def costs_of(state: GameState, tribe_id: int) -> dict:
    tribe = state.tribes.get(tribe_id)
    return tech.move_costs(tribe) if tribe is not None else tech.BASE_MOVE_COST


def _tribe_pop(state: GameState, tribe_id: int) -> int:
    return sum(
        b.population
        for b in state.bands.values()
        if b.tribe_id == tribe_id and b.population > 0
    )


# --- les vivres d'une campagne ----------------------------------------------------
# Une estimation rapide (sans chemin) des semaines de marche : WALK_COST
# points par case, le cout moyen d'une case de pays (plaine 10, foret 20...).
WALK_COST = 12


def weeks_between(state: GameState, a, b) -> int:
    """Semaines de marche estimees entre deux cases (au moins 0)."""
    d = state.world.distance(a, b)
    return -(-d * WALK_COST // MOVE_POINTS_PER_WEEK)


def food_weeks(band: Band) -> float:
    """Les semaines que la bande tient avec ses vivres (sans rien trouver)."""
    return band.stock / max(1, band.population)


# En campagne, on vit en partie du pays : on puise au moins CAMPAIGN_EAT de
# sa ration dans ses vivres (la marche, la troupe nombreuse, le pays deja
# fouille).
CAMPAIGN_EAT = 0.4


def campaign_weeks(state: GameState, band: Band) -> float:
    """Les semaines que la bande tient en campagne : ses vivres, plus ce
    qu'elle trouve sur le pays ou elle est (une estimation)."""
    know = bonus_of(state, band.tribe_id)
    found = annees.wild(state, band.position) * sum(food_production(state.world, h, state.world.hex_season(h), bonus=know) for h in forage_hexes(state, band))
    need = max(CAMPAIGN_EAT * band.population, band.population - found)
    return band.stock / max(1.0, need)


def stock_max(band: Band, state: GameState | None = None) -> float:
    # Semaines de reserve : 10 de base, plus les savoirs (fumage, poterie) ;
    # un village a son grenier (villages.STORE_WEEKS, Greniers).
    if state is None:
        return STOCK_MAX_FACTOR * band.population
    know = bonus_of(state, band.tribe_id)
    weeks = know.stock_weeks
    # Le grenier d'un village, et ce que d'autres systemes y ajoutent
    # (systems.STOCK_WEEKS).
    weeks += systems.total(systems.STOCK_WEEKS, state, band)
    return weeks * band.population


def forage_hexes(state: GameState, band: Band) -> list[Hex]:
    # Autour du POINT de la bande (points.around), plus du centre de sa case.
    return points.around(state.world, band, FORAGE_RADIUS)


# --- les vivres jusqu'au printemps (2026-12-02 ; 2026-12-04) ---------------------
# Le testeur, partie neuve : 413 vivres a l'automne, la famine des la semaine 2
# du printemps, et "Risque : la disette" a la semaine 5, APRES les morts. Le
# risque ne regardait que la reserve du jour (moins de 2 semaines, a
# l'automne ou l'hiver du calendrier) une fois par mois ; la collecte d'hiver
# (le quart de celle de l'automne) ne se voyait qu'une fois l'hiver arrive sur
# la bande. La prevision rejoue les semaines a venir, saison locale par saison
# locale, jusqu'a ce que la collecte d'ici nourrisse de nouveau la bande, l'hiver
# passe : au plus LEAN_HORIZON semaines (une annee).
# LA MEME PARTOUT (2026-12-04, les testeurs : la fiche disait "de quoi tenir
# 10 semaines" a l'automne pour un hiver de 12, la reserve divisee par le
# besoin, quand l'alerte rejouait les saisons ; une bande de 46 que la
# prevision disait passer l'hiver avait faim au printemps) : la fiche, l'alerte,
# le risque et la bulle des vivres lisent TOUS cette prevision, et elle rejoue
# ce que fait la semaine du monde : les lieux trop cueillis qui tombent a la
# moitie puis se refont de 0,1 par semaine (sim.update_exhaustion_steps : au
# sortir de l'hiver, le printemps ne nourrit pas tout de suite), les naissances
# et les morts en paix de chaque mois (systems.BIRTHS, population.deaths_due),
# le trait du chef et les pistes du pays (systems.FORAGE_MULT).
LEAN_HORIZON = 52
# La prevision en morceaux (forecast_steps, provisions_steps ; le plan d'hiver
# du peuple, situations.plan_steps, en fait des dizaines : 2026-12-09, tour 6,
# aucune image figee par le plan) : un `yield` apres les marches, apres la
# mise en place, puis toutes les FORECAST_SLICE semaines rejouees, chaque
# semaine si elle marche ou si d'autres marchent (un morceau : 6 ms au plus
# sur sa partie de l'an 6). Le meme calcul, dans le meme ordre (forecast :
# d'un coup).
FORECAST_SLICE = 4
# LE SENS DE LA RESERVE (2026-12-11, tour 8, les deux testeurs : la meme
# semaine, pour la meme reserve, une pointe verte vers le haut dans la bulle de
# l'alerte et une rouge vers le bas sur la fiche ; la bulle lisait la collecte
# de la semaine, la fiche le mois passe) : la prevision dit ou va la reserve
# d'ici AHEAD_WEEKS semaines ("ahead" : la sienne, sans celle du lieu) ;
# stock_sense en fait LA pointe de la fiche, de la bulle et de la barre.
AHEAD_WEEKS = 4
# La pression d'une personne sur un lieu de collecte (sim.collect_food_steps :
# population / 19).
PRESSURE_PER = 19.0
# Un lieu trop cueilli (sim.update_exhaustion_steps) : au-dela de deux fois ce
# qu'il donne, il tombe a WORN ; sinon il se refait de RECOVERY par semaine
# (plus le savoir qui l'accelere).
WORN = 0.5
RECOVERY = 0.1


def local_season(world, h: Hex, week: int) -> Season:
    """La saison de ce lieu a cette semaine du calendrier (1 a 52) : l'automne
    et l'hiver partent des poles, le printemps et l'ete de l'equateur
    (World.season_lag : le meme retard que la saison qui avance sur la carte ;
    l'hiver y dure world.local_winter_weeks, la duree que la fiche affiche)."""
    return _calendar_season(week, world.season_lag(h, True), world.season_lag(h, False))


def _calendar_season(week: int, cold: int, warm: int) -> Season:
    """local_season, ses deux retards donnes (season_line les lit une fois)."""
    if week >= 40 + cold or week < 1 + warm:
        return Season.HIVER
    if week >= 27 + cold:
        return Season.AUTOMNE
    if week >= 14 + warm:
        return Season.ETE
    return Season.PRINTEMPS


SEASON_ORDER = (Season.PRINTEMPS, Season.ETE, Season.AUTOMNE, Season.HIVER)
_SEASON_RANK = {season: i for i, season in enumerate(SEASON_ORDER)}


def season_line(world, h: Hex, week: int, weeks: int) -> list:
    """Les saisons de ce lieu pour les `weeks` semaines qui viennent
    (la premiere : la semaine qui suit `week`). LA SAISON D'UN LIEU NE
    RECULE JAMAIS (2026-12-08, troisieme tour, une partie neuve : "au plus
    bas environ 84 vivres dans 5 semaines" quand la reserve montait de 11
    par semaine) : la partie neuve commence au printemps PARTOUT
    (World.fill_season), quand le calendrier (local_season) garde encore
    l'hiver aux lieux loin de l'equateur ; la prevision rejouait 4 semaines
    d'hiver qui ne venaient pas. La carte fait foi d'abord ; le calendrier
    ne la fait qu'avancer : s'il dit la saison D'AVANT celle du lieu, le
    lieu garde la sienne (de meme l'hiver arrive une semaine avant que le
    calendrier ne le dise)."""
    cur = world.hex_season(h)
    # Les retards du lieu lus une fois, pas deux par semaine (2026-12-10,
    # tour 6 quater : chaque prevision en refaisait cinquante) ; les memes
    # saisons (local_season).
    cold = world.season_lag(h, True)
    warm = world.season_lag(h, False)
    rank = _SEASON_RANK
    out = []
    for k in range(1, weeks + 1):
        cal = _calendar_season((week - 1 + k) % 52 + 1, cold, warm)
        if (rank[cur] - rank[cal]) % 4 != 1:
            cur = cal
        out.append(cur)
    return out


def _forage_mult(state: GameState, band: Band, h: Hex) -> float:
    """Ce que la collecte gagne sur ce lieu, en plus des savoirs
    (systems.FORAGE_MULT : le trait du chef, les pistes du pays)."""
    mult = 1.0
    for path in systems.FORAGE_MULT:
        mult *= systems.fn(path)(state, band, h)
    return mult


def _forage_mults(state: GameState, band: Band, hexes) -> dict:
    """_forage_mult de chaque lieu, d'un bloc (rien ne bouge entre deux) : les
    savoirs du peuple (tech.bonuses) lus une fois, pas une fois par lieu, hors
    de la semaine du monde aussi (l'ecran, le plan d'hiver : sans le memo de
    la semaine, ils se recomptaient pour chaque lieu ; 2026-12-10, tour 6
    quater). Les memes nombres."""
    if tech.tick_memo() is not None:
        return {h: _forage_mult(state, band, h) for h in hexes}
    old = tech.swap_tick_memo({})
    try:
        return {h: _forage_mult(state, band, h) for h in hexes}
    finally:
        tech.swap_tick_memo(old)


def forecast(state: GameState, band: Band, pending: bool = False) -> dict:
    """LA PREVISION DES VIVRES d'une bande, si elle reste ou elle est,
    calculee (sans memoire ; provisions la garde pour l'ecran). Les semaines a
    venir sont rejouees jusqu'a la fin de sa saison maigre (l'hiver, puis le
    printemps qui ne nourrit pas encore). Rend :
      "out"       dans combien de semaines la reserve s'epuise (None : elle
                  tient) ;
      "short"     les vivres qui manqueront (chaque vivre qui manque tue) ;
      "low"       la reserve au plus bas, et "low_at" dans combien de
                  semaines ;
      "winter_in" dans combien de semaines l'hiver arrive ici (0 : il y est ;
                  None : pas d'hiver d'ici un an) ; "winter_end" dans combien
                  il finit (None : pas d'hiver, ou au-dela) ; "winter_weeks" :
                  sa duree ici (world.local_winter_weeks, celle de la fiche) ;
      "lean_end"  dans combien de semaines la collecte d'ici la nourrit de
                  nouveau, l'hiver passe, ou le manque en cours fini (la
                  derniere semaine de l'hiver, le printemps maigre : la
                  prevision s'arrete la, ses morts sont celles de ce manque ;
                  "spring" : le meme, l'ancien nom) ;
      "winter"    la collecte d'une semaine d'hiver ici ; "now" : celle
                  d'aujourd'hui (forage_now, celle de la fiche) ;
      "need"      ce que la bande mange par semaine aujourd'hui ; "cap" : ce
                  que sa reserve peut garder ; "stock" : la reserve d'ou elle
                  part ;
      "walk"      les semaines de marche qui lui restent (route_of ; 0 : elle
                  ne marche pas) : une bande en marche cueille la ou elle
                  passe, puis la ou elle va, et la prevision est celle de SA
                  DESTINATION ("winter_weeks" : l'hiver de la-bas) ;
      "dip"       le plus bas avant que la reserve ne revienne a son niveau
                  d'aujourd'hui, "dip_at" quand, "back_at" quand elle y
                  revient (None : pas avant le vide ou la fin) ;
      "larder"    les vivres du campement ou de la cache de son peuple ou
                  elle sera (systems.LARDER : elle les mange quand les siens
                  sont finis), "larder_kind" son genre, "larder_used" ce que
                  la prevision y mange ; "low", "dip" comptent sa reserve ET
                  celle-la ("stock" : la sienne seule) ; "larder" est SA PART
                  (larder_share : les parts des bandes du lieu font le tout) ;
                  "larder_site" le lieu, "larder_ahead" ce qui lui en reste
                  dans AHEAD_WEEKS semaines ;
      "spill"     ce que le plafond de sa reserve ("cap", "cap_weeks"
                  semaines par personne) a fait perdre avant le premier
                  manque : une reserve PLEINE AU MAXIMUM qui ne suffit pas ;
                  "spill_weeks" : quand ((semaine, vivres perdus), ...) ;
      "crowded"   l'hiver, ses bouches trop cueillent ses lieux (ils
                  donnent moitie moins : PRESSURE_PER, WORN) ;
      "shared"    d'autres bandes y cueillent aussi (s'en eloigner sert) ;
      "ahead"     sa reserve (la sienne : "stock") dans AHEAD_WEEKS semaines ;
      "year"      l'annee qu'il fait la ou elle sera (annees.kind : la collecte
                  la compte jusqu'au prochain printemps) ;
      "lack"      les semaines ou la collecte ne la nourrit pas, jusqu'a la fin
                  de la prevision ou du temps maigre : {"weeks", "winter" (en
                  hiver), "gain", "need" (en moyenne par semaine)}, ou None.
    LA SAISON D'UN LIEU NE RECULE JAMAIS (season_line : la carte d'abord).
    ENTRE DEUX SEMAINES, la premiere semaine rejouee est la prochaine.
    pending : AU MILIEU de la semaine du monde, l'horloge a deja avance mais
    la collecte n'est pas faite (le risque de disette s'y regardait jusqu'au
    2026-12-10 ; il se regarde a la fin de la semaine, situations.week_end) :
    cette semaine-la est rejouee d'abord, et la prevision est celle que
    l'ecran montrera a la fin de la semaine. Avant (2026-12-08, un testeur :
    "passe l'hiver tout juste, au plus bas 31 vivres", puis 2 morts de faim),
    une prevision faite a mi-semaine sautait une semaine de manque (38 vivres
    pour 48 bouches en hiver)."""
    return _provisions(state, band, pending)


def own_forecast(state: GameState, band: Band, pending: bool = False) -> dict:
    """La prevision de SES vivres seuls, sans la reserve du lieu (dry) : ce
    qu'un clan peut donner (sites.givers)."""
    return _provisions(state, band, pending, dry=True)


def forecast_steps(state: GameState, band: Band, pending: bool = False):
    """forecast en morceaux (FORECAST_SLICE) ; sa valeur de retour est la
    prevision."""
    return (yield from _provisions_steps(state, band, pending))


def larder_share(state: GameState, band: Band, store: float, mates: tuple, pending: bool = False) -> float:
    """SA PART DE LA RESERVE D'UN LIEU que d'autres bandes de son peuple
    mangent aussi (2026-12-08, tour 5, en jouant : la bande d'Ilta et le clan
    de Diar sur le meme campement disaient chacun "et 230 au campement" ;
    compter au prorata des bouches disait ensuite "il manquera 20" au clan,
    alors que la bande, qui avait de quoi, n'y toucherait pas). Ce que chacune
    y prendrait : ce qui lui manquerait sans le lieu (la prevision sans lui,
    dry), AU PRORATA DE CE QUI MANQUE A CHACUNE, qu'il y en ait assez ou non
    (2026-12-12, tour 8 ter, le testeur B : la bande d'Ilta, 32, sur son
    campement, « −3 au printemps » ; scindee sur place, les DEUX moities
    disaient « passe l'hiver (campement) », « au plus bas environ 73 vivres,
    sa part du campement comprise » ; joue, les morts sont les memes, scindee
    ou non). Avant : « assez pour toutes, sa part est ce que les autres
    laissent » donnait a CHACUNE tout le reste, et le meme reste se comptait
    autant de fois qu'il y avait de bandes. Les parts font le tout, jamais
    plus ; personne n'en a besoin : au prorata des bouches."""
    if not mates:
        return store

    def need(b: Band) -> float:
        dry = _provisions(state, b, pending, dry=True)
        return float(dry["short"]) if dry["out"] is not None else 0.0

    others = [state.bands[i] for i in mates if i in state.bands]
    own = need(band)
    wanted = own + sum(need(b) for b in others)
    if wanted > 0:
        return store * own / wanted
    return store * band.population / max(1, band.population + sum(b.population for b in others))


# L'ECRAN NE REFAIT PAS TOUTES LES PREVISIONS DANS LA MEME IMAGE (2026-12-09,
# apres le tour 6 : un ordre en pause change la marche d'une bande, donc la
# prevision de toutes les bandes du peuple, roads_of ; l'image de l'ordre les
# refaisait toutes, 16 ms, et durait 39 ms) : pendant une image (state
# "_forecast_work", pose par Play le temps du dessin), SCREEN_FORECASTS
# previsions au plus se refont ; pour les autres, l'ecran garde celle d'avant
# et la demande (Play._plan_frame la refait en morceaux, entre deux images ;
# forecast_rev change, l'alerte et la fiche la disent a l'image suivante).
# AUCUNE (2026-12-10, tour 6 ter, le coordinateur : "une image de 38 a 91 ms
# se sent ; une fiche qui change une ou deux images plus tard, non") : la
# seule permise etait celle de la bande qu'on vient d'envoyer, une prevision
# en marche, 9 a 15 ms sur une machine chargee, entiere dans le dessin. Le
# dessin garde celle d'avant et la demande ; Play._plan_frame la refait en
# morceaux, la bande choisie d'abord. Une bande sans prevision d'avant (une
# moitie nee d'une scission, le chargement) a la sienne tout de suite.
SCREEN_FORECASTS = 0


def provisions(state: GameState, band: Band, troops: bool = False) -> dict | None:
    """provisions_steps d'un coup ; pendant une image (SCREEN_FORECASTS), la
    prevision d'avant si d'autres ont deja ete refaites."""
    work = state.__dict__.get("_forecast_work")
    if work is not None and not state.__dict__.get("_mid_step") and not screen_held(state):
        hit = (state.__dict__.get("_forecast_shown") or {}).get(band.id)
        key = _shown_key(state, band) if hit is not None else None
        if hit is not None and hit[0] != key and _shared(state, band, key) is None:
            if work[0] >= SCREEN_FORECASTS:
                work[1].add(band.id)
                return hit[1]
            work[0] += 1
    return systems.drive(provisions_steps(state, band, troops))


def share_forecast(state: GameState, band: Band, value: dict) -> None:
    """LA PREVISION DU MONDE DONNEE A L'ECRAN (2026-12-10, tour 6 quater) : le
    risque de disette la fait a la fin de la semaine (situations.week_end ;
    forecast, le meme calcul que provisions_steps), sur la partie que l'ecran
    montrera entre deux semaines. Elle attend a part ("_forecast_next", avec
    la cle de l'ecran : _shown_key) : au milieu du pas, l'ecran garde celle
    d'avant ; apres, provisions_steps la prend si la partie n'a pas change
    (la meme cle : un ordre applique entre deux semaines la change), au lieu
    de la refaire. La simulation l'ecrit, ne la lit jamais."""
    ready = state.__dict__.setdefault("_forecast_next", {})
    if len(ready) > 256:
        ready.clear()
    ready[band.id] = (_shown_key(state, band), value)


def _shared(state: GameState, band: Band, key: tuple):
    """La prevision du monde pour cette partie (share_forecast), ou None."""
    ready = state.__dict__.get("_forecast_next")
    got = ready.get(band.id) if ready else None
    return got[1] if got is not None and got[0] == key else None


def forecast_rev(state: GameState, band_id: int | None = None) -> int:
    """Le numero des previsions de l'ecran : il change a chaque prevision
    refaite (provisions_steps) ; les memoires de l'alerte (objectifs) le
    lisent. band_id : celui de la prevision de cette bande seulement (sa
    fiche, objectifs.band_food)."""
    if band_id is None:
        return state.__dict__.get("_forecast_rev", 0)
    return (state.__dict__.get("_forecast_revs") or {}).get(band_id, 0)


def provisions_steps(state: GameState, band: Band, troops: bool = False):
    """LA PREVISION QUE L'ECRAN MONTRE (forecast ; None : un village, une
    bande vide ; une troupe seulement si troops : sa fiche). La fiche, la
    colonne de gauche, la barre du haut et le risque de disette la lisent.
    TOUJOURS CELLE D'ENTRE DEUX SEMAINES (2026-12-08) : la semaine du monde se
    fait par morceaux et l'ecran dessine entre deux (sim.TickRunner) ; au
    milieu d'une semaine (state "_mid_step", pose par TickRunner._set_aside),
    l'horloge a avance mais la collecte n'est pas faite : une prevision faite
    la sautait une semaine de manque, et la fiche, l'alerte et la barre, faites
    a des moments differents, se contredisaient dans la meme image. Au milieu
    d'une semaine, l'ecran montre donc la derniere prevision d'entre deux
    semaines. Sa memoire n'est qu'a l'ecran : la simulation ne la lit jamais
    (situations : forecast(pending=True)). En morceaux (FORECAST_SLICE : le
    plan d'hiver) ; sa valeur de retour est la prevision."""
    if band.population <= 0 or band.village or (band.kind == "armee" and not troops):
        return None
    memo = state.__dict__.setdefault("_forecast_shown", {})
    hit = memo.get(band.id)
    if state.__dict__.get("_mid_step"):
        if hit is not None and hit[2] == between(state):
            return hit[1]
        # Pas vue juste avant ce pas (une bande qu'on survole pour la
        # premiere fois au milieu d'une semaine) : faite, sans la garder.
        return (yield from _provisions_steps(state, band))
    if screen_held(state):
        # L'image de la semaine se prend en morceaux : la prevision d'avant,
        # jusqu'a la fin (gamestate.hold_screen).
        frozen = held_hit(state, "_forecast_shown", band.id)
        if frozen is not None:
            return frozen[1]
    key = _shown_key(state, band)
    if hit is not None and hit[0] == key:
        value = hit[1]
    else:
        value = _shared(state, band, key)
        if value is None:
            value = yield from _provisions_steps(state, band)
        if len(memo) > 256:
            memo.clear()
        if _shown_key(state, band) != key:
            # La partie a change entre deux morceaux (un ordre en pause,
            # pendant que Play._plan_frame faisait le plan) : pas gardee.
            return value
        state.__dict__["_forecast_rev"] = forecast_rev(state) + 1
        revs = state.__dict__.setdefault("_forecast_revs", {})
        revs[band.id] = revs.get(band.id, 0) + 1
    memo[band.id] = (key, value, between(state))
    return value


def _shown_key(state: GameState, band: Band) -> tuple:
    """Ce qui change la prevision de l'ecran (provisions_steps, sa memoire)."""
    return (
        state.step, state.tick_count, state.clock.week, band.position, band.fu, band.fv, band.population,
        band.stock, band.leader.pid if band.leader is not None else None,
        # Sa marche : un ordre donne en pause change la prevision.
        len(band.path), band.path[-1] if band.path else None, band.aim_u, band.aim_v, band.order.kind,
        # Le campement ou la cache ou elle est (sites.larder_food) : deposer,
        # reprendre en pause change la prevision (2026-12-08, tour 5).
        tuple(systems.parts(systems.LARDER, state, band)),
        # LES MARCHES DES AUTRES BANDES DE SON PEUPLE (2026-12-09, tour 6, le
        # testeur : en pause, un ordre donne au clan de Diar, et l'alerte de la
        # bande d'Ilta disait encore "avec les bandes qui y cueillent aussi") :
        # la prevision les suit (_provisions : moved).
        roads_of(state, band.tribe_id),
    )


def roads_of(state: GameState, tid: int) -> tuple:
    """Ce que les ordres du joueur changent, en pause, chez les bandes d'un
    peuple : leurs gens, leurs lieux, leurs marches (la memoire de l'ecran :
    provisions, objectifs, situations.winter_plan)."""
    return tuple(
        (b.id, b.population, b.position, b.fu, b.fv, len(b.path), b.path[-1] if b.path else None, b.aim_u, b.aim_v)
        for b in state.bands.values() if b.tribe_id == tid
    )


def movers(state: GameState, band: Band) -> dict:
    """LES AUTRES BANDES EN MARCHE QUI PEUVENT CUEILLIR PRES D'ELLE (2026-12-09,
    tour 6, le testeur : deux bandes envoyees au meme lieu, et l'alerte d'une
    bande restait fausse apres l'ordre donne a l'autre) : {bande : sa marche,
    route_of}. La prevision les suit semaine par semaine (_provisions)."""
    return systems.drive(movers_steps(state, band))


def movers_steps(state: GameState, band: Band):
    """movers en morceaux : un `yield` apres chaque marche (route_of : la
    vraie marche, jusqu'a LEAN_HORIZON semaines ; 2026-12-10, l'essai du
    joueur : 14 ms d'un bloc avant le premier morceau de la prevision)."""
    world = state.world
    span = 2 * FORAGE_RADIUS + 2 + len(band.path)
    out = {}
    # UNE COPIE, ET LES BANDES DISPARUES SAUTEES (2026-12-11, tour 7 : la
    # boucle s'arrete a chaque yield ; entre deux morceaux, une semaine, une
    # scission, une mort font naitre ou mourir une bande, et le dictionnaire
    # changeait sous la boucle : "dictionary changed size during iteration").
    for other in list(state.bands.values()):
        if state.bands.get(other.id) is not other:
            continue
        if other.id == band.id or other.population <= 0 or not other.path or other.village:
            continue
        if hex_distance_wrapped(other.position, band.position, world.width, world.wrap_x) > span + len(other.path):
            continue
        route = route_of(state, other)
        if route:
            out[other.id] = route
        yield
    return out


def route_of(state: GameState, band: Band) -> list:
    """LA MARCHE EN COURS d'une bande, semaine par semaine : [(lieu, point)]
    ou elle sera a la fin de chacune (points.walk_along : la vraie marche,
    celle de "2 semaines" au bout du chemin) ; [] : elle ne marche pas."""
    if not band.path:
        return []
    return points.walk_along(
        state.world, band.position, band.path, MOVE_POINTS_PER_WEEK, _water_ok(state, band.tribe_id),
        costs_of(state, band.tribe_id), points.point_of(state.world, band), points.aim_of(state.world, band),
        most=LEAN_HORIZON,
    )


def _at(band: Band, where) -> Band:
    """Une copie de la bande posee ailleurs (sa marche : la ou elle cueillera)."""
    spot = copy.copy(band)
    spot.position = where[0]
    spot.fu, spot.fv = where[1]
    spot.path = []
    return spot


def _provisions(state: GameState, band: Band, pending: bool = False, dry: bool = False) -> dict:
    """La prevision (forecast) ; dry : sans la reserve du lieu (ce qu'une
    bande y prendrait : larder_share)."""
    return systems.drive(_provisions_steps(state, band, pending, dry))


def _provisions_steps(state: GameState, band: Band, pending: bool = False, dry: bool = False):
    """_provisions en morceaux : un `yield` toutes les FORECAST_SLICE
    semaines rejouees ; le meme calcul, dans le meme ordre."""
    world = state.world
    tid = band.tribe_id
    herd = _herd_ok(state, tid)
    know = bonus_of(state, tid)
    pop0 = float(band.population)
    recovery = RECOVERY + max(0.0, know.recovery)
    full: dict = {}
    worn: dict = {}
    week = state.clock.week
    # UNE BANDE EN MARCHE (2026-12-08, troisieme tour, le testeur : un clan
    # parti vers une terre plus riche, arrivee dans 3 semaines, et la fiche,
    # l'alerte et la barre disaient "S'il hiverne ou il est... epuises,
    # changez de terre" ; arrive, il passait l'hiver) : la prevision suit sa
    # marche, la ou il passe chaque semaine, puis le lieu ou il va.
    route = route_of(state, band)
    here = (band.position, (band.fu, band.fv))
    places: dict = {}
    seasons: dict = {}
    # Un morceau : sa marche ; puis chacune des autres (des chemins).
    yield
    # Les autres bandes en marche (movers) : ou elles seront chaque semaine.
    walkers = yield from movers_steps(state, band)
    yield

    by_week: dict = {}

    def place(k: int) -> tuple:
        # Ou la bande cueille la semaine k (1 : la prochaine ; 0 : celle en
        # cours, sa marche faite) : (lieux, bouches voisines, ce que la
        # collecte y gagne, saisons, toutes les bouches, la reserve du lieu :
        # systems.LARDER, ce que l'annee y donne et jusqu'a quand on la
        # connait : annees). Lue jusqu'a quatre fois par semaine rejouee
        # (gather, eat, rot) : gardee par semaine (2026-12-10, tour 6 quater).
        got = by_week.get(k)
        if got is not None:
            return got
        where = here if not route or k <= 0 else route[min(k, len(route)) - 1]
        moved = {oid: r[min(k, len(r)) - 1] for oid, r in walkers.items()} if k > 0 and walkers else None
        key = (where, tuple(sorted(moved.items())) if moved else ())
        got = places.get(key)
        if got is None:
            spot = band if where == here else _at(band, where)
            hexes = forage_hexes(state, spot)
            crowd = foragers(state, spot, hexes, moved)
            line = seasons.get(where[0])
            if line is None:
                line = seasons[where[0]] = season_line(world, where[0], week, LEAN_HORIZON)
            got = places[key] = (
                hexes, {h: crowd[h] - pop0 for h in hexes}, _forage_mults(state, spot, hexes), line, crowd,
                () if dry else systems.parts(systems.LARDER, state, spot),
                annees.wild(state, where[0]), annees.known_weeks(line, world.hex_season(where[0])),
            )
        by_week[k] = got
        return got

    def produce(h: Hex, season: Season) -> tuple[float, float]:
        # (ce que le lieu donne a ce peuple, plein ; le seuil de l'epuisement :
        # sim.update_exhaustion_steps compare la pression au meilleur des deux).
        # Une table par saison (gather la lit sans appel).
        table = full.get(season)
        if table is None:
            table = full[season] = {}
        got = table.get(h)
        if got is None:
            mine = food_production(world, h, season, herd=herd, exhaustion=1.0, bonus=know)
            base = food_production(world, h, season, exhaustion=1.0)
            got = table[h] = (mine, max(base, mine))
        return got

    def gather(k: int, season: Season, pop: float) -> float:
        # Une semaine : l'epuisement (avant la collecte, comme la semaine du
        # monde : la pression de toutes les bouches du lieu), puis la collecte.
        # Un lieu rejoint en marche s'est refait les semaines d'avant. LE
        # COEUR DE LA PREVISION (une boucle par lieu et par semaine rejouee :
        # mille tours par prevision) : les memes calculs, dans le meme ordre,
        # sans appel ni recherche de trop (2026-12-10, tour 6 quater).
        hexes, others, mult, _line, _crowd, _larder, year, known = place(k)
        table = full.get(season)
        if table is None:
            table = full[season] = {}
        winter = season is Season.HIVER
        gain = 0.0
        # LES AUTRES GRANDISSENT COMME ELLE (2026-12-12, tour 8 ter, le
        # testeur B : deux moities scindees sur place disaient a elles deux
        # moins de manque que la bande entiere ; chacune laissait grandir ses
        # bouches et gardait l'autre a son nombre d'aujourd'hui : a deux, elles
        # cueillaient plus que les lieux ne donnent). Les bouches qui cueillent
        # les memes lieux suivent ses naissances : une bande scindee sur place
        # dit, en deux, ce qu'elle disait entiere.
        grow = pop / pop0
        for h in hexes:
            w = worn.get(h)
            if w is None:
                w = min(1.0, world.exhaustion(h) + recovery * max(0, k - 1))
            got = table.get(h)
            if got is None:
                got = produce(h, season)
            mine, top = got
            oth = others[h] * grow
            if top > 0 and (oth + pop) / PRESSURE_PER > 2.0 * top:
                w = WORN
                if winter and mine > 0 and oth / PRESSURE_PER <= 2.0 * top:
                    # Ses bouches a elle trop cueillent ce lieu l'hiver : une
                    # moitie partie ailleurs, il donnerait plus ("crowded") ;
                    # avec d'autres qui y cueillent ("shared") : qu'elle s'en
                    # eloigne (scinder ne servirait a rien).
                    crowded[0] = True
                    if oth > 0 and pop / PRESSURE_PER <= 2.0 * top:
                        # Seule, elle ne l'epuiserait pas : ce sont les autres
                        # (2026-12-09, tour 6 : "eloignez-la" pour une bande
                        # dont les voisines ne cueillaient qu'un bord).
                        crowded[1] = True
            else:
                w = min(1.0, w + recovery)
            worn[h] = w
            if mine > 0:
                gain += mine * w * mult[h] * pop / (oth + pop)
        # L'ANNEE DU LIEU (annees.wild, comme sim.collect_food_steps), tant
        # qu'elle dure ; au-dela du prochain printemps, personne ne la connait.
        return gain * year if k <= known else gain

    # LA RESERVE DU LIEU (systems.LARDER ; 2026-12-08, tour 5, le testeur :
    # "il en manquera environ 63", 183 vivres au campement) : quand ses vivres
    # sont finis, la bande mange ceux du campement ou de la cache ou elle est
    # (sim.collect_food_steps), qui se gatent chaque semaine (sites.update) ;
    # [vivres, reste par semaine, genre] par lieu.
    pools: dict = {}
    used = [0.0]
    crowded = [False, False]
    shares: dict = {}

    def mine(spot: tuple) -> float:
        # SA PART du lieu (larder_share), une fois par lieu.
        got = shares.get(spot[0])
        if got is None:
            if spot[1] == "village":
                # Le grenier d'un village (sites.larder) : au prorata des bouches
                # des clans d'alentour, sans refaire la prevision de chacun.
                got = spot[2] * pop0 / (pop0 + sum(state.bands[i].population for i in spot[4]))
            else:
                got = larder_share(state, band, spot[2], spot[4], pending)
            shares[spot[0]] = got
        return got

    def eat(k: int, stock: float) -> float:
        # Le manque de la semaine k, pris a la reserve du lieu ou elle est.
        if stock >= 0:
            return stock
        for spot in place(k)[5]:
            sid, kind, keep = spot[0], spot[1], spot[3]
            pool = pools.get(sid)
            if pool is None:
                # Vue pour la premiere fois : gatee depuis aujourd'hui.
                pool = pools[sid] = [mine(spot) * keep ** max(0, k - (0 if pending else 1)), keep, kind]
            took = min(pool[0], -stock)
            pool[0] -= took
            used[0] += took
            stock += took
        return stock

    def rot(k: int) -> float:
        # La fin de la semaine k (sites.update) : les reserves se gatent ; ce
        # que la bande a sous la main (la sienne et celle du lieu).
        for pool in pools.values():
            pool[0] *= pool[1]
        return sum(pools[spot[0]][0] if spot[0] in pools else mine(spot) for spot in place(k)[5])

    cap_weeks = stock_max(band, state) / pop0
    # LES GENS DU MOIS (2026-12-21) : la regle que la partie applique (les
    # naissances de ses meres, les morts en paix de ses ages), gardee pour la
    # prevision : en un an, ses ages changent peu.
    born = systems.total(systems.BIRTHS, state, band) / pop0
    # Et les familles du pays qui la rejoignent (systems.NEWCOMERS).
    coming = systems.total(systems.NEWCOMERS, state, band) / pop0
    dying = population.deaths_due(band) / pop0
    stock = band.stock
    pop = pop0
    # Ce que le plafond de la reserve a fait perdre avant le premier manque
    # (une reserve PLEINE AU MAXIMUM qui ne suffit pas : "spill") ; et QUAND
    # ("spill_weeks" : la semaine, ce qu'elle perd ; un savoir qui garderait
    # le reste n'en garde que ce qui deborde apres la fin de son etude).
    spill = 0.0
    spills: list[tuple[int, float]] = []
    # Le mois (sim : les naissances apres tick_count += 1) : au milieu d'une
    # semaine, le compte n'a pas encore avance.
    tick = state.tick_count + (1 if pending else 0)
    short = 0.0
    hungry = False
    # LES MORTS QUE LE MANQUE FERAIT (2026-12-09, tour 6, le testeur : une
    # bande partie sans vivres en plein hiver est morte en route, et la fiche
    # disait seulement "elle marche vers une autre terre") : chaque semaine de
    # manque, population.famine_loss (comme sim.collect_food_steps), l'hiver
    # adouci par les savoirs ; les morts ne mangent plus. "dead" : en tout ;
    # "dead_walk" : pendant la marche.
    deaths = [0, 0]
    cut = know.winter_famine

    def starve(k: int, missing: float, season: Season) -> None:
        miss = missing - deaths[0]
        alive = pop - deaths[0]
        if miss <= 0 or alive < 1:
            return
        loss = population.famine_loss(int(round(alive)), miss / alive)
        if season is Season.HIVER and cut != 1.0:
            loss = max(1, round(loss * cut))
        deaths[0] += loss
        if k <= len(route):
            deaths[1] += loss

    # LE COMPTE DU POURQUOI (2026-12-11, tour 8 bis, le testeur A : « réserve
    # 273 · −209 vivres · Cause : la collecte, 35/sem. en moyenne pour 53 (sur
    # 38 sem.) » ; son calcul, 273 − 18 × 38 = −411 : la cause ne comptait que
    # les semaines du manque, pas l'ete qui remplit la reserve avant, et « pour
    # 53 » comptait les naissances, pour un clan de 47) : depuis aujourd'hui,
    # semaine apres semaine, ce que la collecte donne, ce que les bouches
    # mangent, ce que le plafond fait perdre ("lost") et ce que la reserve du
    # lieu donne ("larder") ; pris a la derniere semaine du manque (ou au plus
    # bas, sans manque). Leur somme fait le nombre annonce : la reserve d'ou
    # elle part ("stock") − (mange − cueilli) − perdu + lieu = −manque (ou le
    # plus bas de sa reserve a elle). [cueilli, mange, perdu, semaines] ; le
    # compte pris a la derniere semaine du manque, et au plus bas.
    tally = [0.0, 0.0, 0.0, 0]
    taken: list = [None, None]

    if pending:
        # La semaine en cours, pas encore collectee (la marche de la semaine
        # est faite) : la saison de la carte, la ou la bande est.
        stock = eat(0, stock + gather(0, world.hex_season(band.position), pop) - pop)
        if stock < 0:
            starve(0, -stock, world.hex_season(band.position))
            short, stock, hungry = -stock, 0.0, True
        else:
            lost = max(0.0, stock - cap_weeks * pop)
            spill += lost
            if lost > 0:
                spills.append((0, lost))
            stock = min(cap_weeks * pop, stock)
        rot(0)
        if tick % 4 == 0:
            pop += pop * ((0.0 if hungry else born + coming) - dying)
            hungry = False
    out = 1 if short > 0 else None
    own = stock
    # CE QU'ELLE A SOUS LA MAIN : sa reserve, et celle du lieu ou elle sera la
    # semaine prochaine (le plus bas, le creux se comptent ainsi).
    stock_at = stock + sum(pools[spot[0]][0] if spot[0] in pools else mine(spot) for spot in place(1)[5])
    low, low_at = stock_at, 0
    start = stock_at
    # CE QUI LUI RESTE DE SA PART DU LIEU dans AHEAD_WEEKS semaines
    # ("larder_ahead" ; la barre du haut compte les campements avec les
    # reserves des bandes, et leur pointe : objectifs.food_account).
    held = stock_at - stock
    larder_ahead = None
    # LE CREUX D'ABORD (2026-12-08, troisieme tour, le testeur : 27 vivres, "il
    # manque 6 / sem." et "epuises dans 52 sem." sur la meme fiche ; le pays
    # trop cueilli se refaisait, la reserve remontait a 173) : le plus bas
    # avant que la reserve ne revienne a son niveau d'aujourd'hui ("dip",
    # "dip_at"), et quand elle y revient ("back_at" ; None : jamais avant le
    # vide ou la fin de la prevision).
    dip, dip_at, back_at = stock_at, 0, None
    winter_in = winter_end = lean_end = None
    winter_gain = None
    # LA SAISON MAIGRE EN COURS (2026-12-12, tour 8 bis, l'agent du temps,
    # sa_partie, la bande d'Ilta : « −3 au printemps » pendant 45 semaines,
    # juste ; puis, la derniere semaine de l'hiver, « vide dans 1 sem., −386
    # vivres, 35 morts », et 31, 28 les deux semaines d'apres ; 3 sont
    # morts). La semaine qui vient deja au printemps, aucun hiver n'etait vu :
    # la prevision ne s'arretait plus quand la collecte nourrissait de
    # nouveau, elle courait un an et ajoutait les morts de l'hiver SUIVANT,
    # dits « cette semaine ». En hiver ou au printemps, un manque en cours
    # finit quand la collecte nourrit de nouveau, comme apres un hiver vu ;
    # l'hiver suivant se dit quand ce manque est passe.
    lean_now = world.hex_season(band.position) in (Season.HIVER, Season.PRINTEMPS)
    # LA COLLECTE DE LA SEMAINE QUI VIENT ("next" ; 2026-12-10, tour 7, le
    # testeur : 0 vivres, "il manque 1 / sem." et "a la limite" : la collecte
    # d'aujourd'hui manquait d'un vivre, celle de la semaine qui vient, qui
    # decide de la faim, suffisait). La fiche la dit quand la reserve est a sec.
    gain1 = None
    ahead = None
    # LES SEMAINES DU MANQUE (2026-12-11, tour 8, le testeur B : « −335 vivres,
    # 17 morts » et pour cause « 41/sem. pour 42 », un vivre de moins par
    # semaine ; le manque venait de l'automne qui baisse, de l'hiver, des lieux
    # trop cueillis et des naissances) : combien, dont l'hiver, et ce que la
    # collecte y donne en moyenne pour combien de bouches.
    lack = [0, 0, 0.0, 0.0]
    for k in range(1, LEAN_HORIZON + 1):
        if k % FORECAST_SLICE == 1 or (walkers or (route and k <= len(route) + 1)):
            # Apres la mise en place, puis toutes les FORECAST_SLICE
            # semaines ; CHAQUE SEMAINE tant qu'elle marche, ou que d'autres
            # marchent (2026-12-10, l'essai du joueur : un lieu neuf chaque
            # semaine, ses lieux et ceux qui y cueillent, 10 a 18 ms pour
            # quatre semaines sur une machine chargee).
            yield
        season = place(k)[3][k - 1]
        if season is Season.HIVER:
            if winter_in is None:
                winter_in = k - 1
        elif winter_in is not None and winter_end is None:
            winter_end = k - 1
        gain = gather(k, season, pop)
        if k == 1:
            gain1 = gain
        if season is Season.HIVER and winter_gain is None:
            winter_gain = gain
        if (winter_end is not None or (winter_in is None and lean_now and short > 0)) and gain >= pop and k > len(route):
            # L'hiver est passe (ou la saison maigre en cours : lean_now) et la
            # collecte nourrit de nouveau : la reserve ne fait plus que
            # remonter.
            lean_end = k - 1
            if ahead is None:
                # Ce qu'elle gagne cette semaine, jusqu'a AHEAD_WEEKS.
                ahead = min(cap_weeks * pop, stock + (gain - pop) * (AHEAD_WEEKS - k + 1))
                larder_ahead = held
            break
        if gain < pop - 0.5:
            lack[0] += 1
            lack[1] += season is Season.HIVER
            lack[2] += gain
            lack[3] += pop
        tally[0] += gain
        tally[1] += pop
        tally[3] = k
        stock = eat(k, stock + gain - pop)
        if stock < 0:
            if out is None:
                out = k
            starve(k, -stock, season)
            short -= stock
            stock = 0.0
            hungry = True
            taken[0] = (k, tally[0], tally[1], tally[2], used[0], 0.0, pop)
        else:
            if out is None:
                lost = max(0.0, stock - cap_weeks * pop)
                spill += lost
                if lost > 0:
                    spills.append((k, lost))
            tally[2] += max(0.0, stock - cap_weeks * pop)
            stock = min(cap_weeks * pop, stock)
        if k == AHEAD_WEEKS:
            ahead = stock
        stock_at = stock + rot(k)
        held = stock_at - stock
        if k == AHEAD_WEEKS:
            larder_ahead = held
        if stock_at < low:
            low, low_at = stock_at, k
            taken[1] = (k, tally[0], tally[1], tally[2], used[0], stock, pop)
        if back_at is None:
            if stock_at < dip:
                dip, dip_at = stock_at, k
            elif stock_at >= start:
                # Revenue a son niveau (ou jamais descendue : dip_at 0).
                back_at = k
        if (tick + k) % 4 == 0:
            # Le mois : les naissances (sauf apres une famine : sim) et les
            # morts en paix.
            pop += pop * ((0.0 if hungry else born + coming) - dying)
            hungry = False
    # La collecte d'aujourd'hui (forage_now : la meme, faite des lieux de la
    # semaine en cours, deja comptes ; 2026-12-10, tour 6 quater : refaire
    # ses lieux et ceux qui y cueillent coutait le cinquieme de la prevision).
    now = _forage_now_at(state, band, place(0), herd, know)
    if winter_gain is None:
        # Pas d'hiver d'ici un an (pres de l'equateur) : sa collecte la ou
        # elle sera, pour le dire quand meme.
        hexes, _others, mult, _line, crowd, _larder, _year, _known = place(len(route) or 1)
        winter_gain = sum(
            produce(h, Season.HIVER)[0] * min(1.0, worn.get(h, world.exhaustion(h))) * mult[h] * pop0 / crowd[h] for h in hexes
        )
    goal = route[-1][0] if route else band.position
    there = place(len(route) or 1)[5]
    return {
        "out": out, "short": round(short), "low": round(low), "low_at": low_at,
        "winter_in": winter_in, "winter_end": winter_end, "winter_weeks": local_winter_weeks(world, goal),
        "lean_end": lean_end, "spring": lean_end,
        "winter": winter_gain, "now": now, "next": now if gain1 is None else gain1, "need": pop0, "cap": round(cap_weeks * pop0), "stock": round(own),
        # L'annee de la region ou elle sera (annees.kind : TERRIBLE, MAIGRE...).
        "year": annees.kind(state, goal),
        "walk": len(route), "dip": round(dip), "dip_at": dip_at, "back_at": back_at,
        # Il va vivre au village, et il y arrive avant la faim : la suite est
        # au grenier du village (food_verdict).
        "home": going_home(state, band) and (out is None or out > len(route)),
        # Des lieux trop cueillis la ou elle est (le creux : le pays se refait).
        "worn": any(world.exhaustion(h) < 1.0 for h in place(0)[0]),
        # La reserve du lieu ou elle sera (un campement, une cache : "larder",
        # ses vivres aujourd'hui ; "larder_kind" ; "larder_used" : ce que la
        # prevision y mange).
        "larder": round(sum(mine(spot) for spot in there)),
        # Tout le lieu, et les autres bandes de son peuple qui s'y tiennent
        # (sa part : larder_share).
        "larder_all": round(sum(spot[2] for spot in there)), "larder_mates": sum(len(spot[4]) for spot in there),
        # QUI MANGE AUSSI LA (2026-12-12, tour 8 quater, les testeurs : « sa
        # part de la cache comprise », qui d'autre a une part ? ; Deposer
        # changeait la prevision sans dire que le clan voisin mangeait aussi
        # au campement) : les bandes, que l'ecran nomme (situations.low_words).
        "larder_with": tuple(sorted({i for spot in there for i in spot[4]})),
        "larder_kind": there[0][1] if there else None, "larder_used": round(used[0]),
        "larder_site": there[0][0] if there else None, "larder_ahead": round(held if larder_ahead is None else larder_ahead),
        # LA RESERVE PLEINE AU MAXIMUM (2026-12-08, tour 5) : "spill", ce que
        # le plafond (cap : stock_max, des semaines par personne) a fait perdre
        # avant le premier manque ; "crowded" : l'hiver, ses bouches trop
        # cueillent ses lieux (ils donnent moitie moins).
        "spill": round(spill), "cap_weeks": round(cap_weeks), "crowded": crowded[0], "shared": crowded[1],
        "spill_weeks": tuple(spills),
        "dead": deaths[0], "dead_walk": deaths[1],
        "ahead": round(stock if ahead is None else ahead),
        "lack": {"weeks": lack[0], "winter": lack[1], "gain": lack[2] / lack[0], "need": lack[3] / lack[0]} if lack[0] else None,
        # LE COMPTE DU POURQUOI (tally) : jusqu'a la derniere semaine du manque
        # ("short"), sinon jusqu'au plus bas ("low") ; None : ni l'un ni
        # l'autre. "weeks" ; "gain", "need" : en tout (cueilli, mange) ;
        # "lost" : le plafond ; "larder" : la reserve du lieu mangee ; "left" :
        # sa reserve a elle, a la fin ; "mouths" : ses bouches a la fin (les
        # naissances).
        "count": _count(taken[0], "short") if taken[0] is not None else _count(taken[1], "low") if taken[1] is not None else None,
    }


def _count(got: tuple, end: str) -> dict:
    """LE COMPTE DU POURQUOI (_provisions_steps : tally) en dictionnaire."""
    k, gain, need, lost, larder, left, mouths = got
    return {
        "end": end, "weeks": k, "gain": gain, "need": need, "lost": lost, "larder": larder, "left": left, "mouths": mouths,
    }


def stock_ahead(prov: dict) -> float:
    """La reserve d'une bande dans un mois, pour sa pointe : celle de la
    prevision ("ahead"), 0 si elle est vide avant (elle descend, ou deja vide
    elle ne monte pas : jamais « ▲ » a cote de « la faim cette semaine »)."""
    out = prov.get("out")
    if out is not None and out <= AHEAD_WEEKS:
        return 0.0
    return float(prov["stock"] if prov.get("ahead") is None else prov["ahead"])


def stock_sense(prov: dict | None) -> int:
    """LA POINTE DE LA RESERVE D'UNE BANDE (+1 monte, -1 descend, 0 ni l'un
    ni l'autre), LA MEME PARTOUT (2026-12-11, tour 8, les deux testeurs : la
    meme semaine, « ▲ réserve 38/546 » en vert dans la bulle de l'alerte et
    « ▼ 38 » en rouge sur la fiche ; B, l'inverse. La bulle lisait la collecte
    de la semaine contre le besoin, la fiche le mois passe) : ce que la
    prevision fait de la reserve d'ici bands.AHEAD_WEEKS semaines ("ahead"),
    celle qui dit aussi « vide dans N sem. ». La jauge de la fiche, la
    pastille de la bulle et la barre du haut la lisent (objectifs l'importe
    d'ici) ; la pastille de faim des jetons et la bulle d'un lieu aussi
    (sim.band_hunger : « la réserve baisse », 2026-12-11, tour 8 bis)."""
    if prov is None or prov.get("ahead") is None:
        return 0
    eps = max(2.0, 0.03 * prov["need"])
    now, later = prov["stock"], stock_ahead(prov)
    if later > now + eps:
        return 1
    if later < now - eps:
        return -1
    return 0


# L'alerte (situations : le risque de disette ; objectifs : la colonne de
# gauche ; la fiche) : la reserve d'une bande qui reste ou elle est s'epuise
# dans WARN_WEEKS semaines au plus (six mois : le temps de remplir la reserve,
# de changer de pays ou de scinder la bande ; a la vitesse 3, six semaines par
# seconde, l'alerte reste quatre secondes au moins avant les premiers morts,
# et elle compte les semaines a gauche). Chaque vivre qui manque tue
# (sim.famine_loss : un mort au moins) : un manque, si petit soit-il, est dit,
# avec ses morts (food_verdict "vide").
WARN_WEEKS = 26
# A LA LIMITE (food_verdict "juste" ; 2026-12-08, mesure : bandes posees sur
# des terres variees a l'automne ou en hiver, evenements et naissances
# compris, la prevision faite entre deux semaines) : une marge prevue de
# moins d'une semaine de vivres a faim parfois (un lieu plus cueilli, un
# evenement), un petit manque prevu (moins d'un quart de semaine) souvent
# pas (un voisin qui part) ; au-dela, la prevision ne s'est presque jamais
# trompee. Sur 320 bandes posees (deux parties, l'an 1 et l'an 6), la marge
# prevue contre les famines vraies : sous -0.5 semaine, 192 sur 199 ; de
# -0.5 a -0.25, 12 sur 14 ; de -0.25 a 0, 2 sur 12 ; de 0 a 0.5, 4 sur 24 ;
# de 0.5 a 1, 0 sur 17 ; au-dela d'une semaine, 0 sur 45. Une marge de moins
# d'une semaine se dit comme un RISQUE (« à la limite »), jamais comme une
# reussite ("passe l'hiver tout juste", en 2026-12-04, puis 2 morts).
# UN MANQUE PREVU SE DIT AVEC SES MORTS, SI PETIT SOIT-IL (2026-12-12, tour 8
# quater ; les testeurs A et B : un tout petit manque etait « à la limite »
# dans l'alerte de gauche, la barre et le Journal, et « −2 au printemps » en
# rouge sur la fiche, qui arretait le temps ; deux mots pour une prevision).
# Il etait « à la limite » (SHORT_TIGHT, un quart de semaine) parce qu'il se
# trompait souvent (2 sur 12) ; une marge de 0 a 0.5 semaine se trompe
# autant (4 sur 24), dans l'autre sens. La prevision compte des morts : on
# les dit, partout les memes (objectifs.alarm_of).
TIGHT_WEEKS = 1.0
# Une reserve presque pleine : "remplissez la reserve" ne se conseille pas
# (situations.food_warning_text ; 2026-12-08, 440 vivres sur 450).
FULL_SHARE = 0.9


def margin_weeks(prov: dict) -> float:
    """La marge de la prevision, en semaines de vivres : la reserve au plus
    bas (elle passe), ou moins le manque (elle s'epuise)."""
    need = max(1.0, prov["need"])
    if prov["out"] is not None and prov["short"] >= 1:
        return -prov["short"] / need
    return prov["low"] / need


def food_verdict(prov: dict | None) -> str:
    """Ce que la prevision dit, en un mot (le meme pour la fiche, l'alerte, la
    barre, le risque) : "vide" (la reserve s'epuise : des morts, si petit
    que soit le manque), "juste" (A LA LIMITE : elle passe, mais avec une
    marge de moins de TIGHT_WEEKS semaine : un risque, aucun mort prevu),
    l'un et l'autre BIENTOT (near : d'ici WARN_WEEKS semaines, ou l'hiver
    qui l'amene commence d'ici la) ; "loin" (elle s'epuise, mais plus tard),
    "tient" (elle passe l'hiver ici, ou la limite est pour un hiver encore
    loin), "" (pas de prevision)."""
    if prov is None:
        return ""
    if prov.get("home"):
        return "tient"
    margin = margin_weeks(prov)
    if prov["out"] is not None and prov["short"] >= 1:
        return "vide" if near(prov, prov["out"]) else "loin"
    if margin < TIGHT_WEEKS and near(prov, prov.get("low_at") or 0):
        return "juste"
    return "tient"


def tight_later(prov: dict | None) -> bool:
    """A LA LIMITE, MAIS PAS BIENTOT (food_verdict "tient", near faux) : un
    hiver encore loin passera a moins d'une semaine de vivres. Pas une alerte
    (l'ete est la pour remplir la reserve), mais jamais "passe l'hiver" en
    vert a cote de "au plus bas 18 vivres" pour 46 bouches (2026-12-08, joue
    sur la sauvegarde du testeur, au printemps)."""
    return prov is not None and not prov.get("home") and food_verdict(prov) == "tient" and margin_weeks(prov) < TIGHT_WEEKS


def near(prov: dict, weeks: int) -> bool:
    """Ce que la prevision voit dans `weeks` semaines (le vide, le plus bas)
    est-il pour BIENTOT : d'ici WARN_WEEKS semaines, ou l'hiver qui l'amene
    commence d'ici la ? (2026-12-08, joue sur la sauvegarde du testeur : au
    printemps, "reserve a la limite : au plus bas 33 vivres dans 52
    semaines", pour l'hiver d'apres, avec tout l'ete pour remplir la reserve ;
    et l'inverse, un vide en 30 semaines dit "loin" a l'ete quand l'hiver qui
    l'amenait venait dans 22 : les deux clans en sont morts. Le vide et la
    limite suivent la meme regle : la plus grave n'avertit jamais plus tard.)"""
    soon = prov.get("winter_in")
    return weeks <= WARN_WEEKS or (soon is not None and soon <= WARN_WEEKS)


def emptied(prov: dict | None) -> bool:
    """La reserve est DEJA vide (0 vivres a l'ecran) et le manque tombe cette
    semaine : l'ecran dit "epuises", jamais "epuises dans 1 semaine" a cote
    d'un 0 (2026-12-08, joue sur la sauvegarde du testeur)."""
    return prov is not None and prov.get("out") is not None and prov["out"] <= 1 and prov.get("stock", 1) <= 0


def short_now(band: Band, prov: dict) -> bool:
    """La reserve s'epuise par la collecte d'AUJOURD'HUI (un desert, un lieu
    trop cueilli, trop de bouches), pas par l'hiver qui vient : au manque
    d'aujourd'hui, elle serait vide A LA DATE annoncee (a deux semaines
    pres). Plus tot que la date (un manque qui passe : le pays trop cueilli
    se refait, la bande marche vers mieux), ce n'est pas la collecte d'ici
    qui la vide (2026-12-08, troisieme tour : "La collecte d'ici ne le
    nourrit pas : epuises dans 52 semaines" avec 27 vivres et 6 de manque).
    Plus tard, c'est l'hiver (le texte ne dit pas "la collecte ne nourrit
    pas" a une bande qui perd 6 vivres sur 46 a l'automne)."""
    gap = prov["need"] - prov.get("now", prov["need"])
    if gap <= 0 or prov["out"] is None or prov.get("walk"):
        return False
    # Sa reserve et celle du lieu ou elle est (elle la mange ensuite).
    food = prov.get("stock", band.stock) + prov.get("larder", 0)
    return prov["out"] - 2 <= food / gap <= prov["out"] + 2


def foragers(state: GameState, band: Band, hexes=None, moved=None) -> dict:
    """{lieu de collecte de la bande : les gens qui y cueillent, elle
    comprise}. sim.collect_food_steps partage chaque lieu entre les bandes
    qui y cueillent, au prorata des bouches : une bande serree contre une
    autre recolte moins que ce que donne le lieu (2026-12-02 : la prevision
    et "se remet de la faim" ne voyaient pas le voisin). moved : {bande :
    (lieu, point)} ou d'autres bandes seront (leur marche : _provisions)."""
    world = state.world
    hexes = forage_hexes(state, band) if hexes is None else hexes
    crowd = {h: float(band.population) for h in hexes}
    reach = 2 * FORAGE_RADIUS + 2
    row = band.position.r
    for other in state.bands.values():
        if other.id == band.id or other.population <= 0:
            continue
        if moved and other.id in moved:
            other = _at(other, moved[other.id])
        # Plus de `reach` rangees : plus loin que reach (la distance d'un
        # lieu a l'autre ne compte jamais moins que l'ecart des rangees ; le
        # tour du monde ne change que la colonne). Le meme tri, sans le
        # calcul de la distance (2026-12-10, tour 6 quater : soixante-dix
        # bandes, a chaque prevision).
        if abs(other.position.r - row) > reach:
            continue
        if hex_distance_wrapped(other.position, band.position, world.width, world.wrap_x) > reach:
            continue
        for h in set(forage_hexes(state, other)):
            if h in crowd:
                crowd[h] += other.population
    return crowd


def forage_now(state: GameState, band: Band) -> float:
    """La collecte d'une semaine, la ou elle est, aujourd'hui : sa part de
    chaque lieu (foragers), comme sim.collect_food_steps, le trait du chef et
    les pistes du pays compris (systems.FORAGE_MULT), et l'annee du lieu
    (annees.wild)."""
    if band.population <= 0:
        return 0.0
    herd = _herd_ok(state, band.tribe_id)
    know = bonus_of(state, band.tribe_id)
    world = state.world
    hexes = forage_hexes(state, band)
    crowd = foragers(state, band, hexes)
    return annees.wild(state, band.position) * sum(
        food_production(world, h, world.hex_season(h), herd=herd, bonus=know) * _forage_mult(state, band, h) * band.population / crowd[h]
        for h in hexes
    )


def _forage_now_at(state: GameState, band: Band, here: tuple, herd: bool, know) -> float:
    """forage_now, des lieux deja comptes par la prevision (_provisions_steps :
    place(0), ses lieux, ce que la collecte y gagne, toutes les bouches) : le
    meme calcul, dans le meme ordre, le meme nombre."""
    if band.population <= 0:
        return 0.0
    world = state.world
    hexes, _others, mult, _line, crowd, _larder, year, _known = here
    return year * sum(
        food_production(world, h, world.hex_season(h), herd=herd, bonus=know) * mult[h] * band.population / crowd[h]
        for h in hexes
    )


def food_warning(state: GameState, band: Band) -> dict | None:
    """La prevision de l'ecran (provisions), si la reserve de la bande va
    s'epuiser d'ici WARN_WEEKS semaines la ou elle est (food_verdict :
    "vide") ; sinon None."""
    prov = provisions(state, band)
    return prov if food_verdict(prov) == "vide" else None


def risk_forecast(state: GameState, band: Band, pending: bool) -> dict | None:
    """La prevision du risque de disette (situations), dans la semaine du
    monde : calculee (forecast, jamais la memoire de l'ecran ; a la fin de la
    semaine, situations.week_end la lui donne : bands.share_forecast),
    pending au milieu de la semaine (avant la collecte). None : un
    village, une troupe, une bande vide."""
    if band.population <= 0 or band.village or band.kind == "armee":
        return None
    return forecast(state, band, pending)


def risk_forecast_steps(state: GameState, band: Band, pending: bool):
    """risk_forecast en morceaux (forecast_steps : situations._risks_steps)."""
    if band.population <= 0 or band.village or band.kind == "armee":
        return None
    return (yield from forecast_steps(state, band, pending))


def set_goto(
    state: GameState,
    band_id: int,
    goal: Hex,
    max_nodes: int | None = None,
    max_cost: int | None = None,
    aim: tuple[int, int] | None = None,
    wide: bool = False,
) -> bool:
    """Un ordre de marche vers `goal` ; `aim` : le point vise dans ce lieu
    (points.py ; le clic du joueur), sinon son centre. Rend False si l'ordre
    n'est pas donne (pas de chemin, but infranchissable, bande qui ne peut
    pas partir) : l'ordre du joueur le dit (commands._goto). Sans plafond
    donne, ceux de path.search_limits (l'aire du disque explore : un ordre
    lointain se perdait sans un mot, revue du 2026-11-27) ; wide : ceux,
    plus larges, de l'ordre du joueur."""
    return systems.drive(set_goto_steps(state, band_id, goal, max_nodes, max_cost, aim, wide))


def set_goto_steps(
    state: GameState,
    band_id: int,
    goal: Hex,
    max_nodes: int | None = None,
    max_cost: int | None = None,
    aim: tuple[int, int] | None = None,
    wide: bool = False,
):
    """set_goto en morceaux (la recherche du chemin : path.astar_steps) ;
    sa valeur est celle de set_goto."""
    band = state.bands.get(band_id)
    if band is None or band.retreating or band.village or band.homebound:
        return False
    goal_c = state.world.canonicalize(goal)
    water_ok = _water_ok(state, band.tribe_id)
    costs = costs_of(state, band.tribe_id)
    if goal_c is None or enter_cost_for(state.world, goal_c, water_ok, costs) is None:
        return False
    # Le point ou elle se tient deja : "va ou tu es", l'ordre qui ARRETE une
    # marche (partie_carte.halt_band, 2026-12-08) ; aucun pas a faire, la
    # marche finit tout de suite (sans point vise : l'IA, inchangee).
    here = (
        aim is not None
        and goal_c == band.position
        and tuple(aim) == points.point_of(state.world, band)
    )
    if (
        band.order.kind is OrderKind.GOTO
        and band.order.target_hex == goal_c
        and band.path
    ):
        band.aim_u, band.aim_v = aim if aim is not None else (-1, -1)
        if here:
            band.path = []
        return True
    dist = points.lieux(state.world, band, goal_c)
    limit_cost, limit_nodes = search_limits(dist, wide)
    if max_nodes is None:
        max_nodes = limit_nodes
    if max_cost is None:
        max_cost = limit_cost
    path = yield from astar_steps(
        state.world,
        band.position,
        goal_c,
        max_cost=max_cost,
        max_nodes=max_nodes,
        water_ok=water_ok,
        costs=costs,
    )
    if path is None:
        return False
    if not path and aim is not None and not here:
        # Deja dans ce lieu : quelques pas vers le point vise.
        path = [goal_c]
    band.order = Order(kind=OrderKind.GOTO, target_hex=goal_c)
    band.path = path
    band.aim_u, band.aim_v = aim if aim is not None else (-1, -1)
    return True


def pursuit_path(state: GameState, band: Band, target: Band) -> list | None:
    """Le chemin d'une poursuite (set_march_to_band, sim.apply_movement) :
    jusqu'au lieu de la proie, aux plafonds de path.search_limits. Deja dans
    son lieu : [ce lieu] (la marche va a son point ; revue du 2026-11-27 :
    un chemin vide arretait la poursuite pour toujours a plus de MEET).
    None : pas de chemin."""
    return systems.drive(pursuit_path_steps(state, band, target))


def pursuit_path_steps(state: GameState, band: Band, target: Band):
    """pursuit_path en morceaux (loin : 110 ms d'une traite) ; sa valeur est la
    sienne."""
    world = state.world
    max_cost, max_nodes = search_limits(points.lieux(world, band, target))
    path = yield from astar_steps(
        world,
        band.position,
        target.position,
        max_cost=max_cost,
        max_nodes=max_nodes,
        water_ok=_water_ok(state, band.tribe_id),
        costs=costs_of(state, band.tribe_id),
    )
    if path is None:
        return None
    return path or [world.canonicalize(target.position) or target.position]


def set_march_to_band(state: GameState, band_id: int, target_band_id: int) -> bool:
    """Un ordre de poursuite (ou de rejoindre une bande amie) ; False s'il
    n'est pas donne (pas de chemin)."""
    if (
        band_id not in state.bands
        or target_band_id not in state.bands
        or band_id == target_band_id
    ):
        return False
    band = state.bands[band_id]
    if band.retreating or band.village or band.homebound:
        return False
    target = state.bands[target_band_id]
    path = pursuit_path(state, band, target)
    if path is None:
        return False
    band.order = Order(kind=OrderKind.MARCH_TO_BAND, target_band_id=target_band_id)
    band.path = path
    # On vise la bande elle-meme (sim.apply_movement le refait chaque semaine).
    band.aim_u, band.aim_v = points.point_of(state.world, target)
    if target.tribe_id != band.tribe_id:
        # Choisir d'attaquer met fin au repit d'apres-combat.
        band.shield_until = 0
    return True


def tribe_band_count(state: GameState, tribe_id: int) -> int:
    # Les troupes ne comptent pas : ce sont des guerriers, pas des clans.
    return sum(
        1
        for b in state.bands.values()
        if b.tribe_id == tribe_id and b.population > 0 and b.kind != "armee"
    )


def can_split(state: GameState, band_id: int) -> bool:
    band = state.bands.get(band_id)
    if band is None or band.population < SPLIT_MIN_POP or band.retreating or band.kind == "armee":
        return False
    if welded_left(state, band):
        return False
    return tribe_band_count(state, band.tribe_id) < max_bands_of(state, band.tribe_id)


def civ_band_cap(state: GameState, civ: int) -> int:
    """Le plafond COMMUN d'une civilisation (bandes et villages de tous ses
    peuples, le joueur compris) : celui de son peuple d'origine, selon ses
    savoirs (8, 12 avec la Chefferie ; un petit peuple 4 de moins). Le
    peuple d'origine disparu : le mieux loti de ses peuples."""
    def cap_of(t) -> int:
        cut = MINOR_BAND_CUT if t.minor and not t.origin else 0
        return bonus_of(state, t.id).max_bands - cut

    alive = {b.tribe_id for b in state.bands.values() if b.population > 0}
    root = state.tribes.get(civ)
    if root is not None and root.id in alive:
        return max(1, cap_of(root))
    members = [t for t in state.tribes.values() if t.id in alive and civ_of(state, t) == civ]
    return max(1, max((cap_of(t) for t in members), default=1))


def civ_band_count(state: GameState, civ: int) -> int:
    """Bandes (clans et villages, pas les troupes) de tous les peuples d'une
    civilisation."""
    civs: dict = {}
    n = 0
    for b in state.bands.values():
        if b.population <= 0 or b.kind == "armee":
            continue
        c = civs.get(b.tribe_id)
        if c is None:
            tribe = state.tribes.get(b.tribe_id)
            c = civs[b.tribe_id] = civ_of(state, tribe) if tribe is not None else 0
        if c == civ:
            n += 1
    return n


def max_bands_of(state: GameState, tribe_id: int) -> int:
    """Bandes que ce peuple peut avoir : les siennes, plus les places libres
    de sa civilisation (plafond commun : les peuples independants d'une
    culture le partagent avec le peuple d'origine, joueur compris)."""
    tribe = state.tribes.get(tribe_id)
    own = tribe_band_count(state, tribe_id)
    if tribe is None:
        return max(1, own)
    if settler_people(state, tribe):
        # Ne d'une civilisation qui a des villages, sans village a lui : il
        # n'a qu'a fonder le sien, il ne se divise plus en tribus.
        return max(1, own)
    civ = civ_of(state, tribe)
    free = civ_band_cap(state, civ) - civ_band_count(state, civ)
    return max(1, own + max(0, free))


def settler_people(state: GameState, tribe) -> bool:
    """Un peuple ne d'un autre (clan emancipe, secession), dont la
    civilisation a des villages, et qui n'a pas encore le sien."""
    if not tribe.origin or tribe.is_player:
        return False
    if civ_villages(state, civ_of(state, tribe)) <= 0:
        return False
    return not any(s.kind == "village" and s.tribe_id == tribe.id for s in state.sites.values())


def split_band(state: GameState, band_id: int) -> int | None:
    if not can_split(state, band_id):
        return None
    band = state.bands[band_id]
    moved = band.population // 2
    stock = band.stock * moved / band.population
    nid = new_band_id(state)
    state.bands[nid] = Band(
        nid,
        band.tribe_id,
        band.position,
        0,
        stock,
        famine_in_period=band.famine_in_period,
    )
    # LES DEUX MOITIES AU MEME POINT (2026-12-08, troisieme tour, le testeur :
    # scindee sur place, une moitie passait l'hiver, l'autre non, et la bande
    # entiere non plus) : la nouvelle naissait au centre de la case, l'autre
    # restait a son point ; leurs cercles de cueillette n'etaient pas les
    # memes (23 lieux et 19). Au meme point, elles cueillent les memes lieux
    # et chacune a sa part, comme le dit Scinder ; pour en gagner, il faut en
    # mener une ailleurs.
    state.bands[nid].fu, state.bands[nid].fv = band.fu, band.fv
    # Une moitie de chaque age, et la moitie des blesses.
    population.split(band, state.bands[nid], moved)
    band.stock -= stock
    # Ce que les systemes en font (les chefs du clan : systems.BAND_SPLIT).
    for path in systems.BAND_SPLIT:
        systems.fn(path)(state, band, state.bands[nid])
    _ai_caches_changed(state)
    if is_human(state, band.tribe_id):
        # Un clan nait : la vie du peuple (log.KIND_RULE), pas la survie
        # (2026-12-08, le testeur : rangee sous « Survie »).
        note(
            state,
            LogKind.POLITIQUE,
            f"{francais.maj(unit_word(state, band)[0])} se scinde : {band.population} et {moved}.",
            to=band.tribe_id,
        )
    return nid


def _ai_caches_changed(state: GameState) -> None:
    if state.force_memo is not None:
        state.force_memo.clear()
    if state.band_grid is not None:
        state.band_grid = build_band_grid(state)


# Un groupe reuni n'est pas soude tout de suite (moral, pas de scission).
WELD_WEEKS = 4
WELD_MIN = 10


def welded_left(state: GameState, band: Band) -> int:
    return max(0, band.welded_until - state.tick_count)


def _absorb(state: GameState, keep: Band, gone: Band) -> None:
    if keep.kind == "armee" and gone.kind == "armee":
        # Deux troupes : une seule pile de compagnies (units.py).
        units.attach(keep, units.normalize(gone))
        keep.raised = min(keep.raised, gone.raised)
    elif keep.kind != "armee" and gone.kind != "armee" and gone.population >= WELD_MIN:
        # Reunies pour un meme raid : elles savent pourquoi, pas de temps mort.
        if not (keep.intent_prey and keep.intent_prey == gone.intent_prey):
            keep.welded_until = max(keep.welded_until, state.tick_count + WELD_WEEKS)
    population.mix(keep, gone)
    keep.stock = min(stock_max(keep, state), keep.stock + gone.stock)
    keep.famine_in_period = keep.famine_in_period or gone.famine_in_period
    keep.famine_tick = max(keep.famine_tick, gone.famine_tick)
    # Ce que les systemes en font (les anciens : systems.BAND_MERGE).
    for path in systems.BAND_MERGE:
        systems.fn(path)(state, keep, gone)
    del state.bands[gone.id]
    # L'ecran suit le clan choisi la ou il vit maintenant (partie_carte.
    # refresh_selection) ; pas dans l'etat sauve.
    state.__dict__.setdefault("_joined", {})[gone.id] = keep.id
    _ai_caches_changed(state)
    for b in state.bands.values():
        if b.order.kind is OrderKind.MARCH_TO_BAND and b.order.target_band_id == gone.id:
            if b.id == keep.id:
                b.order = stay_order()
                b.path = []
            else:
                b.order = Order(kind=OrderKind.MARCH_TO_BAND, target_band_id=keep.id)


# Regrouper sans compter les cases : les bandes proches se reunissent tout de
# suite, celles un peu plus loin viennent a pied (resolve_joins).
MERGE_NEAR = 2
MERGE_CALL = 5
# ALLER VIVRE AU VILLAGE (2026-12-21) : un clan a tant de lieues d'un de ses
# villages, sans autre clan autour, y marche et y entre (Reunir). Avant, le
# village n'accueillait qu'a une lieue, et la raison dite etait fausse (« Les
# bandes proches sont en marche »).
HOME_CALL = 8


def home_of(state: GameState, band: Band, radius: int | None = None) -> Band | None:
    """Les habitants du village le plus proche ou cette bande peut aller vivre
    (a `radius` lieues ; None : partout) ; None : aucun."""
    if band.village or band.kind == "armee" or band.retreating:
        return None
    homes = [
        (points.lieux(state.world, b, band), b.id)
        for b in state.bands.values()
        if b.village and b.tribe_id == band.tribe_id and b.population > 0
    ]
    if not homes:
        return None
    away, bid = min(homes)
    return state.bands[bid] if radius is None or away <= radius else None


def home_weeks(state: GameState, band: Band, home: Band) -> int | None:
    """Les semaines de marche jusqu'a ce village (None : pas de chemin)."""
    path = pursuit_path(state, band, home)
    if path is None:
        return None
    walker = copy.copy(band)
    walker.path = path
    walker.aim_u, walker.aim_v = points.point_of(state.world, home)
    return max(1, len(route_of(state, walker)))


def going_home(state: GameState, band: Band) -> bool:
    """Elle marche vers un de ses villages pour y vivre."""
    if band.order.kind is not OrderKind.MARCH_TO_BAND or band.village or band.kind == "armee":
        return False
    home = state.bands.get(band.order.target_band_id)
    return home is not None and bool(home.village) and home.tribe_id == band.tribe_id


def merge_mates(state: GameState, band: Band, radius: int = MERGE_CALL) -> list:
    """Bandes de son peuple, du meme genre (clan / troupe), qui obeissent et
    sont a `radius` cases ou moins."""
    world = state.world
    return sorted(
        (
            b
            for b in state.bands.values()
            if b.id != band.id
            and b.tribe_id == band.tribe_id
            and b.population > 0
            and not b.retreating
            and not b.homebound
            and (b.kind == "armee") == (band.kind == "armee")
            and all(systems.fn(path)(state, b) for path in systems.MERGE_ALLOWED)
            and points.lieux(world, b, band) <= radius
        ),
        key=lambda b: (points.lieux(world, b, band), b.id),
    )


def rich_mate(state: GameState, band: Band) -> Band | None:
    """UNE BANDE DE SON PEUPLE, TOUT PRES, QUI A DE QUOI LA NOURRIR (2026-12-08,
    troisieme tour, le testeur : un clan mourait de faim a cote de la bande du
    chef et de ses 800 vivres, et l'alerte disait seulement "menez-le vers
    une terre plus riche") : celle que Reunir prendrait tout de suite
    (merge_mates, MERGE_NEAR), la plus riche, si elle a au moins deux
    semaines de vivres pour les bouches de `band` et que les vivres par
    bouche, une fois reunies, sont plus nombreux. None : aucune. Ce que
    l'ecran conseille ; la simulation ne le lit pas."""
    if band.village or band.retreating or band.homebound or band.population <= 0:
        return None
    best = None
    for mate in merge_mates(state, band, MERGE_NEAR):
        if mate.village or mate.stock < 2 * band.population:
            continue
        if on_its_way(mate, {band.id}):
            # En marche sur son ordre : Reunir ne la prendrait pas (merge_plan).
            continue
        together = (band.stock + mate.stock) / (band.population + mate.population)
        if together <= band.stock / band.population:
            continue
        if best is None or mate.stock > best.stock:
            best = mate
    return best


def merge_bands(state: GameState, band_id: int) -> int:
    """Reunir [F] : les bandes proches rejoignent celle-ci (son chef mene) ;
    un village accueille les bandes de sa case ou d'a cote. Rend le nombre
    de bandes reunies ou en route."""
    band = state.bands.get(band_id)
    if band is None or band.retreating or band.homebound:
        return 0
    keep, near, far, _away = merge_plan(state, band)
    parts = merge_parts(state, [keep, *near])
    for mate in near:
        _absorb(state, keep, mate)
    for mate in far:
        set_march_to_band(state, mate.id, keep.id)
    walking = [m for m in far if m.order.kind is OrderKind.MARCH_TO_BAND]
    if walking == [band]:
        # Elle va vivre au village (home_of) : c'est elle qui marche.
        if is_human(state, keep.tribe_id):
            who = f"Le clan {francais.de(band.leader.name)}" if band.leader is not None else "Le clan"
            weeks = len(route_of(state, band))
            note(state, LogKind.POLITIQUE, f"{who} prend la route du village pour y vivre ({francais.nombre(max(1, weeks), 'semaine')} de marche).", band.position, to=keep.tribe_id)
        return 1
    if is_human(state, keep.tribe_id):
        # Des clans qui se reunissent : la vie du peuple ; des troupes : la
        # guerre (log.KIND_RULE).
        kind = LogKind.COMBAT if keep.kind == "armee" else LogKind.POLITIQUE
        if near:
            note(state, kind, merge_text(state, keep, parts), to=keep.tribe_id)
        if walking:
            n = len(walking)
            note(state, kind, f"{n} bande{'s' if n > 1 else ''} proche{'s' if n > 1 else ''} vien{'nent' if n > 1 else 't'} vous rejoindre.", keep.position, to=keep.tribe_id)
    return len(near) + len(walking)


def on_its_way(band: Band, group: set) -> bool:
    """UNE BANDE EN ROUTE SUR SON PROPRE ORDRE (2026-12-08, tour 5, le
    testeur : Reunir avalait un clan qui venait de recevoir un ordre de
    marche de 5 semaines, et l'ordre etait perdu sans un mot) : elle marche,
    et pas pour rejoindre l'une des bandes de `group` (ses ids)."""
    if not band.path:
        return False
    return not (band.order.kind is OrderKind.MARCH_TO_BAND and band.order.target_band_id in group)


def merge_plan(state: GameState, band: Band) -> tuple:
    """CE QUE REUNIR FERA (merge_bands, et son aide au survol, orders.
    merge_hint : les memes bandes) : (celle qui reste, celles qui la
    rejoignent tout de suite, celles qui viendront a pied, celles qui
    restent a part parce qu'elles marchent sur leur propre ordre :
    on_its_way ; elles le gardent). Un clan pres de son village, sans autre
    clan a prendre, VA Y VIVRE : celle qui reste est le village, et c'est lui
    qui vient a pied (home_of)."""
    mates = merge_mates(state, band)
    group = {band.id} | {m.id for m in mates}
    away = [m for m in mates if on_its_way(m, group)]
    mates = [m for m in mates if m not in away]
    keep = band
    # Sur son village (ou juste a cote), c'est le village qui accueille.
    home = next((b for b in mates if b.village and points.lieux(state.world, b, band) <= 1), None)
    if home is not None and not band.village:
        keep = home
        mates = [b for b in mates if b is not home] + [band]
    elif not band.village:
        # Loin de la case, un village ne vient pas : on ne le compte pas ;
        # sans autre clan, c'est la bande qui va au village.
        mates = [b for b in mates if not b.village]
        home = None if mates else home_of(state, band, HOME_CALL)
        if home is not None:
            return home, [], [band], away
    near = [m for m in mates if m.village == 0 and points.lieux(state.world, m, keep) <= MERGE_NEAR]
    if keep is not band and band not in near:
        near.append(band)
    far = [m for m in mates if m not in near and not m.village]
    return keep, near, far, away


def merge_parts(state: GameState, group: list) -> list:
    """AVANT de les reunir (merge_text) : (etait la bande du chef du peuple,
    son chef) de chacune."""
    tribe = state.tribes.get(group[0].tribe_id) if group else None
    chief = tribe.chief_band if tribe is not None else None
    return [(b.id == chief, b.leader) for b in group]


def merge_text(state: GameState, band: Band, parts: list) -> str:
    """LA NOUVELLE D'UNE REUNION, apres coup (band : celle qui reste ; parts :
    merge_parts, pris avant). QUI REJOINT QUI (2026-12-08, troisieme tour, le
    testeur : "Bandes reunies sous Ilta : 47 personnes ; Ilta rejoint les
    anciens du clan", quand c'etait Diar qui devenait un ancien : la bande du
    chef, reunie a un clan, en garde le chef, chiefs.on_merge) : "Le clan de
    Diar rejoint la bande d'Ilta : 47 personnes ; Diar devient l'un de ses
    anciens." """
    lead = band.leader
    if band.kind == "armee":
        return f"Troupes réunies sous {lead.name if lead is not None else 'la troupe'} : {band.population} guerriers."
    tribe = state.tribes.get(band.tribe_id)
    words = merge_words(band, parts, lead, tribe is not None and tribe.chief_band == band.id)
    if words is None:
        return f"Bandes réunies : {band.population} personnes."
    group, verb, head, elders, become = words
    return f"{group[:1].upper()}{group[1:]} {verb} {head} : {band.population} personnes ; {elders} {become}."


def merge_words(keep: Band, parts: list, lead, chief_kept: bool) -> tuple | None:
    """Les mots d'une reunion, LES MEMES avant (le survol de Reunir, orders.
    merge_hint) et apres (la nouvelle, merge_text) : (qui rejoint, le verbe,
    qui reste, les chefs qui deviennent des anciens, leur sort) ; None si
    aucun chef ne change. keep : celle qui reste ; lead : son chef apres la
    reunion ; chief_kept : elle sera la bande du chef du peuple."""
    joined = [(chief, who) for chief, who in parts if who is not None and (lead is None or who.pid != lead.pid)]
    if lead is None or not joined:
        return None
    if keep.village:
        head = "le village"
    elif chief_kept:
        head = "la bande " + francais.de(lead.name)
    else:
        head = "le clan " + francais.de(lead.name)
    who = [("la bande " if chief else "le clan ") + francais.de(p.name) for chief, p in joined]
    names = [p.name for _chief, p in joined]
    many = len(joined) > 1
    group = ", ".join(who[:-1]) + " et " + who[-1] if many else who[0]
    elders = ", ".join(names[:-1]) + " et " + names[-1] if many else names[0]
    verb = "rejoignent" if many else "rejoint"
    become = "deviennent de ses anciens" if many else "devient l'un de ses anciens"
    return group, verb, head, elders, become


# Un clan se bat avec ses adultes valides, pas avec ses familles ; une
# troupe (villages.py) se bat tout entiere.
CLAN_SHARE = 0.4


def is_army(band: Band) -> bool:
    return band.kind == "armee"


def fighters(band: Band) -> float:
    """Ceux qui se battent : les hommes valides d'un clan (population.py),
    toute une troupe sauf ses blesses."""
    return population.men_force(band)
