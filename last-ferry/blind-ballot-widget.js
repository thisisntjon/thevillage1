/* Reusable CSP-clean blind-ballot.v1 browser widget.
 * Serves both lanternhold (4-reply & 2-arm ballots) and the-village (2-arm ballots)
 * with live WebCrypto SHA-256 fixture verification, strict zero-PII copyable receipts
 * (blind-ballot-receipt.v1), zero inline scripts/styles, and zero .style mutations.
 */
const SVG_NS = "http://www.w3.org/2000/svg";
export const RECEIPT_SCHEMA_VERSION = "blind-ballot-receipt.v1";

const PII_PATTERNS = [
  /\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b/,
  /(?:^|[^\d])(?:\+?\d[\d\s().-]{8,}\d)(?:$|[^\d])/,
  /https?:\/\//i,
];

// Deterministic recursive sorted-key JSON matching Python json.dumps(..., sort_keys=True, separators=(",", ":"), ensure_ascii=False).
export function canonicalJson(value) {
  if (value === null || typeof value !== "object") return JSON.stringify(value);
  if (Array.isArray(value)) return "[" + value.map(canonicalJson).join(",") + "]";
  const keys = Object.keys(value).sort();
  return "{" + keys.map(k => JSON.stringify(k) + ":" + canonicalJson(value[k])).join(",") + "}";
}

// Pure-JS FIPS 180-4 SHA-256 fallback for non-secure contexts where crypto.subtle is unavailable.
const SHA256_K = [
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
];

export function sha256FallbackHex(inputBytes) {
  const bytes = inputBytes instanceof Uint8Array ? inputBytes : new TextEncoder().encode(String(inputBytes));
  const bitLen = bytes.length * 8;
  const padLen = ((bytes.length + 9 + 63) & ~63);
  const buf = new Uint8Array(padLen);
  buf.set(bytes);
  buf[bytes.length] = 0x80;
  const view = new DataView(buf.buffer);
  view.setUint32(padLen - 8, Math.floor(bitLen / 0x100000000), false);
  view.setUint32(padLen - 4, bitLen >>> 0, false);

  let h0 = 0x6a09e667, h1 = 0xbb67ae85, h2 = 0x3c6ef372, h3 = 0xa54ff53a;
  let h4 = 0x510e527f, h5 = 0x9b05688c, h6 = 0x1f83d9ab, h7 = 0x5be0cd19;
  const w = new Uint32Array(64);
  const rotr = (x, n) => (x >>> n) | (x << (32 - n));

  for (let off = 0; off < padLen; off += 64) {
    for (let i = 0; i < 16; i++) w[i] = view.getUint32(off + i * 4, false);
    for (let i = 16; i < 64; i++) {
      const s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >>> 3);
      const s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >>> 10);
      w[i] = (w[i - 16] + s0 + w[i - 7] + s1) >>> 0;
    }
    let a = h0, b = h1, c = h2, d = h3, e = h4, f = h5, g = h6, h = h7;
    for (let i = 0; i < 64; i++) {
      const S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
      const ch = (e & f) ^ (~e & g);
      const t1 = (h + S1 + ch + SHA256_K[i] + w[i]) >>> 0;
      const S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
      const maj = (a & b) ^ (a & c) ^ (b & c);
      const t2 = (S0 + maj) >>> 0;
      h = g; g = f; f = e; e = (d + t1) >>> 0;
      d = c; c = b; b = a; a = (t1 + t2) >>> 0;
    }
    h0 = (h0 + a) >>> 0; h1 = (h1 + b) >>> 0; h2 = (h2 + c) >>> 0; h3 = (h3 + d) >>> 0;
    h4 = (h4 + e) >>> 0; h5 = (h5 + f) >>> 0; h6 = (h6 + g) >>> 0; h7 = (h7 + h) >>> 0;
  }
  return [h0, h1, h2, h3, h4, h5, h6, h7].map(v => v.toString(16).padStart(8, "0")).join("");
}

export async function sha256Hex(input) {
  const bytes = input instanceof Uint8Array ? input : new TextEncoder().encode(String(input));
  if (globalThis.crypto && globalThis.crypto.subtle) {
    try {
      const digest = await globalThis.crypto.subtle.digest("SHA-256", bytes);
      const hex = Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, "0")).join("");
      return {hex, engine: "WebCrypto SHA-256"};
    } catch {
      // Fall back cleanly if subtle digest is restricted in a sandboxed context.
    }
  }
  return {hex: sha256FallbackHex(bytes), engine: "JS SHA-256"};
}

export function detectLikelyPii(note) {
  const text = String(note || "").trim();
  if (!text) return false;
  return PII_PATTERNS.some(re => re.test(text));
}

export async function buildBallotReceipt({
  ballotData,
  fixtureSha256,
  selectedLabel,
  readerNote = "",
  sourceLabelsHiddenBeforeVote = true,
  voteDate = new Date().toISOString().slice(0, 10),
}) {
  const chosen = (ballotData.choices || []).find(c => c.blind_label === selectedLabel) || null;
  const cleanNote = String(readerNote || "").trim().slice(0, 240);
  const hiddenBefore = Boolean(sourceLabelsHiddenBeforeVote);
  const eligible = hiddenBefore && Boolean(selectedLabel) && !detectLikelyPii(cleanNote);
  const core = {
    schema_version: RECEIPT_SCHEMA_VERSION,
    ballot_schema_version: String(ballotData.schema_version || "blind-ballot.v1"),
    project_id: String(ballotData.project_id || ""),
    ballot_id: String(ballotData.ballot_id || ""),
    fixture_date: String(ballotData.date || ""),
    fixture_sha256: String(fixtureSha256 || ""),
    vote_date: String(voteDate).slice(0, 10),
    selected_blind_label: String(selectedLabel || ""),
    unblinded_arm_name: chosen ? String(chosen.reveal?.arm_name || "") : String(selectedLabel || "").toLowerCase(),
    unblinded_choice_sha256: chosen ? String(chosen.reveal?.sha256 || "") : "",
    source_labels_hidden_before_vote: hiddenBefore,
    ballot_integrity: hiddenBefore ? "blind_uncoached" : "revealed_before_vote",
    eligible_for_tally: eligible,
    reader_note: cleanNote,
  };
  const {hex, engine} = await sha256Hex(canonicalJson(core));
  return {receipt: {...core, receipt_sha256: hex}, engine};
}

function node(tag, className, text) {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (text !== undefined) el.textContent = text;
  return el;
}

function svgEl(tag, attrs = {}) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
  return el;
}

function buildWaxSeal(isRevealed, isVerified, isWarn) {
  const svg = svgEl("svg", {class: "bb-seal" + (isRevealed ? " bb-seal-cracked" : ""), viewBox: "0 0 28 28", "aria-hidden": "true"});
  if (!isRevealed) {
    svg.append(
      svgEl("circle", {cx: 14, cy: 14, r: 11, fill: "#8f3428", stroke: "#d99d62", "stroke-width": 1.6}),
      svgEl("circle", {cx: 14, cy: 14, r: 7, fill: "none", stroke: "#f0cb82", "stroke-width": 1, "stroke-dasharray": "3 2"}),
      svgEl("rect", {x: 11, y: 11, width: 6, height: 6, rx: 1, fill: "#f0cb82"})
    );
  } else if (isVerified) {
    svg.append(
      svgEl("circle", {cx: 14, cy: 14, r: 11, fill: "#0f6255", stroke: "#52dbb8", "stroke-width": 1.6}),
      svgEl("path", {d: "M9 14.5 L12.5 18 L19.5 10.5", fill: "none", stroke: "#ffffff", "stroke-width": 2.2, "stroke-linecap": "round", "stroke-linejoin": "round"})
    );
  } else if (isWarn) {
    svg.append(
      svgEl("circle", {cx: 14, cy: 14, r: 11, fill: "#b8682f", stroke: "#f5ce7d", "stroke-width": 1.6}),
      svgEl("path", {d: "M14 8.5 L14 15.5 M14 19 L14 19.6", stroke: "#ffffff", "stroke-width": 2.2, "stroke-linecap": "round"})
    );
  } else {
    svg.append(
      svgEl("circle", {cx: 14, cy: 14, r: 11, fill: "#384b52", stroke: "#8aa3a8", "stroke-width": 1.5}),
      svgEl("path", {d: "M9 9 L19 19 M11 19 L19 11", stroke: "#d6e2e6", "stroke-width": 1.5, opacity: "0.7"})
    );
  }
  return svg;
}

let cachedManifestDigests = null;

async function lookupExpectedFixtureSha(ballotUrl) {
  if (typeof document === "undefined") return "";
  const manifestUrl = document.body?.dataset?.manifest;
  if (!manifestUrl) return "";
  if (!cachedManifestDigests) {
    cachedManifestDigests = fetch(manifestUrl)
      .then(r => (r.ok ? r.json() : null))
      .then(manifest => {
        const map = {};
        for (const meta of Object.values(manifest?.artifacts || {})) {
          if (meta?.path && meta?.sha256) map[String(meta.path)] = String(meta.sha256);
        }
        return map;
      })
      .catch(() => ({}));
  }
  const map = await cachedManifestDigests;
  const cleanUrl = String(ballotUrl || "").split("?")[0];
  for (const [rel, sha] of Object.entries(map)) {
    if (cleanUrl === rel || cleanUrl.endsWith("/" + rel)) return sha;
  }
  return "";
}

export async function mountBlindBallot(container, sources) {
  if (!container) return;
  const specs = Array.isArray(sources) ? sources : [{label: "Blind ballot", url: sources}];
  const root = node("div", "bb-widget");
  container.replaceChildren(root);

  let activeIndex = 0;
  let activeData = null;
  let activeRawBytes = null;
  let activeFixtureSha = "";
  let activeExpectedSha = "";
  let activeHashEngine = "WebCrypto SHA-256";
  let revealed = false;
  let savedReceipt = null;

  const tabBar = specs.length > 1 ? node("div", "bb-tabs") : null;
  if (tabBar) tabBar.setAttribute("role", "tablist");
  const promptEl = node("p", "bb-prompt");
  const contextEl = node("p", "bb-context");
  const integrityBar = node("div", "bb-integrity");
  const grid = node("div", "bb-grid");
  const form = node("form", "bb-form");
  const statusEl = node("p", "bb-status");
  statusEl.setAttribute("role", "status");

  if (tabBar) root.append(tabBar);
  root.append(promptEl, contextEl, integrityBar, grid, form, statusEl);

  function renderIntegrityBar(reverifiedText = "") {
    integrityBar.replaceChildren();
    if (!activeFixtureSha) return;
    const matched = Boolean(activeExpectedSha) && activeFixtureSha === activeExpectedSha;
    const mismatch = Boolean(activeExpectedSha) && activeFixtureSha !== activeExpectedSha;
    const badgeClass = mismatch ? "bb-tag bb-tag-warn" : matched ? "bb-tag bb-tag-verified" : "bb-tag";
    const badgeText = mismatch
      ? activeHashEngine + " mismatch"
      : matched
        ? activeHashEngine + " manifest match"
        : activeHashEngine + " live digest";
    const digestSpan = node("span", "bb-sha-inline", "Fixture SHA-256: " + activeFixtureSha.slice(0, 16) + (reverifiedText ? " · " + reverifiedText : ""));
    const verifyBtn = node("button", "bb-mini-btn", "Verify bytes");
    verifyBtn.type = "button";
    verifyBtn.addEventListener("click", async () => {
      if (!activeRawBytes) return;
      const check = await sha256Hex(activeRawBytes);
      const ok = check.hex === activeFixtureSha && (!activeExpectedSha || check.hex === activeExpectedSha);
      renderIntegrityBar(ok ? "re-verified " + check.hex.slice(0, 8) : "hash mismatch");
      statusEl.textContent = ok
        ? check.engine + " verified " + activeRawBytes.byteLength + " fixture bytes (" + check.hex.slice(0, 16) + ")."
        : "Warning: fixture byte digest did not match expected manifest hash.";
    });
    integrityBar.append(node("span", badgeClass, badgeText), digestSpan, verifyBtn);
  }

  function renderTabs() {
    if (!tabBar) return;
    tabBar.replaceChildren(...specs.map((spec, idx) => {
      const btn = node("button", "bb-tab", spec.label);
      btn.type = "button";
      btn.setAttribute("role", "tab");
      btn.setAttribute("aria-selected", String(idx === activeIndex));
      btn.addEventListener("click", () => {
        if (idx === activeIndex) return;
        activeIndex = idx;
        loadActive();
      });
      return btn;
    }));
  }

  function renderCards(pickedLabel = "") {
    if (!activeData) return;
    grid.replaceChildren(...activeData.choices.map(choice => {
      const card = node("article", "bb-card" + (pickedLabel === choice.blind_label ? " is-picked" : ""));
      const head = node("div", "bb-card-head");
      head.append(node("h3", "", choice.blind_label + " · " + choice.headline));
      const metrics = choice.reveal?.metrics || {};
      const isVerified = metrics.factual_credit === true || (typeof metrics.rehearsals === "number" && metrics.rehearsals > 0);
      const isWarn = metrics.legacy_answer_credit === true;
      const right = node("div", "bb-head-right");
      right.append(buildWaxSeal(revealed, isVerified, isWarn));
      if (revealed) {
        if (metrics.factual_credit === true) {
          right.append(node("span", "bb-tag bb-tag-verified", "Verified factual credit"));
        } else if (metrics.legacy_answer_credit === true) {
          right.append(node("span", "bb-tag bb-tag-warn", "Legacy false credit"));
        } else if (typeof metrics.rehearsals === "number") {
          right.append(node("span", "bb-tag" + (metrics.rehearsals > 0 ? " bb-tag-verified" : ""), metrics.rehearsals + " rehearsals"));
        } else {
          right.append(node("span", "bb-tag", "No factual credit"));
        }
      } else {
        right.append(node("span", "bb-tag", "Source sealed"));
      }
      head.append(right);
      card.append(head);

      const list = node("ol", "bb-transcript");
      list.tabIndex = 0;
      list.setAttribute("aria-label", choice.blind_label + " transcript");
      for (const beat of choice.transcript || []) {
        const li = node("li", "bb-beat");
        li.append(
          node("span", "bb-speaker", beat.speaker + ":"),
          document.createTextNode(beat.line),
          node("span", "bb-cite", beat.citation_id)
        );
        list.append(li);
      }
      card.append(list);

      if (revealed && choice.reveal) {
        const rev = node("div", "bb-reveal");
        const provClass = isVerified ? "bb-provenance bb-provenance-ok" : isWarn ? "bb-provenance bb-provenance-warn" : "bb-provenance";
        const provText = metrics.source_event_id
          ? "Provenance: " + (metrics.source_speaker || "Source") + " #" + String(metrics.source_event_id).toUpperCase() + " -> Verified citation"
          : isWarn
            ? "Diagnostic: legacy motive line credited without citing witnessed fact"
            : typeof metrics.rehearsals === "number"
              ? "Provenance: " + metrics.rehearsals + " rehearsals · Ending: " + (metrics.ending_title || metrics.ending_key || "")
              : "Epistemic hold: zero witnessed reading in this timeline";
        rev.append(
          node("div", provClass, provText),
          node("strong", "", choice.reveal.arm_name),
          document.createTextNode(choice.reveal.causal_summary),
          document.createElement("br"),
          node("span", "bb-sha", "Choice SHA-256: " + String(choice.reveal.sha256 || "").slice(0, 16))
        );
        card.append(rev);
      }
      return card;
    }));
  }

  function renderForm() {
    if (!activeData) return;
    const pickLabel = node("label", "bb-field", "Which blind option is strongest?");
    const pickSelect = node("select");
    pickSelect.name = "pick";
    pickSelect.required = true;
    const options = [
      ["", "Select an option before revealing"],
      ...activeData.choices.map(c => [c.blind_label, c.blind_label + " (" + c.headline + ")"]),
      ["TIE", "Tie"],
      ["NEITHER", "Neither / none"],
    ];
    pickSelect.replaceChildren(...options.map(([v, t]) => new Option(t, v)));
    pickLabel.append(pickSelect);

    const noteLabel = node("label", "bb-field", "Whose choice or line stood out? (optional, no PII)");
    const noteInput = node("input");
    noteInput.type = "text";
    noteInput.name = "note";
    noteInput.maxLength = 240;
    noteInput.placeholder = "e.g. Cited Theo's reading directly";
    noteLabel.append(noteInput);

    const actions = node("div", "bb-actions");
    const submitBtn = node("button", "bb-btn bb-btn-primary", "Save blind vote and reveal receipts");
    submitBtn.type = "submit";
    const skipBtn = node("button", "bb-btn", "Reveal without voting");
    skipBtn.type = "button";
    const copyBtn = node("button", "bb-btn", "Copy receipt JSON");
    copyBtn.type = "button";
    copyBtn.hidden = true;
    const dlBtn = node("button", "bb-btn", "Download receipt JSON");
    dlBtn.type = "button";
    dlBtn.hidden = true;

    skipBtn.addEventListener("click", () => {
      revealed = true;
      renderCards(pickSelect.value);
      submitBtn.disabled = true;
      skipBtn.hidden = true;
      statusEl.textContent = "Receipts revealed without saving a blind vote (ineligible for blind tally).";
    });

    copyBtn.addEventListener("click", async () => {
      if (!savedReceipt) return;
      const serialized = JSON.stringify(savedReceipt, null, 2) + "\n";
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(serialized);
          statusEl.textContent = "Copied zero-PII receipt (" + savedReceipt.receipt_sha256.slice(0, 12) + ") to clipboard.";
          return;
        }
      } catch {
        // Fall through to download hint if clipboard permission is unavailable.
      }
      statusEl.textContent = "Clipboard unavailable here; use Download receipt JSON instead.";
    });

    dlBtn.addEventListener("click", () => {
      if (!savedReceipt) return;
      const blob = new Blob([JSON.stringify(savedReceipt, null, 2) + "\n"], {type: "application/json"});
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = activeData.ballot_id + "-receipt-" + savedReceipt.receipt_sha256.slice(0, 8) + ".json";
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    });

    form.onsubmit = async event => {
      event.preventDefault();
      if (!pickSelect.value) return;
      if (detectLikelyPii(noteInput.value)) {
        statusEl.textContent = "Please remove email addresses, phone numbers, or URLs from the optional note before exporting a zero-PII receipt.";
        return;
      }
      const hiddenBefore = !revealed;
      const {receipt} = await buildBallotReceipt({
        ballotData: activeData,
        fixtureSha256: activeFixtureSha,
        selectedLabel: pickSelect.value,
        readerNote: noteInput.value,
        sourceLabelsHiddenBeforeVote: hiddenBefore,
      });
      savedReceipt = receipt;
      revealed = true;
      renderCards(pickSelect.value);
      submitBtn.disabled = true;
      skipBtn.hidden = true;
      copyBtn.hidden = false;
      dlBtn.hidden = false;
      try {
        localStorage.setItem("blind-ballot/" + activeData.ballot_id, JSON.stringify(savedReceipt));
        statusEl.textContent = "Blind vote signed (" + savedReceipt.receipt_sha256.slice(0, 12) + ") and sources revealed. Copy or download the zero-PII receipt JSON.";
      } catch {
        statusEl.textContent = "Blind vote signed (" + savedReceipt.receipt_sha256.slice(0, 12) + ") and sources revealed. Download or copy the receipt JSON to keep it.";
      }
    };

    actions.append(submitBtn, skipBtn, copyBtn, dlBtn);
    form.replaceChildren(pickLabel, noteLabel, actions);
  }

  async function loadActive() {
    renderTabs();
    revealed = false;
    savedReceipt = null;
    activeRawBytes = null;
    activeFixtureSha = "";
    activeExpectedSha = "";
    statusEl.textContent = "Loading blind-ballot.v1 fixture...";
    integrityBar.replaceChildren();
    grid.replaceChildren();
    form.replaceChildren();
    try {
      const targetUrl = specs[activeIndex].url;
      const response = await fetch(targetUrl);
      if (!response.ok) throw new Error("HTTP " + response.status);
      const rawBytes = new Uint8Array(await response.arrayBuffer());
      const payload = JSON.parse(new TextDecoder().decode(rawBytes));
      if (payload.schema_version !== "blind-ballot.v1" || !Array.isArray(payload.choices)) {
        throw new Error("Expected blind-ballot.v1 JSON");
      }
      const [hashed, expectedSha] = await Promise.all([
        sha256Hex(rawBytes),
        lookupExpectedFixtureSha(targetUrl),
      ]);
      activeRawBytes = rawBytes;
      activeFixtureSha = hashed.hex;
      activeHashEngine = hashed.engine;
      activeExpectedSha = expectedSha;
      activeData = payload;
      promptEl.textContent = payload.prompt_question;
      contextEl.textContent = payload.context_summary + " · Fixture date: " + payload.date;
      renderIntegrityBar();
      renderCards("");
      renderForm();
      statusEl.textContent = "Labels are hidden. Vote first, then inspect causal summaries and SHA-256 receipts.";
    } catch (error) {
      statusEl.textContent = "Could not load blind ballot (" + error.message + ").";
    }
  }

  await loadActive();
}

if (typeof document !== "undefined") {
  const autoHost = document.querySelector("[data-blind-ballot-tabs]");
  if (autoHost) {
    const entries = (autoHost.dataset.blindBallotTabs || "").split("|").filter(Boolean).map(pair => {
      const [label, url] = pair.split("::");
      return {label, url};
    });
    if (entries.length) mountBlindBallot(autoHost, entries);
  } else {
    const singleHost = document.querySelector("[data-blind-ballot]");
    if (singleHost) mountBlindBallot(singleHost, singleHost.dataset.blindBallot);
  }
}
