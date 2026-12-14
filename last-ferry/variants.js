/* Shared, deterministic design for the 100-cast personality experiment. */
(function (root, build) {
  const variants = build();
  if (typeof module === "object" && module.exports) module.exports = variants;
  if (root) root.FerryVariants = variants;
})(typeof globalThis === "object" ? globalThis : this, function () {
  "use strict";

  const count = 100;
  const sceneSeed = "3";
  const samplingSeed = "bracken-quay/emotions-100/v1";
  const travelers = Object.freeze(["mara", "eli", "june", "silas"]);
  const traits = Object.freeze(["empathy", "anxiety", "resolve", "humor"]);
  const schedule = Object.freeze([
    Object.freeze({ afterBeat: 3, nudgeId: "lamp" }),
    Object.freeze({ afterBeat: 7, nudgeId: "watch" }),
  ]);

  // Each traveler/trait combination gets its own repeatable PRNG stream.
  function randomStream(key) {
    let seed = 2166136261;
    for (let index = 0; index < key.length; index++) {
      seed = Math.imul(seed ^ key.charCodeAt(index), 16777619);
    }
    return function next() {
      seed = (seed + 0x6d2b79f5) >>> 0;
      let value = Math.imul(seed ^ (seed >>> 15), seed | 1);
      value ^= value + Math.imul(value ^ (value >>> 7), value | 61);
      return ((value ^ (value >>> 14)) >>> 0) / 4294967296;
    };
  }

  function sampleAxis(traveler, trait) {
    const random = randomStream([samplingSeed, traveler, trait].join("/"));
    // Integer sliders have 101 levels. Retain both endpoints and 98 interior levels.
    const omitted = 1 + Math.floor(random() * 99);
    const values = Array.from({ length: 101 }, (_, index) => index)
      .filter(value => value !== omitted);
    for (let last = values.length - 1; last > 0; last--) {
      const pick = Math.floor(random() * (last + 1));
      [values[last], values[pick]] = [values[pick], values[last]];
    }
    return values;
  }

  const columns = Object.fromEntries(travelers.map(traveler => [
    traveler, Object.fromEntries(traits.map(trait => [trait, sampleAxis(traveler, trait)])),
  ]));

  function profiles(id) {
    if (!Number.isInteger(id) || id < 1 || id > count) {
      throw new RangeError("Variant ID must be an integer from 1 to 100.");
    }
    return Object.fromEntries(travelers.map(traveler => [
      traveler, Object.fromEntries(traits.map(trait => [trait, columns[traveler][trait][id - 1]])),
    ]));
  }

  function prepareBeat(state, engine) {
    const move = schedule.find(entry => entry.afterBeat === state.beat);
    return move ? engine.nudge(state, move.nudgeId) : state;
  }

  return Object.freeze({ count, sceneSeed, samplingSeed, travelers, traits, schedule, profiles, prepareBeat });
});
