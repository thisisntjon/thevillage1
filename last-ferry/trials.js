(() => {
  "use strict";

  const panel = document.getElementById("story-trials");
  const engine = window.FerryEngine;
  if (!panel || !engine) return;

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function runNight(seed, directed) {
    let state = engine.create(seed);
    while (!state.ended) {
      state = engine.step(directed ? engine.autoNudge(state) : state);
    }
    return state;
  }

  function manifest(state) {
    return state.cast.filter(person => person.seat).map(person => person.id).join(",");
  }

  function firstDivergence(pair) {
    // Compare the travelers' responses. The DM's own cues differ by design.
    const choices = state => state.log.filter(event => event.kind !== "nudge" && event.kind !== "ending");
    const baseline = choices(pair.unaided);
    const directed = choices(pair.directed);
    return baseline.find(event => {
      const counterpart = directed.find(other => other.beat === event.beat);
      return counterpart && counterpart.text !== event.text;
    });
  }

  function storyCard(title, state) {
    const box = element("article", "trial-story");
    box.append(element("h3", "", title), element("p", "trial-ending", state.ending));
    const details = element("details", "trial-transcript");
    const list = element("ol", "");
    for (const event of state.log.filter(event => event.kind !== "ending")) {
      const row = element("li", "");
      row.append(element("time", "", event.clock), element("span", "", event.text));
      list.append(row);
    }
    details.append(element("summary", "", "Read the scene log"), list);
    box.append(details);
    return box;
  }

  panel.classList.add("panel");
  const head = element("div", "panel-head trial-head");
  const intro = element("div", "");
  intro.append(element("h2", "", "Story trials"), element("p", "trial-intro",
    "Play twelve seeds twice with local agents. See whose choices change when the dungeon master intervenes."));
  const runButton = element("button", "outline-button trial-run", "Run 12 pairs");
  head.append(intro, runButton);
  const results = element("div", "trial-results");
  results.hidden = true;
  const tally = element("p", "trial-tally");
  tally.setAttribute("role", "status");
  const picker = element("select", "");
  const selector = element("label", "trial-selector", "Inspect a pair ");
  selector.append(picker);
  const playSeed = element("a", "trial-play-seed", "Play this seed");
  playSeed.target = "_blank";
  playSeed.rel = "noopener";
  playSeed.setAttribute("aria-label", "Play this seed in a new tab");
  const actions = element("div", "trial-actions");
  actions.append(selector, playSeed);
  const toolbar = element("div", "trial-toolbar");
  toolbar.append(tally, actions);
  const hinge = element("p", "trial-hinge");
  const comparison = element("div", "trial-comparison");
  results.append(toolbar, hinge, comparison);
  panel.append(head, results);

  let pairs = [];
  function showPair() {
    const pair = pairs[Number(picker.value)];
    const url = new URL(window.location.href);
    url.searchParams.delete("variant");
    url.searchParams.set("seed", pair.seed);
    url.hash = "";
    playSeed.href = url.href;
    const fork = firstDivergence(pair);
    hinge.textContent = fork ? "The first traveler to act differently is " + fork.actor + " at " + fork.clock + "."
      : "The travelers make the same choices through midnight.";
    comparison.replaceChildren(storyCard("Travelers alone", pair.unaided), storyCard("With the dungeon master", pair.directed));
  }

  picker.addEventListener("change", showPair);
  runButton.addEventListener("click", () => {
    const random = window.crypto.getRandomValues(new Uint32Array(1))[0];
    pairs = Array.from({length: 12}, (_, index) => {
      const seed = ((random + index) >>> 0).toString(36).toUpperCase();
      return { seed, unaided: runNight(seed, false), directed: runNight(seed, true) };
    });
    const changed = pairs.filter(pair => manifest(pair.unaided) !== manifest(pair.directed));
    tally.textContent = changed.length + " of 12 passenger lists changed.";
    picker.replaceChildren(...pairs.map((pair, index) => {
      const option = element("option", "", "Seed " + pair.seed);
      option.value = String(index);
      return option;
    }));
    picker.selectedIndex = changed.length ? pairs.indexOf(changed[0]) : 0;
    showPair();
    results.hidden = false;
    runButton.textContent = "Run 12 new pairs";
  });
})();
