const test = require("node:test");
const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const { pathToFileURL } = require("node:url");

const WIDGET_URL = pathToFileURL(path.join(__dirname, "blind-ballot-widget.js")).href;
const STATIC_DIR = path.join(__dirname, "static-data");

test("pure-JS SHA-256 fallback matches FIPS vectors and Node WebCrypto across fixture sizes", async () => {
  const { sha256FallbackHex, sha256Hex } = await import(WIDGET_URL);

  // Standard NIST FIPS 180-4 vectors
  assert.equal(sha256FallbackHex(""), "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
  assert.equal(sha256FallbackHex("abc"), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");

  // Real shipped static ballot fixtures must match manifest.json byte-for-byte
  const manifest = JSON.parse(fs.readFileSync(path.join(STATIC_DIR, "manifest.json"), "utf8"));
  for (const key of ["silver-map-blind-ballot.json", "fresh-vs-rehearsed-blind-ballot.json"]) {
    const meta = manifest.artifacts[key];
    const bytes = new Uint8Array(fs.readFileSync(path.join(STATIC_DIR, meta.path)));
    const expected = crypto.createHash("sha256").update(bytes).digest("hex");
    assert.equal(expected, meta.sha256);
    assert.equal(sha256FallbackHex(bytes), meta.sha256);
    const live = await sha256Hex(bytes);
    assert.equal(live.hex, meta.sha256);
  }
});

test("buildBallotReceipt enforces blind integrity, zero PII detection, and canonical SHA-256", async () => {
  const { canonicalJson, detectLikelyPii, buildBallotReceipt, RECEIPT_SCHEMA_VERSION } = await import(WIDGET_URL);

  assert.equal(canonicalJson({ b: 1, a: [2, { d: 4, c: 3 }] }), '{"a":[2,{"c":3,"d":4}],"b":1}');
  assert.equal(detectLikelyPii("Cited Theo directly"), false);
  assert.equal(detectLikelyPii("Email me at test@example.org"), true);
  assert.equal(detectLikelyPii("Call 555-867-5309"), true);
  assert.equal(detectLikelyPii("See https://example.com"), true);

  const fixturePath = path.join(STATIC_DIR, "silver-map-blind-ballot.json");
  const rawBytes = fs.readFileSync(fixturePath);
  const ballotData = JSON.parse(rawBytes.toString("utf8"));
  const fixtureSha = crypto.createHash("sha256").update(rawBytes).digest("hex");

  const { receipt: valid } = await buildBallotReceipt({
    ballotData,
    fixtureSha256: fixtureSha,
    selectedLabel: "Option B",
    readerNote: "Cited Theo cleanly",
    sourceLabelsHiddenBeforeVote: true,
    voteDate: "2026-12-12",
  });
  assert.equal(valid.schema_version, RECEIPT_SCHEMA_VERSION);
  assert.equal(valid.ballot_integrity, "blind_uncoached");
  assert.equal(valid.eligible_for_tally, true);
  assert.match(valid.receipt_sha256, /^[0-9a-f]{64}$/);

  const { receipt: unblinded } = await buildBallotReceipt({
    ballotData,
    fixtureSha256: fixtureSha,
    selectedLabel: "Option B",
    readerNote: "",
    sourceLabelsHiddenBeforeVote: false,
    voteDate: "2026-12-12",
  });
  assert.equal(unblinded.ballot_integrity, "revealed_before_vote");
  assert.equal(unblinded.eligible_for_tally, false);
});
