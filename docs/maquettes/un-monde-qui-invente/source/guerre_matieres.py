"""Valeurs PROVISOIRES des matieres dont schemas_guerre.py a besoin (ordres de grandeur).
Aucun procede ici. « heures » : prix provisoire d'un kilo pret a servir. A remplacer par matieres.py + procedes.py.
Pas de poudre dans ce fichier : voir guerre/RAPPORT.txt."""
from base import Matiere

_C = ("densite", "traction", "compression", "module", "ressort", "choc", "durete", "souplesse")
_T = """if bois 0.3 670 105 52 10 900 15 2.5 0.25
chene bois 0.08 720 97 50 12 420 14 2.8 0.1
pin bois 0.05 510 85 44 11 450 9 1.8 0.1
bouleau bois 0.06 640 110 54 14 560 14 2.2 0.15
bambou bois 0.03 700 170 60 17 780 35 2.5 0.35
frene bois 0.1 680 103 51 12 520 20 2.6 0.2
palmier bois 0.05 550 60 35 8 330 12 1.8 0.2
ebene bois 0.6 1100 160 90 17 520 12 3.5 0.05
teck bois 0.12 640 100 58 12 470 11 2.5 0.1
osier bois 0.08 450 70 25 7 420 15 1.5 0.8
silex pierre 0.2 2600 60 400 80 0 0.03 7 0
obsidienne pierre 0.2 2400 45 300 70 0 0.01 5.5 0
granit pierre 0.12 2700 12 180 55 0 0.08 6.5 0
calcaire pierre 0.05 2300 5 60 35 0 0.04 3 0
argile terre 0.01 1800 0.1 0.5 0.05 0 0.01 1 0.6
terre_damee terre 0.002 1950 0.2 2.5 0.5 0 0.01 1.5 0
brique_crue terre 0.004 1700 0.2 2 0.3 0 0.01 1.5 0
brique_cuite terre 0.02 1800 1.5 15 10 0 0.02 3.5 0
terre_cuite terre 0.1 1850 8 30 15 0 0.02 3.5 0
mortier terre 0.01 1700 0.3 2.5 3 0 0.01 3 0
cuivre metal 12 8930 300 300 120 35 300 3 0.35
plomb metal 6 11340 15 15 16 0.4 60 1.5 0.6
bronze metal 25 8780 450 450 110 70 80 3.8 0.15
fer_doux metal 12 7750 330 330 195 25 200 4 0.25
acier metal 30 7800 800 800 205 130 60 6 0.15
acier_fin metal 80 7820 1200 1200 207 300 70 6.7 0.2
lin fibre 3 1480 700 0 55 600 5 0 0.9
chanvre fibre 2.5 1480 600 0 50 500 5 0 0.85
coton fibre 1.5 1520 400 0 8 900 5 0 1
laine fibre 1 1310 170 0 3 900 5 0 1
soie fibre 40 1340 550 0 12 2500 20 0 1
tendon fibre 6 1100 120 0 1.2 2500 30 0 0.7
peau_brute peau 0.8 1200 60 0 1.5 300 25 2 0.4
cuir peau 4 950 25 10 0.15 400 20 1.5 0.8
boyau peau 5 1250 230 0 3 1800 20 0 0.9
corne corne 2 1280 120 130 2.5 1500 25 2.5 0.2
os corne 0.5 1950 140 170 18 250 2 3.5 0
papier papier 6 800 40 0 3 300 5 0 0.9"""
_N = {"chene": "chêne", "frene": "frêne", "ebene": "ébène", "terre_damee": "terre damée", "brique_crue": "brique crue", "brique_cuite": "brique cuite", "terre_cuite": "terre cuite", "fer_doux": "fer", "acier_fin": "acier fin", "peau_brute": "peau crue"}
MATIERES = []
for _l in _T.splitlines():
    _i, _f, _h, *_v = _l.split()
    MATIERES.append(Matiere(_i, _N.get(_i, _i), _f, {k: float(x) for k, x in zip(_C, _v) if float(x)}, (), float(_h), "provisoire, ordre de grandeur"))
