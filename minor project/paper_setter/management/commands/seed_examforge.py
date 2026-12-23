from django.core.management.base import BaseCommand
from paper_setter.models import Blueprint, Question, Subject


class Command(BaseCommand):
    help = "Seed ExamForge subjects, verified Question Bank items, and standard exam blueprints."

    def handle(self, *args, **options):
        subjects_data = [
            {
                "code": "CS-401",
                "name": "Operating Systems",
                "department": "Computer Science and Engineering",
                "units": [
                    "Process Management & CPU Scheduling",
                    "Process Synchronization & Deadlocks",
                    "Memory Management & Virtual Memory",
                    "File Systems & Disk Scheduling",
                    "I/O Systems & Security",
                ],
            },
            {
                "code": "CS-304",
                "name": "Database Management Systems",
                "department": "Computer Science and Engineering",
                "units": [
                    "ER Modeling & Relational Algebra",
                    "SQL Queries & Integrity Constraints",
                    "Normalization (1NF to BCNF)",
                    "Transaction Management & Concurrency Control",
                    "Indexing, B+ Trees & Query Optimization",
                ],
            },
            {
                "code": "CS-301",
                "name": "Data Structures",
                "department": "Computer Science and Engineering",
                "units": [
                    "Asymptotic Analysis & Arrays",
                    "Stacks, Queues & Linked Lists",
                    "Trees, AVL & Heap Structures",
                    "Graphs, BFS, DFS & Shortest Paths",
                    "Sorting, Searching & Hashing",
                ],
            },
            {
                "code": "CS-402",
                "name": "Machine Learning",
                "department": "Computer Science and Engineering",
                "units": [
                    "Supervised Regression & Classification",
                    "Decision Trees & Ensemble Methods",
                    "Support Vector Machines & Kernels",
                    "Neural Networks & Backpropagation",
                    "Unsupervised Clustering & Dimensionality Reduction",
                ],
            },
            {
                "code": "MA-201",
                "name": "Engineering Mathematics",
                "department": "Applied Mathematics",
                "units": [
                    "Linear Algebra & Eigenvalues",
                    "Differential Equations & Laplace Transforms",
                    "Probability & Random Variables",
                    "Numerical Methods & Optimization",
                ],
            },
            {
                "code": "EC-302",
                "name": "Digital Electronics",
                "department": "Electronics and Communication",
                "units": [
                    "Boolean Algebra & Logic Gates",
                    "Combinational Circuits & Multiplexers",
                    "Sequential Circuits, Flip-Flops & Counters",
                    "Microprocessors & Memory Interfacing",
                ],
            },
            {
                "code": "MG-101",
                "name": "Principles of Management",
                "department": "Management Studies",
                "units": [
                    "Planning & Strategic Decision Making",
                    "Organizational Structure & Leadership",
                    "Operations & Supply Chain Case Studies",
                    "Financial & Performance Control",
                ],
            },
        ]

        subjects = {}
        for s in subjects_data:
            obj, _ = Subject.objects.get_or_create(
                code=s["code"],
                defaults={
                    "name": s["name"],
                    "department": s["department"],
                    "units": s["units"],
                },
            )
            subjects[s["code"]] = obj

        questions_seed = [
            # CS-401 Operating Systems
            ("CS-401", "Process Management & CPU Scheduling", "Which CPU scheduling algorithm minimizes average waiting time for a fixed set of processes?", "MCQ", "Easy", "Remember", 2, ["Shortest Job First (SJF)", "First Come First Serve (FCFS)", "Round Robin", "Priority Scheduling"], "Shortest Job First (SJF)", "2M for selecting SJF."),
            ("CS-401", "Process Synchronization & Deadlocks", "Which of the following is NOT one of the four Coffman conditions required for deadlock?", "MCQ", "Easy", "Understand", 2, ["Preemption", "Mutual Exclusion", "Hold and Wait", "Circular Wait"], "Preemption", "2M for identifying Preemption (No Preemption is required)."),
            ("CS-401", "Memory Management & Virtual Memory", "Belady's anomaly occurs in which page replacement algorithm?", "MCQ", "Medium", "Understand", 2, ["FIFO Page Replacement", "Optimal Page Replacement", "LRU Page Replacement", "LFU Page Replacement"], "FIFO Page Replacement", "2M for FIFO."),
            ("CS-401", "Process Management & CPU Scheduling", "A process transitions from Running to Ready state primarily when:", "MCQ", "Medium", "Apply", 2, ["Its time quantum expires in Round Robin scheduling", "It requests an I/O operation", "It completes execution", "It waits on a blocked semaphore"], "Its time quantum expires in Round Robin scheduling", "2M for time quantum expiration."),
            ("CS-401", "File Systems & Disk Scheduling", "Which disk scheduling algorithm services requests in one direction until the end and then reverses direction?", "MCQ", "Easy", "Remember", 2, ["SCAN (Elevator)", "FCFS", "SSTF", "LIFO"], "SCAN (Elevator)", "2M for SCAN."),
            ("CS-401", "Process Management & CPU Scheduling", "Compare preemptive and non-preemptive CPU scheduling with suitable examples.", "Short Answer", "Easy", "Understand", 5, [], "Preemptive allows interrupting a running process; non-preemptive runs until completion or I/O wait.", "Definition (2M), comparison table (2M), examples (1M)."),
            ("CS-401", "Process Synchronization & Deadlocks", "Explain the Producer-Consumer problem and show how counting semaphores prevent race conditions.", "Short Answer", "Medium", "Apply", 5, [], "Uses mutex, empty, and full semaphores to coordinate buffer access.", "Problem statement (1M), semaphore roles (2M), pseudocode (2M)."),
            ("CS-401", "Memory Management & Virtual Memory", "Differentiate between internal fragmentation and external fragmentation in memory allocation.", "Short Answer", "Easy", "Analyze", 5, [], "Internal happens inside fixed partitions; external occurs in variable partitions between allocated blocks.", "Definitions (2M), causes & remedies like paging/compaction (3M)."),
            ("CS-401", "File Systems & Disk Scheduling", "Explain how an inode structure organizes file metadata and data block pointers in UNIX file systems.", "Short Answer", "Medium", "Understand", 5, [], "Stores permissions, timestamps, direct pointers, and single/double/triple indirect blocks.", "Inode fields (2M), pointer hierarchy diagram (3M)."),
            ("CS-401", "Process Synchronization & Deadlocks", "Given 5 processes and 3 resource types, explain Banker's Algorithm for deadlock avoidance and derive the safety check sequence.", "Long Answer", "Hard", "Evaluate", 10, [], "Computes Need = Max - Allocation and iteratively finds a safe sequence where Need_i <= Work.", "Algorithm steps (3M), Need matrix & safety trace (5M), complexity analysis (2M)."),
            ("CS-401", "Memory Management & Virtual Memory", "Analyze demand paging and page fault handling. Compare FIFO, LRU, and Optimal replacement policies on a 3-frame reference string.", "Long Answer", "Hard", "Analyze", 10, [], "Traces page faults step-by-step and explains why Optimal gives the theoretical lower bound.", "Page fault steps diagram (3M), 3-policy trace (5M), Belady's anomaly discussion (2M)."),

            # CS-304 DBMS
            ("CS-304", "Normalization (1NF to BCNF)", "A relation is in Boyce-Codd Normal Form (BCNF) if and only if for every non-trivial functional dependency X -> Y:", "MCQ", "Medium", "Understand", 2, ["X is a superkey", "Y is a prime attribute", "X is a candidate key only", "No partial dependencies exist"], "X is a superkey", "2M for superkey condition."),
            ("CS-304", "Transaction Management & Concurrency Control", "Which ACID property ensures that a committed transaction's changes survive system crashes?", "MCQ", "Easy", "Remember", 2, ["Durability", "Atomicity", "Isolation", "Consistency"], "Durability", "2M for Durability."),
            ("CS-304", "Indexing, B+ Trees & Query Optimization", "In a B+ tree index, where are all actual data record pointers stored?", "MCQ", "Medium", "Remember", 2, ["Only in the leaf nodes", "In both internal and leaf nodes", "Only in the root node", "In overflow buckets only"], "Only in the leaf nodes", "2M for leaf nodes."),
            ("CS-304", "Normalization (1NF to BCNF)", "Explain transitive dependency and show how 3NF removes it with an example.", "Short Answer", "Easy", "Understand", 5, [], "A -> B and B -> C where B is non-prime; decompose into R1(A,B) and R2(B,C).", "Definition (2M), schema example & decomposition (3M)."),
            ("CS-304", "Transaction Management & Concurrency Control", "Analyze Two-Phase Locking (2PL) protocol and explain why Strict 2PL prevents cascading aborts.", "Short Answer", "Medium", "Analyze", 5, [], "Growing and shrinking phases ensure conflict serializability; holding exclusive locks until commit prevents dirty reads.", "2PL phases (2M), Strict 2PL justification (3M)."),
            ("CS-304", "Transaction Management & Concurrency Control", "Evaluate conflict serializability using precedence graphs and discuss timestamp-based concurrency control protocols.", "Long Answer", "Hard", "Evaluate", 10, [], "Cycle-free precedence graph proves conflict serializability; Thomas Write Rule improves concurrency.", "Precedence graph construction (4M), timestamp ordering & Thomas Write Rule (4M), comparison (2M)."),

            # CS-301 Data Structures
            ("CS-301", "Asymptotic Analysis & Arrays", "What is the worst-case time complexity of searching for an element in a balanced AVL tree of n nodes?", "MCQ", "Easy", "Remember", 2, ["O(log n)", "O(n)", "O(n log n)", "O(1)"], "O(log n)", "2M for O(log n)."),
            ("CS-301", "Stacks, Queues & Linked Lists", "Which data structure is best suited for evaluating a postfix arithmetic expression?", "MCQ", "Easy", "Apply", 2, ["Stack", "Queue", "Binary Heap", "Adjacency Matrix"], "Stack", "2M for Stack."),
            ("CS-301", "Sorting, Searching & Hashing", "Which sorting algorithm has O(n log n) worst-case time complexity and requires O(n) auxiliary space?", "MCQ", "Medium", "Understand", 2, ["Merge Sort", "Quick Sort", "Insertion Sort", "Selection Sort"], "Merge Sort", "2M for Merge Sort."),
            ("CS-301", "Trees, AVL & Heap Structures", "Demonstrate LL, RR, LR, and RL rotations in an AVL tree during node insertion.", "Short Answer", "Medium", "Apply", 5, [], "Single rotations fix LL/RR imbalance; double rotations fix LR/RL imbalance.", "Balance factor rule (1M), 4 rotation diagrams (4M)."),
            ("CS-301", "Graphs, BFS, DFS & Shortest Paths", "Compare Breadth-First Search (BFS) and Depth-First Search (DFS) in terms of data structures, complexity, and applications.", "Short Answer", "Easy", "Analyze", 5, [], "BFS uses Queue (shortest unweighted paths); DFS uses Stack/Recursion (cycle detection, topological sort).", "Comparison points (3M), applications (2M)."),
            ("CS-301", "Graphs, BFS, DFS & Shortest Paths", "Implement Dijkstra's shortest-path algorithm for a weighted directed graph, trace it on a 5-vertex example, and evaluate why it fails with negative edge weights.", "Long Answer", "Hard", "Evaluate", 10, [], "Greedy relaxation using min-priority queue assumes monotonic path weights.", "Algorithm pseudocode (3M), 5-vertex trace (4M), negative-edge counterexample (3M)."),

            # CS-402 Machine Learning
            ("CS-402", "Supervised Regression & Classification", "Which metric is most appropriate for evaluating a binary classifier on a heavily imbalanced medical dataset?", "MCQ", "Medium", "Apply", 2, ["F1-Score and Precision-Recall AUC", "Raw Classification Accuracy", "Mean Squared Error", "R-squared"], "F1-Score and Precision-Recall AUC", "2M for F1 / PR-AUC."),
            ("CS-402", "Decision Trees & Ensemble Methods", "How does Random Forest reduce variance compared to a single unpruned Decision Tree?", "MCQ", "Medium", "Understand", 2, ["Bootstrap aggregation (bagging) and random feature subsets", "Increasing tree depth indefinitely", "Removing cross-validation", "Using L1 loss on leaf nodes"], "Bootstrap aggregation (bagging) and random feature subsets", "2M for bagging + feature subsampling."),
            ("CS-402", "Support Vector Machines & Kernels", "Explain the bias-variance trade-off and show how L1 (Lasso) and L2 (Ridge) regularization mitigate overfitting.", "Short Answer", "Medium", "Analyze", 5, [], "L1 induces sparsity; L2 shrinks weights smoothly to control model complexity.", "Bias-variance diagram (2M), L1 vs L2 comparison (3M)."),
            ("CS-402", "Neural Networks & Backpropagation", "Derive the backpropagation weight update rule for a multi-layer perceptron and evaluate solutions to the vanishing gradient problem.", "Long Answer", "Hard", "Evaluate", 10, [], "Chain rule propagates output error; ReLU, residual connections, and batch norm alleviate vanishing gradients.", "Chain rule derivation (4M), vanishing gradient cause (3M), modern fixes (3M)."),
            # Case-Based Questions
            ("CS-401", "Process Synchronization & Deadlocks", "Case Study: A hospital ICU monitoring server runs 4 concurrent telemetry processes sharing a patient-alert bus and two logging buffers. During peak load, all telemetry threads freeze indefinitely while holding one buffer each. (a) Identify which Coffman deadlock conditions are active. (b) Design a semaphore or Banker's-based protocol to eliminate the freeze.", "Case-Based", "Hard", "Analyze", 10, [], "Mutual Exclusion, Hold and Wait, No Preemption, and Circular Wait are active; resource ordering or Banker's safety check resolves it.", "Condition diagnosis (4M), deadlock-free protocol design (6M)."),
            ("CS-304", "Transaction Management & Concurrency Control", "Case Study: An e-commerce checkout database experiences lost inventory updates when two customers purchase the last unit simultaneously under Read Committed isolation. (a) Diagnose the concurrency anomaly. (b) Propose an isolation level or Strict 2PL locking fix and evaluate its throughput trade-off.", "Case-Based", "Medium", "Evaluate", 10, [], "Lost update / write skew anomaly; Serializable or SELECT FOR UPDATE with Strict 2PL fixes it at the cost of lock contention.", "Anomaly identification (4M), Strict 2PL fix & trade-off analysis (6M)."),
            ("MA-201", "Probability & Random Variables", "Case Study: A manufacturing plant observes a 2% defect rate across automated sensor batches. Using Poisson/Binomial modeling, calculate the probability of at most 2 defects in a sample of 100 sensors and recommend a quality acceptance threshold.", "Case-Based", "Medium", "Apply", 8, [], "lambda = np = 2; P(X <= 2) = e^-2 * (1 + 2 + 2) = 5 * e^-2 ≈ 0.6767.", "Distribution selection (2M), calculation (4M), recommendation (2M)."),
            ("EC-302", "Sequential Circuits, Flip-Flops & Counters", "Case Study: Design a synchronous traffic-light controller for a 4-way intersection using JK flip-flops and a 3-bit state counter with pedestrian override.", "Case-Based", "Hard", "Apply", 10, [], "State diagram -> excitation table -> K-map simplified JK equations -> override logic.", "State table (3M), K-map simplification (4M), circuit logic (3M)."),
            ("MG-101", "Operations & Supply Chain Case Studies", "Case Study: A regional retail chain faces 18% stockouts on seasonal electronics while holding excess slow-moving inventory. Analyze the planning failure and propose an ABC-EOQ inventory control framework.", "Case-Based", "Medium", "Evaluate", 10, [], "Apply ABC segmentation for priority control and EOQ with safety stock for high-velocity items.", "Root-cause analysis (4M), ABC-EOQ proposal (6M)."),
        ]

        for code, topic, text, q_type, diff, bloom, marks, opts, ans, rubric in questions_seed:
            Question.objects.get_or_create(
                subject=subjects[code],
                text=text,
                defaults={
                    "topic": topic,
                    "question_type": q_type,
                    "difficulty": diff,
                    "bloom_level": bloom,
                    "marks": marks,
                    "options": opts,
                    "correct_answer": ans,
                    "marking_scheme": rubric,
                    "is_verified": True,
                },
            )

        # Standard Exam Presets
        Blueprint.objects.get_or_create(
            title="CS-401 Mid-Sem Preset (50M, 90 Mins)",
            is_preset=True,
            defaults={
                "subject": subjects["CS-401"],
                "total_marks": 50,
                "duration_mins": 90,
                "passing_marks": 20,
                "negative_marking": False,
                "sections_config": [
                    {"name": "Section A: Objective MCQs", "question_type": "MCQ", "count": 5, "compulsory_count": 5, "marks_per_q": 2},
                    {"name": "Section B: Short Answer", "question_type": "Short Answer", "count": 4, "compulsory_count": 4, "marks_per_q": 5},
                    {"name": "Section C: Long Answer", "question_type": "Long Answer", "count": 3, "compulsory_count": 2, "marks_per_q": 10},
                ],
                "difficulty_weights": {"Easy": 30, "Medium": 50, "Hard": 20},
                "bloom_weights": {"Remember": 20, "Understand": 25, "Apply": 25, "Analyze": 20, "Evaluate": 10},
            },
        )
        Blueprint.objects.get_or_create(
            title="End-Sem Preset (100M, 180 Mins)",
            is_preset=True,
            defaults={
                "subject": subjects["CS-401"],
                "total_marks": 100,
                "duration_mins": 180,
                "passing_marks": 40,
                "negative_marking": False,
                "sections_config": [
                    {"name": "Section A: Multiple Choice", "question_type": "MCQ", "count": 10, "compulsory_count": 10, "marks_per_q": 2},
                    {"name": "Section B: Short Analytical", "question_type": "Short Answer", "count": 8, "compulsory_count": 6, "marks_per_q": 5},
                    {"name": "Section C: Descriptive Long Answer", "question_type": "Long Answer", "count": 6, "compulsory_count": 5, "marks_per_q": 10},
                ],
                "difficulty_weights": {"Easy": 25, "Medium": 50, "Hard": 25},
                "bloom_weights": {"Remember": 15, "Understand": 25, "Apply": 25, "Analyze": 20, "Evaluate": 15},
            },
        )

        self.stdout.write(self.style.SUCCESS("Seeded ExamForge subjects, Question Bank, and presets."))
