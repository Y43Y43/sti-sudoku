import urllib.request, urllib.error, json

BASE = "http://localhost:8000"

def req(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(BASE + path, data=data,
                               headers={"Content-Type": "application/json"},
                               method=method)
    try:
        resp = urllib.request.urlopen(r, timeout=120)
        if resp.status == 204:
            return resp.status, {}
        raw = resp.read().decode()
        return resp.status, json.loads(raw)
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        print(f"  [HTTP {e.code}] {path}")
        print(f"  RAW = {raw[:400]}")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {}
    except Exception as ex:
        print(f"  [EXCEPTION] {type(ex).__name__}: {ex}")
        return 0, {}

# Reproduit la séquence du test
print("1. Création session...")
s, b = req("POST", "/session", {"difficulty": "easy"})
sid = b["session_id"]
PUZZLE = b["puzzle"]
print(f"   sid={sid[:8]}")

# Trouver cellule vide
empty = None
for r in range(9):
    for c in range(9):
        if PUZZLE[r][c] == 0:
            empty = (r, c); break
    if empty: break
r0, c0 = empty
print(f"   cellule vide : ({r0},{c0})")

print("2. Effacement...")
req("POST", f"/session/{sid}/move", {"row": r0, "col": c0, "value": 0})

print("3. Cellule donnée (400 attendu)...")
gr = next((r,c) for r in range(9) for c in range(9) if PUZZLE[r][c] != 0)
req("POST", f"/session/{sid}/move", {"row": gr[0], "col": gr[1], "value": 5})

print("4. Recherche valeur correcte...")
for v in range(1, 10):
    s, b = req("POST", f"/session/{sid}/move", {"row": r0, "col": c0, "value": v})
    if s == 200 and b.get("is_correct"):
        print(f"   trouvé : v={v}")
        break
    req("POST", f"/session/{sid}/move", {"row": r0, "col": c0, "value": 0})

print("5. Coup incorrect...")
r1 = r0
c1 = next(c for c in range(9) if PUZZLE[r1][c] == 0 and c != c0)
ex_val = next((PUZZLE[r1][c] for c in range(9) if PUZZLE[r1][c] != 0), 1)
req("POST", f"/session/{sid}/move", {"row": r1, "col": c1, "value": ex_val})
req("POST", f"/session/{sid}/move", {"row": r1, "col": c1, "value": 0})

print("6. HINT (le moment de vérité)...")
s, b = req("POST", f"/session/{sid}/hint", {"row": None, "col": None})
print(f"   STATUS = {s}")
print(f"   BODY KEYS = {list(b.keys())}")
print(f"   BODY = {json.dumps(b, ensure_ascii=False)[:500]}")
