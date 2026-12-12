import sqlite3
import os

SCHEMA_STATEMENTS = [
    # 1. User table (uppercase/lowercase compatible in SQLite)
    """
    CREATE TABLE IF NOT EXISTS user (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        avatar TEXT,
        degree TEXT,
        skills TEXT,
        target_role TEXT,
        bio TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """,
    # 2. Password Reset Tokens
    """
    CREATE TABLE IF NOT EXISTS password_resets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        token TEXT UNIQUE NOT NULL,
        expires_at INTEGER NOT NULL,
        used INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES user(id) ON DELETE CASCADE
    );
    """,
    # 3. Resumes & ATS Analyses
    """
    CREATE TABLE IF NOT EXISTS resumes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        filename TEXT NOT NULL,
        filepath TEXT NOT NULL,
        ats_score INTEGER DEFAULT 0,
        skills_found TEXT,
        missing_skills TEXT,
        strengths TEXT,
        weaknesses TEXT,
        suggestions TEXT,
        job_roles TEXT,
        education TEXT,
        experience TEXT,
        projects TEXT,
        ats_breakdown TEXT,
        extracted_text TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES user(id) ON DELETE CASCADE
    );
    """,
    # 4. Interview History
    """
    CREATE TABLE IF NOT EXISTS interview_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        role_title TEXT NOT NULL,
        level TEXT NOT NULL,
        interview_type TEXT NOT NULL,
        questions TEXT,
        answers TEXT,
        tips TEXT,
        categories TEXT,
        practiced_indices TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES user(id) ON DELETE CASCADE
    );
    """,
    # 5. Learning Roadmaps
    """
    CREATE TABLE IF NOT EXISTS roadmaps (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        target_career TEXT NOT NULL,
        level TEXT NOT NULL,
        hours INTEGER NOT NULL,
        skills TEXT,
        timeline TEXT,
        completed_steps TEXT,
        resources TEXT,
        final_advice TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES user(id) ON DELETE CASCADE
    );
    """,
    # 6. AI Cache
    """
    CREATE TABLE IF NOT EXISTS ai_cache (
        prompt_hash TEXT PRIMARY KEY,
        response_text TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """,
    # 7. Career Advisor Consultations
    """
    CREATE TABLE IF NOT EXISTS career_chats (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        session_id TEXT NOT NULL DEFAULT 'advisory',
        role TEXT NOT NULL DEFAULT 'assistant',
        message TEXT NOT NULL DEFAULT '',
        student_name TEXT,
        degree TEXT,
        skills TEXT,
        interests TEXT,
        goal TEXT,
        career_path TEXT,
        job_roles TEXT,
        skills_to_learn TEXT,
        expected_salary TEXT,
        roadmap TEXT,
        final_advice TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES user(id) ON DELETE CASCADE
    );
    """
]


def _ensure_columns(cursor, table_name: str, columns: list[tuple[str, str]]):
    cursor.execute(f"PRAGMA table_info({table_name})")
    existing = {col[1] for col in cursor.fetchall()}
    for col_name, col_type in columns:
        if col_name not in existing:
            cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_type}")


def init_db(db_path: str):
    """Initialize tables and safely migrate columns without deleting existing records."""
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    for statement in SCHEMA_STATEMENTS:
        cursor.execute(statement)

    # Safe additive migrations for existing databases
    _ensure_columns(cursor, "user", [
        ("avatar", "TEXT"),
        ("degree", "TEXT"),
        ("skills", "TEXT"),
        ("target_role", "TEXT"),
        ("bio", "TEXT"),
        ("created_at", "TIMESTAMP"),
    ])

    _ensure_columns(cursor, "resumes", [
        ("education", "TEXT"),
        ("experience", "TEXT"),
        ("projects", "TEXT"),
        ("ats_breakdown", "TEXT"),
    ])

    _ensure_columns(cursor, "interview_history", [
        ("categories", "TEXT"),
    ])

    _ensure_columns(cursor, "career_chats", [
        ("session_id", "TEXT NOT NULL DEFAULT 'advisory'"),
        ("role", "TEXT NOT NULL DEFAULT 'assistant'"),
        ("message", "TEXT NOT NULL DEFAULT ''"),
        ("student_name", "TEXT"),
        ("degree", "TEXT"),
        ("skills", "TEXT"),
        ("interests", "TEXT"),
        ("goal", "TEXT"),
        ("career_path", "TEXT"),
        ("job_roles", "TEXT"),
        ("skills_to_learn", "TEXT"),
        ("expected_salary", "TEXT"),
        ("roadmap", "TEXT"),
        ("final_advice", "TEXT"),
    ])

    conn.commit()
    conn.close()
