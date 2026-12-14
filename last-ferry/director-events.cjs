"use strict";

const { createHash } = require("node:crypto");

// Testimony is an attributed claim. Its content remains available when an
// actor discloses the stakes and then adds a model-generated line or a joke.
const testimony = {
  mara: { factId: "ward-out-of-medicine", text: "The fever ward used its last dose this afternoon." },
  eli: { factId: "witness-on-dawn-train", text: "The witness leaves on the dawn train and the sealed statement is the only signed copy." },
  june: { factId: "pump-failing", text: "The east-bank pump has slipped twice above occupied cottages." },
  silas: { factId: "broken-spare-key", text: "The spare relief-store key is broken and only the good one opens the store." },
};

const cueSounds = {
  watch: { speakerId: "keeper", report: { factId: "lookout-requested", text: "The keeper asks for a volunteer to guide the dawn relief boats." } },
  fog: { speakerId: "skipper", report: { factId: "settle-places-early", text: "The skipper asks passengers to settle their places early." } },
};

function residentEffects(before, after) {
  const effects = [];
  for (const traveler of after.cast) {
    const prior = before.cast.find(person => person.id === traveler.id);
    if (prior.seat !== traveler.seat) {
      effects.push({ type: "seat", travelerId: traveler.id, from: prior.seat, to: traveler.seat });
    }
    const from = before.reservations[traveler.id] ?? null;
    const to = after.reservations[traveler.id] ?? null;
    if (from !== to) effects.push({ type: "reservation", recipientId: traveler.id, from, to });
  }
  for (const { id: ownerId } of after.cast) {
    const to = after.parcels[ownerId];
    const from = before.parcels[ownerId];
    if (from !== to) effects.push({ type: "cargo", ownerId, from, to });
  }
  if (before.lookout !== after.lookout) {
    effects.push({ type: "lookout", from: before.lookout, to: after.lookout });
  }
  return effects;
}

// Legacy turns without explicit personality profiles omit actionId from the
// text log. Transfers and offers have a unique target in the authoritative delta.
function residentAction(log, effects, override) {
  if (log.actionId || override) return log.actionId || override;
  if (log.kind === "entrust") return "entrust-" + effects.find(effect => effect.type === "cargo").to;
  if (log.kind === "offer") return "offer-" + effects.find(effect => effect.type === "reservation").recipientId;
  if (log.kind === "keep") return "keep-watch";
  return log.kind;
}

function describeOccurrence(before, after, log, command) {
  if (log.kind === "opening") {
    return { actorId: "skipper", actionId: null, effects: [{ type: "gangplank-opened", seats: after.seats }], heard: null };
  }
  if (log.kind === "ending") {
    const aboard = after.cast.filter(person => person.seat).map(person => person.id);
    const cargoAboard = after.cast
      .filter(person => aboard.includes(after.parcels[person.id]))
      .map(person => ({ ownerId: person.id, carrierId: after.parcels[person.id] }));
    return { actorId: "skipper", actionId: null, effects: [{ type: "departure", aboard, cargoAboard }], heard: null };
  }
  if (log.kind === "nudge") {
    const moveId = command.moveId ?? after.usedNudges.at(-1);
    const beforePoints = before.remainingNudges;
    const afterPoints = after.remainingNudges;
    return {
      actorId: "director", actionId: moveId,
      effects: [{ type: "intervention", moveId, beforePoints, afterPoints, spent: beforePoints - afterPoints }],
      heard: Object.hasOwn(cueSounds, moveId) ? { ...structuredClone(cueSounds[moveId]), quote: null } : null,
    };
  }
  const actorId = log.actorId ?? before.order[before.beat % before.order.length];
  const effects = residentEffects(before, after);
  const actionId = residentAction(log, effects, command.actionId);
  const quote = log.dialogue ?? log.text.match(/“([^”]*)”/u)?.[1] ?? null;
  const report = log.kind === "speak" ? { ...testimony[actorId] } : null;
  return { actorId, actionId, effects, heard: quote || report ? { speakerId: actorId, quote, report } : null };
}

// The original four are in sight and earshot of the rail throughout this
// scenario. Additional observers may only hear it, or may have left entirely.
function appendTransition(session, before, after, command = {}) {
  const previousLength = before?.log.length ?? 0;
  if (session.events.length !== previousLength) throw new Error("Event ledger does not match the start of the transition.");
  if (!before && (after.beat !== 0 || after.log.length !== 1)) throw new Error("An opening ledger needs the initial world.");
  const events = session.events.slice();
  const residentIds = after.cast.map(person => person.id);
  const observers = session.observers ?? [];
  const visible = [...residentIds, ...observers.filter(o => o.location === "gangplank").map(o => o.id)];
  const audible = [...residentIds, ...observers.filter(o => o.location === "gangplank" || o.location === "loading-shed").map(o => o.id)];
  for (const log of after.log.slice(previousLength)) {
    const occurrence = describeOccurrence(before, after, log, command);
    const heardBy = occurrence.heard ? audible : [];
    const setup = log.callback ? events.find(event =>
      event.slot === log.callbackToBeat && event.humorTopic && event.heardBy.includes(occurrence.actorId)
    ) : null;
    const event = {
      slot: log.beat, clock: log.clock, kind: log.kind, text: log.text, ...occurrence,
      humorTopic: log.humorTopic ?? null, callbackToId: setup?.id ?? null,
      seenBy: [...visible], heardBy: [...heardBy], witnessedBy: [...new Set([...visible, ...heardBy])],
    };
    const identity = [session.branchId, events.length, events.at(-1)?.id ?? null, event];
    const id = createHash("sha256").update(JSON.stringify(identity)).digest("hex");
    events.push({ id, ...event });
  }
  return events;
}

function visibleEffects(event) {
  const seen = event.effects.map(effect => {
    if (effect.type === "intervention") return { type: "cue", moveId: effect.moveId };
    // Watching the ferry leave reveals its passengers. A parcel's actual
    // carrier remains known through handoffs the observer personally saw.
    if (effect.type === "departure") return { type: "departure", aboard: [...effect.aboard] };
    return structuredClone(effect);
  });
  if (event.actionId && event.kind !== "nudge") {
    seen.push({ type: "action", actorId: event.actorId, actionId: event.actionId });
  }
  return seen;
}

function observations(session, observerId) {
  const result = [];
  const heardEvents = new Set();
  for (const event of session.events) {
    if (!event.witnessedBy.includes(observerId)) continue;
    const inSight = event.seenBy.includes(observerId);
    const heard = event.heardBy.includes(observerId) ? structuredClone(event.heard) : null;
    // Credit a visible signal or announcement to the person at the quay. The
    // fact that a director chose this intervention belongs to the research log.
    const actorId = event.kind === "nudge" ? event.heard?.speakerId ?? "nurse" : event.actorId;
    result.push({
      eventId: event.id, slot: event.slot, clock: event.clock,
      actorId: inSight ? actorId : heard.speakerId,
      seen: inSight ? visibleEffects(event) : [],
      heard, callbackToId: heard && heardEvents.has(event.callbackToId) ? event.callbackToId : null,
    });
    if (heard) heardEvents.add(event.id);
  }
  return result;
}

module.exports = { appendTransition, observations };
