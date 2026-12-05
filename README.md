# VAULT DOC — coffre-fort documentaire & circuits d'approbation

Application construite sur le modèle du Portail RH (projet Smarflo) : un coffre-fort
documentaire inspiré de Veeva Vault — stockage de fichiers avec versions, circuits
d'approbation séquentiels, journal d'audit, rôles et permissions.

## Contenu du dépôt

```
vault-doc/
├── README.md                     ← ce fichier
├── docs/
│   ├── vault_flux_et_tables.md   ← LISTE DES TABLES + INSTRUCTIONS DES FLUX DE DONNÉES
│   └── roles.md                  ← configuration de l'onglet Roles (matrices d'accès)
├── python/                       ← 21 scripts des étapes Code (copier-coller dans chaque étape)
├── app/
│   ├── index.html                ← onglet HTML de l'app
│   ├── styles.css                ← onglet CSS
│   └── app.js                    ← onglet JavaScript
└── data/                         ← données d'exemple (import dans l'onglet Data)
    ├── doc_utilisateurs.csv      (6 lignes)
    ├── doc_documents.csv         (6)
    ├── doc_versions.csv          (8)
    ├── doc_workflows.csv         (3)
    ├── doc_taches.csv            (5)
    ├── doc_fichiers.csv          (6 — CONTENU_B64 vide : métadonnées seules)
    └── doc_evenements.csv        (11)
```

## Tables (alias → table)

| Alias | Table | Clé |
|---|---|---|
| `utilisateurs` | `doc_utilisateurs` | USER_ID |
| `documents` | `doc_documents` | DOC_ID |
| `versions` | `doc_versions` | VERSION_ID |
| `workflows` | `doc_workflows` | WF_ID |
| `taches` | `doc_taches` | TACHE_ID |
| `fichiers` | `doc_fichiers` | FICHIER_ID |
| `evenements` | `doc_evenements` | — (journal d'audit) |

Colonnes, valeurs énumérées et formats d'identifiants : voir `docs/vault_flux_et_tables.md`.

## Flux (alias appelés par l'app)

| Flux | Rôle métier |
|---|---|
| `document_deposer` | Dépose un nouveau document (V01) ou une nouvelle version ; statut BROUILLON |
| `document_modifier` | Modifie les métadonnées (propriétaire uniquement) |
| `workflow_demarrer` | Lance le circuit d'approbation séquentiel (1 tâche par approbateur) ; document EN_VALIDATION |
| `workflow_decision` | Approuve / refuse une tâche ; clôture le circuit à la dernière étape ou au premier refus |
| `workflow_annuler` | Annule un circuit en cours (initiateur uniquement) ; document retour BROUILLON |
| `utilisateur_enregistrer` | Crée / modifie un utilisateur (ADMIN) |

Instructions pas à pas de chaque flux (étapes Code / Data Store / Decision / App
Response, filtres, réglages Upsert, payloads de test) : `docs/vault_flux_et_tables.md`.

## Rôles

| Rôle | Accès |
|---|---|
| `LECTEUR` | Consulte les documents APPROUVE uniquement |
| `DEPOSANT` | Dépose des documents/versions, lance et annule ses circuits |
| `APPROBATEUR` | Consulte tout, traite les tâches d'approbation assignées |
| `ADMIN` | Tout + gestion des utilisateurs |

Matrices et configuration de l'onglet Roles : `docs/roles.md`.

## Mise en œuvre dans Smarflo

1. **Tables** : créer le projet `VAULT DOC` puis, dans l'onglet Data de l'app, créer
   les 7 alias/tables (importer les `data/doc_*.csv` pour créer les colonnes et
   disposer d'un jeu de démonstration).
2. **Étapes Code** : créer les fichiers Python du dossier `python/` dans le projet
   (_scripts entiers, copier-coller sans modification — chaque étape est autonome_).
3. **Flux** : créer les 6 flux dans le dossier `Flows` en suivant les tableaux
   d'étapes de `docs/vault_flux_et_tables.md` (types, filtres, clés d'Upsert,
   templates de réponse, chemin KO par défaut de chaque Décision).
4. **App** : coller `app/index.html`, `app/styles.css`, `app/app.js` dans les onglets
   HTML / CSS / JavaScript, puis coller la définition Data (tableau du § 1) et la
   configuration Roles (voir `docs/roles.md`).
5. **Tests** : jouer les payloads de test de `docs/vault_flux_et_tables.md` § 2.1 à 2.6
   (déposer, modifier, démarrer, décider, annuler, utilisateur) puis vérifier
   l'exécution dans `Flows → Executions`.

## Points d'attention

- **Adaptateurs plateforme** : en tête de `app/app.js`, les fonctions `query(...)`,
  `runFlow(...)` et l'identité (sélecteur de démonstration en bas à gauche) sont à
  aligner sur votre version (`app.data.query`, `app.flow.run`, `app.user`,
  `app.access`, `app.can`).
- **Rôles** : contrôlés dans l'interface (onglet Roles + `app.can(...)`), pas dans
  les flux ; les contrôles métier (propriétaire, approbateur désigné, initiateur)
  restent dans les scripts Python.
- **Fichiers** : stockés en base64 dans `doc_fichiers.CONTENU_B64` (conseillé ≤ 2 Mo,
  l'app avertit au-delà) ; pour de gros fichiers, renseigner `FICHIER_URL` externe
  (l'app ouvre l'URL au lieu de reconstruire le binaire).
- **Circuit séquentiel** : une seule tâche A_TRAITER à la fois ; le refus d'une
  tâche clôture le circuit (document REFUSE), l'approbation de la dernière tâche
  clôture le circuit (document APPROUVE).
