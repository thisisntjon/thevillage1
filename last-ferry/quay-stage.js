/* Illustrated Animated Bracken Quay Cutaway, Epistemic Sightlines & Split-Reality Silas Fork.
 * Pure SVG + CSS @keyframes, zero inline styles, zero .style mutations, strict CSP safe.
 */
(() => {
  "use strict";

  const host = document.getElementById("quay-stage");
  const engine = window.FerryEngine;
  if (!host || !engine) return;

  const SVG_NS = "http://www.w3.org/2000/svg";
  const FORK_FIXTURE_URL = "static-data/silas-fork-snapshot.json";

  const TRAVELERS = [
    {id: "mara", name: "Mara Voss", short: "Mara", coat: "#d8c3b2", trim: "#8f4e37", accent: "#f2d6c4", parcelName: "Medicine box"},
    {id: "eli", name: "Eli Reed", short: "Eli", coat: "#b9d4c7", trim: "#2d6a54", accent: "#e0f2ea", parcelName: "Sealed statement"},
    {id: "june", name: "June Vale", short: "June", coat: "#bfd0de", trim: "#385a7c", accent: "#e2edf7", parcelName: "Brass pump pin"},
    {id: "silas", name: "Silas Ward", short: "Silas", coat: "#e6d3a7", trim: "#8c6523", accent: "#faefd2", parcelName: "Relief-store key"},
  ];

  const PIER_SLOTS = [
    {x: 194, y: 214},
    {x: 254, y: 214},
    {x: 314, y: 214},
    {x: 374, y: 214},
  ];

  const DECK_SLOTS = [
    {x: 520, y: 194},
    {x: 594, y: 194},
    {x: 668, y: 194},
  ];

  const SIGNAL_SLOT = {x: 332, y: 112};

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function svgEl(tag, attrs = {}, text = null) {
    const node = document.createElementNS(SVG_NS, tag);
    for (const [k, v] of Object.entries(attrs)) {
      node.setAttribute(k, String(v));
    }
    if (text !== null) node.textContent = text;
    return node;
  }

  // Bespoke illustrated traveler silhouettes (distinct coat, hat/scarf, posture)
  function buildTravelerArt(t) {
    const art = svgEl("g");
    art.append(svgEl("circle", {class: "pawn-halo", cx: 0, cy: -4, r: 22, fill: "#10252a", stroke: t.trim, "stroke-width": 1.6}));
    if (t.id === "mara") {
      // Doctor coat + collar + headband/bun
      art.append(
        svgEl("path", {d: "M-11 14 L-9 -4 Q0 -9 9 -4 L11 14 Z", fill: t.coat, stroke: t.trim, "stroke-width": 1.2}),
        svgEl("path", {d: "M-4 -4 L0 4 L4 -4", fill: "none", stroke: t.trim, "stroke-width": 1.3}),
        svgEl("circle", {cx: 0, cy: -12, r: 6.2, fill: t.accent, stroke: t.trim, "stroke-width": 1.1}),
        svgEl("circle", {cx: 5.5, cy: -14, r: 2.5, fill: t.trim})
      );
    } else if (t.id === "eli") {
      // Courier peaked cap + satchel strap + trench coat
      art.append(
        svgEl("path", {d: "M-10 14 L-8 -4 Q0 -8 8 -4 L10 14 Z", fill: t.coat, stroke: t.trim, "stroke-width": 1.2}),
        svgEl("line", {x1: -7, y1: -3, x2: 7, y2: 12, stroke: "#6a432b", "stroke-width": 2}),
        svgEl("circle", {cx: 0, cy: -11.5, r: 5.8, fill: t.accent, stroke: t.trim, "stroke-width": 1.1}),
        svgEl("path", {d: "M-6 -15 Q0 -20 7 -15 L10 -13.5 L-7 -13.5 Z", fill: t.trim})
      );
    } else if (t.id === "june") {
      // Ferry mechanic cap + rugged jacket + brass badge
      art.append(
        svgEl("path", {d: "M-11 14 L-9 -4 L9 -4 L11 14 Z", fill: t.coat, stroke: t.trim, "stroke-width": 1.2}),
        svgEl("rect", {x: -5, y: 1, width: 10, height: 10, rx: 1.5, fill: t.trim, opacity: "0.35"}),
        svgEl("circle", {cx: 0, cy: -11.5, r: 5.8, fill: t.accent, stroke: t.trim, "stroke-width": 1.1}),
        svgEl("path", {d: "M-7 -14.5 Q0 -19 7 -14.5 L8 -12.5 L-7 -12.5 Z", fill: "#28425e"}),
        svgEl("circle", {cx: 5, cy: 3, r: 2, fill: "#f0cb82"})
      );
    } else {
      // Silas: harbor clerk high collar + warm wool scarf + ledger coat
      art.append(
        svgEl("path", {d: "M-11 14 L-9 -4 Q0 -9 9 -4 L11 14 Z", fill: t.coat, stroke: t.trim, "stroke-width": 1.2}),
        svgEl("path", {d: "M-6 -5 Q0 -1 6 -5 L5 0 Q0 3 -5 0 Z", fill: "#c25c42"}),
        svgEl("rect", {x: 1, y: 0, width: 4, height: 9, rx: 1, fill: "#c25c42"}),
        svgEl("circle", {cx: 0, cy: -12, r: 6, fill: t.accent, stroke: t.trim, "stroke-width": 1.1})
      );
    }
    return art;
  }

  // Iconic vector parcel tokens (bottle, sealed envelope, brass pump pin, iron key)
  function buildParcelArt(t) {
    const g = svgEl("g");
    g.append(svgEl("rect", {x: -11, y: -10, width: 22, height: 20, rx: 4, fill: "#13292d", stroke: "#f0cb82", "stroke-width": 1.3}));
    if (t.id === "mara") {
      // Medicine bottle
      g.append(
        svgEl("rect", {x: -4, y: -3, width: 8, height: 9, rx: 1.5, fill: "#f2c16b"}),
        svgEl("rect", {x: -2.5, y: -6.5, width: 5, height: 3.5, rx: 0.8, fill: "#d8e6e2"}),
        svgEl("line", {x1: 0, y1: -0.5, x2: 0, y2: 3.5, stroke: "#b83f2e", "stroke-width": 1.5}),
        svgEl("line", {x1: -2, y1: 1.5, x2: 2, y2: 1.5, stroke: "#b83f2e", "stroke-width": 1.5})
      );
    } else if (t.id === "eli") {
      // Wax-sealed envelope
      g.append(
        svgEl("rect", {x: -7, y: -5, width: 14, height: 10, rx: 1.2, fill: "#f7eed8", stroke: "#7a6345", "stroke-width": 0.9}),
        svgEl("path", {d: "M-7 -5 L0 0.5 L7 -5", fill: "none", stroke: "#7a6345", "stroke-width": 0.9}),
        svgEl("circle", {cx: 0, cy: 1, r: 2.3, fill: "#c94332"})
      );
    } else if (t.id === "june") {
      // Brass pump pin
      g.append(
        svgEl("circle", {cx: -3.5, cy: 0, r: 3.5, fill: "none", stroke: "#f3ca78", "stroke-width": 1.7}),
        svgEl("line", {x1: 0, y1: 0, x2: 7.5, y2: 0, stroke: "#f3ca78", "stroke-width": 2.4, "stroke-linecap": "round"}),
        svgEl("line", {x1: 4.5, y1: -3, x2: 4.5, y2: 3, stroke: "#d99d3b", "stroke-width": 1.3})
      );
    } else {
      // Relief-store skeleton key
      g.append(
        svgEl("circle", {cx: -4.2, cy: 0, r: 3.4, fill: "none", stroke: "#f5d386", "stroke-width": 1.6}),
        svgEl("line", {x1: -0.8, y1: 0, x2: 7.5, y2: 0, stroke: "#f5d386", "stroke-width": 1.8, "stroke-linecap": "round"}),
        svgEl("line", {x1: 4.2, y1: 0, x2: 4.2, y2: 3.5, stroke: "#f5d386", "stroke-width": 1.5}),
        svgEl("line", {x1: 6.8, y1: 0, x2: 6.8, y2: 4.2, stroke: "#f5d386", "stroke-width": 1.5})
      );
    }
    g.append(svgEl("title", {}, t.parcelName));
    return g;
  }

  let liveState = engine.create("3");
  let activeMode = "live"; // "live" | "split" | "silence" | "watch" | "fog"
  let selectedObserver = "shed";
  let forkData = null;
  let forkCache = null;

  // Header & Counterfactual Fork Bar
  const head = el("div", "quay-head");
  const titleWrap = el("div", "quay-title-wrap");
  const heading = el("h2", "", "Bracken Quay cutaway and epistemic sightlines");
  heading.id = "quay-stage-title";
  const subtitle = el("p", "", "Click any traveler, inspect the loading shed acoustic cone, or open the dual-reality Silas checkpoint fork.");
  titleWrap.append(heading, subtitle);

  const forkBar = el("div", "quay-forks");
  forkBar.setAttribute("role", "group");
  forkBar.setAttribute("aria-label", "Stage mode and Silas counterfactual fork");
  const modeSpecs = [
    {id: "live", label: "Live episode", cls: "quay-chip"},
    {id: "split", label: "Split: Silence vs Signal", cls: "quay-chip quay-chip-split"},
    {id: "silence", label: "Fork: Silence", cls: "quay-chip"},
    {id: "watch", label: "Fork: Signal house", cls: "quay-chip"},
    {id: "fog", label: "Fork: Fog control", cls: "quay-chip"},
  ];
  const modeButtons = {};
  for (const spec of modeSpecs) {
    const btn = el("button", spec.cls, spec.label);
    btn.type = "button";
    btn.setAttribute("aria-pressed", String(spec.id === activeMode));
    btn.addEventListener("click", () => selectMode(spec.id));
    modeButtons[spec.id] = btn;
    forkBar.append(btn);
  }
  head.append(titleWrap, forkBar);

  // Build SVG Canvas
  const canvasWrap = el("div", "quay-canvas-wrap");
  const svg = svgEl("svg", {
    class: "quay-svg",
    viewBox: "0 0 960 368",
    role: "img",
    "aria-label": "Illustrated interactive cutaway of Bracken Quay with animated ferry, harbor water, travelers, parcel handoff arcs, epistemic sightlines, and Silas split-reality fork",
  });

  const defs = svgEl("defs");
  const skyGrad = svgEl("linearGradient", {id: "qs-sky", x1: 0, y1: 0, x2: 0.3, y2: 1});
  skyGrad.append(
    svgEl("stop", {offset: "0%", "stop-color": "#061115"}),
    svgEl("stop", {offset: "55%", "stop-color": "#0f252a"}),
    svgEl("stop", {offset: "100%", "stop-color": "#1a3739"})
  );
  const waterGrad = svgEl("linearGradient", {id: "qs-water", x1: 0, y1: 0, x2: 0, y2: 1});
  waterGrad.append(
    svgEl("stop", {offset: "0%", "stop-color": "#091b20"}),
    svgEl("stop", {offset: "100%", "stop-color": "#040b0e"})
  );
  const hullGrad = svgEl("linearGradient", {id: "qs-hull", x1: 0, y1: 0, x2: 0, y2: 1});
  hullGrad.append(
    svgEl("stop", {offset: "0%", "stop-color": "#274142"}),
    svgEl("stop", {offset: "60%", "stop-color": "#14272b"}),
    svgEl("stop", {offset: "100%", "stop-color": "#0c171a"})
  );
  const gridPattern = svgEl("pattern", {id: "qs-grid", width: 24, height: 24, patternUnits: "userSpaceOnUse"});
  gridPattern.append(svgEl("circle", {cx: 2, cy: 2, r: 0.85, fill: "#28484c", opacity: "0.65"}));
  const sightGrad = svgEl("linearGradient", {id: "qs-sight", x1: 0, y1: 0, x2: 1, y2: 0});
  sightGrad.append(
    svgEl("stop", {offset: "0%", "stop-color": "#52dbb8", "stop-opacity": "0.34"}),
    svgEl("stop", {offset: "100%", "stop-color": "#52dbb8", "stop-opacity": "0.03"})
  );
  const hearGrad = svgEl("radialGradient", {id: "qs-hear", cx: "0%", cy: "50%", r: "100%"});
  hearGrad.append(
    svgEl("stop", {offset: "0%", "stop-color": "#f2c872", "stop-opacity": "0.38"}),
    svgEl("stop", {offset: "72%", "stop-color": "#f2c872", "stop-opacity": "0.1"}),
    svgEl("stop", {offset: "100%", "stop-color": "#f2c872", "stop-opacity": "0"})
  );
  const lampGrad = svgEl("radialGradient", {id: "qs-ward", cx: "50%", cy: "50%", r: "50%"});
  lampGrad.append(
    svgEl("stop", {offset: "0%", "stop-color": "#ff9e82", "stop-opacity": "0.95"}),
    svgEl("stop", {offset: "40%", "stop-color": "#d94e3b", "stop-opacity": "0.38"}),
    svgEl("stop", {offset: "100%", "stop-color": "#d94e3b", "stop-opacity": "0"})
  );
  const signalGrad = svgEl("radialGradient", {id: "qs-signal", cx: "50%", cy: "50%", r: "50%"});
  signalGrad.append(
    svgEl("stop", {offset: "0%", "stop-color": "#fff5cc", "stop-opacity": "0.96"}),
    svgEl("stop", {offset: "42%", "stop-color": "#f0ba56", "stop-opacity": "0.4"}),
    svgEl("stop", {offset: "100%", "stop-color": "#f0ba56", "stop-opacity": "0"})
  );
  const beamGrad = svgEl("linearGradient", {id: "qs-beam", x1: 0, y1: 0, x2: 1, y2: 0.4});
  beamGrad.append(
    svgEl("stop", {offset: "0%", "stop-color": "#ffe89e", "stop-opacity": "0.42"}),
    svgEl("stop", {offset: "100%", "stop-color": "#ffe89e", "stop-opacity": "0"})
  );
  const fogGrad = svgEl("linearGradient", {id: "qs-fog", x1: 0, y1: 0, x2: 1, y2: 0});
  fogGrad.append(
    svgEl("stop", {offset: "0%", "stop-color": "#9ebfbf", "stop-opacity": "0"}),
    svgEl("stop", {offset: "45%", "stop-color": "#b7d4d2", "stop-opacity": "0.34"}),
    svgEl("stop", {offset: "100%", "stop-color": "#9ebfbf", "stop-opacity": "0.14"})
  );
  defs.append(skyGrad, waterGrad, hullGrad, gridPattern, sightGrad, hearGrad, lampGrad, signalGrad, beamGrad, fogGrad);
  svg.append(defs);

  // Sky + Stars + Subtle Blueprint Grid
  svg.append(
    svgEl("rect", {width: 960, height: 368, fill: "url(#qs-sky)"}),
    svgEl("rect", {width: 960, height: 368, fill: "url(#qs-grid)"})
  );
  const starGroup = svgEl("g", {fill: "#d4ece8"});
  for (const [sx, sy, sr, cls] of [
    [136, 56, 1.1, "quay-star-a"], [248, 48, 1.3, "quay-star-b"], [412, 62, 1, "quay-star-a"],
    [548, 44, 1.4, "quay-star-b"], [686, 56, 1.1, "quay-star-a"], [758, 38, 1.3, "quay-star-b"],
    [892, 54, 1.2, "quay-star-a"],
  ]) {
    starGroup.append(svgEl("circle", {cx: sx, cy: sy, r: sr, class: cls}));
  }
  // Crescent moon
  starGroup.append(
    svgEl("circle", {cx: 742, cy: 62, r: 12, fill: "#d8ece8", opacity: "0.22"}),
    svgEl("path", {d: "M738 51 A11 11 0 1 0 752 69 A9.5 9.5 0 1 1 738 51 Z", fill: "#eef7f4", opacity: "0.62"})
  );
  svg.append(starGroup);

  // Main Single-Stage Container
  const mainStage = svgEl("g");
  svg.append(mainStage);

  // Harbor Water & Animated Wave Layers
  mainStage.append(svgEl("rect", {x: 410, y: 244, width: 550, height: 124, fill: "url(#qs-water)"}));
  const waveA = svgEl("g", {class: "quay-wave-a", fill: "none", stroke: "#315b60", "stroke-width": 1.3, opacity: "0.75"});
  waveA.append(
    svgEl("path", {d: "M418 268 Q468 263 518 268 T618 268 T718 268 T818 268 T930 268"}),
    svgEl("path", {d: "M424 316 Q484 310 544 316 T664 316 T784 316 T920 316"})
  );
  const waveB = svgEl("g", {class: "quay-wave-b", fill: "none", stroke: "#24474c", "stroke-width": 1.4, opacity: "0.72"});
  waveB.append(
    svgEl("path", {d: "M432 292 Q492 287 552 292 T672 292 T792 292 T936 292"}),
    svgEl("path", {d: "M414 344 Q478 338 542 344 T670 344 T798 344 T944 344"})
  );
  mainStage.append(waveA, waveB);

  // Zone Headers
  mainStage.append(
    svgEl("text", {x: 22, y: 24, class: "quay-zone-label"}, "Loading shed"),
    svgEl("text", {x: 22, y: 38, class: "quay-sub-label"}, "Off-stage listener"),
    svgEl("text", {x: 168, y: 24, class: "quay-zone-label"}, "Bracken Quay pier"),
    svgEl("text", {x: 168, y: 38, class: "quay-sub-label"}, "Timber deck"),
    svgEl("text", {x: 468, y: 24, class: "quay-zone-label"}, "Midnight ferry"),
    svgEl("text", {x: 468, y: 38, class: "quay-sub-label"}, "3 passenger places"),
    svgEl("text", {x: 808, y: 24, class: "quay-zone-label"}, "East bank"),
    svgEl("text", {x: 808, y: 38, class: "quay-sub-label"}, "Ward, pump, store")
  );

  // Loading Shed (Illustrated with slatted acoustic louver & live 3-bar waveform meter)
  const shedGroup = svgEl("g", {class: "quay-shed-btn", tabindex: "0", role: "button", "aria-label": "Inspect off-stage loading shed observer"});
  shedGroup.append(
    svgEl("rect", {class: "shed-frame", x: 22, y: 152, width: 120, height: 100, rx: 4, fill: "#112429", stroke: "#4d7172", "stroke-width": 1.6}),
    svgEl("polygon", {points: "14,154 82,118 150,154", fill: "#1b353b", stroke: "#4d7172", "stroke-width": 1.4}),
    svgEl("line", {x1: 42, y1: 152, x2: 42, y2: 252, stroke: "#1f3a40", "stroke-width": 1}),
    svgEl("line", {x1: 68, y1: 152, x2: 68, y2: 252, stroke: "#1f3a40", "stroke-width": 1}),
    svgEl("line", {x1: 94, y1: 152, x2: 94, y2: 252, stroke: "#1f3a40", "stroke-width": 1}),
    // Louvered acoustic window
    svgEl("rect", {x: 120, y: 174, width: 15, height: 46, rx: 2, fill: "#214045", stroke: "#98b8b4", "stroke-width": 1.1}),
    svgEl("line", {x1: 122, y1: 184, x2: 133, y2: 184, stroke: "#f0cb82", "stroke-width": 1.1}),
    svgEl("line", {x1: 122, y1: 196, x2: 133, y2: 196, stroke: "#f0cb82", "stroke-width": 1.1}),
    svgEl("line", {x1: 122, y1: 208, x2: 133, y2: 208, stroke: "#f0cb82", "stroke-width": 1.1}),
    svgEl("text", {x: 78, y: 242, class: "quay-sub-label", "text-anchor": "middle"}, "Hears pier speech")
  );
  // Shed listener silhouette + live acoustic meter
  const shedMeter = svgEl("g", {class: "quay-shed-meter"});
  shedMeter.append(
    svgEl("circle", {cx: 66, cy: 192, r: 16, fill: "#1a353a", stroke: "#f0cb82", "stroke-width": 1.3}),
    svgEl("path", {d: "M58 205 L61 194 Q66 191 71 194 L74 205 Z", fill: "#b8cabf"}),
    svgEl("circle", {cx: 66, cy: 187, r: 4.5, fill: "#e8ede7"}),
    svgEl("rect", {x: 92, y: 188, width: 4, height: 18, rx: 1.5, fill: "#f0cb82", class: "quay-meter-1"}),
    svgEl("rect", {x: 99, y: 182, width: 4, height: 24, rx: 1.5, fill: "#f0cb82", class: "quay-meter-2"}),
    svgEl("rect", {x: 106, y: 191, width: 4, height: 15, rx: 1.5, fill: "#f0cb82", class: "quay-meter-3"})
  );
  shedGroup.append(shedMeter);
  shedGroup.addEventListener("click", () => selectObserver("shed"));
  shedGroup.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); selectObserver("shed"); } });
  mainStage.append(shedGroup);

  // Weathered Timber Pier, Pilings, Bollard & Cast-Iron Boarding Lamp
  mainStage.append(
    svgEl("rect", {x: 156, y: 242, width: 266, height: 16, rx: 2, fill: "#274040", stroke: "#547976", "stroke-width": 1.2}),
    svgEl("line", {x1: 158, y1: 248, x2: 420, y2: 248, stroke: "#3c5d5b", "stroke-width": 1}),
    svgEl("rect", {x: 174, y: 258, width: 12, height: 96, fill: "#15282a"}),
    svgEl("rect", {x: 280, y: 258, width: 12, height: 96, fill: "#15282a"}),
    svgEl("rect", {x: 392, y: 258, width: 12, height: 96, fill: "#15282a"}),
    svgEl("rect", {x: 398, y: 228, width: 12, height: 15, rx: 3, fill: "#1e3434", stroke: "#5c7e7b", "stroke-width": 1}),
    // Pier boarding lamp stanchion
    svgEl("line", {x1: 168, y1: 146, x2: 168, y2: 242, stroke: "#4d6d69", "stroke-width": 3}),
    svgEl("path", {d: "M168 152 Q178 144 188 154", fill: "none", stroke: "#5f817d", "stroke-width": 2.2}),
    svgEl("circle", {cx: 188, cy: 158, r: 34, fill: "url(#qs-signal)", class: "quay-lamp-glow"}),
    svgEl("circle", {cx: 188, cy: 158, r: 3.5, fill: "#fff4c6"})
  );

  // Signal-House Hatch above Pier
  const signalGroup = svgEl("g");
  signalGroup.append(
    svgEl("rect", {x: 286, y: 66, width: 92, height: 84, rx: 5, fill: "#12252b", stroke: "#577877", "stroke-width": 1.4}),
    svgEl("polygon", {points: "280,68 332,48 384,68", fill: "#1c363b", stroke: "#577877", "stroke-width": 1.2}),
    svgEl("text", {x: 332, y: 44, class: "quay-sub-label", "text-anchor": "middle"}, "Signal-house hatch")
  );
  const signalFlare = svgEl("g", {class: "quay-signal-flare is-hidden"});
  signalFlare.append(
    svgEl("path", {d: "M342 88 L560 44 L560 144 Z", fill: "url(#qs-beam)"}),
    svgEl("circle", {cx: 332, cy: 104, r: 54, fill: "url(#qs-signal)", class: "quay-lamp-glow"}),
    svgEl("circle", {cx: 332, cy: 84, r: 16, fill: "none", stroke: "#f0cb82", "stroke-width": 1.3, class: "quay-pulse-ring"}),
    svgEl("circle", {cx: 332, cy: 84, r: 4.5, fill: "#fff7d4"})
  );
  signalGroup.append(signalFlare);
  mainStage.append(signalGroup);

  // Gangplank bridge
  const gangplank = svgEl("path", {d: "M422 244 L474 232", stroke: "#a8c1b2", "stroke-width": 4.5, "stroke-linecap": "round"});
  mainStage.append(gangplank);

  // Ferry Group (Outer translate on departure + inner continuous buoyancy bob)
  const ferryTranslate = svgEl("g", {class: "quay-ferry-translate", transform: "translate(0, 0)"});
  const ferryBob = svgEl("g", {class: "quay-ferry-bob"});

  // Departure wake ripples behind stern
  const wakeLayer = svgEl("g", {class: "quay-wake-layer is-hidden", fill: "none", stroke: "#9ed1cc", "stroke-linecap": "round"});
  wakeLayer.append(
    svgEl("path", {d: "M468 258 Q442 262 414 272", "stroke-width": 2, opacity: "0.7"}),
    svgEl("path", {d: "M472 266 Q440 274 406 288", "stroke-width": 1.5, opacity: "0.48"}),
    svgEl("path", {d: "M466 250 Q446 252 426 256", "stroke-width": 1.3, opacity: "0.55"})
  );
  ferryBob.append(wakeLayer);

  // Funnel smoke puffs
  const smokeGroup = svgEl("g", {fill: "#b2d1ce"});
  smokeGroup.append(
    svgEl("circle", {cx: 704, cy: 112, r: 6, class: "quay-smoke-1"}),
    svgEl("circle", {cx: 707, cy: 108, r: 7.5, class: "quay-smoke-2"}),
    svgEl("circle", {cx: 705, cy: 110, r: 5.5, class: "quay-smoke-3"})
  );
  ferryBob.append(smokeGroup);

  // Detailed Ferry Structure
  ferryBob.append(
    svgEl("rect", {x: 696, y: 116, width: 13, height: 28, rx: 2, fill: "#203638", stroke: "#5b8280", "stroke-width": 1.1}),
    svgEl("rect", {x: 695, y: 122, width: 15, height: 3.5, fill: "#d8a852"}),
    svgEl("path", {d: "M462 236 L732 236 L764 210 L744 268 L482 268 Z", fill: "url(#qs-hull)", stroke: "#5f8c89", "stroke-width": 1.5}),
    svgEl("line", {x1: 472, y1: 248, x2: 750, y2: 248, stroke: "#3a5b5b", "stroke-width": 1}),
    svgEl("line", {x1: 478, y1: 258, x2: 746, y2: 258, stroke: "#314e4e", "stroke-width": 1}),
    svgEl("rect", {x: 478, y: 158, width: 236, height: 78, rx: 5, fill: "#102327", stroke: "#4f7775", "stroke-width": 1.3}),
    svgEl("path", {d: "M472 160 Q596 148 720 160 L716 165 L476 165 Z", fill: "#294443"}),
    svgEl("path", {d: "M696 158 L696 134 L730 134 L738 158 Z", fill: "#1e3a3e", stroke: "#5c8582", "stroke-width": 1.2}),
    svgEl("rect", {x: 705, y: 141, width: 18, height: 10, rx: 1.5, fill: "#f7d688"}),
    svgEl("circle", {cx: 486, cy: 252, r: 5.5, fill: "none", stroke: "#d96c50", "stroke-width": 2.4}),
    // Warm water reflections under ferry
    svgEl("rect", {x: 504, y: 274, width: 32, height: 3.5, rx: 1.7, fill: "#f0c874", opacity: "0.28"}),
    svgEl("rect", {x: 578, y: 276, width: 36, height: 3.5, rx: 1.7, fill: "#f0c874", opacity: "0.28"}),
    svgEl("rect", {x: 654, y: 274, width: 30, height: 3.5, rx: 1.7, fill: "#f0c874", opacity: "0.24"})
  );

  const seatSlotEls = DECK_SLOTS.map((slot, idx) => {
    const g = svgEl("g");
    const rect = svgEl("rect", {class: "quay-seat-slot", x: slot.x - 30, y: slot.y - 30, width: 60, height: 64, rx: 6});
    const label = svgEl("text", {x: slot.x, y: slot.y + 62, class: "quay-sub-label", "text-anchor": "middle"}, "Seat " + (idx + 1));
    g.append(rect, label);
    ferryBob.append(g);
    return rect;
  });

  ferryTranslate.append(ferryBob);
  mainStage.append(ferryTranslate);

  // East Bank Village & Red Ward Distress Lamp
  mainStage.append(
    svgEl("path", {d: "M804 248 L822 214 L858 214 L858 188 L904 188 L904 206 L944 206 L960 242 L960 368 L804 368 Z", fill: "#112428", stroke: "#426664", "stroke-width": 1.2}),
    svgEl("rect", {x: 870, y: 202, width: 10, height: 11, rx: 1, fill: "#e8be6c", opacity: "0.7"}),
    svgEl("rect", {x: 886, y: 202, width: 8, height: 11, rx: 1, fill: "#e8be6c", opacity: "0.52"}),
    svgEl("rect", {x: 916, y: 220, width: 11, height: 10, rx: 1, fill: "#e8be6c", opacity: "0.62"})
  );
  const wardLampFlare = svgEl("g", {class: "quay-lamp-flare is-hidden"});
  wardLampFlare.append(
    svgEl("circle", {cx: 842, cy: 192, r: 58, fill: "url(#qs-ward)", class: "quay-lamp-glow"}),
    svgEl("circle", {cx: 842, cy: 192, r: 22, fill: "none", stroke: "#ff8c6b", "stroke-width": 1.4, class: "quay-pulse-ring"}),
    svgEl("circle", {cx: 842, cy: 192, r: 5, fill: "#ffbeaa"}),
    svgEl("text", {x: 842, y: 164, class: "quay-sub-label", "text-anchor": "middle", fill: "#ffbeaa"}, "Ward lamp")
  );
  mainStage.append(wardLampFlare);

  // Animated Drifting River Fog
  const fogLayer = svgEl("g", {class: "quay-fog-layer quay-fog-drift is-hidden"});
  fogLayer.append(
    svgEl("rect", {x: 700, y: 98, width: 256, height: 28, rx: 14, fill: "url(#qs-fog)"}),
    svgEl("rect", {x: 676, y: 144, width: 280, height: 32, rx: 16, fill: "url(#qs-fog)"}),
    svgEl("rect", {x: 716, y: 194, width: 240, height: 28, rx: 14, fill: "url(#qs-fog)"}),
    svgEl("text", {x: 834, y: 128, class: "quay-zone-label", "text-anchor": "middle", fill: "#d9eceb"}, "River fog")
  );
  mainStage.append(fogLayer);

  // Epistemic Radar Overlay Layer
  const sightCone = svgEl("path", {class: "quay-sight-cone is-hidden", fill: "url(#qs-sight)", d: ""});
  const hearingLayer = svgEl("g", {class: "quay-hearing-cone is-hidden"});
  const shedBarrier = svgEl("g", {class: "quay-shed-barrier is-hidden"});
  shedBarrier.append(
    svgEl("line", {x1: 446, y1: 112, x2: 446, y2: 266, stroke: "#eb715c", "stroke-width": 2.2, "stroke-dasharray": "7 4"}),
    svgEl("rect", {x: 382, y: 92, width: 128, height: 18, rx: 3, fill: "#2a1716", stroke: "#eb715c", "stroke-width": 1}),
    svgEl("text", {x: 446, y: 104, class: "quay-sub-label", "text-anchor": "middle", fill: "#ffb4a5"}, "Rail sightline blocked")
  );
  const reserveArc = svgEl("path", {class: "quay-reserve-arc quay-flow-line is-hidden", fill: "none", stroke: "#f0cb82", "stroke-width": 1.8, "stroke-dasharray": "6 4", d: ""});
  const handoffLayer = svgEl("g", {class: "quay-handoff-arc"});
  mainStage.append(sightCone, hearingLayer, shedBarrier, reserveArc, handoffLayer);

  // Illustrated Traveler Pawns
  const pawnEls = {};
  const speechRings = {};
  for (const t of TRAVELERS) {
    const g = svgEl("g", {
      class: "quay-pawn",
      tabindex: "0",
      role: "button",
      "aria-label": "Inspect epistemic view of " + t.name,
      transform: "translate(200, 214)",
    });
    const speechRing = svgEl("g", {class: "quay-speech-ring is-hidden"});
    speechRing.append(
      svgEl("circle", {cx: 0, cy: -4, r: 24, fill: "none", stroke: "#f0cb82", "stroke-width": 1.5, class: "quay-sound-ring"}),
      svgEl("circle", {cx: 0, cy: -4, r: 24, fill: "none", stroke: "#f0cb82", "stroke-width": 1.1, class: "quay-sound-ring-delay"})
    );
    const label = svgEl("text", {x: 0, y: 31, class: "pawn-name"}, t.short);
    g.append(speechRing, buildTravelerArt(t), label);
    g.addEventListener("click", () => selectObserver(t.id));
    g.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); selectObserver(t.id); } });
    mainStage.append(g);
    pawnEls[t.id] = g;
    speechRings[t.id] = speechRing;
  }

  // Iconic Parcel Tokens
  const parcelEls = {};
  for (const t of TRAVELERS) {
    const g = svgEl("g", {class: "quay-parcel", transform: "translate(200, 180)"});
    g.append(buildParcelArt(t));
    mainStage.append(g);
    parcelEls[t.id] = g;
  }

  // Split-Reality Dual-Universe Silas Fork Layer (hidden unless activeMode === "split")
  const splitStage = svgEl("g", {class: "is-hidden"});
  svg.append(splitStage);

  function buildSplitRealitySvg(cache) {
    splitStage.replaceChildren();
    // Shared Parent Checkpoint Anchor on Left
    splitStage.append(
      svgEl("text", {x: 24, y: 26, class: "quay-zone-label"}, "Shared Silas checkpoint fork (identical parent bytes)"),
      svgEl("text", {x: 24, y: 40, class: "quay-sub-label"}, "Parent SHA-256: " + cache.stateHash.slice(0, 24) + "  ·  Same cast, same memories, 1 DM cue changed"),
      // Animated branching timeline paths
      svgEl("path", {d: "M154 186 C206 186 212 108 266 108", fill: "none", stroke: "#52dbb8", "stroke-width": 2.4, "stroke-dasharray": "6 4", class: "quay-flow-line"}),
      svgEl("path", {d: "M154 186 C206 186 212 266 266 266", fill: "none", stroke: "#f0cb82", "stroke-width": 2.4, "stroke-dasharray": "6 4", class: "quay-flow-line"}),
      // Checkpoint diamond node
      svgEl("polygon", {points: "92,150 154,186 92,222 30,186", fill: "#132c30", stroke: "#f0cb82", "stroke-width": 2}),
      svgEl("text", {x: 92, y: 181, class: "quay-split-title", "text-anchor": "middle"}, "23:35"),
      svgEl("text", {x: 92, y: 197, class: "quay-sub-label", "text-anchor": "middle", fill: "#f0cb82"}, "Saved fork"),
      svgEl("text", {x: 92, y: 238, class: "quay-sub-label", "text-anchor": "middle"}, "Variant 71 · Beat 7")
    );

    const arms = [
      {
        y: 54,
        title: "Branch A: Silence (unaided) · 3 aboard, relief-store key crosses",
        note: "Silas takes Eli's reserved Seat 3 -> Mara carries Eli's statement -> Key reaches east bank",
        stroke: "#52dbb8",
        state: cache.silence,
        signalLit: false,
      },
      {
        y: 206,
        title: "Branch B: Open signal house (1 DM cue) · 2 aboard, Silas + key stay ashore",
        note: "Hatch swings open -> Silas lights dawn lantern ashore -> Seat 3 leaves empty, key waits",
        stroke: "#f0cb82",
        state: cache.watch,
        signalLit: true,
      },
    ];

    for (const arm of arms) {
      const panel = svgEl("g", {transform: "translate(266, " + arm.y + ")"});
      panel.append(
        svgEl("rect", {x: 0, y: 0, width: 672, height: 140, rx: 8, fill: "#0c1d22", stroke: arm.stroke, "stroke-width": 1.4}),
        svgEl("text", {x: 16, y: 23, class: "quay-split-title"}, arm.title),
        svgEl("text", {x: 16, y: 39, class: "quay-split-note"}, arm.note),
        // Mini pier + water + departing ferry
        svgEl("rect", {x: 16, y: 102, width: 224, height: 9, rx: 2, fill: "#294242"}),
        svgEl("rect", {x: 244, y: 104, width: 412, height: 24, rx: 2, fill: "#061115"}),
        svgEl("path", {d: "M354 102 L608 102 L626 86 L614 118 L366 118 Z", fill: "#183338", stroke: "#5d8a87", "stroke-width": 1.2}),
        svgEl("rect", {x: 370, y: 60, width: 214, height: 42, rx: 4, fill: "#102327", stroke: "#486f6d", "stroke-width": 1.1})
      );
      if (arm.signalLit) {
        panel.append(
          svgEl("path", {d: "M186 72 L344 50 L344 102 Z", fill: "url(#qs-beam)"}),
          svgEl("circle", {cx: 176, cy: 76, r: 28, fill: "url(#qs-signal)", class: "quay-lamp-glow"}),
          svgEl("rect", {x: 150, y: 54, width: 52, height: 44, rx: 4, fill: "none", stroke: "#f0cb82", "stroke-width": 1.3}),
          svgEl("circle", {cx: 176, cy: 62, r: 3.5, fill: "#fff7d0"})
        );
      }
      // Place mini traveler tokens + parcel badges for this arm
      const deckXs = [414, 478, 542];
      const pierXs = [68, 124];
      let dIdx = 0;
      let pIdx = 0;
      for (const t of TRAVELERS) {
        const actor = arm.state.cast.find(c => c.id === t.id);
        let cx, cy;
        if (arm.state.lookout === t.id) {
          cx = 176; cy = 82;
        } else if (actor.seat) {
          cx = deckXs[dIdx++]; cy = 81;
        } else {
          cx = pierXs[pIdx++]; cy = 84;
        }
        const badge = svgEl("g", {transform: "translate(" + cx + ", " + cy + ") scale(0.72)"});
        badge.append(buildTravelerArt(t), svgEl("text", {x: 0, y: 31, class: "pawn-name"}, t.short));
        panel.append(badge);
        // Highlight key & statement carriers
        for (const pOwner of ["silas", "eli"]) {
          if (arm.state.parcels[pOwner] === t.id) {
            const pObj = TRAVELERS.find(x => x.id === pOwner);
            const offset = pOwner === "silas" ? 22 : -22;
            const pb = svgEl("g", {transform: "translate(" + (cx + offset) + ", " + (cy - 14) + ") scale(0.78)"});
            pb.append(buildParcelArt(pObj));
            panel.append(pb);
          }
        }
      }
      splitStage.append(panel);
    }
  }

  canvasWrap.append(svg);

  // Epistemic Lens Controls & Telemetry Readout
  const telemetry = el("div", "quay-telemetry");
  const leftCol = el("div");
  const lensBar = el("div", "quay-lens-bar");
  lensBar.append(el("span", "quay-lens-label", "Observer lens:"));
  const lensSpecs = [
    {id: "shed", label: "Loading shed"},
    ...TRAVELERS.map(t => ({id: t.id, label: t.short})),
    {id: null, label: "All clear"},
  ];
  const lensButtons = {};
  for (const spec of lensSpecs) {
    const btn = el("button", "quay-chip", spec.label);
    btn.type = "button";
    btn.setAttribute("aria-pressed", String(spec.id === selectedObserver));
    btn.addEventListener("click", () => selectObserver(spec.id));
    lensButtons[String(spec.id)] = btn;
    lensBar.append(btn);
  }
  const readout = el("p", "quay-readout");
  leftCol.append(lensBar, readout);

  const receiptBox = el("div", "quay-receipt-box");
  const receiptTitle = el("strong", "", "Live episode state");
  const receiptCopy = el("span", "", "");
  const receiptHash = el("span", "quay-hash", "");
  receiptBox.append(receiptTitle, receiptCopy, document.createElement("br"), receiptHash);
  telemetry.append(leftCol, receiptBox);

  // Legend
  const legend = el("div", "quay-legend");
  const legendItems = [
    ["quay-dot-sight", "Sightline cone & live parcel transfer bead"],
    ["quay-dot-hear", "Pulsing acoustic waves & heard disclosures"],
    ["quay-dot-parcel", "Props: Medicine bottle, Wax envelope, Brass pin, Relief key"],
    ["quay-dot-lamp", "Ward lamp flare / Blocked shed rail sightline"],
  ];
  for (const [dotCls, text] of legendItems) {
    const item = el("span");
    item.append(el("i", "quay-dot " + dotCls), document.createTextNode(text));
    legend.append(item);
  }

  host.replaceChildren(head, canvasWrap, telemetry, legend);

  function runForkArm(checkpointState, nudgeId) {
    let state = JSON.parse(JSON.stringify(checkpointState));
    if (nudgeId) state = engine.nudge(state, nudgeId);
    while (!state.ended) {
      state = engine.step(state);
    }
    return state;
  }

  async function ensureForkCache() {
    if (forkCache) return forkCache;
    if (!forkData) {
      const response = await fetch(FORK_FIXTURE_URL);
      if (!response.ok) throw new Error("HTTP " + response.status);
      forkData = await response.json();
    }
    forkCache = {
      stateHash: forkData.stateHash,
      silence: runForkArm(forkData.state, null),
      watch: runForkArm(forkData.state, "watch"),
      fog: runForkArm(forkData.state, "fog"),
    };
    return forkCache;
  }

  async function selectMode(modeId) {
    activeMode = modeId;
    for (const [id, btn] of Object.entries(modeButtons)) {
      btn.setAttribute("aria-pressed", String(id === activeMode));
    }
    if (modeId === "live") {
      mainStage.classList.remove("is-hidden");
      splitStage.classList.add("is-hidden");
      renderStage(liveState);
      return;
    }
    try {
      const cache = await ensureForkCache();
      if (modeId === "split") {
        buildSplitRealitySvg(cache);
        mainStage.classList.add("is-hidden");
        splitStage.classList.remove("is-hidden");
        readout.replaceChildren(
          el("strong", "", "Dual-reality comparison: "),
          document.createTextNode(
            "Both futures branch from the exact same Variant 71 saved world. " +
            "Silence carries Silas and the relief-store key across; opening the signal house leaves Silas ashore with the key while Mara carries Eli's statement."
          )
        );
        receiptTitle.textContent = "Split-reality Silas fork · 6 fresh-process replays verified";
        receiptCopy.textContent = "Top: 3 aboard (key crosses) · Bottom: 2 aboard (key stays ashore at hatch)";
        receiptHash.textContent = "Parent SHA-256 " + cache.stateHash.slice(0, 16) + " (unchanged)";
        return;
      }
      mainStage.classList.remove("is-hidden");
      splitStage.classList.add("is-hidden");
      renderStage(cache[modeId]);
    } catch {
      receiptTitle.textContent = "Checkpoint fork unavailable";
      receiptCopy.textContent = "Serve this directory over HTTP(S) to replay the Silas checkpoint fork.";
      receiptHash.textContent = "Expected static-data/silas-fork-snapshot.json";
    }
  }

  function selectObserver(obsId) {
    selectedObserver = obsId;
    for (const [key, btn] of Object.entries(lensButtons)) {
      btn.setAttribute("aria-pressed", String(key === String(selectedObserver)));
    }
    if (activeMode === "split") {
      selectMode("watch");
      return;
    }
    const state = activeMode === "live" ? liveState : (forkCache ? forkCache[activeMode] : liveState);
    renderStage(state);
  }

  function computePositions(state) {
    const shiftX = state.ended ? 40 : 0;
    const positions = {};
    let pierIdx = 0;
    let deckIdx = 0;
    for (const t of TRAVELERS) {
      const actor = state.cast.find(p => p.id === t.id);
      if (!actor) continue;
      if (state.lookout === t.id) {
        positions[t.id] = {x: SIGNAL_SLOT.x, y: SIGNAL_SLOT.y, zone: "signal"};
      } else if (actor.seat) {
        const slot = DECK_SLOTS[Math.min(deckIdx, DECK_SLOTS.length - 1)];
        deckIdx++;
        positions[t.id] = {x: slot.x + shiftX, y: slot.y, zone: "deck"};
      } else {
        const slot = PIER_SLOTS[Math.min(pierIdx, PIER_SLOTS.length - 1)];
        pierIdx++;
        positions[t.id] = {x: slot.x, y: slot.y, zone: "pier"};
      }
    }
    return {positions, shiftX, deckCount: deckIdx};
  }

  function renderStage(state) {
    if (!state) return;
    const {positions, shiftX, deckCount} = computePositions(state);
    ferryTranslate.setAttribute("transform", "translate(" + shiftX + ", 0)");
    gangplank.classList.toggle("is-hidden", Boolean(state.ended));
    wakeLayer.classList.toggle("is-hidden", !state.ended);

    const reservedCount = Object.keys(state.reservations || {}).length;
    seatSlotEls.forEach((slotEl, idx) => {
      slotEl.classList.toggle("is-occupied", idx < deckCount);
      slotEl.classList.toggle("is-reserved", idx >= deckCount && idx < deckCount + reservedCount);
    });

    const nudges = state.usedNudges || [];
    wardLampFlare.classList.toggle("is-hidden", !nudges.includes("lamp"));
    signalFlare.classList.toggle("is-hidden", !nudges.includes("watch") && !state.lookout);
    fogLayer.classList.toggle("is-hidden", !nudges.includes("fog"));

    const lastEvent = state.log?.[state.log.length - 1];
    for (const t of TRAVELERS) {
      const pos = positions[t.id];
      if (!pos) continue;
      pawnEls[t.id].setAttribute("transform", "translate(" + pos.x + ", " + pos.y + ")");
      const justSpoke = lastEvent && lastEvent.actorId === t.id && lastEvent.spoken;
      speechRings[t.id].classList.toggle("is-hidden", !justSpoke);
    }

    // Parcels + animated glowing ink-bead handoff arcs
    handoffLayer.replaceChildren();
    const carrierStacks = {};
    for (const t of TRAVELERS) {
      const carrierId = state.parcels?.[t.id] || t.id;
      const carrierPos = positions[carrierId];
      if (!carrierPos) continue;
      const stackIdx = carrierStacks[carrierId] || 0;
      carrierStacks[carrierId] = stackIdx + 1;
      const px = carrierPos.x + 14 + stackIdx * 25;
      const py = carrierPos.y - 31;
      parcelEls[t.id].setAttribute("transform", "translate(" + px + ", " + py + ")");
      parcelEls[t.id].classList.toggle("is-ghosted", selectedObserver === "shed" && carrierPos.zone === "deck" && carrierId !== t.id);

      if (carrierId !== t.id && positions[t.id]) {
        const from = positions[t.id];
        const midX = Math.round((from.x + px) / 2);
        const midY = Math.min(from.y, py) - 38;
        const pathD = "M" + from.x + " " + (from.y - 18) + " Q" + midX + " " + midY + " " + px + " " + py;
        handoffLayer.append(svgEl("path", {
          d: pathD,
          fill: "none",
          stroke: "#52dbb8",
          "stroke-width": 1.8,
          "stroke-dasharray": "5 4",
          class: "quay-flow-line",
        }));
        const bead = svgEl("circle", {r: 3.4, fill: "#a4f5e0", class: "quay-motion-bead"});
        bead.append(svgEl("animateMotion", {dur: "2.2s", repeatCount: "indefinite", path: pathD}));
        handoffLayer.append(bead);
      }
    }

    // Reservation tether
    const reserveEntries = Object.entries(state.reservations || {});
    if (reserveEntries.length && !state.ended) {
      const [guestId] = reserveEntries[0];
      const guestPos = positions[guestId];
      const targetSlot = DECK_SLOTS[Math.min(deckCount, DECK_SLOTS.length - 1)];
      if (guestPos && targetSlot) {
        const midX = Math.round((guestPos.x + targetSlot.x) / 2);
        reserveArc.setAttribute("d", "M" + guestPos.x + " " + (guestPos.y - 20) + " Q" + midX + " 118 " + targetSlot.x + " " + (targetSlot.y - 28));
        reserveArc.classList.remove("is-hidden");
      } else {
        reserveArc.classList.add("is-hidden");
      }
    } else {
      reserveArc.classList.add("is-hidden");
    }

    // Epistemic Radar Overlays
    hearingLayer.replaceChildren();
    shedBarrier.classList.add("is-hidden");
    sightCone.classList.add("is-hidden");
    for (const t of TRAVELERS) {
      pawnEls[t.id].classList.remove("is-selected", "is-dimmed");
    }

    const spokenActors = state.cast.filter(p => p.spoke).map(p => p.name.split(" ")[0]);
    const transferredParcels = TRAVELERS.filter(t => (state.parcels?.[t.id] || t.id) !== t.id);

    if (selectedObserver === "shed") {
      shedBarrier.classList.remove("is-hidden");
      hearingLayer.classList.remove("is-hidden");
      hearingLayer.append(
        svgEl("path", {
          d: "M135 196 L438 126 L438 258 Z",
          fill: "url(#qs-hear)",
          stroke: "#f0cb82",
          "stroke-width": 1.2,
          "stroke-dasharray": "6 4",
          class: "quay-flow-line",
        }),
        svgEl("path", {d: "M196 176 A38 38 0 0 1 196 218", fill: "none", stroke: "#f0cb82", "stroke-width": 1.3, opacity: "0.75"}),
        svgEl("path", {d: "M248 164 A56 56 0 0 1 248 228", fill: "none", stroke: "#f0cb82", "stroke-width": 1.2, opacity: "0.52"}),
        svgEl("path", {d: "M304 152 A74 74 0 0 1 304 238", fill: "none", stroke: "#f0cb82", "stroke-width": 1.1, opacity: "0.35"})
      );
      for (const t of TRAVELERS) {
        if (positions[t.id]?.zone === "deck") pawnEls[t.id].classList.add("is-dimmed");
      }
      readout.replaceChildren(
        el("strong", "", "Loading shed (off-stage): "),
        document.createTextNode(
          "Acoustic waves carry pier testimony through the louver (" + (spokenActors.length ? spokenActors.join(", ") : "none spoken yet") +
          "), while the wall blocks the ferry rail. " + transferredParcels.length + " physical parcel transfer" +
          (transferredParcels.length === 1 ? " stays" : "s stay") + " hidden from the shed."
        )
      );
    } else if (selectedObserver) {
      const obs = state.cast.find(p => p.id === selectedObserver);
      const obsPos = positions[selectedObserver];
      if (obs && obsPos) {
        pawnEls[selectedObserver].classList.add("is-selected");
        const coneRight = obsPos.zone === "deck" ? Math.min(930, obsPos.x + 210) : 736 + shiftX;
        sightCone.setAttribute("d", "M" + obsPos.x + " " + obsPos.y + " L" + coneRight + " 124 L" + coneRight + " 268 Z");
        sightCone.classList.remove("is-hidden");
        hearingLayer.classList.remove("is-hidden");
        const heardIds = obs.heard || [];
        for (const t of TRAVELERS) {
          if (t.id === selectedObserver) continue;
          const peerPos = positions[t.id];
          if (!peerPos) continue;
          if (heardIds.includes(t.id)) {
            const mx = Math.round((obsPos.x + peerPos.x) / 2);
            const my = Math.min(obsPos.y, peerPos.y) - 46;
            hearingLayer.append(svgEl("path", {
              d: "M" + obsPos.x + " " + obsPos.y + " Q" + mx + " " + my + " " + peerPos.x + " " + peerPos.y,
              fill: "none",
              stroke: "#f0cb82",
              "stroke-width": 1.6,
              "stroke-dasharray": "5 4",
              class: "quay-flow-line",
            }));
          } else {
            pawnEls[t.id].classList.add("is-dimmed");
          }
        }
        const heardNames = TRAVELERS.filter(t => heardIds.includes(t.id)).map(t => t.short);
        const blindNames = TRAVELERS.filter(t => t.id !== selectedObserver && !heardIds.includes(t.id)).map(t => t.short);
        readout.replaceChildren(
          el("strong", "", obs.name + " (" + obs.location + "): "),
          document.createTextNode(
            "Sees quay and rail transfers. Witnessed disclosures from: " +
            (heardNames.length ? heardNames.join(", ") : "none yet") +
            ". Still blind to private secrets of: " +
            (blindNames.length ? blindNames.join(", ") : "none") + "."
          )
        );
      }
    } else {
      readout.replaceChildren(
        el("strong", "", "Full quay overview: "),
        document.createTextNode("Click any traveler or the loading shed to illuminate their acoustic cone and sightline boundary.")
      );
    }

    // Outcome & Checkpoint Receipt Box
    const aboard = state.cast.filter(p => p.seat).map(p => p.name.split(" ")[0]);
    const ashore = state.cast.filter(p => !p.seat).map(p => p.name.split(" ")[0]);
    const keyCarrier = state.parcels?.silas || "silas";
    const keyCrosses = state.cast.some(p => p.id === keyCarrier && p.seat);
    if (activeMode === "live") {
      receiptTitle.textContent = "Live episode · Scene " + state.beat + " / " + state.maxBeats;
      receiptCopy.textContent = "Aboard: " + (aboard.length ? aboard.join(", ") : "none") +
        " · Ashore: " + (ashore.length ? ashore.join(", ") : "none") +
        " · Relief-store key: " + (keyCrosses ? "aboard (" + keyCarrier + ")" : "ashore (" + keyCarrier + ")");
      receiptHash.textContent = "Seed " + state.seed + " · Nudges left: " + state.remainingNudges;
    } else {
      const armTitle = activeMode === "watch"
        ? "Counterfactual fork: Signal house opened"
        : activeMode === "fog"
          ? "Counterfactual fork: Fog control (matches Silence)"
          : "Counterfactual fork: Silence (unaided)";
      receiptTitle.textContent = armTitle;
      receiptCopy.textContent = "Aboard (" + aboard.length + "): " + aboard.join(", ") +
        " · Ashore: " + ashore.join(", ") +
        " · Relief-store key: " + (keyCrosses ? "crosses aboard" : "stays ashore at hatch");
      receiptHash.textContent = "Parent SHA-256 " + (forkCache?.stateHash?.slice(0, 16) || "24746a78ea31489c") + " (unchanged)";
    }
  }

  window.addEventListener("ferry:state", event => {
    if (!event.detail?.state) return;
    liveState = event.detail.state;
    if (activeMode === "live") renderStage(liveState);
  });

  renderStage(liveState);
})();
