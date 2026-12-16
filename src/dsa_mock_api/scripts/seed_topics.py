
from sqlalchemy import select

from dsa_mock_api.database.models.topic import Topic
from dsa_mock_api.database.session import SessionLocal
from dsa_mock_api.scripts.question_catalog import EXTRA_TOPICS

TOPICS = [
    {
        "name": "Arrays",
        "description": "Array operations, searching, sorting and subarray problems.",
    },
    {
        "name": "Strings",
        "description": "String manipulation, matching and pattern-based problems.",
    },
    {
        "name": "Recursion & Backtracking",
        "description": "Recursive problem solving, permutations, combinations and subsets.",
    },
    {
        "name": "Linked Lists",
        "description": "Singly linked lists, doubly linked lists and linked-list operations.",
    },
    {
        "name": "Stacks & Queues",
        "description": "Stack, queue, deque and monotonic data structures.",
    },
    {
        "name": "Trees & Binary Search Trees",
        "description": "Tree traversal, binary trees and BST operations.",
    },
    {
        "name": "Heaps / Priority Queues",
        "description": "Heap operations and priority-based problem solving.",
    },
    {
        "name": "Graphs",
        "description": "BFS, DFS, shortest paths and graph algorithms.",
    },
    {
        "name": "Greedy Algorithms",
        "description": "Greedy strategies and optimization problems.",
    },
    {
        "name": "Dynamic Programming",
        "description": "Memoization, tabulation and optimization using states.",
    },
    {
        "name": "Tries",
        "description": "Prefix trees and string-prefix problems.",
    },
    {
        "name": "Bit Manipulation",
        "description": "Bitwise operators and bit-level techniques.",
    },
]


def seed_topics():
    with SessionLocal() as db:
        existing_names = set(
            db.scalars(select(Topic.name)).all()
        )

        new_topics = [
            Topic(
                name=topic["name"],
                description=topic["description"],
                is_active=True,
            )
            for topic in [*TOPICS, *EXTRA_TOPICS]
            if topic["name"] not in existing_names
        ]

        if not new_topics:
            print("All topics already exist. Nothing to insert.")
            return

        db.add_all(new_topics)
        db.commit()

        print(f"Successfully inserted {len(new_topics)} topics.")

        for topic in new_topics:
            print(f"- {topic.name}")


if __name__ == "__main__":
    seed_topics()
