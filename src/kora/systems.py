"""LE TABLEAU DES SYSTEMES : qui intervient, quand, et sur quoi.

Kora est fait de systemes (la chefferie, le commerce, l'argent, les
nombres, les situations...). Chacun vit dans son module ; ICI, et nulle
part ailleurs, on dit ou il se branche sur le reste du jeu :

  MONTHLY        le mois du monde (sim._week, une semaine sur quatre), dans
                 l'ordre ; (state) -> None
  STABILITY      ce qui fait la stabilite d'un village ; (state, tid) ->
                 [(raison, valeur)] (villages.stability_parts les ajoute)
  ARMY_MORALE    le moral d'une troupe ; (state, tid) -> points
  FLEE           les fuyards d'une bataille ; (state, tid) -> multiplicateur
  STOCK_WEEKS    les semaines de reserve d'une bande ; (state, band) -> semaines
  BUILD_SPEED    les chantiers d'un village ; (state, site) -> semaines
                 gagnees par semaine
  CRAFT_OUTPUT   la production d'un metier ; (state, site, craft) ->
                 multiplicateur (1.0 si le systeme ne s'en mele pas)
  EFFECT_FIELDS  les champs de Tribe qui portent des effets comme des
                 savoirs (lus par tech.bonuses) ; (tribe) -> ids
  EFFECT_SPECS   prefixe d'id -> fonction qui decrit ces effets ;
                 () -> {id: (nom, {effet: valeur})}
  TECH_LINES     ce qu'un systeme dit d'un savoir (le metier qu'il ouvre)
  EVENT_VOCABULARY  les modules qui ajoutent des conditions et des effets
                 aux evenements (events.vocabulary)
  NEWCOMERS      ceux qui viennent vivre avec une bande ; (state, band) ->
                 gens par mois. Lu par bands.provisions.
  BAND_SPLIT, BAND_MERGE, MERGE_ALLOWED
                 une bande se scinde, se reunit, peut se reunir (bands.py)
  EMANCIPATED    un clan devient un peuple : ou il part (state, band)
  SIGHT          la vue partagee : (state, peuple) -> peuples
  VILLAGE_FORAGE ce qu'un village trouve dehors (pas sa recolte) ;
                 (state, site) -> multiplicateur
  FOOD_ADVICE    les conseils possibles a une bande qui va manquer de
                 vivres ; (state, band, prevision) -> [(conseil, suffit
                 seul a combler le manque)]
  FORAGE_MULT    ce qui multiplie la collecte d'une bande sur un lieu, en
                 plus des savoirs (le trait de son chef, les pistes de son
                 pays) ; (state, band, lieu) -> multiplicateur. Lu par ce qui
                 PREVOIT (bands.forage_now, bands.provisions) ;
                 sim.collect_food_steps applique ces memes facteurs.
  BIRTHS         les naissances attendues d'une bande ce mois ; (state,
                 band) -> nombre
  LARDER         la reserve du lieu ou est une bande (un campement, une
                 cache de son peuple), qu'elle mange quand la sienne est
                 vide ; (state, band) -> [(lieu, genre, vivres, reste par
                 semaine, les autres bandes de son peuple qui s'y tiennent)].
                 Lu par bands.provisions (sa part : bands.larder_share).

Un systeme nouveau : son module, puis UNE ligne dans chaque tableau ou il
intervient ; le reste du jeu n'a pas a l'importer. L'ordre des tableaux
est celui du calcul (le jeu est deterministe : on ne le change pas sans
re-enregistrer l'empreinte). Voir docs/code/ajouter-un-systeme.txt.
N'importe pas pygame.
"""

from __future__ import annotations

import importlib

MONTHLY = (
    "tech.update_start_bonuses",
    "diplo.monthly",
    "goods.monthly",
    "production.monthly",
    "chiefdom.monthly",
    "numbers.monthly",
    "money.monthly",
    # La releve des peuples : un monde plein libere des places, juste avant
    # que les clans qui attendent ne partent (le plus ancien d'abord).
    "releve.monthly",
    "chiefs.monthly",
    # L'approche de chaque chef (apres les successions, avant ses decisions).
    "approach.monthly",
    # Les grands tournants se repandent ; les tirages des savoirs s'annoncent.
    "turning.monthly",
    "draws.monthly",
    "diplo.ai_monthly",
    # Les causes de guerre, les guerres de soumission de l'IA.
    "casus.monthly",
    "confed.monthly",
    "events.monthly",
    "situations.monthly",
    # Les familles du pays rejoignent les peuples nourris et en paix.
    "familles.monthly",
    # Les decisions : les effets finis s'en vont, l'IA prend les siennes.
    "decisions.monthly",
)

STABILITY = (
    "goods.stability_parts",
    "chiefdom.stability_parts",
    "money.stability_parts",
    # Les champs ravages, le troupeau vole (ravage.py).
    "ravage.stability_parts",
)

ARMY_MORALE = (
    "chiefdom.army_morale",
    "money.solde_morale",
)

FLEE = ("money.flee_mult",)

# Chaque semaine, apres les marches et les ralliements (sim._week) :
# l'ost rejoint son suzerain, les sieges durent ou sont leves, les champs
# sont ravages et les villages affames se rendent, les villages IA en
# disette achetent du grain.
WEEKLY = ("annees.weekly", "ost.weekly", "siege.weekly", "ravage.weekly", "grain.ai_weekly", "troupes.warn_supply")

# A LA FIN DE CHAQUE SEMAINE (sim.tick_steps : la semaine faite, son pas
# compte ; la partie est celle que l'ecran montre entre deux semaines) : les
# risques qui viennent vite (situations.week_end : la disette prevue, d'apres
# la prevision que l'ecran montre ; 2026-12-10, tour 6 quater).
WEEK_END = ("situations.week_end",)

# Chaque mois, apres le passage des porteurs d'une route (goods.monthly) :
# les troupes postees dessus prennent leur part ; (state, route).
ROUTE_RAIDS = ("decisions.seize",)

# Ce qui change la defense d'un village (villages.defense_parts) ;
# (state, bande du village, peuple qui attaque ou 0) -> [(libelle, x)].
VILLAGE_DEFENSE = ("siege.defense_parts",)

# Les vivres qu'un village trouve et recolte (villages.food_mult,
# villages.yield_mult) ; (state, site) -> x.
VILLAGE_FOOD = ("siege.food_mult",)

# Les vivres qu'un village trouve DEHORS seulement (villages.food_mult : la
# cueillette, la chasse, le troupeau ; pas la recolte) ; (state, site) -> x.
VILLAGE_FORAGE = ("ravage.food_mult",)

# Semaines de reserve d'une bande, en plus de ses savoirs (bands.stock_max) ;
# (state, band) -> semaines (0 si le systeme ne s'en mele pas).
STOCK_WEEKS = ("villages.stock_weeks",)

# Les chantiers des villages : semaines de travail gagnees par semaine ;
# (state, site) -> semaines (0 si le systeme ne s'en mele pas).
BUILD_SPEED = ("money.build_speed",)

CRAFT_OUTPUT = (
    "production.craft_mult",
    "chiefdom.craft_output",
    "money.craft_output",
)

EFFECT_FIELDS = (
    # Les bonus de depart comptent comme des savoirs tant qu'ils durent.
    "tech.start_bonus_ids",
    # Les situations (crises, prix des conjonctures).
    "situations.effect_ids",
    # La base des nombres et les operations connues.
    "numbers.effect_ids",
    # Les bonus des berceaux des grands tournants.
    "turning.effect_ids",
    # Ce que laissent les decisions (le rationnement, la fete des morts...).
    "decisions.effect_ids",
)

EFFECT_SPECS = {
    "sit:": "situations.effect_specs",
    "base:": "numbers.effect_specs",
    "op:": "numbers.effect_specs",
    "berceau:": "turning.effect_specs",
    "dec:": "decisions.effect_specs",
}

# Ce que dit un savoir, en plus de ses effets (tech.effect_lines) ;
# (tech) -> [lignes].
TECH_LINES = ("goods.tech_lines",)

# Les modules qui ajoutent des conditions, des effets et leurs textes aux
# evenements (EVENT_CONDITIONS, EVENT_EFFECTS, EVENT_TEXTS ; events.vocabulary).
EVENT_VOCABULARY = ("goods", "money", "numbers", "ai_war", "turning", "ravage", "familles", "chiefs", "villages")

# Les gestes qui peuvent sauver une bande qui va manquer de vivres, en plus
# de partir ou de se scinder (situations.winter_tips : la fiche, l'alerte, la
# barre) ; (state, band, prevision) -> [(conseil, suffit-il seul a combler
# le manque ?)], seulement ceux qui sont possibles MAINTENANT pour cette
# bande et qui servent a CETTE prevision (2026-12-02, le testeur : "achetez
# du grain" sans village ni commerce ; 2026-12-08, tour 5 : apprendre Fumage
# et sechage ou Huttes et campements s'ils peuvent s'etudier et se finir
# avant le manque, learning ; le campement quand la reserve deborde, sites).
# Ce qui suffit seul se dit d'abord (situations.winter_tips).
FOOD_ADVICE = ("learning.food_advice", "sites.food_advice", "decisions.food_advice")

# Ce que la collecte d'une bande gagne sur un lieu, en plus des savoirs (le
# trait de son chef : chiefs.band_food ; les pistes de son pays :
# influence.is_home et home_food) ; (state, band, lieu) -> multiplicateur.
# sim.collect_food_steps applique ces facteurs ; ce qui PREVOIT la collecte
# (bands.forage_now, bands.provisions) les lit ici (2026-12-04 : la fiche
# disait "il manque 2" a un clan de grand chasseur qui en gagnait 1).
FORAGE_MULT = ("chiefs.forage_mult", "influence.forage_mult")

# LA RESERVE DU LIEU OU EST UNE BANDE (2026-12-08, tour 5) : un campement ou
# une cache de son peuple, dont elle mange les vivres quand les siens sont
# finis (sites.eat_larder, dans sim.collect_food_steps). Ce qui PREVOIT ses
# vivres (bands.provisions) la compte, SA PART quand d'autres bandes de son
# peuple s'y tiennent (bands.larder_share : ce que les autres n'y prendront
# pas) ; (state, bande) -> [(lieu, genre, vivres, ce qui en reste d'une
# semaine a l'autre, les ids des autres bandes de son peuple qui s'y
# tiennent)].
LARDER = ("sites.larder_food",)

# LES NAISSANCES ATTENDUES CE MOIS dans une bande ; (state, bande) -> nombre
# (a virgule). sim.update_population_steps les fait, la prevision des vivres
# (bands._provisions_steps) les compte : une seule regle (2026-12-21). Les
# morts en paix : population.deaths_due.
BIRTHS = ("villages.births_due",)

# CEUX QUI VIENNENT VIVRE AVEC UNE BANDE (les familles du pays) : des bouches de
# plus, comme les naissances ; (state, bande) -> gens par mois, en moyenne. Lu
# par ce qui PREVOIT ses vivres (bands.provisions).
NEWCOMERS = ("familles.coming",)

# Une bande se scinde (bands.split_band) ; (state, ancienne, nouvelle).
BAND_SPLIT = ("chiefs.on_split",)
# Deux bandes se reunissent (bands._absorb) ; (state, celle qui reste, celle qui part).
BAND_MERGE = ("chiefs.on_merge",)
# Une bande peut-elle rejoindre les autres (bands.merge_mates) ; (state, bande) -> bool.
MERGE_ALLOWED = ("chiefs.obeys",)

# La vue partagee (vision.py) : (state, peuple) -> les peuples dont il voit
# ce qu'ils voient (et qui voient ce qu'il voit).
SIGHT = ("chiefdom.sight_partners", "confed.sight_partners")

# Un clan devient un peuple independant (chiefs.emancipate) ; (state, band).
EMANCIPATED = ("ai.head_for_new_land",)

_FN: dict = {}


def fn(path: str):
    """'module.fonction' -> la fonction (importee a la premiere demande)."""
    hit = _FN.get(path)
    if hit is None:
        mod, name = path.rsplit(".", 1)
        hit = _FN[path] = getattr(importlib.import_module(f"src.kora.{mod}"), name)
    return hit


def run(table, state) -> None:
    for path in table:
        fn(path)(state)


# LES MORCEAUX (2026-12-02) : une phase lourde de la semaine s'ecrit en
# generateur ("fonction_steps") qui rend la main (`yield`) entre deux
# morceaux de son calcul (un peuple, une bande, un paquet de cases) ; la
# fonction d'un bloc ("fonction") la mene jusqu'au bout (drive). Meme calcul,
# meme ordre : sim.TickRunner dessine l'ecran entre deux morceaux, rien ne
# change la partie entre eux.
_STEPS: dict = {}


def drive(gen):
    """Mene un generateur de morceaux jusqu'au bout ; rend sa valeur (le
    `return` du generateur)."""
    while True:
        try:
            next(gen)
        except StopIteration as stop:
            return stop.value


def steps_of(path: str):
    """'module.fonction' -> 'module.fonction_steps' (ses morceaux) s'il
    existe, sinon None."""
    if path not in _STEPS:
        mod, name = path.rsplit(".", 1)
        _STEPS[path] = getattr(importlib.import_module(f"src.kora.{mod}"), name + "_steps", None)
    return _STEPS[path]


def run_steps(path: str, *args):
    """Un systeme du tableau, en morceaux s'il en a (steps_of), sinon d'un
    bloc : un generateur (sim._week_steps : `yield from`)."""
    many = steps_of(path)
    if many is None:
        fn(path)(*args)
    else:
        yield from many(*args)


def parts(table, *args) -> list:
    out: list = []
    for path in table:
        out.extend(fn(path)(*args))
    return out


def parts_steps(table, *args):
    """parts en morceaux : chaque systeme du tableau, en morceaux s'il en a
    (steps_of : "module.fonction_steps"), sinon d'un bloc ; rend la meme
    liste (le plan d'hiver : situations._band_plan_steps)."""
    out: list = []
    for path in table:
        many = steps_of(path)
        if many is None:
            out.extend(fn(path)(*args))
        else:
            out.extend((yield from many(*args)))
    return out


def total(table, *args):
    """La somme de ce que rend chaque systeme (0 s'il n'y en a pas)."""
    value = 0
    for path in table:
        value += fn(path)(*args)
    return value


def apply_mult(value: float, table, *args) -> float:
    """value multiplie par chaque systeme, l'un apres l'autre (meme ordre,
    memes arrondis que des multiplications ecrites a la suite)."""
    for path in table:
        value *= fn(path)(*args)
    return value
