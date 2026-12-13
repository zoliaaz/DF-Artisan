# DF artisan — architecture (pour les développeurs)

DF artisan est une application **locale** : un petit serveur Python (bibliothèque standard seulement) sert une
interface web ouverte dans le navigateur (Firefox conseillé). Les données sont dans des bases **SQLite**.
Aucune compilation, aucun paquet à installer (hors pyodbc pour Batifree ; `installer.bat` installe Python et pyodbc
s'ils manquent ; `outils/preparer_autonome.py` fabrique un zip avec son propre Python, aussi fait par
`.github/workflows/autonome.yml` ; `desinstaller.bat` + clé `HKCU\…\Uninstall\DFartisan` pour Windows ; Linux : `installer.sh`, `lancer.sh`,
`desinstaller.sh`, fichier `~/.local/share/applications/df-artisan.desktop`, `ouvrir_fichier()` avec xdg-open,
`_fenetre_choix_linux()` avec zenity/kdialog) : on modifie un fichier, on recharge la page (F5) ;
pour le code Python, on relance le logiciel.

**Plans électriques (version autonome)** : `plans-web/` (page, `sans-serveur.js` chargé en premier qui pose
`window.PLANS_AUTONOMES` et répond vide aux appels directs à `/api/`, `autonome.js` qui remplace `api()` par un
stockage IndexedDB + fichiers .plans.json, service worker et manifeste pour le hors connexion et l'installation).
`outils/fabriquer_plans_web.py` y ajoute, tels quels, `base.js`, `listes.js`, `devis.js`, `etude_clavier.js`,
`plan.js`, `plan_photo.js`, `riche.js`, `style.css` et pdf.js → `dist/plans-electriques/`. Dans `plan.js`,
`PLANS_AUTONOMES` masque seulement le rattachement à un client ou un devis.
**Schémas interphone (version autonome)** : `schemas-web/`, sur le même modèle (`window.SCHEMAS_AUTONOMES`, stockage
IndexedDB « schemas-interphone », fichiers .schemas.json, `sw.js` repris de `plans-web/`) ; `outils/fabriquer_schemas_web.py`
y ajoute `base.js`, `listes.js`, `devis.js`, `etude_clavier.js`, `schemas.js`, `riche.js`, `style.css` →
`dist/schemas-interphone/` (`window.VERSION_SCHEMAS`). Pas encore de publication automatique.
Le fabricant écrit aussi `version.json` et pose `window.VERSION_PLANS` dans la page : `autonome.js` les compare pour
le bandeau « nouvelle version ». **À chaque livraison qui change les plans**, ajouter les lignes de la version dans
`plans-web/nouveautes.md` : c'est la fenêtre « 📋 Nouveautés » de la version web. Une section par **mise en
ligne** (« Version X (depuis la Y) », Y : la version en ligne avant), lignes courtes regroupées par thème (Murs,
Cotes, Portes et symboles, Plan et impression, Version web), ✚ ajout, ✎ modification, ✔ correctif ; tant que ce
n'est pas mis en ligne, on complète la section du haut et on met son numéro à jour. Version en ligne : 0.63.24.

Site de présentation : `site-presentation/` (pages en Markdown simple, `site.json`, apparence dans `modele/`),
fabriqué par `python outils/fabriquer_site.py` dans `dist/site/` (site statique : une page par menu, captures de
`presentation/captures` en JPEG, documentation `web/aide` jointe). Mode d'emploi : `site-presentation/LISEZ-MOI.txt`.

## Lancer en développement

```
python app/serveur.py              # ouvre le navigateur sur http://127.0.0.1:8765
python app/serveur.py --sans-navigateur
BATIDEVIS_PORT=8780 python app/serveur.py   # autre port (une 2e installation, des essais…)
python tests/lancer.py             # tests automatiques (développement ; pas de raccourci à double-cliquer)
                                   # 4 processus en même temps, chacun son serveur et son dossier temporaire ;
                                   # --sequentiel : un seul processus ; --processus N : autre nombre
```

Les données sont dans `donnees/` à côté du programme (ou à l'emplacement noté dans `emplacement_donnees.txt`) :
un dossier par profil (`donnees/profils/<id>/`), avec `batidevis.db` (devis, factures, clients, catalogue,
paramètres) et `suivi/comptabilite.db` (comptabilité). Le profil d'essai contient des données fictives.

## Les fichiers

### Serveur (`app/`)

| Fichier | Rôle |
|---|---|
| `serveur.py` | Point d'entrée : réglages de base, puis chargement des **parties** du serveur (`app/parties/`, dans l'ordre de la liste `PARTIES`). Les parties partagent le même espace de noms (comme un seul fichier découpé) : une fonction d'une partie est utilisable dans toutes les autres. |
| `parties/` | Le serveur rangé par thème : `00_outils`, `01_champs` (champs `{{...}}`), `02_clients`, `03_catalogue`, `04_lots`, `05_documents` (devis), `06_factures`, `07_modeles_texte`, `08_serveur_http` (table des routes, `@route`), `09_profils`, `10_extension_firefox`, puis les **routes `/api/...`** : `11_routes_application`, `12_routes_parametres`, `13_routes_clients_batifree`, `14_routes_catalogue`, `15_routes_documents`, et `16_suppression_facture`, `17_communes`, `18_familles`, `19_mise_a_jour`, `20_pdf`, `21_plateforme_agreee`, `22_securite`, `23_comptabilite_demarrage` (routes de la comptabilité, `Gestionnaire` HTTP et `main()`), `24_grammalecte` (correcteur), `25_plans` (module Électricien : plans, études d'éclairage, tableaux ), `26_contacts` (import de carnets d'adresses), `27_reseau` (accès tablette), `28_documents_libres` (attestations, formulaires), `29_symboles`, `30_import_excel` (import depuis Excel : modèle, aperçu, import), `31_pdf_tableau` (PDF du dossier d'un tableau, page envoyée par le navigateur), `32_interventions` (module Interventions : problèmes et chronologie d'événements). |
| `db.py` | Création et migrations de la base (`SCHEMA`, liste `COLONNES_AJOUTEES`), paramètres (`lire_parametres` / `ecrire_parametres`), profils, sauvegardes. |
| `calcul.py` | **Calculs** des devis et factures (totaux, TVA, lots, options, situations, échéances, analyse, achats), en `Decimal`. Sans base de données : facile à tester. |
| `facturx.py` | XML **Factur-X EN 16931** (CII) et PDF/A-3 avec le XML joint. |
| `superpdp.py` | API de la plateforme agréée SUPER PDP. |
| `afnor.py` | API standard AFNOR XP Z12-013 1.3.0 (Flow Service, Directory Service), adresses réglables : pour toute plateforme qui la propose. **Non testée** avec une vraie plateforme. |
| `qr.py` | QR code (ISO/IEC 18004, mode octets, correction M), sans bibliothèque : adresse de l'accès tablette. |
| `import_batifree.py`, `import_devis_batifree.py` | Reprise depuis les fichiers Access de Batifree (`Parametres.mdb`, `Clients.mdb`, devis). |
| `extension_prix.py` | Pont avec l'extension Firefox « Import Prix DF artisan » (`extension-prix/`). |
| `export_donnees.py` | Export de toutes les données en classeur Excel, au format d'échange (`FEUILLES`) relu par l'import (`parties/30_import_excel.py`) ; modèle d'import vide. |
| `securite.py` | Mot de passe, chiffrement des copies. |
| `suivi_web.py`, `suivi_api.py`, `suivi/` | **Comptabilité** (ex-« Suivi des factures ») : routes `/api/suivi/...`, base, analyse des PDF, relevés bancaires, rapprochement, formules, export. |
| `vendor/` | Bibliothèques fournies telles quelles (pypdf, openpyxl…), avec leurs licences. |

### Interface (`web/`)

Du JavaScript « classique », sans framework : les fichiers sont chargés dans l'ordre par `index.html` et
partagent les mêmes variables globales. Les éléments sont créés avec `h("balise", {attributs}, enfants…)`.

| Fichier | Rôle |
|---|---|
| `js/base.js` | Outils (`h`, `api`, `toast`, `erreur`, `euros`…), fenêtres (`ouvrirModale`), état général (`PARAMS`, navigation `aller()`), champs `{{...}}`. |
| `js/listes.js` | Liste des devis, tableaux triables (colonnes au choix), champs de recherche. |
| `js/devis.js` | Fiche devis / facture : client et conclusion, **étude** (lignes, lots, compositions), analyse, achats. État du document ouvert : `DV` (déclaré dans `listes.js`). |
| `js/clients.js` | Clients. |
| `js/catalogue.js` | Catalogue : articles, ouvrages, lots, textes, main d'œuvre, historique des prix. État : `CAT`. |
| `js/parametres.js` | Page **Paramètres** (coordonnées, réglages, personnalisation, plateforme, général). |
| `js/etude_clavier.js` | Raccourcis clavier et menu contextuel de l'étude, annuler / rétablir. |
| `js/factures.js` | Factures : facturer un devis, valider, règlements, avoirs, liste des factures. |
| `js/correcteur.js` | Bouton « ABC » : correcteur Grammalecte (soulignement, bulle au survol, fenêtre « Vérifier tout le document », dictionnaire personnel). |
| `js/plan.js` | Module **Électricien** (à activer dans Paramètres > Général > Modules) : éditeur de plans d'implantation (murs, portes, fenêtres, symboles, liaisons, circuits), données en JSON dans la table `plans`. Mode tablette (barre tactile, outils en icônes, poignée de déplacement décalée, liaisons au doigt), dessin à main levée (murs redressés, symboles et portes reconnus par la méthode $P). `GET /api/plans/<id>/materiel` donne la liste du matériel (prévue pour pré-remplir un devis). |
| `js/plan_photo.js` | Plans : reconnaissance des murs et des portes sur la photo d'un croquis (hors connexion : seuil adaptatif, redressement, traits horizontaux et verticaux), appelée depuis le fond de plan. |
| `js/eclairage.js` | Module **Électricien**, étude d'éclairement : disposition de spots dans une pièce rectangulaire, carte des lux au sol (canvas), rapport imprimable. Les études sont des lignes de la table `plans` avec `genre = 'eclairage'` (données : `{v, panier}`), rattachées comme les plans. |
| `js/etiquettes.js` | Module **Électricien**, tableaux électriques (BÊTA, sans code repris d'un autre logiciel) : rangées de modules à l'échelle (SVG en mm), thèmes à zones empilées réglables (`PARAMS.etiquettes.themes`), pictogrammes dessinés pour DF artisan ; schéma unifilaire tiré des étiquettes (`etSchemaSvg` : contacts, bobines, MN / MX, organes de commande, ajouts dessinés à la main, folios), nomenclature, dossier client imprimé et paginé ; export / reprise Tiquettes (`switchboard`, installation entière). Une ligne de `plans` avec `genre = 'etiquettes'` (données : `{format: {pas, hauteur, modules}, theme, installation, rangees: [{modules, invisible}], armoire, multi_tableaux}`) ; créée aussi depuis un plan (`versEtiquettes` de plan.js). Tableau de contrôle du profil d'essai : `app/essai_tableau.json`. |
| `js/schemas.js` | Module **Électricien**, schémas interphone / portail (ALPHA) : appareils à bornes et liaisons (câble, longueur, fils de borne à borne), vues synoptique et multifilaire (SVG, `schDessiner`), alertes (`schAlertesLiaison` : conducteurs, longueur max, câble imposé, chute de tension), nomenclature, impression avec cartouche. Une ligne de `plans` avec `genre = 'schema'` (données : `{appareils: [{id, nom, rep, categorie, etat, x, y, mx, my, modele, bornes_fixes, bornes: [{id, rep, role, cable, cote (g, d, h, b : bornes fixes)}], longueurs: [{cable, m}]}], liaisons: [{id, a, b, rep, cable, longueur, courant, tension, fils: [{ba, bb, cond (conducteur du câble : sa couleur normée), couleur (personnalisée, sinon vide), rep}]}], groupes: [{id, nom, membres: [id d'appareil]}], vue, chute_max}`) ; un groupe = cadre pointillé autour de ses appareils (`schCadreGroupe`), un appareil dans un groupe au plus. Un bout de liaison (`a`, `b`) peut être un groupe (appareils au même endroit, un seul câble) : `schAppsBout`, `schBorneBout`, `schLiaisonEntre`. Tracé : `schRouteur` (A* sur une grille de 10 : appareils évités, coûts des coudes, croisements, traits suivis, passages devant les bornes), `schRouterMultifilaire` (réseaux de bornes reliées : arbre avec points de jonction, bornes accessibles des deux côtés), `schRouterSynoptique` ; résultat en cache (`SCH_CACHE`) tant que places et fils ne changent pas. Modèles d'appareils et câbles dans `PARAMS.schemas` (`modeles`, `cables`). Disposition des bornes en multifilaire : `schDispo`. Modèles : génériques `SCH_MODELES_DEFAUT`, modifiés (même id « g-… ») ou masqués (`PARAMS.schemas.masques`). Version web autonome : `schemas-web/` (index.html, autonome.js : api servie dans le navigateur, IndexedDB) fabriquée par `outils/fabriquer_schemas_web.py` (`SCH_AUTONOME()` : sans clients ni devis). |
| `js/interventions.js` | Module **Interventions** (suivi de maintenance, BÊTA) : liste des problèmes (`sectionInterventions`, filtre `INT`), fiche avec chronologie (`ouvrirProbleme`), contact ou passage (`fenetreEvenement`, matériel repris des lignes d'un devis ou d'une facture), nouveau problème avec choix du contact de la fiche client (son adresse devient celle du problème) et détection d'un problème déjà suivi sur la même installation (`nouveauProbleme`), rapport imprimable groupé par client (`rapportInterventions` : fenêtre d'options, avec ou sans les colonnes Durée et Trajet, choix retenu dans `localStorage` ; puis `construireRapport`, `window.print()`). Données : tables `interv_problemes` (client_id, contact_nom, installation, adresse, titre, statut ouvert / surveille / resolu, notes) et `interv_evenements` (probleme_id, date, genre contact = demande du client (appel, SMS, mail) / passage, canal, description, indication_client (ce que le client a indiqué, pour un passage), cause, action, materiel, duree_h (sur place), trajet_h (trajet) : en heures décimales dans la base, saisis et affichés en « 1h30 » avec `champHeures` / `formatHeures` / `lireHeures` de `devis.js`, facturation « » / facture / garantie / offert, document_id) ; routes `/api/interventions` (partie `32_interventions`, dont `/api/interventions/contacts` : tous les contacts des fiches client, pour choisir directement une résidence en créant un problème). Les interventions d'un client sont aussi listées dans le tableau des documents de sa fiche (`tableDocsClient` dans `clients.js`, genre « intervention »). Un « retour » = une demande du client après un premier passage ; une demande rouvre un problème résolu. `contact_nom` désigne un contact de la fiche client **par son nom** (pas par son numéro : l'enregistrement d'une fiche client supprime et recrée ses contacts) ; `_probleme_ligne` le retrouve pour la fonction et le téléphone. Activé par `module_interventions` (Paramètres > Général), entrée dans le menu Électricien (`entreesElectricien`). |
| `js/armoires.js` | Installations à plusieurs tableaux : armoires d'une installation (`armoiresDe`), alimentation d'une armoire, schéma synoptique (`synoptiqueDessin`, aussi dans le dossier imprimé), cadres des bâtiments. |
| `js/schema_symboles.js` | Symboles du schéma unifilaire : appareils modulaires d'après les symboles normalisés NF EN 60617, redessinés (cadre 40 × 60, conducteur en haut et en bas) ; remplacés par les fichiers .svg du même nom de `web/symboles/schema` ou du dossier « symboles » de l'utilisateur (fichiers de `web/symboles/schema` refaits d'après ce .js par `outils/fabriquer_symboles.py`). |
| `symboles/plan/*.svg` | Symboles du plan électrique (cadre -20…20, le mur en bas), faits d'après la liste `SYMBOLES` de `js/plan.js` par `outils/fabriquer_symboles.py` ; chargés à l'ouverture d'un plan (`plChargerSymboles`), ils remplacent les dessins intégrés, et ceux du dossier « symboles/plan » de l'utilisateur les remplacent à leur tour. La version autonome garde les dessins intégrés. |
| `js/profils_demarrage.js` | Profils, puis **démarrage** de l'application (doit rester le dernier fichier). |
| `aide/documentation.md`, `aide/index.html` | **Documentation** de l'utilisateur (Markdown, affichée par `index.html` avec recherche ; bouton « 📖 Documentation »). À compléter avec chaque nouvelle fonction. |
| `vendor/pdfjs/` | PDF.js (Mozilla, Apache 2.0) : lecture d'un PDF importé en fond de plan. |
| `riche.js` | Petit traitement de texte (textes mis en forme). |
| `impression.html/.js/.css` | Mise en page du devis / de la facture à imprimer (et PDF). |
| `mise-en-page.html/.js` | Éditeur de mise en page à la souris. |
| `suivi.js`, `suivi_grille.js`, `suivi_chantier.js` | Comptabilité (grille type Excel) et rentabilité des chantiers. |

## Module Électricien : où trouver quoi

**Plans (`js/plan.js`).** Un plan est une ligne de la table `plans` ; ses données (`donnees`, JSON) ont la forme de
`plNouvellesDonnees()` : `murs`, `ouvertures` (portes, fenêtres), `objets` (symboles, textes, tableaux, traversées de
plancher), `liaisons` (commande → lumières), `gaines` (gaines et moulures : `g.conduit`, `g.mesure`, `g.pose`,
`g.changements`), `circuits`, `pieces`, `niveaux` / `niveau` (étages ; `objetPartout`, `gainesPartout` regardent tous
les niveaux). Unités : centimètres. Le fichier se lit dans cet ordre :
1. les tables de symboles (`SYMBOLES`, `MASQUES`, `GENRES_LARGES`…) et les options (`optPlans()`, `PARAMS.plans`) ;
2. les symboles importés (SVG) et la reconnaissance du dessin à main levée (méthode $P) ;
3. la liste des plans (`sectionPlans`) ;
4. l'éditeur (`ouvrirPlan`, une grande fonction : état `etat`, dessin `dessiner()`, outils, roue des symboles
   `ouvrirRoue`, menus, impression, passage au devis `versDevis` et aux tableaux `versEtiquettes`).

**Tableaux électriques (`js/etiquettes.js`, `js/armoires.js`).** Un tableau est une ligne de `plans` avec
`genre = 'etiquettes'` ; `donnees.rangees` ses rangées de modules, `donnees.armoire` sa place dans l'installation
(`parent`, `depart`, `groupe`, `batiment`, `sans_coffret`, `source`). Échange avec Tiquettes (tiquettes.fr) par son
format JSON seulement (`etDepuisSwitchboard`, `etVersTiquettes`) : aucun code ni dessin de Tiquettes dans DF artisan.
L'intégration de « Tiquettes pour DF artisan » (genre `tableau`, dossier `tiquettes/`) est retirée depuis 0.64.0.

## Correcteur Grammalecte

Grammalecte (Olivier R., licence **GPL v3**) n'est **pas** fourni avec DF artisan : l'utilisateur l'installe depuis
Paramètres > Général (téléchargé sur grammalecte.net, rangé dans `grammalecte/` à côté du programme, ignoré par git).
`app/parties/24_grammalecte.py` lance son `grammalecte-server.py` dans un **processus séparé** (port local au hasard)
et lui transmet les textes : les deux programmes restent distincts. Ne jamais importer le code de Grammalecte
dans DF artisan (la licence GPL l'imposerait alors à tout le logiciel).

## Conventions

- Noms et commentaires **en français**. Les commentaires disent surtout *pourquoi* (règle fiscale, cas Batifree…).
- Une modification de base de données = une ligne dans `COLONNES_AJOUTEES` (`db.py`) : les bases existantes sont mises à jour au démarrage.
- Les requêtes qui modifient (POST, PUT, DELETE) doivent porter l'en-tête `X-BatiDevis: 1` (protection contre les autres sites).
- Erreur destinée à l'utilisateur : `raise ErreurUtilisateur("message clair")` côté serveur ; `erreur(e)` côté interface.
- Pas de données personnelles dans le code ni dans les valeurs par défaut.
- À chaque version : `VERSION` dans `serveur.py` et une ligne en tête de `HISTORIQUE.md` (vérifié par les tests).
- Mise en forme automatique : **black** pour Python (130 colonnes, `pyproject.toml`), **prettier** pour JavaScript
  (140 colonnes, `.prettierrc.json`). Lancer `python outils/verifier_code.py --corriger` avant de livrer.
- Pas de bibliothèque à installer pour faire tourner le logiciel : Python standard (+ `app/vendor/`), JavaScript sans framework ni compilation.

## Vérifier le code

```
python outils/verifier_code.py             # analyse Python et JavaScript, mise en forme, tests
python outils/verifier_code.py --corriger  # remet aussi le code en forme
python outils/verifier_code.py --sans-tests
```

Outils utilisés s'ils sont installés (`pip install ruff black`, `npm install -g eslint prettier`) :
- **ruff** (réglages dans `pyproject.toml`) ; les parties du serveur sont aussi analysées **assemblées dans l'ordre de
  `PARTIES`**, puisqu'elles partagent un espace de noms (un nom défini dans une partie, utilisé dans une autre) ;
- **ESLint** (`outils/eslint.config.mjs`) sur les fichiers de `web/` **assemblés dans l'ordre de `index.html`** (ils
  partagent leurs variables globales : deux fonctions de même nom dans deux fichiers, la dernière chargée gagne) ;
  les messages renvoient au fichier et à la ligne d'origine ;
- **black**, **prettier** pour la mise en forme.

## Tests

`tests/` (module `unittest` de Python, rien à installer) : ils démarrent un serveur sur des **données vides dans un
dossier temporaire** (les vraies données ne sont jamais touchées). `test_calcul.py` pour les calculs,
`test_api.py` pour les parcours complets par l'API, `test_fichiers.py` pour la syntaxe (Python, et JavaScript si
Node.js est installé), `test_impression_tableau.py` pour la taille imprimée des étiquettes, `test_plan_tableau_devis.py` (plan → tableau,
plan → devis) et `test_plan_outils.py` (chaque outil du plan, à la souris), `test_tableau.py` (export / import Tiquettes .json, folios du schéma : même échelle,
rien de rogné, bobine alimentée d'ailleurs, contact qui porte tout le circuit) dans le navigateur, avec le plan
d'essai `tests/donnees/plan_essai.json` et les outils de `tests/navigateur.py` (Playwright installé, sinon sautés). Ajouter un test à chaque correction de bogue évite qu'il revienne.

## Pistes de restructuration

- Les parties de `app/parties/` partagent un seul espace de noms (simple et sans risque, mais les éditeurs ne
  retrouvent pas toujours d'où vient un nom : chercher `def nom` dans `app/parties/`). Étape suivante possible :
  en faire de vrais modules Python avec des `import` explicites, partie par partie, en s'appuyant sur les tests.
- Ajouter des tests pour la comptabilité (`app/suivi/`) et la reprise de Batifree.
- `web/js/plan.js` est gros (l'éditeur est une seule fonction, `ouvrirPlan`, dont les outils partagent l'état local
  `etat`). Découpage possible, outil par outil (murs, symboles, gaines, impression, passage au devis / aux tableaux),
  en passant `etat` et `d` en paramètres ; à faire avec des tests dans le navigateur (Playwright) à chaque étape.

L'API JSON du serveur est décrite dans `API.md`, générée depuis les `@route` par `python tests/doc_api.py`.

Documents libres (attestations, formulaires) : `app/parties/28_documents_libres.py` (modèles rangés dans les paramètres du catalogue, `catalogue.documents_libres`, rendu et PDF), éditeur `web/mise-en-page.js` en mode `?libre=<id>`, impression `web/impression.html?libre=1&modele=…&client=…&devis=…&facture=…`, onglet et fenêtre d'impression dans `web/js/catalogue.js`.

Accès depuis le réseau local (tablette) : `app/parties/27_reseau.py`. Fermé à chaque démarrage ; ouvert par le bouton « 📶 Tablette » du PC, il ajoute un serveur sur chaque adresse privée du PC. Les requêtes d'un autre appareil : hôte contrôlé, connexion obligatoire si un mot de passe existe, routes qui agissent sur le PC refusées (`ROUTES_PC_SEULEMENT`).
