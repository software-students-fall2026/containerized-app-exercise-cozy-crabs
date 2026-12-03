const button = document.querySelector("#record");
const icon = document.querySelector("#record-icon");
const label = document.querySelector("#record-label");
const statusMessage = document.querySelector("#status");
const playback = document.querySelector("#playback");
const analysis = document.querySelector("#analysis");
const analysisStatus = document.querySelector("#analysis-status");
const csrfToken = document.querySelector('meta[name="csrf-token"]').content;
const savedRecording = document.querySelector("#saved-recording");
const soundBars = document.querySelector("#sound-bars");

let recorder;
let stream;
let playbackUrl;
let pageActive = true;
let pageVersion = 0;
let analysisVersion = 0;

function showAnalysisError(error) {
  if (error) console.error("YAMNet analysis failed", error);
  analysisStatus.textContent = "Could not analyze this recording.";
}

function renderSoundBars(results) {
  analysisStatus.textContent = "Top sounds by average YAMNet confidence";
  soundBars.replaceChildren(...results.map(({ name, score }) => {
    const row = document.createElement("label");
    const percent = score * 100;
    const bar = document.createElement("meter");
    bar.max = 100;
    bar.value = percent;
    row.append(`${name} — ${percent.toFixed(1)}%`, bar);
    return row;
  }));
}

async function analyzeRecording(blob) {
    const version = ++analysisVersion;
    analysis.hidden = false;
    soundBars.replaceChildren();
    savedRecording.hidden = true;
    analysisStatus.textContent = "Uploading…";
    const form = new FormData();
    form.append("audio", blob, "clip.webm");
    try {
        const response = await fetch("/api/recordings", {
            method: "POST",
            headers: { "X-CSRF-Token": csrfToken },
            body: form,
        });
        if (!response.ok) throw new Error("Upload failed");
        const { id } = await response.json();
        if (!pageActive || version !== analysisVersion) return;
        savedRecording.hidden = false;
        pollResult(id, version);
    } catch (error) {
        if (pageActive && version === analysisVersion) showAnalysisError(error);
    }
}

async function pollResult(id, version) {
    if (!pageActive || version !== analysisVersion) return;
    try {
        const response = await fetch(`/api/recordings/${id}`);
        if (!response.ok) throw new Error("Recording status unavailable");
        const doc = await response.json();
        if (!pageActive || version !== analysisVersion) return;

        if (doc.status === "done") {
            if (doc.sounds && doc.sounds.length) renderSoundBars(doc.sounds);
            else analysisStatus.textContent = "No sounds detected.";
        } else if (doc.status === "error") {
            showAnalysisError();
        } else {
            analysisStatus.textContent = "Analyzing recording…";
            setTimeout(() => pollResult(id, version), 2000);
        }
    } catch (error) {
        if (pageActive && version === analysisVersion) showAnalysisError(error);
    }
}

function releaseMicrophone() {
  stream?.getTracks().forEach((track) => track.stop());
  stream = undefined;
}

function resetButton() {
  delete button.dataset.recording;
  icon.textContent = "🎙";
  label.textContent = "Start recording";
  button.disabled = false;
}

button.addEventListener("click", async () => {
  if (recorder?.state === "recording") {
    button.disabled = true;
    recorder.stop();
    releaseMicrophone();
    return;
  }

  button.disabled = true;
  statusMessage.textContent = "Waiting for microphone permission…";
  const requestVersion = pageVersion;

  try {
    const microphone = await navigator.mediaDevices.getUserMedia({ audio: true });
    if (requestVersion !== pageVersion) {
      microphone.getTracks().forEach((track) => track.stop());
      return;
    }
    stream = microphone;

    const chunks = [];
    const recording = new MediaRecorder(stream);
    recorder = recording;

    recording.addEventListener("dataavailable", (event) => {
      if (event.data.size > 0) chunks.push(event.data);
    });

    recording.addEventListener("error", () => {
      if (!pageActive || recorder !== recording) return;
      recorder = undefined;
      releaseMicrophone();
      resetButton();
      statusMessage.textContent = "Recording failed. Try again.";
    }, { once: true });

    recording.addEventListener("stop", () => {
      if (!pageActive || recorder !== recording) return;
      recorder = undefined;
      releaseMicrophone();
      resetButton();

      if (chunks.length === 0) {
        statusMessage.textContent = "No audio was captured. Try recording again.";
        return;
      }

      if (playbackUrl) URL.revokeObjectURL(playbackUrl);
      const blob = new Blob(chunks, {
        type: recording.mimeType || chunks[0].type,
      });
      playbackUrl = URL.createObjectURL(blob);
      playback.src = playbackUrl;
      playback.hidden = false;
      statusMessage.textContent = "Recording ready to play.";
      analyzeRecording(blob);
    }, { once: true });

    recording.start();
    playback.pause();
    button.dataset.recording = "";
    icon.textContent = "■";
    label.textContent = "Stop recording";
    statusMessage.textContent = "Recording…";
    button.disabled = false;
  } catch (error) {
    if (requestVersion !== pageVersion) return;
    recorder = undefined;
    releaseMicrophone();
    resetButton();
    statusMessage.textContent = error.name === "NotAllowedError"
      ? "Allow microphone access in your browser and try again."
      : "Could not start recording. Check your microphone and try again.";
  }
});

window.addEventListener("pagehide", () => {
  pageActive = false;
  pageVersion += 1;
  analysisVersion += 1;
  analysis.hidden = true;
  soundBars.replaceChildren();
  if (recorder?.state === "recording") recorder.stop();
  recorder = undefined;
  releaseMicrophone();

  if (playbackUrl) {
    playback.removeAttribute("src");
    playback.load();
    playback.hidden = true;
    URL.revokeObjectURL(playbackUrl);
    playbackUrl = undefined;
  }
});

window.addEventListener("pageshow", (event) => {
  pageActive = true;
  if (event.persisted && navigator.mediaDevices?.getUserMedia && window.MediaRecorder) {
    resetButton();
    statusMessage.textContent = "Record audio from your microphone.";
  }
});

if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
  button.disabled = true;
  statusMessage.textContent = "Recording requires a supported browser on HTTPS or localhost.";
}
