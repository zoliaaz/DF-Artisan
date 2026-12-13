# DF artisan — documentation

*« Devis Facture artisan » : devis, factures électroniques, suivi des entrées-sorties, rentabilité des chantiers et plans
électriques pour les artisans du bâtiment. Logiciel gratuit, sur votre PC, sans abonnement.*

Cette documentation décrit toutes les fonctions du logiciel, menu par menu. Les mots en **gras** sont ceux des
boutons et des menus. Les fonctions marquées **BÊTA** sont utilisables mais encore en rodage.

## Sommaire

1. [Toutes les fonctionnalités en bref](#toutes-les-fonctionnalités-en-bref)
2. [Installation et démarrage](#installation-et-démarrage)
3. [L'écran et les listes](#lécran-et-les-listes)
4. [Clients](#clients)
5. [Catalogue](#catalogue)
6. [Devis](#devis)
7. [Factures](#factures)
8. [Facture électronique et plateforme agréée](#facture-électronique-et-plateforme-agréée)
9. [Suivi entrées-sorties](#suivi-entrées-sorties)
10. [Rentabilité des chantiers](#rentabilité-des-chantiers)
11. [Plans électriques (module Électricien)](#plans-électriques-module-électricien)
    - [Démarrer un plan](#démarrer-un-plan)
    - [Sur le terrain : la version autonome](#sur-le-terrain--la-version-autonome)
    - [Mode tablette](#mode-tablette)
    - [Murs, pièces, portes et fenêtres](#murs-pièces-portes-et-fenêtres)
    - [Main levée (au doigt ou à la souris)](#main-levée-au-doigt-ou-à-la-souris)
    - [Symboles et appareils](#symboles-et-appareils)
    - [Sanitaires, mobilier et volumes de salle d'eau](#sanitaires-mobilier-et-volumes-de-salle-deau)
    - [Liaisons et textes](#liaisons-et-textes)
    - [Choisir, déplacer, modifier](#choisir-déplacer-modifier)
    - [Circuits](#circuits)
    - [Gaines (plan de pieuvre)](#gaines-plan-de-pieuvre)
    - [Moulures et goulottes](#moulures-et-goulottes)
    - [Longueurs et registre des gaines et moulures](#longueurs-et-registre-des-gaines-et-moulures)
    - [Plan → devis](#plan--devis)
    - [Plan → tableau électrique](#plan--tableau-électrique)
    - [Niveaux, armoires et calques](#niveaux-armoires-et-calques)
    - [Aides à la pose](#aides-à-la-pose)
    - [Affichage et options](#affichage-et-options)
    - [Fond de plan et croquis photographié](#fond-de-plan-et-croquis-photographié)
    - [Imprimer un plan](#imprimer-un-plan)
    - [Étude d'éclairement](#étude-déclairement)
    - [Tableaux électriques (BÊTA)](#tableaux-électriques-bêta)
    - [Schémas interphone / portail (ALPHA)](#schémas-interphone--portail-alpha)
12. [Suivi des interventions (module, BÊTA)](#suivi-des-interventions-module-bêta)
13. [Correcteur d'orthographe et de grammaire](#correcteur-dorthographe-et-de-grammaire)
14. [Paramètres](#paramètres)
15. [Reprise depuis Batifree](#reprise-depuis-batifree)
16. [Extension Firefox Import Prix DF artisan](#extension-firefox-import-prix-df-artisan)
17. [Données, sauvegardes et sécurité](#données-sauvegardes-et-sécurité)
18. [Raccourcis clavier](#raccourcis-clavier)
19. [En cas de problème](#en-cas-de-problème)

---

## Toutes les fonctionnalités en bref

**Devis**
- Devis en lots (5 niveaux), ouvrages composés (main d'œuvre, fournitures, sous-traitance, sous-ouvrages), lignes libres et textes.
- Ajout depuis le catalogue (ouvrages, articles, lots, textes), composition modifiable pour le devis seul, prix calculé ou figé 🔒.
- Options (non comptées dans le total), quantité d'un lot (logements identiques, lot non compté).
- TVA ligne par ligne (20 / 10 / 5,5 / 0 %), autoliquidation, mention et feuille d'information TVA réduite, avertissements de cohérence.
- Postes (+/-) : remises, plus-values, frais, arrondi vers le bas.
- Conclusions types et échéancier d'acomptes calculé ; champs automatiques `{{...}}`.
- Onglet Analyse (ventilation du prix, marge, taux horaire prévu et réel, graphiques) et onglet Achats (matériel par fournisseur, feuille de commande).
- Aperçu fidèle, PDF direct, version sans prix pour le chantier, duplication, états (brouillon, envoyé, accepté, refusé, annulé).
- Raccourcis clavier complets, annuler / rétablir, enregistrement automatique, correcteur d'orthographe.

**Factures**
- Facture d'acompte, de situation (avancement), de solde ou totale depuis un devis ; facture sans devis (dépannage).
- Validation avec numéro définitif, contrôle des mentions obligatoires ; facture validée non modifiable, correction par avoir.
- Règlements partiels, n° de chèque, tampon « PAYÉE », reste dû, retards.
- Factur-X EN 16931 (PDF/A-3 + XML) ; envoi à la plateforme agréée par e-mail, par l'API SUPER PDP ou par l'API standard AFNOR (non testée), suivi des statuts, factures reçues.

**Clients et catalogue**
- Fiches clients (particuliers et professionnels, SIREN / TVA calculée), contacts et adresses de chantier, ville d'après le code postal.
- Catalogue : articles (prix d'achat, coefficient, fournisseur, EAN), ouvrages, lots, textes, taux de main d'œuvre, familles en arbre.
- Historique des prix d'un article (histogramme), prix appliqués d'un ouvrage dans les devis.
- Mise à jour des prix depuis les sites des fournisseurs avec l'extension Firefox.

**Suivi entrées-sorties (BÊTA)**
- Lecture automatique des factures PDF (et Factur-X) du dossier des factures, rangement par mois.
- Tableaux mensuels type Excel, synthèse annuelle, comparaison des années, TVA, bénéfice.
- Relevés bancaires (Excel ou PDF), rapprochement automatique, salaires et TVA, lignes récurrentes.

**Rentabilité des chantiers (BÊTA)**
- Une ligne par chantier remplie depuis le devis ou la facture, temps passé, taux horaire réel, colonnes et formules personnalisables.

**Plans électriques (module Électricien, BÊTA)**
- Murs, portes, fenêtres, pièces (surface en m²), 45 symboles NF C 15-100 et repères, liaisons, circuits avec alertes.
- Fond de plan importé (image ou PDF), impression A4 / A3 / A3 en 2 feuilles A4 à l'échelle, liste du matériel par pièce.
- Étude d'éclairement : disposition des spots d'une pièce, lux au sol, rapport imprimable.
- Schémas interphone / portail : synoptique et multifilaire, câbles et longueurs, alertes, nomenclature.
- Plans de pieuvre : gaines, fils en couleur, sections, diamètres (règle du tiers), gaines nommées A, B, C…
- Moulures et goulottes collées aux murs (tour de pièce, passage au-dessus des portes, combles), métré avec les angles,
  registre des gaines et moulures imprimable.
- Main levée au doigt (murs, portes, symboles, gaines, notes), roue des symboles réglable, mode tablette droitier ou
  gaucher, version autonome pour le terrain (fichier à importer au retour).
- Sanitaires et mobilier (hors matériel et devis), volumes de salle d'eau, commande en tête de lit.
- Plan → devis (ouvrages par appareil ou par ensemble, encastré ou sous moulure), plan → tableau électrique.
- Tableaux électriques : étiquettes à l'échelle, schéma unifilaire, synoptique et nomenclature ; remplis d'après les
  circuits d'un plan (bouton « → Tableau ») ; import et export au format Tiquettes (.json).

**Suivi des interventions (module, BÊTA)**
- Un problème d'installation (interphone, portail…), rattaché à un client et à l'un de ses contacts (une résidence…), avec sa chronologie : demandes du client (appel, SMS, mail) et passages.
- Retours visibles (le client rappelle pour le même problème), temps passé, garantie ou offert, lien facultatif avec un devis ou une facture.
- Rapport imprimable (PDF) par problème ou pour la liste affichée.

**Paramètres et outils**
- Mise en page des documents à la souris (éditeur), modèles, mentions, polices, couleurs.
- Profils (plusieurs entreprises + profil d'essai), mot de passe et chiffrement des copies, sauvegardes automatiques, restauration.
- Reprise complète depuis Batifree (entreprise, clients, catalogue, ouvrages, devis, factures).
- Export de toutes les données en Excel, mises à jour du logiciel, thème de couleur.

---

## Installation et démarrage

- Dézippez le dossier, puis double-cliquez sur **`installer.bat`**. Il propose le dossier d'installation (celui de
  l'installation précédente, sinon `C:\Program Files\DF artisan`) et crée le raccourci **DF artisan** sur le Bureau, et un dossier **DF artisan** dans le menu Démarrer (avec
  « Désinstaller DF artisan »).
- Le raccourci ouvre DF artisan dans Firefox. **Sa propre fenêtre**, comme un vrai logiciel (sans onglets ni barre
  d'adresse, la barre des tâches de Windows reste visible, avec l'icône de DF artisan) : cochez Paramètres > Général > Ouverture de DF
  artisan > « Ouvrir DF artisan dans sa propre fenêtre » (Microsoft Edge en mode application), puis relancez. Edge y tourne avec un profil à part : ses extensions
  ne s'y appliquent pas, et ni son historique ni ses mots de passe ne sont touchés. Tout tourne sur le PC : rien ne part sur Internet (sauf l'envoi des
  factures à la plateforme agréée, si vous l'activez).
- **Quitter** (en bas de la colonne de gauche) arrête le logiciel. Fermer l'onglet l'arrête aussi (option).
  Tout est enregistré au fur et à mesure.
- Python manquant : `installer.bat` le télécharge et l'installe tout seul (internet nécessaire une fois). La
  **version autonome** (zip « …-autonome ») contient déjà son Python : rien à télécharger.
- Une nouvelle version s'installe en relançant `installer.bat` depuis le nouveau zip, ou depuis
  **Paramètres > Général > Mises à jour** : vos données ne sont jamais touchées.
- **Linux** : `sh installer.sh` dans un terminal (menu des applications et Bureau). Il propose d'installer
  **Chromium** : on utilise DF artisan avec son navigateur habituel, Chromium sert seulement en arrière-plan à générer les
  PDF (indispensable pour les factures électroniques) ; désinstaller par clic droit sur
  DF artisan dans le menu, ou `sh desinstaller.sh`. La reprise Batifree ne marche que sous Windows.
- **Désinstaller** : Paramètres de Windows > Applications > Applications installées > **DF artisan**, ou
  `desinstaller.bat` dans le dossier d'installation. Il demande si vos données sont gardées (conseillé) ou effacées.
- **Profil d'essai** : des données fictives pour découvrir le logiciel sans toucher aux vraies (choix du profil en
  bas de la colonne de gauche).

## L'écran et les listes

- Colonne de gauche : **Devis**, **Factures**, **Clients**, **Catalogue**, **Suivi entrées-sorties**, **Rentabilité des
  chantiers**, **Paramètres** ; un **+** en face de Devis, Factures, Clients et Catalogue pour en créer un (ce qu'il fait
  s'affiche au survol). En bas : **📖 Documentation** (s'ouvre dans un nouvel onglet ;
  bulle **?** quand la colonne est repliée), puis « Réduire » (replie la colonne) et « Quitter ». **Colonne repliée** :
  les menus restent en **icônes** (nom au survol) tant qu'il y a la place ; quand la colonne porte les outils du plan
  (mode tablette), ou si la place manque, le bouton **☰** les ouvre en liste.
- **Tablette** : une fenêtre qui s'ouvre ne met plus le curseur dans sa première case (le clavier ne cache plus la
  fenêtre) ; une question à taper tout de suite (cote, nom…) garde son curseur. Un appui qui ouvre une fenêtre ne la
  referme plus aussitôt.
- **⛶ Plein écran** (sur tablette seulement — écran tactile ou appareil connecté au PC — en bas de la colonne de gauche ; sur le PC : touche F11) : cache les barres
  du navigateur ; encore un clic, ou Échap, pour revenir (même chose que la touche F11).
- **📶 Tablette : accès fermé / ouvert** (en bas, sur le PC seulement) : ouvre ou ferme l'accès à DF artisan depuis
  une tablette ou un téléphone du même Wi-Fi. La fenêtre donne un **QR code** à viser avec l'appareil photo de la
  tablette, et l'adresse à taper (ex.
  `http://192.168.1.20:8765/`). Chaque adresse indique sa connexion : **📶 Wi-Fi** ou **🔌 Câble réseau (RJ45)** ;
  la tablette passe par le Wi-Fi de la box, et le PC peut y être relié par l'un ou l'autre. L'accès se referme à chaque démarrage de DF artisan. Si un mot de passe DF artisan
  existe, la tablette doit le donner ; sinon, n'importe quel appareil du réseau peut entrer tant que l'accès est
  ouvert : ouvrez-le le temps de vous en servir, chez vous (jamais sur un Wi-Fi public : la connexion n'est pas
  chiffrée). Depuis la tablette, ce qui agit sur le PC lui-même n'est pas possible (fenêtres de choix de fichier,
  ouverture de fichiers, Quitter, sécurité, profils, installations). Au premier essai, Windows peut demander
  d'autoriser Python dans son pare-feu : acceptez pour les réseaux privés.
- Module Électricien activé : éclair **⚡** à côté de « DF artisan » ; un clic ouvre ses modules, une ligne chacun avec
  son icône (Plans d'implantation, Tableaux électriques, Études d'éclairement) et un **+** au bout pour en créer un
  nouveau. Option (Paramètres > Général > Module électricien) : ces modules aussi dans la colonne de gauche, à la
  suite des autres menus, entre deux traits, chacun avec son **+**.
- Chaque liste : recherche en haut (croix pour l'effacer), filtres, tri par clic sur un titre de colonne.
- **Clic droit sur les titres** : choisir les colonnes affichées et leur ordre (gardé). Largeur d'une colonne : glisser
  le bord de son titre ; double-clic : largeur automatique.
- Liste des devis et des factures : couleurs par état, état modifiable directement dans la liste, période (exercice
  comptable), clic droit pour les actions (facturer, dupliquer, supprimer…).
- Plusieurs onglets ouverts : une fiche modifiée entre-temps dans un autre onglet n'est jamais écrasée (un message
  demande de recharger la page).

## Clients

- **+** (colonne de gauche, en face de « Clients ») ou, dans un devis, tapez le nom : « Créer le client » apparaît s'il n'existe pas.
- Particulier ou professionnel ; pour un professionnel, le n° de TVA se calcule depuis le SIREN (ou le SIRET).
  Les champs obligatoires sur les factures sont marqués *.
- Ville remplie depuis le code postal (base officielle de La Poste fournie).
- **🗺 Itinéraire** (à côté de l'adresse, aussi dans les devis et les factures) : itinéraire depuis l'adresse de
  l'entreprise, dans un nouvel onglet, avec **Google Maps** ou **OpenStreetMap** au choix dans **Paramètres > Réglages >
  Itinéraires et cartes** (ou « Demander à chaque fois » : un menu propose aussi de voir l'adresse sur la carte). Dans un devis, l'adresse du chantier si elle est remplie, sinon celle du client.
- **Contacts et adresses** (interlocuteurs, résidences, chantiers) : choisis ensuite dans les devis.
- La fiche montre les devis et factures du client (et ceux de Batifree repris), ainsi que ses plans.
- Code client donné automatiquement (date de création, comme Batifree).
- **Importer des contacts…** (liste des clients) : fichier **.vcf** (vCard) ou **.csv** exporté de Google Contacts
  (« Exporter » > vCard ou Google CSV), d'Outlook (Fichier > Ouvrir et exporter > Exporter, CSV) ou d'un téléphone.
  Un tableau montre chaque contact : **Nouveau client**, ou client déjà présent (reconnu par e-mail, téléphone ou nom)
  dont seuls les champs **vides** seront remplis. Décochez ce que vous ne voulez pas importer.
- **Exporter ▾** : tous les clients en vCard (.vcf : Google Contacts, Outlook, téléphone) ou en CSV Google Contacts.
  Dans Google Contacts : « Importer », puis choisir le fichier téléchargé.

## Catalogue

Onglets : **Articles**, **Ouvrages**, **Lots**, **Textes**, **Documents** (documents libres ; nom de l'onglet à changer dans Paramètres > Réglages), **Main d'œuvre**.

- **Articles** : référence, désignation (gras, puces), prix d'achat, coefficient, prix de vente, unité, fournisseur,
  famille, EAN, date de mise à jour du prix ; articles archivés (cachés, jamais effacés).
- **Ouvrages** : prestations composées de fournitures, de main d'œuvre (heures et taux), d'autres achats et de
  sous-ouvrages. Prix calculé (déboursé × frais généraux × bénéfice) ou imposé ; temps et montant matériel calculés.
  - **▸** déplie un sous-ouvrage pour le modifier sur place ; **✎** ouvre sa fiche ou celle d'un article.
  - **Réf.** : ajout d'une fourniture en tapant sa référence ; **↑ ↓** pour l'ordre.
  - **Tarif validé le** et **Prix appliqués dans les devis** (devis acceptés où il a servi).
- **Lots** : un titre et ses lignes, insérés d'un coup dans un devis.
- **Textes** : modèles de texte proposés par **+ Texte** dans l'étude.
- **Documents** : **documents libres** — (fonction désactivable dans Paramètres > Réglages, sans perdre les modèles
  faits ; une autre case affiche ou non le bouton **📄 Document…** des fiches devis et factures) attestations (mise en sécurité, consignation…), formulaires de maintenance,
  courriers… sur un modèle entièrement libre, rempli automatiquement avec le client, le devis ou la facture.
  - **+ Nouveau document** ou **✎ Modifier** : l'éditeur de personnalisation (comme pour les devis), en mode libre :
    **en-tête** et **pied de page** (logo, coordonnées de l'entreprise, adresse du client, mentions légales, zones de texte,
    traits, à placer à la souris) et **corps** entièrement libre (double-clic sur la feuille pour écrire ; gras, couleurs,
    tailles, alignement ; menu **Champ…** pour insérer `{{client_nom}}`, `{{client_adresse}}`, `{{numero}}`,
    `{{entreprise_dirigeant}}`, `{{date_jour}}`…). Pas de tableau imposé. Nom du document en haut à gauche, puis
    **Enregistrer**. Texte plus long qu'une page : il continue sur les pages suivantes, avec le même en-tête et le même pied.
  - **🖨 Imprimer…** (ou double-clic) : choisissez le **client** (recherche), et si besoin un **devis** et/ou une
    **facture** (ceux du client sont proposés). Les champs sont remplis avec la facture si elle est choisie, sinon le
    devis ; le client choisi l'emporte pour les champs client ; `{{devis_numero}}`, `{{devis_date}}`, `{{devis_objet}}`,
    `{{devis_total_ttc}}` donnent le devis même avec une facture. Puis **Aperçu / Imprimer** ou **Créer le PDF**
    (dossier des PDF des devis, sous-dossier « Documents »).
  - Aussi depuis un devis ou une facture (bouton **📄 Document…**) et depuis la fiche d'un client
    (**📄 Imprimer un document pour ce client…**).
- **Main d'œuvre** : taux horaires, taux par défaut, ordre (↑ ↓), ouvrages qui utilisent chaque taux.
- **Familles** en arbre (« Électricité > Tableaux ») : filtre par l'entonnoir du titre de la colonne Famille ; cases à
  cocher pour changer la famille de plusieurs lignes.
- **Historique des prix** d'un article (fiche de l'article) : histogramme de l'évolution du prix d'achat (mini, maxi,
  prix actuel), et le bouton qui liste les devis et factures où il a servi, anciens compris.
- **⟳ Batifree** : reprise des articles et des tâches de Batifree (voir [Reprise depuis Batifree](#reprise-depuis-batifree)).

## Devis

Un devis a quatre onglets : **Client et conclusion**, **Étude**, **Analyse** et **Achats**. Il s'enregistre tout seul
(« Enregistré ✓ » ; Ctrl+S force l'enregistrement).

### Client et conclusion

- Client (✎ fiche pour le modifier sans quitter le devis), interlocuteur, adresse de chantier différente (choisie parmi
  les adresses du client), objet, date, réf. libre, début des travaux et durée estimée, champs libres.
- **Introduction** et **conclusion** mises en forme (gras, italique, souligné, couleur, taille, alignement, puces).
- **Modèle de conclusion** (1 acompte, 2 acomptes, sans acompte, autoliquidation…) : remplit le texte, l'**échéancier**
  et l'autoliquidation. `{{echeancier}}` écrit les acomptes avec leurs montants ; le solde est ce qui reste.
- **Prix et mentions** : autoliquidation, **Mention TVA réduite** (encadré à signer, feuille d'information en dernière
  page), **Postes (+/-) / arrondi…** (remises, plus-values, frais, en montant ou en %, arrondi toujours vers le bas).
- **Affaires associées…** : devis liés (copies, devis d'origine), factures, plans.

### Étude

- **+ Depuis le catalogue** (filtre Ouvrages / Articles / Textes, familles), **+ Lot**, **+ Ouvrage**, **+ Ligne**,
  **+ Texte**, **+ Autre devis** ; les ajouts se placent sous la ligne choisie. La barre d'ajout reste visible en bas.
- **TVA des ajouts** : taux donné aux nouvelles lignes de ce devis.
- Lots sur 5 niveaux : **← →** pour sortir ou entrer dans un lot, déplacer, dupliquer, supprimer avec tout le contenu ;
  **▾ / ▸** pour replier ; **quantité d'un lot** (contenu compté plusieurs fois ; 0 = non compté).
- **▸** devant un ouvrage : sa **composition** (main d'œuvre en heures et minutes : 1h30, 1:30 ou 1,30 ; fournitures avec
  coefficient de marge ; autres achats) modifiable pour ce devis seulement. Ses éléments s'affichent **sous l'ouvrage,
  dans les colonnes de l'étude** (sans titres à part) : type en icône dans la colonne N° (✋ main d'œuvre, 📦
  fourniture, ⋯ autre ; clic pour le changer), Réf. (taux pour la main d'œuvre), Désignation, U, Qté, **Achat U**,
  **Coef**, P.U. HT (prix de vente), Total HT. Les colonnes **Achat U** et **Coef** sont toujours affichées : pour un
  article, son prix d'achat et son coefficient s'y tapent ; pour un ouvrage, son déboursé et son coefficient.
  Un trait marque la fin de la composition et de chaque sous-ouvrage. **+ Depuis le catalogue** (Alt+K, ou clic
  droit > Ajouter à la composition > Article ou ouvrage du catalogue…) : chercher des articles ou des ouvrages et les
  ajouter à la composition ; **+ Ouvrage** (Alt+U) : une ligne où taper la référence ou le nom d'un ouvrage du
  catalogue (Entrée ou choix dans la liste). Un ouvrage devient un **sous-ouvrage** (ex. pose de moulure 22×12 au m) : une ligne
  d'en-tête avec sa quantité, ses éléments en retrait dessous, **leurs quantités pour 1 unité** du sous-ouvrage
  (ex. 4 pointes /m) : on les ajuste là ; la quantité de l'en-tête (12 m -> 15 m) les multiplie toutes, le total
  de chaque élément est celui de la quantité réelle ;
  **▸ / ▾** replie ou montre ses éléments (replié à la réouverture du devis), **⇲** dégroupe (les éléments
  restent), **✕** retire le sous-ouvrage entier. Pareil dans les factures.
  Une fourniture se remplit aussi en tapant sa référence : **Entrée** prend la référence exacte (ou le seul
  résultat), sinon la liste s'ouvre sur le 1er (flèches, Entrée) ; **Tab** prend aussi la référence exacte ; le
  curseur passe ensuite à la quantité.
- **🔓 / 🔒** : prix calculé ou figé ; un prix tapé à la main devient « prix imposé » (**↺** pour revenir au calcul).
- **opt** : ligne ou lot en option (prix affiché, non compté) ; recliquer quand le client l'accepte.
- **✎** en bout de ligne : fiche de l'ouvrage ou de l'article ; **⤓ catalogue** : enregistrer la tâche comme ouvrage, ou la ligne libre comme article.
- **Toutes les lignes ▾** : changer la TVA de tout le devis, figer ou libérer tous les prix, marge sur toutes les
  fournitures, replier / ouvrir les lots.
- Clic droit : menu des actions de la ligne (déplacer dans un lot, dupliquer, option…). Annuler / rétablir (↶ ↷).
- **⇅ Déplacer vers…** (bout de ligne, ou clic droit) : la ligne, ou le lot avec tout son contenu, se met là où l'on
  clique ensuite dans l'étude (haut d'une ligne : au-dessus ; bas : au-dessous ; bas d'un lot ouvert : au début de ce
  lot), à n'importe quel niveau. **+ suivante** emporte aussi les éléments suivants du même niveau (plusieurs ouvrages
  d'un lot venu d'un plan, par exemple) ; Échap pour annuler. Plus rapide que les flèches dans une grande étude.
- **ABC** : correcteur d'orthographe et de grammaire (voir plus bas).
- Couleurs et police de l'étude réglables (Paramètres > Réglages > Devis).

### Analyse et Achats

- **Analyse** : ventilation du prix de vente (fournitures, marge sur fournitures, main d'œuvre, autres achats),
  heures, taux moyen, marge brute, **taux horaire prévu** et **réel** (marge brute ÷ temps d'intervention + temps « **Relevé et devis** » :
  relevé et réalisation du devis, un seul temps pour les deux — + **Trajets** : nombre × durée d'un aller-retour),
  en HT ou TTC, graphiques ; ces temps sont reliés au suivi de chantier (Rentabilité des chantiers).
- **Achats** : matériel regroupé par référence et par fournisseur, heures par taux ; prix d'achat corrigeables pour le
  devis ; colonnes du matériel **triables** (clic sur le titre) ; **Imprimer le récapitulatif** (colonnes « Qté en stock » et « Qté commandée »).

### Imprimer, PDF, suite du devis

- **Aperçu / Imprimer** : la page telle qu'imprimée (lots numérotés et sous-totaux, options, pagination « Page 1/3 »,
  titres de colonnes répétés). **PDF** crée le fichier directement (nom proposé, dernier dossier utilisé).
- **Version sans prix** : même devis sans prix, avec une colonne Notes pour le chantier.
- **Dupliquer** (nouveau numéro), états du devis, **Facturer ▾** (voir Factures), **Plan** (module Électricien).

## Factures

- Depuis un devis, **Facturer ▾** : **facture d'acompte** (montant ou %), **facture de situation** (avancement ligne
  par ligne ou en %, récapitulatif des situations précédentes), **facture de solde / totale** (acomptes et situations
  déduits). **+** en face de « Factures » : facture sans devis.
- Liste : toutes, normales, acomptes, situations, avoirs ; reste dû, échéance, retards, état du paiement.
- **Valider** : numéro définitif (suite FAC… sans trou, avoirs compris), contrôle des informations obligatoires et
  avertissements de cohérence TVA réduite. Une facture validée ne se modifie plus : on la corrige par un **avoir**.
- **Supprimer la dernière facture validée** (Paramètres > Réglages > Factures), seulement la dernière, une à la fois.
- **Règlements…** : paiements partiels ou complets (mode, date, n° de chèque) ; la facture passe « Payée » et le tampon
  **PAYÉE** (date, mode) et la signature peuvent s'imprimer.
- **Devis d'origine** et **Affaires associées…** relient la facture au devis et aux autres factures.

## Facture électronique et plateforme agréée

- Chaque facture validée est un PDF **Factur-X, profil EN 16931** (PDF/A-3 avec le XML de la facture), conforme à la
  réforme de la facturation électronique.
- **Paramètres > Plateforme agréée** : envoi des factures et avoirs validés **par e-mail** (BÊTA) ou **par l'API
  SUPER PDP** (identifiant et secret chiffrés sur le PC, **Tester la connexion**).
- Sur une facture : **Envoyer**, **⟳ Statut** (étapes SUPER PDP et statuts officiels), **Contrôler (SUPER PDP)** (passe
  le PDF au validateur sans l'envoyer), statut « Encaissée » envoyé au règlement.
- Factures aux particuliers : déclarées (note B2C), non acheminées.
- **API standard AFNOR (XP Z12-013)** — ⚠ *non testée avec une vraie plateforme* : pour une plateforme agréée qui
  propose cette API (le standard français, le même pour toutes). Réglages donnés par la plateforme : adresse du « Flow
  Service », du « Directory Service » (annuaire, facultatif), du jeton OAuth2, identifiant et secret (« client
  credentials »), identifiant d'organisation s'il est demandé. **Tester la connexion**, **Chercher dans l'annuaire**
  (SIREN). Sur la facture : **Envoyer** (PDF Factur-X) et **⟳ Statut** (accusé de réception, puis dernier statut reçu :
  mise à disposition, approuvée, refusée, encaissée…). Pas encore fait par cette API : signaler « Encaissée », recevoir
  les factures fournisseurs. Écrite d'après les fichiers officiels publiés par le Forum National de la Facture
  Électronique (github.com/fnfempe/France_RFE, version 1.3.0).
- **Factures reçues (SUPER PDP)** : enregistrées en PDF dans votre dossier des factures fournisseurs (dossier du mois,
  nom de fichier réglable), puis lues par le Suivi entrées-sorties.

## Suivi entrées-sorties

*BÊTA.* Suivi des entrées et sorties d'argent de l'entreprise, mois par mois : un outil de **gestion** pour savoir
où on en est, **pas une comptabilité** (il ne remplace ni le comptable ni la comptabilité légale). Ses calculs
(bénéfice, marchandises, marge brute…) sont des repères simples, modifiables dans ⚙ Paramètres > Formules.

### Organisation du dossier des factures

Pour que l'analyse reconnaisse chaque PDF (facture client, facture fournisseur ou relevé) et crée sa ligne dans le bon mois du suivi, organisez le dossier ainsi. Ce sont surtout les **noms des dossiers** qui comptent ;
les fichiers ne sont jamais renommés, déplacés ni modifiés.

```
Factures\                                      ← dossier choisi dans ⚙ Paramètres du suivi  
├── 2025-2026 - Facture client et fournisseur\ ← un dossier par exercice (ou « 2026 - … » en année civile)
│   ├── Facture client\
│   ├── Facture fournisseur\
│   │   ├── 10 Octobre 2025\                   ← facultatif : un dossier par mois
│   │   ├── 11 Novembre 2025\
│   │   └── …
│   ├── Relevé bancaire\                       ← relevés PDF, ou téléchargements Excel / CSV de la banque
│   └── Remise de chèques\                     ← ignoré (justificatifs seulement)
└── 2026-2027 - Facture client et fournisseur\
    └── … (mêmes sous-dossiers)
```

- **Dossier d'exercice** : un dossier par exercice comptable, selon l'option **Début de l'exercice comptable**
  (⚙ Paramètres du suivi, demandée aussi au démarrage du suivi) :
  - exercice sur l'**année civile** (début en janvier) : le nom contient l'année, `2026 - Facture client et fournisseur` ;
  - exercice **à cheval** sur deux années (début en octobre, en avril…) : le nom contient les deux années qui se suivent,
    `2026-2027 - Facture client et fournisseur` (exercice qui commence en 2026).

  Le reste du nom est libre. Une facture va dans l'exercice de sa date (avec un début en octobre, une facture d'octobre
  2026 va dans `2026-2027`). On peut aussi choisir directement un dossier d'exercice comme dossier des factures.
- **Factures clients / fournisseurs** : c'est le mot **client** ou **fournisseur** dans le nom d'un dossier (ou d'un
  sous-dossier) qui donne le sens. Un dossier dont le nom contient les deux mots ne compte pas. Sans ce mot, le sens est
  deviné d'après le contenu (signalé en jaune).
- **Relevés bancaires** : tout fichier dont le dossier (ou le nom du fichier) contient **relevé** (avec ou sans accent)
  est lu comme un relevé (PDF, `.xlsx`, `.xlsm`, `.csv`) et va dans l'onglet Banque.
- **Ignorés** : tout fichier dont le dossier (ou le nom du fichier) contient **remise** (bordereaux de remise de
  chèques) : évitez donc ce mot dans le nom d'une facture ; et les fichiers qui ne sont ni des PDF ni des fichiers de
  banque.
- **Dossiers de mois** (facultatifs) : un nom avec le mois en toutes lettres (« 11 Novembre 2026 », « novembre »…).
  Une facture rangée dans le dossier d'un autre mois ou d'un autre exercice que sa date est signalée en jaune.
- **Tout autre PDF** sous un dossier d'exercice est lu comme une facture.
- **Nom des fichiers** (facultatif, mais il aide quand le PDF est mal lisible, par exemple une photo) :
  `AAAA-MM-JJ - Fournisseur - objet.pdf` ou `Facture 213 - Client - objet.pdf`. La date du nom sert aussi à
  l'analyse rapide des derniers mois. « Avoir » dans le nom marque un avoir.
- **Factures électroniques (Factur-X)** : lues directement par leur fichier XML (aucune valeur douteuse).
- **Factures reçues de SUPER PDP** : rangées toutes seules dans `Facture fournisseur` de l'exercice (et dans le dossier
  du mois s'il y en a), avec le nom réglé dans Paramètres > Plateforme agréée.
- Un fichier déplacé ou renommé n'est pas compté deux fois (il est reconnu par son contenu).

### Utilisation

- **Analyser le dossier des factures** (dossier organisé comme ci-dessus) lit chaque PDF (Factur-X d'abord, sinon le texte) : tiers, n°, date,
  HT, TVA, TTC, taux, autoliquidation. Les valeurs douteuses sont en jaune ; les fichiers ne sont jamais modifiés.
  Le logiciel apprend de vos corrections (noms, natures, alias). **Rechercher une facture** dans tout le dossier.
- Les factures faites dans DF artisan arrivent seules, avec leurs règlements ; taper un n° de facture complète la ligne.
- **Mois** : tableau type Excel (saisie semi-automatique, listes ▾, Entrée pour ouvrir une case, Ctrl+Z, zoom,
  largeur des colonnes, clic droit), synthèse du mois à droite ; **⌨ Raccourcis**.
- Les **fenêtres** (formule, détail, paramètres…) se **déplacent** en les tirant par leur barre de titre, pour voir le
  tableau derrière ; le fond s'éclaircit. Partout dans DF artisan.
- **Commentaires** (mois et synthèse annuelle), comme sur Excel : clic droit > **Ajouter un commentaire…** ; un
  triangle rouge marque la case, le texte s'affiche au survol de la souris ; vide = commentaire supprimé. Dans un mois,
  le commentaire suit sa ligne.
- **Associer un même PDF à ces lignes…** : une facture payée en plusieurs prélèvements garde son PDF sur chaque ligne.
- **Synthèse annuelle** (chiffre d'affaires, marchandises, frais, cotisations, bénéfice, TVA) et **Comparaison des
  années**. Ligne **Moyenne à atteindre** : tapez un montant dans n'importe quelle colonne (bénéfice HT, CA HT, marge
  brute…) ; vide = aucune. La moyenne de la colonne passe en vert quand elle l'atteint, en rouge sinon (CA, marge,
  bénéfice, trésorerie). Celle du bénéfice est aussi dans ⚙ Paramètres. Reprises dans l'export Excel. Clic droit
  (sur l'en-tête ou sur une case) > **Renommer la colonne…** : nouvel en-tête pour l'exercice affiché et les suivants (jusqu'à un prochain changement) ;
  les exercices d'avant gardent le leur ; vide = nom d'origine.
- **Banque** : import du relevé (Excel ou PDF), contrôle des totaux (**Saisir les totaux…**), rapprochement automatique,
  **Choisir les factures…** (plusieurs factures pour une opération, plusieurs opérations pour une facture, tri,
  recherche), **Salaire, TVA…** (salaire versé, paiement ou remboursement de TVA), règles pour les relevés suivants ;
  un paiement client trouvé sur le relevé est reporté dans la facture.
- **Listes** : natures, fournisseurs, règles du relevé, **lignes récurrentes** (créées chaque mois).
- **⚙ Paramètres** : dossier des factures, formules de calcul, reprise de l'ancien logiciel ou d'un fichier Excel.
- **Exporter** en Excel.

## Rentabilité des chantiers

*BÊTA.* Une ligne par chantier : tapez le n° du devis ou de la facture, la ligne se remplit (client, date, matériel,
montant, temps estimé). Le **temps passé** (intervention), le **temps pour faire le devis** et le **trajet** se
saisissent une seule fois : chacun est relié, dans les deux sens, à sa case de l'onglet Analyse du devis (Temps passé,
Relevé et devis, Trajets — dans le devis, le nombre de trajets est gardé, la durée d'un aller-retour suit). Le
« temps total » reste un calcul du tableau. Une ligne faite avant la 0.68.14 ne se remplit pas toute seule : elle suit
seulement quand vous la modifiez, ou quand vous changez un de ces temps dans le devis.
Taux horaire réel, manque à gagner, dégradé de couleurs (seuils réglables).
**Colonnes et formules…** : renommer, cacher, réordonner, écrire ses formules (SI, ARRONDI, SOMME…), format et couleurs.

## Plans électriques (module Électricien)

*BÊTA.* Dessiner le plan d'un logement, y poser l'appareillage, faire les circuits, le plan de pieuvre (gaines,
moulures, goulottes et leurs fils), puis passer au devis et au tableau électrique. Le plan s'enregistre tout seul.

### Démarrer un plan

- À activer dans **Paramètres > Général > Module électricien** (cases « plans » et « étude d'éclairement »).
- Éclair **⚡** à côté de « DF artisan » > **Plans d'implantation** : le **+** au bout de la ligne, ou **+ Nouveau plan**
  dans la liste, demande tout de suite le client (à taper), le devis et l'adresse (choisie parmi celles du client et de
  ses contacts).
- Les plans d'un client sont dans sa fiche (« Documents associés », onglet Plans). Ceux d'un devis (plans, études
  d'éclairement, tableaux) sont dans **Affaires associées…** du devis et de ses factures : un clic les ouvre. Un petit éclair gris à côté du bouton signale qu'il y en a (au survol : « Contient un plan… »).
- **? Aide** (en haut du plan) : le mode d'emploi, en trois onglets : **✋ Tablette** (au doigt) et **⌨ Clavier et
  souris**, les outils dans le même ordre, chacun avec ses astuces ; **Plan et réglages** (circuits, niveaux, fond de
  plan, impression…), avec une **case de recherche** sur les trois onglets. L'onglet s'ouvre d'après le mode (tablette ou non), puis le dernier choisi. Chaque outil a sa
  lettre au clavier, affichée sur son bouton.

### Sur le terrain : la version autonome

« Plans électriques », la page web du module de plans, s'ouvre sur la tablette par Internet ou s'installe comme une
application.
- **Nouvelle version mise en ligne** : un bandeau « 🔄 Une nouvelle version des plans est disponible » apparaît en haut
  (vérifié à l'ouverture, toutes les 30 minutes et au retour sur la page) ; **Recharger la page** prend la nouvelle
  version, après la fin de l'enregistrement en cours : plans et options sont gardés (ils sont dans le navigateur).
- **🎬 Vidéos** (colonne bleue) : vidéos d'explication, chacune avec son titre, son explication et un bouton
  « ▶ Regarder la vidéo ». La liste se règle dans le fichier `videos.md` de la page (titre « ## », explication,
  lien YouTube ou fichier du dossier `videos/`) ; sans vidéo, le bouton n'apparaît pas.
- **📋 Nouveautés** (bas de la colonne bleue) : correctifs, ajouts et modifications des dernières versions ; un point
  orange tant que celles de la nouvelle version n'ont pas été lues.
- **💾 Exporter pour la tablette…** (liste des plans) : cochez les plans à emporter ; le fichier `.plans.json` contient
  aussi vos options des plans, vos symboles importés et vos ensembles. Sur la tablette : **📂 Ouvrir un fichier de plans**.
- Au retour : sur la tablette **💾 Enregistrer mes plans (fichier)**, puis ici **📂 Importer un fichier de plans…**. La
  fenêtre dit, pour chaque plan, ce qui va se passer :
  - **met à jour** le plan d'origine (plan exporté d'ici, pas changé ici depuis) ;
  - **en copie** « (tablette) » si le plan a aussi changé ici entre-temps : rien n'est écrasé, comparez les deux ;
  - **nouveau plan** pour un plan fait sur le terrain (à rattacher ensuite à un client ou à un devis) ; aux imports
    suivants, il est mis à jour ;
  - **déjà à jour** : rien à faire (un même fichier peut être importé deux fois sans dégât).
- **Rappel d'enregistrement** : les plans restent dans le navigateur de l'appareil ; s'ils n'ont pas été enregistrés
  en fichier depuis un moment (15 min par défaut, réglable ou désactivable), un bouton ⚠ apparaît à côté de
  « + Nouveau plan » et un **!** rouge sur la disquette 💾 de la barre du plan. Une mise à jour de la page n'efface
  jamais les plans.
- **📲 Installer l'application** : icône sur l'écran d'accueil ou le bureau, plein écran, hors connexion (sinon, la
  marche à suivre pour le navigateur). **⛶ Plein écran** et **« Réduire »** (la colonne bleue ; « » » la remet) sont
  dans la colonne bleue. Si l'auteur les a mis en ligne : **✍ Mot de l'auteur** et le café ☕ en haut à droite
  (soutien du projet).
- Ouvrir un plan ou déplacer la vue ne compte pas comme une modification. La version autonome n'a ni clients, ni
  devis, ni tableaux : le passage au devis et aux tableaux se fait ici, après l'import.
- La version en ligne rappelle qu'elle est **issue de DF artisan et en cours de développement** (erreurs possibles),
  avec un lien pour **signaler un bug** sur la page GitHub qui la publie. Ses **alertes NF C 15-100 sont coupées au
  départ** (⚙ Options > Circuits pour les activer : une aide pour électricien averti, qui ne remplace pas la norme).
  Même licence que DF artisan (LICENCE.txt) : gratuite, modifiable, utilisable pour son activité professionnelle ;
  le module lui-même ne peut pas être vendu, même modifié, ni proposé comme service en ligne payant (SaaS).

### Mode tablette

**✋ Tablette** (en haut du plan) : mode tablette, au doigt. Sur un écran tactile, il s'active tout seul ; le choix
est retenu sur chaque appareil. Tablette tenue à l'horizontale, l'écran est organisé pour laisser le plus de place au plan :

- **Barre tactile** (une ligne en bas du dessin, à la place du clavier et du clic droit) : ↶ ↷, **✋ Déplacer**
  (un doigt fait glisser la vue ; deux doigts déplacent et zoomment toujours), **⇧ Maj** (comme la touche Maj : sélection de
  plusieurs objets ; outil Mur : **angle libre**, le mur peut pencher ; outil Pièce : contour point par point), **✓ Terminer** (fin de la pièce ou de la suite de murs), **⟳ Pivoter**,
  **🗑 Supprimer**, **Échap**, **＋ / －** (zoom). Quand le plan est étroit, seuls les pictogrammes restent (appui long :
  le nom du bouton). Le plein écran est le bouton **⛶** de la colonne de gauche.
- **Droitier ou gaucher** (menu **☰** : « Boutons à droite (droitier) » / « Boutons à gauche (gaucher) ») : en droitier,
  la colonne bleue du menu et les boutons d'outils passent à droite (repliée, la colonne bleue les contient, à droite de
  l'écran) ; la liste des symboles reste à gauche et le panneau des circuits à droite, sous la main. Le choix est retenu sur
  chaque appareil ; il ne joue qu'en mode tablette (les autres pages gardent la colonne bleue à gauche).
- **Outils en colonne d'icônes** : dans la colonne bleue quand elle est repliée (« Réduire »), sinon à côté
  du plan. Les icônes rapetissent pour toutes tenir dans la hauteur de l'écran ; l'outil en cours est entouré de jaune.
  **◧** (en haut) affiche ou cache la liste des symboles, **◨** (en bas) le panneau de droite.
- **Poignée bleue sur ce qu'on vient de poser** (gaine, liaison, appareil posé de la liste ou tracé à main levée),
  sans changer d'outil : la glisser courbe la gaine ou la liaison, ou déplace l'appareil ; toucher ailleurs continue
  avec l'outil (gaine suivante, appareil suivant…) et la poignée s'en va.
- **Pas de ligne d'aide** en bas du plan (elle parle surtout du clavier) : le bouton **?** donne l'aide complète.
- **Barre du haut sur une ligne** : **?** (aide) en rond bleu, **☰** pour Fond de plan, Options, Imprimer, Registre des
  gaines et moulures, Liste du matériel, Dupliquer et Supprimer ; ↶ ↷ sont dans la barre tactile, client / devis / adresse dans « Client, devis, adresse… ».
- **Niveau et Cotes** : en haut du panneau de droite, parties « Affichage » et « Cotes ».
- **Messages** (et barres « Reconnu… », « murs reconnus ») : en haut du plan, pour ne pas être cachés par la barre tactile.
- **Choisir et déplacer au doigt** : un appui près d'un appareil le choisit plutôt que le mur ou la pièce derrière.
  - L'appareil choisi a une **poignée ✥ décalée en dessous** (reliée par un pointillé, point bleu au centre de
    l'appareil) : glissez-la pour le déplacer en voyant où il va.
  - Un **carré** en haut à droite de l'appareil règle sa **taille** (glissez-le) ; elle se règle aussi dans le panneau
    de droite (en %). Un appareil contre un mur (tableau…) **reste collé au mur** en grandissant, sans le chevaucher.
  - Une **porte ou fenêtre** : un appui près d'elle la choisit (plutôt que le mur), sa poignée ✥ est à côté du mur :
    glissez-la, la porte glisse le long de son mur.
  - Un **mur** choisi a lui aussi sa poignée ✥ à côté : glissez-la, le mur glisse d'équerre et les murs reliés
    s'allongent ou raccourcissent ; il s'aimante sur l'alignement des autres murs (trait vert), au doigt comme à la
    souris ; ses deux bouts ont de gros ronds faciles à attraper pour les déplacer un par un.
- **Liaisons au doigt** : outil Liaison, appuyez sur un appareil et glissez jusqu'à l'autre (l'appareil le plus proche
  du doigt est pris), ou deux appuis comme à la souris ; ou ✍ Main levée en mode symboles, un trait d'un appareil à l'autre.
- **Dessin au doigt** : ✍ Main levée (murs, pièces, symboles, portes, liaisons) — voir ci-dessous.

Sur le PC, les boutons **◂** (avant Sélection) et **▸** (après Texte) de la barre d'outils replient de même la liste des
symboles et le panneau de droite.

### Murs, pièces, portes et fenêtres

- **M — Murs** : un clic à chaque angle, angles droits automatiques (Maj, ou **⇧ Maj** de la barre tactile : angle
  libre, mur penché ; aussi pour déplacer le bout d'un mur), aimantation aux extrémités et
  alignements, longueur tapée au clavier (ex. 3,45 puis Entrée), double-clic ou clic droit pour finir. Au doigt, la
  longueur exacte se tape ensuite dans le panneau du mur (le bouton « 📏 Longueur… » a été retiré).
  - **◠ Arrondi** (2e appui sur le bouton Mur, ou M de nouveau) : arrondir l'angle entre deux murs, ou relier deux
    murs parallèles par un arc.
    1. Touchez le 1er mur, puis le 2e : **n'importe où sur la moitié du mur du côté de l'arrondi** (pas besoin de viser
       le bout : c'est le bout le plus proche de l'endroit touché qui est pris). Le 1er mur touché passe en orange, avec
       un rond sur le bout choisi.
    2. Tapez le **rayon** (cm), puis Valider.
    - **Un angle** : le plus simple est de dessiner d'abord les murs d'équerre (un rectangle, par exemple), puis
      d'arrondir l'angle. Les deux murs sont raccourcis et raccordés par un arc de cercle tangent ; ils n'ont pas besoin
      de se toucher (ils sont prolongés jusqu'à leur angle). Rayon trop grand pour la longueur des murs : le maximum est indiqué.
    - **Deux murs parallèles** (bouts tournés du même côté, ex. une avancée en demi-cercle) : arc de l'un à l'autre.
      Rayon proposé : le demi-cercle (la moitié de l'écart) ; plus grand : arc plus plat. Le mur le plus court est
      prolongé pour que les deux bouts soient face à face.
    - Après : l'arc est fait de petits murs droits (pièces et appareils marchent comme ailleurs) ; sa cote : « R 1,50 m ».
      Un appui sur l'arrondi le choisit en entier : **rayon** à changer dans le panneau, ou **✕ Enlever l'arrondi**
      (les murs reviennent comme avant). Mauvais côté : ↶ et recommencez en touchant l'autre moitié du mur.
- **Deux murs choisis** (Maj+clic) : marqués **A** et **B** sur le plan ; s'ils se touchent par un bout, le panneau
  donne l'**angle** entre eux, à changer, et lequel tourne (« le mur B bouge » / « le mur A bouge », il garde sa
  longueur ; les murs reliés suivent). **⊾ Tout d'équerre (90°)** (plusieurs murs choisis) : chaque mur devient
  d'équerre avec le plus long d'entre eux, de proche en proche (les murs reliés suivent, les longueurs s'ajustent un peu).
- **E — Rectangle** : une pièce rectangulaire d'un coup : clic sur un angle puis sur l'angle opposé (ou glisser), ou
  dimensions tapées (ex. `4,5x3` puis Entrée). Les murs déjà dessinés ne sont pas doublés (pièce collée à une autre),
  et la pièce est créée avec son nom.
- **X — ⌫ Gomme** : appuyez sur une **note à main levée** et glissez : chaque note touchée s'efface (aussi avec le bouton **⌫** des formes de notes, en mode notes). Appuyez sur un mur (doigt ou souris) et glissez le long de lui : le morceau passe en rouge avec sa
  longueur. Au milieu d'un mur, il devient une **ouverture libre** (sans porte) : le mur reste entier pour le calcul,
  donc les deux pièces restent séparées (surfaces, éclairage). Jusqu'au bout d'un mur (près d'un bout, la gomme va
  jusqu'au bout), le mur est raccourci. Pour enlever vraiment un morceau au milieu (deux pièces qui n'en font plus
  qu'une) : ouverture libre choisie, bouton **Effacer vraiment ce morceau de mur** dans le panneau. ↶ pour annuler.
- **Portes coulissantes** (menu du bouton Porte, ou liste « Ouverture » du panneau) : **à galandage** (le vantail
  rentre dans la cloison : poche en pointillé) ou **en applique** (il glisse le long du mur, sur une face : rail en
  pointillé ; « ⇅ Sur l'autre face du mur », « ⇆ S'efface de l'autre côté »). Un appareil posé là où la porte s'efface
  est marqué **⚠ porte** (à galandage : les deux faces de la cloison ; en applique : la face du vantail).
- **P / F — Portes, ouvertures libres et fenêtres** : clic sur un mur ; le bouton Porte pose une **Porte** (icône : battant et arc, lettre P) ou une **ouverture Libre,
  sans porte** (icône : mur ouvert, lettre L) (un appui : le choix affiché ; un deuxième appui, outil déjà pris : menu pour changer) (ouverture qui garde les pièces séparées). Dans le panneau : type (porte, libre, fenêtre),
  largeur, sens d'ouverture et côté des charnières. Un clic à quelques millimètres du mur suffit, quel que soit le zoom.
  La **fenêtre** est dessinée comme sur un plan d'architecte : son cadre dans l'épaisseur du mur et le vitrage au milieu.
- **S — Pièces** : clic dans une pièce fermée, de n'importe quelle forme : nom et **surface en m²** (aux faces
  intérieures), mise à jour quand les murs bougent ; Maj+clic pour dessiner un contour à la main (sur tablette : bouton
  **⇧ Maj** de la barre du bas, un appui à chaque angle, puis **✓ Terminer**).
  Une pièce trouvée par clic **suit les murs** (agrandie ou réduite avec eux) ; une pièce au contour dessiné à la main
  garde son contour : bouton **Suivre les murs** dans le panneau pour qu'elle prenne celui des murs.
- **Fond de plan** (image, PDF ou photo d'un croquis) : voir « Fond de plan et croquis photographié » plus bas.

### Main levée (au doigt ou à la souris)

- **H — Main levée** : quatre modes, pour qu'un dessin ne soit pas pris pour un autre : **Murs, pièces et portes**,
  **Symboles électriques et liaisons**, **Gaines (pieuvre)** et **Notes libres**.
- L'icône montre le mode en cours (✍ murs, ⚡ symboles, ⌇ gaines, ✏ notes), avec une petite lettre orange dans le coin
  (M, S, G, N) : la lettre signale un outil à options. Un appui sur le bouton prend l'outil avec ce mode ; un
  **deuxième appui** (outil déjà pris) ouvre le menu pour changer de mode. La touche H passe d'un mode au suivant.
- **Murs** : dessinez d'un seul trait le tour d'une pièce : il devient des murs droits, même si le dessin n'est pas
  bien droit (carré, rectangle, pièce en L…), aimantés à la grille et aux murs voisins, puis la pièce avec son nom. Un
  trait non fermé donne un ou plusieurs murs.
  - Un petit **quart de cercle** (avec ou sans battant) tracé contre un mur donne une **porte** (bouton « Libre, sans
    porte » pour en faire une ouverture libre) ; « petit » se juge sur le plan ou à l'écran : pas besoin de zoomer.
  - Un **rectangle étroit tracé sur un mur** donne une **fenêtre** de la largeur du rectangle.
  - ↶ si le résultat ne convient pas.
- **Symboles** : un trait tiré d'un appareil à un autre crée une **liaison** ; un autre dessin (un ou plusieurs traits)
  est reconnu et remplacé par le **symbole électrique** le plus proche (DCL, interrupteur, prise…, tous les symboles de
  la liste). Tableau : **rectangle et ses deux diagonales**.
  - Un **rond (ou un rectangle, d'un seul trait) avec son abréviation** en majuscules dedans, lettres séparées, pose le
    **repère rond** correspondant (Repères : cercle + texte), ou un cercle avec ces lettres.
  - Par défaut : **PC** prise, **LL** lave-linge, **LV** lave-vaisselle, **SL** sèche-linge, **RAD** radiateur, **CE**
    chauffe-eau, **FOUR**, **MO** micro-ondes, **FR** ou **REF** réfrigérateur, **CONG** ou **CG** congélateur, **PL** ou
    **CUI** plaque / cuisinière, **VMC**, **TV**, **RJ** ou **RJ45**, **32A** cuisson, **SS** sèche-serviettes, **VR**
    volet roulant, **BAES**, **VE** ou **IRVE** borne de recharge, **DAAF**, **TGBT**, **TG**, **TAB** ou **TD** tableau.
  - La liste se change dans **⚙ Options > Abréviations lues à main levée** (ajouter, retirer, choisir le symbole de
    chacune ; lettres A à Z et chiffres 0 à 6).
  - Le dessin est lu 1 seconde après le dernier trait (réglable dans ⚙ Options, de 0,6 à 2 s).
  - Une barre (en bas du plan ; en haut sur tablette) propose les autres possibilités en boutons (un appui remplace le
    symbole), ✕ efface.
  - **Entourer d'un trait fermé** plusieurs appareillages les met en **bloc** (voir « Symboles et appareils »).
- **Gaines** : un trait de la boîte (ou du tableau, ou d'un appareil pour un repiquage) jusqu'à l'appareil trace la
  gaine en suivant le trait. Le mode symboles ne fait que des symboles et des liaisons (deux étapes différentes de la
  préparation).
- **Notes** : dessin libre gardé tel quel (flèches, entourages, mots, remarques de chantier), ou **trait droit** (╱),
  cercle, rectangle, flèche (boutons en haut du plan, à tirer d'un point à l'autre), dans la couleur choisie en haut du plan (rouge, bleu,
  vert, orange, violet, noir).
  - Toutes les notes sont sur le calque **Notes à main levée** : décochez-le pour les cacher à l'écran et à
    l'impression.
  - Une note se choisit avec Sélection (couleur changeable dans le panneau, glisser pour la déplacer, Suppr pour
    l'effacer).
  - **Effacer des notes** : bouton **⌫** à côté des formes (en haut du plan, en mode notes), ou outil **Gomme (X)** :
    glisser sur les notes, chaque note touchée s'efface en entier ; ↶ (Ctrl+Z) pour annuler.

### Symboles et appareils

- **Symboles** (liste de gauche ; **C** prise, **I** interrupteur, **D** DCL, **A** applique) : 45 symboles NF C 15-100
  (prises, commandes, éclairage, chauffage, électroménager, communication, divers) et des **repères** cercle + lettres
  (LL, LV, 32A, four, VMC, RJ45… ou texte libre).
  - Ils s'aimantent au mur le plus proche, le côté branchement contre le mur ; au plafond, ils se **centrent dans la
    pièce** ; ils ne s'alignent que sur les appareils de la même pièce, et contre un mur seulement le long du mur (deux
    appareils de tailles différentes restent chacun collé au mur). **R** pour tourner.
  - Les appareils collés à un mur y **restent collés** quand l'épaisseur du mur, leur taille ou la taille des symboles
    change.
  - La liste est rangée par **catégories repliables**, en mode tablette aussi (repliées au départ, clic sur le titre ; toutes ouvertes pendant
    une recherche ; l'état est gardé sur ce PC), avec une **case de recherche**. Catégories, symboles cachés et vos
    propres symboles : ⚙ Options > Symboles de la liste (voir « Affichage et options »).
- **Rectangle + texte libre…** (Divers) : un élément qui n'a pas de symbole (pompe, portail, spa…), texte de 12
  lettres au plus ; il se relie aux gaines et aux circuits comme un appareil, et compte dans le matériel par son texte.
- **Climatisation** (Chauffage) : **split intérieur** (au mur) et **groupe extérieur**.
- **Ligne directe / sortie de câble** (éclair) : le point se pose contre le mur, avec un texte facultatif au bout de la
  flèche (ex. « 32 A », « VMC »), modifiable dans le panneau.
- **Prise commandée** : pas de symbole à part ; une prise reliée par une liaison à un interrupteur (ou un poussoir…) est
  commandée (« Prise commandée » dans son panneau ; ses fils : retour, neutre, terre).
- **Prise haute** : case « Prise haute (H) » du panneau d'une prise : sa hauteur est écrite à côté (« H 1,10 ») ; 110 cm
  par défaut, réglable dans ⚙ Options > Devis et métrés > Hauteurs et réserves, ou pour cette prise (« Hauteur de
  pose »).
- **W — Roue des symboles** : clic là où poser l'appareil ; une roue s'ouvre autour du pointeur : **Prise**, **Lumière**,
  **Commande**, **Boîte**, **Appareils**, **Chauffage**, **Divers** (dont le cercle avec texte libre), **Liaison, gaine**
  (passer à l'outil Liaison, Gaine ou Texte).
  - Un clic pose le symbole principal ; au survol (au doigt : un appui), une 2e couronne propose les autres
    (va-et-vient, poussoir, applique, spot…). On reste dans l'outil pour le suivant, sans repasser par la liste. Clic à
    côté, Échap ou clic droit : fermer.
  - Au doigt, un simple appui suffit à l'ouvrir. En mode roue, un appui sur un **appareil déjà posé** le choisit et le
    **glisse** (la roue ne s'ouvre que dans le vide). En mode tablette, l'appareil qu'on vient de poser se **glisse
    aussitôt** (en le prenant lui-même ou par sa poignée ✥), sans avoir à le choisir.
  - Un appareil masqué dans ⚙ Options > Symboles de la liste est remplacé par son repère rond (lave-linge masqué : LL).
  - **À votre goût** : ⚙ Options > Dessin et symboles > **Roue des symboles…** : groupes à renommer, déplacer,
    supprimer, symboles à ajouter ou retirer, ★ celui du centre, « Remettre la roue d'origine ». Les **outils de
    tracé** (mur, rectangle, porte, ouverture libre, fenêtre, pièce, main levée, gomme, goulotte…) peuvent y être
    ajoutés, comme chaque mode de la main levée (murs, symboles électriques, gaines, notes) : liste « + ajouter un
    outil ou un symbole… », partie « Outils ». La fenêtre de réglage montre la roue telle qu'elle sera : seuls les
    symboles affichés sont proposés.
- **Blocs d'appareillages** (double prise, interrupteur + prise sur la même plaque…, sans limite de nombre) : choisir
  les appareillages (Maj+clic ou cadre), bouton **« ▭ Mettre en bloc »** du panneau ; ou, à main levée (mode symboles),
  **entourez-les d'un trait fermé** (le rectangle du symbole de bloc). Le bloc est entouré d'un rectangle
  noir (écran et impression) ; le matériel liste les blocs par composition (« 2 postes : Prise + Prise ») pour commander
  le bon support ; une gaine qui arrive sur un appareillage du bloc porte les fils de tous (même circuit : repiqués,
  rien en plus ; autre circuit : ses fils en plus). « Sortir du bloc », « Tout le bloc » dans le panneau.
- **Taille d'un appareil** : poignées carrées (coin : taille, côté : largeur, ex. un radiateur plus long), ou Taille % et
  Largeur % dans le panneau.

### Sanitaires, mobilier et volumes de salle d'eau

- **Sanitaires et mobilier** (famille de la liste de gauche) : douche, baignoire, WC, lavabo, évier, lit 1 et 2 places,
  pour voir l'usage de la pièce et placer l'appareillage. Posés **à leur taille réelle** contre le mur (douche 90×90,
  baignoire 170×70, lit 140×190…), dimensions en cm dans le panneau, R pour tourner ; dessinés en gris. Ils ne
  comptent **nulle part** : ni circuit, ni matériel, ni devis, ni tableau, ni gaine ou liaison. Calque à part
  (« Sanitaires et mobilier ») pour les cacher à l'impression.
  - **Volumes de salle d'eau** autour de la douche et de la baignoire (NF C 15-100, vus de dessus) : **V1** = le
    receveur ou la baignoire, **V2** = 60 cm autour, en pointillés bleus, limités à la pièce. Une prise, une commande, une
    boîte ou une prise RJ45/TV posée dedans (plus bas que 2,25 m) est marquée **⚠ V1** ou **⚠ V2** sur le plan, avec
    l'explication dans le panneau (permis en V2 : prise rasoir à transformateur, appareils de classe II adaptés). La
    hauteur réelle et les parois fixes ne sont pas prises en compte : à vérifier sur place. L'alerte se coupe avec les
    autres (⚙ Options > Circuits).
  - **Douche sans receveur** (à l'italienne) : décochez « Avec receveur » dans le panneau de la douche et choisissez
    l'**arrivée d'eau** (au milieu ou dans un coin, côté mur). Le **V1** devient un rond de **1,20 m** autour de
    l'arrivée d'eau (pomme fixe ou départ du flexible, point bleu), le **V2** 60 cm au-delà.
  - **Lit et éclairage** : « Circuit lumière… » place les commandes d'après leur **nombre** : toujours une à la
    porte ; avec un lit dans la pièce, la **2e en tête de lit** (du côté qui a le plus de place) et la **3e de l'autre
    côté du lit** ; les suivantes aux autres portes. Contre le mur de la tête, à 20 cm du lit. 2 commandes =
    va-et-vient, 3 ou plus = poussoirs.

### Liaisons et textes

- **L — Liaisons** : clic sur un appareil puis sur le suivant ; chaque liaison repart du dernier appareil, dans les
  deux sens, et le circuit passe à tout le groupe.
- **T — Textes** libres : taille, couleur, gras ; un clic sur un appareil crée un texte **attaché** qui le suit (ex.
  « 16 A », hauteur) ; ou Ctrl+clic sur un texte et un appareil, puis « Attacher ».
- Une liaison choisie a une poignée ronde pour la courber (lisibilité).
- **Double-clic** sur un appareil (ou **G**) : choisit tout son groupe de liaisons (interrupteur et lumières), sans les
  prises voisines.
- **Lien vers un autre niveau** : voir « Niveaux, armoires et calques ».

### Choisir, déplacer, modifier

- **Porte** : un clic n'importe où dans l'arc de son battant la choisit (pas besoin de viser le mur).
- **V — Sélection** : clic, **Ctrl+clic** ou Maj+clic pour ajouter, cadre dans le vide, **Ctrl+A** tout, « Tous les
  murs » ; glisser pour déplacer ; **Suppr** ; Ctrl+Z / Ctrl+Y.
- **Échap** revient toujours à la sélection, comme le **clic droit** (après avoir posé un appareil, une porte… ; avec
  l'outil Murs, le clic droit finit d'abord la suite de murs ; avec les liaisons et les gaines, il lâche d'abord celle
  qui est commencée).
- **Pièces** : le nom s'affiche au centre et se glisse à la souris ; la liste **Pièces** du panneau de droite permet de
  passer de l'une à l'autre.
- **Plusieurs murs choisis** (ex. « Tous les murs ») : changer leur épaisseur ou leurs cotes d'un coup.
- **Longueur d'un mur** : les bouts A et B sont marqués ; le panneau dit lequel bouge quand on tape la longueur.
- **🔒 Longueur figée** (case du panneau de droite, pour un mur ou plusieurs) : le mur garde sa longueur, même quand
  on déplace les murs voisins. Tiré par un bout, il tourne autour de l'autre bout. Un déplacement qui l'allongerait
  ou le raccourcirait est refusé (message). Sa cote porte un cadenas 🔒.
- **Déplacer un mur** pour agrandir une pièce : il glisse d'équerre, les murs reliés s'allongent, un mur dans son
  prolongement reste droit, les appareils posés contre lui le suivent ; les portes des murs reliés restent à leur
  place ou sont poussées devant lui, et donnent toujours sur la même pièce.
- **Cotes intérieures des pièces** (case « Murs intérieurs » du bloc **Cotes**, panneau de droite) : de chaque côté d'un mur, une cote
  verte par partie de pièce, mesurée entre les faces des murs (un mur commun à deux pièces, coupé par une cloison,
  a une cote par partie ; une partie identique des deux côtés, comme une cloison, n'a qu'une cote ; deux murs face à
  face de la même longueur, comme les deux côtés d'une pièce rectangulaire, n'en ont qu'une, en haut ou à gauche).
  **Mur choisi** : ses cotes intérieures se tapent aussi dans le panneau de droite (en cm, avec 🔒 pour les garder) ;
  une seule case si les deux faces ont la même, sinon une par face, nommée par sa pièce (« côté Cuisine ») ou, sans
  nom de pièce, par sa direction (« côté gauche », « côté haut »…), et une par partie si des cloisons en partent
  (comptées en partant du bout A). **Quand une cote intérieure change** : choix automatique, ou le mur du côté du
  bout A (ou B) qui bouge, comme pour la longueur. Un mur intérieur n'a plus de champ « Longueur » (seulement ses cotes
  intérieures) ; un mur de façade a sa **longueur extérieure** (au bord extérieur, comme sa cote). **Clic sur une cote** : nouvelle dimension en mètres ; la cloison (ou le mur) au bout de
  cette partie se déplace, avec les murs accrochés, les cloisons posées dessus et les appareils posés contre elle.
  Case **🔒 Garder cette dimension** (cochée d'office) : la cote est gardée (cadenas). Quand vous changez ensuite une
  autre cote, DF artisan déplace le mur qui respecte les dimensions gardées (la façade si la pièce voisine est gardée,
  sinon de préférence la cloison) ; s'il n'y a pas moyen, il prévient. Décochez la case pour libérer une cote. Imprimées avec le plan. Avec les cotes intérieures, les **murs intérieurs**
  n'ont plus leur cote propre, sauf case « Afficher sa cote » cochée à la main. La cote d'un **mur extérieur** est
  toujours du côté extérieur (elle ne tombe pas sur un mur ou une cote intérieure).
- **Panneau de droite** : chaque partie se replie d'un clic sur son titre (le matériel est replié au départ) ; son bord
  gauche se glisse pour l'élargir (double-clic : largeur d'origine).

### Circuits

- **+ Circuit** (nom, calibre, couleur — une palette de 30 couleurs, et « Autre couleur… » —, section : « section auto » d'après le calibre, ou imposée), **← Affecter** les
  appareils choisis, **Voir** un seul circuit ; repère **Q1, Q2…** devant chaque circuit : celui de son disjoncteur, le même dans le tableau.
- Retirer un appareil de son circuit : choisissez-le, liste **Circuit** du panneau > « — aucun circuit — ». Les boîtes
  de dérivation, le tableau et le compteur ne sont jamais sur un circuit (retirés tout seuls).
- Alertes NF C 15-100 (nombre de prises et de points lumineux par circuit ; gaine ou moulure plus petite que conseillé,
  « ! » orange), **toutes désactivables** d'une case (⚙ Options > Circuits). Courant faible en vert.
- **Circuits spécialisés** : choisir l'appareil, « ⚡ Circuit spécialisé » (un circuit à part, nommé d'après
  l'appareil et sa pièce) ; ⚙ Options > Circuits spécialisés… : les appareils qui l'ont dès la pose (four,
  lave-linge, lave-vaisselle, sèche-linge, plaque, chauffe-eau, VMC, congélateur, borne…) et leur calibre.
- **Matériel** : nombre de chaque appareil, pour tout le plan ou par pièce (prévu pour pré-remplir un devis).

### Gaines (plan de pieuvre)

- **Outils à plusieurs choix** (Main levée H, Gaine U, Porte P) : au clavier, **la même touche de nouveau** passe au
  choix suivant (gaine → moulure → goulotte ; porte → ouverture libre).
- **U — ⌇ Gaine / ▬ Moulure / ▭ Goulotte** : un appui prend l'outil, un **2e appui** (outil déjà pris) ouvre le menu
  **Gaine / Moulure / Goulotte** ; le bouton montre le choix (icône et lettre G, M ou O). Moulures et goulottes : voir
  le chapitre suivant.
- Le chemin réel des gaines, d'une **boîte de dérivation** (ou du tableau) jusqu'à chaque appareil, ou d'une boîte à
  l'autre : **une gaine par appareil, jamais de dérivation en T**. À ne pas confondre avec les **liaisons** (quelle
  commande allume quoi) : une DCL et son interrupteur ont chacun leur gaine jusqu'à la boîte, où ils sont raccordés.
- **Pose** : clic sur la boîte, puis sur l'appareil : trait direct, qu'on **courbe** ensuite par sa poignée ronde (comme
  une liaison). Clic dans le vide avant l'appareil : un coude (d'équerre ; Maj : libre). La gaine suivante repart de la
  même boîte. Au doigt (tablette) : glisser de la boîte à l'appareil. À la souris, la gaine peut aussi se tracer à main
  levée, et elle suit le pointeur juste après la pose pour la courber (option).
- **Boîtes** numérotées toutes seules (B1, B2…) ; boîte choisie : numéro à changer, ou « Renuméroter » (de
  gauche à droite, de haut en bas). **Numérotation automatique** d'autres symboles (⚙ Options > Dessin et
  symboles) : un préfixe par symbole choisi (ex. prise PC → PC1, PC2…), affiché à côté de lui, à changer ou
  renuméroter de la même façon.
- **Fils** dessinés sur la gaine en traits obliques de couleur (P phase rouge, N neutre bleu, T terre vert/jaune, R
  retour orange, V navette violet, FP fil pilote noir, C câble courant faible gris), **un lot par appareil**, séparés
  par un espace, avec le **repère** (SA, DA, VV, PC, PL, RAD…), la **section** et le **diamètre** conseillé (Ø16, 20,
  25…). Repères écrits à l'horizontale, détourés de blanc. Calque « Gaines et fils », légende des couleurs employées à
  l'impression.
- **Fils calculés** d'après l'appareil et le disjoncteur de son circuit :
  - entre deux boîtes (ou du tableau à une boîte) : la phase et le neutre de chaque circuit qui va plus loin, et une
    seule **terre** pour toute la gaine, à la plus grosse section de phase des circuits (un seul circuit : P N T) ;
  - alimentations repérées « Alim PC », « Alim LUM », « Alim RAD »… à la couleur du circuit (deux circuits du même
    genre : « Alim PC 2 » ; ⚙ Options > Pieuvre / moulure : ou Q1, Q2…) ;
  - les fils des appareils repiqués plus loin passent aussi (ex. un BP derrière la cloison, gainé depuis
    l'interrupteur : son retour passe dans la gaine boîte → interrupteur) ; même circuit : phase, neutre, terre et fil
    pilote communs ;
  - **lumières repiquées** entre elles et allumées par les mêmes commandes (ou sans liaison) : un seul retour dans la
    gaine qui les alimente ;
  - **« + Fils en plus »** ajoute des fils aux fils calculés ; la section d'un lot calculé se change dans la gaine, ou
    pour tout un circuit (« section auto » dans le panneau Circuits).
- **Gaine choisie** : panneau de droite (contenu, diamètre, « Fils calculés » à décocher pour les taper soi-même, coudes
  à glisser, petits ronds bleus pour en ajouter). Diamètre choisi plus petit que le conseillé : affiché en orange avec
  « ! », simple repère à vérifier sur place.
- **Couleur d'un fil** : clic sur son petit trait dans le panneau de la gaine (9 couleurs, le blanc dessiné en rose), ou
  « Tous les R du circuit… » pour la même couleur dans toutes ses gaines (ex. le retour du bouton et de la lampe d'une
  pièce).
- **Noms des gaines** : chaque gaine qui part du tableau ou d'une boîte reçoit une lettre (A, B, C… ; pas les
  repiquages d'appareil à appareil), écrite sur la gaine.
  - Lettres données d'office dans l'ordre : du tableau, puis de boîte en boîte, autour de chacune dans le sens des
    aiguilles d'une montre en partant de midi (remises en ordre à chaque changement) ; une lettre tapée à la main (dans
    le panneau de la gaine) ne bouge plus.
  - « ↻ Renommer les gaines (sens horaire) » (panneau d'une gaine) : toutes les lettres refaites, même celles tapées à
    la main ; ⚙ Options > Pieuvre / moulure pour ne pas nommer ou ne pas afficher.
  - Légende imprimée : la lettre, départ → arrivée, diamètre, puis chaque lot en traits de couleur avec son repère et sa
    section.
- **⚙ Options > Pieuvre / moulure** :
  - afficher ou non repère, section, diamètre ; repère de l'appareil d'arrivée, de départ ou du circuit ;
  - **Repères et fils par appareil…** : le repère, les fils et la section de chaque symbole ;
  - **Diamètres des gaines…** : règle de remplissage — la section des fils (isolant compris) ne dépasse pas 1/3 de la
    section intérieure de la gaine quand les fils sont tirés après la pose (taux, diamètres intérieurs des gaines et
    extérieurs des fils réglables). Le diamètre conseillé est le plus petit qui convient, sections mélangées
    comprises : 5 × 1,5 + 3 × 2,5 ne passent pas dans un Ø16, ni un Ø20 : il faut un Ø25 ;
  - **Couleurs des fils…** : couleur de chaque fonction ;
  - **Lettres des fils** (onglet Gaines) : de fonction (P N T R V FP C) ou de couleur (R rouge, B bleu, VJ vert/jaune,
    VI violet, O orange, G gris, M marron, N noir, BLC blanc).

### Moulures et goulottes

Pour l'apparent (rénovation), sur le même plan que les gaines.

- **Poser** : 2e appui sur le bouton **Gaine** (ou la roue, « Liaison, gaine ») pour choisir **Moulure** ou
  **Goulotte**, puis clic sur la boîte (ou le tableau, ou l'appareil de départ) et sur l'appareil. Une gaine déjà posée
  se change dans son panneau (« Conduit »).
- **Goulottes** : plus grosses que les moulures, posées pareil ; leur couleur et leurs tailles dans ⚙ Options >
  Pieuvre / moulure (par défaut 40×25, 60×40, 80×50, 100×50, 110×60).
- **Tracé collé au mur** :
  - le long du mur des deux appareils, ou par l'angle quand ils sont sur deux murs qui se touchent ;
  - deux appareils de la **même pièce** sur des murs face à face (ou plus loin) : elle **fait le tour de la pièce** le
    long des murs, par le côté le plus court, coins compris (sinon : trait direct, ajoutez des coudes) ;
  - elle est **toujours droite** (pas de courbe), dessinée d'un **trait de couleur** (⚙ Options > Pieuvre / moulure :
    « Couleur des moulures »).
- **Portes** : une porte (ou ouverture libre) entre deux appareils du même mur est **contournée par-dessus** : la
  moulure monte le long du cadre, passe au-dessus (2,15 m, ⚙ Options > Hauteurs : « passage au-dessus des portes ») et
  redescend. Montée et descente comptées, 4 angles plats ; ce bout est dessiné en pointillé (rien à faire si la moulure
  est déjà plus haute).
- **Hauteur de pose** : partie basse (10 cm) ou haute (240 cm) du mur, ou une hauteur donnée (panneau ; « auto » :
  haute si ses deux bouts sont hauts en moyenne ; hauteurs dans Hauteurs et réserves).
  - Une **flèche ↑ ou ↓** montre où elle remonte ou descend vers l'appareil ; ces montées et descentes comptent dans sa
    longueur (une prise basse sur une moulure en partie basse y est branchée : pas de montée).
  - **Le long du parcours**, à chaque angle ou coude, elle peut **descendre** en partie basse, **remonter** en partie
    haute, **monter au plafond**, **passer dans les combles** (le câble y court : ce morceau ne compte pas en moulure,
    seulement en fils) ou passer à une hauteur donnée (panneau de la moulure, sous « Pose au départ », qui propose aussi
    plafond et combles). Exemple : venir des combles en partie haute, descendre dans l'angle jusqu'à la plinthe, puis
    longer le mur. Flèche à cet endroit, « haut → bas » à côté de la taille. Pour changer de hauteur ailleurs qu'à un
    angle : ajoutez un coude.
- **Départ du plafond** (câble ou gaine qui arrive des combles) : outil Moulure, un appui dans le vide près du mur pose
  une **arrivée des combles** (traversée vers le plafond) d'où part la moulure ; la descente depuis le plafond est
  comptée.
- **Fils dessinés** sur un autre morceau du parcours que le plus long : boutons ◀ ▶ du panneau (« Fils dessinés sur le
  morceau… »), pour les montrer sur une remontée, un retour…
- **Taille** (largeur × épaisseur) conseillée d'après les fils, parmi **vos tailles** (⚙ Options > Pieuvre / moulure :
  « Tailles de moulures », par défaut 22×12, 32×12, 32×20, 50×20, 75×20 ; même règle de remplissage que les gaines,
  réglable), ou choisie.
- **Longueur** : celle de son tracé, montées et descentes comprises (pas de choix de mesure comme pour les gaines). Le
  registre compte gaines et moulures à part, par taille (voir le chapitre suivant).

### Longueurs et registre des gaines et moulures

- **Longueur d'une gaine** (option) = son parcours sur le plan + la différence de hauteur entre ses deux bouts.
  Parcours (⚙ Options > Devis et métrés) :
  - **en ligne droite** d'un bout à l'autre (par défaut : la courbe dessinée pour la lisibilité n'est pas comptée) ;
  - **d'équerre** (le long des murs et du plafond) ;
  - **le tracé dessiné** ;
  - chaque gaine peut avoir sa mesure, ou une **longueur imposée** (panneau de la gaine).
- **Fils** = gaine + réserve à chaque bout (20 cm côté appareillage, 50 cm côté boîte ou tableau).
- **Hauteurs** réglables (⚙ Options > Hauteurs et réserves : plafond, boîtes dans les combles, tableau, commandes,
  prises, appliques) et pour une boîte ou un appareil (« Hauteur de pose », panneau de droite).
- Longueurs dans le panneau de la gaine.
- **Liste du matériel imprimable** (☰ > « 📋 Liste du matériel », ou « 🖨 Imprimer » de la partie Matériel du
  panneau) : le total du plan (niveau affiché), puis pièce par pièce, avec les blocs et une case à cocher par ligne.
- **Registre des gaines et moulures** (☰) : chaque gaine, ses fils et leurs longueurs, case à cocher, et les gaines (par
  diamètre), moulures (par taille) et fils (par section et couleur) à prévoir ; imprimable sur une feuille A4 (en-tête
  du tableau répété sur chaque page).
- **Moulures à prévoir** : une portion de mur où passent plusieurs moulures (deux prises desservies depuis la même boîte
  le long du même mur) n'est comptée qu'**une fois**, dans la plus grande taille ; avec le nombre d'**angles entrants**
  (coin rentrant), **sortants** (coin saillant) et **plats** (passage de l'horizontale à la verticale : montée,
  descente).

### Plan → devis

- Option, à activer dans ⚙ Options > Devis et métrés.
- **« Ouvrages des appareils… »** associe à chaque genre d'appareil un ouvrage du catalogue, en maison neuve, rénovation
  ou sous moulure (« = neuf » recopie la colonne).
  - Une liste se déroule dans chaque case, au doigt comme à la souris, et se filtre en tapant ; au doigt, le clavier ne
    vient qu'avec « ⌨ Taper pour chercher ».
  - **✕** retire une ligne du tableau (l'appareil n'est plus repris dans le devis), « **+ Remettre une ligne de la liste
    d'origine** » la reprend ; **✎** renomme une catégorie.
- **Ensembles d'appareils** (en haut de « Ouvrages des appareils… »), à composer vous-même comme vous chiffrez : un nom,
  une composition (ex. 1 interrupteur simple + 1 point lumineux ; 2 va-et-vient + 1 point lumineux ; 1 poussoir + 1
  point lumineux pour un télérupteur ; « n'importe quel point lumineux / commande / prise » ou un genre précis), et un
  ouvrage par type de chantier.
  - Des appareils reliés par des liaisons qui forment un ensemble sont chiffrés par son ouvrage (dans la pièce du point
    lumineux) ; les plus gros ensembles sont cherchés d'abord, autant de fois qu'ils sont dans le plan.
  - Ce qui reste (un point lumineux en plus sur un allumage…) prend l'ouvrage de son genre d'appareil, à l'unité.
  - Quatre ensembles d'exemple sont proposés (simple et double allumage, va-et-vient, télérupteur) : à garder, changer
    ou supprimer.
- **Faire le devis** : liste des plans, bouton **« → Devis »** (date s'il a déjà été fait) : choix du type de chantier,
  aperçu, puis un lot « Électricité — nom du plan » à la fin du devis rattaché, une partie par pièce, un ouvrage par
  genre d'appareil (quantité = nombre d'appareils). Refait plus tard, il remplace ce lot. Appareils sans ouvrage
  associé : signalés.
- Case **« Appareils sur une moulure ou une goulotte »** (cochée quand le plan en a) : ces appareils sont chiffrés avec la
  colonne **Sous moulure / apparent**, les autres avec le type de chantier choisi (une rénovation en partie encastrée,
  en partie sous moulure, d'un coup).

### Plan → tableau électrique

- Liste des plans, bouton **« → Tableau »** de la ligne du plan (avec la date s'il a déjà été fait). Crée un tableau
  dans le module Tableaux, rattaché au même client, devis et adresse. La fenêtre montre chaque circuit : repère, **nom
  du circuit dans le plan**, étiquette qui sera écrite, pièces, calibre, section, différentiel.
- Un disjoncteur par circuit (nom, pièces desservies, calibre, section) ; l'éclairage est étiqueté par ses pièces
  (l'ampoule du pictogramme suffit).
- Rangés sous des interrupteurs différentiels 30 mA (8 circuits au plus ; type A pour la cuisson et le lave-linge ; la
  borne de recharge sur un différentiel à elle, type selon sa notice : A, F ou B). L'éclairage et les prises sont
  répartis sur les différentiels (un circuit lumière et un circuit prises par différentiel quand il y en a assez).
- Les circuits du plan prennent les repères du tableau (Q1, Q2… de gauche à droite ; l'ancien repère est montré entre
  parenthèses dans la fenêtre).
- Tout reste modifiable dans le tableau. Refait plus tard : **« Remplacer le tableau… »** (une question est posée avant :
  ce qui a été fait à la main dans le tableau est perdu) ou **« Nouveau tableau »** (l'ancien reste à côté). Plusieurs
  armoires dans le plan : un tableau par armoire, reliés (voir « Tableaux électriques » plus bas).

### Niveaux, armoires et calques

- **Niveau** (bloc Affichage du panneau de droite) : ajouter un étage (avec les murs du niveau précédent comme départ), renommer,
  **placer plus bas / plus haut** (ex. un sous-sol ajouté après coup, mis sous le rez-de-chaussée), supprimer ; à l'ouverture
  du plan et à chaque changement de niveau, l'outil **Sélection** est pris (plus le Mur d'office) ; les circuits sont communs ; le matériel compte tous les niveaux.
- **Traversée de plancher / arrivée des combles** (symbole, famille Divers) : posée sur un niveau, elle est posée aussi
  sur le niveau du dessus, à la même place, et la suit quand on la déplace ; **sans niveau au-dessus**, c'est une
  **arrivée des combles** (par le plafond, sans autre niveau à dessiner), d'où partent gaines et moulures. Posée près
  d'un **coin de murs**, elle se met **dans l'angle** (la boîte de dérivation aussi).
  - Panneau : « Vers le niveau » (un autre niveau, ou « Combles (pas de niveau dessiné) »), « Aller à l'autre
    niveau ». Effacer l'une efface l'autre.
  - Les **gaines et leurs fils continuent** de l'une à l'autre : une gaine de l'étage reçoit l'alimentation des
    circuits du rez-de-chaussée, les repiquages passent d'un niveau à l'autre.
  - Longueurs : la traversée est au plafond sur le niveau du dessous et au sol sur celui du dessus (la hauteur sous
    plafond s'ajoute).
- **Lien vers un autre niveau** : appareil choisi > « Lier à un appareil d'un autre niveau… » (interrupteur en bas de
  l'escalier, lumière à l'étage ; va-et-vient sur deux niveaux). Comme une liaison : le circuit passe de l'un à l'autre
  et les fils en tiennent compte. Dessiné par une flèche « ↑ Étage » (ou « ↓ Rez-de-chaussée ») à côté de chaque
  appareil ; ✕ dans le panneau pour le retirer.
- **Plusieurs armoires** (TGBT, tableau divisionnaire d'étage, de garage…) : un symbole Tableau électrique par
  armoire. Panneau du tableau : **nom de l'armoire** (écrit sur le plan), **bâtiment**, **« Alimentée par »** (l'armoire
  mère) avec le calibre et la section du départ. Chaque circuit a une liste « ⚡ armoire » : « auto » = celle où arrivent
  ses gaines (une gaine d'alimentation d'armoire ne compte pas), ou une armoire choisie. Les gaines entre armoires, ou
  qui mènent à une armoire divisionnaire par des boîtes ou une traversée, portent son alimentation (« Alim TD étage »,
  P N T à la section du départ).
- **Calques** (panneau de droite, sous les circuits ; la liste du **Matériel** est en dessous, repliée : clic sur son titre) : afficher ou cacher murs, cotes, pièces, l'électricité (toute, ou par famille), liaisons, textes, fond de
  plan, et voir le niveau du dessous en transparence ; **Plan seul** cache toute l'électricité. L'impression suit les
  calques.

### Aides à la pose

Une pièce choisie, panneau de droite :
- **Lot de prises…** : le nombre de prises, réparties le long des murs (hors portes et angles) ; elles restent
  choisies pour les ajuster, puis « ← Affecter » sur un circuit.
- **Circuit lumière…** : une fenêtre avec aperçu de la pièce règle les points lumineux : **luminaire** (DCL, point
  lumineux, spot encastré, réglette), **nombre de lignes** et **points par ligne**, **sens des lignes** (dans la longueur
  ou la largeur de la pièce), **distance aux murs** (vide : répartition égale, à la moitié de l'entraxe ; ou une distance
  en cm). L'entraxe et la distance aux murs s'affichent sous l'aperçu ; les réglages sont repris la fois suivante.
  Puis les **commandes**, posées près des portes côté poignée : 1 = interrupteur simple, 2 = va-et-vient, 3 et plus =
  poussoirs ; liaisons (en serpentin, ligne après ligne) et circuit créés.
- Il reste à ajuster à la souris.

### Affichage et options

- **Cotes** (bloc **Cotes** du panneau de droite, des cases) : **Murs extérieurs** (largeur et profondeur de tout le
  plan, faces extérieures), **Murs extérieurs détaillés** (chaque façade, mesurée au bord extérieur), **Murs
  intérieurs** (les cotes intérieures des pièces), **Masquer les cotes** (toutes, les autres cases restent pour la suite) ; « Afficher sa cote »
  mur par mur. Un mur intérieur n'a pas de cote propre : ses cotes sont les cotes intérieures.
- **⚙ Options**, rangées en onglets (Dessin et symboles, Circuits, Gaines, Impression, Devis et métrés ; le dernier
  ouvert est gardé) : épaisseur des murs et grille (ce plan ; **Alt maintenue** : poser ou déplacer hors grille, au
  centimètre) ; taille des symboles à l'écran (en cm de la maison : 34 = un
  symbole couvre 34 cm ; sur papier, la taille se règle en mm dans la fenêtre d'impression), **traits des symboles** (fins,
  normaux, gras : plus lisibles sur papier), taille du texte de l'écran Plans,
  largeur des portes et fenêtres, alertes NF C 15-100 (tous les plans).
- **⚙ Options > Symboles de la liste** : décocher les symboles inutiles (ex. doublons avec un repère cercle) ;
  **ranger** un symbole dans une autre catégorie ou une nouvelle (⇄ au bout de sa ligne, ex. la boîte de dérivation dans
  Divers), **renommer** une catégorie (✎) : liste de gauche, calques et ouvrages des appareils suivent. Les repères
  ronds (LL, LV, four…) sont rangés avec les appareils qu'ils remplacent (RJ45, TV : Communication) ;
  **importer vos symboles** (fichier SVG, dessiné par exemple avec Inkscape) dans « Mes symboles », avec leur pose et ce
  qu'ils comptent (prise, point lumineux, commande). La liste de gauche a une **case de recherche**.
- Haut de l'écran : **☰** (fond de plan, ⚙ options, imprimer, dupliquer, supprimer), au clavier comme sur tablette ;
  le **niveau** et les **cotes** se choisissent dans le bloc **Affichage** du panneau de droite.
- Zoom à la molette, déplacement de la vue (clic du milieu, Espace + glisser), tablette (pincer, deux doigts).

### Fond de plan et croquis photographié

- **Fond de plan…** : importer l'image ou le **PDF** d'un plan existant (choix de la page), le mettre à l'échelle
  en traçant une **ligne de longueur connue** (glisser, ou clic puis clic ; ses deux bouts ronds se déplacent ensuite à
  la souris ou au doigt ; distance réelle tapée dans la barre du bas, puis **✓ Valider**), le déplacer, régler sa
  visibilité, puis dessiner par-dessus. **Garder ce fond en vue sur les autres niveaux** (case, plan à plusieurs
  niveaux) : les niveaux sans fond à eux le montrent, pour caler les murs d'un étage. Si des murs sont déjà dessinés, **tout le dessin suit la photo** (murs,
  appareils, pièces, notes) : il reste bien superposé, seules les cotes changent. Idem en changeant « Largeur réelle de
  l'image ».
- **Photo d'un croquis → plan** (hors connexion) : importez la photo dans **Fond de plan…** (sur tablette, l'appareil
  photo ; au retour, DF artisan repasse en plein écran, ou propose un bouton **⛶ Revenir en plein écran**), mettez-la à
  l'échelle (une ligne de longueur connue et sa distance réelle). Sur un plan vide, la reconnaissance démarre ensuite toute seule ;
  sinon bouton **🔍 Reconnaître murs et portes** dans Fond de plan.
  1. **Encadrez le plan** sur la photo : glissez d'un coin à l'autre, juste autour du dessin (le bord de la feuille, la
     table, la main, la date de la photo restent dehors) ; ou **Toute la photo**.
  2. Sont reconnus : les **murs** (traits droits, même tremblés ; double trait d'un mur épais = un mur), les **portes**
     dessinées comme sur un plan — **battant** (trait perpendiculaire au mur, partant du mur) **et quart de cercle** :
     la porte est posée sur le bon mur, à la largeur standard la plus proche (63, 73, 83 ou 93 cm), avec le côté
     des charnières et le sens d'ouverture du croquis — et les
     **ouvertures libres** (mur interrompu sans arc). Un arc seul, dans un angle, sans battant : les deux murs sont possibles. Le pli de la feuille,
     le verso qui transparaît et le bord de la feuille (sombre d'un seul côté) ne sont pas pris pour des murs.
  3. **Vérifiez** : murs en orange, portes en vert, ouvertures libres en vert-bleu. Toucher un mur l'enlève ou le remet (rouge
     pointillé = enlevé). Une porte dans un angle touche deux murs : un appui la passe **sur l'autre mur**, un appui de
     plus l'enlève, un autre la remet. **Sensibilité** plus haute si des murs manquent, plus basse si du texte est pris
     pour un mur ; **⬚ Recadrer** pour encadrer de nouveau.
  4. **✓ Valider** (barre en bas du plan ; en haut sur tablette) : murs, portes et ouvertures libres sont créés. **✕ Annuler** ou
     Échap : rien n'est ajouté. Puis outil **Pièce** pour nommer les pièces.
  Une photo un peu penchée est remise d'équerre. Conseils : photo prise bien de face, feutre noir, papier blanc sans
  quadrillage. Les fenêtres, symboles et cotes écrites ne sont pas reconnus : à ajouter ensuite à la main.

### Imprimer un plan

- Format **A4**, **A3** ou **A3 en 2 feuilles A4** à coller (repères « couper ici » / « bord de la feuille 1 ici »),
  paysage ou portrait.
- Échelle ajustée ou **1:20 à 1:200** ; taille des symboles et des textes / cotes sur la feuille (en mm). Tailles
  proposées pour tous les plans : ⚙ Options, ou bouton « Garder ces tailles pour tous les plans » ; un plan déjà imprimé
  garde les siennes.
- **Cartouche** conventionnel (entreprise, plan ou plan de pieuvre, client, chantier, date, échelle, format, indice),
  en bas à droite par défaut : glissez-le dans l'aperçu pour le déplacer (« Cartouche à sa place » pour le remettre).
  **Titre du cartouche** (fenêtre Imprimer) : à votre goût, à la place de « Plan d'implantation électrique » (vide : le
  titre d'office), gardé avec le plan.
  Version web (Plans électriques) : **entreprise, client et adresse du chantier** se tapent dans la fenêtre Imprimer,
  gardés avec le plan ; DF artisan ne s'en sert pas (il prend ses coordonnées, le client et l'adresse du plan).
  Avec un logo (Paramètres > Coordonnées) : il remplace le nom de l'entreprise, à la même place (case à décocher).
- **Contenu** : préréglages (tout ; symboles et liaisons ; plan de pieuvre ; murs et cotes) et **calques imprimés**
  case par case (familles de symboles, liaisons, gaines, textes, notes…), sans changer l'écran. Fond de plan au choix.
- **Légende** à droite ou en bas à l'horizontale (ou aucune), avec au choix : symboles, départs (circuits), gaines et
  leurs fils (lettre, traits de couleur, repère et section de chaque lot). Si elle ne tient pas sur la feuille : « … N de
  plus non imprimés » sur la feuille, et un avertissement dans la fenêtre d'impression.
- Glissez le plan dans l'aperçu pour le placer sur la feuille ; molette ou − / + pour zoomer l'aperçu (Ctrl+glisser :
  déplacer la vue). Dans la fenêtre d'impression du navigateur : échelle 100 %, marges aucune.

### Étude d'éclairement

Éclair ⚡ > Études d'éclairement ; case à cocher dans Paramètres > Général > Module électricien.
- Chaque étude est enregistrée toute seule, avec un nom, et se **rattache comme un plan** à un client, un devis et une
  adresse (« Client, devis, adresse… »). Nouvelle étude : depuis la liste ou l'éclair ⚡. Elle apparaît dans « Documents associés » de la fiche client
  et dans « Affaires associées… » du devis (et de ses factures). Dupliquer, Supprimer.
- Pièce rectangulaire : murs A et B, hauteur sous plafond, hauteur du plan de travail.
- Spots : nombre, angle de diffusion, flux (lm), disposition « espacement identique » (centrée) ou « E/2 du mur »,
  nombre de lignes (vide = automatique, sinon le nombre tapé ; répartition symétrique, ex. 2-1-2). Les lignes
  parallèles au mur le plus long.
- Plan coté (entraxes E, Ex, Ey et distances aux murs, aussi pour les lignes décalées d'un nombre impair de spots), **carte des lux au sol** ; survolez le plan pour lire les lux à
  un endroit. Alerte si les zones éclairées ne se touchent pas.
- **Lux souhaités** : nombre de spots nécessaire (flux total / surface) ; « Prendre ce nombre de spots ».
- **Rapport** : ajoutez une configuration (ou toutes les variantes : 2 dispositions × 1 à 3 lignes) au panier,
  renommez-les, « Charger » pour les revoir, puis **Imprimer le rapport…** (une page par configuration, avec le nom de
  l'étude, le client, le devis et l'adresse). Le panier est gardé avec l'étude.
- Étude indicative : éclairement direct seulement, la couleur des murs, du plafond et du sol n'est pas prise en compte.

### Tableaux électriques (BÊTA)

Éclair ⚡ > Tableaux ; trois onglets tirés des mêmes données : **🏷 Étiquettes**, **⚡ Schéma
unifilaire**, **📋 Nomenclature** ; case à cocher dans Paramètres > Général > Module électricien. Module écrit pour DF
artisan (ni code ni dessin repris d'un autre logiciel), en version bêta. Il remplace « Tiquettes pour DF artisan »,
retiré en 0.64.0 ; l'échange avec Tiquettes (tiquettes.fr) se fait par fichier .json.

- **Depuis un plan** : liste des plans, **« → Tableau »** : un différentiel (repère, 40 A, 30 mA, type A ou AC) puis
  ses départs (repère Q…, texte, calibre, section, pictogramme d'après les appareils du circuit), rangés comme pour le
  tableau (8 départs au plus par différentiel), une rangée de 13 modules tant que ça tient. Rattaché au même client,
  devis et adresse. Ou **+ Nouveau tableau** (deux rangées vides), ou ☰ > **Importer un tableau (.json)…**.
- **À l'écran, à l'échelle** : chaque rangée sur son rail, avec ses places libres (**+** : ajoute un disjoncteur à
  cet endroit — les places d'avant restent libres, en réserve —, repère suivant, pôles d'après l'installation). Une étiquette se **glisse à la souris** (ou au doigt) vers une autre place,
  dans sa rangée ou une autre (un trait bleu montre où elle va). Rangées : ↑ ↓ ✕, **+ Rangée** ; le nombre de modules
  occupés est indiqué (en rouge si la rangée déborde). Les rangées défilent dans leur cadre, qui va jusqu'au bas
  de l'écran : sa barre de défilement horizontal, toujours affichée en bas, fait défiler un tableau large. Case **Repères** (barre du haut, gardée sur ce PC) : repère et calibre sous chaque étiquette, à l'écran
  seulement.
- **Panneau de l'étiquette** (clic sur une étiquette) : à droite des rangées, toujours visible en entier quand on
  descend dans un grand tableau (il défile en lui-même s'il le faut), ou **juste à côté de l'étiquette**, à sa droite
  avec un écart (le « + » d'après reste cliquable), entier à l'écran (bouton « ⇲ À côté de l'étiquette », gardé sur ce PC ; Échap le ferme). Au survol, une
  étiquette donne son repère, son texte et le nom de son pictogramme. On y règle :
  - l'**appareil**, dans une seule liste rangée par catégorie : **coupure, sectionnement** (disjoncteur de
    branchement, interrupteur-sectionneur, sectionneur…), **différentiel** (interrupteur ou disjoncteur
    différentiel), **protection** (disjoncteur, coupe-circuit à fusible, parafoudre…), **commande** (contacteur,
    télérupteur, minuterie, interrupteur horaire, bobines MN / MX, arrêt d'urgence, poussoir, contact, voyant),
    **autre**, et la place libre ; il donne le symbole du schéma et le
    préfixe du repère ; le repère (changé à la main : ce qui le visait suit — alimenté par, commandé par, contacts,
    circuits comptés, tableaux qu'il alimente) ; la **courbe** (B, C, D) d'un disjoncteur ; les **contacts NO et NF** d'un
    contacteur, d'un télérupteur… ;
  - **Alimenté par** : l'appareil en amont (n'importe lequel du tableau ; « auto » : le différentiel qui précède,
    ou le général pour un différentiel ; un contact, un poussoir, un arrêt d'urgence : dessiné en série au-dessus) ;
    un départ commandé par un contacteur, un télérupteur, une horloge, une MN se règle dans cet appareil
    (« Contacts alimentés par ») : son contact est dessiné sur le départ ;
  - le **texte** (Entrée : retour à la ligne voulu) et la description ;
  - le calibre, les pôles, la **section** (vide : « auto », d'après le type de circuit — prises et gros
    électroménager 2,5 mm², éclairage 1,5, plaque 6 — et au moins celle qu'impose le calibre : 2,5 à 20 A, 4 à 25 A,
    6 à 32 A, 10 jusqu'à 50 A, 16 à 63 A ; à vérifier selon la longueur du circuit), la sensibilité et le type
    (différentiel), la **phase** (installation triphasée) ;
  - **circuit mixte** (case à côté de « Pictogramme ») : plusieurs pictogrammes côte à côte sur l'étiquette (3 au
    plus), chacun ajouté ou retiré d'un clic ; au schéma, ils sont l'un sous l'autre (le trait de ce départ, sous son
    disjoncteur, est raccourci d'autant : les textes restent alignés et descendent peu) ;
  - **Étiquette seule** (liste Appareil, groupe Autre) : une étiquette sur un module sans appareil — ni repère, ni
    symbole au schéma, ni ligne dans la nomenclature imprimée ;
  - le **pictogramme** (une trentaine, dessinés pour DF artisan, dont bobine de télérupteur, bobine de contacteur,
    coupure générale, arrêt d'urgence ; nom au survol) : il propose le calibre courant (éclairage 10 A, prises
    16 A, plaque 32 A, four et lave-linge 20 A…), « conseillé », qui suit le pictogramme tant que vous n'avez pas tapé
    un autre calibre ;
  - la **couleur** de l'étiquette (zones « couleur » du thème) : pour repérer d'un coup d'œil les circuits d'un même
    général, d'un délesteur… Les **pastilles** reprennent d'un clic les couleurs déjà données à d'autres étiquettes
    du tableau (exactement la même) ; « Couleur du thème » pour revenir à celle de sa fonction ou de son type ;
  - **plusieurs étiquettes d'un coup** : Ctrl+clic (ou Maj+clic) pour en choisir plusieurs du même appareil, puis
    type de circuit, calibre, courbe, sensibilité, pôles, section ou couleur pour toutes (un champ laissé
    vide ne change rien ; Échap pour revenir à une seule) ; **Suppr** (ou 🗑) les supprime toutes, après confirmation ;
  - la **largeur** en modules (par demi-module, pour les coupures de fil pilote…) ; les **pôles suivent la largeur**
    tant qu'on ne les a pas tapés (disjoncteur : 1 module → celui de l'installation, 2 → 2P, 3 → 3P, 4 → 3P+N ;
    différentiel ou général : 4 modules → 4P) ; ◀ ▶, ↑ Rangée / ↓ Rangée, dupliquer (la copie prend le repère
    suivant), place libre avant, supprimer ;
  - l'**annotation mise en valeur** sur l'étiquette (coupure générale…), bouton **Style…** à côté du champ
    Annotation (une petite bulle ; « Style ● » quand un style est mis) : couleur, taille (plus petite à très
    grande, au plus : un texte trop long reste à la taille qui tient), gras ; une ligne vide dans l'annotation
    espace les lignes sur l'étiquette (retirée si la zone est trop basse pour elle) ; « Normale » pour revenir.
- **Clavier** : **Ctrl+Z** annuler, **Ctrl+Y** rétablir (aussi ↶ ↷ en haut), ← → d'une étiquette à l'autre, Suppr,
  Échap.
- **Format et installation** (bouton ⚙ Réglages) : hauteur de l'étiquette, largeur d'un module (18 mm en général), modules
  par rangée ; installation **monophasée** (général et différentiels en 2P, disjoncteurs en 1P+N), **triphasée** (3P)
  ou **tétrapolaire** (3 phases + neutre : 4P, disjoncteurs en 1P+N avec leur phase). En changeant d'installation,
  DF artisan propose de remettre les pôles de toutes les étiquettes.
- **Thèmes et disposition…** : la disposition d'une étiquette est une pile de **zones**, de haut en bas, à choisir et
  ranger librement : repère, pictogramme, texte, description, calibre (avec 30 mA et le type pour un différentiel),
  calibre · pôles · section, section, phase, espace vide (un espace vide coloré fait un trait ou une bande). Pour
  chaque zone :
  - **hauteur en mm**, pour la hauteur des étiquettes du tableau ouvert ; le total est affiché (si les étiquettes
    sont plus hautes ou plus basses, les zones sont agrandies ou réduites d'autant) ;
  - **taille du texte en points**, qui est un maximum : un texte trop long pour sa zone est réduit (jusqu'à 55 %),
    puis coupé ; pour qu'il grossisse, agrandissez aussi la zone ;
  - gras, italique, majuscules, alignement, **fond** (aucun, couleur de l'étiquette ou couleur choisie), couleur du
    texte, trait dessous ; ↑ ↓ ✕ et **+ Zone**. Une couleur **choisie** (fond ou texte) est la couleur par défaut :
    une étiquette qui a sa propre couleur (son panneau) l'affiche à la place.
  Aussi : fond de l'étiquette, couleur et épaisseur du bord, et la **Couleur automatique du thème** (case à cocher ;
  décochée, une étiquette n'a de couleur que celle donnée dans son panneau) : **par fonction** (général,
  différentiel, disjoncteur…) ou **par type de circuit** (éclairage, prises, cuisson et électroménager, chauffage et
  eau chaude, autres, d'après le pictogramme). Aperçu en direct sur un exemple (avec description et une étiquette à
  sa propre couleur). Thèmes de départ : Classique, Bandeau de couleur, Compact, et **« façon Legrand »** (trait de
  couleur ; non officiel, à ajuster). **+ Copie**
  pour en faire un à vous, **Renommer** pour lui donner son nom (tapé à la place de la liste, Entrée) ; case **Thème par défaut** (★ dans la liste) : le thème des nouveaux tableaux (chaque tableau garde le sien : pour en changer, 🎨 Thème dans le tableau) ; « Thèmes de
  départ » les remet. Les thèmes servent à toutes les étiquettes ; chaque
  tableau garde le sien.
- **Imprimer** (bouton en haut du tableau ; « Imprimer le schéma… » et « Imprimer la nomenclature » dans leurs onglets) : une fenêtre où cocher les parties, qui sortent dans **un seul
  document**, chacune sur sa feuille — le **dossier client** complet ou une partie seule :
  - **page de garde** : votre entreprise (logo, adresse,
    téléphone) et le client (adresse, téléphones, e-mail de sa fiche) en haut, le nom du tableau, puis le **n° du devis**, l'adresse du chantier, l'installation, la
    date et le contenu ; en bas : « établi par » votre entreprise, « édité avec DF artisan » ;
  - **étiquettes**, toujours avec la **bande des calibres** (grisée, une case par appareil, avec la sensibilité et
    le type des différentiels : « 40 A / 30 mA type A ») et les **traits de coupe** (horizontaux, au-dessus, entre
    l'étiquette et ses calibres, en pointillé, qui dépassent de chaque côté, avec un petit ciseau ; pas sous la bande
    des calibres, qui ne fait pas partie de l'étiquette) ;
  - **schéma unifilaire** : A4 (ou A3), **en folios** si besoin (« Départs par folio » : auto — le moins de folios
    possible pour un texte bien lisible, environ 7 pt —, 4 à 20, ou tout sur une feuille) ; **tous les folios à la
    même échelle** (même taille de texte partout), chacun en paysage ou en portrait selon sa forme (choix **Feuilles** : mixte, toutes en paysage ou toutes en portrait), sur
    toute la largeur de la feuille. Le bouton **Créer le PDF** (à côté d'« Imprimer ») enregistre le dossier en PDF (dossier des PDF,
    sous-dossier « Tableaux ») puis propose **Ouvrir le PDF** : chaque page garde son sens, portrait ou paysage, même
    mélangés. Idem en « Enregistrer au format PDF » d'Edge, même si son aperçu montre tout dans le sens de la première
    feuille. Sur une imprimante, Edge et Chrome impriment
    toutes les feuilles dans le sens de la première : pour un dossier qui mélange portrait et paysage (la fenêtre
    d'impression le signale), choisissez « tout en paysage » (page de garde, étiquettes et synoptique compris), ou
    imprimez les parties séparément ;
  - **nomenclature** (A4 paysage), avec les **colonnes cochées** (retenues sur ce PC ; par défaut : repère, appareil,
    désignation, calibre, pôles, différentiel, section, récepteurs, description).
  Les réglages sont retenus sur ce PC. Les étiquettes : une bande par rangée, **à l'échelle** (A4 portrait, ou paysage si une rangée dépasse 19 cm ;
  une rangée plus large que la feuille est coupée entre deux modules). Imprimez à **100 %** (taille réelle). La page
  n'a pas de marge : Chrome et Edge n'y ajoutent ni date, ni adresse, ni numéro de page. **☰ > Régler l'échelle
  d'impression…** : si votre imprimante étire ou rétrécit un peu, mesurez une rangée imprimée (13 modules de 18 mm :
  234 mm attendus) et tapez la mesure : la largeur des impressions suivantes est corrigée d'autant (hauteur inchangée).
- Comme un plan : rattaché à un client, un devis, une adresse (« Client, devis, adresse… »), visible dans la fiche
  client et le bouton du devis ; enregistré tout seul ; ☰ > Dupliquer, Supprimer.
- **⚡ Schéma unifilaire** (onglet ; liste **Texte du bas** : normal, grand ou très grand — la section et les pièces sous chaque départ, à l'écran et à l'impression, retenu pour ce tableau ; case **Arrivée à l'horizontale** : les appareils de tête en série — général, différentiel… jusqu'au premier qui a plusieurs départs — couchés sur la ligne d'arrivée, à gauche (quart de tour : la pièce mobile garde son sens), repère et caractéristiques au-dessus : le schéma est moins haut, imprimé plus grand) : tiré des étiquettes, sans rien
  ressaisir. L'arrivée, le général en tête, puis chaque différentiel avec ses départs sur un jeu de barres : pour chaque
  départ, son symbole normalisé (disjoncteur, contact de télérupteur ou de contacteur, parafoudre… d'après la
  appareil choisi), sous l'appareil les traits des conducteurs d'après les pôles (phase : un trait ; **neutre : le
  trait terminé par un point**) ; **à côté du disjoncteur** : le repère, la courbe et le calibre (C16A), les pôles ;
  en bas : le pictogramme, le texte, la description, la section et le **nombre de récepteurs** (champ du panneau
  d'un départ, aussi dans la nomenclature ; rempli depuis un plan : le nombre d'appareils du circuit). Un départ va sous le dernier différentiel qui le précède dans les
  rangées ; pour un autre, « **Alimenté par** » dans le panneau de l'étiquette. Un contacteur (ou télérupteur,
  minuterie) alimenté par un départ y est dessiné en bobine, avec ses contacts (« 2 NO ») ; les départs qu'il
  commande portent son contact et son repère. Un contact (manuel, poussoir, arrêt d'urgence…) placé sous un appareil
  qui alimente plusieurs départs est dessiné en série en tête de ces départs. **Compteur de sous-comptage** : dans
  son panneau, **Circuits comptés** (cases à cocher, plusieurs au choix) ; au schéma, chaque circuit compté porte un
  **tore** et le repère du compteur (P1). Dans le panneau d'un contacteur (ou télérupteur, minuterie) :
  **Alimentation de la bobine (circuit de commande)** (choix **« Autre (hors de ce tableau)… »** pour une bobine alimentée par un autre tableau, un autre bâtiment : tapez la provenance, ex. « TD bâtiment B · Q5 » ; au schéma, la bobine est à droite sur un trait libre, avec une flèche et la provenance ; dans la nomenclature, la provenance en « Alimenté par »), **Contacts alimentés par** : une ligne par contact,
  **NO** (à fermeture) ou **NF** (à ouverture), et le départ qui passe par lui (liste) ; **+ Contact**, ✕ ; un
  contact NF est marqué « KM1 NF » sur son départ dans le schéma ; bobine alimentée par le départ qui passe aussi par son contact : case **« N'alimente que KM1 »** du disjoncteur (voir plus bas) ; et **Bobine commandée par** (une horloge, un autre contacteur…). **Télérupteur** (ou minuterie) alimenté par
  le départ qu'il commande (télérupteur « Alimenté par » Q1, seul sous lui, sans « Bobine commandée par ») : sous le
  disjoncteur, la **bobine au milieu**, la ligne des poussoirs à gauche et celle des lumières, avec le contact, à droite,
  reliée à la bobine en pointillé. Plus exactement : à gauche, la ligne
  des autres circuits alimentés par le même disjoncteur ; à droite, le contact du télérupteur et ce qu'il commande ;
  entre les deux, la petite bobine, en face du contact, reliée à lui en pointillé. **Disjoncteur de branchement** en tête : pas de symbole, ses caractéristiques sont
  écrites sur la ligne d'arrivée (place gagnée). Les places libres n'y
  figurent pas. **🖨 Imprimer le schéma…** : ajusté à la feuille (largeur et hauteur), A4 paysage par défaut (ou A3), avec un
  petit cartouche (tableau, client, « schéma : » l'entreprise, date, folio). **En folios**, comme un schéma d'usage : une feuille par folio (rien à assembler), chacune
  cadrée sur ce qu'elle montre (un groupe alimenté plus bas remonte en haut de sa feuille, imprimé plus grand), sans cadre : un petit cartouche en une ligne en haut (« Schéma unifilaire — Folio 1 / 2 » ; tableau,
  client, entreprise, date) ; coupé de préférence
  entre deux différentiels (un différentiel et ses départs sur la même feuille tant qu'ils tiennent), sinon entre
  deux départs ; un jeu de barres coupé va jusqu'au bord de la feuille avec un triangle et le numéro du folio où il
  continue (F2), et repart du bord du folio suivant (F1).
- **📋 Nomenclature** (onglet), en **saisie rapide** : un appareil par ligne, chaque case se tape : l'essentiel, comme
  la nomenclature de Tiquettes (repère, appareil — liste par catégorie —, désignation, description, calibre, pôles,
  section, récepteurs, **Modules** — la largeur — ; **☷ Colonnes affichées…** : celles de cette saisie, **☷ Colonnes
  imprimées…** : celles de la nomenclature imprimée) ; les **places vides** y sont aussi (grisées : leur largeur, ou
  un appareil pour la remplir ; pas à l'impression) ; un type de circuit tapé met le pictogramme, comme dans le
  panneau ; le reste (courbe, différentiel, alimentation de la bobine, contacts…) : **⚙** ouvre tous les réglages de
  l'étiquette dans une fenêtre, 🏷 la montre parmi les étiquettes.
  **Tab** ou **flèches** : case suivante (← → au bout du texte, ↑ ↓ ligne voisine, aussi
  depuis une liste, sans changer son choix ; une liste s'ouvre au clavier avec **Espace**, **Alt+↓** ou **F4**) ; la table défile à droite si
  besoin ; **Entrée** : même colonne, ligne suivante, et une nouvelle ligne au bout (un disjoncteur
  dans la dernière rangée) ; « / » dans un texte : retour à la ligne. Les étiquettes et le schéma suivent. 🏷 ouvre
  l'étiquette ; **✕** supprime la ligne (Ctrl+Z : annuler) ; **🖨 Imprimer la nomenclature…** (A4 paysage).
- Les listes **Alimenté par** et **Commandé par** donnent le repère, le texte et le **type de circuit** (prises,
  éclairage… d'après le pictogramme) ou l'appareil.
- **Panneau de l'étiquette** à droite : resserré pour s'afficher toujours en entier sur un PC (sur tablette, il
  défile). Les réglages du tableau sont sur la ligne des onglets : **🎨 Thème** (le choix du thème et sa
  disposition, dans sa fenêtre) et **⚙ Réglages** (hauteur des étiquettes, largeur d'un module, modules par rangée,
  installation). **Hauteurs enregistrées** : « + Enregistrer… » garde la hauteur avec un nom (référence du coffret,
  marque), pour tous les tableaux ; choisie dans la liste, elle s'applique ; 🗑 la retire.
- **Symboles et pictogrammes en fichiers .svg** : ceux du logiciel sont dans `web\symboles\schema` (schéma
  unifilaire, cadre 40 × 60, le fil arrive en haut au milieu et repart en bas) et `web\symboles\pictos`
  (étiquettes, cadre 24 × 24) ; ceux du **plan électrique** dans `web\symboles\plan` (cadre 40 × 40, posé contre un
  mur : le bas du dessin contre le mur ; sous-dossier « plan » de votre dossier « symboles » ; dans le plan : ⚙ Options > Symboles de la liste,
  « 🖌 Ouvrir le dossier des symboles »). **☰ > Mes symboles et pictogrammes (fichiers .svg)…** ouvre votre dossier
  « symboles » (avec vos données : gardé aux mises à jour, un LISEZ-MOI explique) : un fichier du même nom
  (`disjoncteur.svg`, `prise.svg`…) remplace le dessin du logiciel ; un pictogramme d'un nouveau nom s'ajoute à la
  liste. Le noir prend la couleur du programme, un autre cadre est mis à l'échelle ; supprimer le fichier rend le
  dessin d'origine. Puis Ctrl+F5.
- **☰ > Exporter le tableau (.json : DF artisan et Tiquettes)…** : un seul fichier pour les deux.
  - **Réimporté dans DF artisan** (sur ce PC ou un autre), il redonne le tableau à l'identique, avec tous ses choix :
    appareils, contacts, options du schéma, thème, format, rangées invisibles…
  - **Ouvert dans Tiquettes**, il garde ce que Tiquettes connaît : rangées, repères, textes, calibres, courbes,
    pôles, sections, différentiels, alimenté par, commandé par, pictogrammes approchés, modules et rangées sans
    étiquette en « élément invisible ».
  - Les réglages d'impression (ce qui est coché dans la fenêtre d'impression) restent ceux du PC.
- **☰ > Importer un tableau (.json : DF artisan ou Tiquettes)…** : après confirmation, le fichier remplace le tableau
  (Ctrl+Z revient en arrière). Un fichier exporté par DF artisan redonne tout ; un fichier de tiquettes.fr donne ses
  rangées. Son nom remplace le nom d'office.
- **Depuis la 0.53** : la liste des appareils n'a qu'un disjoncteur, un sectionneur, un disjoncteur différentiel ;
  « **Appareil général** (en tête du tableau) » et « **Tête de groupe** » sont des cases du panneau. Le **type de
  circuit** (texte de l'étiquette : Prises, Éclairage, Four…) se remplit d'après le pictogramme, et le pictogramme
  d'après le type tapé, tant qu'on ne les a pas choisis ; les pièces vont dans l'**annotation**. **Note au schéma** :
  écrite à côté du symbole (tension d'une bobine…). Un départ commandé par un contacteur ne se règle plus de son côté :
  dans le contacteur (télérupteur, minuterie, **interrupteur horaire**), « **Contacts alimentés par** ». Autre
  appareil : un rectangle au schéma, avec son « Texte dans le symbole ». Couleur : les pastilles en pointillé sont
  celles du thème. **Schéma** : étiquettes des départs alignées en bas, bobines en rectangle couché, contact de
  commande avant la bobine, contacts NF à ouverture, télérupteurs d'un même départ avec leur contact juste à côté,
  interrupteur horaire alimenté en moteur ; **zoom** (− +, Ctrl + molette) ; **clic sur un appareil** : son étiquette.
- **Contacteur sur le même disjoncteur que sa bobine** (dans « Contacts alimentés par », le disjoncteur qui alimente
  la bobine) : au schéma, la ligne des autres pièces du disjoncteur, la bobine, puis le contact (un par contact, NO ou
  NF) juste à côté, avec ce que commande le contacteur : son type de circuit, ses pièces (annotation : « contact 1 :
  salon… » s'il y en a plusieurs), ses récepteurs, son pictogramme. Un contact alimenté par un autre départ reste
  dessiné sur ce départ, avec les informations de ce départ. Une bobine (KM1) alimentée par un départ qui passe
  déjà par un contact de l'interrupteur horaire (IH1 sur Q1) et « commandée par IH1 » utilise ce même contact : il
  n'en est pas ajouté un autre. Dans « Contacts alimentés par », un contact qui commande une bobine se lit
  « Q1 → bobine de KM1 » : le contact est sur Q1, il commande la bobine de KM1.
- **Plusieurs contacts sur un même départ** (ex. une MN avec un NO pour le voyant vert et un NF pour le voyant
  rouge, tous deux sur Q2) : choisir le même départ pour les deux contacts ; une case apparaît sous chacun pour
  écrire ce qu'il alimente. Au schéma, le départ se partage en une branche par contact, chacune avec son texte.
- **Schéma, bas de ligne** : sous le pictogramme, la **section**, puis les **pièces** (annotation ; le type de circuit
  au-dessus quand il n'y a pas de pictogramme pour le dire), les récepteurs, l'armoire alimentée. La **phase** est
  écrite en couleur contre le trait du départ, juste au-dessus (L1 marron, L2 noir, L3 gris).
- **Bobines MN et MX** (liste des appareils, catégorie Commande ; repères MN, MX) : bobine à manque de tension
  (rectangle « U< ») et à émission de courant (« U> »), avec leurs contacts (signalisation) et « **Associée à** »,
  l'appareil qu'elles déclenchent : au schéma, un court pointillé (liaison mécanique) et son repère à gauche de la
  bobine (« Q2 - - - », à droite passent ses contacts), et sur l'appareil déclenché, à gauche de sa lame, le repère de la bobine (« MN1 - - - »).
- **Rangée invisible** (case « invisible » à côté du nom de la rangée, comme dans Tiquettes) : pour des appareils
  qui sont dans le tableau sans dépasser du plastron, ou en dehors (arrêt d'urgence…) : ils sont au schéma et à la
  nomenclature, sans étiquette imprimée. La rangée est grisée, en pointillé, à l'écran.
- **Module invisible** (case « Pas d'étiquette » du panneau) : un seul appareil qui ne
  dépasse pas du plastron, au milieu d'une rangée : au schéma et à la nomenclature, sa place gardée sur la bande
  imprimée, avec une étiquette vierge sans calibre. Hachuré, pâle, à l'écran.
- **Arrêt d'urgence** (catégorie Commande ; repère AU) : un bouton coup de poing à contact NF. Il n'est pas un
  départ : choisi dans « Bobine commandée par » d'une bobine (MN, contacteur…), il est dessiné en contact NF avec
  son bouton, juste avant la bobine. À mettre en général dans une rangée invisible.
- **Bouton-poussoir modulaire** (repère S) : comme l'arrêt d'urgence, mais à contact NO ; choisi dans « Bobine
  commandée par » d'un télérupteur, d'un contacteur…, il est dessiné avant la bobine. **Voyant modulaire** (repère
  H) : un récepteur (cercle et croix), alimenté par un départ, éventuellement par le contact d'un contacteur
  (« Contacts alimentés par »).
- **N'alimente que…** (case d'un disjoncteur qui alimente d'autres appareils du tableau : contacteur, télérupteur,
  transformateur, autre disjoncteur…) : **cochée**, le disjoncteur n'a pas de départ à lui au schéma, tout passe par
  ce qu'il alimente (avec un contacteur : le contact porte le texte, les pièces et le pictogramme du départ) ;
  **décochée**, il garde sa propre ligne de départ (son type de circuit, ses pièces) à côté. Sans réglage, comme
  avant (cochée, sauf pour un contacteur dont le contact est sur ce départ ; télérupteur ou minuterie seuls :
  décochée, la ligne des poussoirs à gauche). Cochée avec un télérupteur ou une minuterie : le disjoncteur alimente
  la bobine et le contact, sans autre ligne. Elle remplace la case « Tout le circuit
  passe par le contact » du contacteur (vos réglages sont repris).
- **Prise de courant modulaire** (catégorie Autre) : 2,5 modules de large d'office, pictogramme prise, « Prise
  modulaire » en annotation ; au schéma, aucun symbole (le fil continue jusqu'à son pictogramme).
- **Motifs (daltoniens)** : dans le thème (🎨 Thème), colonne **Motif** à côté de chaque couleur (légère, inclinée à
  droite ou à gauche, croisée, horizontale, verticale, points) ; les couleurs propres données aux étiquettes du
  tableau y sont listées aussi (« Couleur d'étiquettes de ce tableau »), chacune avec son motif, et « Autre couleur »
  en ajoute une ; une étiquette prend le motif de sa couleur, automatique ou propre. Case « Motif sur toute la case » (sinon seulement sur la
  partie colorée de l'étiquette).
- **Rectangle des appareils « Autre »** au schéma : deux lignes au plus (les deux premiers mots du texte, ou « Texte
  dans le symbole » coupé à l'espace).
- **Transformateur** (catégorie Autre ; repère T) : deux cercles au schéma. Reconnu aussi au texte « transfo ».
- **Contact générique** (catégorie Commande ; repère S) : thermostat, pressostat, délesteur, contact sec…, NO ou NF
  (case « Contact »), avec son nom. Choisi dans « Bobine commandée par » d'une bobine, il est dessiné avant elle ;
  un départ coupé par ce contact (ou par un poussoir, un arrêt d'urgence) se règle « Alimenté par » le contact : il
  est dessiné en série au-dessus du départ, avec son repère et son nom (« S4 Délesteur »).
  Hors du tableau : dans une rangée invisible.
- **Ajouts au schéma** (bouton « + Ajout au schéma » du panneau d'un départ, ou d'un différentiel : sur sa ligne,
  avant son jeu de barres) : pour un montage que le schéma ne sait
  pas faire seul, des symboles dessinés à la main en série sur la ligne du départ, dans l'ordre : contact NO, contact
  NF, bouton-poussoir, interrupteur, voyant, fusible, bobine, rectangle avec texte ; chacun avec un repère (au besoin
  celui d'un appareil du tableau) et un texte. Du dessin seulement : ils ne commandent rien.
- **Tableau de contrôle** (profil d'essai, liste des tableaux : « Tableau de contrôle (montages du schéma) ») : les
  montages particuliers déjà traités, à revoir après une mise à jour.
- **Répartiteur** (liste des appareils, catégorie Autre ; repère XR) : barre de répartition au schéma et au
  synoptique. **Alimentation…** d'un tableau de tête : la source se choisit aussi parmi les disjoncteurs de
  branchement (AGCP) et compteurs des tableaux de l'installation.
- **Note personnelle** (sous la couleur) : pour vous, seulement dans la nomenclature (colonne « Note personnelle », modifiable, imprimée si cochée). **Largeur** du module : en haut du panneau, à droite de « Pas d'étiquette ».
- **Couleur** : sans couleur propre, l'étiquette prend la couleur automatique du thème (par fonction ou par type de
  circuit), si elle est cochée dans 🎨 Thème. Sa couleur propre remplace aussi une couleur « choisie » dans les zones
  du thème.
- **Installation à plusieurs tableaux** (à activer : ☰ > « 🏢 Installation à plusieurs tableaux… » ; rien n'est
  affiché sinon) : une barre d'onglets, un par tableau de l'installation (regroupés par bâtiment ; « ← TD 1 Q5 »
  à côté du nom se cache dans ⚙ Réglages), sur la ligne des vues (Étiquettes, Schéma…) **+ Tableau** (un
  tableau divisionnaire : même client, devis, adresse), **Alimentation…** (nom, bâtiment, tableau et départ qui
  l'alimentent — le départ porte « → TD garage » au schéma —, ou sa source : compteur, tarif jaune…, appareils sans
  coffret) et **🔗 Synoptique** (affiché dans la page, à la place des étiquettes — Étiquettes, Schéma ou
  Nomenclature pour revenir — : les tableaux de la tête vers les divisionnaires ; zoom − +, Ctrl + molette, « Ajuster » ; imprimable A4, A3, A3 en 2 A4 ;
  dans chaque tableau : le nombre de départs et de différentiels ; **cliquez un tableau** pour l'ouvrir ; un appareil sans coffret qui alimente plusieurs tableaux n'est dessiné qu'une fois ; appareils sans coffret : les têtes en série, les autres départs en parallèle sur
  un jeu de barres, avec leur repère, calibre, type de circuit et pièces). Le **synoptique** est aussi une partie du **dossier client** imprimé. Installation trop grande pour une feuille : impression en **folios** (vue d'ensemble avec les renvois « → suite : folio n », puis un folio par armoire alimentée, l'arrivée rappelée en tête), A4 portrait ou paysage selon le dessin. Le dossier est **paginé** (« page 2 / 12 » en bas à droite, la page de garde comptée sans numéro) : étiquettes coupées entre deux bandes, nomenclature sur plusieurs feuilles avec l'en-tête répété. Dans
  « Alimentation… », les départs sont donnés avec leur type de circuit et leurs pièces. La liste des tableaux les
  regroupe par installation (« 🗑 Supprimer les N tableaux… » sur la ligne de l'installation : tout d'un coup).
- **Depuis un plan** (liste des plans, « → Tableau ») : aperçu des circuits (type de circuit, pièces, calibre,
  section, récepteurs, différentiel), puis nouveau tableau ou **remplacement** de celui déjà fait depuis ce plan
  (« fait le » dans la liste des plans). Les disjoncteurs sont numérotés Q1, Q2… dans l'ordre du tableau (de gauche à droite,
  alimentations d'armoires comprises, suite d'un tableau à l'autre) et les circuits du plan reprennent ces repères et
  cet ordre ; circuit mixte (prises et éclairage) : type de circuit = nom écrit dans le plan ; type de circuit d'après le pictogramme (Prises,
  Éclairage, Four…), pièces en annotation ; calibre en courbe C.
  Plusieurs armoires dans le plan : un tableau par armoire, l'armoire mère avec un disjoncteur « Alim … » pour chacune,
  reliés en installation (onglets, synoptique).
- **Repères automatiques**, d'usage selon l'appareil : **Q** (disjoncteur, interrupteur ; **Q0** pour le général),
  **ID** (interrupteur différentiel), **DD** (disjoncteur différentiel), **F** (fusible), **PF** (parafoudre), **KM**
  (contacteur), **TL** (télérupteur), **KT** (minuterie), **IH** (interrupteur horaire), **MN** / **MX** (bobines de
  déclenchement), **AU** (arrêt d'urgence), **S** (bouton-poussoir), **H** (voyant), **P** (compteur). Changer
  d'appareil change le préfixe d'un repère automatique ; **☰ > Renuméroter les repères** les redonne tous dans
  l'ordre des rangées (« Alimenté par » et « Commandé par » suivent).

### Schémas interphone / portail (ALPHA)

Éclair ⚡ > Schémas ; case à cocher dans Paramètres > Général > Module électricien (décochée d'origine). Module
en cours d'écriture (alpha) : à essayer, les dessins peuvent encore changer d'une version à l'autre. Pour
dessiner une installation d'interphone, de visiophone, de contrôle d'accès (Vigik) ou de portail, neuve ou existante,
comme un schéma papier : des **appareils** (blocs à bornes) reliés par des **câbles**, puis chaque **fil** de borne à
borne. Chaque schéma se rattache comme un plan à un client, un devis et une adresse (« Client, devis, adresse… ») ;
il apparaît dans la fiche client et dans « Affaires associées… » du devis.
- **+ Appareil** : un modèle générique (platine de rue 2 fils ou 4+n, poste intérieur, combiné 5 fils, alimentation,
  gâche, ventouse, bouton de sortie, lecteur et antenne Vigik, motorisation de portail, boîte de dérivation), un de
  **vos modèles**, ou un **bloc générique** avec le nombre de bornes voulu. Aussi par double-clic ou clic droit dans
  le dessin, à l'endroit voulu. Les bornes des modèles génériques sont à adapter selon la notice du fabricant.
- Un appareil (cliquez dessus) : nom, repère (PL1, PI1, AL1… donnés d'office), sorte, **état** (neuf, existant, à
  remplacer, en panne : couleur du cadre), note ; **bornes** : repère (ex. L1, +, ANT), rôle, et au besoin le
  **câble imposé** (ex. coaxial pour l'antenne d'un lecteur Vigik) ; **longueur max** selon la notice, pour tous les
  câbles ou par câble (ex. 100 m en SYT 1 paire, 300 m en câble bus 2×1 mm²).
- **Bornes à leur place réelle** (case dans l'appareil) : chaque borne reste de son côté (gauche, droite, haut, bas),
  dans l'ordre de la liste, comme sur l'appareil, pour s'y retrouver sur place. En haut et en bas, le repère et le
  rôle sont écrits à la verticale. Sans la case, le tracé choisit le
  côté de chaque borne d'après les fils.
- **Modèles** : « Enregistrer comme modèle… » garde l'appareil (bornes, côtés, longueurs max) pour vos prochains
  schémas, en nouveau modèle ou à la place de celui d'où il vient (« Remplacer le modèle », y compris un générique).
  « Modèles d'appareils… » (liste des schémas, ou en bas de « + Appareil ») : renommer, supprimer vos modèles,
  retirer de la liste les génériques qui ne vous servent pas, revenir à un générique d'origine (↺), « Rétablir les
  modèles génériques ».
- **🔗 Relier** puis cliquez les deux appareils : une liaison (C1, C2…) ; s'ils sont déjà reliés, le câble existant
  est repris (un 2e câble entre eux : « + Autre câble entre eux » ; plusieurs câbles : « Réunir en un seul câble »). Réglez le **câble** (SYT1 1 à 8 paires,
  PTT 298 1 à 4 paires, bus 2 fils, multiconducteurs, R2V, H07RN-F, coaxial, Cat 5e / 6 ; liste modifiable :
  « Câbles… » : nombre de conducteurs, section, paires, couleurs normées) et la **longueur**. **Fils** : « + Fil »
  (borne de chaque côté, conducteur, repère), ou **Même repère** (relie L1–L1, +–+… d'un coup).
- **Couleurs normées** : chaque fil prend un **conducteur** du câble (P1a, P1b… pour un câble à paires), et sa
  couleur est celle de la norme du câble : SYT1 (jusqu'à 3 paires blanc/rouge, bleu/bleu clair, jaune/gris ; au-delà
  bleu clair, gris, orange, violet avec blanc, bleu, jaune, marron, noir, rouge, vert), PTT 298 (gris/blanc, bleu
  clair/rose, orange/jaune, violet/marron), Cat 5e / 6 (paires bleu, orange, vert, marron), câbles d'énergie (marron,
  bleu, vert/jaune), multiconducteurs (DIN 47100, à vérifier selon le câble). Changer de câble garde les
  conducteurs : les couleurs suivent. Pour une exception : **couleur personnalisée** (couleurs standard, rayées de
  blanc ou non).
- **Synoptique** et **Multifilaire** : deux vues du même schéma (les appareils se placent séparément dans chacune).
  En multifilaire, chaque borne est une pastille : **cliquez une borne puis l'autre** (ou tirez de l'une à l'autre)
  pour ajouter un fil (la liaison est créée s'il n'y en a pas ; Échap : annuler). **Au doigt** (tablette) : toucher
  une borne puis l'autre ; les bornes se touchent plus facilement (zone agrandie) ; glisser le doigt sur le fond fait
  défiler le dessin ; **pincer avec deux doigts** pour zoomer (les boutons − 100 % + sont alors cachés).
- **Sur tablette** (comme le mode tablette des plans) : boutons plus grands, le dessin va jusqu'au bas de l'écran,
  « Dupliquer » et « Supprimer » dans le menu ☰, barre du haut sur une ligne (← pour revenir à la liste, 🖨 pour
  imprimer, « Client… ») ; **▤ Réglages** affiche ou masque le panneau de droite pour donner
  toute la place au dessin. En portrait (ou sur un écran étroit), le panneau passe par-dessus le bas du dessin : il
  s'ouvre quand on touche un appareil ou un câble, et se referme quand on touche le fond. Pour encore plus de place :
  « « Réduire » en bas de la colonne bleue, et « Plein écran ».
- **Tracé automatique**, comme sur les schémas des fabricants : traits à angle droit qui contournent les appareils,
  avec le moins de croisements et de coudes possible. Plusieurs fils sur une même borne sont réunis sur un même trait,
  avec un **point de jonction** ; un fil peut repartir de l'autre côté d'une borne (bornier traversé : la borne
  s'affiche des deux côtés). Les étiquettes des câbles se posent là où elles ne chevauchent rien. Dans le synoptique,
  un seul trait par câble, à angle droit lui aussi.
- **Alertes** (en rouge sur le dessin et dans le panneau) : plus de fils que de conducteurs dans le câble, longueur
  max d'un appareil dépassée, câble différent de celui qu'une borne demande, **chute de tension** (facultatif :
  courant et tension de la liaison, ex. gâche 12 V ; câble en cuivre, aller et retour ; seuil réglable, 10 %
  d'origine). Sans rien de choisi, le panneau donne les alertes, le métré des câbles par type et la liste des
  appareils.
- **Groupes** (ex. les modules d'une platine de rue, ou un lecteur et son antenne) : Maj + clic (ou Ctrl + clic)
  pour choisir plusieurs appareils, puis **Grouper** : un cadre pointillé avec un nom les entoure, dans les deux
  vues. Glisser le cadre déplace tout l'ensemble ; clic sur le cadre : renommer, retirer un module, Dégrouper (les
  appareils restent). Clic droit sur un appareil : Ajouter au groupe, Retirer du groupe. Les liaisons entre modules
  d'un même groupe restent possibles. La nomenclature donne chaque ensemble et ses modules.
- **Un groupe = un même endroit, un seul câble** : quand deux appareils d'un groupe sont reliés au même appareil
  extérieur (ex. module audio et module Vigik d'une platine vers l'alimentation), leurs fils passent dans **un seul
  câble**, qui part du cadre du groupe (dans la liaison, les bornes sont repérées « PL1 L1 », « LV1 + »…). « 🔗 Relier »
  accepte aussi le cadre d'un groupe. Retirer un appareil du groupe, ou dégrouper : chacun reprend ses fils dans un
  câble à lui (même type, même longueur). « Réunir en un seul câble » réunit aussi les câbles déjà faits.
- Glisser un appareil pour le déplacer (grille de 10 ; plusieurs appareils choisis : ensemble), Suppr pour effacer l'objet choisi, Ctrl+Z / Ctrl+Y
  (ou ↶ ↷), − / 100 % / + pour la taille du dessin.
- Bouton **?** (ou touche ?) : mode d'emploi du module, avec le lien vers cette partie de la documentation.
- **Version web autonome** (sans DF artisan) : `python outils/fabriquer_schemas_web.py` fabrique une page web
  (dossier `dist/schemas-interphone`) à mettre en ligne ou à ouvrir sur une tablette : schémas gardés dans le
  navigateur, enregistrés et ouverts en fichier (.schemas.json), hors connexion, installable comme une application ;
  ni clients ni devis (seulement l'adresse). Voir `schemas-web/LISEZ-MOI.txt`.
- **Fichiers de schémas** (.schemas.json), les mêmes dans DF artisan et dans la version web : **💾 Exporter…** (liste
  des schémas : tous) ou ☰ > **Exporter ce schéma** ; **📂 Importer…** pour ouvrir un fichier fait sur la tablette (ou
  ailleurs). Chaque schéma garde un identifiant : rouvert, il **remplace** le même schéma (après confirmation, la
  fenêtre dit lesquels) au lieu d'en faire un double ; les autres sont ajoutés. Les modèles d'appareils et les câbles
  du fichier complètent les vôtres, sans rien remplacer. Le client et le devis rattachés ne passent pas dans le
  fichier (seulement l'adresse).
- **Imprimer…** : choix des pages (synoptique, multifilaire, nomenclature) et du format : A4 ou A3, paysage ou
  portrait, **A3 en 2 feuilles A4** à coller, ou **grand format sur plusieurs feuilles A4** à coller (nombre de
  feuilles en largeur et en hauteur ; « auto » : assez pour que le texte reste lisible, environ 2,7 mm). Aperçu de la
  feuille avec les coupes, taille du texte affichée. Sur les feuilles à coller : 1 cm en commun, « ✂ couper ici » et
  « bord de la feuille ici ». Chaque page a un cartouche (entreprise, schéma, client, date, page) ; la nomenclature
  (câbles et longueurs totales, appareils par état, ensembles, fils, alertes) sur une A4 portrait. Le choix est gardé
  avec le schéma.

## Suivi des interventions (module, BÊTA)

Pour suivre la maintenance (interphone, portail…), surtout quand un même problème revient. À activer dans
**Paramètres > Général > Modules** (« Suivi des interventions ») : une entrée **Interventions** apparaît dans le menu
du module Électricien (⚡), avec un **+** pour créer un problème.

- **Un problème** = une panne sur l'installation d'un client : client (facultatif), **contact** (choisi parmi les contacts
  de la fiche client : par exemple une résidence d'une agence immobilière ; son adresse devient celle du problème). Dans
  « Nouveau problème », on peut taper directement le nom du contact (« Lilas ») : la liste propose les clients **et** leurs
  contacts, et le choix d'un contact sélectionne aussi son client,
  installation (ex. « Interphone »), adresse, intitulé, **état** (À traiter, À surveiller, Résolu) et notes. En créant un
  problème, si le même client (et le même contact) a déjà un problème sur la même installation, il est proposé : c'est
  peut-être le même. Le lien avec le contact se fait par son **nom** : si vous le renommez dans la fiche client,
  rechoisissez-le dans le problème (son téléphone et sa fonction, eux, restent à jour).
- **Sa chronologie** : **+ Demande du client** (date, moyen : appel, SMS, mail, sur place ; ce que demande le client) et
  **+ Passage** (indication du client, constaté, cause trouvée, ce qui a été fait, matériel posé, durée sur place et **temps de trajet** en heures et minutes (1h30, 1:30, 1,30 = 1 h 30, 45min : comme dans les devis et factures ; le trajet du premier passage est proposé pour les suivants, modifiable), facturation : à voir,
  facturé, garantie ou offert, devis ou facture lié : choisir une facture met le passage en « Facturé »). Une demande n'exige ni devis ni facture : une intervention peut
  démarrer par un simple appel. **↧ Reprendre les lignes du document** copie dans le matériel les lignes du devis ou de la
  facture choisi.
- **Retours** : une demande du client après un premier passage compte comme un retour (↩ dans la liste) ; la liste et la
  fiche résument « 2 passages · 3 demandes · 1 retour », le temps total (sur place et trajets) et les passages sans facturation (garantie ou
  offert). Une demande sur un problème noté Résolu le rouvre (état À traiter).
- **Dans la fiche client**, les interventions du client sont listées avec ses devis, factures et plans (bouton
  **Interventions (n)** pour ne voir que celles-là ; le contact ou l'installation est dans la colonne « N° »), et le bouton
  **+ Problème (interventions)** en crée un pour ce client.
- **Liste** : recherche (client, contact, installation, problème), filtre par état (par défaut : non résolus).
- **Rapport PDF…** (sur la fiche, ou sur la liste pour les problèmes affichés) : page imprimable groupée par client puis
  par contact (résidence), avec la chronologie de chaque problème ; dans la fenêtre d'impression, choisissez « Enregistrer au format PDF ».
  Une fenêtre demande d'abord si le rapport affiche les **durées** (colonnes Durée et Trajet, et temps total) : décochez
  pour un rapport sans les heures ni les trajets, par exemple à remettre au client (le dernier choix est retenu).
- Ce module ne fonctionne que dans DF artisan (sur le PC, ou sur la tablette en Wi-Fi local) : pour l'avoir sur le terrain,
  imprimez ou copiez le rapport PDF sur le téléphone ou la tablette.

## Correcteur d'orthographe et de grammaire

- Utilise **Grammalecte** (programme libre séparé, licence GPL v3), à installer une fois depuis **Paramètres > Général
  > Correcteur d'orthographe et de grammaire** (téléchargement, ou fichier .zip déjà téléchargé).
- Bouton **ABC** dans l'étude : **Souligner les fautes** (rouge : orthographe ; orange : grammaire ; couleurs
  réglables) ; au survol, la raison et les corrections, **Ignorer**, **Ajouter au dictionnaire**.
- **Vérifier tout le document…** : liste des fautes avec l'extrait et la correction ; corriger une ligne, les lignes
  cochées ou tout ; filtres orthographe / grammaire.
- **Dictionnaire personnel…** : les mots jamais signalés (voir, ajouter, retirer).

## Paramètres

- **Rechercher un réglage…** (en haut) : cherche dans tous les onglets à la fois et n'affiche que les réglages qui
  contiennent les mots tapés (surlignés), sous le nom de leur onglet. Échap ou un clic sur un onglet pour revenir.
- **Coordonnées** : entreprise, logo, SIREN / SIRET, TVA, RCS / RM, IBAN, assurance, adresse de facturation
  électronique.
- **Réglages** : numérotation et validité des devis, numérotation et échéance des factures, valeurs par défaut (TVA,
  coefficient de marge, unités), options PDF, champs libres, civilités, apparence de l'étude, raccourcis affichés sur
  les boutons, conclusions types, feuille d'information TVA réduite (modifiable telle qu'imprimée).
- **Personnalisation des documents** : mentions, pied de page, polices, interlignes, tableau des lignes (colonnes,
  Total TTC), couleurs des lots, nom des fichiers PDF ; **éditeur de mise en page** à la souris (en-tête, pied de page,
  zones de texte avec champs du document, traits, logo, guides, superposition, zoom, annuler), modèles séparés pour
  les devis et les factures, bibliothèque de modèles, **↺ Impression d'origine**.
- **Taux horaire** : calcule le taux horaire minimum (HT) à partir des semaines et heures facturées par an, du salaire net
  mensuel souhaité, du % de cotisations sociales (et de la prévoyance/mutuelle soumise à cotisations) et des **frais fixes
  annuels** de la colonne **Prévu** (liste libre : « + Ajouter un frais », ✕ pour en retirer, ↑ pour ranger).
  - **+ Ajouter une année** : une colonne pour les frais réels d'une année, pré-remplie avec les montants de l'année
    la plus proche (sinon les montants prévus), à corriger, pour comparer (total et évolution en % sous le
    tableau). ⇐ recopie une année dans « Prévu » (grisé tant que l'année a les mêmes montants ; une case vide ne vide
    pas le montant prévu) ; l'année se corrige en tapant dessus.
  - Résultat : marge brute nécessaire (par an, mois, semaine, jour) et, en sens inverse, le **salaire net possible** pour un
    taux horaire ou une marge brute annuelle que vous tapez.
  - **✎ Formules** : chaque résultat a sa formule, modifiable (+ − * / ^, parenthèses, min(a;b), max(a;b), arrondi(x), les
    valeurs saisies et les autres résultats par leur nom). ↺ remet la formule d'origine.
  - Enregistrez avec « Enregistrer ».
- **Plateforme agréée** : voir [Facture électronique](#facture-électronique-et-plateforme-agréée).
- **Général** : apparence de l'écran (clair ou contrasté, couleur du thème), **Modules** (Électricien, interventions), correcteur,
  **profils** (plusieurs entreprises, profil d'essai), **sécurité** (mot de passe), installation (emplacement des
  données), **sauvegardes** (et restauration), **Exporter les données (Excel)**, reprise depuis Batifree, codes
  postaux, **mises à jour**, **À propos** (version, licence).

## Reprise depuis Batifree

Batifree n'est jamais modifié : ses fichiers sont seulement lus. Toutes les reprises sont dans **Paramètres > Général >
Importation – exportation > Batifree…** (une fenêtre avec les boutons ci-dessous et les chemins des fichiers Batifree,
enregistrés en la fermant).

- **⟳ Entreprise** : coordonnées et logo depuis `Parametres.mdb`.
- **Catalogue > ⟳ Batifree** : articles, prix, EAN, articles à supprimer (archivés), et les **tâches** devenues
  ouvrages (composition, coefficients, familles, taux de main d'œuvre). À relancer après une mise à jour des prix.
- **Clients > ⟳ Batifree** : clients, contacts, adresses, historique des devis et factures ; correspondance des
  civilités et des activités ; ce que vous avez modifié ici est gardé.
- **Devis > ⟳ Batifree** et **⟳ Factures** : anciens devis et factures (lots, tâches, postes, textes, états, acomptes,
  arrondis, interlocuteurs, taux de TVA), avec comparaison des totaux et liste des écarts. Un document repris est
  marqué « ⚠ Repris de Batifree ».

## Extension Firefox Import Prix DF artisan

Dossier `extension-prix`. Sur les sites des fournisseurs, l'extension lit les prix et les EAN et met à jour les
articles du catalogue de DF artisan (préfixes de fournisseur, articles à supprimer, historique des prix). Elle reprend
les choix de l'ancienne extension « Import Prix Batifree ».
- **Ajouter un article depuis Sonepar** (extension 4.5) : dans l'encadré « Comparaison fournisseurs » d'une fiche
  produit Sonepar, case **Ajouter au catalogue DF artisan** ; une bulle demande le fournisseur (Sonepar, Rexel ou
  Matériel-Elec, avec son prix s'il est affiché), la référence fabricant et la désignation (lues sur la fiche,
  modifiables). L'article est créé avec ce fournisseur, l'EAN et son prix (prix de vente calculé avec la marge par
  défaut du catalogue) ; le fournisseur est coché pour lui dans la page de revue. Une référence déjà au catalogue
  n'est pas modifiée.
- **EAN lus sur Sonepar sans DF artisan** : quand DF artisan est fermé, l'extension garde les EAN lus (🕓) et les
  envoie d'elle-même dès qu'il est relancé (essai toutes les 2 minutes).
- DF artisan ne s'arrête plus quand on ferme son onglet : **Paramètres > Général**, « Arrêter DF artisan quand son
  dernier onglet est fermé » (décoché par défaut) ; sinon, bouton **⏻ Quitter**.

## Données, sauvegardes et sécurité

- Les données sont dans le dossier `donnees` de l'installation : un dossier par profil, avec la base des devis /
  factures et celle du suivi entrées-sorties. Les **paramètres** sont rangés dans la même base.
- Paramètres > Général > **Installation** : boutons **📁** pour ouvrir le dossier des données, des sauvegardes, du
  logiciel, et (Windows) celui des réglages de l'installation.
- **Sauvegardes** en quittant (et au démarrage si vous cochez la case : non par défaut), avant chaque import ou mise à jour, et à la demande ;
  conservation réglable ; **copie supplémentaire** dans un autre dossier (ex. OneDrive) conseillée.
- **Restaurer** une sauvegarde depuis Paramètres > Général (DF artisan, suivi entrées-sorties, ou les deux).
- **Mot de passe** facultatif (Paramètres > Général > Sécurité), avec chiffrement des copies.
- **Tableaux d'une installation** (plusieurs tableaux reliés) : dans les affaires associées et la fiche client, une
  seule ligne « N tableaux — tableau de tête », à déplier pour les ouvrir.
- **Paramètres > Général > Importation – exportation** : **Batifree…** (voir [Reprise depuis
  Batifree](#reprise-depuis-batifree)) et, pour Excel, les trois boutons ci-dessous.
- **Exporter les données (Excel)** : entreprise, clients, contacts, articles, ouvrages, devis, factures, règlements…
- **Importer depuis Excel**, pour venir d'un autre logiciel ou reprendre un export de DF artisan :
  - **Modèle d'import (Excel)…** enregistre un classeur vide avec une feuille **Lisez-moi** qui explique chaque colonne.
    Feuilles reconnues : Clients, Contacts des clients, Articles, Main d'oeuvre, Textes, Ouvrages, Composition des
    ouvrages, Devis et factures, Lignes des documents, Règlements. Le classeur exporté par DF artisan a le même format :
    réimporté dans un profil vide, il redonne exactement les mêmes données (les colonnes « Complément DF artisan »
    portent ce qui n'a pas de colonne à soi : échéancier, déductions, facture figée… ; à laisser vides pour un autre
    logiciel). Ne sont pas dans le classeur : l'entreprise et les paramètres, les lots du catalogue, les modèles de
    texte, les plans, tableaux et études, la comptabilité.
  - Les noms de feuilles et de colonnes se reconnaissent sans tenir compte des majuscules ni des accents ; les nombres
    à la française (« 12,50 € ») et les dates jj/mm/aaaa sont lus ; les feuilles et colonnes inconnues sont ignorées.
  - **Importer depuis Excel…** : choisissez le classeur ; un **aperçu** (rien n'est encore écrit) donne pour chaque
    feuille les nouveaux, les mis à jour, ceux déjà là et les erreurs (ligne par ligne ; ces lignes sont ignorées).
    Case **Mettre aussi à jour ce qui existe déjà** : sinon, un client, article, ouvrage, texte ou taux de main-d'œuvre
    déjà présent est laissé tel quel. Une sauvegarde est faite juste avant l'import.
  - **Importer quand même** : certaines lignes refusées ont une case, à cocher une par une (ou « Tout importer quand
    même ») : article ou ouvrage sans désignation (sa référence sert de désignation), article sans référence (IMP- et
    le n° de ligne), client sans nom, texte sans titre, nombre illisible (laissé vide, à compléter). L'aperçu est
    refait à chaque case : un ouvrage qui utilise un article ainsi repêché le retrouve.
  - Rapprochement : clients par code, sinon par nom (et ville) ; articles et ouvrages par référence ; textes par titre ;
    main-d'œuvre par code. Un client inconnu d'un devis ou d'une facture est créé.
  - Devis et factures : un document déjà présent (même type, même numéro) n'est **jamais modifié**. Les factures et avoirs
    importés gardent leur numéro, sont marqués **Importé** et traités comme ceux repris de Batifree : ni envoi à la
    plateforme agréée, ni Factur-X ; la feuille Règlements (ou, à défaut, la colonne « Déjà réglé ») crée leurs règlements. Les compteurs de numéros passent après
    le dernier numéro importé.

## Raccourcis clavier

**Étude des devis et factures** (liste complète : bouton **⌨ Raccourcis**, avec **🖨 Imprimer la liste** pour la garder
à côté du clavier)
- Ajouter : **Alt+C** catalogue, **Alt+L** lot, **Alt+T** ouvrage, **Alt+N** ligne libre, **Alt+X** texte.
- Composition : **Alt+K** article ou ouvrage du catalogue, **Alt+U** ouvrage (sous-ouvrage), **Alt+M** main d'œuvre, **Alt+F** fourniture, **Alt+A** autre,
  **Alt+Entrée** ouvrir / fermer.
- Se déplacer : **Alt+↑ / ↓** ; ranger : **Alt+Maj+↑ / ↓ / ← / →** ; **Alt+D** dupliquer, **Alt+O** option,
  **Alt+Suppr** supprimer.
- Texte : **Ctrl+B** gras, **Ctrl+I** italique, **Ctrl+U** souligné ; **Ctrl+Z / Ctrl+Y** ; **Ctrl+S** enregistrer.

**Suivi entrées-sorties** : Entrée ouvre une case, flèches, Ctrl+Z, touche Menu pour le menu (bouton **⌨ Raccourcis**).

**Plans** : **V** sélection, **M** mur, **E** rectangle, **P** porte, **F** fenêtre, **S** pièce, **L** liaison, **U** gaine / moulure / goulotte (2e appui : choix), **W** roue des symboles,
**H** main levée (encore H : mode suivant), **X** gomme, **T** texte,
**C / I / D / A** prise / interrupteur / DCL / applique, **R** tourner, **G** groupe, **Ctrl+clic** ajouter,
**Ctrl+A** tout, **Suppr**, **Échap**, **Ctrl+Z / Ctrl+Y**, **Espace** + glisser, **?** aide.

## En cas de problème

- « DF artisan ne répond plus » : le logiciel a été arrêté ; relancez le raccourci.
- Une erreur s'affiche : le détail est noté dans `donnees\erreurs.log` (dans le dossier d'installation).
- Le logiciel utilise l'adresse `http://localhost:8765`.
- Revenir en arrière : **Paramètres > Général > Sauvegardes > Restaurer**.
