"use strict";

const crypto = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const { isDeepStrictEqual } = require("node:util");

function sha256(text) {
  return crypto.createHash("sha256").update(text, "utf8").digest("hex");
}

function contentHash(value) {
  // Keep array order (including turns and events) but ignore object key order.
  const canonical = JSON.stringify(value, (_key, item) => {
    if (item === null || typeof item !== "object" || Array.isArray(item)) return item;
    return Object.fromEntries(Object.keys(item).sort().map(key => [key, item[key]]));
  });
  return sha256(canonical);
}

function sourceHash(filename) {
  const text = fs.readFileSync(path.join(__dirname, filename), "utf8");
  return sha256(text.replace(/\r\n/g, "\n"));
}

function rulesHash() {
  // The golden v1 checkpoint verifies just engine.js. V2 also pins event
  // visibility and director rules, which change the meaning of a replay.
  return contentHash(["engine.js", "director-events.cjs", "director.cjs"].map(sourceHash));
}

function saveRecord(file, record) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const temporary = file + "." + crypto.randomUUID() + ".tmp";
  const fd = fs.openSync(temporary, "wx");
  try {
    try {
      fs.writeFileSync(fd, JSON.stringify(record, null, 2) + "\n", "utf8");
      fs.fsyncSync(fd);
    } finally {
      fs.closeSync(fd);
    }
    // Publish a complete file atomically, preserving a concurrent writer's work.
    try {
      fs.linkSync(temporary, file);
    } catch (error) {
      if (error.code !== "EEXIST") throw error;
      const existing = JSON.parse(fs.readFileSync(file, "utf8"));
      if (!isDeepStrictEqual(existing, record)) throw new Error("A different record already exists at " + file);
    }
  } finally {
    fs.unlinkSync(temporary);
  }
}

module.exports = { contentHash, sourceHash, rulesHash, saveRecord };
