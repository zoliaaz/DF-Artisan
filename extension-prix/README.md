# Import Prix DF artisan (v4.5)

Extension Firefox qui recherche les prix fournisseurs (Sonepar, Rexel, Matériel-Elec, Bricomarché)
et met à jour le **catalogue de DF artisan**. Version adaptée de l'extension « Import Prix Batifree » (v3.9) :
le « pont » Windows (native_host.py, pyodbc, Catalogue.mdb) n'est plus utile, l'extension parle directement
au serveur de DF artisan (http://localhost:8765).

## Installation
1. DF artisan doit être lancé (raccourci du Bureau).
2. Firefox → `about:debugging#/runtime/this-firefox` → *Charger un module temporaire* → choisir
   `manifest.json` de ce dossier (à refaire à chaque redémarrage de Firefox pour un module temporaire).
3. Réglages de l'extension (⚙️) : vérifier l'adresse de DF artisan et indiquer le magasin Bricomarché,
   puis « Tester la connexion ».

L'ancienne extension « Import Prix Batifree » peut être retirée : celle-ci la remplace (autre identifiant,
les deux peuvent coexister pendant la transition).

## Ce qui change par rapport à la version Batifree
- Les prix choisis sont écrits dans les articles de DF artisan : prix tarif, prix d'achat (avec la remise)
  et prix de vente (frais généraux × marge de l'article). Pas de mode simulation : une sauvegarde du
  catalogue est faite avant les mises à jour (au plus une par heure), restaurable dans Réglages > Général.
- « (ARTICLE A SUPPRIMER) » devant la désignation archive l'article dans DF artisan (il revient si on retire la mention).
- Le préfixe (S)/(R)/(M)/(B) de la désignation renseigne aussi le fournisseur de l'article ; l'EAN choisi va dans sa fiche.
- Les choix (source, EAN, prix à l'unité) et l'historique des prix sont gardés par DF artisan, dans le dossier
  `prix_fournisseurs` du profil ; la première fois, ceux de `C:\BatifreePont` sont repris.

## EAN lus sur Sonepar sans DF artisan
Sur une fiche produit Sonepar, l'EAN est enregistré pour la référence fabricant. Si DF artisan est fermé, l'extension
le garde (🕓 à côté de l'EAN) et l'enregistre dès que DF artisan répond (vérifié toutes les 2 minutes et au
démarrage de Firefox). Depuis la 0.56 de DF artisan, fermer son onglet ne l'arrête plus (sauf si c'est réglé dans
Paramètres > Général) : il reste lancé pour l'extension.

## Ajouter un article au catalogue depuis Sonepar (v4.5)
Dans l'encadré « Comparaison fournisseurs » d'une fiche produit Sonepar : case **Ajouter au catalogue DF artisan**.
Une petite bulle demande le fournisseur (Sonepar, Rexel ou Matériel-Elec, avec leur prix s'il est déjà affiché),
la référence fabricant et la désignation (lues sur la fiche, modifiables). « Ajouter » crée l'article dans DF artisan
(fournisseur, EAN, prix du fournisseur choisi, cherché s'il n'est pas encore connu) et coche ce fournisseur pour lui
dans la page de revue. Une référence déjà au catalogue n'est pas modifiée (« Déjà au catalogue »).

## Pour modifier l'extension (site d'un fournisseur qui change)
Tout ce qui lit les sites est dans `background.js` (et `content.js` pour la page produit Sonepar).
L'échange avec DF artisan est dans `df.js` (une seule fonction, `appelDF`).

## Confidentialité
L'extension utilise vos connexions aux sites des fournisseurs (cookies de Firefox ; pour Rexel, le jeton de
connexion et le n° de compte sont gardés dans le stockage de l'extension, sur ce PC). Rien n'est envoyé
ailleurs qu'aux sites des fournisseurs et à DF artisan sur ce PC.
