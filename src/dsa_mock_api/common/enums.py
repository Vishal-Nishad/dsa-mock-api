
from enum import Enum


class UserRole(str, Enum):
    USER = "USER"
    ADMIN = "ADMIN"


class Difficulty(str, Enum):
    EASY = "EASY"
    MEDIUM = "MEDIUM"
    HARD = "HARD"


class AttemptStatus(str, Enum):
    SOLVED = "SOLVED"
    PARTIALLY_SOLVED = "PARTIALLY_SOLVED"
    NOT_SOLVED = "NOT_SOLVED"
    SKIPPED = "SKIPPED"


class MockSessionStatus(str, Enum):
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    ABANDONED = "ABANDONED"


class CollectionType(str, Enum):
    ALL = "ALL"
    BLIND_75 = "BLIND_75"
    TOP_150 = "TOP_150"
