import os
import sqlite3
import uuid
import datetime
from pathlib import Path
from flask import (
    Flask, render_template, request, jsonify, session,
    send_from_directory, redirect, url_for, flash
)
from werkzeug.utils import secure_filename

from config import Config
from utils.db_ops import (
    init_db, save_candidate, save_response,
    get_all_candidates, get_candidate_details, save_interview_row
)
from utils.ai_utils import (
    generate_questions_for_role, evaluate_answer_ai, generate_adaptive_question
)

# ------------------------------
# App setup
# ------------------------------
BASE_DIR = Path(__file__).resolve().parent

app = Flask(__name__, template_folder='templates', static_folder='static')
app.config.from_object(Config)
app.secret_key = Config.SECRET_KEY or "supersecret"

# Ensure folders exist
os.makedirs(os.path.dirname(Config.DATABASE), exist_ok=True)
os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
os.makedirs(Config.RESUME_FOLDER, exist_ok=True)
os.makedirs(Config.RECORDINGS_FOLDER, exist_ok=True)

# Initialize DB (creates tables if not present)
init_db(Config.DATABASE)

ALLOWED_EXT = {'.pdf'}


def allowed_file(filename):
    return os.path.splitext(filename)[1].lower() in ALLOWED_EXT


# ------------------------------
# Routes
# ------------------------------
@app.route('/')
def index():
    return render_template('index.html')


@app.route('/start', methods=['POST'])
def start_interview():
    """
    Accepts both form-data (from index.html form) and JSON (AJAX).
    Saves candidate details and resume, creates interview row, then redirects.
    - If request is a normal form POST, browser will follow the redirect.
    - If request is JSON (AJAX), returns JSON including redirect_url so client can redirect.
    """
    # detect JSON vs form
    if request.is_json:
        data = request.get_json()
        # No file expected in JSON mode
        resume_filename = None
    else:
        # form-data mode
        data = request.form.to_dict()
        uploaded = request.files.get('resume')
        resume_filename = None
        if uploaded and uploaded.filename:
            if not allowed_file(uploaded.filename):
                # invalid file type
                flash("Resume must be a PDF", "danger")
                return redirect(url_for('index'))
            # save resume
            safe = secure_filename(uploaded.filename)
            unique = f"{uuid.uuid4().hex}_{safe}"
            dest = os.path.join(Config.RESUME_FOLDER, unique)
            uploaded.save(dest)
            # store relative path or filename
            resume_filename = unique

    # Save candidate — this assumes save_candidate takes (data_dict, resume_filename, db_path)
    # Some versions of helper accept unconstrained args; if your save_candidate signature differs,
    # adapt by passing individual fields instead.
    try:
        candidate_id = save_candidate(data, resume_filename, Config.DATABASE)
    except TypeError:
        # fallback if save_candidate expects individual fields:
        # data keys: name,email,role,experience,hobbies
        candidate_id = save_candidate(
            {
                "name": data.get("name"),
                "email": data.get("email"),
                "role": data.get("role"),
                "experience": data.get("experience"),
                "hobbies": data.get("hobbies")
            },
            resume_filename,
            Config.DATABASE
        )

    # create interview row:
    interview_id = save_interview_row(candidate_id, Config.DATABASE)

    redirect_url = url_for('interview_page', interview_id=interview_id)

    # If JSON request, return JSON (AJAX-friendly)
    if request.is_json:
        return jsonify({
            "candidate_id": candidate_id,
            "interview_id": interview_id,
            "redirect_url": redirect_url
        })

    # If normal form POST, perform a redirect (browser will follow)
    return redirect(redirect_url)


@app.route('/interview/<int:interview_id>')
def interview_page(interview_id):
    """
    Render interview page. We'll pass interview_id and candidate info if available.
    The frontend (interview.js) will call /api/generate-questions and /api/submit-answer.
    """
    # fetch candidate_id from interviews table so template can access candidate metadata if needed
    conn = sqlite3.connect(Config.DATABASE)
    c = conn.cursor()
    c.execute("SELECT candidate_id FROM interviews WHERE id = ?", (interview_id,))
    row = c.fetchone()
    conn.close()

    candidate_id = row[0] if row else None
    return render_template('interview.html', interview_id=interview_id, candidate_id=candidate_id)


# ------------------------------
# AI & Interview APIs
# ------------------------------
@app.route('/api/generate-questions', methods=['POST'])
def api_generate():
    payload = request.get_json() or {}
    role = payload.get('role', 'General')
    experience = payload.get('experience', '0')
    questions = generate_questions_for_role(role, experience)
    return jsonify({'questions': questions})


@app.route('/api/submit-answer', methods=['POST'])
def api_submit_answer():
    payload = request.get_json() or {}
    interview_id = payload.get('interview_id')
    question_index = payload.get('question_index')
    question_text = payload.get('question_text')
    category = payload.get('category')
    answer_text = payload.get('answer_text', '')

    # store response (uses save_response from utils)
    rid = save_response(interview_id, question_index, category, question_text, answer_text, Config.DATABASE)

    # evaluate with AI (fallback handled inside evaluate_answer_ai)
    ai_res = evaluate_answer_ai(question_text, answer_text, category, role="", experience=0)

    # update response with ai results
    conn = sqlite3.connect(Config.DATABASE)
    c = conn.cursor()
    c.execute("UPDATE responses SET ai_score=?, ai_feedback=? WHERE id=?", (ai_res.get('score'), ai_res.get('feedback'), rid))
    conn.commit()
    conn.close()

    return jsonify({'ai_score': ai_res.get('score'), 'ai_feedback': ai_res.get('feedback')})


@app.route('/api/generate-adaptive', methods=['POST'])
def api_adaptive():
    payload = request.get_json() or {}
    nxt = generate_adaptive_question(
        payload.get('previous_question', ''),
        payload.get('previous_answer', ''),
        payload.get('category', ''),
        role=payload.get('role', ''),
        experience=payload.get('experience', '')
    )
    return jsonify({'next_question': nxt})


# ------------------------------
# Admin
# ------------------------------
@app.route('/admin', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'GET':
        return render_template('admin_login.html')
    data = request.form
    user = data.get('username')
    pwd = data.get('password')
    if user == Config.ADMIN_USER and pwd == Config.ADMIN_PASS:
        session['admin'] = True
        return redirect(url_for('admin_dashboard'))
    return render_template('admin_login.html', error='Invalid')


@app.route('/admin/dashboard')
def admin_dashboard():
    if not session.get('admin'):
        return redirect(url_for('admin_login'))
    rows = get_all_candidates(Config.DATABASE)
    return render_template('admin_dashboard.html', candidates=rows)


@app.route('/admin/candidate/<int:candidate_id>')
def admin_candidate(candidate_id):
    if not session.get('admin'):
        return redirect(url_for('admin_login'))
    details = get_candidate_details(candidate_id, Config.DATABASE)
    return render_template('candidate_details.html', details=details)


@app.route('/uploads/resumes/<path:filename>')
def resume_file(filename):
    return send_from_directory(Config.RESUME_FOLDER, filename, as_attachment=True)


# ------------------------------
# Run
# ------------------------------
if __name__ == '__main__':
    app.run(debug=True)
