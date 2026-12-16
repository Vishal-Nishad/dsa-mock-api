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


class SubmissionStatus(str, Enum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    ACCEPTED = "ACCEPTED"
    WRONG_ANSWER = "WRONG_ANSWER"
    TIME_LIMIT_EXCEEDED = "TIME_LIMIT_EXCEEDED"
    MEMORY_LIMIT_EXCEEDED = "MEMORY_LIMIT_EXCEEDED"
    RUNTIME_ERROR = "RUNTIME_ERROR"
    COMPILATION_ERROR = "COMPILATION_ERROR"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class ProgrammingLanguage(str, Enum):
    PYTHON = "python"
    JAVASCRIPT = "javascript"
    JAVA = "java"
    CPP = "cpp"


class MockSessionStatus(str, Enum):
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    ABANDONED = "ABANDONED"


class CollectionType(str, Enum):
    ALL = "ALL"
    BLIND_75 = "BLIND_75"
    TOP_150 = "TOP_150"
    NEETCODE_150 = "NEETCODE_150"


class MockSessionKind(str, Enum):
    NORMAL = "NORMAL"
    # Three questions picked from the user's history, with AI hints, code
    # review and a debrief.
    AI_COACH = "AI_COACH"


class CoachPickSlot(str, Enum):
    FIX = "FIX"
    LEARN = "LEARN"
    STRETCH = "STRETCH"
    EXTRA = "EXTRA"
