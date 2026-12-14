(() => {
  "use strict";

  const $ = id => document.getElementById(id);
  const engine = window.FerryEngine;
  if (!engine) {
    $("message").textContent = "The story engine could not load. Open index.html from the complete last-ferry folder.";
    document.querySelectorAll("button, input").forEach(control => { control.disabled = true; });
    return;
  }

  const localApiEnabled = document.body?.dataset.runtime === "local";
  const historyKey = "bracken-quay.runs.v1";
  let history = [];
  try {
    const saved = JSON.parse(localStorage.getItem(historyKey) || "[]");
    if (Array.isArray(saved)) history = saved.filter(run =>
      typeof run?.ending === "string" && typeof run?.aboard === "string" &&
      typeof run?.ashore === "string" && typeof run?.seed === "string"
    ).slice(0, 12);
  } catch { /* Run history remains available in memory. */ }

  function freshSeed() {
    const words = new Uint32Array(1);
    window.crypto.getRandomValues(words);
    return words[0].toString(36).toUpperCase().padStart(7, "0");
  }

  const params = new URLSearchParams(location.search);
  const requestedSeed = params.get("seed")?.trim().slice(0, 64);
  const variants = window.FerryVariants;
  const variantNumber = /^(?:[1-9][0-9]?|100)$/;
  if (!variants && variantNumber.test(params.get("variant"))) {
    $("message").textContent = "This replay needs variants.js from the complete last-ferry folder.";
    document.querySelectorAll("button, input").forEach(control => { control.disabled = true; });
    return;
  }
  function validVariant(value) {
    return variants && variantNumber.test(String(value)) ? Number(value) : null;
  }
  let variant = validVariant(params.get("variant"));
  function opening(seed) {
    return variant ? engine.create("3", variants.profiles(variant)) : engine.create(seed);
  }
  let state = opening(requestedSeed || "3");
  let activeLog = null;
  let runToken = 0;
  let timer = null;
  let pending = null;
  let busy = false;
  let playing = false;
  let auto = false;
  let modelMode = false;
  let modelName = "";
  let modelFailed = false;
  const agentModesUsed = new Set();
  const make = (tag, className, content) => {
    const item = document.createElement(tag);
    if (className) item.className = className;
    if (content !== undefined) item.textContent = content;
    return item;
  };

  function colorFor(element, index) {
    element.classList.add(index >= 0 && index < 4 ? "tone-" + index : "tone-x");
  }

  function describeModel() {
    $("model-mode").textContent = variant ? "Local agents · experiment replay" : modelFailed ? "Local agents · model unavailable" :
      modelMode ? "Model agents · " + modelName : "Local agents";
  }

  function notify(message) {
    $("message").textContent = message;
  }

  function renderLog() {
    if (activeLog === state.log) return;
    const list = $("scene-list");
    const atEnd = list.scrollHeight - list.clientHeight - list.scrollTop < 30;
    const fragment = document.createDocumentFragment();
    for (const event of state.log) {
      if (state.ended && event.kind === "ending") continue;
      const row = make("li", "scene");
      colorFor(row, state.cast.findIndex(person => person.name === event.actor));
      const time = make("time", "", event.clock);
      const rail = make("span", "rail");
      rail.setAttribute("aria-hidden", "true");
      const copy = make("div", "scene-copy");
      copy.append(make("b", "", event.actor || "Bracken Quay"), make("p", "", event.text));
      row.append(time, rail, copy);
      fragment.append(row);
    }
    list.replaceChildren(fragment);
    if (atEnd) list.scrollTop = list.scrollHeight;
    activeLog = state.log;
  }

  function renderCast() {
    const fragment = document.createDocumentFragment();
    for (const [index, person] of state.cast.entries()) {
      const item = make("li");
      const button = make("button", "traveler");
      button.dataset.person = person.id;
      button.setAttribute("aria-label", "Inspect " + person.name + (person.seat ? ", aboard" : ""));
      colorFor(button, index);
      const initials = person.name.split(" ").map(part => part.charAt(0)).join("");
      const avatar = make("span", "avatar", initials);
      avatar.setAttribute("aria-hidden", "true");
      const names = make("span", "traveler-names");
      names.append(make("strong", "", person.name), make("small", "", person.role));
      button.append(avatar, names);
      if (person.seat) button.append(make("span", "seat-tag", "Aboard"));
      const arrow = make("span", "chevron", "›");
      arrow.setAttribute("aria-hidden", "true");
      button.append(arrow);
      item.append(button);
      fragment.append(item);
    }
    $("cast-list").replaceChildren(fragment);
  }

  function renderNudges() {
    $("nudge-remaining").textContent = state.remainingNudges + (state.remainingNudges === 1 ? " nudge left." : " nudges left.");
    $("nudge-hint").textContent = variant ?
      "The experiment lights the ward lamp after scene " + variants.schedule[0].afterBeat +
      " and opens the signal house after scene " + variants.schedule[1].afterBeat + "." :
      "Change the circumstances and watch who responds.";
    const choices = state.ended || variant ? [] : engine.nudges(state);
    const fragment = document.createDocumentFragment();
    for (const option of choices) {
      const button = make("button", "nudge");
      button.dataset.nudge = option.id;
      button.disabled = busy || state.remainingNudges <= 0;
      button.append(make("b", "", option.label), make("small", "", option.description));
      fragment.append(button);
    }
    $("nudge-list").replaceChildren(fragment);
    $("nudge-list").hidden = !choices.length;
  }

  function renderControls() {
    const label = state.ended ? "Replay episode" : playing ? "Pause episode" : state.beat ? "Continue episode" : "Play episode";
    $("play-label").textContent = label;
    document.querySelector(".play-mark").textContent = playing ? "Ⅱ" : state.ended ? "↻" : "▶";
    $("play-button").disabled = busy && !playing;
    $("step-button").disabled = busy || playing || state.ended;
    $("step-label").textContent = busy && modelMode && !variant ? "Thinking…" : "Step";
    $("step-button").setAttribute("aria-label", "Advance one scene");
    document.querySelector(".chronicle").setAttribute("aria-busy", String(busy));
    $("nudge-list").querySelectorAll("button").forEach(button => {
      button.disabled = busy || state.ended || state.remainingNudges <= 0;
    });
    $("auto-toggle").disabled = Boolean(variant) || busy || state.ended || state.remainingNudges <= 0;
    $("auto-toggle").checked = variant ? false : auto;
  }

  function render() {
    // Preserve keyboard focus when a live update replaces controls.
    const focusedPerson = document.activeElement?.dataset.person;
    const focusedNudge = document.activeElement?.dataset.nudge;
    $("clock").textContent = state.clock;
    const occupied = state.cast.filter(person => person.seat).length;
    $("seats").textContent = occupied + "/" + state.seats;
    const marks = Array.from({length: state.seats}, (_, i) => make("i", i < occupied ? "occupied" : ""));
    $("seat-marks").replaceChildren(...marks);
    $("episode-label").textContent = variant ? "Emotion study · Variant " + variant : "Midnight crossing";
    $("seed").textContent = "Seed " + state.seed + (variant ? " · Variant " + variant : "");
    $("replay-label").textContent = variant ? "Replay variant" : "Replay seed";
    $("scene-index").textContent = "Scene " + state.beat + " / " + state.maxBeats;
    $("history-count").textContent = history.length;
    $("ending").hidden = !state.ended;
    $("ending-text").textContent = state.ending || "";
    renderLog();
    renderCast();
    renderNudges();
    renderControls();
    describeModel();
    window.dispatchEvent(new CustomEvent("ferry:state", {detail: {state, variant}}));
    if (focusedPerson || focusedNudge) {
      const target = Array.from(document.querySelectorAll("[data-person], [data-nudge]")).find(
        item => (focusedPerson && item.dataset.person === focusedPerson) || (focusedNudge && item.dataset.nudge === focusedNudge)
      );
      (target && !target.disabled ? target : $("play-button")).focus({preventScroll: true});
    }
  }

  function stop() {
    ++runToken;
    clearTimeout(timer);
    timer = null;
    if (pending) pending.abort();
    pending = null;
    busy = false;
    playing = false;
    renderControls();
  }

  function restart(seed, nextVariant = null) {
    stop();
    const previousVariant = variant;
    variant = validVariant(nextVariant);
    if (previousVariant !== variant) {
      const url = new URL(location.href);
      if (variant) {
        url.searchParams.delete("seed");
        url.searchParams.set("variant", String(variant));
      } else {
        url.searchParams.delete("variant");
        url.searchParams.set("seed", seed);
      }
      try { window.history.replaceState(null, "", url); }
      catch {
        // File origins can require a navigation to change the query.
        window.location.replace(url);
        return;
      }
    }
    state = opening(seed);
    if (localApiEnabled && !variant && !modelStatus) modelStatus = probeModel();
    activeLog = null;
    agentModesUsed.clear();
    $("scene-announcement").textContent = "";
    $("scene-list").scrollTop = 0;
    notify("");
    render();
  }

  function recordEnding() {
    const names = onboard => state.cast.filter(person => person.seat === onboard).map(person => person.name).join(", ");
    history.unshift({
      seed: String(state.seed), variant, ending: state.ending || "", aboard: names(true), ashore: names(false),
      used: 2 - state.remainingNudges, mode: [...agentModesUsed].join(" / ")
    });
    history = history.slice(0, 12);
    try { localStorage.setItem(historyKey, JSON.stringify(history)); } catch { /* Memory-only history. */ }
  }

  async function chooseAction(scene, token) {
    if (!localApiEnabled) return undefined;
    await modelStatus;
    if (token !== runToken || !modelMode) return undefined;
    const decision = engine.options(scene);
    if (!decision.actions.length) return undefined;
    const actor = scene.cast.find(person => person.id === decision.actorId);
    const controller = new AbortController();
    pending = controller;
    const timeout = setTimeout(() => controller.abort(), 45000);
    try {
      const response = await fetch("/api/decide", {
        method: "POST", headers: {"Content-Type": "application/json"}, signal: controller.signal,
        body: JSON.stringify({
          actor: actor?.name || String(decision.actorId), context: decision.context,
          actions: decision.actions.map(({id, label}) => ({id, label}))
        })
      });
      if (!response.ok) throw new Error("Decision service unavailable");
      const answer = await response.json();
      if (!decision.actions.some(action => answer.actionId === action.id)) throw new Error("Unrecognized action");
      return {actionId: answer.actionId, dialogue: typeof answer.dialogue === "string" ? answer.dialogue : ""};
    } catch {
      if (token !== runToken) return undefined;
      modelMode = false;
      modelFailed = true;
      describeModel();
      notify("The model connection was unavailable. Local agents are continuing this episode.");
      return undefined;
    } finally {
      clearTimeout(timeout);
      if (pending === controller) pending = null;
    }
  }

  async function advance() {
    if (busy || state.ended) return;
    const token = runToken;
    busy = true;
    renderControls();
    try {
      // Commit the automatic nudge and decision together, so pausing mid-request
      // cannot spend a nudge without advancing the corresponding scene.
      const scene = variant ? variants.prepareBeat(state, engine) : auto ? engine.autoNudge(state) : state;
      const decision = variant ? undefined : await chooseAction(scene, token);
      if (token !== runToken) return;
      state = engine.step(scene, decision?.actionId, decision?.dialogue);
      agentModesUsed.add(decision ? "Model" : "Local");
      if (state.ended) {
        playing = false;
        recordEnding();
        notify("The crossing has ended. This episode is now in run history.");
      } else {
        const last = state.log[state.log.length - 1];
        if (last) $("scene-announcement").textContent = last.actor + " · " + last.text;
        if (!modelFailed) notify("");
      }
    } catch {
      playing = false;
      notify("This scene could not advance. Replay the seed to restart the episode.");
    } finally {
      if (token === runToken) {
        busy = false;
        render();
        if (playing && !state.ended) timer = setTimeout(advance, 2100);
      }
    }
  }

  function showPerson(id) {
    const person = state.cast.find(passenger => passenger.id === id);
    if (!person) return;
    if (playing || busy) stop();
    $("detail-label").textContent = person.role;
    $("detail-title").textContent = person.name;
    const details = document.createDocumentFragment();
    for (const [label, value] of [["Location", person.location], ["Goal", person.goal], ["Loyalty", person.loyalty]]) {
      if (value) details.append(make("h3", "", label), make("p", "", value));
    }
    if (person.traits) {
      details.append(make("h3", "", "Emotion and humor"));
      const traits = make("dl", "traits");
      for (const name of ["Empathy", "Anxiety", "Resolve", "Humor"]) {
        const field = make("div");
        field.append(make("dt", "", name), make("dd", "", person.traits[name.toLowerCase()] + " / 100"));
        traits.append(field);
      }
      details.append(traits);
    }
    details.append(make("h3", "", "Memories"));
    if (person.memory?.length) {
      const list = make("ul", "memory-list");
      person.memory.forEach(memory => list.append(make("li", "", memory)));
      details.append(list);
    } else {
      details.append(make("p", "", "No memories recorded this evening."));
    }
    $("detail-content").replaceChildren(details);
    $("details-dialog").showModal();
  }

  function showHistory() {
    if (playing || busy) stop();
    const fragment = document.createDocumentFragment();
    if (!history.length) fragment.append(make("p", "", "Finish a crossing to see its ending here. Replay its seed and try a different nudge to compare outcomes."));
    for (const [index, run] of history.entries()) {
      const entry = make("details", "history-entry");
      entry.open = index < 2;
      const runVariant = validVariant(run.variant);
      const roundLabel = runVariant ? "Variant " + runVariant + " · Seed " + run.seed : "Seed " + run.seed;
      entry.append(make("summary", "", roundLabel + (index === 0 ? " · Most recent" : "")),
        make("p", "history-meta", (run.mode || "Local") + " agents · " + run.used + (run.used === 1 ? " nudge" : " nudges")),
        make("p", "", run.ending),
        make("p", "", "Aboard · " + (run.aboard || "No travelers")),
        make("p", "", "Ashore · " + (run.ashore || "No travelers")));
      const replay = make("button", "text-button", runVariant ? "↻ Replay this variant" : "↻ Replay this seed");
      replay.addEventListener("click", () => { $("history-dialog").close(); restart(run.seed, runVariant); $("play-button").focus(); });
      entry.append(replay);
      fragment.append(entry);
    }
    $("history-content").replaceChildren(fragment);
    $("history-dialog").showModal();
  }

  $("play-button").addEventListener("click", () => {
    if (playing) { stop(); return; }
    if (state.ended) restart(state.seed, variant);
    playing = true;
    advance();
  });
  $("step-button").addEventListener("click", advance);
  $("new-button").addEventListener("click", () => restart(freshSeed()));
  $("replay-button").addEventListener("click", () => restart(state.seed, variant));
  $("auto-toggle").addEventListener("change", event => { if (!variant) auto = event.target.checked; });
  $("cast-list").addEventListener("click", event => {
    const button = event.target.closest("[data-person]");
    if (button) showPerson(button.dataset.person);
  });
  $("nudge-list").addEventListener("click", event => {
    const button = event.target.closest("[data-nudge]");
    if (!button || button.disabled || busy || state.ended || variant) return;
    const updated = engine.nudge(state, button.dataset.nudge);
    if (updated === state) return;
    state = updated;
    const last = state.log[state.log.length - 1];
    notify(last?.text || "Dungeon master nudge applied.");
    render();
  });
  $("history-button").addEventListener("click", showHistory);
  document.querySelectorAll("[data-close]").forEach(button => button.addEventListener("click", () => button.closest("dialog").close()));
  document.addEventListener("visibilitychange", () => { if (document.hidden && playing) stop(); });
  render();
  describeModel();

  async function probeModel() {
    if (!localApiEnabled) return;
    if (location.protocol !== "http:" && location.protocol !== "https:") return;
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 3000);
    try {
      const response = await fetch("/api/status", {signal: controller.signal});
      const status = response.ok ? await response.json() : null;
      if (status?.available && !modelFailed) {
        modelMode = true;
        modelName = status.model || "Connected";
        describeModel();
        renderControls();
      }
    } catch { /* Static servers still support local agents. */ }
    finally { clearTimeout(timeout); }
  }
  let modelStatus = localApiEnabled && !variant ? probeModel() : null;
})();
