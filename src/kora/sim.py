"""LA SEMAINE DU MONDE : une partie neuve (new_game), un pas (tick), la
semaine (_week), et ce que le joueur lit d'une case ou d'une bande.

tick : un pas = une SEMAINE, ou un JOUR quand une bataille touche un
joueur (battle.slow ; sept jours font la semaine) ; state.step compte les
pas (le multijoueur s'y cale), state.tick_count les semaines. Si un pas
leve une exception, la partie revient a l'etat d'avant (snapshot /
_restore), se met en pause et garde l'erreur (state.last_error) : ne pas
avaler l'exception ailleurs.

L'ORDRE D'UNE SEMAINE (_week ; le changer change le jeu : empreinte) :
l'horloge, la saison qui avance par rangees, les semailles et la recolte
(villages.turn_seasons : avant les repas), les marches, les ralliements,
systems.WEEKLY (ost, sieges, grain, vivres des troupes), le vecu des
savoirs, les combats (battle), l'epuisement, la collecte et la faim, les
morts, les lieux (sites.update : villages, chantiers, troupes) ; puis
chaque mois (tick_count % 4) la population et systems.MONTHLY ;
l'influence, les evenements, le prestige, l'apprentissage, la vue et sa
memoire, et enfin l'IA (ai.decide_ai : ses ordres pour la semaine
suivante). Les ordres du joueur s'appliquent entre deux semaines : tout de
suite en pause, sinon a la fin de celle qui se calcule (TickRunner.after).

LA SEMAINE EN MORCEAUX (tick_steps, _week_steps ; 2026-12-02) : chaque
phase lourde a sa version generateur (f_steps : le meme code, un `yield`
entre deux bandes, deux peuples, deux paquets de cases, deux tranches d'une
recherche de chemin) ; f(state) la mene d'une traite (systems.drive).
TickRunner fait quelques morceaux par image (le plus gros : ~15 ms a l'an
48, une semaine de mois en fait ~1 000) ; rien ne change la partie entre
deux morceaux, le resultat est celui de tick, au nombre pres.

L'economie des bandes : FAMINE_RATE ; collect_food, update_exhaustion,
update_population (les naissances ; les morts en paix : population.monthly),
update_prestige. La lecture :
hex_inspect / inspect_lines (une case selon le brouillard), band_summary /
band_lines (la fiche d'une bande), band_slot_order, walk_line, river_line. N'importe pas
pygame.
"""

from __future__ import annotations

import copy
import functools
import json
import math
import random
import sys
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path

from src.kora import (
    ai_war,
    annees,
    battle,
    chiefdom,
    chiefs,
    decisions,
    diplo,
    draws,
    events,
    familles,
    francais,
    grain,
    guerre,
    influence,
    learning,
    memory,
    money,
    ost,
    places,
    points,
    planets,
    population,
    ravage,
    records,
    siege,
    sites,
    situations,
    systems,
    tech,
    turning,
    units,
    villages,
)
from src.kora.clock import Clock
from src.kora.log import GameLog, LogKind, famine_text, season_fr, terrain_fr
from src.kora.path import MOVE_POINTS_PER_WEEK, travel_weeks
from src.kora.types import Band, FightMark, Hex, Order, OrderKind, Season, Terrain, Tribe, stay_order
from src.kora.world import (
    World,
    cost_pct,
    enter_cost_for,
    step_cost,
    food_production,
    load_world,
    make_filled_world,
    offset_to_axial,
    pick_spawn_continents,
    pick_spawn_hexes,
    save_world,
    DIRECTION_FR,
    FORD_BIG_PCT,
    FORD_PCT,
    RIVER_PCT,
    RIVER_SIZE_FR,
)
from src.kora import troupes
from src.kora import guerre

RIVER_NAME_FR = ("", "Ruisseau", "Rivière", "Fleuve")
from src.kora.resources import hidden_for

# L'etat de la partie et ses joueurs vivent dans gamestate.py ; note_seen
# dans vision.py. sim les rend aussi (anciens appels, tests).
from src.kora.gamestate import (  # noqa: F401
    AI_COAST_ID,
    AI_FOREST_ID,
    AI_STEPPE_ID,
    PLAYER_TRIBE_ID,
    GameState,
    Pov,
    between,
    human_dead,
    humans,
    is_human,
    log_of,
    note,
    note_all,
    pov_of,
    seen_of,
)
from src.kora.vision import enemy_band_visible, is_explored, is_visible, recompute_vision, vision_of
from src.kora.peoples import (
    CULTURES,
    LEGACY_COLOR,
    MINOR_BAND_CUT,
    MINOR_POP,
    MINOR_START,
    MINOR_START_PLANET,
    SISTER_POP,
    sister_spot,
    civ_of,
    civ_villages,
    culture_for_place,
    free_color,
    make_name,
    pick_minor_spots,
)
from src.kora.mapgen import generate_world
from src.kora.villages import food_mult, note_forage, store_weeks, winter_famine_mult
from src.kora.places import site_of
from src.kora.decisions import RATION
from src.kora.bands import (  # noqa: F401
    SPLIT_MIN_POP,
    _absorb,
    _herd_ok,
    _water_ok,
    bands_near,
    bonus_of,
    can_split,
    costs_of,
    fighters,
    forage_hexes,
    forage_now,
    gain_prestige,
    is_shielded,
    max_bands_of,
    merge_parts,
    merge_text,
    new_band_id,
    provisions,
    pursuit_path,
    set_goto,
    stock_max,
    stock_sense,
    tribe_band_count,
    unit_word,
)
from src.kora.battle import (  # noqa: F401
    band_force,
    prune_fight_marks,
    resolve_raids,
)
from src.kora.world import (  # noqa: F401
    local_winter_weeks,
)
from src.kora.ai import decide_ai, decide_ai_steps
# La famine (la meme regle que la prevision des vivres : bands.forecast "dead").
from src.kora.population import FAMINE_RATE, famine_loss  # noqa: F401

# Famine progressive : population.famine_loss, FAMINE_RATE (importes plus haut).
# Le prestige d'hiver ne regarde que les 4 dernieres semaines de l'hiver.
WINTER_TAIL_WEEK = 49


def zone_said(state: GameState, h: Hex, point: tuple[int, int] | None = None) -> list[str]:
    """A qui sont les gens d'ici, au point exact (le milieu du lieu sans lui) ;
    hors de vue : ce qu'on en a vu la derniere fois (memory.py)."""
    me = state.viewer
    if is_visible(state, h, me):
        return influence.zone_lines(state, points.center(h) if point is None else point)
    vis = vision_of(state, me)
    mem = vis.zones.get(state.world._index(h)) if vis is not None else None
    if not mem or mem[1] < influence.ZONE_MIN or mem[0] not in state.tribes:
        return []
    owner = "vous" if mem[0] == me else state.tribes[mem[0]].name
    return [f"Influence : {owner} (à votre dernière visite)"]


def hex_inspect(state: GameState, h: Hex) -> dict | None:
    """Ce que le joueur de cet ecran (state.viewer) sait d'une case."""
    me = state.viewer
    placed = state.world.canonicalize(h)
    if placed is None or not is_explored(state, placed, me):
        return None
    terrain = state.world.terrain(placed)
    season = state.world.hex_season(placed)
    visible = is_visible(state, placed, me)
    band_info = None
    # TOUTES les bandes de la case (2026-12-08, tour 5, en jouant : deux de vos
    # bandes sur la meme case, la souris sur le jeton du clan de Diar, 14, et
    # la fiche disait "Vous . 30", la bande d'Ilta) : une ligne chacune.
    bands_info = []
    # Hors de vue : ce que la terre donne sans avoir ete cueillie (on ne sait
    # pas qui y a cueilli depuis) ; l'inspect le dit "environ X (hors de vue)".
    food = food_production(
        state.world,
        placed,
        season,
        herd=_herd_ok(state, me),
        exhaustion=None if visible else 1.0,
        bonus=bonus_of(state, me),
    )
    # L'annee de ce lieu (annees) : sa nourriture la compte, comme la collecte.
    food *= annees.wild(state, placed)
    if visible:
        for band in state.bands.values():
            if band.population <= 0:
                continue
            if band.position != placed:
                continue
            if band.tribe_id != me and not enemy_band_visible(state, band, me):
                continue
            tribe = state.tribes.get(band.tribe_id)
            hunger = band_hunger(state, band) if band.tribe_id == me else ""
            band_info = {
                "id": band.id,
                "tribe_id": band.tribe_id,
                "name": tribe.name if tribe else "?",
                "population": band.population,
                "stock": band.stock,
                "ally": band.tribe_id == me,
                "hunger": hunger,
                "hunger_text": hunger_line(state, band, hunger),
                "village": bool(band.village),
                "hostile": guerre.hostile(state, me, band.tribe_id),
                # Un village assiege, des champs ravages (siege.py, ravage.py).
                "trouble": _trouble_lines(state, band),
                "who": _band_who(state, band),
            }
            bands_info.append(band_info)
        band_info = bands_info[0] if bands_info else None
    site = sites.site_on_hex(state, placed)
    site_info = None
    if site is not None and (visible or site.tribe_id == me):
        site_info = sites.site_lines(state, site)
    elif site is None:
        owner = villages.field_site(state, placed)
        if owner is not None and (visible or owner.tribe_id == me):
            site_info = [_field_words(state, owner, me)]
    if not visible:
        # Le brouillard : ce qu'on en a vu la derniere fois (memory.py).
        seen = memory.site_at(state, placed, me)
        if site_info is None and seen is not None:
            # Son point suit (memory.py, le monde sans grille : sept valeurs ;
            # 2026-12-20, le testeur 2 de la 0.37 : la souris sur un village
            # connu mais hors de vue ARRETAIT LE JEU, en 0.36.1 aussi).
            _sid, (_q, _r, kind, tid, *_rest) = seen
            word = {"village": "Village", "camp": "Campement", "cache": "Cache"}.get(kind, "Lieu")
            who = state.tribes[tid].name if tid in state.tribes else "?"
            # Le sien se dit "Votre ..." (2026-12-03, le testeur : "Zone des
            # Utopie", son propre peuple, comme un etranger).
            head = f"Votre {word.lower()}" if tid == me else f"{word} des {who}"
            site_info = [head, "Vu la dernière fois : il a pu changer depuis."]
    return {
        "hex": placed,
        "terrain": terrain,
        "terrain_fr": terrain_fr(terrain),
        "season": season,
        # "Printemps sec" (une mauvaise ou une bonne annee), et ce qu'elle
        # change ; "year" : "année maigre", "" si elle est ordinaire.
        "season_fr": annees.sign(state, placed, season) or season_fr(season),
        "year": annees.word(state, placed),
        "year_effect": annees.effect(state, placed),
        "visible": visible,
        "food": food,
        "band": band_info,
        "bands": bands_info,
        "winter_weeks": local_winter_weeks(state.world, placed),
        "zone": zone_said(state, placed),
        "site": site_info,
        "resources": state.world.resource_lines(placed, hidden_for(state.tribes.get(me))) if getattr(state.world, "resources", None) else [],
        "walk": walk_line(state, placed),
        "river": river_line(state.world, placed),
        # Une terre a cultiver (villages.GOOD_FIELD : la regle de la
        # fondation) ; l'objectif y mene (2026-12-04, le testeur : rien ne
        # disait ou elle etait).
        "farm": me in state.tribes and villages.fertility(state, me, placed) > villages.GOOD_FIELD,
        # Les familles du pays autour (familles.here) : (combien, sous les yeux).
        "families": familles.here(state, placed, visible),
    }


# La faim d'une unite (son signe sur la carte) : la disette quand la collecte
# ne suffit pas et que la reserve tombe sous ce nombre de semaines (la meme
# regle que l'alerte de la fiche).
HUNGER_STOCK_WEEKS = 4
HUNGER_TEXT = {
    "famine": "Elle meurt de faim : la collecte d'ici ne la nourrit pas, des gens meurent chaque semaine.",
    "disette": "Disette : la collecte ne suffit plus et la réserve baisse.",
    "village_famine": "Le village a faim : des gens meurent chaque semaine.",
    "village_disette": "Disette en vue : le grenier ne tiendra pas jusqu'à la récolte.",
}
# Des morts de faim cette semaine ou l'une des deux d'avant : la faim est
# "recente" (band_hunger, objectifs.alertes).
FAMINE_RECENT_WEEKS = 2


def _band_who(state: GameState, band: Band) -> str:
    """Qui est cette bande, en peu de mots (la fiche d'une case ou il y en a
    plusieurs) : "bande d'Ilta" (celle du chef), "clan de Diar", "troupe de
    Mael", ou ""."""
    lead = band.leader.name if band.leader is not None else ""
    if band.village or not lead:
        return ""
    what = "troupe " if band.kind == "armee" else ("bande " if chiefs.is_chief_band(state, band) else "clan ")
    return what + francais.de(lead)


def hunger_text(kind: str, village: bool) -> str:
    return HUNGER_TEXT[("village_" if village else "") + kind] if kind else ""


def hunger_line(state: GameState, band: Band, kind: str) -> str:
    """La phrase de la faim pour CETTE bande (la fiche, le survol) : un
    village qui meurt de faim n'apprend a acheter du grain que s'il a de
    l'argent et un vendeur, a rationner que si la decision se prend
    (2026-12-02 : "Achetez du grain" a un peuple sans argent)."""
    if not kind:
        return ""
    text = hunger_text(kind, bool(band.village))
    if kind != "famine":
        return text
    if not band.village:
        # Ce qui sert a CETTE bande, ici (situations.winter_tips ; 2026-12-08,
        # tour 5, le testeur : "Menez-la vers une terre plus riche", aucune a
        # portee) : le premier geste, en peu de mots ; la meme phrase sur la
        # fiche (objectifs.band_food) et au survol. Un clan : "il" (les mots
        # des ordres : bands.unit_word).
        clan = band.leader is not None and not unit_word(state, band)[1]
        she, it = ("Il", "le") if clan else ("Elle", "la")
        tips = situations.winter_tips(state, band, provisions(state, band)) if band.kind != "armee" else []
        if not tips:
            return f"{she} meurt de faim : la collecte d'ici ne {it} nourrit pas, des gens meurent chaque semaine."
        head = situations.tip_head(tips[0])
        return f"{she} meurt de faim : des gens meurent chaque semaine. {head[:1].upper()}{head[1:]}."
    tid = band.tribe_id
    tips = []
    if decisions.status(state, tid, "rationner")[0] == "possible":
        tips.append("rationnez (Décisions)")
    if decisions.grain_possible(state, tid):
        tips.append("achetez du grain (fiche du village)")
    if not tips:
        return text + " Tenez jusqu'à la récolte."
    advice = " ou ".join(tips)
    return f"{text} {advice[0].upper()}{advice[1:]}."


def famine_recent(state: GameState, band: Band) -> bool:
    """Des morts de faim cette semaine ou l'une des deux d'avant."""
    return band.famine_tick >= state.tick_count - FAMINE_RECENT_WEEKS


def band_hunger(state: GameState, band: Band) -> str:
    """"famine" (elle meurt de faim : des morts ces derniers jours, et la
    collecte d'ici ne la nourrit pas ; un village : des morts ces derniers
    jours), "disette" (la collecte ne suffit pas et la reserve baisse, dit
    la pointe de la reserve : bands.stock_sense ; un
    village : sa disette en vue, grain.shortfall), ou "" (elle mange).
    La collecte est celle de bands.forage_now, sa part de chaque lieu (un
    voisin qui cueille au meme endroit la reduit). Ce que l'ecran dit
    seulement : la simulation ne le lit pas (2026-12-02 : "Elle meurt de
    faim" quand la collecte suffisait de nouveau)."""
    if band.population <= 0:
        return ""
    if band.village:
        if famine_recent(state, band):
            return "famine"
        return "disette" if grain.in_dearth(state, band) or grain.shortfall(state, band) > 0 else ""
    recent = famine_recent(state, band)
    # Ses vivres, et ceux du lieu ou elle est (sites.larder : elle les mange
    # quand les siens sont finis ; 2026-12-08, tour 5) : SA PART d'un lieu
    # partage (bands.provisions "larder", larder_share ; 2026-12-12, tour 8
    # ter : chaque bande d'un campement comptait le campement entier).
    here = sites.larder(state, band)
    food = band.stock
    if here is not None:
        share = provisions(state, band) if band.kind != "armee" else None
        food += share["larder"] if share is not None and not share.get("walk") else sites.larder_store(state, here)
    if not recent and food / band.population >= HUNGER_STOCK_WEEKS:
        return ""
    found = forage_now(state, band)
    if band.kind != "armee":
        # LA COLLECTE QUI DECIDE DE LA FAIM (2026-12-12, tour 8 bis, l'agent des
        # nombres, sa_partie, la bande d'Ilta : l'hiver passe, « meurt de faim »
        # une semaine de trop, personne ne mourait ; elle lisait la collecte de
        # la semaine finie, 44,6 pour 46, et la jauge celle qui vient, 50/46) :
        # celle de la semaine qui vient, la meme que la jauge (bands.provisions
        # "next").
        ahead = provisions(state, band)
        if ahead is not None and ahead.get("next") is not None:
            found = ahead["next"]
    if found >= band.population:
        return ""
    # ELLE MANGE CETTE SEMAINE (2026-12-08, troisieme tour, le testeur : un
    # clan affame reuni a la bande du chef, 47 personnes et 198 vivres, et la
    # fiche, l'alerte, la bulle et le jeton disaient "meurt de faim" jusqu'a
    # la semaine suivante) : des morts recents, mais une reserve qui couvre
    # le manque de la semaine, ce n'est plus la famine.
    if recent and food + found < band.population:
        return "famine"
    if food / band.population >= HUNGER_STOCK_WEEKS:
        return ""
    # « LA RESERVE BAISSE » SE DIT AVEC LA POINTE DE LA RESERVE (bands.
    # stock_sense : la prevision d'un mois, la meme que la fiche, la bulle et
    # la barre ; 2026-12-11, tour 8 bis, le testeur B : juste apres Scinder
    # sur conseil, la moitie qui reste disait « ▲36, passe l'hiver » en vert
    # sur sa fiche, et la bulle de son lieu « Disette : la collecte ne suffit
    # plus et la réserve baisse », la pastille de faim sur son jeton ; sa
    # collecte manquait de 2 cette semaine, l'autre moitie partait et lui
    # laissait ses lieux). Une bande dont la reserve ne baisse pas d'ici un
    # mois n'est pas en disette.
    if band.kind != "armee" and stock_sense(provisions(state, band)) >= 0:
        return ""
    return "disette"


def band_summary(state: GameState, band_id: int) -> dict | None:
    band = state.bands.get(band_id)
    if band is None:
        return None
    # Sa part de chaque lieu (bands.forage_now), comme la collecte de la
    # semaine et comme band_hunger : la fiche ne dit pas "Collecte 43/42"
    # quand un voisin cueille au meme endroit.
    forage = forage_now(state, band)
    hunger = band_hunger(state, band)
    mates = sum(
        1
        for b in state.bands.values()
        if b.id != band.id and b.tribe_id == band.tribe_id and b.position == band.position
    )
    plain = _people_lines(band) + _work_lines(state, band)
    return {
        "id": band.id,
        "population": band.population,
        "stock": band.stock,
        "stock_weeks": band.stock / max(1, band.population),
        "forage": forage,
        "need": band.population,
        "terrain_fr": terrain_fr(state.world.terrain(band.position)),
        "season_fr": season_fr(state.world.hex_season(band.position)),
        "winter_weeks": local_winter_weeks(state.world, band.position),
        "bands": tribe_band_count(state, band.tribe_id),
        "max_bands": max_bands_of(state, band.tribe_id),
        "can_split": can_split(state, band.id),
        "split_min": SPLIT_MIN_POP,
        "mates_here": mates,
        "retreating": band.retreating,
        "retreat_weeks": travel_weeks(
            state.world,
            band.position,
            band.path,
            water_ok=_water_ok(state, band.tribe_id),
            costs=costs_of(state, band.tribe_id),
        )
        if band.retreating
        else 0,
        "extra": plain + chiefs.band_lines_extra(state, band) + _village_lines(state, band) + _army_lines(state, band) + _raid_lines(state, band),
        # Les premieres lignes de "extra" : les gens et ce qu'ils font (la
        # fiche les ecrit en clair, le reste en ocre).
        "extra_plain": len(plain),
        "army": band.kind == "armee",
        "clan": band.kind != "armee" and not band.village and band.leader is not None and not chiefs.is_chief_band(state, band),
        "force": band_force(state, band),
        "obeys": chiefs.obeys(state, band),
        "win_back": "" if chiefs.obeys(state, band) else chiefs.win_back(state, band),
        "hunger": hunger,
        "hunger_text": hunger_line(state, band, hunger),
        "site": sites.site_lines(state, sites.own_site_at(state, band))
        if sites.own_site_at(state, band) and not band.village
        else [],
    }


def _village_lines(state: GameState, band: Band) -> list[str]:
    if not band.village:
        return []
    site = places.site_of(state, band)
    return villages.lines(state, band) + (siege.lines(state, site) + ravage.lines(state, site) if site is not None else [])


def _trouble_lines(state: GameState, band: Band) -> list[str]:
    """Ce que le signe du feu dit en mots (le survol d'un village) : assiege,
    ses champs ravages, son troupeau vole."""
    site = site_of(state, band) if band.village else None
    if site is None:
        return []
    return siege.lines(state, site) + ravage.lines(state, site)


def _army_lines(state: GameState, band: Band) -> list[str]:
    if band.kind != "armee":
        return []
    return troupes.army_lines(state, band) + ost.lines(state, band) + ravage.band_lines(state, band)


def _raid_lines(state: GameState, band: Band) -> list[str]:
    """Raid en cours : le rapport de force estime (le meme qu'au survol :
    ai_war.odds_at)."""
    if band.order.kind is not OrderKind.MARCH_TO_BAND:
        return []
    prey = state.bands.get(band.order.target_band_id)
    if prey is None or prey.tribe_id == band.tribe_id:
        return []
    ratio, word = ai_war.odds_at(state, band, prey)
    tribe = state.tribes.get(prey.tribe_id)
    who = tribe.name if tribe else "?"
    return [f"Raid sur les {who} : rapport de force {ratio:.1f} contre 1 ({word})".replace(".", ",", 1)]


def _people_lines(band: Band) -> list[str]:
    """Qui sont les gens de la bande (population.py)."""
    c = population.counts(band)
    if band.kind == "armee":
        return [francais.nombre(c["blesses"], "blessé") + " parmi les guerriers"] if c["blesses"] else []
    words = (("enfants", "enfant"), ("hommes", "homme"), ("femmes", "femme"), ("anciens", "ancien"))
    line = " · ".join(francais.nombre(c[k], w) for k, w in words)
    if c["blesses"]:
        line += " · " + francais.nombre(c["blesses"], "blessé")
    return [line]


def _work_lines(state: GameState, band: Band) -> list[str]:
    """Qui fait quoi (villages.occupations) : pour un clan, la chasse et la
    cueillette."""
    if band.kind == "armee" or band.village:
        return []
    return villages.occupation_lines(state, band)


def band_count_line(info: dict) -> str:
    """Les bandes du peuple, en mots (2026-12-04, le testeur : "(2/8 bandes)"
    dans le titre se lisait "la bande 2 sur 8") : "Votre peuple : 2 bandes, 8
    au plus" (bands.max_bands_of : les places de sa civilisation comprises)."""
    if info.get("army"):
        return ""
    return f"Votre peuple : {francais.nombre(info['bands'], 'bande')}, {info['max_bands']} au plus"


def band_lines(info: dict) -> list[str]:
    """La fiche d'une unite : le titre, ses vivres et sa collecte, le lieu
    (le sol, la saison, l'hiver d'ici), puis les gens, ce qu'ils font, son
    chef... ; le compte des bandes du peuple d'abord. CE QUI MENACE (la faim,
    la prevision des vivres, le repli, un clan indocile) n'y est plus : la
    fiche lui garde une place fixe (render.draw_band_card, band_slot), pour
    ne pas grandir et bouger quand la faim arrive (2026-12-04)."""
    if info.get("army"):
        head = f"Troupe  ·  {info['population']} guerriers  ·  force {info.get('force', 0):.0f}"
    elif info.get("clan"):
        # Un clan (2026-12-08 : sa fiche disait "Bande", sous "Clan d'Urraur").
        head = f"Clan  ·  {info['population']} personnes"
    else:
        head = f"Bande  ·  {info['population']} personnes"
    lines = [
        head,
        f"Vivres : {info.get('stock', 0.0):.0f}   Collecte : {info['forage']:.0f} / besoin {info['need']}",
        f"{info['terrain_fr']}  ·  {info['season_fr']}  ·  hiver ici : {info['winter_weeks']} sem./an",
    ]
    count = band_count_line(info)
    if count:
        lines.append(count)
    lines.extend(info.get("extra") or [])
    if info.get("site"):
        lines.append("Ici : " + "  ·  ".join(info["site"]))
    return lines


def band_slot_order(info: dict) -> str:
    """Ce qui empeche d'ordonner, s'il y en a (la place fixe de la fiche le dit
    avant la prevision des vivres) : le repli, un clan indocile."""
    if info.get("retreating"):
        return f"En repli : pas d'ordre avant l'arrivée (environ {info['retreat_weeks']} sem.)."
    if not info.get("obeys", True):
        return f"Indocile : ce clan n'obéit plus ; {info.get('win_back') or 'honorez-le'}."
    return ""


def walk_line(state: GameState, h: Hex) -> str:
    """La marche sur cette case, en mots (2026-12-04, le joueur : « Marche :
    10 (ordinaire pour ce terrain, +4 %) » ne disait rien) : les lieues
    qu'une bande y fait en une semaine (MOVE_POINTS_PER_WEEK sur son cout),
    et si ce lieu est plus facile ou plus penible que ce terrain d'ordinaire
    (world.cost_pct)."""
    idx = state.world._index(h)
    base = costs_of(state, state.viewer).get(state.world.terrain(h))
    if idx is None or base is None:
        return ""
    col, row = idx
    pct = cost_pct(state.world)[row][col]
    word = "plus facile que d'ordinaire" if pct <= 96 else "plus pénible que d'ordinaire" if pct >= 106 else "comme d'ordinaire"
    per_week = round(2 * MOVE_POINTS_PER_WEEK / max(1, base * pct // 100)) / 2
    return f"Marche : environ {francais.decimal(per_week)} lieue{'s' if per_week >= 2 else ''} par semaine ({word} sur ce terrain)"


def river_line(world, h: Hex) -> str:
    """La riviere d'une case (ou de sa rive) en une ligne courte : sa taille,
    ou elle coule, ce que le courant fait a la marche et a l'influence
    (world.RIVER_PCT : aval, amont, gue). Courte : la fiche du survol ne
    doit pas s'elargir."""
    # En mots (2026-12-04, le joueur : « aval x0,7, amont x1,3, gué x1,25 »
    # ne disait rien) : combien plus vite on la descend, moins vite on la
    # remonte, ce que coute de la passer a gue.
    down = round(100 * 100 / RIVER_PCT[0] - 100)
    up = round(100 - 100 * 100 / RIVER_PCT[3])
    river = world.river(h)
    if river is not None:
        k, size = river
        ford = (FORD_BIG_PCT if size >= 3 else FORD_PCT) - 100
        return (
            f"{RIVER_NAME_FR[size]} vers {DIRECTION_FR[k]} : en la descendant, on marche {down} % plus vite ; "
            f"en la remontant, {up} % moins vite ; la passer à gué coûte {ford} % de marche en plus"
        )
    idx = world._index(h)
    if idx is not None and world.flow_at(*idx):
        k = world.flow_at(*idx) - 1
        return f"Rive : l'eau coule vers {DIRECTION_FR[k]} (en la descendant, on marche {down} % plus vite ; en la remontant, {up} % moins vite)"
    return ""


def families_line(info: dict) -> str:
    """« Familles du pays : 7 » (hors de vue : ce que la terre porte, « environ
    7 ») ; "" si on n'en sait rien (la mer)."""
    n, seen = info.get("families") or (-1, True)
    if n < 0:
        return ""
    return "Familles du pays : " + (("plus personne" if not n else str(n)) if seen else francais.environ(n))


def inspect_lines(info: dict) -> list[str]:
    lines = [info["terrain_fr"], f"Saison : {info['season_fr']}"]
    if info.get("year"):
        lines.append(f"{francais.maj(info['year'])} : {info['year_effect']}")
    if info.get("river"):
        lines.append(info["river"])
    if info.get("walk"):
        lines.append(info["walk"])
    if info.get("winter_weeks") is not None:
        lines.append(f"Durée de l'hiver : {info['winter_weeks']} sem./an")
    food = info.get("food")
    if food is not None:
        if info.get("visible"):
            lines.append(f"Nourriture : {francais.decimal(food)}")
        else:
            lines.append(f"Nourriture : {francais.environ(float(food))} (hors de vue)")
    folk = families_line(info)
    if folk:
        lines.append(folk)
    if info.get("farm"):
        lines.append(f"Terre à cultiver (un village à {villages.FIELD_RADIUS} lieues ou moins)")
    if info.get("visible"):
        group = info.get("bands") or ([info["band"]] if info.get("band") else [])
        for band in group:
            who = "Vous" if band.get("ally") else band.get("name", "?")
            # Plusieurs sur la case : laquelle est laquelle (le nombre de
            # chacune est celui de son jeton).
            name = f" ({band['who']})" if len(group) > 1 and band.get("who") else ""
            lines.append(f"{who}  ·  {band['population']}{name}" + ("  ·  en guerre avec vous" if band.get("hostile") else ""))
            if band.get("hunger"):
                lines.append(band.get("hunger_text") or hunger_text(band["hunger"], band.get("village", False)))
            lines.extend(band.get("trouble") or [])
    lines.extend(info.get("resources") or [])
    lines.extend(info.get("zone") or [])
    lines.extend(info.get("site") or [])
    return lines


def _field_words(state, owner, me: int) -> str:
    """A QUI EST CE CHAMP, avec les noms que le joueur connait (2026-12-25, le
    deuxieme joueur neuf : « Champ de Taane » chez les Rail, dont il n'avait vu
    aucun village) : le village s'il l'a vu, sinon le peuple."""
    name, tid = places.name(owner), owner.tribe_id
    if tid == me:
        return f"Champ {francais.de(name)}"
    vis = vision_of(state, me)
    seen = vis.sites if vis is not None else {}
    if owner.id not in seen and tid not in diplo.contacts_of(state, me) and tid not in seen_of(state, me) and all(rec[3] != tid for rec in seen.values()):
        return "Champ d'un peuple inconnu"
    people = state.tribes[tid].name
    return f"Champ {francais.de(name)} (les {people})" if owner.id in seen else f"Champ des {people}"


def hover_lines(info: dict) -> list[str]:
    """LA BULLE DU SOL, EN DEUX LIGNES (2026-12-20, le joueur : « les pop up
    prennent trop de place, on s'y perd » ; avant, huit lignes a chaque arret
    de la souris) : le sol et sa nourriture ; qui est la, sinon a qui c'est.
    Trois au plus (une bande sur un lieu) ; s'il reste une ligne, les familles
    du pays, quand il y en a. Le reste (la marche, l'hiver, les
    ressources, l'influence...) : inspect_lines, Alt tenu ou la fiche
    epinglee."""
    if info.get("join"):
        # Maj tenu sur une de vos bandes : ce que fera le clic, a la place du
        # sol (orders.join_lines, partie._join_hover).
        return list(info["join"])
    head = info["terrain_fr"]
    food = info.get("food")
    if food is not None:
        head += f" · nourriture {francais.decimal(food) if info.get('visible') else francais.environ(float(food))}"
    if info.get("year"):
        # Une region ou l'annee est maigre, terrible ou bonne : la ou fuir se
        # lit ici (annees).
        head += f" · {info['year']}"
    if info.get("farm"):
        head += " · à cultiver"
    rows = []
    group = (info.get("bands") or ([info["band"]] if info.get("band") else [])) if info.get("visible") else []
    mine = [str(b["population"]) for b in group if b.get("ally") and not b.get("village")]
    if mine:
        rows.append("Vous · " + " et ".join(mine))
    for band in group:
        if not band.get("ally") and not band.get("village"):
            rows.append(f"Les {band.get('name', '?')} · {band['population']}" + (" · en guerre" if band.get("hostile") else ""))
    site = info.get("site") or []
    if site:
        more = site[1][:1].lower() + site[1][1:] if len(site) > 1 and " : " in site[1] and info.get("visible") else ""
        rows.append(f"{site[0]} · {more}" if more else site[0])
    if not rows:
        rows = list(info.get("zone") or [])[: info.get("zone_court", 1)]
    if (info.get("families") or (0,))[0] > 0:
        rows.append(families_line(info))
    return [head] + rows[:2]


def _note_spotted_enemies(state: GameState) -> None:
    for me in humans(state):
        seen = seen_of(state, me)
        for band in state.bands.values():
            if band.population <= 0 or band.tribe_id == me:
                continue
            if band.tribe_id in seen:
                continue
            if not is_visible(state, band.position, me):
                continue
            seen.add(band.tribe_id)
            tribe = state.tribes.get(band.tribe_id)
            name = tribe.name if tribe else "ennemie"
            if tribe is not None and civ_of(state, tribe) == civ_of(state, state.tribes[me]):
                # UN CLAN DES NOTRES N'EST PAS UN INCONNU (2026-12-21) : le
                # depart d'un clan s'est deja dit (chiefs.secede) ; celui d'un
                # peuple frere se nomme.
                if tribe.origin != me:
                    note(state, LogKind.DECOUVERTE, f"Les {name}, nés d'un peuple frère, vivent près des vôtres.", to=me)
                continue
            note(state, LogKind.DECOUVERTE, f"Des {name} ont été aperçus.", to=me)


def collect_food(state: GameState) -> None:
    systems.drive(collect_food_steps(state))


# Les lieux de collecte comptes par morceau (collect_food_steps,
# update_exhaustion_steps).
HEXES_PER_PIECE = 400


def collect_food_steps(state: GameState):
    """collect_food en morceaux (sim._week_steps) : les bandes, puis les
    lieux de collecte par paquets (HEXES_PER_PIECE), puis les villages (10
    a 70 ms d'une traite sur une partie de l'an 48)."""
    claimants: dict[Hex, list[Band]] = {}
    # Une copie (ajouter-un-systeme, section 4 : une boucle en morceaux ne
    # parcourt jamais une collection vivante de l'etat) ; une bande partie
    # entre deux morceaux est sautee.
    for band in list(state.bands.values()):
        if band.population <= 0:
            continue
        yield
        if state.bands.get(band.id) is not band:
            continue
        for h in forage_hexes(state, band):
            claimants.setdefault(h, []).append(band)
    gained: dict[int, float] = {bid: 0.0 for bid in state.bands}
    pressure: dict[Hex, float] = {}
    world = state.world
    # Les savoirs et le troupeau de chaque peuple : une fois (ils ne changent
    # pas pendant la collecte), pas une fois par case et par bande.
    info: dict[int, tuple] = {}
    n = 0
    for h, bands in claimants.items():
        n += 1
        if n % HEXES_PER_PIECE == 0:
            yield
        season = world.hex_season(h)
        total_pop = sum(b.population for b in bands)
        pressure[h] = sum(b.population / 19.0 for b in bands)
        if total_pop <= 0:
            continue
        for b in bands:
            got = info.get(b.tribe_id)
            if got is None:
                got = info[b.tribe_id] = (bonus_of(state, b.tribe_id), _herd_ok(state, b.tribe_id))
            know = got[0]
            prod = food_production(
                world,
                h,
                season,
                herd=got[1],
                bonus=know,
            )
            if prod <= 0:
                continue
            if know.home_food != 1.0 and influence.is_home(world, h, b.tribe_id):
                # Pistes et reperes : on connait les bons coins de son pays.
                prod *= know.home_food
            gained[b.id] += prod * (b.population / total_pop)
    for band in list(state.bands.values()):
        if state.bands.get(band.id) is not band:
            continue
        if band.id in gained:
            # L'annee de la region ou elle est (annees.wild).
            gained[band.id] *= annees.wild(state, band.position)
        if band.leader is not None and band.id in gained:
            gained[band.id] *= chiefs.band_food(band)
        if not band.village and band.id in gained:
            gained[band.id] *= bonus_of(state, band.tribe_id).camp_food
        if band.village and band.id in gained:
            yield
            # Chevres, boeufs, enclos : les troupeaux du village nourrissent aussi.
            gained[band.id] *= food_mult(state, band)
            site = site_of(state, band)
            if site is not None:
                note_forage(state, site, gained[band.id])
    # Les morts de faim du joueur, bande par bande (la bande nommee, sa case :
    # le journal dit OU l'on meurt, pas la somme du peuple).
    deaths: list[tuple] = []
    # Le rationnement (decisions.py, la soudure) : chacun mange moins jusqu'a
    # la recolte.
    now = state.tick_count
    rationed = {tid for tid, t in state.tribes.items() if t.ration_until > now}
    for band in state.bands.values():
        take = gained.get(band.id, 0.0)
        need = band.population * (RATION if band.tribe_id in rationed else 1.0)
        available = band.stock + take
        if available >= need:
            band.stock = min(stock_max(band, state), available - need)
        else:
            deficit = need - available
            band.stock = 0.0
            # LA RESERVE DU LIEU OU ELLE EST (2026-12-08, tour 5 : une bande
            # morte de faim sur son campement, 172 vivres dedans) : un
            # campement ou une cache de son peuple la nourrit avant la faim, ou
            # le grenier de son village tout proche (sites.larder ; tous les
            # peuples, la meme regle).
            deficit -= sites.eat_larder(state, band, deficit)
            # Un village au grenier vide mange chez ses clans proches.
            deficit -= sites.feed_village(state, band, deficit)
            if deficit <= 1e-9:
                continue
            loss = famine_loss(band.population, deficit / need)
            know = bonus_of(state, band.tribe_id)
            cut = know.winter_famine
            if state.world.hex_season(band.position) is Season.HIVER:
                if know.camp_shelter != 1.0 and sites.sheltered(state, band):
                    cut *= know.camp_shelter
                if band.village:
                    cut *= winter_famine_mult(state, band)
            else:
                cut = 1.0
            cut *= chiefs.band_famine(band)
            if cut != 1.0:
                loss = max(1, round(loss * cut))
            gone = famine_leave(state, band, loss)
            loss = population.kill(band, loss - gone, population.FAMINE_WEIGHTS)
            population.record_famine(band, state.tick_count, loss, gone)
            band.famine_in_period = True
            band.famine_tick = state.tick_count
            tribe = state.tribes.get(band.tribe_id)
            if tribe is not None and state.clock.week >= WINTER_TAIL_WEEK:
                tribe.famine_during_winter = True
            if loss + gone > 0 and tribe is not None and (tribe.is_player or band.tribe_id == PLAYER_TRIBE_ID):
                deaths.append((band, loss, gone))
    for band, loss, gone in deaths:
        note(
            state,
            LogKind.SURVIE,
            famine_text(loss, gone, famine_place(state, band)),
            where=band.position,
            to=band.tribe_id,
        )
    state.last_pressure = pressure


# LA FAIM FAIT PARTIR AVANT DE TUER TOUT LE MONDE (2026-12-21) : de ceux qu'une
# famine fait perdre, une part sur FAMINE_LEAVE part.
FAMINE_LEAVE = 2


def famine_leave(state: GameState, band, loss: int) -> int:
    """CEUX QUI PARTENT CHERCHER A MANGER : la moitie de ce que la famine fait
    perdre (loss : le total que la prevision annonce ne change pas), vers le
    foyer le plus proche (familles.leave) ; ils iront vers ceux qui mangent.
    La moitie de TOUT ce que la faim a pris depuis un an, pas de cette semaine
    seulement : une faim lente, un perdu par semaine, faisait mourir tout le
    monde. Une troupe, une bande reduite a rien : personne ne part. Rend
    combien."""
    if band.kind == "armee" or loss >= band.population:
        return 0
    dead, _ago = population.famine_dead(band, state.tick_count)
    left = population.famine_gone(band, state.tick_count)
    gone = min(loss, (dead + left + loss) // FAMINE_LEAVE - left)
    return familles.leave(state, band, gone) if gone > 0 else 0


def famine_place(state: GameState, band) -> str:
    """Ou l'on meurt de faim, dans le journal : "dans la bande d'Ilta" (la
    bande du chef), "dans le clan d'Urraur", "au village de Kora"."""
    if band.village:
        site = site_of(state, band)
        return f"au village {francais.de(site.name)}" if site is not None and site.name else "au village"
    lead = band.leader.name if band.leader is not None else ""
    if not lead:
        return "dans une de vos bandes"
    return ("dans la bande " if chiefs.is_chief_band(state, band) else "dans le clan ") + francais.de(lead)


def update_exhaustion(state: GameState) -> None:
    systems.drive(update_exhaustion_steps(state))


def update_exhaustion_steps(state: GameState):
    """update_exhaustion en morceaux (sim._week_steps) : les bandes, puis
    les lieux par paquets (HEXES_PER_PIECE)."""
    cells: set[Hex] = set(state.last_pressure.keys())
    for col, row in list(state.world._recovering):
        cells.add(offset_to_axial(col, row))
    # Tribus qui collectent chaque case : l'epuisement compare la pression a
    # la meilleure production pleine (troupeau, savoirs) ; semis = les terres
    # se refont plus vite autour des camps.
    foragers: dict[Hex, set[int]] = {}
    for band in list(state.bands.values()):
        if band.population <= 0:
            continue
        yield
        if state.bands.get(band.id) is not band:
            continue
        for h in forage_hexes(state, band):
            foragers.setdefault(h, set()).add(band.tribe_id)
    world = state.world
    info = {tid: (bonus_of(state, tid), _herd_ok(state, tid)) for tid in state.tribes}
    pressure = state.last_pressure
    n = 0
    for h in cells:
        n += 1
        if n % HEXES_PER_PIECE == 0:
            yield
        tribes_here = foragers.get(h, ())
        p = pressure.get(h, 0.0)
        if not tribes_here and p <= 0.0:
            # Personne ne collecte ici : la terre se refait, sans calcul.
            world.set_exhaustion(h, min(1.0, world.exhaustion(h) + 0.1))
            continue
        recovery = 0.1
        for tid in tribes_here:
            recovery = max(recovery, 0.1 + info[tid][0].recovery)
        season = world.hex_season(h)
        prod = food_production(world, h, season, exhaustion=1.0)
        # Les savoirs ne font que monter la production : si la pression reste
        # sous deux fois la production de base, inutile de les calculer.
        if not (prod > 0 and p <= 2.0 * prod):
            for tid in tribes_here:
                b, herd = info[tid]
                prod = max(prod, food_production(world, h, season, herd=herd, exhaustion=1.0, bonus=b))
        if p > 2.0 * prod and prod > 0:
            world.set_exhaustion(h, 0.5)
        else:
            world.set_exhaustion(h, min(1.0, world.exhaustion(h) + recovery))


def remove_dead_bands(state: GameState) -> None:
    dead = [bid for bid, b in state.bands.items() if b.population <= 0]
    for bid in dead:
        band = state.bands[bid]
        what = "troupe" if band.kind == "armee" else "bande"
        if is_human(state, band.tribe_id):
            note(state, LogKind.COMBAT, f"Votre {what} a été détruite.", where=band.position, to=band.tribe_id)
        tribe = state.tribes.get(band.tribe_id)
        name = tribe.name if tribe else "ennemie"
        for me in humans(state):
            if me != band.tribe_id and is_visible(state, band.position, me):
                note(state, LogKind.COMBAT, f"Une {what} {name} a été détruite.", where=band.position, to=me)
        familles.camp_lost(state, band)
        population.bury(state, band)
        del state.bands[bid]
        if band.village:
            villages.lost(state, band)
        chiefs.on_band_lost(state, band)
    if not any(b.tribe_id == PLAYER_TRIBE_ID for b in state.bands.values()):
        state.player_dead = True


def resolve_joins(state: GameState) -> None:
    # "Marcher vers" une bande amie = la rejoindre a l'arrivee.
    for band in list(state.bands.values()):
        if band.id not in state.bands or band.order.kind is not OrderKind.MARCH_TO_BAND:
            continue
        target = state.bands.get(band.order.target_band_id)
        if target is None or target.tribe_id != band.tribe_id:
            continue
        # Rejoindre : il suffit d'etre tout pres (P12), a la vraie distance
        # (points.NEAR) ou dans le lieu d'a cote.
        if points.lieux(state.world, target, band) > 1 and points.apart(state.world, band, target) > points.NEAR:
            continue
        if target.kind == "armee" and band.kind != "armee":
            # Des familles ne s'engagent pas dans une troupe : on s'arrete.
            band.order = stay_order()
            band.path = []
            continue
        if band.kind == "armee" and target.village:
            if troupes.disband(state, band.id):
                continue
        parts = merge_parts(state, [target, band]) if band.kind == target.kind else []
        _absorb(state, target, band)
        if is_human(state, target.tribe_id):
            note(state, LogKind.SURVIE, merge_text(state, target, parts), to=target.tribe_id)


def apply_movement(state: GameState) -> None:
    systems.drive(apply_movement_steps(state))


def apply_movement_steps(state: GameState):
    """apply_movement en morceaux (sim._week_steps) : une bande a la fois."""
    # Une bande engagee dans une bataille ne marche pas (sauf le repli, a la fin).
    fighting = {b for bt in battle.battles(state) if not bt.outcome for b in bt.attackers + bt.defenders}
    for band in list(state.bands.values()):
        yield
        if state.bands.get(band.id) is not band:
            continue
        # Son point au debut de la marche (points.crossed : deux unites qui se
        # croisent dans la semaine se rencontrent) ; -1 : elle n'a pas marche.
        band.pu = band.pv = -1
        if band.population <= 0 or band.id in fighting:
            continue
        water_ok = _water_ok(state, band.tribe_id)
        costs = costs_of(state, band.tribe_id)
        start = points.point_of(state.world, band)
        if band.order.kind is OrderKind.MARCH_TO_BAND:
            tid = band.order.target_band_id
            if tid not in state.bands:
                band.order = stay_order()
                band.path = []
                continue
            target = state.bands[tid]
            if (
                target.tribe_id != band.tribe_id
                and guerre.needs_declaration(state, band.tribe_id, target.tribe_id)
                and not guerre.declared_war(state, band.tribe_id, target.tribe_id)
            ):
                # Plus de guerre declaree (une paix, ou jamais declaree) : la
                # bataille n'aurait pas lieu (battle._will_fight), la marche
                # s'arrete au lieu d'attendre sans fin.
                band.order = stay_order()
                band.path = []
                if is_human(state, band.tribe_id) and target.tribe_id in state.tribes:
                    note(state, LogKind.COMBAT, f"Pas de guerre déclarée avec les {state.tribes[target.tribe_id].name} : vos guerriers s'arrêtent.", where=band.position, to=band.tribe_id)
                continue
            need = (not band.path) or (
                state.world.canonicalize(band.path[-1]) != target.position
            )
            if need:
                # Les plafonds suivent l'aire du disque explore, et dans le
                # lieu de la proie le chemin est ce lieu (bands.pursuit_path :
                # un chemin vide arretait la poursuite pour toujours).
                path = pursuit_path(state, band, target)
                band.path = [] if path is None else path
            # On vise la bande elle-meme, pas le centre de son lieu.
            band.aim_u, band.aim_v = points.point_of(state.world, target)
        # LA MARCHE CONTINUE (points.py) : le long du chemin, d'autant que le
        # sol le permet ; un lieu infranchissable coupe le chemin (l'ordre
        # est annule, la bande reste : spec du 14).
        points.march(state.world, band, MOVE_POINTS_PER_WEEK, water_ok, costs)
        if points.point_of(state.world, band) != start:
            band.pu, band.pv = start
        if not band.path and band.order.kind is OrderKind.GOTO:
            band.order = stay_order()
        if band.retreating and not band.path:
            band.retreating = False
            if is_human(state, band.tribe_id):
                note(
                    state,
                    LogKind.COMBAT,
                    f"Repli terminé : {band.population} personnes à l'abri.",
                    where=band.position,
                    to=band.tribe_id,
                )


def update_population(state: GameState) -> None:
    systems.drive(update_population_steps(state))


def update_population_steps(state: GameState):
    """update_population en morceaux (sim._week_steps) : une bande a la fois.
    LES NAISSANCES DU MOIS (2026-12-21) : le nombre attendu (systems.BIRTHS :
    les femmes de 15 a 44 ans), sa fraction tiree au hasard de la partie, et
    garcon ou fille. Un mois ou la bande a eu faim : aucune."""
    rng = state.rng
    for band in list(state.bands.values()):
        yield
        if band.famine_in_period:
            band.famine_in_period = False
            continue
        if band.kind == "armee" or band.population <= 0:
            # Une troupe ne fait pas d'enfants.
            continue
        born = int(systems.total(systems.BIRTHS, state, band) + rng.random())
        population.grow(band, born, boys=sum(rng.random() < population.BOYS for _ in range(born)))
        if band.stock > stock_max(band, state):
            band.stock = stock_max(band, state)
    remove_dead_bands(state)


def update_influence(state: GameState) -> None:
    """La semaine de l'influence, d'une traite (influence.week_steps)."""
    systems.drive(influence.week_steps(state))


def player_home_hex(state: GameState) -> Hex | None:
    for band in state.bands.values():
        if band.tribe_id == state.viewer and band.population > 0:
            return band.position
    return None


def fight_at(state: GameState, h: Hex | None) -> FightMark | None:
    if h is None:
        return None
    return next((m for m in reversed(state.fights) if m.hex == h), None)


def fight_lines(mark: FightMark, me: int = PLAYER_TRIBE_ID) -> list[str]:
    def label(tribe_id: int, name: str) -> str:
        return "Vous" if tribe_id == me else name

    w = label(mark.winner_tribe, mark.winner_name)
    l = label(mark.loser_tribe, mark.loser_name)
    w_after = max(0, mark.winner_before - mark.winner_loss)
    l_after = max(0, mark.loser_before - mark.loser_loss)
    return [
        "Combat",
        f"An {mark.year}  ·  semaine {mark.week}",
        f"{w}  vs  {l}",
        f"Gagnant : {w}",
        f"{w} : {mark.winner_before} -> {w_after}  (-{mark.winner_loss})",
        f"{l} : {mark.loser_before} -> {l_after}  (-{mark.loser_loss})",
        f"Butin : {mark.loot:.0f}",
    ]


def fight_out(state: GameState) -> None:
    """Les rencontres de la semaine, et chaque bataille jusqu'a sa fin
    (essais ; une partie passe par tick)."""
    resolve_raids(state)
    battle.advance(state, battle.MAX_DAYS + 1, humans=True)
    remove_dead_bands(state)


def update_prestige(state: GameState) -> None:
    if state.clock.just_finished_winter():
        living = {b.tribe_id for b in state.bands.values()}
        learning.count_winter(state)
        for tid, tribe in state.tribes.items():
            if tid not in living:
                continue
            b = tech.bonuses(tribe)
            if tribe.famine_during_winter:
                tribe.prestige = max(0, tribe.prestige + b.famine_prestige)
            else:
                gain = b.winter_prestige + chiefs.winter_prestige(state, tid) + villages.winter_prestige(state, tid)
                gain_prestige(state, tribe, gain)
            tribe.famine_during_winter = False
    if state.tick_count > 0 and state.tick_count % 4 == 0:
        for tid, tribe in state.tribes.items():
            pop = sum(b.population for b in state.bands.values() if b.tribe_id == tid)
            if pop <= 0:
                continue
            # Un grand peuple gagne du prestige, jusqu'a un plafond qui suit sa
            # taille (sinon toutes les IA finissaient a 100).
            if pop >= 80 and tribe.prestige < 40 + pop // 10:
                gain_prestige(state, tribe, 1)
            elif pop < 20:
                tribe.prestige = max(0, tribe.prestige - 1)


@dataclass
class _Snap:
    clock: object
    tribes: dict
    bands: dict
    tick_count: int
    rng: random.Random
    player_dead: bool
    last_pressure: dict
    vision: object
    exhaustion: dict
    influence: dict
    hex_season: list
    aimed_season: object
    season_frontier: list
    season_gen: int
    log: GameLog
    seen_enemy_tribes: set
    fights: list
    next_band_id: int
    story_rng: random.Random
    next_tribe_id: int
    presence: dict
    poids: dict
    sentiers: dict
    voies: dict
    suivi: dict
    foyers: dict
    overlap: dict
    sites: dict
    next_site_id: int
    diplo: object
    next_person_id: int
    events: object
    povs: dict = field(default_factory=dict)
    situations: list = field(default_factory=list)
    next_situation_uid: int = 1
    situation_last: dict = field(default_factory=dict)
    battles: list = field(default_factory=list)
    next_battle_uid: int = 1
    day: int = 0
    step: int = 0
    research: dict = field(default_factory=dict)
    familles: object | None = None


def snapshot(state: GameState) -> _Snap:
    return systems.drive(snapshot_steps(state))


# Les fiches copiees par morceau (snapshot_steps).
COPIES_PER_PIECE = 40


def snapshot_steps(state: GameState):
    """snapshot en morceaux (tick_steps) : les peuples, les bandes et les
    lieux par paquets de COPIES_PER_PIECE (5 ms d'une traite sur une partie
    de l'an 48). Rien ne change la partie entre deux morceaux (TickRunner) :
    la copie est bien celle d'un instant."""
    # Copies d'apres leurs champs (records.py) : rien de modifiable partage.
    tribes, bands, places_ = {}, {}, {}
    n = 0
    for tid, t in list(state.tribes.items()):
        tribes[tid] = records.copy(t)
        n += 1
        if n % COPIES_PER_PIECE == 0:
            yield
    for bid, b in list(state.bands.items()):
        bands[bid] = records.copy(b)
        n += 1
        if n % COPIES_PER_PIECE == 0:
            yield
    for k, site in list(state.sites.items()):
        places_[k] = sites.copy_site(site)
        n += 1
        if n % COPIES_PER_PIECE == 0:
            yield
    yield
    return _Snap(
        clock=copy.copy(state.clock),
        tribes=tribes,
        bands=bands,
        tick_count=state.tick_count,
        rng=copy.deepcopy(state.rng),
        player_dead=state.player_dead,
        last_pressure=dict(state.last_pressure),
        vision=None,
        exhaustion=state.world.exhaustion_snapshot(),
        # La carte du mois est remplacee, jamais modifiee : la reference suffit.
        influence=state.world._influence,
        # Les rangees de saison sont remplacees, jamais modifiees sur place.
        hex_season=list(state.world._hex_season),
        aimed_season=state.world._aimed_season,
        season_frontier=list(state.world._season_frontier),
        season_gen=state.world._season_gen,
        log=GameLog(entries=list(state.log.entries), seq=state.log.seq),
        seen_enemy_tribes=set(state.seen_enemy_tribes),
        fights=list(state.fights),
        next_band_id=state.next_band_id,
        story_rng=copy.deepcopy(state.story_rng),
        next_tribe_id=state.next_tribe_id,
        presence=dict(state.presence),
        poids=dict(state.poids),
        sentiers=dict(state.sentiers),
        voies=dict(state.voies),
        suivi=dict(state.suivi),
        foyers=dict(state.foyers),
        overlap=dict(state.overlap),
        sites=places_,
        next_site_id=state.next_site_id,
        diplo=diplo.copy_diplo(state.diplo),
        next_person_id=state.next_person_id,
        events=copy.deepcopy(state.events),
        povs={
            tid: Pov(GameLog(entries=list(p.log.entries), seq=p.log.seq), p.vision, set(p.seen))
            for tid, p in state.povs.items()
        },
        situations=_copy_situations(state.situations),
        next_situation_uid=state.next_situation_uid,
        situation_last=dict(state.situation_last),
        battles=copy.deepcopy(state.battles),
        next_battle_uid=state.next_battle_uid,
        day=state.day,
        step=state.step,
        research=records.json_copy(state.research),
        familles=familles.copy(state.familles),
    )


def _copy_situations(items) -> list:
    if not items:
        return []
    return situations.copy_all(items)


def _restore(state: GameState, saved: _Snap) -> None:
    state.clock = saved.clock
    state.tribes = saved.tribes
    state.bands = saved.bands
    state.tick_count = saved.tick_count
    state.rng = saved.rng
    state.player_dead = saved.player_dead
    state.last_pressure = saved.last_pressure
    state.world.exhaustion_restore(saved.exhaustion)
    if state.world._influence is not saved.influence:
        # Une autre carte : un autre numero (ce qui se garde par lui se refait).
        state.world._influence_gen += 1
    state.world._influence = saved.influence
    state.world._hex_season = saved.hex_season
    state.world._aimed_season = saved.aimed_season
    state.world._season_frontier = saved.season_frontier
    state.world._season_gen = saved.season_gen
    state.log = saved.log
    state.seen_enemy_tribes = saved.seen_enemy_tribes
    state.fights = saved.fights
    state.next_band_id = saved.next_band_id
    state.story_rng = saved.story_rng
    state.next_tribe_id = saved.next_tribe_id
    state.presence = saved.presence
    state.poids = saved.poids
    state.sentiers = saved.sentiers
    state.voies = saved.voies
    state.suivi = saved.suivi
    state.foyers = saved.foyers
    state.overlap = saved.overlap
    state.sites = saved.sites
    state.next_site_id = saved.next_site_id
    state.diplo = saved.diplo
    state.next_person_id = saved.next_person_id
    state.events = saved.events
    state.povs = saved.povs
    state.situations = saved.situations
    state.next_situation_uid = saved.next_situation_uid
    state.situation_last = saved.situation_last
    state.battles = saved.battles
    state.next_battle_uid = saved.next_battle_uid
    state.day = saved.day
    state.step = saved.step
    state.research = saved.research
    state.familles = saved.familles
    recompute_vision(state)


def state_of(state: GameState, saved: _Snap) -> GameState:
    """La partie telle que la copie `saved` (snapshot) l'a gardee, A COTE de
    celle qui continue : pour la lire ou l'ecrire en texte (persist.
    save_text), pas pour la jouer. Rien de `state` ne bouge ; ce que la
    copie n'a pas (la memoire du brouillard) est celui de maintenant."""
    old, world = copy.copy(state), copy.copy(state.world)
    old.world = world
    for name in _Snap.__dataclass_fields__:
        if name in GameState.__dataclass_fields__ and name != "vision":
            setattr(old, name, getattr(saved, name))
    # L'epuisement : une grille a elle (celle du monde se change sur place).
    world._exhaustion, world._recovering = {}, list(saved.exhaustion)
    for (col, row), value in saved.exhaustion.items():
        world._exhaustion.setdefault(row, {})[col] = value
    world._influence, world._hex_season, world._aimed_season = saved.influence, saved.hex_season, saved.aimed_season
    return old


def _default_world(pid: str | None = None) -> World:
    """La planete d'une partie : pid (planets.py), sinon la planete par
    defaut (la premiere livree ; l'ancienne carte si aucune)."""
    world = planets.load(pid or planets.default_id())
    if world is None and pid not in (None, planets.LEGACY):
        world = planets.load(planets.LEGACY)
    if world is not None:
        return world
    # Pas de carte cuite : on genere l'ancienne (numpy, lent ; seulement dans
    # ce cas, en developpement).
    world = generate_world(seed=42, width=768, height=384, v2=False)
    world.planet = planets.LEGACY
    if not getattr(sys, "frozen", False):
        try:
            save_world(world, Path(__file__).resolve().parents[2] / "data" / "kora_map.json")
        except OSError:
            pass
    return world


def new_game(
    world: World | None = None,
    minor_peoples: int | None = None,
    setup: dict | None = None,
    others: dict | None = None,
    progress=None,
) -> GameState:
    """Une partie neuve. setup (menu de demarrage) : "name", "color" et
    "bonuses" (tech.START_BONUSES) de la tribu du joueur. others
    (multijoueur) : {place: setup} des autres joueurs, places 2 a 4
    (steppe, foret, cote) ; les places libres restent a l'IA. progress(texte,
    part) : ou en est la preparation (l'ecran de chargement, app._loading ;
    2026-12-08 : deux a trois secondes sans que la barre bouge) ; elle ne
    change rien a la partie."""
    say = progress or (lambda _text, _part: None)
    if world is None:
        world = _default_world()
    clock = Clock()
    story = random.Random(20260924)
    tribes = {PLAYER_TRIBE_ID: Tribe(PLAYER_TRIBE_ID, "Kora", 20, True, culture="joueur")}
    for tid, culture in ((AI_STEPPE_ID, "steppe"), (AI_FOREST_ID, "foret"), (AI_COAST_ID, "cote")):
        name = make_name(story, CULTURES[culture], [t.name for t in tribes.values()])
        tribes[tid] = Tribe(tid, name, 20, False, culture=culture)
    for tribe in tribes.values():
        tribe.color = LEGACY_COLOR[tribe.id]
    seats = {PLAYER_TRIBE_ID: setup} if setup else {}
    for tid, extra in sorted((others or {}).items()):
        if int(tid) in tribes and int(tid) != PLAYER_TRIBE_ID:
            seats[int(tid)] = extra or {}
    for tid, seat in seats.items():
        player = tribes[tid]
        if seat.get("name"):
            player.name = str(seat["name"])[:24]
        if seat.get("color"):
            player.color = tuple(int(c) for c in seat["color"])
        tech.set_start_bonuses(player, seat.get("bonuses", ()), 0)
    # Chaque tribu part sur le biome de son nom, avec de quoi nourrir
    # sa bande au printemps. La Steppe connait deja le troupeau, la Cote
    # le cabotage : c'est leur savoir de depart.
    prefs = [
        {Terrain.VALLEE, Terrain.PLAINE},
        {Terrain.STEPPE, Terrain.SAVANE},
        {Terrain.FORET},
        {Terrain.COTE},
    ]
    say("Les peuples choisissent leur terre...", 0.2)
    if world.rivers:
        # Les nouvelles planetes : chacun au hasard sur un continent (la graine
        # de la partie : la meme pour tous les joueurs).
        spots = pick_spawn_continents(
            world, 4, random.Random(int((setup or {}).get("seed", 1)) * 7919 + 11),
            prefs=prefs, min_forage=[40.0, 30.0, 32.0, 24.0],
        )
    else:
        spots = pick_spawn_hexes(world, 4, prefs=prefs, min_forage=[40.0, 30.0, 32.0, 24.0])
    for tribe in tribes.values():
        tech.start_knowledge(tribe)
    # Les autres joueurs gardent le savoir de leur pays (troupeau pour la
    # steppe, cabotage pour la cote) : start_knowledge est passe avant.
    for tid in seats:
        tribes[tid].is_player = True
    bands = {
        1: Band(1, PLAYER_TRIBE_ID, spots[0], 40, 160.0),
        2: Band(2, AI_STEPPE_ID, spots[1], 36, 144.0),
        3: Band(3, AI_FOREST_ID, spots[2], 32, 128.0),
        4: Band(4, AI_COAST_ID, spots[3], 32, 128.0),
    }
    if world.rivers:
        # Les planetes : un grand peuple part en deux camps (peoples.sister_spot).
        for bid in range(1, 5):
            spot = sister_spot(world, spots[bid - 1])
            if spot is not None:
                for nid, at in ((bid, spots[bid - 1]), (bid + 4, spot)):
                    bands[nid] = Band(nid, bid, at, SISTER_POP, 4.0 * SISTER_POP)
    world.fill_season(clock.season())
    st = GameState(
        world=world,
        clock=clock,
        tribes=tribes,
        bands=bands,
        next_band_id=max(bands) + 1,
        story_rng=story,
        next_tribe_id=5,
        story=True,
    )
    chiefs.ensure(st)
    # Les tirages des savoirs : la graine de la partie (le menu en tire une ;
    # sans elle, la meme pour toutes : les tests, l'empreinte).
    draws.set_seed(st, int((setup or {}).get("seed", 1)))
    guerre.migrate(st)
    if minor_peoples is None:
        # Les petites cartes des tests restent a 4 peuples.
        minor_peoples = (MINOR_START_PLANET if world.rivers else MINOR_START) if world.width >= 300 else 0
    if minor_peoples:
        say("Les petits peuples s'installent...", 0.45)
        add_minor_peoples(st, minor_peoples)
    # Les tournants de ceux qui en savent deja un savoir, les petits peuples
    # COMPRIS (2026-12-21 : poses apres, ils ne l'avaient qu'au chargement, et
    # une partie rechargee n'etait plus la meme).
    turning.migrate(st)
    familles.create(st)
    say("Chacun regarde autour de lui...", 0.65)
    recompute_vision(st)
    memory.update(st)
    _note_spotted_enemies(st)
    learning.update_practice(st, count=False)
    if (setup or {}).get("vivant"):
        # L'arbre qui pousse a la place de la recherche (arbre.py).
        systems.fn("arbre.allumer")(st)
    return st


def add_minor_peoples(state: GameState, count: int, avoid=None) -> list[int]:
    """Petits peuples : une bande chacun, loin de tous les autres."""
    taken = [b.position for b in state.bands.values() if b.population > 0]
    spots = pick_minor_spots(state.world, taken, count, state.story_rng, avoid=avoid)
    made = []
    for h in spots:
        culture = culture_for_place(state.world, h)
        tid = max(state.next_tribe_id, max(state.tribes) + 1)
        state.next_tribe_id = tid + 1
        name = make_name(state.story_rng, CULTURES[culture], [t.name for t in state.tribes.values()])
        tribe = Tribe(
            tid,
            name,
            10,
            False,
            culture=culture,
            color=free_color(state.tribes.values()),
            minor=True,
            founded=state.clock.year,
        )
        tech.start_knowledge(tribe)
        state.tribes[tid] = tribe
        pop = state.story_rng.randint(*MINOR_POP)
        bid = new_band_id(state)
        state.bands[bid] = Band(bid, tid, h, pop, 4.0 * pop)
        made.append(tid)
    chiefs.ensure(state)
    return made


def apply_season_spread(state: GameState) -> None:
    target = state.clock.season()
    if state.world._aimed_season is not target:
        state.world.seed_season(target)
    state.world.spread_season(target)


def tick(state: GameState) -> None:
    """Un pas de la partie : une SEMAINE ; ou un JOUR quand une bataille touche
    un joueur (battle.slow : le temps ralentit en bataille). Sept jours font la
    semaine. state.step compte les pas (le multijoueur s'y cale). D'une
    traite : tick_steps est le meme pas, en morceaux."""
    for _ in tick_steps(state):
        pass


def tick_steps(state: GameState, keep: list | None = None):
    """Le MEME pas que tick, en morceaux : un generateur qui rend la main
    entre les phases de la semaine. TickRunner s'en sert pour que l'ecran
    dessine entre deux morceaux (il ne se fige plus pendant les semaines
    lourdes) ; le resultat est exactement celui de tick, a condition que rien
    ne change la partie entre deux morceaux (un ordre attend la fin du pas :
    TickRunner.after). Une erreur : la partie revient a l'etat d'avant le
    pas (snapshot), en pause, l'erreur dans state.last_error. keep : la copie
    du debut du pas y est mise (TickRunner._undo : le temps qui s'arrete
    defait la semaine commencee)."""
    saved = yield from snapshot_steps(state)
    if keep is not None:
        keep.append(saved)
    tech.begin_tick()
    try:
        week = True
        if battle.slow(state):
            yield from battle.advance_steps(state, 1, humans=True)
            remove_dead_bands(state)
            state.day += 1
            week = state.day >= 7
            if week:
                state.day = 0
                yield from _week_steps(state, 0)
        else:
            days = 7 - state.day
            state.day = 0
            yield from _week_steps(state, days)
        state.step += 1
        if week:
            # LA FIN DE LA SEMAINE (systems.WEEK_END : le risque de disette),
            # son pas compte : la partie est celle que l'ecran montrera entre
            # deux semaines, et le risque lit la prevision qu'il montrera
            # (situations.week_end ; 2026-12-10, tour 6 quater).
            for path in systems.WEEK_END:
                yield
                yield from systems.run_steps(path, state)
        state.last_error = None
    except Exception as exc:
        _restore(state, saved)
        state.clock.paused = True
        state.last_error = f"Erreur dans la simulation ({type(exc).__name__} : {exc}). Le détail est dans kora_erreur.txt."
        state.last_trace = traceback.format_exc()
    finally:
        tech.end_tick()


def _week(state: GameState, battle_days: int) -> None:
    """La semaine du monde, d'une traite."""
    for _ in _week_steps(state, battle_days):
        pass


def _week_steps(state: GameState, battle_days: int):
    """La semaine du monde, phase apres phase (un `yield` entre deux). Les
    batailles sans joueur y font `battle_days` jours. L'ORDRE est celui du
    calcul : le changer change le jeu (empreinte)."""
    prev_season = state.clock.season()
    state.clock.advance_week()
    if state.clock.season() is not prev_season:
        note_all(
            state,
            LogKind.SAISON,
            f"{season_fr(state.clock.season())} commence.",
        )
    apply_season_spread(state)
    yield
    # Les saisons des champs (semailles, recolte) AVANT les repas : la
    # semaine de la moisson, on recolte puis on mange.
    yield from villages.turn_seasons_steps(state)
    yield
    yield from apply_movement_steps(state)
    yield
    resolve_joins(state)
    for path in systems.WEEKLY:
        yield from systems.run_steps(path, state)
        yield
    yield from learning.update_practice_steps(state)
    yield
    prune_fight_marks(state)
    resolve_raids(state)
    yield
    if battle_days:
        yield from battle.advance_steps(state, battle_days, humans=False)
        yield
    yield from update_exhaustion_steps(state)
    yield
    yield from collect_food_steps(state)
    yield
    remove_dead_bands(state)
    yield from sites.update_steps(state)
    yield
    state.tick_count += 1
    if state.clock.just_finished_winter():
        # Le nouvel an : chacun a un an de plus.
        population.new_year(state)
    monthly = state.tick_count % 4 == 0
    if monthly:
        # Les morts en paix, puis les naissances (et les bandes ou il n'y a
        # plus personne s'en vont), puis le compte du mois.
        yield from population.monthly_steps(state)
        yield from update_population_steps(state)
        population.sweep(state)
        yield
    yield from influence.week_steps(state)
    yield
    if monthly:
        # Le mois de chaque systeme, dans l'ordre du tableau (systems.py).
        for path in systems.MONTHLY:
            yield from systems.run_steps(path, state)
            yield
    yield from events.due_steps(state)
    events.weekly(state)
    tech.invalidate()
    update_prestige(state)
    yield from learning.update_learning_steps(state)
    yield
    tech.invalidate()
    recompute_vision(state)
    memory.update(state)
    _note_spotted_enemies(state)
    yield
    yield from decide_ai_steps(state)


# Le temps a l'ecran (TickRunner) : combien de pas dus au plus (la vitesse
# ne s'accumule pas sans fin quand le calcul est en retard), et le temps de
# calcul permis par image.
RUNNER_MAX_DUE = 2.0
# LA CADENCE (2026-12-03, "tu comprends ce qu'est un jeu fluide ?") : 60
# images par seconde, aux vitesses aussi. L'image ne passe pas
# RUNNER_FRAME_TARGET : le calcul vient apres le dessin et prend ce qui reste
# dessous (spent : ce que l'image a deja coute ; Play._advance_time).
# A l'heure (la vitesse tenue) : entre RUNNER_BUDGET_FLOOR et RUNNER_BUDGET.
RUNNER_BUDGET = 0.008
RUNNER_BUDGET_FLOOR = 0.003
# En retard sur la vitesse (ou un ordre qui attend la fin de la semaine) :
# ce qui reste sous RUNNER_FRAME_TARGET (RUNNER_BUDGET_MAX au plus), jamais
# moins que RUNNER_BUDGET_MIN. Quand le dessin seul depasse deja la cible, le
# calcul garde sa part : RUNNER_SHARE du temps du dessin, RUNNER_SHARE_MAX au
# plus (2026-12-02, l'an 48 : 4 ms par image laissaient la partie a 0,3
# semaine par seconde au lieu de 2). Une machine qui ne suit pas la vitesse
# ralentit la partie doucement, sans jamais la figer. Avant le 2026-12-03, la
# cible etait 28 ms (30 images par seconde) : il l'a dit, ce n'est pas fluide.
RUNNER_FRAME_TARGET = 0.0155
RUNNER_BUDGET_MIN = 0.004
RUNNER_BUDGET_MAX = 0.024
RUNNER_SHARE = 0.35
RUNNER_SHARE_MAX = 0.016
# LE PAS QUE TIENT CHAQUE VITESSE (2026-12-11, tour 7 ; le testeur : « la
# vitesse 5 : 9 semaines par seconde dans an6, 3 dans sa partie de l'an 4 ;
# la 3 : un hiver en 2 secondes dans l'an 1 »). Une vitesse VEUT un pas
# (clock.WEEKS_PER_SECOND) ; elle le tient tant que la semaine coute moins
# que le calcul qu'une image fluide lui laisse (le budget ci-dessus : 5 a
# 10 ms par image, 60 images par seconde : 450 a 580 ms par seconde). Une
# semaine de 90 ms (sa partie de l'an 6) : environ 5 par seconde, a la
# vitesse 3 comme a la 5 ; un ordinateur charge, ou Windows qui bride un
# programme de fond, la fait couter bien plus (jusqu'a 1 s). Ce pas
# vrai se mesure (pace : par vitesse, PACE_WEEKS ci-dessous) et se dit sur les
# boutons des vitesses (Renderer._draw_time), avec le cout d'une semaine
# (week_cost, WEEK_COST_SMOOTH) : la raison.
WEEK_COST_SMOOTH = 0.2
# LE PAS SE LIT SUR LES DERNIERES SEMAINES (2026-12-11, tour 8 ; le testeur A :
# a la vitesse 5, l'hiver de sa partie, la jauge du bouton a moitie pleine
# quand F3 disait « 2 semaines par seconde (10 voulues) » : la jauge lissait
# des secondes entieres, PACE_SMOOTH, et suivait l'ete pendant des secondes ;
# F3 comptait la derniere seconde). Le pas d'une vitesse : PACE_WEEKS semaines
# faites d'affilee a cette vitesse, le temps tournant, divisees par le temps
# qu'elles ont pris (une semaine en cours plus longue que les autres le fait
# baisser tout de suite). La jauge, sa bulle, F3 et le glissement des marches
# lisent ce meme nombre (TickRunner.pace).
PACE_WEEKS = 4

# Les caches d'une phase, poses sur la partie le temps de la phase (l'IA :
# ai.decide_ai_steps ; les relations figees : diplo.frozen_relations). Entre
# deux images d'une semaine, TickRunner les met de cote (avec le memo des
# savoirs, tech.swap_tick_memo, et la memoire des recherches des decisions,
# decisions.swap_memo) : l'ecran calcule sans eux et ne les remplit pas ;
# sinon ce qu'il lit a mi-semaine servirait au reste de la semaine, et la
# semaine en morceaux ne serait plus celle d'une traite.
PHASE_MEMOS = ("band_grid", "force_memo", "rel_memo")


class TickRunner:
    """LE TEMPS A L'ECRAN, en solo : chaque image, il avance la partie par
    morceaux de pas (tick_steps) sans depasser un budget de calcul (budget),
    pour que l'image ne se fige jamais, meme quand une semaine de mois coute
    plusieurs centaines de millisecondes. Le resultat est celui de tick :
    memes phases, meme ordre, et rien ne change la partie entre deux
    morceaux : un ordre du joueur attend la fin du pas (after) ; les caches
    de la phase sont mis de cote pendant que l'ecran dessine (PHASE_MEMOS),
    et l'ecran sait qu'il dessine une semaine a moitie faite (state
    "_mid_step" : il montre la prevision d'entre deux semaines).
    Entre deux pas, il fait aussi les travaux qu'on lui confie (job : la
    sauvegarde, en morceaux, sur une partie qui ne bouge pas). Il mesure
    aussi : la duree de calcul du dernier pas (step_ms) et les semaines
    vraiment faites par seconde (weeks_per_s), pour la fiche du moteur (F3),
    et le pas que tient chaque vitesse (pace, week_cost : les boutons des
    vitesses le disent quand il manque).
    tail : l'image de la semaine finie (Play._week_picture : un generateur
    et ce qu'on fait a sa fin), qui fait partie de la semaine ; on_week : ce
    que l'ecran fait ensuite, ENTRE DEUX SEMAINES, avant qu'un autre pas ne
    commence (Play._week_done : la pause qui vient seule, a l'arrivee d'une
    carte ou d'une famine ; 2026-12-08). Il peut arreter le temps
    (clock.paused) : aucun pas ne commence alors.
    LE TEMPS S'ARRETE SUR LA SEMAINE MONTREE (2026-12-09, sixieme tour, le
    testeur : Espace a la semaine 3, "En pause" a la semaine 4 et trois
    morts de plus ; la semaine commencee se finissait en pause, des
    secondes durant sur une grande partie). Le temps s'arrete au milieu
    d'une semaine (son pas ou son image) : elle se DEFAIT (_undo, la copie
    de son debut : tick_steps keep) ; l'ecran montrait la semaine d'avant,
    la partie y revient, et la semaine se refait a la reprise, la meme
    (sa copie est complete : un pas defait puis refait donne la meme partie,
    tests/test_moteur.py). Un ordre applique a la fin du pas (after) la
    rend definitive : elle se finit."""

    def __init__(self, state: GameState) -> None:
        self.state = state
        # Le generateur en cours : un pas (tick_steps) ou un travail (job).
        self.steps = None
        self._job_done = None
        self.due = 0.0
        self.step_ms = 0.0
        self.weeks_per_s = 0.0
        self._work = 0.0
        self._clock = 0.0
        self._done_in_window = 0
        # Le pas tenu par vitesse (semaines par seconde : PACE_WEEKS) et le
        # cout d'une semaine (ms, lisse).
        self.pace: dict = {}
        self.week_cost = 0.0
        # Les instants (le temps tourne a cette vitesse) ou les dernieres
        # semaines ont fini (PACE_WEEKS + 1 au plus), et cette vitesse.
        self._stamps: list = []
        self._stamp_speed = None
        self._run_t = 0.0
        # Le calcul de la derniere image (le reste de l'image : le dessin).
        self._frame_work = 0.0
        # Ce qui attend la fin du pas en cours (les ordres du joueur : after).
        self.waiting: list = []
        # Les travaux qui attendent la fin du pas (job), dans l'ordre.
        self.jobs: list = []
        # Les caches de la phase en cours, mis de cote entre deux images, et
        # la memoire des recherches des decisions propre a l'ecran.
        self._aside = None
        self._screen_memo: dict = {}
        # L'ecran, a la fin de chaque pas (None : rien ; Play._week_done).
        self.on_week = None
        # L'image de la semaine finie (None : aucune ; Play._week_picture) :
        # () -> (generateur, fin) ; elle se prend avant on_week.
        self.tail = None
        self._in_tail = False
        # La copie du debut de la semaine en cours (tick_steps keep), tant
        # qu'elle peut se defaire (_undo) ; ce que l'ecran fait apres (Play.
        # _week_undone) ; les semaines defaites (la fiche du moteur, les tests).
        self._keep: list = []
        self.on_undo = None
        self.undone = 0
        self._redo = False

    @property
    def busy(self) -> bool:
        """Un pas ou un travail est en cours ou attend (la partie n'est pas
        entre deux pas tranquilles)."""
        return self.steps is not None or bool(self.jobs)

    @property
    def in_step(self) -> bool:
        """Un pas est en cours (la partie est entre deux phases)."""
        return self.steps is not None and self._job_done is None

    def after(self, action) -> None:
        """Fait action() entre deux pas : tout de suite si rien n'est en
        cours, sinon a la fin du pas (un ordre du joueur ne s'applique jamais
        au milieu d'une semaine) et des travaux qui attendent. Le pas en cours
        se finit alors au budget du retard (budget), sans figer l'image."""
        if not self.busy:
            action()
        else:
            self.waiting.append(action)

    def job(self, steps, done=None) -> None:
        """Un travail entre deux pas, en morceaux comme un pas (steps : un
        generateur ; done(resultat) a la fin) : la sauvegarde (Play.persist).
        Aucun pas ne commence et aucun ordre ne s'applique avant sa fin : il
        lit une partie immobile. Le temps du jeu, lui, continue de compter
        (les pas dus attendent, RUNNER_MAX_DUE au plus)."""
        self.jobs.append((steps, done or (lambda _result: None)))

    def _set_aside(self) -> None:
        state = self.state
        self._aside = (
            tech.swap_tick_memo(None),
            decisions.swap_memo(self._screen_memo),
            tuple(getattr(state, name, None) for name in PHASE_MEMOS),
        )
        for name in PHASE_MEMOS:
            setattr(state, name, None)
        # L'ecran dessine au milieu d'une semaine (l'horloge a avance, la
        # collecte n'est peut-etre pas faite) : ce qu'il dit de l'avenir (la
        # prevision des vivres, les alertes, l'objectif) reste celui d'entre
        # deux semaines (bands.provisions, objectifs._memo ; 2026-12-08).
        state.__dict__["_mid_step"] = True

    def _bring_back(self) -> None:
        if self._aside is None:
            return
        self.state.__dict__.pop("_mid_step", None)
        tick_memo, memo, phase = self._aside
        self._aside = None
        tech.swap_tick_memo(tick_memo)
        self._screen_memo = decisions.swap_memo(memo)
        for name, value in zip(PHASE_MEMOS, phase):
            setattr(self.state, name, value)

    def _next(self):
        """Un morceau du generateur en cours : (encore ?, resultat)."""
        try:
            next(self.steps)
        except StopIteration as stop:
            return False, stop.value
        except BaseException:
            # Un travail qui casse (un pas, lui, se defait seul : tick_steps).
            self.steps, self._job_done = None, None
            raise
        return True, None

    def _start(self, started: bool, running: bool) -> bool:
        """Le prochain generateur : un travail, sinon un pas du ; False s'il
        n'y a rien a commencer a cette image."""
        if self.jobs:
            self.steps, self._job_done = self.jobs.pop(0)
            return True
        if started or not running or self.due < 1.0:
            return False
        self.due -= 1.0
        self._keep = []
        self.steps, self._job_done = tick_steps(self.state, self._keep), None
        return True

    def _measure_pace(self) -> None:
        """Le pas de la vitesse en cours (PACE_WEEKS) : les semaines faites
        d'affilee, par seconde ; deux au moins. La semaine en cours, deja deux
        fois plus longue que leur moyenne (une semaine bien plus chere : la
        jauge le dit sans attendre qu'elle finisse), compte pour ce qu'elle
        prend de plus ; en deca, le pas ne bouge pas entre deux semaines (une
        jauge qui tremblerait)."""
        stamps = self._stamps
        if len(stamps) < 3:
            return
        n = len(stamps) - 1
        span = stamps[-1] - stamps[0]
        late = (self._run_t - stamps[-1]) - 2.0 * span / n
        if late > 0:
            span += late
        if span > 0:
            self.pace[self._stamp_speed] = n / span

    def _end_piece(self, result) -> None:
        """Le generateur en cours est fini : un pas compte, un travail rend
        son resultat ; puis, si plus rien n'attend, les ordres (after). Apres
        un pas, les ordres, puis l'image de la semaine (tail), puis on_week."""
        done, tail = self._job_done, self._in_tail
        self.steps, self._job_done, self._in_tail = None, None, False
        if done is None:
            # Le moment d'entre deux semaines change : ce que l'ecran a garde
            # avant ne vaut plus au milieu du pas suivant (between).
            self.state.__dict__["_between"] = between(self.state) + 1
            self.step_ms = self._work * 1000.0
            self._work = 0.0
            self._done_in_window += 1
            if self._stamp_speed is not None:
                self._stamps = (self._stamps + [self._run_t])[-(PACE_WEEKS + 1):]
                self._measure_pace()
            cost = self.week_cost
            self.week_cost = self.step_ms if cost <= 0 else cost + WEEK_COST_SMOOTH * (self.step_ms - cost)
            if self._run_waiting():
                # Un ordre s'est applique a la semaine finie : elle ne se
                # defait plus (la copie d'avant l'effacerait).
                self._keep = []
            made = self.tail() if self.tail is not None else None
            if made is not None:
                # L'image de la semaine : la semaine finit avec elle.
                self.steps, self._job_done = made
                self._in_tail = True
                return
            self._week_over()
            return
        done(result)
        if tail:
            self._week_over()
            return
        self._run_waiting()

    def _week_over(self) -> None:
        """La semaine est finie et montree : elle ne se defait plus ; entre
        deux semaines, les ordres passes, l'ecran peut arreter le temps avant
        le pas suivant (on_week ; frame relit clock.paused)."""
        self._keep = []
        self._run_waiting()
        if self.on_week is not None:
            self.on_week()

    def settle(self) -> bool:
        """Le temps vient de s'arreter au milieu d'une semaine (son pas, ou
        son image sans ordre applique) : elle se defait TOUT DE SUITE, avant
        que l'ecran ne relise la partie (Play._frame ; frame le fait aussi).
        Rend True si elle s'est defaite."""
        if self.state.clock.paused and self._can_undo():
            self._undo()
            return True
        return False

    def _can_undo(self) -> bool:
        """Une semaine est commencee, et elle peut encore se defaire (son pas,
        ou son image sans ordre applique)."""
        return self.steps is not None and (self._job_done is None or (self._in_tail and bool(self._keep)))

    def rest(self) -> None:
        """LA PARTIE ENTRE DEUX SEMAINES, TOUT DE SUITE, le temps marche ou non
        (2026-12-25 : la touche « ca cloche » garde la partie que l'ecran
        montre ; cloche.py, Play.debug_text) : la semaine commencee se defait
        (elle se refera, la meme, des que le temps avance), ce qui ne se defait
        plus se finit. La pause et la vitesse ne changent pas."""
        if self._can_undo():
            self._undo()
        if self.busy:
            self.finish()

    def _undo(self) -> None:
        """LA SEMAINE COMMENCEE SE DEFAIT (le temps s'arrete au milieu : son
        pas ou son image ; frame). Le generateur se ferme (tick_steps : la
        memoire des savoirs de la semaine s'en va), la partie revient a la
        copie du debut (rien n'a change avant elle : la copie se fait en
        premier), les memoires de la phase et des recherches s'oublient ;
        puis l'ecran (on_undo) et les ordres qui attendaient la fin du pas."""
        self._bring_back()
        steps = self.steps
        self.steps, self._job_done, self._in_tail = None, None, False
        steps.close()
        if self._keep:
            # L'horloge reste le meme objet (l'ecran la tient), avec la pause
            # et la vitesse du joueur ; la date revient a celle du debut.
            live = self.state.clock
            paused, speed = live.paused, live.speed
            _restore(self.state, self._keep[0])
            live.__dict__.update(self.state.clock.__dict__)
            live.paused, live.speed = paused, speed
            self.state.clock = live
        self._keep = []
        for name in PHASE_MEMOS:
            setattr(self.state, name, None)
        decisions.forget()
        self._work = 0.0
        self.due, self._redo = 0.0, True
        self.undone += 1
        if self.on_undo is not None:
            self.on_undo()
        self._run_waiting()

    def finish(self) -> None:
        """Termine d'une traite le pas en cours et les travaux qui attendent
        (quitter la partie : elle n'est jamais lue a moitie faite), puis ce
        qui attendait (after). L'image se fige le temps du reste du pas :
        seulement au depart (Play.leave)."""
        self._bring_back()
        while self.busy:
            if self.steps is None:
                self._start(True, False)
                continue
            t = time.perf_counter()
            more, result = self._next()
            if self._job_done is None:
                self._work += time.perf_counter() - t
            if not more:
                self._end_piece(result)
        self._run_waiting()

    def _run_waiting(self) -> int:
        """Les ordres qui attendaient (after), dans l'ordre ; rend combien."""
        ran = 0
        while self.waiting and not self.busy:
            action = self.waiting.pop(0)
            action()
            ran += 1
        return ran

    def budget(self, dt: float, spent: float | None = None) -> float:
        """Le calcul permis a cette image (secondes). Le reste de l'image (le
        dessin) : spent, ce que l'image a deja coute (le temps passe apres
        lui, Play._advance_time) ; sinon la derniere image, dt moins son
        calcul. A l'heure, ce qu'il laisse sous RUNNER_FRAME_TARGET,
        entre RUNNER_BUDGET_FLOOR et RUNNER_BUDGET ; en retard (ou un ordre,
        un travail qui attend), ce qu'il laisse sous RUNNER_FRAME_TARGET
        (RUNNER_BUDGET_MAX au plus), mais jamais moins que RUNNER_SHARE de ce
        reste (RUNNER_SHARE_MAX au plus) ni que RUNNER_BUDGET_MIN : un dessin
        lourd n'arrete pas la partie."""
        rest = max(0.0, dt - self._frame_work) if spent is None else max(0.0, spent)
        if not self.busy or (self.due < 1.0 and not self.waiting and not self.jobs):
            return max(RUNNER_BUDGET_FLOOR, min(RUNNER_BUDGET, RUNNER_FRAME_TARGET - rest))
        return max(
            RUNNER_BUDGET_MIN,
            min(RUNNER_BUDGET_MAX, RUNNER_FRAME_TARGET - rest),
            min(RUNNER_SHARE_MAX, RUNNER_SHARE * rest),
        )

    def frame(self, dt: float, hold: bool = False, spent: float | None = None) -> int:
        """Une image : la vitesse ajoute des pas dus ; on calcule jusqu'au
        budget (un pas commence au plus par image ; les travaux, eux, passent
        avant). hold (le menu Echap ouvert, le peuple du joueur disparu) : le
        pas en cours se termine, aucun autre ne commence. Le temps arrete
        (clock.paused) au milieu d'une semaine (son pas ou son image) : elle
        se defait (_undo). Rend les pas finis."""
        state = self.state
        self.settle()
        running = not hold and not state.clock.paused and not state.player_dead
        if running:
            if self._redo:
                # La semaine defaite etait due : elle se refait tout de suite.
                self.due, self._redo = max(self.due, 1.0), False
            self.due = min(RUNNER_MAX_DUE, self.due + dt * state.clock.ticks_per_second())
        elif self.steps is None and not self.jobs:
            self.due = 0.0
        speed = state.clock.speed
        if running:
            if self._stamp_speed != speed:
                self._stamps, self._stamp_speed, self._run_t = [], speed, 0.0
            self._run_t += dt
            self._measure_pace()
        else:
            self._stamps, self._stamp_speed = [], None
        self._clock += dt
        if self._clock >= 1.0:
            self.weeks_per_s = self._done_in_window / self._clock
            self._clock, self._done_in_window = 0.0, 0
        budget = self.budget(dt, spent)
        start = time.perf_counter()
        finished = 0
        started = False
        # Les caches de la phase reviennent pour toute l'image (un seul
        # echange par image, pas un par morceau) et repartent a la fin.
        self._bring_back()
        try:
            while True:
                if self.steps is None:
                    if not self._start(started, running):
                        break
                    started = started or self._job_done is None
                t = time.perf_counter()
                more, result = self._next()
                if self._job_done is None:
                    self._work += time.perf_counter() - t
                if not more:
                    if self._job_done is None:
                        finished += 1
                    self._end_piece(result)
                    running = not hold and not state.clock.paused and not state.player_dead
                if time.perf_counter() - start >= budget:
                    break
        finally:
            if self.in_step:
                self._set_aside()
        self._frame_work = time.perf_counter() - start
        return finished


def consume_ticks(
    state: GameState,
    acc: float,
    dt: float,
    max_per_frame: int = 1,
    max_acc: float = 2.0,
) -> float:
    if state.clock.paused or state.player_dead:
        return 0.0
    acc += dt * state.clock.ticks_per_second()
    if acc > max_acc:
        acc = max_acc
    ran = 0
    while acc >= 1.0 and ran < max_per_frame:
        tick(state)
        acc -= 1.0
        ran += 1
        if state.clock.paused or state.player_dead:
            break
    return acc
