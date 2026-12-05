import uuid
import re
import time
import logging
from typing import Any, Dict, List, Optional, Tuple

from backend.database import db, exam_db, settings_db
from backend.database.auth_context import get_effective_user_id
from backend.database.supabase_client import get_supabase_client

logger = logging.getLogger("taskflow.semester_v")

SEM5_SEED_VERSION = "sem5_winter_2026_v1"

# Official Semester V Winter 2026 Examinations (All 8 subjects)
SEMESTER_V_EXAMS: List[Dict[str, Any]] = [
    {
        "match_names": ["oe", "industrial robotics", "industrial robotics & automation (oe)", "open elective"],
        "subject_name": "OE",
        "subject_code": "Industrial Robotics & Automation (OE)",
        "linked_syllabus_subject": "Industrial Robotics and Automation",
        "exam_date": "2026-12-07",
        "exam_time": "11:00",
        "end_time": "13:00",
        "time_label": "11 AM–1 PM",
        "priority": "High",
        "num_units": 3,
        "target_hours": 10.0,
        "color": "#8B5CF6",
        "notes": "Open Elective — Prioritize before 7 Dec exam (11 AM–1 PM).",
    },
    {
        "match_names": ["foundation of artificial intelligence", "foundation of ai", "fai"],
        "subject_name": "Foundation of Artificial Intelligence",
        "subject_code": "Foundation of Artificial Intelligence",
        "linked_syllabus_subject": "Foundation of Artificial Intelligence",
        "exam_date": "2026-12-09",
        "exam_time": "11:00",
        "end_time": "13:00",
        "time_label": "11 AM–1 PM",
        "priority": "High",
        "num_units": 3,
        "target_hours": 10.0,
        "color": "#06B6D4",
        "notes": "Prioritize immediately after OE exam (11 AM–1 PM on 9 Dec 2026).",
    },
    {
        "match_names": ["dbms", "database management systems"],
        "subject_name": "DBMS",
        "subject_code": "Database Management Systems",
        "linked_syllabus_subject": "DBMS",
        "exam_date": "2026-12-21",
        "exam_time": "14:00",
        "end_time": "17:00",
        "time_label": "2 PM–5 PM",
        "priority": "High",
        "num_units": 6,
        "target_hours": 20.0,
        "color": "#22D3EE",
        "notes": "Top Priority (6 units) • 2 PM–5 PM.",
    },
    {
        "match_names": ["cd", "compiler design", "compiler design (cd)"],
        "subject_name": "CD",
        "subject_code": "Compiler Design (CD)",
        "linked_syllabus_subject": "Compiler Design",
        "exam_date": "2026-12-23",
        "exam_time": "14:00",
        "end_time": "17:00",
        "time_label": "2 PM–5 PM",
        "priority": "High",
        "num_units": 6,
        "target_hours": 20.0,
        "color": "#A78BFA",
        "notes": "Top Priority (6 units) • 2 PM–5 PM.",
    },
    {
        "match_names": ["cao", "computer architecture & organization", "computer architecture & organization (cao)"],
        "subject_name": "CAO",
        "subject_code": "Computer Architecture & Organization (CAO)",
        "linked_syllabus_subject": "CAO",
        "exam_date": "2026-12-26",
        "exam_time": "14:00",
        "end_time": "17:00",
        "time_label": "2 PM–5 PM",
        "priority": "High",
        "num_units": 6,
        "target_hours": 20.0,
        "color": "#3B82F6",
        "notes": "Top Priority (6 units) • 2 PM–5 PM.",
    },
    {
        "match_names": ["dss", "data science and statistics", "data science and statistics (dss)", "decision support systems"],
        "subject_name": "DSS",
        "subject_code": "Data Science and Statistics (DSS)",
        "linked_syllabus_subject": "DSS",
        "exam_date": "2026-12-29",
        "exam_time": "14:00",
        "end_time": "16:00",
        "time_label": "2 PM–4 PM",
        "priority": "High",
        "num_units": 6,
        "target_hours": 20.0,
        "color": "#F59E0B",
        "notes": "Top Priority (6 units) • 2 PM–4 PM.",
    },
    {
        "match_names": ["mdm 3", "mdm3", "introduction to microprocessors"],
        "subject_name": "MDM 3",
        "subject_code": "Introduction to Microprocessors",
        "linked_syllabus_subject": "Introduction to Microprocessors",
        "exam_date": "2026-12-31",
        "exam_time": "14:00",
        "end_time": "16:00",
        "time_label": "2 PM–4 PM",
        "priority": "Medium",
        "num_units": 3,
        "target_hours": 9.0,
        "color": "#EC4899",
        "notes": "Secondary Priority (3 units) • 2 PM–4 PM.",
    },
    {
        "match_names": ["mdm 4", "mdm4", "microcontroller applications"],
        "subject_name": "MDM 4",
        "subject_code": "Microcontroller Applications",
        "linked_syllabus_subject": "Microcontroller Applications",
        "exam_date": "2027-01-04",
        "exam_time": "14:00",
        "end_time": "16:00",
        "time_label": "2 PM–4 PM",
        "priority": "Medium",
        "num_units": 3,
        "target_hours": 9.0,
        "color": "#10B981",
        "notes": "Secondary Priority (3 units) • 2 PM–4 PM.",
    },
]

# Practical Exam Period (Dec 14–18): zero lab preparation tasks generated.
PRACTICAL_PERIOD = {
    "start": "2026-12-14",
    "end": "2026-12-18",
    "note": "Practical examination period (14–18 Dec 2026). No lab preparation tasks created.",
}

# Exact Phase 1 (5 Dec – 18 Dec syllabus completion) + Phase 2 (19 Dec – 4 Jan revision/mock/exam ONLY)
# Note: 6-unit top-priority subjects (DBMS, CD, CAO, DSS) receive higher preparation durations (150-240 min),
# while secondary 3-unit subjects receive focused 120-150 min blocks.
SEMESTER_V_TASKS: List[Dict[str, Any]] = [
    # --- PHASE 1: SYLLABUS COMPLETION BY 18 DEC ---
    {
        "plan_key": "sem5_2026_12_05_oe_u12",
        "task_date": "2026-12-05",
        "title": "OE Unit 1 and Unit 2",
        "subject": "Industrial Robotics & Automation (OE)",
        "unit_number": "Unit 1–2",
        "start_time": "09:00",
        "estimated_minutes": 180,
        "priority": "High",
        "category": "Study",
        "task_type": "study",
        "description": "Complete Industrial Automation, CNC basics (Unit 1) and Industrial Robotics anatomy & kinematics (Unit 2).",
        "notes": "Focus before 7 Dec OE exam.",
        "checklist": [
            {"text": "Complete OE Unit 1: Automation, NC/CNC & Control Systems", "done": False},
            {"text": "Complete OE Unit 2: Robot Anatomy, Drive Systems & Grippers", "done": False},
            {"text": "Review key definitions & configurations", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_06_oe_u3",
        "task_date": "2026-12-06",
        "title": "OE Unit 3",
        "subject": "Industrial Robotics & Automation (OE)",
        "unit_number": "Unit 3",
        "start_time": "09:00",
        "estimated_minutes": 120,
        "priority": "High",
        "category": "Study",
        "task_type": "study",
        "description": "Finish Unit 3: Applications of Robots in Manufacturing (welding, assembly, inspection, specs).",
        "notes": "Finish remaining OE syllabus before afternoon revision.",
        "checklist": [
            {"text": "Study robot manufacturing applications & inspection", "done": False},
            {"text": "Summarize short notes for Unit 3", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_06_oe_rev",
        "task_date": "2026-12-06",
        "title": "OE complete revision and mock test",
        "subject": "Industrial Robotics & Automation (OE)",
        "unit_number": "Units 1–3 (Revision & Mock)",
        "start_time": "14:00",
        "estimated_minutes": 150,
        "priority": "High",
        "category": "Study",
        "task_type": "revision",
        "description": "Full Units 1–3 rapid revision and timed PYQ/mock paper for OE.",
        "notes": "Tomorrow exam: 11 AM–1 PM.",
        "checklist": [
            {"text": "Revise Units 1–3 summary sheets", "done": False},
            {"text": "Solve timed mock paper / PYQs", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_07_oe_exam",
        "task_date": "2026-12-07",
        "title": "OE Exam (Industrial Robotics & Automation)",
        "subject": "Industrial Robotics & Automation (OE)",
        "unit_number": "Exam Day",
        "start_time": "11:00",
        "estimated_minutes": 120,
        "priority": "High",
        "category": "College",
        "task_type": "exam",
        "description": "Semester V Examination: Industrial Robotics & Automation (OE), 11 AM–1 PM.",
        "notes": "11 AM–1 PM. Take a short break before AI prep.",
        "checklist": [
            {"text": "Appear for OE exam (11 AM–1 PM)", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_07_fai_begin",
        "task_date": "2026-12-07",
        "title": "Begin Foundation of AI",
        "subject": "Foundation of Artificial Intelligence",
        "unit_number": "Unit 1",
        "start_time": "15:30",
        "estimated_minutes": 150,
        "priority": "High",
        "category": "Study",
        "task_type": "study",
        "description": "Start Foundation of Artificial Intelligence core concepts, search strategies, and problem solving.",
        "notes": "Exam on 9 Dec (11 AM–1 PM).",
        "checklist": [
            {"text": "Cover intelligent agents & problem formulation", "done": False},
            {"text": "Study uninformed & heuristic search basics", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_08_fai_full",
        "task_date": "2026-12-08",
        "title": "Foundation of AI full syllabus preparation and mock test",
        "subject": "Foundation of Artificial Intelligence",
        "unit_number": "All Units",
        "start_time": "09:00",
        "estimated_minutes": 240,
        "priority": "High",
        "category": "Study",
        "task_type": "study",
        "description": "Complete remaining Foundation of AI syllabus, knowledge representation/reasoning, and timed mock test.",
        "notes": "High focus ahead of 9 Dec 11 AM–1 PM exam.",
        "checklist": [
            {"text": "Finish remaining Foundation of AI units", "done": False},
            {"text": "Practice search/logic numericals & algorithms", "done": False},
            {"text": "Attempt timed mock test", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_09_fai_exam",
        "task_date": "2026-12-09",
        "title": "Foundation of AI Exam",
        "subject": "Foundation of Artificial Intelligence",
        "unit_number": "Exam Day",
        "start_time": "11:00",
        "estimated_minutes": 120,
        "priority": "High",
        "category": "College",
        "task_type": "exam",
        "description": "Semester V Examination: Foundation of Artificial Intelligence, 11 AM–1 PM.",
        "notes": "11 AM–1 PM.",
        "checklist": [
            {"text": "Appear for Foundation of AI exam (11 AM–1 PM)", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_10_dbms_u12",
        "task_date": "2026-12-10",
        "title": "DBMS Units 1–2",
        "subject": "DBMS",
        "unit_number": "Unit 1–2",
        "start_time": "09:00",
        "estimated_minutes": 180,
        "priority": "High",
        "category": "Study",
        "task_type": "study",
        "description": "Top Priority (6-unit subject): ER Diagrams, keys, relational model (Unit 1) + SQL queries, joins, views & triggers (Unit 2).",
        "notes": "Allocate deeper focus to 6-unit core subjects.",
        "checklist": [
            {"text": "Unit 1: Architecture, ER diagrams & relational schemas", "done": False},
            {"text": "Unit 2: DDL/DML, joins, subqueries, triggers", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_10_cd_u1",
        "task_date": "2026-12-10",
        "title": "CD Unit 1",
        "subject": "Compiler Design (CD)",
        "unit_number": "Unit 1",
        "start_time": "14:00",
        "estimated_minutes": 150,
        "priority": "High",
        "category": "Study",
        "task_type": "study",
        "description": "Compiler phases, lexical analysis, input buffering, tokens & Lex.",
        "notes": "Top Priority (6-unit subject).",
        "checklist": [
            {"text": "Phases of compiler & lexical analyzer role", "done": False},
            {"text": "Token specification, NFA/DFA & Lex", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_11_dbms_u34",
        "task_date": "2026-12-11",
        "title": "DBMS Units 3–4",
        "subject": "DBMS",
        "unit_number": "Unit 3–4",
        "start_time": "09:00",
        "estimated_minutes": 180,
        "priority": "High",
        "category": "Study",
        "task_type": "study",
        "description": "Normalization (1NF, 2NF, 3NF, BCNF, 4NF) and Query Processing & Optimization.",
        "notes": "Practice functional dependency decomposition numericals.",
        "checklist": [
            {"text": "Unit 3: Functional dependencies & normal forms", "done": False},
            {"text": "Unit 4: Query cost, join selection & equivalence", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_11_cao_u1",
        "task_date": "2026-12-11",
        "title": "CAO Unit 1",
        "subject": "Computer Architecture & Organization (CAO)",
        "unit_number": "Unit 1",
        "start_time": "14:00",
        "estimated_minutes": 150,
        "priority": "High",
        "category": "Study",
        "task_type": "study",
        "description": "Basic computer structure, bus organization, addressing modes, instruction sequencing.",
        "notes": "Top Priority (6-unit subject).",
        "checklist": [
            {"text": "Bus structures & memory addresses", "done": False},
            {"text": "Addressing modes & sequencing", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_12_dbms_u56",
        "task_date": "2026-12-12",
        "title": "DBMS Units 5–6",
        "subject": "DBMS",
        "unit_number": "Unit 5–6",
        "start_time": "09:00",
        "estimated_minutes": 180,
        "priority": "High",
        "category": "Study",
        "task_type": "study",
        "description": "Transactions, ACID, serializability, deadlock, 2PL (Unit 5) + NoSQL, CAP theorem, MongoDB (Unit 6).",
        "notes": "Completes initial DBMS 6-unit coverage.",
        "checklist": [
            {"text": "Unit 5: Serializability graphs, lock & timestamp protocols", "done": False},
            {"text": "Unit 6: CAP/BASE & MongoDB aggregation", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_12_dss_u1",
        "task_date": "2026-12-12",
        "title": "DSS Unit 1",
        "subject": "Data Science and Statistics (DSS)",
        "unit_number": "Unit 1",
        "start_time": "14:00",
        "estimated_minutes": 150,
        "priority": "High",
        "category": "Study",
        "task_type": "study",
        "description": "Introduction to Data Science, computational thinking, data collection, preprocessing & ethics.",
        "notes": "Top Priority (6-unit subject).",
        "checklist": [
            {"text": "Data types, collection & preprocessing", "done": False},
            {"text": "Ethics, bias & privacy concepts", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_13_cd_u23",
        "task_date": "2026-12-13",
        "title": "CD Units 2–3",
        "subject": "Compiler Design (CD)",
        "unit_number": "Unit 2–3",
        "start_time": "09:00",
        "estimated_minutes": 180,
        "priority": "High",
        "category": "Study",
        "task_type": "study",
        "description": "Top-down parsing, FIRST/FOLLOW, LL(1) (Unit 2) + Shift-reduce, SLR, LR(1), LALR parsing (Unit 3).",
        "notes": "High-weight numerical parsing tables.",
        "checklist": [
            {"text": "Unit 2: Left recursion, LL(1), FIRST & FOLLOW", "done": False},
            {"text": "Unit 3: SLR/LR(1)/LALR parse tables", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_13_cao_u2",
        "task_date": "2026-12-13",
        "title": "CAO Unit 2",
        "subject": "Computer Architecture & Organization (CAO)",
        "unit_number": "Unit 2",
        "start_time": "14:00",
        "estimated_minutes": 150,
        "priority": "High",
        "category": "Study",
        "task_type": "study",
        "description": "Memory hierarchy, SRAM/DRAM organization, ROM, speed/size/cost tradeoffs.",
        "notes": "Top Priority (6-unit subject).",
        "checklist": [
            {"text": "RAM/ROM chip organization & hierarchy", "done": False},
            {"text": "Cache mapping & hit-rate numericals", "done": False},
        ],
    },
    # Dec 14-18: Practical Exam Period (NO lab prep tasks; evening theory study only)
    {
        "plan_key": "sem5_2026_12_14_cd_u45",
        "task_date": "2026-12-14",
        "title": "CD Units 4–5",
        "subject": "Compiler Design (CD)",
        "unit_number": "Unit 4–5",
        "start_time": "16:30",
        "estimated_minutes": 150,
        "priority": "High",
        "category": "Study",
        "task_type": "study",
        "description": "Syntax-directed translation (S/L-attributed, dependency graphs) + Intermediate Code (DAG, 3AC, runtime).",
        "notes": "Scheduled after practical window (no lab prep tasks).",
        "checklist": [
            {"text": "Unit 4: S-attributed & L-attributed SDTs", "done": False},
            {"text": "Unit 5: Three-address code & stack frames", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_14_dss_u2",
        "task_date": "2026-12-14",
        "title": "DSS Unit 2",
        "subject": "Data Science and Statistics (DSS)",
        "unit_number": "Unit 2",
        "start_time": "19:30",
        "estimated_minutes": 150,
        "priority": "High",
        "category": "Study",
        "task_type": "study",
        "description": "Descriptive, diagnostic, predictive & prescriptive analytics, EDA & regression analysis.",
        "notes": "Top Priority (6-unit subject).",
        "checklist": [
            {"text": "Analytics taxonomy & EDA methods", "done": False},
            {"text": "Regression analysis & statistical measures", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_15_cd_u6",
        "task_date": "2026-12-15",
        "title": "CD Unit 6",
        "subject": "Compiler Design (CD)",
        "unit_number": "Unit 6",
        "start_time": "16:30",
        "estimated_minutes": 150,
        "priority": "High",
        "category": "Study",
        "task_type": "study",
        "description": "Code generation, basic blocks, flow graphs, peephole & DAG optimizations, dead code elimination.",
        "notes": "Completes initial CD 6-unit coverage.",
        "checklist": [
            {"text": "Basic blocks & flow graph construction", "done": False},
            {"text": "Peephole & global optimization passes", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_15_cao_u34",
        "task_date": "2026-12-15",
        "title": "CAO Units 3–4",
        "subject": "Computer Architecture & Organization (CAO)",
        "unit_number": "Unit 3–4",
        "start_time": "19:30",
        "estimated_minutes": 150,
        "priority": "High",
        "category": "Study",
        "task_type": "study",
        "description": "Processing unit (hardwired vs microprogrammed control) + I/O organization, interrupts & DMA.",
        "notes": "Scheduled after practical window.",
        "checklist": [
            {"text": "Unit 3: Hardwired vs microprogrammed control", "done": False},
            {"text": "Unit 4: Interrupt priorities & DMA controller", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_16_cao_u56",
        "task_date": "2026-12-16",
        "title": "CAO Units 5–6",
        "subject": "Computer Architecture & Organization (CAO)",
        "unit_number": "Unit 5–6",
        "start_time": "16:30",
        "estimated_minutes": 150,
        "priority": "High",
        "category": "Study",
        "task_type": "study",
        "description": "Computer arithmetic (Booth multiplier, division, fast adders) + Parallelism, pipelining & hazards.",
        "notes": "Completes initial CAO 6-unit coverage.",
        "checklist": [
            {"text": "Unit 5: Booth algorithm & restoring/non-restoring division", "done": False},
            {"text": "Unit 6: Pipelining speedup & data/control hazards", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_16_dss_u34",
        "task_date": "2026-12-16",
        "title": "DSS Units 3–4",
        "subject": "Data Science and Statistics (DSS)",
        "unit_number": "Unit 3–4",
        "start_time": "19:30",
        "estimated_minutes": 150,
        "priority": "High",
        "category": "Study",
        "task_type": "study",
        "description": "Python for Data Science, correlation, linear regression (Unit 3) + ML overview & gradient descent (Unit 4).",
        "notes": "Practice linear regression & gradient descent numericals.",
        "checklist": [
            {"text": "Unit 3: Python visualization, correlation & MLR", "done": False},
            {"text": "Unit 4: Supervised/unsupervised ML & gradient descent", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_17_dss_u56",
        "task_date": "2026-12-17",
        "title": "DSS Units 5–6",
        "subject": "Data Science and Statistics (DSS)",
        "unit_number": "Unit 5–6",
        "start_time": "16:30",
        "estimated_minutes": 150,
        "priority": "High",
        "category": "Study",
        "task_type": "study",
        "description": "Logistic regression, KNN, Decision Trees, Random Forest, Naive Bayes (Unit 5) + Clustering, EM, RL (Unit 6).",
        "notes": "Completes initial DSS 6-unit coverage.",
        "checklist": [
            {"text": "Unit 5: KNN, Decision Trees, Naive Bayes", "done": False},
            {"text": "Unit 6: Agglomerative/Divisive clustering & EM", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_17_mp_u13",
        "task_date": "2026-12-17",
        "title": "Microprocessors Units 1–3",
        "subject": "Introduction to Microprocessors",
        "unit_number": "Unit 1–3",
        "start_time": "19:30",
        "estimated_minutes": 120,
        "priority": "Medium",
        "category": "Study",
        "task_type": "study",
        "description": "Secondary priority (3 units): 8085 architecture & interrupts (U1), instruction set/ALP (U2), 8255 interfacing (U3).",
        "notes": "Compact 2h coverage suited for 3-unit secondary priority.",
        "checklist": [
            {"text": "8085 pinout, flags & interrupt vectoring", "done": False},
            {"text": "Key 8085 instructions & 8255 PPI modes", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_18_mc_u13",
        "task_date": "2026-12-18",
        "title": "Microcontroller Applications Units 1–3",
        "subject": "Microcontroller Applications",
        "unit_number": "Unit 1–3",
        "start_time": "16:30",
        "estimated_minutes": 120,
        "priority": "Medium",
        "category": "Study",
        "task_type": "study",
        "description": "Secondary priority (3 units): 8051 architecture (U1), Embedded C programming (U2), LED/LCD/motor interfacing (U3).",
        "notes": "Final day for initial syllabus completion before Dec 19 revision-only phase.",
        "checklist": [
            {"text": "8051 SFRs, timers & memory banks", "done": False},
            {"text": "8051 Embedded C & LCD/stepper interfacing", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_18_backlog",
        "task_date": "2026-12-18",
        "title": "Syllabus backlog buffer",
        "subject": "All Semester V Subjects",
        "unit_number": "Backlog Buffer",
        "start_time": "19:00",
        "estimated_minutes": 120,
        "priority": "Medium",
        "category": "Study",
        "task_type": "study",
        "description": "Close any leftover unit topics from DBMS, CD, CAO, DSS, Microprocessors, or Microcontrollers by Dec 18.",
        "notes": "Strict milestone: 100% syllabus completed before Dec 19.",
        "checklist": [
            {"text": "Verify all 6-unit core topics covered", "done": False},
            {"text": "Wrap up any incomplete notes/diagrams", "done": False},
        ],
    },

    # --- PHASE 2: STRICTLY REVISION, PRACTICE, MOCK TESTS & EXAMS ONLY (19 DEC – 4 JAN) ---
    {
        "plan_key": "sem5_2026_12_19_dbms_rev",
        "task_date": "2026-12-19",
        "title": "DBMS full revision + SQL practice",
        "subject": "DBMS",
        "unit_number": "Units 1–6 (Revision)",
        "start_time": "09:00",
        "estimated_minutes": 240,
        "priority": "High",
        "category": "Study",
        "task_type": "revision",
        "description": "Revision only: full DBMS Units 1–6 revision + SQL queries, normalization & transaction numericals.",
        "notes": "Phase 2 revision day 1 — prioritize high-weight DBMS problems.",
        "checklist": [
            {"text": "Revise ER-to-Relational, normalization & indexing", "done": False},
            {"text": "Practice 15 SQL query problems", "done": False},
            {"text": "Revise serializability & 2PL", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_20_dbms_mock",
        "task_date": "2026-12-20",
        "title": "DBMS mock test + weak topics",
        "subject": "DBMS",
        "unit_number": "Units 1–6 (Mock Test)",
        "start_time": "09:00",
        "estimated_minutes": 210,
        "priority": "High",
        "category": "Study",
        "task_type": "revision",
        "description": "Full timed DBMS mock paper + targeted remediation of weak topics.",
        "notes": "DBMS Exam tomorrow 2 PM–5 PM.",
        "checklist": [
            {"text": "Attempt full 3-hour style DBMS mock test", "done": False},
            {"text": "Fix weak areas & formula sheets", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_21_dbms_exam",
        "task_date": "2026-12-21",
        "title": "DBMS Exam",
        "subject": "DBMS",
        "unit_number": "Exam Day",
        "start_time": "14:00",
        "estimated_minutes": 180,
        "priority": "High",
        "category": "College",
        "task_type": "exam",
        "description": "Semester V Examination: DBMS, 2 PM–5 PM.",
        "notes": "2 PM–5 PM.",
        "checklist": [{"text": "Appear for DBMS exam (2 PM–5 PM)", "done": False}],
    },
    {
        "plan_key": "sem5_2026_12_22_cd_rev",
        "task_date": "2026-12-22",
        "title": "Compiler Design full revision + mock test",
        "subject": "Compiler Design (CD)",
        "unit_number": "Units 1–6 (Revision & Mock)",
        "start_time": "09:00",
        "estimated_minutes": 240,
        "priority": "High",
        "category": "Study",
        "task_type": "revision",
        "description": "Revision & mock test: FIRST/FOLLOW, LL(1)/SLR/LALR parsing tables, SDT, 3AC & optimization practice.",
        "notes": "CD Exam tomorrow 2 PM–5 PM.",
        "checklist": [
            {"text": "Drill FIRST/FOLLOW & LR parsing table construction", "done": False},
            {"text": "Revise SDT rules & TAC optimization", "done": False},
            {"text": "Complete timed CD mock paper", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_23_cd_exam",
        "task_date": "2026-12-23",
        "title": "Compiler Design Exam",
        "subject": "Compiler Design (CD)",
        "unit_number": "Exam Day",
        "start_time": "14:00",
        "estimated_minutes": 180,
        "priority": "High",
        "category": "College",
        "task_type": "exam",
        "description": "Semester V Examination: Compiler Design (CD), 2 PM–5 PM.",
        "notes": "2 PM–5 PM.",
        "checklist": [{"text": "Appear for Compiler Design exam (2 PM–5 PM)", "done": False}],
    },
    {
        "plan_key": "sem5_2026_12_24_cao_r13",
        "task_date": "2026-12-24",
        "title": "CAO Units 1–3 + numerical practice",
        "subject": "Computer Architecture & Organization (CAO)",
        "unit_number": "Units 1–3 (Revision)",
        "start_time": "09:00",
        "estimated_minutes": 210,
        "priority": "High",
        "category": "Study",
        "task_type": "revision",
        "description": "Revision & numerical practice: Addressing modes, memory cache mapping calculations & control unit flows.",
        "notes": "Revision only (Units 1–3).",
        "checklist": [
            {"text": "Revise addressing modes & control sequencing", "done": False},
            {"text": "Solve cache mapping & hit-time numericals", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_25_cao_r46",
        "task_date": "2026-12-25",
        "title": "CAO Units 4–6 + mock test",
        "subject": "Computer Architecture & Organization (CAO)",
        "unit_number": "Units 4–6 (Revision & Mock)",
        "start_time": "09:00",
        "estimated_minutes": 210,
        "priority": "High",
        "category": "Study",
        "task_type": "revision",
        "description": "Revision & mock test: Interrupts/DMA, Booth/division numericals, pipelining speedup & CAO mock paper.",
        "notes": "CAO Exam tomorrow 2 PM–5 PM.",
        "checklist": [
            {"text": "Practice Booth multiplication & division numericals", "done": False},
            {"text": "Practice pipeline speedup numericals & attempt mock test", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_26_cao_exam",
        "task_date": "2026-12-26",
        "title": "CAO Exam",
        "subject": "Computer Architecture & Organization (CAO)",
        "unit_number": "Exam Day",
        "start_time": "14:00",
        "estimated_minutes": 180,
        "priority": "High",
        "category": "College",
        "task_type": "exam",
        "description": "Semester V Examination: Computer Architecture & Organization (CAO), 2 PM–5 PM.",
        "notes": "2 PM–5 PM.",
        "checklist": [{"text": "Appear for CAO exam (2 PM–5 PM)", "done": False}],
    },
    {
        "plan_key": "sem5_2026_12_27_dss_r13",
        "task_date": "2026-12-27",
        "title": "DSS Units 1–3 + numerical practice",
        "subject": "Data Science and Statistics (DSS)",
        "unit_number": "Units 1–3 (Revision)",
        "start_time": "09:00",
        "estimated_minutes": 210,
        "priority": "High",
        "category": "Study",
        "task_type": "revision",
        "description": "Revision & numerical practice: Descriptive statistics, EDA, correlation & regression numericals.",
        "notes": "Revision only (Units 1–3).",
        "checklist": [
            {"text": "Revise preprocessing & EDA metrics", "done": False},
            {"text": "Solve correlation & linear regression numericals", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_28_dss_r46",
        "task_date": "2026-12-28",
        "title": "DSS Units 4–6 + mock test",
        "subject": "Data Science and Statistics (DSS)",
        "unit_number": "Units 4–6 (Revision & Mock)",
        "start_time": "09:00",
        "estimated_minutes": 210,
        "priority": "High",
        "category": "Study",
        "task_type": "revision",
        "description": "Revision & mock test: KNN/Naive Bayes/Decision Tree/Clustering problems + timed DSS mock paper.",
        "notes": "DSS Exam tomorrow 2 PM–4 PM.",
        "checklist": [
            {"text": "Practice Entropy/Gini, Naive Bayes & KNN problems", "done": False},
            {"text": "Attempt timed DSS mock paper", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_29_dss_exam",
        "task_date": "2026-12-29",
        "title": "DSS Exam",
        "subject": "Data Science and Statistics (DSS)",
        "unit_number": "Exam Day",
        "start_time": "14:00",
        "estimated_minutes": 120,
        "priority": "High",
        "category": "College",
        "task_type": "exam",
        "description": "Semester V Examination: Data Science and Statistics (DSS), 2 PM–4 PM.",
        "notes": "2 PM–4 PM.",
        "checklist": [{"text": "Appear for DSS exam (2 PM–4 PM)", "done": False}],
    },
    {
        "plan_key": "sem5_2026_12_30_mp_rev",
        "task_date": "2026-12-30",
        "title": "Microprocessors full revision + 8085 programs",
        "subject": "Introduction to Microprocessors",
        "unit_number": "Units 1–3 (Revision)",
        "start_time": "09:00",
        "estimated_minutes": 150,
        "priority": "Medium",
        "category": "Study",
        "task_type": "revision",
        "description": "Full revision of Microprocessors Units 1–3 + trace standard 8085 assembly programs & 8255 interfacing.",
        "notes": "Microprocessors Exam tomorrow 2 PM–4 PM.",
        "checklist": [
            {"text": "Revise 8085 pinout, flags & timing diagrams", "done": False},
            {"text": "Practice key 8085 ALP & 8255 CWR problems", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2026_12_31_mp_exam",
        "task_date": "2026-12-31",
        "title": "Microprocessors Exam",
        "subject": "Introduction to Microprocessors",
        "unit_number": "Exam Day",
        "start_time": "14:00",
        "estimated_minutes": 120,
        "priority": "Medium",
        "category": "College",
        "task_type": "exam",
        "description": "Semester V Examination: Introduction to Microprocessors, 2 PM–4 PM.",
        "notes": "2 PM–4 PM.",
        "checklist": [{"text": "Appear for Microprocessors exam (2 PM–4 PM)", "done": False}],
    },
    {
        "plan_key": "sem5_2027_01_01_mc_r1",
        "task_date": "2027-01-01",
        "title": "Microcontroller Applications Unit 1 (Revision & Practice)",
        "subject": "Microcontroller Applications",
        "unit_number": "Unit 1 (Revision)",
        "start_time": "10:00",
        "estimated_minutes": 120,
        "priority": "Medium",
        "category": "Study",
        "task_type": "revision",
        "description": "Revision & diagram practice for Unit 1: 8051 architecture, pin description, register banks & memory organization.",
        "notes": "Revision only (syllabus already completed Dec 18).",
        "checklist": [
            {"text": "Revise 8051 block diagram & pin functions", "done": False},
            {"text": "Practice internal RAM/SFR map questions", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2027_01_02_mc_r2",
        "task_date": "2027-01-02",
        "title": "Microcontroller Applications Unit 2 (Revision & C Practice)",
        "subject": "Microcontroller Applications",
        "unit_number": "Unit 2 (Revision)",
        "start_time": "10:00",
        "estimated_minutes": 120,
        "priority": "Medium",
        "category": "Study",
        "task_type": "revision",
        "description": "Revision & Embedded C practice for Unit 2: I/O port programming, timers/delays, bitwise & code ROM space.",
        "notes": "Revision only.",
        "checklist": [
            {"text": "Trace 8051 C delay & port toggling routines", "done": False},
            {"text": "Practice data serialization & bit operations", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2027_01_03_mc_r3",
        "task_date": "2027-01-03",
        "title": "Microcontroller Applications Unit 3 + mock test",
        "subject": "Microcontroller Applications",
        "unit_number": "Unit 3 (Revision & Mock)",
        "start_time": "10:00",
        "estimated_minutes": 150,
        "priority": "Medium",
        "category": "Study",
        "task_type": "revision",
        "description": "Revision & mock test: 8051 interfacing (LED, SSD, LCD, stepper/DC motor) + full mock paper.",
        "notes": "Final Semester V Exam tomorrow 2 PM–4 PM.",
        "checklist": [
            {"text": "Revise interfacing circuit diagrams (LCD/Stepper)", "done": False},
            {"text": "Complete timed Microcontroller Applications mock test", "done": False},
        ],
    },
    {
        "plan_key": "sem5_2027_01_04_mc_exam",
        "task_date": "2027-01-04",
        "title": "Microcontroller Applications Exam",
        "subject": "Microcontroller Applications",
        "unit_number": "Exam Day",
        "start_time": "14:00",
        "estimated_minutes": 120,
        "priority": "Medium",
        "category": "College",
        "task_type": "exam",
        "description": "Semester V Examination: Microcontroller Applications, 2 PM–4 PM.",
        "notes": "2 PM–4 PM — Final Semester V exam!",
        "checklist": [{"text": "Appear for Microcontroller Applications exam (2 PM–4 PM)", "done": False}],
    },
]

# Guard: verify module-level strict rule consistency
for _item in SEMESTER_V_TASKS:
    if _item["task_date"] > "2026-12-18":
        assert _item["task_type"] in ("revision", "exam"), f"Strict post-Dec-18 rule violated: {_item['plan_key']}"
    assert not re.search(r"\b(lab|practical|practicals)\b", _item["title"].lower())

_SEED_CACHE: Dict[str, float] = {}


def _deterministic_task_id(uid: str, plan_key: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"aira-sem5:{uid}:{plan_key}"))


def _sync_exams_idempotent(uid: str) -> int:
    """Aligns all 8 Semester V exam records without duplicating or losing unit ticks."""
    existing = exam_db.get_subjects()
    meta_updates: Dict[str, Dict[str, Any]] = {}
    created_or_aligned = 0
    client = get_supabase_client()

    # Keep user prefs sem5_exam_meta for accurate end_time / time_label across devices
    prefs = settings_db.get_preferences(uid)
    exam_meta = dict(prefs.get("sem5_exam_meta") or {})
    dirty_meta = False

    for spec in SEMESTER_V_EXAMS:
        match = None
        for ex in existing:
            ex_name = (ex.get("subject_name") or "").strip().lower()
            ex_code = (ex.get("subject_code") or "").strip().lower()
            if (ex.get("exam_date") or "")[:10] == spec["exam_date"]:
                match = ex
                break
            if any(m == ex_name or m == ex_code for m in spec["match_names"]):
                match = ex
                break

        if not match:
            try:
                created = exam_db.create_subject({
                    "subject_name": spec["subject_name"],
                    "subject_code": spec["subject_code"],
                    "exam_date": spec["exam_date"],
                    "exam_time": spec["exam_time"],
                    "priority": spec["priority"],
                    "target_hours": spec["target_hours"],
                    "cheat_sheet": spec["notes"],
                    "color": spec["color"],
                    "num_units": spec["num_units"],
                })
                match = created
                existing.append(created)
                created_or_aligned += 1
            except Exception as exc:
                logger.warning(f"Failed creating exam {spec['subject_name']}: {exc}")
        else:
            # Preserve existing ID & user's unit progress; update code/time/priority if needed
            patch: Dict[str, Any] = {}
            if (match.get("subject_code") or "").strip() != spec["subject_code"]:
                patch["subject_code"] = spec["subject_code"]
            if (match.get("exam_date") or "")[:10] != spec["exam_date"]:
                patch["exam_date"] = spec["exam_date"]
            if (match.get("exam_time") or "")[:5] != spec["exam_time"]:
                patch["exam_time"] = spec["exam_time"]
            if (match.get("priority") or "") != spec["priority"]:
                patch["priority"] = spec["priority"]
            if float(match.get("target_hours") or 0) != spec["target_hours"]:
                patch["target_hours"] = spec["target_hours"]
            if patch and client:
                try:
                    client.table("exam_subjects").update(patch).eq("id", match["id"]).eq("user_id", uid).execute()
                except Exception:
                    pass
            elif patch:
                exam_db.update_subject(match["id"], patch)

        if match and match.get("id"):
            ex_key = str(match["id"])
            desired_meta = {
                "end_time": spec["end_time"],
                "time_label": spec["time_label"],
                "display_title": spec["subject_code"],
                "priority_tier": "Top Priority (6 Units)" if spec["num_units"] == 6 else (
                    "Pre-Exam Priority" if spec["exam_date"] <= "2026-12-09" else "Secondary Priority (3 Units)"
                ),
            }
            if exam_meta.get(ex_key) != desired_meta:
                exam_meta[ex_key] = desired_meta
                dirty_meta = True

    if dirty_meta:
        settings_db.save_preferences({"sem5_exam_meta": exam_meta}, user_id=uid)

    return created_or_aligned


def ensure_semester_v_plan(user_id: Optional[str] = None, force: bool = False) -> Dict[str, Any]:
    """
    Idempotently seeds the 8 Winter 2026 Semester V exams and all 42 study/revision/exam tasks.
    - Preserves all existing personal tasks and user modifications/completions.
    - Uses deterministic plan_key + uuid5 IDs + preferences marker so duplicates are never created.
    - Enforces no new syllabus tasks after Dec 18 and no lab preparation tasks during Dec 14-18.
    """
    uid = get_effective_user_id(user_id)
    now_ts = time.time()
    if not force and (now_ts - _SEED_CACHE.get(uid, 0)) < 180:
        return {"status": "cached", "created_tasks": 0, "aligned_exams": 0}

    _SEED_CACHE[uid] = now_ts
    prefs = settings_db.get_preferences(uid)
    already_seeded = (prefs.get("sem5_seed_version") == SEM5_SEED_VERSION)

    aligned_exams = _sync_exams_idempotent(uid)

    existing_tasks = db.get_tasks()
    existing_by_key = {
        (t.get("plan_key") or "").strip(): t
        for t in existing_tasks
        if (t.get("plan_key") or "").strip()
    }
    existing_title_date = {
        ((t.get("title") or "").strip().lower(), (t.get("task_date") or "")[:10]): t
        for t in existing_tasks
    }

    # If user previously completed seeding and already has tasks, only insert missing on force or first run
    missing_rows: List[Dict[str, Any]] = []
    if not already_seeded or force or len(existing_by_key) == 0:
        now_iso = db.ist_now_iso()
        for spec in SEMESTER_V_TASKS:
            pkey = spec["plan_key"]
            if pkey in existing_by_key:
                continue
            td_pair = (spec["title"].strip().lower(), spec["task_date"])
            if td_pair in existing_title_date:
                continue

            tid = _deterministic_task_id(uid, pkey)
            end_time = db._compute_end_time(spec["start_time"], spec["estimated_minutes"])
            task_obj = {
                "id": tid,
                "user_id": uid,
                "title": spec["title"],
                "description": spec["description"],
                "task_date": spec["task_date"],
                "due_date": spec["task_date"],
                "start_time": spec["start_time"],
                "end_time": end_time,
                "estimated_minutes": spec["estimated_minutes"],
                "priority": spec["priority"],
                "category": spec["category"],
                "subject": spec["subject"],
                "unit_number": spec["unit_number"],
                "task_type": spec["task_type"],
                "task_status": "Pending",
                "status": "pending",
                "completed": False,
                "completed_at": None,
                "is_focus": False,
                "is_recurring": False,
                "recurrence_rule": None,
                "notes": spec["notes"],
                "checklist": spec["checklist"],
                "plan_key": pkey,
                "position": 0,
                "created_at": now_iso,
                "updated_at": now_iso,
            }
            missing_rows.append(task_obj)

    created_count = 0
    if missing_rows:
        client = get_supabase_client()
        if client:
            supa_batch = [db._to_supabase_task(t) for t in missing_rows]
            try:
                client.table("tasks").upsert(supa_batch).execute()
                created_count = len(supa_batch)
            except Exception as exc:
                logger.warning(f"Batch Supabase upsert failed, falling back individually: {exc}")
                for row in supa_batch:
                    try:
                        client.table("tasks").upsert(row).execute()
                        created_count += 1
                    except Exception:
                        pass
        else:
            created_count = len(missing_rows)

        for t in missing_rows:
            db._cache_task_sqlite(t)

    if not already_seeded:
        settings_db.save_preferences({"sem5_seed_version": SEM5_SEED_VERSION}, user_id=uid)

    return {
        "status": "synced",
        "created_tasks": created_count,
        "aligned_exams": aligned_exams,
        "total_plan_tasks": len(SEMESTER_V_TASKS),
    }


def _canonical_subject(raw_subj: str, title: str = "") -> str:
    s = (raw_subj or "").strip().lower()
    t = (title or "").strip().lower()
    joined = f"{s} {t}"
    if "robotics" in joined or s in ("oe", "open elective") or t.startswith("oe "):
        return "Industrial Robotics & Automation (OE)"
    if "artificial intelligence" in joined or "foundation of ai" in joined or s == "fai":
        return "Foundation of Artificial Intelligence"
    if "dbms" in joined or "database" in joined:
        return "DBMS"
    if "compiler" in joined or s == "cd" or t.startswith("cd "):
        return "Compiler Design (CD)"
    if "cao" in joined or "computer architecture" in joined:
        return "Computer Architecture & Organization (CAO)"
    if "dss" in joined or "data science" in joined or "decision support" in joined:
        return "Data Science and Statistics (DSS)"
    if "microprocessor" in joined or s in ("mdm 3", "mdm3"):
        return "Introduction to Microprocessors"
    if "microcontroller" in joined or s in ("mdm 4", "mdm4"):
        return "Microcontroller Applications"
    return (raw_subj or "").strip() or "All Subjects"


def get_semester_prep_progress(user_id: Optional[str] = None) -> Dict[str, Any]:
    """Computes live Semester V Preparation Progress from Supabase tasks & exam records (Asia/Kolkata)."""
    uid = get_effective_user_id(user_id)
    ensure_semester_v_plan(user_id=uid)

    today_dt = db.ist_today()
    today_str = today_dt.isoformat()
    all_tasks = db.get_tasks()
    exams = exam_db.get_subjects()

    # Semester study/revision/exam tasks
    sem_tasks = [
        t for t in all_tasks
        if (t.get("plan_key") or "").startswith("sem5_")
        or (t.get("task_type") or "").lower() in ("study", "revision", "exam")
    ]

    total_tasks = len(sem_tasks)
    completed_tasks = sum(1 for t in sem_tasks if t.get("completed"))
    in_progress_tasks = sum(
        1 for t in sem_tasks
        if not t.get("completed") and (t.get("task_status") or "").lower() == "in progress"
    )
    pending_tasks = sum(1 for t in sem_tasks if not t.get("completed"))
    overdue_tasks = sum(
        1 for t in sem_tasks
        if not t.get("completed") and (t.get("task_date") or "")[:10] < today_str
    )

    # Syllabus tasks = Dec 5 – Dec 18 syllabus completion tasks
    syllabus_tasks = [
        t for t in sem_tasks
        if (t.get("task_type") or "") == "study" and (t.get("task_date") or "") <= "2026-12-18"
    ]
    syllabus_done = sum(1 for t in syllabus_tasks if t.get("completed"))
    syllabus_pct = round((syllabus_done / len(syllabus_tasks)) * 100, 1) if syllabus_tasks else (
        round((completed_tasks / total_tasks) * 100, 1) if total_tasks else 0.0
    )

    # Today's study targets (IST)
    today_targets = [
        t for t in all_tasks
        if (t.get("task_date") or "")[:10] == today_str
        and ((t.get("task_type") or "") in ("study", "revision", "exam") or (t.get("plan_key") or "").startswith("sem5_"))
    ]

    # Next upcoming exam
    upcoming_exams = [ex for ex in exams if (ex.get("days_left") if ex.get("days_left") is not None else -1) >= 0]
    upcoming_exams.sort(key=lambda e: (e.get("exam_date") or "9999-12-31", e.get("exam_time") or "23:59"))
    next_exam = upcoming_exams[0] if upcoming_exams else None

    # Subject-wise completion (exam units + study/revision task progress + planned study minutes)
    subject_breakdown: List[Dict[str, Any]] = []
    for spec in SEMESTER_V_EXAMS:
        canon = _canonical_subject(spec["subject_code"], spec["subject_name"])
        matched_exam = next(
            (ex for ex in exams if _canonical_subject(ex.get("subject_code") or "", ex.get("subject_name") or "") == canon),
            None,
        )
        subj_tasks = [
            t for t in sem_tasks
            if _canonical_subject(t.get("subject") or "", t.get("title") or "") == canon
        ]
        st_total = len(subj_tasks)
        st_done = sum(1 for t in subj_tasks if t.get("completed"))
        planned_mins = sum(int(t.get("estimated_minutes") or 60) for t in subj_tasks)

        units = (matched_exam or {}).get("units") or []
        total_units = len(units) if units else spec["num_units"]
        done_unit_nums = set()
        for idx_u, u in enumerate(units, start=1):
            if u.get("reading_done") or u.get("completed"):
                m_u = re.search(r"(\d+)", str(u.get("unit_name") or ""))
                done_unit_nums.add(int(m_u.group(1)) if m_u else idx_u)
        for st in subj_tasks:
            if not st.get("completed") or (st.get("task_type") or "") == "exam":
                continue
            un_txt = str(st.get("unit_number") or st.get("title") or "").lower()
            if "all" in un_txt or "full" in un_txt:
                for n_u in range(1, total_units + 1):
                    done_unit_nums.add(n_u)
            else:
                rng = re.search(r"(\d+)\s*[–-]\s*(\d+)", un_txt)
                if rng:
                    a, b = int(rng.group(1)), int(rng.group(2))
                    for n_u in range(min(a, b), min(total_units, max(a, b)) + 1):
                        done_unit_nums.add(n_u)
                else:
                    for n_str in re.findall(r"unit\s*(\d+)", un_txt):
                        n_u = int(n_str)
                        if 1 <= n_u <= total_units:
                            done_unit_nums.add(n_u)

        completed_units = min(total_units, len(done_unit_nums))
        unit_pct = (
            round((completed_units / total_units) * 100, 1)
            if total_units > 0 and completed_units > 0
            else (round((st_done / st_total) * 100, 1) if st_total > 0 else 0.0)
        )

        try:
            from datetime import datetime
            edate = datetime.strptime(spec["exam_date"], "%Y-%m-%d").date()
            days_left = (edate - today_dt).days
        except Exception:
            days_left = matched_exam.get("days_left", 0) if matched_exam else 0

        tier = (
            "Top Priority • 6 Units"
            if spec["num_units"] == 6
            else ("Pre-Exam Priority" if spec["exam_date"] <= "2026-12-09" else "Secondary • 3 Units")
        )
        subject_breakdown.append({
            "subject": canon,
            "short_name": spec["subject_name"],
            "exam_id": matched_exam.get("id") if matched_exam else None,
            "exam_date": spec["exam_date"],
            "time_label": spec["time_label"],
            "days_left": days_left,
            "priority": spec["priority"],
            "priority_tier": tier,
            "color": spec["color"],
            "total_units": total_units,
            "completed_units": completed_units,
            "tasks_total": st_total,
            "tasks_completed": st_done,
            "planned_hours": round(planned_mins / 60.0, 1),
            "completion_pct": unit_pct,
        })

    return {
        "today_date": today_str,
        "timezone": "Asia/Kolkata",
        "total_study_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "in_progress_tasks": in_progress_tasks,
        "pending_tasks": pending_tasks,
        "overdue_tasks": overdue_tasks,
        "syllabus_tasks_total": len(syllabus_tasks),
        "syllabus_tasks_completed": syllabus_done,
        "syllabus_completion_pct": syllabus_pct,
        "overall_completion_pct": round((completed_tasks / total_tasks) * 100, 1) if total_tasks else 0.0,
        "next_exam": next_exam,
        "days_remaining_next_exam": next_exam.get("days_left") if next_exam else None,
        "today_targets": today_targets,
        "subject_breakdown": subject_breakdown,
        "exams_count": len(exams),
        "practical_period": PRACTICAL_PERIOD,
    }
