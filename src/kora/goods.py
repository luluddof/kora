"""Metiers des villages, marche du peuple, routes commerciales.

METIERS. Un village met des EQUIPES de villageois (TEAM gens) a un metier :
exploiter une ressource de ses terres (a villages.FIELD_RADIUS cases ou
moins), avec un savoir.

  Metier       Ressource des terres       Savoir             Produit
  Potiers      argile                     Poterie            poteries
  Sauniers     sel                        Salaison           sel
  Tisserands   chevres sauvages, ou vos   Tissage            etoffes
               troupeaux (Chevres)
  Pelletiers   gibier (aurochs, chevaux,  Vetements de peau  cuirs et fourrures
               chevres, rennes)
  Tailleurs    silex                      Haches polies      haches polies
  Pecheurs     poisson                    Peche au harpon    vivres, au grenier

Une equipe par gisement (case ou la ressource est la), MAX_TEAMS au plus par
metier, une equipe pour TEAM_ADULTS adultes valides en tout. Plus la ressource est
riche, plus l'equipe produit ; l'Atelier du village : x1,25. Les gens de
metier ne sont pas aux champs (bras de la recolte) et chassent moins.

MARCHE DU PEUPLE. Les biens vont a la reserve du PEUPLE (Tribe.goods) : tous
ses villages en consomment (NEED par 100 habitants et par semaine). Tant que
la reserve en a, le peuple est POURVU et l'effet joue (supplied). Chaque bien
a un PRIX chez chaque peuple : sa valeur, plus chere quand on en manque, bon
marche quand on en a trop (price).

ROUTES COMMERCIALES (diplo.TradeRoute). Entre deux peuples lies par un
accord commercial (pacte "commerce" ; il faut Echanges lointains), un peuple
ouvre une route : vendre ou acheter un bien, avec 1 a 3 convois de porteurs
(LOAD charges par convoi et par mois). Chaque mois, la route porte ce que le
vendeur a de trop vers l'acheteur, qui le paie en vivres, au prix moyen des
deux marches (la Place d'echange du vendeur : +10 %). Un peuple a des
CONVOIS en nombre limite : 1, plus 1 par village, 2 par Place d'echange, 2
avec les Routes du sel et du silex (qui doublent aussi les charges et la
portee). Il faut un village de chaque cote, a TRADE_RANGE cases au plus.
Les porteurs apportent aussi les savoirs (diplo : voisins qui enseignent) et
la carte du chemin (le joueur voit le pays entre les deux villages). L'IA
ouvre ses routes, y compris avec le joueur, qui peut les fermer.
N'importe ni pygame ni render.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.kora import batiments, chiefdom, diplo, money, places, population, situations, systems, tech, villages
from src.kora.log import LogKind
from src.kora.resources import LABELS, NAMES, PRESENT
from src.kora.types import TradeRoute
from src.kora.world import axial_to_offset, offset_to_axial
from src.kora.gamestate import note
from src.kora.bands import stock_max

TEAM = 10
# Une equipe pour tant d'adultes valides (2026-12-21, les ages : « une par 30
# habitants » comptait une population de bras, il en fallait 40 en jeu).
TEAM_ADULTS = 22
MAX_TEAMS = 3
# Charges par equipe et par semaine : x (0,5 + richesse), 0,9 a 1,5.
OUTPUT = 1.0
WORKSHOP = 1.25
# Consommation : charges par 100 villageois et par semaine.
NEED = 0.5
CAP = 80.0
# Ce qu'un peuple garde pour lui avant de vendre (semaines de besoin), quel
# que soit celui qui a ouvert la route : une route du vendeur gardait 4
# semaines, celle de l'acheteur 12 ; la premiere videait le stock, les autres
# restaient vides, etaient fermees, rouvertes (les routes qui clignotaient).
RESERVE_WEEKS = 12
# Un acheteur qui n'a rien demande n'achete pas au-dela de BUY_UP_TO fois
# sa reserve ; celui qui a ouvert la route achete jusqu'au plein (CAP).
BUY_UP_TO = 1.5
TRADE_RANGE = 40
# Routes : charges par convoi et par mois, convois par route.
LOAD = 2.0
MAX_LEVEL = 3
CONVOYS_BASE = 1
CONVOYS_ROUTES = 2
# La Place d'echange (ses convois, son prix) : batiments.VALUES["place"], lu
# par batiments.value (ce que l'ecran affiche est ce que le jeu compte).
# Prix : x1,6 quand on n'en a pas, x0,5 quand on en a trop.
PRICE_HIGH = 1.6
PRICE_LOW = 0.5
PRICE_NONE = 0.6
# Une route que son ouvreur IA laisse vide IDLE_CLOSE mois : fermee.
IDLE_CLOSE = 4
HISTORY = 24
# Les gens de metier chassent et cueillent moins (part de leur collecte).
FORAGE_LOSS = 0.4
FISH_NETS = 1.5
# Vivres gardes au grenier quand on paie (semaines).
PAY_KEEP_WEEKS = 6
REVEAL_WIDTH = 1


@dataclass(frozen=True)
class Craft:
    id: str
    name: str
    good: str  # "" : le metier donne des vivres (pecheurs)
    good_name: str
    res: tuple  # ressources des terres (une seule suffit)
    needs: str
    text: str
    lines: tuple
    herd: str = ""  # savoir qui tient lieu de ressource (laine des troupeaux)
    value: float = 0.0  # vivres par charge, prix de base aux echanges
    food: float = 0.0  # vivres par equipe et par semaine
    # "calcul" : des points de calcul (numbers.py) ; "argent" : du metal pour
    # le tresor (money.py).
    special: str = ""


CRAFTS = {
    c.id: c
    for c in (
        Craft(
            "potiers", "Potiers", "poteries", "Poteries", ("argile",), "poterie",
            "On cuit l'argile des berges : jarres, pots, lampes.",
            ("Grain gâte x0,6", "+4 semaines de grenier"),
            value=6.0,
        ),
        Craft(
            "sauniers", "Sauniers", "sel", "Sel", ("sel",), "salaison",
            "On fait bouillir l'eau salée, on gratte les croûtes : le sel garde tout.",
            ("Famines d'hiver x0,8", "+3 semaines de grenier", "Stabilité +3"),
            value=12.0,
        ),
        Craft(
            "tisserands", "Tisserands", "etoffes", "Étoffes", ("chevres",), "tissage",
            "La laine filée, tissée, teinte : des habits chauds et des parures.",
            ("Stabilité +6", "Famines d'hiver x0,85", "+1 prestige à chaque fin d'hiver"),
            herd="chevres",
            value=12.0,
        ),
        Craft(
            "pelletiers", "Pelletiers", "cuirs", "Cuirs et fourrures", ("aurochs", "chevaux", "chevres", "rennes"), "peaux",
            "Peaux tannées, fourrures cousues : on les porte, on les troque.",
            ("Famines d'hiver x0,9", "Stabilité +2"),
            value=8.0,
        ),
        Craft(
            "tailleurs", "Tailleurs de haches", "haches", "Haches polies", ("silex",), "haches",
            "Le silex des minieres, taille puis poli des jours durant.",
            ("Récolte +10 %", "Troupes : force x1,1", "Chantiers 25 % moins chers"),
            value=12.0,
        ),
        Craft(
            "pecheurs", "Pêcheurs", "", "Poisson séché", ("poisson",), "peche",
            "Nasses, harpons, claies de séchage : le poisson nourrit le village.",
            ("12 vivres par équipe et par semaine", "Avec des filets : x1,5"),
            food=12.0,
        ),
        Craft(
            "calculateurs", "Calculateurs", "", "Calculs", (), "nombres",
            "On aligne des cailloux, on taille des encoches : on cherche d'autres façons de compter.",
            ("Des points de calcul : de nouvelles opérations",),
            special="calcul",
        ),
        Craft(
            "mineurs", "Mineurs d'argent", "", "Argent", ("argent",), "argent_pese",
            "On creuse le filon, on fond le minerai, on pèse le métal blanc.",
            ("De l'argent pour le trésor",),
            special="argent",
        ),
        # Les matieres des nouvelles planetes (0.20) : chaque metier prend sa
        # matiere a portee du village (riches, FAR_RES).
        Craft(
            "bucherons", "Bûcherons", "poutres", "Poutres et planches", ("bois",), "huttes",
            "On abat les grands arbres, on fend, on équarrit : de quoi bâtir vite et solide.",
            ("Chantiers 15 % moins chers",),
            value=5.0,
        ),
        Craft(
            "teinturiers", "Teinturiers", "teintures", "Teintures et peintures", ("ocre",), "rites",
            "On broie l'ocre rouge et jaune : les visages, les habits et les murs se peignent.",
            ("Stabilité +3", "+1 prestige à chaque fin d'hiver"),
            value=9.0,
        ),
        Craft(
            "obsidiennes", "Tailleurs d'obsidienne", "lames", "Lames d'obsidienne", ("obsidienne",), "outils",
            "Le verre noir des volcans se taille en lames plus fines que le silex.",
            ("Troupes : force x1,08",),
            value=14.0,
        ),
        Craft(
            "ambriers", "Polisseurs d'ambre", "parures_ambre", "Parures d'ambre", ("ambre",), "echanges",
            "La pierre de soleil des rivages froids, percée et polie : on la porte, on la donne, on la vend cher.",
            ("+1 prestige à chaque fin d'hiver", "Se vend très cher aux échanges"),
            value=22.0,
        ),
        Craft(
            "fondeurs", "Batteurs de cuivre", "objets_cuivre", "Objets de cuivre", ("cuivre",), "cuivre",
            "Le cuivre natif, chauffé et battu : des perles, des poinçons, des haches qui brillent.",
            ("Troupes : force x1,06", "+1 prestige à chaque fin d'hiver"),
            value=18.0,
        ),
    )
}
CRAFT_ORDER = (
    "potiers", "sauniers", "tisserands", "pelletiers", "tailleurs", "pecheurs", "calculateurs", "mineurs",
    "bucherons", "teinturiers", "obsidiennes", "ambriers", "fondeurs",
)
GOODS = tuple(CRAFTS[c].good for c in CRAFT_ORDER if CRAFTS[c].good)
GOOD_NAMES = {c.good: c.good_name for c in CRAFTS.values() if c.good}
GOOD_CRAFT = {c.good: c.id for c in CRAFTS.values() if c.good}
# Couleur de chaque bien (routes sur la carte, graphes).
GOOD_COLORS = {
    "poteries": (206, 120, 80),
    "sel": (238, 238, 232),
    "etoffes": (190, 140, 210),
    "cuirs": (170, 120, 70),
    "haches": (140, 170, 190),
    "poutres": (150, 105, 60),
    "teintures": (205, 95, 40),
    "lames": (70, 60, 90),
    "parures_ambre": (255, 190, 60),
    "objets_cuivre": (200, 120, 70),
}


# "du sel", "des poteries" : pour les phrases du journal.
GOOD_SOME = {
    "poteries": "des poteries", "sel": "du sel", "etoffes": "des étoffes", "cuirs": "des cuirs et fourrures", "haches": "des haches polies",
    "poutres": "du bois d'œuvre", "teintures": "des teintures", "lames": "des lames d'obsidienne", "parures_ambre": "des parures d'ambre",
    "objets_cuivre": "des objets de cuivre",
}


def value(good: str) -> float:
    return CRAFTS[GOOD_CRAFT[good]].value


# --- terres ------------------------------------------------------------------------


# Les filons d'argent comptent jusqu'a cette distance du village (les mineurs
# montent aux collines voisines) ; les autres ressources : ses terres.
# Les gisements (des points sur les nouvelles planetes) : on va les chercher
# plus loin que les champs.
FAR_RES = {"argent": 6, "cuivre": 6, "etain": 6, "obsidienne": 6, "ambre": 5, "ocre": 5, "silex": 5, "sel": 5, "argile": 4}


def riches(world, h) -> dict:
    """Ressources des terres d'un village : nom -> (gisements, meilleure
    valeur). La carte ne change pas : memorise."""
    memo = getattr(world, "_lands", None)
    if memo is None:
        memo = world._lands = {}
    key = ("riches", world._index(h))
    hit = memo.get(key)
    if hit is not None:
        return hit
    out: dict = {}
    if world.resources:
        for x in world.hexes_in_radius(h, villages.FIELD_RADIUS):
            for n in NAMES:
                if n in FAR_RES:
                    continue
                v = world.resource(x, n)
                if v >= PRESENT:
                    count, best = out.get(n, (0, 0.0))
                    out[n] = (count + 1, max(best, v))
        # Les mineurs vont jusqu'aux collines voisines.
        for n, radius in FAR_RES.items():
            for x in world.hexes_in_radius(h, radius):
                v = world.resource(x, n)
                if v >= PRESENT:
                    count, best = out.get(n, (0, 0.0))
                    out[n] = (count + 1, max(best, v))
    memo[key] = out
    return out


def deposits(state, site, cid: str) -> tuple[int, float]:
    """(gisements, richesse) d'un metier pour ce village : la mieux fournie
    de ses ressources."""
    craft = CRAFTS[cid]
    if craft.special == "calcul":
        # Les calculateurs n'ont besoin que de gens.
        return MAX_TEAMS, 0.5
    found = riches(state.world, site.hex)
    count, best = 0, 0.0
    for res in craft.res:
        c, b = found.get(res, (0, 0.0))
        if c > count or (c == count and b > best):
            count, best = c, b
    if count == 0 and craft.herd and craft.herd in state.tribes[site.tribe_id].knowledge:
        # La laine de vos troupeaux : deux equipes, richesse moyenne.
        return 2, 0.5
    return count, best


def wild_source(state, site, cid: str) -> str:
    """La ressource des terres qui fait vivre le metier ("" : troupeaux)."""
    found = riches(state.world, site.hex)
    if not CRAFTS[cid].res:
        return ""
    best = max(CRAFTS[cid].res, key=lambda r: found.get(r, (0, 0.0)))
    return LABELS.get(best, best) if found.get(best) else ""


def absent_text(cid: str) -> str:
    if cid in CRAFTS and any(r in FAR_RES for r in CRAFTS[cid].res):
        far, res = max((FAR_RES[r], r) for r in CRAFTS[cid].res if r in FAR_RES)
        return f"Pas {de(LABELS.get(res, res))} à moins de {far} lieues du village"
    return f"Pas {de(res_label(cid))} dans les terres du village"


def de(word: str) -> str:
    """ "de sel", "d'argile", "d'argent"."""
    return ("d'" if word[:1].lower() in "aeiouyhéèêâ" else "de ") + word


def res_label(cid: str) -> str:
    labels = [LABELS.get(r, r) for r in CRAFTS[cid].res]
    if not labels:
        return "rien"
    return labels[0] if len(labels) == 1 else "gibier (" + ", ".join(labels) + ")"


# --- equipes -----------------------------------------------------------------------


def teams(site) -> dict:
    if site is None:
        return {}
    return site.data.teams or {}


def teams_of(site, cid: str) -> int:
    return int(teams(site).get(cid, 0))


def total_teams(site) -> int:
    return sum(int(n) for n in teams(site).values())


def team_cap(band) -> int:
    """Equipes qu'un village peut nourrir de ses bras."""
    if band is None:
        return 0
    # Les bras du village (les adultes valides : population.py).
    return population.workers(band) // TEAM_ADULTS


def max_teams(state, site, cid: str) -> int:
    count, _best = deposits(state, site, cid)
    return min(MAX_TEAMS, count)


def workers(site, band) -> int:
    """Villageois aux metiers (pas aux champs)."""
    if band is None:
        return 0
    return min(band.population, TEAM * total_teams(site))


def craft_status(state, site, cid: str) -> str:
    """"verrouille" (savoir), "absent" (pas de gisement), "actif" (au moins
    une equipe) ou "possible"."""
    craft = CRAFTS[cid]
    if craft.needs not in state.tribes[site.tribe_id].knowledge:
        return "verrouille"
    if max_teams(state, site, cid) <= 0:
        return "absent"
    return "actif" if teams_of(site, cid) > 0 else "possible"


def add_block(state, site, cid: str) -> str:
    if cid not in CRAFTS:
        return "?"
    craft = CRAFTS[cid]
    band = places.band_of(state, site)
    if band is None:
        return "Le village est vide"
    if craft.needs not in state.tribes[site.tribe_id].knowledge:
        return systems.fn("learning.il_faut")(state, craft.needs, site.tribe_id)
    top = max_teams(state, site, cid)
    if top <= 0:
        return absent_text(cid)
    if teams_of(site, cid) >= top:
        return f"Tous les gisements sont pris ({top})"
    if total_teams(site) >= team_cap(band):
        return f"Plus de bras (une équipe pour {TEAM_ADULTS} adultes)"
    # Chaque metier ses gens : les potieres et les tisserandes sont des femmes,
    # les tailleurs de silex et les pecheurs des hommes.
    if villages.free_for_craft(state, band, cid) < TEAM:
        sex = population.CRAFT_SEX.get(cid, "")
        return f"Il manque {population.SEX_WORD[sex]} valides pour ce métier ({TEAM} par équipe)"
    return ""


def set_teams(state, site, cid: str, n: int) -> bool:
    """Mettre n equipes a un metier (0 : on arrete)."""
    if cid not in CRAFTS or n < 0:
        return False
    now = teams_of(site, cid)
    while now < n:
        if add_block(state, site, cid):
            break
        now += 1
        site.data.teams[cid] = now
    if n < now:
        now = n
        t = site.data.teams
        if now:
            t[cid] = now
        else:
            t.pop(cid, None)
    return teams_of(site, cid) == n


def _fit_teams(state, site, band) -> None:
    """Un village qui a perdu du monde (ou un savoir) garde ce qu'il peut."""
    t = teams(site)
    if not t:
        return
    cap = team_cap(band)
    for cid in list(t):
        top = max_teams(state, site, cid) if cid in CRAFTS else 0
        if cid not in CRAFTS or CRAFTS[cid].needs not in state.tribes[site.tribe_id].knowledge:
            top = 0
        if t[cid] > top:
            t[cid] = top
    while sum(t.values()) > cap:
        # On retire d'abord le dernier metier de la liste.
        last = max((c for c in t if t[c] > 0), key=lambda c: CRAFT_ORDER.index(c) if c in CRAFT_ORDER else 99)
        t[last] -= 1
    for cid in [c for c, n in t.items() if n <= 0]:
        del t[cid]


def output(state, site, cid: str) -> float:
    """Production d'une semaine : charges (ou vivres pour les pecheurs)."""
    n = teams_of(site, cid)
    if n <= 0:
        return 0.0
    craft = CRAFTS[cid]
    if craft.special == "calcul":
        # Des equipes de calculateurs (numbers.points en fait des points).
        return n * money.wage_mult(state, site.tribe_id, "calcul")
    _count, best = deposits(state, site, cid)
    rich = 0.5 + best
    shop = batiments.value(site, "atelier", "metiers", 1.0)
    # Le savoir-faire, la chefferie, les gages... (systems.CRAFT_OUTPUT).
    shop = systems.apply_mult(shop, systems.CRAFT_OUTPUT, state, site, craft)
    if craft.special == "argent":
        return n * money.SILVER_OUT * rich * shop
    if craft.food:
        mult = FISH_NETS if "filets" in state.tribes[site.tribe_id].knowledge else 1.0
        return n * craft.food * rich * mult * shop
    return n * OUTPUT * rich * shop


# --- reserve du peuple -------------------------------------------------------------


def stock(state, tribe_id: int, good: str) -> float:
    tribe = state.tribes.get(tribe_id)
    goods = getattr(tribe, "goods", None) if tribe is not None else None
    return goods.get(good, 0.0) if goods else 0.0


def supplied(state, tribe_id: int, good: str) -> bool:
    """Le peuple a de ce bien en reserve : son effet joue."""
    return stock(state, tribe_id, good) > 0.0


def villagers(state, tribe_id: int) -> int:
    total = 0
    for site in state.sites.values():
        if site.kind == "village" and site.tribe_id == tribe_id:
            band = places.band_of(state, site)
            if band is not None:
                total += band.population
    return total


def need(state, tribe_id: int) -> float:
    """Charges consommees par semaine, par bien."""
    return villagers(state, tribe_id) / 100.0 * NEED


def made(state, tribe_id: int, good: str) -> float:
    """Production d'une semaine de tous les villages du peuple."""
    cid = GOOD_CRAFT[good]
    return sum(
        output(state, s, cid) for s in state.sites.values() if s.kind == "village" and s.tribe_id == tribe_id
    )


def update(state) -> None:
    """Chaque semaine : les equipes produisent, les villages consomment."""
    users: dict[int, int] = {}
    for site in sorted(state.sites.values(), key=lambda s: s.id):
        if site.kind != "village":
            continue
        band = places.band_of(state, site)
        if band is None:
            continue
        users[band.tribe_id] = users.get(band.tribe_id, 0) + band.population
        _fit_teams(state, site, band)
        tribe = state.tribes[band.tribe_id]
        for cid, n in sorted(teams(site).items()):
            if n <= 0 or cid not in CRAFTS:
                continue
            craft = CRAFTS[cid]
            if craft.special == "calcul":
                continue
            got = output(state, site, cid)
            if craft.special == "argent":
                money.earn(state, band.tribe_id, "mines", got)
            elif craft.food:
                band.stock = min(stock_max(band, state), band.stock + got)
            else:
                tribe.goods[craft.good] = min(CAP, tribe.goods.get(craft.good, 0.0) + got)
    for tid, pop in sorted(users.items()):
        tribe = state.tribes.get(tid)
        if tribe is None or not tribe.goods:
            continue
        use = pop / 100.0 * NEED
        for good in list(tribe.goods):
            left = tribe.goods[good] - use
            if left > 1e-6:
                tribe.goods[good] = left
            else:
                del tribe.goods[good]


# --- effets ------------------------------------------------------------------------


def rot_mult(state, tribe_id: int) -> float:
    return 0.6 if supplied(state, tribe_id, "poteries") else 1.0


def store_weeks(state, tribe_id: int) -> float:
    return (4.0 if supplied(state, tribe_id, "poteries") else 0.0) + (3.0 if supplied(state, tribe_id, "sel") else 0.0)


def winter_famine(state, tribe_id: int) -> float:
    mult = 1.0
    if supplied(state, tribe_id, "sel"):
        mult *= 0.8
    if supplied(state, tribe_id, "etoffes"):
        mult *= 0.85
    if supplied(state, tribe_id, "cuirs"):
        mult *= 0.9
    return mult


def stability_parts(state, tribe_id: int) -> list[tuple[str, float]]:
    out = []
    if supplied(state, tribe_id, "sel"):
        out.append(("Sel", 3.0))
    if supplied(state, tribe_id, "teintures"):
        out.append(("Teintures", 3.0))
    if supplied(state, tribe_id, "etoffes"):
        out.append(("Étoffes", 6.0))
    if supplied(state, tribe_id, "cuirs"):
        out.append(("Cuirs et fourrures", 2.0))
    return out


def yield_mult(state, tribe_id: int) -> float:
    return 1.1 if supplied(state, tribe_id, "haches") else 1.0


def army_mult(state, tribe_id: int) -> float:
    mult = 1.1 if supplied(state, tribe_id, "haches") else 1.0
    if supplied(state, tribe_id, "lames"):
        mult *= 1.08
    if supplied(state, tribe_id, "objets_cuivre"):
        mult *= 1.06
    return mult


def build_mult(state, tribe_id: int) -> float:
    mult = 0.75 if supplied(state, tribe_id, "haches") else 1.0
    if supplied(state, tribe_id, "poutres"):
        mult *= 0.85
    return mult


def winter_prestige(state, tribe_id: int) -> int:
    return sum(1 for g in ("etoffes", "teintures", "parures_ambre", "objets_cuivre") if supplied(state, tribe_id, g))


def forage_mult(site, band) -> float:
    """Les gens de metier chassent et cueillent moins."""
    if band is None or band.population <= 0:
        return 1.0
    return 1.0 - FORAGE_LOSS * workers(site, band) / band.population


# --- marche : prix -----------------------------------------------------------------


def _village_sites(state, tribe_id: int) -> list:
    # filtrer avant de trier : le meme resultat, sans trier tous les lieux du
    # monde a chaque appel (des dizaines de milliers par mois).
    return sorted(
        (s for s in state.sites.values() if s.kind == "village" and s.tribe_id == tribe_id and places.band_of(state, s) is not None),
        key=lambda s: s.id,
    )


def _village_hexes(state, tribe_id: int) -> list:
    return [s.hex for s in _village_sites(state, tribe_id)]


def village_tribes(state) -> set:
    """Les peuples qui ont un village habite (un seul parcours des lieux :
    pour qui pose la question a tous les peuples, grain.sellers)."""
    return {s.tribe_id for s in state.sites.values() if s.kind == "village" and places.band_of(state, s) is not None}


def has_village(state, tribe_id: int) -> bool:
    return any(
        s.kind == "village" and s.tribe_id == tribe_id and places.band_of(state, s) is not None for s in state.sites.values()
    )


def reserve(state, tribe_id: int) -> float:
    return need(state, tribe_id) * RESERVE_WEEKS


def spare(state, tribe_id: int, good: str) -> float:
    return max(0.0, stock(state, tribe_id, good) - reserve(state, tribe_id))


def wants(state, tribe_id: int, good: str) -> float:
    if not has_village(state, tribe_id):
        return 0.0
    return max(0.0, reserve(state, tribe_id) - stock(state, tribe_id, good))


def offers(state, giver: int, taker: int) -> list[str]:
    """Biens que `giver` a en trop et qui manquent a `taker`."""
    return [g for g in GOODS if spare(state, giver, g) >= 0.5 and wants(state, taker, g) >= 0.5]


def price(state, tribe_id: int, good: str) -> float:
    """Prix d'une charge chez ce peuple : sa valeur, x1,6 quand il n'en a
    pas, x0,5 quand il en a deux fois sa reserve."""
    base = value(good) * situations.price_mult(state, tribe_id, good)
    target = reserve(state, tribe_id)
    if target <= 0:
        return round(base * PRICE_NONE, 2)
    ratio = stock(state, tribe_id, good) / target
    return round(base * max(PRICE_LOW, min(PRICE_HIGH, PRICE_HIGH - 0.6 * ratio)), 2)


def price_word(state, tribe_id: int, good: str) -> str:
    r = price(state, tribe_id, good) / value(good)
    if r >= 1.4:
        return "très cher"
    if r >= 1.1:
        return "cher"
    if r <= 0.75:
        return "bon marché"
    return "prix moyen"


# --- routes ------------------------------------------------------------------------


def _d(state):
    return diplo.of(state)


def _pact(state, a: int, b: int) -> bool:
    return diplo.has_pact(state, a, b, "commerce")


def all_routes(state) -> list:
    return _d(state).routes


def routes_of(state, tribe_id: int) -> list:
    """Routes ou ce peuple vend ou achete (accord commercial en place)."""
    return [
        r
        for r in all_routes(state)
        if tribe_id in (r.exporter, r.importer) and _pact(state, r.exporter, r.importer)
    ]


def partners(state, tribe_id: int) -> list[int]:
    """Peuples lies a celui-ci par un accord commercial."""
    alive = {b.tribe_id for b in state.bands.values() if b.population > 0}
    return [t for t in sorted(state.tribes) if t != tribe_id and t in alive and diplo.has_pact(state, tribe_id, t, "commerce")]


def find_route(state, exporter: int, importer: int, good: str):
    return next((r for r in all_routes(state) if r.exporter == exporter and r.importer == importer and r.good == good), None)


def trade_distance(state, a: int, b: int) -> int:
    xs, ys = _village_hexes(state, a), _village_hexes(state, b)
    world = state.world
    return min((world.distance(x, y) for x in xs for y in ys), default=10**6)


def trade_ends(state, a: int, b: int):
    """Les deux villages les plus proches (bouts de la route) ou None."""
    xs, ys = _village_hexes(state, a), _village_hexes(state, b)
    world = state.world
    best = None
    for x in xs:
        for y in ys:
            d = world.distance(x, y)
            if best is None or d < best[0]:
                best = (d, x, y)
    return None if best is None else (best[1], best[2])


def route_line(state, route) -> list:
    """Les cases d'une route : la ligne entre ses deux villages, par le plus
    court (elle passe la couture du monde). Les pillards s'y postent
    (decisions), le peage s'y paie (money.toll_owner)."""
    ends = trade_ends(state, route.exporter, route.importer)
    if ends is None:
        return []
    world = state.world
    (ca, ra), (cb, rb) = axial_to_offset(ends[0]), axial_to_offset(ends[1])
    dc = cb - ca
    if world.wrap_x and abs(dc) > world.width / 2:
        dc -= world.width if dc > 0 else -world.width
    steps = max(1, world.distance(ends[0], ends[1]))
    out = []
    for i in range(steps + 1):
        t = i / steps
        h = world.canonicalize(offset_to_axial(int(round(ca + dc * t)) % world.width, int(round(ra + (rb - ra) * t))))
        if h is not None and (not out or out[-1] != h):
            out.append(h)
    return out


def _routes_tech(state, a: int, b: int) -> bool:
    ta, tb = state.tribes.get(a), state.tribes.get(b)
    return any(t is not None and tech.bonuses(t).trade for t in (ta, tb))


def trade_range(state, a: int, b: int) -> int:
    return TRADE_RANGE * (2 if _routes_tech(state, a, b) else 1)


def trade_load(state, a: int, b: int) -> float:
    """Charges d'un convoi par mois entre ces deux peuples."""
    return LOAD * (2 if _routes_tech(state, a, b) else 1)


def trading_places(state, tribe_id: int) -> int:
    """Combien de villages du peuple ont une Place d'echange."""
    return sum(places.level(s, "place") for s in _village_sites(state, tribe_id))


def convoys(state, tribe_id: int) -> int:
    """Convois de porteurs dont dispose ce peuple."""
    tribe = state.tribes.get(tribe_id)
    if tribe is None:
        return 0
    sites = _village_sites(state, tribe_id)
    n = CONVOYS_BASE + len(sites) + sum(batiments.value(s, "place", "convois") for s in sites)
    if tech.bonuses(tribe).trade:
        n += CONVOYS_ROUTES
    return n


def convoys_used(state, tribe_id: int) -> int:
    return sum(r.level for r in routes_of(state, tribe_id) if r.by == tribe_id)


def open_block(state, tribe_id: int, partner: int, good: str, sell: bool, level: int = 1) -> str:
    """Pourquoi ce peuple ne peut pas ouvrir cette route ("" : il peut)."""
    if good not in GOODS:
        return "Bien inconnu"
    if partner not in state.tribes or partner == tribe_id:
        return "Choisissez un partenaire"
    if not _pact(state, tribe_id, partner):
        return f"Pas d'accord commercial avec les {state.tribes[partner].name} (Peuples)"
    if not has_village(state, tribe_id):
        return "Il vous faut un village"
    if not has_village(state, partner):
        return "Ils n'ont pas de village"
    dist, reach = trade_distance(state, tribe_id, partner), trade_range(state, tribe_id, partner)
    if dist > reach:
        return f"Trop loin : {dist} lieues entre vos villages ({reach} au plus)"
    exporter, importer = (tribe_id, partner) if sell else (partner, tribe_id)
    if find_route(state, exporter, importer, good) is not None:
        return "Cette route existe déjà"
    free = convoys(state, tribe_id) - convoys_used(state, tribe_id)
    if free < level:
        return f"Plus de convois ({convoys_used(state, tribe_id)}/{convoys(state, tribe_id)} : un par village, deux par Place d'échange)"
    return ""


def open_route(state, tribe_id: int, partner: int, good: str, sell: bool, level: int = 1, quiet: bool = False):
    if open_block(state, tribe_id, partner, good, sell, level):
        return None
    exporter, importer = (tribe_id, partner) if sell else (partner, tribe_id)
    route = TradeRoute(exporter, importer, good, level, tribe_id, state.tick_count)
    all_routes(state).append(route)
    if not quiet:
        _note_opened(state, route)
    return route


def level_block(state, tribe_id: int, route, level: int) -> str:
    if route.by != tribe_id:
        return "Cette route est la leur : ils choisissent ses convois"
    if level < 1 or level > MAX_LEVEL:
        return f"De 1 à {MAX_LEVEL} convois"
    extra = level - route.level
    if extra > 0 and convoys(state, tribe_id) - convoys_used(state, tribe_id) < extra:
        return f"Plus de convois ({convoys_used(state, tribe_id)}/{convoys(state, tribe_id)})"
    return ""


def set_level(state, tribe_id: int, route, level: int) -> bool:
    if level_block(state, tribe_id, route, level):
        return False
    route.level = level
    return True


def close_route(state, tribe_id: int, route) -> bool:
    """Fermer une route ; fermer celle que l'autre a ouverte le froisse."""
    routes = all_routes(state)
    if route not in routes or tribe_id not in (route.exporter, route.importer):
        return False
    routes.remove(route)
    _shut(state, route)
    other = route.importer if tribe_id == route.exporter else route.exporter
    if route.by == other:
        diplo.add_mod(state, tribe_id, other, "route_fermee", -3, actor=tribe_id)
    return True


# Une route fermee (vide IDLE_CLOSE mois, ou fermee par l'un des deux) : l'IA
# ne la rouvre pas avant REOPEN_WEEKS semaines, ni d'un cote ni de l'autre
# (le vendeur fermait, l'acheteur rouvrait le mois suivant). Le souvenir est
# chez les deux (Tribe.trade["shut"] : "vendeur,acheteur,bien" -> la
# semaine), donc dans la sauvegarde.
REOPEN_WEEKS = 26


def _shut(state, route) -> None:
    for tid in (route.exporter, route.importer):
        tribe = state.tribes.get(tid)
        if tribe is not None:
            tribe.trade.setdefault("shut", {})[f"{route.exporter},{route.importer},{route.good}"] = state.tick_count


def _shut_lately(state, tribe_id: int, exporter: int, importer: int, good: str) -> bool:
    tribe = state.tribes.get(tribe_id)
    at = tribe.trade.get("shut", {}).get(f"{exporter},{importer},{good}") if tribe is not None else None
    return at is not None and state.tick_count - at < REOPEN_WEEKS


def route_price(state, route) -> float:
    """Prix d'une charge sur cette route : le prix moyen des deux marches,
    +10 % si le vendeur a une Place d'echange."""
    p = (price(state, route.exporter, route.good) + price(state, route.importer, route.good)) / 2.0
    p *= max((batiments.value(s, "place", "prix", 1.0) for s in _village_sites(state, route.exporter)), default=1.0)
    # Le marche refuge vend plus cher ; l'effondrement du commerce fait tout baisser.
    exp = state.tribes.get(route.exporter)
    if exp is not None:
        p *= tech.bonuses(exp).trade_price * chiefdom.trade_mult(state, route.exporter)
    p *= situations.route_mult(state, route)
    return round(p, 2)


def _flow(state, route) -> tuple[float, str]:
    """Ce que la route peut porter ce mois (avant paiement) et pourquoi pas."""
    exp, imp = route.exporter, route.importer
    if not has_village(state, exp) or not has_village(state, imp):
        return 0.0, "plus de village d'un côté"
    if trade_distance(state, exp, imp) > trade_range(state, exp, imp):
        return 0.0, "villages trop loin"
    have = stock(state, exp, route.good) - reserve(state, exp)
    if have < 0.25:
        return 0.0, "le vendeur n'a rien de trop"
    if route.by == imp:
        room = CAP - stock(state, imp, route.good)
    else:
        room = BUY_UP_TO * reserve(state, imp) - stock(state, imp, route.good)
    if room < 0.25:
        return 0.0, "l'acheteur en a assez"
    return min(route.level * trade_load(state, exp, imp), have, room), ""


def preview(state, tribe_id: int, partner: int, good: str, sell: bool, level: int = 1) -> dict:
    """Ce que rapporterait (ou couterait) cette route le mois prochain."""
    exporter, importer = (tribe_id, partner) if sell else (partner, tribe_id)
    route = find_route(state, exporter, importer, good) or TradeRoute(exporter, importer, good, level, tribe_id, state.tick_count)
    units, why = _flow(state, TradeRoute(exporter, importer, good, level, route.by, route.since))
    p = route_price(state, route)
    return {"units": units, "price": p, "vivres": units * p, "why": why, "mine": price(state, tribe_id, good), "theirs": price(state, partner, good)}


def _food_spare(state, tribe_id: int) -> list:
    out = []
    for site in _village_sites(state, tribe_id):
        band = places.band_of(state, site)
        if band is not None:
            out.append(band)
    return out


SAVING = "l'acheteur garde ses vivres jusqu'à la récolte"


def _saves(state, tribe_id: int) -> bool:
    """Ce peuple se prive (Rationner) : il ne paie plus rien en vivres
    (2026-12-21, les deux testeurs : des haches achetees au grenier en pleine
    disette)."""
    tribe = state.tribes.get(tribe_id)
    return tribe is not None and state.tick_count < tribe.ration_until


def _can_pay(state, tribe_id: int) -> float:
    if _saves(state, tribe_id):
        return 0.0
    return sum(max(0.0, b.stock - PAY_KEEP_WEEKS * b.population) for b in _food_spare(state, tribe_id))


def _pay(state, payer: int, receiver: int, amount: float) -> float:
    paid = 0.0
    for band in sorted(_food_spare(state, payer), key=lambda b: (-(b.stock - PAY_KEEP_WEEKS * b.population), b.id)):
        take = min(amount - paid, max(0.0, band.stock - PAY_KEEP_WEEKS * band.population))
        if take <= 0:
            continue
        band.stock -= take
        paid += take
        if paid >= amount - 1e-9:
            break
    left = paid
    for band in sorted(_food_spare(state, receiver), key=lambda b: (-(stock_max(b, state) - b.stock), b.id)):
        room = max(0.0, stock_max(band, state) - band.stock)
        put = min(room, left)
        band.stock += put
        left -= put
        if left <= 0:
            break
    return paid


def _book(state, tribe_id: int, key: str, amount: float) -> None:
    tribe = state.tribes.get(tribe_id)
    if tribe is None:
        return
    month = tribe.trade.setdefault("month", {})
    month[key] = round(month.get(key, 0.0) + amount, 2)


def _run_pair(state, routes: list) -> None:
    """Un mois sur les routes entre deux peuples : les biens passent dans les
    deux sens et se compensent (troc) ; seul le solde se paie en vivres. Qui
    ne peut pas payer son solde achete moins."""
    flows = []
    for r in routes:
        units, why = _flow(state, r)
        flows.append([r, units, route_price(state, r), why])
    a, b = routes[0].exporter, routes[0].importer
    for _pass in range(2):
        owe = {a: 0.0, b: 0.0}
        for r, units, p, _why in flows:
            owe[r.importer] += units * p
        payer = a if owe[a] >= owe[b] else b
        receiver = b if payer == a else a
        due = owe[payer] - owe[receiver]
        can = _can_pay(state, payer)
        if money.pays_in_money(state, payer, receiver):
            # Le tresor paie aussi (money.py).
            can += state.tribes[payer].money * money.VPS
        if due <= can + 1e-9 or owe[payer] <= 0:
            break
        # Il ne peut pas payer tout son solde : il prend moins.
        cut = max(0.0, 1.0 - (due - can) / owe[payer])
        for f in flows:
            if f[0].importer == payer:
                f[1] *= cut
                if f[1] < 0.25:
                    f[3] = SAVING if _saves(state, payer) else "l'acheteur ne peut pas payer"
    for r, units, p, why in flows:
        if units < 0.25:
            r.units, r.paid, r.status = 0.0, 0.0, why or "rien ce mois-ci"
            # Il se prive jusqu'a la recolte : la route attend, sans se fermer.
            r.idle += why != SAVING
            continue
        exp, imp = state.tribes[r.exporter], state.tribes[r.importer]
        exp.goods[r.good] = exp.goods.get(r.good, 0.0) - units
        if exp.goods[r.good] <= 1e-6:
            del exp.goods[r.good]
        imp.goods[r.good] = min(CAP, imp.goods.get(r.good, 0.0) + units)
        r.units, r.paid, r.status, r.idle = round(units, 2), round(units * p, 1), "", 0
        _book(state, r.exporter, "sold", r.paid)
        _book(state, r.importer, "bought", r.paid)
        _book(state, r.exporter, "out", units)
        _book(state, r.importer, "in", units)
    owe = {a: 0.0, b: 0.0}
    for r in routes:
        owe[r.importer] += r.paid
    payer = a if owe[a] >= owe[b] else b
    receiver = b if payer == a else a
    due = owe[payer] - owe[receiver]
    if due > 0:
        if money.pays_in_money(state, payer, receiver):
            # En argent d'abord ; le reste en vivres.
            due -= money.pay_route(state, payer, receiver, due)
        if due > 1e-9:
            _pay(state, payer, receiver, due)


def monthly(state) -> None:
    """Un mois de commerce : routes sans accord fermees, l'IA gere ses
    routes, chaque route porte ses biens, on tient les comptes."""
    systems.drive(monthly_steps(state))


def monthly_steps(state):
    """monthly en morceaux (sim._week_steps) : les routes d'un peuple de
    l'IA, puis chaque paire de peuples qui commercent (25 ms d'une traite
    sur une partie de l'an 48)."""
    d = getattr(state, "diplo", None)
    if d is None:
        return
    alive = {b.tribe_id for b in state.bands.values() if b.population > 0}
    d.routes[:] = [
        r
        for r in d.routes
        if r.exporter in alive and r.importer in alive and _pact(state, r.exporter, r.importer)
    ]
    for tid in sorted(alive):
        tribe = state.tribes.get(tid)
        if tribe is not None and not tribe.is_player and (state.tick_count // 4 + tid) % 2 == 0:
            yield
            ai_routes(state, tid)
    yield
    for tribe in state.tribes.values():
        trade = getattr(tribe, "trade", None)
        if trade is not None:
            for key in [k for k in trade if k not in ("month", "hist", "shut")]:
                # Anciennes sauvegardes (echanges automatiques) : oubliees.
                del trade[key]
            trade["month"] = {}
            shut = trade.get("shut")
            if shut:
                # Les routes fermees depuis REOPEN_WEEKS : oubliees.
                for key in [k for k, at in shut.items() if state.tick_count - at >= REOPEN_WEEKS]:
                    del shut[key]
                if not shut:
                    del trade["shut"]
    delivered = set()
    by_pair: dict = {}
    for r in sorted(d.routes, key=lambda r: (r.exporter, r.importer, r.good)):
        by_pair.setdefault(diplo.pair(r.exporter, r.importer), []).append(r)
    for key in sorted(by_pair):
        yield
        _run_pair(state, by_pair[key])
        for r in by_pair[key]:
            # Les pillards postes sur la route (systems.ROUTE_RAIDS).
            for path in systems.ROUTE_RAIDS:
                systems.fn(path)(state, r)
            if r.units > 0:
                delivered.add(key)
                if _player_in(state, r):
                    _reveal(state, r)
    money.collect_tolls(state)
    for a, b in sorted(delivered):
        mods = d.mods.get((a, b), [])
        now = next((m.value for m in mods if m.key == "echanges"), 0.0)
        if now < 15.0:
            diplo.add_mod(state, a, b, "echanges", min(1.0, 15.0 - now))
    for tid in sorted(alive):
        tribe = state.tribes.get(tid)
        if tribe is None:
            continue
        month = tribe.trade.get("month", {})
        if month or tribe.trade.get("hist"):
            hist = tribe.trade.setdefault("hist", [])
            hist.append([state.clock.year, state.clock.week, round(month.get("sold", 0.0), 1), round(month.get("bought", 0.0), 1)])
            del hist[:-HISTORY]
    _note_player(state)


def _player_in(state, route) -> bool:
    return any(state.tribes[t].is_player for t in (route.exporter, route.importer) if t in state.tribes)


def _reveal(state, route) -> None:
    """Les porteurs racontent le chemin : le joueur voit le pays entre les
    deux villages."""
    vis = getattr(state, "vision", None)
    ends = trade_ends(state, route.exporter, route.importer)
    if vis is None or ends is None or not hasattr(vis, "explored"):
        return
    world = state.world
    a, b = ends
    (ca, ra), (cb, rb) = axial_to_offset(a), axial_to_offset(b)
    dc = cb - ca
    if world.wrap_x and abs(dc) > world.width / 2:
        dc -= world.width if dc > 0 else -world.width
    steps = max(1, world.distance(a, b))
    for i in range(steps + 1):
        t = i / steps
        col = int(round(ca + dc * t)) % world.width
        row = int(round(ra + (rb - ra) * t))
        h = world.canonicalize(offset_to_axial(col, row))
        if h is not None:
            vis.explored.update(world.hexes_in_radius(h, REVEAL_WIDTH))


def history(state, tribe_id: int) -> list:
    tribe = state.tribes.get(tribe_id)
    return list(tribe.trade.get("hist", [])) if tribe is not None else []


def last_month(state, tribe_id: int) -> dict:
    tribe = state.tribes.get(tribe_id)
    hist = tribe.trade.get("hist", []) if tribe is not None else []
    if not hist:
        return {"sold": 0.0, "bought": 0.0}
    _y, _w, sold, bought = hist[-1]
    return {"sold": sold, "bought": bought}


def summary(state, me: int, other: int) -> str:
    """Ce que les routes entre ces deux peuples ont fait le dernier mois."""
    parts = []
    gain = 0.0
    for r in routes_of(state, me):
        if other not in (r.exporter, r.importer) or r.units <= 0:
            continue
        name = GOOD_NAMES[r.good].lower()
        if r.exporter == me:
            parts.append(f"vendu {r.units:.0f} {name}")
            gain += r.paid
        else:
            parts.append(f"acheté {r.units:.0f} {name}")
            gain -= r.paid
    if not parts:
        return ""
    if gain >= 1:
        parts.append(f"+{gain:.0f} vivres")
    elif gain <= -1:
        parts.append(f"{gain:.0f} vivres")
    return ", ".join(parts)


def route_text(state, me: int, route) -> str:
    """Une route vue par `me` : sens, bien, partenaire."""
    other = route.importer if route.exporter == me else route.exporter
    name = GOOD_NAMES[route.good].lower()
    who = state.tribes[other].name if other in state.tribes else "?"
    return f"Vendre {name} aux {who}" if route.exporter == me else f"Acheter {name} aux {who}"


def _note_opened(state, route) -> None:
    """Un autre peuple (IA, ou un autre joueur) ouvre une route avec un joueur."""
    by = state.tribes.get(route.by)
    if by is None:
        return
    other = route.importer if route.by == route.exporter else route.exporter
    if other == by.id or other not in state.tribes or not state.tribes[other].is_player:
        return
    some = GOOD_SOME.get(route.good, route.good)
    if route.by == route.exporter:
        text = f"Les {by.name} ouvrent une route : leurs porteurs vous vendront {some} chaque mois (Commerce [M] : vous pouvez la fermer)."
    else:
        text = f"Les {by.name} ouvrent une route : ils vous achètent {some} chaque mois (Commerce [M] : vous pouvez la fermer)."
    note(state, LogKind.POLITIQUE, text, to=other)


def _note_player(state) -> None:
    """Une ligne au journal par saison : ce que le commerce a rapporte."""
    if state.tick_count % 13 >= 4:
        return
    for tribe in state.tribes.values():
        if not tribe.is_player:
            continue
        month = last_month(state, tribe.id)
        if month["sold"] >= 1 or month["bought"] >= 1:
            note(state, LogKind.POLITIQUE, f"Commerce du mois : ventes +{month['sold']:.0f} vivres, achats -{month['bought']:.0f} vivres.", to=tribe.id)


# --- IA ----------------------------------------------------------------------------

# Ce que l'IA met au travail, dans l'ordre : le sel et les pots d'abord.
AI_ORDER = (
    "sauniers", "potiers", "tisserands", "pelletiers", "tailleurs", "pecheurs", "bucherons", "obsidiennes",
    "fondeurs", "teinturiers", "ambriers", "calculateurs", "mineurs",
)


def _keeps_hands(state, site, band, cid: str) -> bool:
    """Une equipe de plus a ce metier laisserait-elle aux champs tous leurs
    bras (villages.field_hands_mult) ? On l'essaie, puis on revient."""
    before = dict(site.data.teams)
    site.data.teams[cid] = teams_of(site, cid) + 1
    ok = villages.field_hands_mult(site, band, state) >= 1.0
    site.data.teams = before
    return ok


def ai_crafts(state, site, band, weeks: float) -> None:
    """L'INTENDANT d'un village IA : les champs d'abord.
      - un metier n'a des bras que si les champs gardent tous les leurs (les
        adultes valides, pas les enfants ni les anciens : field_hands_mult) ;
      - les champs manquent de bras, ou une disette est en vue (le grenier ne
        tiendra pas jusqu'a la recolte, a son creux : villages.food_low) : un
        metier qui ne nourrit pas rend une equipe, chaque fois qu'il decide
        (les gens de metier retournent aux champs, a la chasse, a la
        cueillette) ;
      - les pecheurs (un metier qui nourrit) viennent quand le creux avant la
        recolte est sous villages.FOOD_SAFE_WEEKS."""
    _at, margin = villages.food_low(state, site, band)
    short = margin < villages.FOOD_SAFE_WEEKS
    if villages.field_hands_mult(site, band, state) < 1.0 or margin < 0:
        for cid in reversed(AI_ORDER):
            if not CRAFTS[cid].food and teams_of(site, cid) > 0:
                set_teams(state, site, cid, teams_of(site, cid) - 1)
                return
    cap = team_cap(band)
    for cid in AI_ORDER:
        if total_teams(site) >= cap:
            break
        food = bool(CRAFTS[cid].food)
        if food != short:
            continue
        want = 2 if food else 1
        if teams_of(site, cid) < want and not add_block(state, site, cid) and _keeps_hands(state, site, band, cid):
            set_teams(state, site, cid, teams_of(site, cid) + 1)


def ai_routes(state, tribe_id: int) -> None:
    """Un peuple IA gere ses routes : il ferme celles qui ne portent plus
    rien, vend ce qu'il a de trop a qui en manque (joueur compris), achete
    ce qui lui manque chez qui en a trop, ajoute un convoi a une route pleine.
    Le trop et le manque sont NETS (_carried : ce que ses autres routes du
    bien portent deja) ; une route qu'il a fermee ne se rouvre pas avant
    REOPEN_WEEKS semaines (_shut_lately)."""
    if not has_village(state, tribe_id):
        return
    mine = [r for r in routes_of(state, tribe_id) if r.by == tribe_id]
    for r in mine:
        if r.idle >= IDLE_CLOSE:
            all_routes(state).remove(r)
            _shut(state, r)
    for r in [r for r in routes_of(state, tribe_id) if r.by == tribe_id]:
        load = trade_load(state, r.exporter, r.importer)
        full = r.units >= r.level * load - 1e-6
        # Un convoi de plus si le vendeur a de quoi le remplir sans vider ses
        # autres routes de ce bien (son surplus net).
        more = spare(state, r.exporter, r.good) - _carried(state, r.exporter, r.good, True) >= load
        if full and more and r.level < MAX_LEVEL and not level_block(state, tribe_id, r, r.level + 1):
            r.level += 1
    for other in partners(state, tribe_id):
        if not has_village(state, other):
            continue
        for good in GOODS:
            if convoys(state, tribe_id) - convoys_used(state, tribe_id) <= 0:
                return
            # Le surplus NET : moins ce que les routes de ce bien emportent
            # deja chaque mois (celles ouvertes a l'instant comprises) ; le
            # manque net : moins ce qu'elles apportent deja.
            if (
                spare(state, tribe_id, good) - _carried(state, tribe_id, good, True) >= 2.0
                and wants(state, other, good) - _carried(state, other, good, False) >= 1.0
                and not _shut_lately(state, tribe_id, tribe_id, other, good)
            ):
                open_route(state, tribe_id, other, good, sell=True)
            elif (
                wants(state, tribe_id, good) - _carried(state, tribe_id, good, False) >= 1.0
                and spare(state, other, good) - _carried(state, other, good, True) >= 2.0
                and not _shut_lately(state, tribe_id, other, tribe_id, good)
            ):
                open_route(state, tribe_id, other, good, sell=False)


def _carried(state, tribe_id: int, good: str, out: bool) -> float:
    """Ce que les routes de ce bien emportent de chez ce peuple (out) ou lui
    apportent, chaque mois, au plus (leurs convois)."""
    return sum(
        r.level * trade_load(state, r.exporter, r.importer)
        for r in all_routes(state)
        if r.good == good and (r.exporter if out else r.importer) == tribe_id
    )


# --- lecture -----------------------------------------------------------------------


def lines(state, site, band) -> list[str]:
    """Metiers du village, en quelques mots (fiches, panneau)."""
    out = []
    for cid in CRAFT_ORDER:
        n = teams_of(site, cid)
        if n:
            craft = CRAFTS[cid]
            out.append(f"{craft.name} : {n} équipe{'s' if n > 1 else ''}")
    return out


# --- ce que les metiers ajoutent aux evenements (events.vocabulary) -------------------


def _ev_site(state, band):
    return places.site_of(state, band)


def _ev_craft_teams(state, inst, tribe, band, cid) -> bool:
    """Des equipes de ce metier au village (calculateurs, mineurs...)."""
    site = _ev_site(state, band)
    return site is not None and teams_of(site, cid) > 0


def _ev_veins(state, inst, tribe, band, cid) -> bool:
    """Le village a dans ses terres de quoi faire ce metier (des filons)."""
    site = _ev_site(state, band)
    return site is not None and deposits(state, site, cid)[0] > 0


def _ev_craft_team(state, inst, tribe, band, cid) -> None:
    """Une equipe de plus a ce metier, s'il y a la place."""
    site = _ev_site(state, band)
    if site is not None and not add_block(state, site, cid):
        set_teams(state, site, cid, teams_of(site, cid) + 1)


def _craft_name(cid: str) -> str:
    craft = CRAFTS.get(cid)
    return craft.name.lower() if craft is not None else cid


EVENT_CONDITIONS = {"craft_teams": _ev_craft_teams, "veins": _ev_veins}
EVENT_EFFECTS = {"craft_team": _ev_craft_team}
EVENT_TEXTS = {"craft_team": lambda a: f"une équipe de {_craft_name(a[0])} de plus"}


def tech_lines(tech) -> list[str]:
    """Les metiers qu'ouvre un savoir (systems.TECH_LINES)."""
    return [
        f"Métier du village : {craft.name.lower()} ({res_label(craft.id)} des terres)"
        for craft in CRAFTS.values()
        if craft.needs == tech.id
    ]
