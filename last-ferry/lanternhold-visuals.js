/* Illustrated Vector Exhibits for Lanternhold & Book Studio:
 * 1) Silver-Map Table & Memory-Thread Engraving (Fresh 0 vs Rehearsed 1,000)
 * 2) Interactive 1,000-Rehearsal Causal Trajectory Curve (static-data/lanternhold-curve.json)
 * 3) Animated 35mm Projection Booth Cutaway (static-data/book-studio-sample.json)
 * Zero inline styles, zero .style mutations, strict CSP safe.
 */
const SVG_NS = "http://www.w3.org/2000/svg";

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

/* =========================================================================
 * 1. Silver-Map Table & Memory-Thread Engraving (Fresh 0 vs Rehearsed 1,000)
 * ========================================================================= */
export function mountSilverMapStage(container) {
  if (!container) return;
  const wrap = el("div", "lh-exhibit");
  const bar = el("div", "lh-bar");
  const desc = el("p", "", "Toggle Take 3 between 0 and 1,000 rehearsals to watch Theo's rehearsal-2 clause arc into Mira's speech, etching the second road onto the silver plate.");
  const toggles = el("div", "lh-toggles");
  toggles.setAttribute("role", "group");
  toggles.setAttribute("aria-label", "Silver-map cast memory comparison");
  const btnFresh = el("button", "lh-btn", "Fresh cast (0 rehearsals)");
  btnFresh.type = "button";
  const btnReh = el("button", "lh-btn", "Rehearsed cast (1,000)");
  btnReh.type = "button";
  toggles.append(btnFresh, btnReh);
  bar.append(desc, toggles);

  const frame = el("div", "lh-frame");
  const svg = svgEl("svg", {
    class: "lh-svg",
    viewBox: "0 0 920 330",
    role: "img",
    "aria-label": "Illustrated Silver-Map council table showing Theo's learned clause arcing to Mira and unlocking the second engraved road while Rowan trades his shield for walking boots",
  });

  const defs = svgEl("defs");
  const bg = svgEl("linearGradient", {id: "sm-bg", x1: 0, y1: 0, x2: 1, y2: 1});
  bg.append(svgEl("stop", {offset: "0%", "stop-color": "#091511"}), svgEl("stop", {offset: "100%", "stop-color": "#162b23"}));
  const plateGrad = svgEl("linearGradient", {id: "sm-plate", x1: 0, y1: 0, x2: 0.8, y2: 1});
  plateGrad.append(
    svgEl("stop", {offset: "0%", "stop-color": "#384644"}),
    svgEl("stop", {offset: "52%", "stop-color": "#263332"}),
    svgEl("stop", {offset: "100%", "stop-color": "#1a2423"})
  );
  const goldGlow = svgEl("radialGradient", {id: "sm-gold", cx: "50%", cy: "50%", r: "50%"});
  goldGlow.append(svgEl("stop", {offset: "0%", "stop-color": "#ffe9a3", "stop-opacity": "0.85"}), svgEl("stop", {offset: "100%", "stop-color": "#e8b34c", "stop-opacity": "0"}));
  defs.append(bg, plateGrad, goldGlow);
  svg.append(defs);

  svg.append(svgEl("rect", {width: 920, height: 330, fill: "url(#sm-bg)"}));
  // Subtle blueprint dots
  for (let gx = 32; gx < 900; gx += 48) {
    for (let gy = 28; gy < 310; gy += 48) {
      svg.append(svgEl("circle", {cx: gx, cy: gy, r: 0.9, fill: "#2e4b40"}));
    }
  }

  // Central Engraved Silver Map Plate
  svg.append(
    svgEl("rect", {x: 248, y: 52, width: 424, height: 226, rx: 12, fill: "#12211c", stroke: "#7a6846", "stroke-width": 2.4}),
    svgEl("rect", {x: 262, y: 66, width: 396, height: 198, rx: 7, fill: "url(#sm-plate)", stroke: "#99aba8", "stroke-width": 1.6}),
    // Mountain contour ridge lines engraved into silver plate
    svgEl("path", {d: "M290 132 L344 92 L392 128 L450 86 L512 134 L564 96 L628 136", fill: "none", stroke: "#5c706e", "stroke-width": 1.3}),
    svgEl("path", {d: "M304 146 L352 114 L404 144 L456 108 L516 148 L572 118 L620 148", fill: "none", stroke: "#475958", "stroke-width": 1}),
    // Compass rose on right corner of silver plate
    svgEl("circle", {cx: 616, cy: 102, r: 16, fill: "none", stroke: "#8aa09d", "stroke-width": 1}),
    svgEl("polygon", {points: "616,84 620,102 616,120 612,102", fill: "#b8c9c6", opacity: "0.75"}),
    svgEl("polygon", {points: "598,102 616,98 634,102 616,106", fill: "#8aa09d", opacity: "0.65"}),
    // Upper Mountain Pass Road (always lit in teal)
    svgEl("path", {d: "M284 176 C358 148 446 142 528 158 C576 167 610 156 638 142", fill: "none", stroke: "#52dbb8", "stroke-width": 3.4, "stroke-linecap": "round"}),
    svgEl("text", {x: 458, y: 138, class: "lh-label", "text-anchor": "middle", fill: "#8cebd1"}, "Mountain pass (saved in both takes)"),
    // Empty margin box at bottom of silver plate
    svgEl("rect", {x: 282, y: 226, width: 356, height: 26, rx: 4, fill: "#182423", stroke: "#697c79", "stroke-width": 1, "stroke-dasharray": "4 3"})
  );

  // Lower Well Road: Dark (fresh) vs Etched Gold (rehearsed)
  const wellDark = svgEl("g");
  wellDark.append(
    svgEl("path", {d: "M284 196 C362 214 452 218 534 202 C578 194 612 200 638 210", fill: "none", stroke: "#586868", "stroke-width": 2.4, "stroke-dasharray": "6 5"}),
    svgEl("text", {x: 458, y: 243, class: "lh-sub", "text-anchor": "middle"}, "Empty margin: well road left dark without clause")
  );
  const wellGold = svgEl("g");
  wellGold.append(
    svgEl("path", {d: "M284 196 C362 214 452 218 534 202 C578 194 612 200 638 210", fill: "none", stroke: "#f3c76b", "stroke-width": 3.8, "stroke-linecap": "round", class: "lh-road-lit"}),
    svgEl("text", {x: 458, y: 243, class: "lh-label", "text-anchor": "middle", fill: "#f7d98e"}, "Margin signed: Rowan walks pass each new moon for 1 year")
  );
  svg.append(wellDark, wellGold);

  // 4 Adventurer Medallions around the Silver Plate
  const seats = [
    {id: "theo", name: "Theo", role: "Archivist · Keeps leaf", x: 112, y: 92, color: "#7ba7d6"},
    {id: "mira", name: "Mira", role: "Chronicler · Clause", x: 112, y: 238, color: "#52dbb8"},
    {id: "inez", name: "Inez", role: "Ranger · Survey needle", x: 808, y: 92, color: "#e8b95a"},
    {id: "rowan", name: "Rowan", role: "Warden · New-moon pact", x: 808, y: 238, color: "#d97b5c"},
  ];
  for (const s of seats) {
    const g = svgEl("g", {transform: "translate(" + s.x + ", " + s.y + ")"});
    g.append(
      svgEl("rect", {x: -96, y: -38, width: 192, height: 76, rx: 8, fill: "#11221d", stroke: s.color, "stroke-width": 1.4}),
      svgEl("circle", {cx: -66, cy: 0, r: 20, fill: "#18312a", stroke: s.color, "stroke-width": 1.6}),
      svgEl("text", {x: -36, y: -6, class: "lh-title"}, s.name),
      svgEl("text", {x: -36, y: 12, class: "lh-sub"}, s.role)
    );
    // Role-specific crisp vector emblem inside circle
    if (s.id === "theo") {
      g.append(svgEl("rect", {x: -73, y: -9, width: 14, height: 18, rx: 2, fill: "#f2e5c6", stroke: "#7a6345", "stroke-width": 1}),
        svgEl("line", {x1: -70, y1: -3, x2: -62, y2: -3, stroke: "#695439", "stroke-width": 1.2}),
        svgEl("line", {x1: -70, y1: 2, x2: -62, y2: 2, stroke: "#695439", "stroke-width": 1.2}));
    } else if (s.id === "mira") {
      g.append(svgEl("circle", {cx: -66, cy: 0, r: 9, fill: "none", stroke: "#52dbb8", "stroke-width": 1.6}),
        svgEl("polygon", {points: "-66,-8 -63,0 -66,8 -69,0", fill: "#f0cb82"}));
    } else if (s.id === "inez") {
      g.append(svgEl("line", {x1: -75, y1: 9, x2: -57, y2: -9, stroke: "#f3ca78", "stroke-width": 2.2, "stroke-linecap": "round"}),
        svgEl("circle", {cx: -57, cy: -9, r: 3, fill: "#fff2c2"}));
    }
    svg.append(g);
  }

  // Rowan's transforming emblem: Bronze Shield (fresh) vs Walking Boots (rehearsed)
  const rowanShield = svgEl("g", {transform: "translate(742, 238)"});
  rowanShield.append(
    svgEl("path", {d: "M-8 -9 L8 -9 L8 1 Q0 11 -8 1 Z", fill: "#695138", stroke: "#d99d62", "stroke-width": 1.5}),
    svgEl("line", {x1: 0, y1: -8, x2: 0, y2: 8, stroke: "#d99d62", "stroke-width": 1.2})
  );
  const rowanBoots = svgEl("g", {transform: "translate(742, 238)"});
  rowanBoots.append(
    svgEl("path", {d: "M-9 -7 L-3 -7 L-3 3 L3 3 L3 8 L-9 8 Z", fill: "#e8b95a", stroke: "#2b2013", "stroke-width": 1}),
    svgEl("path", {d: "M0 -4 L6 -4 L6 5 L11 5 L11 9 L0 9 Z", fill: "#f7d98e", stroke: "#2b2013", "stroke-width": 1})
  );
  svg.append(rowanShield, rowanBoots);

  // Animated Golden Memory Thread from Theo -> Mira -> Silver Plate -> Rowan
  const threadGroup = svgEl("g");
  const path1 = "M112 130 C112 166 112 178 112 200";
  const path2 = "M208 238 C232 238 242 206 284 196";
  const path3 = "M638 210 C676 214 692 238 712 238";
  for (const [d, dur] of [[path1, "1.6s"], [path2, "1.8s"], [path3, "1.8s"]]) {
    threadGroup.append(svgEl("path", {d, fill: "none", stroke: "#f0cb82", "stroke-width": 2.4, "stroke-dasharray": "6 4", class: "lh-flow"}));
    const bead = svgEl("circle", {r: 3.8, fill: "#fff4c6", class: "lh-motion-bead"});
    bead.append(svgEl("animateMotion", {dur, repeatCount: "indefinite", path: d}));
    threadGroup.append(bead);
  }
  threadGroup.append(
    svgEl("rect", {x: 42, y: 152, width: 140, height: 22, rx: 4, fill: "#282214", stroke: "#f0cb82", "stroke-width": 1}),
    svgEl("text", {x: 112, y: 166, class: "lh-sub", "text-anchor": "middle", fill: "#f7d98e"}, "Rehearsal 2 notebook")
  );
  svg.append(threadGroup);

  frame.append(svg);
  const readout = el("div", "lh-readout");
  wrap.append(bar, frame, readout);
  container.replaceChildren(wrap);

  function setMode(rehearsed) {
    btnFresh.setAttribute("aria-pressed", String(!rehearsed));
    btnReh.setAttribute("aria-pressed", String(rehearsed));
    wellDark.setAttribute("class", rehearsed ? "lh-hidden" : "lh-shown");
    wellGold.setAttribute("class", rehearsed ? "lh-shown" : "lh-hidden");
    threadGroup.setAttribute("class", rehearsed ? "lh-shown" : "lh-hidden");
    rowanShield.setAttribute("class", rehearsed ? "lh-hidden" : "lh-shown");
    rowanBoots.setAttribute("class", rehearsed ? "lh-shown" : "lh-hidden");
    if (rehearsed) {
      readout.replaceChildren(
        el("strong", "", "Rehearsed cast (1,000 rehearsals): "),
        document.createTextNode("Mira cites Theo's rehearsal-2 disclosure of the mapwright's margin clause. Rowan hangs up his shield, asks for walking boots, and pledges 12 new-moon patrols so Inez preserves both roads."),
        el("span", "lh-pill", "Ending: Two roads on one plate")
      );
    } else {
      readout.replaceChildren(
        el("strong", "", "Fresh cast (0 rehearsals): "),
        document.createTextNode("No cast member carries Theo's clause from backstage practice. The mountain pass is saved, the well road stays dark, and Rowan keeps his gate shield."),
        el("span", "lh-pill", "Ending: Well road dark")
      );
    }
  }

  btnFresh.addEventListener("click", () => setMode(false));
  btnReh.addEventListener("click", () => setMode(true));
  setMode(true);
}

/* =========================================================================
 * 2. Interactive 1,000-Rehearsal Causal Trajectory Curve
 * ========================================================================= */
export async function mountRehearsalCurve(container, url = "static-data/lanternhold-curve.json") {
  if (!container) return;
  try {
    const res = await fetch(url);
    if (!res.ok) throw new Error("HTTP " + res.status);
    const data = await res.json();
    const milestones = data.milestones || [];
    if (!milestones.length) return;

    const wrap = el("div", "lh-exhibit");
    const bar = el("div", "lh-bar");
    bar.append(el("p", "", "Click any checkpoint milestone across 0 to 1,000 rehearsals. Craft hits 4.00/4 by rehearsal 240 while asides collapse from 123 to 10 and unique lines plateau at 101."));
    const frame = el("div", "lh-frame");

    const W = 920;
    const H = 268;
    const padL = 62;
    const padR = 46;
    const padT = 36;
    const padB = 46;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;
    const xAt = idx => padL + Math.round((idx / (milestones.length - 1)) * plotW);
    const yCraft = score => padT + Math.round((1 - score / 4) * plotH);
    const yAsides = count => padT + Math.round((1 - count / 200) * plotH);

    const svg = svgEl("svg", {
      class: "lh-svg",
      viewBox: "0 0 " + W + " " + H,
      role: "group",
      "aria-label": "Interactive 1,000-rehearsal curve plotting ensemble craft rising to 4.00 while asides collapse and unique spoken lines plateau at 101",
    });
    svg.append(svgEl("rect", {width: W, height: H, fill: "#0b181b"}));

    // Horizontal gridlines
    for (const [label, yVal] of [["4.0 / 4", 0], ["3.0", 0.25], ["2.0", 0.5], ["1.0", 0.75], ["0", 1]]) {
      const y = padT + Math.round(yVal * plotH);
      svg.append(
        svgEl("line", {x1: padL, y1: y, x2: W - padR, y2: y, stroke: "#1f3539", "stroke-width": 1}),
        svgEl("text", {x: padL - 10, y: y + 4, class: "lh-sub", "text-anchor": "end"}, label)
      );
    }

    // Rehearsal 200 unique-line plateau callout band (between index 4 [120] and index 5 [240])
    const xPlateau = Math.round((xAt(4) + xAt(5)) / 2) + 18;
    svg.append(
      svgEl("line", {x1: xPlateau, y1: padT, x2: xPlateau, y2: padT + plotH, stroke: "#d99242", "stroke-width": 1.5, "stroke-dasharray": "5 4"}),
      svgEl("rect", {x: xPlateau + 8, y: padT + 22, width: 256, height: 22, rx: 4, fill: "#2b2013", stroke: "#d99242", "stroke-width": 1}),
      svgEl("text", {x: xPlateau + 16, y: padT + 37, class: "lh-sub", fill: "#f7ce91"}, "Rehearsal 200: 97 / 101 unique lines")
    );

    // Build smooth polylines
    const craftPts = milestones.map((m, i) => xAt(i) + "," + yCraft(m.mean_score)).join(" ");
    const asidePts = milestones.map((m, i) => xAt(i) + "," + yAsides(m.asides)).join(" ");
    const craftArea = padL + "," + (padT + plotH) + " " + craftPts + " " + xAt(milestones.length - 1) + "," + (padT + plotH);

    svg.append(
      svgEl("polygon", {points: craftArea, fill: "#52dbb8", opacity: "0.11"}),
      svgEl("polyline", {points: asidePts, fill: "none", stroke: "#98a9b5", "stroke-width": 2, "stroke-dasharray": "6 4"}),
      svgEl("polyline", {points: craftPts, fill: "none", stroke: "#52dbb8", "stroke-width": 3, "stroke-linejoin": "round", "stroke-linecap": "round"})
    );

    // Legend top-left inside chart
    svg.append(
      svgEl("line", {x1: padL + 8, y1: 18, x2: padL + 28, y2: 18, stroke: "#52dbb8", "stroke-width": 3}),
      svgEl("text", {x: padL + 35, y: 22, class: "lh-sub", fill: "#b5e8db"}, "Ensemble craft (/4)"),
      svgEl("line", {x1: padL + 178, y1: 18, x2: padL + 198, y2: 18, stroke: "#98a9b5", "stroke-width": 2, "stroke-dasharray": "5 3"}),
      svgEl("text", {x: padL + 205, y: 22, class: "lh-sub"}, "Asides across 64 takes (scale 0 to 200)")
    );

    const readout = el("div", "lh-readout");
    const dotEls = [];

    function selectMilestone(idx) {
      const m = milestones[idx];
      dotEls.forEach((d, i) => {
        d.setAttribute("r", i === idx ? "7.5" : "5");
        d.setAttribute("fill", i === idx ? "#f0cb82" : "#52dbb8");
      });
      readout.replaceChildren(
        el("strong", "", "Milestone: " + m.rehearsals.toLocaleString("en-US") + " rehearsals · "),
        document.createTextNode(
          "Mean craft " + m.mean_score.toFixed(2) + " / 4 · Answered questions " + m.answered_questions +
          " · Asides " + m.asides + " · Takes using borrowed lore " + m.notebook_takes + " / 64 · Silver-map compromises " + m.silver_compromises + " / 32."
        ),
        el("span", "lh-pill", "All 6 facts known by rehearsal " + data.all_seats_know_all_facts_after)
      );
    }

    milestones.forEach((m, i) => {
      const cx = xAt(i);
      const cy = yCraft(m.mean_score);
      svg.append(
        svgEl("text", {x: cx, y: H - 16, class: "lh-sub", "text-anchor": "middle"}, String(m.rehearsals)),
        svgEl("circle", {cx, cy: yAsides(m.asides), r: 3.2, fill: "#98a9b5"})
      );
      const dot = svgEl("circle", {
        cx, cy, r: 5, fill: "#52dbb8", stroke: "#0b181b", "stroke-width": 2,
        class: "curve-dot", tabindex: "0", role: "button",
        "aria-label": "Inspect milestone " + m.rehearsals + " rehearsals",
      });
      dot.addEventListener("click", () => selectMilestone(i));
      dot.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); selectMilestone(i); } });
      svg.append(dot);
      dotEls.push(dot);
    });

    frame.append(svg);
    wrap.append(bar, frame, readout);
    container.replaceChildren(wrap);
    selectMilestone(milestones.length - 1);
  } catch {
    container.textContent = "Rehearsal trajectory curve unavailable until served over HTTP(S).";
  }
}

/* =========================================================================
 * 3. Animated 35mm Projection Booth Cutaway (Book Studio: The Room on Track Two)
 * ========================================================================= */
export async function mountBoothCutaway(container, url = "static-data/book-studio-sample.json") {
  if (!container) return;
  try {
    const res = await fetch(url);
    if (!res.ok) throw new Error("HTTP " + res.status);
    const sample = await res.json();
    const byId = Object.fromEntries((sample.branches || []).map(b => [b.branch_id, b]));
    const silentBranch = byId.silent_print_branch;
    const soundBranch = byId.sound_print_branch;
    if (!silentBranch || !soundBranch) return;

    const wrap = el("div", "lh-exhibit");
    const bar = el("div", "lh-bar");
    bar.append(el("p", "", "Public fictional Book Studio demo (The Room on Track Two). Switch reels to watch Kit's sound print pulse Nell's three thimble taps while Jo downstairs stays isolated behind the booth floor."));

    const toggles = el("div", "lh-toggles");
    toggles.setAttribute("role", "group");
    toggles.setAttribute("aria-label", "Book Studio projection branch toggle");
    const btnSilent = el("button", "lh-btn", "Take 0: Picture-only print (silent)");
    btnSilent.type = "button";
    const btnSound = el("button", "lh-btn", "Take 4: Blue-stripe sound print");
    btnSound.type = "button";
    toggles.append(btnSilent, btnSound);
    bar.append(toggles);

    const frame = el("div", "lh-frame");
    const svg = svgEl("svg", {
      class: "lh-svg",
      viewBox: "0 0 920 310",
      role: "img",
      "aria-label": "Animated 35mm Caravel projection booth cutaway showing spinning film reels, flickering projector light beam, brass thimble soundwaves, and Jo downstairs behind the acoustic floor slab",
    });

    const defs = svgEl("defs");
    const beamG = svgEl("linearGradient", {id: "pb-beam", x1: 0, y1: 0.5, x2: 1, y2: 0.5});
    beamG.append(svgEl("stop", {offset: "0%", "stop-color": "#fff2c2", "stop-opacity": "0.62"}), svgEl("stop", {offset: "100%", "stop-color": "#f2cb72", "stop-opacity": "0.06"}));
    defs.append(beamG);
    svg.append(defs);

    svg.append(
      svgEl("rect", {width: 920, height: 310, fill: "#0c171b"}),
      // Upper projection booth room
      svgEl("rect", {x: 24, y: 24, width: 410, height: 158, rx: 6, fill: "#132328", stroke: "#48686c", "stroke-width": 1.6}),
      svgEl("text", {x: 40, y: 44, class: "lh-label"}, "Upstairs: Caravel projection booth (Kit & Bess)"),
      // Thick acoustic floor slab separating booth from downstairs lobby
      svgEl("rect", {x: 24, y: 184, width: 410, height: 14, fill: "#283a3e", stroke: "#d97a5b", "stroke-width": 1.2}),
      svgEl("text", {x: 229, y: 194, class: "lh-sub", "text-anchor": "middle", fill: "#f2b8a3"}, "Booth floor barrier: Scene 1 disclosure unheard downstairs"),
      // Downstairs lobby (Jo)
      svgEl("rect", {x: 24, y: 200, width: 410, height: 86, rx: 6, fill: "#0f1c20", stroke: "#385256", "stroke-width": 1.3}),
      svgEl("text", {x: 40, y: 220, class: "lh-label", fill: "#8ca8ac"}, "Downstairs lobby: Jo counts torn tickets"),
      svgEl("circle", {cx: 86, cy: 254, r: 16, fill: "#193035", stroke: "#7a9ca3", "stroke-width": 1.4}),
      svgEl("text", {x: 86, y: 258, class: "lh-label", "text-anchor": "middle", fill: "#d4e6ea"}, "Jo"),
      svgEl("text", {x: 114, y: 250, class: "lh-sub", fill: "#c2d6da"}, "Knows Nell's three taps: false (absent in Scene 1)"),
      svgEl("text", {x: 114, y: 266, class: "lh-sub"}, "Counts returning crowd; cannot credit Nell unheard"),
      // Right cinema auditorium + screen
      svgEl("rect", {x: 454, y: 24, width: 442, height: 262, rx: 6, fill: "#0a1316", stroke: "#3c585c", "stroke-width": 1.4}),
      svgEl("text", {x: 472, y: 44, class: "lh-label"}, "Auditorium screen: Mill Gates (final Friday reel)"),
      // Projector window glass
      svgEl("rect", {x: 430, y: 84, width: 10, height: 42, rx: 2, fill: "#8ec6be", opacity: "0.7"}),
      // Flickering projector light cone
      svgEl("polygon", {points: "438,105 846,56 846,216", fill: "url(#pb-beam)", class: "lh-beam"}),
      // Cinema screen frame
      svgEl("rect", {x: 844, y: 54, width: 14, height: 164, rx: 2, fill: "#f2ead6", stroke: "#998a6c", "stroke-width": 1.4}),
      // Audience silhouette row
      svgEl("path", {d: "M486 286 Q504 252 522 286 M538 286 Q556 248 574 286 M592 286 Q610 250 628 286 M648 286 Q666 254 684 286 M706 286 Q724 250 742 286", fill: "#18292d", stroke: "#314c50", "stroke-width": 1.2})
    );

    // 35mm Projector Body & Twin Spinning Reels
    const reel1Ring = svgEl("circle", {cx: 262, cy: 76, r: 22, fill: "#172b30", stroke: "#52dbb8", "stroke-width": 3});
    const reel2Ring = svgEl("circle", {cx: 326, cy: 146, r: 18, fill: "#172b30", stroke: "#52dbb8", "stroke-width": 2.5});

    function buildSpokes(cx, cy, r) {
      const g = svgEl("g", {class: "lh-reel"});
      for (let a = 0; a < 360; a += 60) {
        const rad = (a * Math.PI) / 180;
        g.append(svgEl("line", {
          x1: cx, y1: cy,
          x2: (cx + Math.cos(rad) * (r - 4)).toFixed(1),
          y2: (cy + Math.sin(rad) * (r - 4)).toFixed(1),
          stroke: "#8fb3b0", "stroke-width": 1.6,
        }));
      }
      g.append(svgEl("circle", {cx, cy, r: 4, fill: "#f0cb82"}));
      return g;
    }

    svg.append(
      reel1Ring, buildSpokes(262, 76, 22),
      reel2Ring, buildSpokes(326, 146, 18),
      svgEl("rect", {x: 274, y: 92, width: 78, height: 42, rx: 4, fill: "#20373c", stroke: "#6c9194", "stroke-width": 1.4}),
      svgEl("polygon", {points: "352,102 384,96 384,118 352,112", fill: "#38575c", stroke: "#8ab0b2", "stroke-width": 1.2}),
      // Kit & Bess badges in booth
      svgEl("circle", {cx: 96, cy: 124, r: 18, fill: "#1b3639", stroke: "#52dbb8", "stroke-width": 1.6}),
      svgEl("text", {x: 96, y: 128, class: "lh-label", "text-anchor": "middle", fill: "#e6f5f2"}, "Kit"),
      svgEl("circle", {cx: 162, cy: 124, r: 18, fill: "#262c22", stroke: "#f0cb82", "stroke-width": 1.6}),
      svgEl("text", {x: 162, y: 128, class: "lh-label", "text-anchor": "middle", fill: "#f7e7be"}, "Bess"),
      svgEl("text", {x: 128, y: 160, class: "lh-sub", "text-anchor": "middle", fill: "#e8d29c"}, "Brass thimble: 3 taps")
    );

    // Cinema Sound Horn + 3 Pulsing Thimble-Tap Soundwaves (visible only on Blue-Stripe Sound Print)
    svg.append(
      svgEl("polygon", {points: "790,126 832,112 832,144 790,130", fill: "#2a4448", stroke: "#8aa8ab", "stroke-width": 1.2})
    );
    const soundWaves = svgEl("g");
    soundWaves.append(
      svgEl("circle", {cx: 788, cy: 128, r: 12, fill: "none", stroke: "#f3ca78", "stroke-width": 2, class: "lh-tap-1"}),
      svgEl("circle", {cx: 788, cy: 128, r: 20, fill: "none", stroke: "#f3ca78", "stroke-width": 1.7, class: "lh-tap-2"}),
      svgEl("circle", {cx: 788, cy: 128, r: 28, fill: "none", stroke: "#52dbb8", "stroke-width": 1.5, class: "lh-tap-3"}),
      svgEl("rect", {x: 526, y: 112, width: 224, height: 34, rx: 5, fill: "#122a27", stroke: "#f3ca78", "stroke-width": 1.3}),
      svgEl("text", {x: 638, y: 127, class: "lh-label", "text-anchor": "middle", fill: "#ffe8a6"}, "3 thimble taps through the horn"),
      svgEl("text", {x: 638, y: 141, class: "lh-sub", "text-anchor": "middle", fill: "#9debd6"}, "By beat 4 the mill room is singing")
    );
    const silentBanner = svgEl("g");
    silentBanner.append(
      svgEl("rect", {x: 526, y: 112, width: 224, height: 34, rx: 5, fill: "#182124", stroke: "#6c7f82", "stroke-width": 1.2}),
      svgEl("text", {x: 638, y: 127, class: "lh-label", "text-anchor": "middle", fill: "#c6d4d6"}, "Picture-only print: horn silent"),
      svgEl("text", {x: 638, y: 141, class: "lh-sub", "text-anchor": "middle"}, "Women file through the gate in silence")
    );
    svg.append(soundWaves, silentBanner);

    frame.append(svg);
    const readout = el("div", "lh-readout");
    wrap.append(bar, frame, readout);
    container.replaceChildren(wrap);

    function setBranch(isSound) {
      btnSilent.setAttribute("aria-pressed", String(!isSound));
      btnSound.setAttribute("aria-pressed", String(isSound));
      const b = isSound ? soundBranch : silentBranch;
      const strokeColor = isSound ? "#52dbb8" : "#788b8e";
      reel1Ring.setAttribute("stroke", strokeColor);
      reel2Ring.setAttribute("stroke", strokeColor);
      soundWaves.setAttribute("class", isSound ? "lh-shown" : "lh-hidden");
      silentBanner.setAttribute("class", isSound ? "lh-hidden" : "lh-shown");
      const lastAct = b.takes[1].events.find(e => e.actor === "kit")?.text || "";
      readout.replaceChildren(
        el("strong", "", (isSound ? "Take 4 (blue-stripe sound print): " : "Take 0 (picture-only print): ")),
        document.createTextNode(lastAct),
        el("span", "lh-pill", "Reel: " + b.reel_after_scene1 + " · Kit knows: " + b.kit_knows_three_taps + " · Jo knows: " + b.jo_knows_three_taps)
      );
    }

    btnSilent.addEventListener("click", () => setBranch(false));
    btnSound.addEventListener("click", () => setBranch(true));
    setBranch(true);
  } catch {
    container.textContent = "Book Studio projection booth sample unavailable until served over HTTP(S).";
  }
}

const mapEl = document.querySelector("[data-silver-map-stage]");
if (mapEl) mountSilverMapStage(mapEl);
const curveEl = document.querySelector("[data-rehearsal-curve]");
if (curveEl) mountRehearsalCurve(curveEl, curveEl.dataset.rehearsalCurve || "static-data/lanternhold-curve.json");
const boothEl = document.querySelector("[data-booth-cutaway]");
if (boothEl) mountBoothCutaway(boothEl, boothEl.dataset.boothCutaway || "static-data/book-studio-sample.json");
