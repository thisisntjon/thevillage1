/* Run from any directory with "node run-variants.cjs". Pass --check to verify the saved study. */
"use strict";

const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const engine = require("./engine.js");
const variants = require("./variants.js");

function runEpisode(id) {
  const profiles = variants.profiles(id);
  let state = engine.create(variants.sceneSeed, profiles);
  for (const actor of state.cast) {
    assert.deepEqual(actor.traits, profiles[actor.id], "The engine must use every sampled trait");
  }
  const turnOrder = state.order.slice();
  while (!state.ended) {
    assert.ok(state.beat < state.maxBeats, "Episode exceeded its turn limit");
    state = variants.prepareBeat(state, engine);
    const turn = engine.options(state);
    const next = engine.step(state);
    assert.equal(next.beat, state.beat + 1);
    assert.ok(next.cast.filter(actor => actor.seat).length <= state.seats);
    const decision = next.log.slice(state.log.length).find(entry => entry.actorId === turn.actorId);
    assert.ok(decision && turn.actions.some(action => action.id === decision.actionId),
      "Each NPC beat must log the chosen legal action");
    for (const tag of ["spoken", "humor", "callback"]) {
      assert.equal(typeof decision[tag], "boolean", "Each turn must record " + tag);
    }
    state = next;
  }
  assert.equal(state.beat, 12);
  assert.equal(state.clock, "00:00");
  assert.ok(state.ending && state.log.at(-1).text === state.ending);
  assert.deepEqual(state.usedNudges, variants.schedule.map(move => move.nudgeId));
  assert.deepEqual(state.log.filter(entry => entry.kind === "nudge").map(entry => entry.beat),
    variants.schedule.map(move => move.afterBeat));
  assert.deepEqual(Object.keys(state.parcels).sort(), [...variants.travelers].sort());
  assert.ok(Object.values(state.parcels).every(carrier => variants.travelers.includes(carrier)));
  const aboard = state.cast.filter(actor => actor.seat).map(actor => actor.id);
  const crossedParcels = variants.travelers.filter(owner => aboard.includes(state.parcels[owner]));
  return {
    turnOrder,
    run: { id, profiles, log: state.log, ending: state.ending, aboard, parcels: state.parcels,
      crossedParcels, lookout: state.lookout },
  };
}

function generate() {
  const runs = [];
  let turnOrder;
  for (let id = 1; id <= variants.count; id++) {
    const episode = runEpisode(id);
    if (id === 1) turnOrder = episode.turnOrder;
    assert.deepEqual(episode.turnOrder, turnOrder, "Turn order changed across the study");
    runs.push(episode.run);
  }
  assert.equal(new Set(runs.map(run => JSON.stringify(run.profiles))).size, variants.count);
  for (const traveler of variants.travelers) {
    for (const trait of variants.traits) {
      const values = runs.map(run => run.profiles[traveler][trait]);
      assert.ok(values.every(n => Number.isInteger(n) && n >= 0 && n <= 100));
      assert.equal(new Set(values).size, variants.count, "Repeated score on " + traveler + "/" + trait);
      assert.equal(Math.min(...values), 0);
      assert.equal(Math.max(...values), 100);
    }
  }
  const method = {
    count: variants.count, sceneSeed: variants.sceneSeed, samplingSeed: variants.samplingSeed,
    cast: variants.travelers, traits: variants.traits, turnOrder, nudgeSchedule: variants.schedule,
    scale: "Integer sliders from 0 to 100, inclusive.",
    sampling: "For each of the 16 traveler/trait columns, omit one seeded interior level and independently shuffle the other 100 levels across the 100 casts. Each column includes both endpoints and has no repeated level.",
    controls: "Same quay, cargo, loyalties, background seed, turn order, three places, 12 turns and midnight departure. Local decision policy throughout. The lamp is lit after turn 3 and the signal house opens after turn 7, before the next traveler acts.",
  };
  return { method, runs };
}

function main() {
  const args = process.argv.slice(2);
  if (args.length && !(args.length === 1 && args[0] === "--check")) {
    throw new Error("Usage: node run-variants.cjs [--check]");
  }
  const study = generate();
  assert.deepEqual(generate(), study, "Rerunning the 100 episodes changed their results");
  const output = path.join(__dirname, "experiments", "emotions-100.json");
  const content = JSON.stringify(study, null, 2) + "\n";
  if (args[0] === "--check") {
    assert.equal(fs.readFileSync(output, "utf8"), content, "Saved runs differ from the current simulation");
  } else {
    fs.mkdirSync(path.dirname(output), { recursive: true });
    const temporary = output + "." + process.pid + ".tmp";
    try {
      fs.writeFileSync(temporary, content, "utf8");
      fs.renameSync(temporary, output);
    } finally {
      fs.rmSync(temporary, { force: true });
    }
  }
  const digest = crypto.createHash("sha256").update(content).digest("hex");
  console.log("Verified " + study.runs.length + " reproducible episodes at " + output + "\nSHA-256 " + digest);
}

main();
