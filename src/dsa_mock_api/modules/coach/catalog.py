"""Topics offered by Algo Talk and the AI Mock Quiz.

Kept on the server so explanations are only generated (and cached) for known
topics, and quiz prompts can't be filled with arbitrary text.
"""

import re

# (track, group, [topic names]). Keys are derived from the names.
_ALGO_GROUPS: list[tuple[str, str, list[str]]] = [
    (
        "DSA",
        "Sorting",
        [
            "Bubble Sort",
            "Insertion Sort",
            "Selection Sort",
            "Merge Sort",
            "Quick Sort",
            "Heap Sort",
            "Counting Sort",
            "Radix Sort",
        ],
    ),
    (
        "DSA",
        "Searching",
        [
            "Binary Search",
            "Binary Search on Answer",
            "Ternary Search",
            "Lower and Upper Bound",
        ],
    ),
    (
        "DSA",
        "Array Techniques",
        [
            "Two Pointers",
            "Sliding Window",
            "Prefix Sum",
            "Kadane's Algorithm",
            "Dutch National Flag",
            "Boyer-Moore Majority Vote",
        ],
    ),
    (
        "DSA",
        "Hashing and Strings",
        [
            "Hash Map and Hash Set",
            "KMP String Matching",
            "Rabin-Karp",
            "Z-Algorithm",
            "Manacher's Algorithm",
        ],
    ),
    (
        "DSA",
        "Linked Lists, Stacks and Queues",
        [
            "Fast and Slow Pointers",
            "Reverse a Linked List",
            "Monotonic Stack",
            "Monotonic Queue",
            "LRU Cache",
        ],
    ),
    (
        "DSA",
        "Trees",
        [
            "Tree Traversals",
            "Binary Search Tree",
            "Lowest Common Ancestor",
            "Trie",
            "Segment Tree",
            "Fenwick Tree",
            "AVL and Red-Black Trees",
        ],
    ),
    (
        "DSA",
        "Heaps",
        [
            "Binary Heap",
            "Top K Elements",
            "Two Heaps (Running Median)",
            "K-way Merge",
        ],
    ),
    (
        "DSA",
        "Graphs",
        [
            "Breadth-First Search",
            "Depth-First Search",
            "Topological Sort",
            "Dijkstra's Algorithm",
            "Bellman-Ford",
            "Floyd-Warshall",
            "Union-Find (Disjoint Set)",
            "Kruskal's Algorithm",
            "Prim's Algorithm",
            "Cycle Detection",
            "Strongly Connected Components",
            "Bipartite Check",
        ],
    ),
    (
        "DSA",
        "Dynamic Programming",
        [
            "Memoization vs Tabulation",
            "0/1 Knapsack",
            "Unbounded Knapsack",
            "Longest Common Subsequence",
            "Longest Increasing Subsequence",
            "Edit Distance",
            "Interval DP",
            "DP on Trees",
            "Bitmask DP",
        ],
    ),
    (
        "DSA",
        "Greedy and Backtracking",
        [
            "Greedy Choice",
            "Interval Scheduling",
            "Backtracking",
            "N-Queens",
            "Subsets and Permutations",
        ],
    ),
    (
        "DSA",
        "Math and Bits",
        [
            "Bit Manipulation",
            "Sieve of Eratosthenes",
            "GCD and Euclid",
            "Fast Exponentiation",
            "Reservoir Sampling",
        ],
    ),
    (
        "DSA",
        "Complexity",
        [
            "Big-O Notation",
            "Amortized Analysis",
            "Master Theorem",
            "Space Complexity and Recursion",
        ],
    ),
    (
        "Machine Learning",
        "Supervised Learning",
        [
            "Linear Regression",
            "Logistic Regression",
            "k-Nearest Neighbors",
            "Decision Trees",
            "Random Forest",
            "Gradient Boosting",
            "Support Vector Machines",
            "Naive Bayes",
        ],
    ),
    (
        "Machine Learning",
        "Unsupervised Learning",
        [
            "k-Means Clustering",
            "Hierarchical Clustering",
            "DBSCAN",
            "Principal Component Analysis",
        ],
    ),
    (
        "Machine Learning",
        "Core Concepts",
        [
            "Bias-Variance Trade-off",
            "Overfitting and Regularization",
            "Cross-Validation",
            "Gradient Descent",
            "Evaluation Metrics",
            "Feature Scaling",
            "Class Imbalance",
        ],
    ),
    (
        "Deep Learning",
        "Foundations",
        [
            "Perceptron and MLP",
            "Backpropagation",
            "Activation Functions",
            "Loss Functions",
            "Optimizers (SGD, Momentum, Adam)",
            "Vanishing and Exploding Gradients",
        ],
    ),
    (
        "Deep Learning",
        "Architectures",
        [
            "Convolutional Neural Networks",
            "Recurrent Neural Networks",
            "LSTM and GRU",
            "Attention Mechanism",
            "Transformers",
            "Autoencoders",
            "Generative Adversarial Networks",
        ],
    ),
    (
        "Deep Learning",
        "Training Techniques",
        [
            "Dropout",
            "Batch Normalization",
            "Weight Initialization",
            "Transfer Learning",
            "Learning Rate Schedules",
        ],
    ),
]


def _key(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


ALGO_TOPICS: dict[str, dict] = {}
for _track, _group, _names in _ALGO_GROUPS:
    for _name in _names:
        ALGO_TOPICS[_key(_name)] = {
            "key": _key(_name),
            "name": _name,
            "group": _group,
            "track": _track,
        }


def algo_catalog() -> list[dict]:
    return [
        {
            "track": track,
            "group": group,
            "topics": [{"key": _key(name), "name": name} for name in names],
        }
        for track, group, names in _ALGO_GROUPS
    ]


QUIZ_TOPICS: dict[str, dict] = {
    item["key"]: item
    for item in [
        {
            "key": "mixed",
            "label": "Mixed DSA",
            "focus": "a mix of core data structures and algorithms topics",
        },
        {
            "key": "arrays-hashing",
            "label": "Arrays & Hashing",
            "focus": "arrays, hash maps and sets, prefix sums",
        },
        {
            "key": "two-pointers-window",
            "label": "Two Pointers & Sliding Window",
            "focus": "two pointers and sliding window techniques",
        },
        {
            "key": "strings",
            "label": "Strings",
            "focus": "string manipulation and string algorithms",
        },
        {
            "key": "linked-lists",
            "label": "Linked Lists",
            "focus": "singly and doubly linked lists, fast and slow pointers",
        },
        {
            "key": "stacks-queues",
            "label": "Stacks & Queues",
            "focus": "stacks, queues, deques, monotonic stacks",
        },
        {
            "key": "trees",
            "label": "Trees & BST",
            "focus": "binary trees, BSTs, traversals, tries",
        },
        {"key": "heaps", "label": "Heaps", "focus": "heaps and priority queues"},
        {
            "key": "graphs",
            "label": "Graphs",
            "focus": "BFS, DFS, shortest paths, topological sort, union-find, MST",
        },
        {
            "key": "dynamic-programming",
            "label": "Dynamic Programming",
            "focus": "dynamic programming patterns and recurrences",
        },
        {
            "key": "greedy-backtracking",
            "label": "Greedy & Backtracking",
            "focus": "greedy algorithms, recursion and backtracking",
        },
        {
            "key": "sorting-searching",
            "label": "Sorting & Searching",
            "focus": "sorting algorithms, their properties, and binary search",
        },
        {
            "key": "complexity",
            "label": "Big-O Complexity",
            "focus": "time and space complexity analysis of code",
        },
        {
            "key": "oop",
            "label": "OOP & Design Patterns",
            "focus": "object-oriented programming principles and design patterns",
        },
        {
            "key": "dbms-sql",
            "label": "DBMS & SQL",
            "focus": "SQL queries, indexing, transactions and normalization",
        },
        {
            "key": "operating-systems",
            "label": "Operating Systems",
            "focus": "processes, threads, scheduling, memory management, deadlocks",
        },
        {
            "key": "networks",
            "label": "Computer Networks",
            "focus": "TCP/IP, HTTP, DNS, OSI layers, sockets",
        },
        {
            "key": "system-design",
            "label": "System Design Basics",
            "focus": "caching, load balancing, databases at scale, consistency, queues",
        },
        {
            "key": "machine-learning",
            "label": "Machine Learning",
            "focus": "core machine learning interview concepts",
        },
    ]
}
