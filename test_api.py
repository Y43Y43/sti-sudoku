"""
test_api.py — Tests CLI du STI Sudoku
STI Sudoku — DIC9340
"""

from __future__ import annotations
import sys
import json
import time
import urllib.request
import urllib.error

BASE = "http://localhost:8000"
NO_LLM = "--no-llm" in sys.argv

OK  = "\033[92m+\033[0m"
ERR = "\033[91mX\033[0m"
INF = "\033[94m.\033[0m"
HDR = "\033[1m\033[94m"
RST = "\033[0m"

passed = failed = 0


def req(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(BASE + path, data=data,
                               headers={"Content-Type": "application/json"},
                               method=method)
    try:
        resp = urllib.request.urlopen(r, timeout=120)
        if resp.status == 204:
            return resp.status, {}
        return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        raw = e.read().decode(errors="replace")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"_raw": raw}
    except Exception as ex:
        print(f"       [EXCEPTION] {type(ex).__name__}: {ex}")
        return 0, {}


def check(label, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"  {OK}  {label}")
    else:
        failed += 1
        print(f"  {ERR}  {label}")
        if detail:
            print(f"       {detail}")


def section(title):
    print(f"\n{HDR}-- {title} {RST}")


section("Health")
status, body = req("GET", "/health")
check("Serveur actif (200)", status == 200)
check("Backend LLM = lm_studio", body.get("llm_backend") == "lm_studio")
print(f"  {INF}  LLM URL   : {body.get('llm_url')}")
print(f"  {INF}  LLM Model : {body.get('llm_model')}")

section("POST /session")
print(f"  {INF}  Génération du puzzle...")
t0 = time.time()
status, body = req("POST", "/session", {"difficulty": "easy"})
elapsed = round(time.time() - t0, 1)
check(f"Session créée (201) en {elapsed}s", status == 201)
check("puzzle 9x9 présent", len(body.get("puzzle", [])) == 9)
check("student_model présent", "student_model" in body)
check("KC initialisés à 0.0", all(
    v == 0.0 for v in body.get("student_model", {}).get("mastered_techniques", {}).values()
))
check("difficulty dans la réponse", body.get("difficulty") == "easy")

SESSION_ID = body.get("session_id", "")
PUZZLE = body.get("puzzle", [[0]*9]*9)
print(f"  {INF}  Session ID : {SESSION_ID[:8]}")

empty_cell = None
for r in range(9):
    for c in range(9):
        if PUZZLE[r][c] == 0:
            empty_cell = (r, c)
            break
    if empty_cell:
        break

section("POST /move - effacement")
r0, c0 = empty_cell
status, body = req("POST", f"/session/{SESSION_ID}/move", {"row": r0, "col": c0, "value": 0})
check("Effacement accepté (200)", status == 200)
check("feedback = 'Cellule effacée'", "effac" in body.get("feedback", "").lower())

section("POST /move - cellule donnée (400)")
given_cell = next((r, c) for r in range(9) for c in range(9) if PUZZLE[r][c] != 0)
status, body = req("POST", f"/session/{SESSION_ID}/move",
                   {"row": given_cell[0], "col": given_cell[1], "value": 5})
check("Cellule donnée -> 400", status == 400)

section("POST /move - coup correct")
best_move = None
for v in range(1, 10):
    status, body = req("POST", f"/session/{SESSION_ID}/move", {"row": r0, "col": c0, "value": v})
    if status == 200 and body.get("is_correct"):
        best_move = (v, body)
        break
    req("POST", f"/session/{SESSION_ID}/move", {"row": r0, "col": c0, "value": 0})

if best_move:
    v, body = best_move
    check("Coup correct (is_correct=True)", body.get("is_correct"))
    check("Pas de conflit", not body.get("has_conflict"))
    check("correct_moves = 1", body.get("student_model", {}).get("correct_moves") == 1)
    check("feedback non vide", len(body.get("feedback", "")) > 0)
    technique = body.get("technique_detected")
    print(f"  {INF}  Technique KC : {technique or 'aucune'}")
else:
    print(f"  {INF}  Aucune valeur correcte trouvée")

section("POST /move - coup incorrect (conflit)")
r1 = empty_cell[0]
c1 = next(c for c in range(9) if PUZZLE[r1][c] == 0 and c != empty_cell[1])
existing = next((PUZZLE[r1][c] for c in range(9) if PUZZLE[r1][c] != 0), 1)
status, body = req("POST", f"/session/{SESSION_ID}/move",
                   {"row": r1, "col": c1, "value": existing})
check("Conflit détecté", status == 200 and body.get("has_conflict"))
check("error_count incrémenté", body.get("student_model", {}).get("error_count", 0) >= 1)
if not NO_LLM:
    check("Feedback LLM non vide", len(body.get("feedback", "")) > 20)
    print(f"  {INF}  Feedback : {body.get('feedback', '')[:120]}")
req("POST", f"/session/{SESSION_ID}/move", {"row": r1, "col": c1, "value": 0})

section("POST /hint")
status, body = req("POST", f"/session/{SESSION_ID}/hint", {"row": None, "col": None})
print(f"  {INF}  DEBUG : status={status} keys={list(body.keys())}")
check("Indice obtenu (200)", status == 200)
check("hint_level dans {1,2,3}", body.get("hint_level") in (1, 2, 3))
check("target_cell présent", "target_cell" in body)
check("hint_count = 1", body.get("student_model", {}).get("hint_count") == 1)
check("consecutive_hint_requests = 1",
      body.get("student_model", {}).get("consecutive_hint_requests") == 1)
if not NO_LLM and status == 200:
    check("Feedback LLM indice", len(body.get("feedback", "")) > 10)
    print(f"  {INF}  Indice niveau {body.get('hint_level')} : {body.get('feedback', '')[:120]}")

section("POST /hint - 2e demande (escalade)")
status, body2 = req("POST", f"/session/{SESSION_ID}/hint", {"row": None, "col": None})
check("2e indice (200)", status == 200)
check("consecutive_hint_requests = 2",
      body2.get("student_model", {}).get("consecutive_hint_requests") == 2)
check("hint_level escaladé = 3", body2.get("hint_level") == 3)

section("POST /analyze")
if best_move:
    status, body = req("POST", f"/session/{SESSION_ID}/analyze", {"row": r0, "col": c0})
    check("Analyze 200", status == 200)
    check("is_correct=True", body.get("is_correct"))
    check("correct_value présent", "correct_value" in body)
    if not NO_LLM:
        check("Feedback analyse", len(body.get("feedback", "")) > 10)

section("GET /model")
status, body = req("GET", f"/session/{SESSION_ID}/model")
check("Lecture modèle 200", status == 200)
sm = body.get("student_model", {})
check("mastered_techniques présent", "mastered_techniques" in sm)
check("naked_single KC présent", "naked_single" in sm.get("mastered_techniques", {}))
check("hidden_single KC présent", "hidden_single" in sm.get("mastered_techniques", {}))
print(f"  {INF}  KC scores : {sm.get('mastered_techniques')}")

section("GET /session")
status, body = req("GET", f"/session/{SESSION_ID}")
check("État session 200", status == 200)
check("grid 9x9 présent", len(body.get("grid", [])) == 9)
check("empty_cells > 0", body.get("empty_cells", 0) > 0)

section("DELETE /session")
status, _ = req("DELETE", f"/session/{SESSION_ID}")
check("Suppression 204", status == 204)
status, _ = req("GET", f"/session/{SESSION_ID}")
check("Session 404 après suppression", status == 404)

total = passed + failed
print(f"\n{'='*50}")
print(f"  {passed}/{total} tests réussis", end="")
if failed:
    print(f"   ({failed} échoués)")
else:
    print("  -- tout est bon")
print(f"{'='*50}\n")
sys.exit(0 if failed == 0 else 1)
