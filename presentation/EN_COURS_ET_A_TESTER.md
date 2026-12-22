# DF artisan — fonctions en projet, à tester ou à modifier

État au 25 novembre 2026 (version 0.70.12)

## Schémas interphone / portail (0.69.0, ALPHA)

- En pause : où on en est et idées non faites dans `presentation/MODULE_SCHEMAS.md`.
- À tester : un vrai chantier (platine, postes, alimentation, gâche, Vigik) en synoptique puis multifilaire ; fils tirés de borne à borne ; alertes (conducteurs, longueur max, coaxial, chute de tension) ; impression.
- À tester (0.70.0) : couleurs normées (SYT1 ≤ 3 paires : blanc/rouge, bleu/bleu clair, jaune/gris, à vérifier sur vos tourets) ; bornes à leur place réelle ; modèles génériques retirés / modifiés ; au doigt sur la tablette ; version web autonome (dist/schemas-interphone).
- À tester (0.69.6) : impression A3 en 2 A4 et grand format sur plusieurs A4 (vraie imprimante : marges, collage).
- À tester (0.69.2) : tracé automatique (jonctions, bornes traversées, croisements) sur un vrai schéma 4+n ; clic borne puis borne.
- À tester (0.69.1) : groupes (cadre pointillé) — Maj + clic, Grouper, glisser le cadre, clic droit \> Ajouter au groupe.
- Plus tard : vos modèles d'appareils par marque (bornes et longueurs max d'après les notices), version web autonome (comme les plans), passage au devis (câbles et appareils).

## 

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
- **Envoi par l'API SUPER PDP** (0.7.115) : connexion, dépôt et contrôle validés en bac à sable le 2 novembre 2026 ; reste à voir la facture arriver chez l'acheteur et passer « Encaissée ». À essayer en bac à sable : un client pro (adresse de facturation électronique au format 315143296\_XXX en bac à sable), un particulier (facture en « prestation de services »), puis un règlement complet (statut « Encaissée »). À essayer avec une application « bac à sable » SUPER PDP, puis en production.
- **Factur-X EN 16931** : une facture de situation en autoliquidation a été déclarée **valide** par le validateur de SUPER PDP (2 novembre 2026). À refaire sur d'autres cas : facture simple, acompte, avoir, particulier (B2C), TVA réduite.

## 

## À modifier / décider

- **Rentabilité** : faut-il garder le signe « ƒ » devant les titres des colonnes calculées ? (En attente de votre décision.)

## En projet (plus tard)

- Envoi par l'API AFNOR (norme XP Z12-013), si besoin pour d'autres plateformes.
- Récupération des factures fournisseurs depuis la plateforme agréée, pour la comptabilité.
