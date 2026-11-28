# Braise — contrat CLI

Braise est **CLI-first** : tout ce qui compte doit être scriptable, et le LLM
est un **fournisseur optionnel**, jamais un prérequis.

```sh
python3 -m firemotion --help
# ou, après installation : braise --help
```

Le binaire `braise` est déclaré dans `pyproject.toml` ; sans installation,
`python3 -m firemotion` donne exactement la même interface.

## Commandes

| Commande | Rôle | LLM requis |
|---|---|---|
| `braise status` | état du projet, des plans, du cerveau et des sorties | non |
| `braise doctor` | vérifier Python, FFmpeg, QSV, modèle, dossiers | non |
| `braise test [--quick]` | tests du cœur + smoke FFmpeg | non |
| `braise run [--no-brain] [--port N]` | démarrer l'API + l'UI web | non avec `--no-brain` |
| `braise chat [--demo]` | chat terminal avec le cerveau | oui |
| `braise llm list` | lister les fournisseurs | non |
| `braise llm status` | fournisseur, modèle, état du cerveau | non |
| `braise llm use <provider>` | choisir `none`, `local` ou `openai` | non |
| `braise llm start` / `stop` | démarrer / arrêter llama-server | local |
| `braise llm test` | tester la connexion au cerveau | selon le fournisseur |
| `braise version` | version | non |

Toutes les commandes de lecture acceptent `--json` (sauf `run`/`chat`) et
renvoient une enveloppe stable :

```json
{"ok": true, "command": "status", "data": { }}
{"ok": false, "command": "llm test", "error": {"code": "brain_off", "message": "…"}}
```

## Démarrer sans cerveau

```sh
braise run --no-brain
```

L'UI reste utilisable pour les fichiers, les transcriptions, les plans et le
rendu. Le chat est refusé proprement (HTTP 503 + message explicite) au lieu de
charger un modèle par surprise. C'est le mode par défaut pour le développement
et la CI.

Pour activer le cerveau plus tard, sans redémarrer le harness :

```sh
braise llm use local
braise llm start
```

## Fournisseurs

| Fournisseur | Usage | Prérequis |
|---|---|---|
| `none` | harness seul, plan/rendu déterministes | aucun |
| `local` | llama.cpp sur la machine | `llama-server` + un `.gguf` dans `models/` |
| `openai` | endpoint compatible OpenAI (Ollama, vLLM, cloud) | `--base-url`, clé via variable d'environnement |

```sh
braise llm use none
braise llm use local --model models/Qwen3.5-4B-Q4_K_M.gguf --threads 4 --ctx 8192
braise llm use openai --base-url http://127.0.0.1:11434/v1 --api-key-env OLLAMA_API_KEY
```

Le choix est persisté dans `.braise/config.json` (ignoré par Git). Les
variables `EDITAI_*` restent acceptées pour compatibilité avec l'existant.

## Codes de sortie

| Code | Sens |
|---|---|
| `0` | succès |
| `1` | échec générique (test, config illisible) |
| `2` | argument ou configuration invalide |
| `3` | cerveau ou modèle indisponible |
| `130` | interruption clavier |

## Raccourcis de migration

Pendant la refonte, les scripts racine restent la référence d'exécution :

```sh
python3 plan.py inbox/job.json       # EDL, sans LLM
python3 review.py                    # revue humaine, sans LLM
python3 render.py                    # rendu du plan approuvé, sans LLM
python3 agent.py --demo              # ancien chat terminal
python3 webui.py 8080                # ancienne UI (sans le flag CLI)
```

`braise` ne remplace pas encore ces scripts : il les **enveloppe** et fournit
le contrat stable vers lequel ils migreront (voir `docs/REDESIGN.md`).
