(() => {
  "use strict";
  const el = id => document.getElementById(id);
  const node = (tag, className, text) => {
    const n = document.createElement(tag);
    if (className) n.className = className;
    if (text !== undefined) n.textContent = text;
    return n;
  };
  const roman = ["I", "II", "III"];
  const runtimeMode = document.body?.dataset.runtime || "static";
  const localApiEnabled = runtimeMode === "local";
  const manifestUrl = document.body?.dataset.manifest || "static-data/manifest.json";
  const staticBase = manifestUrl.includes("/") ? manifestUrl.slice(0, manifestUrl.lastIndexOf("/") + 1) : "";
  const defaults = localApiEnabled
    ? {world: 17, take: 27, rehearsals: 0, chapter: 1}
    : {world: 17, take: 3, rehearsals: 1000, chapter: 2};
  const limits = {world: [0, 2147483647], take: [0, 2147483647], rehearsals: [0, 1000], chapter: [1, 2]};
  const rehearsalLabel = count => count.toLocaleString("en-US") + (count === 1 ? " rehearsal" : " rehearsals");
  const incoming = new URLSearchParams(location.search);
  const requestedFixtureId = incoming.get("fixture");
  const hasExplicitParams = ["world", "take", "rehearsals", "chapter", "answers", "nudge", "fixture"]
    .some(key => incoming.has(key));
  let config = {...defaults};
  for (const [key, range] of Object.entries(limits)) {
    const raw = incoming.get(key);
    const n = Number(raw);
    if (raw !== null && /^\d+$/.test(raw) && Number.isInteger(n) && n >= range[0] && n <= range[1]) config[key] = n;
  }
  if (config.chapter === 2 && incoming.get("answers") === "source-v1") config.answers = "source-v1";
  if (config.answers && incoming.get("nudge") === "leaf-v1") config.nudge = "leaf-v1";

  let manifest = null;
  let activeFixture = null;
  let data = null;
  let index = 0;
  let timer = null;
  let pending = null;
  let view = incoming.get("cast") === "before" ? "before" : "after";

  function pageQuery(settings, castView) {
    const query = new URLSearchParams();
    for (const key of ["world", "take", "rehearsals", "chapter", "answers", "nudge"]) {
      if (settings[key] !== undefined && settings[key] !== null && settings[key] !== "") {
        query.set(key, String(settings[key]));
      }
    }
    if (castView === "before" && settings.rehearsals > 0) query.set("cast", "before");
    return query;
  }

  function fixtureConfig(entry) {
    const next = {world: entry.world, take: entry.take, rehearsals: entry.rehearsals, chapter: entry.chapter};
    if (entry.answers) next.answers = entry.answers;
    if (entry.nudge) next.nudge = entry.nudge;
    return next;
  }

  function findStaticFixture(target, fixtureId = null) {
    if (!manifest?.productions?.length) return null;
    if (fixtureId) {
      const byId = manifest.productions.find(item => item.id === fixtureId);
      if (byId) return byId;
    }
    const exact = manifest.productions.find(item =>
      item.world === target.world && item.chapter === target.chapter && item.take === target.take &&
      item.rehearsals === target.rehearsals && (item.answers || undefined) === target.answers &&
      (item.nudge || undefined) === target.nudge
    );
    if (exact) return exact;
    const sameParams = manifest.productions.find(item =>
      item.chapter === target.chapter && (item.answers || undefined) === target.answers &&
      (item.nudge || undefined) === target.nudge
    );
    if (sameParams) return sameParams;
    return manifest.productions.find(item => item.id === manifest.default_production_id) || manifest.productions[0];
  }

  function renderLinks() {
    if (localApiEnabled) {
      const next = {...config, chapter: 2};
      if (config.answers) {
        delete next.answers;
        delete next.nudge;
      } else next.answers = "source-v1";
      el("answer-production").href = "fantasy.html?" + pageQuery(next, view);
      el("answer-production").textContent = config.answers ? "Play this take with archived rules" : "Play with source-aware answers";
      el("thousand-cast").href = "fantasy.html?" + pageQuery({...config, rehearsals: 1000}, view);
      el("thousand-cast").hidden = config.rehearsals === 1000;
      const replayLink = el("nudge-replay");
      replayLink.hidden = !config.answers;
      if (config.answers) {
        const other = {...config};
        if (config.nudge) delete other.nudge;
        else other.nudge = "leaf-v1";
        replayLink.href = "fantasy.html?" + pageQuery(other, view) + "#stage";
        replayLink.textContent = config.nudge ? "Replay with usual direction" : "Replay with the leaf invitation";
      }
      return;
    }

    const sourceTarget = config.answers
      ? findStaticFixture({world: 17, chapter: 2, take: 3, rehearsals: 1000})
      : findStaticFixture({world: 17, chapter: 2, take: 14, rehearsals: 0, answers: "source-v1"});
    if (sourceTarget) {
      el("answer-production").href = "fantasy.html?" + pageQuery(fixtureConfig(sourceTarget), "after");
      el("answer-production").textContent = config.answers
        ? "Play Silver Map Take 3 (archived rules)"
        : "Play Take 14 with source-aware answers";
    }
    const thousandTarget = findStaticFixture({world: 17, chapter: 2, take: 3, rehearsals: 1000});
    if (thousandTarget) {
      el("thousand-cast").href = "fantasy.html?" + pageQuery(fixtureConfig(thousandTarget), "after");
      el("thousand-cast").hidden = activeFixture?.id === thousandTarget.id;
    }
    const replayLink = el("nudge-replay");
    const counterpart = config.answers && manifest?.productions?.find(item =>
      item.world === config.world && item.chapter === config.chapter && item.take === config.take &&
      item.rehearsals === config.rehearsals && item.answers === config.answers &&
      (item.nudge || undefined) === (config.nudge ? undefined : "leaf-v1")
    );
    replayLink.hidden = !counterpart;
    if (counterpart) {
      replayLink.href = "fantasy.html?" + pageQuery(fixtureConfig(counterpart), view) + "#stage";
      replayLink.textContent = config.nudge ? "Replay with usual direction" : "Replay with the leaf invitation";
    }
  }

  function activeStory() {
    return view === "before" ? data.baselineStory : data.story;
  }

  function stop() {
    if (timer !== null) clearTimeout(timer);
    timer = null;
  }

  function controls() {
    const busy = Boolean(pending);
    const has = Boolean(data);
    const length = has ? activeStory().scenes.reduce((sum, scene) => sum + scene.events.length, 0) : 0;
    el("start").disabled = busy || !has;
    el("start").textContent = index > 0 && index < length ? "Return to performance" : "Begin performance";
    el("play").disabled = busy || !has;
    el("play").textContent = timer !== null ? "Pause" : index === length && length ? "Play again" : "Play";
    el("step").disabled = busy || !has || timer !== null || index >= length;
    el("rewind").disabled = busy || !has || index === 0;
    el("cast-view").disabled = busy;
    el("read-blind").disabled = busy || !has;
    if (localApiEnabled) {
      el("rehearse").disabled = busy || !has || config.rehearsals >= limits.rehearsals[1];
      const next = Math.min(8, limits.rehearsals[1] - config.rehearsals);
      el("rehearse").textContent = next > 0
        ? "Rehearse " + next + (next === 1 ? " take" : " takes")
        : rehearsalLabel(config.rehearsals) + " complete";
    } else if (config.rehearsals > 0) {
      el("rehearse").disabled = busy || !has;
      el("rehearse").textContent = view === "after" ? "Switch to Fresh cast (0)" : "Switch to Rehearsed (1,000)";
    } else {
      el("rehearse").disabled = busy || !has;
      el("rehearse").textContent = "Compare 0 vs. 1,000 rehearsals";
    }
  }

  function renderBook() {
    const {world, brief, story} = data;
    document.title = brief.title + " · Rehearsal Hall";
    el("world-heading").textContent = world.name + " · Chapter " + config.chapter
      + (config.answers ? " · Source-aware answers" : "") + (config.nudge ? " · Leaf invitation enabled" : "");
    el("title").textContent = brief.title;
    el("question").textContent = brief.question;
    el("summary").textContent = brief.summary;
    el("take-tag").textContent = "Take " + config.take;
    el("practice-tag").textContent = rehearsalLabel(config.rehearsals);
    renderLinks();
    el("world-rule").replaceChildren(node("strong", "", "Rule of the realm"), document.createTextNode(story.rule));
    el("target-title").textContent = brief.intendedEnding.title;
    el("target-text").textContent = brief.intendedEnding.text;
    const acts = brief.acts.map(act => {
      const row = node("section", "act");
      const body = node("div");
      body.append(node("h3", "", act.title), node("p", "act-goal", act.goal), node("p", "act-pressure", act.pressure));
      row.append(node("span", "act-number", "Act " + roman[act.number - 1]), body);
      return row;
    });
    el("acts").replaceChildren(...acts);
    const events = world.chronicle.map(event => {
      const li = node("li");
      li.id = "history-" + event.id;
      li.append(node("span", "year", "Year " + event.year), node("p", "", event.text));
      const parents = event.causes.map(cause => world.chronicle.find(item => item.id === cause)).filter(Boolean);
      if (parents.length) {
        const note = node("p", "causes", "Follows ");
        parents.forEach((parent, i) => {
          if (i) note.append(document.createTextNode(", "));
          const link = node("a", "", "year " + parent.year);
          link.href = "#history-" + parent.id;
          note.append(link);
        });
        li.append(note);
      }
      return li;
    });
    el("history").replaceChildren(...events);
  }

  function renderCast() {
    const openNames = new Set([...el("cast").querySelectorAll("details[open]")].map(item => item.dataset.name));
    const cast = data.brief.roles.map((role, i) => {
      const learning = data.castLearning[i];
      const privateFact = data.world.facts.find(fact => fact.id === role.privateFactId);
      const entry = node("details", "character");
      entry.dataset.name = role.name;
      entry.open = openNames.has(role.name);
      const header = node("summary");
      const label = node("span");
      label.append(node("span", "cast-name", role.name), node("span", "cast-role", role.role));
      const initial = node("span", "initial", role.name[0]);
      const icon = node("span", "expand-icon", "+");
      for (const symbol of [initial, icon]) symbol.setAttribute("aria-hidden", "true");
      header.append(initial, label, icon);
      entry.append(header, node("p", "", role.motive));
      if (privateFact) {
        const origin = node("p");
        origin.append(node("strong", "", "Private starting lore. "), document.createTextNode(privateFact.text),
          node("span", "source", "Source · " + privateFact.source));
        entry.append(origin);
      }
      const notebookLabel = config.answers ? "Backstage notebook" : "Known lore";
      entry.append(node("p", "notebook-note", notebookLabel + " · " + learning.knownBefore + " fresh / " + learning.knownAfter + " now"));
      if (learning.learnedFacts.length) {
        const list = node("ul", "fact-list");
        for (const fact of learning.learnedFacts) {
          const item = node("li", "", fact.text);
          item.append(node("span", "source", "Source · " + fact.source));
          const origin = fact.learnedFrom;
          const encounter = origin.method === "heard disclosure"
            ? "Heard " + origin.speaker + " at beat " + origin.event
            : "Studied the source for this role";
          item.append(node("span", "source", "Rehearsal " + origin.practice + " · " + encounter));
          list.append(item);
        }
        entry.append(list);
      }
      return entry;
    });
    el("cast").replaceChildren(...cast);
  }

  function renderComparison() {
    const target = el("comparison");
    const {before, after} = data.comparison;
    const table = node("table", "compare-table");
    const heading = table.createTHead().insertRow();
    for (const title of ["Same world and take", "Fresh cast", rehearsalLabel(config.rehearsals)]) {
      const th = node("th", "", title); th.scope = "col"; heading.append(th);
    }
    const body = table.createTBody();
    const baseline = data.baselineStory.metrics;
    const practiced = data.story.metrics;
    const totals = field => data.castLearning.reduce((n, actor) => n + actor[field], 0);
    const metrics = [
      [config.answers ? "Known facts in backstage notebooks" : "Known facts across cast notebooks", totals("knownBefore"), totals("knownAfter")],
      ["Different lore facts disclosed on stage", before.distinctLoreDisclosed, after.distinctLoreDisclosed],
      ...(config.answers ? [
        ["Replies to questions", baseline.engaged_replies, practiced.engaged_replies],
        ["Source-backed factual answers", baseline.factual_answers, practiced.factual_answers],
      ] : [
        ["Disclosures drawn from rehearsal", before.notebookUses.length, after.notebookUses.length],
        ["Questions answered", baseline.answered_questions, practiced.answered_questions],
      ]),
      ["Ensemble craft score / 4", before.score.toFixed(2), after.score.toFixed(2)],
    ];
    for (const [name, a, b] of metrics) {
      const row = body.insertRow();
      const th = node("th", "", name); th.scope = "row"; row.append(th);
      row.insertCell().textContent = a;
      row.insertCell().textContent = b;
    }
    target.replaceChildren(table,
      node("p", "source", config.answers
        ? "The craft score credits supported facts and direct answers about a speaker’s motives. It also measures cross-act callbacks, the deciding performer’s voice, and shared contributions."
        : "The craft score measures questions answered, cross-act callbacks, the deciding performer’s voice, and shared contributions. Judge the story itself by playing both casts."));
    if (config.answers) {
      target.append(node("p", "source", "On stage, a performer can cite their role card or a disclosure they witnessed in this take. Their rehearsal notebook stays backstage."));
    } else if (config.rehearsals > 0) {
      const checks = node("details", "isolation");
      checks.append(node("summary", "", "Compare practice and world knowledge separately"),
        node("p", "", "On this same take, trained acting with fresh notebooks scores " + data.comparison.craftOnly.score.toFixed(2)
          + " / 4. Fresh acting with rehearsed notebooks scores " + data.comparison.loreOnly.score.toFixed(2) + " / 4."));
      target.append(checks);
    }
    el("cast-mode").hidden = config.rehearsals === 0;
    el("cast-view").value = view;
  }

  function revealReference(id) {
    stop();
    controls();
    el("transcript").open = true;
    document.getElementById("beat-" + id)?.focus();
  }

  function evidenceButton(id, events) {
    const source = events.find(e => e.id === id);
    const b = node("button", "text-btn", source ? source.speaker + " · " + id : id);
    b.type = "button";
    b.addEventListener("click", () => revealReference(id));
    return b;
  }

  function renderStage() {
    const story = activeStory();
    const events = story.scenes.flatMap(scene => scene.events);
    const current = events[index - 1];
    const act = current ? story.scenes[current.scene - 1] : null;
    el("act-label").textContent = act ? "Act " + roman[act.number - 1] + " · " + act.title : "Before the curtain";
    el("beat-count").textContent = index + " / " + events.length;
    const progress = el("progress");
    progress.max = Math.max(1, events.length);
    progress.value = index;
    el("speaker").textContent = current?.speaker ?? "Opening scene";
    el("line").textContent = current?.text ?? story.opening;
    const refs = el("references");
    refs.replaceChildren();
    if (current?.loreSource) {
      const learned = current.fromNotebook
        && data.castLearning[current.actor].learnedFacts.find(fact => fact.id === current.factId);
      const label = learned ? "Notebook · Rehearsal " + learned.learnedFrom.practice : "Starting lore";
      refs.append(node("p", "source", label + " · " + current.loreSource));
    }
    if (current?.answerMode) {
      refs.append(node("p", "source", current.answerMode + " · " + current.answerSource));
    }
    const invitationResult = event => story.cast[event.target].name + (event.accepted ? " accepts the invitation." : " passes.");
    if (current?.kind === "dm_nudge") {
      refs.append(node("p", "source", invitationResult(current)));
    }
    if (current?.refs?.length) {
      refs.append(node("span", "", "Earlier in the performance "));
      current.refs.forEach(ref => refs.append(evidenceButton(ref, events)));
    }
    el("transcript").hidden = index === 0;
    el("transcript-label").textContent = "Played beats (" + index + ")";
    const list = events.slice(0, index).map(event => {
      const li = node("li");
      li.id = "beat-" + event.id;
      li.tabIndex = -1;
      li.append(node("strong", "", event.speaker + " · "), document.createTextNode(event.text));
      if (event.kind === "dm_nudge") li.append(node("span", "source", invitationResult(event)));
      return li;
    });
    el("played").replaceChildren(...list);
    const ended = index === events.length;
    el("outcome").hidden = !ended;
    if (ended) {
      const matches = story.ending.key === data.brief.intendedEnding.key;
      const results = view === "before" ? data.comparison.before.actResults : data.actResults;
      const goals = node("ul");
      for (const result of results) {
        const li = node("li", "", "Act " + roman[result.number - 1] + " · " + (result.met ? "Met" : "Unmet") + ": " + result.goal + " ");
        result.evidence.forEach(id => li.append(evidenceButton(id, events)));
        goals.append(li);
      }
      el("outcome").replaceChildren(node("h3", "", story.ending.title), node("p", "", story.ending.text),
        node("p", "source", "DM target · " + data.brief.intendedEnding.title + (matches ? " · Reached" : " · Different ending")), goals);
      if (story.ending.refs?.length) {
        const anchors = node("p", "source", "Beats behind this ending ");
        story.ending.refs.forEach(id => anchors.append(evidenceButton(id, events)));
        el("outcome").append(anchors);
      }
    }
    controls();
  }

  function renderEvidence(summary) {
    const host = el("evidence");
    const body = el("evidence-body");
    if (!host || !body || !summary) return;
    const grid = node("div", "findings-grid");
    const negCol = node("div", "finding-col");
    negCol.append(node("h3", "", "Negative findings & limits"));
    const negList = node("ul", "finding-list");
    for (const item of Object.values(summary.negative_findings || {})) {
      negList.append(node("li", "", item.headline));
    }
    negCol.append(negList);

    const posCol = node("div", "finding-col");
    posCol.append(node("h3", "", "Verified ablations & causal checks"));
    const posList = node("ul", "finding-list");
    for (const item of Object.values(summary.positive_ablations || {})) {
      posList.append(node("li", "", item.headline));
    }
    posCol.append(posList);

    grid.append(negCol, posCol);
    body.replaceChildren(
      node("p", "source", summary.measurement_conditions + " · Verified " + (summary.date || summary.generated_date) + "."),
      grid
    );
    host.hidden = false;
  }

  async function ensureManifest(signal) {
    if (manifest) return manifest;
    const response = await fetch(manifestUrl, {signal});
    if (!response.ok) throw new Error("Could not load static production manifest (HTTP " + response.status + ").");
    manifest = await response.json();
    if (manifest.study_summary) {
      fetch(staticBase + manifest.study_summary).then(r => r.ok ? r.json() : null).then(renderEvidence).catch(() => {});
    }
    return manifest;
  }

  function countBeats() { return activeStory().scenes.reduce((n, scene) => n + scene.events.length, 0); }
  function advance() {
    if (!data || pending) return;
    index = Math.min(index + 1, countBeats());
    if (index === countBeats()) stop();
    renderStage();
  }
  function play() {
    if (pending || !data) return;
    if (timer !== null) { stop(); controls(); return; }
    if (index === countBeats()) index = 0;
    function tick() {
      timer = null;
      advance();
      if (index < countBeats()) timer = setTimeout(tick, 3700);
      controls();
    }
    tick();
  }

  async function load(next, reason = "", fixtureId = null) {
    stop();
    if (pending) pending.abort();
    const controller = new AbortController();
    pending = controller;
    const timerId = setTimeout(() => controller.abort(), 45000);
    controls();
    el("message").textContent = reason || "Preparing the director’s book…";
    el("connection").hidden = true;
    try {
      let incomingData;
      let resolvedConfig = next;
      if (localApiEnabled) {
        const query = new URLSearchParams(Object.entries(next));
        const response = await fetch("/api/fantasy?" + query, {signal: controller.signal});
        if (!response.ok) throw new Error("The game server could not prepare this production (HTTP " + response.status + ").");
        incomingData = await response.json();
      } else {
        await ensureManifest(controller.signal);
        const chosen = findStaticFixture(next, fixtureId);
        if (!chosen) throw new Error("No static productions were found in the manifest.");
        activeFixture = chosen;
        resolvedConfig = fixtureConfig(chosen);
        const response = await fetch(staticBase + chosen.path, {signal: controller.signal});
        if (!response.ok) throw new Error("Could not load static production fixture (HTTP " + response.status + ").");
        incomingData = await response.json();
      }
      if (pending !== controller) return;
      data = incomingData;
      config = resolvedConfig;
      index = 0;
      if (config.rehearsals === 0) view = "after";
      el("transcript").open = false;
      renderBook(); renderCast(); renderComparison(); renderStage();
      try {
        history.replaceState(null, "", location.pathname + "?" + pageQuery(config, view) + location.hash);
      } catch { /* Non-origin URLs skip history rewrite. */ }
      el("production").hidden = false;
      if (!reason && ["#silver-map", "#stage"].includes(location.hash)) el(location.hash.slice(1)).scrollIntoView();
      el("message").textContent = reason ? "Scene ready · " + data.world.name + " · " + rehearsalLabel(config.rehearsals) + "." : "";
    } catch (error) {
      if (pending !== controller) return;
      el("error-text").textContent = error.name === "AbortError" ? "The production request timed out. Try loading the hall again." : error.message;
      el("connection").hidden = false;
      el("message").textContent = "";
      if (!data) el("title").textContent = "Fantasy rehearsal hall";
    } finally {
      clearTimeout(timerId);
      if (pending === controller) { pending = null; controls(); }
    }
  }

  el("play").addEventListener("click", play);
  el("step").addEventListener("click", advance);
  el("rewind").addEventListener("click", () => { stop(); index = 0; renderStage(); });
  el("start").addEventListener("click", () => { el("performance").focus(); if (timer === null) play(); });
  el("cast-view").addEventListener("change", () => {
    stop(); view = el("cast-view").value; index = 0; renderStage(); renderLinks();
    try { history.replaceState(null, "", location.pathname + "?" + pageQuery(config, view) + location.hash); } catch {}
  });
  el("rehearse").addEventListener("click", () => {
    if (localApiEnabled) {
      load({...config, rehearsals: Math.min(limits.rehearsals[1], config.rehearsals + 8)}, "Rehearsing the company…");
      return;
    }
    if (config.rehearsals > 0) {
      stop();
      view = view === "after" ? "before" : "after";
      el("cast-view").value = view;
      index = 0;
      renderStage();
      renderLinks();
      try { history.replaceState(null, "", location.pathname + "?" + pageQuery(config, view) + location.hash); } catch {}
    } else {
      load({world: 17, chapter: 2, take: 3, rehearsals: 1000}, "Loading 0 vs. 1,000 comparison…", "w17-c2-t3-r1000");
    }
  });
  el("retry").addEventListener("click", () => load(config, "", activeFixture?.id || null));

  function setAnswerSetting() {
    el("answer-setting").hidden = el("chapter-input").value !== "2";
    el("answers-input").disabled = el("answer-setting").hidden;
    el("nudge-setting").hidden = el("answer-setting").hidden || el("answers-input").value !== "source-v1";
    el("nudge-input").disabled = el("nudge-setting").hidden;
    if (el("nudge-input").disabled) el("nudge-input").value = "";
  }

  function updateFixtureDesc() {
    const entry = manifest?.productions?.find(item => item.id === el("fixture-input").value);
    el("fixture-desc").textContent = entry ? entry.description : "";
  }

  el("settings").addEventListener("click", () => {
    stop(); controls();
    if (localApiEnabled) {
      el("fixture-setting").hidden = true;
      el("fixture-desc").hidden = true;
      el("live-fields").hidden = false;
      el("random").hidden = false;
      for (const key of Object.keys(limits)) el(key + "-input").value = config[key];
      el("answers-input").value = config.answers ?? "";
      el("nudge-input").value = config.nudge ?? "";
      setAnswerSetting();
    } else if (manifest?.productions?.length) {
      el("live-fields").hidden = true;
      el("random").hidden = true;
      el("fixture-setting").hidden = false;
      el("fixture-desc").hidden = false;
      el("fixture-input").replaceChildren(...manifest.productions.map(item => new Option(item.label, item.id)));
      if (activeFixture) el("fixture-input").value = activeFixture.id;
      updateFixtureDesc();
    }
    el("setup").showModal();
  });
  el("fixture-input").addEventListener("change", updateFixtureDesc);
  el("close").addEventListener("click", () => el("setup").close());
  el("chapter-input").addEventListener("change", setAnswerSetting);
  el("answers-input").addEventListener("change", setAnswerSetting);
  el("random").addEventListener("click", () => {
    el("world-input").value = crypto.getRandomValues(new Uint32Array(1))[0] % 2147483648;
    el("rehearsals-input").value = 0;
  });
  el("form").addEventListener("submit", event => {
    event.preventDefault();
    if (!localApiEnabled) {
      const selectedId = el("fixture-input").value;
      const entry = manifest?.productions?.find(item => item.id === selectedId);
      el("setup").close();
      if (entry) load(fixtureConfig(entry), "Loading featured production…", entry.id);
      return;
    }
    const fields = new FormData(el("form"));
    const next = Object.fromEntries(Object.keys(limits).map(key => [key, Number(fields.get(key))]));
    if (next.chapter === 2 && fields.get("answers") === "source-v1") next.answers = "source-v1";
    if (next.answers && fields.get("nudge") === "leaf-v1") next.nudge = "leaf-v1";
    el("setup").close(); load(next, "Setting the scene…");
  });

  let readingRequest = null;
  let reading = null;
  let ballot = null;
  const revealedWorlds = new Set();
  const letter = i => String.fromCharCode(65 + i);

  function normalizeBallot(payload) {
    if (payload.schema_version === "blind-ballot.v1" && Array.isArray(payload.choices)) {
      const firstTranscript = payload.choices[0]?.transcript || [];
      return {
        ballotId: payload.ballot_id,
        worldSeed: config.world,
        promptQuestion: payload.prompt_question,
        fixedOrder: true,
        arms: payload.choices.map((choice, idx) => {
          const metrics = choice.reveal?.metrics || {};
          const replyBeat = choice.transcript?.[choice.transcript.length - 1] || firstTranscript[0] || {line: ""};
          return {
            arm_id: metrics.case_id || choice.reveal?.arm_name || ("choice-" + idx),
            blindLabel: choice.blind_label || ("Option " + letter(idx)),
            headline: choice.headline || ("Reply " + letter(idx)),
            text: replyBeat.line || "",
            title: metrics.condition_title || choice.reveal?.arm_name || "",
            setup: choice.reveal?.causal_summary || metrics.setup || "",
            answerSource: metrics.answer_source || choice.reveal?.arm_name || "",
            sourceSpeaker: metrics.source_speaker || "",
            sourceEventId: metrics.source_event_id || "",
            questionId: metrics.question_id || "",
            answerMode: metrics.answer_mode || "",
            factualCredit: Boolean(metrics.factual_credit),
            sourceText: metrics.source_text || "",
            legacyAnswerCredit: Boolean(metrics.legacy_answer_credit),
            receiptSha256: choice.reveal?.sha256 || "",
          };
        }),
      };
    }
    const cases = [...payload.cases, payload.archived];
    return {
      ballotId: "silver-map-readthrough-w" + payload.worldSeed,
      worldSeed: payload.worldSeed,
      promptQuestion: payload.asker + " asks " + payload.speaker + ", “" + payload.question + "”",
      fixedOrder: false,
      arms: cases.map((reply, idx) => ({
        arm_id: reply.id,
        blindLabel: "Option " + letter(idx),
        headline: "Reply " + letter(idx),
        text: reply.text,
        title: reply.title,
        setup: reply.setup,
        answerSource: reply.answerSource,
        sourceSpeaker: reply.sourceSpeaker,
        sourceEventId: reply.sourceEventId,
        questionId: reply.questionId,
        answerMode: reply.answerMode,
        factualCredit: reply.factualCredit,
        sourceText: reply.sourceText,
        legacyAnswerCredit: reply.legacyAnswerCredit,
        receiptSha256: "",
      })),
    };
  }

  function drawReplies(showSources) {
    el("reply-cards").replaceChildren(...reading.arms.map((reply, i) => {
      const card = node("article", "reply-card");
      const label = reply.blindLabel || ("Option " + letter(i));
      card.append(node("h3", "", label + (showSources ? " · " + reply.title : "")));
      if (showSources) card.append(node("p", "source", reply.setup));
      card.append(node("blockquote", "", reply.text));
      if (showSources) {
        const receipt = [reply.answerSource];
        if (reply.sourceSpeaker) receipt.push(reply.sourceSpeaker);
        if (reply.sourceEventId) receipt.push("beat " + reply.sourceEventId);
        card.append(node("p", "source", receipt.filter(Boolean).join(" · ")),
          node("p", "source", "Question " + reply.questionId + " · " + reply.answerMode + " · "
            + (reply.factualCredit ? "Factual credit earned" : "No factual credit")));
        if (reply.receiptSha256) {
          card.append(node("p", "source", "Receipt SHA-256 · " + reply.receiptSha256.slice(0, 16)));
        }
        if (reply.sourceText) {
          const disclosure = node("details");
          disclosure.append(node("summary", "", "Read the cited disclosure"), node("blockquote", "", reply.sourceText));
          card.append(disclosure);
        }
        if (reply.legacyAnswerCredit) card.append(node("p", "source", "The archived rules counted this line as an answer."));
      }
      return card;
    }));
  }

  el("read-blind").addEventListener("click", async () => {
    stop(); controls();
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 15000);
    readingRequest = controller;
    reading = null; ballot = null;
    el("reading-question").textContent = "";
    el("reply-cards").replaceChildren();
    el("reader-ballot").hidden = true;
    el("download-reading").hidden = true;
    el("reveal-reading").hidden = true;
    el("reading-status").textContent = "Opening the map room…";
    el("reading").showModal();
    try {
      let url;
      if (localApiEnabled) {
        url = "/api/fantasy/answers?world=" + config.world;
      } else {
        await ensureManifest(controller.signal);
        url = staticBase + (manifest.silver_map_ballot || "silver-map-blind-ballot.json");
      }
      const response = await fetch(url, {signal: controller.signal});
      if (!response.ok) throw new Error("The readthrough could not load (HTTP " + response.status + ").");
      const raw = await response.json();
      if (readingRequest !== controller) return;
      const normalized = normalizeBallot(raw);
      const arms = [...normalized.arms];
      if (!normalized.fixedOrder) {
        for (let i = arms.length - 1; i > 0; i--) {
          const j = Math.floor(Math.random() * (i + 1));
          [arms[i], arms[j]] = [arms[j], arms[i]];
        }
      }
      reading = {...normalized, arms};
      el("reading-question").textContent = reading.promptQuestion;
      drawReplies(false);
      for (const id of ["reader-relevance", "reader-voice"]) {
        const choices = [["", "Choose an answer"], ...arms.map((arm, i) => [arm.blindLabel || ("Option " + letter(i)), arm.blindLabel || ("Option " + letter(i))]),
          ["TIE", "Tie"], ["NEITHER", "None of the replies"], ["SKIP", "Skip this question"]];
        el(id).replaceChildren(...choices.map(([value, label]) => new Option(label, value)));
      }
      el("reader-ballot").hidden = false;
      el("reveal-reading").hidden = false;
      el("reading-status").textContent = "You can save a reading before revealing the scenes.";
    } catch (error) {
      if (readingRequest === controller) el("reading-status").textContent =
        (error.name === "AbortError" ? "The readthrough timed out." : error.message) + " Close the readthrough to try again.";
    } finally {
      clearTimeout(timeout);
      if (readingRequest === controller) readingRequest = null;
    }
  });
  el("close-reading").addEventListener("click", () => el("reading").close());
  el("reading").addEventListener("close", () => {
    readingRequest?.abort(); readingRequest = null;
  });
  el("reader-ballot").addEventListener("submit", event => {
    event.preventDefault();
    if (!reading || el("reader-ballot").hidden) return;
    const recordedDate = new Date().toISOString().slice(0, 10);
    ballot = {
      schema_version: "blind-ballot.v1",
      project_id: "lanternhold",
      ballot_id: reading.ballotId,
      date: recordedDate,
      source_labels_hidden: true,
      sources_previously_revealed: revealedWorlds.has(reading.worldSeed),
      presentation_order: reading.arms.map((arm, i) => ({
        blind_label: arm.blindLabel || ("Option " + letter(i)),
        arm_id: arm.arm_id,
      })),
      responses: {
        relevance: el("reader-relevance").value,
        voice: el("reader-voice").value,
      },
    };
    try {
      localStorage.setItem("lanternhold/reading/" + crypto.randomUUID(), JSON.stringify(ballot));
      el("reading-status").textContent = "Saved on this device. Reveal the sources to download your reading.";
    } catch {
      el("reading-status").textContent = "Device storage is unavailable. Reveal the sources to download your reading before closing.";
    }
    el("reader-ballot").hidden = true;
    el("reveal-reading").focus();
  });
  el("reveal-reading").addEventListener("click", () => {
    if (!reading) return;
    revealedWorlds.add(reading.worldSeed);
    drawReplies(true);
    el("reveal-reading").hidden = true;
    el("reader-ballot").hidden = true;
    el("download-reading").hidden = !ballot;
    el("reading-status").textContent = "Scenes and sources revealed.";
    el(ballot ? "download-reading" : "close-reading").focus();
  });
  el("download-reading").addEventListener("click", () => {
    if (!ballot) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify(ballot, null, 2)], {type: "application/json"}));
    const link = node("a");
    link.href = url; link.download = "lanternhold-reading-" + reading.worldSeed + ".json"; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });

  document.addEventListener("visibilitychange", () => { if (document.hidden) { stop(); controls(); } });
  load(config, "", hasExplicitParams ? requestedFixtureId : null);
})();
