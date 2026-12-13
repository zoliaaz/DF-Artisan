# DF artisan — fonctions en projet, à tester ou à modifier

État au 25 novembre 2026 (version 0.70.12)

## Schémas interphone / portail (0.69.0, ALPHA)

- En pause : où on en est et idées non faites dans `presentation/MODULE_SCHEMAS.md`.

- À tester : un vrai chantier (platine, postes, alimentation, gâche, Vigik) en synoptique puis multifilaire ; fils
  tirés de borne à borne ; alertes (conducteurs, longueur max, coaxial, chute de tension) ; impression.
- À tester (0.70.0) : couleurs normées (SYT1 ≤ 3 paires : blanc/rouge, bleu/bleu clair, jaune/gris, à vérifier sur vos tourets) ; bornes à leur place réelle ; modèles génériques retirés / modifiés ; au doigt sur la tablette ; version web autonome (dist/schemas-interphone).
- À tester (0.69.6) : impression A3 en 2 A4 et grand format sur plusieurs A4 (vraie imprimante : marges, collage).
- À tester (0.69.2) : tracé automatique (jonctions, bornes traversées, croisements) sur un vrai schéma 4+n ; clic borne puis borne.
- À tester (0.69.1) : groupes (cadre pointillé) — Maj + clic, Grouper, glisser le cadre, clic droit > Ajouter au groupe.
- Plus tard : vos modèles d'appareils par marque (bornes et longueurs max d'après les notices), version web autonome
  (comme les plans), passage au devis (câbles et appareils).

## PDF du dossier d'un tableau (0.66.0)

- À tester : bouton « Créer le PDF » de la fenêtre d'impression, en « mixte » (pages en portrait et en paysage dans
  le même PDF), puis « Ouvrir le PDF »..

## Import depuis Excel (0.65.0)

- À tester : un classeur exporté de votre ancien logiciel (ou rempli à partir du « Modèle d'import »), dans un profil
  d'essai d'abord ; vérifier les totaux des factures importées et les compteurs de numéros.

## Tableaux électriques (BÊTA)

- Tiquettes retiré (0.64.0) : le module maison le remplace ; échange avec Tiquettes par fichier .json seulement.
- À tester : plan → tableau, import d'un fichier Tiquettes, thèmes, impression à 100 % (mesurer au réglet).
- Fait : schéma unifilaire et nomenclature (à tester sur de vrais tableaux).
- À tester (0.49.0) : liste Appareil par catégorie, télérupteur (bobine en face du contact), schéma en folios,
  dossier client (page de garde, étiquettes avec calibres et découpe, schéma, nomenclature).
- À tester (0.68.23) : plan — cotes (cases, façades au bord extérieur, cotes intérieures dans le panneau du mur), numérotation automatique, cartouche de la version web.
- À tester (0.68.27) : plan — angle entre deux murs (A / B), « Tout d'équerre », murs arrondis (outil Mur, 2e appui ; aussi entre murs parallèles), plus de bouton 📏 Longueur.
- À tester (0.68.30) : plans, version web en ligne — bandeau « nouvelle version » (à voir après une mise en ligne), bouton 📋 Nouveautés.
- À tester (0.68.32) : extension Firefox 4.5 — case « Ajouter au catalogue DF artisan » sur une fiche Sonepar (recharger l'extension dans about:debugging).
- À tester (0.68.49) : étude — composition alignée sur les colonnes de l'étude (à essayer sur de vrais devis : largeurs, clavier, situations, facture émise).
- À tester (0.68.19) : portes coulissantes, rectangle + texte, clim, palette des circuits sur tablette, recherche dans l'aide.
- À tester (0.68.17) : plan — mur penché avec ⇧ Maj sur tablette, trait droit, fond sur tous les niveaux, ordre des niveaux.
- À tester (0.68.13) : temps du devis et trajets dans l'Analyse, et leur lien avec la rentabilité des chantiers.
- À tester (0.68.9) : Tab et flèches dans la nomenclature ; circuit mixte ; étiquette seule.
- À tester (0.68.7) : repère changé (liens, autres tableaux) ; synoptique (appareil une fois, clic) ; hauteurs enregistrées ; ligne vide dans l'annotation.
- À tester (0.68.6) : bouton Style… de l'annotation ; ajout manuel sous un ID ; minuterie « N'alimente que ».
- À tester (0.68.5) : bouton Synoptique (dans la page, plus de fenêtre), zoom.
- À tester (0.68.3) : contact manuel sous un appareil qui alimente plusieurs départs ; compteur « Circuits comptés » (tore et repère sur le schéma).
- À tester (0.56.0) : synoptique (têtes de groupe) et dans le dossier imprimé, bobines MN / MX, contact IH1 / KM1.

## À tester en priorité (plans)

- Moulures et goulottes : tour de pièce, passage au-dessus des portes, départ des combles, métré (angles) du registre.
- Sanitaires et mobilier, volumes de salle d'eau, commande en tête de lit (Circuit lumière…).
- Mode tablette droitier / gaucher, colonne repliée en icônes, roue des symboles (outils de tracé, déplacement).
- Version autonome sur le terrain : export / import du fichier de plans, plans modifiés des deux côtés.
- Plan → devis avec la colonne « Sous moulure » automatique ; plan → tableau, schéma synoptique.

## Fait en 0.7.111

- Suivi entrées-sorties : la ligne « Comptable » de la synthèse compte les lignes de nature « Comptable » (formule modifiable dans ⚙ Paramètres → Formules de calcul). Une comptabilité existante garde sa formule d'avant.
- Relevé bancaire PDF : les lignes d'en-tête à ignorer se règlent dans ⚙ Paramètres.

## Fonctions marquées BÊTA (utilisables, encore en rodage)

- **Plans électriques** (module Électricien) : à essayer sur de vrais plans.
  - Déplacement des murs (portes et appareils des murs reliés), pièces de forme quelconque.
  - Impression à l'échelle sous Windows / Firefox (A4, A3, A3 en 2 feuilles A4), import d'un PDF en fond de plan.
  - Fait : symboles importés, catégories réglables, devis pré-rempli depuis le plan (ouvrages et ensembles).
- **Correcteur Grammalecte** : à utiliser sur de vrais devis (installation sous Windows, dictionnaire personnel).

- **Suivi entrées-sorties** : port complet de l'ancien « Suivi des factures ».
  - À valider sur les vraies données : reprise de l'ancien fichier `comptabilite.db`, analyse du dossier des factures, années passées identiques à l'ancien logiciel.
- **Rentabilité des chantiers** : à utiliser sur quelques vrais chantiers.
  - Vérifier le lien « temps total » avec le devis dans les deux sens.
  - Vérifier l'import depuis l'Excel et le blocage des doublons.
- **Envoi des factures par e-mail à la plateforme agréée** : à tester en réel, d'abord en mode « manuel ».
- **Envoi par l'API SUPER PDP** (0.7.115) : connexion, dépôt et contrôle validés en bac à sable le 2 novembre 2026 ; reste à voir la facture arriver chez l'acheteur et passer « Encaissée ». À essayer en bac à sable : un client pro (adresse de facturation électronique au format 315143296_XXX en bac à sable), un particulier (facture en « prestation de services »), puis un règlement complet (statut « Encaissée »). À essayer avec une application « bac à sable » SUPER PDP, puis en production.
- **Factur-X EN 16931** : une facture de situation en autoliquidation a été déclarée **valide** par le validateur de SUPER PDP (2 novembre 2026). À refaire sur d'autres cas : facture simple, acompte, avoir, particulier (B2C), TVA réduite.

## À tester sous Windows (testé ici seulement sous Linux)

- La fermeture de l'onglet arrête bien le logiciel (sans fenêtre noire restée ouverte).
- L'icône dans la zone de notification (option) : menu Ouvrir / Quitter, et l'icône disparaît à l'arrêt.
- La sauvegarde faite au bouton « Quitter » (DF artisan + comptabilité).
- L'installation par `installer.bat` : raccourci, icône, copie de l'extension.
- L'impression :
  - position du tampon PAYÉE selon les mises en page ;
  - pied de page renvoyé sous la conclusion sur la page 2 et suivantes ;
  - interligne et police de la description.

## Extension Firefox « Import Prix DF artisan » 4.0

- Signature sur addons.mozilla.org (nouveau module, distribution « sur votre propre site »).
- Après le retrait de `innerHTML` (demandé par Mozilla), à vérifier :
  - l'affichage de la fenêtre de vérification ;
  - l'encadré sur les pages des fournisseurs.
- Test complet sur les sites fournisseurs : prix, EAN, articles à supprimer, préfixes (S)/(R)/(M)/(B).

## À modifier / décider

- **Suivi entrées-sorties** :
  - La comptabilité demande un dossier des factures (PDF) pour démarrer. Il faudrait permettre de l'utiliser sans dossier.
- **Rentabilité** : faut-il garder le signe « ƒ » devant les titres des colonnes calculées ? (En attente de votre décision.)

## En projet (plus tard)

- Envoi par l'API AFNOR (norme XP Z12-013), si besoin pour d'autres plateformes.
- Reprise complète depuis Batifree à l'arrêt de Batifree, avec contrôle que tout est identique.
- Récupération des factures fournisseurs depuis la plateforme agréée, pour la comptabilité.
