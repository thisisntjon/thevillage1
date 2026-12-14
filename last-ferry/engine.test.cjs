const { test } = require("node:test");
const assert = require("node:assert/strict");
const engine = require("./engine.js");

function crossing(seed, directed) {
  let state = engine.create(seed);
  for (let beat = 1; beat <= state.maxBeats; beat++) {
    state = engine.step(directed ? engine.autoNudge(state) : state);
    assert.equal(state.beat, beat);
    const occupied = state.cast.filter(traveler => traveler.seat).length;
    assert.ok(occupied + Object.keys(state.reservations).length <= state.seats);
    assert.equal(state.usedNudges.length + state.remainingNudges, 2);
  }
  assert.equal(state.ended, true);
  assert.equal(state.clock, "00:00");
  assert.equal(engine.step(state), state);
  return state;
}

test("replays preserve the decisions and respect capacity through departure", () => {
  for (let seed = 1; seed <= 50; seed++) {
    for (const directed of [false, true]) {
      assert.deepEqual(crossing(seed, directed), crossing(seed, directed));
    }
  }
});

test("changing the circumstances can change which traveler crosses", () => {
  const passengers = state => state.cast.filter(traveler => traveler.seat).map(traveler => traveler.id);
  assert.notDeepEqual(passengers(crossing("3", false)), passengers(crossing("3", true)));
});

test("a manual nudge spends its budget once and leaves the starting snapshot reusable", () => {
  const start = engine.create("budget");
  const first = engine.nudge(start, "watch");
  assert.equal(start.remainingNudges, 2);
  assert.equal(first.remainingNudges, 1);
  assert.equal(engine.nudge(first, "watch"), first);
  const second = engine.nudge(first, "lamp");
  assert.equal(engine.nudges(second).length, 0);
  assert.equal(engine.nudge(second, "fog"), second);
});

test("the actor knows their private memory and witnesses hear what they say aloud", () => {
  const start = engine.create("witnesses");
  const {actorId, context} = engine.options(start);
  for (const person of start.cast) assert.equal(context.includes(person.memory[0]), actorId === person.id);
  const spoken = "Please keep a light on for me.";
  const next = engine.step(start, "wait", spoken);
  assert.ok(engine.options(next).context.includes(spoken));
  assert.ok(next.cast.every(traveler => traveler.memory.some(memory => memory.includes(spoken))));
  assert.deepEqual(next.parcels, start.parcels);
  assert.ok(next.cast.every(traveler => !traveler.seat));
  assert.deepEqual(engine.step(start, "unavailable-action", spoken), engine.step(start));
});

function profiledEpisode(seed, axis, value) {
  const profiles = Object.fromEntries(["mara", "eli", "june", "silas"].map(id => [
    id, { empathy: 50, anxiety: 50, resolve: 50, humor: 0, [axis]: value }
  ]));
  let state = engine.create(seed, profiles);
  while (!state.ended) state = engine.step(engine.autoNudge(state));
  return state;
}

test("empathy, anxiety and resolve each affect matching autonomous crossings", () => {
  const count = (axis, value, kind) => {
    let total = 0;
    for (let seed = 1; seed <= 50; seed++) total += profiledEpisode(seed, axis, value).log.filter(e => e.kind === kind).length;
    return total;
  };
  assert.ok(count("empathy", 100, "offer") > count("empathy", 0, "offer"));
  assert.ok(count("anxiety", 100, "speak") > count("anxiety", 0, "speak"));
  assert.ok(count("resolve", 100, "board") > count("resolve", 0, "board"));
});

test("humor changes audible lines, allows callbacks, and preserves physical decisions", () => {
  const voices = new Map();
  let callbacks = 0;
  for (let seed = 1; seed <= 50; seed++) {
    const sober = profiledEpisode(seed, "humor", 0);
    const witty = profiledEpisode(seed, "humor", 100);
    assert.deepEqual(witty, profiledEpisode(seed, "humor", 100));
    assert.deepEqual(witty.log.map(e => e.actionId), sober.log.map(e => e.actionId));
    assert.equal(witty.ending, sober.ending);
    assert.ok(!sober.log.some(e => e.humor));
    const jokes = witty.log.filter(e => e.humor);
    assert.ok(jokes.length <= 4);
    assert.equal(new Set(jokes.map(e => e.dialogue)).size, jokes.length);
    for (const joke of jokes) {
      assert.ok(joke.spoken && joke.text.includes(joke.dialogue));
      assert.ok(joke.beat < witty.maxBeats);
      assert.ok(witty.cast.every(p => p.memory.some(m => m.includes(joke.dialogue))));
      if (voices.has(joke.dialogue)) assert.equal(voices.get(joke.dialogue), joke.actorId);
      voices.set(joke.dialogue, joke.actorId);
      if (joke.callback) {
        const setup = jokes.find(e => e.beat === joke.callbackToBeat);
        assert.ok(setup?.humorTopic && setup.beat < joke.beat && setup.actorId !== joke.actorId);
        callbacks++;
      }
    }
  }
  assert.equal(new Set(voices.values()).size, 4);
  assert.ok(callbacks > 0);
});

test("unprofiled snapshots replay as before, and a profile belongs to the named traveler", () => {
  const start = engine.create("private");
  assert.deepEqual(engine.create("private", {}), start);
  const current = engine.options(start).actorId;
  const partial = engine.create("private", { [current]: { empathy: 150, anxiety: -2, humor: 100 } });
  assert.deepEqual(partial.cast.find(p => p.id === current).traits, { empathy: 100, anxiety: 0, resolve: 50, humor: 100 });
  assert.ok(engine.options(partial).context.includes("empathy 100, anxiety 0, resolve 50, humor 100"));
  const played = engine.step(partial, "board", "Mind the rail.");
  assert.equal(played.log.at(-1).dialogue, "Mind the rail.");
  assert.equal(played.log.at(-1).humor, false);
  assert.ok(!engine.options(played).context.includes("Your traits"));
  const legacy = JSON.parse(JSON.stringify(start));
  assert.deepEqual(engine.step(legacy), engine.step(start));
  const neutral = profiledEpisode("private", "humor", 0);
  const original = crossing("private", true);
  assert.deepEqual(neutral.log.map(e => e.text), original.log.map(e => e.text));
});
