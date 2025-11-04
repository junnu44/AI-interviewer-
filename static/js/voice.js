// Voice utilities: TTS and STT helpers
function speak(text) {
  if ('speechSynthesis' in window) {
    const u = new SpeechSynthesisUtterance(text);
    u.rate = 1;
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(u);
  }
}

function createRecognition(onResult, onEnd) {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    alert('SpeechRecognition not supported in this browser. Use Chrome.');
    return null;
  }
  const recog = new SpeechRecognition();
  recog.lang = 'en-US';
  recog.interimResults = true;
  recog.onresult = (e) => {
    let transcript = Array.from(e.results).map(r => r[0].transcript).join('');
    onResult(transcript);
  };
  recog.onend = () => {
    if (onEnd) onEnd();
  };
  return recog;
}
