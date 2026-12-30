"""CE QUI ATTEND LE JOUEUR (2026-11-19, la critique des interfaces : "le
debut ne dit pas quoi faire", "l'essentiel se noie").

Deux choses, lues dans la partie sans la changer (comme le tutoriel :
l'ecran les montre, elles ne se sauvent pas, ne passent pas par
commands.py ; render_objectifs.py les dessine, a gauche) :

  LE CHEMIN DU PREMIER VILLAGE (chemin) : tant que le peuple n'a pas de
    village, ses quatre etapes, avec ce qui manque a chacune, en mots et en
    chiffres (le savoir des campements ; Premieres semailles et ses
    conditions : le peuple, les hivers, les cereales sauvages ; un campement
    sur une terre a cultiver ; la fondation). Le premier village vient vers
    l'an 10 chez l'IA ; ses trois parties neuves du 13 novembre s'etaient
    arretees a l'an 1 a 3, faute de savoir ce qu'on cherchait.

  LES ALERTES (alertes) : ce qui menace et demande un geste, le plus grave
    d'abord : une bande qui a faim, un village en disette ou assiege ou qui
    s'agite, un clan pret a partir, la solde impayee, une guerre declaree.
    Chacune dit ou cliquer (son "action" : les choix des panneaux,
    Play.side_click, partie_ecrans.py).

  LES VIVRES DITS UNE FOIS (band_food, food_state ; 2026-12-04) : la
    prevision de bands.provisions en mots, pour la jauge des vivres et de la
    collecte de la fiche d'une bande, sa place fixe, l'alerte et la bulle
    des vivres de la barre du haut : le meme nombre de semaines partout.

N'importe pas pygame. Tout se garde tant que rien ne change (_stamp : la
semaine, les bandes, les gens et les vivres du peuple, les gens du monde ;
rangees sur la partie elle-meme, jamais selon une adresse).
"""

from __future__ import annotations

from src.kora import annees, arbre, arbre_lu, francais, learning, places, points, sites, tech, villages
from src.kora import chiefs, diplo, guerre, money, siege, situations
from src.kora import decisions, events, goods, grain, population, systems, troupes
from src.kora.bands import (
    FORAGE_RADIUS, LEAN_HORIZON, costs_of, emptied, food_verdict, food_warning, forage_hexes, forecast, forecast_rev, margin_weeks, provisions,
    short_now, roads_of, stock_max, stock_sense, tight_later, unit_word,
)
from src.kora import bands as _bands
from src.kora.path import astar_steps, search_limits
from src.kora.world import hex_distance_wrapped
from src.kora.gamestate import between, held_hit, log_of, screen_held, shown_between_weeks
from src.kora.sim import band_hunger, famine_recent, hunger_line
from src.kora.log import season_fr
from src.kora.types import Season
from src.kora.vision import is_explored

# Les savoirs du chemin (tech.py) : les campements, les semailles.
CAMP_TECH = "huttes"
VILLAGE_TECH = "semis"
# Le grand tournant qui permet le village (tech "villages") : il vient apres
# les semailles.
SETTLE_TECH = "sedentarite"
# Au plus tant d'alertes a la fois (les plus graves).
MAX_ALERTS = 3
GRAVITY = {"danger": 0, "alerte": 1, "info": 2}


def _memo(state, key: str, stamp, make):
    """Ce que l'ecran dit, garde tant que stamp ne change pas. AU MILIEU
    D'UNE SEMAINE (state "_mid_step" : sim.TickRunner, l'ecran dessine entre
    deux morceaux de la semaine), la valeur d'entre deux semaines reste : une
    alerte, une fiche ou la barre faites a mi-semaine (l'horloge avancee, la
    collecte pas faite) se contredisaient dans la meme image (2026-12-08)."""
    box = state.__dict__.setdefault("_objectifs", {})
    hit = box.get(key)
    now = between(state)
    if state.__dict__.get("_mid_step"):
        # Seulement ce qui a ete pris juste avant ce pas (gamestate.between).
        if hit is not None and hit[2] == now:
            return hit[1]
        return make()
    if screen_held(state):
        # L'image de la semaine se prend en morceaux : la valeur d'avant,
        # jusqu'a la fin (gamestate.hold_screen).
        frozen = held_hit(state, "_objectifs", key)
        if frozen is not None:
            return frozen[1]
    if hit is not None and hit[0] == stamp:
        value = hit[1]
    else:
        value = make()
    box[key] = (stamp, value, now)
    return value


def _stamp(state, tribe) -> tuple:
    """_base_stamp, et les numeros du plan d'hiver et des previsions de
    l'ecran : ce que l'alerte et la barre des vivres lisent en plus."""
    # Le plan d'hiver se fait en morceaux (situations.plan_steps) et les
    # previsions entre deux images (bands.SCREEN_FORECASTS) : leurs numeros,
    # pour que l'alerte change quand ils sont prets.
    return _base_stamp(state, tribe) + (situations.plan_rev(state), forecast_rev(state))


def _base_stamp(state, tribe) -> tuple:
    """Ce qui change ce que l'objectif et les alertes disent. LES GENS ET LES
    VIVRES Y SONT (2026-12-04, le testeur : "Peuple 120 : 56 sur 120" quand la
    barre disait 54 gens ; la semaine se fait par morceaux, l'ecran dessine
    entre deux : la fiche gardee a mi-semaine, avant les morts ou les
    naissances du mois, restait fausse jusqu'a la semaine suivante, ou pour
    toujours en pause, jusqu'a une action qui changeait le nombre de bandes).
    Toutes les bandes du monde : les peuples nes du votre comptent."""
    mine = people = 0
    food = 0.0
    world_pop = 0
    # Les marches de vos bandes : un ordre donne en pause change la prevision
    # des vivres (bands.route_of), donc l'alerte et la barre (2026-12-08).
    roads = []
    for b in state.bands.values():
        world_pop += b.population
        if b.tribe_id == state.viewer:
            mine += 1
            people += b.population
            food += b.stock
            roads.append((b.id, len(b.path), b.path[-1] if b.path else None))
    return (
        state.tick_count,
        state.viewer,
        tribe.learning,
        len(tribe.knowledge),
        len(state.sites),
        mine,
        people,
        round(food, 3),
        world_pop,
        tuple(roads),
    )


# --- le chemin du premier village ------------------------------------------------------


def _tech_detail(state, tribe, tid: str) -> list[tuple[str, bool]]:
    """Ce qu'il faut encore pour un savoir : (ligne, faite)."""
    t = tech.TECHS.get(tid)
    if t is None:
        return []
    if arbre.allume(state):
        # L'arbre pousse tout seul : les gestes qui le donnent, ou l'on en est.
        savoir = arbre_lu.ancien(state, tribe.id, tid)
        # Un geste dit ou l'on en est (jamais « 100 % » de ce qui manque encore) ; le vecu (« 1 hiver traverse : 0 sur 1 ») le dit deja.
        return [(mot if " : " in mot else mot[:1].upper() + mot[1:] + " : connu" if ok else f"{mot[:1].upper() + mot[1:] if ' : ' in mot else f'À apprendre : {mot}'} ({min(99, round(100 * a))} %)", ok) for mot, ok, a in savoir.besoins] if savoir is not None else []
    status = learning.status(state, tribe.id, tid)
    if status == "en_cours":
        weeks = learning.weeks_left(state, tribe.id, tid)
        return [(f"À l'étude : encore {weeks} semaine{'s' if weeks > 1 else ''}", True)]
    if status == "disponible":
        return [("Possible : choisissez-le (Savoirs, T)", True)]
    out = []
    missing = tech.missing_prereqs(tribe, t)
    if missing:
        names = ", ".join(m.name for m in missing)
        out.append((f"D'abord : {names}", False))
    eased = bool(learning._neighbors_know(state, tribe.id, tid))
    for cond in t.conds:
        have, need, label = learning.cond_progress(state, tribe, cond, eased)
        # Le compte d'abord (la colonne est etroite), puis ce qu'il compte :
        # "vos 54 gens" est le nombre de la barre du haut (2026-12-04) ; une
        # condition remplie le dit ("atteint, vous êtes 46", "fait" :
        # 2026-12-08, "Un peuple de 30" ne disait pas qu'il l'etait).
        out.append((learning.shown_progress(cond, have, need, label, " : "), have >= need))
    return out


def _good_camp(state, tid: int):
    """Un campement du peuple avec de la terre a cultiver autour (la meme
    regle que la fondation : villages.found_block, villages.farmland_near)."""
    for camp in sorted(sites.of_tribe(state, tid, "camp"), key=lambda s: s.id):
        if villages.farmland_near(state, tid, camp):
            return camp
    return None


# Jusqu'ou chercher la terre a cultiver connue la plus proche (en lieues).
LAND_LOOK = 24


def farmland_spot(state, tid: int, band):
    """OU EST "UNE TERRE A CULTIVER" (2026-12-04, le testeur : rien ne la
    montrait, l'etape disait "survolez la carte" et la fiche d'un lieu ne le
    disait pas) : (lieu, distance en lieues, cap en mots) de la plus proche
    que le peuple connait, autour de la bande ; distance 0 : la bande y est
    deja (un campement ici suffirait : villages.farmland_near). None : aucune
    a LAND_LOOK lieues."""
    world = state.world
    if villages.farmland_near(state, tid, band):
        # La terre elle-meme (sa fiche dit "Terre a cultiver"), la plus proche.
        near = min(
            (points.lieux(world, band, h), h.q, h.r, h) for h in points.around(world, band, villages.FIELD_RADIUS)
            if villages.fertility(state, tid, h) > villages.GOOD_FIELD
        )
        return near[3], 0, ""
    best = None
    for h in points.around(world, band, LAND_LOOK):
        if not is_explored(state, h, tid) or villages.fertility(state, tid, h) <= villages.GOOD_FIELD:
            continue
        d = points.lieux(world, band, h)
        if best is None or (d, h.q, h.r) < best[:3]:
            best = (d, h.q, h.r, h)
    if best is None:
        return None
    # Un campement a FIELD_RADIUS lieues de la terre suffit : on la montre.
    return best[3], max(1, best[0]), francais.au_cap(points.heading8(world, band, best[3]))


def chemin(state) -> dict | None:
    """Le chemin du premier village, ou None (le peuple a son village, ou
    n'est plus). {"title", "steps": [{"title", "done", "lines"}], "current"}."""
    tribe = state.tribes.get(state.viewer)
    if tribe is None:
        return None
    # Sans les numeros du plan et des previsions : il ne les lit pas
    # (2026-12-10 : chaque prevision refaite apres un ordre le refaisait).
    return _memo(state, "chemin", _base_stamp(state, tribe), lambda: _remember(state, tribe, _chemin(state, tribe)))


# UNE ETAPE QUI SE DECOCHE LE DIT (2026-12-08, cinquieme tour, un testeur :
# la fuite devant l'orage decochait l'etape 3, « Un campement sur une terre a
# cultiver », sans un mot ; un campement se leve quand sa bande le quitte).
# Le chemin se souvient de ses etapes faites (sur la partie, pas sauve, hors
# de la memoire des alertes que chaque ordre efface) ; une etape faite qui ne
# l'est plus porte "lost" (ce qui l'a defaite, quand, que faire), dit sous
# son titre, et une nouvelle (take_news, partie.Play) le dit une fois.
PATH_SEEN = "_chemin_vu"


def _remember(state, tribe, path):
    if path is None:
        return path
    box = state.__dict__.setdefault(PATH_SEEN, {}).setdefault(tribe.id, {"done": {}, "lost": {}, "news": []})
    for i, step in enumerate(path["steps"]):
        if step["done"]:
            box["done"][i] = step.get("keep")
            box["lost"].pop(i, None)
            continue
        if i in box["done"]:
            short, why, where = _why_lost(state, tribe, i, step, box["done"].pop(i))
            box["lost"][i] = (short, why)
            box["news"].append((f"Le chemin du premier village : l'étape {i + 1} est à refaire. {why}", where))
        if i in box["lost"]:
            step["lost"] = box["lost"][i]
    return path


def _why_lost(state, tribe, i: int, step: dict, keep) -> tuple[str, str, object]:
    """Ce qui a defait l'etape (ses donnees d'alors, keep) : (en bref, pour
    la colonne : quelques mots, sans date, que la colonne pose apres
    l'etiquette « À refaire » et son icone (2026-12-09, sixieme tour, le
    joueur : « pas des paves », lisible d'un coup d'oeil) ; en entier, avec
    la date, pour la nouvelle et la bulle ; le lieu)."""
    when = f"an {state.clock.year}, semaine {state.clock.week}"
    if i == 2 and keep:
        site = state.sites.get(keep["id"])
        hex_ = keep["hex"]
        # Ce que le journal dit de CE campement, la derniere fois (2026-12-08,
        # joue : « Lever le camp » ecrit « Campement abandonné », et l'etape
        # disait « tombé en ruine »). Chaque fin de campement a sa ligne
        # (sites.py) ; sans ligne, on ne devine pas.
        said = next((e.text for e in reversed(tribe_log_tail(state, tribe.id))
                     if e.hex == hex_ and e.text.startswith(CAMP_ENDS)), "")
        if site is not None and site.kind == "camp":
            short, why = "terre plus cultivable", "La terre autour du campement ne se cultive plus"
        elif said.startswith("Campement abandonné"):
            short, why = "vous avez levé le camp", "Vous avez levé vous-même le campement près de la terre à cultiver"
        elif said.startswith("Campement levé"):
            short = "campement levé"
            why = ("Le campement près de la terre à cultiver a été levé : un campement se lève quand sa bande le quitte"
                   + (" (sa réserve y reste en cache)" if site is not None and site.kind == "cache" else ""))
        elif said.startswith("Un campement oublié"):
            short, why = "campement en ruine", "Le campement près de la terre à cultiver est tombé en ruine (personne n'y revenait)"
        else:
            short, why = "campement disparu", "Le campement près de la terre à cultiver n'est plus là"
        return (short, f"{why} ({when}). Posez-en un autre : Camper [C] sur une terre à cultiver.", hex_)
    return ("", f"{step['title']} : elle était faite, elle ne l'est plus ({when}).", None)


# Les lignes du journal qui finissent un campement (sites.py : abandon, la
# bande partie, l'oubli).
CAMP_ENDS = ("Campement abandonné", "Campement levé", "Un campement oublié")


def tribe_log_tail(state, tid: int, n: int = 40) -> list:
    """Les dernieres lignes du journal du peuple (pour dire ce qui vient
    d'arriver)."""
    return list(log_of(state, tid).entries[-n:])


def take_news(state) -> list:
    """Les nouvelles du chemin pas encore dites (une etape defaite) : [(texte,
    lieu)] ; une fois prises, elles ne reviennent pas."""
    tribe = state.tribes.get(state.viewer)
    box = (state.__dict__.get(PATH_SEEN) or {}).get(tribe.id) if tribe is not None else None
    if not box or not box["news"]:
        return []
    out, box["news"] = box["news"], []
    return out


def _ou_en_est(state, tribe, tid: str) -> str:
    """« : 84 % », apres l'etape : la meme barre que dans l'arbre (le quatrieme joueur neuf : l'objectif ne disait ni les 84 % ni quoi faire)."""
    savoir = arbre_lu.ancien(state, tribe.id, tid)
    reste = [x for _m, ok, x in savoir.besoins if not ok] if savoir is not None else []
    return f" : {min(99, round(100 * min(reste)))} %" if reste else ""


def _chemin(state, tribe) -> dict | None:
    tid = tribe.id
    if sites.of_tribe(state, tid, "village"):
        return None
    mine = [b for b in state.bands.values() if b.tribe_id == tid and b.population > 0 and not b.village and b.kind != "armee"]
    if not mine:
        return None
    know = tech.bonuses(tribe)
    steps = []
    # 1. Camper : le savoir des campements.
    camp_ok = know.camps > 0
    steps.append({
        "title": f"Savoir camper{'' if camp_ok else _ou_en_est(state, tribe, CAMP_TECH)}" if arbre.allume(state) else f"Savoir camper ({tech.TECHS[CAMP_TECH].name})",
        "done": camp_ok,
        "lines": [] if camp_ok else _tech_detail(state, tribe, CAMP_TECH),
        "tech": CAMP_TECH,
    })
    # 2. Premieres semailles, puis la sedentarite. LES SEMAILLES APPRISES,
    # L'ETAPE LE DIT (2026-12-20, en jouant sa partie : « Savoir appris :
    # Premières semailles » a l'ecran, et l'etape disait encore « Apprendre
    # Premières semailles » ; seul le grand tournant permet le village).
    sow_ok = know.villages > 0
    want = SETTLE_TECH if VILLAGE_TECH in tribe.knowledge else VILLAGE_TECH
    name = tech.TECHS[want].name
    pousse = arbre_lu.BUTS[want]  # l'arbre pousse : rien ne s'adopte ni ne s'apprend
    steps.append({
        "title": f"{pousse}{'' if sow_ok else _ou_en_est(state, tribe, want)}" if arbre.allume(state) else f"Adopter {name[:1].lower()}{name[1:]}" if want == SETTLE_TECH else f"Apprendre {name}",
        "done": sow_ok,
        "lines": [] if sow_ok else _tech_detail(state, tribe, want),
        "tech": want,
    })
    # 3. Un campement sur une terre a cultiver. L'etape MONTRE la terre
    # (2026-12-04, le testeur : les etapes 3 et 4 ne reagissaient ni au clic
    # ni au survol, et rien ne disait ou etait "une terre a cultiver") : la plus
    # proche que le peuple connait, un clic y mene la camera et epingle la
    # fiche du lieu, qui dit "Terre a cultiver" (sim.inspect_lines).
    camp = _good_camp(state, tid)
    chief = chiefs.chief_band(state, tid)
    lead = chief if chief is not None and any(b is chief for b in mine) else max(mine, key=lambda b: (b.population, -b.id))
    spot = farmland_spot(state, tid, lead) if camp is None else None
    action = ""
    if camp is not None:
        lines = []
        action = f"place:{camp.hex.q}:{camp.hex.r}"
    else:
        if spot is None:
            where = ("Aucune connue à moins de 24 lieues : explorez les vallées et les plaines", False)
        elif spot[1] == 0:
            where = (f"Ici même : {unit_word(state, lead)[0]} est près d'une terre à cultiver (clic : la voir)", False)
        else:
            where = (f"La plus proche que vous connaissez : à {francais.lieues(spot[1])} {spot[2]} (clic : la voir)", False)
        if spot is not None:
            action = f"place:{spot[0].q}:{spot[0].r}"
        lines = [where]
        lines.append(("Après le savoir des campements : Camper [C] sur la fiche de la bande", False) if not camp_ok
                     else ("Posez-y un campement : Camper [C] sur la fiche de la bande", False))
    steps.append({
        "title": "Un campement sur une terre à cultiver", "done": camp is not None, "lines": lines, "action": action,
        "keep": {"id": camp.id, "hex": camp.hex} if camp is not None else None,
        "tip": "Une terre à cultiver : une vallée, une plaine, une côte, une savane... à 3 lieues au plus du campement (la fiche d'un lieu le dit au survol). Les forêts se cultivent une fois défrichées.",
    })
    # 4. Fonder. Un clic montre la bande qui fondera (ou le campement).
    biggest = max(mine, key=lambda b: (b.population, -b.id))
    lines = []
    action = f"tribe_see:{biggest.id}"
    if camp is not None:
        here = [b for b in mine if sites.own_site_at(state, b) is camp]
        if not here:
            lines.append(("Amenez une bande sur ce campement (clic : le voir)", False))
            action = f"place:{camp.hex.q}:{camp.hex.r}"
        else:
            best = max(here, key=lambda b: (b.population, -b.id))
            action = f"tribe_see:{best.id}"
            if best.population < villages.MIN_FOUND_POP:
                lines.append((f"Il faut {villages.MIN_FOUND_POP} personnes dans la bande (elle en compte {best.population})", False))
            elif not sow_ok:
                lines.append(("Après la sédentarité : Village [V] sur la fiche de la bande", False))
            else:
                # « Tout est prêt : Village [V] » : il a appuye sur V avec une autre bande en main (le onzieme joueur neuf, 2026-12-30).
                lines.append(("Tout est prêt : cliquez ici pour choisir la bande, puis Village [V]", True))
    elif biggest.population < villages.MIN_FOUND_POP:
        lines.append((f"Une bande de {villages.MIN_FOUND_POP} personnes au moins (la plus grande : {biggest.population})", False))
    else:
        lines.append(("Les étapes 1 à 3 faites : Village [V] sur la fiche de la bande, sur ce campement", False))
    steps.append({
        "title": "Fonder le village [V]", "done": False, "lines": lines, "action": action,
        "tip": f"Une bande de {villages.MIN_FOUND_POP} personnes au moins, sur un de vos campements près d'une terre à cultiver, avec la sédentarité : le bouton Village [V] de sa fiche s'allume.",
    })
    current = next((i for i, s in enumerate(steps) if not s["done"]), len(steps) - 1)
    return {"title": "Le chemin du premier village", "steps": steps, "current": current}


def goal_tech(state) -> str | None:
    """LE SAVOIR QUE L'OBJECTIF DEMANDE (2026-12-03, le testeur : "Savoir
    camper (Huttes et campements)" etait hors de l'ecran a l'ouverture de
    l'arbre, la fiche montrait Chasse a l'epieu) : celui de l'etape en cours
    du chemin du premier village, s'il n'est pas encore su ; sinon None.
    L'arbre s'ouvre dessus (render_tech.focus_cam) et la fiche le montre
    (learning.shown), quand aucun savoir n'est a l'etude."""
    goal = chemin(state)
    if goal is None:
        return None
    step = goal["steps"][goal["current"]]
    tid = step.get("tech")
    if step["done"] or tid not in tech.TECHS:
        return None
    tribe = state.tribes.get(state.viewer)
    if tribe is None or tid in tribe.knowledge:
        return None
    return tid


# --- la recherche qui attend (2026-12-08, deuxieme tour) -----------------------------------
# Le testeur : un savoir fini, la recherche s'arretait sans rien dire (seul le
# bouton "Choisir un savoir" de la barre s'allumait) et le peuple perdait des
# dizaines de semaines de points. Elle s'est dite ensuite a quatre endroits
# (l'alerte, la nouvelle, l'onglet, le bouton) ; depuis le 2026-12-20, une
# chose, un endroit : le bouton « Choisir un savoir » de la barre, allume tant
# que rien n'est choisi, et sa bulle (next_line).

# Les savoirs possibles nommes dans cette bulle.
NEXT_TECHS = 3


def research_idle(state, tid: int | None = None) -> bool:
    """Le peuple n'etudie rien alors qu'un savoir peut l'etre."""
    tid = state.viewer if tid is None else tid
    tribe = state.tribes.get(tid)
    if tribe is None:
        return False
    if tribe.learning and tribe.learning in tech.TECHS and tribe.learning not in tribe.knowledge:
        return False
    return bool(_available(state, tid))


def _available(state, tid: int) -> list[str]:
    """learning.available, GARDE (2026-12-10 : l'alerte, la barre des vivres
    et sa phrase le lisaient chacune, 4 a 5 ms la fois, a chaque prevision
    refaite apres un ordre en pause) ; une copie (next_techs la trie)."""
    tribe = state.tribes.get(tid)
    if tribe is None:
        return learning.available(state, tid)
    return list(_memo(state, f"savoirs:{tid}", _base_stamp(state, tribe), lambda: learning.available(state, tid)))


def next_techs(state, tid: int | None = None, n: int = NEXT_TECHS) -> list[str]:
    """Les savoirs qu'on peut apprendre maintenant, les n premiers : celui
    du chemin du premier village d'abord, puis ceux qui y menent (Cueillette
    avant Premieres semailles), puis les moins chers."""
    tid = state.viewer if tid is None else tid
    if tid not in state.tribes:
        return []
    goal = goal_tech(state) if tid == state.viewer else None
    leads: set = set()
    todo = list(tech.TECHS[goal].prereqs) if goal in tech.TECHS else []
    while todo:
        t = todo.pop()
        if t in tech.TECHS and t not in leads:
            leads.add(t)
            todo.extend(tech.TECHS[t].prereqs)
    ids = _available(state, tid)
    ids.sort(key=lambda t: (0 if t == goal else 1 if t in leads else 2, tech.TECHS[t].cost, tech.TECHS[t].name))
    return ids[:n]


def next_line(state, tid: int | None = None) -> str:
    """"Possibles maintenant : A, B ou C (et 4 autres)." ; "" s'il n'y en a pas."""
    tid = state.viewer if tid is None else tid
    shown = next_techs(state, tid)
    if not shown:
        return ""
    names = [tech.TECHS[t].name for t in shown]
    text = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " ou " + names[-1]
    more = len(_available(state, tid)) - len(shown)
    return f"Possibles maintenant : {text}" + (f" (et {more} autre{'s' if more > 1 else ''})." if more > 0 else ".")


# --- les alertes -------------------------------------------------------------------------


def treasury_alert(state) -> bool:
    """La solde ou les gages ne sont pas payes (l'onglet Tresor s'allume)."""
    tribe = state.tribes.get(state.viewer)
    if tribe is None or not money.has_money(state, state.viewer):
        return False
    b = money.budget(tribe)
    return "impayee" in (b.get("etat_solde"), b.get("etat_gages"))


# On vous a declare la guerre depuis moins de WAR_NEWS semaines : l'onglet
# respire.
WAR_NEWS = 8


def war_news(state) -> list[int]:
    """Les peuples qui vous ont declare la guerre depuis moins de WAR_NEWS
    semaines, le dernier d'abord."""
    me = state.viewer
    found = []
    for enemy in guerre.wars_of(state, me):
        pact = next((p for p in diplo.pacts_between(state, me, enemy) if p.kind == guerre.WAR), None)
        if pact is not None and pact.payer != me and state.tick_count - pact.since <= WAR_NEWS:
            found.append((-pact.since, enemy))
    return [enemy for _since, enemy in sorted(found)]


def wars_alert(state) -> bool:
    return bool(war_news(state))


# Les semaines ou une famine finie garde son alerte (ses morts) : 2,6 s a la
# vitesse 5 (2026-12-20, le testeur 2 de la 0.37 : « Ilsen meurt de faim »
# passait en quelques secondes ; 37 morts trouves au Journal).
DEAD_TOLD = 26
FED_AGAIN = "La faim a tué ces derniers mois. La collecte nourrit de nouveau tout le monde."


def starved_lately(state, band) -> bool:
    dead, ago = population.famine_dead(band, state.tick_count)
    return dead > 0 and ago <= DEAD_TOLD


def starved(state, band, text: str, who: str) -> str:
    """LES MORTS DE FAIM DANS L'ALERTE (2026-12-20, le testeur 1 de la 0.37 : a
    la vitesse 5, son peuple passait de 353 a 318, et rien ne disait combien
    de morts : la nouvelle « Famine : 5 morts » etait partie au Journal) :
    « Le clan de Diar : 5 morts de faim », le compte d'un an
    (population.famine_dead) ; personne encore : text."""
    dead, _ago = population.famine_dead(band, state.tick_count)
    if dead <= 0:
        return text
    gone = population.famine_gone(band, state.tick_count)
    return f"{who} : {francais.nombre(dead, 'mort')} de faim" + (f", {francais.nombre(gone, 'parti')}" if gone else "")


def alertes(state) -> list[dict]:
    """[{key, text, tone ("danger", "alerte"), icon, action}] : les plus
    graves d'abord, MAX_ALERTS au plus (le compte entier : "more")."""
    tribe = state.tribes.get(state.viewer)
    if tribe is None:
        return []
    return _memo(state, "alertes", _stamp(state, tribe), lambda: _alertes(state, tribe))


# --- les vivres : ce qui est vrai pour CE joueur, MAINTENANT (2026-12-02) ---------------
# Le testeur : la fiche des vivres de la barre conseillait "achetez du grain"
# a un peuple sans village ni commerce, et disait "la faim est la" quand la
# collecte nourrissait tout le monde. food_state dit la vraie situation
# (qui a faim, qui va manquer et quand) et ne conseille que les gestes
# possibles : acheter du grain seulement s'il a un village, un tresor et un
# vendeur ; rationner seulement s'il a un village ; scinder seulement une
# bande qui le peut.


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def village_tips(state, tid: int) -> list[str]:
    """Les gestes POSSIBLES contre la faim d'un village : rationner si la
    decision se prend (pas deja en rationnement), acheter du grain s'il y a
    un tresor et un vendeur (2026-12-03 : "rationnez" se disait meme en
    plein rationnement ; le panneau Tribu disait "rationnez, achetez")."""
    tips = []
    if decisions.status(state, tid, "rationner")[0] == "possible":
        tips.append("rationnez (Décisions)")
    if decisions.grain_possible(state, tid):
        tips.append("achetez du grain (fiche du village)")
    return tips


def food_state(state, tid: int) -> dict:
    """{"tone": "mauvais" | "alerte" | "info" | "bon", "text": la phrase de la
    bande la plus menacee, "rows": [(une ligne par bande ou village : sa
    reserve et ce qu'en dit la prevision, son ton)], "danger": le nombre de
    bandes et de villages menaces} : la barre du haut (la couleur des vivres,
    leur pastille, leur bulle). LE TOTAL TROMPE (2026-12-08, le testeur : 923
    vivres dans la barre pendant qu'un clan mourait de faim, 17 morts) : la
    barre dit la bande la plus menacee d'abord, puis chacune. La MEME
    prevision que la fiche de chaque bande et que la colonne de gauche
    (band_food, bands.provisions)."""
    tribe = state.tribes.get(tid)
    stamp = _stamp(state, tribe) if tribe is not None else (state.tick_count, tid)
    return _memo(state, f"vivres:{tid}", stamp, lambda: _food_state(state, tid))


# Les bandes en danger que nomme la bulle courte des vivres (food_account).
SHORT_FOOD = 2


def food_account(state, tid: int, rows_max: int = 8) -> dict:
    """LES VIVRES DE LA BARRE DU HAUT, LEUR POINTE ET LEUR BULLE (2026-12-12,
    tour 8 ter, le testeur B) :
      - LE NOMBRE COMPTE LES CAMPEMENTS ET LES CACHES (« 178 de vivres mis au
        campement », la barre passait de 566 a 388 : Deposer ne fait que
        deplacer des vivres) : "value", les reserves des bandes ("bands") et
        celles des lieux ("kept") ;
      - LA POINTE (bands.stock_sense) : ou la prevision mene tout cela d'ici
        un mois (bands.AHEAD_WEEKS ; ce que chaque bande aura, et ce qui lui
        restera de sa part du lieu : bands.provisions "larder_ahead" ; un
        lieu ou personne ne mange se gate) ; "sense". Jamais verte a cote
        d'une famine sans dire pourquoi (« 777 ▲ » vert, 9 morts annonces) :
        "warn", la pointe prend la couleur du danger ("warn_tone" : celle de
        la bande la plus menacee, orange pour une faim encore loin), et la
        ligne d'un mois dit « mais N morts annoncés » ;
      - LA BULLE ("rows", (texte, ton)) : chaque bande et chaque village sur
        une ligne (food_state), sous une bande menacee ses morts et son geste
        (le testeur A : un seul conseil, rien sur la pire), le mois qui vient,
        le total. rows_max : les lignes des bandes au plus."""
    mine = [b for b in state.bands.values() if b.tribe_id == tid]
    pop = sum(b.population for b in mine)
    stock = sum(b.stock for b in mine)
    spots = [s for s in state.sites.values() if s.tribe_id == tid and s.kind in ("camp", "cache") and s.store >= 1]
    kept = sum(s.store for s in spots)
    ahead, held, dead = 0.0, {}, 0
    for b in mine:
        prov = provisions(state, b) if not b.village and b.kind != "armee" and b.population > 0 else None
        ahead += b.stock if prov is None else _bands.stock_ahead(prov)
        if prov is None:
            continue
        if not prov.get("walk") and prov.get("larder_kind") in ("camp", "cache"):
            held[prov["larder_site"]] = held.get(prov["larder_site"], 0.0) + prov.get("larder_ahead", 0)
        view = band_food(state, b)
        if view is not None and view["verdict"] in ("faim", "vide", "juste", "loin") and not view.get("waits"):
            dead += prov.get("dead", 0)
    for site in spots:
        ahead += held[site.id] if site.id in held else site.store * sites.keep_rate(state, site) ** _bands.AHEAD_WEEKS
    now = stock + kept
    sense = stock_sense({"stock": now, "ahead": ahead, "need": float(pop)})
    food = food_state(state, tid)
    danger = food["tone"] in ("mauvais", "alerte")
    rows = food.get("rows") or []
    said = food.get("said") or [""] * len(rows)
    blocks = []
    for (text, tone), more in zip(rows, said):
        block = [(text, tone)]
        if more:
            block.append((f"    {more}", "mauvais" if tone == "mauvais" else "alerte"))
        blocks.append(block)
    if danger and not any(said) and any(" : " in t and ("disette" in t or "meurent de faim" in t) for t, _tone in rows):
        # Un village en disette : ce qui se fait au village.
        tips = village_tips(state, tid)
        if tips:
            blocks.append([(f"Conseil : {' ou '.join(tips)}", "conseil")])
    lines = []
    for k, block in enumerate(blocks):
        if len(lines) + len(block) > rows_max:
            left = len(blocks) - k
            lines.append((f"et {left} autre{'s' if left > 1 else ''}", "total"))
            break
        lines += block
    if not rows:
        lines.append((food["text"], food["tone"]))
    word = {1: "en hausse", -1: "en baisse"}.get(sense, "stable")
    # Une faim annoncee, meme loin (« vide en hiver (42 sem.) », −24 et −22 :
    # joue le 2026-12-12, sa_partie, au printemps) : la pointe n'est pas verte.
    warn = sense > 0 and (danger or dead > 0)
    tone = food["tone"] if danger else "alerte"
    if warn:
        but = f"mais {francais.nombre(dead, 'perdu annoncé', 'perdus annoncés')}" if dead else "mais l'hiver sera juste"
        lines.append((f"D'ici un mois : en hausse (la collecte), {but}.", tone))
    else:
        lines.append((f"D'ici un mois : {word}.", "total"))
    if kept >= 1:
        kinds = {s.kind for s in spots}
        where = ("au campement" if len(spots) == 1 else "aux campements") if kinds == {"camp"} else (
            "en cache" if kinds == {"cache"} else "aux campements et caches")
        there = f", dont {kept:.0f} {where}"
    else:
        there = ""
    lines.append((f"En tout : {now:.0f} vivres pour vos {pop} personnes{there}.", "total"))
    # LA BULLE COURTE (2026-12-20 : dix lignes, une par bande, dont sept
    # « tient ») : "head", le total et sa tendance ; "short", les bandes en
    # danger seulement (leur ligne, leur geste dessous), SHORT_FOOD au plus.
    bad = [block for block in blocks if block[0][1] in ("mauvais", "alerte", "conseil")]
    short = [line for block in bad[:SHORT_FOOD] for line in block]
    if len(bad) > SHORT_FOOD:
        left = len(bad) - SHORT_FOOD
        short.append((f"et {left} autre{'s' if left > 1 else ''}", "total"))
    if not short:
        # Une faim encore loin (« vide en hiver (38 sem.) », −20) : la premiere,
        # joue le 2026-12-20 (« Aucune bande menacée » a cote de −20 sous Alt).
        far = next((block for block in blocks if len(block) > 1), None)
        short = far or ([(food["text"], food["tone"])] if not rows else [("Aucune bande menacée.", "total")])
    return {
        "head": f"Vivres : {now:.0f}, {word} d'ici un mois", "short": short,
        "value": now, "bands": stock, "kept": kept, "sense": sense, "warn": warn, "warn_tone": tone,
        "tone": food["tone"], "danger": food.get("danger", 0), "rows": lines,
    }


def _who(state, band) -> str:
    # Les mots des ordres et de la fiche (bands.unit_word).
    lead = band.leader.name if band.leader is not None else ""
    what = unit_word(state, band)[0]
    return f"{what} {francais.de(lead)}" if lead else what


def _she(state, band) -> str:
    # "la bande... si elle reste", "le clan... s'il reste" (2026-12-03 :
    # "Les vivres de le clan d'Urraur... si elle reste", vu en jouant).
    return "elle" if unit_word(state, band)[1] else "il"


def _food_state(state, tid: int) -> dict:
    starving, soon, dearth, tight, later, next_winter = [], [], [], [], [], []
    rows = []
    nomads = 0
    for band in sorted(state.bands.values(), key=lambda b: b.id):
        if band.tribe_id != tid or band.population <= 0 or band.kind == "armee":
            continue
        hunger = band_hunger(state, band)
        if band.village:
            site = villages.site_of(state, band)
            name = villages.name(site) if site is not None else "un village"
            if hunger:
                dearth.append((name, hunger == "famine"))
            word = "des gens meurent de faim" if hunger == "famine" else "disette en vue" if hunger else "tient jusqu'à la récolte"
            tone = "mauvais" if hunger == "famine" else "alerte" if hunger else "bon"
            rows.append(((0 if hunger == "famine" else 2 if hunger else 4, 0.0), f"{name} : {band.stock:.0f} vivres, {word}", tone))
            continue
        nomads += 1
        view = band_food(state, band)
        prov = view["prov"] if view is not None else None
        verdict = food_verdict(prov)
        if hunger != "famine" and view is not None and view.get("waits"):
            # Elle passe quand les autres suivent leur fiche (waiting_on) :
            # pas un risque ; la ligne de la bande le dit.
            verdict = "tient"
        if hunger == "famine":
            # band_hunger : des morts recents ET la collecte d'ici ne suffit pas.
            starving.append(band)
        elif view is not None and alarm_of(view["verdict"], prov, view.get("waits")) == "morts":
            # L'alarme de la fiche (alarm_of : des morts prevues bientot).
            soon.append((band, prov))
        elif verdict == "juste":
            tight.append((band, prov))
        elif verdict == "loin":
            later.append((band, prov))
        elif tight_later(prov):
            next_winter.append((band, prov))
        if view is not None:
            rank = 4 if view.get("waits") and hunger != "famine" else {"faim": 0, "vide": 1, "juste": 2, "loin": 3}.get(view["verdict"], 3.5 if tight_later(prov) else 4)
            # A rang egal, la plus pressee d'abord (comme la phrase du haut :
            # la reserve qui se vide le plus tot, la marge la plus mince).
            if prov is None:
                soonest = 0.0
            elif view["verdict"] == "juste" or tight_later(prov):
                soonest = margin_weeks(prov)
            else:
                soonest = prov["out"] if prov.get("out") is not None else 999.0
            # Ce que le campement ou la cache ou elle est lui garde (sites.larder :
            # elle le mange quand ses vivres sont finis ; 2026-12-08, tour 5).
            kept = prov.get("larder", 0) if prov is not None and not prov.get("walk") else 0
            where = " " + places.larder_word(prov.get("larder_kind"), places.AT_LARDER) if kept >= 1 else ""
            more = f" (et {kept}{where})" if kept >= 1 else ""
            # SES MORTS ET SON GESTE, SOUS SA LIGNE (2026-12-12, tour 8 ter, le
            # testeur A : la bulle des vivres de la barre ne donnait qu'un
            # conseil, celui de Diar, rien sur Nearsen, le pire, −20, ni les
            # morts prevues) : les pastilles de sa fiche (food_chips), en mots.
            said = ""
            if rank < 4:
                dead = next((c[1] for c in view.get("chips") or () if c[0] == "danger"), "")
                tip = next((c[1] for c in view.get("chips") or () if c[2] == "conseil"), "")
                said = " · ".join(x for x in (dead, tip) if x)
            rows.append(((rank, soonest), f"{_cap(_who(state, band))} : {band.stock:.0f} vivres{more}, {view['note']}", view["tone"], said))
    lines = sorted(rows, key=lambda r: r[0])
    said = [r[3] if len(r) > 3 else "" for r in lines]
    rows = [(text, tone) for _rank, text, tone, *_rest in lines]
    danger = len(starving) + len(soon) + len(tight) + len(dearth)

    who = lambda band: _who(state, band)  # noqa: E731
    she = lambda band: _she(state, band)  # noqa: E731

    def nomad_advice(band, prov=None) -> str:
        # LA CAUSE ET LES CONSEILS VRAIS (food_cause, situations.winter_tips ;
        # 2026-12-08, tour 5 : "changez de terre pour une plus riche" quand
        # aucune n'etait a portee) : " La cause : ... Reunissez-la..., ou ..." ;
        # "" s'il n'y a rien a dire.
        # COURT (2026-12-09, le joueur : pas de paves) : le premier conseil du
        # plan d'hiver, en peu de mots ; la cause et le reste dans la bulle de
        # la fiche et de l'alerte (food_rows).
        if prov is None:
            prov = provisions(state, band)
        tips = situations.winter_tips(state, band, prov)
        return f" Conseil : {situations.tip_head(tips[0])}." if tips else ""

    def village_advice() -> str:
        tips = village_tips(state, tid)
        return " ou ".join(tips) if tips else "tenez jusqu'à la récolte"

    def stay(band, prov=None) -> str:
        # Une bande en marche : la ou elle va (bands.provisions, "walk").
        if prov is not None and prov.get("walk"):
            return f"là où {she(band)} va{_arrive(prov)}"
        return "si elle reste où elle est" if she(band) == "elle" else "s'il reste où il est"

    def done(tone: str, text: str) -> dict:
        return {"tone": tone, "text": francais.relire(text), "rows": rows, "said": said, "danger": danger}

    if starving:
        band = starving[0]
        it = "la" if she(band) == "elle" else "le"
        return done("mauvais", f"La faim tue chez {who(band)} : la collecte ne {it} nourrit pas." + nomad_advice(band, provisions(state, band)))
    if any(famine for _n, famine in dearth):
        name = next(n for n, famine in dearth if famine)
        return done("mauvais", f"{name} a faim : des gens meurent. " + _cap(village_advice()) + ".")
    if soon:
        band, warn = min(soon, key=lambda bw: bw[1]["out"])
        advice = nomad_advice(band, warn)
        # LES MEMES MOTS QUE LA JAUGE ET L'ALERTE (2026-12-11, tour 8 : "vide
        # dans 7 sem." dans la bulle, "epuises dans 7 sem." sous la jauge) :
        # la reserve est VIDE.
        food = f"La réserve {francais.de_le(who(band))}{situations.larder_words(warn)}"
        if emptied(warn):
            road = "en chemin" if warn.get("walk") else stay(band)
            return done("alerte", f"{food} est vide : la faim vient cette semaine, {road}." + advice)
        if warn.get("walk") and warn["out"] <= warn["walk"]:
            return done("alerte", f"{food} sera vide en chemin, dans {francais.environ(warn['out'], 'semaine')}{_arrive(warn)}." + advice)
        when = "" if short_now(band, warn) else situations.when_empty(warn, she(band) != "elle", short=True) or " (l'hiver)"
        return done("alerte", f"{food} sera vide dans {francais.environ(warn['out'], 'semaine')}{when}, {stay(band, warn)}." + advice)
    if dearth:
        return done("alerte", f"Disette en vue à {dearth[0][0]} : le grenier ne tiendra pas jusqu'à la récolte. " + _cap(village_advice()) + ".")
    if tight:
        # A la limite : aucun mort prevu (bands.food_verdict "juste").
        band, prov = min(tight, key=lambda bp: margin_weeks(bp[1]))
        low = f"au plus bas, il lui restera environ {situations.low_words(prov)}, moins d'une semaine"
        il = she(band)
        where = f"là où {who(band)} va{_arrive(prov)}" if prov.get("walk") else f"si {who(band)} reste où {il} est"
        return done("alerte", f"À la limite : {where}, {low}.{situations.sharers_line(state, prov)} Un imprévu et la faim viendra." + nomad_advice(band, prov))
    if later:
        band, prov = min(later, key=lambda bp: bp[1]["out"])
        return done("info", f"La réserve {francais.de_le(who(band))} ne passerait pas l'hiver qui vient, {stay(band, prov)} : vide dans {francais.environ(prov['out'], 'semaine')}. Le temps d'y penser." + nomad_advice(band, prov))
    if next_winter:
        band, prov = min(next_winter, key=lambda bp: margin_weeks(bp[1]))
        return done("info", f"L'hiver prochain sera à la limite pour {who(band)}, {stay(band, prov)} : au plus bas, environ {situations.low_words(prov)}." + nomad_advice(band, prov))
    if nomads:
        going = any(b.path for b in state.bands.values() if b.tribe_id == tid and not b.village and b.kind != "armee")
        return done("bon", "Vos bandes passent l'hiver là où elles sont, ou là où elles vont." if going else "Vos bandes passent l'hiver là où elles sont.")
    return done("bon", "Aucun village ne manquera de grain d'ici la récolte.")


# --- les vivres d'UNE bande, tels que l'ecran les dit (2026-12-04) ----------------------
# Les testeurs : la fiche de la bande disait "de quoi tenir 10 semaines" et "14
# de plus que le besoin" a l'automne, pour un hiver de 12 semaines ou la
# collecte tombait a 13 sur 37 ; la bande est morte de faim au printemps sans
# que rien ne l'ait dit. La fiche divisait la reserve par le besoin, l'alerte
# rejouait les saisons. Maintenant UNE prevision (bands.provisions) et UNE
# facon de la dire (band_food) : la jauge des vivres, sa ligne et sa bulle, la
# jauge de la collecte, la colonne de gauche, la bulle de la barre du haut.
FOOD_TONES = {"vide": "alerte", "loin": "info", "juste": "alerte", "tient": "bon"}


def band_food(state, band) -> dict | None:
    """La prevision des vivres d'une bande (ou d'une troupe), en mots :
    {"verdict" (bands.food_verdict, ou "faim"), "tone" ("bon", "alerte",
    "mauvais"), "note" (la jauge : quelques mots), "line" (la ligne de la
    fiche, deux lignes au plus), "tip" (la bulle : tout), "collect_note",
    "collect_tone", "collect_tip", "prov"}. None : un village (son ecran).
    Gardee comme l'alerte et la barre (_memo : au milieu d'une semaine,
    celle d'entre deux semaines)."""
    lead = band.leader.pid if band.leader is not None else None
    # Sa marche aussi : un ordre donne en pause change ce qu'elle dit (bands.route_of).
    road = (len(band.path), band.path[-1] if band.path else None)
    # Et les marches des autres bandes de son peuple (bands.roads_of : la
    # prevision les suit, le plan d'hiver aussi ; 2026-12-09, tour 6).
    stamp = (
        state.step, state.tick_count, band.position, band.population, round(band.stock, 3), band.famine_tick, lead, band.kind, band.village, road,
        # Le numero de SA prevision (bands.forecast_rev : une autre refaite
        # ne la change pas ; 2026-12-10).
        roads_of(state, band.tribe_id), situations.plan_rev(state), forecast_rev(state, band.id),
    )
    box = state.__dict__.get("_objectifs")
    if box is not None and len(box) > 512:
        box.clear()
    return _memo(state, f"bande:{band.id}", stamp, lambda: _band_food(state, band))


# LA FAIM QUI VA TUER SE DIT PARTOUT LA MEME SEMAINE (2026-12-12, tour 8 ter ;
# le testeur A, sa partie, l'an 4 semaine 13 : la fiche disait en rouge « −3
# au printemps » et conseillait Scinder ; ni l'alerte de gauche, ni le jeton,
# ni la barre du haut, ni l'arret ne le disaient avant la semaine 17 : chacun
# avait sa regle). UNE REGLE (alarm_of) : des morts de faim prevues BIENTOT
# (bands.food_verdict "vide" : un manque, si petit soit-il ; d'ici WARN_WEEKS
# semaines, ou l'hiver qui l'amene commence d'ici la), ou la faim qui tue
# deja ("faim"). Pas une alarme : « loin » (le temps d'y penser, dit sans
# alarme), la bande qui passe quand les autres suivent leur fiche
# (waiting_on), la limite sans un mort prevu (une gene : l'alerte orange « à
# la limite », pas d'arret). La pastille rouge des morts de la fiche et de
# sa bulle (food_chips, food_rows), la pastille du jeton (Renderer.
# _band_marks, avec la faim d'aujourd'hui) et l'arret (Play._hunger_warning,
# avec un geste du plan d'hiver) la lisent ; l'alerte de la colonne
# (_alertes) et la barre du haut (_food_state) aussi (2026-12-12, tour 8
# quater, le testeur A : l'alerte disait « réserve à la limite » quand la
# fiche disait en rouge « −2 au printemps ») : une alarme s'y dit par ses
# morts et leur saison (situations.loss_words), la limite sans mort par
# « à la limite » (un test regarde les cinq la meme semaine).
def alarm_of(verdict: str, prov: dict | None, waits=None) -> str:
    """"tue" (la faim tue deja), "morts" (des morts prevues bientot), ""
    (rien de pressant : voir plus haut). verdict : celui de band_food
    ("faim" quand la faim tue) ; waits : waiting_on."""
    if verdict == "faim":
        return "tue"
    if waits is not None or prov is None:
        return ""
    if verdict == "vide" and (prov.get("dead") or 0) > 0:
        return "morts"
    return ""


def hunger_alarm(state, band) -> str:
    """LA FAIM QUI VA TUER (alarm_of) pour cette bande : "tue", "morts" ou
    "". Un village ou une troupe : leur faim d'aujourd'hui (sim.band_hunger :
    "famine" tue, la disette en vue ou la collecte qui manque : "morts")."""
    if band.population <= 0:
        return ""
    if band.village or band.kind == "armee":
        hunger = band_hunger(state, band)
        return "tue" if hunger == "famine" else "morts" if hunger == "disette" else ""
    view = band_food(state, band)
    if view is None:
        return ""
    return alarm_of(view["verdict"], view.get("prov"), view.get("waits"))


def waiting_on(tips) -> dict | None:
    """LA BANDE QUI PASSE QUAND LES AUTRES SUIVENT LEUR FICHE (2026-12-11,
    tour 8, le testeur A : juste apres « Scinder » sur conseil, les morts
    prevus MONTAIENT, −31 devenait deux fois −17, puis tombaient une fois la
    moitie menee au repere ; la prevision de chaque moitie la croyait seule
    a rester, l'autre a cote) : le premier conseil du plan d'hiver est
    « gardez-la ici » (situations._stay_tip : le plan l'a vue passer l'hiver,
    les autres partis). La fiche, la bulle, la colonne et la barre disent
    alors ce que le plan donne (elle passe l'hiver quand X aura suivi sa
    fiche), et ses morts « sinon » ; aucune alerte. {"names", "many",
    "tight" (elle sera a la limite : situations._stay_tip), "low"} ou None."""
    tip = tips[0] if tips else None
    if tip is None or tip.get("kind") != "rester":
        return None
    return {"names": tip.get("names") or "les autres bandes", "many": tip.get("many", True), "tight": bool(tip.get("tight")), "low": tip.get("low")}


def wait_words(wait: dict) -> str:
    """« quand la bande d'Ilta aura suivi sa fiche »."""
    if wait["many"]:
        return f"quand {wait['names']} auront suivi leurs fiches"
    return f"quand {wait['names']} aura suivi sa fiche"


def _arrive(prov: dict) -> str:
    """" (arrivee dans 3 semaines)" : une bande en marche (bands.provisions :
    "walk"), sa prevision est celle de la ou elle va ; "" sinon."""
    walk = prov.get("walk") or 0
    return f" (arrivée dans {francais.nombre(walk, 'semaine')})" if walk else ""


def empty_note(band, prov: dict) -> str:
    """LA NOTE DE LA JAUGE quand la reserve s'epuise : ce qui la vide, et
    quand (2026-12-08, troisieme tour, le testeur : "epuises dans 30 sem." en
    rouge sous les vivres, en plein ete, la collecte a 61 pour 51 bouches ;
    la phrase dessous disait "en plein hiver"). La note et la phrase disent
    la meme chose : "vide en hiver (30 sem.)", "vide apres l'hiver", "vide
    en chemin" ; "epuises dans N sem." quand c'est la collecte d'aujourd'hui
    ou l'hiver deja la qui la vident."""
    out = prov["out"]
    if emptied(prov):
        return "vide"
    walk = prov.get("walk") or 0
    if walk and out <= walk:
        return f"vide en chemin ({out} sem.)"
    when = situations.when_empty(prov, True, short=True)
    fed = larder_weeks(band, prov)
    if fed:
        # A SEC, NOURRIE PAR LE CAMPEMENT (2026-12-12, tour 8 ter, le testeur B,
        # an 6 semaine 1 : 0 vivres et « vide dans 3 sem. », on lisait « il me
        # reste 3 semaines » de SA reserve) : ce qui la nourrit, et combien.
        return f"{places.larder_word(prov.get('larder_kind'))} : encore {fed} sem."
    # A SEC AUJOURD'HUI (2026-12-10, tour 7, le testeur : 0 vivres et "vide en
    # hiver (46 sem.)") : elle se vide DE NOUVEAU plus tard.
    again = "de nouveau " if prov.get("stock", 1) < 1 and band.stock < 1 else ""
    # LE MEME MOMENT QUE LA PASTILLE DES MORTS (situations.dead_moment ; joue
    # le 2026-12-11, tour 7, sa partie : "epuises dans 12 sem." sous la jauge,
    # "-4 en hiver" a cote) : une saison, "vide en hiver (12 sem.)" ; sinon
    # (bientot, avant l'hiver, pas d'hiver), "epuises dans N sem.". "vide
    # apres l'hiver" rassurait (le testeur, tour 7) : c'est le printemps
    # maigre, avant que la collecte ne nourrisse de nouveau.
    moment = situations.dead_moment(prov)
    if moment in ("en hiver", "au printemps"):
        return f"{again}vide {moment} ({out} sem.)"
    return f"{again}vide dans {out} sem."


def larder_weeks(band, prov: dict) -> int:
    """Les semaines ou le campement (ou la cache) nourrit une bande a sec :
    sa reserve a elle est vide, sa part du lieu la nourrit jusqu'au manque
    (bands.provisions "out") ; 0 sinon."""
    out = prov.get("out")
    if out is None or out < 2 or band.stock >= 1 or prov.get("walk") or prov.get("larder", 0) < 1:
        return 0
    return out - 1


def dip_parts(prov: dict) -> tuple | None:
    """LE CREUX D'ABORD (bands.provisions : "dip", "dip_at", "back_at" ;
    2026-12-08, troisieme tour, le testeur : 27 vivres, "il manque 6 / sem."
    et "epuises dans 52 sem." sur la meme fiche, puis la reserve remontait a
    173) : la collecte manque AUJOURD'HUI, mais pour un temps. (ce qui manque
    par semaine, pourquoi, pourquoi en peu de mots), ou None : pas de creux."""
    gap = prov["need"] - prov["now"]
    back = prov.get("back_at")
    if gap < 0.5 or not prov.get("dip_at") or back is None:
        return None
    if prov["out"] is not None and prov["out"] <= back:
        return None
    if prov.get("walk"):
        return gap, "le temps d'arriver", "le temps d'arriver"
    if prov.get("worn"):
        return gap, "le temps que le pays trop cueilli se refasse", "le pays trop cueilli se refait"
    return gap, "le temps que la saison tourne", "la saison tourne"


def _band_food(state, band) -> dict | None:
    """LES VIVRES D'UNE BANDE, A VOIR PLUS QU'A LIRE (2026-12-09, le joueur :
    "le but c'est pas d'inonder l'UI de paves d'information, mais plus de
    donnees, et indiquer si elles montent ou descendent") : la jauge et sa
    note (quelques mots), une rangee de pastilles (food_chips : les morts a
    venir, la marche, le campement leve au depart, le premier conseil du plan
    d'hiver), une ligne courte (la cause, ou l'hiver en nombres) ; le detail
    dans la bulle (food_rows), jamais dans la fiche ni dans l'alerte."""
    prov = provisions(state, band, troops=True)
    if prov is None:
        return None
    hunger = band_hunger(state, band)
    verdict = food_verdict(prov)
    she = _she(state, band)
    it = "la" if she == "elle" else "le"
    out, need, now, winter = prov["out"], prov["need"], prov["now"], prov["winter"]
    walk = prov.get("walk") or 0
    tips = situations.plan_of(state, band) if band.kind != "armee" and not band.village else []
    weeks = prov.get("winter_weeks") or 0
    if hunger == "famine":
        verdict, tone, note = "faim", "mauvais", "la faim tue"
    elif verdict in ("vide", "loin"):
        # LOIN : l'hiver qui la videra est a plus de six mois ; le temps d'y
        # penser, pas une alerte (2026-12-08, troisieme tour).
        tone = "info" if verdict == "loin" else ("mauvais" if out <= 4 else "alerte")
        note = empty_note(band, prov)
    elif verdict == "juste":
        tone, note = "alerte", "à la limite"
    elif tight_later(prov):
        tone, note = "alerte", "juste l'hiver prochain"
    else:
        tone = "bon"
        if prov.get("home"):
            note = "mangera au village"
        elif prov["winter_in"] is None:
            note = "la collecte suffit"
        elif walk:
            note = "passe l'hiver là-bas"
        elif prov.get("larder_used", 0) >= 1:
            note = f"passe l'hiver ({places.larder_word(prov.get('larder_kind'))})"
        else:
            note = "passe l'hiver"
    # LE PLAN DONNE QU'ELLE PASSE, LES AUTRES PARTIS (waiting_on) : ce que
    # le plan donne, pas une alerte.
    wait = waiting_on(tips) if verdict in ("vide", "juste", "loin") else None
    if wait is not None and wait["tight"]:
        # A la limite, les autres partis (situations._safe) : dit, sans alarme.
        tone, note = "alerte", "limite si les autres partent" if wait["many"] else "limite si l'autre part"
    elif wait is not None:
        tone, note = "info", "passe si les autres partent" if wait["many"] else "passe si l'autre part"
    record = population.famine_line(band, state.tick_count - 1)
    line = _food_line(state, band, prov, verdict, record)
    if wait is not None and wait["tight"]:
        line = f"À la limite {wait_words(wait)} : au plus bas environ {wait['low']} vivres."
    elif wait is not None:
        line = f"Passe l'hiver {wait_words(wait)}."
    chips = food_chips(state, band, prov, verdict, tips)
    rows = food_rows(state, band, prov, verdict, tips, record)
    # La collecte : aujourd'hui, et l'hiver d'ici s'il est plus maigre. A SEC
    # (2026-12-10, tour 7, le testeur : 0 vivres, "il manque 1 / sem." et "a
    # la limite") : celle de la semaine qui vient (bands.forecast "next"),
    # celle qui decide de la faim, comme la prevision et la note.
    dry = band.stock < 1 and prov.get("stock", 1) < 1 and not walk and prov.get("larder", 0) < 1
    if dry and prov.get("next") is not None:
        now = prov["next"]
    gap = need - now
    nxt = prov.get("next")
    if gap >= 0.5 and verdict not in ("vide", "faim"):
        # LE ROUGE DE LA COLLECTE SUIT LA PREVISION (2026-12-12, tour 8
        # quater, le testeur B : apres Scinder, « Collecte 19/23, il manque
        # 4 / sem. » en rouge a cote de « passe l'hiver » ; la semaine
        # d'apres, l'autre moitie partie, 37/23) : la reserve couvre ce
        # manque, ou il ne dure pas (la prevision : la semaine prochaine,
        # assez) ; orange, et dit.
        if nxt is not None and nxt >= need - 0.5 and not walk:
            c_tone, c_note = "alerte", f"−{gap:.0f} cette semaine"
        else:
            c_tone, c_note = "alerte", f"il manque {gap:.0f} / sem."
    elif gap >= 0.5:
        c_tone, c_note = "mauvais", f"il manque {gap:.0f} / sem."
    elif prov["winter_in"] and winter < need:
        c_tone, c_note = "alerte", f"l'hiver : {winter:.0f} / sem."
    elif gap > 0:
        # Moins d'un vivre de manque (joue le 2026-12-11, tour 7 : "-0 de plus
        # / sem." en vert, et la reserve qui baissait).
        c_tone, c_note = "alerte", "il manque moins de 1 / sem."
    elif gap > -0.5:
        c_tone, c_note = "bon", "tout juste assez"
    else:
        c_tone, c_note = "bon", f"{-gap:.0f} de plus / sem."
    c_rows = collect_rows(state, band, prov)
    a_rows = advice_rows(tips)
    c_tip = " ".join(text for text, _tone in c_rows)
    # CE QUE L'HIVER DEMANDE A LA RESERVE (la marque de la jauge) : ce qui
    # manquera chaque semaine d'hiver, fois ses semaines.
    winter_need = weeks * max(0.0, need - winter) if weeks and prov["winter_in"] is not None else 0.0
    return {
        "verdict": verdict, "tone": tone, "note": note, "line": francais.relire(line), "chips": chips, "rows": rows, "waits": wait,
        "collect_now": now if dry else None,
        "tip": " ".join(text for text, _tone in rows), "winter_need": winter_need, "it": it,
        "collect_note": c_note, "collect_tone": c_tone, "collect_tip": c_tip, "collect_rows": c_rows, "advice_rows": a_rows, "prov": prov,
    }


def _food_line(state, band, prov, verdict, record) -> str:
    """LA LIGNE COURTE DE LA FICHE (sous les pastilles) : les morts de
    l'annee pendant la faim ; le vide de cette semaine ; la limite et son plus
    bas ; sinon la cause en peu de mots, ou ses nombres (la reserve pleine :
    son plafond et l'hiver, en semaines, cote a cote ; la jauge le montre :
    pleine, la marque de l'hiver au bout, en rouge) ; "" quand tout va."""
    walk = prov.get("walk") or 0
    she = _she(state, band)
    it = "la" if she == "elle" else "le"
    there = "là-bas" if walk else "ici"
    if verdict == "faim":
        # Sans mort compte cette annee : la phrase du survol (sim.hunger_line).
        return f"La faim tue : {record.removeprefix('Faim : ')}." if record else hunger_line(state, band, "famine")
    if verdict == "vide" and emptied(prov):
        return "Réserve vide : la faim vient cette semaine."
    if verdict == "juste":
        # A la limite : aucun mort prevu (un manque se dit avec ses morts :
        # bands.food_verdict, 2026-12-12, tour 8 quater).
        return f"À la limite : au plus bas environ {situations.low_words(prov)} ({situations.low_when(prov, short=False)}).{situations.sharers_line(state, prov)}"
    dip = dip_parts(prov)
    if dip is not None and verdict in ("vide", "loin", "tient"):
        # LE CREUX D'ABORD : il vient avant l'hiver, et il passe.
        return (
            # Sur une ligne a cote des pastilles (2026-12-11, tour 8 bis : « Le
            # pays trop cueilli se refait : ... (dans 4 semaines), puis elle
            # remonte. » coupee de 55 pixels).
            f"{dip[2][:1].upper()}{dip[2][1:]} : au plus bas {prov['dip']} vivres "
            f"dans {max(1, prov['dip_at'])} sem., puis elle remonte."
        )
    if verdict in ("vide", "loin"):
        # LA MEME CAUSE ET LE MEME COMPTE QUE LA BULLE (food_cause ; 2026-12-11,
        # tour 8 bis, le testeur B : « 38 vivres par semaine pour 42 bouches »
        # ici, « 34/sem. en moyenne pour 44 » dans la bulle). La reserve pleine
        # se dit par son plafond, en vivres comme la jauge, et l'hiver en
        # semaines (2026-12-10, tour 7).
        # LES MEMES MOTS QUE LA BULLE, SUR UNE LIGNE (joue le 2026-12-11 : la
        # phrase et le compte ne tenaient pas a cote des pastilles, coupes par
        # « … ») : « La collecte manque de 404 d'ici 41 sem. (trop de bouches
        # l'hiver). »
        cause = food_cause(prov, it, walk)
        if cause["kind"] == "plafond" and situations.cap_weeks(prov) < (prov.get("winter_weeks") or 0):
            # Sauf la reserve trop petite : son plafond et l'hiver, cote a cote
            # (tour 7) ; la bulle dit le compte (« 13 perdus faute de place »).
            return cause["sentence"] + "."
        why = food_why(prov, it, walk).removeprefix("Cause : ")
        if why:
            return f"{why[:1].upper()}{why[1:]}."
        return food_cause(prov, it, walk)["sentence"] + "."
    if prov.get("home"):
        return "Ses vivres entreront au grenier du village."
    if tight_later(prov):
        return f"L'hiver prochain : au plus bas environ {prov['low']} vivres ({situations.low_when(prov, short=False)})."
    if prov["winter_in"] is None:
        return f"La collecte {there} {it} nourrit toute l'année."
    return f"Au plus bas, environ {situations.low_words(prov)} ({situations.low_when(prov, short=False)}).{situations.sharers_line(state, prov)}"


# Le point vise d'un survol, garde a un quart de lieu pres (points.FINE 64 :
# un lieu) : la souris qui bouge dans un lieu ne refait pas le calcul a
# chaque pixel ; le calcul, lui, part du point ou elle s'est posee.
AIM_GRAIN = 16


def march_chips(state, band, goal, aim=None) -> list:
    """CE QUE COUTERAIT D'Y ALLER, AVANT DE PARTIR (2026-12-09, tour 6, le
    testeur : une bande partie sans vivres en plein hiver est morte en route,
    et rien ne le disait avant le depart) : au survol d'un lieu, la bande
    choisie ; des pastilles (icone, texte, sens) : la marche ("3 sem."), les
    morts en route, l'hiver la-bas (passe, ou ce qu'il couterait), mieux ou
    pire qu'ici, le campement qui se leve. La vraie prevision (bands.forecast,
    la marche comprise) d'une copie de la bande sur ce chemin ; gardee par
    lieu tant que rien ne change ; dans la semaine du monde : ce qui etait
    garde.
    PENDANT UNE IMAGE (bands "_forecast_work", 2026-12-10, tour 6 ter : un
    chemin et une prevision d'un bloc, 15 ms dans l'image ou la souris se
    pose apres un clic sur la carte), elle ne se cherche pas : ce qui etait
    garde pour ce lieu (ou rien), et la demande (state "_march_wanted") ;
    Play._plan_frame la cherche en morceaux (march_chips_steps). Le repere
    d'un conseil de scinder dit ce que le conseil promet a la moitie qui y
    va (advice_chips). aim : le point vise (partie_carte.aim_at), celui ou
    un clic menerait la bande : la prevision part de la, comme celle de la
    fiche une fois l'ordre donne."""
    if band is None or goal is None or band.tribe_id != state.viewer or band.village or band.kind == "armee":
        return []
    goal = state.world.canonicalize(goal)
    if goal is None or goal == band.position:
        return []
    promised = advice_chips(state, band, goal)
    if promised is not None:
        return promised
    box = state.__dict__.setdefault("_march_hover", {})
    # LE LIEU SOUS LA SOURIS (2026-12-10, tour 7, le testeur : "Y aller 6
    # sem." le temps tournant, "4 sem." a la pause, la meme semaine) : il se
    # refait a chaque semaine montree, entre deux semaines (march_redo_steps,
    # Play._week_done) ; avant, rien ne le refaisait tant que le temps
    # tournait. Seulement l'ecran.
    state.__dict__["_march_last"] = (band.id, goal, aim)
    hit = box.get(_march_key(band, goal, aim))
    # Pendant qu'il se cherche : ce que ce lieu disait (un autre point).
    last = box.get((band.id, goal))
    if screen_held(state):
        # L'image de la semaine se prend : ce qui se montrait (gamestate.
        # hold_screen), tout change dans la meme image.
        hit = held_hit(state, "_march_hover", _march_key(band, goal, aim)) or hit
        last = held_hit(state, "_march_hover", (band.id, goal)) or last
    if state.__dict__.get("_mid_step") or screen_held(state):
        return (hit or last)[1] if (hit or last) is not None else []
    if hit is not None and hit[0] == _march_stamp(state, band):
        return hit[1]
    if state.__dict__.get("_march_redo") == (band.id, goal) and (hit or last) is not None:
        # Il se refait (march_redo_steps) : ce qu'il disait, une image ou deux.
        return (hit or last)[1]
    if state.__dict__.get("_forecast_work") is not None:
        state.__dict__["_march_wanted"] = (band.id, goal, aim)
        return last[1] if last is not None and last[0] == _march_stamp(state, band) else []
    return systems.drive(march_chips_steps(state, band, goal, aim))


def march_redo_steps(state):
    """LE LIEU SOUS LA SOURIS SE REFAIT A CHAQUE SEMAINE MONTREE (2026-12-10,
    tour 7, le testeur : "Y aller 6 sem." tant que le temps tournait, "4
    sem." a la pause). Un travail du moteur (sim.TickRunner.job ; Play.
    _week_done le confie) : ENTRE DEUX SEMAINES, la partie immobile, en
    morceaux, apres que la semaine s'est montree. Pas dans l'image de la
    semaine (2026-12-11, la fusion avec le temps : l'ecran tenu attendait le
    chemin du lieu, et les bandes glissaient en retard, sur une machine
    lente des images durant). Pendant qu'il se fait, la bulle garde ce
    qu'elle disait (march_chips, "_march_redo"). Rend None : rien sous la
    souris."""
    hover = state.__dict__.get("_march_last")
    band = state.bands.get(hover[0]) if hover is not None else None
    if band is None or band.tribe_id != state.viewer or band.village or band.population <= 0:
        return None
    return _march_redo(state, band, hover[1], hover[2])


def _march_redo(state, band, goal, aim):
    state.__dict__["_march_redo"] = (band.id, goal)
    try:
        yield from march_chips_steps(state, band, goal, aim)
    finally:
        state.__dict__.pop("_march_redo", None)


def _march_key(band, goal, aim) -> tuple:
    """La memoire d'un survol : la bande, le lieu, le point a AIM_GRAIN pres."""
    grain_ = None if aim is None else (int(aim[0]) // AIM_GRAIN, int(aim[1]) // AIM_GRAIN)
    return (band.id, goal, grain_)


def _march_stamp(state, band) -> tuple:
    """Ce qui change ce que couterait d'y aller (march_chips, sa memoire)."""
    return (state.step, state.tick_count, roads_of(state, band.tribe_id))


def march_chips_steps(state, band, goal, aim=None):
    """march_chips en morceaux (un yield apres chaque bout de chemin, path.
    astar_steps, et chaque morceau de prevision, bands.forecast_steps) ;
    gardee si la partie n'a pas change entre deux morceaux. Sa valeur de
    retour : les pastilles."""
    goal = state.world.canonicalize(goal)
    stamp = _march_stamp(state, band)
    chips = yield from _march_chips_steps(state, band, goal, aim)
    if _march_stamp(state, band) == stamp and band.id in state.bands:
        box = state.__dict__.setdefault("_march_hover", {})
        if len(box) > 64:
            box.clear()
        box[_march_key(band, goal, aim)] = (stamp, chips)
        box[(band.id, goal)] = (stamp, chips)
    return chips


def marked_tip(state, band) -> dict | None:
    """LE CONSEIL DONT LA CARTE MONTRE LES REPERES pour cette bande (un seul a
    la fois) : le premier du plan d'hiver qui nomme des lieux ; sinon celui
    d'agrandir le pays que le joueur a demande a voir (state "_grow_tip" :
    influence_dite.montrer, Play.show_grow), tant qu'elle n'est pas partie."""
    tip = next((t for t in situations.plan_of(state, band) if t["marks"]), None)
    if tip is None:
        grow = state.__dict__.get("_grow_tip")
        if grow is not None and grow["band"] == band.id and not band.path and band.position == grow["from"] and state.tick_count < grow["until"]:
            return grow
    return tip


def far_lines(state, band, goal) -> tuple[str, str]:
    """AVANT DE L'Y ENVOYER : la bande choisie se detacherait-elle la-bas ?
    (chiefs.far_words, dit avec la marche : « Trop loin d'Anmae : attachement
    70 → 9, départ en 10 mois », et la regle, sous Alt) ; ("", "") : non."""
    goal = state.world.canonicalize(goal) if goal is not None else None
    if goal is None or band.tribe_id != state.viewer or goal == band.position:
        return "", ""
    half = advice_mark(state, band, goal) is not None
    said = shown_between_weeks(state, f"loin:{band.id}:{goal.q}:{goal.r}:{half}", lambda: francais.maj(chiefs.far_words(state, band, goal, 1 if half else 0)))
    return said, chiefs.FAR_RULE if said and chiefs.gains_autonomy(state, band) else ""


def advice_mark(state, band, goal) -> dict | None:
    """Le repere du conseil de scinder de cette bande sur ce lieu (celui que
    la carte montre : marked_tip, render.draw_advice_marks), ou None."""
    tip = marked_tip(state, band)
    if tip is None or tip["kind"] != "scinder":
        return None
    goal = state.world.canonicalize(goal)
    return next((m for m in tip["marks"] if (m.get("half") or m.get("quarter")) and m["hex"] == goal), None)


def advice_chips(state, band, goal) -> list | None:
    """LE SURVOL D'UN REPERE DE CONSEIL DIT CE QUE LE CONSEIL PROMET
    (2026-12-10, tour 6 ter, le coordinateur ; le jeu pilote : le conseil
    disait "Scinder : une moitie au repere" et le survol du repere, comptant
    la bande entiere, "-28 la-bas, pire qu'ici"). Sur le repere d'un conseil
    de scinder : la MOITIE qui y va, telle que le plan l'a jouee
    (situations._split_steps : sa marche, ses morts en route, l'hiver
    la-bas), et le geste a faire d'abord. None : pas un tel repere."""
    mark = advice_mark(state, band, goal)
    if mark is None:
        return None
    chips = [("pas", f"{mark['weeks']} sem.", "neutre")]
    if mark.get("dead"):
        chips.append(("danger", f"−{mark['dead']} en route", "perte"))
    if mark.get("verdict") == "juste":
        chips.append(("hiver", "à la limite là-bas", "alerte"))
    else:
        chips.append(("hiver", "passe l'hiver là-bas", "gain"))
    # Un clic sur le repere scinde et l'y envoie (partie_carte.click_map).
    chips.append(("scinder", "clic : scinder (deux fois)" if mark.get("quarter") else "clic : scinder", "conseil"))
    return chips


def _march_chips_steps(state, band, goal, aim=None):
    world = state.world
    costs = costs_of(state, band.tribe_id)
    limit_cost, limit_nodes = search_limits(points.lieux(world, band, goal), True)
    route = yield from astar_steps(
        world, band.position, goal, max_cost=limit_cost, max_nodes=limit_nodes,
        water_ok=_bands._water_ok(state, band.tribe_id), costs=costs,
    )
    if not route:
        return []
    walker = situations._walking(band, route[1:] if route[0] == band.position else route)
    if aim is not None:
        # Le point ou un clic la menerait (bands.set_goto : aim_u, aim_v).
        walker.aim_u, walker.aim_v = int(aim[0]), int(aim[1])
    there = yield from _bands.forecast_steps(state, walker)
    yield
    here = yield from _bands.provisions_steps(state, band)
    walk = there.get("walk") or len(walker.path)
    chips = [("pas", f"{walk} sem.", "neutre")]
    dead, dead_walk = there.get("dead", 0), there.get("dead_walk", 0)
    if dead_walk:
        chips.append(("danger", f"−{dead_walk} en route", "perte"))
    verdict = food_verdict(there)
    if dead > dead_walk:
        chips.append(("danger", f"−{dead - dead_walk} là-bas", "perte"))
    elif verdict == "juste":
        chips.append(("hiver", "à la limite là-bas", "alerte"))
    elif there["winter_in"] is not None:
        chips.append(("hiver", "passe l'hiver là-bas", "gain"))
    stay = here.get("dead", 0) if here is not None and not band.path else None
    # "ICI" ETAIT AMBIGU (2026-12-10, tour 7, le testeur : "ici : -7" dans la
    # bulle d'un autre lieu, la souris dessus) : ce que couterait de RESTER,
    # avec l'icone des gens (la bande), jamais "ici".
    stays = "si elle reste" if _she(state, band) == "elle" else "s'il reste"
    if stay is not None and stay > dead:
        chips.append(("gens", f"{stays} : −{stay}", "neutre"))
    elif stay is not None and dead > stay:
        chips.append(("gens", f"pire que rester (−{stay})" if stay else "pire que rester", "perte"))
    lift = sites.lift_on_leave(state, band)
    if lift is not None and goal != band.position:
        chips.append(lift_chip(lift))
    return chips


def lift_chip(lift: dict) -> tuple:
    """La pastille du campement qui se leve au depart (sites.lift_on_leave) :
    l'ordre (son survol) et la fiche disent les memes mots."""
    if lift["store"] >= 1 and not lift["cache"]:
        return ("camp", f"campement levé : −{lift['store']} vivres", "perte")
    if lift["store"] >= 1:
        return ("cache", f"campement levé : {lift['store']} en cache", "alerte")
    return ("camp", "campement levé", "alerte")


def food_chips(state, band, prov, verdict, tips) -> list:
    """LES PASTILLES DES VIVRES (la fiche) : [(icone, texte, sens)], sens :
    "perte" (rouge), "gain" (vert), "alerte", "conseil", "neutre". Les morts
    que la prevision compte (bands.forecast "dead", "dead_walk"), la marche
    et ce qu'elle coute, le campement qui se leve au depart
    (sites.lift_on_leave), le premier conseil du plan d'hiver (son repere est
    sur la carte)."""
    chips = []
    walk = prov.get("walk") or 0
    dead, dead_walk = prov.get("dead", 0), prov.get("dead_walk", 0)
    # ROUGE SEULEMENT POUR LA FAIM QUI VA TUER (alarm_of ; 2026-12-12, tour 8
    # ter : « −3 au printemps » en rouge, 43 semaines avant, et rien d'autre ne
    # le disait) : loin, ou si les autres suivent leur fiche, les morts se
    # disent sans alarme.
    sense = "perte" if alarm_of(verdict, prov, waiting_on(tips)) else "neutre"
    if walk:
        chips.append(("pas", f"arrivée : {walk} sem.", "neutre"))
        if dead_walk:
            chips.append(("danger", f"−{dead_walk} en route", sense))
        if verdict in ("vide", "juste", "faim", "loin") and dead > dead_walk:
            chips.append(("danger", f"−{dead - dead_walk} là-bas", sense))
        elif verdict not in ("vide", "faim"):
            chips.append(("hiver", "passe l'hiver là-bas", "gain"))
    elif verdict in ("vide", "juste", "faim", "loin") and dead:
        # Le moment de la note (situations.dead_moment ; 2026-12-10, tour 7 :
        # "vide apres l'hiver" et "-3 cet hiver" sur la meme fiche).
        # La faim tue : ses morts continuent, mais celles d'une saison se disent
        # avec elle (situations.starving_moment ; 2026-12-12, tour 8 bis).
        when = situations.dead_moment(prov) if verdict != "faim" else situations.starving_moment(prov)
        # Elle passe quand les autres suivent leur fiche (waiting_on) : ses
        # morts si elles restaient.
        other = "sinon " if verdict != "faim" and waiting_on(tips) is not None else ""
        chips.append(("danger", f"{other}−{dead} {when or 'à venir'}", sense))
    elif verdict == "juste":
        chips.append(("vivres", f"au plus bas {prov['low']}", "alerte"))
    if band.path:
        lift = sites.lift_on_leave(state, band)
        if lift is not None:
            chips.append(lift_chip(lift))
    if tips:
        chips.append((tips[0]["icon"], deposit_words(state, band, tips[0]) or tips[0]["short"], "conseil"))
    elif sense == "perte" and not walk and not band.village and band.kind != "armee":
        chips.append(no_gesture_chip(state, band))
    elif sense == "perte" and not walk and band.kind == "armee" and not band.homebound:
        # LA TROUPE QUI A FAIM AUSSI A SON CONSEIL (2026-12-20, le testeur 3 de
        # la 0.37 : treize guerriers morts de faim dans leur propre village,
        # le grenier plein ; la fiche d'avant disait « Au village : [F] »).
        if troupes.village_near(state, band) is not None:
            chips.append(("reunir", "Rentrer [F] au village", "conseil"))
        elif troupes.home_of(state, band) is not None:
            chips.append(("pas", f"À ramener à {troupes.name(troupes.home_of(state, band))}", "conseil"))
    return chips


def deposit_now(state, band, tips=None) -> bool:
    """LE MOMENT DE DEPOSER (2026-12-11, tour 8 bis, le testeur A : « sa
    réserve pleine, déposez le reste », rien ne disait quand elle l'etait) :
    le premier conseil de la bande dit Deposer, sa reserve est pleine (a un
    vivre pres) et le geste est possible ici (sites.deposit_block)."""
    granary = sites.granary_for(state, band)
    if granary is not None and not sites.deposit_block(state, band.id, shown=True):
        # Le village tout proche manquera avant la recolte (2026-12-21).
        host = villages.band_of(state, granary)
        return villages.food_low(state, granary, host)[1] < villages.GUEST_KEEP
    if tips is None:
        tips = situations.plan_of(state, band)
    if not tips or "(Déposer)" not in tips[0]["text"] or "(Camper)" in tips[0]["text"]:
        return False
    return band.stock >= stock_max(band, state) - 1 and not sites.deposit_block(state, band.id, shown=True)


def deposit_words(state, band, tip) -> str:
    """La pastille d'un conseil qui dit Deposer, en peu de mots qui tiennent
    (la phrase entiere est dans sa bulle) : le geste d'abord (Camper), puis
    Deposer ; « maintenant » quand c'est le moment (deposit_now), sinon ou
    en est la reserve. "" : un autre conseil (sa pastille garde ses mots)."""
    text = tip["text"]
    if "(Déposer)" not in text:
        return ""
    if "(Camper)" in text:
        return "Camper ici, puis Déposer"
    if deposit_now(state, band, [tip]):
        return "Déposer maintenant : réserve pleine"
    return f"Déposer une fois pleine : {band.stock:.0f}/{stock_max(band, state):.0f}"


class ChipRow(str):
    """UNE RANGEE DE DONNEES DANS UNE BULLE (food_rows) : un texte (les
    etiquettes separees par " · " : ce que lisent les tests, les bulles sans
    pastilles) qui porte ses pastilles (.chips : [(icone, texte, sens[,
    pointe])] ; theme.tooltip les dessine, role "pastilles" :
    theme.data_chip ; une pointe seulement si la donnee la porte, "haut" ou
    "bas" : ou va son nombre, theme.chip_arrow)."""

    chips: tuple = ()


def chip_row(chips) -> ChipRow:
    """Une rangee de pastilles (ChipRow) : (icone, texte, sens[, pointe]) ;
    la pointe que porte une donnee (theme.chip_arrow) reste avec elle."""
    row = ChipRow(" · ".join(francais.relire(c[1]) for c in chips))
    row.chips = tuple((c[0], francais.relire(c[1])) + tuple(c[2:]) for c in chips)
    return row


# Une bulle des vivres : ses lignes au plus (food_rows), et les lettres d'une
# ligne au plus (une ligne de la bulle : render_objectifs.FOOD_TIP_W).
FOOD_ROWS = 4
FOOD_LINE = 74


def food_rows(state, band, prov, verdict, tips, record="") -> list:
    """LA BULLE DES VIVRES (la fiche, l'alerte), LUE D'UN COUP D'OEIL
    (2026-12-09, tour 6 : sept lignes serrees, "Reserve 200 / 686 (14
    semaines) · hiver ici 12 semaines, 10 vivres / sem. pour 49.", un pave ;
    le joueur : "des donnees, et si elles montent ou descendent"). FOOD_ROWS
    lignes au plus, chacune une chose, (texte, ton) :
      1. ce qui vient, en peu de mots : "Vide dans 9 sem., en plein hiver",
         "À la limite : au plus bas 40 (dans 6 sem.)", "La faim tue" ;
      2. les nombres en pastilles (ChipRow, ton "pastilles" : icone, nombre,
         une pointe s'il monte ou descend) : la reserve, l'hiver, ce qui
         manquera, la marche, la cache, le campement qui se leve ;
      3. pourquoi : le creux d'abord (la collecte manque pour un temps),
         sinon la cause ; la faim de l'annee a la suite de la premiere ligne
         si elle y tient, sinon ici ;
      4. le conseil du plan d'hiver en une ligne (son repere sur la carte dit
         le reste), ou "Aucun geste sûr"."""
    rows = []
    walk = prov.get("walk") or 0
    she = _she(state, band)
    clan = she != "elle"
    it = "le" if clan else "la"
    out, short = prov["out"], prov["short"]
    need, now, winter = prov["need"], prov["now"], prov["winter"]
    dead, dead_walk = prov.get("dead", 0), prov.get("dead_walk", 0)
    there = "Là-bas : " if walk else ""
    # Le plus bas, quand : les memes mots que la ligne de la fiche
    # (situations.low_when ; « (dans 1 sem.) » ici, « (maintenant) » la, le
    # testeur B, tour 8 ter).
    low_at = situations.low_when(prov)
    wait = waiting_on(tips) if verdict in ("vide", "juste", "loin") else None
    fed = larder_weeks(band, prov) if verdict in ("vide", "loin") else 0
    # 1. Ce qui vient.
    if wait is not None and wait["tight"]:
        rows.append((f"{there}à la limite {wait_words(wait)} : au plus bas {wait['low']}", "alerte"))
    elif wait is not None:
        # Ce que le plan donne (waiting_on) ; ses morts « sinon ».
        rows.append((f"{there}passe l'hiver {wait_words(wait)}", "bon"))
    elif verdict == "faim":
        when = record.removeprefix("Faim : ").split(" (")[0] if record else ""
        rows.append((f"La faim tue : {when}" if when else "La faim tue chaque semaine", "mauvais"))
    elif verdict in ("vide", "loin") and emptied(prov):
        rows.append((f"Réserve vide{' en chemin' if walk else ''} : la faim cette semaine", "mauvais"))
    elif verdict in ("vide", "loin") and walk and out <= walk:
        rows.append((f"Vide en chemin, dans {out} sem.", "mauvais"))
    elif fed:
        # A sec, nourrie par le campement (larder_weeks) : pas « vide dans 3
        # sem. » a cote d'un 0.
        place = places.larder_word(prov.get("larder_kind"), places.THE_LARDER)
        rows.append((f"Réserve à 0 : {place} {it} nourrit encore {fed} sem.", "alerte"))
    elif verdict in ("vide", "loin"):
        # Loin : sans alarme, comme la note de la jauge (alarm_of).
        rows.append((f"{there}vide dans {out} sem.{situations.when_empty(prov, clan, short=True)}", "alerte" if verdict == "vide" else "info"))
    elif verdict == "juste":
        rows.append((f"{there}à la limite : au plus bas {prov['low']} ({low_at})", "alerte"))
    elif prov.get("home"):
        rows.append(("Il va vivre au village : ses vivres entreront au grenier", "bon"))
    elif prov["winter_in"] is not None:
        rows.append((f"{there}passe l'hiver : au plus bas {prov['low']} ({low_at})", "bon"))
    else:
        rows.append((f"{there}la collecte {it} nourrit toute l'année", "bon"))
    # 2. Les nombres. Les morts en rouge seulement pour la faim qui va tuer
    # (alarm_of), comme la pastille de la fiche.
    sense = "perte" if alarm_of(verdict, prov, wait) else "neutre"
    chips = []
    if walk:
        chips.append(("pas", f"arrivée {walk} sem.", "neutre"))
        if dead_walk:
            chips.append(("danger", f"−{dead_walk} en route", sense))
    cap = prov.get("cap") or 0
    # LA POINTE DE LA FICHE (stock_sense : ou la prevision mene la reserve
    # d'ici un mois), jamais la collecte de la semaine seule.
    way = stock_sense(prov)
    # Jamais verte a cote d'une faim annoncee (la pointe de la barre et de la
    # jauge : objectifs.food_account, render.band_gauges ; 2026-12-12, tour 8
    # ter) : elle monte, mais orange.
    up = "alerte" if verdict != "tient" and wait is None else "gain"
    chips.append(("vivres", f"réserve {band.stock:.0f}/{cap}", {1: up, -1: "perte"}.get(way, "neutre"), {1: "haut", -1: "bas"}.get(way, "")))
    weeks = prov.get("winter_weeks") or 0
    # L'HIVER, CE QUI EN RESTE QUAND IL EST LA (2026-12-12, tour 8 ter, le
    # testeur B : « hiver : encore 8 sem. » quand l'hiver n'avait pas
    # commence, la derniere semaine de l'automne ; le testeur A : le clan de
    # Nearsen mourait de faim a la fin de l'hiver, et rien ne disait combien
    # de temps encore) : « encore » seulement si c'est l'hiver ici ; la faim
    # au printemps maigre en cours (bands.provisions "lean_end") : ses
    # semaines.
    cold = state.world.hex_season(band.position) is Season.HIVER and not walk
    if prov["winter_in"] == 0 and prov.get("winter_end") and cold:
        chips.append(("hiver", f"hiver : encore {prov['winter_end']} sem.", "alerte" if winter < need - 0.5 else "neutre"))
    elif prov["winter_in"] == 0 and prov.get("winter_end"):
        chips.append(("hiver", f"hiver {prov['winter_end']} sem.", "alerte" if winter < need - 0.5 else "neutre"))
    elif weeks and prov["winter_in"] is not None:
        chips.append(("hiver", f"hiver {weeks} sem.", "alerte" if winter < need - 0.5 else "neutre"))
    elif verdict == "faim" and prov["winter_in"] is None and prov.get("lean_end") and not walk:
        chips.append(("printemps", f"printemps maigre {prov['lean_end']} sem.", "alerte"))
    if short >= 1 and dead > dead_walk and verdict != "faim":
        other = "sinon " if wait is not None else ""
        chips.append(("danger", f"{other}−{short} vivres, {population.lost_words(dead - dead_walk, band)}", sense))
    elif verdict == "faim" and dead:
        # QUAND (2026-12-12, tour 8 ter, le testeur A : « −2 morts » dans la
        # bulle de l'alerte, « −2 au printemps » sur la fiche) : le moment de la
        # pastille de la fiche (situations.starving_moment).
        chips.append(("danger", f"−{dead} {situations.starving_moment(prov)}", "perte"))
    if prov.get("larder", 0) >= 1 and not walk:
        kind = prov.get("larder_kind")
        chips.append((kind or "cache", f"+{prov['larder']} {'en cache' if kind == 'cache' else places.larder_word(kind, places.AT_LARDER)}", "gain"))
    if band.path:
        lift = sites.lift_on_leave(state, band)
        if lift is not None:
            chips.append(lift_chip(lift))
    rows.append((chip_row(chips), "pastilles"))
    # 3. Pourquoi : le creux d'abord (la collecte manque, mais pour un temps :
    # "la collecte ne la nourrit pas" serait faux), sinon la cause.
    why = ""
    dip = dip_parts(prov)
    # UN NOMBRE ANNONCE A SON POURQUOI (2026-12-11, tour 8 bis, sur la partie
    # de l'an 10 du testeur A : « −222 vivres, 25 morts » et pour pourquoi
    # « Creux : 137 dans 4 sem., puis remonte ») : un manque a venir se dit
    # par son compte (food_why) ; le creux reste sur la ligne de la fiche.
    owed = short >= 1 and verdict in ("vide", "loin") and food_count(prov) is not None
    if dip is not None and verdict in ("vide", "loin", "tient", "juste") and not owed:
        why = f"Creux : {prov['dip']} dans {max(1, prov['dip_at'])} sem., puis remonte ({dip[2]})"
    elif verdict in ("vide", "juste", "faim", "loin"):
        # La faim qui tue deja : aucun manque en vivres a faire, la cause en
        # mots.
        why = food_why(prov, it, walk, counted=verdict != "faim")
    if record and verdict != "faim":
        # LA FAIM DE L'ANNEE (2026-12-04 : les morts se voient sur la fiche) :
        # a la suite de ce qui vient si elle y tient, sinon a la place du pourquoi.
        past = record.split(" (")[0]
        head = rows[0][0]
        if len(head) + len(past) + 3 <= FOOD_LINE:
            rows[0] = (f"{head} · {past[:1].lower()}{past[1:]}", rows[0][1])
        elif not why:
            why = past
        elif len(why) + len(past) + 3 <= FOOD_LINE:
            why = f"{why} · {past[:1].lower()}{past[1:]}"
        else:
            rows.append((past, "mauvais"))
    if why:
        rows.insert(2, (why, "info" if why.startswith("Creux") else "alerte"))
    # 4. Le conseil, en une ligne (« gardez-la ici » : la premiere ligne le
    # dit deja).
    if wait is not None:
        pass
    elif tips:
        line = f"Conseil : {tips[0].get('line') or situations.tip_head(tips[0]['text'])}"
        if len(tips) > 1:
            # Un autre geste, s'il tient sur la ligne.
            alt = tips[1].get("line") or situations.tip_head(tips[1]["text"])
            if len(line) + len(alt) + 6 <= FOOD_LINE:
                line += f" · ou {alt}"
        rows.append((line, "conseil"))
    elif not walk and verdict in ("faim", "vide", "juste"):
        # AUCUN GESTE NE LA SAUVE (2026-12-09, tour 6, en jouant sa partie :
        # la bande du chef, 50 bouches, l'hiver de l'an 8, et la bulle se
        # taisait) : le plan a essaye Reunir, une terre a portee, ses gestes,
        # Scinder ; il le dit plutot que rien.
        rows.append((no_gesture_words(state, band), "alerte"))
    # Quatre lignes au plus : le conseil reste (la derniere), la faim de
    # l'annee qui ne tenait nulle part s'en va la premiere.
    if len(rows) > FOOD_ROWS:
        rows = rows[: FOOD_ROWS - 1] + rows[-1:]
    return [(text if tone == "pastilles" else francais.relire(text[:1].upper() + text[1:]), tone) for text, tone in rows]


def no_gesture_words(state, band) -> str:
    """AUCUN GESTE NE LA SAUVE, EN NOMMANT CE QUI EST POSSIBLE (2026-12-12,
    tour 8 ter, le testeur A : « Aucun geste sûr : … ni Réunir » quand
    « Réunir F » etait allume sur la fiche ; le joueur ne savait pas si ces
    boutons aideraient) : le plan d'hiver a essaye une terre a portee, et les
    gestes possibles ici ; ceux-ci ne suffisent pas. CE QUI RESTE A ESSAYER
    (2026-12-12, tour 8 quater, le testeur B : une bande reunie, « −55 en
    hiver », Scinder grise sans que rien ne dise pourquoi ni jusqu'a quand) :
    une bande soudee (bands.WELD_WEEKS apres Reunir) dit quand Scinder
    reviendra ; le plan essaiera alors de scinder, en deux ou en trois."""
    tried = []
    if _bands.merge_mates(state, band):
        tried.append("Réunir")
    if _bands.can_split(state, band.id):
        tried.append("Scinder")
    weld = _bands.welded_left(state, band)
    later = f" ; Scinder possible dans {weld} sem." if weld and band.population >= _bands.SPLIT_MIN_POP else ""
    if not tried:
        return f"Aucun geste sûr : pas de terre à portée{later}"
    verb = "ne suffit" if len(tried) == 1 else "ne suffisent"
    return f"Aucun geste sûr : pas de terre à portée ; {', '.join(tried)} {verb} pas{later}"


def no_gesture_chip(state, band) -> tuple:
    """LA PASTILLE DE LA FICHE QUAND AUCUN GESTE NE LA SAUVE (2026-12-12,
    tour 8 quater, le testeur B : quinze semaines de « −55 en hiver » seul
    sur la fiche, ni conseil ni « aucun geste sûr ») : « Scinder dans 3
    sem. » (soudee : bands.WELD_WEEKS) ou « aucun geste sûr » ; la bulle
    dit le reste (no_gesture_words)."""
    weld = _bands.welded_left(state, band)
    if weld and band.population >= _bands.SPLIT_MIN_POP:
        return ("scinder", f"Scinder dans {weld} sem.", "alerte")
    return ("danger", "aucun geste sûr", "alerte")


def food_count(prov: dict) -> dict | None:
    """LE COMPTE DU POURQUOI, EN NOMBRES RONDS QUI FONT LE NOMBRE ANNONCE
    (2026-12-11, tour 8 bis, le testeur A : « réserve 273 · −209 vivres ·
    Cause : la collecte, 35/sem. en moyenne pour 53 (sur 38 sem.) » ; son
    calcul, 273 − (53 − 35) × 38 = −411 ; la cause ne comptait que les
    semaines du manque, pas l'ete qui remplissait la reserve avant ; et
    « pour 53 » comptait les naissances, pour un clan de 47). Depuis
    aujourd'hui jusqu'a la derniere semaine du manque (ou jusqu'au plus bas,
    sans manque ; bands.provisions "count") : "lack", ce que la collecte
    donne de moins que ce que les bouches mangent, en tout (naissances
    comprises : ni moyenne ni bouches a dire) ; "weeks" ; "lost", ce que le
    plafond de la reserve fait perdre ; "larder", ce que la reserve du lieu
    donne. La reserve montree − lack − lost + larder − rot = −manque (ou le
    plus bas), a deux vivres pres (les arrondis) ; "rot" : ce qui s'en gate
    avant d'etre mange (larder est alors sa part d'aujourd'hui). None : pas
    de compte."""
    c = prov.get("count")
    if not c or c["weeks"] < 1:
        return None
    eaten = round(c["larder"])
    # UN NOMBRE POUR LE CAMPEMENT (2026-12-12, tour 8 quater, le testeur B :
    # « +145 au campement » puis « +138 du campement » dans la meme bulle) :
    # un manque mange toute sa part (la pastille : ce qu'il y a aujourd'hui),
    # moins ce qui se gate d'ici la (sites.keep_rate) ; le compte dit les deux.
    now = prov.get("larder", 0) if c["end"] == "short" and not prov.get("walk") else 0
    rot = now - eaten if now >= eaten + 1 else 0
    return {
        "end": c["end"], "weeks": c["weeks"], "lack": round(c["need"] - c["gain"]), "lost": round(c["lost"]),
        "larder": now if rot else eaten, "rot": rot, "until": _count_until(prov, c),
        # Le lieu partage avec d'autres bandes : tout ce qu'il garde (count_words).
        "larder_all": prov.get("larder_all", 0) if prov.get("larder_mates", 0) >= 1 else 0,
    }


def _count_until(prov: dict, c: dict) -> str:
    """JUSQU'OU VA LE COMPTE, EN MOTS QUAND C'EST UN MOMENT DE L'ANNEE (joue
    le 2026-12-11 : « vide en hiver (8 sem.) » sur la jauge et « d'ici 29
    sem. » sur la ligne, deux delais sur une fiche ; A, le matin : « vide
    dans 37 sem. » contre « sur 29 sem. ») : un manque se compte jusqu'a ce
    que la collecte nourrisse de nouveau, une a quatre semaines apres
    l'hiver le plus souvent (mesure sur trois parties : 135 fois sur 146) :
    « jusqu'au printemps », ou « jusqu'à la fin de l'hiver » ; le plus bas
    se dit a sa semaine, celle que la fiche donne (« au plus bas ... (dans
    20 sem.) ») ; un manque qui dure toute la prevision (LEAN_HORIZON) :
    « sur un an » ; sans hiver avant la fin du manque : la semaine."""
    weeks, start, end = c["weeks"], prov.get("winter_in"), prov.get("winter_end")
    if c["end"] == "short" and weeks >= LEAN_HORIZON:
        # Le manque dure toute la prevision (un desert) : sur un an.
        return "sur un an"
    if c["end"] == "short" and start is not None and weeks > start:
        return "jusqu'à la fin de l'hiver" if end is None or weeks <= end else "jusqu'au printemps"
    return f"d'ici {weeks} sem."


def food_cause(prov: dict, it: str = "la", walk: int = 0) -> dict:
    """LA CAUSE D'UN MANQUE, UNE FONCTION POUR LA FICHE ET LA BULLE (2026-12-11,
    tour 8 bis, les testeurs : la ligne de la fiche disait « Trop de bouches
    pour ces lieux l'hiver » et la bulle « la collecte, 35/sem. en moyenne
    pour 53 » (A) ; la fiche « 38 vivres par semaine pour 42 bouches » et la
    bulle « 34/sem. en moyenne pour 44 » (B) : deux causes, deux nombres ;
    situations.food_cause et food_why choisissaient chacun la sienne).
    {"kind" : "annee" (une mauvaise annee fait la moitie du manque au moins :
    annees), "bouches" (ses bouches trop cueillent ses lieux l'hiver),
    "ici" (la collecte d'ici ne la nourrit pas des aujourd'hui), "plafond"
    (sa reserve, meme pleine, ne passe pas l'hiver), "hiver", "collecte" (la
    saison qui baisse, des lieux trop cueillis) ; "tag" : ces mots pour la
    bulle, sans nombre ; "sentence" : pour la fiche, ses nombres sans
    vivres par semaine (un vivre par semaine multiplie ne fait pas le
    manque) ; "count" : food_count}. Les memes partout. L'ordre : la
    collecte d'aujourd'hui quand elle fait l'essentiel du manque
    (_today_weighs), la reserve trop petite, les bouches, la collecte
    d'aujourd'hui, l'hiver, la saison."""
    need, now, winter = prov["need"], prov["now"], prov["winter"]
    weeks = prov.get("winter_weeks") or 0
    there = "là-bas" if walk else "ici"
    cap_w = situations.cap_weeks(prov)
    count = food_count(prov)
    # La collecte d'aujourd'hui manque (pas un creux qui passe : dip_parts,
    # le pays trop cueilli se refait ; 2026-12-08, troisieme tour).
    today = not walk and now < need - 0.5 and dip_parts(prov) is None
    if _year_weighs(prov):
        kind, tag = "annee", annees.WORDS[prov["year"]]
        sentence = f"{francais.maj(tag)} : la collecte y perd {round(100 * (1 - annees.WILD[prov['year']]))} %"
    elif today and _today_weighs(prov, count):
        # Elle fait l'essentiel du manque (un desert) : elle d'abord, avant la
        # reserve et les bouches (« trop de bouches l'hiver » n'est pas ce qui
        # la vide maintenant).
        kind, tag = "ici", "dès aujourd'hui"
        sentence = f"La collecte d'ici ne {it} nourrit pas"
    elif situations.full_reserve(prov) and weeks:
        # La reserve pleine se dit par son plafond, en vivres comme la jauge,
        # et l'hiver en semaines (2026-12-10, tour 7 : « Reserve pleine : 10
        # semaines » se lisait « elle est pleine », la jauge aux deux tiers).
        kind, tag = "plafond", "réserve trop petite"
        sentence = (
            f"Sa réserve tient au plus {prov['cap']} vivres, {francais.nombre(cap_w, 'semaine')} de vivres ; l'hiver {there} en dure {weeks}"
            if cap_w < weeks else f"Même pleine, sa réserve ne passe pas l'hiver d'{there}"
        )
    elif prov.get("crowded"):
        # « trop de bouches » : le compte dit deja jusqu'au printemps, et la
        # ligne entiere tient dans la bulle (FOOD_LINE).
        kind, tag = "bouches", "trop de bouches"
        sentence = "Trop de bouches pour ces lieux l'hiver (ils donnent moitié moins)"
    elif today:
        kind, tag = "ici", "dès aujourd'hui"
        sentence = f"La collecte d'ici ne {it} nourrit pas"
    elif weeks and winter < need - 0.5:
        kind, tag = "hiver", f"l'hiver {there}"
        sentence = f"L'hiver {there} dure {francais.nombre(weeks, 'semaine')}"
    else:
        kind, tag = "collecte", ""
        sentence = "La collecte baisse avec la saison"
    return {"kind": kind, "tag": tag, "sentence": sentence, "count": count}


def _year_weighs(prov: dict) -> bool:
    """Ce qu'une mauvaise annee (annees) prend a la collecte fait-il au moins
    la moitie de ce qui manque ?"""
    year, c = prov.get("year", annees.ORDINAIRE), prov.get("count")
    if year >= annees.ORDINAIRE or not c:
        return False
    taken = c["gain"] * (1.0 / annees.WILD[year] - 1.0)
    return taken * 2 >= c["need"] - c["gain"] > 0


def _today_weighs(prov: dict, count: dict | None) -> bool:
    """Le manque de la collecte d'AUJOURD'HUI, jusqu'a l'hiver (ou tout le
    compte, sans hiver), fait-il au moins la moitie du manque compte ? (le
    desert : oui ; le testeur B, 41/sem. pour 42 et un hiver de trop de
    bouches : non, un vivre par semaine ne fait pas le manque)."""
    if count is None or count["lack"] <= 0:
        return True
    start = prov.get("winter_in")
    weeks = count["weeks"] if start is None else min(start, count["weeks"])
    return (prov["need"] - prov["now"]) * weeks * 2 >= count["lack"]


def count_words(count: dict, larder_kind=None) -> str:
    """LE COMPTE EN MOTS (food_count), ses nombres dans l'ordre du calcul
    (la reserve montree, moins ce qui manque a la collecte, moins ce que le
    plafond fait perdre, plus ce que le lieu donne) : « la collecte manque
    de 482 jusqu'au printemps » (la bulle et la ligne de la fiche ;
    _count_until)."""
    lack, lost, larder = count["lack"], count["lost"], count["larder"]
    place = places.larder_word(larder_kind, places.OF_LARDER)
    until = count.get("until") or f"d'ici {count['weeks']} sem."
    text = f"la collecte manque de {lack} {until}" if lack > 0 else f"la collecte donne {-lack} de plus {until}"
    if lost >= 1:
        # POURQUOI PERDUS (2026-12-12, tour 8 ter, les deux testeurs : « 22
        # perdus réserve pleine » ne se comprenait pas) : la collecte qui ne
        # tenait plus dans la reserve.
        text += f", {lost} perdus faute de place"
    if larder >= 1:
        # SA PART d'un lieu partage (2026-12-12, tour 8 ter, le testeur B : 178
        # mis au campement, « +129 du campement », rien sur les 49 autres :
        # le clan d'Arli y mangeait aussi).
        share = count.get("larder_all", 0)
        text += f", +{larder} {place}" + (f" (sa part sur {share})" if share >= larder + 1 else "")
        if count.get("rot", 0) >= 1:
            text += f", dont {count['rot']} se gâtent"
    return text


def food_why(prov: dict, it: str = "la", walk: int = 0, counted: bool = True) -> str:
    """LE POURQUOI D'UNE RESERVE QUI NE PASSE PAS, EN DONNEES QUI FONT LE
    NOMBRE (2026-12-11, tour 8 bis ; avant : tour 8, le testeur B, « −335
    vivres, 17 morts » et pour cause « 41/sem. pour 42 ») : le compte
    (food_count : la reserve montree, moins ce qui manque a la collecte
    d'ici la derniere semaine du manque, fait le manque annonce, ou le plus
    bas ; le joueur refait le calcul) et la cause en mots (food_cause : la
    meme que la ligne de la fiche) si elle tient sur la ligne : « Cause : la
    collecte manque de 482 jusqu'au printemps (trop de bouches) ». Sans
    compte (counted faux : la faim tue deja, aucun manque n'est annonce en
    vivres), la cause en mots."""
    cause = food_cause(prov, it, walk)
    count = cause["count"] if counted else None
    if count is None:
        words = cause["sentence"]
        text = f"Cause : {words[:1].lower()}{words[1:]}"
        if len(text) <= FOOD_LINE:
            return text
        return f"Cause : {cause['tag']}" if cause["tag"] else ""
    text = f"Cause : {count_words(count, prov.get('larder_kind'))}"
    if cause["tag"] and count["lost"] < 1 and count["larder"] < 1 and len(text) + len(cause["tag"]) + 3 <= FOOD_LINE:
        text += f" ({cause['tag']})"
    return text


def alert_rows(rows, who: str) -> list:
    """LA BULLE D'UNE ALERTE DES VIVRES (2026-12-09, apres le tour 6 : son
    titre, la phrase de l'alerte, disait deja ce que la premiere ligne
    redisait, "vivres epuises dans environ 32 sem." puis "Vide dans 32
    sem." : cinq lignes) : les lignes de la fiche (food_rows), la premiere
    precedee de qui ("Le clan de Nearsen : vide dans 32 sem., en plein
    hiver") ; c'est le titre, en gras, et il n'y en a pas d'autre. La faim
    de l'annee qui la suivait va a la ligne du pourquoi si elle y tient,
    sinon a sa place s'il n'y a pas de pourquoi, sinon s'en va (la fiche la
    dit). FOOD_ROWS lignes au plus."""
    if not rows:
        return []
    head, tone = rows[0]
    status, _sep, past = head.partition(" · ")
    out = [(f"{who} : {status[:1].lower()}{status[1:]}", tone)] + list(rows[1:])
    if past:
        why = next((k for k, (_text, t) in enumerate(out) if 2 <= k < len(out) - 1 and t in ("info", "alerte")), None)
        if why is not None and len(out[why][0]) + len(past) + 3 <= FOOD_LINE:
            out[why] = (f"{out[why][0]} · {past}", out[why][1])
        elif why is None and len(out) < FOOD_ROWS:
            at = len(out) - 1 if out[-1][1] == "conseil" else len(out)
            out.insert(at, (francais.relire(past[:1].upper() + past[1:]), "mauvais"))
    return out[: FOOD_ROWS - 1] + out[-1:] if len(out) > FOOD_ROWS else out


def advice_rows(tips) -> list:
    """LE CONSEIL EN ENTIER (la bulle de sa pastille, sur la fiche : la
    bulle des vivres le dit en une ligne, food_rows) : (texte, "conseil"),
    le premier geste puis un autre au plus ("Ou :")."""
    out = []
    # D'UN COUP D'OEIL (2026-12-11, tour 8 bis, le testeur A : sept lignes,
    # sur la jauge des vivres) : deux gestes au plus, sans titre ; chacun en
    # entier (ce qu'il garde, et s'il vient trop tard pour cet hiver).
    for k, tip in enumerate(tips[:2]):
        text = tip["text"]
        out.append((francais.relire(("Conseil : " if k == 0 else "Ou : ") + text[:1].lower() + text[1:] + "."), "conseil"))
    return out


def collect_rows(state, band, prov: dict) -> list:
    """LA BULLE DE LA COLLECTE, D'UN COUP D'OEIL (2026-12-09, tour 6 : quatre
    phrases ; comme la bulle des vivres, food_rows) : (texte, ton), trois
    lignes au plus : les nombres en pastilles (ce qu'elle trouve par semaine
    pour ses bouches, avec son sens ; l'hiver d'ici ; le chef), d'ou ils
    viennent (_share_words), et ce qu'un lieu trop cueilli donne."""
    walk = prov.get("walk") or 0
    now, need, winter = prov["now"], prov["need"], prov["winter"]
    weeks = prov.get("winter_weeks") or 0
    today = state.world.hex_season(band.position)
    season = "printemps" if today is Season.PRINTEMPS else season_fr(today).lower()
    sense = "gain" if now >= need + 0.5 else ("perte" if now < need - 0.5 else "neutre")
    chips = [("baies", f"{now:.0f} / sem. pour {need:.0f} ({season})", sense)]
    if weeks:
        chips.append(("hiver", f"hiver{' là-bas' if walk else ''} : {winter:.0f} / sem.", "alerte" if winter < need - 0.5 else "neutre"))
    mult = chiefs.band_food(band)
    if band.leader is not None and abs(mult - 1.0) > 1e-6:
        pct = round((mult - 1.0) * 100)
        chips.append(("chef", f"chef {'+' if pct > 0 else '−'}{abs(pct)} %", "gain" if pct > 0 else "perte"))
    rows = [(chip_row(chips), "pastilles"), (_share_words(state, band), "info")]
    if prov.get("crowded") or prov.get("worn") or prov.get("shared"):
        rows.append(("Un lieu trop cueilli donne moitié moins.", "alerte" if prov.get("crowded") or prov.get("worn") else "info"))
    return rows


def _share_words(state, band) -> str:
    """D'OU VIENT LA COLLECTE (2026-12-08, troisieme tour, le testeur : deux
    moities d'une bande au meme endroit, 42 vivres pour l'une, 27 pour
    l'autre) : combien de lieux autour d'elle (son point : points.around ;
    deux bandes voisines n'ont pas tout a fait les memes), lesquels elle
    partage et avec qui (sim.collect_food_steps : au prorata des bouches).
    Une ligne (collect_rows)."""
    she = _she(state, band)
    around = "d'elle" if she == "elle" else "de lui"
    hexes = forage_hexes(state, band)
    mine = set(hexes)
    world = state.world
    reach = 2 * FORAGE_RADIUS + 2
    row = band.position.r
    shared, sharers = set(), []
    for other in sorted(state.bands.values(), key=lambda b: b.id):
        if other.id == band.id or other.population <= 0:
            continue
        # Trop loin en lignes : trop loin (la distance n'est jamais moindre
        # que l'ecart des lignes ; le monde ne se replie qu'en largeur).
        if abs(other.position.r - row) > reach:
            continue
        if hex_distance_wrapped(other.position, band.position, world.width, world.wrap_x) > reach:
            continue
        common = mine & set(forage_hexes(state, other))
        if common:
            shared |= common
            sharers.append(other)
    if not sharers:
        alone = "à elle seule" if she == "elle" else "à lui seul"
        return f"{len(hexes)} lieux autour {around}, {alone}"
    names = [_who(state, b) if b.tribe_id == band.tribe_id else "des étrangers" for b in sharers]
    names = list(dict.fromkeys(names))
    who = ", ".join(names[:-1]) + " et " + names[-1] if len(names) > 1 else names[0]
    many = "tous" if len(shared) >= len(hexes) else f"{len(shared)}"
    return francais.relire(f"{len(hexes)} lieux autour {around} : {many} aussi cueillis par {who}")


def _empty_words(prov: dict) -> str:
    """L'alerte en donnees, comme la nouvelle (situations.loss_words ;
    2026-12-10, tour 7, le testeur : "vivres epuises dans environ..." coupe
    dans la colonne) : "-13 en hiver" ; "vivres epuises" quand la reserve est
    deja a 0 (bands.emptied)."""
    if emptied(prov):
        return "réserve vide"
    return situations.loss_words(prov) or f"vide dans {francais.environ(prov['out'], 'sem.', 'sem.')}"


def _clan_food(state, site) -> float:
    """Les vivres que ses clans proches donneront a ce village, son grenier
    vide (sites.givers, feed_village)."""
    return sum(more for more, _b in sites.givers(state, site))


def village_way_out(state, site, band) -> dict:
    """LE GESTE QUI SAUVE UN VILLAGE DE LA FAIM (2026-12-21 ; le testeur :
    « Disette en vue » sans un mot de plus, et le clic n'y menait pas) :
    {"tip", "action"} de l'alerte. Quand, combien ; puis Rationner s'il se
    prend, avec ce qu'il change (villages.low_if_rationed), et le clic y mene ;
    sinon les equipes a rendre aux champs, le grain a acheter, au village."""
    at, low = villages.food_low(state, site, band)
    # LES BRAS DES METIERS (joue, 2026-12-21, une annee maigre : les bucherons
    # rendus aux champs au printemps, personne ne meurt ; a l'automne, 25
    # perdus) : tant que les champs poussent, ce que la recolte y gagne.
    crafts = any(n > 0 for cid, n in goods.teams(site).items() if cid != "pecheurs")
    gain = villages.hands_gain(state, site, band) if crafts else 0.0
    hands = "rendez les équipes de métier aux champs" + (f" (récolte +{round(gain)})" if gain >= band.population else "")
    # CE QUE LA FAIM COUTERA, EN GENS (2026-12-21, le troisieme testeur : « il
    # manquera 1 sem. », puis 12 morts et 12 partis) : villages.hunger_toll.
    empty, lost = villages.hunger_toll(state, site, band)
    if lost:
        when = "dès maintenant" if empty <= 0 else f"dans {empty} sem."
        tip = f"La faim {when} : environ {francais.nombre(lost, 'perdu')} (morts ou partis) d'ici la récolte."
    else:
        tip = f"Au plus bas {'dès maintenant' if at <= 0 else f'dans {at} sem.'}, {villages.weeks_left(low)}."
    # LES VIVRES DES CLANS (meme testeur : 4 769 vivres chez les clans, le
    # grenier a 0) : ses clans proches le nourriront (sites.feed_village ;
    # hunger_toll les compte deja).
    clans = _clan_food(state, site)
    pour = f" Grenier vide, vos clans proches le nourriront ({round(clans)} vivres de trop)." if clans >= band.population else ""
    if decisions.status(state, site.tribe_id, "rationner")[0] == "possible":
        _e, saved_lost = villages.hunger_toll(state, site, band, villages.ration_weeks(state, site, band))
        saved = villages.low_if_rationed(state, site, band)
        said = f"environ {francais.nombre(saved_lost, 'perdu')}" if saved_lost else villages.weeks_left(saved)
        also = f" Équipes de métier aux champs : récolte +{round(gain)}." if gain >= band.population else ""
        return {"tip": f"{tip} Rationner : {said}.{also}{pour} Clic : Rationner.", "action": "dec_open:rationner"}
    tip += pour
    if decisions.rationing(state, site.tribe_id):
        tip += " On rationne déjà."
    # Les autres gestes, ceux qui se prennent (la bulle ne disait que
    # d'acheter du grain, a un village sans argent).
    ways = []
    if crafts:
        ways.append(hands)
    elif goods.teams_of(site, "pecheurs") < goods.max_teams(state, site, "pecheurs"):
        ways.append("mettez des équipes à la pêche")
    if decisions.grain_possible(state, site.tribe_id):
        # La decision meme (2026-12-21, le troisieme testeur : conseille, et
        # la decision disait « Personne à portée n'a de grain de trop »).
        ways.append("achetez du grain")
    if ways:
        tip += f" {francais.maj(', '.join(ways))}."
    return {"tip": f"{tip} Clic : l'écran du village.", "action": f"vil_open:{site.id}"}


def clan_way_out(state, band) -> str:
    """LE GESTE QUI RETIENT UN CLAN QUI VA PARTIR (2026-12-21, le deuxieme
    testeur : la bulle redisait le titre, « part dans environ 4 mois », et
    rien a faire) : Honorer et ce que cela change (chiefs.honor_text), ou
    pourquoi pas aujourd'hui ; et, s'il obeit et que le village a des toits,
    venir y vivre, avec ce qui manquera au grenier."""
    why = chiefs.can_honor(state, band.id)
    said = f"Honorer : {chiefs.honor_text(state, band)}" if not why else f"Honorer : pas encore ({why[:1].lower()}{why[1:]})."
    home = _bands.home_of(state, band)
    if home is not None and chiefs.obeys(state, band) and chiefs.room_at(state, band, home) >= 0:
        site = villages.site_of(state, home)
        low = villages.low_with(state, site, home, [band])
        said += f" Ou au village (Maj + clic dessus) : avant la récolte, {villages.weeks_left(low)}."
    return f"{said} Clic : ce clan, dans Tribu."


def _alertes(state, tribe) -> list[dict]:
    tid = tribe.id
    out = []
    leaving = []
    for band in sorted(state.bands.values(), key=lambda b: b.id):
        if band.tribe_id != tid or band.population <= 0:
            continue
        if band.village:
            site = villages.site_of(state, band)
            if site is None:
                continue
            name = villages.name(site)
            if siege.lines(state, site):
                out.append({"key": f"siege:{site.id}", "text": f"{name} est assiégé", "tone": "danger", "icon": "combat", "action": f"vil_open:{site.id}"})
            hunger = band_hunger(state, band)
            if hunger == "famine":
                way = village_way_out(state, site, band)
                dead, _ago = population.famine_dead(band, state.tick_count)
                if dead:
                    # Le compte de la ligne est celui d'un an (2026-12-21, le
                    # troisieme testeur : 23 ici, 15 au Journal, qui regroupe les
                    # semaines de l'annee en cours).
                    gone = population.famine_gone(band, state.tick_count)
                    way["tip"] = f"En un an : {francais.nombre(dead, 'mort')} de faim" + (f", {francais.nombre(gone, 'parti')}" if gone else "") + f". {way['tip']}"
                out.append({"key": f"faim:{band.id}", "text": starved(state, band, f"{name} meurt de faim", name), "tone": "danger", "icon": "famine", "order": (0, 0.0), **way})
            elif hunger == "disette":
                out.append({"key": f"faim:{band.id}", "text": f"Disette en vue à {name}", "tone": "alerte", "icon": "grenier", "order": (2, 0.0), **village_way_out(state, site, band)})
            elif starved_lately(state, band):
                out.append({"key": f"faim:{band.id}", "text": starved(state, band, name, name), "tone": "alerte", "icon": "famine", "action": f"vil_open:{site.id}", "order": (2, 0.0), "tip": FED_AGAIN})
            if villages.stability(state, site, band) < villages.UNREST:
                out.append({"key": f"agite:{site.id}", "text": f"Agitation à {name}", "tone": "alerte", "icon": "danger", "action": f"vil_open:{site.id}"})
            continue
        who = band.leader.name if band.leader is not None else f"bande {band.id}"
        what = "La troupe" if band.kind == "armee" else ("La bande" if chiefs.is_chief_band(state, band) else "Le clan")
        hunger = band_hunger(state, band)
        # La disette PREVUE (2026-12-02) : la reserve ne passera pas l'hiver
        # (bands.food_warning) ; des semaines avant les premiers morts. UNE
        # REGLE (2026-12-12, tour 8 quater, le testeur A : « réserve à la
        # limite » ici, « −2 au printemps » en rouge sur la fiche) : l'alarme
        # de la fiche (hunger_alarm), dite par ses morts et leur saison.
        # Elle passe quand les autres suivent leur fiche (waiting_on) : la
        # colonne ne le dit pas comme un risque ; l'alerte des autres reste.
        if band.kind == "armee":
            warn = food_warning(state, band) if hunger != "famine" else None
            waits = False
        else:
            seen = band_food(state, band)
            waits = seen is not None and seen.get("waits") is not None
            warn = seen["prov"] if hunger != "famine" and hunger_alarm(state, band) == "morts" else None
        if hunger == "" and band.kind != "armee" and famine_recent(state, band) and band.stock < band.population:
            # La faim a tue ces derniers jours, mais la collecte suffit de
            # nouveau (2026-12-02, le testeur : "Elle meurt de faim" et
            # "Collecte 43/42"), sans reserve. Une bande qui a de quoi manger
            # (une reunion : 2026-12-08, troisieme tour) n'est pas "a se
            # remettre" : la prevision dit le reste.
            out.append({
                "key": f"faim:{band.id}", "text": starved(state, band, f"{what} {francais.de(who)} se remet de la faim", f"{what} {francais.de(who)}"), "tone": "alerte", "icon": "famine",
                "action": f"tribe_see:{band.id}",
                "tip": "La faim a tué ces dernières semaines. La collecte nourrit de nouveau tout le monde, mais il n'y a aucune réserve : restez sur une terre qui nourrit.",
            })
        elif hunger == "famine":
            # La bulle : la phrase de la fiche (band_food), avec Reunir quand
            # une bande riche est tout pres (situations.winter_tips).
            view = band_food(state, band)
            out.append({
                "key": f"faim:{band.id}", "text": starved(state, band, f"{what} {francais.de(who)} meurt de faim", f"{what} {francais.de(who)}"), "tone": "danger", "icon": "famine",
                "action": f"tribe_see:{band.id}", "order": (0, 0.0), "tip": view["line"] if view is not None else "",
                "rows": view["rows"] if view is not None else [], "who": f"{what} {francais.de(who)}",
            })
        elif warn is not None:
            # Le meme nombre que la fiche de la bande (band_food) et la bulle
            # des vivres (food_state) : la semaine ou la reserve s'epuise.
            # LA BULLE : celle de la fiche (band_food "rows" : les memes lignes
            # courtes, le meme plan d'hiver ; 2026-12-09, tour 6, le testeur :
            # l'alerte disait "Eloignez", la fiche "Menez-le a 4 lieues").
            view = band_food(state, band)
            out.append({
                "key": f"faim:{band.id}", "text": f"{what} {francais.de(who)} : " + _empty_words(warn),
                "tone": "danger" if warn["out"] <= 4 else "alerte", "icon": "famine", "action": f"tribe_see:{band.id}",
                "tip": situations.food_warning_text(state, band, warn), "order": (1, warn["out"]),
                "rows": view["rows"] if view is not None else [], "who": f"{what} {francais.de(who)}",
            })
        elif band.kind != "armee" and not waits and food_verdict(provisions(state, band)) == "juste":
            # A LA LIMITE (2026-12-08) : un risque, dans la colonne comme a la
            # fiche (band_food) et dans la barre (food_state).
            view = band_food(state, band)
            out.append({
                "key": f"faim:{band.id}", "text": f"{what} {francais.de(who)} : réserve à la limite", "tone": "alerte", "icon": "famine",
                "action": f"tribe_see:{band.id}", "tip": view["tip"] if view is not None else "",
                "rows": view["rows"] if view is not None else [], "who": f"{what} {francais.de(who)}",
                "order": (2, margin_weeks(view["prov"])) if view is not None else (2, 0.0),
            })
        elif hunger == "disette" and band.kind == "armee":
            # Une TROUPE dont la collecte ne suffit pas et la reserve baisse
            # (sim.band_hunger) : sa fiche le dit (band_food, troops). Un clan
            # ou une bande : la prevision decide seule (2026-12-08, troisieme
            # tour, le testeur : "vivres epuises dans 52 sem." en alerte, pour
            # un manque qui passait avec le pays refait, ou une bande en
            # marche vers une terre plus riche).
            view = band_food(state, band)
            prov = view["prov"] if view is not None else None
            if prov is not None and prov["out"] is not None:
                text = f"{what} {francais.de(who)} : " + _empty_words(prov)
            else:
                text = f"{what} {francais.de(who)} : collecte insuffisante"
            out.append({
                "key": f"faim:{band.id}", "text": text, "tone": "alerte", "icon": "famine", "action": f"tribe_see:{band.id}",
                "tip": view["line"] if view is not None else "",
                "rows": view["rows"] if view is not None else [], "who": f"{what} {francais.de(who)}",
            })
        elif starved_lately(state, band):
            out.append({
                "key": f"faim:{band.id}", "text": starved(state, band, "", f"{what} {francais.de(who)}"), "tone": "alerte", "icon": "famine",
                "action": f"tribe_see:{band.id}", "order": (3, 0.0), "tip": FED_AGAIN,
            })
        if not chiefs.is_chief_band(state, band) and band.kind != "armee":
            clan = chiefs.clan_view(state, band)
            # Sa carte posee (avant ou apres le village : chiefs.asked), la
            # carte le dit seule (joue, 2026-12-22 : « Diansen attend votre
            # réponse pour… » sous « Le clan veut partir », une chose deux fois).
            if clan["risk"] >= 3 and not chiefs.asked(state, band):
                leaving.append((clan["months"] if clan["months"] is not None else 0, band.id, who, clan["when"]))
    if len(leaving) == 1:
        _m, bid, who, when = leaving[0]
        out.append({
            "key": f"part:{bid}", "text": f"Le clan {francais.de(who)} {when or 'veut partir'}", "tone": "danger", "icon": "tribu",
            "action": f"clan_open:{bid}", "tip": clan_way_out(state, state.bands[bid]),
        })
    elif leaving:
        # Une ligne pour tous (une chose, un endroit) ; qui et quand : la bulle ;
        # le geste : l'onglet, sur le premier qui part.
        leaving.sort()
        out.append({
            "key": "part", "text": f"{len(leaving)} clans vont partir", "tone": "danger", "icon": "tribu", "action": f"clan_open:{leaving[0][1]}",
            "tip": " · ".join(f"{who} : {when or 'veut partir'}" for _m, _b, who, when in leaving) + ". Clic : le premier, dans Tribu, où l'honorer.",
        })
    # « Aucun savoir à l'étude » n'est plus une alerte (2026-12-20, une chose,
    # un endroit) : le bouton « Choisir un savoir » de la barre le dit.
    if treasury_alert(state):
        out.append({"key": "solde", "text": "La solde n'est pas payée", "tone": "danger", "icon": "pieces", "action": "tab_tresor"})
    if wars_alert(state):
        # Qui (2026-12-20 : la ligne du journal, « Les Nomou déclarent la
        # guerre... », ne vient plus a l'ecran ; l'alerte seule le dit).
        foes = war_news(state)
        text = f"Les {state.tribes[foes[0]].name} vous font la guerre" if len(foes) == 1 else f"{len(foes)} peuples vous font la guerre"
        out.append({"key": "guerre", "text": text, "tone": "danger", "icon": "combat", "action": "tab_guerres"})
    else:
        # LA GUERRE QUI DURE GARDE SA LIGNE (2026-12-20, le testeur 2 de la
        # 0.37 : « 3 peuples vous font la guerre » s'en allait apres huit
        # semaines, moins d'une seconde a la vitesse 5, et plus rien ne la
        # disait) : orange, la derniere des alertes.
        wars = guerre.wars_of(state, tid)
        if wars:
            text = f"En guerre contre les {state.tribes[wars[0]].name}" if len(wars) == 1 else f"En guerre contre {len(wars)} peuples"
            out.append({"key": "guerre", "text": text, "tone": "alerte", "icon": "combat", "action": "tab_guerres", "order": (10, 0.0)})
    # Les plus graves d'abord ; a gravite egale, les vivres dans l'ordre de
    # la bulle de la barre (food_state) : le vide le plus proche, puis la
    # marge la plus mince (2026-12-08, joue : la colonne et la barre ne
    # nommaient pas le meme clan en premier).
    out.sort(key=lambda a: (GRAVITY.get(a["tone"], 3), a.get("order", (9, 0.0))))
    return out
