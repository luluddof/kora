"""LES TYPES DU JEU : les briques que tout le reste partage.

Terrain (les sols), Season, Hex (axial, tuple nomme : hachage rapide),
Order / OrderKind (l'ordre d'une bande), Person (un chef, un ancien) ; les
FICHES Band (une bande, une troupe : kind "armee", un village : Band.village)
et Tribe (un peuple : savoirs, prestige, chef, culture, budget, lois,
effets...) ; FightMark (un combat sur la carte) ; les donnees de la
diplomatie : Diplomacy (contacts, relations, pactes, routes, guerres, buts),
Mod (une raison de relation), Pact, TradeRoute.

UN CHAMP NOUVEAU de Band ou de Tribe, avec son TYPE et sa valeur par defaut
(celle des vieilles parties), se sauve, se relit et se copie tout seul
(records.py) : c'est tout. N'importe pas pygame.
"""

import copy as _copy
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, NamedTuple, Optional

from src.kora import inventer


class Terrain(Enum):
    PLAINE = "plaine"
    VALLEE = "vallee"
    STEPPE = "steppe"
    FORET = "foret"
    COLLINE = "colline"
    MONTAGNE = "montagne"
    SOMMET = "sommet"
    EAU = "eau"
    COTE = "cote"
    DESERT = "desert"
    # Les sols des nouvelles planetes (0.20) : le grand nord, les calottes et
    # glaciers (infranchissables), les terres noyees, les forets et les herbes
    # des tropiques.
    TOUNDRA = "toundra"
    GLACE = "glace"
    MARAIS = "marais"
    JUNGLE = "jungle"
    SAVANE = "savane"

    # Les membres sont uniques : le hachage par identite (en C) remplace
    # celui d'Enum (en Python), appele des millions de fois par partie.
    __hash__ = object.__hash__


class Season(Enum):
    PRINTEMPS = "printemps"
    ETE = "ete"
    AUTOMNE = "automne"
    HIVER = "hiver"

    __hash__ = object.__hash__


class OrderKind(Enum):
    STAY = "stay"
    GOTO = "goto"
    MARCH_TO_BAND = "march_to_band"


class Hex(NamedTuple):
    """Case en coordonnees axiales. Un tuple nomme : hachage et egalite en
    C (c'est la cle la plus utilisee du jeu)."""

    q: int
    r: int


@dataclass
class Order:
    kind: OrderKind
    target_hex: Optional[Hex] = None
    target_band_id: Optional[int] = None


def stay_order() -> Order:
    return Order(kind=OrderKind.STAY)


def _families(v) -> list:
    """Familles d'une vieille partie : les cles qui manquaient."""
    return [
        {"id": int(f["id"]), "name": str(f["name"]), "trait": str(f["trait"]), "charge": str(f.get("charge", "")),
         "favour": float(f.get("favour", 50.0)), "village": int(f.get("village", 0))}
        for f in v
    ]


def _people(v) -> list:
    return [p for p in (person_from_json(x) for x in v) if p is not None]


def _trade(v) -> dict:
    return v if isinstance(v, dict) else {}


# Les champs de Band et de Tribe se sauvent, se relisent et se copient
# d'apres leur TYPE (records.py) : un champ nouveau = une ligne ici, avec
# son type precis et sa valeur par defaut (celle des vieilles parties).


@dataclass
class Band:
    id: int
    tribe_id: int
    position: Hex
    population: int
    stock: float
    order: Order = field(default_factory=stay_order)
    path: list[Hex] = field(default_factory=list)
    famine_in_period: bool = False
    recent_goals: list[Hex] = field(default_factory=list)
    last_raid_tick: int = -1000
    retreating: bool = False
    shield_until: int = 0
    # IA : proie visee par un raid a plusieurs, et date limite du plan.
    intent_prey: int = 0
    intent_until: int = 0
    # Clan (chiefs.py) : son chef de bande, son attachement a la tribu,
    # la derniere fois qu'il a ete honore, la derniere famine.
    leader: Optional["Person"] = None
    loyalty: float = 80.0
    honored: int = -1000
    famine_tick: int = -1000
    # Les morts de faim de la derniere annee, [[semaine, morts]] ; un troisieme
    # nombre : ceux qui sont partis chercher a manger cette semaine-la
    # (population.record_famine ; la fiche : "Faim : 1 mort cette semaine, 24 en un an").
    # 2026-12-02, le testeur : 19 personnes disparues de la bande du chef, le
    # journal ne disait que "Famine : 1 morts".
    famine_dead: list[list] = field(default_factory=list)
    # Bande installee dans un village (id du lieu, voir villages.py) : elle
    # ne marche plus.
    village: int = 0
    # Troupe de guerriers levee par un village ("armee", voir villages.py) :
    # son village, la semaine de sa levee.
    kind: str = ""
    home: int = 0
    raised: int = 0
    # Troupe : ses compagnies [type, hommes, village] (units.py) ; dissoute,
    # elle rentre a pied (homebound) et redevient villageoise a l'arrivee.
    units: list[list] = field(default_factory=list)
    homebound: bool = False
    # L'ost (ost.py) : la troupe du suzerain que cette troupe va rejoindre.
    ost: int = 0
    # Clan : les chefs des clans reunis (anciens) ; groupe pas encore soude.
    notables: list["Person"] = field(default_factory=list, metadata={"decode": _people})
    welded_until: int = 0
    # Clan nomade : ou il en est de son depart (0 a 100 ; il n'avance que sous
    # chiefs.FAITHFUL d'attachement, avant comme apres le premier village) ;
    # a 100 dans un monde plein, la semaine depuis laquelle il attend une
    # place (-1 : il n'attend pas ; le plus ancien part le premier, releve.py).
    # Et la semaine ou il a quitte le village (ou rejoint ce peuple) : c'est
    # depuis ce jour qu'il s'eloigne du chef (chiefs.apart_since ; -1 : depuis
    # le premier village).
    autonomy: float = 0.0
    waits_since: int = -1
    apart: int = -1
    # La semaine depuis laquelle ce clan vit hors des terres qui touchent un
    # village des siens (influence._tournants ; -1 : il y est).
    isole: int = -1
    # La semaine ou ce clan est ne d'une scission (chiefs.on_split ; -1 : un
    # clan du debut, ou d'une ancienne partie) : « vit à l'écart du village
    # depuis 6 mois », pas depuis l'age de son pere (chiefs._apart_parts).
    born: int = -1
    # QUI SONT SES GENS (population.py, la seule porte) : combien par age
    # (males[a], females[a] : ceux de a ans, donc nes la meme annee) ; vides :
    # la structure ordinaire. `population` en est toujours la somme. Et ses
    # blesses.
    males: list[int] = field(default_factory=list)
    females: list[int] = field(default_factory=list)
    wounded: int = 0
    # Le compte du mois (population._tell, BORN... CLAN_GENS) ; vide : rien.
    # population.sweep le range dans Tribe.vital.
    tally: list[int] = field(default_factory=list)
    # Ceux qui campent au loin (population.camp_out, la fievre) : [hommes,
    # femmes] par age, et la semaine de leur retour. Ils sont toujours des
    # siens, sans etre dans `population`.
    away: list[list] = field(default_factory=list)
    away_until: int = 0
    # Les familles du pays (familles.py) : ce qui vient a elle, en milliemes de
    # gens ; les gens venus depuis la derniere ligne du Journal, et sa semaine.
    coming: int = 0
    came: int = 0
    came_told: int = -1000
    # LE POINT de l'unite (points.py, le monde sans grille) : (fu, fv) en
    # entiers fins, -1 : le centre de sa case ; le point vise au bout du
    # chemin (aim_u, aim_v ; -1 : le centre de la derniere case).
    fu: int = -1
    fv: int = -1
    aim_u: int = -1
    aim_v: int = -1
    # Son point au debut de la marche de cette semaine (-1 : elle n'a pas
    # marche) : deux unites qui se croisent se rencontrent (points.crossed).
    pu: int = -1
    pv: int = -1
    # Troupe postee sur une route de commerce pour la piller (decisions.py) :
    # "exportateur:importateur:bien" ("" : aucune).
    raid_route: str = ""
    # Troupe qui ravage les champs d'un village ennemi (ravage.py) : le lieu
    # (0 : aucun).
    ravage: int = 0


@dataclass
class Person:
    """Un chef de bande (et peut-etre le chef de la tribu)."""

    pid: int
    name: str
    born: int
    traits: tuple[str, ...] = ()
    renown: int = 0


# Un chef dans la sauvegarde : [pid, nom, naissance, traits, renommee].
def copy_person(p: Person | None) -> Person | None:
    return _copy.copy(p) if p is not None else None


def person_to_json(p: Person | None):
    if p is None:
        return None
    return [p.pid, p.name, p.born, list(p.traits), p.renown]


def person_from_json(data) -> Person | None:
    if not data:
        return None
    return Person(int(data[0]), str(data[1]), int(data[2]), tuple(str(t) for t in data[3]), int(data[4]))


@dataclass
class Tribe:
    id: int
    name: str
    prestige: int
    is_player: bool
    famine_during_winter: bool = False
    cabotage: bool = False
    shore_seen: bool = False
    coast_weeks: int = 0
    troupeau: bool = False
    steppe_seen: bool = False
    steppe_weeks: int = 0
    # Savoirs (voir tech.py) : connus, en cours, avancement, vecu.
    knowledge: set[str] = field(default_factory=set)
    learning: Optional[str] = None
    progress: dict[str, float] = field(default_factory=dict)
    practice: dict[str, int] = field(default_factory=dict)
    # L'ARBRE QUI POUSSE (arbre.py) : ce que ce peuple a invente (jamais modifie
    # sur place : remplace, la copie du pas partage l'ancien) ; ce que donne sa
    # terre {marque: la derniere semaine ou on l'a vue} ; le metier que son
    # chef encourage ("" : aucun).
    savoir: Optional[inventer.Savoir] = field(default=None, metadata={"fige": True, "encode": inventer.en_json, "decode": inventer.de_json, "copy": lambda v: v})
    terre: dict[str, int] = field(default_factory=dict)
    encourage: str = ""
    # Peuple (voir peoples.py) : culture, couleur, petit peuple, peuple
    # d'origine (secession), annee de naissance du peuple.
    culture: str = ""
    color: tuple[int, ...] = ()
    minor: bool = False
    origin: int = 0
    founded: int = 1
    # LES GENS DE L'ANNEE (population.sweep) : une ligne par mois (meme
    # vide : elle dit que ce mois est compte), gardee un an, [semaine, puis
    # population.BORN... CLAN_GENS] ; ses gens au
    # dernier mois range (-1 : jamais) ; ce que des bandes disparues ont note
    # depuis (Band.tally).
    vital: list[list] = field(default_factory=list)
    counted: int = -1
    tally: list[int] = field(default_factory=list)
    # Tres petit (releve.SMALL_POP) depuis cette semaine (-1 : non) : la
    # releve des peuples (releve.py).
    small_since: int = -1
    # Memoire des evenements : drapeau -> semaine d'expiration (-1 = toujours).
    flags: dict[str, int] = field(default_factory=dict)
    # Chef de la tribu : la bande qu'il mene ; heritier designe (pid) ; le
    # chef que le monde a vu le mois dernier (pid, 0 : pas encore vu ;
    # casus._successions : un autre, c'est une succession). Il etait range
    # dans flags, que events.weekly purge comme des dates (2026-12-02).
    chief_band: int = 0
    heir: int = 0
    chief_seen: int = 0
    # Semaine du premier village (-1 : nomades) : l'age des villages.
    settled_at: int = -1
    # Civilisation (peuples.civ_of) : le peuple d'origine de la lignee ; 0 :
    # la sienne (ou celle du peuple dont il est ne).
    civ: int = 0
    # Biens du peuple (goods.py) : bien -> charges en reserve ; derniers
    # echanges (trade) : "month", "hist", et "shut" (les routes fermees que
    # l'IA ne rouvre pas encore : goods.REOPEN_WEEKS). Les biens se sauvent
    # sans arrondi (2026-11-27) : arrondis a 3 decimales, la partie relue
    # n'etait plus celle en memoire ; une vieille partie arrondie se relit
    # telle quelle.
    goods: dict[str, float] = field(default_factory=dict)
    trade: dict = field(default_factory=dict, metadata={"decode": _trade})
    # Bonus de depart choisis a la creation (tech.START_BONUSES), jusqu'a la
    # semaine start_bonus_until (-1 : aucun).
    start_bonuses: list[str] = field(default_factory=list)
    start_bonus_until: int = -1
    # Effets des situations (situations.py) : [id, jusqu'a la semaine] ; -1 :
    # tant que la situation dure.
    situation_effects: list[list] = field(default_factory=list)
    # Savoir-faire des villages (production.py) : genre de production ->
    # efficacite (1,0 au depart) ; et mois de surproduction par bien.
    efficiency: dict[str, float] = field(default_factory=dict)
    glut: dict[str, int] = field(default_factory=dict)
    # La chefferie (chiefdom.py) : prelevement du chef sur les recoltes (%),
    # son grenier commun, les familles qui comptent, la derniere fete.
    levy_rate: int = 10
    granary: float = 0.0
    families: list[dict[str, Any]] = field(default_factory=list, metadata={"decode": _families})
    feast_until: int = -1
    # Les nombres (numbers.py) : la base, les operations, les points de
    # calcul, les effets en vigueur ; la derniere reforme.
    base: int = 0
    base_changed: int = -1000000
    base_reform_until: int = -1
    operations: list[str] = field(default_factory=list)
    math_progress: float = 0.0
    math_effects: list[str] = field(default_factory=list)
    # L'argent (money.py) : le tresor, le budget, le mois en cours, l'histoire.
    money: float = 0.0
    budget: dict[str, Any] = field(default_factory=dict)
    money_month: dict[str, float] = field(default_factory=dict)
    # [annee, semaine, rentrees, depenses, tresor, {poste: sicles}]
    money_hist: list = field(default_factory=list)
    # Les lois du pays (laws.py) : loi -> option tenue.
    laws: dict[str, str] = field(default_factory=dict)
    # Les grands tournants (turning.py) : leur presence chez ce peuple (0 a
    # 100 %) ; les savoirs tires dont le tirage lui a ete annonce (draws.py).
    tournants: dict[str, float] = field(default_factory=dict)
    revealed: set[str] = field(default_factory=set)
    # Les grands tournants dont ce peuple est le berceau (le premier a les
    # adopter) : leur bonus pour toujours (turning.CRADLE).
    cradles: list[str] = field(default_factory=list)
    # L'approche de son chef envers les autres peuples (approach.py), depuis
    # quand, et le chef qui l'a prise.
    approach: str = ""
    approach_since: int = -1000000
    approach_chief: int = 0
    # Les decisions (decisions.py) : decision -> semaine ou elle a ete prise
    # (son repos) ; effet -> semaine de fin ; le rationnement (jusqu'a la
    # recolte).
    decided: dict[str, int] = field(default_factory=dict)
    decision_effects: dict[str, int] = field(default_factory=dict)
    ration_until: int = -1


@dataclass
class FightMark:
    hex: Hex
    tick: int
    year: int
    week: int
    winner_tribe: int
    loser_tribe: int
    winner_name: str
    loser_name: str
    winner_before: int
    loser_before: int
    winner_loss: int
    loser_loss: int
    loot: float
    # Rapport de bataille (battle.py) : camps, passes d'armes, issue.
    report: Optional[dict] = None
    # Le point de la bataille (points.py) ; -1 : le centre de son lieu.
    u: int = -1
    v: int = -1


# --- la diplomatie (diplo.py : les regles ; ici, les donnees) -----------------------


@dataclass
class Mod:
    key: str
    value: float
    actor: int = 0
    year: int = 0


@dataclass
class Pact:
    kind: str  # "treve", "alliance", "tribut", "commerce"
    since: int
    until: int = 0  # 0 = sans fin
    payer: int = 0
    paid: int = 0


@dataclass
class TradeRoute:
    """Une route commerciale (goods.py) : `exporter` envoie chaque mois un
    bien a `importer`, qui le paie en vivres. level : nombre de convois de
    porteurs (1 a 3). by : le peuple qui l'a ouverte. Le reste : ce que la
    route a fait le dernier mois."""

    exporter: int
    importer: int
    good: str
    level: int = 1
    by: int = 0
    since: int = 0
    units: float = 0.0
    paid: float = 0.0
    status: str = ""
    idle: int = 0


@dataclass
class Diplomacy:
    contacts: set = field(default_factory=set)
    mods: dict = field(default_factory=dict)
    pacts: dict = field(default_factory=dict)
    cooldown: dict = field(default_factory=dict)
    # (qui, contre qui) -> semaine limite : raider sans trahir (tribut refuse).
    casus: dict = field(default_factory=dict)
    betrayed: dict = field(default_factory=dict)
    # (attaquant, defenseur) -> (semaine, l'attaquant a gagne)
    raids: dict = field(default_factory=dict)
    # Voisins qui peuvent enseigner, recalcule chaque mois : tid -> [tid]
    neighbors: dict = field(default_factory=dict)
    # Routes commerciales (goods.py).
    routes: list = field(default_factory=list)
    # Le motif d'une guerre (casus) : (qui, contre qui) -> raison (casus.py).
    casus_why: dict = field(default_factory=dict)
    # Les buts de guerre : (qui, peuple a soumettre) -> semaine de la
    # declaration ; l'avantage dans une guerre : (a, b) -> points de a.
    goals: dict = field(default_factory=dict)
    scores: dict = field(default_factory=dict)
