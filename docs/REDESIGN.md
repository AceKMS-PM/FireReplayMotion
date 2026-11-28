# Braise — refonte de FireReplayMotion

> Document de direction. Maquette statique : `lab/da-preview.html`
> (ouvrir dans un navigateur, aucune dépendance, aucune modification de l'app).
>
> **État au 2026-11-27 :** P0 (direction + maquette) et P1a (socle de calcul)
> sont faits. Suite : P1b (journal d'événements), puis P2 (API).

---

## 0. En une page

Le projet actuel est un **chatbot qui sait monter**. La refonte propose
l'inverse : **une salle de montage qui sait parler**.

- **Nom de travail : Braise.** Court, français, chaleureux, et il garde le
  feu de FireReplayMotion. Le dépôt peut rester `FireReplayMotion` ; « Braise »
  est le nom du produit et de l'interface.
- **Métaphore : la salle de coupe.** Une pièce sombre, une lampe chaude, un
  script posé sur l'établi. On ne « discute » pas avec un formulaire : on lit,
  on marque, on valide.
- **Deux matières.** La transcription est du **papier** (serif chaude, presque
  un scénario). L'outil est du **métal sombre** (charbon, braise, mono).
  Cette opposition raconte le produit : le texte est la connaissance, la
  machine n'est qu'un établi.
- **Une seule couleur d'action : la braise.** Le reste est charbon, os, cendre.
- **La promesse est visible à l'écran** : une proposition n'est pas une coupe,
  une coupe n'est pas un plan, un plan n'est pas un rendu. Trois états, trois
  textures, jamais confondus.

---

## 1. Diagnostic — pourquoi refaire

### 1.1 Ce qui marche et qu'il faut garder

| Acquis | Pourquoi c'est précieux |
|---|---|
| **Rien n'est automatique** | Les sens proposent, l'humain dispose. C'est l'âme du projet, pas un réglage. |
| **Le plan (EDL) comme contrat** | Le cerveau est remplaçable, les mains sont bêtes, le plan est durable. |
| **Le cerveau local** | 4B sur CPU, 2,5 Go de RAM, aucun cloud. Contrainte transformée en architecture. |
| **Stdlib + FFmpeg + fichiers** | Portable, inspectable, réparable, compatible NAS. |
| **La transcription comme base** | L'intuition fondatrice est juste : le texte suffit pour décider. |

### 1.2 Ce qui ne tient pas

| Surface | Problème | Conséquence |
|---|---|---|
| `agent.py` (~600 l.) | Mélange cycle de vie du cerveau, schémas d'outils, implémentations, validation, état de session et orchestration du rendu. | Impossible de tester une partie sans lancer le tout ; toute évolution touche le fichier central. |
| `webui.py` | Importe `agent` et mute un `state` global de module ; une seule session ; `chat_status` global. | L'UI n'est pas un client, c'est un locataire du cerveau. Deux onglets = deux réalités. |
| `inbox/job.json` | `plan.py` et `render.py` se parlent par un fichier temporaire. `render.py` prend « le dernier plan approuvé » (`approved[-1]`). | Course, effets de bord, re-rendu non reproductible. |
| `tool_render` | Écrit lui-même `plan["approved"] = True`. | La barrière de revue est un booléen que le code de l'agent retourne. Ce n'est pas structurel. |
| Deux modèles pour la même chose | `state["cuts"]` et `state["ops"]` d'un côté, les `segments` recalculés dans `show_plan` et dans `plan.py` de l'autre. | Logique dupliquée, vérités divergentes. |
| Propositions | `find_silences` stocke `state["proposal"]` mais rien n'en fait un objet affichable, acceptable, rejetable, versionné. | L'UI ne peut pas montrer la proposition ; seul le chat la raconte. |
| UI | Chat-first, timeline en lecture seule, ops affichées en `JSON.stringify(op)`, pas d'annulation, pas d'historique, polling 2 s. | On ne peut pas *travailler* dans l'interface ; on peut seulement lui parler. |
| Identité | « Edit AI », emoji 🎬, `system-ui`, bleu/vert/rouge génériques, 71 lignes de CSS. | Aucune mémoire visuelle ; le produit ressemble à un prototype. |

### 1.3 La cause racine

**Le chat est le produit, et le montage est un effet de bord.**

La refonte inverse la hiérarchie : **la transcription est le canvas**, la
timeline est le contrat, la revue est un passage obligé, et le chat devient
une **barre de commande** — puissante, mais secondaire.

---

## 2. Parti pris : la salle de coupe

### 2.1 Le nom

**Braise** — ce qui reste du feu quand la flamme est partie. C'est exactement
la promesse : on ne regarde pas la vidéo, on travaille sur ce qu'elle a laissé
(le texte, les mesures). Le nom est court, prononçable, français, et il garde
le lien avec FireReplayMotion.

Signature : `BRAISE — salle de coupe`.

### 2.2 Les deux matières

| Matière | Rôle | Traduction visuelle |
|---|---|---|
| **Le papier** | La transcription, le scénario, la vérité éditoriale | Serif chaude, encre os, interligne large, presque un document |
| **Le métal** | L'outil, la timeline, les mesures, la machine | Charbon, lignes fines, mono pour les timecodes, aucune décoration |

On ne met jamais les deux au même niveau : le papier est **au centre**, le
métal est **autour**.

### 2.3 La promesse visible

Trois états, trois textures :

| État | Texture | Sens |
|---|---|---|
| **Proposition** | Hachures ambre, pointillés | « Je te suggère, je n'ai rien touché » |
| **Coupe validée** | Aplat braise sombre, bord net | « Tu as accepté, c'est dans le plan » |
| **Rendu** | Braise pleine, fichier nommé, durée vérifiée | « C'est sorti, sources intactes » |

Si l'utilisateur ne peut pas distinguer ces trois états d'un coup d'œil,
l'interface a échoué.

---

## 3. Direction artistique

### 3.1 Palette

| Rôle | Hex | Usage |
|---|---|---|
| Fond | `#0C0C0E` | La pièce, jamais purement noire |
| Panneau | `#121214` | Surfaces de travail |
| Panneau + | `#17171A` | Cartes, champs |
| Ligne | `#26262B` | Séparations, 1 px |
| Texte | `#ECE7DE` | Os chaud, pas blanc |
| Texte 2 | `#C3BDB2` | Corps de transcription |
| Muet | `#8A847A` | Métadonnées |
| Dim | `#5D584F` | Timecodes inactifs |
| **Braise** | `#E2542C` | Action, coupe validée, focus |
| **Ambre** | `#E0A94E` | Proposition, avertissement doux |
| Sauge | `#8FA47C` | Succès, très rare |
| Alerte | `#C24A3A` | Erreur, rejet |

Règle : **une seule couleur d'action par écran.** La braise ne sert jamais
de décoration.

### 3.2 Typographie

- **Transcription** : serif éditoriale (`Iowan Old Style`, `Palatino`,
  `Georgia`). 16 px, interligne 1.55. C'est le seul endroit « chaud ».
- **Interface** : sans neutre (`system-ui`, `Segoe UI`, `Inter`). 13–14 px.
- **Temps et mesures** : mono (`SF Mono`, `JetBrains Mono`, `Menlo`).
  Les timecodes ne dansent jamais.
- Échelle : 11 / 12 / 13 / 14 / 16 / 20 / 28. Pas de 15,5 px.

### 3.3 Lumière et matière

- Un halo braise très bas (4 %), en haut à gauche, comme une lampe de bureau.
- Grain de film en surimpression (3 %), jamais animé.
- Ombres rares et larges ; pas de « cartes flottantes » avec ombre portée.
- Bordures de 1 px, jamais de rayon > 12 px sur les panneaux.

### 3.4 Iconographie

- Trait 1,5 px, 20 px, coins ronds, **aucun emoji**.
- Un seul symbole fort : la marque Braise (triangle de lecture + encoche de
  flamme). Le reste est fonctionnel.
- Les états ne sont pas des pastilles colorées seules : toujours icône + texte.

### 3.5 Mouvement

- 120–180 ms, `ease-out`, jamais de rebond.
- Le playhead est le seul élément qui bouge en continu.
- `prefers-reduced-motion` respecté : tout devient instantané.

### 3.6 Ton de voix

- Français, direct, basse intensité. Pas d'exclamation, pas de « Super ! ».
- On dit ce que le système fait et ne fait pas :
  « 3 propositions · rien n'est appliqué ».
- Les erreurs sont des phrases, pas des codes : « La coupe dépasse la fin de
  la vidéo (24,0 s). »

### 3.7 Interdits

Emoji dans l'UI · dégradés multicolores · vert néon · cartes flottantes ·
ombres portées · « AI magic » · spinner seul sans phrase · timecodes en
proportionnelle.

---

## 4. L'interface

### 4.1 Structure

```
┌──────────────────────────────────────────────────────────────────────────┐
│ BRAISE   test_clip · 24,0 s      [ Décrivez le montage…        ⌘K ]  ●●● │
├────┬─────────────────────────────────────────────────┬───────────────────┤
│    │  ┌───────────────────────────────────────────┐  │  Revue (3)  Plan  │
│ ▣  │  │                                           │  │  Journal          │
│    │  │              lecteur 16:9                 │  │                   │
│ ✎  │  │                                           │  │  ▸ Coupe 0:06–0:09│
│    │  └───────────────────────────────────────────┘  │    silence 3,0 s  │
│ ◉  │   ▶  00:09.4 / 00:24.0        [I] [O]   🔊     │    [Accepter]     │
│    │                                                 │                   │
│ ▤  │   TRANSCRIPTION            24,0 s · 14 répliques│  ▸ Coupe 0:13–0:16│
│    │   00:00.0  Bienvenue dans cette démonstration.  │    [Accepter]     │
│    │   00:03.4  Aujourd'hui, on regarde comment…     │                   │
│    │   ┌ silence 3,0 s · proposition ─────────────┐  │  ▸ Titre 0:00–0:03│
│    │   │ couper 00:06.0 → 00:09.0   ✓     ✕      │  │    [Accepter]     │
│    │   └──────────────────────────────────────────┘  │                   │
│    │   00:09.0  Le système lit la transcription…     │  ─────────────    │
│    │   …                                             │  24,0 s → 21,0 s  │
│    │                                                 │  1 coupe · 1 titre│
├────┴─────────────────────────────────────────────────┴───────────────────┤
│ IMAGE ██████▓▓▓▓▓██████▓▓▓▓▓██████▓▓▓▓▓████  00:09.4                      │
│ OPS   ▬titre▬     ◆fade              ◆loudnorm                             │
└──────────────────────────────────────────────────────────────────────────┘
```

### 4.2 Zones et comportements

**Barre haute** — marque, projet, durée, état des sens (transcription ✓,
mesures ✓, cerveau chaud/froid), bouton **Rendre**. La barre de commande est
au centre : c'est le seul « chat », et il ne prend pas la moitié de l'écran.

**Rail gauche (56 px)** — médiathèque, transcription, sens, plans, sorties.
Icônes seules, infobulles, état actif en braise. Pas de menu textuel.

**Lecteur** — 16:9, compact, toujours visible. Transport minimal : play,
timecode mono, in/out, volume. Le lecteur obéit à la transcription (clic sur
une réplique = seek) et à la timeline (clic = seek).

**Transcription — le canvas** :
- Chaque réplique : timecode mono + texte serif.
- Les silences sont des **lignes de proposition** intercalées, hachurées,
  avec « couper 00:06.0 → 00:09.0 » et deux boutons.
- Un clic sur une réplique la met active et déplace le playhead.
- Sélection de texte → « couper cette phrase » (raccourci).
- Les propositions acceptées changent de texture, pas de place : on garde le
  fil de lecture.

**Inspecteur droit** — trois onglets :
1. **Revue** : la file des propositions, une carte par proposition, avec la
   preuve (« écart de transcription 3,0 s, confirmé par silencedetect »),
   Accepter / Rejeter, et « Tout accepter ».
2. **Plan** : la version courante, les segments, les ops, le diff de durée,
   l'historique des versions.
3. **Journal** : les appels d'outils et leurs résultats, en clair. C'est la
   transparence du cerveau, pas un mur de JSON.

**Timeline (bas, pleine largeur)** :
- Règle en secondes, deux pistes : **image** (garder / couper) et **ops**
  (titre, zoom, étalonnage, fondu, loudnorm).
- Les coupes proposées sont hachurées ambre ; les coupes validées sont des
  aplats braise. Les ops sont des barres, pas des points.
- Playhead braise, déplaçable. Sélection de plage à la souris → « couper ».
- La timeline et la transcription sont **le même modèle**, synchronisé.

**Pied de l'inspecteur** — toujours visible : `24,0 s → 21,0 s`, `1 coupe ·
1 titre`, version (`v3 · brouillon`), bouton **Rendre** + estimation
(`Quick Sync · ~20 s`) + rappel « Rien n'est appliqué sans votre accord. »

### 4.3 Raccourcis

| Touche | Action |
|---|---|
| `Espace` | Lecture / pause |
| `J` `K` `L` | Reculer / pause / avancer |
| `I` `O` | Point d'entrée / de sortie |
| `X` | Couper la sélection |
| `⌘K` | Barre de commande |
| `⌘Z` / `⇧⌘Z` | Annuler / rétablir |
| `⌘↩` | Rendre |
| `?` | Aide |

### 4.4 États à soigner

- **Vide** : « Déposez une vidéo pour commencer. » + formats + ce qui sera
  extrait (transcription, silences, plans).
- **Sans transcription** : état explicite, pas une erreur ; proposer l'import
  ou la génération.
- **Cerveau froid** : « Le cerveau démarre (~40 s). Vous pouvez déjà lire et
  marquer. » — l'UI reste utilisable sans le LLM.
- **Réflexion** : phrase + temps écoulé + dernier outil appelé, pas un spinner
  muet.
- **Rendu** : job avec étapes (`segments 2/4`, `encodage`, `assemblage`),
  annulable, puis résultat avec durée réelle et lien.
- **Erreur** : ce qui a échoué, où, et l'action proposée. Jamais un code seul.

---

## 5. Le workflow

### 5.1 Le cycle

```
INGÉRER → LIRE → DIRIGER → RÉVISER → PLANIFIER → RENDRE → RÉUTILISER
             ↑        │         │          │
             └────────┴─────────┴──────────┘   (boucle)
```

| Étape | Ce qui se passe | Sortie |
|---|---|---|
| **Ingérer** | Le fichier entre, on normalise la transcription, on mesure (silences, scènes, loudness). | projet prêt, sens disponibles |
| **Lire** | On parcourt la transcription et la timeline, on marque des zones. | sélection, intention |
| **Diriger** | Une instruction en langage naturel, ou une action directe (couper, titre…). | **propositions** |
| **Réviser** | Chaque proposition est acceptée ou rejetée, individuellement. | changements validés |
| **Planifier** | Les changements validés composent un plan versionné, immuable. | `v003.edl.json` |
| **Rendre** | Un job compile le plan, encode, vérifie la durée, écrit dans `outbox/`. | fichier + rapport |
| **Réutiliser** | Le rendu garde sa lignée (plan, version, source). | traçabilité |

### 5.2 Les objets

| Objet | Nature | Cycle de vie |
|---|---|---|
| **Projet** | une vidéo + sa transcription + ses mesures | créé à l'ingestion |
| **Proposition** | un changement *suggéré*, typé, avec preuve | `proposed → accepted / rejected / superseded` |
| **Plan** | un ensemble de changements validés, immuable | `draft → committed → rendered` |
| **Version** | un plan numéroté (`v001`, `v002`…) | jamais modifiée, seulement dépassée |
| **Job de rendu** | une exécution de plan | `queued → running → done / failed / cancelled` |
| **Session** | l'état de l'UI et la conversation | persistée sur disque |

### 5.3 Règles dures

1. **Une proposition n'est jamais appliquée par le cerveau.** Seul un
   `accept` explicite la transforme en changement validé.
2. **Le plan ne contient que des changements validés.** Aucune heuristique
   n'écrit dedans.
3. **Le rendu ne lit jamais l'état mémoire.** Il compile un plan immuable,
   identifié par sa version et son hash d'entrée.
4. **Le cerveau ne touche jamais FFmpeg.** Il remplit des schémas ; le
   compilateur traduit.
5. **Toute action est réversible** jusqu'au rendu, par un journal d'événements
   (undo/redo), et un rendu ne modifie jamais ses sources.
6. **L'UI reste utilisable sans cerveau** : lire, marquer, couper, rendre un
   plan déjà validé.

### 5.4 Versionnement et annulation

- Journal append-only : `events.jsonl` (`proposal.created`, `proposal.accepted`,
  `plan.committed`, `render.started`, `render.done`…).
- L'état courant est un **replay** du journal. Undo = rejouer sans le dernier
  événement ; redo = le réinsérer.
- Un plan committé est immuable ; on crée `v004` au lieu de modifier `v003`.
- Le rendu référence toujours `(project, plan_version, source_hash)`.

### 5.5 Le rendu est un job

- File locale (un seul job à la fois sur 8 Go), état persisté.
- Progression réelle : nombre de segments, étape, temps écoulé.
- Annulation propre (temp supprimé, outbox intact).
- Rapport final : durée attendue vs réelle, encodeur, taille, version du plan.
- Un rendu échoué ne laisse jamais un fichier partiel dans `outbox/`.

---

## 6. Architecture cible

### 6.1 Modules

```
firemotion/
├── core/
│   ├── model.py        Project, Proposal, Plan, Op, RenderJob (dataclasses)
│   ├── validate.py     un seul validateur, utilisé par l'API et le rendu
│   ├── edl.py          cuts → segments, ops → plan, hash, diff
│   └── events.py       journal append-only, replay, undo/redo
├── senses/
│   ├── transcript.py   import + normalisation (JSON, SRT, futur whisper.cpp)
│   └── measure.py      silencedetect, scènes, loudness, luminosité
├── brain/
│   ├── client.py       llama-server (OpenAI-compatible), démarrage/arrêt
│   ├── prompt.py       prompt système, schémas d'outils
│   ├── tools.py        outils = propositions, jamais des mutations directes
│   └── loop.py         boucle agent, streaming des étapes
├── render/
│   ├── compiler.py     plan → filtergraph (logique actuelle de render.py)
│   ├── ffmpeg.py       encodeur, Quick Sync, sondes
│   └── jobs.py         file, progression, annulation
├── server/
│   ├── app.py          routeur HTTP stdlib
│   ├── api.py          endpoints JSON
│   ├── sse.py          progression (chat, rendu) sans polling
│   └── media.py        streaming Range
├── web/                index.html, app.js, style.css
└── cli.py              même cœur, autre face
```

Les scripts racine `plan.py`, `review.py`, `render.py`, `agent.py` deviennent
des **wrappers minces** pendant la migration, puis sont retirés.

### 6.2 Données

```
inbox/                         entrée partagée (lecture seule pour le système)
outbox/                        sortie partagée (écriture des rendus uniquement)
plans/<projet>/
  v001.edl.json                plans immuables
  v002.edl.json
  events.jsonl                 journal (propositions, validations, rendus)
  measures.json                sens (cache)
sessions/<id>.json             conversation + état UI
cache/renders/<job>/           travail temporaire, supprimé après succès
```

Un plan :

```json
{
  "version": 3,
  "source": "inbox/test_clip.mp4",
  "source_hash": "sha256:…",
  "cuts": [[6.0, 9.0]],
  "segments": [[0.0, 6.0], [9.0, 13.0], [13.0, 24.0]],
  "ops": [
    {"op": "text", "start": 0.0, "end": 3.0, "text": "Chapitre 1",
     "position": "top", "size": 60, "provenance": "proposal:p-7"}
  ],
  "result_duration": 21.0,
  "created_at": "2026-11-27T09:41:00Z",
  "status": "committed"
}
```

### 6.3 API

| Méthode | Route | Rôle |
|---|---|---|
| `GET` | `/api/projects` | liste |
| `POST` | `/api/projects` | upload + ingestion |
| `GET` | `/api/projects/:id` | source, transcription, sens, plan courant |
| `POST` | `/api/projects/:id/turn` | instruction → propositions (SSE) |
| `POST` | `/api/proposals/:id/accept` | valider une proposition |
| `POST` | `/api/proposals/:id/reject` | rejeter |
| `POST` | `/api/projects/:id/plan` | committer une version |
| `POST` | `/api/projects/:id/render` | lancer un job |
| `GET` | `/api/jobs/:id` | état (SSE) |
| `POST` | `/api/jobs/:id/cancel` | annuler |
| `GET` | `/media/inbox/:file` | flux vidéo (Range) |
| `GET` | `/media/outbox/:file` | flux vidéo (Range) |

L'UI ne connaît que ces routes. Le CLI utilise le même cœur, pas le serveur.

### 6.4 Migration depuis l'existant

| Aujourd'hui | Devient |
|---|---|
| `agent.py` (monolithe) | `brain/` + `core/` + `server/api.py` |
| `webui.py` (importe l'agent) | `server/app.py` + client HTTP |
| `state["cuts"]` / `state["ops"]` | `Proposal` + `Plan` |
| `inbox/job.json` | argument direct du compilateur |
| `plan["approved"] = True` | `POST /plan` (acte explicite) |
| `plans/*.edl.json` (écrasé) | `plans/<projet>/vNNN.edl.json` (immuable) |
| `render.py` (dernier plan approuvé) | `render/compiler.py` + job |
| `web/static/*` | même emplacement, nouvelle DA |
| `smoke_test.py` | tests du cœur + un test API |

### 6.5 Références externes vérifiées

**`ffmpeg-skills` existe**, sous plusieurs formes. Vérification du 27/11/2026 :

| Dépôt | Ce que c'est | Décision |
|---|---|---|
| `kajisho5/ffmpeg-skill` | 42 outils FFmpeg, Python stdlib, contrat JSON, MCP, `--dry-run`, vérification de la sortie, MIT, ~11,8 k★, actif | **référence principale** pour `render/` |
| `chunpu/ffmpeg-skills` | collection de commandes prêtes à l'emploi pour assistants, sans licence déclarée | inspiration pour les recettes |
| `TroyJLorents-GH/ffmpeg_skills` | variante MIT, 1 commit, 0★ | à écarter pour l'instant |

`kajisho5/ffmpeg-skill` se décrit lui-même comme **les mains, pas le cerveau** :
c'est exactement la séparation de Braise. Il n'est **pas** une dépendance — le
pipeline reste sans pip/npm — mais il fixe le niveau d'exigence : flags
vérifiables, sortie contrôlée, pas de cloud.

---

## 7. Feuille de route

| Phase | Livrable | Critère d'acceptation |
|---|---|---|
| **P0 — DA** ✅ | `lab/da-preview.html` + ce document | La direction est validée ou corrigée avant toute ligne de code produit. |
| **P1a — Socle de calcul** ✅ | `firemotion/core/` : modèle, validation, EDL + `tests/test_core.py` | 23 tests verts ; `plan.py` produit le même EDL que l'ancien sur le clip de référence ; `smoke_test.py` 10/10. |
| **P1c — Face CLI** ✅ | `firemotion/cli.py`, `python3 -m firemotion`, `pyproject.toml`, `docs/CLI.md` | `status`, `doctor`, `test`, `run --no-brain`, `llm *` fonctionnent sans LLM ; le harness démarre sans charger de modèle. |
| **P1b — Journal** | `core/events.py` : événements, replay, undo/redo | Accepter/rejeter une proposition puis rejouer l'état ; undo/redo sans effet de bord. |
| **P2 — API** | `server/` + endpoints + SSE + médias | Un client `curl` fait : upload → proposition → accept → plan → rendu. |
| **P3 — UI lecture** | Nouvelle interface : lecteur, transcription, timeline, navigation | On peut lire, chercher, sélectionner, sans cerveau. |
| **P4 — UI revue** | File de propositions, accept/reject, plan versionné, undo | Le parcours complet se fait à la souris, le chat est optionnel. |
| **P5 — Rendu** | Jobs, progression, annulation, rapport | Un rendu annulé ne laisse aucun fichier ; un rendu terminé est traçable. |
| **P6 — Sens** | Ingestion transcription, mesures, génération optionnelle | Un clip sans transcript entre et devient éditable. |

Ordre volontaire : **DA → socle → API → UI → rendu → sens**. On ne refait pas
l'interface sur un socle qu'on va jeter.

### 7b. Socle implémenté (P1a)

`firemotion/core/` est en place et branché sur `plan.py` :

- `model.Plan`, `model.Proposal` — les artefacts du contrat, sérialisables.
- `validate.validate_cut(s)`, `validate_op(s)` — un seul validateur,
  `ValidationError`, sans FFmpeg ni état de session.
- `edl.merge_cuts`, `segments_from_cuts`, `build_plan` — l'arithmétique
  du montage, pure et testable.
- `tests/test_core.py` — 23 tests : `python3 -m unittest discover -s tests -v`.
- `smoke_test.py` — 10/10, dont un contrôle direct du cœur.

`plan.py` ne calcule plus : il lit `job.json`, appelle `build_plan`, écrit
l'EDL. Sur le clip de référence, le résultat est **identique** (mêmes cuts,
segments, ops, 15,0 s), avec en plus `version: 1` dans le plan.

Prochain incrément : **P1b — journal d'événements** (`core/events.py`),
puis **P2 — API**.

### 7c. Face CLI implémentée (P1c)

Le harness est désormais démarrable **sans LLM**, et le choix du cerveau est
un acte explicite :

```sh
python3 -m firemotion status          # projets, plans, cerveau, sorties
python3 -m firemotion doctor          # prérequis, sans charger de modèle
python3 -m firemotion test --quick    # 33 tests (cœur + CLI)
python3 -m firemotion run --no-brain  # API + UI, chat refusé proprement
python3 -m firemotion llm use none    # fournisseur : aucun
python3 -m firemotion llm use local   # llama.cpp + .gguf
python3 -m firemotion llm use openai --base-url …
```

- `firemotion/cli.py` : commandes `status`, `doctor`, `test`, `run`, `chat`,
  `llm list|status|use|start|stop|test`, sortie humaine ou `--json`.
- `webui.py` honore `BRAISE_NO_BRAIN=1` : pas de démarrage implicite du
  cerveau, badge « désactivé », `/api/chat` renvoie 503.
- `tests/test_cli.py` : 10 tests du contrat (parseur, statut, config, échecs).
- `pyproject.toml` déclare le point d'entrée `braise`, sans dépendance.
- `docs/CLI.md` fixe le contrat, les codes de sortie et la migration.

Le dépôt distant existe déjà : `git@github.com:AceKMS-PM/FireReplayMotion.git`
(vérifié en HTTPS : `main` = `c0ee32f`). Aucun push n'a été fait dans cet
incrément.


---

## 8. Décisions

### Tranchées

1. **Nom** : **Braise** pour le produit et la CLI ; le dépôt reste
   `FireReplayMotion` pendant la migration.
2. **Langue de l'UI** : **français**. Le code, les identifiants et les
   journaux techniques restent en anglais.
3. **Cerveau** : optionnel. `none` est un état de première classe ; le
   harness, les plans et le rendu ne dépendent jamais d'un LLM.

### Ouvertes

1. **Thème** : sombre uniquement (proposé) ou variante « papier » claire pour
   la transcription ?
2. **Transcription** : import seul (V1) ou génération locale `whisper.cpp`
   (coût RAM à mesurer) ?
3. **Multi-vidéo** : projet = une vidéo (proposé, cohérent avec la V1) ou
   collection dès la refonte ?
4. **Dépôt** : garder `FireReplayMotion` ou créer un dépôt `braise` distinct
   quand la CLI sera publiée ?
