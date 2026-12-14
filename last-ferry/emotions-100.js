/* Interactive 100-Crossing Harbor Constellation & Morphing 4-Axis Personality Soul Glyphs.
 * Pure SVG + requestAnimationFrame polygon morphing, zero inline styles, strict CSP safe.
 */
const SVG_NS = "http://www.w3.org/2000/svg";
const DATA_URL = document.body?.dataset.archiveUrl || "static-data/emotions-100-view.json";

const CAST_META = [
  {id: "mara", name: "Mara Voss", fill: "rgba(196, 108, 78, 0.30)", stroke: "#d97a5b"},
  {id: "eli", name: "Eli Reed", fill: "rgba(44, 140, 114, 0.30)", stroke: "#3db896"},
  {id: "june", name: "June Vale", fill: "rgba(72, 122, 166, 0.30)", stroke: "#69a6dc"},
  {id: "silas", name: "Silas Ward", fill: "rgba(218, 166, 68, 0.32)", stroke: "#e8b95a"},
];
const TRAITS = ["empathy", "anxiety", "resolve", "humor"];
const PICKS = new Set([71, 62, 21]);
const PARCEL_ORDER = ["mara", "eli", "june", "silas"];

const choose = document.getElementById("choose");
const endEl = document.getElementById("end");
const playLink = document.getElementById("play");
const settingsBody = document.getElementById("settings");
const scenesList = document.getElementById("scenes");
const statusEl = document.getElementById("archive-status");
const constellationFrame = document.getElementById("constellation-frame");
const filterBar = document.getElementById("filter-bar");
const atlasCount = document.getElementById("atlas-count");
const soulGlyphHost = document.getElementById("soul-glyphs");

const FILTERS = [
  {id: "all", label: "All 100", test: () => true},
  {id: "key-cross", label: "Key crosses", test: r => (r.crossedParcels || []).includes("silas")},
  {id: "key-ashore", label: "Key stays ashore", test: r => !(r.crossedParcels || []).includes("silas")},
  {id: "lookout", label: "Signal lantern lit", test: r => Boolean(r.lookout)},
  {id: "two-aboard", label: "Only 2 aboard", test: r => (r.aboard || []).length === 2},
  {id: "silas-emp", label: "Silas empathy 70+", test: r => (r.profiles?.silas?.empathy || 0) >= 70},
  {id: "picks", label: "Editorial picks (#71, #62, #21)", test: r => PICKS.has(r.id)},
];

let runs = [];
let activeFilter = "all";
let selectedId = 71;
const cellEls = new Map();
const glyphState = new Map();
let morphFrame = null;

function el(tag, className, text) {
  const n = document.createElement(tag);
  if (className) n.className = className;
  if (text !== undefined) n.textContent = text;
  return n;
}

function svgEl(tag, attrs = {}, text = null) {
  const n = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, String(v));
  if (text !== null) n.textContent = text;
  return n;
}

function prefersReducedMotion() {
  return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function radarPoints(vals) {
  const cx = 100;
  const cy = 94;
  const maxR = 54;
  const rTop = (vals[0] / 100) * maxR;
  const rRight = (vals[1] / 100) * maxR;
  const rBottom = (vals[2] / 100) * maxR;
  const rLeft = (vals[3] / 100) * maxR;
  return [
    [cx, cy - rTop],
    [cx + rRight, cy],
    [cx, cy + rBottom],
    [cx - rLeft, cy],
  ];
}

function initSoulGlyphs() {
  if (!soulGlyphHost) return;
  soulGlyphHost.replaceChildren();
  for (const member of CAST_META) {
    const card = el("article", "glyph-card");
    const head = el("div", "glyph-head");
    const nameEl = el("strong", "", member.name);
    const fateEl = el("span", "glyph-fate", "Aboard");
    head.append(nameEl, fateEl);

    const svg = svgEl("svg", {
      class: "glyph-svg",
      viewBox: "0 0 200 186",
      role: "img",
      "aria-label": member.name + " personality radar across empathy, anxiety, resolve, and humor",
    });

    // Concentric diamond guides (25 / 50 / 75 / 100)
    for (const pct of [25, 50, 75, 100]) {
      const pts = radarPoints([pct, pct, pct, pct]).map(p => p[0] + "," + p[1]).join(" ");
      svg.append(svgEl("polygon", {points: pts, class: "glyph-ring"}));
    }
    svg.append(
      svgEl("line", {x1: 100, y1: 40, x2: 100, y2: 148, class: "glyph-axis"}),
      svgEl("line", {x1: 46, y1: 94, x2: 154, y2: 94, class: "glyph-axis"}),
      svgEl("text", {x: 100, y: 15, class: "glyph-axis-label"}, "Empathy"),
      svgEl("text", {x: 176, y: 89, class: "glyph-axis-label"}, "Anxiety"),
      svgEl("text", {x: 100, y: 168, class: "glyph-axis-label"}, "Resolve"),
      svgEl("text", {x: 24, y: 89, class: "glyph-axis-label"}, "Humor")
    );

    const startVals = [50, 50, 50, 50];
    const startPts = radarPoints(startVals);
    const poly = svgEl("polygon", {
      points: startPts.map(p => p[0] + "," + p[1]).join(" "),
      fill: member.fill,
      stroke: member.stroke,
      "stroke-width": 2,
      "stroke-linejoin": "round",
    });
    svg.append(poly);

    const dots = startPts.map(pt => {
      const c = svgEl("circle", {cx: pt[0], cy: pt[1], r: 3.3, fill: member.stroke});
      svg.append(c);
      return c;
    });

    const valLabels = [
      svgEl("text", {x: 100, y: 28, class: "glyph-val"}, "50"),
      svgEl("text", {x: 176, y: 103, class: "glyph-val"}, "50"),
      svgEl("text", {x: 100, y: 181, class: "glyph-val"}, "50"),
      svgEl("text", {x: 24, y: 103, class: "glyph-val"}, "50"),
    ];
    svg.append(...valLabels);

    card.append(head, svg);
    soulGlyphHost.append(card);
    glyphState.set(member.id, {poly, dots, valLabels, fateEl, current: startVals});
  }
}

function morphSoulGlyphs(run) {
  if (morphFrame !== null) cancelAnimationFrame(morphFrame);
  const targets = new Map();
  for (const member of CAST_META) {
    const entry = glyphState.get(member.id);
    if (!entry) continue;
    const p = run.profiles[member.id];
    const target = TRAITS.map(t => Number(p?.[t] ?? 50));
    targets.set(member.id, {from: entry.current.slice(), to: target});
    const aboard = (run.aboard || []).includes(member.id);
    const lookout = run.lookout === member.id;
    entry.fateEl.textContent = lookout ? "Signal hatch" : aboard ? "Aboard" : "Ashore";
    entry.fateEl.classList.toggle("is-ashore", !aboard);
  }

  function applyStep(progress) {
    const ease = 1 - Math.pow(1 - progress, 3);
    for (const member of CAST_META) {
      const entry = glyphState.get(member.id);
      const span = targets.get(member.id);
      if (!entry || !span) continue;
      const interp = span.from.map((start, i) => start + (span.to[i] - start) * ease);
      entry.current = interp;
      const pts = radarPoints(interp);
      entry.poly.setAttribute("points", pts.map(pt => pt[0].toFixed(1) + "," + pt[1].toFixed(1)).join(" "));
      pts.forEach((pt, i) => {
        entry.dots[i].setAttribute("cx", pt[0].toFixed(1));
        entry.dots[i].setAttribute("cy", pt[1].toFixed(1));
        entry.valLabels[i].textContent = String(Math.round(interp[i]));
      });
    }
  }

  if (prefersReducedMotion()) {
    applyStep(1);
    return;
  }

  const startTime = performance.now();
  const duration = 260;
  function frame(now) {
    const t = Math.min(1, (now - startTime) / duration);
    applyStep(t);
    if (t < 1) morphFrame = requestAnimationFrame(frame);
    else morphFrame = null;
  }
  morphFrame = requestAnimationFrame(frame);
}

function buildConstellation() {
  if (!constellationFrame) return;
  const cols = 10;
  const cellW = 92;
  const cellH = 44;
  const padX = 20;
  const padY = 15;

  const svg = svgEl("svg", {
    class: "constellation-svg",
    viewBox: "0 0 960 470",
    role: "img",
    "aria-label": "100 micro-ferry glyphs representing all 100 personality crossings at Bracken Quay",
  });

  const defs = svgEl("defs");
  const bgGrad = svgEl("linearGradient", {id: "con-bg", x1: 0, y1: 0, x2: 1, y2: 1});
  bgGrad.append(
    svgEl("stop", {offset: "0%", "stop-color": "#071317"}),
    svgEl("stop", {offset: "100%", "stop-color": "#0f2428"})
  );
  defs.append(bgGrad);
  svg.append(defs);
  svg.append(svgEl("rect", {width: 960, height: 470, fill: "url(#con-bg)"}));

  cellEls.clear();
  for (let i = 0; i < runs.length; i++) {
    const run = runs[i];
    const col = i % cols;
    const row = Math.floor(i / cols);
    const x = padX + col * cellW;
    const y = padY + row * cellH;

    const g = svgEl("g", {
      class: "fleet-cell",
      transform: "translate(" + x + ", " + y + ")",
      tabindex: "0",
      role: "button",
      "aria-label": "Variant " + run.id + ", " + (run.aboard?.length || 0) + " aboard, " + ((run.crossedParcels || []).includes("silas") ? "key crosses" : "key ashore"),
    });

    const isPick = PICKS.has(run.id);
    const aboardCount = (run.aboard || []).length;
    const crossed = new Set(run.crossedParcels || []);
    const keyCrosses = crossed.has("silas");

    g.append(
      svgEl("rect", {class: "cell-bg", x: 0, y: 0, width: 86, height: 39, rx: 5, fill: "#0d1f24", stroke: isPick ? "#c49b4f" : "#1e3b40", "stroke-width": isPick ? 1.3 : 1}),
      svgEl("rect", {class: "cell-reticle", x: -2, y: -2, width: 90, height: 43, rx: 6, fill: "none", stroke: "#52dbb8", "stroke-width": 1.2, opacity: "0"}),
      svgEl("text", {x: 6, y: 13, class: "cell-id"}, String(run.id).padStart(3, "0"))
    );

    if (isPick) {
      g.append(svgEl("circle", {cx: 78, cy: 8, r: 3.3, fill: "none", stroke: "#f0cb82", "stroke-width": 1.3, class: "pick-ring"}));
    }

    // Signal lantern beacon above ferry
    if (run.lookout) {
      g.append(
        svgEl("circle", {cx: 66, cy: 9, r: 4.5, fill: "#f0cb82", opacity: "0.24"}),
        svgEl("circle", {cx: 66, cy: 9, r: 2, fill: "#ffeaa8"})
      );
    }

    // Illustrated micro-ferry hull + 3 cabin lights
    g.append(
      svgEl("path", {d: "M34 24 L74 24 L80 18 L75 28 L37 28 Z", fill: keyCrosses ? "#204744" : "#253136", stroke: keyCrosses ? "#52dbb8" : "#5d7378", "stroke-width": 0.9}),
      svgEl("rect", {x: 40, y: 15, width: 28, height: 9, rx: 1.5, fill: "#122a2e", stroke: "#486b6a", "stroke-width": 0.8})
    );
    for (let s = 0; s < 3; s++) {
      g.append(svgEl("rect", {
        x: 43 + s * 8, y: 17.5, width: 5, height: 4.5, rx: 0.7,
        fill: s < aboardCount ? "#52dbb8" : "#1d3236",
      }));
    }

    // 4 micro-cargo pips along waterline (Mara, Eli, June, Silas key)
    PARCEL_ORDER.forEach((owner, idx) => {
      const madeIt = crossed.has(owner);
      const isKey = owner === "silas";
      g.append(svgEl("circle", {
        cx: 12 + idx * 8,
        cy: 33,
        r: isKey ? 2.6 : 2.1,
        fill: madeIt ? (isKey ? "#f0cb82" : "#70c9b4") : "#304145",
        stroke: isKey && !madeIt ? "#d96c50" : "none",
        "stroke-width": isKey && !madeIt ? 1 : 0,
      }));
    });

    g.addEventListener("click", () => { location.hash = String(run.id); });
    g.addEventListener("keydown", e => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        location.hash = String(run.id);
      }
    });
    svg.append(g);
    cellEls.set(run.id, g);
  }

  constellationFrame.replaceChildren(svg);
}

function buildFilterBar() {
  if (!filterBar) return;
  filterBar.replaceChildren(...FILTERS.map(spec => {
    const btn = el("button", "filter-chip", spec.label);
    btn.type = "button";
    btn.setAttribute("aria-pressed", String(spec.id === activeFilter));
    btn.addEventListener("click", () => {
      activeFilter = spec.id;
      for (const child of filterBar.children) {
        child.setAttribute("aria-pressed", String(child === btn));
      }
      applyFilter();
    });
    return btn;
  }));
}

function applyFilter() {
  const spec = FILTERS.find(f => f.id === activeFilter) || FILTERS[0];
  let matched = 0;
  for (const run of runs) {
    const hit = spec.test(run);
    if (hit) matched++;
    const cell = cellEls.get(run.id);
    if (cell) cell.classList.toggle("is-dimmed", !hit);
  }
  if (atlasCount) {
    atlasCount.textContent = matched + " of " + runs.length + " crossings match";
  }
}

function selectRun(id) {
  if (!runs.length) return;
  const run = runs.find(r => r.id === id) || runs[70] || runs[0];
  selectedId = run.id;
  choose.value = String(run.id);
  endEl.textContent = run.ending;
  playLink.href = "index.html?variant=" + run.id;

  for (const [cellId, cell] of cellEls.entries()) {
    cell.classList.toggle("is-selected", cellId === selectedId);
  }

  morphSoulGlyphs(run);

  settingsBody.replaceChildren();
  for (const member of CAST_META) {
    const values = run.profiles[member.id];
    const row = settingsBody.insertRow();
    const name = document.createElement("th");
    name.scope = "row";
    name.textContent = member.name;
    row.append(name);
    for (const trait of TRAITS) {
      row.insertCell().textContent = String(values[trait]);
    }
  }

  scenesList.replaceChildren();
  for (const [clock, text] of run.log) {
    const row = document.createElement("li");
    const time = document.createElement("time");
    time.textContent = clock;
    const scene = document.createElement("span");
    scene.textContent = text;
    row.append(time, scene);
    scenesList.append(row);
  }
}

function fromHash() {
  selectRun(Number(location.hash.slice(1)));
}

async function init() {
  if (!choose || !endEl || !playLink || !settingsBody || !scenesList) return;
  initSoulGlyphs();
  try {
    const response = await fetch(DATA_URL);
    if (!response.ok) throw new Error("HTTP " + response.status);
    const payload = await response.json();
    runs = Array.isArray(payload) ? payload : payload.runs || [];
    if (!runs.length) throw new Error("Archive contains no runs");
    choose.replaceChildren();
    for (const run of runs) {
      const option = document.createElement("option");
      option.value = String(run.id);
      option.textContent = String(run.id).padStart(3, "0");
      choose.append(option);
    }
    buildFilterBar();
    buildConstellation();
    applyFilter();
    if (statusEl) statusEl.textContent = "";
    choose.addEventListener("change", () => { location.hash = choose.value; });
    window.addEventListener("hashchange", fromHash);
    fromHash();
  } catch (error) {
    if (statusEl) {
      statusEl.textContent = "Could not load the 100-crossings static archive (" + error.message + "). Serve this folder over HTTP(S).";
    }
  }
}

init();
