"""
student_model.py — Modèle de l'apprenant
STI Sudoku — DIC9340

Représente ce que le STI infère sur l'apprenant :
niveau global, taux d'erreur, temps moyen, maîtrise des techniques (KC).

Paradigme : traçage déterministe par Knowledge Components.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
import time

# ── Knowledge Components ────────────────────────────────────────────────────
KC_NAMES: tuple[str, ...] = ("naked_single", "hidden_single")
KC_MASTERY_THRESHOLD = 0.70

# ── Énumérations ──────────────────────────────────────────────────────────────
class Level(str, Enum):
    BEGINNER     = "débutant"
    INTERMEDIATE = "intermédiaire"
    ADVANCED     = "avancé"

class HintLevel(int, Enum):
    VAGUE    = 1
    TARGETED = 2
    FULL     = 3

# ── Enregistrement d'un coup ──────────────────────────────────────────────────
@dataclass
class MoveRecord:
    row: int
    col: int
    value_placed: int
    value_correct: int
    is_correct: bool
    has_conflict: bool
    elapsed_seconds: float
    hint_was_active: bool
    technique_used: Optional[str] = None
    timestamp: float = field(default_factory=time.time)

# ── Modèle de l'apprenant ─────────────────────────────────────────────────────
@dataclass
class StudentModel:
    session_id: str = ""

    total_moves:      int = 0
    correct_moves:    int = 0
    error_count:      int = 0
    hint_count:       int = 0

    consecutive_errors:        int = 0
    consecutive_correct:       int = 0
    consecutive_hint_requests: int = 0

    move_history: list[MoveRecord] = field(default_factory=list)
    total_time_seconds: float = 0.0
    move_times: list[float] = field(default_factory=list)
    last_move_timestamp: Optional[float] = None

    mastered_techniques: dict[str, float] = field(
        default_factory=lambda: {kc: 0.0 for kc in KC_NAMES}
    )

    MIN_MOVES_FOR_LEVEL = 5
    PROACTIVE_INTERVENTION_THRESHOLD = 3

    @property
    def error_rate(self) -> float:
        return self.error_count / self.total_moves if self.total_moves else 0.0

    @property
    def accuracy(self) -> float:
        return 1.0 - self.error_rate

    @property
    def avg_move_time(self) -> Optional[float]:
        return sum(self.move_times) / len(self.move_times) if self.move_times else None

    @property
    def level(self) -> Level:
        if self.total_moves < self.MIN_MOVES_FOR_LEVEL:
            return Level.BEGINNER
        er = self.error_rate
        if er > 0.35:
            return Level.BEGINNER
        if er > 0.15:
            return Level.INTERMEDIATE
        return Level.ADVANCED

    @property
    def adaptive_hint_level(self) -> HintLevel:
        """
        Adaptation FORTE selon le niveau global.
        Priorité : blocage (2 indices consécutifs) → FULL
        Sinon : débutant → FULL, intermédiaire → TARGETED, avancé → VAGUE
        """
        if self.consecutive_hint_requests >= 2:
            return HintLevel.FULL
        if self.level == Level.BEGINNER:
            return HintLevel.FULL
        if self.level == Level.INTERMEDIATE:
            return HintLevel.TARGETED
        return HintLevel.VAGUE

    @property
    def needs_proactive_intervention(self) -> bool:
        return self.consecutive_errors >= self.PROACTIVE_INTERVENTION_THRESHOLD

    @property
    def kc_mastered_list(self) -> list[str]:
        return [kc for kc, s in self.mastered_techniques.items() if s >= KC_MASTERY_THRESHOLD]

    @property
    def score(self) -> int:
        return max(0, 100 - self.error_count * 5 - self.hint_count * 3)

    def record_move(self, row, col, value_placed, value_correct, has_conflict,
                    hint_was_active=False, technique_used=None) -> MoveRecord:
        now = time.time()
        elapsed = (now - self.last_move_timestamp) if self.last_move_timestamp else 0.0
        is_correct = value_placed == value_correct

        record = MoveRecord(
            row=row, col=col,
            value_placed=value_placed, value_correct=value_correct,
            is_correct=is_correct, has_conflict=has_conflict,
            elapsed_seconds=elapsed, hint_was_active=hint_was_active,
            technique_used=technique_used, timestamp=now
        )

        self.total_moves += 1
        self.last_move_timestamp = now
        if elapsed > 0:
            self.move_times.append(elapsed)
            self.total_time_seconds += elapsed

        if is_correct:
            self.correct_moves += 1
            self.consecutive_correct += 1
            self.consecutive_errors = 0
            self.consecutive_hint_requests = 0
        else:
            self.error_count += 1
            self.consecutive_errors += 1
            self.consecutive_correct = 0

        self.move_history.append(record)
        return record

    def update_kc_mastery(self, technique: str, correct: bool) -> None:
        if technique not in self.mastered_techniques:
            self.mastered_techniques[technique] = 0.0
        current = self.mastered_techniques[technique]
        if correct:
            self.mastered_techniques[technique] = min(1.0, current + 0.10)
        else:
            self.mastered_techniques[technique] = max(0.0, current - 0.05)

    def record_hint(self) -> None:
        self.hint_count += 1
        self.consecutive_hint_requests += 1

    def to_dict(self) -> dict:
        return {
            "level": self.level.value,
            "total_moves": self.total_moves,
            "correct_moves": self.correct_moves,
            "error_count": self.error_count,
            "error_rate": round(self.error_rate, 3),
            "accuracy": round(self.accuracy, 3),
            "hint_count": self.hint_count,
            "consecutive_errors": self.consecutive_errors,
            "consecutive_hint_requests": self.consecutive_hint_requests,
            "avg_move_time": round(self.avg_move_time, 1) if self.avg_move_time else None,
            "mastered_techniques": {k: round(v, 2) for k, v in self.mastered_techniques.items()},
            "kc_mastered": self.kc_mastered_list,
            "adaptive_hint_level": self.adaptive_hint_level.value,
            "needs_proactive_intervention": self.needs_proactive_intervention,
            "score": self.score,
        }