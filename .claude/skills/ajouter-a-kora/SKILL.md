---
name: ajouter-a-kora
description: Ajouter ou changer quelque chose dans le jeu Kora (une règle, un savoir, un écran, un ordre, un événement, l'IA, la carte, l'équilibre) sans se perdre dans le code ni lire toutes les notes. À utiliser avant d'écrire du code dans src/kora, ou pour savoir où se trouve une chose et quelles règles la concernent.
---

# Ajouter à Kora

## 1. Comprendre la demande

- Chaque phrase de l'auteur devient un point à livrer.
- `python tools/notes.py demandes MOT` : ce qu'il a déjà dit là-dessus. Il ne doit pas le répéter.
- Un réglage à augmenter ou à réduire : vérifier le SENS (« monde grand » = peu de vue).

## 2. Lire peu, mais juste

- `python tools/notes.py regles MOT` : les règles du code sur ce sujet (sans mot : la liste des thèmes).
- `docs/code/carte-du-depot.txt`, section 5 : « où changer X ».
- `docs/code/ajouter-un-systeme.txt`, sections 1 et 2 (les étages, la recette) : en entier pour un système NEUF.
- `python tools/dependances.py qui MODULE` : qui dépend de ce module.

## 3. Les règles qui cassent le plus souvent

- La simulation n'importe jamais pygame et ne lit jamais `state.viewer`. L'écran ne change la partie QUE par un ordre
  de `commands.py` (sinon le jeu à plusieurs diverge).
- Aucun hasard ni heure hors des portes prévues : le jeu est déterministe.
- Un système vit dans SON module et se branche par `systems.py`.
- Un champ nouveau a un type précis et une valeur par défaut : la sauvegarde s'en déduit, les vieilles parties s'ouvrent.
- Toute la dimension : règle, écran, IA, carte, événements, équilibre, sauvegarde.
- Deux agents en même temps : une copie de travail chacun (`git worktree`), et jamais le même fichier. `render.py` est le
  fichier où l'on se marche dessus.

## 4. Pendant et après

    python tools/essais.py vite                          pendant le travail (30 s ; rate environ une erreur sur cinq)
    python tools/essais.py                               avant un commit : les tests touchés
    python tools/empreinte.py check empreinte.json       une optimisation ne change rien au jeu

Le jeu change exprès : ré-enregistrer l'empreinte, et le dire. Puis le skill `jouer-kora`.

## 5. Les notes (le chantier n'est pas fini sans elles)

VISION sections 3 et 5 ; la spec du jour ; une règle nouvelle dans `ajouter-un-systeme.txt`, à son thème ; la carte du
dépôt ; le README si le joueur voit un changement ; puis `python tools/notes.py write` et `check` (0 problème).
La date se lit (`notes.py status`), elle ne s'invente pas.

## Dessiner en 3D

Blender (5.3, sur le PC de l'auteur) se pilote sans fenêtre :
`blender --background --factory-startup --python script.py -- SORTIE.png`. Les figures du jeu sont cuites une fois et
livrées dans `data/figures` (`tools/cuire_figures.py`) : même lumière, même angle, fond transparent.
