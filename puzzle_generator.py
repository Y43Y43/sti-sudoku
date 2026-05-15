"""
puzzle_generator.py — Générateur de puzzles Sudoku
STI Sudoku — DIC9340

Génère des puzzles valides à trois niveaux de difficulté
en retirant des cellules d'une solution complète résolue
par backtracking.
"""

from __future__ import annotations
import copy
import random

from sudoku_engine import Grid, SudokuRules

# ── Nombre de cellules retirées par difficulté ──────────────────────────────
CLUES_REMAINING = {
    "easy":   36,   # 45 cellules vides
    "medium": 30,   # 51 cellules vides
    "hard":   25,   # 56 cellules vides
}


# ── Solver par backtracking (pour valider l'unicité) ────────────────────────

def _solve(grid: Grid) -> bool:
    """Résout la grille en place par backtracking. Retourne True si succès."""
    for r in range(9):
        for c in range(9):
            if grid[r][c] == 0:
                nums = list(range(1, 10))
                random.shuffle(nums)
                for n in nums:
                    if SudokuRules.is_valid_placement(grid, r, c, n):
                        grid[r][c] = n
                        if _solve(grid):
                            return True
                        grid[r][c] = 0
                return False
    return True


def _count_solutions(grid: Grid, limit: int = 2) -> int:
    """Compte les solutions (s'arrête à `limit` pour l'efficacité)."""
    count = 0
    for r in range(9):
        for c in range(9):
            if grid[r][c] == 0:
                for n in range(1, 10):
                    if SudokuRules.is_valid_placement(grid, r, c, n):
                        grid[r][c] = n
                        count += _count_solutions(grid, limit)
                        grid[r][c] = 0
                        if count >= limit:
                            return count
                return count
    return count + 1


def _generate_full_solution() -> Grid:
    """Génère une grille complète valide par backtracking aléatoire."""
    grid: Grid = [[0] * 9 for _ in range(9)]
    _solve(grid)
    return grid


def generate_puzzle(difficulty: str = "easy") -> tuple[Grid, Grid]:
    """
    Génère un puzzle Sudoku avec solution unique.

    Returns:
        (puzzle, solution) — deux grilles 9×9 distinctes.
    """
    if difficulty not in CLUES_REMAINING:
        raise ValueError(f"Difficulté invalide : {difficulty}. Choisir parmi {list(CLUES_REMAINING)}")

    solution = _generate_full_solution()
    puzzle = copy.deepcopy(solution)
    target_clues = CLUES_REMAINING[difficulty]

    cells = [(r, c) for r in range(9) for c in range(9)]
    random.shuffle(cells)

    removed = 0
    target_removed = 81 - target_clues

    for r, c in cells:
        if removed >= target_removed:
            break
        backup = puzzle[r][c]
        puzzle[r][c] = 0

        # Vérification unicité : si plus d'une solution → annuler
        test = copy.deepcopy(puzzle)
        if _count_solutions(test, limit=2) != 1:
            puzzle[r][c] = backup
        else:
            removed += 1

    return puzzle, solution


# ── Cache de puzzles pré-générés (optionnel, pour la réactivité) ─────────────

class PuzzleBank:
    """
    Banque de puzzles pré-calculés pour éviter la latence à la demande.
    Regénère automatiquement quand le stock est épuisé.
    """

    def __init__(self) -> None:
        self._bank: dict[str, list[tuple[Grid, Grid]]] = {
            d: [] for d in CLUES_REMAINING
        }

    def _refill(self, difficulty: str, n: int = 2) -> None:
        for _ in range(n):
            self._bank[difficulty].append(generate_puzzle(difficulty))

    def get(self, difficulty: str = "easy") -> tuple[Grid, Grid]:
        if not self._bank.get(difficulty):
            self._refill(difficulty)
        return self._bank[difficulty].pop()


# Instance partagée
puzzle_bank = PuzzleBank()


if __name__ == "__main__":
    for diff in ("easy", "medium", "hard"):
        p, s = generate_puzzle(diff)
        empty = sum(1 for r in range(9) for c in range(9) if not p[r][c])
        print(f"{diff:8s} → {empty} cellules vides")
        assert SudokuRules.is_complete(s, s), "Solution invalide"
    print("Génération OK")
