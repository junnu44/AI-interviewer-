import sqlite3, os, datetime

def init_db(db_path):
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS candidates(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        full_name TEXT, email TEXT, role TEXT, experience TEXT, hobbies TEXT, resume_path TEXT, created_at TEXT
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS interviews(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        candidate_id INTEGER, started_at TEXT, submitted_at TEXT, overall_score REAL, status TEXT
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS responses(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        interview_id INTEGER, question_index INTEGER, category TEXT, question_text TEXT, transcript TEXT,
        ai_score REAL, ai_feedback TEXT, created_at TEXT
    )''')
    conn.commit()
    conn.close()

def save_candidate(name, email, role, experience, hobbies, resume_filename, db_path):
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    c.execute("""
    INSERT INTO candidates (full_name, email, role, experience, hobbies, resume_path, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?)
""", (name, email, role, experience, hobbies, resume_filename, datetime.datetime.now()))

    candidate_id = c.lastrowid
    conn.commit()
    conn.close()
    return candidate_id

def save_interview_row(candidate_id, db_path):
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    now = datetime.datetime.utcnow().isoformat()
    c.execute("INSERT INTO interviews(candidate_id, started_at, status) VALUES(?,?,?)", (candidate_id, now, 'IN_PROGRESS'))
    iid = c.lastrowid
    conn.commit()
    conn.close()
    return iid

def save_response(interview_id, question_index, category, question_text, transcript, db_path):
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    now = datetime.datetime.utcnow().isoformat()
    c.execute("INSERT INTO responses(interview_id, question_index, category, question_text, transcript, created_at) VALUES(?,?,?,?,?,?)",
              (interview_id, question_index, category, question_text, transcript, now))
    rid = c.lastrowid
    conn.commit()
    conn.close()
    return rid

def get_all_candidates(db_path):
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    c.execute("SELECT c.id, c.full_name, c.email, i.id as interview_id, i.started_at, i.status FROM candidates c LEFT JOIN interviews i ON c.id=i.candidate_id ORDER BY c.id DESC")
    rows = c.fetchall()
    conn.close()
    return rows

def get_candidate_details(candidate_id, db_path):
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    c.execute("SELECT * FROM candidates WHERE id=?", (candidate_id,))
    cand = c.fetchone()
    c.execute("SELECT question_index, category, question_text, transcript, ai_score, ai_feedback, created_at FROM responses WHERE interview_id=(SELECT id FROM interviews WHERE candidate_id=?) ORDER BY question_index", (candidate_id,))
    responses = c.fetchall()
    conn.close()
    return {'candidate': cand, 'responses': responses}
