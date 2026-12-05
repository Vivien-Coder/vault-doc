# VAULT DOC — rôles et accès

À configurer dans l'onglet **Roles** de l'app (les rôles limitent ce que chaque
utilisateur peut faire : chaque rôle liste ses tables et ses actions). S'il n'y a
aucun rôle, tout le monde peut tout utiliser ; builders et admins ont toujours
tous les accès. Dans le code, `app.access` contient le rôle de l'utilisateur et
`app.can('alias')` indique si une table ou une action est autorisée — l'app
n'affiche que les pages et boutons correspondants.

## Rôles (colonne ROLE de `doc_utilisateurs`)

| Rôle | Périmètre |
|---|---|
| `LECTEUR` | Consulte uniquement les documents APPROUVE et leur historique |
| `DEPOSANT` | Dépose des documents et des versions, modifie ses métadonnées, lance et annule ses circuits d'approbation |
| `APPROBATEUR` | Consulte tous les documents, traite les tâches d'approbation qui lui sont assignées |
| `ADMIN` | Tout, plus la gestion des utilisateurs et la mise au rebut (OBSOLETE) |

## Matrice tables × rôles (lecture)

| Alias | LECTEUR | DEPOSANT | APPROBATEUR | ADMIN |
|---|---|---|---|---|
| `documents` | APPROUVE seulement | ses documents + APPROUVE | tous | tous |
| `versions` | APPROUVE seulement | ses documents + APPROUVE | tous | tous |
| `workflows` | — | ses circuits | tous | tous |
| `taches` | — | ses circuits | assignées à lui | toutes |
| `fichiers` | APPROUVE seulement | ses documents + APPROUVE | tous | tous |
| `evenements` | APPROUVE seulement | ses documents + APPROUVE | tous | tous |
| `utilisateurs` | — | — | — | tous |

## Matrice actions (flux) × rôles

| Action (alias du flux) | LECTEUR | DEPOSANT | APPROBATEUR | ADMIN |
|---|---|---|---|---|
| `document_deposer` | — | ✔ | — | ✔ |
| `document_modifier` | — | ✔ (ses documents) | — | ✔ |
| `workflow_demarrer` | — | ✔ (ses documents) | — | ✔ |
| `workflow_decision` | — | — | ✔ (ses tâches) | ✔ |
| `workflow_annuler` | — | ✔ (ses circuits) | — | ✔ |
| `utilisateur_enregistrer` | — | — | — | ✔ |

## Configuration de l'onglet Roles

Créer 4 rôles et lister pour chacun ses tables et actions :

- **LECTEUR** — tables : `documents`, `versions`, `fichiers`, `evenements` ; actions : aucune.
- **DEPOSANT** — tables : `documents`, `versions`, `workflows`, `taches`, `fichiers`, `evenements` ; actions : `document_deposer`, `document_modifier`, `workflow_demarrer`, `workflow_annuler`.
- **APPROBATEUR** — tables : `documents`, `versions`, `workflows`, `taches`, `fichiers`, `evenements` ; actions : `workflow_decision`.
- **ADMIN** — toutes les tables ; toutes les actions + `utilisateur_enregistrer`.

## Filtres d'affichage côté app (déjà codés dans `app.js`)

- LECTEUR : liste des documents filtrée sur `STATUT == 'APPROUVE'` ; pages « Validations » et « Administration » masquées.
- DEPOSANT : ses documents en priorité ; page « Validations » masquée s'il n'a pas de tâches ; ne voit que les circuits qu'il a initiés dans « Circuits ».
- APPROBATEUR : page « Validations » avec ses tâches A_TRAITER ; tous les documents visibles.
- ADMIN : tout, plus la page « Administration » (création/modification d'utilisateurs, mise au rebut `DOCUMENT_OBSOLETE`).

Note : le filtrage fin « mes documents / mes tâches » est fait dans le JavaScript
(`PROPRIETAIRE_ID == moi`, `APPROBATEUR_ID == moi`) ; l'onglet Roles contrôle
les tables et actions disponibles. Les rôles ne sont pas contrôlés dans les flux.
