from sqlalchemy.orm import Session

from dsa_mock_api.common.enums import CollectionType
from dsa_mock_api.database.models import Question
from dsa_mock_api.modules.mocks import repository


class UnattemptedFirstSelectionPolicy:
    """
    Selection policy:
    1. Randomly select never-attempted eligible questions.
    2. Fill remaining slots using the oldest latest-attempt timestamp.
    """

    def select(
        self,
        db: Session,
        *,
        user_id: int,
        collection: CollectionType,
        topic_ids: list[int],
        question_count: int,
    ) -> list[Question]:
        unattempted = repository.select_unattempted_questions(
            db,
            user_id=user_id,
            collection=collection,
            topic_ids=topic_ids,
            limit=question_count,
        )

        remaining = question_count - len(unattempted)
        if remaining == 0:
            return unattempted

        previously_attempted = repository.select_previously_attempted_questions(
            db,
            user_id=user_id,
            collection=collection,
            topic_ids=topic_ids,
            limit=remaining,
        )
        return unattempted + previously_attempted


class MockSelectionEngine:
    def __init__(self, policy: UnattemptedFirstSelectionPolicy | None = None):
        self.policy = policy or UnattemptedFirstSelectionPolicy()

    def select_questions(
        self,
        db: Session,
        *,
        user_id: int,
        collection: CollectionType,
        topic_ids: list[int],
        question_count: int,
    ) -> list[Question]:
        return self.policy.select(
            db,
            user_id=user_id,
            collection=collection,
            topic_ids=topic_ids,
            question_count=question_count,
        )


mock_selection_engine = MockSelectionEngine()
