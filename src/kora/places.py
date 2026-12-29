"""LES LIEUX et ce qu'on y lit.

Un lieu (Site) : une cache, un campement ou un village ; l'etat d'un village
(VillageData : sa bande, ses champs, ses semences, ses batiments...). Et les
lectures simples que tout le jeu partage : le village d'une bande, la bande
d'un village, son nom, ses batiments, son chantier.
La mecanique des campements est dans sites.py, celle des villages dans
villages.py. Etage 3 (tools/dependances.py) : n'importe que plus bas.
N'importe pas pygame.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from src.kora import records
from src.kora.types import Hex


@dataclass
class VillageData:
    """L'etat d'un VILLAGE (villages.py) ; un campement ou une cache garde
    ces valeurs par defaut. Sauve en ne gardant que ce qui differe du defaut
    (records.py : COMPACT)."""

    COMPACT = True

    # La bande installee, le serment de la fondation.
    band: int = 0
    oath: str = ""
    # Les champs ([col, row]) et le sol de chaque case ("col,row" -> 0..1).
    fields: list[list] = field(default_factory=list)
    soil: dict[str, float] = field(default_factory=dict)
    # Semences au grenier, part semee de la derniere saison, champs brules.
    seed: float = 0.0
    sown_ratio: float = 0.0
    burned: bool = False
    # Les batiments et leur niveau (batiments.py ; le grand monument compte
    # ses etapes a part : monument), le chantier en cours [batiment,
    # semaines restantes], les chantiers qui attendent leur tour.
    buildings: dict[str, int] = field(default_factory=dict)
    build: Optional[list] = None
    queue: list[str] = field(default_factory=list)
    # Le travail en plus des batisseurs payes (money.build_speed), en semaines.
    build_extra: float = 0.0
    monument: int = 0
    # Les champs des dernieres semailles : ils restent sus l'hiver, quand il n'y en a plus (la direction d'un peuple : arbre.situation).
    champs: int = 0
    # Les recoltes : [annee, vivres] et la derniere.
    history: list[list] = field(default_factory=list)
    last_harvest: Optional[int] = None
    # La saison locale et la semaine ou elle a commence.
    season: Optional[str] = None
    season_at: Optional[int] = None
    # Collecte moyenne par saison (prevoir l'hiver en ete).
    forage: dict[str, float] = field(default_factory=dict)
    # Ce que les clans affames d'alentour ont mange au grenier cette semaine
    # (sites.eat_larder) : le village le compte dans ses vivres a venir.
    guests: float = 0.0
    # La derniere semaine ou ses clans l'ont nourri (sites.feed_village).
    fed: int = -1000
    # Equipes de metier (goods.py) : metier -> equipes.
    teams: dict[str, int] = field(default_factory=dict)
    # Derniere alerte au joueur, derniere annee ou il a ete sollicite.
    alert: int = -1000
    asked: Optional[int] = None
    # La derniere fievre (villages.fever_risk : pas deux de suite).
    fever: int = -1000
    # Le siege (siege.py) : semaines d'investissement, le peuple qui assiege.
    siege: int = 0
    besieger: int = 0
    # Le ravage (ravage.py) : semaines de ravage en cours et le peuple qui
    # ravage ; la part de la recolte sur pied detruite (0 a ravage.MAX,
    # remise a zero aux semailles et a la recolte) ; la semaine jusqu'ou le
    # troupeau vole manque ; les semaines de faim d'un village assiege (la
    # reddition).
    ravage: int = 0
    ravager: int = 0
    ravaged: float = 0.0
    herd_lost: int = 0
    starved: int = 0


# LA RESERVE QUI NOURRIT UNE BANDE A SEC (sites.larder), en mots : son nom, "au
# campement", "du campement", "le campement", et accorde ("campement compris").
LARDER_WORDS = {
    "camp": ("campement", "au campement", "du campement", "le campement", "campement compris"),
    "cache": ("cache", "dans la cache", "de la cache", "la cache", "cache comprise"),
    "village": ("grenier du village", "au grenier du village", "du grenier du village", "le grenier du village", "grenier du village compris"),
}
NAMED, AT_LARDER, OF_LARDER, THE_LARDER, WITH_LARDER = range(5)


def larder_word(kind, form: int = NAMED) -> str:
    """Le nom de la reserve d'un lieu de ce genre (LARDER_WORDS)."""
    return LARDER_WORDS.get(kind or "cache", LARDER_WORDS["cache"])[form]


def _village_data(raw) -> VillageData:
    """Relire les donnees d'un lieu. Les vieilles parties : la palissade
    etait un compteur a part ("palisade" : -1 batie, n en cours) ; avant les
    niveaux (2026-10-18), les batiments etaient une liste (chacun au niveau
    1 ; le monument compte ses etapes a part)."""
    raw = dict(raw or {})
    p = raw.pop("palisade", None)
    old = raw.get("buildings")
    if isinstance(old, list):
        raw["buildings"] = {str(b): 1 for b in old if b != "monument"}
    data = records.from_json(VillageData, {k: v for k, v in raw.items() if k in VillageData.__dataclass_fields__})
    if p is not None:
        if p < 0 and "palissade" not in data.buildings:
            data.buildings["palissade"] = 1
        elif p > 0 and not data.build:
            data.build = ["palissade", int(p)]
    return data


@dataclass
class Site:
    id: int
    kind: str  # "camp", "cache", "village"
    tribe_id: int
    # Le lieu ou il est (le releve du monde sous son point).
    hex: Hex
    store: float = 0.0
    founded: int = 0
    visited: int = 0
    name: str = ""
    # population : inutilise (les villageois sont une bande installee).
    population: int = 0
    # SON POINT (points.py, le monde sans grille) : la ou la bande etait
    # quand elle l'a pose ; -1 : le centre de son lieu (un lieu d'avant).
    u: int = -1
    v: int = -1
    # L'etat du village (VillageData ; par defaut pour un campement).
    data: VillageData = field(default_factory=VillageData, metadata={"decode": _village_data})


def site_of(state, band):
    if band is None or not band.village:
        return None
    site = state.sites.get(band.village)
    if site is None or site.kind != "village":
        return None
    return site


def band_of(state, site):
    bid = site.data.band
    band = state.bands.get(bid)
    if band is None or band.village != site.id or band.population <= 0:
        return None
    return band


def name(site) -> str:
    return site.name or "Le village"


# Rang d'un village selon ses habitants (titre de son ecran, panneau).
RANKS = ((150, "Gros village"), (50, "Village"), (0, "Hameau"))
# Le rayon des effets d'un village sur les clans alentour (autel, serment,
# attachement : chiefs.py).
NEAR = 8


def rank_name(population: int) -> str:
    return next(label for floor, label in RANKS if population >= floor)


def oath_of(site) -> str:
    return site.data.oath if site is not None else ""


def built(site) -> list:
    """Les batiments du village (au moins au niveau 1), dans l'ordre ou ils
    sont ecrits ; le grand monument s'il a une etape."""
    # (Les vieilles palissades sont relues a la relecture : places._village_data.)
    if site is None:
        return []
    out = [b for b, n in site.data.buildings.items() if n > 0 and b != "monument"]
    if site.data.monument > 0:
        out.append("monument")
    return out


def level(site, bid: str) -> int:
    """Le niveau d'un batiment (0 : pas bati) ; le monument : ses etapes."""
    if site is None:
        return 0
    if bid == "monument":
        return int(site.data.monument)
    return int(site.data.buildings.get(bid, 0))


def has(site, bid: str) -> bool:
    return level(site, bid) > 0


def monument_stages(site) -> int:
    return int(site.data.monument) if site is not None else 0


def works(site):
    """Chantier en cours : (id, semaines restantes) ou None."""
    if site is None:
        return None
    job = site.data.build
    return (job[0], int(job[1])) if job else None


def watch_spots(state, tribe_id: int) -> list:
    """[(case, niveau)] : les villages a tour de guet (vision.py : la vue
    de plus, par niveau)."""
    return [
        (s.hex, level(s, "tour"))
        for s in sorted(state.sites.values(), key=lambda s: s.id)
        if s.kind == "village" and s.tribe_id == tribe_id and has(s, "tour")
    ]


# La Pierre dressee : des lieues d'influence de plus, par niveau. La table
# est ICI (places ne lit pas batiments, plus haut) et batiments.VALUES la
# reprend telle quelle : l'ecran affiche ce que le jeu compte.
STONE_INFLUENCE = (1,)


def influence_radius(site, base: int) -> int:
    n = level(site, "pierre")
    return base + (STONE_INFLUENCE[min(n, len(STONE_INFLUENCE)) - 1] if n > 0 else 0)
