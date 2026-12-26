# Suivi d'avancement

## Périmètre

Les features antérieures à 012 (001 à 011) sont terminées et hors suivi : seules leurs deux tâches manuelles encore ouvertes (008 T040, 009 T046) sont reprises. Le suivi couvre 012 et les suivantes.

## Quelle source fait foi pour quoi

| Sujet | Source de vérité |
|---|---|
| Spécification | `docs/design/spec/` |
| Plan détaillé des tâches (T001…) | `specs/<feature>/tasks.md` (Spec Kit, exclu de git) |
| Statut des tâches (To Do / In Progress / Review / Done) | `backlog/` (Backlog.md, versionné) |
| Historique et décisions | Claude-Mem et mémoire auto, jamais une preuve de l'état du code |

La synchro est à sens unique : `tasks.md` vers Backlog. Une case cochée met la tâche à Done. In Progress et Review n'existent que dans Backlog, et la synchro ne rétrograde jamais un statut. Chaque tâche porte l'identifiant d'origine (`T041`) dans son titre et la feature en label.

Le dépôt est public : `backlog/` l'est aussi. Aucun hôte, IP, URL interne, token ni chemin absolu dans les tâches ou les notes (règle dans `CLAUDE.md`). La synchro masque ces valeurs dans les titres (hôtes reconnus : `*.internal`, `*.corp`, `*.local`, `*.lan`, `*.intra` et `user@domaine`), et un garde pre-commit limité à `backlog/` refuse un commit qui en contient.

## Commandes

| Commande | Effet |
|---|---|
| `python3 scripts/tracking/sync_specs_to_backlog.py [--dry-run]` | Crée les tâches manquantes, passe à Done les cases cochées, ne duplique jamais |
| `sh scripts/tracking/status.sh` | Done / en cours / à faire et pourcentage par feature |
| `sh scripts/tracking/dashboards.sh up` / `down` | Lance ou arrête les trois tableaux, en arrière-plan |
| `sh scripts/tracking/install_hooks.sh` | Installe le garde pre-commit sur `backlog/` (idempotent) |
| `backlog board view` | Kanban dans le terminal |

Le hook `Stop` du projet (`scripts/tracking/stop_report.py`) affiche (`systemMessage`) les comptes par statut et signale les tâches In Progress sans note. Il sort toujours avec le code 0. Dans `.claude/settings.json`, ce fichier est suivi avec `skip-worktree` : le hook est actif en local mais n'est pas commité.

## Ports (tous sur 127.0.0.1)

| Outil | Port | Version figée |
|---|---|---|
| `backlog browser` | 6420 | `backlog.md@1.57.4` |
| spec-view | 8080 | `spec-view==0.5.2` |
| claude-code-kanban | 3541 | `claude-code-kanban@7.40.0` |

spec-view 0.5.2 écoute en dur sur `0.0.0.0` dans sa commande `serve`. `dashboards.sh` sert la même application sur la boucle locale ; n'utilisez pas `spec-view serve` directement. Le terminal intégré de claude-code-kanban (`--enable-terminal`) reste désactivé.

## CI

`.github/workflows/tracking-report.yml` exporte le board dans `$GITHUB_STEP_SUMMARY` sur les pull requests. Le job et l'étape sont en `continue-on-error`, il ne fait jamais échouer le workflow.

## Désinstallation

1. Plugin kanban : `npx claude-code-kanban@7.40.0 --uninstall`.
2. Variable d'environnement : retirer `CLAUDE_CODE_ENABLE_TODO_TOOLS` du bloc `env` de `~/.claude/settings.json`. Restaurer `~/.claude/settings.json.bak-20261206` annulerait aussi tout changement fait depuis.
3. MCP : `claude mcp remove backlog`.
4. Outils : `npm uninstall -g backlog.md` et `uv tool uninstall spec-view`.
5. Hook `Stop` : retirer l'entrée `stop_report.py` de `.claude/settings.json`.
6. Garde pre-commit : retirer la ligne `check_backlog_secrets` de `.git/hooks/pre-commit`.
7. Dépôt : supprimer `backlog/` et `scripts/tracking/` dans un commit.

## Limites connues

- Avant la première session qui suit l'installation du plugin kanban, le tableau en direct reste vide : le plugin et `CLAUDE_CODE_ENABLE_TODO_TOOLS` ne sont lus qu'au démarrage de Claude Code.
- Le serveur MCP `backlog` est enregistré en portée locale (`~/.claude.json`), il n'est pas partagé avec un autre clone.
- gitleaks n'est pas installé : `check_backlog_secrets.py` en tient lieu, avec un jeu de règles plus court.
