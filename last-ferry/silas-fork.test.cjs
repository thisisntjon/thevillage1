"use strict";

const { test } = require("node:test");
const assert = require("node:assert/strict");
const { spawnSync } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const cli = path.join(__dirname, "silas-fork.cjs");
const archived = require("./experiments/emotions-100.json").runs.find(run => run.id === 71);

function workspace(t) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "silas-fork-"));
  const file = path.join(dir, "checkpoint.json");
  const preload = path.join(dir, "resume-only.cjs");
  t.after(() => {
    fs.rmSync(file, { force: true });
    fs.rmSync(preload, { force: true });
    fs.rmdirSync(dir);
  });
  return { dir, file, preload };
}

function invoke(dir, args, nodeArgs = []) {
  const result = spawnSync(process.execPath, [...nodeArgs, cli, ...args], {
    cwd: dir, encoding: "utf8", timeout: 15_000,
  });
  if (result.error) throw result.error;
  assert.equal(result.signal, null);
  return result;
}

function succeed(result) {
  assert.equal(result.status, 0, result.stderr);
  return result.stdout;
}

test("independent restarts from the same 23:35 checkpoint reproduce silence, watch, and fog", t => {
  const { dir, file, preload } = workspace(t);
  succeed(invoke(dir, ["save", file]));
  const saved = fs.readFileSync(file);
  const checkpoint = JSON.parse(saved);
  assert.equal(checkpoint.formatVersion, 1);
  assert.equal(checkpoint.variant, 71);
  for (const digest of [checkpoint.stateHash, checkpoint.prefixHash, checkpoint.rulesHash]) {
    assert.match(digest, /^[a-f0-9]{64}$/);
  }
  assert.equal(checkpoint.state.beat, 7);
  assert.equal(checkpoint.state.clock, "23:35");
  assert.equal(checkpoint.nextActorId, "silas");
  assert.deepEqual(checkpoint.state.usedNudges, ["lamp"]);
  assert.equal(checkpoint.state.remainingNudges, 1);
  const watchOffset = archived.log.findIndex(event => event.beat === 7 && event.kind === "nudge");
  assert.ok(watchOffset > 0);
  assert.deepEqual(checkpoint.state.log, archived.log.slice(0, watchOffset));

  // A replay that regenerates the opening from the seed would also match the golden
  // transcript. Make that path unavailable in each of the fresh replay processes.
  const enginePath = JSON.stringify(require.resolve("./engine.js"));
  fs.writeFileSync(preload, [
    "const engine = require(" + enginePath + ");",
    "engine.create = () => { throw Error('Replay regenerated the opening'); };",
    "const advance = engine.step;",
    "engine.step = (state, ...args) => {",
    "  if (state.beat < 7) throw Error('Replay repeated a scene before the fork');",
    "  return advance(state, ...args);",
    "};",
  ].join("\n"));
  function resume(arm) {
    const result = JSON.parse(succeed(invoke(dir, ["replay", arm, file], ["--require", preload])));
    assert.equal(result.arm, arm);
    assert.equal(result.parentHash, checkpoint.stateHash);
    assert.equal(result.prefixHash, checkpoint.prefixHash);
    assert.deepEqual(fs.readFileSync(file), saved);

    const state = result.finalState;
    assert.equal(state.beat, 12);
    assert.equal(state.clock, "00:00");
    assert.equal(state.ended, true);
    assert.deepEqual(state.log.slice(0, watchOffset), checkpoint.state.log);
    const choices = state.log.slice(watchOffset).filter(event => event.actorId);
    assert.deepEqual(choices.map(event => event.beat), [8, 9, 10, 11, 12]);
    assert.equal(choices[0].actorId, "silas");
    assert.deepEqual(state.usedNudges, arm === "silence" ? ["lamp"] : ["lamp", arm]);
    return result;
  }

  const arms = ["silence", "watch", "fog"];
  const outcomes = Object.fromEntries(arms.map(arm => [arm, resume(arm)]));
  for (const arm of [...arms].reverse()) assert.deepEqual(resume(arm), outcomes[arm]);
  const watch = outcomes.watch.finalState;
  assert.deepEqual(watch.log, archived.log);
  assert.equal(watch.ending, archived.ending);
  assert.equal(watch.lookout, "silas");
  assert.equal(watch.parcels.silas, "silas");
  assert.deepEqual(watch.cast.filter(p => p.seat).map(p => p.id), ["mara", "june"]);
  for (const arm of ["silence", "fog"]) {
    const state = outcomes[arm].finalState;
    assert.deepEqual(state.cast.filter(p => p.seat).map(p => p.id), ["mara", "june", "silas"]);
    assert.equal(state.parcels.silas, "silas");
    assert.equal(state.lookout, null);
  }
  assert.equal(outcomes.silence.finalState.ending, outcomes.fog.finalState.ending);
});

test("invalid arms, modified snapshots, and incompatible formats fail explicitly", t => {
  const { dir, file } = workspace(t);
  const missing = invoke(dir, ["replay", "watch", file]);
  assert.notEqual(missing.status, 0);
  assert.equal(fs.existsSync(file), false);
  succeed(invoke(dir, ["save", file]));
  const original = fs.readFileSync(file, "utf8");
  succeed(invoke(dir, ["save", file]));
  assert.equal(fs.readFileSync(file, "utf8"), original);

  const badArm = invoke(dir, ["replay", "unknown-arm", file]);
  assert.notEqual(badArm.status, 0);
  assert.match(badArm.stderr, /arm|intervention|silence|unknown/i);
  assert.equal(fs.readFileSync(file, "utf8"), original);

  const tampered = JSON.parse(original);
  tampered.state.cast[0].memory.push("This memory came from a different night.");
  fs.writeFileSync(file, JSON.stringify(tampered));
  const corrupt = invoke(dir, ["replay", "watch", file]);
  assert.notEqual(corrupt.status, 0);
  assert.match(corrupt.stderr, /hash|checksum|digest|integrity|corrupt|mismatch/i);
  assert.notEqual(invoke(dir, ["save", file]).status, 0);
  assert.deepEqual(JSON.parse(fs.readFileSync(file)), tampered);

  const incompatible = JSON.parse(original);
  incompatible.formatVersion = 999;
  fs.writeFileSync(file, JSON.stringify(incompatible));
  const rejected = invoke(dir, ["replay", "silence", file]);
  assert.notEqual(rejected.status, 0);
  assert.match(rejected.stderr, /format|version|unsupported/i);

  const staleRules = JSON.parse(original);
  staleRules.rulesHash = "0".repeat(64);
  fs.writeFileSync(file, JSON.stringify(staleRules));
  const stale = invoke(dir, ["replay", "silence", file]);
  assert.notEqual(stale.status, 0);
  assert.match(stale.stderr, /rule|engine/i);
});
