import { describe, it, expect } from "vitest";
import fs from "node:fs";
import path from "node:path";
import { validateBriefText } from "../../src/lib/brief-validator";

interface Vector {
  name: string;
  text: string;
  known_tickets: string[];
  expected_valid: boolean;
  needle: string;
}

describe("Shared brief text vectors", () => {
  const vectorPath = path.resolve(__dirname, "../../../tests/vectors/brief_text_vectors.json");
  const vectors: Vector[] = JSON.parse(fs.readFileSync(vectorPath, "utf-8"));

  for (const v of vectors) {
    it(`validates vector: ${v.name}`, () => {
      const res = validateBriefText(v.text, v.known_tickets);
      expect(res.valid).toBe(v.expected_valid);
      if (!v.expected_valid && v.needle) {
        expect(res.errors.some((e) => e.includes(v.needle))).toBe(true);
      }
    });
  }
});
