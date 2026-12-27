"""LE MONDE QUI INVENTE : les pieces communes du prototype (2026-12-26).

Rien ici n'est une invention de notre histoire. Il y a :
  - des MATIERES, avec leurs proprietes physiques ;
  - des PROCEDES : une matiere, un geste, une condition -> une autre matiere (la
    verite de la nature, la meme dans tous les mondes) ;
  - des CAPACITES : ce qu'un peuple sait atteindre (chaleur, purete, precision...),
    en unites vraies ; elles montent en pratiquant ;
  - des SCHEMAS : un principe physique et ses PLACES a remplir (le tube, le corps
    lance, le support...) ; les mesures (portee, poids, prix...) se CALCULENT ;
  - des MODELES : un schema, ses places remplies, ses dimensions. C'est cela,
    une invention. Personne ne l'a ecrite.
Bibliotheque standard seulement, aucun hasard ici.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, NamedTuple


class Matiere(NamedTuple):
    id: str
    nom: str  # « bronze », « bambou », « terre cuite »
    famille: str  # bois, pierre, terre, metal, fibre, peau, sel, poudre, liquide, combustible, aliment, verre, papier, corne
    props: dict  # voir PROPS ; une propriete absente vaut 0
    brute: tuple = ()  # les marques de terre ou on la trouve telle quelle ; () : il faut la faire
    heures: float = 1.0  # heures de travail pour un kilo, si elle est brute
    source: str = ""  # d'ou viennent les nombres


PROPS = {
    "densite": "kg/m3",
    "traction": "MPa, avant de rompre en tirant",
    "compression": "MPa",
    "module": "GPa, raideur",
    "ressort": "J/kg que la matiere rend quand on la plie puis la lache",
    "choc": "kJ/m2, tenacite : casse-t-elle net (petit) ou plie-t-elle (grand)",
    "durete": "Mohs",
    "fusion": "degres C (0 : ne fond pas, brule ou se casse avant)",
    "tient_chaud": "degres C supportes en service",
    "energie": "MJ/kg en brulant",
    "gaz": "0..1 : part de cette energie qui pousse vite (poudres) ; 0 : brule lentement",
    "souplesse": "0..1 : se tord, se noue, se coud",
    "etanche": "0..1 : retient l'eau, l'air",
    "clair": "0..1 : laisse passer la lumiere",
    "mange": "MJ/kg que le corps en tire",
    "garde": "semaines avant de se gater a l'air",
    "aimant": "0..1", "conduit": "0..1 : courant", "lisse": "0..1 : se couvre de signes, d'encre",
}

CAPS = {
    "chaleur": "degres C du meilleur feu",
    "air": "0..3 : choisir un feu qui etouffe ou qui souffle",
    "coulee": "kg de metal ou de verre fondus d'un coup",
    "finesse": "0..5 : broyer, tamiser",
    "purete": "0..5 : laver, cristalliser, filtrer, distiller",
    "precision": "0..5 : ajuster (0 : a l'oeil, 3 : un piston tient, 5 : une vis fine)",
    "mesure": "0..5 : compter, peser, noter, repeter",
    "force": "kW continus d'un seul moteur (homme 0,075 ; boeuf 0,35 ; roue a eau 2-5)",
    "assemblage": "0..5 : tenons, cerclage, couture, rivets",
    "entente": "personnes que l'on sait faire travailler ensemble",
}


class Procede(NamedTuple):
    id: str
    geste: str  # « griller », « laver a l'eau chaude puis laisser secher »
    entree: tuple  # ((selecteur, kilos par kilo produit), ...)
    demande: dict  # capacite -> minimum
    sortie: str  # l'id de la matiere obtenue
    heures: float  # heures de travail par kilo produit, en plus des entrees
    signe: str = ""  # ce que voit celui qui le fait sans le vouloir
    voisins: tuple = ()  # les gestes ordinaires (GESTES) pendant lesquels cela arrive par accident
    source: str = ""


# Les gestes de tous les jours : c'est en les faisant que l'on voit des choses.
GESTES = (
    "cuisiner", "saler", "fumer_viande", "brasser", "tanner", "teindre", "potier", "forger", "fondre", "charbonner", "verrier", "macon",
    "miner", "cultiver", "elever", "offrir_au_feu", "chercher_l_immortalite", "tisser", "corder", "charpenter",
    "naviguer", "pecher", "chasser", "se_battre", "assieger", "compter", "observer_le_ciel", "jouer_de_la_musique", "nettoyer_l_etable",
)


@dataclass(frozen=True)
class Place:
    """Une place a remplir dans un schema."""
    nom: str
    familles: tuple  # les familles de matieres acceptees
    test: Callable | None = None  # props -> bool, en plus
    vide: bool = False  # peut rester vide


@dataclass(frozen=True)
class Schema:
    id: str
    principe: str  # le phenomene qu'il faut avoir vu : « le_feu_qui_pousse », « le_bois_qui_se_detend »...
    metier: tuple  # les GESTES dont les gens savent faire ces pieces
    sert: tuple  # les fonctions ou il peut servir
    places: tuple  # (Place, ...)
    dims: dict  # nom -> (valeurs croissantes) : une generation avance d'un cran
    variantes: dict  # nom -> (choix, ...) : support, allumage, forme...
    mesures: Callable  # (choix, dims, variantes, caps, M) -> dict ou None (impossible)
    nom: Callable  # (choix, dims, variantes, mesures, M) -> « tube tonnant de bambou »
    organes: tuple = ()  # les pieces que d'autres schemas peuvent reprendre : « tube », « vis », « engrenage »...


@dataclass
class Modele:
    """UNE INVENTION : un schema, ses places remplies, ses dimensions."""
    schema: str
    choix: dict  # place -> id de matiere
    dims: dict  # nom -> rang dans Schema.dims
    variantes: dict
    parents: tuple = ()  # les modeles d'ou il vient
    n: int = 0
    faits: dict = field(default_factory=dict)

    def cle(self) -> tuple:
        return (self.schema, tuple(sorted(self.choix.items())), tuple(sorted(self.dims.items())), tuple(sorted(self.variantes.items())))


# LES MESURES, les memes mots pour tous les schemas (n'en mettre que celles qui ont un sens).
MESURES = {
    # communes
    "cout": "heures de travail pour en faire un, matieres comprises",
    "vie": "annees, ou coups, avant de le refaire",
    "poids": "kg", "equipe": "personnes pour s'en servir", "apprentissage": "jours pour savoir s'en servir",
    "pluie": "0..1 : ce qu'il en reste sous la pluie", "danger": "chance par usage de blesser les siens",
    "bruit": "0..1", "echelle": "personnes qu'il faut pour qu'un atelier en vive",
    # se battre
    "portee": "m, tir utile", "perce": "J/mm2 a la moitie de la portee (armure de cuir 0,4 ; fer 1,5 a 2,5)",
    "arret": "J sur la cible a la moitie de la portee", "zone": "m2 touches", "cadence": "coups par minute",
    "mur": "kJ par coup utile contre un mur", "feu": "0..1 : allume ce qu'il touche", "vitesse": "km par jour en campagne",
    # se proteger
    "hauteur": "m", "epaisseur": "m", "tient": "kJ qu'un metre de mur avale avant de s'ouvrir", "pare": "J/mm2 arretes",
    # produire
    "rend": "unites par heure de travail (dire laquelle : cle « unite »)", "puissance": "kW utiles", "unite": "texte",
    "mange_bois": "kg de bois par unite", "sol": "effet sur le sol, par an",
    # transporter, dire
    "charge": "kg portes", "km_jour": "km par jour", "cout_tkm": "heures de travail pour une tonne sur un km",
    "signes_h": "mots notes ou envoyes par heure de travail",
}


def cherche(sel: str, M: dict) -> list:
    """Les matieres d'un selecteur : un id, « famille:bois », ou « famille:metal,densite>7000 »."""
    if sel in M:
        return [sel]
    parts = sel.split(",")
    out = [m for m in M.values() if parts[0].startswith("famille:") and m.famille == parts[0][8:]]
    for p in parts[1:]:
        for op in (">", "<"):
            if op in p:
                k, v = p.split(op)
                out = [m for m in out if (m.props.get(k, 0) > float(v)) == (op == ">")]
    return sorted(m.id for m in out)


def cout_matieres(M: dict, P: list, terre: set, caps: dict) -> dict:
    """{matiere: heures par kilo} : tout ce que CE peuple peut obtenir ICI. Le prix
    d'une chose faite est celui de ses entrees, plus son travail."""
    out = {m.id: m.heures for m in M.values() if m.brute and set(m.brute) & terre}
    moved = True
    while moved:
        moved = False
        for p in P:
            if any(caps.get(k, 0) < v for k, v in p.demande.items()):
                continue
            total = p.heures
            for sel, kg in p.entree:
                have = [out[i] for i in cherche(sel, M) if i in out]
                if not have:
                    break
                total += kg * min(have)
            else:
                if total < out.get(p.sortie, 1e18) - 1e-9:
                    out[p.sortie] = total
                    moved = True
    return out
