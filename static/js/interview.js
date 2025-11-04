// Interview flow client (with adaptive next-question integration)
let questions = [];
let current = 0;
let recognition = null;
let interviewId = parseInt(window.location.pathname.split('/').pop() || '0');

// Optionally set role/experience in the template as globals, else defaults used
const ROLE = window.CANDIDATE_ROLE || 'General';
const EXPERIENCE = window.CANDIDATE_EXPERIENCE || '0';

// Load questions from backend
async function loadQuestions() {
  try {
    const res = await fetch('/api/generate-questions', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ role: ROLE, experience: EXPERIENCE })
    });
    const j = await res.json();
    questions = j.questions || [];

    if (!questions.length) {
      alert('No questions received from the server.');
      return;
    }

    document.getElementById('progress').innerText = `Question ${current + 1} / ${questions.length}`;
    showQuestion();
  } catch (err) {
    console.error('Error loading questions:', err);
    alert('Failed to load questions. Please try again.');
  }
}

// Show a question and trigger TTS + auto-start STT
async function showQuestion() {
  if (current >= questions.length) {
    alert('Interview finished. Thank you!');
    window.location = '/';
    return;
  }

  const q = questions[current];
  document.getElementById('q_category').innerText = q.category || 'General';
  document.getElementById('q_text').innerText = q.question || '';
  document.getElementById('answer_text').innerText = '';
  document.getElementById('ai_feedback').innerText = '';
  document.getElementById('progress').innerText = `Question ${current + 1} / ${questions.length}`;

  // Speak question using TTS
  speak(q.question);

  // Try to auto-start listening after a short delay (some browsers block auto mic access without gesture)
  setTimeout(() => {
    if (typeof startListening === 'function') {
      try { startListening(); } catch (e) { console.warn('Auto start failed', e); }
    } else {
      const startBtn = document.getElementById('startRec');
      if (startBtn) {
        try { startBtn.click(); } catch (e) { console.warn('Could not auto click start', e); }
      }
    }
  }, 900); // small delay to allow TTS to start first
}

// When Start Listening button is pressed (or auto-triggered)
document.getElementById('startRec').addEventListener('click', () => {
  recognition = createRecognition(async (transcript) => {
    document.getElementById('answer_text').innerText = transcript;
  }, async () => {
    const transcript = document.getElementById('answer_text').innerText || '';
    const q = questions[current];

    if (!transcript.trim()) {
      // no voice captured -> prompt to retry
      alert('No voice input detected. Please try again.');
      document.getElementById('startRec').disabled = false;
      document.getElementById('stopRec').disabled = true;
      return;
    }

    // payload for saving & evaluation
    const payload = {
      interview_id: interviewId,
      question_index: current + 1,
      question_text: q.question,
      category: q.category,
      answer_text: transcript
    };

    // 1) Submit the answer to backend -> AI evaluation
    let aiResult = null;
    try {
      const r = await fetch('/api/submit-answer', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(payload)
      });
      aiResult = await r.json();
      document.getElementById('ai_feedback').innerText =
        `Score: ${aiResult.ai_score} · ${aiResult.ai_feedback}`;
    } catch (err) {
      console.error('Error submitting answer:', err);
      document.getElementById('ai_feedback').innerText = 'Error evaluating your answer.';
    }

    // 2) Request an adaptive follow-up question from server
    //    (server will return {"next_question": "..."} or empty)
    try {
      const adaptResp = await fetch('/api/generate-adaptive', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
          previous_question: q.question,
          previous_answer: transcript,
          category: q.category,
          role: ROLE,
          experience: EXPERIENCE
        })
      });
      const adaptJson = await adaptResp.json();
      const nextQ = adaptJson.next_question && adaptJson.next_question.trim();
      if (nextQ) {
        // Insert follow-up next (so it's asked immediately after moving forward)
        questions.splice(current + 1, 0, { category: q.category, question: nextQ });
        // Optionally cap total questions to 20: if length > 20, you may trim end
        if (questions.length > 20) {
          // keep first 20 elements
          questions = questions.slice(0, 20);
        }
      }
    } catch (err) {
      console.warn('Adaptive question generation failed:', err);
      // continue normally without adaptive question
    }

    // move to next question
    current++;
    setTimeout(showQuestion, 800);
  });

  if (recognition) {
    recognition.start();
    document.getElementById('startRec').disabled = true;
    document.getElementById('stopRec').disabled = false;
  }
});

// Stop recording manually
document.getElementById('stopRec').addEventListener('click', () => {
  if (recognition) recognition.stop();
  document.getElementById('startRec').disabled = false;
  document.getElementById('stopRec').disabled = true;
});

// Camera init
(async function initCamera() {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
    const v = document.getElementById('video');
    if (v) v.srcObject = stream;
  } catch (e) {
    console.warn('Camera not started:', e);
  }
})();

// Auto-load questions on page load
window.onload = loadQuestions;

// Helper to programmatically start recognition (used by auto-start)
function startListening() {
  if (!recognition) {
    recognition = createRecognition((transcript) => {
      document.getElementById('answer_text').innerText = transcript;
    }, () => {
      document.getElementById('stopRec').disabled = true;
    });
  }
  try { recognition.start(); } catch (err) { console.warn('Cannot start recognition:', err); }
}
