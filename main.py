"""
main.py — API FastAPI du STI Sudoku
STI Sudoku — DIC9340

Endpoints REST :
  POST   /session                  Crée une session de jeu
  GET    /session/{id}             État courant (grille + modèle KC)
  POST   /session/{id}/move        Joue un coup → feedback pédagogique
  POST   /session/{id}/hint        Demande un indice adapté
  POST   /session/{id}/analyze     Analyse pédagogique d'une cellule
  GET    /session/{id}/model       Modèle apprenant détaillé (S7)
  DELETE /session/{id}             Ferme la session
  GET    /health                   Santé + info backend LLM
"""

from __future__ import annotations
import os
import uuid
import time
import asyncio
from typing import Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from sudoku_engine import Grid, SudokuRules, SudokuHeuristics
from student_model import StudentModel
from tutor_engine import TutorEngine
from llm_client import build_llm_client
from puzzle_generator import puzzle_bank


# ── Session store ─────────────────────────────────────────────────────────────
class GameSession:
    def __init__(self, session_id: str, puzzle: Grid, solution: Grid):
        self.session_id = session_id
        self.puzzle = puzzle
        self.solution = solution
        self.grid = [row[:] for row in puzzle]
        self.student = StudentModel(session_id=session_id)
        self.created_at = time.time()
        self.hint_cell: Optional[tuple[int, int]] = None


SESSIONS: dict[str, GameSession] = {}


# ── Lifespan : initialise le tuteur et le client LLM ─────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    llm = build_llm_client()
    app.state.tutor = TutorEngine(llm_client=llm)
    app.state.llm_url = os.getenv("LM_STUDIO_URL", "http://localhost:1234/v1")
    app.state.llm_model = os.getenv("LM_STUDIO_MODEL", "local-model")
    print(f"[STARTUP] LLM backend: {app.state.llm_url} | model: {app.state.llm_model}")
    yield


# ── UNE SEULE instance FastAPI ────────────────────────────────────────────────
app = FastAPI(
    title="STI Sudoku — DIC9340",
    description="Système Tutoriel Intelligent pour l'apprentissage du Sudoku",
    version="2.0.0",
    lifespan=lifespan,
)

# ── CORS : une SEULE configuration valide ────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
print("[CORS] Middleware applied: origin=http://localhost:3000, credentials=True")


# ── Schémas Pydantic ─────────────────────────────────────────────────────────
class SessionCreate(BaseModel):
    difficulty: str = Field(default="easy", pattern="^(easy|medium|hard)$")


class SessionResponse(BaseModel):
    session_id: str
    puzzle: list[list[int]]
    difficulty: str
    student_model: dict
    created_at: float


class MoveRequest(BaseModel):
    row: int = Field(ge=0, le=8)
    col: int = Field(ge=0, le=8)
    value: int = Field(ge=0, le=9)


class MoveResponse(BaseModel):
    success: bool
    is_correct: bool
    has_conflict: bool
    conflicts: list[tuple[int, int]]
    feedback: str
    technique_detected: Optional[str]
    student_model: dict
    game_complete: bool


class HintRequest(BaseModel):
    row: Optional[int] = Field(default=None, ge=0, le=8)
    col: Optional[int] = Field(default=None, ge=0, le=8)


class HintResponse(BaseModel):
    hint_level: int
    target_cell: tuple[int, int]
    feedback: str
    student_model: dict


class AnalyzeRequest(BaseModel):
    row: int = Field(ge=0, le=8)
    col: int = Field(ge=0, le=8)


class AnalyzeResponse(BaseModel):
    is_correct: bool
    correct_value: int
    feedback: str


class StudentModelResponse(BaseModel):
    student_model: dict
    grid: list[list[int]]
    conflicts: list[tuple[int, int]]
    empty_cells: int


# ── Helpers ───────────────────────────────────────────────────────────────────
def get_session(session_id: str) -> GameSession:
    s = SESSIONS.get(session_id)
    if not s:
        raise HTTPException(404, detail=f"Session '{session_id}' introuvable.")
    return s


def detect_technique(grid: Grid, r: int, c: int) -> Optional[str]:
    if grid[r][c] != 0:
        return None
    if SudokuHeuristics.naked_single(grid, r, c) is not None:
        return "naked_single"
    if SudokuHeuristics.hidden_single(grid, r, c) is not None:
        return "hidden_single"
    return None


def _fallback_hint(level: int, r: int, c: int, session: GameSession) -> str:
    """Indice algorithmique adapté au niveau, sans LLM."""
    if level == 1:  # VAGUE (avancé)
        return (
            "🔍 Examine attentivement la grille. Il existe une cellule où un seul "
            "chiffre est possible — à toi de la trouver."
        )
    if level == 2:  # TARGETED (intermédiaire)
        return (
            f"💡 Concentre-toi sur la cellule ligne {r + 1}, colonne {c + 1}. "
            f"Liste les chiffres déjà présents dans sa ligne, sa colonne et son "
            f"carré 3×3 : le bon chiffre est celui qui n'y apparaît jamais."
        )
    # level == 3, FULL (débutant)
    correct = session.solution[r][c]
    return (
        f"🪄 Pour la cellule ligne {r + 1}, colonne {c + 1}, la bonne valeur est "
        f"**{correct}**. Vérifie : ce chiffre n'apparaît ni dans la ligne {r + 1}, "
        f"ni dans la colonne {c + 1}, ni dans son carré 3×3. C'est donc le seul possible."
    )


# ── Endpoints ─────────────────────────────────────────────────────────────────
@app.post("/session", response_model=SessionResponse, status_code=201)
async def create_session(body: SessionCreate):
    puzzle, solution = puzzle_bank.get(body.difficulty)
    sid = str(uuid.uuid4())
    session = GameSession(session_id=sid, puzzle=puzzle, solution=solution)
    SESSIONS[sid] = session
    return SessionResponse(
        session_id=sid,
        puzzle=session.puzzle,
        difficulty=body.difficulty,
        student_model=session.student.to_dict(),
        created_at=session.created_at,
    )


@app.get("/session/{session_id}", response_model=StudentModelResponse)
async def get_session_state(session_id: str):
    session = get_session(session_id)
    conflicts = list(SudokuRules.find_conflicts(session.grid))
    return StudentModelResponse(
        student_model=session.student.to_dict(),
        grid=session.grid,
        conflicts=conflicts,
        empty_cells=SudokuRules.count_empty(session.grid),
    )


@app.post("/session/{session_id}/move", response_model=MoveResponse)
async def play_move(session_id: str, body: MoveRequest):
    session = get_session(session_id)
    r, c, v = body.row, body.col, body.value

    if session.puzzle[r][c] != 0:
        raise HTTPException(400, "Cette cellule est une valeur donnée.")

    # ---- 1. Intervention PROACTIVE (avant toute modification) ----
    proactive, ptype, pctx = app.state.tutor.should_intervene_proactively(session.student)
    if proactive:
        try:
            prompt = app.state.tutor.build_proactive_prompt(
                ptype, pctx, session.student.level.value, session.student.consecutive_errors
            )
            feedback = await asyncio.wait_for(
                app.state.tutor.explain(prompt, proactive=True),
                timeout=45.0,
            )
        except Exception as e:
            print(f"[ERROR] Proactive intervention failed: {e}")
            feedback = (
                "🛑 Prends un instant pour respirer. Reviens à la base : pour chaque "
                "case vide, regarde ce qui est déjà dans la ligne, la colonne et le "
                "carré 3×3 — le bon chiffre est celui qui n'y figure pas."
            )
        return MoveResponse(
            success=True,
            is_correct=False,
            has_conflict=False,
            conflicts=[],
            feedback=feedback,
            technique_detected=None,
            student_model=session.student.to_dict(),
            game_complete=False,
        )

    # ---- 2. Détection du KC avant placement ----
    technique = detect_technique(session.grid, r, c) if v != 0 else None

    # ---- 3. Modifier la grille ----
    session.grid[r][c] = v

    if v == 0:
        return MoveResponse(
            success=True, is_correct=False, has_conflict=False,
            conflicts=[], feedback="Cellule effacée.",
            technique_detected=None,
            student_model=session.student.to_dict(),
            game_complete=False,
        )

    is_correct = v == session.solution[r][c]
    has_conflict = (r, c) in SudokuRules.find_conflicts(session.grid)
    all_conflicts = list(SudokuRules.find_conflicts(session.grid))

    # ---- 4. Mise à jour du modèle apprenant ----
    session.student.record_move(
        row=r, col=c,
        value_placed=v, value_correct=session.solution[r][c],
        has_conflict=has_conflict,
        hint_was_active=(session.hint_cell == (r, c)),
        technique_used=technique,
    )
    if technique:
        session.student.update_kc_mastery(technique, correct=is_correct)

    session.hint_cell = None

    # ---- 5. Décision pédagogique normale ----
    decision = app.state.tutor.evaluate_move(
        grid=session.grid, student=session.student,
        row=r, col=c, value=v,
        is_correct=is_correct, has_conflict=has_conflict,
    )

    # ---- 6. Feedback LLM (erreur / wrong_silent) — toujours défini ----------
    feedback = ""
    try:
        if decision.should_intervene and decision.intervention_type in ("error", "wrong_silent"):
            prompt = app.state.tutor.build_error_prompt(decision)
            feedback = await asyncio.wait_for(
                app.state.tutor.explain(prompt),
                timeout=45.0,
            )
        elif is_correct and not has_conflict:
            feedback = f"✓ Correct — {v} bien placé en ligne {r + 1}, colonne {c + 1}."
        else:
            feedback = "Vérifiez qu'il n'y a pas de doublon dans la ligne, la colonne ou le carré 3×3."
    except Exception as e:
        print(f"[ERROR] Feedback /move failed: {e}")
        if is_correct and not has_conflict:
            feedback = f"✓ Correct — {v} placé en ligne {r + 1}, colonne {c + 1}."
        elif has_conflict:
            feedback = "⚠ Ce chiffre apparaît déjà dans la ligne, la colonne ou le carré 3×3."
        else:
            feedback = "✗ Ce n'est pas la bonne valeur. Vérifie les contraintes."

    game_complete = SudokuRules.is_complete(session.grid, session.solution)

    return MoveResponse(
        success=True,
        is_correct=is_correct,
        has_conflict=has_conflict,
        conflicts=all_conflicts,
        feedback=feedback,
        technique_detected=technique,
        student_model=session.student.to_dict(),
        game_complete=game_complete,
    )


@app.post("/session/{session_id}/hint", response_model=HintResponse)
async def request_hint(session_id: str, body: HintRequest):
    session = get_session(session_id)
    requested = (
        (body.row, body.col)
        if body.row is not None and body.col is not None
        else None
    )

    decision = app.state.tutor.decide_hint(
        grid=session.grid,
        student=session.student,
        requested_cell=requested,
        solution=session.solution,
    )

    if not decision.should_intervene:
        raise HTTPException(400, "Aucune cellule disponible pour un indice.")

    session.student.record_hint()
    session.hint_cell = decision.target_cell
    r, c = decision.target_cell
    level = decision.hint_level.value

    feedback = ""
    try:
        prompt = app.state.tutor.build_hint_prompt(decision)
        feedback = await asyncio.wait_for(
            app.state.tutor.explain(prompt),
            timeout=30.0,
        )
    except asyncio.TimeoutError:
        print("[HINT] LLM timeout — fallback used")
        feedback = _fallback_hint(level, r, c, session)
    except Exception as e:
        print(f"[HINT] LLM error: {e} — fallback used")
        feedback = _fallback_hint(level, r, c, session)

    if not feedback or not feedback.strip():
        feedback = _fallback_hint(level, r, c, session)

    return HintResponse(
        hint_level=level,
        target_cell=decision.target_cell,
        feedback=feedback,
        student_model=session.student.to_dict(),
    )


@app.post("/session/{session_id}/analyze", response_model=AnalyzeResponse)
async def analyze_cell(session_id: str, body: AnalyzeRequest):
    session = get_session(session_id)
    r, c = body.row, body.col

    if session.puzzle[r][c] != 0:
        raise HTTPException(400, "Cellule donnée — pas de saisie utilisateur.")
    v = session.grid[r][c]
    if v == 0:
        raise HTTPException(400, "Cellule vide — rien à analyser.")

    is_correct = v == session.solution[r][c]
    correct_value = session.solution[r][c]

    feedback = ""
    try:
        prompt = app.state.tutor.build_analysis_prompt(
            row=r, col=c, value=v,
            is_correct=is_correct, correct_value=correct_value,
            level=session.student.level.value,
        )
        feedback = await asyncio.wait_for(
            app.state.tutor.explain(prompt),
            timeout=30.0,
        )
    except Exception as e:
        print(f"[ERROR] Analyze failed: {e}")
        feedback = (
            f"✓ La valeur {v} est correcte pour cette cellule."
            if is_correct else
            f"La valeur correcte est {correct_value}."
        )

    return AnalyzeResponse(
        is_correct=is_correct,
        correct_value=correct_value,
        feedback=feedback,
    )


@app.get("/session/{session_id}/model")
async def get_student_model(session_id: str):
    session = get_session(session_id)
    return {"student_model": session.student.to_dict()}


@app.delete("/session/{session_id}", status_code=204)
async def delete_session(session_id: str):
    get_session(session_id)
    del SESSIONS[session_id]


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "sessions_active": len(SESSIONS),
        "llm_backend": "lm_studio",
        "llm_url": getattr(app.state, "llm_url", "n/a"),
        "llm_model": getattr(app.state, "llm_model", "n/a"),
    }
