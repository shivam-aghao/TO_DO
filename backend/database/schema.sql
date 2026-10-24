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

-- Disable RLS for seamless operations
ALTER TABLE public.tasks DISABLE ROW LEVEL SECURITY;
ALTER TABLE public.categories DISABLE ROW LEVEL SECURITY;
ALTER TABLE public.daily_productivity DISABLE ROW LEVEL SECURITY;
ALTER TABLE public.subjects DISABLE ROW LEVEL SECURITY;
ALTER TABLE public.study_sessions DISABLE ROW LEVEL SECURITY;
ALTER TABLE public.study_goals DISABLE ROW LEVEL SECURITY;

