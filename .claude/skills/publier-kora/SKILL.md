---
name: publier-kora
description: Publier une version de Kora (étiquette, GitHub Releases, itch.io, devlog) et mettre à jour les exe de l'auteur sur son PC. À utiliser quand l'auteur dit de publier, demande un nouvel exe, demande de mettre à jour itch.io, ou quand une publication a échoué.
---

# Publier Kora

Avec l'accord de l'auteur seulement. Un « oui » vaut pour cette version, pas pour la suivante.
Règle : publier dès que la version corrige sans rien rendre pire que la version en ligne.

## 1. Avant

1. Le jeu a été joué (skill `jouer-kora`). Ce qui ne l'a pas été se dit.
2. `python tools/essais.py tout` (10 à 16 minutes), puis `python tools/essais.py verifier` : il refuse s'il reste un test
   pas réussi. Sur GitHub, les tests sont quatre tâches, « tests (1) » à « tests (4) », sans carte graphique et avec la
   vraie planète ; l'exe attend les quatre. Le détail d'un échec est à la dernière étape de sa part.
3. `python tools/empreinte.py check empreinte.json` ; `python tools/accents.py` (0).
4. La version : `src/kora/__init__.py` ; `.github/release-notes.md` (ce que le joueur voit, en mots simples) ; README ;
   VISION (sections 3 et 5) ; la spec ; « A jour pour la version » dans la carte du dépôt ; `notes.py write` et `check`.
5. Le dépôt est PUBLIC. Chercher dans ce qui part : e-mail, chemin personnel, vrai nom, code du mode debug.
6. Construire les deux exe à part et les lancer avec un `APPDATA` isolé, le jeu à deux compris.

## 2. Publier

Pousser en tant que `luluddof`, puis revenir au compte habituel (`gh auth status` avant, pour savoir lequel) :

    gh auth switch --user luluddof
    git -c credential.helper= -c "credential.helper=!gh auth git-credential" push origin main
    git tag -a vX.Y.Z -m "..."      puis pousser l'étiquette de la même façon

GitHub teste, construit, publie la Release et envoie sur itch.io. Rien ne démarre :
`gh workflow run release.yml -R luluddof/kora --ref vX.Y.Z`. Seul itch.io a échoué :
`gh workflow run itch.yml -R luluddof/kora -f etiquette=vX.Y.Z`. Deux versions trop proches : itch.io refuse la seconde,
relancer un peu plus tard.

## 3. Vérifier en ligne, comme un visiteur

La Release est « Latest », les deux fichiers se téléchargent, la page itch.io montre la bonne version.

## 4. itch.io : les nouvelles vont dans le DEVLOG

Jamais dans la description. Un article à chaque GRAND PAS, anglais puis français. Texte et mode d'emploi :
`docs/itch/devlog.md`. La page, ses images : `docs/itch/page-itch.md`. Dans le Chrome de l'auteur, avec son accord.
Chrome traduit ces pages tout seul : relire le contenu du champ, pas ce qui s'affiche.

## 5. Ses exe

Si Kora ne tourne PAS (vérifier le processus), remplacer partout : `dist/Kora`, `dist/Kora.exe`,
`dist-unfichier/Kora.exe`, `dist/Kora-realiste` (garder ses copies de parties) et `Kora-windows.zip` dans ses
Téléchargements. Vérifier par empreinte de fichier. Si Kora tourne : ne rien remplacer, et le lui dire.
