import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { validateBriefText } from "@/lib/brief-validator";
import { msg, placeholders, type Message } from "@/lib/messages";

const DIR = path.resolve(__dirname, "../../src/messages");
const load = (file: string) =>
  JSON.parse(readFileSync(path.join(DIR, file), "utf-8")) as Record<string, Message | Record<string, string>>;
const entries = (cat: ReturnType<typeof load>) =>
  Object.entries(cat).filter(([k]) => k !== "_meta") as [string, Message][];

const en = load("en.json");

describe("message catalog", () => {
  it("every entry has a title, a detail and an action field", () => {
    for (const [code, m] of entries(en)) {
      expect(code).toMatch(/^(error|warning|empty|toast|info)\.[a-z0-9_]+$/);
      expect(m.title.trim(), code).not.toBe("");
      expect(m.detail.trim(), code).not.toBe("");
      expect(typeof m.action, code).toBe("string");
      if (code.startsWith("error.")) expect(m.action.trim(), `${code} needs a recovery action`).not.toBe("");
    }
  });

  it("contains no banned phrases", () => {
    expect(validateBriefText(JSON.stringify(en)).valid).toBe(true);
  });

  it("every other locale has the same keys and the same placeholders", () => {
    for (const file of readdirSync(DIR).filter((f) => f.endsWith(".json") && f !== "en.json")) {
      const other = load(file);
      expect(Object.keys(other).sort(), file).toEqual(Object.keys(en).sort());
      for (const [code, m] of entries(en)) {
        const o = other[code] as Message;
        for (const field of ["title", "detail", "action"] as const)
          expect(placeholders(o[field]), `${file} ${code}.${field}`).toEqual(placeholders(m[field]));
      }
    }
  });

  it("fills placeholders and leaves unknown ones visible", () => {
    const m = msg("error.key_invalid", { provider: "Groq" });
    expect(m.detail).toBe("Groq said the key is not valid. Nothing was stored.");
    expect(msg("error.key_invalid").detail).toContain("{provider}");
  });

  it("falls back to English for an unknown locale", () => {
    expect(msg("error.key_missing", {}, "xx").title).toBe((en["error.key_missing"] as Message).title);
  });

  it("has a message for every error the server can send", () => {
    const server = JSON.parse(
      readFileSync(path.resolve(__dirname, "../../../src/scrum_agent/messages/en.json"), "utf-8"),
    ) as Record<string, unknown>;
    for (const code of Object.keys(server).filter((k) => k.startsWith("error."))) expect(en, code).toHaveProperty([code]);
  });
});
