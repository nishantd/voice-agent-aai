let savedClip;
const presets = {
  "Balanced": [128, 1280, 500, .2],
  "Longer pauses": [1100, 1800, 500, .2],
  "Fast response": [128, 640, 0, .2],
};
const ranges = ["minimum", "maximum", "delay", "threshold"];

function showSettings() {
  const values = ranges.map(id => $(id).valueAsNumber);
  for (const id of ranges) {
    const value = $(id).valueAsNumber;
    const label = id === "threshold" ? value.toFixed(2) : value + " ms";
    $(id + "Value").value = label;
    $(id).setAttribute("aria-valuetext", label);
  }
  $("patient").checked = values[0] === 1100 && values[1] === 1800;
  const profile = Object.keys(presets).find(key => presets[key].every((v,i) => values[i] === v));
  $("profile").textContent = (profile || "Custom") + " · " + values[0] + "–" + values[1] + " ms";
  for (const button of document.querySelectorAll("[data-preset]")) {
    button.setAttribute("aria-pressed", button.dataset.preset === profile);
  }
}

function setPace(values) {
  values.forEach((v,i) => $(ranges[i]).value = v);
  showSettings();
}

function configuration() {
  const terms = $("terms").value.split(",").map(x => x.trim()).filter(Boolean);
  if (terms.length > 10 || terms.some(x => [...x].length > 50)) {
    $("advanced").open = true;
    $("terms").focus();
    $("terms").setCustomValidity("Use up to ten terms, each 50 characters or fewer.");
    $("terms").reportValidity();
    return;
  }
  return {
    ...Object.fromEntries(ranges.map(id => [id, $(id).valueAsNumber])),
    languages: $("languages").value, terms,
    record: $("record").checked,
    source: selectedClip() ? "file" : "microphone",
  };
}

function bindSettings() {
  for (const button of document.querySelectorAll("[data-preset]")) {
    button.onclick = () => {
      setPace(presets[button.dataset.preset]);
      updateLiveSettings();
    };
  }
  $("terms").oninput = () => $("terms").setCustomValidity("");
  $("terms").onkeydown = event => {
    if (event.key === "Enter" && !event.isComposing) $("terms").blur();
  };
  $("controls").onchange = event => {
    if ([...ranges, "languages", "terms"].includes(event.target.id)) updateLiveSettings();
  };
  $("patient").onchange = () => {
    setPace(presets[$("patient").checked ? "Longer pauses" : "Balanced"].slice(0,2));
    updateLiveSettings();
  };
  for (const id of ranges) {
    $(id).oninput = () => {
      if ($("minimum").valueAsNumber > $("maximum").valueAsNumber) {
        $(id === "minimum" ? "maximum" : "minimum").value = $(id).value;
      }
      showSettings();
    };
  }
  $("clearClip").onclick = () => { $("clip").value = ""; savedClip = null; showInput(); };
  $("clip").onchange = () => { savedClip = null; showInput(); };
  showSettings();
}

function selectedClip() {
  // A restored file selection must never replace the mic while replay is hidden.
  if ($("replayControls").hidden) return null;
  return savedClip || $("clip").files[0];
}

function showInput() {
  const file = selectedClip();
  $("clearClip").hidden = !file;
  $("inputMode").textContent = file ? "File · " + file.name : "Microphone";
  $("start").querySelector("span").textContent = file ? "Run live replay" : "Start session";
}

// Keep one update in flight. If the tester changes another control meanwhile,
// submit the newest complete selection once the server answers.
function updateLiveSettings() {
  const s = current;
  if (!s?.ready || s.ws.readyState !== WebSocket.OPEN) return;
  const next = configuration();
  if (!next) {
    $("liveStatus").textContent = "Fix vocabulary to send changes";
    return;
  }
  if (s.pending) {
    s.changedAgain = true;
    return;
  }
  const changes = {};
  for (const key of [...ranges, "languages", "terms"]) {
    if (JSON.stringify(next[key]) !== JSON.stringify(s.settings[key])) changes[key] = next[key];
  }
  if (!Object.keys(changes).length) {
    $("liveStatus").textContent = "Live · Set " + (s.version || 1);
    return;
  }
  s.pending = next;
  $("liveStatus").textContent = "Sending changes…";
  s.ws.send(JSON.stringify({type: "settings", changes}));
}

function finishUpdate(s, msg) {
  if (!s.pending) return;
  const again = s.changedAgain;
  s.changedAgain = false;
  if (msg.type === "settings_error") {
    setPace(ranges.map(id => s.settings[id]));
    $("languages").value = s.settings.languages;
    $("terms").value = s.settings.terms.join(", ");
    $("terms").setCustomValidity("");
    $("liveStatus").textContent = msg.text;
    log(s, msg.text);
  } else {
    s.settings = s.pending;
    s.version = msg.version;
    $("liveStatus").textContent = "Live · Set " + msg.version + " queued";
    log(s, "Settings queued · Set " + msg.version);
  }
  s.pending = null;
  if (again && msg.type === "settings") updateLiveSettings();
}
