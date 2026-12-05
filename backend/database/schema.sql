-- ==============================================================================
-- TaskFlow Database Schema (Supabase PostgreSQL)
-- Daily Productivity, Todo Tracker & Study Mode
-- ==============================================================================

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- 1. Tasks Table
CREATE TABLE IF NOT EXISTS public.tasks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID,
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    task_date DATE NOT NULL DEFAULT CURRENT_DATE,
    due_date DATE,
    start_time TIME,
    end_time TIME,
    priority TEXT DEFAULT 'Medium' CHECK (priority IN ('Low', 'Medium', 'High', 'Urgent')),
    category TEXT DEFAULT 'Personal',
    status TEXT DEFAULT 'pending' CHECK (status IN ('pending', 'completed', 'archived')),
    completed BOOLEAN DEFAULT FALSE,
    completed_at TIMESTAMPTZ,
    is_focus BOOLEAN DEFAULT FALSE,
    is_recurring BOOLEAN DEFAULT FALSE,
    recurrence_rule TEXT,
    notes TEXT DEFAULT '',
    position INT DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 2. Categories Table
CREATE TABLE IF NOT EXISTS public.categories (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name TEXT NOT NULL UNIQUE,
    icon TEXT DEFAULT 'folder',
    color TEXT DEFAULT '#3b82f6',
    is_default BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 3. Daily Productivity Logs
CREATE TABLE IF NOT EXISTS public.daily_productivity (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    log_date DATE NOT NULL UNIQUE,
    total_tasks INT DEFAULT 0,
    completed_tasks INT DEFAULT 0,
    completion_rate NUMERIC(5,2) DEFAULT 0.0,
    productivity_score NUMERIC(5,2) DEFAULT 0.0,
    streak_count INT DEFAULT 0,
    notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 4. Subjects Table (Study Mode)
CREATE TABLE IF NOT EXISTS public.subjects (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID,
    name TEXT NOT NULL UNIQUE,
    icon TEXT DEFAULT 'book',
    color TEXT DEFAULT '#6366f1',
    description TEXT DEFAULT '',
    target_weekly_hours NUMERIC(5,2) DEFAULT 8.0,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 5. Study Sessions Table (Study Mode)
CREATE TABLE IF NOT EXISTS public.study_sessions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID,
    subject_id UUID REFERENCES public.subjects(id) ON DELETE SET NULL,
    task_id UUID REFERENCES public.tasks(id) ON DELETE SET NULL,
    start_time TIMESTAMPTZ NOT NULL,
    end_time TIMESTAMPTZ NOT NULL,
    duration_minutes INTEGER NOT NULL,
    session_type TEXT DEFAULT 'pomodoro' CHECK (session_type IN ('pomodoro', 'custom', 'stopwatch')),
    notes TEXT DEFAULT '',
    completed BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 6. Study Goals Table (Study Mode)
CREATE TABLE IF NOT EXISTS public.study_goals (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID,
    subject_id UUID REFERENCES public.subjects(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    target_value NUMERIC(10,2) NOT NULL DEFAULT 100.0,
    current_value NUMERIC(10,2) NOT NULL DEFAULT 0.0,
    unit TEXT DEFAULT 'Chapters',
    deadline DATE,
    status TEXT DEFAULT 'in_progress' CHECK (status IN ('in_progress', 'completed', 'paused')),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Initial Seed Categories
INSERT INTO public.categories (name, icon, color, is_default)
VALUES 
    ('Study', 'book-open', '#8b5cf6', true),
    ('Coding', 'code', '#3b82f6', true),
    ('College', 'graduation-cap', '#ec4899', true),
    ('Project', 'briefcase', '#10b981', true),
    ('Gym', 'dumbbell', '#f59e0b', true),
    ('Personal', 'user', '#6366f1', true),
    ('Other', 'tag', '#64748b', true)
ON CONFLICT (name) DO NOTHING;

-- Initial Seed Subjects
INSERT INTO public.subjects (name, icon, color, description, target_weekly_hours)
VALUES
    ('Java', 'code', '#f59e0b', 'Core Java, Collections, Multithreading & Spring', 8.0),
    ('DSA', 'network-wired', '#ef4444', 'Data Structures & Algorithms in Java / C++', 10.0),
    ('Operating Systems', 'microchip', '#3b82f6', 'Processes, Memory Management & Synchronization', 6.0),
    ('DBMS', 'database', '#10b981', 'Relational Models, SQL, Normalization & Indexing', 6.0),
    ('Computer Networks', 'wifi', '#8b5cf6', 'OSI model, TCP/IP, Routing & Protocols', 5.0),
    ('Automata', 'diagram-project', '#ec4899', 'Theory of Computation, DFA, NFA, Turing Machines', 5.0),
    ('Web Development', 'globe', '#0ea5e9', 'Full-stack development with Next.js, APIs & CSS', 8.0),
    ('Mathematics', 'calculator', '#14b8a6', 'Discrete math, Linear algebra & Probability', 6.0),
    ('College Projects', 'folder-tree', '#6366f1', 'Capstone & Semester Software Engineering Projects', 6.0)
ON CONFLICT (name) DO NOTHING;

-- 7. Habits Table (Productivity)
CREATE TABLE IF NOT EXISTS public.habits (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID,
    title TEXT NOT NULL,
    category TEXT DEFAULT 'Personal',
    target_per_week INT DEFAULT 7,
    icon TEXT DEFAULT 'fa-check-double',
    color TEXT DEFAULT '#6C63FF',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 8. Habit Logs Table (Productivity)
CREATE TABLE IF NOT EXISTS public.habit_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    habit_id UUID NOT NULL REFERENCES public.habits(id) ON DELETE CASCADE,
    log_date DATE NOT NULL,
    completed BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(habit_id, log_date)
);

-- 9. Notes Table (Productivity)
CREATE TABLE IF NOT EXISTS public.notes (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID,
    title TEXT NOT NULL,
    content TEXT DEFAULT '',
    category TEXT DEFAULT 'General',
    is_pinned BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 10. User Goals Table (Productivity)
CREATE TABLE IF NOT EXISTS public.user_goals (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID,
    title TEXT NOT NULL,
    timeframe TEXT DEFAULT 'Weekly',
    category TEXT DEFAULT 'Personal',
    target_value NUMERIC(10,2) DEFAULT 100.0,
    current_value NUMERIC(10,2) DEFAULT 0.0,
    unit TEXT DEFAULT '%',
    deadline DATE,
    completed BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 11. Exam Subjects Table (Exam Prep)
CREATE TABLE IF NOT EXISTS public.exam_subjects (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID,
    subject_name TEXT NOT NULL,
    subject_code TEXT DEFAULT '',
    exam_date DATE NOT NULL,
    exam_time TEXT DEFAULT '10:00',
    priority TEXT DEFAULT 'High',
    target_hours NUMERIC(5,2) DEFAULT 15.0,
    studied_hours NUMERIC(5,2) DEFAULT 0.0,
    cheat_sheet TEXT DEFAULT '',
    color TEXT DEFAULT '#8B5CF6',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 12. Exam Units Table (Exam Prep)
CREATE TABLE IF NOT EXISTS public.exam_units (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    subject_id UUID NOT NULL REFERENCES public.exam_subjects(id) ON DELETE CASCADE,
    unit_name TEXT NOT NULL,
    planned_date DATE,
    reading_done BOOLEAN DEFAULT FALSE,
    revision_done BOOLEAN DEFAULT FALSE,
    pyq_done BOOLEAN DEFAULT FALSE,
    completed BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 13. Exam Study Logs Table (Exam Prep)
CREATE TABLE IF NOT EXISTS public.exam_study_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID,
    subject_id UUID REFERENCES public.exam_subjects(id) ON DELETE CASCADE,
    log_date DATE NOT NULL,
    hours NUMERIC(5,2) NOT NULL,
    notes TEXT DEFAULT '',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 14. Exam PYQs Table (Exam Prep)
CREATE TABLE IF NOT EXISTS public.exam_pyqs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    subject_id UUID NOT NULL REFERENCES public.exam_subjects(id) ON DELETE CASCADE,
    paper_label TEXT NOT NULL,
    solved BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 15. LeetCode Problems Table (DSA Tracker)
CREATE TABLE IF NOT EXISTS public.leetcode_problems (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID,
    problem_name TEXT NOT NULL,
    leetcode_url TEXT,
    difficulty TEXT NOT NULL CHECK (difficulty IN ('Easy', 'Medium', 'Hard')),
    topic TEXT NOT NULL,
    language TEXT NOT NULL,
    notes TEXT DEFAULT '',
    solved_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 16. LeetCode Goals Table (DSA Tracker)
CREATE TABLE IF NOT EXISTS public.leetcode_goals (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID,
    title TEXT NOT NULL,
    target_count INT DEFAULT 1,
    current_count INT DEFAULT 0,
    completed BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 17. LeetCode User Settings Table (DSA Tracker)
CREATE TABLE IF NOT EXISTS public.leetcode_user_settings (
    user_id UUID PRIMARY KEY,
    daily_goal INT DEFAULT 3,
    total_target INT DEFAULT 500,
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 18. User Preferences Table (Settings)
CREATE TABLE IF NOT EXISTS public.user_preferences (
    user_id UUID PRIMARY KEY,
    preferences_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Enable Row-Level Security (RLS) with safe policies
-- Note: Backend uses SUPABASE_SERVICE_ROLE_KEY which bypasses RLS automatically.
ALTER TABLE public.tasks ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.daily_productivity ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.subjects ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.study_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.study_goals ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.habits ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.habit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.notes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_goals ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.exam_subjects ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.exam_units ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.exam_study_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.exam_pyqs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.leetcode_problems ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.leetcode_goals ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.leetcode_user_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_preferences ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users manage own tasks" ON public.tasks;
CREATE POLICY "Users manage own tasks" ON public.tasks
    FOR ALL TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Authenticated users read categories" ON public.categories;
CREATE POLICY "Authenticated users read categories" ON public.categories
    FOR SELECT TO authenticated
    USING (true);

DROP POLICY IF EXISTS "Authenticated users manage daily_productivity" ON public.daily_productivity;
CREATE POLICY "Authenticated users manage daily_productivity" ON public.daily_productivity
    FOR ALL TO authenticated
    USING (true)
    WITH CHECK (true);

DROP POLICY IF EXISTS "Users read subjects" ON public.subjects;
CREATE POLICY "Users read subjects" ON public.subjects
    FOR SELECT TO authenticated
    USING (user_id IS NULL OR auth.uid() = user_id);

DROP POLICY IF EXISTS "Users manage own subjects" ON public.subjects;
CREATE POLICY "Users manage own subjects" ON public.subjects
    FOR ALL TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users manage own study_sessions" ON public.study_sessions;
CREATE POLICY "Users manage own study_sessions" ON public.study_sessions
    FOR ALL TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users manage own study_goals" ON public.study_goals;
CREATE POLICY "Users manage own study_goals" ON public.study_goals
    FOR ALL TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users manage own habits" ON public.habits;
CREATE POLICY "Users manage own habits" ON public.habits
    FOR ALL TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users manage own habit_logs" ON public.habit_logs;
CREATE POLICY "Users manage own habit_logs" ON public.habit_logs
    FOR ALL TO authenticated
    USING (EXISTS (SELECT 1 FROM public.habits h WHERE h.id = habit_id AND h.user_id = auth.uid()))
    WITH CHECK (EXISTS (SELECT 1 FROM public.habits h WHERE h.id = habit_id AND h.user_id = auth.uid()));

DROP POLICY IF EXISTS "Users manage own notes" ON public.notes;
CREATE POLICY "Users manage own notes" ON public.notes
    FOR ALL TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users manage own user_goals" ON public.user_goals;
CREATE POLICY "Users manage own user_goals" ON public.user_goals
    FOR ALL TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users manage own exam_subjects" ON public.exam_subjects;
CREATE POLICY "Users manage own exam_subjects" ON public.exam_subjects
    FOR ALL TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users manage own exam_units" ON public.exam_units;
CREATE POLICY "Users manage own exam_units" ON public.exam_units
    FOR ALL TO authenticated
    USING (EXISTS (SELECT 1 FROM public.exam_subjects s WHERE s.id = subject_id AND s.user_id = auth.uid()))
    WITH CHECK (EXISTS (SELECT 1 FROM public.exam_subjects s WHERE s.id = subject_id AND s.user_id = auth.uid()));

DROP POLICY IF EXISTS "Users manage own exam_study_logs" ON public.exam_study_logs;
CREATE POLICY "Users manage own exam_study_logs" ON public.exam_study_logs
    FOR ALL TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users manage own exam_pyqs" ON public.exam_pyqs;
CREATE POLICY "Users manage own exam_pyqs" ON public.exam_pyqs
    FOR ALL TO authenticated
    USING (EXISTS (SELECT 1 FROM public.exam_subjects s WHERE s.id = subject_id AND s.user_id = auth.uid()))
    WITH CHECK (EXISTS (SELECT 1 FROM public.exam_subjects s WHERE s.id = subject_id AND s.user_id = auth.uid()));

DROP POLICY IF EXISTS "Users manage own leetcode_problems" ON public.leetcode_problems;
CREATE POLICY "Users manage own leetcode_problems" ON public.leetcode_problems
    FOR ALL TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users manage own leetcode_goals" ON public.leetcode_goals;
CREATE POLICY "Users manage own leetcode_goals" ON public.leetcode_goals
    FOR ALL TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users manage own leetcode_user_settings" ON public.leetcode_user_settings;
CREATE POLICY "Users manage own leetcode_user_settings" ON public.leetcode_user_settings
    FOR ALL TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users manage own user_preferences" ON public.user_preferences;
CREATE POLICY "Users manage own user_preferences" ON public.user_preferences
    FOR ALL TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

-- ==========================================
-- SUPABASE REALTIME PUBLICATION (Phase 1)
-- ==========================================
ALTER TABLE public.tasks REPLICA IDENTITY FULL;
ALTER TABLE public.exam_subjects REPLICA IDENTITY FULL;
ALTER TABLE public.study_sessions REPLICA IDENTITY FULL;
ALTER TABLE public.user_preferences REPLICA IDENTITY FULL;

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_publication_tables WHERE pubname = 'supabase_realtime' AND schemaname = 'public' AND tablename = 'tasks') THEN
    ALTER PUBLICATION supabase_realtime ADD TABLE public.tasks;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_publication_tables WHERE pubname = 'supabase_realtime' AND schemaname = 'public' AND tablename = 'exam_subjects') THEN
    ALTER PUBLICATION supabase_realtime ADD TABLE public.exam_subjects;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_publication_tables WHERE pubname = 'supabase_realtime' AND schemaname = 'public' AND tablename = 'study_sessions') THEN
    ALTER PUBLICATION supabase_realtime ADD TABLE public.study_sessions;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_publication_tables WHERE pubname = 'supabase_realtime' AND schemaname = 'public' AND tablename = 'user_preferences') THEN
    ALTER PUBLICATION supabase_realtime ADD TABLE public.user_preferences;
  END IF;
END $$;

-- ==========================================
-- PHASE 3: DEDICATED STUDY PLANNER TABLES
-- ==========================================
CREATE TABLE IF NOT EXISTS public.study_topics (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    subject_name TEXT NOT NULL,
    unit_name TEXT DEFAULT 'Unit 1',
    chapter_title TEXT NOT NULL,
    difficulty TEXT DEFAULT 'Medium',
    status TEXT DEFAULT 'Not Started',
    notes TEXT DEFAULT '',
    important_questions TEXT DEFAULT '',
    learned_date TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(user_id, subject_name, unit_name, chapter_title)
);

CREATE TABLE IF NOT EXISTS public.study_revisions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    topic_id UUID NOT NULL REFERENCES public.study_topics(id) ON DELETE CASCADE,
    subject_name TEXT NOT NULL,
    chapter_title TEXT NOT NULL,
    revision_number INTEGER NOT NULL,
    label TEXT NOT NULL,
    due_date TEXT NOT NULL,
    status TEXT DEFAULT 'Pending',
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(topic_id, revision_number)
);

CREATE TABLE IF NOT EXISTS public.study_plans (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    subject_name TEXT NOT NULL,
    unit_name TEXT DEFAULT '',
    chapter_title TEXT NOT NULL,
    planned_date TEXT NOT NULL,
    planned_time TEXT DEFAULT '16:00',
    target_minutes INTEGER DEFAULT 60,
    actual_minutes INTEGER DEFAULT 0,
    notes TEXT DEFAULT '',
    completed BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.mock_tests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    subject_name TEXT NOT NULL,
    unit_name TEXT DEFAULT '',
    test_date TEXT NOT NULL,
    total_marks NUMERIC NOT NULL,
    obtained_marks NUMERIC NOT NULL,
    mistakes TEXT DEFAULT '',
    weak_topics TEXT DEFAULT '',
    improvement_notes TEXT DEFAULT '',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_study_topics_user_subject ON public.study_topics(user_id, subject_name);
CREATE INDEX IF NOT EXISTS idx_study_revisions_user_due ON public.study_revisions(user_id, due_date);
CREATE INDEX IF NOT EXISTS idx_study_plans_user_date ON public.study_plans(user_id, planned_date);
CREATE INDEX IF NOT EXISTS idx_mock_tests_user_date ON public.mock_tests(user_id, test_date);

ALTER TABLE public.study_topics ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.study_revisions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.study_plans ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.mock_tests ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users manage own study_topics" ON public.study_topics;
CREATE POLICY "Users manage own study_topics" ON public.study_topics
    FOR ALL TO authenticated USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users manage own study_revisions" ON public.study_revisions;
CREATE POLICY "Users manage own study_revisions" ON public.study_revisions
    FOR ALL TO authenticated USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users manage own study_plans" ON public.study_plans;
CREATE POLICY "Users manage own study_plans" ON public.study_plans
    FOR ALL TO authenticated USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users manage own mock_tests" ON public.mock_tests;
CREATE POLICY "Users manage own mock_tests" ON public.mock_tests
    FOR ALL TO authenticated USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- =============================================================================
-- PHASE 4: MDM 3 & MDM 4 SUBJECT LINKING
-- =============================================================================
ALTER TABLE public.exam_subjects
    ADD COLUMN IF NOT EXISTS linked_syllabus_subject TEXT DEFAULT '';

-- =============================================================================
-- COMPLETE PERSONAL STUDY PLANNER: COURSE LECTURES, PRACTICALS & REVISION NOTES
-- =============================================================================
ALTER TABLE public.study_revisions
    ADD COLUMN IF NOT EXISTS notes TEXT DEFAULT '';

CREATE TABLE IF NOT EXISTS public.course_lectures (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    course_name TEXT NOT NULL DEFAULT 'Web Development Course',
    lecture_number INTEGER NOT NULL,
    title TEXT NOT NULL,
    planned_date TEXT,
    status TEXT NOT NULL DEFAULT 'Pending',
    actual_duration_minutes INTEGER NOT NULL DEFAULT 0,
    coding_practice_done INTEGER NOT NULL DEFAULT 0,
    notes TEXT DEFAULT '',
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id, course_name, lecture_number)
);

CREATE TABLE IF NOT EXISTS public.practical_exams (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    subject_name TEXT NOT NULL,
    exam_date TEXT NOT NULL,
    exam_time TEXT DEFAULT '10:00',
    notes TEXT DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.practical_experiments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    practical_exam_id UUID REFERENCES public.practical_exams(id) ON DELETE SET NULL,
    subject_name TEXT NOT NULL,
    experiment_number TEXT NOT NULL DEFAULT '1',
    experiment_name TEXT NOT NULL,
    aim TEXT DEFAULT '',
    requirements TEXT DEFAULT '',
    theory TEXT DEFAULT '',
    algorithm TEXT DEFAULT '',
    program_code TEXT DEFAULT '',
    expected_output TEXT DEFAULT '',
    result_text TEXT DEFAULT '',
    viva_questions TEXT DEFAULT '',
    exam_date TEXT,
    status TEXT NOT NULL DEFAULT 'Not Started',
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_course_lectures_user_num ON public.course_lectures(user_id, lecture_number);
CREATE INDEX IF NOT EXISTS idx_course_lectures_user_date ON public.course_lectures(user_id, planned_date);
CREATE INDEX IF NOT EXISTS idx_practical_exams_user_date ON public.practical_exams(user_id, exam_date);
CREATE INDEX IF NOT EXISTS idx_practical_experiments_user ON public.practical_experiments(user_id, subject_name);

ALTER TABLE public.course_lectures ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.practical_exams ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.practical_experiments ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users manage own course_lectures" ON public.course_lectures;
CREATE POLICY "Users manage own course_lectures" ON public.course_lectures
    FOR ALL TO authenticated USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users manage own practical_exams" ON public.practical_exams;
CREATE POLICY "Users manage own practical_exams" ON public.practical_exams
    FOR ALL TO authenticated USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users manage own practical_experiments" ON public.practical_experiments;
CREATE POLICY "Users manage own practical_experiments" ON public.practical_experiments
    FOR ALL TO authenticated USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

DO $$
DECLARE
    tbl TEXT;
BEGIN
    FOREACH tbl IN ARRAY ARRAY['course_lectures','practical_exams','practical_experiments','study_topics','study_revisions','study_plans','mock_tests']
    LOOP
        IF NOT EXISTS (
            SELECT 1 FROM pg_publication_tables
            WHERE pubname = 'supabase_realtime' AND schemaname = 'public' AND tablename = tbl
        ) THEN
            EXECUTE format('ALTER PUBLICATION supabase_realtime ADD TABLE public.%I', tbl);
        END IF;
    END LOOP;
END $$;

-- =============================================================================
-- SEMESTER V WINTER 2026 EXAM PREP METADATA & RLS PARITY
-- =============================================================================
ALTER TABLE public.tasks
    ADD COLUMN IF NOT EXISTS subject TEXT DEFAULT '',
    ADD COLUMN IF NOT EXISTS unit_number TEXT DEFAULT '',
    ADD COLUMN IF NOT EXISTS duration_minutes INTEGER DEFAULT 60,
    ADD COLUMN IF NOT EXISTS end_time TIME,
    ADD COLUMN IF NOT EXISTS category TEXT DEFAULT 'Personal',
    ADD COLUMN IF NOT EXISTS notes TEXT DEFAULT '',
    ADD COLUMN IF NOT EXISTS checklist JSONB DEFAULT '[]'::jsonb,
    ADD COLUMN IF NOT EXISTS task_kind TEXT DEFAULT 'personal',
    ADD COLUMN IF NOT EXISTS plan_key TEXT DEFAULT '',
    ADD COLUMN IF NOT EXISTS is_focus BOOLEAN DEFAULT FALSE;

ALTER TABLE public.exam_subjects
    ADD COLUMN IF NOT EXISTS end_time TEXT DEFAULT '',
    ADD COLUMN IF NOT EXISTS exam_time_label TEXT DEFAULT '';

CREATE INDEX IF NOT EXISTS idx_tasks_user_due ON public.tasks(user_id, due_date);
CREATE INDEX IF NOT EXISTS idx_tasks_plan_key ON public.tasks(user_id, plan_key);

ALTER TABLE public.tasks ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS "Users manage own tasks" ON public.tasks;
CREATE POLICY "Users manage own tasks" ON public.tasks
    FOR ALL TO authenticated USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- =============================================================================
-- MY COURSES MODULE: COURSES, TIMESTAMPS, SCHEDULE, NOTES, REVISIONS, HISTORY
-- =============================================================================
CREATE TABLE IF NOT EXISTS public.courses (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    instructor TEXT DEFAULT '',
    platform TEXT DEFAULT 'YouTube',
    description TEXT DEFAULT '',
    course_url TEXT DEFAULT '',
    thumbnail_url TEXT DEFAULT '',
    total_lectures INTEGER NOT NULL DEFAULT 0,
    avg_lecture_minutes INTEGER NOT NULL DEFAULT 75,
    start_date TEXT,
    target_date TEXT,
    priority TEXT NOT NULL DEFAULT 'High',
    status TEXT NOT NULL DEFAULT 'In Progress',
    last_lecture_id UUID,
    last_watched_timestamp TEXT DEFAULT '',
    last_accessed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id, name)
);

ALTER TABLE public.course_lectures
    ADD COLUMN IF NOT EXISTS course_id UUID REFERENCES public.courses(id) ON DELETE CASCADE,
    ADD COLUMN IF NOT EXISTS video_url TEXT DEFAULT '',
    ADD COLUMN IF NOT EXISTS start_timestamp TEXT DEFAULT '',
    ADD COLUMN IF NOT EXISTS end_timestamp TEXT DEFAULT '',
    ADD COLUMN IF NOT EXISTS total_duration_minutes INTEGER NOT NULL DEFAULT 75,
    ADD COLUMN IF NOT EXISTS estimated_minutes INTEGER NOT NULL DEFAULT 75,
    ADD COLUMN IF NOT EXISTS scheduled_start_time TEXT DEFAULT '',
    ADD COLUMN IF NOT EXISTS scheduled_end_time TEXT DEFAULT '',
    ADD COLUMN IF NOT EXISTS attachments TEXT DEFAULT '',
    ADD COLUMN IF NOT EXISTS difficulty TEXT DEFAULT 'Medium',
    ADD COLUMN IF NOT EXISTS last_watched_timestamp TEXT DEFAULT '',
    ADD COLUMN IF NOT EXISTS last_accessed_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS sort_order INTEGER NOT NULL DEFAULT 0;

CREATE TABLE IF NOT EXISTS public.lecture_timestamps (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    lecture_id UUID NOT NULL REFERENCES public.course_lectures(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    start_time TEXT NOT NULL,
    notes TEXT DEFAULT '',
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.course_schedule (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    course_id UUID NOT NULL REFERENCES public.courses(id) ON DELETE CASCADE,
    lecture_id UUID REFERENCES public.course_lectures(id) ON DELETE SET NULL,
    activity_type TEXT NOT NULL DEFAULT 'Lecture',
    title TEXT NOT NULL,
    scheduled_date TEXT NOT NULL,
    start_time TEXT DEFAULT '06:00',
    end_time TEXT DEFAULT '08:30',
    duration_minutes INTEGER NOT NULL DEFAULT 75,
    completed INTEGER NOT NULL DEFAULT 0,
    notes TEXT DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.course_notes (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    course_id UUID NOT NULL REFERENCES public.courses(id) ON DELETE CASCADE,
    lecture_id UUID REFERENCES public.course_lectures(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    content TEXT DEFAULT '',
    key_concepts TEXT DEFAULT '',
    coding_exercises TEXT DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.course_revisions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    course_id UUID NOT NULL REFERENCES public.courses(id) ON DELETE CASCADE,
    lecture_id UUID REFERENCES public.course_lectures(id) ON DELETE CASCADE,
    revision_date TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Pending',
    notes TEXT DEFAULT '',
    important_timestamps TEXT DEFAULT '',
    key_concepts TEXT DEFAULT '',
    coding_exercises TEXT DEFAULT '',
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.course_learning_history (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    course_id UUID NOT NULL REFERENCES public.courses(id) ON DELETE CASCADE,
    lecture_id UUID REFERENCES public.course_lectures(id) ON DELETE SET NULL,
    event_type TEXT NOT NULL DEFAULT 'lecture_accessed',
    duration_minutes INTEGER NOT NULL DEFAULT 0,
    watched_timestamp TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_course_sched_unique_lec_date
    ON public.course_schedule(user_id, lecture_id, scheduled_date)
    WHERE lecture_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_courses_user ON public.courses(user_id, status);
CREATE INDEX IF NOT EXISTS idx_lecture_timestamps_lec ON public.lecture_timestamps(user_id, lecture_id);
CREATE INDEX IF NOT EXISTS idx_course_schedule_user_date ON public.course_schedule(user_id, scheduled_date);
CREATE INDEX IF NOT EXISTS idx_course_revisions_user_date ON public.course_revisions(user_id, revision_date);
CREATE INDEX IF NOT EXISTS idx_course_history_user ON public.course_learning_history(user_id, created_at DESC);

ALTER TABLE public.courses ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.lecture_timestamps ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.course_schedule ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.course_notes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.course_revisions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.course_learning_history ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users manage own courses" ON public.courses;
CREATE POLICY "Users manage own courses" ON public.courses FOR ALL TO authenticated USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
DROP POLICY IF EXISTS "Users manage own lecture_timestamps" ON public.lecture_timestamps;
CREATE POLICY "Users manage own lecture_timestamps" ON public.lecture_timestamps FOR ALL TO authenticated USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
DROP POLICY IF EXISTS "Users manage own course_schedule" ON public.course_schedule;
CREATE POLICY "Users manage own course_schedule" ON public.course_schedule FOR ALL TO authenticated USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
DROP POLICY IF EXISTS "Users manage own course_notes" ON public.course_notes;
CREATE POLICY "Users manage own course_notes" ON public.course_notes FOR ALL TO authenticated USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
DROP POLICY IF EXISTS "Users manage own course_revisions" ON public.course_revisions;
CREATE POLICY "Users manage own course_revisions" ON public.course_revisions FOR ALL TO authenticated USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
DROP POLICY IF EXISTS "Users manage own course_learning_history" ON public.course_learning_history;
CREATE POLICY "Users manage own course_learning_history" ON public.course_learning_history FOR ALL TO authenticated USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- =============================================================================
-- SMART COURSE + SEMESTER SYLLABUS INTEGRATION
-- =============================================================================
CREATE TABLE IF NOT EXISTS public.course_syllabus_links (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    course_id UUID NOT NULL REFERENCES public.courses(id) ON DELETE CASCADE,
    lecture_id UUID NOT NULL REFERENCES public.course_lectures(id) ON DELETE CASCADE,
    topic_id UUID REFERENCES public.study_topics(id) ON DELETE SET NULL,
    subject_name TEXT NOT NULL DEFAULT 'DBMS',
    unit_name TEXT DEFAULT '',
    syllabus_topic_title TEXT NOT NULL,
    match_status TEXT NOT NULL DEFAULT 'Suggested',
    saved_minutes INTEGER NOT NULL DEFAULT 0,
    notes TEXT DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id, lecture_id, syllabus_topic_title)
);

ALTER TABLE public.course_syllabus_links ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS "Users manage own course_syllabus_links" ON public.course_syllabus_links;
CREATE POLICY "Users manage own course_syllabus_links" ON public.course_syllabus_links
    FOR ALL TO authenticated USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- =============================================================================
-- SMART DAILY PLANNER, TASK NOTIFICATIONS & DAILY REVIEW
-- =============================================================================
CREATE TABLE IF NOT EXISTS public.daily_plans (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    plan_date TEXT NOT NULL,
    title TEXT DEFAULT 'Today''s Plan',
    status TEXT NOT NULL DEFAULT 'Active',
    notes TEXT DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id, plan_date)
);

CREATE TABLE IF NOT EXISTS public.daily_plan_tasks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    daily_plan_id UUID NOT NULL REFERENCES public.daily_plans(id) ON DELETE CASCADE,
    source_task_id UUID REFERENCES public.tasks(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'Personal',
    priority TEXT NOT NULL DEFAULT 'Medium',
    estimated_minutes INTEGER NOT NULL DEFAULT 30,
    actual_minutes INTEGER NOT NULL DEFAULT 0,
    start_time TEXT DEFAULT '',
    deadline TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'Pending',
    skip_reason TEXT DEFAULT '',
    postpone_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.daily_reviews (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    review_date TEXT NOT NULL,
    completed_summary TEXT DEFAULT '',
    pending_summary TEXT DEFAULT '',
    biggest_achievement TEXT DEFAULT '',
    tomorrow_first_priority TEXT DEFAULT '',
    actual_study_hours REAL NOT NULL DEFAULT 0.0,
    total_planned_tasks INTEGER NOT NULL DEFAULT 0,
    completed_tasks INTEGER NOT NULL DEFAULT 0,
    completion_pct REAL NOT NULL DEFAULT 0.0,
    extra_completed_activities TEXT DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id, review_date)
);

CREATE TABLE IF NOT EXISTS public.user_notification_settings (
    user_id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    morning_planning_enabled BOOLEAN NOT NULL DEFAULT true,
    morning_planning_time TEXT NOT NULL DEFAULT '07:00',
    evening_review_enabled BOOLEAN NOT NULL DEFAULT true,
    evening_review_time TEXT NOT NULL DEFAULT '21:30',
    task_deadline_reminders BOOLEAN NOT NULL DEFAULT true,
    exam_reminders BOOLEAN NOT NULL DEFAULT true,
    course_lecture_reminders BOOLEAN NOT NULL DEFAULT true,
    revision_reminders BOOLEAN NOT NULL DEFAULT true,
    browser_push_enabled BOOLEAN NOT NULL DEFAULT false,
    timezone TEXT NOT NULL DEFAULT 'Asia/Kolkata',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.notifications (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    notif_key TEXT DEFAULT '',
    kind TEXT NOT NULL DEFAULT 'info',
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    action_url TEXT DEFAULT 'dashboard.html',
    is_read BOOLEAN NOT NULL DEFAULT false,
    scheduled_for TEXT DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE public.notifications
    ADD COLUMN IF NOT EXISTS notif_key TEXT DEFAULT '',
    ADD COLUMN IF NOT EXISTS kind TEXT NOT NULL DEFAULT 'info',
    ADD COLUMN IF NOT EXISTS action_url TEXT DEFAULT 'dashboard.html',
    ADD COLUMN IF NOT EXISTS scheduled_for TEXT DEFAULT '';

CREATE INDEX IF NOT EXISTS idx_daily_plans_user_date ON public.daily_plans(user_id, plan_date);
CREATE INDEX IF NOT EXISTS idx_daily_plan_tasks_plan ON public.daily_plan_tasks(user_id, daily_plan_id);
CREATE INDEX IF NOT EXISTS idx_daily_reviews_user_date ON public.daily_reviews(user_id, review_date DESC);
CREATE INDEX IF NOT EXISTS idx_notifications_user_created ON public.notifications(user_id, created_at DESC);

ALTER TABLE public.daily_plans ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.daily_plan_tasks ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.daily_reviews ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_notification_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.notifications ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users manage own daily_plans" ON public.daily_plans;
CREATE POLICY "Users manage own daily_plans" ON public.daily_plans FOR ALL TO authenticated USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
DROP POLICY IF EXISTS "Users manage own daily_plan_tasks" ON public.daily_plan_tasks;
CREATE POLICY "Users manage own daily_plan_tasks" ON public.daily_plan_tasks FOR ALL TO authenticated USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
DROP POLICY IF EXISTS "Users manage own daily_reviews" ON public.daily_reviews;
CREATE POLICY "Users manage own daily_reviews" ON public.daily_reviews FOR ALL TO authenticated USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
DROP POLICY IF EXISTS "Users manage own user_notification_settings" ON public.user_notification_settings;
CREATE POLICY "Users manage own user_notification_settings" ON public.user_notification_settings FOR ALL TO authenticated USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
DROP POLICY IF EXISTS "Users manage own notifications" ON public.notifications;
CREATE POLICY "Users manage own notifications" ON public.notifications FOR ALL TO authenticated USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- =============================================================================
-- WEEKLY REVIEW REPORTS
-- =============================================================================
CREATE TABLE IF NOT EXISTS public.weekly_reviews (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    week_start TEXT NOT NULL,
    week_end TEXT NOT NULL,
    tasks_completed INTEGER NOT NULL DEFAULT 0,
    tasks_missed INTEGER NOT NULL DEFAULT 0,
    study_hours REAL NOT NULL DEFAULT 0.0,
    lectures_completed INTEGER NOT NULL DEFAULT 0,
    focus_sessions INTEGER NOT NULL DEFAULT 0,
    habit_consistency_pct REAL NOT NULL DEFAULT 0.0,
    goals_achieved INTEGER NOT NULL DEFAULT 0,
    wins TEXT DEFAULT '',
    improvements TEXT DEFAULT '',
    next_week_focus TEXT DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id, week_start)
);

ALTER TABLE public.weekly_reviews ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS "Users manage own weekly_reviews" ON public.weekly_reviews;
CREATE POLICY "Users manage own weekly_reviews" ON public.weekly_reviews
    FOR ALL TO authenticated USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

DO $$
DECLARE
    tbl TEXT;
BEGIN
    FOREACH tbl IN ARRAY ARRAY['courses','lecture_timestamps','course_schedule','course_notes','course_revisions','course_learning_history']
    LOOP
        IF NOT EXISTS (
            SELECT 1 FROM pg_publication_tables
            WHERE pubname = 'supabase_realtime' AND schemaname = 'public' AND tablename = tbl
        ) THEN
            EXECUTE format('ALTER PUBLICATION supabase_realtime ADD TABLE public.%I', tbl);
        END IF;
    END LOOP;
END $$;

-- =============================================================================
-- SEMESTER V WINTER 2026 EXAM PREP METADATA & RLS PARITY
-- =============================================================================
ALTER TABLE public.tasks
    ADD COLUMN IF NOT EXISTS subject TEXT DEFAULT '',
    ADD COLUMN IF NOT EXISTS unit_number TEXT DEFAULT '',
    ADD COLUMN IF NOT EXISTS duration_minutes INTEGER DEFAULT 60,
    ADD COLUMN IF NOT EXISTS end_time TIME,
    ADD COLUMN IF NOT EXISTS category TEXT DEFAULT 'Personal',
    ADD COLUMN IF NOT EXISTS notes TEXT DEFAULT '',
    ADD COLUMN IF NOT EXISTS checklist JSONB DEFAULT '[]'::jsonb,
    ADD COLUMN IF NOT EXISTS task_kind TEXT DEFAULT 'personal',
    ADD COLUMN IF NOT EXISTS plan_key TEXT DEFAULT '',
    ADD COLUMN IF NOT EXISTS is_focus BOOLEAN DEFAULT FALSE;

ALTER TABLE public.exam_subjects
    ADD COLUMN IF NOT EXISTS end_time TEXT DEFAULT '',
    ADD COLUMN IF NOT EXISTS exam_time_label TEXT DEFAULT '';

CREATE INDEX IF NOT EXISTS idx_tasks_user_due ON public.tasks(user_id, due_date);
CREATE INDEX IF NOT EXISTS idx_tasks_plan_key ON public.tasks(user_id, plan_key);

ALTER TABLE public.tasks ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS "Users manage own tasks" ON public.tasks;
CREATE POLICY "Users manage own tasks" ON public.tasks
    FOR ALL TO authenticated USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- =============================================================================
-- SEMESTER V WINTER 2026 EXAM PREP & STUDY PLANNER EXTENSIONS
-- =============================================================================
ALTER TABLE public.tasks
    ADD COLUMN IF NOT EXISTS subject TEXT DEFAULT '',
    ADD COLUMN IF NOT EXISTS unit_number TEXT DEFAULT '',
    ADD COLUMN IF NOT EXISTS estimated_minutes INTEGER,
    ADD COLUMN IF NOT EXISTS task_type TEXT DEFAULT 'personal',
    ADD COLUMN IF NOT EXISTS task_status TEXT DEFAULT 'Pending',
    ADD COLUMN IF NOT EXISTS checklist JSONB DEFAULT '[]'::jsonb,
    ADD COLUMN IF NOT EXISTS plan_key TEXT DEFAULT '';

CREATE UNIQUE INDEX IF NOT EXISTS idx_tasks_user_plan_key
    ON public.tasks(user_id, plan_key)
    WHERE plan_key IS NOT NULL AND plan_key <> '';

ALTER TABLE public.exam_subjects
    ADD COLUMN IF NOT EXISTS exam_end_time TEXT DEFAULT '';


