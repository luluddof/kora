"""Les pays : ce que la terre donne. Des nombres de 0 (rien) à 1 (partout). « riche » : ce que rend un champ."""

TYPES = {
 "vallee":   dict(nom="Grand-Fleuve", aire=30_000, riche=1.7, fragile=1.1, riviere=1, argile=1, grain=1, betes=.6, bois=.3, herbe=.8, sel=.4, calcaire=.5, minerai_cuivre=.15, minerai_fer=.25, soleil=.8, gibier=.5, cueillette=.6, poisson=.7, peau=.5, silex=.5, pierre=.4, sable=.8, vent=.3, huile_terre=.3, terre_grise=.4),
 "cote":     dict(nom="Côte-Verte", aire=40_000, riche=1.0, fragile=.8, mer=1, vent=.9, riviere=.7, bois=.8, charbon_terre=.8, minerai_fer=.7, minerai_cuivre=.35, minerai_etain=.5, betes=.7, grain=.6, pierre=.7, silex=.8, argile=.6, sable=.7, sel=.6, calcaire=.8, herbe=.7, gibier=.6, cueillette=.5, poisson=.8, peau=.6, pierre_aimant=.2, huile_terre=.3, soleil=.3),
 "montagne": dict(nom="Hauts-Monts", aire=35_000, riche=.5, fragile=1.0, riviere=.9, minerai_cuivre=.9, minerai_etain=.6, minerai_fer=.8, charbon_terre=.4, pierre=1, bois=.7, betes=.45, grain=.3, herbe=.5, terres_rares=.5, lourdes=.6, terre_grise=.4, pierre_aimant=.6, gibier=.6, cueillette=.4, peau=.6, silex=.5, argile=.3, sable=.3, sel=.3, calcaire=.8, vent=.6, soleil=.5, poisson=.2),
 "steppe":   dict(nom="Grande-Herbe", aire=140_000, riche=.45, fragile=1.2, betes=1, herbe=1, vent=.8, grain=.5, charbon_terre=.5, minerai_fer=.5, minerai_cuivre=.4, bois=.08, peau=1, sel=.7, huile_terre=.5, gibier=.9, cueillette=.2, silex=.4, pierre=.3, argile=.4, sable=.5, riviere=.25, soleil=.6, calcaire=.2, lourdes=.3),
 "foret":    dict(nom="Bois-Profond", aire=60_000, riche=.7, fragile=.7, bois=1, riviere=.8, gibier=1, minerai_fer=.6, peau=.9, grain=.35, betes=.5, herbe=.5, cueillette=.7, poisson=.5, argile=.6, sable=.5, silex=.5, pierre=.5, charbon_terre=.5, sel=.2, calcaire=.4, vent=.4, soleil=.2, pierre_aimant=.3, minerai_etain=.2),
 "iles":     dict(nom="Mille-Îles", aire=12_000, riche=1.0, fragile=.9, mer=1, poisson=1, vent=1, bois=.5, gomme=.4, argile=.35, sable=.8, sel=.9, silex=.5, pierre=.6, herbe=.6, cueillette=.8, grain=.35, gibier=.15, betes=.15, soleil=.7, calcaire=.7, riviere=.2, peau=.15, terres_rares=.3),
 "desert":   dict(nom="Pays-de-Sable", aire=120_000, riche=.16, fragile=1.7, soleil=1, sable=1, sel=1, huile_terre=1, minerai_cuivre=.5, betes=.45, vent=.6, riviere=.2, bois=.07, herbe=.25, argile=.4, pierre=.7, silex=.8, grain=.4, gibier=.3, cueillette=.25, peau=.5, calcaire=.6, terre_grise=.3, minerai_fer=.3, lourdes=.4),
 "jungle":   dict(nom="Forêt-Chaude", aire=70_000, riche=.8, fragile=.9, bois=1, gomme=1, cueillette=1, riviere=.9, grain=.4, gibier=.7, herbe=.9, poisson=.6, argile=.6, terre_grise=.9, minerai_fer=.4, minerai_etain=.5, soleil=.5, pierre=.3, silex=.3, sable=.3, peau=.4, calcaire=.4, sel=.1, vent=.1, betes=.08),
 "plateau":  dict(nom="Hautes-Terres", aire=60_000, riche=.5, fragile=1.1, betes=.5, grain=.7, minerai_etain=.8, minerai_cuivre=.8, terres_rares=.8, vent=.6, soleil=.9, bois=.2, herbe=.6, pierre=.9, silex=.6, argile=.5, sable=.4, sel=.6, gibier=.4, cueillette=.35, peau=.5, calcaire=.5, riviere=.35, pierre_aimant=.3, minerai_fer=.3, lourdes=.4),
 "nord":     dict(nom="Pays-Blanc", aire=110_000, riche=.12, fragile=1.3, gibier=.9, poisson=.8, peau=1, bois=.5, minerai_fer=.8, huile_terre=.5, riviere=.6, mer=.6, betes=.4, herbe=.3, cueillette=.2, pierre=.8, silex=.4, charbon_terre=.3, vent=.8, sable=.3, argile=.2, soleil=.1, terres_rares=.6, lourdes=.4),
}

# hors du monde : ni bois, ni bêtes, ni herbe ; de la pierre, du métal, du soleil plus ou moins
LOIN = {
 "lune":    dict(nom="la Lune grise", aire=6e4, riche=.02, fragile=.3, soleil=.9, pierre=1, sable=1, terre_grise=.8, minerai_fer=.6, sel=.3, calcaire=.3, argile=.4, terres_rares=.4, grain=.3, lourdes=.3),
 "rouge":   dict(nom="la Planète rouge", aire=3e5, riche=.04, fragile=.4, soleil=.45, pierre=1, sable=1, minerai_fer=1, argile=.7, sel=.6, calcaire=.5, vent=.3, terres_rares=.5, grain=.3, minerai_cuivre=.4, terre_grise=.5),
 "glace":   dict(nom="la Lune de glace", aire=1e5, riche=.015, fragile=.4, soleil=.03, mer=.6, sel=.9, pierre=.4, sable=.3, terres_rares=.3, grain=.3, lourdes=.2, poisson=0),
 "ceinture":dict(nom="les Pierres errantes", aire=5e4, riche=.01, fragile=.3, soleil=.2, pierre=1, minerai_fer=1, minerai_cuivre=.7, terres_rares=1, terre_grise=.7, sable=.5, lourdes=.7, grain=.3, minerai_etain=.6),
 "soeur":   dict(nom="la Terre sœur", aire=3e6, riche=.6, fragile=.9, soleil=.7, riviere=.6, mer=.8, argile=.8, bois=.3, herbe=.6, pierre=.8, sable=.7, sel=.6, calcaire=.6, minerai_fer=.6, minerai_cuivre=.5, vent=.7, grain=.4, betes=.05, terres_rares=.5, terre_grise=.6, lourdes=.4, minerai_etain=.3, cueillette=.3),
 "sombre":  dict(nom="le Monde sombre", aire=2e5, riche=.03, fragile=.4, soleil=.15, pierre=1, sable=.8, minerai_fer=.9, sel=.5, argile=.5, lourdes=.9, terres_rares=.8, grain=.3, vent=.6, minerai_cuivre=.6, terre_grise=.6),
}

# des mondes : quels pays, et ceux où quelqu'un vit déjà au premier feu (les autres sont vides)
MONDES = {
 "nôtre":  (["vallee", "cote", "montagne", "steppe", "foret", "iles", "desert", "plateau"], 6),
 "îles":   (["iles", "iles", "iles", "cote", "jungle", "iles", "nord", "cote"], 6),
 "sec":    (["steppe", "desert", "plateau", "steppe", "desert", "vallee", "plateau", "montagne"], 6),
 "vert":   (["foret", "jungle", "foret", "vallee", "jungle", "cote", "nord", "montagne"], 6),
}
