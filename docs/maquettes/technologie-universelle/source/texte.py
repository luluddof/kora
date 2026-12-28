"""Dire les choses en français simple : les noms, les nombres avec leur sens, et la cause en trois maillons au plus.

Aucune phrase n'est écrite pour une invention précise : tout vient de l'événement (ce qui manquait, ce qui l'a permis, le voisin).
"""
from nature import AXES, BESOINS, DEGRES, M, SOURCES

VOYELLES = "aàâeéèêiîoôuûyhAÀÂEÉÈÊIÎOÔUÛYH"


def de(nom):
    """le four -> du four ; Mille-Îles -> de Mille-Îles"""
    for a, b in (("le ", "du "), ("les ", "des "), ("la ", "de la "), ("l'", "de l'"), ("un ", "d'un "), ("une ", "d'une ")):
        if nom.startswith(a):
            return b + nom[len(a):]
    return ("d'" if nom[:1] in VOYELLES and nom[:2] != "Ha" else "de ") + nom


def a(nom):
    for x, b in (("le ", "au "), ("les ", "aux ")):
        if nom.startswith(x):
            return b + nom[len(x):]
    return "à " + nom


def nu(nom):
    """sans article"""
    for x in ("le ", "les ", "la ", "l'", "un ", "une "):
        if nom.startswith(x):
            return nom[len(x):]
    return nom


def maj(t):
    return t[:1].upper() + t[1:]


def nombre(x):
    """12 400 -> « 12 000 » ; 3,2 milliards"""
    if x < 10:
        return f"{x:.1f}".rstrip("0").rstrip(".").replace(".", ",")
    for lim, mot in ((1e12, "mille milliards"), (1e9, "milliard"), (1e6, "million")):
        if x >= lim:
            y = x / lim
            t = f"{y:.1f}".rstrip("0").rstrip(".").replace(".", ",") if y < 10 else f"{round(y):,}".replace(",", " ")
            return t + " " + mot + ("s" if y >= 2 and not mot.endswith("s") else "")
    e = max(0, len(str(int(x))) - 2)
    return f"{int(round(x / 10 ** e)) * 10 ** e:,}".replace(",", " ")


def des(x):
    """le nombre suivi de « de » quand il le faut : 3 millions de"""
    t = nombre(x)
    return t + (" de" if "mill" in t else "")


def degres(n):
    i = max(0, min(len(DEGRES) - 1, int(n)))
    j = min(len(DEGRES) - 1, i + 1)
    f = n - i
    if DEGRES[i] < 1e4:
        t = DEGRES[i] + (DEGRES[j] - DEGRES[i]) * f
        return f"{int(round(t / 50) * 50):,} °C".replace(",", " ")
    t = DEGRES[i] * (DEGRES[j] / DEGRES[i]) ** f
    return nombre(t) + (" de" if t >= 1e6 else "") + " degrés"


FIN = ["un centimètre", "un millimètre", "un dixième de millimètre", "un centième de millimètre", "un millième de millimètre", "un dix-millième de millimètre",
       "un cent-millième de millimètre", "la taille de dix atomes", "un atome", "moins qu'un atome"]


def dire_axe(axe, n):
    """Un échelon devient un nombre qui a du sens."""
    n = max(0, n)
    if axe == "chaleur":
        return degres(n)
    if axe == "force":
        return f"{des(10 ** n)} paires de bras" if n >= .15 else "une paire de bras"
    if axe == "finesse":
        return "au " + FIN[min(9, int(n + .35))].split(" ", 1)[1] + " près" if n < 6.65 else ("à dix atomes près" if n < 7.65 else "à l'atome près" if n < 8.65 else "plus fin que l'atome")
    if axe == "vitesse":
        k = 5 * 10 ** n
        if k > 5e7:
            f = k / 1.08e9
            return f"{f * 100:.0f} % de la vitesse de la lumière"
        return f"{nombre(k)} km à l'heure"
    if axe == "purete":
        return f"1 grain étranger sur {nombre(10 ** n)}" if n >= .3 else "tel qu'on le trouve"
    if axe == "signes":
        return f"la mémoire de {des(10 ** n)} anciens".replace("de anciens", "d'anciens") if n >= .3 else "la mémoire d'un ancien"
    if axe == "ensemble":
        return f"{des(30 * 10 ** n)} personnes"
    return f"{n:.1f}"


# ce que l'on dit d'un port qui manque : (avec un nombre si c'est une puissance)
PORTS = {
    "coupe": "un tranchant plus dur", "tient": "une matière plus solide", "feu": "une pierre qui résiste au feu", "brule": "un feu plus riche", "conduit": "un métal qui conduit",
    "clair": "une matière plus claire", "souple": "une matière souple", "leger": "une matière plus légère", "etanche": "un vase qui ne fuit pas", "aimant": "un aimant plus fort",
    "commute": "une porte à courant", "isole": "une matière qui arrête le courant", "coule": "un métal qui coule", "papier": "du papier", "support": "de quoi écrire dessus",
    "courant": "du courant", "force_legere": "une force que l'on emporte", "roule": "la roue", "lien": "une corde", "creuse": "un trou plus profond", "marque": "des signes gravés",
    "calcul": "une machine qui calcule", "droite": "une lumière bien droite", "grave": "un dessin plus fin", "vide": "le vide", "froid": "un grand froid", "orbite": "un pied dans le ciel",
    "loupe": "une loupe", "methode": "l'habitude de l'essai", "aiguille": "l'aiguille du nord", "flotte": "un bateau", "cavale": "une bête à monter", "contact": "des échanges",
    "troupeau": "un troupeau", "champ_connu": "un champ", "terre_ouverte": "une terre ouverte", "fil": "un fil de métal", "reseau": "une ligne à courant", "copie": "de quoi copier",
    "bras_seul": "des machines qui travaillent seules", "eau_ouverte": "de l'eau libre", "place": "de la place", "long_voyage": "de quoi partir cent ans", "doux": "un monde vivable",
    "S:garder": "des vivres gardés", "S:compter": "l'art de compter", "S:mesurer": "l'art de mesurer", "S:charge": "de quoi porter lourd", "S:dire": "des nouvelles rapides", "S:voir": "une lumière la nuit",
    "S:outil": "de bons outils", "S:travail": "des moulins", "graine": "de bonnes graines", "eau_champ": "de l'eau aux champs", "sol": "une terre nourrie", "colle": "un mortier",
}
DEUX = {"chaleur": "une chaleur de {}", "force": "la force de {}", "finesse": "un geste précis {}", "vitesse": "une vitesse de {}", "purete": "une matière plus pure ({})",
        "signes": "{}", "ensemble": "{} qui s'entendent"}
BES = dict({b: d["nom"] for b, d in BESOINS.items()}, **{"S:place": "trouver de la place"})
MANQUE = {
    "S:nourrir": "il y avait trop de bouches", "S:garder": "les vivres se perdaient", "S:chaud": "se chauffer prenait trop de peine", "S:abri": "les maisons ne suffisaient plus",
    "S:vetir": "se vêtir prenait trop de temps", "S:outil": "les outils s'usaient trop vite", "S:travail": "moudre et pomper prenaient trop de bras", "S:charge": "les charges restaient sur place",
    "vitesse": "tout était trop loin", "S:dire": "les nouvelles arrivaient trop tard", "signes": "on oubliait trop", "S:compter": "les comptes ne suivaient plus",
    "S:mesurer": "on mesurait trop mal", "ensemble": "trop de gens ne s'entendaient plus", "S:voir": "les nuits étaient trop noires", "S:place": "le pays était plein",
}


def port_dit(port, niv=None):
    if port in AXES:
        return DEUX[port].format(dire_axe(port, niv or 0))
    if port in M:
        return M[port]["nom"]
    if port in SOURCES:
        return SOURCES[port]
    return PORTS.get(port, port)


# ce qui pousse une machine, en deux mots
POUSSE = {"pierres_lourdes": "aux pierres lourdes", "bras": "à bras", "levier": "à bras", "trait": "à bêtes", "roue_eau": "à eau", "moulin_vent": "à vent", "vapeur": "à vapeur", "turbine_vapeur": "à vapeur", "feu_dedans": "à moteur",
          "souffle_feu": "à souffle de feu", "moteur_courant": "à courant", "dynamo": "à courant", "ligne": "à courant", "pile": "à pile", "lumiere_courant": "à soleil", "etoile_feu": "à feu d'étoile",
          "miroirs_ciel": "à miroirs du ciel", "puits_feu": "à puits de feu", "roue_mer": "à marée", "matiere_force": "à matière défaite", "courant_air": "à courant sans fil", "fil_parfait": "à courant",
          "rayon_force": "à rayon", "pile_dense": "à grande pile", "roue_vide": "à roue lancée", "lumiere_bouteille": "à lumière en bouteille", "coquille": "à soleil entier"}
DE_QUOI = {m: ("de " if d["nom"][0] not in "l" or d["nom"][:2] != "l'" else "d'") + nu(d["nom"]) for m, d in M.items()}
DE_QUOI.update({e: "de " + n for e, n in {"matiere_tressee": "matière tressée", "verre_etoile": "verre d'étoile", "pierre_legere": "pierre légère", "metal_memoire": "métal qui se souvient", "atelier_atomes": "atomes posés"}.items()})
MACHINE = {"moudre", "broyer", "filature", "tour", "machine_outil", "chariot", "rail", "voiture", "aile", "moteur", "machine_champ", "pieces_pareilles", "bras_machine", "souffle", "haut_four",
           "froid", "canal", "charrue", "mine_seche", "bateau"}
CORPS = {"lame", "houe", "charrue", "chariot", "rail", "maison_terre", "tour_metal", "champ", "tour", "machine_outil"}


def nom_chaine(effets, e, pousse=None, corps=None):
    """« le moulin à eau », « l'outil de bronze » : la chose, ce qui la pousse, ce qui la fait."""
    if e == "lame":
        return {"silex": "la lame de pierre", None: "l'outil à lame"}.get(corps, "l'outil " + DE_QUOI.get(corps, ""))
    if e == "champ":
        return {"pierre": "le champ", "silex": "le champ", None: "le champ"}.get(corps, "le champ au fer" if corps in ("fer", "acier", "acier_coule") else "le champ")
    if e == "charrue" and pousse:
        return "la charrue " + POUSSE.get(pousse, "")
    n = effets[e]["nom"]
    if e == "rail" and pousse in POUSSE:
        return "le train " + POUSSE[pousse]
    if e in MACHINE and pousse in POUSSE:
        return n + " " + POUSSE[pousse]
    if e == "tour_metal" and corps in DE_QUOI:
        return "la maison à os " + DE_QUOI[corps]
    return n


SIMPLES = {"roule", "troupeau", "champ_connu", "cavale", "flotte", "loupe", "fil", "lien", "copie", "aiguille", "calcul", "droite", "reseau", "methode", "orbite", "vide", "froid", "grave"}


# ---------------------------------------------------------------- la cause, en trois maillons au plus
CAUSES = {"faim": "trop de bouches pour la terre", "pauvre": "les bras libres ont fondu", "terre": "la terre était usée", "guerre": "les guerres avec les voisins",
          "metiers": "trop de métiers pour trop peu de monde", "sec": "des années sans pluie", "voisin": "un voisin qui vendait est tombé", "faute": "un monde trop loin"}


PLUS = {"chaleur": "plus de chaleur", "force": "plus de force", "finesse": "un geste plus fin", "vitesse": "plus de vitesse", "purete": "une matière plus pure", "signes": "plus de signes gardés",
        "ensemble": "plus de gens qui s'entendent"}


def a_faire(eff, ev):
    """Le chaînon cherché : ce que l'on voulait faire, et ce qui y manquait."""
    return f"{PLUS.get(ev['port']) or port_dit(ev['port'])} pour {eff[ev['pour']]['nom']}"


def cause(w, ev):
    """La liste des maillons (au plus trois), chacun une courte phrase."""
    g, L = ev["genre"], []
    eff, P = w.effets, w.peuples
    p = P[ev["p"]]
    if g in ("trouve", "reprise"):
        b = ev.get("besoin")
        L.append(MANQUE.get(b, "on essayait, pour voir") if b else "on essayait, pour voir")
        if b and ev.get("pour"):
            L[0] += f", et il fallait {a_faire(eff, ev)}"
        pm = ev.get("permis")
        if pm:
            k = pm["par"]
            quoi = port_dit(pm["port"], pm["niv"])
            if k[0] == "e":
                n = eff[k[1]]["nom"]
                if pm["port"] in SIMPLES or pm["port"] in M:
                    L.append(f"on a maintenant {n}")
                else:
                    L.append(f"{n} {'donnent' if n.startswith('les ') or ' et ' in n else 'donne'} enfin {quoi}")
            elif k[0] == "i":
                L.append(f"{P[k[2]].nom} vend {de(M[k[1]]['nom'])}" if k[1] in M else f"{P[k[2]].nom} vend {quoi}")
            elif k[0] == "m":
                L.append(f"on peut enfin prendre {M[k[1]]['nom']}")
            else:
                L.append(f"le pays donne {quoi}")
        if ev.get("ruine"):
            x = ev["an"] - ev["ruine"]
            L.append(f"les anciens le savaient, il y a {round(x, -1):.0f} ans" if x >= 60 else "on s'en souvenait encore")
        elif ev.get("voisin") is not None:
            L.append(f"on l'a vu chez les gens {de(P[ev['voisin']].nom)}")
        return L[:3]
    if g == "chute":
        L.append(CAUSES[ev["cause"]])
        t = ev.get("tenait")
        if t is not None:
            if ev["cause"] == "voisin":
                L[0] = f"{P[t].nom} est tombé, et vendait ce qui manque ici"
            elif t in eff:
                n, s = eff[t]["nom"], eff[t]["nom"].startswith("les ")
                L.append({"metiers": f"{n} {'demandaient' if s else 'demandait'} trop de gens", "terre": f"{n} {'usent' if s else 'use'} le sol"}.get(ev["cause"], n))
            elif t in M:
                L.append(f"{M[t]['nom']} s'épuise")
        if ev.get("aussi"):
            L.append("et " + CAUSES[ev["aussi"]])
        return L[:3]
    if g == "separe":
        if ev["raison"] == "place":
            return [f"plus de place {de(P[ev['mere']].nom).replace('de ', 'à ', 1) if False else 'chez les gens ' + de(P[ev['mere']].nom)}"]
        if ev["raison"] == "chute":
            return [f"{P[ev['mere']].nom} est tombé : plus personne ne répond"]
        loin = ev["reponse"] if ev["reponse"] > ev["trajet"] else ev["trajet"]
        return [f"{'une réponse' if ev['reponse'] > ev['trajet'] else 'le voyage'} depuis {P[ev['mere']].nom} prend {duree(loin)}", "trop de gens ici pour attendre un ordre de là-bas"]
    if g == "monde":
        return ["le pays était plein", f"{eff[ev['avec']]['nom']} y mène en {duree(ev['ans'])}" if ev.get("avec") else ""]
    if g == "age":
        s = [BES[b] for b in ev["sert"]]
        return ["on s'en sert pour " + (", ".join(s[:3]) if len(s) <= 3 else ", ".join(s[:3]) + (" et une autre chose" if len(s) == 4 else f" et {len(s) - 3} autres choses"))]
    if g == "usage":
        return [f"{nombre(10 ** max(0, ev['gain']))} fois mieux, ou moins cher" if ev["gain"] > .08 else "un peu moins de peine"]
    if g == "oubli":
        return ["trop peu de gens pour tous ces métiers"]
    if g == "eteint":
        return [CAUSES.get(ev["raison"], "plus personne")]
    if g == "arrive":
        return [f"elles sont venues {de(P[ev['de']].nom)}" if ev["quoi"] == "betes" else f"venu {de(P[ev['de']].nom)}"]
    return []


def duree(ans):
    if ans < .03:
        return "quelques heures" if ans < .003 else "quelques jours"
    if ans < 1:
        m = max(1, round(ans * 12))
        return f"{m} mois"
    return f"{nombre(ans)} an" + ("s" if ans >= 2 else "")


def dire(w, ev):
    """L'événement en une phrase, sans sa cause."""
    eff, P = w.effets, w.peuples
    g = ev["genre"]
    if g == "trouve":
        return maj(eff[ev["e"]]["nom"])
    if g == "reprise":
        return maj(eff[ev["e"]]["nom"]) + ", de nouveau"
    if g == "usage":
        n = nom_chaine(eff, ev["e"], *ev["source"])
        a_ = nom_chaine(eff, ev["avant"], *ev["source_avant"])
        return f"Pour {BES[ev['besoin']]} : {n}" + (f" (avant : {a_})" if n != a_ else "")
    if g == "age":
        return "L'âge " + de(eff[ev["e"]]["nom"])
    if g == "chute":
        n = len(ev["perdus"])
        return f"Chute : de {nombre(ev['pop0'])} à {des(ev['pop1'])} personnes ; {n} savoir" + ("s perdus" if n > 1 else " perdu")
    if g == "separe":
        return f"{P[ev['p']].nom} devient un peuple à part"
    if g == "monde":
        return f"Des gens {de(P[ev['mere']].nom)} s'installent sur {P[ev['p']].nom}"
    if g == "oubli":
        return "On oublie " + ", ".join(eff[e]["nom"] for e in ev["perdus"][:4])
    if g == "eteint":
        return f"Plus personne ne vit ici"
    if g == "arrive":
        return {"betes": "Des bêtes à élever arrivent", "grain": "Une herbe à grain arrive", "gomme": "La gomme des arbres arrive"}[ev["quoi"]]
    if g == "bloc":
        return f"{maj(eff[ev['e']]['nom'])} : un savoir devenu un simple bloc (sert à {ev['sert']} choses)"
    return g
