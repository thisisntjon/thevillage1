"use strict";

const engine = require("./engine.js");
const { appendTransition, observations: projectObservations } = require("./director-events.cjs");
const { contentHash, rulesHash } = require("./director-storage.cjs");

const scenario = "bracken-quay/v1";
const formatVersion = 2;
const loadedRulesHash = rulesHash();
const defaultQuestion = "What part of a duty will someone trust another traveler to carry?";
const researchMoves = ["silence", "lamp", "watch", "fog"];
const observerLocations = ["gangplank", "loading-shed", "offstage"];
const residents = ["mara", "eli", "june", "silas"];

function validateObservers(observers, state) {
  if (!Array.isArray(observers)) throw new Error("Expected an array of shore observers.");
  const ids = new Set(state.cast.map(traveler => traveler.id));
  for (const observer of observers) {
    if (typeof observer?.id !== "string" || !observer.id.trim() || ids.has(observer.id)) {
      throw new Error("Each shore observer needs a unique, nonempty ID distinct from the travelers.");
    }
    if (!observerLocations.includes(observer.location)) throw new Error("Unknown shore observer location.");
    ids.add(observer.id);
  }
}

function createSession(seed, profiles, { observers = [], question = defaultQuestion } = {}) {
  if (typeof question !== "string" || !question.trim()) throw new Error("Expected a nonempty dramatic question.");
  const state = engine.create(seed, profiles);
  validateObservers(observers, state);
  const session = {
    question: question.trim(), observers: structuredClone(observers), state, events: [],
    branchId: contentHash({ scenario, state, question: question.trim(), observers }),
  };
  session.events = appendTransition(session, null, state);
  return session;
}

function transition(session, state, command) {
  const events = appendTransition(session, session.state, state, command);
  return { ...session, state, events };
}

function stepResident(session, actionId, dialogue) {
  if (session.state.ended) throw new Error("Cannot take a resident turn after departure.");
  if (actionId !== undefined) {
    const legal = engine.options(session.state).actions.some(action => action.id === actionId);
    if (!legal) throw new Error("Requested resident action is illegal at this decision point.");
  }
  if (dialogue !== undefined && (actionId === undefined || typeof dialogue !== "string")) {
    throw new Error("Resident dialogue requires a legal explicit action and a string.");
  }
  return transition(session, engine.step(session.state, actionId, dialogue), { actionId });
}

function eligibleMoves(state) {
  if (state.ended) return [];
  return ["silence", ...engine.nudges(state).map(move => move.id).filter(id => researchMoves.includes(id))];
}

function executeMove(session, moveId) {
  const unchanged = { session, pointCost: 0, slotCost: 0 };
  if (!researchMoves.includes(moveId)) return { ...unchanged, status: "illegal", reason: "unknown-move" };
  if (session.state.ended) return { ...unchanged, status: "expired", reason: "ferry-departed" };
  if (moveId === "silence") return { ...unchanged, status: "applied", reason: null };
  if (session.state.usedNudges.includes(moveId)) return { ...unchanged, status: "illegal", reason: "already-used" };
  if (session.state.remainingNudges === 0) return { ...unchanged, status: "illegal", reason: "budget-exhausted" };
  if (!eligibleMoves(session.state).includes(moveId)) return { ...unchanged, status: "illegal", reason: "unavailable" };

  const state = engine.nudge(session.state, moveId);
  if (state.beat !== session.state.beat || state.remainingNudges !== session.state.remainingNudges - 1) {
    throw new Error("The engine failed to apply the expected environmental intervention cost.");
  }
  return { status: "applied", reason: null, session: transition(session, state, { moveId }), pointCost: 1, slotCost: 0 };
}

function nextActor(state) {
  return state.ended ? null : state.order[state.beat % state.order.length];
}

function freePlaces(state) {
  return state.seats - state.cast.filter(traveler => traveler.seat).length - Object.keys(state.reservations).length;
}

function observations(session, observerId) {
  const known = session.state.cast.some(actor => actor.id === observerId) ||
    session.observers.some(observer => observer.id === observerId);
  if (!known) throw new Error("Unknown observer ID.");
  return projectObservations(session, observerId);
}

function validateSession(session) {
  if (!session || typeof session.question !== "string" || !session.question.trim() ||
      typeof session.branchId !== "string" || !session.branchId) throw new Error("Invalid director session.");
  const { state, events } = session;
  if (!state || !Array.isArray(state.cast) || !Array.isArray(state.order) || !Array.isArray(state.log) ||
      !Array.isArray(state.usedNudges) || !state.reservations || !state.parcels || !Array.isArray(events)) {
    throw new Error("Checkpoint is missing world or event data.");
  }
  if (!Number.isInteger(state.beat) || state.beat < 0 || state.beat > 12 ||
      state.maxBeats !== 12 || state.ended !== (state.beat === 12)) throw new Error("Invalid checkpoint slot.");
  const expectedClock = state.ended ? "00:00" : "23:" + String(state.beat * 5).padStart(2, "0");
  if (state.clock !== expectedClock) throw new Error("Checkpoint clock does not match its slot.");
  if (new Set(state.usedNudges).size !== state.usedNudges.length ||
      state.usedNudges.some(id => !researchMoves.includes(id) || id === "silence") ||
      state.remainingNudges < 0 || state.remainingNudges + state.usedNudges.length !== 2) {
    throw new Error("Invalid checkpoint intervention budget.");
  }
  const ids = new Set(state.cast.map(traveler => traveler.id));
  if (!residents.every(id => ids.has(id)) || state.cast.length !== 4 || new Set(state.order).size !== 4 ||
      state.order.length !== 4 || state.order.some(id => !ids.has(id))) throw new Error("Invalid checkpoint turn order.");
  for (const [recipientId, sponsorId] of Object.entries(state.reservations)) {
    const recipient = state.cast.find(person => person.id === recipientId);
    const sponsor = state.cast.find(person => person.id === sponsorId);
    if (!recipient || recipient.seat || recipient.committed || !sponsor || sponsor.seat || !sponsor.committed) {
      throw new Error("Invalid checkpoint seat reservation.");
    }
  }
  if (Object.keys(state.parcels).length !== ids.size || [...ids].some(id => !ids.has(state.parcels[id])) ||
      state.seats !== 3 || freePlaces(state) < 0) throw new Error("Invalid checkpoint cargo or seat ledger.");
  validateObservers(session.observers, state);
  if (events.length !== state.log.length || new Set(events.map(event => event.id)).size !== events.length ||
      events.some((event, index) => !event.id || event.clock !== state.log[index].clock || event.slot !== state.log[index].beat)) {
    throw new Error("Checkpoint events do not match the world chronology.");
  }
}

function createCheckpoint(session) {
  validateSession(session);
  const snapshot = structuredClone(session);
  const state = snapshot.state;
  const body = {
    formatVersion, scenario, rulesHash: loadedRulesHash,
    worldHash: contentHash(state), prefixHash: contentHash(snapshot.events),
    completedSlot: state.beat, nextSlot: state.ended ? null : state.beat + 1,
    nextActorId: nextActor(state), session: snapshot,
  };
  return { checkpointId: contentHash(body), ...body };
}

function restoreCheckpoint(record) {
  if (record?.formatVersion !== formatVersion || record.scenario !== scenario) {
    throw new Error("Expected a version-2 director checkpoint for Bracken Quay.");
  }
  if (record.rulesHash !== loadedRulesHash) throw new Error("Checkpoint rules hash differs from the loaded director.");
  const { checkpointId, ...body } = record;
  if (checkpointId !== contentHash(body)) throw new Error("Checkpoint integrity hash mismatch.");
  validateSession(body.session);
  const { state, events } = body.session;
  if (body.worldHash !== contentHash(state) || body.prefixHash !== contentHash(events) ||
      body.completedSlot !== state.beat || body.nextActorId !== nextActor(state) ||
      body.nextSlot !== (state.ended ? null : state.beat + 1)) throw new Error("Checkpoint world or opportunity mismatch.");
  return structuredClone(body.session);
}

function runBranch(checkpoint, moveId) {
  const parent = restoreCheckpoint(checkpoint);
  const { state } = parent;
  const requestedMove = typeof moveId === "string" ? moveId : null;
  const branchId = contentHash({ parent: checkpoint.checkpointId, move: requestedMove, futurePolicy: "silence" });
  const result = executeMove({ ...parent, branchId }, moveId);
  const manifest = {
    parentCheckpointId: checkpoint.checkpointId, branchId, requestedMove,
    status: result.status, reason: result.reason,
    eligibleMoves: eligibleMoves(state),
    before: {
      beat: state.beat, clock: state.clock, nextActorId: nextActor(state),
      freeUnpromisedSeats: freePlaces(state), remainingNudges: state.remainingNudges, question: parent.question,
    },
    actualMove: result.status === "applied" ? requestedMove : null,
    pointCost: result.pointCost, slotCost: result.slotCost, remainingNudges: result.session.state.remainingNudges,
    displacedActorId: null, futurePolicy: "silence", prefixHash: checkpoint.prefixHash, transcriptHash: null, ending: null,
  };
  if (result.status !== "applied") return { manifest, session: null };

  let session = result.session;
  while (!session.state.ended) session = stepResident(session);
  manifest.transcriptHash = contentHash(session.state.log);
  manifest.ending = session.state.ending;
  return { manifest, session };
}

module.exports = { createSession, stepResident, executeMove, createCheckpoint, restoreCheckpoint, runBranch, observations };
