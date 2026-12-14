"use strict";

const fs = require("node:fs");
const engine = require("./engine.js");
const { contentHash, sourceHash, saveRecord } = require("./director-storage.cjs");

const scenario = "bracken-quay/v1";
const variant = 71;
// Identity of the version-1 golden fork. Reject another validly hashed world
// that was accidentally labeled as this fixture.
const goldenStateHash = "24746a78ea31489c7e3812b64ab6e48aab198492ccb4ebd7260f3aba7e42051a";
const rulesHash = sourceHash("engine.js");

function validateCheckpoint(checkpoint) {
  if (checkpoint?.formatVersion !== 1 || checkpoint.scenario !== scenario || checkpoint.variant !== variant) {
    throw new Error("Expected a version-1 Bracken Quay checkpoint for variant 71.");
  }
  if (checkpoint.rulesHash !== rulesHash) throw new Error("Checkpoint rule hash differs from the loaded engine.");
  const state = checkpoint.state;
  if (!state || !Array.isArray(state.log)) throw new Error("Checkpoint is missing its saved world or event log.");
  if (checkpoint.prefixHash !== contentHash(state.log)) throw new Error("Checkpoint event prefix hash mismatch.");
  if (checkpoint.stateHash !== contentHash(state)) throw new Error("Checkpoint state hash mismatch.");
  if (checkpoint.stateHash !== goldenStateHash || checkpoint.nextActorId !== "silas") {
    throw new Error("Checkpoint does not match the golden 23:35 Silas fork.");
  }
}

function captureSilas() {
  const variants = require("./variants.js");
  let state = engine.create(variants.sceneSeed, variants.profiles(variant));
  // Stop after the seventh resident action, before prepareBeat would apply watch.
  for (let beat = 0; beat < 7; beat++) state = engine.step(variants.prepareBeat(state, engine));
  const checkpoint = {
    formatVersion: 1, scenario, variant, rulesHash,
    prefixHash: contentHash(state.log), stateHash: contentHash(state),
    nextActorId: engine.options(state).actorId, state
  };
  validateCheckpoint(checkpoint);
  return checkpoint;
}

function loadCheckpoint(file) {
  const checkpoint = JSON.parse(fs.readFileSync(file, "utf8"));
  validateCheckpoint(checkpoint);
  return checkpoint;
}

function saveCheckpoint(file, checkpoint) {
  validateCheckpoint(checkpoint);
  saveRecord(file, checkpoint);
}

function replayBranch(checkpoint, arm) {
  validateCheckpoint(checkpoint);
  if (!["silence", "watch", "fog"].includes(arm)) {
    throw new Error("Unsupported Silas fork arm: " + arm + ". Choose silence, watch, or fog.");
  }
  let state = structuredClone(checkpoint.state);
  if (arm !== "silence") {
    if (!engine.nudges(state).some(nudge => nudge.id === arm)) {
      throw new Error("Intervention is unavailable at the checkpoint: " + arm);
    }
    state = engine.nudge(state, arm);
  }
  // All arms use local resident decisions and remain silent after the fork.
  for (let beat = state.beat; beat < state.maxBeats; beat++) state = engine.step(state);
  if (!state.ended || state.clock !== "00:00") throw new Error("Replay did not reach midnight.");
  return { arm, parentHash: checkpoint.stateHash, prefixHash: checkpoint.prefixHash, finalState: state };
}

module.exports = { captureSilas, saveCheckpoint, loadCheckpoint, replayBranch };
