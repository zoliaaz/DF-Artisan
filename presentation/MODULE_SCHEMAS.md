# Module Schémas interphone / portail — où on en est

État au 25 novembre 2026 (version 0.70.12). Module **ALPHA** : utilisable pour essayer, en pause.
Mode d'emploi complet : `web/aide/documentation.md`, partie « Schémas interphone / portail ».

## À quoi il sert

Dessiner une installation d'interphone, de visiophone, de contrôle d'accès (Vigik) ou de portail, neuve ou
existante, comme un schéma papier : des appareils à bornes reliés par des câbles, puis chaque fil de borne à borne.
Pas de bibliothèque de références (elles deviennent vite obsolètes) : des modèles génériques à adapter selon la
notice, et vos propres modèles enregistrés.

## Ce qui est fait (0.69.0 à 0.69.2)

- Activation : Paramètres > Général > Module électricien > « Schémas interphone / portail » (décoché d'origine).
- Appareils : modèles génériques, vos modèles, ou un bloc générique avec N bornes. Pour chaque borne : repère, rôle,
  câble imposé (ex. coaxial). Pour chaque appareil : longueur max selon la notice et état (neuf, existant, à
  remplacer, en panne).
- Liaisons : type de câble (liste modifiable), longueur, fils avec couleur et repère, bouton « Même repère ».
- Deux vues : synoptique et multifilaire. Tracé automatique à angle droit, points de jonction, bornes traversées.
- Groupes : un cadre pointillé autour de plusieurs appareils (ex. les modules d'une platine de rue).
- Alertes : nombre de conducteurs, longueur max, câble imposé, chute de tension (facultatif).
- Nomenclature ; impression avec cartouche en A4, A3, A3 en 2 A4 ou grand format sur plusieurs A4 à coller ;
  rattachement client / devis / adresse.
- Bouton « ? » (et touche ?) : mode d'emploi du module, lien vers la documentation complète.
- Couleurs normées des fils d'après le câble (SYT1, PTT 298, Cat, énergie), couleur personnalisée ; bornes à leur
  place réelle ; modèles génériques modifiables ou retirés ; au doigt (tablette).
- Version web autonome : `python outils/fabriquer_schemas_web.py` (dossier `schemas-web/`), pas encore mise en ligne.

## Idées non faites (si on reprend)

- **Systèmes** : un champ « Système » sur l'appareil (ex. Urmet 5 fils 1-2-3-6-T, Urmet 2Voice, Urmet BIBUS,
  4+n générique, bus 2 fils générique), qui donnerait ses bornes et ses longueurs max par câble. Les données sont
  à reprendre du classeur technique Urmet (préconisations de câble BIBUS, tableaux 2Voice, dépannage 5 fils), en
  notant la page de chaque valeur. Plus un champ libre « Marque / référence » pour la nomenclature.
- Passage au devis (câbles et appareils).
- Bus en série : longueur cumulée sur plusieurs liaisons.

## Pour le développeur

- Code : `web/js/schemas.js`, styles `si-…` dans `web/style.css`, tests `tests/test_schemas.py`.
- Données : table `plans` avec `genre = 'schema'`. Le format est décrit dans `ARCHITECTURE.md`.
- Modèles et câbles : `PARAMS.schemas` (`modeles`, `cables`).
- Tracé : `schRouteur` (A* sur une grille de 10), `schRouterMultifilaire`, `schRouterSynoptique`, avec un cache.
