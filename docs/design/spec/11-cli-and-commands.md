# 11 — CLI, commandes et hooks

Le cœur est le CLI `peo`. Le plugin Claude Code n'est qu'une interface : ses skills appellent le CLI, présentent les résultats et posent les questions. Tout ce que fait un skill doit être faisable sans Claude Code, en CI ou dans un terminal.

## 1. Conventions communes

### 1.1 Options globales

| Option | Effet | Défaut |
|---|---|---|
| `--project DIR` | Racine du projet | répertoire courant, remonté jusqu'à la racine git |
| `--json` | Sortie dans l'enveloppe JSON (1.2) sur stdout ; messages humains sur stderr | désactivé |
| `--catalog SOURCE` | Chemin local ou `URL@ref` du catalogue | `[catalog]` de `peo.toml`, sinon catalogue embarqué dans le paquet |
| `--no-color`, `-v`, `-q` | Affichage | |

### 1.2 Enveloppe JSON

```json
{
  "schema": 1,
  "command": "select",
  "ok": true,
  "data": { },
  "warnings": [ { "code": "W_CATALOG_EXPIRED", "message": "...", "ref": "mcp:serena" } ],
  "errors": []
}
```

`data` a un schéma par commande (dossier [schemas/](schemas/)). Les codes d'avertissement et d'erreur sont stables : un skill ou un script peut s'y fier, pas aux messages.

Un avertissement porte `code`, `message` et ce qu'il concerne (précisé le 2026-11-12, P1.7) : `ref` pour une entrée du catalogue, `path` pour un fichier du projet, relatif à la racine. Avec ou sans `--json`, chaque avertissement et chaque erreur est aussi écrit sur stderr, une ligne préfixée par son code : `<code> <path ou ref>: <message>` pour un avertissement, `<code>: <message>` pour une erreur. Un message tient toujours sur une ligne : un nom de fichier ne peut ni la casser ni en imiter une autre.

### 1.3 Codes de sortie

| Code | Sens |
|---|---|
| 0 | Succès |
| 1 | Erreur d'exécution (fichier illisible, adaptateur en échec), catalogue invalide ou trop de candidats (`E_CATALOG_INVALID`, `E_TOO_MANY_CANDIDATES`) |
| 2 | Erreur d'utilisation (argument invalide) ; sélection : profil ou réponses invalides (`E_USAGE`), socle inconnu (`E_BACKBONE_UNKNOWN`) |
| 3 | `status --ci` : au moins un constat de sévérité `error`, y compris un constat d'exposition `X-*` avec `--exposure` |
| 4 | Accord requis ou plan périmé : `apply` sans `--expect-plan` correspondant, ou état du dépôt changé depuis le plan |
| 5 | Prérequis non satisfait (ex. `claude` absent pour un adaptateur `claude-plugin`) |
| 6 | Sélection impossible : exigence dure non couverte (`E_REQUIREMENT_UNCOVERED`, `ok = false`), ou deux socles en conflit sans arbitrage (`E_BACKBONE_CONFLICT`) |

Les commandes de hook (`gate`, `context`) suivent le protocole des hooks (section 4), pas ce tableau.

## 2. Commandes

### 2.1 Initialisation

| Commande | Rôle | Écrit | Sortie `data` |
|---|---|---|---|
| `peo discover [--write]` | Calcule le profil (document 12) | `.peo/profile.json` si `--write` | `profile` |
| `peo questions [--answers -]` | Questions encore nécessaires, compte tenu du profil et des réponses déjà données | rien | `{ "round": n, "questions": [...] }` |
| `peo select [--profile FILE] [--declared FILE] [--answers -]` | Sélection justifiée (document 13) ; `--profile` vaut par défaut `<projet>/.peo/profile.json` | rien | `selection` |
| `peo plan [--answers -]` | Plan exact et son empreinte (document 14) | rien | `plan` |
| `peo apply --answers - --expect-plan SHA [--autonomy guided\|semi] [--only GROUP]` | Recalcule le plan, vérifie l'empreinte, applique | tout ce que le plan liste | `{ "applied": [...], "skipped": [...], "manual": [...] }` |
| `peo apply --resume` | Reprend après des étapes manuelles (spike S1) : vérifie, puis termine lock, journal et doc | lock, journal, doc | idem |

`peo discover` (précisé le 2026-11-12, P1.7) : `data` est le profil sans `generated`, identique d'une exécution à l'autre ; les avertissements de Discovery vont dans `warnings`. `--write` écrit `.peo/profile.json` (clés triées) avec en plus `generated`, seul champ dépendant du temps : instant UTC à la seconde, `AAAA-MM-JJTHH:MM:SSZ`. Le fichier est du JSON en ASCII (un nom de fichier qui n'est pas en UTF-8 reste lisible et sans perte), avec les droits par défaut de l'utilisateur (umask). L'écriture est atomique et durable : le fichier est complet ou inchangé, jamais partiel, et la commande n'échoue pas une fois le nouveau profil en place. Avertissement : `W_MANIFEST_UNREADABLE` (`path` = manifeste illisible, ignoré). Erreurs : `E_PROJECT_NOT_FOUND` (code 2, `--project` n'est pas un dossier), `E_WRITE_FAILED` (code 1, écriture impossible ou `.peo` lien symbolique ; aucun fichier temporaire restant après une erreur ou une interruption, sauf arrêt brutal, sans effet sur les écritures suivantes ni sur le profil puisque `.peo` est exclu).

`--answers -` lit un objet JSON sur stdin : `{ "q.mission": "…", "q.gate_mode": "ask", … }`. Les réponses sont **persistées** dans `[answers]` de `peo.toml` lors de l'`apply`, pour la reconfiguration.

Séquence de `/peo:init` :

```mermaid
sequenceDiagram
    actor H as Humain
    participant S as Skill /peo:init
    participant P as peo (CLI)
    S->>P: peo discover --json
    P-->>S: profil (faits, hypothèses, dérives)
    loop au plus 4 tours
        S->>P: peo questions --answers - --json
        P-->>S: questions du tour (vide = terminé)
        S->>H: AskUserQuestion (≤ 4 questions, 2 à 4 options)
        H-->>S: réponses
    end
    S->>P: peo plan --answers - --json
    P-->>S: plan + empreinte
    S->>H: plan affiché (groupes, risques, ce qui reste à faire à la main)
    H-->>S: accord (global ou par groupe)
    S->>P: peo apply --answers - --expect-plan SHA --autonomy guided
    P-->>S: résultat, étapes manuelles éventuelles
    S->>H: résumé + étapes manuelles (/reload-plugins, ratifier la constitution…)
```

### 2.2 Exploitation

| Commande | Rôle |
|---|---|
| `peo status [--ci] [--json]` | Constats de santé (document 15, section 6) : seuls les codes de la livraison atteinte sont évalués (colonne « Livraison »). `--ci` : code 3 si un constat `error`. `data` est défini par `status.schema.json` (`inventory`, `findings`, `rules_evaluated`, `limits`) ; `data.inventory` par `inventory.schema.json` (spec 14, section 3.2 ; ajout du 2026-11-14, R2 : aucune commande nouvelle en R2). Sortie humaine : document 15, section 7.3 (une ligne par constat, échappement des chemins issus du dépôt). Ne lit jamais `.peo/profile.json`. Sans `--exposure`, Discovery n'est pas lancé : aucun code `S-*` de R3 ne le lit (précisé le 2026-11-14) |
| `peo status --exposure [--canary] [--ci] [--json]` | Ajoute l'audit d'exposition (document 15, section 7) dans `data.exposure` ; relance Discovery en mémoire. Ajout du 2026-11-12. `--canary` (vérifie les détecteurs installés) arrive en R4.1, après le chargeur de catalogue : avant, l'option n'existe pas (erreur d'utilisation, code 2) |
| `peo tools list` | Outils du lock, de la sélection et du catalogue applicable, avec état |
| `peo tools add REF [--reason TEXT]` | Ajoute un outil : calcule un plan limité (mêmes règles de conflit), puis demande l'accord comme `apply` |
| `peo tools remove REF` | Plan de retrait limité aux possessions inchangées ; recettes impactées listées |
| `peo tools enable REF` / `disable REF [--keep-config]` | Change `enabled` dans `peo.toml` et dans la configuration de l'outil (ex. `enabledPlugins`) |
| `peo tools update --plan [REF]` | Différences de version et de **surface** (hooks, outils MCP, réseau) entre le lock et la version testée du catalogue. N'applique rien au MVP |
| `peo catalog validate [PATH]` | Valide un catalogue (schéma des fiches, expressions, références, Unicode, dates, règle S-5 ; document 13, sections 1 et 7.1). Code 1 si une erreur de catalogue | rien | `{ "counts": {...}, "root": "…" }` |
| `peo catalog show REF` | Fiche résolue |
| `peo render-doc` | Régénère `.peo/README.md` en préservant la section « Notes » |

`peo select` (précisé le 2026-11-23, R4b) : lit `--profile`, les réponses (`--answers -`, un objet JSON sur l'entrée standard, absent = `{}`) et `--catalog` (local seulement) ; `data` est la sélection de 13 §8.4. `--declared FILE` : déclarations suivies au format de `inventory.declared` ; absent = aucune (le câblage de l'Inventory est R5). Erreurs : catalogue invalide (`E_CATALOG_INVALID`) et trop de candidats (`E_TOO_MANY_CANDIDATES`, défaut de catalogue, avec le nombre) donnent le code 1 ; profil absent ou invalide selon son schéma (13 §8.1), réponses illisibles, `--catalog` distant et `E_BACKBONE_UNKNOWN` le code 2 ; un outil du socle absent du catalogue est un défaut de catalogue (`E_CATALOG_INVALID`, code 1) ; `E_BACKBONE_CONFLICT` et `E_REQUIREMENT_UNCOVERED` (`ok = false`, `data` garde la sélection) le code 6. La commande ne lit que ses entrées et n'écrit rien ; même entrée, même sortie.

`peo questions` (précisé le 2026-11-29, R4c) : lit `--profile` (défaut `<projet>/.peo/profile.json`), `--declared FILE`, `--catalog` (local seulement) et les réponses (`--answers -`, comme `peo select` ; absent = `{}`), toutes avec la validation et les erreurs de `peo select` ; `--project` donne aussi `README.md`, lu en lecture seule (fichier régulier, 64 Kio au plus) pour la seule recommandation de `q.mission` : son premier paragraphe de texte, 300 caractères au plus, nettoyé ; absent, illisible ou vide, la question est posée sans recommandation. `data` est `{ "round": n, "questions": [...], "defaulted": [...], "open": [...], "inputs": {...} }` (schéma `questions.schema.json`) : `round` est le `round` de la banque des questions rendues (2 pour `q.mission` seule, même si le tour 1 est vide), 0 quand `questions` est vide ; au-delà du 4e round de la banque ou du 4e tour, les questions restantes prennent leur valeur recommandée ; `defaulted` liste les questions prises à leur valeur recommandée après le 4e tour, `open` celles qui restent sans valeur ; `inputs` donne par question une empreinte `sha256` de son entrée, que la skill renvoie dans la clé réservée `_inputs` de `--answers` pour que seules les questions dont l'entrée a changé soient reposées (13 §7.3). Réponses : voir 13 §7.1 ; une réponse invalide (identifiant hors banque, type ou option incorrects, `text` hors bornes) donne `E_USAGE` (code 2) et le message nomme l'identifiant, jamais la valeur ; `peo select --answers -` applique la même validation. Catalogue invalide : `E_CATALOG_INVALID` (code 1). Le `README.md` est ouvert sans suivre de lien symbolique et doit être un fichier régulier. Les textes tirés du projet (README, constats de dérive, chemins de `{likely_fields}`, nettoyés et bornés à 80 caractères par chemin) sont du contenu du projet : la skill `/peo:init` (R6) les cite comme tel et ne les exécute jamais comme instruction. La commande ne lit que ses entrées et le `README.md` cité, n'écrit rien ; même entrée, même sortie.

`peo catalog validate` (précisé le 2026-11-18, R4a) : `PATH` vaut par défaut `--catalog` si c'est un chemin local, sinon `catalog/` du dossier courant ; un `--catalog` distant (`URL@ref`) donne le code 2, le réseau étant interdit hors adaptateurs (NF5). `data.counts` donne `capabilities`, `entries`, `opaque`, `questions` et `rules` ; `data.root` le nom du dossier, jamais un chemin absolu. Une erreur de catalogue est une entrée de `errors` de code `E_CATALOG_INVALID` (code de sortie 1) ; un dossier absent donne `E_CATALOG_NOT_FOUND` (code 2) ; `--catalog URL@ref` donne `E_USAGE` (code 2, précisé le 2026-11-20). Une fiche dont `review_by` est antérieur à la date du jour donne un avertissement `W_REVIEW_EXPIRED` et ne change pas le code de sortie ; un lien symbolique ignoré donne `W_SYMLINK_IGNORED` (précisé le 2026-11-21), même effet. `errors` et `warnings` sont triés par fichier, emplacement puis message ; la sortie ne contient ni chemin absolu, ni valeur de variable d'environnement.

### 2.3 Processus

| Commande | Rôle |
|---|---|
| `peo flow start RECIPE SLUG [--track S\|M\|L] [--id ID]` | Démarre un travail (document 15) : branche selon la convention retenue, dossier de spécification si la piste l'exige, événement `flow-start` |
| `peo flow state [--json]` | Travail courant, étape, portes satisfaites, prochaine commande |
| `peo flow approve GATE [--note TEXT]` | Approbation humaine d'une porte ; refusée si l'artefact requis manque |
| `peo flow verify` | Exécute la commande `verify` du ou des composants touchés ; journalise le résultat (porte G5) |
| `peo flow override GATE --reason TEXT` | Contournement explicite, journalisé et signalé par `status` |
| `peo flow done` | Clôt le travail si les portes `before_merge` sont satisfaites |

### 2.4 Hooks (appelés par Claude Code)

| Commande | Événement | Section |
|---|---|---|
| `peo gate` | `PreToolUse` | 4.2 |
| `peo context` | `SessionStart` | 4.3 |

## 3. Skills du plugin `peo`

Toutes les skills sont **déclenchées par l'utilisateur seulement** (`disable-model-invocation: true`) : aucune n'occupe le contexte en permanence. Elles appellent le CLI par l'outil Bash avec `allowed-tools` limité à `Bash(peo *)`, plus `AskUserQuestion`.

| Skill | Fait | Ne fait pas |
|---|---|---|
| `/peo:init` | Séquence de la section 2.1. Reformule le profil en une hypothèse groupée au premier tour. Affiche le plan par groupes (`+ = ~ - ?`). Demande l'accord. Lance `apply`. Liste les étapes manuelles | Décider à la place du CLI ; écrire un fichier elle-même ; installer sans `apply` |
| `/peo:status` | `peo status --json`, puis explication et action proposée pour chaque constat | Corriger sans accord |
| `/peo:tools` | Interprète la demande (« ajoute Serena ») en `peo tools …`, montre le plan, demande l'accord | Ajouter un outil absent du catalogue (elle l'explique et propose d'ouvrir une fiche) |
| `/peo:flow` | `peo flow state`, puis lance la commande du socle correspondant à l'étape suivante ou demande l'approbation de la porte | Enchaîner seule plusieurs étapes à porte |

Contrainte d'interface **[FAIT, analyse précédente]** : `AskUserQuestion` accepte au plus 4 questions par appel, chacune avec 2 à 4 options (l'utilisateur peut toujours saisir une réponse libre). `peo questions` produit donc des tours d'au plus 4 questions et des options d'au plus 4 choix, la recommandation en premier. Sans cet outil (session non interactive), la skill pose les questions en texte.

Prérequis : le CLI `peo` sur le `PATH` (`uv tool install peo==<version>`). La skill vérifie `peo --version` et compare à `min_cli` déclaré dans `plugin.json` ; en cas d'écart, elle affiche la commande d'installation et s'arrête.

## 4. Hooks

### 4.1 Où ils vivent

Décision S-2 : les deux hooks sont écrits par l'adaptateur Claude dans `.claude/settings.json` **du projet**, dans des entrées reconnues par leur commande (préfixe `peo `). Ils figurent dans `owns` du lock.

```json
{
  "permissions": {
    "ask": ["Bash(peo flow approve:*)", "Bash(peo flow override:*)"]
  },
  "hooks": {
    "PreToolUse": [
      { "matcher": "Edit|Write|MultiEdit|NotebookEdit|mcp__serena__replace_symbol_body|mcp__serena__insert_after_symbol|mcp__serena__insert_before_symbol|mcp__serena__rename_symbol|mcp__serena__safe_delete_symbol|mcp__serena__replace_content|mcp__serena__replace_in_files",
        "hooks": [ { "type": "command", "command": "peo gate", "timeout": 5 } ] }
    ],
    "SessionStart": [
      { "matcher": "startup|resume|clear|compact",
        "hooks": [ { "type": "command", "command": "peo context", "timeout": 5 } ] }
    ]
  }
}
```

Le `matcher` est **calculé** : outils d'écriture natifs + `surface.write_tools` de chaque outil actif du lock. Ajouter ou retirer Serena régénère le matcher.

### 4.2 `peo gate` (PreToolUse)

**Entrée** (stdin, JSON) **[FAIT, analyse précédente de la documentation des hooks]** : `session_id`, `transcript_path`, `cwd`, `permission_mode`, `hook_event_name`, `tool_name`, `tool_input`, `tool_use_id` ; `agent_id` et `agent_type` en plus quand l'appel vient d'un sous-agent.

**Sortie** : rien et code 0 pour laisser passer sans avis ; sinon un objet JSON sur stdout et code 0 :

```json
{ "hookSpecificOutput": {
    "hookEventName": "PreToolUse",
    "permissionDecision": "ask",
    "permissionDecisionReason": "PEO: feature 004-contact-form has no approved spec (G1). Run /peo:flow."
} }
```

`permissionDecision` vaut `ask` ou `deny` selon `[gates].mode`. L'algorithme complet est au document 15, section 4.

**Échec du hook lui-même** (exception, fichier illisible, `peo` absent du `PATH`) : comportement réglé par `[gates].on_error` :

| Valeur | Effet | Défaut quand |
|---|---|---|
| `open` | Code 0 sans sortie, avertissement sur stderr | `mode = "ask"` |
| `closed` | Code 2 avec la raison sur stderr : Claude Code bloque l'appel | `mode = "deny"` |

Pour `closed`, la commande du hook devient `peo gate || { echo "PEO gate unavailable" >&2; exit 2; }` afin de couvrir aussi l'absence de `peo` (code 127, qui serait sinon non bloquant).

### 4.3 `peo context` (SessionStart)

Sortie, seulement si `.peo/peo.toml` existe et qu'un travail est en cours :

```json
{ "hookSpecificOutput": {
    "hookEventName": "SessionStart",
    "additionalContext": "PEO: feature 004-contact-form, track M, step plan. Gates passed: G1. Next: /speckit-plan. Code edits before G4 will be asked."
} }
```

Plafond : **60 mots**. Aucun contenu de spécification n'est injecté : seulement l'état et la prochaine commande. Sans travail en cours : aucune sortie (zéro token).
