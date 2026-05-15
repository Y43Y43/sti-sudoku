# STI Sudoku — DIC9340

Système Tutoriel Intelligent pour l'apprentissage du Sudoku.  
Backend Python/FastAPI · LLM local via LM Studio · Aucune clé d'API requise.

---

## Prérequis

| Outil | Version minimale | Vérification |
|-------|-----------------|--------------|
| Python | 3.11 | `python --version` |
| Conda (Anaconda / Miniconda) | toute version | `conda --version` |
| LM Studio | 0.3+ | [lmstudio.ai](https://lmstudio.ai) |

---

## 1. Préparer LM Studio

1. Ouvrir LM Studio
2. Onglet **My Models** → charger **Qwen2.5 14B Instruct** (ou tout modèle instruct disponible)
3. Onglet **Developer** → cliquer **Start Server**
4. Vérifier que le statut affiche **Running on port 1234**
5. Copier le nom exact du modèle affiché (ex: `qwen2.5-14b-instruct`)

> LM Studio doit rester ouvert pendant toute la durée des tests.

---

## 2. Créer l'environnement conda

Ouvrir **Anaconda Prompt** (ou PowerShell avec conda activé) :

```powershell
conda create -n sti-sudoku python=3.11 -y
conda activate sti-sudoku
```

---

## 3. Installer les dépendances

Depuis le dossier du projet :

```powershell
cd C:\chemin\vers\sudoku_sti
pip install -r requirements.txt
```

Dépendances installées : `fastapi`, `uvicorn`, `pydantic`, `httpx`.

---

## 4. Configurer le modèle LM Studio

Remplacer `qwen2.5-14b-instruct` par le nom exact affiché dans LM Studio :

**Windows (PowerShell / Anaconda Prompt) :**
```powershell
$env:LM_STUDIO_MODEL = "qwen2.5-14b-instruct"
```

**Variable optionnelle** — uniquement si LM Studio tourne sur un port différent :
```powershell
$env:LM_STUDIO_URL = "http://localhost:1234/v1"
```

---

## 5. Démarrer le serveur API

**Terminal 1** (garder ouvert) :

```powershell
conda activate sti-sudoku
cd C:\chemin\vers\sudoku_sti
$env:LM_STUDIO_MODEL = "qwen2.5-14b-instruct"
uvicorn main:app --reload --port 8000
```

Sortie attendue :
```
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
INFO:     Application startup complete.
```

---

## 6. Lancer les tests

**Terminal 2** (nouveau Anaconda Prompt) :

```powershell
conda activate sti-sudoku
cd C:\chemin\vers\sudoku_sti
python test_api.py
```

Sortie attendue (tous les tests passent) :
```
── Health
  ✓  Serveur actif (200)
  ✓  Backend LLM = lm_studio
  ·  LLM URL   : http://localhost:1234/v1
  ·  LLM Model : qwen2.5-14b-instruct

── POST /session — création
  ✓  Session créée (201) en 2.3s
  ✓  puzzle 9×9 présent
  ✓  student_model présent
  ✓  KC initialisés à 0.0
  ✓  difficulty dans la réponse
...
══════════════════════════════════════════════════════
  ✓  20/20 tests réussis  — tout est bon
══════════════════════════════════════════════════════
```

### Option sans LLM (tester la logique seule, LM Studio non démarré)

```powershell
python test_api.py --no-llm
```

---

## 7. Documentation interactive

Avec le serveur actif, ouvrir dans le navigateur :

```
http://localhost:8000/docs
```

Interface Swagger complète — permet de tester chaque endpoint manuellement.

---

## Endpoints REST

| Méthode | Chemin | Description |
|---------|--------|-------------|
| GET | `/health` | Santé du serveur + info LLM actif |
| POST | `/session` | Créer une session (`difficulty`: easy / medium / hard) |
| GET | `/session/{id}` | État courant (grille + modèle KC) |
| POST | `/session/{id}/move` | Jouer un coup → feedback pédagogique LLM |
| POST | `/session/{id}/hint` | Demander un indice adapté (niveaux 1→3) |
| POST | `/session/{id}/analyze` | Analyse pédagogique d'une cellule saisie |
| GET | `/session/{id}/model` | Modèle apprenant détaillé (scores KC) |
| DELETE | `/session/{id}` | Fermer la session |

---

## Architecture STI (3 couches — Nwana 1990)

```
sudoku_engine.py      Couche 1 — Modèle du domaine
                      Règles Si→Alors (CBM), heuristiques KC
                      (naked_single, hidden_single)

student_model.py      Couche 2 — Modèle de l'apprenant
                      Knowledge tracing déterministe par KC
                      Scores [0.0–1.0], niveau, métriques

tutor_engine.py       Couche 3 — Modèle pédagogique
                      Décision d'intervention, aide graduée (3 niveaux)
                      Construction des prompts LLM

llm_client.py         Client LM Studio (OpenAI-compat, localhost)
puzzle_generator.py   Générateur de puzzles backtracking (easy/medium/hard)
main.py               API FastAPI — 7 endpoints REST
test_api.py           Script de tests CLI complet
requirements.txt      Dépendances Python
```

---

## Paradigme pédagogique

**Modèle du domaine** : Constraint-Based Modeling (CBM)  
Le domaine Sudoku est entièrement défini par des contraintes (unicité ligne/colonne/carré 3×3). Toute vérification est une vérification de contrainte — aucune procédure de résolution imposée à l'apprenant.

**Knowledge Components (KC)** :

| KC | Technique | Maîtrisé si score ≥ 0.70 |
|----|-----------|--------------------------|
| `naked_single` | Une seule valeur possible dans la cellule | Score +0.10 par coup correct |
| `hidden_single` | Valeur unique dans une ligne/colonne/carré | Score −0.05 par coup incorrect |

**Aide graduée** :

| Condition | Niveau | Indice fourni |
|-----------|--------|---------------|
| Avancé (erreur < 15 %) | 1 — Vague | « Regarde cette ligne » |
| Intermédiaire (15–35 %) | 2 — Ciblé | « Il manque un 5 dans ce carré » |
| Débutant (erreur > 35 %) | 3 — Complet | Explication par élimination |
| ≥ 2 indices consécutifs | 3 — Complet | Escalade automatique |
| ≥ 3 erreurs consécutives | Proactif | Intervention non sollicitée |

---

## Contraintes LLM

Le `TUTOR_SYSTEM_PROMPT` dans `tutor_engine.py` impose au modèle :

1. Ne jamais donner la solution complète de la grille
2. Ne pas inventer de règles du Sudoku
3. Expliquer le POURQUOI, pas seulement le quoi
4. Adapter le langage au niveau de l'apprenant
5. Répondre en français, 2–4 phrases maximum
