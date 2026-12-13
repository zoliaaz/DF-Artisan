# API de DF artisan

> Fichier généré par `python tests/doc_api.py` à partir du code (`app/parties/*.py`) : ne pas le modifier à la main.

DF artisan est un petit serveur web local : l'interface (navigateur) parle au serveur Python par cette API JSON.
Elle sert à l'interface elle-même ; elle peut aussi servir à des scripts personnels ou à l'extension de navigateur,
mais **elle n'est pas figée** : elle évolue avec le logiciel.

## Règles communes

- Adresse : `http://127.0.0.1:<port>` (port affiché au lancement, 8765 par défaut, noté dans `port.txt`).
  Le serveur n'écoute que sur ce PC (127.0.0.1) et refuse les requêtes dont l'en-tête `Host` n'est pas `localhost` ou `127.0.0.1`.
- Données envoyées et reçues en JSON (UTF-8). Les champs du corps sont listés pour chaque route quand le code les lit
  directement ; les fiches complètes (devis, client…) ont les mêmes champs que ce que renvoie la lecture.
- Toute requête autre que `GET` doit porter l'en-tête **`X-BatiDevis: 1`** (protection contre les pages web
  extérieures qui voudraient écrire dans DF artisan) ; sinon : `403`.
- Si DF artisan est protégé par mot de passe : `401` avec `{"verrou": true}` tant qu'on n'est pas connecté
  (`POST /api/securite/connexion`, cookie `dfa_session`).
- Erreurs : code `400` (ou autre) et `{"erreur": "message lisible"}`.
- `{id}` dans un chemin : identifiant numérique.

169 routes.

## Serveur http

`app/parties/08_serveur_http.py`

### `GET /api/sante`

_Liste ou lit : sante._

## Profils

`app/parties/09_profils.py`

### `GET /api/profils`

_Liste ou lit : profils._

### `POST /api/quitter`

Bouton « Quitter ».

## Extension firefox

`app/parties/10_extension_firefox.py`

### `POST /api/extension`

Extension Firefox « Import Prix DF artisan » : une commande par appel, dans « cmd ». ping (état et profil), list (articles du catalogue, filter / limit), update (prix choisis -> articles), add_article (nouvel article depuis une fiche Sonepar : ref, designation, ean, source, prix, url), get_choices / save_choice (fournisseur coché, EAN, ÷ par référence), record_price / get_history / export_history / clear_history (historique des prix), reprendre_batifree, get_config / set_config.

- Champs du corps : `cmd`, `choisir`, `ref`, `source`, `price`, `date`, `items`, `rows`, `data`, `limit`, `filter`

## Routes application

`app/parties/11_routes_application.py`

### `GET /api/donnees/emplacement`

_Liste ou lit : emplacement._

### `POST /api/donnees/ouvrir-dossier`

Ouvre un dossier de l'installation dans l'explorateur de fichiers (données, sauvegardes, logiciel, réglages).

- Champs du corps : `quoi`

### `POST /api/vie`

_Crée ou lance : vie._

- Champs du corps : `id`

### `POST /api/au-revoir`

_Crée ou lance : au revoir._

- Champs du corps : `id`

### `POST /api/profils`

_Crée ou lance : profils._

- Champs du corps : `nom`, `essai`, `catalogue`

### `POST /api/profils/activer`

_Crée ou lance : activer._

- Champs du corps : `id`

### `POST /api/profils/renommer`

_Crée ou lance : renommer._

- Champs du corps : `id`, `nom`

### `POST /api/profils/supprimer`

Le profil est retiré de la liste ; son dossier est gardé, renommé (rien n'est effacé).

- Champs du corps : `id`

### `POST /api/profils/essai/recreer`

Remet le profil d'essai à neuf (données fictives de départ).

## Routes parametres

`app/parties/12_routes_parametres.py`

### `GET /api/parametres`

_Liste ou lit : parametres._

### `PUT /api/parametres`

page Paramètres ouverte dans un autre onglet avec des paramètres plus anciens : on n'écrase pas

- Champs du corps : `general`, `catalogue`, `devis`, `facture`

## Routes clients batifree

`app/parties/13_routes_clients_batifree.py`

### `GET /api/clients`

_Liste ou lit : clients._

- Paramètres d'adresse : `q`

### `POST /api/clients`

_Crée ou lance : clients._

### `GET /api/clients/{id}`

_Lit l'élément (clients)._

### `POST /api/import/batifree-clients`

_Crée ou lance : batifree clients._

- Champs du corps : `civilites`, `activites`, `analyse`, `chemin`

### `POST /api/import/batifree-entreprise`

Coordonnées et logo de l'entreprise depuis Parametres.mdb de Batifree (table InfoGenerales). analyse : ce qui serait repris ; sinon les champs vides des Paramètres sont remplis (tous si « remplacer »).

- Champs du corps : `analyse`, `remplacer`, `chemin`

### `POST /api/import/batifree-factures`

_Crée ou lance : batifree factures._

### `POST /api/import/batifree-devis`

_Crée ou lance : batifree devis._

- Champs du corps : `interlocuteurs`, `analyse`, `remplacer`, `sorte`, `dossier`

### `PUT /api/clients/{id}`

_Modifie l'élément (clients)._

### `DELETE /api/clients/{id}`

_Supprime l'élément (clients)._

## Routes catalogue

`app/parties/14_routes_catalogue.py`

### `GET /api/articles`

_Liste ou lit : articles._

- Paramètres d'adresse : `q`, `famille`, `categorie`, `archives`, `limite`

### `GET /api/articles/{id}`

_Lit l'élément (articles)._

### `POST /api/articles`

_Crée ou lance : articles._

### `PUT /api/articles/{id}`

_Modifie l'élément (articles)._

### `DELETE /api/articles/{id}`

_Supprime l'élément (articles)._

### `GET /api/ouvrages`

_Liste ou lit : ouvrages._

- Paramètres d'adresse : `q`, `famille`

### `GET /api/ouvrages/{id}`

_Lit l'élément (ouvrages)._

### `POST /api/ouvrages`

_Crée ou lance : ouvrages._

### `POST /api/ouvrages/depuis-tache`

_Crée ou lance : depuis tache._

### `PUT /api/ouvrages/{id}`

_Modifie l'élément (ouvrages)._

### `GET /api/textes`

---------- catalogue : modèles de texte (lignes « Texte » de l'étude) ----------

- Paramètres d'adresse : `q`

### `POST /api/textes`

_Crée ou lance : textes._

- Champs du corps : `texte`, `titre`, `famille`

### `PUT /api/textes/{id}`

_Modifie l'élément (textes)._

- Champs du corps : `titre`, `texte`, `famille`

### `DELETE /api/textes/{id}`

_Supprime l'élément (textes)._

### `GET /api/lots`

_Liste ou lit : lots._

- Paramètres d'adresse : `q`

### `GET /api/lots/{id}`

_Lit l'élément (lots)._

### `GET /api/lots/{id}/lignes`

_Liste ou lit : lignes._

### `POST /api/lots`

_Crée ou lance : lots._

### `PUT /api/lots/{id}`

_Modifie l'élément (lots)._

### `DELETE /api/lots/{id}`

_Supprime l'élément (lots)._

### `DELETE /api/ouvrages/{id}`

_Supprime l'élément (ouvrages)._

### `GET /api/articles/{id}/historique`

Prix de l'article dans tous les devis et factures (aussi les anciens, repris de Batifree) : ses lignes et les fournitures des ouvrages, par l'article ou, à défaut, par la même référence.

### `GET /api/ouvrages/{id}/historique`

Devis (et plus tard factures) où cet ouvrage a été utilisé, avec le prix appliqué.

- Paramètres d'adresse : `tous`

### `POST /api/ouvrages/calcul`

_Crée ou lance : calcul._

- Champs du corps : `coefs`, `elements`

### `GET /api/catalogue/recherche`

_Liste ou lit : recherche._

- Paramètres d'adresse : `q`, `genre`, `famille`

## Routes documents

`app/parties/15_routes_documents.py`

### `GET /api/documents`

_Liste ou lit : documents._

- Paramètres d'adresse : `type`, `q`

### `POST /api/documents`

_Crée ou lance : documents._

### `GET /api/documents/{id}`

_Lit l'élément (documents)._

### `PUT /api/documents/{id}`

_Modifie l'élément (documents)._

### `POST /api/factures`

_Crée ou lance : factures._

### `POST /api/documents/{id}/avoir`

_Crée ou lance : avoir._

### `POST /api/documents/{id}/corriger`

_Crée ou lance : corriger._

### `GET /api/documents/{id}/controle`

Avant de valider une facture : ce qui manque, et le numéro qu'elle va prendre.

### `GET /api/documents/{id}/facturx.xml`

_Liste ou lit : facturx.xml._

### `POST /api/documents/{id}/emettre`

_Crée ou lance : emettre._

- Champs du corps : `date_doc`

### `POST /api/documents/{id}/reglements`

_Crée ou lance : reglements._

### `DELETE /api/reglements/{id}`

_Supprime l'élément (reglements)._

### `GET /api/devis/{id}/facturation`

Ce qui a déjà été facturé sur un devis : factures, acomptes, avoirs.

### `POST /api/documents/{id}/dupliquer`

_Crée ou lance : dupliquer._

### `DELETE /api/documents/{id}`

_Supprime l'élément (documents)._

## Suppression facture

`app/parties/16_suppression_facture.py`

### `GET /api/factures/derniere-emise`

_Liste ou lit : derniere emise._

### `POST /api/factures/supprimer-emise`

_Crée ou lance : supprimer emise._

- Champs du corps : `id`

### `GET /api/documents/{id}/associes`

L'affaire de ce document : le devis d'origine (en remontant), toutes ses factures (acomptes, situations, solde), les avoirs et les copies ; avec le récapitulatif montant total / facturé / payé / reste à payer.

### `POST /api/documents/{id}/mentions-batifree`

Facture reprise de Batifree (déjà émise) : autoliquidation et mention TVA réduite étaient dans le modèle ou la conclusion de Batifree ; elles se corrigent ici pour que la facture soit comme l'original.

### `POST /api/documents/{id}/tampon`

Case « Tampon Payée + signature » d'une facture (modifiable même validée : ce n'est pas le contenu de la facture).

- Champs du corps : `valeur`

### `GET /api/documents/{id}/rendu`

_Liste ou lit : rendu._

- Paramètres d'adresse : `modele`

### `POST /api/calcul`

_Crée ou lance : calcul._

- Champs du corps : `postes`, `acompte_pct`, `autoliquidation`, `echeancier`, `lignes`

### `GET /api/documents/{id}/analyse`

_Liste ou lit : analyse._

### `GET /api/chantiers/devis`

Rentabilité des chantiers : ce que DF artisan sait d'un devis (ou d'une facture) par son numéro.

- Paramètres d'adresse : `numero`

### `GET /api/documents/{id}/achats`

_Liste ou lit : achats._

### `GET /api/documents/{id}/achats-catalogue`

Fournitures du devis comparées au catalogue (pour y reporter les prix d'achat du devis).

### `POST /api/articles/maj-prix`

Prix d'achat repris d'un devis : articles mis à jour (et prix de vente recalculé), ou créés.

- Champs du corps : `maj`, `creer`

### `POST /api/articles/par-ids`

Fiches des articles utilisés dans un devis (pour voir si la ligne a été modifiée par rapport au catalogue).

- Champs du corps : `ids`

### `POST /api/articles/{id}/depuis-devis`

Fiche article mise à jour avec ce qui a été modifié dans le devis (réf., désignation, unité, prix d'achat).

- Champs du corps : `recalculer`, `prix_achat`

## Communes

`app/parties/17_communes.py`

### `GET /api/communes`

_Liste ou lit : communes._

- Paramètres d'adresse : `ville`, `cp`

### `GET /api/champs-libres/usage`

Nombre de documents où chaque champ libre est rempli (pour prévenir avant de le renommer ou le retirer).

### `GET /api/communes/etat`

_Liste ou lit : etat._

### `POST /api/communes/telecharger`

_Crée ou lance : telecharger._

### `GET /api/modeles`

_Liste ou lit : modeles._

- Paramètres d'adresse : `type`

### `POST /api/modeles`

_Crée ou lance : modeles._

### `PUT /api/modeles/{id}`

_Modifie l'élément (modeles)._

### `POST /api/modeles/{id}/defaut`

Conclusion proposée par défaut (factures) : placée en tête de la liste.

### `DELETE /api/modeles/{id}`

_Supprime l'élément (modeles)._

## Familles

`app/parties/18_familles.py`

### `GET /api/familles`

_Liste ou lit : familles._

- Paramètres d'adresse : `genre`

### `GET /api/familles/arbre`

Les familles et sous-familles des articles (ou des ouvrages), avec leur nombre d'éléments (sous-familles comprises).

- Paramètres d'adresse : `genre`

### `POST /api/familles/creer`

_Crée ou lance : creer._

- Champs du corps : `genre`, `famille`

### `POST /api/familles/appliquer`

Met la même famille à plusieurs articles (ou ouvrages) d'un coup ; famille vide = sans famille.

- Champs du corps : `genre`, `famille`, `ids`

### `POST /api/familles/renommer`

_Crée ou lance : renommer._

- Champs du corps : `genre`, `ancien`, `nouveau`

### `POST /api/familles/supprimer`

Supprime une famille : ses éléments passent dans la famille du dessus (ou sans famille), ses sous-familles remontent d'un niveau.

- Champs du corps : `genre`, `famille`

### `POST /api/import/batifree`

_Crée ou lance : batifree._

### `POST /api/choisir-fichier`

Ouvre la fenêtre Windows « Ouvrir » sur ce PC et renvoie le chemin choisi (un navigateur ne peut pas donner le chemin complet d'un fichier, d'où ce détour).

- Champs du corps : `type`, `initial`

## Mise a jour

`app/parties/19_mise_a_jour.py`

### `GET /api/main-oeuvre/usage`

Nombre d'ouvrages du catalogue qui utilisent chaque taux de main d'œuvre.

### `GET /api/main-oeuvre/ouvrages`

Ouvrages du catalogue qui utilisent un taux de main d'œuvre (pour les retrouver avant de l'archiver).

- Paramètres d'adresse : `code`

### `POST /api/main-oeuvre/remplacer`

Change le taux de main d'œuvre de tous les ouvrages qui utilisent l'ancien (avant de le supprimer).

- Champs du corps : `ancien`, `nouveau`

### `GET /api/mise-a-jour`

Versions de DF artisan trouvées dans Téléchargements et sur le Bureau (fichiers BatiDevis*.zip).

### `POST /api/mise-a-jour/installer`

_Crée ou lance : installer._

- Champs du corps : `sans_relance`, `chemin`

## Pdf

`app/parties/20_pdf.py`

### `POST /api/documents/{id}/pdf`

Crée le PDF du devis dans le dossier des PDF (Paramètres), avec les mêmes marges et pages que l'aperçu.

- Champs du corps : `ouvrir`, `sans_prix`

## Plateforme agreee

`app/parties/21_plateforme_agreee.py`

### `POST /api/documents/{id}/controle-superpdp`

Contrôle du PDF Factur-X par le validateur de SUPER PDP (sans envoyer la facture) : règles en échec.

### `GET /api/envoi/etat`

_Liste ou lit : etat._

### `POST /api/documents/{id}/encaissee-pa`

Signaler (à nouveau) à SUPER PDP que la facture est encaissée.

### `POST /api/superpdp/recevoir`

Factures reçues sur SUPER PDP depuis la dernière fois : enregistrées en PDF dans le dossier choisi (Paramètres > Plateforme agréée), pour que l'analyse du dossier des factures les lise comme les autres.

### `POST /api/superpdp/secret`

Secret de l'application SUPER PDP : chiffré dans ce PC, jamais renvoyé à la page.

- Champs du corps : `secret`

### `POST /api/superpdp/essai`

Essai de connexion avec l'identifiant de la page (pas encore enregistré) et le secret enregistré.

- Champs du corps : `superpdp_client_id`

### `POST /api/documents/{id}/statut-pa`

Dernier statut de la facture chez SUPER PDP (déposée, mise à disposition, approuvée, refusée…).

### `POST /api/envoi/mot-de-passe`

Mot de passe d'application de l'adresse d'envoi : chiffré dans ce PC, jamais renvoyé à la page.

- Champs du corps : `mot_de_passe`

### `POST /api/envoi/essai`

E-mail d'essai à sa propre adresse, avec les paramètres de la page (pas encore enregistrés).

- Champs du corps : `envoi_pa_adresse`

### `POST /api/documents/{id}/envoyer-pa`

Envoi (ou nouvel envoi) à la plateforme agréée, à la demande : on attend le résultat.

### `POST /api/export/donnees`

Toutes les données dans un classeur Excel (Paramètres > Général > Exporter les données).

- Champs du corps : `chemin`

### `POST /api/fichier/ouvrir`

Ouvre un classeur exporté par DF artisan.

- Champs du corps : `chemin`

### `POST /api/pdf/ouvrir`

Ouvre un PDF qui vient d'être créé (Paramètres : « demander s'il faut l'ouvrir »).

- Champs du corps : `chemin`

### `POST /api/sauvegarde`

« Enregistrer une copie dans… » : un dossier choisi (clé USB, OneDrive…)

- Champs du corps : `dossier`

### `GET /api/sauvegardes`

Sauvegardes du dossier « sauvegardes » (les plus récentes d'abord).

### `POST /api/sauvegardes/infos`

_Crée ou lance : infos._

- Champs du corps : `chemin`, `secret`

### `POST /api/sauvegardes/restaurer`

Remplace toutes les données par celles d'une sauvegarde (une sauvegarde de l'état actuel est faite avant).

- Champs du corps : `chemin`, `secret`

### `POST /api/sauvegardes/restaurer-suivi`

Remet le suivi des factures comme dans une sauvegarde « suivi_… » (l'état actuel est sauvegardé avant, sauf si DF artisan vient d'être restauré : sa sauvegarde « avant_restauration » contient déjà le suivi).

- Champs du corps : `chemin`, `sans_avant`, `secret`

### `POST /api/afnor/secret`

Secret (client_secret) de l'API AFNOR : chiffré dans ce PC, jamais renvoyé à la page.

- Champs du corps : `secret`

### `POST /api/afnor/essai`

Essai de connexion à l'API AFNOR avec les réglages de la page (pas encore enregistrés) et le secret enregistré.

### `POST /api/afnor/annuaire`

Fiche de l'annuaire (Directory Service) pour un SIREN.

- Champs du corps : `siren`

## Securite

`app/parties/22_securite.py`

### `GET /api/securite/etat`

_Liste ou lit : etat._

### `POST /api/securite/connexion`

_Crée ou lance : connexion._

- Champs du corps : `mot_de_passe`

### `POST /api/securite/recuperer`

Mot de passe oublié : le code de récupération permet d'en choisir un nouveau.

- Champs du corps : `nouveau`, `code`

### `POST /api/securite/definir`

Premier mot de passe : clé des copies tirée au hasard, code de récupération donné une fois.

- Champs du corps : `mot_de_passe`, `verrou`, `chiffrer_copies`

### `POST /api/securite/changer`

_Crée ou lance : changer._

- Champs du corps : `ancien`, `nouveau`

### `POST /api/securite/code`

Nouveau code de récupération (l'ancien ne marche plus pour les prochaines copies).

- Champs du corps : `mot_de_passe`

### `POST /api/securite/options`

_Crée ou lance : options._

- Champs du corps : `verrou`, `chiffrer_copies`

### `POST /api/securite/retirer`

Retire le mot de passe. La clé reste sur ce PC : les sauvegardes déjà chiffrées s'y restaurent toujours.

- Champs du corps : `mot_de_passe`

### `POST /api/securite/verrouiller`

Verrouiller maintenant : toutes les sessions de ce profil sont fermées.

## Grammalecte

`app/parties/24_grammalecte.py`

### `GET /api/grammalecte/etat`

_Liste ou lit : etat._

### `POST /api/grammalecte/installer`

Installe Grammalecte depuis grammalecte.net, ou depuis un fichier .zip déjà téléchargé (« chemin »).

- Champs du corps : `chemin`

### `POST /api/grammalecte/verifier`

textes : liste de textes (lignes séparées par \n) ; renvoie pour chacun ses fautes : {debut, fin, type: orthographe | grammaire, message, suggestions} (positions dans le texte envoyé).

- Champs du corps : `textes`

## Plans

`app/parties/25_plans.py`

### `GET /api/plans`

Plans, études d'éclairement, tableaux électriques et schémas (genre=plan|eclairage|etiquettes (tableaux électriques)|schema (interphone, portail) ; sans genre : tous), filtrés par client ou devis.

- Paramètres d'adresse : `genre`

### `GET /api/plans/{id}`

_Lit l'élément (plans)._

### `POST /api/plans`

_Crée ou lance : plans._

### `PUT /api/plans/{id}`

_Modifie l'élément (plans)._

- Champs du corps : `_modifie_le`, `donnees`

### `DELETE /api/plans/{id}`

_Supprime l'élément (plans)._

### `POST /api/plans/{id}/dupliquer`

_Crée ou lance : dupliquer._

### `GET /api/plans/{id}/materiel`

Liste du matériel du plan (nombre de chaque appareil, par pièce et en tout ; départs par circuit) : format d'échange prévu pour pré-remplir un devis plus tard.

## Contacts

`app/parties/26_contacts.py`

### `POST /api/contacts/analyser`

texte du fichier (.vcf ou .csv) -> liste : nouveau client, ou client existant et ce qui lui serait ajouté.

- Champs du corps : `texte`, `nom_fichier`

### `POST /api/contacts/importer`

Crée les nouveaux clients ; pour les clients existants, ne remplit que les champs vides (rien n'est écrasé).

- Champs du corps : `contacts`

### `GET /api/contacts/export`

Tous les clients en vCard 3.0 (.vcf : Google Contacts, Outlook, téléphone) ou en CSV au format de Google Contacts.

- Paramètres d'adresse : `format`

## Reseau

`app/parties/27_reseau.py`

### `GET /api/reseau`

_Liste ou lit : reseau._

### `POST /api/reseau`

Ouvrir ou fermer l'accès des autres appareils du réseau local (depuis le PC seulement).

- Champs du corps : `actif`

## Documents libres

`app/parties/28_documents_libres.py` — Documents libres : attestations, formulaires de maintenance… sur un modèle entièrement personnalisé

### `GET /api/documents-libres`

Modèles de documents libres (attestations, formulaires…) et nom de leur onglet dans le catalogue.

### `GET /api/documents-libres/(l[0-9a-z]+)`

Un modèle de document libre (avec sa mise en page).

### `POST /api/documents-libres`

Nouveau modèle de document libre.

- Champs du corps : `mp`, `nom`

### `PUT /api/documents-libres/(l[0-9a-z]+)`

Renomme le modèle et/ou enregistre sa mise en page.

- Champs du corps : `nom`, `mp`

### `POST /api/documents-libres/(l[0-9a-z]+)/dupliquer`

Copie d'un modèle de document libre.

### `DELETE /api/documents-libres/(l[0-9a-z]+)`

Supprime un modèle de document libre.

### `GET /api/documents-libres/rendu`

Document libre rempli : ?modele=…&client=…&devis=…&facture=… (client, devis et facture facultatifs).

- Paramètres d'adresse : `modele`

### `POST /api/documents-libres/pdf`

Crée le PDF d'un document libre dans le dossier des PDF des devis (sous-dossier « Documents »).

- Champs du corps : `ouvrir`

## Symboles

`app/parties/29_symboles.py` — Symboles du schéma unifilaire, pictogrammes des étiquettes et symboles du plan, en fichiers .svg : ceux du logiciel

### `GET /api/symboles`

Les fichiers .svg des symboles : ceux du logiciel, puis ceux de l'utilisateur (qui l'emportent).

### `POST /api/symboles/ouvrir`

Crée le dossier des symboles de l'utilisateur (avec un mode d'emploi) et l'ouvre dans l'explorateur.

## Import excel

`app/parties/30_import_excel.py`

### `POST /api/import/excel/modele`

Enregistre le modèle d'import vide (classeur au format d'échange, avec ses explications).

- Champs du corps : `chemin`

### `POST /api/import/excel/analyse`

Aperçu : l'import fait puis annulé (rien n'est écrit) ; ouvre le choix du fichier s'il n'est pas donné.

- Champs du corps : `maj`, `forcer`, `chemin`

### `POST /api/import/excel`

Import réel du classeur (une sauvegarde est faite juste avant).

- Champs du corps : `maj`, `forcer`, `chemin`

## Pdf tableau

`app/parties/31_pdf_tableau.py`

### `POST /api/tableau/pdf`

_Crée ou lance : pdf._

- Champs du corps : `chemin`, `html`, `nom`

## Interventions

`app/parties/32_interventions.py`

### `GET /api/interventions`

Problèmes suivis (le plus récemment actif d'abord), avec leur nombre de contacts, de passages et de retours ; filtres : client_id, statut.

- Paramètres d'adresse : `client_id`, `statut`

### `GET /api/interventions/contacts`

Tous les contacts des fiches client (nom, fonction, adresse, ville) avec leur client : pour choisir directement un contact (une résidence…) en créant un problème.

### `GET /api/interventions/{id}`

_Lit l'élément (interventions)._

### `POST /api/interventions`

_Crée ou lance : interventions._

### `PUT /api/interventions/{id}`

_Modifie l'élément (interventions)._

### `DELETE /api/interventions/{id}`

_Supprime l'élément (interventions)._

### `POST /api/interventions/{id}/evenements`

_Crée ou lance : evenements._

### `PUT /api/interventions/evenements/{id}`

_Modifie l'élément (evenements)._

### `DELETE /api/interventions/evenements/{id}`

_Supprime l'élément (evenements)._
