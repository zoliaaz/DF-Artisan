# DF artisan (v0.7)

*« Devis Facture artisan », anciennement BatiDevis. Inspiré du logiciel Batifree, réalisé quand Batifree a arrêté lesmises à jour de son logiciel, au moment du passage à la facturation électronique.*

<<<<<<< HEAD
Votre logiciel de devis, sur votre PC, sans abonnement et sans mise à jour imposée.Il s'affiche dans Firefox mais tourne entièrement chez vous : rien ne part sur Internet.

Documentation complète : bouton **📖 Documentation** dans le logiciel, ou fichier [`web/aide/documentation.md`](web/aide/documentation.md).

Cette version couvre le **catalogue**, les **clients**, les **devis** (en lots et tâches, avecoptions, analyse de marge et liste de matériel) et les **factures** (acomptes, soldes, avoirs,règlements), au format de facture électronique **Factur-X**.Batifree n'est jamais modifié : vous pouvez continuer à l'utiliser en parallèle.
=======
Votre logiciel de devis, sur votre PC, sans abonnement et sans mise à jour imposée.
Il s'affiche dans votre navigateur internet mais tourne entièrement chez vous : rien ne part sur Internet.

Documentation complète : bouton **📖 Documentation** dans le logiciel, ou fichier [`web/aide/documentation.md`](web/aide/documentation.md).

Cette version couvre le **catalogue**, les **clients**, les **devis** (en lots et tâches, avec
options, analyse de marge et liste de matériel) et les **factures** (acomptes, soldes, avoirs,
règlements), au format de facture électronique **Factur-X**.

<<<<<<< Updated upstream
=======
>>>>>>> 29fb3bf5095843de26f1252750dd33e52280bc35
>>>>>>> Stashed changes

## Licence

© 2026 zoliaaz. DF artisan est gratuit, y compris pour un usage professionnel(faire ses propres devis et factures), et modifiable. Il est interdit de le vendre, de le louer ou de l'exploitercommercialement sous quelque forme que ce soit, modifié ou non. Toute version modifiée ou tout logiciel qui enreprend une partie doit citer le projet d'origine (DF artisan, de zoliaaz) et rester sous la même licence.Conditions complètes : fichier **`LICENCE.txt`**.

## Installation (une seule fois)

1. Dézippez le dossier n'importe où (le Bureau convient).
2. Double-cliquez sur **`installer.bat`**. Il propose le dossier d'installation (celui de l'installationprécédente, sinon `C:\Program Files\DF artisan` ; touche P pour en choisir un autre), installe DF artisanet crée un raccourci **DF artisan** sur le Bureau, ainsi qu'un dossier **DF artisan** dans le menu Démarrer(le logiciel et « Désinstaller DF artisan »). Dans Program Files, Windows demande l'autorisation(droits administrateur) ; votre compte reçoit ensuite le droit d'écrire dans ce dossier (données, mises à jour).
3. Double-cliquez sur le raccourci. Firefox s'ouvre sur DF artisan. Pour l'avoir dans **sa propre fenêtre**, commeun logiciel (sans onglets ni barre d'adresse, barre des tâches visible) : Paramètres > Général > Ouverture de DF artisan (Edge en mode application).


**Python** : s'il manque, `installer.bat` le télécharge depuis python.org (Python 3.13, 32 bits, environ27 Mo, installé pour votre compte sans question) puis ajoute le module **pyodbc** (300 Ko, lecture des fichiersBatifree). Il faut donc internet une fois. Si le dossier contient un sous-dossier `dependances` (fichiers .whl),pyodbc est pris là.

**Version autonome** (`DF-artisan-<version>-autonome.zip`) : elle contient son propre Python (dossier `python`,environ 30 Mo de plus) : rien à télécharger ni à installer à côté. On la fabrique en double-cliquant sur`outils\preparer_autonome.bat` (sur un PC où Python 32 bits est installé ; résultat dans `dist\`), ou GitHub lafabrique tout seul (`.github/workflows/autonome.yml` : onglet Actions, et à chaque version publiée).

Pour installer une nouvelle version plus tard, il suffit de relancer `installer.bat` depuis le nouveau zip : vosdonnées ne sont jamais touchées.

**Désinstaller** : Paramètres de Windows > Applications > Applications installées > **DF artisan** >Désinstaller (ou `desinstaller.bat` dans le dossier d'installation). Il demande s'il faut garder vos données(conseillé) ou les effacer, arrête DF artisan, enlève le programme, les raccourcis (Bureau et menu Démarrer) et l'inscription dans Windows.Python, installé à part, reste (Paramètres > Applications pour l'enlever aussi).

### Plans électriques (version autonome, sans DF artisan)

Le module de plans existe aussi seul, pour les personnes qui n'utilisent pas DF artisan : une page web(`dist/plans-electriques/`, fabriquée par `python3 outils/fabriquer_plans_web.py`) qui marche sans serveur niinstallation : en ligne (hors connexion ensuite, installable sur une tablette comme une application) ou endouble-cliquant sur `index.html` du dossier dézippé (tout marche, sauf un fond de plan en PDF). Les plans sont gardés dans lenavigateur ; « Enregistrer mes plans (fichier) » / « Ouvrir un fichier de plans » pour les sauvegarder ou les passerd'un appareil à l'autre. Pas de clients, devis ni factures. En ligne : GitHub Pages (`.github/workflows/plans-web.yml`,après Settings > Pages > Source : GitHub Actions). Le code du module est le même que dans DF artisan : chaqueamélioration profite aux deux. **Sur le terrain avec DF artisan** : dans la liste des plans de DF artisan,« 💾 Exporter pour la tablette… » (plans choisis, avec vos options et symboles importés) puis, au retour,« 📂 Importer un fichier de plans… » (mise à jour des mêmes plans, nouveaux plans ajoutés).

### Sous Linux

Dans un terminal, depuis le dossier dézippé : **`sh installer.sh`**. Il propose le dossier (par défaut`~/.local/share/df-artisan`), installe pour votre compte (sans droits administrateur) et ajoute **DF artisan** aumenu des applications et sur le Bureau. Python 3 est presque toujours déjà là (sinon il propose de l'installer). On utilise DF artisan avec son navigateur habituel ;**Chromium** (ou Google Chrome) n'est pas là pour ça : il sert seulement, en arrière-plan et sans s'ouvrir, à générer les PDF : il est doncindispensable pour les factures (PDF et factures électroniques Factur-X). S'il manque, l'installateur propose del'installer.Désinstaller : clic droit sur DF artisan dans le menu > **Désinstaller DF artisan**, ou `sh desinstaller.sh`.Fenêtres de choix de fichier : zenity (GNOME) ou kdialog (KDE), sinon tkinter (paquet `python3-tk`).Version autonome Linux : `DF-artisan-<version>-autonome-linux.tar.gz` (fabriquée par GitHub, avec son Python).La reprise des fichiers **Batifree** ne marche que sous Windows (pilote Access) ; l'icône près de l'heure aussi.

Une petite fenêtre « DF artisan » reste réduite dans la barre des tâches pendant que voustravaillez. **La fermer arrête DF artisan.** Rien ne se perd : tout est enregistré au fur et à mesure.

## Premiers pas

1. **Catalogue :  
**2. Dans un ouvrage, **▸** (à gauche) déplie un sous-ouvrage : son contenu s'affiche et semodifie sur place (▾ le replie). C'est le sous-ouvrage du catalogue qui est modifié, doncaussi dans les autres ouvrages qui l'utilisent ; il est enregistré avec l'ouvrage, ou toutde suite avec « Enregistrer le sous-ouvrage ».
3. **✎** sur un sous-ouvrage ouvre sa fiche complète dans une fenêtre (titre, détail, famille,composition…) ; ✎ sur une fourniture ouvre la fiche de l'article, même depuis cette fenêtre. **Tarif validé le** note la date où vous avez validé son prix (parexemple sur un devis accepté) ; elle s'affiche dans la liste.
4. En bas de la fiche d'un ouvrage, **Prix appliqués dans les devis** liste les devis acceptésoù il a servi (date, n°, client, quantité, prix unitaire appliqué) ; une case ajoute lesautres devis. Un clic ouvre le devis. Les factures s'y ajouteront.
5. **Paramètres** :
6. **Taux de main d'œuvre** : 45, 50 et 55 € de l'heure sont créés ; modifiez-les ouajoutez-en, et choisissez celui par défaut.
7. **Prochain numéro de devis** : à régler.
8. **Copie supplémentaire** : indiquez un dossier OneDrive ou autre pour avoir une copie de vos donnéeshors du PC (fortement conseillé).
9. **Catalogue > Ouvrages** : Un ouvrage regroupe des fournitures et desheures de main d'œuvre à un taux donné ; son déboursé, son prix de vente et son temps secalculent tout seuls, ou vous imposez un prix. Familles et mots-clés aident à les retrouver.


## Disposition  

- Colonne de gauche : **Devis**, **Clients**, **Catalogue**, **Paramètres**, avec un bouton**+ Nouveau** en face de chacun (nouveau devis, nouveau client, nouvel article ou ouvrageselon le sous-onglet du catalogue).
- Chaque menu affiche un tableau sur toute la largeur, avec la recherche en haut à côté du titre.Clic sur une ligne : ouvrir la fiche (« ← Tous les … » pour revenir). Clic sur un titre decolonne : trier. **Clic droit sur les titres** : cocher les colonnes à afficher et les ranger(↑ ↓) ; ces choix sont gardés. « Colonnes par défaut » remet l'affichage d'origine.
- **Largeur d'une colonne** : glissez le bord droit de son titre. Un texte trop long est coupé(« … ») et s'affiche en entier au survol. Double-clic sur le bord : largeurs automatiques.
- Le tableau des articles affiche 1 500 lignes au plus : affinez avec la recherche ou la famille.

## Faire un devis

- Un devis a quatre onglets : **Client et conclusion** (client, objet, dates,conclusion, échéancier, mentions), **Étude** (les lignes), **Analyse** et **Achats**.
- **+ Nouveau** (en face de « Devis » dans la colonne de gauche), puis tapez le nom du client : il est proposé s'il existe, sinon« Créer le client » apparaît.
- **L'étude** se construit  :- **+ Depuis le catalogue** : un ouvrage devient une **tâche** qui garde sa composition ; unarticle devient une ligne simple. Vous pouvez en ajouter plusieurs avant « Terminé ».
- **+ Lot** crée un titre de section. Les ajouts se placent **sous la ligne sélectionnée**, etdans le lot si la ligne sélectionnée est un lot. Les flèches ← → sortent une ligne d'un lotou la rentrent dans le lot au-dessus (3 niveaux : 1, 1.1, 1.1.1). Un lot se déplace, seduplique ou se supprime avec tout son contenu.
- **▸** devant une tâche ouvre sa **composition** : main d'œuvre (heures et taux), fournitures,autre. Modifiez-la pour ce devis seulement ; le prix de la tâche suit. Si vous tapez un prix àla main, il devient « prix imposé » (fond jaune) ; **↺** revient au prix calculé.
- **opt** met une ligne ou un lot entier **en option** : le prix est affiché sur le devis, maisn'entre pas dans le total. Quand le client choisit, recliquez sur **opt** : l'option estacceptée et compte dans le total.
- Couleurs de l'étude : lots sur fond gris-bleu, tâches en bleu, fournitures du catalogue envert, lignes libres en noir ; un trait vertical à gauche montre ce qui est dans chaque lot.Dans les compositions : main d'œuvre en brun, fournitures en vert, sous-ouvrages en bleu.
- **✎** sur une fourniture (composition d'une tâche ou d'un ouvrage) ouvre la fiche de l'articlepour la corriger ; la fourniture reprend la correction.
- **Textes mis en forme** : conclusion, texte complémentaire, introduction et mentions se mettent enforme comme dans un traitement de texte (sélectionnez le texte, puis gras, italique, souligné,couleur, taille). Le bouton **Affaires associées…** (cadre Dossier) liste dans une fenêtre lesdevis liés (copies, devis d'origine ; plus tard les factures).
- Dans la désignation, le gras et les puces s'affichent directement : sélectionnez puis **G**(ou Ctrl+B ; sans sélection, toute la 1re ligne) ; **• liste**, ou tapez « - » + espace en débutde ligne pour une puce (Entrée sur une puce vide ou retour arrière au début pour en sortir).Même chose dans la désignation des articles et le détail des ouvrages du catalogue ; les textesdes Paramètres (mentions, pied de page, assurance) ont la même barre de mise en forme que la conclusion.
- **TVA** : le taux se choisit ligne par ligne (20, 10, 5,5 %), un devis peut mélanger les taux.La case **Mention TVA réduite** (onglet Client et conclusion) imprime sous les totaux l'encadréque le client certifie en signant (il remplace l'attestation). Tant qu'il y a des lignes à 10 %ou 5,5 % sans cette case cochée, elle est en orange (rien ne s'affiche dans l'Étude).Le titre et le texte de l'encadré se modifient dans Paramètres > Devis.La « Feuille d'information pour le client » (conditions du taux réduit, définitions du grosœuvre) s'imprime alors en dernière page ; elle se désactive dans Paramètres > Devis.
- **Client professionnel** : « SIREN : … · N° TVA : … » s'imprime tout seul sous son adresse,même vide, pour voir ce qui manque ; un avertissement s'affiche aussi dans le devis, avec unbouton pour compléter la fiche.
- **Conclusion** : choisissez un modèle (1 acompte, 2 acomptes, sans acompte, autoliquidation).Il remplit le texte, l'**échéancier** et l'autoliquidation. L'échéancier se règle justeau-dessus du texte : chaque acompte est calculé, le solde est ce qui reste.`{{echeancier}}` écrit la liste des acomptes avec leurs montants ; « Début des travaux » et« Durée estimée » (en haut du devis) remplissent les phrases correspondantes, qui nes'impriment pas si vous les laissez vides.
- Onglet **Analyse** : déboursé fournitures / main d'œuvre, heures, taux moyen, prix de vente,marge (en % du déboursé comme Batifree, et en % du prix de vente).
- Onglet **Achats** : tout le matériel du devis regroupé par référence (options non comprises),et les heures par taux. **Imprimer le récapitulatif** donne la feuille pour commander, avecles colonnes « Qté en stock » et « Qté commandée » à remplir.
- Le devis s'enregistre tout seul (« Enregistré ✓ » en haut à droite). Ctrl+S forcel'enregistrement.
- **PDF** crée le fichier directement : une fenêtre « Enregistrer sous » propose le nom du fichierdans le dernier dossier utilisé (à désactiver dans Paramètres > Général pour enregistrer d'officedans le dossier des PDF), avec exactement les pages de l'aperçu : pas de marges à régler.Il utilise Microsoft Edge en arrière-plan (déjà installé avec Windows).
- **Aperçu / Imprimer** ouvre la mise en page avec les lots numérotés, leurssous-totaux et les options. Pour un PDF, choisissez l'imprimante « Microsoft Print to PDF »(ou « Enregistrer au format PDF »). Le nom du fichier est proposé tout seul.
- Lots et sous-lots imprimés en gras italique dans leur couleur, avec leur total (bleu pour leslots, vert pour les sous-lots, comme Batifree). Couleur et taille (titre et total) modifiables dans Paramètres > Devis.Un montant trop long pour sa colonne est imprimé un peu plus petit, sans jamais déborder.
- Chaque page porte « Devis: DE… · Page 1/3 » (« Page 1/1 » s'il n'y en a qu'une). Sur plusieurspages, le tableau est refermé en bas de chaque page et ses titres de colonnes sont répétés. Un titre de lot n'est jamaislaissé seul en bas de page. L'aperçu à l'écran montre exactement les pages imprimées.Dans la fenêtre d'impression, laissez l'échelle à 100 % et les marges par défaut.
- **Dupliquer** crée une copie avec un nouveau numéro.
- Le menu **Devis** affiche tous les devis en tableau, en couleur selon leur état (envoyé enbleu, accepté en vert, refusé en rouge), avec la réf. libre et le chantier ; tri par colonne,filtre par état, un clic ouvre le devis.
- **Introduction au-dessus du tableau** : texte libre mis en forme comme dans un traitement de texte(sélectionnez le texte puis gras, italique, souligné, couleur, taille).
- **Interlocuteur** : imprimé sous l'adresse du client (« Interlocuteur: … ») s'il est rempli.
- **Réf. libre** : affichée dans la liste et le tableau des devis (ex. le nom du client final quandvous travaillez en sous-traitance).

<<<<<<< HEAD
Vos conclusions se gèrent dans **Paramètres > Conclusions** : modifiez celles reprises de vosfichiers Batifree ou créez-en d'autres.
=======
Vos conclusions se gèrent dans **Paramètres > Conclusions** : modifiez celles reprises de vos
fichiers Batifree ou créez-en d'autres.

<<<<<<< Updated upstream
=======
>>>>>>> 29fb3bf5095843de26f1252750dd33e52280bc35
>>>>>>> Stashed changes

### Raccourcis clavier de l'étude

Liste complète : bouton **⌨ Raccourcis** sous le tableau (et au survol des boutons). Les raccourcisécrits sur les boutons peuvent être masqués dans Paramètres > Affichage.

- Ajouter sous la ligne sélectionnée : **Alt+C** catalogue, **Alt+L** lot, **Alt+T** tâche,**Alt+N** ligne libre, **Alt+X** texte.
- Dans la tâche sélectionnée : **Alt+M** main d'œuvre, **Alt+F** fourniture, **Alt+A** autre,**Alt+Entrée** ouvrir / fermer la composition (ou le lot) ; curseur dans un élément de lacomposition : **Alt+Maj+↑ / ↓** le monter / descendre, **Alt+Suppr** le retirer.
- Les compositions ouvertes et les lots repliés sont retenus pour chaque devis.
- Se déplacer : **Alt+↑ / Alt+↓** ligne précédente / suivante.
- Ranger : **Alt+Maj+↑ / ↓** monter / descendre, **Alt+Maj+← / →** sortir du lot / entrer dans lelot, **Alt+D** dupliquer, **Alt+O** option, **Alt+Suppr** supprimer.
- Texte : **Ctrl+B** gras, **Ctrl+I** italique, **Ctrl+U** souligné.
- Largeur des colonnes de l'étude : glisser le bord droit d'un titre (la désignation prend le reste) ;double-clic : largeur d'origine.

### Outils de l'étude  

- **+ Depuis le catalogue** : ouvrages et articles, avec un filtre Tout / Ouvrages / Articles et lesfamilles en arbre (choisir « Électricité » montre aussi toutes ses sous-familles).
- **Réf.** : la référence de l'ouvrage ou de l'article est dans la colonne à gauche de la désignation.
- **▾ / ▸** devant un lot : replier ou ouvrir le lot (son total reste affiché).
- **Quantité d'un lot** (case Qté de la ligne du lot) : tout son contenu est compté autant de fois(ex. 3 logements identiques) ; 0 = lot non compté (ex. propositions remplacées par un avenant).À l'impression, la ligne « Total … » montre la quantité, le montantpour un et le total, comme Batifree.
- **Main d'œuvre en heures et minutes** : tapez 1h30, 1:30 ou 1,30 (= 1 h 30). « 1,9 » est refusé(case rouge), puisque 90 minutes n'existent pas. Même chose dans les ouvrages du catalogue.
- **🔓 prix calculé / 🔒 prix figé** sous chaque tâche : une fois figé, le prix de vente ne bougeplus si vous changez la composition (ex. prix d'achat corrigé après une demande de prix). Seulsla marge et l'onglet Analyse changent.
- **✎** en bout de ligne (tâche ou article venus du catalogue) : ouvre la fiche de l'ouvrage ou de l'article.Après l'enregistrement, on vous demande si la ligne du devis doit reprendre ces modifications(sinon elle garde sa composition et son prix).
- **⤓ catalogue** sous une tâche : l'enregistre comme ouvrage du catalogue (nouvel ouvrage, ou miseà jour de l'ouvrage d'où elle vient). Une tâche faite dans le devis devient ainsi un ouvrage réutilisable.
- **Toutes les lignes ▾** (en haut, à côté d'« Aperçu / Imprimer ») : passer toutes les lignes à 20 / 10 / 5,5 / 0 % de TVA, figer tous lesprix de vente (ou revenir aux prix calculés), replier ou ouvrir tous les lots.
- **Onglet Achats** : les prix d'achat se corrigent directement dans le tableau du matériel, pourtout le devis d'un coup, sans changer le prix de vente ni le catalogue.
- **Onglet Analyse > Rentabilité** : marge brute (prix de vente − fournitures − autres achats),taux horaire prévu (marge brute ÷ heures du devis) et, une fois le temps passé saisi, le tauxhoraire réel (marge brute ÷ temps passé).
- **✎ fiche** à côté de « Client » (onglet Client et conclusion) : modifier la fiche du client sansquitter le devis.

### Marge sur le matériel

- Dans la composition d'une tâche, la colonne **Coef** donne vente = achat × coef ; une fois lecoef saisi, la vente suit le prix d'achat.
- Sous une ligne d'article : **achat × coef** modifiables, et 🔓/🔒 pour figer son prix.
- **Toutes les lignes ▾ > Marge fourniture sur toutes les lignes…** : applique un coefficient(celui des Paramètres est proposé) à toutes les fournitures, sauf les lignes et tâches figées 🔒.

### Version sans prix (suivi de chantier)

- Dans l'aperçu, bouton **Version sans prix** : même devis sans prix ni totaux, avec une colonneNotes pour écrire sur le chantier.

### Postes (+/-) : remises, plus-values, frais, arrondi

- Onglet **Client et conclusion**, cadre « Prix et mentions » : **Postes (+/-) / arrondi…**(comme le bouton « Postes (+/-) » de Batifree).
- Chaque poste : une désignation, un montant HT ou un pourcentage du total HT, et sa TVA. Négatifpour une remise (ex. -50 ou -5 %), positif pour une plus-value ou des frais.
- **Arrondir…** : toujours vers le bas (le client ne paie jamais plus que le calcul). Le totalTTC (ou HT) proposé est l'euro inférieur ; un poste « Arrondi » fait l'écart, au centime près.
- À l'impression : Total H.T., les postes, puis Total H.T. net, la TVA et le TTC. L'échéancier etl'onglet Analyse tiennent compte des postes.
- Dans l'étude, les totaux sont résumés sur une seule ligne sous le tableau.

### Feuille d'information TVA réduite

- Imprimée en dernière page des devis où la case « Mention TVA réduite » est cochée (on peut ladésactiver dans Paramètres > Devis).
- **Paramètres > Devis > ✎ Modifier la feuille…** : la feuille s'ouvre telle qu'elle sera imprimée ;on corrige le texte directement (gras, italique, souligné, couleurs, taille, puces), y comprisdans les cases du tableau. « Revenir au texte d'origine » remet la feuille fournie.
- Si le texte devient trop long pour une page, il est imprimé un peu plus petit pour tenir.

## Vos données et les sauvegardes

- Tout est dans un seul fichier : `<dossier d'installation>\donnees\batidevis.db`.
- Une sauvegarde est faite **à chaque démarrage** dans `<dossier d'installation>\donnees\sauvegardes`(les 60 dernières sont gardées), et avant chaque import Batifree.
- Bouton « Sauvegarder maintenant » dans Paramètres.
- Pour revenir à une sauvegarde : fermez DF artisan, copiez le fichier de sauvegarde voulu à laplace de `batidevis.db` (en le renommant `batidevis.db`), relancez.

## En cas de problème

- Une erreur s'affiche : le détail est noté dans `<dossier d'installation>\donnees\erreurs.log`. 
- Le logiciel utilise l'adresse `http://localhost:8765` ; si un autre programme l'occupait, ça posera problème.

## Pour les développeurs

- `ARCHITECTURE.md` : organisation du code (serveur Python sans dépendance, interface en JavaScript simple).
- `API.md` : toutes les routes de l'API JSON du serveur local, générée depuis le code par `python tests/doc_api.py`(les tests vérifient qu'elle est à jour).
- Tests (pour le développement : vérifier qu'une mise à jour ne casse rien) : `python tests/lancer.py`, sur desdonnées vides dans un dossier temporaire ; ils tournent sur 4 processus en même temps (environ 1 min) ;`--sequentiel` pour tout lancer l'un après l'autre.

## Historique des versions

Les nouveautés de chaque version sont dans **HISTORIQUE.md** (dans le dossier du logiciel).

 
