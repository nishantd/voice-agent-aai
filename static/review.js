const archiveURL = "/api/sessions";
let requestNumber = 0;
const exercise = mode => mode === "coach" ? "Pitch coach" : "Language tutor";
const stamp = row => new Date(row.started).toLocaleString(undefined, {dateStyle:"medium", timeStyle:"medium"});
const ms = value => value == null ? "—" : value + " ms";

function element(tag, text, className) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) node.className = className;
  return node;
}

// Web Audio averages the two voices into one channel, then the speakers
// play that channel in both ears. Keep the original WAV available unchanged.
function centerVoices(source, destination) {
  const mono = new GainNode(source.context, {
    channelCount: 1, channelCountMode: "explicit", channelInterpretation: "speakers",
  });
  source.connect(mono).connect(destination);
}

// A media element can only be bound to one source, even when its URL changes.
let playbackContext;
$("player").addEventListener("play", async () => {
  if (!playbackContext) {
    const context = new AudioContext();
    centerVoices(context.createMediaElementSource($("player")), context.destination);
    playbackContext = context;
  }
  await playbackContext.resume();
});
$("player").addEventListener("pause", () => {
  if ($("player").paused) playbackContext?.suspend();
});

function clearReport() {
  requestNumber++;
  $("report").hidden = true;
  $("player").pause();
  $("player").removeAttribute("src");
  $("player").load();
  $("reviewStatus").textContent = "";
}

function closeReview() {
  clearReport();
  $("history").setAttribute("aria-pressed", false);
  $("exercise").setAttribute("aria-pressed", true);
  $("studio").hidden = false;
  $("archive").hidden = true;
}

async function loadArchive() {
  clearReport();
  const request = requestNumber;
  $("studio").hidden = true;
  $("archive").hidden = false;
  for (const id of ["history","exercise"]) $(id).setAttribute("aria-pressed", id === "history");
  $("listing").replaceChildren();
  $("reviewStatus").textContent = "Loading…";
  try {
    const response = await fetch(archiveURL + "?mode=" + mode);
    if (!response.ok) throw Error();
    const rows = await response.json();
    if (request !== requestNumber) return;
    if (!rows.length) {
      $("reviewStatus").textContent = "Start a session to see transcripts and timing here. Choose Save both voices to keep audio, too.";
      return;
    }
    for (const row of rows) {
      const button = element("button", "");
      const audio = row.playable ? " · Audio" : row.status === "open" ? " · Saving…" : "";
      button.append(element("b", exercise(row.mode) + audio), element("span", stamp(row)),
        element("span", row.count + (row.count === 1 ? " turn" : " turns") + " · " +
          (row.change_count ? row.change_count + (row.change_count === 1 ? " change" : " changes") : row.minimum + "–" + row.maximum + " ms") +
          " · " + row.source));
      button.dataset.id = row.id;
      button.onclick = () => inspectSession(row.id, button);
      $("listing").append(button);
    }
    $("listing").firstChild.click();
  } catch {
    if (request === requestNumber) $("reviewStatus").textContent = "Could not read sessions. Try Refresh.";
  }
}

function summarize(data) {
  const turns = data.turns;
  const waits = turns.map(x => x.timing.signal_to_playback_ms).filter(Number.isFinite).sort((a,b) => a-b);
  const middle = Math.floor(waits.length / 2);
  const median = !waits.length ? null : Math.round((waits[middle] + waits[(waits.length-1) >> 1]) / 2);
  const cfg = data.settings;
  return {
    "Initial silence": cfg.minimum + "–" + cfg.maximum + " ms",
    "Initial delay": ms(cfg.delay),
    "Initial threshold": cfg.threshold.toFixed(2),
    "Settings changes": data.changes?.length || 0,
    "Turns": turns.length,
    "Interruptions": turns.filter(x => x.timing.interrupted).length,
    "Median to playback": ms(median),
    "Final turn to playback": ms(turns.at(-1)?.timing.signal_to_playback_ms),
  };
}

function comparison(data, request) {
  const select = $("compare");
  const table = $("comparison");
  table.replaceChildren();
  select.replaceChildren(new Option("Choose another session", ""));
  for (const button of $("listing").children) {
    if (button.dataset.id !== data.id) {
      select.add(new Option(button.firstChild.textContent + " · " + button.children[1].textContent, button.dataset.id));
    }
  }
  $("compareBox").hidden = select.length === 1;
  select.onchange = async () => {
    const id = select.value;
    table.replaceChildren();
    if (!id) return;
    try {
      const response = await fetch(archiveURL + "/" + id);
      if (!response.ok) throw Error();
      const other = await response.json();
      if (request !== requestNumber || id !== select.value) return;
      const left = summarize(data), right = summarize(other);
      const header = table.createTHead().insertRow();
      for (const label of ["Measure", "Current", "Other"]) header.append(element("th", label));
      const body = table.createTBody();
      for (const key of Object.keys(left)) {
        const row = body.insertRow();
        row.append(element("th", key), element("td", left[key]), element("td", right[key]));
        if (left[key] !== right[key]) row.classList.add("changed");
      }
    } catch {
      if (request === requestNumber) $("reviewStatus").textContent = "Could not compare. Try Refresh.";
    }
  };
}

function renderChanges(data) {
  const changes = data.changes || [];
  $("changeHistory").hidden = !changes.length;
  $("changes").replaceChildren();
  if (!changes.length) return;
  const labels = {
    minimum: "Minimum silence", maximum: "Maximum silence", delay: "Interruption delay",
    threshold: "Speech threshold", languages: "Language hints", terms: "Vocabulary",
  };
  function display(key, value) {
    if (key === "terms") return value.length + (value.length === 1 ? " term" : " terms");
    if (key === "languages") return value;
    return key === "threshold" ? value.toFixed(2) : ms(value);
  }
  let previous = data.settings;
  for (const [index, {at_ms, settings}] of changes.entries()) {
    const item = element("li", "");
    item.append(element("b", "Set " + (index + 2) + " · " + (at_ms / 1000).toFixed(2) + " s"));
    for (const [key, label] of Object.entries(labels)) {
      if (JSON.stringify(previous[key]) === JSON.stringify(settings[key])) continue;
      item.append(element("div", label + " " + display(key, previous[key]) + " → " + display(key, settings[key])));
      if (key === "terms" && settings.terms.length) {
        const detail = element("details", "");
        detail.append(element("summary", "Show vocabulary"), element("p", settings.terms.join(", ")));
        item.append(detail);
      }
    }
    $("changes").append(item);
    previous = settings;
  }
}

function renderTurns(data) {
  const turns = data.turns;
  const metrics = summarize(data);
  $("stats").replaceChildren();
  for (const label of ["Turns", "Median to playback", "Interruptions"]) {
    const box = element("div", label);
    box.append(element("b", metrics[label]));
    $("stats").append(box);
  }
  const list = $("reviewTurns");
  list.replaceChildren();
  turns.forEach(({text, at_ms, lines, timing, start_version, end_version, practice}, index) => {
    let setting = "";
    if (data.changes?.length && start_version) {
      setting = "  ·  Set " + start_version;
      if (end_version !== start_version) setting += " → " + end_version + " (changed during turn)";
    }
    const card = element("article", "");
    card.append(element("b", "TURN " + (index+1) + "  ·  " + (at_ms/1000).toFixed(1) + " s" + setting +
        (timing.interrupted ? "  ·  Playback interrupted" : "")),
      element("p", text, "learner"));
    if (practice) {
      const label = practiceLabel(practice);
      card.append(element("p", practice.kind === "recovered" ? label + " · “" + practice.target + "”" : label, "caption"));
    }
    for (const line of lines) card.append(element("p", line.text));
    if (!lines.length && practice?.kind !== "waiting") card.append(element("p", "No reply received.", "caption"));
    card.append(element("p", [
      "Transcript " + ms(timing.signal_to_final_ms), "LLM " + ms(timing.llm_ms),
      "First audio " + ms(timing.tts_ms), "Playback " + ms(timing.signal_to_playback_ms),
    ].join("  ·  "), "caption"));
    list.append(card);
  });
  for (const notice of data.notices) list.append(element("p", notice.text));
  if (!turns.length) list.append(element("p", "No finalized speech."));
}

async function inspectSession(id, button) {
  clearReport();
  const request = requestNumber;
  for (const item of $("listing").children) item.setAttribute("aria-pressed", item === button);
  const url = archiveURL + "/" + id;
  try {
    const response = await fetch(url);
    if (!response.ok) throw Error();
    const data = await response.json();
    if (request !== requestNumber) return;
    $("when").textContent = exercise(data.mode) + " · " + stamp(data);
    const cfg = data.settings;
    const hints = cfg.languages === "default" ? (data.mode === "coach" ? "en" : "en-es-fr") : cfg.languages;
    renderChanges(data);
    $("configuration").textContent = (data.changes?.length ? "Set 1 · " : "") + [
      Math.round(data.duration_ms / 1000) + " s", cfg.source, "Silence " + cfg.minimum + "–" + cfg.maximum + " ms",
      "Delay " + ms(cfg.delay), "Threshold " + cfg.threshold.toFixed(2), "Hints " + hints, data.model,
    ].join(" · ");
    $("savedTerms").hidden = !cfg.terms.length;
    $("savedTerms").open = false;
    $("savedTerms").querySelector("p").textContent = cfg.terms.join(", ");
    $("listen").hidden = !data.playable;
    $("noRecording").textContent = data.status === "open" ? "Saving session. Refresh in a moment." :
      data.playable ? "" : "No recording available.";
    if (data.playable) $("player").src = url + "/audio";
    $("prepare").disabled = false;
    $("prepare").onclick = async () => {
      $("prepare").disabled = true;
      try {
        const audio = await fetch(url + "/audio");
        if (!audio.ok) throw Error();
        const blob = await audio.blob();
        if (request !== requestNumber) return;
        savedClip = new File([blob], "Learner · " + stamp(data), {type: "audio/wav"});
        $("clip").value = "";
        closeReview();
        reset();
        setPace([cfg.minimum, cfg.maximum, cfg.delay, cfg.threshold]);
        $("languages").value = cfg.languages;
        $("terms").value = cfg.terms.join(", ");
        $("terms").setCustomValidity("");
        $("record").checked = false;
        $("advanced").open = true;
        showInput();
        $("advanced").scrollIntoView();
      } catch {
        if (request === requestNumber) $("reviewStatus").textContent = "Recording unavailable. Try Refresh.";
      }
    };
    $("deleteSession").disabled = data.status === "open";
    $("deleteSession").onclick = async () => {
      if (!confirm("Permanently delete this session, its transcript and any recording?")) return;
      try {
        const result = await fetch(url, {method:"DELETE"});
        if (!result.ok) throw Error();
        if (savedClip?.name === "Learner · " + stamp(data)) {
          savedClip = null;
          showInput();
        }
        if (request === requestNumber) loadArchive();
      } catch {
        if (request === requestNumber) $("reviewStatus").textContent = "Delete failed. Try Refresh.";
      }
    };
    comparison(data, request);
    renderTurns(data);
    $("report").hidden = false;
    if (data.status === "open") setTimeout(() => {
      if (request === requestNumber) inspectSession(id, button);
    }, 2000);
  } catch {
    if (request === requestNumber) $("reviewStatus").textContent = "Session unavailable. Try Refresh.";
  }
}

$("exercise").onclick = closeReview;
$("history").onclick = loadArchive;
$("refresh").onclick = loadArchive;
