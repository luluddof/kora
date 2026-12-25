---
name: jouer-kora
description: Jouer à Kora comme l'auteur pour vérifier un changement, AVANT de dire « fait ». À utiliser à la fin de chaque chantier de Kora, avant une publication, quand l'auteur signale un défaut, ou quand on demande d'essayer, tester ou vérifier le jeu, un écran, la carte ou l'exe.
---

# Jouer à Kora

Fini veut dire JOUÉ. Les tests et les rapports d'agents sont des indices, jamais la preuve.
On cherche ce qui cloche, pas la confirmation que ça va.

## 1. Préparer (sans toucher à ses parties)

- Copier sa partie la plus récente (`%APPDATA%\Kora\saves\partie-*.json`) dans un dossier d'essai. Ne jamais
  écrire dans ce dossier. Prendre aussi une partie vieille (an 20, an 48) : c'est là que ça ralentit et que ça déborde.
- L'exe se lance avec un `APPDATA` isolé.
- `python tools/signalements.py liste` : ce qu'il a déjà signalé avec « ça cloche ».

## 2. Un testeur qui ne connaît pas le code

Lancer un agent neuf. Lui donner : le but du jeu en deux phrases, l'outil, les parties copiées. NE PAS lui dire ce qui
a changé, ni ce qu'on espère. Sa question : « de quoi un joueur se plaindrait-il dans ses dix premières minutes ? »

    python tools/partie_pilotee.py lancer DOSSIER PARTIE.json --taille 1536x864     (en arrière-plan)
    python tools/partie_pilotee.py envoyer DOSSIER "clic 700 400" "attendre 2"

Une image sort après chaque ordre : il doit les REGARDER. 1536x864 est la taille de l'écran de l'auteur. Pièges : sans le
mot « gauche », un glisser se fait au bouton droit (il tourne la carte) ; le jeu tourne aussi entre deux ordres.
Il rend : chaque défaut, son image, le geste exact pour le revoir, et s'il gêne beaucoup ou peu.

## 3. Puis moi

Refaire ses gestes, puis le parcours de l'auteur : l'écran titre, Continuer, retrouver sa bande, glisser et zoomer la
carte, ouvrir les écrans touchés, la fonctionnalité elle-même, aux vitesses 1, 3 et 5, en pause aussi.

- Le mouvement : `python tools/essai_joueur.py` (images figées, netteté pendant un geste).
- Une vidéo de l'auteur (OBS) : `ffmpeg -i video.mkv -ss DEBUT -t 5 -vf "fps=10,scale=960:-1" DOSSIER/i%03d.png`, puis
  regarder les images dans l'ordre. C'est la seule façon de voir un mouvement.
- L'exe à la souris (computer-use) : seulement quand l'auteur a dit que son écran est libre. Sinon, dire « pas joué
  à la souris ».

## 4. Un défaut trouvé

1. Pourquoi la méthode ne l'a-t-elle pas vu ?
2. La même famille de défaut existe-t-elle ailleurs ?
3. Corriger la cause. Un test qui échoue sans la correction.
4. Rejouer les gestes qui l'ont montré, et leurs voisins : une correction ne doit rien casser.

## 5. Dire le résultat

Un tableau : chaque point, et COMMENT il a été vérifié (joué, mesuré, pas vérifié). Puis ce qui reste imparfait.
