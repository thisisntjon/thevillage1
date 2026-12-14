"use strict";
const $ = id => document.getElementById(id);
const params = new URLSearchParams(location.search);
const modes = ["funeral", "practice", "compare"];
const state = {view:"funeral", generation:0, tracks:[], cursor:0, timer:null, playing:false,
               busy:false, practiceStage:0, lastPractice:null, report:null};
try {
  const previous = Number(sessionStorage.getItem("story-rehearsals"));
  if (Number.isInteger(previous) && previous > 0 && previous <= 480) state.practiceStage = previous;
} catch { /* Session storage is optional. */ }
const selected = {funeral:0, compare:state.practiceStage || 240};
const initialStage = params.get("stage");
if (initialStage && /^\d+$/.test(initialStage) && Number(initialStage) <= 480) {
  if (params.get("view") === "compare") selected.compare = Number(initialStage);
  else selected.funeral = Number(initialStage);
}
if (/^-?\d{1,39}$/.test(params.get("seed") || "")) $("seed").value = params.get("seed");

function el(tag, value, cls) {
  const node = document.createElement(tag);
  if (value != null) node.textContent = value;
  if (cls) node.className = cls;
  return node;
}
function choices(select, items, value) {
  select.replaceChildren(...items.map(([id,label]) => new Option(label, id)));
  select.value = String(value);
}
async function post(data) {
  const r = await fetch("/api/story", {method:"POST",headers:{"Content-Type":"application/json"},
                                       body:JSON.stringify(data)});
  if (!r.ok) {
    const details = await r.json().catch(() => ({}));
    throw new Error(details.error || "Could not load the story.");
  }
  return r.json();
}
function stageText(n) {return n ? n + " rehearsals" : "Untrained";}
function configureStages() {
  if (state.view === "practice") {
    const current = state.practiceStage;
    const points = [...new Set([0, current, 240])].filter(n => n < 480);
    const start = points.includes(current) ? current : 0;
    choices($("start"), points.map(n => [n, n === 0 ? "Fresh cast" : "After " + stageText(n)]), start);
    clampCount();
  } else {
    const picked = selected[state.view];
    const points = [...new Set([0, 24, 60, 120, 240, state.practiceStage, picked])].sort((a,b) => a-b);
    choices($("checkpoint"), points.map(n => [n,stageText(n)]), picked);
  }
}
function clampCount() {
  const available = 480 - Number($("start").value);
  const count = Number($("count").value);
  const amounts = [...new Set([1,12,24].map(n => Math.min(n,available)))];
  choices($("count"), amounts.map(n => [n,n]), amounts.includes(count) ? count : amounts[0]);
}
function pausePlayback() {
  clearTimeout(state.timer);
  state.timer = null;
  state.playing = false;
  $("play").textContent = "Play";
}
function flatten(story, label) {
  const beats = story.scenes.flatMap(scene => scene.events.map(event => ({...event,chapter:scene.title})));
  return {story, label, beats, index:new Map(beats.map((b,i) => [b.id,i]))};
}
function maxIndex() {return Math.max(0,...state.tracks.map(t => t.beats.length-1));}
function renderTranscript() {
  const box = $("history");
  box.replaceChildren();
  if (!$("transcript").open) return;
  for (const track of state.tracks) {
    if (track.label) box.append(el("h3",track.label));
    const list = el("ol");
    for (const beat of track.beats.slice(0,state.cursor+1)) {
      const item = el("li");
      item.append(el("strong",beat.speaker + " · "),document.createTextNode(beat.text));
      list.append(item);
    }
    box.append(list);
  }
}
function display() {
  const row = $("readers");
  row.replaceChildren();
  row.classList.toggle("pair",state.tracks.length === 2);
  for (const track of state.tracks) {
    const position = Math.min(state.cursor,track.beats.length-1);
    const beat = track.beats[position];
    const article = el("article");
    if (track.label) article.append(el("div",track.label,"version"));
    const isEnding = beat.kind === "consequence";
    article.append(el("div","Scene " + beat.scene + " · " + beat.chapter,"scene"));
    const target = track.story.cast.find(p => p.id === beat.target);
    const speaker = beat.speaker + (target ? " to " + target.name : "");
    article.append(el("div",isEnding ? track.story.ending.title : speaker,"speaker"),el("p",beat.text,"line"));
    const ids = isEnding ? [...new Set([...beat.refs,...track.story.ending.refs])] : beat.refs;
    const prior = ids.map(id => track.index.get(id)).filter(i => i != null && i < position);
    if (prior.length) {
      const refs = el("details",null,"reference");
      refs.append(el("summary",isEnding ? "What led to this ending" : "Earlier in the room"));
      for (const i of prior) {
        const b = track.beats[i];
        refs.append(el("p","Beat " + (i+1) + " · " + b.speaker + " — " + b.text));
      }
      article.append(refs);
    }
    if (isEnding && state.view === "compare") {
      const m = track.story.metrics;
      article.append(el("p",m.answered_questions + " questions answered · " + m.callbacks +
        " earlier-scene callbacks · " + m.shared_contributors + " supporting villagers heard","ending-why"));
    }
    row.append(article);
  }
  const end = maxIndex();
  $("progress").max = end+1;
  $("progress").value = state.cursor+1;
  $("position").textContent = (state.cursor+1) + " / " + (end+1);
  $("back").disabled = $("restart").disabled = state.cursor === 0;
  $("next").disabled = state.cursor === end;
  if (state.cursor === end) pausePlayback();
  $("play").textContent = state.playing ? "Pause" : state.cursor === end ? "Play again" : "Play";
  renderTranscript();
}
function present(stories) {
  pausePlayback();
  state.tracks = stories.map(([story,label]) => flatten(story,label));
  state.cursor = 0;
  const first = stories[0][0];
  $("episode-title").textContent = first.title;
  $("episode-title").hidden = state.view !== "practice";
  $("rule").textContent = first.rule;
  $("cast").replaceChildren(...first.cast.map(p => {
    const item = el("span");
    item.append(el("strong",p.name),document.createTextNode(" · " + p.role));
    return item;
  }));
  if (state.view !== "practice") {
    $("title").textContent = first.title;
    $("deck").textContent = first.opening;
  }
  $("book").hidden = $("transcript").hidden = false;
  display();
}
function schedule() {
  if (!state.playing) return;
  const words = Math.max(...state.tracks.map(t => t.beats[Math.min(state.cursor,t.beats.length-1)].text.split(/\s+/).length));
  state.timer = setTimeout(() => {
    state.cursor++;
    display();
    schedule();
  }, Math.max(2400,1000+words*295)*Number($("pace").value));
}
function togglePlay() {
  if (state.playing) { pausePlayback(); return; }
  if (state.cursor === maxIndex()) state.cursor = 0;
  state.playing = true;
  display();
  schedule();
}
function go(i) {pausePlayback();state.cursor=Math.max(0,Math.min(maxIndex(),i));display();}
async function readTake() {
  const generation = ++state.generation;
  const view = state.view;
  const seed = $("seed").value;
  const stage = Number($("checkpoint").value);
  selected[view] = stage;
  setAddress();
  pausePlayback();
  $("book").hidden = $("transcript").hidden = true;
  $("status").textContent = "Gathering the cast…";
  try {
    const data = await post({action:view,stage,seed});
    if (generation !== state.generation) return;
    $("status").textContent = "";
    present(view === "compare" ? [[data.untrained,"Untrained cast"],[data.trained,stage ? "Rehearsed cast · " + stageText(stage) : "Second untrained cast"]] : [[data,""]]);
  } catch (error) {if (generation === state.generation) $("status").textContent = error.message;}
}
function showPractice(result) {
  $("status").textContent = "Completed rehearsals " + (result.start+1) + "–" + result.stage +
    ". Batch average " + result.mean_score.toFixed(2) + " / 4. Watch their last rehearsal below.";
  present([[result.story,"Rehearsal " + result.stage]]);
}
async function practice() {
  if (state.busy) return;
  state.busy = true;
  const generation = ++state.generation;
  $("practice").disabled = true;
  pausePlayback();
  $("status").textContent = "The cast is rehearsing…";
  try {
    const result = await post({action:"practice",start:Number($("start").value),count:Number($("count").value)});
    state.practiceStage = selected.compare = result.stage;
    state.lastPractice = result;
    try {sessionStorage.setItem("story-rehearsals",result.stage);} catch {}
    if (generation === state.generation) {
      configureStages();
      showPractice(result);
    }
  } catch (error) {if (generation === state.generation) $("status").textContent = error.message;}
  finally {state.busy = false; $("practice").disabled = false;}
}
function setAddress() {
  const query = new URLSearchParams({view:state.view});
  if (state.view !== "practice") {
    query.set("seed",$("seed").value);
    query.set("stage",selected[state.view]);
  }
  window.history.replaceState(null,"","/story?" + query);
}
async function showStudy() {
  if (!$("study").open) return;
  const box = $("study-body");
  box.textContent = "Reading the study…";
  try {
    const r = state.report || await post({action:"study"});
    state.report = r;
    box.replaceChildren();
    box.append(el("p","All " + r.test_count + " takes used the same held-out ferry premise. The comparison here uses the saved " + r.stage + "-rehearsal cast."));
    const cards = el("div",null,"scores");
    for (const [label,v] of [["Untrained",r.untrained],["Rehearsed",r.trained]]) {
      const card=el("div",null,"score");
      card.append(el("div",label),el("strong",v.mean_score.toFixed(2) + " / 4"));
      cards.append(card);
    }
    box.append(cards,el("p","Rehearsal scored higher on " + r.paired.higher + " takes, tied on " + r.paired.tied + ", and scored lower on " + r.paired.lower + "."),
      el("p","One point each for two answered questions, two callbacks across scenes, hearing the decision-maker answer a question, and three other villagers having a contribution taken up. Partial credit counts."),
      el("p","Asides fell from " + r.untrained.moves_per_take.aside.toFixed(2) + " to " + r.trained.moves_per_take.aside.toFixed(2) + " per take. The cast earned points for following up. Whether that made the story funnier or more moving is up to the audience."));
  } catch (error) {box.textContent=error.message;}
}
function switchView(view) {
  state.generation++;
  pausePlayback();
  state.view = modes.includes(view) ? view : "funeral";
  const training = view === "practice", pair = view === "compare";
  for (const b of document.querySelectorAll("[data-view]")) {
    if (b.dataset.view === state.view) b.setAttribute("aria-current","page"); else b.removeAttribute("aria-current");
  }
  $("book").hidden = $("transcript").hidden = true;
  $("study").hidden = !pair;
  $("transcript").open = $("study").open = false;
  $("status").textContent = "";
  $("practice-form").hidden = !training;
  $("watch-form").hidden = training;
  $("intro").hidden = !training && !pair;
  $("intro").textContent = training ? "Each villager practices choosing when to ask, answer, disclose or bring back an earlier remark. The ferry story is reserved for the comparison." :
    "Both casts receive the same opening, private facts, and take seed. Step through their performances together.";
  $("title").textContent = training ? "The rehearsal room" : pair ? "A Fare for the Last Ferry" : "The Bellmaker’s Funeral";
  $("deck").textContent = training ? "Play a batch, then watch the last rehearsal or take that cast to the ferry." : "";
  $("cover").style.setProperty("--image",pair ? "linear-gradient(125deg,#152b2c,#244542 58%,#38443d)" : "linear-gradient(125deg,#1b2427,#2b3332 58%,#463826)");
  configureStages();
  setAddress();
  if (!training) readTake();
  else if (state.lastPractice) showPractice(state.lastPractice);
}
document.querySelectorAll("[data-view]").forEach(b => b.onclick = () => switchView(b.dataset.view));
$("watch-form").onsubmit = event => {event.preventDefault();readTake();};
$("practice-form").onsubmit = event => {event.preventDefault();practice();};
$("start").onchange = clampCount;
$("play").onclick = togglePlay;
$("back").onclick = () => go(state.cursor-1);
$("next").onclick = () => go(state.cursor+1);
$("restart").onclick = () => go(0);
$("pace").onchange = () => {if (state.playing) {clearTimeout(state.timer);schedule();}};
$("transcript").ontoggle = renderTranscript;
$("study").ontoggle = showStudy;
switchView(modes.includes(params.get("view")) ? params.get("view") : "funeral");
