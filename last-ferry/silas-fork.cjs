"use strict";

const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const { captureSilas, saveCheckpoint, loadCheckpoint, replayBranch } = require("./checkpoint.cjs");

const defaultFile = path.join(__dirname, "experiments", "silas-2335.json");
const arms = ["silence", "watch", "fog"];
const usage = [
  "node silas-fork.cjs save [checkpoint-file]",
  "node silas-fork.cjs replay <silence|watch|fog> [checkpoint-file]",
  "node silas-fork.cjs verify [checkpoint-file]",
].join("\n");

function replayInFreshProcess(file, arm) {
  const output = execFileSync(process.execPath, [__filename, "replay", arm, file], {
    encoding: "utf8",
  });
  return JSON.parse(output);
}

function verify(file) {
  const bytesBefore = fs.readFileSync(file);
  const checkpoint = loadCheckpoint(file);
  const archive = JSON.parse(fs.readFileSync(path.join(__dirname, "experiments", "emotions-100.json"), "utf8"));
  const historicalRun = archive.runs.find(run => run.id === checkpoint.variant);
  assert.ok(historicalRun, "Variant 71 is missing from the archive");

  const results = new Map();
  for (const arm of arms) {
    const result = replayInFreshProcess(file, arm);
    const state = result.finalState;
    assert.equal(result.arm, arm);
    assert.equal(result.parentHash, checkpoint.stateHash);
    assert.equal(result.prefixHash, checkpoint.prefixHash);
    assert.deepEqual(state.log.slice(0, checkpoint.state.log.length), checkpoint.state.log);
    assert.equal(state.ended, true);
    assert.equal(state.beat, 12);
    assert.equal(state.clock, "00:00");
    assert.deepEqual(state.usedNudges, arm === "silence" ? ["lamp"] : ["lamp", arm]);
    assert.equal(state.remainingNudges, arm === "silence" ? 1 : 0);
    assert.equal(state.parcels.silas, "silas");
    const aboard = state.cast.filter(traveler => traveler.seat).map(traveler => traveler.id);
    assert.deepEqual(aboard, arm === "watch" ? ["mara", "june"] : ["mara", "june", "silas"]);
    assert.equal(state.lookout, arm === "watch" ? "silas" : null);
    if (arm === "watch") {
      assert.deepEqual(state.log, historicalRun.log, "The signal-house transcript diverged from variant 71");
      assert.equal(state.ending, historicalRun.ending);
    }
    results.set(arm, result);
  }
  assert.notEqual(results.get("silence").finalState.ending, results.get("watch").finalState.ending);
  assert.equal(results.get("silence").finalState.ending, results.get("fog").finalState.ending);

  // Restart again in reverse order to catch state left behind by a prior branch.
  for (const arm of [...arms].reverse()) {
    assert.deepEqual(replayInFreshProcess(file, arm), results.get(arm), arm + " changed on repeat replay");
  }
  assert.deepEqual(fs.readFileSync(file), bytesBefore, "The parent checkpoint changed during replay");

  console.log("Verified variant 71 at 23:35 from " + file);
  console.log("Parent state SHA-256 " + checkpoint.stateHash);
  for (const [arm, result] of results) console.log(arm + " — " + result.finalState.ending);
  console.log("Six fresh process replays matched their expected outcomes. The checkpoint bytes are unchanged.");
}

function main(args) {
  const [command, arg, replayFile] = args;
  if (command === "--help" && args.length === 1) {
    console.log(usage);
  } else if (command === "save" && args.length <= 2) {
    const file = path.resolve(arg || defaultFile);
    const checkpoint = captureSilas();
    saveCheckpoint(file, checkpoint);
    console.log("Saved variant 71 at " + checkpoint.state.clock + " to " + file);
    console.log("Parent state SHA-256 " + checkpoint.stateHash);
  } else if (command === "replay" && arms.includes(arg) && args.length <= 3) {
    const checkpoint = loadCheckpoint(path.resolve(replayFile || defaultFile));
    console.log(JSON.stringify(replayBranch(checkpoint, arg), null, 2));
  } else if (command === "verify" && args.length <= 2) {
    verify(path.resolve(arg || defaultFile));
  } else {
    throw new Error("Invalid fork command.\n" + usage);
  }
}

try {
  main(process.argv.slice(2));
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
