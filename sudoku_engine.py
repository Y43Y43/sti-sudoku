"""
sudoku_engine.py — Moteur logique Sudoku
STI Sudoku — DIC9340

Modèle du domaine : représentation de la grille, règles de jeu,
détection de conflits, validation, techniques de résolution.
"""

from __future__ import annotations
from typing import Optional


# ── Types ──────────────────────────────────────────────────────────────────────

Grid = list[list[int]]   # 9×9, 0 = cellule vide


# ── Puzzle de démonstration ────────────────────────────────────────────────────

DEFAULT_PUZZLE: Grid = [
    [5, 3, 0, 0, 7, 0, 0, 0, 0],
    [6, 0, 0, 1, 9, 5, 0, 0, 0],
    [0, 9, 8, 0, 0, 0, 0, 6, 0],
    [8, 0, 0, 0, 6, 0, 0, 0, 3],
    [4, 0, 0, 8, 0, 3, 0, 0, 1],
    [7, 0, 0, 0, 2, 0, 0, 0, 6],
    [0, 6, 0, 0, 0, 0, 2, 8, 0],
    [0, 0, 0, 4, 1, 9, 0, 0, 5],
    [0, 0, 0, 0, 8, 0, 0, 7, 9],
]

DEFAULT_SOLUTION: Grid = [
    [5, 3, 4, 6, 7, 8, 9, 1, 2],
    [6, 7, 2, 1, 9, 5, 3, 4, 8],
    [1, 9, 8, 3, 4, 2, 5, 6, 7],
    [8, 5, 9, 7, 6, 1, 4, 2, 3],
    [4, 2, 6, 8, 5, 3, 7, 9, 1],
    [7, 1, 3, 9, 2, 4, 8, 5, 6],
    [9, 6, 1, 5, 3, 7, 2, 8, 4],
    [2, 8, 7, 4, 1, 9, 6, 3, 5],
    [3, 4, 5, 2, 8, 6, 1, 7, 9],
]


# ── Règles du jeu (moteur logique) ─────────────────────────────────────────────

class SudokuRules:
    """
    Règles Si…Alors implémentées comme méthodes statiques.
    Constitue le 'Modèle du domaine' du STI.
    """

    @staticmethod
    def is_valid_placement(grid: Grid, row: int, col: int, value: int) -> bool:
        """Règle principale : un chiffre est valide s'il n'existe pas déjà
        dans la même ligne, colonne ou carré 3×3."""
        return (
            SudokuRules._check_row(grid, row, col, value)
            and SudokuRules._check_col(grid, row, col, value)
            and SudokuRules._check_box(grid, row, col, value)
        )

    @staticmethod
    def _check_row(grid: Grid, row: int, col: int, value: int) -> bool:
        return all(grid[row][c] != value for c in range(9) if c != col)

    @staticmethod
    def _check_col(grid: Grid, row: int, col: int, value: int) -> bool:
        return all(grid[r][col] != value for r in range(9) if r != row)

    @staticmethod
    def _check_box(grid: Grid, row: int, col: int, value: int) -> bool:
        br, bc = (row // 3) * 3, (col // 3) * 3
        return all(
            grid[r][c] != value
            for r in range(br, br + 3)
            for c in range(bc, bc + 3)
            if (r, c) != (row, col)
        )

    @staticmethod
    def find_conflicts(grid: Grid) -> set[tuple[int, int]]:
        """Retourne l'ensemble des cellules en conflit."""
        bad: set[tuple[int, int]] = set()
        for r in range(9):
            for c in range(9):
                v = grid[r][c]
                if not v:
                    continue
                if not SudokuRules.is_valid_placement(grid, r, c, v):
                    bad.add((r, c))
        return bad

    @staticmethod
    def get_conflict_description(grid: Grid, row: int, col: int) -> str:
        """Décrit où se trouve le conflit pour la cellule (row, col)."""
        value = grid[row][col]
        reasons = []
        for c in range(9):
            if c != col and grid[row][c] == value:
                reasons.append(f"ligne {row + 1} (colonne {c + 1})")
        for r in range(9):
            if r != row and grid[r][col] == value:
                reasons.append(f"colonne {col + 1} (ligne {r + 1})")
        br, bc = (row // 3) * 3, (col // 3) * 3
        for r in range(br, br + 3):
            for c in range(bc, bc + 3):
                if (r, c) != (row, col) and grid[r][c] == value:
                    reasons.append(f"carré 3×3 (L{r + 1}·C{c + 1})")
        return ", ".join(reasons) if reasons else "aucun conflit"

    @staticmethod
    def is_complete(grid: Grid, solution: Grid) -> bool:
        return all(grid[r][c] == solution[r][c] for r in range(9) for c in range(9))

    @staticmethod
    def count_empty(grid: Grid) -> int:
        return sum(1 for r in range(9) for c in range(9) if not grid[r][c])


# ── Heuristiques de résolution ──────────────────────────────────────────────────

class SudokuHeuristics:
    """
    Techniques de résolution exposées au module pédagogique
    pour générer des indices contextuels.
    """

    @staticmethod
    def naked_single(grid: Grid, row: int, col: int) -> Optional[int]:
        """
        Singleton nu : si une seule valeur est possible dans la cellule,
        c'est forcément la bonne.
        """
        if grid[row][col] != 0:
            return None
        candidates = SudokuHeuristics.get_candidates(grid, row, col)
        return candidates[0] if len(candidates) == 1 else None

    @staticmethod
    def hidden_single(grid: Grid, row: int, col: int) -> Optional[int]:
        """
        Singleton caché : si une valeur ne peut aller que dans cette cellule
        parmi toute sa ligne, colonne ou carré.
        """
        if grid[row][col] != 0:
            return None
        candidates = set(SudokuHeuristics.get_candidates(grid, row, col))
        for digit in candidates:
            if (
                SudokuHeuristics._unique_in_row(grid, row, col, digit)
                or SudokuHeuristics._unique_in_col(grid, row, col, digit)
                or SudokuHeuristics._unique_in_box(grid, row, col, digit)
            ):
                return digit
        return None

    @staticmethod
    def get_candidates(grid: Grid, row: int, col: int) -> list[int]:
        """Retourne les chiffres valides pour une cellule vide."""
        if grid[row][col] != 0:
            return []
        used = set()
        used.update(grid[row])
        used.update(grid[r][col] for r in range(9))
        br, bc = (row // 3) * 3, (col // 3) * 3
        used.update(grid[r][c] for r in range(br, br + 3) for c in range(bc, bc + 3))
        return [d for d in range(1, 10) if d not in used]

    @staticmethod
    def _unique_in_row(grid, row, col, digit):
        return all(
            digit not in SudokuHeuristics.get_candidates(grid, row, c)
            for c in range(9) if c != col and not grid[row][c]
        )

    @staticmethod
    def _unique_in_col(grid, row, col, digit):
        return all(
            digit not in SudokuHeuristics.get_candidates(grid, r, col)
            for r in range(9) if r != row and not grid[r][col]
        )

    @staticmethod
    def _unique_in_box(grid, row, col, digit):
        br, bc = (row // 3) * 3, (col // 3) * 3
        return all(
            digit not in SudokuHeuristics.get_candidates(grid, r, c)
            for r in range(br, br + 3)
            for c in range(bc, bc + 3)
            if (r, c) != (row, col) and not grid[r][c]
        )

    @staticmethod
    def find_best_hint_cell(grid: Grid) -> Optional[tuple[int, int]]:
        """
        Trouve la meilleure cellule à suggérer : celle avec le moins de candidats
        (Minimum Remaining Values heuristic).
        """
        best, best_count = None, 10
        for r in range(9):
            for c in range(9):
                if not grid[r][c]:
                    n = len(SudokuHeuristics.get_candidates(grid, r, c))
                    if 0 < n < best_count:
                        best, best_count = (r, c), n
        return best

    @staticmethod
    def explain_elimination(
        grid: Grid, row: int, col: int, solution_value: int
    ) -> dict:
        """
        Construit une explication par élimination pour un indices de niveau 3.
        """
        candidates = SudokuHeuristics.get_candidates(grid, row, col)
        eliminated = [d for d in range(1, 10) if d not in candidates]

        row_vals = sorted(set(grid[row]) - {0})
        col_vals = sorted(set(grid[r][col] for r in range(9)) - {0})
        br, bc = (row // 3) * 3, (col // 3) * 3
        box_vals = sorted(
            set(grid[r][c] for r in range(br, br + 3) for c in range(bc, bc + 3)) - {0}
        )

        return {
            "target_row": row + 1,
            "target_col": col + 1,
            "solution_value": solution_value,
            "candidates": candidates,
            "eliminated": eliminated,
            "row_values": row_vals,
            "col_values": col_vals,
            "box_values": box_vals,
        }
