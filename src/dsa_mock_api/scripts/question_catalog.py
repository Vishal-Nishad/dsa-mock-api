# ruff: noqa: E501 - one catalog entry per line reads best as a table
"""The curated question collections: Blind 75, LeetCode Top Interview 150, NeetCode 150.

`QUESTIONS` maps a LeetCode problem number to (title, slug, difficulty, topic).
The three lists say which collection each question belongs to. A question can be
in several collections; the database stores one row per problem.

Used by `seed_questions.py`. Checked against the LeetCode mirror with
`seed_questions.py --verify` (title and URL slug for every number).
"""

ARRAYS = "Arrays"
STRINGS = "Strings"
BACKTRACKING = "Recursion & Backtracking"
LINKED_LISTS = "Linked Lists"
STACKS = "Stacks & Queues"
TREES = "Trees & Binary Search Trees"
HEAPS = "Heaps / Priority Queues"
GRAPHS = "Graphs"
GREEDY = "Greedy Algorithms"
DP = "Dynamic Programming"
TRIES = "Tries"
BITS = "Bit Manipulation"
BINARY_SEARCH = "Binary Search"
INTERVALS = "Intervals"
MATH = "Math & Geometry"

# Topics this catalog adds to the ones in seed_topics.py.
EXTRA_TOPICS = [
    {"name": BINARY_SEARCH, "description": "Binary search on arrays and on the answer space."},
    {"name": INTERVALS, "description": "Merging, inserting and scheduling intervals."},
    {"name": MATH, "description": "Number theory, geometry and math-based problems."},
]

E, M, H = "EASY", "MEDIUM", "HARD"

QUESTIONS: dict[int, tuple[str, str, str, str]] = {
    1: ("Two Sum", "two-sum", E, ARRAYS),
    2: ("Add Two Numbers", "add-two-numbers", M, LINKED_LISTS),
    3: ("Longest Substring Without Repeating Characters", "longest-substring-without-repeating-characters", M, STRINGS),
    4: ("Median of Two Sorted Arrays", "median-of-two-sorted-arrays", H, BINARY_SEARCH),
    5: ("Longest Palindromic Substring", "longest-palindromic-substring", M, DP),
    6: ("Zigzag Conversion", "zigzag-conversion", M, STRINGS),
    7: ("Reverse Integer", "reverse-integer", M, MATH),
    9: ("Palindrome Number", "palindrome-number", E, MATH),
    10: ("Regular Expression Matching", "regular-expression-matching", H, DP),
    11: ("Container With Most Water", "container-with-most-water", M, ARRAYS),
    12: ("Integer to Roman", "integer-to-roman", M, STRINGS),
    13: ("Roman to Integer", "roman-to-integer", E, STRINGS),
    14: ("Longest Common Prefix", "longest-common-prefix", E, STRINGS),
    15: ("3Sum", "3sum", M, ARRAYS),
    17: ("Letter Combinations of a Phone Number", "letter-combinations-of-a-phone-number", M, BACKTRACKING),
    19: ("Remove Nth Node From End of List", "remove-nth-node-from-end-of-list", M, LINKED_LISTS),
    20: ("Valid Parentheses", "valid-parentheses", E, STACKS),
    21: ("Merge Two Sorted Lists", "merge-two-sorted-lists", E, LINKED_LISTS),
    22: ("Generate Parentheses", "generate-parentheses", M, BACKTRACKING),
    23: ("Merge k Sorted Lists", "merge-k-sorted-lists", H, LINKED_LISTS),
    25: ("Reverse Nodes in k-Group", "reverse-nodes-in-k-group", H, LINKED_LISTS),
    26: ("Remove Duplicates from Sorted Array", "remove-duplicates-from-sorted-array", E, ARRAYS),
    27: ("Remove Element", "remove-element", E, ARRAYS),
    28: ("Find the Index of the First Occurrence in a String", "find-the-index-of-the-first-occurrence-in-a-string", E, STRINGS),
    30: ("Substring with Concatenation of All Words", "substring-with-concatenation-of-all-words", H, STRINGS),
    33: ("Search in Rotated Sorted Array", "search-in-rotated-sorted-array", M, BINARY_SEARCH),
    34: ("Find First and Last Position of Element in Sorted Array", "find-first-and-last-position-of-element-in-sorted-array", M, BINARY_SEARCH),
    35: ("Search Insert Position", "search-insert-position", E, BINARY_SEARCH),
    36: ("Valid Sudoku", "valid-sudoku", M, ARRAYS),
    39: ("Combination Sum", "combination-sum", M, BACKTRACKING),
    40: ("Combination Sum II", "combination-sum-ii", M, BACKTRACKING),
    42: ("Trapping Rain Water", "trapping-rain-water", H, ARRAYS),
    43: ("Multiply Strings", "multiply-strings", M, MATH),
    45: ("Jump Game II", "jump-game-ii", M, GREEDY),
    46: ("Permutations", "permutations", M, BACKTRACKING),
    48: ("Rotate Image", "rotate-image", M, ARRAYS),
    49: ("Group Anagrams", "group-anagrams", M, STRINGS),
    50: ("Pow(x, n)", "powx-n", M, MATH),
    51: ("N-Queens", "n-queens", H, BACKTRACKING),
    52: ("N-Queens II", "n-queens-ii", H, BACKTRACKING),
    53: ("Maximum Subarray", "maximum-subarray", M, ARRAYS),
    54: ("Spiral Matrix", "spiral-matrix", M, ARRAYS),
    55: ("Jump Game", "jump-game", M, GREEDY),
    56: ("Merge Intervals", "merge-intervals", M, INTERVALS),
    57: ("Insert Interval", "insert-interval", M, INTERVALS),
    58: ("Length of Last Word", "length-of-last-word", E, STRINGS),
    61: ("Rotate List", "rotate-list", M, LINKED_LISTS),
    62: ("Unique Paths", "unique-paths", M, DP),
    63: ("Unique Paths II", "unique-paths-ii", M, DP),
    64: ("Minimum Path Sum", "minimum-path-sum", M, DP),
    66: ("Plus One", "plus-one", E, MATH),
    67: ("Add Binary", "add-binary", E, BITS),
    68: ("Text Justification", "text-justification", H, STRINGS),
    69: ("Sqrt(x)", "sqrtx", E, MATH),
    70: ("Climbing Stairs", "climbing-stairs", E, DP),
    71: ("Simplify Path", "simplify-path", M, STACKS),
    72: ("Edit Distance", "edit-distance", M, DP),
    73: ("Set Matrix Zeroes", "set-matrix-zeroes", M, ARRAYS),
    74: ("Search a 2D Matrix", "search-a-2d-matrix", M, BINARY_SEARCH),
    76: ("Minimum Window Substring", "minimum-window-substring", H, STRINGS),
    77: ("Combinations", "combinations", M, BACKTRACKING),
    78: ("Subsets", "subsets", M, BACKTRACKING),
    79: ("Word Search", "word-search", M, BACKTRACKING),
    80: ("Remove Duplicates from Sorted Array II", "remove-duplicates-from-sorted-array-ii", M, ARRAYS),
    82: ("Remove Duplicates from Sorted List II", "remove-duplicates-from-sorted-list-ii", M, LINKED_LISTS),
    84: ("Largest Rectangle in Histogram", "largest-rectangle-in-histogram", H, STACKS),
    86: ("Partition List", "partition-list", M, LINKED_LISTS),
    88: ("Merge Sorted Array", "merge-sorted-array", E, ARRAYS),
    90: ("Subsets II", "subsets-ii", M, BACKTRACKING),
    91: ("Decode Ways", "decode-ways", M, DP),
    92: ("Reverse Linked List II", "reverse-linked-list-ii", M, LINKED_LISTS),
    97: ("Interleaving String", "interleaving-string", M, DP),
    98: ("Validate Binary Search Tree", "validate-binary-search-tree", M, TREES),
    100: ("Same Tree", "same-tree", E, TREES),
    101: ("Symmetric Tree", "symmetric-tree", E, TREES),
    102: ("Binary Tree Level Order Traversal", "binary-tree-level-order-traversal", M, TREES),
    103: ("Binary Tree Zigzag Level Order Traversal", "binary-tree-zigzag-level-order-traversal", M, TREES),
    104: ("Maximum Depth of Binary Tree", "maximum-depth-of-binary-tree", E, TREES),
    105: ("Construct Binary Tree from Preorder and Inorder Traversal", "construct-binary-tree-from-preorder-and-inorder-traversal", M, TREES),
    106: ("Construct Binary Tree from Inorder and Postorder Traversal", "construct-binary-tree-from-inorder-and-postorder-traversal", M, TREES),
    108: ("Convert Sorted Array to Binary Search Tree", "convert-sorted-array-to-binary-search-tree", E, TREES),
    110: ("Balanced Binary Tree", "balanced-binary-tree", E, TREES),
    112: ("Path Sum", "path-sum", E, TREES),
    114: ("Flatten Binary Tree to Linked List", "flatten-binary-tree-to-linked-list", M, TREES),
    115: ("Distinct Subsequences", "distinct-subsequences", H, DP),
    117: ("Populating Next Right Pointers in Each Node II", "populating-next-right-pointers-in-each-node-ii", M, TREES),
    120: ("Triangle", "triangle", M, DP),
    121: ("Best Time to Buy and Sell Stock", "best-time-to-buy-and-sell-stock", E, ARRAYS),
    122: ("Best Time to Buy and Sell Stock II", "best-time-to-buy-and-sell-stock-ii", M, ARRAYS),
    123: ("Best Time to Buy and Sell Stock III", "best-time-to-buy-and-sell-stock-iii", H, DP),
    124: ("Binary Tree Maximum Path Sum", "binary-tree-maximum-path-sum", H, TREES),
    125: ("Valid Palindrome", "valid-palindrome", E, STRINGS),
    127: ("Word Ladder", "word-ladder", H, GRAPHS),
    128: ("Longest Consecutive Sequence", "longest-consecutive-sequence", M, ARRAYS),
    129: ("Sum Root to Leaf Numbers", "sum-root-to-leaf-numbers", M, TREES),
    130: ("Surrounded Regions", "surrounded-regions", M, GRAPHS),
    131: ("Palindrome Partitioning", "palindrome-partitioning", M, BACKTRACKING),
    133: ("Clone Graph", "clone-graph", M, GRAPHS),
    134: ("Gas Station", "gas-station", M, GREEDY),
    135: ("Candy", "candy", H, GREEDY),
    136: ("Single Number", "single-number", E, BITS),
    137: ("Single Number II", "single-number-ii", M, BITS),
    138: ("Copy List with Random Pointer", "copy-list-with-random-pointer", M, LINKED_LISTS),
    139: ("Word Break", "word-break", M, DP),
    141: ("Linked List Cycle", "linked-list-cycle", E, LINKED_LISTS),
    143: ("Reorder List", "reorder-list", M, LINKED_LISTS),
    146: ("LRU Cache", "lru-cache", M, LINKED_LISTS),
    148: ("Sort List", "sort-list", M, LINKED_LISTS),
    149: ("Max Points on a Line", "max-points-on-a-line", H, MATH),
    150: ("Evaluate Reverse Polish Notation", "evaluate-reverse-polish-notation", M, STACKS),
    151: ("Reverse Words in a String", "reverse-words-in-a-string", M, STRINGS),
    152: ("Maximum Product Subarray", "maximum-product-subarray", M, ARRAYS),
    153: ("Find Minimum in Rotated Sorted Array", "find-minimum-in-rotated-sorted-array", M, BINARY_SEARCH),
    155: ("Min Stack", "min-stack", M, STACKS),
    162: ("Find Peak Element", "find-peak-element", M, BINARY_SEARCH),
    167: ("Two Sum II - Input Array Is Sorted", "two-sum-ii-input-array-is-sorted", M, ARRAYS),
    169: ("Majority Element", "majority-element", E, ARRAYS),
    172: ("Factorial Trailing Zeroes", "factorial-trailing-zeroes", M, MATH),
    173: ("Binary Search Tree Iterator", "binary-search-tree-iterator", M, TREES),
    188: ("Best Time to Buy and Sell Stock IV", "best-time-to-buy-and-sell-stock-iv", H, DP),
    189: ("Rotate Array", "rotate-array", M, ARRAYS),
    190: ("Reverse Bits", "reverse-bits", E, BITS),
    191: ("Number of 1 Bits", "number-of-1-bits", E, BITS),
    198: ("House Robber", "house-robber", M, DP),
    199: ("Binary Tree Right Side View", "binary-tree-right-side-view", M, TREES),
    200: ("Number of Islands", "number-of-islands", M, GRAPHS),
    201: ("Bitwise AND of Numbers Range", "bitwise-and-of-numbers-range", M, BITS),
    202: ("Happy Number", "happy-number", E, MATH),
    205: ("Isomorphic Strings", "isomorphic-strings", E, STRINGS),
    206: ("Reverse Linked List", "reverse-linked-list", E, LINKED_LISTS),
    207: ("Course Schedule", "course-schedule", M, GRAPHS),
    208: ("Implement Trie (Prefix Tree)", "implement-trie-prefix-tree", M, TRIES),
    209: ("Minimum Size Subarray Sum", "minimum-size-subarray-sum", M, ARRAYS),
    210: ("Course Schedule II", "course-schedule-ii", M, GRAPHS),
    211: ("Design Add and Search Words Data Structure", "design-add-and-search-words-data-structure", M, TRIES),
    212: ("Word Search II", "word-search-ii", H, TRIES),
    213: ("House Robber II", "house-robber-ii", M, DP),
    215: ("Kth Largest Element in an Array", "kth-largest-element-in-an-array", M, HEAPS),
    217: ("Contains Duplicate", "contains-duplicate", E, ARRAYS),
    219: ("Contains Duplicate II", "contains-duplicate-ii", E, ARRAYS),
    221: ("Maximal Square", "maximal-square", M, DP),
    222: ("Count Complete Tree Nodes", "count-complete-tree-nodes", M, TREES),
    224: ("Basic Calculator", "basic-calculator", H, STACKS),
    226: ("Invert Binary Tree", "invert-binary-tree", E, TREES),
    228: ("Summary Ranges", "summary-ranges", E, INTERVALS),
    230: ("Kth Smallest Element in a BST", "kth-smallest-element-in-a-bst", M, TREES),
    235: ("Lowest Common Ancestor of a Binary Search Tree", "lowest-common-ancestor-of-a-binary-search-tree", M, TREES),
    236: ("Lowest Common Ancestor of a Binary Tree", "lowest-common-ancestor-of-a-binary-tree", M, TREES),
    238: ("Product of Array Except Self", "product-of-array-except-self", M, ARRAYS),
    239: ("Sliding Window Maximum", "sliding-window-maximum", H, ARRAYS),
    242: ("Valid Anagram", "valid-anagram", E, STRINGS),
    252: ("Meeting Rooms", "meeting-rooms", E, INTERVALS),
    253: ("Meeting Rooms II", "meeting-rooms-ii", M, INTERVALS),
    261: ("Graph Valid Tree", "graph-valid-tree", M, GRAPHS),
    268: ("Missing Number", "missing-number", E, BITS),
    269: ("Alien Dictionary", "alien-dictionary", H, GRAPHS),
    271: ("Encode and Decode Strings", "encode-and-decode-strings", M, STRINGS),
    274: ("H-Index", "h-index", M, ARRAYS),
    286: ("Walls and Gates", "walls-and-gates", M, GRAPHS),
    287: ("Find the Duplicate Number", "find-the-duplicate-number", M, LINKED_LISTS),
    289: ("Game of Life", "game-of-life", M, ARRAYS),
    290: ("Word Pattern", "word-pattern", E, STRINGS),
    295: ("Find Median from Data Stream", "find-median-from-data-stream", H, HEAPS),
    297: ("Serialize and Deserialize Binary Tree", "serialize-and-deserialize-binary-tree", H, TREES),
    300: ("Longest Increasing Subsequence", "longest-increasing-subsequence", M, DP),
    309: ("Best Time to Buy and Sell Stock with Cooldown", "best-time-to-buy-and-sell-stock-with-cooldown", M, DP),
    312: ("Burst Balloons", "burst-balloons", H, DP),
    322: ("Coin Change", "coin-change", M, DP),
    323: ("Number of Connected Components in an Undirected Graph", "number-of-connected-components-in-an-undirected-graph", M, GRAPHS),
    329: ("Longest Increasing Path in a Matrix", "longest-increasing-path-in-a-matrix", H, DP),
    332: ("Reconstruct Itinerary", "reconstruct-itinerary", H, GRAPHS),
    338: ("Counting Bits", "counting-bits", E, BITS),
    347: ("Top K Frequent Elements", "top-k-frequent-elements", M, HEAPS),
    355: ("Design Twitter", "design-twitter", M, HEAPS),
    371: ("Sum of Two Integers", "sum-of-two-integers", M, BITS),
    373: ("Find K Pairs with Smallest Sums", "find-k-pairs-with-smallest-sums", M, HEAPS),
    377: ("Combination Sum IV", "combination-sum-iv", M, DP),
    380: ("Insert Delete GetRandom O(1)", "insert-delete-getrandom-o1", M, ARRAYS),
    383: ("Ransom Note", "ransom-note", E, STRINGS),
    392: ("Is Subsequence", "is-subsequence", E, STRINGS),
    399: ("Evaluate Division", "evaluate-division", M, GRAPHS),
    416: ("Partition Equal Subset Sum", "partition-equal-subset-sum", M, DP),
    417: ("Pacific Atlantic Water Flow", "pacific-atlantic-water-flow", M, GRAPHS),
    424: ("Longest Repeating Character Replacement", "longest-repeating-character-replacement", M, STRINGS),
    427: ("Construct Quad Tree", "construct-quad-tree", M, TREES),
    433: ("Minimum Genetic Mutation", "minimum-genetic-mutation", M, GRAPHS),
    435: ("Non-overlapping Intervals", "non-overlapping-intervals", M, INTERVALS),
    452: ("Minimum Number of Arrows to Burst Balloons", "minimum-number-of-arrows-to-burst-balloons", M, INTERVALS),
    494: ("Target Sum", "target-sum", M, DP),
    502: ("IPO", "ipo", H, HEAPS),
    518: ("Coin Change II", "coin-change-ii", M, DP),
    530: ("Minimum Absolute Difference in BST", "minimum-absolute-difference-in-bst", E, TREES),
    543: ("Diameter of Binary Tree", "diameter-of-binary-tree", E, TREES),
    567: ("Permutation in String", "permutation-in-string", M, STRINGS),
    572: ("Subtree of Another Tree", "subtree-of-another-tree", E, TREES),
    621: ("Task Scheduler", "task-scheduler", M, HEAPS),
    637: ("Average of Levels in Binary Tree", "average-of-levels-in-binary-tree", E, TREES),
    647: ("Palindromic Substrings", "palindromic-substrings", M, DP),
    678: ("Valid Parenthesis String", "valid-parenthesis-string", M, GREEDY),
    684: ("Redundant Connection", "redundant-connection", M, GRAPHS),
    695: ("Max Area of Island", "max-area-of-island", M, GRAPHS),
    703: ("Kth Largest Element in a Stream", "kth-largest-element-in-a-stream", E, HEAPS),
    704: ("Binary Search", "binary-search", E, BINARY_SEARCH),
    739: ("Daily Temperatures", "daily-temperatures", M, STACKS),
    743: ("Network Delay Time", "network-delay-time", M, GRAPHS),
    746: ("Min Cost Climbing Stairs", "min-cost-climbing-stairs", E, DP),
    763: ("Partition Labels", "partition-labels", M, GREEDY),
    778: ("Swim in Rising Water", "swim-in-rising-water", H, GRAPHS),
    787: ("Cheapest Flights Within K Stops", "cheapest-flights-within-k-stops", M, GRAPHS),
    846: ("Hand of Straights", "hand-of-straights", M, GREEDY),
    853: ("Car Fleet", "car-fleet", M, STACKS),
    875: ("Koko Eating Bananas", "koko-eating-bananas", M, BINARY_SEARCH),
    909: ("Snakes and Ladders", "snakes-and-ladders", M, GRAPHS),
    918: ("Maximum Sum Circular Subarray", "maximum-sum-circular-subarray", M, ARRAYS),
    973: ("K Closest Points to Origin", "k-closest-points-to-origin", M, HEAPS),
    981: ("Time Based Key-Value Store", "time-based-key-value-store", M, BINARY_SEARCH),
    994: ("Rotting Oranges", "rotting-oranges", M, GRAPHS),
    1046: ("Last Stone Weight", "last-stone-weight", E, HEAPS),
    1143: ("Longest Common Subsequence", "longest-common-subsequence", M, DP),
    1448: ("Count Good Nodes in Binary Tree", "count-good-nodes-in-binary-tree", M, TREES),
    1584: ("Min Cost to Connect All Points", "min-cost-to-connect-all-points", M, GRAPHS),
    1851: ("Minimum Interval to Include Each Query", "minimum-interval-to-include-each-query", H, INTERVALS),
    1899: ("Merge Triplets to Form Target Triplet", "merge-triplets-to-form-target-triplet", M, GREEDY),
    2013: ("Detect Squares", "detect-squares", M, MATH),
}

BLIND_75 = [
    # Array
    1, 121, 217, 238, 53, 152, 153, 33, 15, 11,
    # Binary
    371, 191, 338, 268, 190,
    # Dynamic programming
    70, 322, 300, 1143, 139, 377, 198, 213, 91, 62, 55,
    # Graph
    133, 207, 417, 200, 128, 269, 261, 323,
    # Interval
    57, 56, 435, 252, 253,
    # Linked list
    206, 141, 21, 23, 19, 143,
    # Matrix
    73, 54, 48, 79,
    # String
    3, 424, 76, 242, 49, 20, 125, 5, 647, 271,
    # Tree
    104, 100, 226, 124, 102, 297, 572, 105, 98, 230, 235, 208, 211, 212,
    # Heap
    347, 295,
]

TOP_INTERVIEW_150 = [
    # Array / String
    88, 27, 26, 80, 169, 189, 121, 122, 55, 45, 274, 380, 238, 134, 135, 42,
    13, 12, 58, 14, 151, 6, 28, 68,
    # Two pointers
    125, 392, 167, 11, 15,
    # Sliding window
    209, 3, 30, 76,
    # Matrix
    36, 54, 48, 73, 289,
    # Hashmap
    383, 205, 290, 242, 49, 1, 202, 219, 128,
    # Intervals
    228, 56, 57, 452,
    # Stack
    20, 71, 155, 150, 224,
    # Linked list
    141, 2, 21, 138, 92, 25, 19, 82, 61, 86, 146,
    # Binary tree general
    104, 100, 226, 101, 105, 106, 117, 114, 112, 129, 124, 173, 222, 236,
    # Binary tree BFS
    199, 637, 102, 103,
    # Binary search tree
    530, 230, 98,
    # Graph general
    200, 130, 133, 399, 207, 210,
    # Graph BFS
    909, 433, 127,
    # Trie
    208, 211, 212,
    # Backtracking
    17, 77, 46, 39, 52, 22, 79,
    # Divide and conquer
    108, 148, 427, 23,
    # Kadane's algorithm
    53, 918,
    # Binary search
    35, 74, 162, 33, 34, 153, 4,
    # Heap
    215, 502, 373, 295,
    # Bit manipulation
    67, 190, 191, 136, 137, 201,
    # Math
    9, 66, 172, 69, 50, 149,
    # 1D DP
    70, 198, 139, 322, 300,
    # Multidimensional DP
    120, 64, 63, 5, 97, 72, 123, 188, 221,
]

NEETCODE_150 = [
    # Arrays and hashing
    217, 242, 1, 49, 347, 271, 238, 36, 128,
    # Two pointers
    125, 167, 15, 11, 42,
    # Sliding window
    121, 3, 424, 567, 76, 239,
    # Stack
    20, 155, 150, 22, 739, 853, 84,
    # Binary search
    704, 74, 875, 153, 33, 981, 4,
    # Linked list
    206, 21, 143, 19, 138, 2, 141, 287, 146, 23, 25,
    # Trees
    226, 104, 543, 110, 100, 572, 235, 102, 199, 1448, 98, 230, 105, 124, 297,
    # Tries
    208, 211, 212,
    # Heap / priority queue
    703, 1046, 973, 215, 621, 355, 295,
    # Backtracking
    78, 39, 46, 90, 40, 79, 131, 17, 51,
    # Graphs
    200, 133, 695, 417, 130, 994, 286, 207, 210, 684, 323, 261, 127,
    # Advanced graphs
    332, 1584, 743, 778, 269, 787,
    # 1-D dynamic programming
    70, 746, 198, 213, 5, 647, 91, 322, 152, 139, 300, 416,
    # 2-D dynamic programming
    62, 1143, 309, 518, 494, 97, 329, 115, 72, 312, 10,
    # Greedy
    53, 55, 45, 134, 846, 1899, 763, 678,
    # Intervals
    57, 56, 435, 252, 253, 1851,
    # Math and geometry
    48, 54, 73, 202, 66, 50, 43, 2013,
    # Bit manipulation
    136, 191, 338, 190, 268, 371, 7,
]
