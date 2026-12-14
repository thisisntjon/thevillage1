"use strict";

const { test } = require("node:test");
const assert = require("node:assert/strict");
const { spawnSync } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const cli = path.join(__dirname, "director-cli.cjs");
const historical = require("./experiments/emotions-100.json").runs.find(run => run.id === 71);

function fixture(t) {
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), "ferry-director-"));
  const file = path.join(directory, "fork.json");
  const guard = path.join(directory, "resume-only.cjs");
  t.after(() => {
    fs.rmSync(file, { force: true });
    fs.rmSync(guard, { force: true });
    fs.rmdirSync(directory);
  });
  function invoke(args, nodeArgs = []) {
    const child = spawnSync(process.execPath, [...nodeArgs, cli, ...args], {
      cwd: directory, encoding: "utf8", timeout: 15_000
    });
    if (child.error) throw child.error;
    assert.equal(child.signal, null);
    return child;
  }
  function json(args, status = 0, nodeArgs = []) {
    const result = invoke(args, nodeArgs);
    assert.equal(result.status, status, result.stderr || result.stdout);
    return JSON.parse(result.stdout);
  }
  return { file, guard, invoke, json };
}

test("three fresh CLI readers inherit one decision point and isolate their future events", t => {
  const { file, guard, json } = fixture(t);
  const question = "Whom will Eli trust with the witness statement?";
  const capture = json(["capture", file, "--seed", "3", "--variant", "71", "--beat", "7",
    "--move", "3:lamp", "--question", question]);
  const saved = fs.readFileSync(file);
  const checkpoint = JSON.parse(saved);
  assert.equal(capture.checkpointId, checkpoint.checkpointId);
  assert.equal(checkpoint.session.state.clock, "23:35");
  assert.equal(checkpoint.session.question, question);
  // A seed-only reconstruction would reproduce the archive without restoring the saved world.
  fs.writeFileSync(guard, [
    "const engine = require(" + JSON.stringify(require.resolve("./engine.js")) + ");",
    "engine.create = () => { throw Error('Replay recreated the start'); };",
    "const step = engine.step;",
    "engine.step = (s, ...args) => {",
    "  if (s.beat < 7) throw Error('Replay repeated a pre-fork turn');",
    "  return step(s, ...args);",
    "};"
  ].join("\n"));
  const siblings = new Set();
  const prefix = checkpoint.session.events;
  let watchEventIds;
  for (const arm of ["silence", "watch", "fog"]) {
    const args = ["branch", file, arm];
    const { manifest, session } = json(args, 0, ["--require", guard]);
    assert.equal(manifest.status, "applied");
    assert.equal(manifest.parentCheckpointId, capture.checkpointId);
    assert.equal(manifest.pointCost, arm === "silence" ? 0 : 1);
    assert.equal(manifest.slotCost, 0);
    assert.equal(session.state.clock, "00:00");
    assert.deepEqual(session.events.slice(0, prefix.length), prefix);
    for (const event of session.events.slice(prefix.length)) {
      assert.ok(event.id);
      assert.ok(!siblings.has(event.id), "Suffix event ID is shared by two sibling timelines");
      siblings.add(event.id);
    }
    assert.equal(session.state.parcels.silas, "silas");
    assert.equal(session.state.cast.find(p => p.id === "silas").seat, arm !== "watch");
    assert.equal(session.state.lookout, arm === "watch" ? "silas" : null);
    if (arm === "watch") {
      assert.deepEqual(session.state.log, historical.log);
      assert.equal(session.state.ending, historical.ending);
      watchEventIds = session.events.map(event => event.id);
    }
    assert.deepEqual(fs.readFileSync(file), saved);
  }
  // Reformatting JSON retains the semantic parent hash and must retain every occurrence ID.
  const alphabetized = JSON.stringify(checkpoint, (_key, value) => {
    if (!value || typeof value !== "object" || Array.isArray(value)) return value;
    return Object.fromEntries(Object.keys(value).sort().map(key => [key, value[key]]));
  });
  fs.writeFileSync(file, alphabetized);
  const formatted = json(["branch", file, "watch"]);
  assert.equal(formatted.manifest.parentCheckpointId, capture.checkpointId);
  assert.deepEqual(formatted.session.events.map(event => event.id), watchEventIds);
});

test("observation CLI gives a shed listener public testimony without the unobserved handoff", t => {
  const { file, invoke, json } = fixture(t);
  json(["capture", file, "--seed", "3", "--variant", "71", "--beat", "7", "--move", "3:lamp",
    "--observer", "baker:loading-shed", "--observer", "visitor:offstage"]);
  const { session } = json(["branch", file, "watch"]);
  const handoff = session.state.log.find(event => event.actionId === "entrust-mara");
  const cargoEvent = session.events.find(event => event.effects.some(effect => effect.type === "cargo" && effect.ownerId === "eli" && effect.to === "mara"));
  assert.ok(cargoEvent, "The authoritative world recorded Eli handing his statement to Mara");
  const shed = json(["observe", file, "watch", "baker"]);
  const absent = json(["observe", file, "watch", "visitor"]);
  assert.equal(shed.observerId, "baker");
  assert.deepEqual(absent.observations, []);
  assert.ok(shed.observations.some(observation =>
    observation.heard?.speakerId === "silas" && observation.heard?.report?.factId === "broken-spare-key"));
  assert.ok(shed.observations.every(observation => observation.seen.length === 0));
  const view = JSON.stringify(shed.observations);
  assert.match(view, /key|flour|relief/i);
  assert.ok(!view.includes(handoff.text));
  assert.ok(!view.includes("entrust-mara"), "Heard speech disclosed an unseen recipient action");
  assert.ok(!view.includes(session.state.ending));
  const unknown = invoke(["observe", file, "watch", "bakre"]);
  assert.notEqual(unknown.status, 0);
  assert.match(unknown.stderr, /observer|unknown|traveler/i);
});

test("a different seed and opportunity survive restart, and a third paid cue gets an illegal receipt", t => {
  const { file, invoke, json } = fixture(t);
  const capture = json(["capture", file, "--seed", "a second quay night", "--beat", "4",
    "--move", "1:lamp", "--move", "3:fog"]);
  const bytes = fs.readFileSync(file);
  const checkpoint = JSON.parse(bytes);
  assert.equal(checkpoint.session.state.seed, "a second quay night");
  assert.equal(checkpoint.session.state.clock, "23:20");
  assert.equal(checkpoint.session.state.remainingNudges, 0);
  const rejection = json(["branch", file, "watch"], 2);
  assert.equal(rejection.manifest.status, "illegal");
  assert.equal(rejection.manifest.parentCheckpointId, capture.checkpointId);
  assert.equal(rejection.manifest.pointCost, 0);
  assert.equal(rejection.manifest.slotCost, 0);
  assert.ok(!rejection.session?.state.ended, "Rejected research assignment unexpectedly produced an ending");
  const comparison = json(["compare", file, "watch", "silence"], 2);
  assert.equal(comparison.checkpointId, capture.checkpointId);
  assert.deepEqual(comparison.outcomes.map(result => result.status), ["illegal", "applied"]);
  const quiet = json(["branch", file, "silence"]);
  assert.equal(quiet.session.state.beat, 12);
  assert.deepEqual(quiet.session.state.usedNudges, ["lamp", "fog"]);
  assert.deepEqual(fs.readFileSync(file), bytes);

  checkpoint.session.state.cast[0].memory.push("A fact from another fork.");
  fs.writeFileSync(file, JSON.stringify(checkpoint));
  const tampered = invoke(["branch", file, "silence"]);
  assert.notEqual(tampered.status, 0);
  assert.match(tampered.stderr, /hash|checkpoint|digest|integrity|mismatch/i);
});
