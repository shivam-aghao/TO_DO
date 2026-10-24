# AIRA — Personal Productivity System (ARISE Edition)

AIRA is a modern, high-performance **Daily Productivity, Todo Tracker & Study Operating System** redesigned with the **ARISE visual theme** — featuring a deep futuristic black/navy foundation, atmospheric violet/purple glow, and controlled cyan accents.

---

## 🎨 ARISE Visual Theme & Color Philosophy

- **70% Deep Black / Navy:** `#05050F` (Base), `#080814` (Panels), `#0D0B1A` (Cards)
- **20% Atmospheric Glow:** Radial purple & violet atmosphere (`rgba(126, 34, 206, 0.16)` and `rgba(59, 7, 100, 0.14)`) with subtle 80px technology grid lines
- **8% Gradient Accents:** Primary gradient (`linear-gradient(90deg, #22D3EE 0%, #6366F1 45%, #A855F7 100%)`)
- **2% Controlled Cyan Highlights:** `#22D3EE` / `#06B6D4` strictly for active indicators and gradient origins
- **Heatmap:** Purple intensity levels (`#11101C` ➔ `#2E1065` ➔ `#5B21B6` ➔ `#7C3AED` ➔ `#A855F7`), no bright green
- **Architecture Layout:**
  - **Hero Section:** Personal Productivity System eyebrow, dynamic greeting, motivational quote
  - **Horizontal 4-Stat Bar:** Monochromatic Today Tasks, Focus Study Time, Streaks, and Productivity Score
  - **Main 3-Column Grid:** Today's Progress circular SVG ring (left), Today's Mission tasks with filters (center), Study Focus System & Consistency Engine (right)
  - **Bottom 3-Column Grid:** Productivity Trend line chart (left), Activity Heatmap in purple (center), Upcoming Schedule timeline (right)

---

## 🚀 Tech Stack

- **Frontend:**
  - Semantic HTML5, CSS3 with modern CSS custom properties and smooth transitions
  - Vanilla JavaScript (zero framework overhead, ultra fast)
  - **Chart.js** for interactive daily productivity line graphs, study hours charts, and category doughnut distributions
  - **Font Awesome 6** for rich productivity and category iconography
  - **Web Audio API** synthesized audio chime for timer and Pomodoro break transitions
  - Dynamic Dark and Light theme switcher with local state persistence
- **Backend:**
  - **Python 3.14 + FastAPI** REST API architecture
  - **Pydantic** data validation models
  - **Supabase PostgreSQL** client integration
  - SQLite persistent server-side storage (`backend/data/taskflow.db`) ensuring data is never lost
  - Multipart CSV import parser for instant to-do list generation
  - CORS-enabled for flexible deployments
- **Database:**
  - Supabase PostgreSQL: `https://nbuicmpyqhfjcsxfndhf.supabase.co`

---

## 📚 Study Mode (Add-On Module)

Integrated directly into AIRA without separating the application:

1. **Study Mode Dashboard (`study.html`):**
   - **Today's Study Hours** (e.g. `4h 25m`)
   - **Weekly Study Hours** (e.g. `21h 40m`)
   - **Monthly Study Hours**
   - **Current Study Streak** (`🔥 12 Days`)
   - **Completed Study Sessions**
   - **Deep Focus Time** (Pomodoro focus duration)
   - **Average Session Duration**
   - **Combined Productivity Score** ($0 - 100$)

2. **Study Session Timer & Pomodoro Engine:**
   - **Pomodoro Mode:** 25 min Study, 5 min Short Break, 15 min Long Break after 4 completed cycles.
   - **Custom Timer:** Choose custom minutes (e.g. 45 min, 60 min).
   - **Stopwatch Mode:** Open-ended count-up timer.
   - **Controls:** Start, Pause, Resume, Finish & Save, Reset.
   - **Audio Chime:** Dual-tone synthesized chime on cycle completion.
   - **Session Database Storage:** Automatically records Subject, Task link, Start/End times, Duration, Session type, and Notes to Supabase PostgreSQL & SQLite.

3. **Subject-Wise Progress Cards:**
   - Default subjects: *Java, DSA, Operating Systems, DBMS, Computer Networks, Automata, Web Development, Mathematics, College Projects*.
   - Each subject card shows:
     - Name, icon, and custom color
     - Animated progress bar ($0 - 100\%$)
     - This week's logged study time (e.g. `6h 30m`)
     - Target weekly hours (e.g. `8h`)
     - Remaining study time (e.g. `1h 30m`)
   - Full CRUD: Add new subjects, customize targets, edit, and delete.

4. **Weekly Study Goal:**
   - Configurable weekly study target (default: `30 hours/week`).
   - Progress bar and completion percentage.

5. **Study Analytics & Yearly Heatmap:**
   - **Daily Study Hours Line Chart:** Hours studied by day across the current week.
   - **Subject Distribution Doughnut Chart:** Breakdown of study time percentages per subject.
   - **Weekly Comparison:** Compare current week with previous week with percentage change (e.g. $\uparrow 31.8\%$).
   - **GitHub-Style Study Heatmap:** 365-day grid with 5 study hour intensity levels ($0\text{h}$, $<1\text{h}$, $1\text{--}2\text{h}$, $2\text{--}4\text{h}$, $4\text{h}+$) and interactive tooltips showing Study Time, Sessions, and Tasks Completed.

6. **Separate Study Streak System (`streaks.html`):**
   - Study streak requires at least **30 minutes of study per day** (configurable in settings).
   - Task streak requires at least **1 completed task per day**.
   - Tracked and maintained separately in the backend.

7. **Study Goals & Playlists:**
   - Track learning goals like:
     - *Complete Java Playlist* (79 / 113 Videos)
     - *Complete DSA Unit 3* (18 / 25 Topics)
     - *Practice 100 Coding Problems* (64 / 100 Problems)
   - Direct $+1$ progress increment button, deadline tracking, and status management.

8. **Distraction-Free Focus Mode:**
   - Fullscreen overlay hiding all navigation and sidebars.
   - Giant countdown clock, current subject badge, active task title, motivational quote, Pause and Finish buttons.

9. **Main Dashboard Widget:**
   - Compact Study Mode card on `index.html`: `4h 25m / 6h`, `🔥 12 Day Study Streak`, and a quick button to start a study session.

---

## 🧭 Navigation Structure

- 🏠 **Dashboard** (`index.html`)
- ☑ **Tasks** (`tasks.html`)
- 📅 **Calendar** (`calendar.html`)
- 📚 **Study Mode** (`study.html`)
- 📊 **Analytics** (`analytics.html`)
- 🔥 **Streaks** (`streaks.html`)
- 📜 **History** (`history.html`)
- ⚙ **Settings** (`settings.html`)

---

## 🏃‍♂️ How to Run

### Start the FastAPI Backend

```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

The application will be accessible at:
- **Application URL:** [http://127.0.0.1:8000](http://127.0.0.1:8000)
- **Study Mode:** [http://127.0.0.1:8000/static/study.html](http://127.0.0.1:8000/static/study.html)
- **Streaks Page:** [http://127.0.0.1:8000/static/streaks.html](http://127.0.0.1:8000/static/streaks.html)
- **Interactive Swagger Docs:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
