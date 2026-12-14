"use strict";

const fs = require("node:fs");
const { parseArgs } = require("node:util");
const variants = require("./variants.js");
const director = require("./director.cjs");
const { saveRecord } = require("./director-storage.cjs");

const usage = [
  "node director-cli.cjs capture <file> --beat <0..11> [--seed <seed>] [--variant <1..100>]",
  "    [--move <completed-beat>:<lamp|watch|fog>]... [--observer <id>:<gangplank|loading-shed|offstage>]...",
  "    [--question <dramatic question>]",
  "node director-cli.cjs branch <file> <move>",
  "node director-cli.cjs observe <file> <move> <observer-id>",
  "node director-cli.cjs compare <file> <move> <move> [<move>...]",
  "Moves: silence, lamp, watch, fog.",
].join("\n");

function integer(value, name, low, high) {
  const number = Number(value);
  if (!/^\d+$/.test(value ?? "") || !Number.isSafeInteger(number) || number < low || number > high) {
    throw new Error(name + " must be an integer from " + low + " to " + high);
  }
  return number;
}

function capture(file, args) {
  const { values } = parseArgs({
    args,
    options: {
      seed: { type: "string", default: variants.sceneSeed },
      beat: { type: "string" },
      variant: { type: "string" },
      move: { type: "string", multiple: true, default: [] },
      observer: { type: "string", multiple: true, default: [] },
      question: { type: "string" },
    },
  });
  const beat = integer(values.beat, "--beat", 0, 11);
  const profiles = values.variant === undefined ? undefined : variants.profiles(integer(values.variant, "--variant", 1, variants.count));
  const observers = values.observer.map(value => {
    const fields = value.split(":");
    if (fields.length !== 2 || !fields[0] || !fields[1]) throw new Error("Expected --observer id:location");
    return { id: fields[0], location: fields[1] };
  });
  const schedule = new Map();
  for (const value of values.move) {
    const fields = value.split(":");
    if (fields.length !== 2 || !fields[1]) throw new Error("Expected --move completed-beat:move");
    const slot = integer(fields[0], "--move beat", 0, beat);
    if (!schedule.has(slot)) schedule.set(slot, []);
    schedule.get(slot).push(fields[1]);
  }
  let session = director.createSession(values.seed, profiles, { observers, question: values.question });
  for (;;) {
    for (const move of schedule.get(session.state.beat) ?? []) {
      const result = director.executeMove(session, move);
      if (result.status !== "applied") throw new Error("Cannot schedule " + move + " at beat " + session.state.beat + ": " + result.reason);
      session = result.session;
    }
    if (session.state.beat === beat) break;
    session = director.stepResident(session);
  }
  const record = director.createCheckpoint(session);
  saveRecord(file, record);
  return {
    file, checkpointId: record.checkpointId, prefixHash: record.prefixHash,
    clock: session.state.clock, completedSlot: record.completedSlot, nextActorId: record.nextActorId,
    remainingNudges: session.state.remainingNudges, question: session.question,
  };
}

function run(args) {
  if (args.length === 1 && args[0] === "--help") {
    console.log(usage);
    return;
  }
  const [command, file, ...rest] = args;
  if (!file) throw new Error(usage);
  let output;
  if (command === "capture") {
    output = capture(file, rest);
  } else {
    const record = JSON.parse(fs.readFileSync(file, "utf8"));
    if (command === "compare" && rest.length >= 2) {
      const outcomes = rest.map(move => {
        const { manifest, session } = director.runBranch(record, move);
        return {
          move, status: manifest.status, reason: manifest.reason, pointCost: manifest.pointCost,
          slotCost: manifest.slotCost, remainingNudges: manifest.remainingNudges,
          aboard: session?.state.cast.filter(actor => actor.seat).map(actor => actor.id),
          ending: session?.state.ending,
        };
      });
      output = { checkpointId: record.checkpointId, clock: record.session.state.clock, question: record.session.question, outcomes };
      if (outcomes.some(result => result.status !== "applied")) process.exitCode = 2;
    } else if ((command === "branch" && rest.length === 1) || (command === "observe" && rest.length === 2)) {
      const branch = director.runBranch(record, rest[0]);
      if (branch.manifest.status !== "applied") {
        output = { manifest: branch.manifest, session: null };
        process.exitCode = 2;
      } else if (command === "observe") {
        output = { observerId: rest[1], observations: director.observations(branch.session, rest[1]) };
      } else {
        output = branch;
      }
    } else {
      throw new Error(usage);
    }
  }
  console.log(JSON.stringify(output, null, 2));
}

try {
  run(process.argv.slice(2));
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
