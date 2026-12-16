"""A user's practice history and the questions the coach recommends.

Everything here is plain code, no AI: picks always point at real, active
questions, and the AI only puts these facts into words.
"""

from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from dsa_mock_api.common.enums import AttemptStatus, CoachPickSlot, Difficulty
from dsa_mock_api.database.models import Attempt, Question, Topic

DIFFICULTY_ORDER = [Difficulty.EASY, Difficulty.MEDIUM, Difficulty.HARD]
TARGET_MINUTES = {Difficulty.EASY: 15, Difficulty.MEDIUM: 25, Difficulty.HARD: 40}
QUICK_SKIP_SECONDS = 10
RECENT_ATTEMPTS = 6

STATUS_WORDS = {
    AttemptStatus.SOLVED: "Solved",
    AttemptStatus.PARTIALLY_SOLVED: "Partial",
    AttemptStatus.NOT_SOLVED: "Not solved",
    AttemptStatus.SKIPPED: "Skipped",
}


@dataclass
class QuestionState:
    question: Question
    attempts: int = 0
    solved_ever: bool = False
    latest_status: AttemptStatus | None = None
    latest_time_seconds: int | None = None
    latest_at: datetime | None = None

    @property
    def attempted(self) -> bool:
        return self.attempts > 0


@dataclass
class TopicStats:
    topic_id: int
    name: str
    total: int = 0
    attempted: int = 0
    solved: int = 0

    @property
    def failed(self) -> int:
        return self.attempted - self.solved

    @property
    def completion(self) -> float:
        return self.solved / self.total if self.total else 0.0


@dataclass
class Pick:
    slot: CoachPickSlot
    question: Question
    reason: str

    @property
    def target_minutes(self) -> int:
        return TARGET_MINUTES[self.question.difficulty]


@dataclass
class RecentAttempt:
    title: str
    topic: str
    status: AttemptStatus
    time_seconds: int | None


@dataclass
class History:
    states: dict[int, QuestionState]
    topics: dict[int, TopicStats]
    recent: list[RecentAttempt] = field(default_factory=list)
    total_attempts: int = 0
    latest_attempt_id: int | None = None

    @property
    def total_questions(self) -> int:
        return len(self.states)

    @property
    def solved_questions(self) -> int:
        return sum(1 for state in self.states.values() if state.solved_ever)

    @property
    def attempted_questions(self) -> int:
        return sum(1 for state in self.states.values() if state.attempted)


def format_seconds(seconds: int | None) -> str:
    if seconds is None:
        return ""
    if seconds < 60:
        return f"{seconds}s"
    return f"{seconds // 60}m {seconds % 60}s"


def load_history(db: Session, user_id: int) -> History:
    questions = db.scalars(
        select(Question)
        .join(Question.topic)
        .where(Question.is_active.is_(True), Topic.is_active.is_(True))
        .options(selectinload(Question.topic))
        .order_by(Question.id.asc())
    ).all()
    states = {question.id: QuestionState(question) for question in questions}

    topics: dict[int, TopicStats] = {}
    for question in questions:
        stats = topics.setdefault(
            question.topic_id, TopicStats(question.topic_id, question.topic.name)
        )
        stats.total += 1

    attempts = db.execute(
        select(
            Attempt.id,
            Attempt.question_id,
            Attempt.status,
            Attempt.time_taken_seconds,
            Attempt.attempted_at,
        )
        .where(Attempt.user_id == user_id)
        .order_by(Attempt.attempted_at.desc(), Attempt.id.desc())
    ).all()

    history = History(states=states, topics=topics, total_attempts=len(attempts))
    if attempts:
        history.latest_attempt_id = max(row.id for row in attempts)

    # Newest first: the first attempt seen for a question is its latest.
    for row in attempts:
        state = states.get(row.question_id)
        if state is None:
            continue  # question or topic no longer active
        if state.attempts == 0:
            state.latest_status = row.status
            state.latest_time_seconds = row.time_taken_seconds
            state.latest_at = row.attempted_at
        state.attempts += 1
        if row.status == AttemptStatus.SOLVED:
            state.solved_ever = True
        if len(history.recent) < RECENT_ATTEMPTS:
            history.recent.append(
                RecentAttempt(
                    title=state.question.title,
                    topic=state.question.topic.name,
                    status=row.status,
                    time_seconds=row.time_taken_seconds,
                )
            )

    for state in states.values():
        stats = topics[state.question.topic_id]
        if state.attempted:
            stats.attempted += 1
        if state.solved_ever:
            stats.solved += 1

    return history


def _unattempted(history: History, topic_id: int | None, taken: set[int]):
    return [
        state
        for state in history.states.values()
        if not state.attempted
        and state.question.id not in taken
        and (topic_id is None or state.question.topic_id == topic_id)
    ]


def _difficulty_rank(question: Question) -> int:
    return DIFFICULTY_ORDER.index(question.difficulty)


def weakest_topic(history: History) -> TopicStats | None:
    """Most unsolved attempts first, then lowest completion; must have new questions."""
    candidates = [
        stats
        for stats in history.topics.values()
        if _unattempted(history, stats.topic_id, set())
    ]
    if not candidates:
        return None
    return min(
        candidates,
        key=lambda stats: (-stats.failed, stats.completion, stats.topic_id),
    )


def strongest_topic(history: History, exclude: int | None) -> TopicStats | None:
    candidates = [
        stats
        for stats in history.topics.values()
        if stats.solved > 0
        and stats.topic_id != exclude
        and _unattempted(history, stats.topic_id, set())
    ]
    if not candidates:
        return None
    return max(
        candidates,
        key=lambda stats: (stats.solved, stats.completion, -stats.topic_id),
    )


def pick_fix(history: History, taken: set[int]) -> Pick | None:
    """The most recent question attempted but never solved."""
    candidates = [
        state
        for state in history.states.values()
        if state.attempted and not state.solved_ever and state.question.id not in taken
    ]
    if not candidates:
        return None
    state = max(candidates, key=lambda item: (item.latest_at, item.question.id))
    status_word = STATUS_WORDS[state.latest_status]
    elapsed = format_seconds(state.latest_time_seconds)
    reason = f"Retry: {status_word.lower()}" + (f" after {elapsed}" if elapsed else "")
    return Pick(CoachPickSlot.FIX, state.question, reason + " last time")


def pick_learn(history: History, taken: set[int]) -> Pick | None:
    """An unattempted question, easiest first, in the weakest topic."""
    topic = weakest_topic(history)
    if topic is None:
        return None
    candidates = _unattempted(history, topic.topic_id, taken)
    if not candidates:
        return None
    state = min(
        candidates,
        key=lambda item: (_difficulty_rank(item.question), item.question.id),
    )
    if topic.attempted:
        reason = f"Weak spot: {topic.name} ({topic.solved} of {topic.total} solved)"
    else:
        reason = f"New topic: {topic.name}"
    return Pick(CoachPickSlot.LEARN, state.question, reason)


def pick_stretch(
    history: History, taken: set[int], avoid_topic: int | None
) -> Pick | None:
    """One level harder than your best solve in your strongest topic."""
    topic = strongest_topic(history, exclude=avoid_topic)
    if topic is not None:
        solved_ranks = [
            _difficulty_rank(state.question)
            for state in history.states.values()
            if state.solved_ever and state.question.topic_id == topic.topic_id
        ]
        target = min(max(solved_ranks) + 1, len(DIFFICULTY_ORDER) - 1)
        candidates = _unattempted(history, topic.topic_id, taken)
        if candidates:
            state = min(
                candidates,
                key=lambda item: (
                    abs(_difficulty_rank(item.question) - target),
                    -_difficulty_rank(item.question),
                    item.question.id,
                ),
            )
            difficulty = state.question.difficulty.value.title()
            return Pick(
                CoachPickSlot.STRETCH,
                state.question,
                f"Stretch: a {difficulty} in {topic.name}, where you're strongest",
            )

    # No solves yet: a Medium from another topic.
    candidates = [
        state
        for state in _unattempted(history, None, taken)
        if state.question.topic_id != avoid_topic
    ] or _unattempted(history, None, taken)
    if not candidates:
        return None
    state = min(
        candidates,
        key=lambda item: (
            abs(_difficulty_rank(item.question) - 1),
            item.question.id,
        ),
    )
    return Pick(
        CoachPickSlot.STRETCH,
        state.question,
        f"Stretch: a {state.question.difficulty.value.title()} in "
        f"{state.question.topic.name}",
    )


def pick_session(history: History, count: int = 3) -> list[Pick]:
    """Fix, Learn and Stretch, topped up with other questions when a slot is empty."""
    picks: list[Pick] = []
    taken: set[int] = set()

    def add(pick: Pick | None) -> None:
        if pick is not None and len(picks) < count:
            picks.append(pick)
            taken.add(pick.question.id)

    add(pick_fix(history, taken))
    learn = pick_learn(history, taken)
    add(learn)
    add(pick_stretch(history, taken, learn.question.topic_id if learn else None))

    # Top up: unattempted questions first, then the ones seen longest ago.
    for state in sorted(
        _unattempted(history, None, taken),
        key=lambda item: (_difficulty_rank(item.question), item.question.id),
    ):
        add(Pick(CoachPickSlot.EXTRA, state.question, "Fresh question"))
    for state in sorted(
        (
            item
            for item in history.states.values()
            if item.attempted and item.question.id not in taken
        ),
        key=lambda item: (item.latest_at, item.question.id),
    ):
        add(Pick(CoachPickSlot.EXTRA, state.question, "Revision: seen longest ago"))
    return picks
