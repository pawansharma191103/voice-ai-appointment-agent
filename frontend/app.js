// Voice AI Appointment Agent — frontend
// Voice in:  Web Speech API (SpeechRecognition, best in Chrome/Edge)
// Voice out: speechSynthesis
// Brain:     POST /chat on the FastAPI backend (same origin)

const sessionId = "web-" + Math.random().toString(36).slice(2, 9);
const transcript = document.getElementById("transcript");
const input = document.getElementById("textInput");
const micBtn = document.getElementById("micBtn");
const statusEl = document.getElementById("voiceStatus");
const speakToggle = document.getElementById("speakToggle");

function addBubble(text, who) {
  const div = document.createElement("div");
  div.className = "bubble " + who;
  div.textContent = text;
  transcript.appendChild(div);
  transcript.scrollTop = transcript.scrollHeight;
}

function speak(text) {
  if (!speakToggle.checked || !("speechSynthesis" in window)) return;
  speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(text);
  utter.lang = "en-IN";
  utter.rate = 1.0;
  speechSynthesis.speak(utter);
}

function renderSummary(state, appointment) {
  const el = document.getElementById("bookingSummary");
  if (appointment) {
    el.innerHTML = `✅ <strong>Confirmed</strong> (ID ${appointment.id})<br>` +
      `${appointment.service} for ${appointment.name}<br>` +
      `${appointment.date} at ${appointment.time}<br>📱 ${appointment.phone}`;
    return;
  }
  const slots = state?.slots || {};
  const rows = ["name", "service", "date", "time", "phone"]
    .map(k => `${k}: <strong>${slots[k] || "—"}</strong>`).join("<br>");
  el.innerHTML = Object.keys(slots).length ? rows : "No booking in progress yet.";
}

async function refreshAppointments() {
  const res = await fetch("/appointments");
  const data = await res.json();
  const list = document.getElementById("appointmentsList");
  list.innerHTML = data.appointments.length
    ? data.appointments.map(a =>
        `<li><strong>${a.service}</strong> — ${a.name}<br>${a.date} at ${a.time}</li>`).join("")
    : "<li>No appointments yet.</li>";
}

async function sendMessage(text) {
  if (!text.trim()) return;
  addBubble(text, "user");
  input.value = "";
  try {
    const res = await fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: sessionId, message: text }),
    });
    const data = await res.json();
    addBubble(data.reply, "agent");
    speak(data.reply);
    renderSummary(data.booking_state, data.appointment);
    if (data.appointment) refreshAppointments();
  } catch (err) {
    addBubble("Sorry, I could not reach the server. Is the backend running?", "agent");
  }
}

document.getElementById("sendBtn").addEventListener("click", () => sendMessage(input.value));
input.addEventListener("keydown", e => { if (e.key === "Enter") sendMessage(input.value); });
document.getElementById("refreshBtn").addEventListener("click", refreshAppointments);

// --- Voice input -----------------------------------------------------------
const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
if (SpeechRecognition) {
  const recognition = new SpeechRecognition();
  recognition.lang = "en-IN";
  recognition.interimResults = false;
  micBtn.addEventListener("click", () => {
    statusEl.textContent = "Listening… speak now";
    micBtn.classList.add("listening");
    recognition.start();
  });
  recognition.onresult = event => {
    const said = event.results[0][0].transcript;
    statusEl.textContent = "";
    sendMessage(said);
  };
  recognition.onend = () => micBtn.classList.remove("listening");
  recognition.onerror = () => {
    micBtn.classList.remove("listening");
    statusEl.textContent = "Mic error — please allow microphone access, or type instead.";
  };
} else {
  micBtn.disabled = true;
  statusEl.textContent = "Voice input needs Chrome/Edge. Typing works everywhere.";
}

// --- Start -----------------------------------------------------------------
addBubble("Hello! I am your Voice AI Appointment Agent. Tap the mic and say: “Book a haircut tomorrow at 4 PM.”", "agent");
refreshAppointments();
