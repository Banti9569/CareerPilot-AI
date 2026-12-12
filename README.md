# CareerPilot AI

An AI career assistant web application for students and freshers, built with **Python Flask**, **SQLite**, **PyPDF2**, and the **Google Gemini API (`google-genai`)**.

---

## Features

- **Home Page (Before Login):** Headline, `"Check my resume"` button, an example report preview card, `"How it works"` in 3 steps, 4 feature cards, and a sign-up banner.
- **Authentication & Profile:** Sign up, Log in, Log out, password reset flow, Werkzeug password hashing (minimum 8-character password rule with Show password toggle and Confirm password), CSRF protection, and student profile editing.
- **Dashboard:** Displays real user data from SQLite—welcome header, `"Upload new resume"` button, latest resume score (AI/automated estimate), interview count, roadmap progress, score breakdown, next steps, and recent activity, with friendly empty states for new users.
- **Resume Check & ATS Estimate:** Upload a PDF resume (up to 2 MB), extract text with `PyPDF2`, view an ATS-style estimate score, missing keywords, extracted sections, and improvement fixes.
- **Career Advice:** Enter skills, interests, education, and goals to get suggested job roles and guidance via Gemini AI.
- **Interview Practice:** Enter a target role and experience level to generate technical and HR questions with sample answers and preparation tips, and mark practiced questions.
- **Learning Roadmap:** Select a target role, level, and daily study hours to generate a staged learning plan saved in SQLite with stage completion tracking.

---

## Setup Instructions

1. **Open the project folder:**
   ```powershell
   cd "CareerPilot-AI"
   ```

2. **Create and activate a virtual environment (recommended):**
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

3. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```

4. **Configure environment variables:**
   Copy `.env.example` to `.env` and add your keys (never commit `.env`):
   ```ini
   FLASK_APP=app.py
   FLASK_ENV=development
   SECRET_KEY=replace_with_a_secure_random_key
   GEMINI_API_KEY=your_gemini_api_key_here
   ```
   *(Optional)* For real password-reset emails in production, configure `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USE_TLS`, `MAIL_USERNAME`, `MAIL_PASSWORD`, and `MAIL_DEFAULT_SENDER` in `.env`. In production (`DEBUG=False`), reset links are never shown to visitors or printed to logs.

5. **Run the application:**
   ```powershell
   python app.py
   ```
   Open `http://127.0.0.1:5000` in your browser.

---

## Running Tests

```powershell
python -B -m pytest -p no:cacheprovider -v
```

---

## Folder Structure

```text
CareerPilot-AI/
├── app.py                   # Flask application entrypoint
├── requirements.txt         # Python dependencies
├── pytest.ini               # Pytest configuration
├── .env.example             # Environment variable template
├── .gitignore               # Ignores .env, venv/, __pycache__/, instance/, database/, uploads/, backups/, logs/
├── README.md
├── app/
│   ├── __init__.py          # App factory, blueprints, CSRF check, error handlers (400, 403, 404, 413, 500)
│   ├── config.py            # Configuration, 2 MB upload limit, Gemini models (gemini-3.8-flash, gemini-3.5-flash-lite)
│   ├── extensions.py        # SQLite connection, CSRF tokens, auth rate limiter
│   ├── agents/              # AI prompt/response handlers (resume, career, interview, learning)
│   ├── models/              # SQLite schema & queries (user, resume, history, reset_token)
│   ├── routes/              # Flask Blueprints (main, auth, dashboard, resume, career, interview, roadmap, profile)
│   ├── services/            # ai_service.py, resume_parser.py, email_service.py
│   ├── static/
│   │   ├── css/style.css    # Single stylesheet (Figtree, #1f3a33 sidebar, #f6f8f7 bg, #e3e7e5 cards, #e8a33d buttons)
│   │   └── js/app.js        # Mobile menu, loading indicators, show-password toggles, AJAX checks, 2 MB PDF check
│   ├── templates/           # One shared base.html + page templates + Lucide icon macros
│   └── utils/               # decorators.py (@login_required), validators.py (PDF, email, 8-char password, safe redirect)
├── instance/
│   └── database.db          # SQLite database (preserved & auto-migrated)
├── uploads/                 # Saved user PDF resumes
├── docs/                    # Project documentation and screenshots folder
├── logs/                    # Gemini error logs
└── tests/                   # Automated pytest test suite (30 tests)
```

---

## Screenshots

Place UI screenshots in `docs/screenshots/` and link them here:

- `docs/screenshots/home.png` — Public Home Page
- `docs/screenshots/dashboard.png` — Student Dashboard
- `docs/screenshots/resume.png` — Resume Check & ATS Estimate
- `docs/screenshots/roadmap.png` — Learning Roadmap
