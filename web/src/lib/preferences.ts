// UI preferences (theme + text size). Stored in localStorage: UI preferences only, never data or keys.

export type Theme = "light" | "dark" | "system";
export type TextSize = "sm" | "md" | "lg";

export const THEME_KEY = "theme";
export const TEXT_SIZE_KEY = "text-size";
export const THEMES: readonly Theme[] = ["light", "dark", "system"];
export const TEXT_SIZES: readonly TextSize[] = ["sm", "md", "lg"];

export function parseTheme(value: string | null | undefined): Theme {
  return THEMES.includes(value as Theme) ? (value as Theme) : "system";
}

export function parseTextSize(value: string | null | undefined): TextSize {
  return TEXT_SIZES.includes(value as TextSize) ? (value as TextSize) : "md";
}

export function resolveTheme(theme: Theme, prefersDark: boolean): "light" | "dark" {
  if (theme === "system") return prefersDark ? "dark" : "light";
  return theme;
}

function prefersDark(): boolean {
  return typeof window !== "undefined" && window.matchMedia("(prefers-color-scheme: dark)").matches;
}

export function applyTheme(theme: Theme, root: HTMLElement = document.documentElement): void {
  const resolved = resolveTheme(theme, prefersDark());
  root.dataset.themeSwitching = "";
  root.classList.toggle("dark", resolved === "dark");
  root.dataset.theme = theme;
  // Re-enable transitions after the new colours have painted.
  if (typeof window !== "undefined" && typeof window.requestAnimationFrame === "function") {
    window.requestAnimationFrame(() => window.requestAnimationFrame(() => delete root.dataset.themeSwitching));
  } else {
    delete root.dataset.themeSwitching;
  }
}

export function applyTextSize(size: TextSize, root: HTMLElement = document.documentElement): void {
  root.dataset.textSize = size;
}

export function readPreference(key: string): string | null {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

export function writePreference(key: string, value: string): void {
  try {
    window.localStorage.setItem(key, value);
  } catch {
    // Storage blocked (private mode): the choice still applies for this visit.
  }
}

/**
 * Runs in <head> before first paint so the page never flashes the wrong theme or size.
 * Kept dependency-free on purpose; mirrors parseTheme / parseTextSize / resolveTheme above.
 */
export const PREFERENCES_BOOT_SCRIPT = `(function(){try{var d=document.documentElement;var t=localStorage.getItem("${THEME_KEY}");if(t!=="light"&&t!=="dark")t="system";var dark=t==="dark"||(t==="system"&&window.matchMedia("(prefers-color-scheme: dark)").matches);d.classList.toggle("dark",dark);d.dataset.theme=t;var s=localStorage.getItem("${TEXT_SIZE_KEY}");d.dataset.textSize=(s==="sm"||s==="lg")?s:"md";}catch(e){}})();`;
