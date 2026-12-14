/* The episode is plain data so replay and branching only need a snapshot. */
(function (root, build) {
  const engine = build();
  if (typeof module === "object" && module.exports) module.exports = engine;
  if (root) root.FerryEngine = engine;
})(typeof globalThis === "object" ? globalThis : this, function () {
  "use strict";

  const residents = [
    {
      id: "mara", name: "Mara Voss", role: "Town doctor",
      goal: "Reach the fever ward with its last box of medicine.",
      loyalty: "June kept the ward's pump running through last winter.",
      friend: "june", parcel: "the medicine box", destination: "the fever ward",
      secret: "The ward used its last dose this afternoon. The empty bottle is in my pocket.",
      disclosure: "sets down an empty medicine bottle and tells the others the ward ran out this afternoon.",
      testimony: "sets an empty bottle on the gangplank. “That's what's left at the fever ward. My box has to cross tonight.”",
      board: "steps aboard, one palm flat on the wet rail.",
      vigil: "lays a clean handkerchief over the cold railing and waits beside it."
    },
    {
      id: "eli", name: "Eli Reed", role: "Courier",
      goal: "Get a witness's signed statement to the morning hearing.",
      loyalty: "Silas once vouched for him when a delivery went missing.",
      friend: "silas", parcel: "the sealed statement", destination: "the morning hearing",
      secret: "The witness is leaving on the dawn train. This envelope is the only signed copy.",
      disclosure: "holds up the sealed statement and explains that the only witness will be on the dawn train.",
      testimony: "holds up a wax-sealed envelope. “The witness is taking the dawn train. Lose this, and nobody can speak for her in court.”",
      board: "takes the narrow gap beside the stern, cap tucked under one arm.",
      vigil: "reads the ferry's name backwards in the black water."
    },
    {
      id: "june", name: "June Vale", role: "Ferry mechanic",
      goal: "Bring a replacement pin to the failing pump on the east bank.",
      loyalty: "Mara sat beside her father through a long night at the ward.",
      friend: "mara", parcel: "the brass pump pin", destination: "the east-bank pump house",
      secret: "I heard the east-bank pump slip twice today. The cottages below it are still occupied.",
      disclosure: "shows the others the spare pin and tells them about the failing pump above the occupied cottages.",
      testimony: "rolls a brass pin across her knuckles. “Heard the east-bank pump skip twice today. People are still sleeping down there.”",
      board: "tests the plank with her heel and climbs onto the deck.",
      vigil: "counts the long seconds between knocks from the engine."
    },
    {
      id: "silas", name: "Silas Ward", role: "Harbor clerk",
      goal: "Unlock the east-bank relief store before the breakfast queue forms.",
      loyalty: "Eli carried his father's letters for a year without charging a penny.",
      friend: "eli", parcel: "the relief-store key", destination: "the east-bank relief store",
      secret: "The spare relief-store key snapped this morning. Mine is the only one that turns.",
      disclosure: "shows the broken spare and explains that the good key is the only one that opens the relief store.",
      testimony: "produces a key and half of another. “These used to make a pair. Unless the good one crosses, the flour stays locked up.”",
      board: "folds his collar against the spray and finds a place aboard.",
      vigil: "rubs the blue ink on his thumb until the skin goes pink."
    }
  ];

  const interventions = [
    { id: "lamp", label: "Light the ward lamp", description: "A nurse across the water raises the ward's red distress lamp. Everyone can see it." },
    { id: "watch", label: "Open the signal house", description: "The keeper opens the hatch beside the gangplank and calls for a volunteer to guide the dawn relief boats." },
    { id: "fog", label: "Roll in river fog", description: "Fog hides the far bank. The skipper asks passengers to settle their places early." }
  ];

  // Each traveler brings a different kind of wit. Lines about cargo are only available
  // during testimony or an actual handoff, while that traveler still holds their parcel.
  const voices = {
    mara: {
      speak: ["Turn the bottle upside down if you'd like a second opinion.", "I brought the empty bottle because it makes my case faster than my handwriting."],
      board: ["Quite a pulse in that plank. Mine seems to be keeping time with it.", "If the boat gets seasick, I'm going home."],
      entrust: ["You'll find the ward. It's the only door where they're pleased to see this dreadful box."],
      offer: ["Take my place. The seat won't miss my bedside manner."],
      keep: ["I'd have prescribed a chair for the night watch. A lantern will have to do."],
      wait: ["I took my own pulse. Very punctual. Shame about the rest of me."]
    },
    eli: {
      speak: ["For a piece of paper that can't swim, this one has a very important appointment."],
      board: ["Usually I lose the fare and keep the receipt. Tonight I'll try it the other way round.", "If anyone asks, the river signed for me in person."],
      entrust: ["I could ask you for a receipt. That'd give me another bit of paper to get across."],
      offer: ["One place, hand delivered. Best address I've had all week."],
      keep: ["Give me the dawn boats' addresses and I'll see they all get home."],
      wait: ["I used to charge extra for waiting. Nobody ever waited long enough to pay me."]
    },
    june: {
      speak: ["A pin this small can stop a pump that big. Try explaining the invoice."],
      board: ["That squeak is the plank. It'll hold. It just likes to announce its work.", "The plank only squeaks under a mechanic. It's asking for a second opinion."],
      entrust: ["Keep the brass pin out of your loose change. You'd buy the dearest bun on the east bank."],
      offer: ["Go on. You can have my place and the plank can have one less opinion."],
      keep: ["A lamp I can fix without crawling under anything. I'll take it."],
      wait: ["I'd oil that squeak, but then how would I know who's coming up behind me?"]
    },
    silas: {
      speak: ["Two pieces of spare key. I shall have to list them separately."],
      board: ["If the deck wants my signature in triplicate, it can lend me a dry sleeve."],
      entrust: ["This is quite irregular. Please continue before I find the proper form."],
      offer: ["I'll file this under seats occupied by someone with better things to do."],
      keep: ["A desk job with a view. Pity about the desk."],
      wait: ["If I wrote up the tide in triplicate, it would go out before I reached the second copy."]
    }
  };

  // A callback requires an earlier, audible setup from the other traveler.
  const replies = {
    mara: { topic: "squeak", line: "June, if the squeak gets worse, send it to me. I won't charge a plank for a consultation." },
    eli: { topic: "triplicate", line: "Three copies, Silas? One in each seat. Lovely trip for a bit of paperwork." },
    june: { topic: "pulse", line: "Mara, if you get a pulse out of that engine, tell me where you put your thumb." },
    silas: { topic: "receipt", line: "Eli, you can keep the receipt. I haven't got a column for a river." }
  };

  // Stateless draws keep alternate branches reproducible without sharing a random stream.
  function draw(...parts) {
    const input = JSON.stringify(parts);
    let hash = 2166136261;
    for (let i = 0; i < input.length; i++) hash = Math.imul(hash ^ input.charCodeAt(i), 16777619);
    hash ^= hash >>> 16;
    hash = Math.imul(hash, 0x85ebca6b);
    hash ^= hash >>> 13;
    return (hash >>> 0) / 4294967296;
  }

  const profile = id => residents.find(p => p.id === id);
  const person = (state, id) => state.cast.find(p => p.id === id);
  const first = p => p.name.split(" ")[0];
  const clone = state => JSON.parse(JSON.stringify(state));
  const listNames = people => {
    const names = people.map(first);
    if (names.length < 2) return names.join("");
    return names.slice(0, -1).join(", ") + " and " + names[names.length - 1];
  };

  function normalizeTraits(input) {
    const result = {};
    for (const axis of ["empathy", "anxiety", "resolve", "humor"]) {
      const fallback = axis === "humor" ? 0 : 50;
      result[axis] = Number.isFinite(input[axis]) ? Math.min(100, Math.max(0, input[axis])) : fallback;
    }
    return result;
  }

  function create(seed, profiles) {
    const value = String(seed ?? "bracken");
    const cast = residents.map(({ id, name, role, goal, loyalty, secret }) => ({
      id, name, role, goal, loyalty, location: "Bracken Quay", seat: false,
      memory: [secret], heard: [], spoke: false, committed: false, pauses: 0
    }));
    for (const traveler of cast) {
      if (profiles?.[traveler.id] && typeof profiles[traveler.id] === "object") {
        traveler.traits = normalizeTraits(profiles[traveler.id]);
      }
    }
    const order = cast.map(p => p.id).sort((a, b) => draw(value, "order", a) - draw(value, "order", b));
    return {
      seed: value, beat: 0, maxBeats: 12, clock: "23:00", ended: false, remainingNudges: 2,
      seats: 3, cast, order, ending: null, usedNudges: [], reservations: {}, lookout: null,
      parcels: Object.fromEntries(cast.map(p => [p.id, p.id])),
      log: [{ beat: 0, clock: "23:00", actor: "Skipper", kind: "opening",
        text: "The skipper drops the gangplank at Bracken Quay. Four travelers stand under the boarding lamp. Three passenger places remain. At midnight, the last ferry casts off." }]
    };
  }

  function entry(state, actor, text, kind, detail) {
    state.log.push({ beat: state.beat, clock: state.clock, actor, text, kind, ...detail });
  }

  function remember(state, text, skipId) {
    for (const witness of state.cast) {
      if (witness.id !== skipId) witness.memory.push(text);
    }
  }

  function freePlaces(state) {
    return state.seats - state.cast.filter(p => p.seat).length - Object.keys(state.reservations).length;
  }

  function adjustForTraits(state, actor, choices) {
    const empathy = (actor.traits.empathy - 50) / 50;
    const anxiety = (actor.traits.anxiety - 50) / 50;
    const resolve = (actor.traits.resolve - 50) / 50;
    const hurried = state.usedNudges.includes("fog") || state.beat >= 8;
    const ownsCargo = state.parcels[actor.id] === actor.id;
    const someoneNeedsPlace = state.cast.some(p => !p.seat && !p.committed && actor.heard.includes(p.id));
    for (const choice of choices) {
      if (choice.id === "board") {
        choice.utility += resolve * (ownsCargo ? 2.3 : 0.5) + anxiety * (hurried ? 1.9 : -1.0);
        if (someoneNeedsPlace && freePlaces(state) <= 1 && !state.reservations[actor.id]) choice.utility -= empathy * 2.2;
      } else if (choice.id === "speak") {
        choice.utility += anxiety * 2.2 + resolve * 0.4;
      } else if (choice.id.startsWith("entrust-")) {
        const friend = choice.id === "entrust-" + profile(actor.id).friend;
        choice.utility += empathy + (friend ? 0.8 : -1.5) * anxiety + (freePlaces(state) ? -1.3 : 1.3) * resolve;
      } else if (choice.id.startsWith("offer-")) {
        choice.utility += 2.9 * empathy - 1.6 * anxiety - (ownsCargo ? 1.6 : 0.4) * resolve;
      } else if (choice.id === "keep-watch") {
        choice.utility += 1.9 * empathy - (ownsCargo ? 1.2 : 0) * resolve;
      }
    }
  }

  function menu(state) {
    if (state.ended) return [];
    const actor = person(state, state.order[state.beat % state.order.length]);
    const traits = profile(actor.id);
    const options = [];
    const add = (id, label, utility) => options.push({ id, label, utility });
    const carriesOwn = state.parcels[actor.id] === actor.id;
    const carriesOthers = Object.entries(state.parcels).some(([owner, carrier]) => owner !== actor.id && carrier === actor.id);
    const reserved = Boolean(state.reservations[actor.id]);
    const late = Math.floor(state.beat / state.order.length);
    const resolve = draw(state.seed, "resolve", actor.id) * 2.7;
    const generosity = draw(state.seed, "generosity", actor.id) * 2;
    const urgency = id => id === "mara" && state.usedNudges.includes("lamp") ? 2.4 : 0;
    if (!actor.spoke && carriesOwn) add("speak", "Tell the others what is at stake", 5.3 - late);
    if (!actor.seat && !actor.committed && (reserved || freePlaces(state) > 0)) {
      const hurry = state.usedNudges.includes("fog") ? 1.8 : 0;
      add("board", "Take a place on the ferry", 2.9 + resolve + late * 1.5 + hurry + urgency(actor.id) + (reserved ? 4 : 0) - (carriesOwn ? 0 : 3));
    }
    for (const other of state.cast) {
      if (other.id === actor.id) continue;
      const affection = traits.friend === other.id ? 1.9 : 0;
      const heard = actor.heard.includes(other.id);
      if (!actor.seat && carriesOwn && other.seat) {
        add("entrust-" + other.id, "Entrust " + traits.parcel + " to " + first(other),
          2.0 + generosity + affection + (freePlaces(state) === 0 || actor.committed ? 3.0 : 0) + late * 0.5);
      }
      if (actor.seat && !carriesOthers && !other.seat && !other.committed && !state.reservations[other.id] && (heard || affection > 0 || urgency(other.id) > 0)) {
        const purpose = state.parcels[other.id] === other.id ? 1.2 : -2;
        add("offer-" + other.id, "Give up your place for " + first(other),
          0.9 + generosity + affection + (heard ? 1.3 : 0) + purpose + urgency(other.id) - resolve * 0.5 + (freePlaces(state) === 0 ? 1.2 : -1));
      }
    }
    if (state.usedNudges.includes("watch") && !state.lookout && !carriesOthers) {
      const local = actor.id === "june" || actor.id === "silas" ? 1.1 : 0;
      add("keep-watch", "Stay ashore to guide the dawn boats", 2.3 + generosity + local + (carriesOwn ? -0.4 : 3) + (actor.committed ? 1.5 : 0));
    }
    add("wait", actor.seat ? "Hold your place aboard" : "Wait on the quay",
      actor.seat ? 3.9 + resolve * 0.45 : 2.4 - late * 0.5);
    if (actor.traits) adjustForTraits(state, actor, options);
    return options;
  }

  function options(state) {
    if (state.ended) return { actorId: null, actions: [], context: "" };
    const actor = person(state, state.order[state.beat % state.order.length]);
    const agenda = profile(actor.id);
    const manifest = state.cast.filter(p => p.seat);
    const cargo = Object.entries(state.parcels).filter(([, carrier]) => carrier === actor.id).map(([id]) => profile(id).parcel);
    const promises = Object.entries(state.reservations).map(([recipient, giver]) => first(person(state, giver)) + " is saving a place for " + first(person(state, recipient)) + ".");
    const context = [
      "You are " + actor.name + ", " + actor.role.toLowerCase() + " at Bracken Quay. Time " + state.clock + ". Departure at midnight.",
      "Your goal: " + actor.goal + " Your loyalty: " + actor.loyalty,
      ...(actor.traits ? ["Your traits (0–100): " + Object.entries(actor.traits).map(([key, value]) => key + " " + value).join(", ") + "."] : []),
      "Your cargo: " + (cargo.join(", ") || "none") + ". Your own task concerns " + agenda.destination + ".",
      "Aboard: " + (listNames(manifest) || "nobody") + ". Unpromised open places: " + freePlaces(state) + ".",
      "The quay, the signal-house hatch and the deck rail meet at the gangplank. All four travelers are within speaking distance and can hand things across.",
      ...promises, ...(actor.committed ? ["You have committed to staying ashore."] : []),
      "What you remember: " + actor.memory.join(" ")
    ].join("\n");
    return { actorId: actor.id, actions: menu(state).map(({id, label}) => ({id, label})), context };
  }

  function localWit(state, actor, action) {
    if (!actor.traits?.humor || state.beat >= state.maxBeats - 1) return null;
    const jokes = state.log.filter(event => event.humor);
    if (jokes.length >= 4 || jokes.filter(event => event.actorId === actor.id).length >= 2) return null;
    const lastEvent = state.log[state.log.length - 1];
    const lamp = state.usedNudges.includes("lamp");
    if (lamp && (lastEvent.kind === "nudge" || (actor.id === "mara" && action === "speak"))) return null;
    const pressure = lamp || state.usedNudges.includes("fog") || state.beat >= 8;
    const chance = actor.traits.humor / 100 * (pressure ? 0.85 - actor.traits.anxiety / 200 : 0.9);
    if (draw(state.seed, state.beat, actor.id, "wit") >= chance) return null;

    const reply = replies[actor.id];
    const setup = jokes.find(event => event.humorTopic === reply.topic && state.beat - event.beat <= 6);
    if (setup && ["wait", "board", "keep-watch"].includes(action) && !jokes.some(event => event.callbackToBeat === setup.beat)) {
      return { line: reply.line, topic: null, callbackToBeat: setup.beat };
    }
    if (lastEvent.humor) return null;
    const key = action.split("-")[0];
    const pool = voices[actor.id][key].filter(line => !jokes.some(event => event.dialogue === line));
    if (!pool.length) return null;
    const line = pool[Math.floor(draw(state.seed, actor.id, state.beat, "line") * pool.length)];
    const topic = ["receipt", "squeak", "pulse", "triplicate"].find(word => line.toLowerCase().includes(word)) || null;
    return { line, topic, callbackToBeat: null };
  }

  function applyChoice(state, actor, action, dialogue, wit) {
    const traits = profile(actor.id);
    let text;
    if (action === "speak") {
      actor.spoke = true;
      for (const listener of state.cast) if (listener.id !== actor.id) listener.heard.push(actor.id);
      text = first(actor) + " " + (dialogue ? traits.disclosure : traits.testimony);
    } else if (action === "board") {
      actor.seat = true;
      actor.location = "Ferry deck";
      const sponsor = state.reservations[actor.id];
      delete state.reservations[actor.id];
      text = sponsor ? first(actor) + " takes the place " + first(person(state, sponsor)) + " kept open. They touch hands as they pass on the gangplank." : first(actor) + " " + traits.board;
    } else if (action.startsWith("entrust-")) {
      const other = person(state, action.slice(8));
      state.parcels[actor.id] = other.id;
      text = first(actor) + " passes " + traits.parcel + " up to " + first(other) + ". “It has to reach " + traits.destination + ". You can do that for me.” " + first(other) + " makes room for it.";
    } else if (action.startsWith("offer-")) {
      const other = person(state, action.slice(6));
      actor.seat = false;
      actor.committed = true;
      actor.location = "Bracken Quay";
      state.reservations[other.id] = actor.id;
      text = first(actor) + " comes down the plank and points " + first(other) + " toward the empty place. “Tell the skipper it's yours. I'll stay here.”";
    } else if (action === "keep-watch") {
      actor.seat = false;
      actor.committed = true;
      actor.location = "Signal house";
      state.lookout = actor.id;
      delete state.reservations[actor.id];
      text = first(actor) + " takes the lantern at the signal-house hatch, an arm's reach from the plank. The dawn boats will have someone on this bank to guide them in.";
    } else {
      const pauses = actor.pauses++;
      if (state.lookout === actor.id) text = first(actor) + " shields the signal flame with a cupped hand.";
      else if (pauses === 0) text = first(actor) + " " + traits.vigil;
      else if (actor.seat) text = first(actor) + " holds the rail while the skipper makes another count of the deck.";
      else text = first(actor) + " lets the plank stand clear and listens for the bell.";
    }
    if (dialogue) {
      const quote = "“" + dialogue + "”";
      // Preserve the action narration and attribute the line to the deciding traveler.
      text = text.includes("“") ? text.replace(/“[^”]*”/, () => quote) : text + " " + first(actor) + " says, " + quote;
    }
    actor.memory.push(text);
    remember(state, text, actor.id);
    let detail;
    if (actor.traits) {
      const speech = dialogue || text.match(/“([^”]+)”/u)?.[1] || null;
      detail = {
        actorId: actor.id, actionId: action, spoken: Boolean(speech), dialogue: speech,
        humor: Boolean(wit), humorTopic: wit?.topic ?? null,
        callback: Boolean(wit?.callbackToBeat), callbackToBeat: wit?.callbackToBeat ?? null
      };
    }
    entry(state, actor.name, text, action.split("-")[0], detail);
  }

  function close(state) {
    state.ended = true;
    const aboard = state.cast.filter(p => p.seat);
    const ashore = state.cast.filter(p => !p.seat);
    const sentences = [
      aboard.length ? "At midnight " + listNames(aboard) + (aboard.length === 1 ? " crosses" : " cross") + " to the east bank." : "At midnight the ferry leaves with three empty places.",
      listNames(ashore) + (ashore.length === 1 ? " stays" : " stay") + " at Bracken Quay."
    ];
    for (const who of state.cast) {
      const cargo = profile(who.id).parcel;
      const carrier = person(state, state.parcels[who.id]);
      if (who.seat && carrier.id === who.id) continue;
      if (carrier.seat) sentences.push(first(carrier) + " carries " + first(who) + "'s " + cargo.slice(4) + " across.");
      else sentences.push(cargo.charAt(0).toUpperCase() + cargo.slice(1) + " will have to wait for the morning boat.");
    }
    if (state.lookout) sentences.push("At the signal-house hatch, " + first(person(state, state.lookout)) + "'s lantern burns until dawn.");
    state.ending = sentences.join(" ");
    entry(state, "Skipper", state.ending, "ending");
  }

  function step(state, optionalActionId, dialogue) {
    if (state.ended) return state;
    const choices = menu(state);
    const actorId = state.order[state.beat % state.order.length];
    let choice = choices.find(item => item.id === optionalActionId);
    let line = "";
    if (choice && typeof dialogue === "string") {
      const normalized = dialogue.replace(/[\s\u0000-\u001f\u007f]+/gu, " ").trim().replace(/^["“]+|["”]+$/gu, "").trim();
      line = Array.from(normalized).slice(0, 160).join("").trim();
    }
    if (!choice) {
      const score = item => item.utility + draw(state.seed, state.beat, actorId, item.id) * 2.3;
      choice = choices.reduce((best, item) => score(item) > score(best) ? item : best);
    }
    const wit = line ? null : localWit(state, person(state, actorId), choice.id);
    const next = clone(state);
    next.beat++;
    const minutes = (23 * 60 + next.beat * 5) % 1440;
    next.clock = String(Math.floor(minutes / 60)).padStart(2, "0") + ":" + String(minutes % 60).padStart(2, "0");
    applyChoice(next, person(next, actorId), choice.id, line || wit?.line, wit);
    if (next.beat === next.maxBeats) close(next);
    return next;
  }

  function nudges(state) {
    if (state.ended || state.remainingNudges <= 0) return [];
    return interventions.filter(n => !state.usedNudges.includes(n.id)).map(n => ({ ...n }));
  }

  function nudge(state, id) {
    const move = nudges(state).find(n => n.id === id);
    if (!move) return state;
    const next = clone(state);
    next.remainingNudges--;
    next.usedNudges.push(id);
    remember(next, move.description);
    entry(next, "Dungeon master", move.description, "nudge");
    return next;
  }

  function autoNudge(state) {
    const available = nudges(state).map(n => n.id);
    if (!available.length) return state;
    if (state.beat >= 3 && state.beat <= 5 && !state.usedNudges.length) {
      if (!person(state, "mara").seat) return nudge(state, "lamp");
      return nudge(state, "fog");
    }
    if (state.beat >= 7 && state.beat <= 9 && available.includes("watch") && state.cast.some(p => !p.seat)) return nudge(state, "watch");
    return state;
  }

  return { create, options, step, nudges, nudge, autoNudge };
});
