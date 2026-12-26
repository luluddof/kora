"""ages.py : le nom d'une epoque vient de ce que les gens FONT, jamais d'une date ni d'un palier choisi d'avance."""
def matiere(p):
    u = p.usage
    if max(u("puddlage"), u("fonte_coke"), u("laminoir")) > .25: return "fer industriel"
    if max(u("haut_fourneau"), u("fonte_precoce")) > .35: return "fonte"
    if max(u("bas_fourneau"), u("cheminee_tirage"), u("acier_creuset"), u("affinage")) > .3: return "fer"
    if u("bronze_etain") > .3: return "bronze"
    if max(u("cuivre_arsenic"), u("creuset_cuivre")) > .3: return "cuivre"
    if u("hache_polie") > .3: return "pierre polie"
    return "pierre taillée"
def force(p):
    f = p.qui.get("force", ""); v = p.F["force"]
    return "vapeur" if v >= 6 else "eau et vent" if v >= 4 else "bêtes" if p.F["dresser"] >= 2 else "bras"
def memoire(p):
    v = p.F["memoire"]
    if v >= 5: return "livre imprimé"
    if p.usage("cordes_nouees") > .3 and v < 3: return "cordes à nœuds"
    return "écrit pour beaucoup" if v >= 4 else "scribes" if v >= 3 else "parole"
def vie(p):
    a = p.act; g = lambda k: a.get(k, 0)
    if g("champ") > .5: return "champs"
    if g("elevage") > .45: return "troupeaux"
    if g("peche") > .55: return "pêche"
    return "cueillette et chasse"
def ordre(p):
    c = p.F["coordonner"]; t = max(("palais", "guerriers", "pretres", "marchands", "maitres", "savants", "anciens", "ouvriers"), key=lambda k: p.W[k])
    n = "empire" if c >= 5 else "État" if c >= 4 else "chefferie" if c >= 3 else "clans"
    return n, t
def age(p):
    m, f, e, v, (o, t) = matiere(p), force(p), memoire(p), vie(p), ordre(p)
    return dict(matiere=m, force=f, memoire=e, vie=v, ordre=o, tete=t)
