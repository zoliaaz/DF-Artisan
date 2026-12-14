# DF artisan (v0.7)

*« Devis Facture artisan », anciennement BatiDevis. Inspiré du logiciel Batifree, réalisé quand Batifree a arrêté les
mises à jour de son logiciel, au moment du passage à la facturation électronique.*

Votre logiciel de devis, sur votre PC, sans abonnement et sans mise à jour imposée.
Il s'affiche dans votre navigateur internet mais tourne entièrement chez vous : rien ne part sur Internet.

Documentation complète : bouton **📖 Documentation** dans le logiciel, ou fichier [`web/aide/documentation.md`](web/aide/documentation.md).

Cette version couvre le **catalogue**, les **clients**, les **devis** (en lots et tâches, avec
options, analyse de marge et liste de matériel) et les **factures** (acomptes, soldes, avoirs,
règlements), au format de facture électronique **Factur-X**.
Batifree n'est jamais modifié : vous pouvez continuer à l'utiliser en parallèle.

## Licence

© 2026 Jérôme Guillon. DF artisan est gratuit, y compris pour un usage professionnel
(faire ses propres devis et factures), et modifiable. Il est interdit de le vendre, de le louer ou de l'exploiter
commercialement sous quelque forme que ce soit, modifié ou non. Toute version modifiée ou tout logiciel qui en
reprend une partie doit citer le projet d'origine (DF artisan, de Jérôme Guillon) et rester sous la même licence.
Conditions complètes : fichier **`LICENCE.txt`**.

## Installation (une seule fois)

1. Dézippez le dossier n'importe où (le Bureau convient).
2. Double-cliquez sur **`installer.bat`**. Il propose le dossier d'installation (celui de l'installation
   précédente, sinon `C:\Program Files\DF artisan` ; touche P pour en choisir un autre), installe DF artisan
   et crée un raccourci **DF artisan** sur le Bureau, ainsi qu'un dossier **DF artisan** dans le menu Démarrer
   (le logiciel et « Désinstaller DF artisan »). Dans Program Files, Windows demande l'autorisation
   (droits administrateur) ; votre compte reçoit ensuite le droit d'écrire dans ce dossier (données, mises à jour).
3. Double-cliquez sur le raccourci. Firefox s'ouvre sur DF artisan. Pour l'avoir dans **sa propre fenêtre**, comme
   un logiciel (sans onglets ni barre d'adresse, barre des tâches visible) : Paramètres > Général > Ouverture de DF artisan (Edge en mode application).

**Python** : s'il manque, `installer.bat` le télécharge depuis python.org (Python 3.13, 32 bits, environ
27 Mo, installé pour votre compte sans question) puis ajoute le module **pyodbc** (300 Ko, lecture des fichiers
Batifree). Il faut donc internet une fois. Si le dossier contient un sous-dossier `dependances` (fichiers .whl),
pyodbc est pris là.

**Version autonome** (`DF-artisan-<version>-autonome.zip`) : elle contient son propre Python (dossier `python`,
environ 30 Mo de plus) : rien à télécharger ni à installer à côté. On la fabrique en double-cliquant sur
`outils\preparer_autonome.bat` (sur un PC où Python 32 bits est installé ; résultat dans `dist\`), ou GitHub la
fabrique tout seul (`.github/workflows/autonome.yml` : onglet Actions, et à chaque version publiée).

Pour installer une nouvelle version plus tard, il suffit de relancer `installer.bat` depuis le nouveau zip : vos
données ne sont jamais touchées.

**Désinstaller** : Paramètres de Windows > Applications > Applications installées > **DF artisan** >
Désinstaller (ou `desinstaller.bat` dans le dossier d'installation). Il demande s'il faut garder vos données
(conseillé) ou les effacer, arrête DF artisan, enlève le programme, les raccourcis (Bureau et menu Démarrer) et l'inscription dans Windows.
Python, installé à part, reste (Paramètres > Applications pour l'enlever aussi).

### Plans électriques (version autonome, sans DF artisan)

Le module de plans existe aussi seul, pour les personnes qui n'utilisent pas DF artisan : une page web
(`dist/plans-electriques/`, fabriquée par `python3 outils/fabriquer_plans_web.py`) qui marche sans serveur ni
installation : en ligne (hors connexion ensuite, installable sur une tablette comme une application) ou en
double-cliquant sur `index.html` du dossier dézippé (tout marche, sauf un fond de plan en PDF). Les plans sont gardés dans le
navigateur ; « Enregistrer mes plans (fichier) » / « Ouvrir un fichier de plans » pour les sauvegarder ou les passer
d'un appareil à l'autre. Pas de clients, devis ni factures. En ligne : GitHub Pages (`.github/workflows/plans-web.yml`,
après Settings > Pages > Source : GitHub Actions). Le code du module est le même que dans DF artisan : chaque
amélioration profite aux deux. **Sur le terrain avec DF artisan** : dans la liste des plans de DF artisan,
« 💾 Exporter pour la tablette… » (plans choisis, avec vos options et symboles importés) puis, au retour,
« 📂 Importer un fichier de plans… » (mise à jour des mêmes plans, nouveaux plans ajoutés).

### Sous Linux

Dans un terminal, depuis le dossier dézippé : **`sh installer.sh`**. Il propose le dossier (par défaut
`~/.local/share/df-artisan`), installe pour votre compte (sans droits administrateur) et ajoute **DF artisan** au
menu des applications et sur le Bureau. Python 3 est presque toujours déjà là (sinon il propose de l'installer). On utilise DF artisan avec son navigateur habituel ;
**Chromium** (ou Google Chrome) n'est pas là pour ça : il sert seulement, en arrière-plan et sans s'ouvrir, à générer les PDF : il est donc
indispensable pour les factures (PDF et factures électroniques Factur-X). S'il manque, l'installateur propose de
l'installer.
Désinstaller : clic droit sur DF artisan dans le menu > **Désinstaller DF artisan**, ou `sh desinstaller.sh`.
Fenêtres de choix de fichier : zenity (GNOME) ou kdialog (KDE), sinon tkinter (paquet `python3-tk`).
Version autonome Linux : `DF-artisan-<version>-autonome-linux.tar.gz` (fabriquée par GitHub, avec son Python).
La reprise des fichiers **Batifree** ne marche que sous Windows (pilote Access) ; l'icône près de l'heure aussi.

Une petite fenêtre « DF artisan » reste réduite dans la barre des tâches pendant que vous
travaillez. **La fermer arrête DF artisan.** Rien ne se perd : tout est enregistré au fur et à mesure.

## Premiers pas

1. **Catalogue > ⟳ Batifree** : récupère vos articles et leurs prix depuis Batifree.
   - La première fois, cliquez sur **Parcourir…** et choisissez le `Catalogue.mdb` que Batifree
     utilise vraiment (pas une copie de test). Il est retenu pour les fois suivantes, et
     modifiable aussi dans Paramètres > Catalogue. Si la fenêtre de choix ne se voit pas, elle est
     peut-être derrière Firefox. Vous pouvez aussi coller le chemin à la main.
   - Les préfixes (S) (R) (M) (Bricomarché) de l'extension deviennent le fournisseur.
   - Les articles marqués « (ARTICLE A SUPPRIMER) » sont archivés (cachés, pas effacés).
   - Les EAN enregistrés par l'extension sont repris.
   - À relancer quand vous voulez, par exemple après une mise à jour des prix avec
     l'extension : les articles reçoivent les derniers prix, rien n'est supprimé.
   - **Vos tâches** sont reprises en même temps (tables Taches, Liens et Famille du même
     fichier) et deviennent des **ouvrages** : composition (fournitures, main d'œuvre,
     sous-traitance, matériel, sous-tâches), coefficients de frais généraux et de bénéfice par
     catégorie, famille (« Électricité > Tableaux »), unité, prix imposé. Le prix se calcule comme
     dans Batifree : (prix d'achat × frais généraux) × bénéfice, arrondi au centime, et suit les
     prix d'achat mis à jour par l'extension. Les lignes de titre de la bibliothèque sont ignorées.
   - Les taux de main d'œuvre de Batifree qui manquent sont ajoutés dans Paramètres ; ceux qui
     existent déjà ne sont pas modifiés (le compte-rendu signale les différences).
   - Les tâches créées ici à la main ne sont jamais écrasées.
   - **↑ ↓** changent l'ordre des lignes de la composition (ouvrage, sous-ouvrage déplié, et
     composition d'une tâche dans un devis).
   - Dans la composition d'un ouvrage, la colonne **Réf.** permet d'ajouter une fourniture (ou un
     sous-ouvrage) en tapant sa référence ; la désignation fonctionne aussi.
   - Dans un ouvrage, **▸** (à gauche) déplie un sous-ouvrage : son contenu s'affiche et se
     modifie sur place (▾ le replie). C'est le sous-ouvrage du catalogue qui est modifié, donc
     aussi dans les autres ouvrages qui l'utilisent ; il est enregistré avec l'ouvrage, ou tout
     de suite avec « Enregistrer le sous-ouvrage ».
   - **✎** sur un sous-ouvrage ouvre sa fiche complète dans une fenêtre (titre, détail, famille,
     composition…) ; ✎ sur une fourniture ouvre la fiche de l'article, même depuis cette fenêtre. **Tarif validé le** note la date où vous avez validé son prix (par
     exemple sur un devis accepté) ; elle s'affiche dans la liste.
   - En bas de la fiche d'un ouvrage, **Prix appliqués dans les devis** liste les devis acceptés
     où il a servi (date, n°, client, quantité, prix unitaire appliqué) ; une case ajoute les
     autres devis. Un clic ouvre le devis. Les factures s'y ajouteront.
2. **Paramètres** :
   - **Taux de main d'œuvre** : 45HT, 50 et 55 € de l'heure sont créés ; modifiez-les ou
     ajoutez-en, et choisissez celui par défaut.
   - **Prochain numéro de devis** : réglé sur DE145, à corriger si vous avez fait d'autres
     devis depuis le DE144.
   - **Copie supplémentaire** : indiquez un dossier OneDrive pour avoir une copie de vos données
     hors du PC (fortement conseillé).
   - Vos coordonnées, le logo et les mentions ont été repris de votre devis DE144 : vérifiez-les.
3. **Catalogue > Ouvrages** (vos « tâches » Batifree) : créez vos prestations habituelles (ex.
   « Création d'une alimentation pour radiateur »). Un ouvrage regroupe des fournitures et des
   heures de main d'œuvre à un taux donné ; son déboursé, son prix de vente et son temps se
   calculent tout seuls, ou vous imposez un prix. Familles et mots-clés aident à les retrouver.

## Vos clients depuis Batifree

**Clients > ⟳ Batifree**, puis choisissez le `Clients.mdb` de Batifree (dans le même dossier que
`Catalogue.mdb` en général ; il n'est jamais modifié).
- **1. Lire le fichier** : DF artisan montre les numéros de civilité et d'activité de Batifree avec
  des clients en exemple ; choisissez à quoi chacun correspond (Monsieur, Madame… ; particulier ou
  professionnel). Vos choix sont retenus. **2. Lancer l'import**.
- Le **n° de TVA** est calculé depuis le SIREN (FR + clé + SIREN) quand Batifree ne l'a pas ; dans
  la fiche client aussi, il se remplit tout seul quand vous tapez le SIREN (ou le SIRET).
- Les clients sont repris avec leurs coordonnées, portable, SIREN et remarques. Les fournisseurs
  ne sont pas repris. Un client que vous aviez déjà créé ici (même nom, même code postal) est
  relié à Batifree sans être modifié.
- Leurs **contacts et adresses** (interlocuteurs, résidences d'un syndic…) apparaissent dans la
  fiche client, modifiables. Dans un devis, la liste « Choisir une adresse du client » remplit
  l'adresse du chantier, sur deux lignes (nom de la résidence, puis l'adresse) comme sur le devis
  imprimé. **Trier A → Z** classe les contacts par nom.
- La fiche client montre aussi ses **devis et factures Batifree** (n°, date, descriptif, montants,
  reste dû, devis transformé en facture).
- À relancer quand vous voulez : les clients venus de Batifree sont mis à jour, sauf les champs
  et les contacts que vous avez modifiés ici depuis le dernier import (ils sont gardés).

## Disposition

- Colonne de gauche : **Devis**, **Clients**, **Catalogue**, **Paramètres**, avec un bouton
  **+ Nouveau** en face de chacun (nouveau devis, nouveau client, nouvel article ou ouvrage
  selon le sous-onglet du catalogue).
- Chaque menu affiche un tableau sur toute la largeur, avec la recherche en haut à côté du titre.
  Clic sur une ligne : ouvrir la fiche (« ← Tous les … » pour revenir). Clic sur un titre de
  colonne : trier. **Clic droit sur les titres** : cocher les colonnes à afficher et les ranger
  (↑ ↓) ; ces choix sont gardés. « Colonnes par défaut » remet l'affichage d'origine.
- **Largeur d'une colonne** : glissez le bord droit de son titre. Un texte trop long est coupé
  (« … ») et s'affiche en entier au survol. Double-clic sur le bord : largeurs automatiques.
- Le tableau des articles affiche 1 500 lignes au plus : affinez avec la recherche ou la famille.

## Faire un devis

- Un devis a quatre onglets, comme Batifree : **Client et conclusion** (client, objet, dates,
  conclusion, échéancier, mentions), **Étude** (les lignes), **Analyse** et **Achats**.
- **+ Nouveau** (en face de « Devis » dans la colonne de gauche), puis tapez le nom du client : il est proposé s'il existe, sinon
  « Créer le client » apparaît.
- **L'étude** se construit comme dans Batifree :
  - **+ Depuis le catalogue** : un ouvrage devient une **tâche** qui garde sa composition ; un
    article devient une ligne simple. Vous pouvez en ajouter plusieurs avant « Terminé ».
  - **+ Lot** crée un titre de section. Les ajouts se placent **sous la ligne sélectionnée**, et
    dans le lot si la ligne sélectionnée est un lot. Les flèches ← → sortent une ligne d'un lot
    ou la rentrent dans le lot au-dessus (3 niveaux : 1, 1.1, 1.1.1). Un lot se déplace, se
    duplique ou se supprime avec tout son contenu.
  - **▸** devant une tâche ouvre sa **composition** : main d'œuvre (heures et taux), fournitures,
    autre. Modifiez-la pour ce devis seulement ; le prix de la tâche suit. Si vous tapez un prix à
    la main, il devient « prix imposé » (fond jaune) ; **↺** revient au prix calculé.
  - **opt** met une ligne ou un lot entier **en option** : le prix est affiché sur le devis, mais
    n'entre pas dans le total. Quand le client choisit, recliquez sur **opt** : l'option est
    acceptée et compte dans le total.
- Couleurs de l'étude : lots sur fond gris-bleu, tâches en bleu, fournitures du catalogue en
  vert, lignes libres en noir ; un trait vertical à gauche montre ce qui est dans chaque lot.
  Dans les compositions : main d'œuvre en brun, fournitures en vert, sous-ouvrages en bleu.
- **✎** sur une fourniture (composition d'une tâche ou d'un ouvrage) ouvre la fiche de l'article
  pour la corriger ; la fourniture reprend la correction.
- **Textes mis en forme** : conclusion, texte complémentaire, introduction et mentions se mettent en
  forme comme dans un traitement de texte (sélectionnez le texte, puis gras, italique, souligné,
  couleur, taille). Le bouton **Affaires associées…** (cadre Dossier) liste dans une fenêtre les
  devis liés (copies, devis d'origine ; plus tard les factures).
- Dans la désignation, le gras et les puces s'affichent directement : sélectionnez puis **G**
  (ou Ctrl+B ; sans sélection, toute la 1re ligne) ; **• liste**, ou tapez « - » + espace en début
  de ligne pour une puce (Entrée sur une puce vide ou retour arrière au début pour en sortir).
  Même chose dans la désignation des articles et le détail des ouvrages du catalogue ; les textes
  des Paramètres (mentions, pied de page, assurance) ont la même barre de mise en forme que la conclusion.
- **TVA** : le taux se choisit ligne par ligne (20, 10, 5,5 %), un devis peut mélanger les taux.
  La case **Mention TVA réduite** (onglet Client et conclusion) imprime sous les totaux l'encadré
  que le client certifie en signant (il remplace l'attestation). Tant qu'il y a des lignes à 10 %
  ou 5,5 % sans cette case cochée, elle est en orange (rien ne s'affiche dans l'Étude).
  Le titre et le texte de l'encadré se modifient dans Paramètres > Devis.
  La « Feuille d'information pour le client » (conditions du taux réduit, définitions du gros
  œuvre) s'imprime alors en dernière page ; elle se désactive dans Paramètres > Devis.
- **Client professionnel** : « SIREN : … · N° TVA : … » s'imprime tout seul sous son adresse,
  même vide, pour voir ce qui manque ; un avertissement s'affiche aussi dans le devis, avec un
  bouton pour compléter la fiche.
- **Conclusion** : choisissez un modèle (1 acompte, 2 acomptes, sans acompte, autoliquidation).
  Il remplit le texte, l'**échéancier** et l'autoliquidation. L'échéancier se règle juste
  au-dessus du texte : chaque acompte est calculé, le solde est ce qui reste.
  `{{echeancier}}` écrit la liste des acomptes avec leurs montants ; « Début des travaux » et
  « Durée estimée » (en haut du devis) remplissent les phrases correspondantes, qui ne
  s'impriment pas si vous les laissez vides.
- Onglet **Analyse** : déboursé fournitures / main d'œuvre, heures, taux moyen, prix de vente,
  marge (en % du déboursé comme Batifree, et en % du prix de vente).
- Onglet **Achats** : tout le matériel du devis regroupé par référence (options non comprises),
  et les heures par taux. **Imprimer le récapitulatif** donne la feuille pour commander, avec
  les colonnes « Qté en stock » et « Qté commandée » à remplir.
- Le devis s'enregistre tout seul (« Enregistré ✓ » en haut à droite). Ctrl+S force
  l'enregistrement.
- **PDF** crée le fichier directement : une fenêtre « Enregistrer sous » propose le nom du fichier
  dans le dernier dossier utilisé (à désactiver dans Paramètres > Général pour enregistrer d'office
  dans le dossier des PDF), avec exactement les pages de l'aperçu : pas de marges à régler.
  Il utilise Microsoft Edge en arrière-plan (déjà installé avec Windows).
- **Aperçu / Imprimer** ouvre la mise en page de votre DE144, avec les lots numérotés, leurs
  sous-totaux et les options. Pour un PDF, choisissez l'imprimante « Microsoft Print to PDF »
  (ou « Enregistrer au format PDF »). Le nom du fichier est proposé tout seul.
- Lots et sous-lots imprimés en gras italique dans leur couleur, avec leur total (bleu pour les
  lots, vert pour les sous-lots, comme Batifree). Couleur et taille (titre et total) modifiables dans Paramètres > Devis.
  Un montant trop long pour sa colonne est imprimé un peu plus petit, sans jamais déborder.
- Chaque page porte « Devis: DE… · Page 1/3 » (« Page 1/1 » s'il n'y en a qu'une). Sur plusieurs
  pages, le tableau est refermé en bas de chaque page et ses titres de colonnes sont répétés. Un titre de lot n'est jamais
  laissé seul en bas de page. L'aperçu à l'écran montre exactement les pages imprimées.
  Dans la fenêtre d'impression, laissez l'échelle à 100 % et les marges par défaut.
- **Dupliquer** crée une copie avec un nouveau numéro.
- Le menu **Devis** affiche tous les devis en tableau, en couleur selon leur état (envoyé en
  bleu, accepté en vert, refusé en rouge), avec la réf. libre et le chantier ; tri par colonne,
  filtre par état, un clic ouvre le devis.
- **Introduction au-dessus du tableau** : texte libre mis en forme comme dans un traitement de texte
  (sélectionnez le texte puis gras, italique, souligné, couleur, taille).
- **Interlocuteur** : imprimé sous l'adresse du client (« Interlocuteur: … ») s'il est rempli.
- **Réf. libre** : affichée dans la liste et le tableau des devis (ex. le nom du client final quand
  vous travaillez en sous-traitance).

Vos conclusions se gèrent dans **Paramètres > Conclusions** : modifiez celles reprises de vos
fichiers Batifree ou créez-en d'autres.

Note sur l'acompte : DF artisan arrondit chaque acompte puis calcule le solde = TTC − acomptes.
Sur le DE144 cela donne 162,83 + 379,92 = 542,75 €. Batifree affichait un solde de 379,93 €,
soit un centime de trop au total.

### Raccourcis clavier de l'étude

Liste complète : bouton **⌨ Raccourcis** sous le tableau (et au survol des boutons). Les raccourcis
écrits sur les boutons peuvent être masqués dans Paramètres > Affichage.

- Ajouter sous la ligne sélectionnée : **Alt+C** catalogue, **Alt+L** lot, **Alt+T** tâche,
  **Alt+N** ligne libre, **Alt+X** texte.
- Dans la tâche sélectionnée : **Alt+M** main d'œuvre, **Alt+F** fourniture, **Alt+A** autre,
  **Alt+Entrée** ouvrir / fermer la composition (ou le lot) ; curseur dans un élément de la
  composition : **Alt+Maj+↑ / ↓** le monter / descendre, **Alt+Suppr** le retirer.
- Les compositions ouvertes et les lots repliés sont retenus pour chaque devis.
- Se déplacer : **Alt+↑ / Alt+↓** ligne précédente / suivante.
- Ranger : **Alt+Maj+↑ / ↓** monter / descendre, **Alt+Maj+← / →** sortir du lot / entrer dans le
  lot, **Alt+D** dupliquer, **Alt+O** option, **Alt+Suppr** supprimer.
- Texte : **Ctrl+B** gras, **Ctrl+I** italique, **Ctrl+U** souligné.
- Largeur des colonnes de l'étude : glisser le bord droit d'un titre (la désignation prend le reste) ;
  double-clic : largeur d'origine.

### Reprendre les anciens devis de Batifree

- Menu **Devis**, bouton **⟳ Batifree** (à faire après la reprise des clients, car l'en-tête des
  devis est dans Clients.mdb).
- Choisissez le dossier des affaires de Batifree : chaque devis y a son fichier « D » + numéro
  (DDE144.mdb pour le devis DE144). **Analyser le dossier** compte ce qui sera repris.
- Sont repris : lots, tâches avec leur composition (main d'œuvre, fournitures, coefficients), lignes,
  postes (+/-), intro et conclusion (gras, souligné), objet, réf., adresse du chantier, date, client
  (avec son adresse de l'époque). Les prix Batifree sont gardés (tâches au prix figé 🔒).
- Les devis sans TVA sont repris en autoliquidation ; l'interlocuteur est enregistré par Batifree sous
  un numéro : la fenêtre de reprise liste ces numéros, vous donnez le nom de chacun (retenu). Un devis repris est marqué « ⚠ Repris de Batifree » (erreurs possibles : à vérifier
  avant de le réutiliser).
- État : en cours → brouillon, envoyé, accepté, refusé, annulé (à réviser → brouillon) ; un
  devis transformé en facture dans Batifree est repris « accepté ».
- Les champs automatiques de Batifree dans l'intro et la conclusion (ex. [MontantTtcNet*%30]) sont
  remplacés par leur montant au moment du devis ; un champ inconnu est signalé.
- Chaque total HT et TTC est comparé à celui de Batifree ; les écarts sont listés. Les taux de TVA
  sont déduits de vos devis Batifree ; un taux inhabituel (ex. 5 %) est repris tel quel et signalé.
- Un devis déjà repris n'est pas refait, sauf avec « Remplacer les devis déjà repris ». Un devis
  fait ici n'est jamais touché. La numérotation continue après le dernier numéro repris.
- Les factures (fichiers F….mdb) seront reprises avec le module factures.

### Outils de l'étude

- **+ Depuis le catalogue** : ouvrages et articles, avec un filtre Tout / Ouvrages / Articles et les
  familles en arbre (choisir « Électricité » montre aussi toutes ses sous-familles).
- **Réf.** : la référence de l'ouvrage ou de l'article est dans la colonne à gauche de la désignation.
- **▾ / ▸** devant un lot : replier ou ouvrir le lot (son total reste affiché).
- **Quantité d'un lot** (case Qté de la ligne du lot) : tout son contenu est compté autant de fois
  (ex. 3 logements identiques) ; 0 = lot non compté (ex. propositions remplacées par un avenant).
  À l'impression, la ligne « Total … » montre la quantité, le montant
  pour un et le total, comme Batifree.
- **Main d'œuvre en heures et minutes** : tapez 1h30, 1:30 ou 1,30 (= 1 h 30). « 1,9 » est refusé
  (case rouge), puisque 90 minutes n'existent pas. Même chose dans les ouvrages du catalogue.
- **🔓 prix calculé / 🔒 prix figé** sous chaque tâche : une fois figé, le prix de vente ne bouge
  plus si vous changez la composition (ex. prix d'achat corrigé après une demande de prix). Seuls
  la marge et l'onglet Analyse changent.
- **✎** en bout de ligne (tâche ou article venus du catalogue) : ouvre la fiche de l'ouvrage ou de l'article.
  Après l'enregistrement, on vous demande si la ligne du devis doit reprendre ces modifications
  (sinon elle garde sa composition et son prix).
- **⤓ catalogue** sous une tâche : l'enregistre comme ouvrage du catalogue (nouvel ouvrage, ou mise
  à jour de l'ouvrage d'où elle vient). Une tâche faite dans le devis devient ainsi un ouvrage réutilisable.
- **Toutes les lignes ▾** (en haut, à côté d'« Aperçu / Imprimer ») : passer toutes les lignes à 20 / 10 / 5,5 / 0 % de TVA, figer tous les
  prix de vente (ou revenir aux prix calculés), replier ou ouvrir tous les lots.
- **Onglet Achats** : les prix d'achat se corrigent directement dans le tableau du matériel, pour
  tout le devis d'un coup, sans changer le prix de vente ni le catalogue.
- **Onglet Analyse > Rentabilité** : marge brute (prix de vente − fournitures − autres achats),
  taux horaire prévu (marge brute ÷ heures du devis) et, une fois le temps passé saisi, le taux
  horaire réel (marge brute ÷ temps passé).
- **✎ fiche** à côté de « Client » (onglet Client et conclusion) : modifier la fiche du client sans
  quitter le devis.

### Marge sur le matériel

- Dans la composition d'une tâche, la colonne **Coef** donne vente = achat × coef ; une fois le
  coef saisi, la vente suit le prix d'achat.
- Sous une ligne d'article : **achat × coef** modifiables, et 🔓/🔒 pour figer son prix.
- **Toutes les lignes ▾ > Marge fourniture sur toutes les lignes…** : applique un coefficient
  (celui des Paramètres est proposé) à toutes les fournitures, sauf les lignes et tâches figées 🔒.

### Version sans prix (suivi de chantier)

- Dans l'aperçu, bouton **Version sans prix** : même devis sans prix ni totaux, avec une colonne
  Notes pour écrire sur le chantier.

### Postes (+/-) : remises, plus-values, frais, arrondi

- Onglet **Client et conclusion**, cadre « Prix et mentions » : **Postes (+/-) / arrondi…**
  (comme le bouton « Postes (+/-) » de Batifree).
- Chaque poste : une désignation, un montant HT ou un pourcentage du total HT, et sa TVA. Négatif
  pour une remise (ex. -50 ou -5 %), positif pour une plus-value ou des frais.
- **Arrondir…** : toujours vers le bas (le client ne paie jamais plus que le calcul). Le total
  TTC (ou HT) proposé est l'euro inférieur ; un poste « Arrondi » fait l'écart, au centime près.
- À l'impression : Total H.T., les postes, puis Total H.T. net, la TVA et le TTC. L'échéancier et
  l'onglet Analyse tiennent compte des postes.
- Dans l'étude, les totaux sont résumés sur une seule ligne sous le tableau.

### Feuille d'information TVA réduite

- Imprimée en dernière page des devis où la case « Mention TVA réduite » est cochée (on peut la
  désactiver dans Paramètres > Devis).
- **Paramètres > Devis > ✎ Modifier la feuille…** : la feuille s'ouvre telle qu'elle sera imprimée ;
  on corrige le texte directement (gras, italique, souligné, couleurs, taille, puces), y compris
  dans les cases du tableau. « Revenir au texte d'origine » remet la feuille fournie.
- Si le texte devient trop long pour une page, il est imprimé un peu plus petit pour tenir.

## Vos données et les sauvegardes

- Tout est dans un seul fichier : `<dossier d'installation>\donnees\batidevis.db`.
- Une sauvegarde est faite **à chaque démarrage** dans `<dossier d'installation>\donnees\sauvegardes`
  (les 60 dernières sont gardées), et avant chaque import Batifree.
- Bouton « Sauvegarder maintenant » dans Paramètres.
- Pour revenir à une sauvegarde : fermez DF artisan, copiez le fichier de sauvegarde voulu à la
  place de `batidevis.db` (en le renommant `batidevis.db`), relancez.

## Préparer la suite : le rapport Batifree

Double-cliquez sur **`explorer_batifree.bat`** (dans `C:\BatiDevis`). Il écrit
`rapport_batifree.txt` : la liste des tables et colonnes de Batifree, avec une ligne d'exemple
par table. Rien n'est modifié. Envoyez-moi ce fichier : il me sert à préparer l'import de vos
clients, de vos ouvrages et de vos anciens devis et factures.

## Ce qui viendra ensuite

1. Factures de situation (avancement des travaux).
2. Envoi direct des factures à votre plateforme agréée, si elle le permet (obligatoire en septembre 2027).
3. L'extension prix écrira directement dans DF artisan quand vous ne vous servirez plus de Batifree.

## En cas de problème

- La page affiche « DF artisan ne répond plus » : la fenêtre noire a été fermée. Relancez le
  raccourci.
- Une erreur s'affiche : le détail est noté dans `<dossier d'installation>\donnees\erreurs.log`.
  Envoyez-le moi.
- Le logiciel utilise l'adresse `http://localhost:8765` ; si un autre programme l'occupait, on
  peut la changer.

## Pour les développeurs

- `ARCHITECTURE.md` : organisation du code (serveur Python sans dépendance, interface en JavaScript simple).
- `API.md` : toutes les routes de l'API JSON du serveur local, générée depuis le code par `python tests/doc_api.py`
  (les tests vérifient qu'elle est à jour).
- Tests (pour le développement : vérifier qu'une mise à jour ne casse rien) : `python tests/lancer.py`, sur des
  données vides dans un dossier temporaire ; ils tournent sur 4 processus en même temps (environ 1 min) ;
  `--sequentiel` pour tout lancer l'un après l'autre.

## Historique des versions

Les nouveautés de chaque version sont dans **HISTORIQUE.md** (dans le dossier du logiciel).
