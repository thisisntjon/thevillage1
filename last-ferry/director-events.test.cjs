"use strict";

const { test } = require("node:test");
const assert = require("node:assert/strict");
const engine = require("./engine.js");
const variants = require("./variants.js");
const { appendTransition, observations } = require("./director-events.cjs");

function open(id, observers = []) {
  const world = engine.create("3", id ? variants.profiles(id) : undefined);
  const session = { branchId: "opening", events: [], observers };
  return { ...session, world, events: appendTransition(session, null, world) };
}

function transition(session, world, command) {
  const events = appendTransition(session, session.world, world, command);
  return { ...session, world, events };
}

function advance(session) {
  const prepared = variants.prepareBeat(session.world, engine);
  if (prepared !== session.world) session = transition(session, prepared);
  return transition(session, engine.step(session.world));
}

function finish(session) {
  while (!session.world.ended) session = advance(session);
  return session;
}

test("the loading shed hears attributed testimony without seeing seat or parcel transfers", () => {
  const session = finish(open(21, [
    { id: "observer", location: "loading-shed" }, { id: "absent", location: "offstage" },
  ]));
  const listenersView = observations(session, "observer");
  const keeper = listenersView.find(obs => obs.heard?.report?.factId === "lookout-requested");
  assert.equal(keeper.heard.speakerId, "keeper");
  const claim = listenersView.find(obs => obs.heard?.report?.factId === "broken-spare-key");
  assert.equal(claim.slot, 4);
  assert.equal(claim.heard.speakerId, "silas");
  assert.ok(listenersView.every(obs => obs.seen.length === 0));
  const transfer = session.events.find(e => e.actionId === "entrust-eli" && e.actorId === "silas");
  assert.deepEqual(transfer.effects, [{ type: "cargo", ownerId: "silas", from: "silas", to: "eli" }]);
  assert.ok(transfer.witnessedBy.includes("observer"));
  assert.ok(!transfer.seenBy.includes("observer"));
  const heard = listenersView.find(obs => obs.eventId === transfer.id);
  assert.equal(heard.heard.quote, transfer.heard.quote);
  assert.equal(heard.heard.report, null);
  assert.ok(!("text" in heard) && !("actionId" in heard));
  const departure = session.events.at(-1);
  assert.equal(departure.kind, "ending");
  assert.ok(!listenersView.some(obs => obs.eventId === departure.id));
  assert.deepEqual(observations(session, "absent"), []);
  assert.deepEqual(observations(session, "__proto__"), []);
  const seen = observations(session, "mara").find(obs => obs.eventId === transfer.id);
  assert.ok(seen.seen.some(effect => effect.type === "cargo" && effect.to === "eli"));
  const lamp = session.events.find(event => event.actionId === "lamp");
  assert.equal(lamp.effects[0].spent, 1);
  const seenLamp = observations(session, "june").find(obs => obs.eventId === lamp.id);
  assert.equal(seenLamp.actorId, "nurse");
  assert.deepEqual(seenLamp.seen, [{ type: "cue", moveId: "lamp" }]);
});

test("leaving and reappearing preserves only observed transfers and audible callback setups", () => {
  let session = open(89, [{ id: "guest", location: "gangplank" }]);
  while (session.world.beat < 8) session = advance(session);
  const boarding = session.events.find(e => e.actorId === "silas" && e.actionId === "board");
  session = advance({ ...session, observers: [{ id: "guest", location: "offstage" }] });
  const setup = session.events.at(-1);
  assert.equal(setup.humorTopic, "squeak");
  session = { ...session, observers: [{ id: "guest", location: "loading-shed" }] };
  session = finish(session);
  const callback = session.events.find(e => e.callbackToId === setup.id);
  assert.equal(callback.actorId, "mara");
  const resident = observations(session, "june").find(obs => obs.eventId === callback.id);
  assert.equal(resident.callbackToId, setup.id);
  const guest = observations(session, "guest");
  assert.ok(guest.find(obs => obs.eventId === boarding.id).seen.some(effect => effect.type === "seat"));
  assert.ok(!guest.some(obs => obs.eventId === setup.id));
  assert.equal(guest.find(obs => obs.eventId === callback.id).callbackToId, null);
  assert.ok(!guest.some(obs => obs.seen.some(effect => effect.type === "cargo" && effect.ownerId === "silas")));
  const lastTransfer = session.events.find(e => e.actorId === "silas" && e.actionId === "entrust-june");
  assert.equal(lastTransfer.slot, 12);
  assert.deepEqual(lastTransfer.effects, [{ type: "cargo", ownerId: "silas", from: "silas", to: "june" }]);
  assert.deepEqual(session.events.at(-1).effects[0].cargoAboard.find(c => c.ownerId === "silas"), { ownerId: "silas", carrierId: "june" });
});

test("different histories and siblings produce different event IDs even for the same next action", () => {
  const root = open(null);
  function act(session, action) {
    return transition(session, engine.step(session.world, action), { actionId: action });
  }
  const waited = act(root, "wait");
  const boarded = act(root, "board");
  assert.notEqual(waited.events.at(-1).id, boarded.events.at(-1).id);
  assert.notEqual(act(waited, "wait").events.at(-1).id, act(boarded, "wait").events.at(-1).id);
  const left = act({ ...root, branchId: "left" }, "board");
  const right = act({ ...root, branchId: "right" }, "board");
  assert.equal(left.events[0].id, right.events[0].id);
  assert.notEqual(left.events[1].id, right.events[1].id);
  assert.deepEqual(left.events, act({ ...root, branchId: "left" }, "board").events);
});

test("event IDs survive loading a checkpoint serialized with sorted object keys", () => {
  let session = open(71);
  while (session.world.beat < 7) session = advance(session);
  const reserialized = JSON.parse(JSON.stringify(session, (_key, value) => {
    if (!value || typeof value !== "object" || Array.isArray(value)) return value;
    return Object.fromEntries(Object.keys(value).sort().map(key => [key, value[key]]));
  }));
  assert.deepEqual(finish(reserialized).events, finish(session).events);
});

test("unprofiled offers, their consumption, and signal watch are typed from world effects", () => {
  const session = finish(open(null));
  const offer = session.events.find(e => e.kind === "offer");
  assert.equal(offer.actionId, "offer-mara");
  assert.deepEqual(offer.effects.find(e => e.type === "reservation"), { type: "reservation", recipientId: "mara", from: null, to: "eli" });
  const board = session.events.find(e => e.actorId === "mara" && e.actionId === "board");
  assert.deepEqual(board.effects.find(e => e.type === "reservation"), { type: "reservation", recipientId: "mara", from: "eli", to: null });
  const watch = session.events.find(e => e.actionId === "keep-watch");
  assert.deepEqual(watch.effects.find(e => e.type === "lookout"), { type: "lookout", from: null, to: "silas" });
});
