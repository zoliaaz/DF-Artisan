# DF artisan — présentation de l'interface

Logiciel de devis et factures pour artisans du bâtiment, avec le suivi des entrées-sorties (un outil de gestion, pas une comptabilité) et la rentabilité des chantiers intégrées.
Il fonctionne sur le PC, dans le navigateur (Firefox), sans abonnement ni connexion internet obligatoire.

Les captures ont été prises sur le **profil d'essai** (données fictives).

**Documentation complète** : bouton « 📖 Documentation » de la colonne de gauche (fichier `web/aide/documentation.md`) : toutes les fonctions, menu par menu, et les raccourcis clavier.
![Documentation](captures/36-documentation.png)

---

## Devis

**Liste des devis** : recherche, filtres par état, couleurs par état (envoyé, accepté, refusé), tri par colonne, état modifiable directement dans la liste.
![Liste des devis](captures/01-devis-liste.png)

**Client et conclusion** : client, adresse de chantier, objet, dates, introduction, prix et mentions (autoliquidation, TVA réduite), échéancier d'acomptes, modèle de conclusion.
![Client et conclusion](captures/02-devis-client-conclusion.png)

**Étude** : lignes du devis, lots, ouvrages composés (fournitures + main d'œuvre), ajout depuis le catalogue (ouvrages, articles, lots, textes), TVA par ligne, barre d'ajout toujours visible, couleurs et police réglables.
![Étude du devis](captures/03-devis-etude.png)

**Correcteur d'orthographe et de grammaire** (bouton « ABC », avec Grammalecte, programme libre installé à part) : fautes soulignées dans l'étude (au survol : la raison et les corrections), ou « Vérifier tout le document » pour tout corriger d'un coup ; dictionnaire personnel.
![Fautes soulignées](captures/37-correcteur.png)
![Vérifier tout le document](captures/38-correcteur-document.png)

**Analyse** : ventilation du prix de vente (fournitures, marge sur fournitures, main d'œuvre, TVA), marge brute, taux horaire prévu et réel.
![Analyse du devis](captures/04-devis-analyse.png)

**Achats** : matériel à commander, regroupé par fournisseur, imprimable ; mise à jour des prix du catalogue.
![Achats](captures/05-devis-achats.png)

**Facturer** : facture d'acompte, facture de situation (avancement), facture totale ou de solde.
![Menu Facturer](captures/06-devis-menu-facturer.png)

**Aperçu / impression** : mise en page du devis telle qu'imprimée en PDF.
![Aperçu avant impression](captures/07-devis-apercu-impression.png)

## Factures

**Liste des factures** : factures, acomptes, situations, avoirs ; reste dû, échéance, état du paiement.
![Liste des factures](captures/08-factures-liste.png)

**Facture** : une fois validée, elle ne peut plus être modifiée (obligation légale) ; correction par avoir. Factur-X intégré au PDF (voir ci-dessous).
![Facture](captures/09-facture-edition.png)

**Facture électronique (réforme 2026)** : chaque facture validée est un PDF **Factur-X, profil EN 16931** (le profil complet de la norme européenne, celui conseillé pour la réforme française). Le PDF est au format PDF/A-3 et contient le fichier XML (CII) de la facture : la facture reste lisible par une personne et lisible par les logiciels des plateformes agréées. Avant la validation, un contrôle vérifie les informations obligatoires (SIREN, TVA, adresses, nature de l'opération, mentions…). La facture peut être envoyée à la plateforme agréée par e-mail ou par l'API SUPER PDP (voir Paramètres > Plateforme agréée).

**Règlements** : paiements partiels ou complets ; la facture passe en « Payée » et le tampon PAYÉE peut s'imprimer.
![Règlements](captures/10-facture-reglements.png)

## Clients

![Liste des clients](captures/11-clients-liste.png)

**Fiche client** : coordonnées, SIREN/TVA des pros, contacts et adresses de chantier, devis et factures du client.
![Fiche client](captures/12-client-fiche.png)

## Catalogue

**Articles** : prix d'achat, coefficient, prix de vente, fournisseur, familles, EAN, articles archivés.
![Articles](captures/13-catalogue-articles.png)

**Ouvrages** : prestations composées d'articles et de main d'œuvre, prix recalculé automatiquement.
![Ouvrages](captures/14-catalogue-ouvrages.png)

**Lots** : groupes d'ouvrages à insérer d'un coup dans un devis.
![Lots](captures/15-catalogue-lots.png)

**Main d'œuvre** : taux horaires, taux par défaut, ouvrages qui utilisent chaque taux.
![Main d'œuvre](captures/16-catalogue-main-oeuvre.png)

**Textes** : modèles de texte, ajoutés dans l'étude par « + Texte ».
**Historique des prix d'un article** : histogramme de l'évolution du prix d'achat (mini, maxi, prix actuel), et liste des devis et factures où il a servi.

**Édition d'un ouvrage** : composition, quantités, temps, marge propre, prix appliqués dans les devis.
![Édition d'un ouvrage](captures/17-catalogue-ouvrage-edition.png)

## Suivi entrées-sorties (anciennement « Comptabilité »)

**Scan du dossier des factures** (bouton « Analyser le dossier des factures ») : le logiciel lit les factures PDF rangées dans le dossier de chaque exercice (« Facture client », « Facture fournisseur », « Relevé bancaire »). Il en retire le fournisseur ou le client, le n°, la date, les montants HT, TVA et TTC, puis range chaque facture dans le bon mois. Les valeurs dont il n'est pas sûr sont surlignées en jaune pour être vérifiées. Les fichiers ne sont jamais renommés ni modifiés. Il apprend des corrections : noms de fournisseurs, natures, alias. L'analyse peut se lancer seule à l'ouverture, sur les derniers mois, et le bouton « Rechercher une facture » retrouve une facture dans tout le dossier. Les factures clients faites dans DF artisan n'ont pas besoin du scan : elles arrivent directement, avec leur paiement.

**Mois** : tableau type Excel (saisie semi-automatique, listes déroulantes, largeur des colonnes, zoom). Les factures clients de DF artisan s'y reportent seules ; synthèse du mois à droite.
![Suivi entrées-sorties — mois](captures/18-compta-mois.png)

**Synthèse annuelle** : chiffre d'affaires, marchandises, frais, cotisations, bénéfice, TVA, par mois et pour l'exercice.
![Synthèse annuelle](captures/19-compta-synthese.png)

**Comparaison des années** : bénéfice mois par mois comparé aux exercices précédents.
![Comparaison des années](captures/20-compta-comparaison.png)

**Banque** : import du relevé (Excel ou PDF), rapprochement automatique avec les factures, pointage.
![Banque](captures/21-compta-banque.png)

**Listes** : natures, fournisseurs, règles du relevé bancaire, lignes récurrentes (créées chaque mois).
![Listes](captures/22-compta-listes.png)

**Paramètres** : dossier des factures, calculs, reprise de l'ancien logiciel ou d'un fichier Excel, formules.
![Paramètres du suivi](captures/23-compta-parametres.png)

## Rentabilité des chantiers

Une ligne par chantier, pré-remplie en tapant le n° du devis ou de la facture : matériel, montant, temps estimé, temps total (lié au devis), taux horaire, manque à gagner, échelle de couleurs.
![Rentabilité des chantiers](captures/24-rentabilite-chantiers.png)

**Colonnes et formules** : renommer, cacher, réordonner les colonnes, écrire ses formules (SI, ARRONDI, SOMME…), choisir format et couleurs.
![Colonnes et formules](captures/25-rentabilite-colonnes-formules.png)

## Plans électriques (module Électricien, BÊTA)

Module à activer dans Paramètres > Général > Module électricien. Un plan se rattache à un client, un devis et une adresse. Plan de démonstration fictif.

**Éditeur de plan** : murs, portes, fenêtres, pièces avec leur surface, symboles NF C 15-100 aimantés aux murs, liaisons, circuits en couleur, plan de pieuvre (gaines, fils, sections, diamètres), moulures et goulottes, sanitaires et mobilier.
![Plan électrique](captures/40-plan-maison.png)

**Moulures et goulottes** : collées au mur, tour de la pièce, passage au-dessus des portes (pointillé), hauteur de pose, taille conseillée d'après les fils.
![Moulures](captures/41-plan-moulures.png)

**Salle d'eau** : volumes V1 et V2 autour de la douche et de la baignoire, alerte sur l'appareillage posé dedans.
![Volumes de salle d'eau](captures/42-plan-salle-eau.png)

**Roue des symboles** (W) : pose rapide au doigt ou à la souris, réglable.
![Roue des symboles](captures/43-plan-roue.png)

**Mode tablette** (ici en droitier) : outils dans la colonne bleue repliée, barre tactile en bas.
![Mode tablette](captures/44-plan-tablette.png)

**Registre des gaines et moulures** : chaque gaine, ses fils et leurs longueurs ; gaines, moulures (avec les angles) et fils à prévoir.
![Registre](captures/45-plan-registre.png)

**Impression** : A4, A3 ou A3 en deux A4, à l'échelle, légende, cartouche.
![Impression du plan](captures/46-plan-impression.png)

**Plan → tableau électrique** : un disjoncteur par circuit du plan, rangés sous les différentiels 30 mA (type A ou AC, 8 circuits au plus), avec le type de circuit, les pièces, le calibre, la section et le pictogramme ; étiquettes à l'échelle, thèmes réglables ; un tableau par armoire du plan, reliés en installation.
![Tableau électrique](captures/47-tableau-etiquettes.png)

**Schéma unifilaire** : tiré des étiquettes (symboles normalisés, conducteurs, contacts et bobines), imprimé en folios à la même échelle ; nomenclature et dossier client (page de garde, étiquettes, schéma, synoptique) en un seul document.
![Schéma unifilaire](captures/49-tableau-schema.png)

**Schéma synoptique** : les armoires de l'installation et le départ qui alimente chacune, imprimable.
![Schéma synoptique](captures/48-tableau-synoptique.png)

**Aide** : mode d'emploi et raccourcis clavier.
![Aide du module Plans](captures/35-plan-aide.png)

## Schémas interphone / portail (module Électricien, ALPHA)

Module à activer dans Paramètres > Général > Module électricien, en cours d'écriture. Un schéma se rattache à un client, un devis et une adresse. Schéma de démonstration fictif.

**Synoptique** : les appareils (modèles génériques, vos modèles, ou un bloc avec le nombre de bornes voulu ; état neuf, existant, à remplacer, en panne) et les câbles avec leur type et leur longueur ; métré des câbles et liste des appareils à côté ; groupes d'appareils dans un cadre pointillé.
![Synoptique d'interphone](captures/50-schema-synoptique.png)

**Multifilaire** : chaque fil de borne à borne (deux clics), tracé automatique à angle droit, points de jonction, bornes traversées ; alertes sur les conducteurs du câble, la longueur max de l'appareil, le câble imposé (coaxial) et la chute de tension.
![Multifilaire d'interphone](captures/51-schema-multifilaire.png)

**Impression** : synoptique, multifilaire et nomenclature avec cartouche ; A4, A3, A3 en deux A4 ou grand format sur plusieurs A4 à coller.
![Impression du schéma](captures/52-schema-impression.png)

## Paramètres

(Anciennement « Réglages ».)

**Coordonnées de l'entreprise** (logo, SIRET, TVA, IBAN…).
![Coordonnées](captures/26-reglages-coordonnees.png)

**Réglages** : numérotation des devis et factures, champs obligatoires, valeurs par défaut, apparence de l'étude.
![Réglages](captures/27-reglages-parametres.png)

**Personnalisation des documents** : modèles d'impression, mentions, polices, interlignes, pied de page, nom des fichiers PDF.
![Personnalisation des documents](captures/28-reglages-personnalisation.png)

**Éditeur de mise en page** : la feuille du devis ou de la facture se modifie à la souris (en-tête, pied de page, zones de texte, traits, logo), avec aperçu sur un vrai devis, zoom, annuler/rétablir, modèles séparés pour les devis et les factures.
![Éditeur de mise en page](captures/29-personnalisation-editeur.png)

**Réglage d'une zone** : position et taille au millimètre, superposition, cadre, fond, texte avec champs du document (n°, client, dates…).
![Réglage d'une zone](captures/30-personnalisation-zone.png)

**Plateforme agréée** : envoi des factures à la plateforme de facturation électronique, par e-mail ou par l'API SUPER PDP (avec le suivi du statut de chaque facture).
![Plateforme agréée](captures/31-reglages-plateforme.png)

**Général** : profils (plusieurs entreprises + profil d'essai), mot de passe, emplacement des données, sauvegardes et restauration, export de toutes les données en Excel, couleur du thème, mises à jour.
![Général](captures/32-reglages-general.png)

**Modules et correcteur** : activation du module Électricien ; installation de Grammalecte, dictionnaire personnel, couleurs du soulignement.
![Modules et correcteur](captures/39-parametres-modules-correcteur.png)
