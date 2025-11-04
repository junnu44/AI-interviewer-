import os
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
dotenv_path = os.path.join(BASE_DIR, ".env")
if os.path.exists(dotenv_path):
    load_dotenv(dotenv_path)

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "supersecret")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    BASE_DIR = BASE_DIR
    DATABASE = os.path.join(BASE_DIR, "instance", "interview.db")
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
    RECORDINGS_FOLDER = os.path.join(BASE_DIR, "static", "uploads", "recordings")
    RESUME_FOLDER = os.path.join(BASE_DIR, "static", "uploads", "resumes")
    ADMIN_USER = os.getenv("ADMIN_USER", "admin")
    ADMIN_PASS = os.getenv("ADMIN_PASS", "admin123")
