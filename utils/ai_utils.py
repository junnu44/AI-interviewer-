import os, json, re
from config import Config

try:
    import google.generativeai as genai
    genai_available = True
except Exception:
    genai_available = False

MODEL_NAME = "gemini-1.5-flash"

def _call_gemini(prompt):
    key = Config.GEMINI_API_KEY
    if not genai_available or not key:
        raise RuntimeError('Gemini SDK missing or GEMINI_API_KEY not set')
    genai.configure(api_key=key)
    model = genai.GenerativeModel(MODEL_NAME)
    resp = model.generate_content(prompt)
    text = getattr(resp, 'text', None)
    if not text and hasattr(resp, 'candidates'):
        try:
            text = resp.candidates[0].content.get('text')
        except Exception:
            text = str(resp)
    return text or str(resp)

def generate_questions_for_role(role, experience):
    prompt = f"""You are an interview question generator.
Produce JSON with 4 objects (Behavioral Skills, Technical Skills, Decision-Making Skills, Problem Solving Skills).
Each object must have a 'category' and a 'questions' array with exactly 5 questions suitable for role: {role}, experience: {experience}.
Return ONLY valid JSON.
"""
    try:
        text = _call_gemini(prompt)
        m = re.search(r"\[.*\]|\{.*\}", text, re.S)
        if m:
            data = json.loads(m.group(0))
            qlist = []
            for obj in data:
                cat = obj.get('category')
                for q in obj.get('questions', []):
                    qlist.append({'category': cat, 'question': q})
            return qlist
    except Exception as e:
        print('Gemini error in generate_questions_for_role:', e)
    cats = ["Behavioral Skills","Technical Skills","Decision-Making Skills","Problem Solving Skills"]
    fallback=[]
    for cat in cats:
        for i in range(5):
            fallback.append({'category':cat, 'question': f"{cat} question {i+1} for {role}"})
    return fallback

def generate_adaptive_question(prev_q, prev_answer, category, role, experience):
    prompt = f"""You are an adaptive interviewer. Given the previous question and candidate's answer, produce a single follow-up question in JSON: {{"next_question":"..."}}.
QUESTION: {prev_q}
ANSWER: {prev_answer}
CATEGORY: {category}
ROLE: {role}
"""
    try:
        text = _call_gemini(prompt)
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            data = json.loads(m.group(0))
            return data.get('next_question')
    except Exception as e:
        print('Gemini adaptive error:', e)
    return prev_q + ' (follow-up)'

def evaluate_answer_ai(question, answer, category, role, experience):
    prompt = f"""You are an expert evaluator. Evaluate the ANSWER to the QUESTION and return JSON: {{"score": <int 0-100>, "feedback": "one-sentence"}}.
QUESTION: {question}
ANSWER: {answer}
CATEGORY: {category}
ROLE: {role}
"""
    try:
        text = _call_gemini(prompt)
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            data = json.loads(m.group(0))
            return data
    except Exception as e:
        print('Gemini evaluation error:', e)
    score = min(95, max(40, int(len(answer or '')/3)))
    return {'score': score, 'feedback': 'Fallback evaluation.'}
