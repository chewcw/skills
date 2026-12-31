import { test } from "node:test";
import assert from "node:assert/strict";
import { PORT_NAMES } from "../src/ports.mjs";

test("port names stay fixed and pure", () => {
  assert.deepEqual(PORT_NAMES, ["Runtime", "Store", "LabelReader", "WorkSource", "HumanChannel"]);
});
