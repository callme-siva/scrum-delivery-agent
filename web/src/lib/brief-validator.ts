/**
 * Client-side brief validation and critic rules matching Python validate_brief.
 */

export const BANNED_PHRASES = [
  "root cause",
  "guaranteed",
  "will improve by",
  "100%",
  "proven",
  "definitely",
  "caused by",
];

export const BLAME_WORDS = [
  "lazy",
  "slacking",
  "incompetent",
  "underperform",
  "underperforming",
  "underperformer",
  "slacker",
  "to blame",
  "their fault",
  "careless",
];

const TICKET_PATTERN = /\b[A-Z]{2,6}-\d+\b/g;

function containsWord(text: string, phrase: string): boolean {
  if (phrase === "100%") {
    const p = /(?<![a-zA-Z0-9])100%(?![a-zA-Z0-9])/i;
    return p.test(text);
  }
  const escaped = phrase.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const p = new RegExp(`\\b${escaped}\\b`, "i");
  return p.test(text);
}

export interface TextValidationResult {
  valid: boolean;
  errors: string[];
}

export function validateBriefText(
  text: string,
  knownTickets: string[] = []
): TextValidationResult {
  const errors: string[] = [];
  const knownSet = new Set(knownTickets);

  // Check unknown ticket IDs in text
  const matches = text.match(TICKET_PATTERN) || [];
  for (const ticket of matches) {
    if (knownSet.size > 0 && !knownSet.has(ticket)) {
      errors.push(`Cites unknown ticket in text: ${ticket}`);
    }
  }

  // Check banned phrases
  for (const phrase of BANNED_PHRASES) {
    if (containsWord(text, phrase)) {
      errors.push(`Contains banned phrase: ${phrase}`);
    }
  }

  // Check blame words
  for (const word of BLAME_WORDS) {
    if (containsWord(text, word)) {
      errors.push(`Contains blame word: ${word}`);
    }
  }

  return {
    valid: errors.length === 0,
    errors,
  };
}
