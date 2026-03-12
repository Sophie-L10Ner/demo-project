/* ── CONFIG ── */
const API_BASE = "http://127.0.0.1:8000/api/v1";

/* ── STATE ── */
let selectedAge = null;
let currentSessionId = null;
let abortController = null;
let audioBlob = null;
let audioUrl = null;
let playbackStartTime = null;
let pauseCount = 0;
let wasPaused = false;
let progressInterval = null;
let xpEarned = 0;

/* ── DOM REFS ── */
const screens = {
  input:    document.getElementById("screen-input"),
  loading:  document.getElementById("screen-loading"),
  playback: document.getElementById("screen-playback"),
};
const audio = document.getElementById("storyAudio");

/* ══════════════════════════════════════
   STAR CANVAS
══════════════════════════════════════ */
(function initCosmos() {
  const canvas = document.getElementById("cosmos");
  const ctx = canvas.getContext("2d");

  function resize() {
    canvas.width  = window.innerWidth;
    canvas.height = window.innerHeight;
  }
  resize();
  window.addEventListener("resize", resize);

  const stars = Array.from({ length: 180 }, () => ({
    x: Math.random(), y: Math.random(),
    r: Math.random() * 1.4 + 0.3,
    speed: Math.random() * 0.4 + 0.1,
    phase: Math.random() * Math.PI * 2,
    color: Math.random() > 0.8 ? "#A78BFA" : "#E8D5FF",
  }));

  let t = 0;
  (function draw() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    t += 0.008;
    stars.forEach(s => {
      const pulse = 0.5 + 0.5 * Math.sin(t * s.speed + s.phase);
      ctx.beginPath();
      ctx.arc(s.x * canvas.width, s.y * canvas.height, s.r * pulse, 0, Math.PI * 2);
      ctx.fillStyle = s.color;
      ctx.globalAlpha = 0.15 + 0.55 * pulse;
      ctx.fill();
    });
    ctx.globalAlpha = 1;
    requestAnimationFrame(draw);
  })();
})();

/* ══════════════════════════════════════
   XP BAR
══════════════════════════════════════ */
window.addEventListener("load", () => {
  setTimeout(() => {
    document.getElementById("xpFill").style.width = "68%";
  }, 600);
});

/* ══════════════════════════════════════
   AGE SELECTION
══════════════════════════════════════ */
document.querySelectorAll(".age-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".age-btn").forEach(b => b.classList.remove("selected"));
    btn.classList.add("selected");
    selectedAge = parseInt(btn.dataset.age);
    clearError();
  });
});

/* ══════════════════════════════════════
   SCREEN TRANSITIONS
══════════════════════════════════════ */
function showScreen(name) {
  Object.values(screens).forEach(s => s.classList.remove("active"));
  screens[name].classList.add("active");
  window.scrollTo(0, 0);
}

/* ══════════════════════════════════════
   INPUT VALIDATION
══════════════════════════════════════ */
function getChildName() {
  return document.getElementById("childName").value.trim();
}

function showError(msg) {
  const el = document.getElementById("inputError");
  el.textContent = "⚠ " + msg;
  el.classList.remove("hidden");
}

function clearError() {
  document.getElementById("inputError").classList.add("hidden");
}

/* ══════════════════════════════════════
   LAUNCH STORY
══════════════════════════════════════ */
async function handleLaunch() {
  const name = getChildName();

  if (!name) { showError("Enter your hero's name!"); return; }
  if (!selectedAge) { showError("Select your hero's age!"); return; }
  clearError();

  // Update loading screen
  document.getElementById("loadingName").textContent = name;

  // Transition to loading
  showScreen("loading");
  resetLoadingSteps();
  setStep(1, "active");

  abortController = new AbortController();

  try {
    // Animate step 1 progress
    animateStepFill("fill1", 0, 90, 4000);

    const response = await fetch(`${API_BASE}/generate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ child_name: name, child_age: selectedAge }),
      signal: abortController.signal,
    });

    if (!response.ok) {
      let errMsg = "Something went wrong. Please try again.";
      try {
        const data = await response.json();
        errMsg = data.detail?.detail || data.detail || errMsg;
      } catch (_) {}
      throw new Error(errMsg);
    }

    // Step 1 done
    setStep(1, "done");
    animateStepFill("fill1", 90, 100, 200);
    setStep(2, "active");
    animateStepFill("fill2", 0, 80, 2000);

    // Parse headers
    currentSessionId   = response.headers.get("X-Session-Id");
    const wordCount    = response.headers.get("X-Story-Word-Count");
    const generationMs = response.headers.get("X-Generation-Ms");
    const ttsMs        = response.headers.get("X-Tts-Ms");
    const totalMs      = response.headers.get("X-Total-Ms");

    // Read audio blob
    const blob = await response.blob();
    audioBlob = blob;

    setStep(2, "done");
    animateStepFill("fill2", 80, 100, 200);
    setStep(3, "active");
    animateStepFill("fill3", 0, 100, 500);

    await sleep(600);
    setStep(3, "done");
    await sleep(400);

    // Setup playback screen
    setupPlayback(name, wordCount, generationMs, ttsMs, totalMs);
    showScreen("playback");
    startAudio();

  } catch (err) {
    if (err.name === "AbortError") {
      showScreen("input");
      return;
    }
    showScreen("input");
    showToast(err.message || "Connection failed. Is the server running?");
  }
}

/* ══════════════════════════════════════
   LOADING STEP HELPERS
══════════════════════════════════════ */
function resetLoadingSteps() {
  ["1","2","3"].forEach(n => {
    document.getElementById(`step${n}`).className = "loading-step";
    document.getElementById(`status${n}`).textContent = "·";
    document.getElementById(`fill${n}`).style.width = "0%";
  });
}

function setStep(n, state) {
  const step = document.getElementById(`step${n}`);
  const status = document.getElementById(`status${n}`);
  step.className = `loading-step ${state}`;
  if (state === "active") status.textContent = "⟳";
  if (state === "done")   status.textContent = "✓";
}

function animateStepFill(fillId, from, to, duration) {
  const el = document.getElementById(fillId);
  const steps = 30;
  const interval = duration / steps;
  const increment = (to - from) / steps;
  let current = from;
  const timer = setInterval(() => {
    current = Math.min(current + increment, to);
    el.style.width = current + "%";
    if (current >= to) clearInterval(timer);
  }, interval);
}

function cancelGeneration() {
  if (abortController) abortController.abort();
  showScreen("input");
}

/* ══════════════════════════════════════
   PLAYBACK SETUP
══════════════════════════════════════ */
function setupPlayback(name, wordCount, generationMs, ttsMs, totalMs) {
  document.getElementById("playbackName").textContent = name;

  // Stats
  if (wordCount) document.getElementById("statWords").textContent = wordCount;
  if (totalMs)   document.getElementById("statLatency").textContent = `${(parseInt(totalMs)/1000).toFixed(1)}s to generate`;

  // Reset XP
  xpEarned = 0;
  document.getElementById("sessionXP").textContent = "+0 XP";
  document.getElementById("completionBadge").classList.add("hidden");
  document.getElementById("playPauseIcon").textContent = "⏸";

  pauseCount = 0;
  wasPaused = false;

  // Load audio
  if (audioUrl) URL.revokeObjectURL(audioUrl);
  audioUrl = URL.createObjectURL(audioBlob);
  audio.src = audioUrl;
  audio.load();
}

/* ══════════════════════════════════════
   AUDIO PLAYBACK
══════════════════════════════════════ */
function startAudio() {
  audio.play().catch(err => {
    // Autoplay blocked — show play button
    document.getElementById("playPauseIcon").textContent = "▶";
    showToast("Tap play to start your adventure!");
  });
  playbackStartTime = Date.now();
  startProgressTracking();
}

function togglePlay() {
  if (audio.paused) {
    audio.play();
    document.getElementById("playPauseIcon").textContent = "⏸";
  } else {
    audio.pause();
    document.getElementById("playPauseIcon").textContent = "▶";
    wasPaused = true;
    pauseCount++;
  }
}

function skip(seconds) {
  audio.currentTime = Math.max(0, Math.min(audio.duration || 0, audio.currentTime + seconds));
  updateProgress();
}

/* ── Progress tracking ── */
function startProgressTracking() {
  clearInterval(progressInterval);
  progressInterval = setInterval(updateProgress, 500);
}

function updateProgress() {
  if (!audio.duration) return;

  const pct = (audio.currentTime / audio.duration) * 100;

  document.getElementById("progressFill").style.width  = pct + "%";
  document.getElementById("progressThumb").style.left  = `calc(${pct}% - 9px)`;
  document.getElementById("timeElapsed").textContent   = formatTime(audio.currentTime);
  document.getElementById("timeTotal").textContent     = formatTime(audio.duration);
  document.getElementById("statDuration").textContent  = formatTime(audio.duration);

  // XP scales with progress
  xpEarned = Math.round(350 * (pct / 100));
  document.getElementById("sessionXP").textContent = `+${xpEarned} XP`;
}

/* ── Progress bar click to seek ── */
document.getElementById("progressBarOuter").addEventListener("click", (e) => {
  if (!audio.duration) return;
  const rect = e.currentTarget.getBoundingClientRect();
  const pct  = (e.clientX - rect.left) / rect.width;
  audio.currentTime = pct * audio.duration;
  updateProgress();
});

/* ── Story ended ── */
audio.addEventListener("ended", () => {
  clearInterval(progressInterval);
  document.getElementById("progressFill").style.width = "100%";
  document.getElementById("progressThumb").style.left = "calc(100% - 9px)";
  document.getElementById("playPauseIcon").textContent = "▶";
  document.getElementById("sessionXP").textContent = "+350 XP";
  document.getElementById("completionBadge").classList.remove("hidden");
  spawnConfetti();
  reportCompletion(1.0);
});

audio.addEventListener("play", () => {
  startProgressTracking();
});

/* ══════════════════════════════════════
   SESSION COMPLETION REPORT
══════════════════════════════════════ */
async function reportCompletion(completionRate) {
  if (!currentSessionId) return;
  try {
    await fetch(`${API_BASE}/session/complete`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id:          currentSessionId,
        completion_rate:     completionRate,
        playback_duration_ms: Math.round((Date.now() - playbackStartTime)),
        was_paused:          wasPaused,
        pause_count:         pauseCount,
      }),
    });
  } catch (_) {
    // Non-critical — telemetry failure should not affect UX
  }
}

/* ══════════════════════════════════════
   NAVIGATION
══════════════════════════════════════ */
function confirmNewStory() {
  if (audio.paused && audio.ended) {
    goHome();
    return;
  }
  document.getElementById("confirmModal").classList.remove("hidden");
}

function closeModal() {
  document.getElementById("confirmModal").classList.add("hidden");
}

function goHome() {
  closeModal();

  // Report partial completion before leaving
  if (audio.duration && !audio.ended) {
    const rate = audio.currentTime / audio.duration;
    reportCompletion(Math.round(rate * 100) / 100);
  }

  // Cleanup
  audio.pause();
  clearInterval(progressInterval);
  if (audioUrl) { URL.revokeObjectURL(audioUrl); audioUrl = null; }
  audioBlob = null;
  currentSessionId = null;

  // Reset input screen
  selectedAge = null;
  document.querySelectorAll(".age-btn").forEach(b => b.classList.remove("selected"));
  document.getElementById("childName").value = "";
  clearError();

  showScreen("input");
}

/* ══════════════════════════════════════
   TOAST
══════════════════════════════════════ */
function showToast(msg) {
  document.getElementById("toastMsg").textContent = msg;
  document.getElementById("errorToast").classList.remove("hidden");
  setTimeout(hideToast, 6000);
}

function hideToast() {
  document.getElementById("errorToast").classList.add("hidden");
}

/* ══════════════════════════════════════
   CONFETTI
══════════════════════════════════════ */
function spawnConfetti() {
  const colors = ["#FFD93D","#FF6B6B","#6BCBAC","#7C6FFF","#74D7FF"];
  for (let i = 0; i < 30; i++) {
    const p = document.createElement("div");
    const color = colors[Math.floor(Math.random() * colors.length)];
    const size = Math.random() * 6 + 4;
    p.style.cssText = `
      position:fixed;
      width:${size}px; height:${size}px;
      border-radius:50%;
      background:${color};
      left:${20 + Math.random() * 60}%;
      top:50%;
      pointer-events:none;
      z-index:999;
      box-shadow: 0 0 6px ${color};
      animation: confetti-fall ${1.5 + Math.random() * 2}s ease-out ${Math.random() * 0.5}s forwards;
    `;
    document.body.appendChild(p);
    setTimeout(() => p.remove(), 4000);
  }
}

const confettiStyle = document.createElement("style");
confettiStyle.textContent = `
@keyframes confetti-fall {
  0%   { transform: translateY(0) rotate(0deg); opacity: 1; }
  100% { transform: translateY(${-300 + Math.random() * 600}px) translateX(${(Math.random()-0.5)*300}px) rotate(720deg); opacity: 0; }
}`;
document.head.appendChild(confettiStyle);

/* ══════════════════════════════════════
   UTILITIES
══════════════════════════════════════ */
function formatTime(seconds) {
  if (!seconds || isNaN(seconds)) return "0:00";
  const m = Math.floor(seconds / 60);
  const s = Math.floor(seconds % 60).toString().padStart(2, "0");
  return `${m}:${s}`;
}

function sleep(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}
