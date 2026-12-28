const $ = id => document.getElementById(id);
const mode = ["/yc", "/yc/"].includes(location.pathname) ? "coach" : "tutor";
let current;
const timings = [];
bindSettings();

function publishTiming() {
  $("export").disabled = !timings.length;
  if (current?.ws.readyState === WebSocket.OPEN) current.ws.send(JSON.stringify(timings.at(-1)));
  document.dispatchEvent(new CustomEvent("turn-timing", {detail: {...timings.at(-1)}}));
}

$("export").onclick = () => {
  const link = document.createElement("a");
  const data = new Blob([JSON.stringify(timings, null, 2)], {type: "application/json"});
  link.href = URL.createObjectURL(data);
  link.download = "lingo-timings.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
};
const privacy = "Audio and text go to AssemblyAI. Transcripts, settings and timing stay in sessions/ on this server.";
const idle = () => mode === "coach" ? "Pitch, two questions, then feedback" : "Ready when you are";

for (const [index, height] of [9,21,36,17,48,66,40,24,44,27,16,9].entries()) {
  const bar = document.createElement("i");
  bar.style.height = height + "px";
  bar.style.animationDelay = -index * .28 + "s";
  $("wave").append(bar);
}

// Suggestions are reading cues only. They never enter the recognizer or transcript.
const prompts = [
  "How do I order a coffee in Spanish?",
  "How do I ask for the bill in French?",
  "How do I ask where the train station is in Spanish?",
  "How do I say see you tomorrow in French?",
  "How do I ask for a glass of water in Spanish?",
  "How do I ask for a table for two in French?",
  "How do I say my name is Alex in Spanish?",
  "How do I say good night in French?",
  "How do I ask for a ticket to Madrid in Spanish?",
  "How do I say thank you in French?",
];
let promptIndex = 0;
let repeatLanguage;

function showPrompt() {
  $("cue").textContent = "Try asking";
  $("sample").lang = "en";
  $("sample").textContent = "“" + prompts[promptIndex] + "”";
  $("tip").textContent = repeatLanguage
    ? "Or switch the last phrase by asking “And in " + (repeatLanguage === "spanish" ? "French" : "Spanish") + "?”"
    : "Listen to the phrase, then repeat it back.";
}

function nextPrompt() {
  promptIndex = (promptIndex + 1) % prompts.length;
  showPrompt();
}
$("another").onclick = nextPrompt;

function practiceCue({lines, repeat_matched}) {
  if (repeat_matched) return nextPrompt();
  const phrase = lines.find(line => line.language === "spanish" || line.language === "french");
  if (!phrase) {
    repeatLanguage = null;
    return showPrompt();
  }
  repeatLanguage = phrase.language;
  const spanish = repeatLanguage === "spanish";
  $("cue").textContent = spanish ? "Repeat in Spanish" : "Repeat in French";
  $("sample").lang = spanish ? "es" : "fr";
  $("sample").textContent = "“" + phrase.text + "”";
  $("tip").textContent = "Say the phrase back just as you heard it.";
}

function practiceLabel(progress) {
  if (progress.kind === "waiting") return "Phrase in progress";
  if (progress.kind === "restarted") return "Repeated from the start";
  return "Phrase completed across " + progress.parts + " turns";
}

function clearContinuation(s) {
  clearTimeout(s.resumeTimer);
  if (!s.continuation) return;
  const {target, language} = s.continuation;
  s.continuation = null;
  $("another").hidden = false;
  practiceCue({lines: [{text: target, language}]});
}

function showContinuation(s, msg) {
  const progress = s.continuation = msg.practice;
  $("another").hidden = true;
  $("state").textContent = "Listening for the rest…";
  $("cue").textContent = "Continue in " + (progress.language === "spanish" ? "Spanish" : "French");
  $("sample").lang = progress.language === "spanish" ? "es" : "fr";
  $("sample").textContent = "“" + progress.remaining + "”";
  $("tip").textContent = "I heard “" + progress.heard + "” Finish the phrase or start it again.";
  s.resumeTimer = setTimeout(() => {
    if (current !== s) return;
    clearContinuation(s);
    if (!s.sources.size) $("state").textContent = s.muted ? "Muted" : "Listening";
    log(s, "Continuation window ended");
  }, msg.resume_ms);
}

function reset() {
  timings.length = 0;
  $("export").disabled = true;
  $("log").replaceChildren();
  $("transcript").classList.remove("started");
  $("events").replaceChildren();
  $("empty").hidden = mode !== "coach";
  $("practice").hidden = mode !== "tutor";
  repeatLanguage = null;
  showPrompt();
  $("count").textContent = "0 turns";
  $("state").textContent = idle();
  clearMetrics();
}

function clearMetrics() {
  for (const id of ["endpoint", "llm", "tts", "total"]) $(id).textContent = "—";
}

if (mode === "coach") {
  document.title = "Lingo · Pitch coach";
  $("exercise").textContent = "Pitch coach";
  $("tag").textContent = "Founder practice";
  $("title").textContent = "Pitch your startup.";
  $("brief").textContent = "Give a short pitch, then answer two follow-ups.";
  $("languageHelp").textContent = "The default language hint for pitches is English.";
  $("delayHelp").textContent = "Lower values can help you interrupt the coach sooner. Playback stops on detected speech or a transcript.";
  document.querySelector('label[for="terms"]').textContent = "Pitch vocabulary";
  $("terms").placeholder = "Company or product names";
}
reset();

function appendTurn(user, lines) {
  $("partial").textContent = "";
  $("empty").hidden = true;
  $("transcript").classList.add("started");
  const card = document.createElement("article");
  const name = document.createElement("b");
  name.textContent = user ? "You" : (mode === "coach" ? "Pitch coach" : "Lingo");
  if (user) {
    card.className = "user";
    if (lines[0].practice) name.textContent += " · " + practiceLabel(lines[0].practice);
  }
  card.append(name);
  for (const line of lines) {
    const p = document.createElement("p");
    p.lang = {english:"en", spanish:"es", french:"fr"}[line.language] || "en";
    p.textContent = line.text;
    card.append(p);
  }
  $("log").append(card);
  $("scroll").scrollTop = $("scroll").scrollHeight;
}

function log(s, message) {
  const li = document.createElement("li");
  li.textContent = ((performance.now()-s.start)/1000).toFixed(2) + "s  " + message;
  $("events").prepend(li);
}

function stopAudio(s) {
  for (const source of s.sources) {
    source.onended = null;
    source.stop();
  }
  s.sources.clear();
  s.next = 0;
  s.done = false;
}

function lockControls(locked) {
  for (const id of ["record", "history", "controls", "exercise"]) $(id).disabled = locked;
}

function stop(s, reason = "Session ended") {
  if (current !== s) return;
  current = null;
  clearTimeout(s.timer);
  clearContinuation(s);
  $("liveStatus").hidden = $("liveHint").hidden = true;
  stopAudio(s);
  s.ws?.close();
  s.stream?.getTracks().forEach(track => track.stop());
  s.ctx?.close();
  $("wave").classList.remove("active");
  $("state").textContent = reason;
  $("partial").textContent = "";
  $("record").checked = false;
  showInput();
  $("mic").hidden = true;
  lockControls(false);
  log(s, reason);
}

function finished(s) {
  if (s.sources.size || !s.done) return;
  if (s.complete) {
    // Let the final recording packet cross the socket before closing.
    s.timer = setTimeout(() => stop(s, "Interview complete"), s.record ? 150 : 0);
    return;
  }
  $("state").textContent = s.muted ? "Muted" : "Listening";
}

function play(s, data) {
  const pcm = new Int16Array(data);
  const buffer = s.ctx.createBuffer(1, pcm.length, 24000);
  const out = buffer.getChannelData(0);
  for (let i=0; i<pcm.length; i++) out[i] = pcm[i]/32768;
  const source = s.ctx.createBufferSource();
  source.buffer = buffer;
  source.connect(s.ctx.destination);
  if (s.record) source.connect(s.capture, 0, 1);
  s.sources.add(source);
  source.onended = () => {
    s.sources.delete(source);
    finished(s);
  };
  const at = Math.max(s.next, s.ctx.currentTime + .015);
  source.start(at);
  if (!s.next) {
    $("state").textContent = "Speaking";
    if (s.signalEnd != null) {
      timings.at(-1).signal_to_playback_ms = Math.round(at * 1000 - s.signalEnd);
      $("total").textContent = timings.at(-1).signal_to_playback_ms;
    }
    if (s.wordEnd != null) {
      timings.at(-1).playback_ms = Math.round(at * 1000 - s.wordEnd);
    }
    publishTiming();
    log(s, "Playback scheduled");
  }
  s.next = at + buffer.duration;
}

function receive(s, data) {
  if (current !== s) return;
  if (data instanceof ArrayBuffer) return play(s, data);
  const msg = JSON.parse(data);
  switch (msg.type) {
    case "error": return stop(s, msg.text);
    case "warning":
      stopAudio(s);
      $("state").textContent = msg.text;
      log(s, msg.text);
      break;
    case "settings":
    case "settings_error":
      finishUpdate(s, msg);
      break;
    case "stream_warning":
      $("liveStatus").textContent = msg.text;
      log(s, msg.text);
      break;
    case "ready":
      clearTimeout(s.timer);
      s.ready = true;
      $("controls").disabled = false;
      $("liveStatus").hidden = $("liveHint").hidden = false;
      $("liveStatus").textContent = "Live · Set 1";
      s.input.connect(s.capture).connect(s.ctx.destination);
      $("state").textContent = mode === "coach" ? "Listening for your pitch" : "Listening";
      if (s.file) {
        s.input.connect(s.ctx.destination);
        s.input.start();
        $("state").textContent = "Replaying learner audio…";
        s.input.onended = () => {
          if (current !== s) return;
          log(s, "File finished");
          $("inputMode").textContent = "File finished · End after reply";
        };
      } else {
        $("mic").hidden = false;
      }
      $("wave").classList.add("active");
      log(s, "Transcription connected");
      break;
    case "speech":
      // A timely start counts even if the final transcript arrives later.
      clearTimeout(s.resumeTimer);
      if (s.sources.size) {
        timings.at(-1).interrupted = true;
        publishTiming();
      }
      log(s, s.sources.size ? "Playback interrupted" : "Speech detected");
      stopAudio(s);
      $("state").textContent = "Listening";
      break;
    case "partial":
      $("transcript").classList.add("started");
      $("partial").textContent = msg.text;
      $("scroll").scrollTop = $("scroll").scrollHeight;
      break;
    case "user":
      clearContinuation(s);
      clearMetrics();
      s.wordEnd = msg.end_ms == null ? null : s.captureStart + msg.end_ms;
      const endpoint = s.wordEnd == null ? null : Math.round(s.ctx.currentTime * 1000 - s.wordEnd);
      s.signalEnd = s.lastSignal;
      s.lastSignal = null;
      const signalDelay = s.signalEnd == null ? null : Math.round(s.ctx.currentTime * 1000 - s.signalEnd);
      $("endpoint").textContent = signalDelay ?? "—";
      timings.push({turn: timings.length + 1, patient: s.settings.minimum === 1100 && s.settings.maximum === 1800, endpoint_ms: endpoint, signal_to_final_ms: signalDelay, interrupted: false});
      publishTiming();
      $("state").textContent = "Thinking…";
      $("count").textContent = timings.length === 1 ? "1 turn" : timings.length + " turns";
      appendTurn(true, [msg]);
      log(s, "Turn finalized");
      if (msg.practice) {
        log(s, practiceLabel(msg.practice));
        if (msg.practice.kind === "waiting") showContinuation(s, msg);
      }
      break;
    case "reply":
      timings.at(-1).llm_ms = msg.llm_ms;
      publishTiming();
      $("llm").textContent = msg.llm_ms ?? "—";
      if (mode === "tutor" && !msg.practice_cue) practiceCue(msg);
      appendTurn(false, msg.lines);
      s.complete = msg.complete;
      if (s.complete) {
        if (s.file) s.input.stop();
        s.stream?.getTracks().forEach(track => track.stop());
        $("mic").hidden = true;
      }
      log(s, "Reply received");
      break;
    case "audio":
      timings.at(-1).tts_ms = msg.tts_ms;
      publishTiming();
      $("tts").textContent = msg.tts_ms;
      log(s, "First audio");
      break;
    case "done":
      s.done = true;
      finished(s);
  }
}

async function start() {
  const settings = configuration();
  if (!settings) return;
  reset();
  $("advanced").open = false;
  const s = current = {sources: new Set(), next:0, start:performance.now()};
  lockControls(true);
  $("mic").textContent = "Mute";
  s.settings = settings;
  s.record = settings.record;
  s.file = selectedClip();
  showInput();
  $("start").querySelector("span").textContent = "End session";
  $("state").textContent = s.file ? "Loading recording…" : "Allow microphone access";
  try {
    s.ctx = new AudioContext({sampleRate:16000});
    await s.ctx.resume();
    await s.ctx.audioWorklet.addModule("/capture.js");
    if (current !== s) return;
    if (s.file) {
      if (s.file.size > 40000000) return stop(s, "Choose a clip under 40 MB.");
      const buffer = await s.ctx.decodeAudioData(await s.file.arrayBuffer());
      if (current !== s) return;
      if (buffer.duration > 570) return stop(s, "Choose a clip under 9½ minutes.");
      s.input = s.ctx.createBufferSource();
      // Files can be stereo session recordings. Keep only the learner.
      const learner = s.ctx.createBuffer(1, buffer.length, buffer.sampleRate);
      learner.copyToChannel(buffer.getChannelData(0), 0);
      s.input.buffer = learner;
    } else {
      const stream = await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true,noiseSuppression:true}});
      if (current !== s) return stream.getTracks().forEach(track => track.stop());
      s.stream = stream;
      s.input = s.ctx.createMediaStreamSource(stream);
    }
    s.capture = new AudioWorkletNode(s.ctx, "capture", {
      numberOfInputs: s.record ? 2 : 1, processorOptions: {record: s.record},
    });
    s.capture.port.onmessage = ({data}) => {
      if (s.ws.readyState !== WebSocket.OPEN || current !== s || (s.complete && !s.record)) return;
      if (s.ws.bufferedAmount > (s.record ? 128000 : 64000)) return stop(s, "Audio connection too slow. Please retry.");
      s.captureStart ??= data.start;
      if (!s.muted && data.signal != null) s.lastSignal = data.start + data.signal;
      if (s.muted || s.complete) {
        const pcm = new Int16Array(data.pcm);
        for (let i=0; i<pcm.length; i+=s.record ? 2 : 1) pcm[i] = 0;
      }
      s.ws.send(data.pcm);
    };
    $("state").textContent = "Connecting to AssemblyAI…";
    const protocol = location.protocol === "https:" ? "wss:" : "ws:";
    s.ws = new WebSocket(protocol + "//" + location.host + "/voice/" + mode + "?configure=true");
    s.ws.onopen = () => s.ws.send(JSON.stringify(settings));
    s.ws.binaryType = "arraybuffer";
    s.ws.onmessage = ({data}) => receive(s, data);
    s.ws.onclose = () => stop(s, "Disconnected. Start again to reconnect.");
    s.timer = setTimeout(() => stop(s, "Connection timed out. Check access."), 18000);
  } catch {
    stop(s, s.file ? "Could not play this recording. Try a WAV file." : "Check microphone access and use Chrome on localhost or HTTPS.");
  }
}

$("start").onclick = () => current ? stop(current) : start();
$("mic").onclick = () => {
  const s = current;
  s.muted = !s.muted;
  s.stream.getAudioTracks()[0].enabled = !s.muted;
  $("mic").textContent = s.muted ? "Unmute" : "Mute";
  $("wave").classList.toggle("active", !s.muted);
  $("state").textContent = s.muted ? "Muted" : "Listening";
};
window.addEventListener("pagehide", () => current && stop(current));
fetch("/status").then(r => r.json()).then(({configured}) => {
  $("note").textContent = configured ? privacy : "Set ASSEMBLYAI_API_KEY in .env and restart the server.";
  $("start").disabled = !configured;
}).catch(() => $("note").textContent = "Server unavailable. Refresh to retry.");
