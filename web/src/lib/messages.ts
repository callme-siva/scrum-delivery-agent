import en from "@/messages/en.json";

/**
 * One catalog for every user-facing message (errors, warnings, empty states, toasts).
 * Components call msg(code, vars); wording lives only in src/messages/<locale>.json.
 * Add a language by adding a file with the same keys and placeholders and registering it below.
 */
export type Message = { title: string; detail: string; action: string };
type Catalog = Record<string, Message | Record<string, string>>;

export type MessageCode = Exclude<keyof typeof en, "_meta">;

const CATALOGS: Record<string, Catalog> = { en };

export const DEFAULT_LOCALE = "en";

function fill(text: string, vars: Record<string, string | number>): string {
  return text.replace(/\{(\w+)\}/g, (match, name: string) => (name in vars ? String(vars[name]) : match));
}

export function msg(
  code: MessageCode,
  vars: Record<string, string | number> = {},
  locale: string = DEFAULT_LOCALE,
): Message & { code: MessageCode } {
  const catalog: Catalog = CATALOGS[locale] ?? en;
  const entry = (catalog[code] ?? en[code] ?? en["error.unknown"]) as Message;
  return {
    code,
    title: fill(entry.title, vars),
    detail: fill(entry.detail, vars),
    action: fill(entry.action, vars),
  };
}

export function placeholders(text: string): string[] {
  return [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1] ?? "").sort();
}

export const catalogs = CATALOGS;
