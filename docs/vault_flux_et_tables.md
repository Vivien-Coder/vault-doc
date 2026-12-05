# VAULT DOC — tables, alias et flux

Coffre-fort documentaire (type Veeva Vault) : stockage de fichiers, versions, circuits
d'approbation séquentiels, journal d'audit. Même conventions que le Portail RH.

## 1. Onglet Data (alias → table)

| Alias | Table | Clé | Colonnes |
|---|---|---|---|
| `utilisateurs` | `doc_utilisateurs` | USER_ID | USER_ID, NOM, PRENOM, EMAIL, ROLE, EQUIPE, STATUT, CREE_LE |
| `documents` | `doc_documents` | DOC_ID | DOC_ID, TITRE, TYPE_DOC, REFERENCE, VERSION, STATUT, PROPRIETAIRE_ID, DEPARTEMENT, DESCRIPTION, FICHIER_NOM, FICHIER_TYPE, FICHIER_TAILLE, FICHIER_URL, CREE_LE, MODIFIE_LE, MODIFIE_PAR |
| `versions` | `doc_versions` | VERSION_ID | VERSION_ID, DOC_ID, VERSION, FICHIER_NOM, FICHIER_TYPE, FICHIER_TAILLE, FICHIER_URL, NOTES, CREE_LE, CREE_PAR |
| `workflows` | `doc_workflows` | WF_ID | WF_ID, DOC_ID, TYPE_WF, STATUT, NB_TACHES, APPROBATEURS, INITIE_PAR, INITIE_LE, CLOTURE_LE, COMMENTAIRE |
| `taches` | `doc_taches` | TACHE_ID | TACHE_ID, WF_ID, DOC_ID, APPROBATEUR_ID, ORDRE, STATUT, DECISION, COMMENTAIRE, ASSIGNE_LE, TRAITE_LE |
| `fichiers` | `doc_fichiers` | FICHIER_ID | FICHIER_ID, DOC_ID, VERSION, NOM, MIME, TAILLE, CONTENU_B64 |
| `evenements` | `doc_evenements` | — | DOC_ID, HORODATAGE, ACTION, DETAIL, AUTEUR |

Valeurs :
- ROLE = LECTEUR / DEPOSANT / APPROBATEUR / ADMIN · STATUT user = ACTIF / INACTIF
- TYPE_DOC = PROCEDURE / POLITIQUE / MODE_OPERATOIRE / CONTRAT / RAPPORT / AUTRE
- STATUT document = BROUILLON / EN_VALIDATION / APPROUVE / REFUSE / OBSOLETE
- STATUT workflow = EN_COURS / APPROUVE / REFUSE / ANNULE · TYPE_WF = APPROBATION
- STATUT tâche = EN_ATTENTE / A_TRAITER / APPROUVE / REFUSE · DECISION = APPROUVE / REFUSE
- ACTION événement = DOCUMENT_CREE / VERSION_DEPOSEE / DOCUMENT_MODIFIE / WORKFLOW_DEMARRE / APPROBATION / REFUS / WORKFLOW_ANNULE / DOCUMENT_OBSOLETE

Identifiants :
- DOC_ID = `DOC-AAAAMMJJHHMMSS` (généré à la création)
- VERSION = `V01`, `V02`… · VERSION_ID = `DOC_ID_VERSION` (ex. `DOC-20261201100000_V01`)
- FICHIER_ID = `DOC_ID_VERSION` (une ligne par version)
- WF_ID = `WF-AAAAMMJJHHMMSS` · TACHE_ID = `WF_ID_T01`, `WF_ID_T02`…

Stockage des fichiers : le fichier est envoyé par l'app en base64 (`FICHIER_B64`) et stocké
dans `doc_fichiers.CONTENU_B64` ; `FICHIER_URL` vaut alors `fichiers:FICHIER_ID` et l'app
relit le contenu via l'alias `fichiers` pour le télécharger. Pour les fichiers volumineux,
ne pas envoyer `FICHIER_B64` : héberger le fichier en externe (partage, lien signé) et
renseigner `FICHIER_URL` avec l'URL. Recommandation : base64 limité à ~1–2 Mo.

Données d'exemple : `data/doc_*.csv`.

## 2. Flux (alias appelés par l'app)

Rappels communs (identiques au Portail RH)
- Les propriétés se cumulent d'une étape à l'autre ; le **contenu** est remplacé par chaque lecture Data Store → les étapes « Mémoriser » recopient la ligne lue en propriétés (`D_*` document, `W_*` workflow, `T_*` tâche).
- Data Store : pas de mapping. Query → contenu XML ; Insert/Upsert → XML `<data><row><COL>…</COL></row></data>` produit par l'étape Code précédente (`output['content']`).
- **Décision** : propriété `ok` = *Static* `1` ; chemin vert = ok, chemin gris (défaut) → **Réponse KO**.
- **Réponse KO** : Outcome *Error*, Response Data *Nothing*, Message `${message}`.
- **Réponse OK** : Outcome *Success*, Response Data *Template*, Message vide.
- L'app ajoute `MAINTENANT` et `AUTEUR` à chaque appel.
- Chaque étape Code est autonome : copier le script entier (helpers inclus), sans import ni variable globale. Convention : la fonction `step(input)` reçoit `{'properties': …, 'content': …}` et retourne le dict qui devient `output` (`output['content']`, `output['properties']`, `output['message']`).

### 2.1 `document_deposer` — Déposer un document / une nouvelle version

```
Lire la requête → Lire le document → Mémoriser le document → Lire les versions
→ Valider le document → Décision ──ok──▶ Ligne document → Écrire le document → Ligne version → Écrire la version
                                 │                                    → Ligne fichier → Écrire le fichier
                                 │                                    → Ligne événement → Écrire l'événement → Réponse OK
                                 └─défaut─▶ Réponse KO
```

| # | Étape | Type | Réglages |
|---|---|---|---|
| 1 | Lire la requête | Code | `scripts/vault_req.py` |
| 2 | Lire le document | Data Store | Table `doc_documents` · Query · filtre `DOC_ID = ${DOC_ID}` (l'app envoie `-` pour un nouveau document) |
| 3 | Mémoriser le document | Code | `vault_memo_doc.py` → propriétés `D_*` |
| 4 | Lire les versions | Data Store | Table `doc_versions` · Query · filtre `DOC_ID = ${DOC_ID}` |
| 5 | Valider le document | Code | `vault_document_valider.py` — contrôles : titre et type obligatoires, fichier requis, document trouvé (si édition), propriétaire uniquement, pas de dépôt pendant une validation. Calcule VERSION suivante (V01 si nouveau), DOC_ID (`DOC-AAAAMMJJHHMMSS`), FICHIER_ID, FICHIER_URL, STATUT = BROUILLON. Sortie : `ok`, `message`, colonnes document, `VERSION_ID`, `NOTES`, `EV_ACTION`, `EV_DETAIL` |
| 6 | Décision | Decision | Propriété `ok` = Static `1` ; défaut → Réponse KO |
| 7 | Ligne document | Code | `vault_ligne_document.py` |
| 8 | Écrire le document | Data Store | Table `doc_documents` · **Upsert** · Key Columns `DOC_ID` |
| 9 | Ligne version | Code | `vault_ligne_version.py` |
| 10 | Écrire la version | Data Store | Table `doc_versions` · **Insert** |
| 11 | Ligne fichier | Code | `vault_ligne_fichier.py` |
| 12 | Écrire le fichier | Data Store | Table `doc_fichiers` · **Upsert** · Key Columns `FICHIER_ID` |
| 13 | Ligne événement | Code | `vault_ligne_evenement.py` |
| 14 | Écrire l'événement | Data Store | Table `doc_evenements` · **Insert** |
| 15 | Réponse OK | App Response | Success · Template `{ "ok": true, "DOC_ID": "${DOC_ID}", "VERSION": "${VERSION}", "STATUT": "${STATUT}" }` |

Payload de test (nouveau document) :
`{"DOC_ID":"-","TITRE":"Procédure de contrôle qualité","TYPE_DOC":"PROCEDURE","REFERENCE":"PRO-QUAL-002","DEPARTEMENT":"QUALITE","DESCRIPTION":"Mise à jour annuelle","FICHIER_NOM":"pro_qual_002.pdf","FICHIER_TYPE":"application/pdf","FICHIER_B64":"JVBERi0…","MAINTENANT":"2026-12-02T09:00:00.000Z","AUTEUR":"U004"}`
Attendu : ok, `DOC_ID` `DOC-…`, `VERSION` `V01`, `STATUT` `BROUILLON`. Sans titre : « Le titre est obligatoire ».

### 2.2 `document_modifier` — Modifier les métadonnées

```
Lire la requête → Lire le document → Mémoriser le document → Contrôler la modification
→ Décision ──ok──▶ Ligne document → Mettre à jour le document → Ligne événement → Écrire l'événement → Réponse OK
            └─défaut─▶ Réponse KO
```

| # | Étape | Type | Réglages |
|---|---|---|---|
| 1 | Lire la requête | Code | `vault_req.py` |
| 2 | Lire le document | Data Store | `doc_documents` · Query · filtre `DOC_ID = ${DOC_ID}` |
| 3 | Mémoriser le document | Code | `vault_memo_doc.py` |
| 4 | Contrôler la modification | Code | `vault_document_modifier.py` — document trouvé, propriétaire uniquement, pas de modification pendant une validation, titre obligatoire, type valide |
| 5 | Décision | Decision | `ok` = Static `1` ; défaut → Réponse KO |
| 6 | Ligne document | Code | `vault_ligne_document.py` (valeurs modifiées, sinon `D_*`) |
| 7 | Mettre à jour le document | Data Store | `doc_documents` · **Upsert** · Key Columns `DOC_ID` |
| 8 | Ligne événement | Code | `vault_ligne_evenement.py` |
| 9 | Écrire l'événement | Data Store | `doc_evenements` · **Insert** |
| 10 | Réponse OK | App Response | Success · Template `{ "ok": true, "DOC_ID": "${DOC_ID}", "STATUT": "${STATUT}" }` |

Payload de test :
`{"DOC_ID":"DOC-20261201100000","TITRE":"Procédure de contrôle qualité (revue 3)","TYPE_DOC":"PROCEDURE","REFERENCE":"PRO-QUAL-001","DEPARTEMENT":"QUALITE","DESCRIPTION":"Revue annuelle","MAINTENANT":"2026-12-02T09:00:00.000Z","AUTEUR":"U004"}`

### 2.3 `workflow_demarrer` — Lancer le circuit d'approbation

```
Lire la requête → Lire le document → Mémoriser le document → Lire les workflows → Mémoriser les workflows
→ Lire les utilisateurs → Lancer le circuit → Décision ──ok──▶ Ligne workflow → Écrire le workflow
                                              │              → Lignes tâches → Écrire les tâches
                                              │              → Ligne document statut → Mettre à jour le document
                                              │              → Ligne événement → Écrire l'événement → Réponse OK
                                              └─défaut─▶ Réponse KO
```

| # | Étape | Type | Réglages |
|---|---|---|---|
| 1 | Lire la requête | Code | `vault_req.py` (payload : `DOC_ID`, `APPROBATEURS` = liste `U002,U003`, `COMMENTAIRE`) |
| 2 | Lire le document | Data Store | `doc_documents` · Query · filtre `DOC_ID = ${DOC_ID}` |
| 3 | Mémoriser le document | Code | `vault_memo_doc.py` |
| 4 | Lire les workflows | Data Store | `doc_workflows` · Query · filtre `DOC_ID = ${DOC_ID}` |
| 5 | Mémoriser les workflows | Code | `vault_memo_wfs.py` → `WFS_XML` + `NB_EN_COURS` |
| 6 | Lire les utilisateurs | Data Store | `doc_utilisateurs` · Query · filtre `STATUT = ACTIF` |
| 7 | Lancer le circuit | Code | `vault_workflow_valider.py` — document en BROUILLON ou REFUSE, aucun circuit en cours, ≥ 1 approbateur, approbateurs ACTIF avec rôle APPROBATEUR ou ADMIN, distincts, ≠ propriétaire (pas d'auto-approbation). Génère `WF_ID` (`WF-AAAAMMJJHHMMSS`), `NB_TACHES`, `W_*`, `STATUT` document = EN_VALIDATION |
| 8 | Décision | Decision | `ok` = Static `1` ; défaut → Réponse KO |
| 9 | Ligne workflow | Code | `vault_ligne_workflow.py` |
| 10 | Écrire le workflow | Data Store | `doc_workflows` · **Insert** |
| 11 | Lignes tâches | Code | `vault_lignes_taches.py` — une ligne par approbateur (ORDRE 1..n, T01 = A_TRAITER) |
| 12 | Écrire les tâches | Data Store | `doc_taches` · **Insert** (plusieurs lignes dans le contenu) |
| 13 | Ligne document statut | Code | `vault_ligne_document_statut.py` |
| 14 | Mettre à jour le document | Data Store | `doc_documents` · **Upsert** · Key Columns `DOC_ID` |
| 15 | Ligne événement | Code | `vault_ligne_evenement.py` |
| 16 | Écrire l'événement | Data Store | `doc_evenements` · **Insert** |
| 17 | Réponse OK | App Response | Success · Template `{ "ok": true, "WF_ID": "${WF_ID}", "STATUT": "${STATUT}" }` |

Payload de test :
`{"DOC_ID":"DOC-20261201100000","APPROBATEURS":"U002,U003","COMMENTAIRE":"Revue annuelle","MAINTENANT":"2026-12-02T10:00:00.000Z","AUTEUR":"U004"}`
Attendu : ok, `WF_ID` `WF-…`, `STATUT` `EN_VALIDATION`. Avec le propriétaire dans la liste : « Le propriétaire du document ne peut pas l'approuver ».

### 2.4 `workflow_decision` — Approuver / refuser une tâche

```
Lire la requête → Lire la tâche → Mémoriser la tâche → Lire le workflow → Mémoriser le workflow
→ Lire le document → Mémoriser le document → Contrôler la décision
→ Décision ──ok──▶ Ligne tâche → Mettre à jour la tâche → Ligne tâche suivante → Mettre à jour la tâche suivante
            │                          → Ligne workflow → Mettre à jour le workflow
            │                          → Ligne document statut → Mettre à jour le document
            │                          → Ligne événement → Écrire l'événement → Réponse OK
            └─défaut─▶ Réponse KO
```

| # | Étape | Type | Réglages |
|---|---|---|---|
| 1 | Lire la requête | Code | `vault_req.py` (payload : `TACHE_ID`, `DECISION`, `COMMENTAIRE`) |
| 2 | Lire la tâche | Data Store | `doc_taches` · Query · filtre `TACHE_ID = ${TACHE_ID}` |
| 3 | Mémoriser la tâche | Code | `vault_memo_tache.py` → `T_*` + `WF_ID`, `DOC_ID` (« - » si introuvable) |
| 4 | Lire le workflow | Data Store | `doc_workflows` · Query · filtre `WF_ID = ${WF_ID}` |
| 5 | Mémoriser le workflow | Code | `vault_memo_wf.py` → `W_*` |
| 6 | Lire le document | Data Store | `doc_documents` · Query · filtre `DOC_ID = ${DOC_ID}` |
| 7 | Mémoriser le document | Code | `vault_memo_doc.py` → `D_*` |
| 8 | Contrôler la décision | Code | `vault_decision_valider.py` — tâche A_TRAITER, auteur = approbateur désigné, décision APPROUVE/REFUSE, commentaire obligatoire en cas de refus. Calcule : REFUSE → workflow REFUSE + document REFUSE ; APPROUVE dernière tâche → workflow APPROUVE + document APPROUVE ; sinon tâche suivante (`NEXT_*`) = A_TRAITER |
| 9 | Décision | Decision | `ok` = Static `1` ; défaut → Réponse KO |
| 10 | Ligne tâche | Code | `vault_ligne_tache.py` |
| 11 | Mettre à jour la tâche | Data Store | `doc_taches` · **Upsert** · Key Columns `TACHE_ID` |
| 12 | Ligne tâche suivante | Code | `vault_ligne_tache_suivante.py` (active T0n+1 ; sinon réécrit la tâche courante à l'identique) |
| 13 | Mettre à jour la tâche suivante | Data Store | `doc_taches` · **Upsert** · Key Columns `TACHE_ID` |
| 14 | Ligne workflow | Code | `vault_ligne_workflow.py` |
| 15 | Mettre à jour le workflow | Data Store | `doc_workflows` · **Upsert** · Key Columns `WF_ID` |
| 16 | Ligne document statut | Code | `vault_ligne_document_statut.py` |
| 17 | Mettre à jour le document | Data Store | `doc_documents` · **Upsert** · Key Columns `DOC_ID` |
| 18 | Ligne événement | Code | `vault_ligne_evenement.py` |
| 19 | Écrire l'événement | Data Store | `doc_evenements` · **Insert** |
| 20 | Réponse OK | App Response | Success · Template `{ "ok": true, "TACHE_ID": "${TACHE_ID}", "STATUT": "${STATUT}" }` |

Payloads de test :
- `{"TACHE_ID":"WF-20261202110000_T01","DECISION":"APPROUVE","COMMENTAIRE":"","MAINTENANT":"2026-12-02T11:30:00.000Z","AUTEUR":"U002"}` → ok, tâche T02 passe A_TRAITER.
- `{"TACHE_ID":"WF-20261202110000_T01","DECISION":"REFUSE","COMMENTAIRE":"","AUTEUR":"U002"}` → KO « Un commentaire est obligatoire pour un refus ».
- Même payload avec `COMMENTAIRE":"Photos non conformes"` → ok, document REFUSE.

### 2.5 `workflow_annuler` — Annuler un circuit en cours

```
Lire la requête → Lire le workflow → Mémoriser le workflow → Lire le document → Mémoriser le document
→ Contrôler l'annulation → Décision ──ok──▶ Ligne workflow → Mettre à jour le workflow
                          │              → Ligne document statut → Mettre à jour le document
                          │              → Ligne événement → Écrire l'événement → Réponse OK
                          └─défaut─▶ Réponse KO
```

| # | Étape | Type | Réglages |
|---|---|---|---|
| 1 | Lire la requête | Code | `vault_req.py` (payload : `WF_ID`, `COMMENTAIRE`) |
| 2 | Lire le workflow | Data Store | `doc_workflows` · Query · filtre `WF_ID = ${WF_ID}` |
| 3 | Mémoriser le workflow | Code | `vault_memo_wf.py` |
| 4 | Lire le document | Data Store | `doc_documents` · Query · filtre `DOC_ID = ${DOC_ID}` |
| 5 | Mémoriser le document | Code | `vault_memo_doc.py` |
| 6 | Contrôler l'annulation | Code | `vault_annuler.py` — circuit EN_COURS, auteur = initiateur uniquement. Workflow ANNULE, document retour BROUILLON |
| 7 | Décision | Decision | `ok` = Static `1` ; défaut → Réponse KO |
| 8 | Ligne workflow | Code | `vault_ligne_workflow.py` |
| 9 | Mettre à jour le workflow | Data Store | `doc_workflows` · **Upsert** · Key Columns `WF_ID` |
| 10 | Ligne document statut | Code | `vault_ligne_document_statut.py` |
| 11 | Mettre à jour le document | Data Store | `doc_documents` · **Upsert** · Key Columns `DOC_ID` |
| 12 | Ligne événement | Code | `vault_ligne_evenement.py` |
| 13 | Écrire l'événement | Data Store | `doc_evenements` · **Insert** |
| 14 | Réponse OK | App Response | Success · Template `{ "ok": true, "WF_ID": "${WF_ID}", "STATUT": "${STATUT}" }` |

Payload de test :
`{"WF_ID":"WF-20261202110000","COMMENTAIRE":"Fichier erroné","MAINTENANT":"2026-12-02T12:00:00.000Z","AUTEUR":"U005"}`
Attendu : ok, workflow ANNULE, document BROUILLON. Avec `AUTEUR` ≠ initiateur : KO.

### 2.6 `utilisateur_enregistrer` — Créer / modifier un utilisateur (ADMIN)

```
Lire la requête → Valider l'utilisateur → Décision ──ok──▶ Ligne utilisateur → Écrire l'utilisateur → Réponse OK
                                          └─défaut─▶ Réponse KO
```

| # | Étape | Type | Réglages |
|---|---|---|---|
| 1 | Lire la requête | Code | `vault_req.py` |
| 2 | Valider l'utilisateur | Code | `vault_utilisateur.py` — USER_ID, NOM, PRENOM, EMAIL obligatoires, e-mail valide, ROLE dans LECTEUR/DEPOSANT/APPROBATEUR/ADMIN, STATUT ACTIF/INACTIF (ACTIF par défaut) |
| 3 | Décision | Decision | `ok` = Static `1` |
| 4 | Ligne utilisateur | Code | `vault_ligne_utilisateur.py` |
| 5 | Écrire l'utilisateur | Data Store | `doc_utilisateurs` · **Upsert** · Key Columns `USER_ID` |
| 6 | Réponse OK | App Response | Success · Template `{ "ok": true, "USER_ID": "${USER_ID}" }` |

Payload de test : les 8 colonnes de `doc_utilisateurs` (ex. USER_ID `U007`, ROLE `APPROBATEUR`, STATUT `ACTIF`, CREE_LE laissé à l'app).

## 3. Points de vigilance

- Chaque étape Code est autonome : copier le script entier (helpers inclus), sans import ni variable globale.
- Les filtres de requête Data Store s'écrivent comme dans le portail MFT (`COLONNE = ${PROPRIETE}`) ; adapter la syntaxe si votre version diffère.
- Pour un nouveau document, l'app envoie `DOC_ID = "-"` : le filtre de l'étape 2 ne renvoie rien, ce qui est attendu.
- Les rôles ne sont contrôlés que dans l'interface (onglet Roles + `app.can(...)`), pas dans les flux ; les contrôles métier (propriétaire, approbateur désigné, initiateur) restent dans les scripts.
- Le circuit est séquentiel : une seule tâche A_TRAITER à la fois ; la décision de la dernière tâche clôture le workflow et le document passe APPROUVE (ou REFUSE au premier refus).
- Fichiers : `CONTENU_B64` en base64 dans `doc_fichiers` (recommandé ≤ 1–2 Mo) ; au-delà, héberger le fichier en externe et renseigner `FICHIER_URL` (l'app ouvre l'URL au lieu de reconstruire le binaire).
- `doc_utilisateurs.CREE_LE` est réinitialisé à chaque Upsert (pas de lecture préalable dans `utilisateur_enregistrer`) ; ajouter une lecture si cette date doit être conservée.
- L'étape « Ligne tâche suivante » réécrit la tâche courante à l'identique lorsqu'il n'y a pas de tâche suivante (écriture neutre) afin de conserver un chemin unique dans le flux.
