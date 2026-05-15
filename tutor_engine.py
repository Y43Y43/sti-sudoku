"""
tutor_engine.py — Tuteur pédagogique avec intervention proactive et adaptation forte
STI Sudoku — DIC9340
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional
from sudoku_engine import Grid, SudokuRules, SudokuHeuristics
from student_model import StudentModel, HintLevel


# System prompt ultra-cadré pour Gemma 4B
TUTOR_SYSTEM_PROMPT = """Tu es Raphaël, tuteur Sudoku bienveillant et précis.

RÈGLES STRICTES :
- Ne donne JAMAIS la solution complète de la grille.
- Ne dépasse JAMAIS 3 phrases courtes.
- Réponds UNIQUEMENT en français.
- Sois encourageant mais factuel.
- Ne répète pas la consigne dans ta réponse.
- N'invente aucune règle : seules les règles classiques du Sudoku s'appliquent
  (chiffres 1 à 9, unicité dans la ligne, la colonne et le carré 3×3).

FORMAT : réponse directe, sans préambule, sans "Bien sûr !", sans liste à puces."""


@dataclass
class TutorDecision:
    should_intervene: bool
    intervention_type: str   # "validation" | "error" | "wrong_silent" | "hint" | "proactive"
    hint_level: Optional[HintLevel]
    target_cell: Optional[tuple[int, int]]
    context: dict = field(default_factory=dict)


class TutorEngine:
    def __init__(self, llm_client=None):
        self._llm = llm_client

    # ── Intervention proactive ────────────────────────────────────────────────
    def should_intervene_proactively(self, student: StudentModel) -> tuple[bool, str, dict]:
        """Détecte si l'apprenant est bloqué et nécessite une aide spontanée."""
        if student.consecutive_errors >= 3:
            return True, "proactive_errors", {
                "consecutive_errors": student.consecutive_errors,
                "level": student.level.value,
            }
        if student.consecutive_hint_requests >= 3:
            return True, "proactive_hints", {
                "consecutive_hint_requests": student.consecutive_hint_requests,
                "level": student.level.value,
            }
        return False, "", {}

    # ── Évaluation d'un coup ──────────────────────────────────────────────────
    def evaluate_move(self, grid: Grid, student: StudentModel,
                      row: int, col: int, value: int,
                      is_correct: bool, has_conflict: bool) -> TutorDecision:
        # Résolution du hint_level adaptatif (entier → HintLevel)
        try:
            hl_value = student.adaptive_hint_level
            adaptive_hl = HintLevel(hl_value) if isinstance(hl_value, int) else hl_value
        except Exception:
            adaptive_hl = HintLevel.TARGETED

        if is_correct and not has_conflict:
            return TutorDecision(True, "validation", None, (row, col),
                                 {"value": value, "row": row + 1, "col": col + 1,
                                  "level": student.level.value})
        if has_conflict:
            conflict_desc = SudokuRules.get_conflict_description(grid, row, col)
            return TutorDecision(True, "error", adaptive_hl, (row, col),
                                 {"value": value, "row": row + 1, "col": col + 1,
                                  "conflict_description": conflict_desc,
                                  "level": student.level.value})
        if not is_correct:
            return TutorDecision(True, "wrong_silent", adaptive_hl, (row, col),
                                 {"value": value, "row": row + 1, "col": col + 1,
                                  "level": student.level.value})
        return TutorDecision(False, "none", None, None, {})

    # ── Décision d'indice avec adaptation forte au niveau ─────────────────────
    def decide_hint(self, grid: Grid, student: StudentModel,
                    requested_cell: Optional[tuple[int, int]], solution: Grid) -> TutorDecision:
        lv = student.level.value
        if lv == "débutant":
            forced_level = HintLevel.FULL
        elif lv == "intermédiaire":
            forced_level = HintLevel.TARGETED
        else:
            forced_level = HintLevel.VAGUE

        if requested_cell and not grid[requested_cell[0]][requested_cell[1]]:
            target = requested_cell
        else:
            target = SudokuHeuristics.find_best_hint_cell(grid)
        if not target:
            return TutorDecision(False, "none", None, None, {"message": "Grille complète"})

        r, c = target
        elimination = SudokuHeuristics.explain_elimination(grid, r, c, solution[r][c])
        return TutorDecision(
            should_intervene=True,
            intervention_type="hint",
            hint_level=forced_level,
            target_cell=target,
            context={
                "row": r + 1, "col": c + 1,
                "solution_value": solution[r][c],
                "level": lv,
                "hint_level": forced_level.value,
                "elimination": elimination,
            },
        )

    # ─────────────────────────────────────────────────────────────────────────
    # PROMPTS — optimisés Gemma 4B : structurés, factuels, courts
    # ─────────────────────────────────────────────────────────────────────────

    def build_error_prompt(self, decision: TutorDecision) -> str:
        ctx = decision.context
        lv = ctx.get("level", "débutant")
        val, r, c = ctx["value"], ctx["row"], ctx["col"]
        conflict = ctx.get("conflict_description")

        if conflict:
            return (
                f"L'apprenant ({lv}) a placé le chiffre {val} en ligne {r}, colonne {c}.\n"
                f"PROBLÈME DÉTECTÉ : {conflict}\n\n"
                f"Ta tâche : explique GENTIMENT en 2 phrases pourquoi ce placement viole "
                f"une règle du Sudoku. Ne donne PAS la bonne valeur. Termine par un encouragement."
            )
        return (
            f"L'apprenant ({lv}) a placé le chiffre {val} en ligne {r}, colonne {c}.\n"
            f"Ce placement ne crée pas de conflit immédiat mais ce n'est PAS la bonne valeur.\n\n"
            f"Ta tâche : invite-le en 2 phrases à recompter les chiffres possibles dans cette "
            f"ligne, cette colonne et ce carré 3×3. Ne révèle PAS la bonne valeur."
        )

    def build_hint_prompt(self, decision: TutorDecision) -> str:
        ctx = decision.context
        lv = ctx["level"]
        hl = ctx["hint_level"]
        r, c = ctx["row"], ctx["col"]
        sol = ctx["solution_value"]
        elim = ctx["elimination"]
        row_vals = elim.get("row_values", [])
        col_vals = elim.get("col_values", [])
        box_vals = elim.get("box_values", [])
        candidates = elim.get("candidates", [])

        if hl == 1:  # VAGUE (apprenant avancé)
            return (
                f"L'apprenant ({lv}) demande un indice.\n"
                f"Cellule cible : ligne {r}, colonne {c}.\n\n"
                f"Ta tâche : donne UN indice TRÈS VAGUE en 1 seule phrase. Mentionne "
                f"juste la zone (ligne, colonne ou carré) à examiner. Ne donne ni la "
                f"cellule exacte ni le chiffre."
            )
        if hl == 2:  # TARGETED (intermédiaire)
            return (
                f"L'apprenant ({lv}) demande un indice ciblé.\n"
                f"Cellule cible : ligne {r}, colonne {c}.\n"
                f"FAITS :\n"
                f"- Chiffres déjà présents dans la ligne {r} : {row_vals}\n"
                f"- Chiffres déjà présents dans la colonne {c} : {col_vals}\n"
                f"- Chiffres déjà présents dans le carré 3×3 : {box_vals}\n\n"
                f"Ta tâche : guide l'apprenant en 2 phrases vers la cellule ligne {r} "
                f"colonne {c} et invite-le à raisonner par élimination. "
                f"Ne révèle PAS la bonne valeur."
            )
        # hl == 3 : FULL (débutant)
        return (
            f"L'apprenant ({lv}) a besoin d'une explication complète.\n"
            f"Cellule : ligne {r}, colonne {c}. Bonne valeur : {sol}.\n"
            f"FAITS :\n"
            f"- Chiffres présents dans la ligne {r} : {row_vals}\n"
            f"- Chiffres présents dans la colonne {c} : {col_vals}\n"
            f"- Chiffres présents dans le carré 3×3 : {box_vals}\n"
            f"- Seuls candidats possibles : {candidates}\n\n"
            f"Ta tâche : explique en 3 phrases simples pourquoi la bonne valeur est {sol}. "
            f"Donne la valeur et le raisonnement (élimination par ligne/colonne/carré)."
        )

    def build_analysis_prompt(self, row: int, col: int, value: int,
                              is_correct: bool, correct_value: int, level: str) -> str:
        if is_correct:
            return (
                f"L'apprenant ({level}) a placé {value} en ligne {row + 1}, colonne {col + 1}. "
                f"C'est CORRECT.\n\n"
                f"Ta tâche : félicite-le en 2 phrases et explique brièvement pourquoi cette "
                f"valeur convenait (élimination par ligne/colonne/carré)."
            )
        return (
            f"L'apprenant ({level}) a placé {value} en ligne {row + 1}, colonne {col + 1}. "
            f"La bonne valeur était {correct_value}.\n\n"
            f"Ta tâche : explique en 2 phrases la différence, sans humilier. Invite à "
            f"reprendre le raisonnement par élimination."
        )

    def build_proactive_prompt(self, ptype: str, pctx: dict, level: str,
                               consecutive_errors: int) -> str:
        """Signature compatible avec l'appel main.py : (ptype, pctx, level, consecutive_errors)."""
        if ptype == "proactive_errors":
            return (
                f"L'apprenant ({level}) vient de faire {consecutive_errors} erreurs "
                f"consécutives. Il est probablement bloqué ou frustré.\n\n"
                f"Ta tâche : interviens spontanément en 2 phrases TRÈS BIENVEILLANTES. "
                f"Encourage-le à respirer, puis rappelle le principe de base : pour chaque "
                f"case vide, regarder ce qui manque dans la ligne, la colonne et le carré 3×3."
            )
        # proactive_hints
        return (
            f"L'apprenant ({level}) demande plusieurs indices d'affilée sans progresser.\n\n"
            f"Ta tâche : interviens spontanément en 2 phrases. Encourage-le à essayer de "
            f"raisonner par lui-même sur une case facile avant de redemander de l'aide."
        )

    # ── Appel LLM avec contrôle qualité ───────────────────────────────────────
    async def explain(self, prompt: str, proactive: bool = False) -> str:
        if not self._llm:
            return self._fallback_explanation(prompt, proactive)

        system = TUTOR_SYSTEM_PROMPT
        if proactive:
            system += (
                "\n\nCONTEXTE : tu interviens SPONTANÉMENT car l'apprenant semble bloqué. "
                "Sois particulièrement chaleureux et bref."
            )

        try:
            response = await self._llm.complete(system, prompt, max_tokens=180)
        except Exception as e:
            print(f"[LLM] complete() failed: {e}")
            return self._fallback_explanation(prompt, proactive)

        # Contrôle qualité : si la réponse est vide, trop courte ou suspecte, fallback
        if not self._is_valid_response(response):
            print(f"[LLM] Low-quality response, using fallback: {response[:80]!r}")
            return self._fallback_explanation(prompt, proactive)

        return response.strip()

    @staticmethod
    def _is_valid_response(text: str) -> bool:
        """Filtre les réponses LLM manifestement mauvaises."""
        if not text or not text.strip():
            return False
        cleaned = text.strip()
        if len(cleaned) < 15:  # trop court pour être pédagogique
            return False
        if len(cleaned) > 800:  # trop long → souvent hallucination
            return False
        # Marqueurs typiques d'échec / hors-sujet
        bad_markers = ["I cannot", "I can't", "As an AI", "En tant qu'IA",
                       "<|", "```", "system:", "user:"]
        lower = cleaned.lower()
        if any(m.lower() in lower for m in bad_markers):
            return False
        return True

    @staticmethod
    def _fallback_explanation(prompt: str, proactive: bool = False) -> str:
        p = prompt.lower()
        if proactive:
            return ("🌟 Prends une grande respiration ! Pour chaque case vide, regarde "
                    "calmement quels chiffres manquent dans sa ligne, sa colonne et son carré 3×3.")
        if "conflit" in p or "problème détecté" in p:
            return ("⚠ Ce chiffre est déjà présent dans la même ligne, colonne ou carré 3×3. "
                    "Chaque chiffre de 1 à 9 ne doit apparaître qu'une fois par zone.")
        if "indice vague" in p or "très vague" in p:
            return "🔍 Cherche une zone où il ne reste qu'une seule case vide — c'est souvent par là qu'il faut commencer."
        if "indice ciblé" in p:
            return ("💡 Pour cette cellule, liste les chiffres déjà présents dans sa ligne, "
                    "sa colonne et son carré 3×3 : le bon chiffre est celui qui n'apparaît dans aucune des trois zones.")
        if "explication complète" in p or "bonne valeur" in p:
            return ("📘 Procède par élimination : note les chiffres présents dans la ligne, "
                    "la colonne et le carré 3×3 de la case. Le chiffre manquant dans les trois zones est la bonne réponse.")
        return "Vérifie chaque case en regardant sa ligne, sa colonne et son carré 3×3."
