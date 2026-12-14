"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const variants = require("./variants.js");
const director = require("./director.cjs");
const { contentHash } = require("./director-storage.cjs");

function atSilasFork() {
  let session = director.createSession("3", variants.profiles(71), {
    observers: [{ id: "loader", location: "loading-shed" }],
  });
  while (session.state.beat < 7) {
    if (session.state.beat === 3) session = director.executeMove(session, "lamp").session;
    session = director.stepResident(session);
  }
  return director.createCheckpoint(session);
}

test("siblings share the saved past, isolate later events and preserve the resident clock", () => {
  const checkpoint = atSilasFork();
  const parentBytes = JSON.stringify(checkpoint);
  assert.equal(checkpoint.completedSlot, 7);
  assert.equal(checkpoint.nextSlot, 8);
  assert.equal(checkpoint.nextActorId, "silas");
  const results = ["silence", "watch", "fog"].map(move => director.runBranch(checkpoint, move));
  const suffixIds = new Set();
  for (const { manifest, session } of results) {
    assert.equal(manifest.parentCheckpointId, checkpoint.checkpointId);
    assert.equal(manifest.prefixHash, checkpoint.prefixHash);
    assert.equal(manifest.status, "applied");
    assert.equal(manifest.actualMove, manifest.requestedMove);
    assert.equal(manifest.slotCost, 0);
    assert.equal(manifest.displacedActorId, null);
    assert.equal(manifest.pointCost, manifest.requestedMove === "silence" ? 0 : 1);
    assert.equal(manifest.transcriptHash, contentHash(session.state.log));
    assert.deepEqual(session.events.slice(0, checkpoint.session.events.length), checkpoint.session.events);
    for (const event of session.events.slice(checkpoint.session.events.length)) {
      assert.equal(suffixIds.has(event.id), false);
      suffixIds.add(event.id);
    }
    const turns = session.state.log.filter(event => event.actorId && event.beat > 7);
    assert.deepEqual(turns.map(event => event.beat), [8, 9, 10, 11, 12]);
    assert.deepEqual(turns.map(event => event.actorId), ["silas", "june", "eli", "mara", "silas"]);
    assert.equal(session.state.clock, "00:00");
    assert.deepEqual(director.runBranch(checkpoint, manifest.requestedMove), { manifest, session });
  }
  assert.equal(results[0].session.state.lookout, null);
  assert.equal(results[1].session.state.lookout, "silas");
  assert.equal(results[2].session.state.ending, results[0].session.state.ending);
  assert.equal(JSON.stringify(checkpoint), parentBytes);
});

test("strict move execution distinguishes illegal, expired, and deliberate silence", () => {
  let session = director.createSession("budget");
  assert.throws(() => director.stepResident(session, "invent-an-action"), /illegal/);
  assert.throws(() => director.stepResident(session, undefined, "A made-up quote."), /dialogue/);
  const first = director.executeMove(session, "lamp");
  assert.equal(first.session.state.remainingNudges, 1);
  assert.equal(director.executeMove(first.session, "lamp").reason, "already-used");
  const second = director.executeMove(first.session, "fog");
  assert.equal(second.session.state.remainingNudges, 0);
  assert.equal(second.session.state.beat, 0);
  const checkpoint = director.createCheckpoint(second.session);
  const refused = director.runBranch(checkpoint, "watch");
  assert.equal(refused.manifest.status, "illegal");
  assert.equal(refused.manifest.reason, "budget-exhausted");
  assert.equal(refused.manifest.pointCost, 0);
  assert.deepEqual(refused.manifest.eligibleMoves, ["silence"]);
  assert.equal(refused.manifest.transcriptHash, null);
  assert.equal(refused.session, null);
  assert.equal(director.executeMove(second.session, {}).reason, "unknown-move");
  const quiet = director.executeMove(second.session, "silence");
  assert.equal(quiet.session, second.session);
  assert.equal(quiet.status, "applied");
  assert.equal(quiet.pointCost, 0);
  session = director.runBranch(checkpoint, "silence").session;
  assert.throws(() => director.stepResident(session), /departure/);
  const expired = director.runBranch(director.createCheckpoint(session), "watch");
  assert.equal(expired.manifest.status, "expired");
  assert.equal(expired.session, null);
});

test("checkpoint identity protects the world, typed prefix, question and observer roster", () => {
  const checkpoint = atSilasFork();
  for (const edit of [
    record => record.session.state.cast[0].memory.push("A fact from another branch"),
    record => record.session.events.pop(),
    record => { record.session.question = "Who will arrive first?"; },
    record => { record.session.observers[0].location = "gangplank"; },
    record => { record.nextActorId = "eli"; },
  ]) {
    const altered = structuredClone(checkpoint);
    edit(altered);
    assert.throws(() => director.restoreCheckpoint(altered), /hash mismatch/);
  }
  const changedRules = { ...checkpoint, rulesHash: "previous-release" };
  assert.throws(() => director.restoreCheckpoint(changedRules), /rules hash/);
  const restored = director.restoreCheckpoint(JSON.parse(JSON.stringify(checkpoint)));
  restored.state.cast[0].memory.push("Local change");
  assert.notDeepEqual(restored, checkpoint.session);
});

test("invalid clock, resident, and promise records cannot become new checkpoints", () => {
  const { session } = atSilasFork();
  for (const edit of [
    state => { state.clock = "23:55"; },
    state => { state.cast[0].id = "new-person"; },
    state => { state.reservations.silas = "new-person"; },
    state => { state.reservations.silas = "mara"; },
  ]) {
    const altered = structuredClone(session);
    edit(altered.state);
    assert.throws(() => director.createCheckpoint(altered), /clock|order|reservation/);
  }
  const quiet = director.createSession("observers", undefined, { observers: [{ id: "loader", location: "offstage" }] });
  assert.deepEqual(director.observations(quiet, "loader"), []);
  assert.throws(() => director.observations(quiet, "unregistered"), /unknown observer/i);
});

test("the director's typed event view preserves all 100 archived resident timelines", () => {
  const { runs } = require("./experiments/emotions-100.json");
  for (const run of runs) {
    let session = director.createSession(variants.sceneSeed, variants.profiles(run.id));
    while (!session.state.ended) {
      const cue = variants.schedule.find(move => move.afterBeat === session.state.beat);
      if (cue) session = director.executeMove(session, cue.nudgeId).session;
      session = director.stepResident(session);
      const occupied = session.state.cast.filter(person => person.seat).length;
      assert.ok(occupied + Object.keys(session.state.reservations).length <= session.state.seats);
      assert.ok(Object.values(session.state.parcels).every(id => variants.travelers.includes(id)));
    }
    assert.deepEqual(session.state.log, run.log, "Variant " + run.id);
    assert.equal(session.state.ending, run.ending, "Variant " + run.id);
    assert.equal(session.events.length, run.log.length);
  }
});
