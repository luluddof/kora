# Kora

Un jeu de grande stratégie en temps réel (avec pause), du tout début de l'humanité jusqu'aux premiers villages.
Vous guidez un peuple de chasseurs-cueilleurs qui vient de maîtriser le feu : lire les saisons, trouver à manger,
passer l'hiver, se diviser en clans, rencontrer les autres peuples, apprendre des savoirs, puis fonder des villages,
cultiver, commercer, lever des troupes… et voir vos clans partir fonder leurs propres pays. Seul, ou **à plusieurs**
(jusqu'à 4 joueurs sur la même planète, choisie parmi cinq).

> Version de test. Merci de jouer, et de dire ce qui cloche : **le Discord du jeu**, https://discord.gg/94E9w2aest
> (bugs, idées, récits de parties). La page du jeu : https://luluddof.itch.io/kora

---

## Installer (Windows 10 ou 11, 64 bits)

**Le plus simple : téléchargez [Kora.exe](https://github.com/luluddof/kora/releases/latest/download/Kora.exe)
et double-cliquez dessus.** Un seul fichier, rien à installer : rangez-le où vous voulez (le Bureau, par exemple).
Le lancement prend quelques secondes (le jeu se décompresse à chaque fois).

Autre possibilité, qui démarre un peu plus vite :
[Kora-windows.zip](https://github.com/luluddof/kora/releases/latest/download/Kora-windows.zip) → clic droit →
**Extraire tout…** → ouvrez le dossier `Kora` et lancez `Kora.exe`. Dans ce cas, gardez tout le dossier :
cet exe-là a besoin du dossier `_internal` posé à côté de lui.

Toutes les versions : **[Releases](https://github.com/luluddof/kora/releases)**.

La planète est dessinée par la **carte graphique** (OpenGL 3.3, ce qu'a presque tout ordinateur depuis 2010) :
60 images par seconde, une image nette pendant les gestes. Sans OpenGL 3.3, le jeu dessine la planète par le
processeur, plus lentement.

### Sans l'alerte « Windows a protégé votre ordinateur »

Windows affiche cette alerte pour tout programme téléchargé avec un navigateur qui n'est pas signé (c'est le cas de
ce petit jeu). Trois façons de faire :

- **Une commande qui télécharge et lance le jeu, sans alerte.** Appuyez sur **Windows + R**, collez cette ligne, puis
  **Entrée** :

  ```
  cmd /c curl -L -o "%USERPROFILE%\Downloads\Kora.exe" https://github.com/luluddof/kora/releases/latest/download/Kora.exe && start "" "%USERPROFILE%\Downloads\Kora.exe"
  ```

  Le jeu est rangé dans votre dossier **Téléchargements** ; les fois suivantes, lancez-le de là (ou refaites la commande
  pour avoir la dernière version).
- **Débloquer le fichier téléchargé.** Clic droit sur `Kora.exe` → **Propriétés** → en bas de l'onglet **Général**,
  cochez **Débloquer** → **OK**. Ensuite, un double-clic suffit.
- **Ou laisser passer l'alerte** : **Informations complémentaires**, puis **Exécuter quand même**.

Si votre antivirus bloque le fichier, autorisez-le : les jeux faits avec Python et PyInstaller sont souvent signalés à
tort.

**Mise à jour :** téléchargez le nouveau `Kora.exe` (ou le nouveau zip) et remplacez l'ancien. Votre partie est
gardée ailleurs (voir plus bas), vous la retrouvez.

---

## Premiers pas

- **Première fois ?** Le menu propose un **Tutoriel** : une partie guidée, en quatorze petites étapes (tourner la
  planète, choisir sa bande, la faire marcher, lancer le temps, manger, passer l'hiver, les savoirs, les clans, les
  autres peuples...). La fiche avance d'elle-même quand vous avez fait le geste demandé. Dans toute partie, le bouton
  **F1** rouvre sa fiche, là où vous l'aviez laissée (le tutoriel se lance de l'écran titre).
- Au lancement, le **menu** : *Continuer* votre partie, *Nouvelle partie*, *Tutoriel*, *Multijoueur*.
- **Ce qui vous attend est à gauche de l'écran**, une ligne chacun : tant que votre peuple n'a pas de village, **le
  chemin du premier village** (l'étape en cours et son rang ; un clic le déplie : ses quatre étapes, savoir camper,
  adopter la sédentarité, un campement sur une terre à cultiver, fonder, et ce qui manque avec vos chiffres ; plié
  ou déplié, il le reste d'une partie à l'autre) ; les **alertes** (une bande ou un village qui a faim, un siège, un
  village qui s'agite, un clan qui veut partir, la solde impayée, une guerre déclarée ; rouge : grave, orange : à
  surveiller), la plus grave d'abord, trois au plus puis « et 2 autres » (la souris dessus les nomme), et un clic
  mène où agir ; dessous, les cartes à décider et les semaines qu'il leur reste : une carte s'allume en arrivant,
  puis rougit quand elle va se décider sans vous (elle vous attend un an, une demi-année si elle presse). Un clic sur une étape qui est un savoir ouvre l'arbre des savoirs dessus. Ouvert autrement (T, son onglet, *Choisir un savoir*, l'arrêt « rien à
  l'étude »), rien n'étant à l'étude, l'arbre s'ouvre sur un savoir que vous pouvez apprendre
  maintenant (celui du chemin s'il est possible, sinon ce qui y mène) ; quand la fiche montre un savoir pas
  encore possible, la carte du haut de l'arbre nomme ceux qui le sont (un clic y mène, un autre à chaque clic) ;
  elle dit si celui du chemin n'est pas encore possible, et quand aucun ne l'est.
  Une alerte de faim tient sur une ligne (« Le clan de Diar : −9 en hiver ») et son survol donne le détail ;
  les morts prévues sont celles de la saison qui vient (l'hiver, ou le printemps maigre en cours), dites avec elle
  (« −3 au printemps »), et celles de l'hiver suivant seulement quand ce manque est passé ; un manque, si petit
  soit-il, se dit par ses morts, partout pareil (la fiche, l'alerte, la barre, le Journal) ; « à la limite », c'est
  une bande qui passe avec moins d'une semaine de vivres d'avance, sans mort prévue ; la ligne « Disette » du
  Journal nomme chaque bande menacée, et revient quand une autre bande l'est à son tour ; à plusieurs, elle les
  compte (« Disette : 2 bandes, −24 en hiver ») et son survol dit chacune ;
  le conseil *Scinder* (touche S) fait ce qu'il montre : la moitié qui part marche à son repère, l'autre reste
  ici, et c'est la moitié qui part qui est choisie ; une bande trop grande pour qu'une moitié trouve une terre se
  voit conseiller *Scinder en trois* (ou en quatre) : la touche S la coupe en deux et choisit la moitié à couper
  encore, dont la fiche dit alors où va chaque part ; une part que le conseil laisse sur place y passe avec de
  la marge, sinon le conseil dit qu'elle sera « à la limite » ; sans geste sûr, la fiche le dit (« aucun geste
  sûr », ou « Scinder dans 3 sem. » juste après une réunion) ; une bande en marche vers la faim qui passerait
  l'hiver là où elle est se voit conseiller *Arrêter ici* (touche Q).
- **La carte d'abord** : la souris arrêtée sur la carte dit l'essentiel en deux ou trois lignes (le sol et sa
  nourriture, qui est là, ce que la bande choisie y vivrait) et se tait dès qu'elle repart ; **Alt** tenu donne tout
  le détail, comme dans toute bulle qui finit par « Alt : la suite ». Les **nouvelles** (en bas à droite) : deux au
  plus, deux lignes au plus, quelques secondes, pour ce que rien d'autre à l'écran ne dit ; le Journal garde tout.
- **La barre du haut** nomme vos comptes (vivres, gens, sicles, prestige) ; une petite pointe dit s'ils montent ou
  baissent depuis un mois (les vivres : d'ici un mois, ce que la prévision en fait ; à côté d'une faim annoncée,
  la pointe prend la couleur du danger, jamais le vert, et la bulle dit pourquoi elle monte et combien de morts
  viennent), ils rougissent quand ça va mal (les vivres : quand une bande a faim ou va manquer), et leur survol
  les explique (pour les vivres : les bandes menacées, leurs morts et leur geste ; Alt : toutes). Les vivres
  de la barre comptent ceux de vos campements et caches : *Déposer* les déplace, il ne les perd pas ; le journal
  dit chaque dépôt et chaque reprise, avec la bande, le lieu et ce que la réserve garde après (et chaque
  campement établi ou abandonné, par qui et où) : deux gestes différents n'y font jamais une seule ligne.
  **Choisir un savoir** y est un bouton.
- **Partout, le même code** : un gain en vert avec une pointe vers le haut, une perte en rouge avec une pointe vers le
  bas (les effets des cartes d'événements, les décisions, la stabilité d'un village) ; quand moins est mieux, les mots
  le disent, sans pointe (une marche promise : « hiver plus court : 10 sem. (ici 12) », « collecte d'hiver
  22/sem. (ici 13) », ou « l'hiver comme ici » quand rien n'y est meilleur). Un effet qui ne donnera pas
  tout ce qu'il promet dit ce qu'il donnera, et pourquoi en deux mots (« Pêche au harpon avance de 21 % (presque
  appris) ») ; la ligne d'une carte décidée dit ce qu'elle a fait, en nombres (« Le feu a tout pris, et des gens
  avec : −90 vivres, 1 mort »). La **fiche d'une bande** est petite : son
  nom, ses gens, des **jauges** (ses vivres ; sa collecte, le trait blanc : ce qu'il lui faut), rouges quand la faim
  menace, et ses ordres en une rangée d'icônes (le survol dit leur nom, leur touche, leur effet) ; une ligne de
  plus seulement quand quelque chose menace ou bloque. La pointe au bout des boutons (ou **O**) la **déplie** : le
  lieu, les gens, le chef, quand les vivres manqueront (« vide en hiver (12 sem.) », le même moment que sa
  pastille). Elle se **déplace** par son titre et reste où vous l'avez mise, d'une bande à l'autre et d'une partie à
  l'autre ; un double clic sur son titre la remet à sa place. Un ordre impossible est éteint, et son survol dit
  pourquoi. Le journal regroupe ce qui se répète à
  l'identique ou s'additionne (« Famine : 12 morts », de telle semaine à telle autre, une ligne par bande même
  quand deux bandes ont faim en même temps ; un même hiver reste une ligne au passage de l'an, la ligne des saisons
  ne le coupe pas) ; deux nouvelles différentes restent deux lignes. Les distances se disent
  en **lieues**.
- Une nouvelle partie commence par **votre peuple** : son nom (ou *Au hasard*), sa couleur, et **2 bonus de départ**
  à choisir parmi 12 (chasseurs d'aurochs, enfants du froid, conteurs, guerriers…). Ils durent **5 ans**, puis
  s'éteignent (le panneau *Tribu* dit combien de temps il leur reste).
- Et **la planète** : cinq planètes sont livrées avec le jeu (*Aurane*, *Velmire*, *Ondésie*, *Caldère*, *Sylvène*),
  chacune avec ses continents, ses climats et ses richesses ; ou *Au hasard*. Votre peuple, comme tous les autres,
  part **au hasard sur un continent**. En multijoueur, c'est l'hôte qui choisit. Les parties d'avant la version 0.20
  gardent leur ancienne carte.
- **Les planètes** sont grandes (1536 × 768 cases, quatre fois l'ancienne carte) : glace aux pôles, toundra, forêts,
  steppes, savanes, jungles, marais, déserts, montagnes, et des **rivières** qui coulent jusqu'à la mer. Le long d'une
  rivière, on marche plus vite **dans le sens du courant** (x0,7) et moins vite à **contre-courant** (x1,3) ; la
  traverser ailleurs, c'est passer un gué. L'**influence** suit l'eau elle aussi : un pays s'allonge le long de son
  cours, et une rivière à traverser (un fleuve surtout) fait **frontière**. Les champs au bord de l'eau donnent plus
  (+25 %, davantage avec les Rigoles d'irrigation). Survolez une case : on voit vers où coule sa rivière.
- **Les ressources** : les êtres vivants (céréales, racines, fruits, miel, bois, aurochs, chevaux, chèvres, rennes,
  poisson) vivent dans des aires ; les matières (silex, argile, sel, ocre, obsidienne, ambre, argent, cuivre, étain)
  sont des **gisements**. Le cuivre ne se reconnaît qu'avec *Le cuivre martelé* ; l'étain attend l'âge du bronze. De
  nouveaux métiers les travaillent au village : bûcherons, teinturiers, tailleurs d'obsidienne, polisseurs d'ambre,
  batteurs de cuivre.
- **Clic gauche** sur une de vos bandes (un rond à votre couleur) pour la choisir, puis **clic gauche sur la carte** pour
  qu'elle y marche. Une de vos bandes choisie, un **clic droit** sur une bande étrangère l'**attaque** (attention, les
  combats sont durs) ; un **clic gauche** sur un autre peuple ouvre sa diplomatie. La **diplomatie** vient avec les
  villages (le savoir **Messagers et serments**) : avant, des bandes qui s'accrochent ; entre deux peuples qui la
  connaissent, on ne s'attaque qu'après avoir **déclaré la guerre** (écran Peuples) : les
  pays (tributaires, confédérés) et les alliés suivent ; une trêve (la paix blanche) y met fin, pour les deux pays entiers (traiter avec un tributaire,
  c'est traiter avec son suzerain) ; tant qu'un tribut, une trêve ou une alliance vous lie à un pays, on ne peut pas
  lui déclarer la guerre, et un simple motif n'est pas une guerre. Plus une guerre
  dure, plus les deux camps sont **las** et prêts à la paix blanche (celui qui mène la guerre résiste davantage). La guerre a un **but** : les
  **soumettre** (prendre leur village, ou **exiger leur soumission** quand vous avez l'avantage). On ne sert qu'un
  suzerain : soumettre un tributaire, c'est le prendre à son suzerain, et la guerre est contre tout son pays (ou
  visez son suzerain : **Guerre à tout leur pays**). Un **motif** (terres disputées, silex ou sel de leurs terres,
  succession disputée, tribut refusé) permet de déclarer la guerre sans honte. Les alliances sans ennemi commun
  s'usent ; un accord commercial n'empêche pas la guerre. Un **tributaire** ne rompt pas son serment d'un clic : il
  doit **se révolter** (écran *Peuples*, chez son suzerain), pas avant deux ans (quatre si le suzerain garde des
  otages), au prix de son honneur ; et le pays du suzerain lui fait aussitôt la guerre pour le soumettre à nouveau.
  Il n'est libre pour de bon que s'il tient jusqu'à la paix. Le suzerain, lui, peut l'**affranchir** (écran
  *Peuples*, chez son tributaire) : il part libre, sans guerre, et vous en sait gré.
- Une unité qui **marche** porte une petite pointe au bord de son jeton, tournée vers où elle va (rouge : un repli ;
  pâle : une troupe dissoute qui rentre au village) ; dès que l'ordre est donné, même en pause, et aussi sur les
  unités étrangères que vous voyez.
- Les **jetons parlent** : une pastille (un bol vide) en bas à gauche de vos unités qui ont faim, rouge quand la
  faim tue, ocre en disette (la collecte ne suffit plus et la réserve baisse d'ici un mois, comme le dit sa fiche,
  ou le grenier d'un village ne tiendra pas jusqu'à la récolte) et dès que des morts de faim sont prévues
  bientôt : la même semaine que la pastille rouge de sa fiche, l'alerte de gauche, la barre des vivres en haut et
  l'arrêt du temps ; des morts prévues pour un hiver qui commence dans plus de six mois ne font rien de rouge
  (celles d'un hiver qui commence avant, oui, même s'il les amène plus tard), ni une bande qui passera si
  les autres suivent leur conseil ;
  un **liseré rouge** autour des unités des peuples en guerre avec vous (guerre déclarée, ou un raid depuis moins
  d'un an), rien autour des neutres. Le survol de la case le dit en mots. La bulle d'un lieu décrit celui où mène
  un clic, nommé par le sol dessiné sous la souris : la bande envoyée y arrive, et sa fiche dit le même lieu.
- **Glisser la planète** avec un bouton de la souris maintenu (le clic gauche aussi : un clic sans glisser reste un
  ordre, donné au relâchement) : le sol reste sous la souris ; lâchée en mouvement, elle file un peu (un clic
  l'arrête). **Molette** : zoomer vers la souris (**+** / **−** : vers le centre). **Flèches** : déplacer la vue. La
  caméra ne bouge jamais seule : un lieu demandé (Tab, une nouvelle, un bouton *Voir*), elle y glisse.
  Partout, pôles compris, le point visé reste sous la souris : on peut regarder un pôle et passer par-dessus ; de
  l'autre côté, la planète peut se retrouver le nord en bas. **Tab** (ou *Voir*) remet le nord en haut.
- Le petit bouton en bas à gauche (il porte le nom de la carte montrée) déroule les modes de carte : relief,
  influence, suzerains, tournants, ressources, commerce.
- Une de vos bandes choisie, **survolez une bande étrangère** : le **rapport de force** de l'attaque, et ce qui
  l'empêche ; Alt tenu : vos combattants et les leurs, renforts, abri, moral, trajet, vivres d'une troupe.
- L'écran de **l'armée et des guerres** (onglet *Guerre* ; touche **A** : l'armée, **W** : les guerres) : lever des
  troupes dans chaque village, voir et dissoudre vos troupes ; vos guerres pays par pays, l'avantage, les buts, les
  deux camps, les troupes en campagne, les sièges, les champs ravagés, les derniers combats ; exiger la soumission
  ou un tribut, proposer une trêve.
- L'onglet **Décisions** (touche **D**, dès le premier village) : ce que votre peuple peut décider quand il le
  veut, par familles (les vivres, le peuple et ses chefs, le sacré, les voisins, les grands desseins). Chaque
  décision dit ce qu'il faut (coché ou non : le seuil et ce que vous avez, et ce qu'elle coûte en fait partie : pas
  de conseil des clans sans les vivres à leur donner ; une grande chasse sans gibier dit où est le plus proche), ce
  qu'elle coûte, ce qu'elle fait (un risque est marqué d'une pointe rouge), et attend
  quelques années avant de pouvoir être reprise. **La soudure** (les semaines avant la moisson, quand le grenier
  ne tiendra pas) : rationner jusqu'à la récolte, acheter du grain, manger les semences, lancer une **razzia** sur
  un village voisin, **piller les routes de commerce** des autres (une troupe postée sur leur chemin prend la
  moitié de ce qui passe, et ils s'en souviennent), organiser une grande chasse. Et aussi : la grande fête, le
  conseil des clans, les éclaireurs, la fête des morts, les récits des anciens, un mariage, devenir le chef des
  chefs. Les autres peuples prennent aussi leurs décisions. L'onglet s'allume quand la soudure arrive.
- **Une carte réaliste** (0.39) : le vrai relief de chaque planète (montagnes, vallées creusées par l'eau, plages, fonds
  marins), des saisons qu'on voit (l'herbe jaunit, la neige tombe et fond), l'inconnu sous les nuages ; vos gens sont de
  petites scènes (une bande, un camp, un village qui grandit, une troupe), et un clic sur leur nom les choisit. Un
  ordinateur trop lent garde l'ancienne carte (le jeu le mesure à l'ouverture d'une partie). *Réglages* : l'eau et les
  nuages bougent, ou non.
- **Votre pays** (0.39) : la ligne du bas dit sa surface, sa tendance sur trois mois et sa cause (un clan qui
  s'installe, un clan qui part…) ; sa bulle dit comment l'agrandir et montre le lieu sur la carte.
- **Le monde sans cases** (0.27) : la carte est dessinée en formes à tous les zooms (côtes, sols, plages, zones
  d'influence et frontières en courbes) ; les distances sont les vraies (une portée, une vue, une zone sont des
  cercles) ; l'influence coule depuis vos gens, le long de l'eau et des chemins, et change un peu chaque mois ; les
  unités sont à un point (pas au centre d'une case), marchent en continu (elles s'arrêtent où leur élan s'arrête) et
  vont au point cliqué ; les champs des villages sont des surfaces dorées, les rivières des courbes. Depuis la 0.31,
  toute proximité se mesure de point à point (une unité au bord de son lieu n'est plus comptée à son centre) et les
  chemins cherchés vont aussi en biais. Depuis la 0.30 : une unité marche **tout droit** quand ça ne coûte pas plus
  (elle contourne sinon), et le chemin tracé est celui qu'elle fera ; deux bandes se **rencontrent à la distance** (à
  trois quarts de lieu), et deux troupes qui se croisent en chemin se battent ; un camp, une cache, un village sont
  **là où la bande était**, plus au centre d'un lieu.
- Chaque partie a **sa sauvegarde** : *Continuer* reprend la plus récente, *Charger une partie* les montre toutes
  (jouer, supprimer) ; dans la partie, *Échap* puis *Sauvegarder une copie*.
- La **musique de guerre** (*Casus bellis*) part de son début quand vous entrez dans une **guerre déclarée** (pas
  pour un accrochage entre bandes), boucle sans couture et s'éteint à la paix ; son volume se
  règle dans *Réglages* (menu de démarrage et *Échap*).
- **Espace** : pause. **1 à 5** : vitesse du temps (seule la vitesse qui tourne s'allume ; arrêté, la barre du haut dit
  « En pause »). En pause, choisir une vitesse (au clic ou au clavier) relance le temps à cette vitesse. Rien ne passe en
  pause : une semaine commencée au moment où vous arrêtez le temps se défait, et se refait la même à la reprise.
  Une vitesse que votre machine ne tient pas a une jauge sous son bouton (pleine : elle tient ; au tiers : elle en
  tient le tiers) et sa bulle dit le pas vraiment tenu, le même nombre que F3, en pause aussi (« Ici, environ 3,8
  semaines par seconde (10 voulues) ») ; à 90 % au moins, les deux disent le pas voulu.
- **Vous tenez le temps** : rien ne l'arrête à votre place, ni une carte à décider, ni la faim, ni un grand écran. Quand
  tout va vite, faites une pause : **Espace** (ou les boutons de la barre) arrête et relance le temps du premier coup.
  Une carte d'événement ne s'ouvre jamais seule ; passé son délai, son choix d'office se fait, et une nouvelle et le
  journal le disent. Une fenêtre que vous ouvrez (une carte, une crise, la fondation d'un village) tient le temps tant
  qu'elle est ouverte : fermez-la ou répondez, il repart à la même vitesse (si vous étiez en pause, vous y restez ;
  **Espace** ou **1 à 5** le relancent par-dessus). Le tutoriel arrête le temps une fois, pour vous laisser lire.
  Vous préférez des arrêts automatiques ? Les *Réglages* en proposent quatre, tous à **non** au départ (en solo) :
  une carte attend votre choix (à son arrivée, puis à sa dernière semaine, où elle s'ouvre), la faim menace une bande
  (à son annonce, si elle s'aggrave, et aux premiers morts de chaque bande), vous ouvrez un grand écran (le fermer
  relance le temps), rien n'est à l'étude. Un arrêt que vous avez demandé se voit : un cadre
  orange borde la carte et la barre dit pourquoi en un mot (« Pause : faim ») ; un clic sur cette étiquette mène à la
  cause, un clic droit ouvre les Réglages ; dans les cinq secondes, un premier **Espace** le redit (« Espace encore :
  reprendre »), le suivant relance.
- La saison de la barre du haut est celle de votre bande. Dans le menu (**Échap**), *Retour à la partie* ferme le menu
  sans toucher au temps.
  Les alertes de gauche et les nouvelles ne bougent pas sous la souris : ce qui part laisse sa place un instant,
  et un clic là où une chose vient de partir ne donne pas d'ordre.
  Les fenêtres (Savoirs, Tribu, Peuples, Journal, les grands écrans, les cartes d'événement, la fiche du tutoriel)
  s'attrapent par leur barre de titre et se déplacent ; elles s'ouvrent toujours à leur place, et y reviennent
  quand on les rouvre (la fiche de la bande, elle, garde la place que vous lui donnez) ; une fenêtre déplacée reste entière à l'écran, sa barre toujours à portée. Ouvrir ou fermer
  une fenêtre ne déplace pas la carte. Ce qui est sous une fenêtre ne s'allume pas à travers elle.
  Une partie qu'on ouvre attend en pause : le temps ne part qu'avec **Espace** ou un clic. L'écran ne se fige plus pendant les semaines lourdes d'une partie
  avancée : la semaine se calcule par petits morceaux, entre deux images (F3 montre la vitesse vraiment tenue).
- Survolez une case pour voir ce qu'elle produit et ce qu'y coûte la marche (chaque case varie un peu, doucement
  d'une case à sa voisine : les chemins suivent le pays). La fiche se pose à côté de la souris, jamais sur vos
  bandes, le but de leur marche ou les panneaux ouverts. Sans bande choisie, un clic l'épingle en bas à gauche ; un
  clic sur elle, ou Échap, l'ôte (avec une bande choisie, le clic l'envoie là, et rien ne s'épingle). Une valeur
  estimée s'écrit « environ 3 » (hors de vue, on ne sait pas qui y a cueilli depuis). Survoler le jeton d'une bande
  décrit le lieu où elle est.
- Le **journal** (à droite) raconte ce qui arrive ; il défile à la molette ; un clic sur une ligne y emmène la caméra.
- Les **cartes d'événements** apparaissent à gauche de l'écran : cliquez pour lire et choisir (ou **E**). Le
  temps attend pendant que vous lisez, et repart quand vous fermez la carte ou choisissez (un clic, ou le chiffre
  du choix au clavier) ; sans réponse avant
  l'échéance, la carte dit quel choix sera fait d'office.
- Les **situations** s'affichent sous la barre du haut : des **crises** (disette, épidémie, gibier épuisé, grand hiver,
  rouille des blés, mal des bêtes, crue) et des **conjonctures** où plusieurs peuples se disputent la première place
  (grand passage des troupeaux, rassemblement des clans, grands travaux, route du sel, essor des chefferies). Elles
  naissent de ce qui se passe dans votre partie, et certaines sont rares. Un clic ouvre leur fenêtre : comment s'en
  sortir, ce que coûte chaque action, le temps qui reste. Une crise surmontée : tout redevient comme avant. Une
  conjoncture gagnée face à d'autres peuples : un bonus de quelques années. Une crise que l'on peut voir venir est
  annoncée (« Risque : … ») avec le moyen de l'éviter.
- Une **bataille** dure des jours : chaque jour on tue, on blesse, on démoralise. Le général, le terrain, les armes et
  la fortune du jour comptent ; quand une bataille vous touche, le temps passe en jours. Vous pouvez vous replier.
- **Vos gens ont un âge**, et une année les fait vieillir d'un an : des enfants naissent, grandissent, et l'on meurt
  petit, malade ou vieux. Un peuple grandit surtout par les **familles du pays** : des gens qui vivent autour de vous et
  rejoignent une bande ou un village nourri et en paix. La bulle du nombre de gens, en haut, dit combien sont nés,
  morts (et de quoi), arrivés et partis depuis un an.
- **Les années ne se valent pas** : le nom de la saison dit une année maigre ou généreuse (« Printemps sec »), région
  par région. Quand les vivres manquent, la moitié de ceux que la faim prendrait s'en va chercher à manger ailleurs.
- **Nourrir le village** : l'alerte « Disette en vue » dit quand la faim viendra et combien de gens elle prendrait, avec
  et sans le geste qui sauve. À six lieues au plus, **le village et ses clans partagent** : un clan qui a faim mange au
  grenier, et un grenier vide est nourri par les clans. *Déposer* y verse des vivres d'avance. Un clan ne donne que ce
  qu'il a de trop pour passer son hiver.
- Il y a des **enfants, des hommes, des femmes, des anciens, des blessés** : seule une part des hommes valides
  part en guerre. Un village pris n'est pas massacré : vous le **soumettez** (il devient tributaire) ou le pillez.
- La **milice** : chaque homme du village se bat comme il vit. Les chasseurs tirent (l'arc, sinon la fronde) ou
  pistent, les gens des champs et des métiers vont à la mêlée, tirent un peu, tiennent les boucliers. On ne choisit
  pas : une levée (poignée, troupe, en masse) prend la même part de chacun, et ceux qui sont partis restent dans
  leur catégorie.
- L'**ost** : un suzerain appelle les troupes de ses tributaires (fiche de sa troupe, **Ost [H]**) ; elles le
  rejoignent et ne font plus qu'une grande troupe, qu'il mène. Dissoute, chacun rentre chez soi.
- Le **ravage** : une levée ne prend pas un village derrière ses murs. Postez votre troupe **dans ses champs** (à
  3 cases) et ordonnez **Ravager [C]** : chaque semaine, une part de sa récolte sur pied brûle (jusqu'aux trois
  quarts), ses gens ne s'éloignent plus des murs, son troupeau peut être emmené (un enclos vide un an), votre
  troupe vit sur le pays et **votre avantage dans la guerre monte**. À la fin : il **se soumet**, ou il **paie un
  tribut** qui finit la guerre (écran des guerres, ou Peuples). Lui peut **sortir** : tous ses hommes vous
  attaquent en terrain ouvert, sans leurs murs. Si c'est vous qu'on ravage, une carte vous le demande : sortir
  les chasser, tenir derrière les murs, ou payer pour qu'ils partent. Un **feu** sur un village de la carte : on
  ravage ses champs, ou on l'assiège. La **razzia** (Décisions) ravage d'elle-même quand les murs sont trop forts.
- Le **siège** : avec *Torches et brandons*, les palissades de l'ennemi ne comptent plus qu'à moitié (et ses blés
  brûlent plus vite) ; avec *L'art du siège*, une troupe en guerre qui se tient à côté d'un village ennemi
  l'investit : il ne trouve plus que 35 % de ses vivres et sa défense s'use chaque semaine. Affamé trois semaines
  de suite, il **ouvre ses portes** : pris sans assaut.
- En cet âge, **un peuple n'a qu'un village** : les autres villages de votre civilisation sont des frères
  indépendants, ou vos tributaires. Chacun travaille selon son sexe et son métier (chasse, cueillette, champs,
  poterie, silex…) ; un soldat retourne à son travail quand la troupe est dissoute.
- Les **bâtiments** (écran du village, *Les bâtiments*) se bâtissent **plusieurs fois** : chaque niveau fait plus
  (un grenier de plus, une palissade doublée puis un fossé, une tour qui voit plus loin…). Des bâtiments **peu
  coûteux** (huttes de branchages, fosses à grain, claies de séchage, foyer commun), d'autres **coûteux** (maison
  longue, maison du conseil, pierres levées). Le village a un **terrain** (il grandit avec ses habitants) et des
  **logements** : au-delà, il s'entasse (il grandit moins, il gronde, les fièvres montent) ; bâtir des huttes, c'est
  grandir. Un chantier à la fois, les suivants attendent dans la **file** (payés quand vient leur tour) ; on peut
  aussi abattre un niveau pour reprendre son terrain.
- Avec les villages vient la **chefferie** (écran du village, *Le chef et les familles*) : le grenier du chef (sa part
  des récoltes), les fêtes, les familles qui comptent et leurs charges ; trop prendre mène à la révolte.
- L'**influence** d'un peuple coule comme de l'eau : elle part de ses gens (les villages, les clans, les champs, les
  ateliers), va vite dans une vallée, le long d'une rivière et des **chemins** où l'on passe souvent (un clan et son
  village, une route de commerce), mal à travers une forêt ou un fleuve, et s'arrête aux montagnes. Chaque terre tenue
  coûte un peu : le pays grandit avec les gens, et recule par le bord quand ils partent ou ont faim. Là où deux
  peuples se rencontrent, ils se partagent les gens, et y tenir coûte plus aux deux. Avec les villages, le
  **savoir-faire** (chasse, agriculture, pêche, chaque métier) grandit doucement quand il faut produire plus ; trop
  produire sans acheteurs mène à la **surproduction**, puis à l'effondrement du commerce chez vos partenaires.
- Les **chefs des autres peuples** ont chacun leur **approche** : conquérant, protecteur, marchand, paisible,
  méfiant, aux abois (ou, s'ils sont tributaires, soumis ou rétifs). Elle vient de leur caractère et de la situation
  de leur pays, change avec elle, et décide de leurs raids, de leurs tributs, de leurs dons, et de ce qu'ils
  répondent à vos propositions (écran *Peuples*, au survol de leur approche). L'écran *Peuples* est un **conseil** :
  la liste de tous les peuples connus (des filtres, elle défile à la molette ou par sa barre), leur force face à la
  vôtre, leurs guerres et leurs accords, et vos actions rangées en quatre familles (donner, proposer, les soumettre,
  la guerre) avec la réponse attendue.
- À la fin du néolithique, les **grandes chefferies** : enceintes, festins de prestige, biens de prestige, chef des
  chefs, otages et serments pour gagner ou tenir des tributaires ; ou l'araire, le lait et la laine pour prospérer
  sans eux.
- Les **savoirs** : un arbre qu'on parcourt à la souris (**T**). Certains sont de **grands tournants** (le clan, la
  sédentarité, la domestication, la terre des ancêtres, le don et l'échange) : ils **naissent** chez le premier peuple
  qui en remplit les conditions, se **répandent** chez ses voisins (plus vite entre alliés, partenaires, pays), et
  ne s'**adoptent** que quand ils sont arrivés chez vous ; adoptés (la recherche terminée), ils ouvrent tout un pan de
  l'arbre. Le **premier peuple** du monde à en terminer la recherche en est le **berceau** : du prestige et un bonus
  pour toujours. La sédentarité
  permet de fonder un village. La **carte des tournants** (**I**) montre où ils sont nés et où ils arrivent.
  Un savoir ne s'étudie **jamais sans tous ses prérequis**, même si des points y sont déjà acquis (un peuple absorbé,
  un événement) : ces points sont gardés pour plus tard.
- **L'âge du bronze** : après le néolithique, l'arbre se **sépare**. Deux grands tournants s'excluent : **la cité**
  (un village de 400 habitants, l'araire : canaux, briques, temple, grenier du temple, sceaux, palais) ou **la
  steppe** (le lait, les bœufs, les chevaux sauvages : chariots, transhumance, feutre, char léger, arc composite,
  horde). Adopter l'un **ferme l'autre** et ses savoirs pour tout l'âge ; l'arbre montre les deux, l'autre éteinte.
  La fonte du cuivre, la roue, le bronze et les routes de l'étain restent communs à tous. Votre **âge** s'affiche à
  côté de la saison : au survol, où en est le monde (combien de peuples dans chaque âge, dans chaque voie).
- D'autres savoirs sont **tirés au sort**, une fois par partie : certains ne viennent pas à tous les peuples (le
  vôtre compris), d'autres ne naissent pas dans tous les mondes, et dans certains groupes un seul naît (les croyances,
  les tombes des morts, le calendrier) : les autres disparaissent alors de l'arbre. L'arbre dit leur chance et ce
  que le sort a décidé. Une condition « près du silex » (ou du sel, de l'argile, des bêtes) se remplit aussi en
  recevant ce bien par l'échange.
- Les **nombres** : le comptage par bâtons (l'addition), puis les nombres additifs, où vous **choisissez la base**
  de vos nombres (10 : on apprend mieux ; 12 : on vend mieux ; 20 : on compte les gens ; 60 : on mesure le grain),
  presque pour toujours (c'est une **loi** du pays : écran *Pays*, onglet *Lois*, touche **N**). Des
  **calculateurs**, un métier du village, trouvent les opérations suivantes (−, ×, ÷, fractions), chacune avec son
  effet : *Savoirs*, onglet **Les nombres**.
- L'**argent** : avec les valeurs d'échange, un **trésor** et son **budget** (écran du *Trésor*, touche **G**), réglé
  par des **curseurs** : l'impôt (et ce qu'il coûte en stabilité), la solde des troupes, les gages des gens de métier,
  les présents aux familles, la paie des bâtisseurs (les chantiers avancent plus vite), de 0 à 200 % du tarif. Le
  commerce payé en argent est une **loi** (*Pays*, *Lois*). On peut aussi offrir des **sicles** aux autres peuples
  (écran *Peuples*). Avec l'argent pesé, les **mineurs** creusent les filons des collines ; avec les droits de
  passage, les convois étrangers paient pour traverser votre pays. En **disette**, un clic sur le grenier (écran
  du village) **achète du grain** à un partenaire, un allié ou un peuple de votre pays, plus cher que le marché ;
  quand la disette est **en vue** (le grenier ne tiendra pas jusqu'à la récolte), on l'achète d'avance, moins cher.
- Les **pays** : un tributaire prend une nuance claire de la couleur de son suzerain (et reprend la sienne s'il se
  libère) ; la carte des **Suzerains** (touche **U**) ne montre que les grands pays et leurs villages. Avec la
  *Confédération*, deux peuples (ou jusqu'à quatre) ne font plus qu'un pays au dehors : chacun reste maître chez
  lui, mais ils se soutiennent à la guerre et font la paix ou la guerre ensemble ; si l'un devient tributaire de
  quelqu'un, la confédération est rompue pour lui.
- Un clic sur un pays ou sur un de ses villages que vous connaissez, même dans le brouillard (sans troupe choisie),
  ouvre sa **diplomatie** ; celle de son suzerain s'il est tributaire.
- Un **pays**, c'est un suzerain, ses tributaires et ses confédérés : ils **voient** ce que chacun voit, et une guerre
  contre l'un est une guerre contre tous. Les tributaires suivent leur suzerain à la guerre, mais **n'en déclarent
  pas** eux-mêmes ; un confédéré, lui, peut entraîner tout son pays.
- **Ce qu'on voit est ce qu'on clique** : la fiche de la bande ne s'efface jamais, elle se lit en entier et ses
  boutons restent des boutons, toujours à la même place (une ligne qui vient la fait grandir vers le haut).
  Vos bandes, le bout d'une marche et le repère du conseil passés dessous (ou sous une nouvelle, la colonne de
  gauche, une fenêtre comme Tribu) ont un **onglet** à son bord, pointé vers eux (le jeton et son nombre ; « Voir
  l'arrivée · 2 semaines » ; « Voir le repère · ½ · 3 sem. ») : un clic y mène la caméra (et choisit la bande),
  jamais un ordre. La **bande que vous choisissez ne reste jamais sous sa fiche** : la caméra la pose dans la
  place libre, comme **Tab** ; si elle y marche ensuite, son repère (Tab) le dit. Un **simple clic sur une de vos bandes ne
  défait jamais un ordre** : sur la bande choisie, en marche ou non, il la garde choisie (**Échap** la
  désélectionne) ; arrêter une marche, c'est **Q** ou le bouton *Arrêter*. Un double clic ne fait jamais deux fois
  un ordre de la fiche ; **lever le camp** demande un second appui (le campement et sa réserve disparaissent).
  **Tout ce qui s'ouvre sous la souris immobile** (une carte, seule ou par **E**, une fenêtre, la fiche de la
  bande, le menu, les Réglages, la partie elle-même quand on clique *Continuer*) n'allume rien et ne prend aucun
  clic tant que la souris n'a pas bougé de quelques pixels, aussi longtemps qu'il faut ; une petite note, **à la
  souris**, le dit au premier clic. Un clic fait, la bulle de ce qu'on vient de cliquer ne se redit pas tant
  que la souris ne bouge pas.
  Le **repère du conseil hors de l'écran** se signale par un onglet au bord de l'écran, de son côté (« Voir le
  repère · ½ · 2 sem. ») : un clic y mène la caméra, jamais la bande. Une bulle se pose à côté de ce qu'elle
  explique, pas sur la fiche, la colonne de gauche, les nouvelles ou vos bandes s'il y a une place ; la bulle d'une
  jauge ou d'une alerte ne couvre rien d'autre de sa fiche ou de la colonne. La fiche du moteur (**F3**) s'ouvre en
  bas, à côté de la fiche de la bande, jamais sur une fenêtre ouverte (l'arbre). « Voir » d'une ligne du Journal
  épingle le lieu à côté de vos bandes ; le premier **Échap** l'ôte, le second ferme le Journal. Le chemin
  pointillé d'une bande part de son jeton et contourne les autres, de loin. Les conditions d'un savoir, dans
  l'arbre, passent à la ligne plutôt que d'être coupées. Une nouvelle s'éclaire à sa place, sans glisser. Quand le conseil dit de
  **déposer** et que la réserve est pleine, le bouton **Déposer** s'allume.
- Le **brouillard de guerre** garde ce que vous avez vu : les villages que vous connaissez y restent, tels que vous
  les avez laissés, et la carte ne se met à jour que quand vous y revenez.

Conseils : l'hiver tue. Faites des réserves à l'automne, cherchez les vallées, et ne laissez pas vos clans s'éloigner
trop du chef. La réserve d'une bande tient au plus 10 semaines par personne (14 avec *Fumage et séchage*), et
l'hiver peut en durer 12 : déposez au campement, scindez une bande trop nombreuse pour ses lieux ; la fiche et
l'alerte disent la cause avec le compte qui fait le manque (« réserve 127 », « la collecte manque de 404 jusqu'au
printemps » : 127 − 404 = −277 vivres ; « 22 perdus faute de place » : la réserve était pleine ; « +129 du campement
(sa part sur 178) » : d'autres bandes y mangent aussi, et la fiche les nomme (« Le clan de Raar y mange aussi »,
comme le survol de *Déposer*) ; « dont 7 se gâtent » : un campement perd un peu chaque semaine) et ne proposent
que ce qui sauve vraiment cette bande-là.
Scinder sur place ne sauve pas : les deux moitiés cueillent les mêmes lieux et se partagent le même campement. Au bout de quelques années, les savoirs du néolithique permettent de **fonder un village** : c'est un
tournant : le chef vit au village, et les clans restés nomades s'éloignent d'année en année. Leur **attachement** le dit
(à 60 et plus, fidèle : il ne part pas ; dessous, il prépare son départ, et sa fiche dit dans combien de temps). Près du
village et honoré, un clan peut rester une génération ; loin et oublié, il part en quelques années. Le jour venu, il pose
la question : partir en frères (un peuple allié), venir vivre au village, ou rester contre du prestige. Un clan près du
village peut aussi y entrer quand vous le voulez (**F**, Réunir).

## Les touches

| Touche | Action |
|---|---|
| **Espace** / **Pause** | Pause / reprendre (une partie chargée démarre en pause) |
| **1** à **5** | Vitesse du temps (en pause : relance le temps à cette vitesse) |
| **T** | Savoirs (l'arbre : glisser pour se déplacer, molette pour zoomer) |
| **B** | Votre tribu (ou vos villages) |
| **P** | Les autres peuples, la diplomatie |
| **J** | Le journal |
| **A** | L'armée : lever, voir, dissoudre vos troupes (dès le premier village ; l'écran de l'armée et des guerres) |
| **M** | L'écran du commerce (dès le premier village) |
| **G** | Le trésor et le budget (avec Valeurs d'échange) |
| **N** | Le pays et ses lois (avec Valeurs d'échange ou Nombres additifs) |
| **E** | Ouvrir l'événement en attente |
| **S** | Scinder la bande choisie (former un clan) |
| **F** | Réunir les bandes proches (une bande en marche sur votre ordre reste à part) |
| **Q** | Arrêter la marche de la bande choisie (le bouton *Arrêter* fait pareil ; un clic sur la bande, jamais) |
| **O** | Déplier ou replier la fiche de la bande choisie (elle se déplace par son titre ; un double clic dessus la remet à sa place) |
| **Tab** | Bande suivante (la caméra y glisse ; de très loin, elle se rapproche). Une bande hors de vue a son repère au bord de la planète |
| **Alt** (tenu) | Tout le détail de ce qui est sous la souris : la carte, une bulle |
| **Flèches** | Déplacer la vue |
| **+** / **−** | Zoomer, dézoomer |
| **C** | Poser un campement · **K** : y déposer des vivres ; à six lieues d'un de vos villages, à son grenier (ses vivres finis, une bande mange ceux du campement où elle se tient) ; une troupe : **ravager** les champs d'un village ennemi |
| **H** | Honorer un clan (il reste fidèle) · une troupe de suzerain : appeler l'ost |
| **W** | Vos guerres (le même écran, onglet *Guerre*) |
| **D** | Les décisions (rationner, acheter du grain, une razzia, piller une route, une fête...) |
| **V** | Fonder un village (sur un de vos campements) |
| **L** | Lever une troupe (depuis un village) |
| **Z** / **U** / **I** / **R** / **X** | Modes de carte : influence / suzerains / tournants / ressources / commerce |
| **F1** | La fiche du tutoriel (l'ouvrir, la fermer ; le tutoriel se lance de l'écran titre) |
| **F3** | La fiche du moteur : ce que coûtent l'image et la semaine, la vitesse vraiment tenue |
| **F5** | Sauvegarder (le jeu sauvegarde aussi tout seul) |
| **F8** | « Ça cloche », en mode debug seulement : garder l'image, la partie et votre phrase (voir plus bas) |
| **Entrée** | À plusieurs : écrire aux autres joueurs |
| **Échap** | Fermer ce qui est ouvert · désélectionner la bande · menu (Reprendre, Sauvegarder, Menu principal, Quitter) |

---

## Jouer à plusieurs

Jusqu'à 4 joueurs, chacun son peuple, sur la même planète (les places libres restent aux peuples de l'IA).
**Tout le monde doit avoir la même version** de Kora.

1. **L'hôte** : *Multijoueur* → *Héberger une partie* → il crée son peuple → *Ouvrir le salon*. Le salon affiche
   **l'adresse à donner aux amis**. Si Windows demande d'autoriser Kora sur le réseau, acceptez (réseaux privés).
2. **Les amis** : *Multijoueur* → *Rejoindre une partie* → l'adresse de l'hôte, leur peuple → *Rejoindre*. Dans le
   salon, un clic sur une place libre choisit son pays de départ : la **steppe** (on y connaît le troupeau), la
   **forêt**, la **côte** (on y connaît le cabotage) ; l'hôte a la vallée. Puis *Je suis prêt*.
3. L'hôte clique *Lancer la partie*.

En partie : l'hôte tient le temps ; chacun peut mettre en pause (**Espace**) ou changer la vitesse (**1** à **5**),
pour tout le monde. Ouvrir une carte d'événement ne met pas en pause. **Entrée** pour écrire aux autres. Les
propositions entre joueurs (trêve, alliance, commerce, tribut) arrivent chez l'autre comme une carte à décider.

**Par Internet** (pas dans la même maison), au choix :
- un **réseau privé commun**, gratuit : [Radmin VPN](https://www.radmin-vpn.com/fr/),
  [ZeroTier](https://www.zerotier.com/) ou [Tailscale](https://tailscale.com/). Tous l'installent et rejoignent le
  même réseau ; les amis écrivent l'adresse de l'hôte **dans ce réseau** (Radmin l'affiche à côté de son nom) ;
- ou l'hôte **ouvre le port 45170 (TCP)** de sa box vers son PC ; les amis écrivent alors son adresse publique.

Un joueur qui part laisse son peuple en attente (ses bandes ne bougent plus) ; il revient avec **le même nom** et le
retrouve. Seul l'hôte sauvegarde la partie à plusieurs : *Multijoueur* → *Reprendre la partie à plusieurs* la rouvre
(les amis rejoignent le salon avec leur nom). Si une machine s'écarte de la partie de l'hôte, elle est recopiée
toute seule.

---

## Où est ma partie ? Un problème ?

- Vos parties sont dans le dossier **`%APPDATA%\Kora\saves`** (collez `%APPDATA%\Kora` dans la barre d'adresse de
  l'explorateur de fichiers) : **une sauvegarde par partie** (`partie-<date>.json` ; la toute première s'appelle
  `kora.json`), la partie à plusieurs de l'hôte dans `kora-multi.json`, vos réglages dans `reglages.json`. Une partie
  supprimée depuis le menu va dans le sous-dossier `corbeille` (on peut l'y reprendre) ; une sauvegarde que le jeu ne
  sait plus lire est mise de côté (`kora-ancienne-…json`), jamais effacée.
- Si le jeu se ferme tout seul, il écrit ce qui s'est passé dans **`%APPDATA%\Kora\kora_erreur.txt`** :
  envoyez-moi ce fichier (et la sauvegarde de la partie si possible). La version du jeu est écrite en bas du menu (**Échap**).

---

### Signaler un défaut
Lancez `Kora.exe --debug` et donnez le code que l'auteur vous a confié. Quand quelque chose cloche, appuyez sur
**F8** (ou cliquez sur la marque en bas à droite), écrivez une phrase, puis **Entrée**. Le jeu garde un fichier zip dans
`%APPDATA%\Kora\signalements` : l'image de l'écran, les cinq secondes d'avant, la partie et ce que vous veniez de faire.
Rien n'est envoyé tout seul : c'est vous qui l'envoyez.

## Pour les développeurs

```
python -m pip install -r requirements.txt
python main.py                      # lancer le jeu
python tools/essais.py              # les tests que touche un changement (tout : toute la suite)
python -m PyInstaller Kora.spec     # l'exe en dossier, dans dist/Kora
python -m PyInstaller Kora-unfichier.spec --distpath dist-unfichier   # l'exe en un seul fichier
```

Publier une version : mettre à jour `__version__` dans `src/kora/__init__.py`, puis
`git tag -a v0.3.0 -m "..." && git push origin v0.3.0` : GitHub construit l'exe et le met dans les Releases
(`.github/workflows/release.yml`).

La vision du jeu et les règles de travail : `docs/VISION-KORA.txt`, `CLAUDE.md`. L'identité visuelle (la charte
« Feu et ocre ») : `docs/charte-graphique.txt` ; elle est codée dans `src/kora/theme.py`.

## Crédits

- Icônes : [game-icons.net](https://game-icons.net) (Lorc, Delapouite, Caro Asercion, Guard13007, Skoll), licence
  [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) ; la liste est dans `data/icons/CREDITS.txt`.
- Polices : Alegreya SC et Alegreya Sans (The Alegreya Project Authors, Huerta Tipográfica), licence
  [SIL Open Font License](https://openfontlicense.org) ; `data/fonts/OFL.txt`.
- Musique : *Casus bellis*, fournie par l'auteur du jeu ; le fichier du jeu (`data/music/casus_bellis.ogg` : le
  morceau, un fondu enchaîné et ses points de boucle) est fait par `tools/boucle_musique.py`.
