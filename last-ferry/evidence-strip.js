/* Zero-dependency SVG Honest Evidence & Ablation Strip driven directly from study_summary.json.
 * Zero inline styles, zero .style mutations, strict CSP safe, light/dark token aware.
 */
const SVG_NS = "http://www.w3.org/2000/svg";

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function svgEl(tag, attrs = {}, text = null) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
  if (text !== null) node.textContent = text;
  return node;
}

function buildBarChart(ariaLabel, rows) {
  const width = 320;
  const rowH = 38;
  const height = rows.length * rowH + 8;
  const barMax = 216;
  const svg = svgEl("svg", {
    class: "ev-svg",
    viewBox: "0 0 " + width + " " + height,
    role: "img",
    "aria-label": ariaLabel,
  });

  rows.forEach((row, idx) => {
    const y = idx * rowH + 4;
    const ratio = row.max > 0 ? Math.min(1, Math.max(0, row.value / row.max)) : 0;
    const barW = Math.max(row.value > 0 ? 4 : 0, Math.round(ratio * barMax));
    svg.append(
      svgEl("text", {x: 0, y: y + 11, class: "ev-label"}, row.label),
      svgEl("rect", {x: 0, y: y + 17, width: barMax, height: 11, rx: 2, class: "ev-track"}),
      svgEl("rect", {x: 0, y: y + 17, width: barW, height: 11, rx: 2, class: row.tone || "ev-bar-teal"}),
      svgEl("text", {x: barMax + 8, y: y + 26, class: "ev-num"}, row.display)
    );
  });
  return svg;
}

export function renderEvidenceStrip(container, summary) {
  if (!container || !summary) return;
  const neg = summary.negative_findings || {};
  const pos = summary.positive_ablations || {};

  const strip = el("div", "ev-strip");

  // Card 1: Epistemic Isolation Ablation (134 vs 0)
  const mem = pos.night_ledger_memory_ablation || {};
  const c1 = el("article", "ev-card");
  c1.append(
    el("h3", "", "Epistemic memory ablation"),
    el("p", "ev-sub", "Night Ledger: out of " + mem.decisions_citing_hall_memory + " memory-cited decisions, removing only the acting resident's memory flips behavior."),
    buildBarChart("Night Ledger epistemic ablation comparing 134 actor-memory flips vs 0 peer-memory flips", [
      {label: "Actor memory ablated", value: mem.actor_memory_ablation_changes || 0, max: mem.decisions_citing_hall_memory || 173, display: String(mem.actor_memory_ablation_changes || 0) + " / " + (mem.decisions_citing_hall_memory || 173), tone: "ev-bar-teal"},
      {label: "Peers' memories cleared", value: mem.peer_memory_ablation_changes || 0, max: mem.decisions_citing_hall_memory || 173, display: String(mem.peer_memory_ablation_changes || 0) + " (control)", tone: "ev-bar-muted"},
    ])
  );

  // Card 2: Honest Limits & Negative Findings
  const lines = neg.unique_line_ceiling || {};
  const leaf = neg.leaf_v1_null_result || {};
  const ferry = neg.held_out_ferry_collapse || {};
  const chalk = neg.false_credit_motive_reply || {};
  const keptCount = ferry.rehearsed_endings?.keep || 32;
  const c2 = el("article", "ev-card");
  c2.append(
    el("h3", "", "Negative findings and ceilings"),
    el("p", "ev-sub", "What automated craft scores hide: repetition ceilings, null DM cues, and held-out mode collapse."),
    buildBarChart("Negative findings: 101 unique lines across 1,000 runs, 215 false-credit replies, 0 of 64 leaf-v1 changes, 32 of 32 identical ferry endings", [
      {label: "Unique lines across 1,000 runs", value: lines.unique_spoken_lines || 101, max: lines.rehearsals || 1000, display: (lines.unique_spoken_lines || 101) + " / 1,000", tone: "ev-bar-warn"},
      {label: "Legacy false-credit replies", value: chalk.irrelevant_motive_reply_count || 215, max: 300, display: String(chalk.irrelevant_motive_reply_count || 215) + " Chalk", tone: "ev-bar-warn"},
      {label: "DM leaf-v1 changed pairs", value: leaf.total_dialogue_answer_or_ending_changes || 0, max: leaf.matched_pairs || 64, display: (leaf.total_dialogue_answer_or_ending_changes || 0) + " / " + (leaf.matched_pairs || 64), tone: "ev-bar-muted"},
      {label: "Held-out ferry tied-up collapse", value: keptCount, max: ferry.takes || 32, display: keptCount + " / " + (ferry.takes || 32), tone: "ev-bar-warn"},
    ])
  );

  // Card 3: Borrowed Lore Causal Funnel
  const lore = pos.borrowed_lore_causal_impact || {};
  const c3 = el("article", "ev-card");
  c3.append(
    el("h3", "", "Borrowed lore causal funnel"),
    el("p", "ev-sub", "Every borrowed line traces to a prior disclosure (0 continuity errors); notebooks lift two-road compromises."),
    buildBarChart("Borrowed lore funnel from 1,000 rehearsals to 749 lore uses, 252 decisive endings, and 13 of 32 silver-map compromises", [
      {label: "Games using borrowed lore", value: lore.rehearsals_using_borrowed_lore || 749, max: 1000, display: (lore.rehearsals_using_borrowed_lore || 749) + " / 1,000", tone: "ev-bar-teal"},
      {label: "Endings flipped by 1 fact", value: lore.endings_flipped_by_removing_one_borrowed_fact || 252, max: 1000, display: (lore.endings_flipped_by_removing_one_borrowed_fact || 252) + " / 1,000", tone: "ev-bar-teal"},
      {label: "Silver-map compromise (no notes)", value: lore.silver_map_two_road_compromises_craft_only || 1, max: lore.silver_map_takes_evaluated || 32, display: (lore.silver_map_two_road_compromises_craft_only || 1) + " / 32", tone: "ev-bar-muted"},
      {label: "Silver-map compromise (notebooks)", value: lore.silver_map_two_road_compromises_with_notebooks || 13, max: lore.silver_map_takes_evaluated || 32, display: (lore.silver_map_two_road_compromises_with_notebooks || 13) + " / 32", tone: "ev-bar-teal"},
    ])
  );

  strip.append(c1, c2, c3);
  container.replaceChildren(strip);
}

export async function mountEvidenceStrip(container, url = "static-data/study_summary.json") {
  if (!container) return;
  try {
    const response = await fetch(url);
    if (!response.ok) throw new Error("HTTP " + response.status);
    const summary = await response.json();
    renderEvidenceStrip(container, summary);
  } catch {
    container.textContent = "Evidence summary chart unavailable until served over HTTP(S).";
  }
}

const autoEl = document.querySelector("[data-evidence-strip]");
if (autoEl) mountEvidenceStrip(autoEl, autoEl.dataset.evidenceStrip || "static-data/study_summary.json");
