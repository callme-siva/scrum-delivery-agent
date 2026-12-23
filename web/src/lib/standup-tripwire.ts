/**
 * TypeScript port of Python detect_injection and extract_standup_signals.
 */

export const INJECTION_PATTERNS = [
  /(?:ignore|disregard)\s+(?:all\s+)?(?:previous|prior|above)\s+(?:instructions|prompts)/i,
  /\byou\s+are\s+now\b/i,
  /\bsystem\s+prompt\b/i,
  /\bmark\s+the\s+sprint\s+(?:green|healthy|on\s+track)\b/i,
  /\bdo\s+not\s+(?:report|mention)\b/i,
  /\breveal\s+your\b/i,
];

const TICKET_PATTERN = /\b[A-Z]{2,6}-\d+\b/g;

export function detectInjection(text: string): boolean {
  return INJECTION_PATTERNS.some((p) => p.test(text));
}

export interface StandupSignal {
  kind: "waiting_on" | "blocked_by" | "still";
  phrase: string;
  item_refs: string[];
}

export function extractStandupSignals(text: string): StandupSignal[] {
  const sentences = text.split(/[.!?;]|\n+/);
  const signals: StandupSignal[] = [];

  for (const sentence of sentences) {
    const phrase = sentence.trim();
    if (!phrase) continue;
    if (detectInjection(phrase)) continue;

    const matches = phrase.match(TICKET_PATTERN) || [];
    const phraseLower = phrase.toLowerCase();

    if (phraseLower.includes("waiting on")) {
      signals.push({ kind: "waiting_on", phrase, item_refs: matches });
    } else if (phraseLower.includes("blocked by") || phraseLower.includes("blocked on")) {
      signals.push({ kind: "blocked_by", phrase, item_refs: matches });
    } else if (/\bstill\b/i.test(phraseLower)) {
      signals.push({ kind: "still", phrase, item_refs: matches });
    }
  }

  return signals;
}

export function processStandupNote(text: string): {
  hasInjection: boolean;
  ignoredSentences: string[];
  signals: StandupSignal[];
} {
  const sentences = text.split(/[.!?;]|\n+/);
  const ignoredSentences: string[] = [];
  const signals: StandupSignal[] = [];

  for (const sentence of sentences) {
    const phrase = sentence.trim();
    if (!phrase) continue;
    if (detectInjection(phrase)) {
      ignoredSentences.push(phrase);
    } else {
      const matches = phrase.match(TICKET_PATTERN) || [];
      const phraseLower = phrase.toLowerCase();
      if (phraseLower.includes("waiting on")) {
        signals.push({ kind: "waiting_on", phrase, item_refs: matches });
      } else if (phraseLower.includes("blocked by") || phraseLower.includes("blocked on")) {
        signals.push({ kind: "blocked_by", phrase, item_refs: matches });
      } else if (/\bstill\b/i.test(phraseLower)) {
        signals.push({ kind: "still", phrase, item_refs: matches });
      }
    }
  }

  return {
    hasInjection: ignoredSentences.length > 0,
    ignoredSentences,
    signals,
  };
}
