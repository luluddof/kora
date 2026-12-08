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

from src.kora import francais, learning, points, sites, tech, villages
from src.kora import chiefs, diplo, guerre, money, siege, situations, systems
from src.kora import decisions, grain, population
from src.kora.bands import can_split, emptied, food_verdict, food_warning, margin_weeks, provisions, short_now, tight_later
from src.kora.gamestate import between
from src.kora.sim import band_hunger, famine_recent, hunger_line
from src.kora.log import season_fr
from src.kora.types import Season
from src.kora.vision import is_explored

# Les savoirs du chemin (tech.py) : les campements, les semailles.
CAMP_TECH = "huttes"
VILLAGE_TECH = "semis"
# Au plus tant d'alertes a la fois (les plus graves).
MAX_ALERTS = 4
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
    if hit is not None and hit[0] == stamp:
        value = hit[1]
    else:
        value = make()
    box[key] = (stamp, value, now)
    return value


def _stamp(state, tribe) -> tuple:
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
    for b in state.bands.values():
        world_pop += b.population
        if b.tribe_id == state.viewer:
            mine += 1
            people += b.population
            food += b.stock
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
    )


# --- le chemin du premier village ------------------------------------------------------


def _tech_detail(state, tribe, tid: str) -> list[tuple[str, bool]]:
    """Ce qu'il faut encore pour un savoir : (ligne, faite)."""
    t = tech.TECHS.get(tid)
    if t is None:
        return []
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
    return _memo(state, "chemin", _stamp(state, tribe), lambda: _chemin(state, tribe))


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
        "title": f"Savoir camper ({tech.TECHS[CAMP_TECH].name})",
        "done": camp_ok,
        "lines": [] if camp_ok else _tech_detail(state, tribe, CAMP_TECH),
        "tech": CAMP_TECH,
    })
    # 2. Premieres semailles.
    sow_ok = know.villages > 0
    steps.append({
        "title": f"Apprendre {tech.TECHS[VILLAGE_TECH].name}",
        "done": sow_ok,
        "lines": [] if sow_ok else _tech_detail(state, tribe, VILLAGE_TECH),
        "tech": VILLAGE_TECH,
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
            where = ("Ici même : la bande est près d'une terre à cultiver (clic : la voir)", False)
        else:
            where = (f"La plus proche que vous connaissez : à {francais.lieues(spot[1])} {spot[2]} (clic : la voir)", False)
        if spot is not None:
            action = f"place:{spot[0].q}:{spot[0].r}"
        lines = [where]
        lines.append(("Après le savoir des campements : Camper [C] sur la fiche de la bande", False) if not camp_ok
                     else ("Posez-y un campement : Camper [C] sur la fiche de la bande", False))
    steps.append({
        "title": "Un campement sur une terre à cultiver", "done": camp is not None, "lines": lines, "action": action,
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
                lines.append(("Après Premières semailles : Village [V] sur la fiche de la bande", False))
            else:
                lines.append(("Tout est prêt : Village [V] sur la fiche de la bande", True))
    elif biggest.population < villages.MIN_FOUND_POP:
        lines.append((f"Une bande de {villages.MIN_FOUND_POP} personnes au moins (la plus grande : {biggest.population})", False))
    else:
        lines.append(("Les étapes 1 à 3 faites : Village [V] sur la fiche de la bande, sur ce campement", False))
    steps.append({
        "title": "Fonder le village [V]", "done": False, "lines": lines, "action": action,
        "tip": f"Une bande de {villages.MIN_FOUND_POP} personnes au moins, sur un de vos campements près d'une terre à cultiver, avec Premières semailles : le bouton Village [V] de sa fiche s'allume.",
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
# dizaines de semaines de points. Elle se dit dans la colonne de gauche (une
# alerte qui reste tant que rien n'est choisi) et dans la nouvelle du savoir
# (partie.Play._research_news).

# Les savoirs possibles nommes dans l'alerte et la nouvelle.
NEXT_TECHS = 3


def research_idle(state, tid: int | None = None) -> bool:
    """Le peuple n'etudie rien alors qu'un savoir peut l'etre."""
    tid = state.viewer if tid is None else tid
    tribe = state.tribes.get(tid)
    if tribe is None:
        return False
    if tribe.learning and tribe.learning in tech.TECHS and tribe.learning not in tribe.knowledge:
        return False
    return bool(learning.available(state, tid))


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
    ids = learning.available(state, tid)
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
    more = len(learning.available(state, tid)) - len(shown)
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


def wars_alert(state) -> bool:
    me = state.viewer
    for enemy in guerre.wars_of(state, me):
        pact = next((p for p in diplo.pacts_between(state, me, enemy) if p.kind == guerre.WAR), None)
        if pact is not None and pact.payer != me and state.tick_count - pact.since <= WAR_NEWS:
            return True
    return False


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
    if money.has_money(state, tid) and grain.sellers(state, tid):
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


def _who(state, band) -> str:
    lead = band.leader.name if band.leader is not None else ""
    what = "la troupe" if band.kind == "armee" else ("la bande" if chiefs.is_chief_band(state, band) else "le clan")
    return f"{what} {francais.de(lead)}" if lead else what


def _she(state, band) -> str:
    # "la bande... si elle reste", "le clan... s'il reste" (2026-12-03 :
    # "Les vivres de le clan d'Urraur... si elle reste", vu en jouant).
    return "elle" if band.kind == "armee" or chiefs.is_chief_band(state, band) else "il"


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
        if hunger == "famine":
            # band_hunger : des morts recents ET la collecte d'ici ne suffit pas.
            starving.append(band)
        elif verdict == "vide":
            soon.append((band, prov))
        elif verdict == "juste":
            tight.append((band, prov))
        elif verdict == "loin":
            later.append((band, prov))
        elif tight_later(prov):
            next_winter.append((band, prov))
        if view is not None:
            rank = {"faim": 0, "vide": 1, "juste": 2, "loin": 3}.get(view["verdict"], 3.5 if tight_later(prov) else 4)
            # A rang egal, la plus pressee d'abord (comme la phrase du haut :
            # la reserve qui se vide le plus tot, la marge la plus mince).
            if prov is None:
                soonest = 0.0
            elif view["verdict"] == "juste" or tight_later(prov):
                soonest = margin_weeks(prov)
            else:
                soonest = prov["out"] if prov.get("out") is not None else 999.0
            rows.append(((rank, soonest), f"{_cap(_who(state, band))} : {band.stock:.0f} vivres, {view['note']}", view["tone"]))
    rows = [(text, tone) for _rank, text, tone in sorted(rows, key=lambda r: r[0])]
    danger = len(starving) + len(soon) + len(tight) + len(dearth)

    who = lambda band: _who(state, band)  # noqa: E731
    she = lambda band: _she(state, band)  # noqa: E731

    def nomad_advice(band) -> str:
        tips = ["changez de terre pour une plus riche"]
        tips.extend(systems.parts(systems.FOOD_ADVICE, state, band))
        if can_split(state, band.id):
            tips.append("scindez la bande")
        return ", ".join(tips[:-1]) + " ou " + tips[-1] if len(tips) > 1 else tips[0]

    def village_advice() -> str:
        tips = village_tips(state, tid)
        return " ou ".join(tips) if tips else "tenez jusqu'à la récolte"

    def stay(band) -> str:
        return "si elle reste où elle est" if she(band) == "elle" else "s'il reste où il est"

    def done(tone: str, text: str) -> dict:
        return {"tone": tone, "text": francais.relire(text), "rows": rows, "danger": danger}

    if starving:
        band = starving[0]
        it = "la" if she(band) == "elle" else "le"
        return done("mauvais", f"La faim tue chez {who(band)} : la collecte ne {it} nourrit pas. " + _cap(nomad_advice(band)) + ".")
    if any(famine for _n, famine in dearth):
        name = next(n for n, famine in dearth if famine)
        return done("mauvais", f"{name} a faim : des gens meurent. " + _cap(village_advice()) + ".")
    if soon:
        band, warn = min(soon, key=lambda bw: bw[1]["out"])
        if emptied(warn):
            return done("alerte", f"Les vivres de {who(band)} sont épuisés : la faim vient cette semaine, {stay(band)}. " + _cap(nomad_advice(band)) + ".")
        when = "" if short_now(band, warn) else situations.when_empty(warn, she(band) != "elle", short=True) or " (l'hiver)"
        return done("alerte", f"Les vivres de {who(band)} seront épuisés dans {francais.environ(warn['out'], 'semaine')}{when}, {stay(band)}. " + _cap(nomad_advice(band)) + ".")
    if dearth:
        return done("alerte", f"Disette en vue à {dearth[0][0]} : le grenier ne tiendra pas jusqu'à la récolte. " + _cap(village_advice()) + ".")
    if tight:
        band, prov = min(tight, key=lambda bp: margin_weeks(bp[1]))
        if prov["out"] is None:
            low = f"au plus bas, il lui restera environ {prov['low']} vivres, moins d'une semaine"
        else:
            low = f"sa réserve tomberait à zéro dans {francais.environ(prov['out'], 'semaine')}"
        il = she(band)
        return done("alerte", f"À la limite : si {who(band)} reste où {il} est, {low}. Un imprévu et la faim viendra. " + _cap(nomad_advice(band)) + ".")
    if later:
        band, prov = min(later, key=lambda bp: bp[1]["out"])
        return done("info", f"Les vivres de {who(band)} ne passeraient pas l'hiver qui vient {stay(band)} : épuisés dans {francais.environ(prov['out'], 'semaine')}.")
    if next_winter:
        band, prov = min(next_winter, key=lambda bp: margin_weeks(bp[1]))
        return done("info", f"L'hiver prochain sera à la limite pour {who(band)}, {stay(band)} : au plus bas, environ {prov['low']} vivres. Remplissez sa réserve d'ici là.")
    if nomads:
        return done("bon", "Vos bandes passent l'hiver là où elles sont.")
    return done("bon", "Aucun village ne manquera de grain d'ici la récolte.")


# --- les vivres d'UNE bande, tels que l'ecran les dit (2026-12-04) ----------------------
# Les testeurs : la fiche de la bande disait "de quoi tenir 10 semaines" et "14
# de plus que le besoin" a l'automne, pour un hiver de 12 semaines ou la
# collecte tombait a 13 sur 37 ; la bande est morte de faim au printemps sans
# que rien ne l'ait dit. La fiche divisait la reserve par le besoin, l'alerte
# rejouait les saisons. Maintenant UNE prevision (bands.provisions) et UNE
# facon de la dire (band_food) : la jauge des vivres, sa ligne et sa bulle, la
# jauge de la collecte, la colonne de gauche, la bulle de la barre du haut.
FOOD_TONES = {"vide": "alerte", "loin": "alerte", "juste": "alerte", "tient": "bon"}


def band_food(state, band) -> dict | None:
    """La prevision des vivres d'une bande (ou d'une troupe), en mots :
    {"verdict" (bands.food_verdict, ou "faim"), "tone" ("bon", "alerte",
    "mauvais"), "note" (la jauge : quelques mots), "line" (la ligne de la
    fiche, deux lignes au plus), "tip" (la bulle : tout), "collect_note",
    "collect_tone", "collect_tip", "prov"}. None : un village (son ecran).
    Gardee comme l'alerte et la barre (_memo : au milieu d'une semaine,
    celle d'entre deux semaines)."""
    lead = band.leader.pid if band.leader is not None else None
    stamp = (state.step, state.tick_count, band.position, band.population, round(band.stock, 3), band.famine_tick, lead, band.kind, band.village)
    box = state.__dict__.get("_objectifs")
    if box is not None and len(box) > 512:
        box.clear()
    return _memo(state, f"bande:{band.id}", stamp, lambda: _band_food(state, band))


def _band_food(state, band) -> dict | None:
    prov = provisions(state, band, troops=True)
    if prov is None:
        return None
    hunger = band_hunger(state, band)
    verdict = food_verdict(prov)
    she = _she(state, band)
    it = "la" if she == "elle" else "le"
    # "S'il hiverne", jamais "Si il" (vu en jouant, 2026-12-04).
    si = "Si elle" if she == "elle" else "S'il"
    out, low, need, now, winter = prov["out"], prov["low"], prov["need"], prov["now"], prov["winter"]
    clan = she != "elle"
    if verdict in ("vide", "loin"):
        tone = "mauvais" if out <= 4 else "alerte"
        note = f"épuisés dans {out} sem."
        when = situations.when_empty(prov, clan, short=True)
        if emptied(prov):
            # Deja 0 vivres : pas "epuises dans 1 semaine" (bands.emptied).
            note = "épuisés"
            cause = f"La collecte d'ici ne {it} nourrit pas ({now:.0f} vivres par semaine pour {need:.0f} bouches) : plus" if short_now(band, prov) else "Plus"
            line = f"{cause} de vivres, la faim vient cette semaine ; il en manquera environ {prov['short']}."
        elif short_now(band, prov):
            line = f"La collecte d'ici ne {it} nourrit pas ({now:.0f} vivres par semaine pour {need:.0f} bouches) : vivres épuisés dans environ {francais.nombre(out, 'semaine')}."
        elif prov["winter_in"] == 0:
            end = prov["winter_end"]
            before = f", avant la fin de l'hiver ici (dans environ {francais.nombre(end, 'semaine')})" if end and out <= end else when
            line = f"Vivres épuisés dans environ {francais.nombre(out, 'semaine')}{before} : il en manquera environ {prov['short']}."
        else:
            line = f"{si} hiverne ici, vivres épuisés dans environ {francais.nombre(out, 'semaine')}{when} : l'hiver n'y donne que {winter:.0f} vivres par semaine pour {need:.0f} bouches."
        tip = situations.food_warning_text(state, band, prov)
    elif verdict == "juste":
        # A LA LIMITE : un risque, pas une reussite (2026-12-08, le testeur :
        # "passe l'hiver tout juste, au plus bas environ 31 vivres", puis 2
        # morts ; bands.TIGHT_WEEKS, SHORT_TIGHT).
        tone, note = "alerte", "à la limite"
        if out is None:
            line = f"À la limite : {si.lower()} reste ici, au plus bas il restera environ {low} vivres (dans {francais.nombre(max(1, prov['low_at']), 'semaine')}), moins d'une semaine de vivres."
        else:
            line = f"À la limite : {si.lower()} reste ici, sa réserve tomberait à zéro dans environ {francais.nombre(out, 'semaine')}{situations.when_empty(prov, clan, short=True)}."
        tip = situations.food_warning_text(state, band, prov)
    elif tight_later(prov):
        # A la limite, mais pour un hiver encore loin (bands.tight_later) :
        # orange, sans alerte ; ce qu'il faut faire d'ici la.
        tone, note = "alerte", "juste l'hiver prochain"
        after = f"dans {francais.nombre(max(1, prov['low_at']), 'semaine')}"
        line = f"{si} reste ici, l'hiver prochain sera à la limite : au plus bas, environ {low} vivres ({after})."
        full = prov.get("cap") is not None and band.stock >= situations.FULL_SHARE * prov["cap"]
        todo = "Même pleine, sa réserve ne suffira pas : hivernez sur une terre plus riche, ou scindez la bande." if full else "Remplissez la réserve d'ici là, ou hivernez sur une terre plus riche."
        tip = f"{line} Moins d'une semaine de vivres : un imprévu (une naissance, un voisin qui cueille au même endroit) et la faim viendra. {todo}"
    else:
        tone = "bon"
        if prov["winter_in"] is None:
            note = "la collecte suffit"
            line = f"La collecte d'ici {it} nourrit toute l'année : la réserve ne baisse pas."
        else:
            note = "passe l'hiver"
            when = f"dans {francais.nombre(prov['low_at'], 'semaine')}" if prov["low_at"] else "maintenant"
            line = f"{si} reste ici, la réserve passe l'hiver : au plus bas, environ {low} vivres ({when})."
        tip = line
    # Les morts de faim de l'annee (population.famine_line) : dans la place
    # fixe pendant la faim, dans la bulle ensuite ; plus une ligne de la fiche
    # qui la faisait grandir au premier mort (2026-12-04).
    record = population.famine_line(band, state.tick_count)
    if hunger == "famine":
        # La faim tue deja : la phrase de la faim d'abord, la prevision ensuite.
        verdict, tone, note = "faim", "mauvais", "la faim tue"
        if record:
            line = f"La faim tue : {record.removeprefix('Faim : ')}. La collecte d'ici ne {it} nourrit pas : menez-{it} vers une terre plus riche."
        else:
            line = hunger_line(state, band, "famine")
        tip = line + " " + tip
    elif record:
        tip = f"{record}. {tip}"
    head = f"Réserve : {band.stock:.0f} vivres pour {need:.0f} bouches ({prov['cap']} au plus)."
    tip = francais.relire(f"{head} {tip}")
    # La collecte : aujourd'hui, et l'hiver d'ici s'il est plus maigre.
    gap = need - now
    if gap >= 0.5:
        c_tone, c_note = "mauvais", f"il manque {gap:.0f} / sem."
    elif prov["winter_in"] and winter < need:
        c_tone, c_note = "alerte", f"l'hiver : {winter:.0f} / sem."
    else:
        c_tone, c_note = "bon", f"{-gap:.0f} de plus / sem."
    today = state.world.hex_season(band.position)
    season = "au printemps" if today is Season.PRINTEMPS else "en " + season_fr(today).lower()
    c_tip = f"Ce que {_who(state, band)} trouve chaque semaine là où {she} est : {now:.0f} vivres pour {need:.0f} bouches (aujourd'hui, {season})."
    weeks = prov["winter_weeks"]
    if weeks:
        c_tip += f" L'hiver ici ({francais.nombre(weeks, 'semaine')} par an) : environ {winter:.0f} par semaine."
    around = "d'elle" if she == "elle" else "de lui"
    c_tip += f" C'est sa part des lieux autour {around} : une bande voisine qui y cueille en prend sa part, un lieu trop cueilli donne moitié moins."
    return {
        "verdict": verdict, "tone": tone, "note": note, "line": francais.relire(line), "tip": tip,
        "collect_note": c_note, "collect_tone": c_tone, "collect_tip": francais.relire(c_tip), "prov": prov,
    }


def _empty_words(prov: dict) -> str:
    """"vivres epuises dans environ N sem." ; "vivres epuises" quand la
    reserve est deja a 0 (bands.emptied)."""
    if emptied(prov):
        return "vivres épuisés"
    return f"vivres épuisés dans {francais.environ(prov['out'], 'sem.', 'sem.')}"


def _alertes(state, tribe) -> list[dict]:
    tid = tribe.id
    out = []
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
                out.append({"key": f"faim:{band.id}", "text": f"{name} meurt de faim", "tone": "danger", "icon": "famine", "action": f"vil_open:{site.id}", "order": (0, 0.0)})
            elif hunger == "disette":
                out.append({"key": f"faim:{band.id}", "text": f"Disette en vue à {name}", "tone": "alerte", "icon": "grenier", "action": f"vil_open:{site.id}", "order": (2, 0.0)})
            if villages.stability(state, site, band) < villages.UNREST:
                out.append({"key": f"agite:{site.id}", "text": f"Agitation à {name}", "tone": "alerte", "icon": "danger", "action": f"vil_open:{site.id}"})
            continue
        who = band.leader.name if band.leader is not None else f"bande {band.id}"
        what = "La troupe" if band.kind == "armee" else ("La bande" if chiefs.is_chief_band(state, band) else "Le clan")
        hunger = band_hunger(state, band)
        # La disette PREVUE (2026-12-02) : la reserve ne passera pas l'hiver
        # (bands.food_warning) ; des semaines avant les premiers morts.
        warn = food_warning(state, band) if hunger != "famine" else None
        if hunger != "famine" and band.kind != "armee" and famine_recent(state, band):
            # La faim a tue ces derniers jours, mais la collecte suffit de
            # nouveau (2026-12-02, le testeur : "Elle meurt de faim" et
            # "Collecte 43/42").
            out.append({
                "key": f"faim:{band.id}", "text": f"{what} {francais.de(who)} se remet de la faim", "tone": "alerte", "icon": "famine",
                "action": f"tribe_see:{band.id}",
                "tip": "La faim a tué ces dernières semaines. La collecte nourrit de nouveau tout le monde, mais il n'y a aucune réserve : restez sur une terre qui nourrit.",
            })
        elif hunger == "famine":
            out.append({"key": f"faim:{band.id}", "text": f"{what} {francais.de(who)} meurt de faim", "tone": "danger", "icon": "famine", "action": f"tribe_see:{band.id}", "order": (0, 0.0)})
        elif warn is not None:
            # Le meme nombre que la fiche de la bande (band_food) et la bulle
            # des vivres (food_state) : la semaine ou la reserve s'epuise.
            out.append({
                "key": f"faim:{band.id}", "text": f"{what} {francais.de(who)} : " + _empty_words(warn),
                "tone": "danger" if warn["out"] <= 4 else "alerte", "icon": "famine", "action": f"tribe_see:{band.id}",
                "tip": situations.food_warning_text(state, band, warn), "order": (1, warn["out"]),
            })
        elif band.kind != "armee" and food_verdict(provisions(state, band)) == "juste":
            # A LA LIMITE (2026-12-08) : un risque, dans la colonne comme a la
            # fiche (band_food) et dans la barre (food_state).
            view = band_food(state, band)
            out.append({
                "key": f"faim:{band.id}", "text": f"{what} {francais.de(who)} : réserve à la limite", "tone": "alerte", "icon": "famine",
                "action": f"tribe_see:{band.id}", "tip": view["tip"] if view is not None else "",
                "order": (2, margin_weeks(view["prov"])) if view is not None else (2, 0.0),
            })
        elif hunger == "disette":
            # La collecte ne suffit pas et la reserve baisse (sim.band_hunger),
            # mais la prevision ne la voit pas s'epuiser (une troupe qui va
            # bouger, un manque tout juste) : ce qu'elle dit, pas la reserve
            # divisee par le besoin (2026-12-04).
            view = band_food(state, band)
            prov = view["prov"] if view is not None else None
            if prov is not None and prov["out"] is not None:
                text = f"{what} {francais.de(who)} : " + _empty_words(prov)
            else:
                text = f"{what} {francais.de(who)} : la collecte ne suffit pas"
            out.append({
                "key": f"faim:{band.id}", "text": text, "tone": "alerte", "icon": "famine", "action": f"tribe_see:{band.id}",
                "tip": view["line"] if view is not None else "",
            })
        if not chiefs.is_chief_band(state, band) and band.kind != "armee" and band.loyalty < chiefs.LEAVE:
            out.append({"key": f"part:{band.id}", "text": f"Le clan {francais.de(who)} veut partir", "tone": "danger", "icon": "tribu", "action": "tab_tribu"})
    if research_idle(state, tid):
        # La recherche attend : chaque semaine sans savoir choisi est perdue.
        rate = f"{learning.learn_rate(state, tid):.1f}".replace(".", ",")
        out.append({
            "key": "savoir", "text": "Aucun savoir à l'étude", "tone": "alerte", "icon": "savoir", "action": "tab_savoirs",
            "tip": f"La recherche de votre peuple ({rate} points par semaine) se perd tant qu'aucun savoir n'est choisi. "
                   f"{next_line(state, tid)} Clic ou T : l'arbre des savoirs.",
        })
    if treasury_alert(state):
        out.append({"key": "solde", "text": "La solde n'est pas payée", "tone": "danger", "icon": "pieces", "action": "tab_tresor"})
    if wars_alert(state):
        out.append({"key": "guerre", "text": "On vous a déclaré la guerre", "tone": "danger", "icon": "combat", "action": "tab_guerres"})
    # Les plus graves d'abord ; a gravite egale, les vivres dans l'ordre de
    # la bulle de la barre (food_state) : le vide le plus proche, puis la
    # marge la plus mince (2026-12-08, joue : la colonne et la barre ne
    # nommaient pas le meme clan en premier).
    out.sort(key=lambda a: (GRAVITY.get(a["tone"], 3), a.get("order", (9, 0.0))))
    return out
