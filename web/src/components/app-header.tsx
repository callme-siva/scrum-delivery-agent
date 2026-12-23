"use client";

import * as React from "react";
import { HelpCircle, KeyRound, Laptop, Moon, Sun } from "lucide-react";
import { cn } from "@/lib/utils";
import {
  applyTextSize,
  applyTheme,
  parseTextSize,
  parseTheme,
  readPreference,
  TEXT_SIZE_KEY,
  THEME_KEY,
  writePreference,
  type TextSize,
  type Theme,
} from "@/lib/preferences";

export type KeyStatus = "none" | "live" | "error";

interface AppHeaderProps {
  /** App name, shown next to the logo. Rendered as the page <h1> unless titleAs="p" (when the page has its own h1). */
  title: string;
  titleAs?: "h1" | "p";
  /** Optional one-line subtitle, hidden below 640 px. */
  subtitle?: string;
  /** Logo element (icon or SVG). Decorative: give the title the meaning. */
  logo?: React.ReactNode;
  /** Opens the Help panel. Also triggered by the `?` key outside text fields. */
  onHelp: () => void;
  /** AI apps only: key status and the handler that opens key entry. */
  keyStatus?: KeyStatus;
  onKeyClick?: () => void;
  /** App-specific controls (scenario select, mode toggle) rendered before the baseline controls. */
  children?: React.ReactNode;
}

const THEME_OPTIONS: { value: Theme; label: string; Icon: typeof Sun }[] = [
  { value: "light", label: "Light theme", Icon: Sun },
  { value: "dark", label: "Dark theme", Icon: Moon },
  { value: "system", label: "System theme", Icon: Laptop },
];

const SIZE_OPTIONS: { value: TextSize; text: string; label: string }[] = [
  { value: "sm", text: "A−", label: "A− Smaller text" },
  { value: "md", text: "A", label: "A Default text size" },
  { value: "lg", text: "A+", label: "A+ Larger text" },
];

const KEY_LABEL: Record<KeyStatus, string> = {
  none: "No API key (offline demo)",
  live: "API key added (live mode)",
  error: "API key problem",
};

// Status is carried by text and shape, not colour alone.
const KEY_DOT: Record<KeyStatus, string> = {
  none: "border border-muted-foreground bg-transparent",
  live: "bg-success",
  error: "bg-critical",
};

function isTypingTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  return target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName);
}

/**
 * Header: theme (Light/Dark/System), text size (A−/A/A+),
 * API key status (AI apps), Help with `?` shortcut. Opaque; sticky from 640 px up (on phones the wrapped header would eat a fifth of the screen).
 */
export function AppHeader({ title, titleAs = "h1", subtitle, logo, onHelp, keyStatus, onKeyClick, children }: AppHeaderProps) {
  const [theme, setTheme] = React.useState<Theme>("system");
  const [textSize, setTextSize] = React.useState<TextSize>("md");

  // The boot script already applied the stored values before paint; sync React state to them.
  React.useEffect(() => {
    setTheme(parseTheme(readPreference(THEME_KEY)));
    setTextSize(parseTextSize(readPreference(TEXT_SIZE_KEY)));
  }, []);

  // "System" follows the OS live, not only at load.
  React.useEffect(() => {
    if (theme !== "system") return;
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const onChange = () => applyTheme("system");
    media.addEventListener("change", onChange);
    return () => media.removeEventListener("change", onChange);
  }, [theme]);

  React.useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "?" && !event.metaKey && !event.ctrlKey && !isTypingTarget(event.target)) {
        event.preventDefault();
        onHelp();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onHelp]);

  const chooseTheme = (value: Theme) => {
    setTheme(value);
    applyTheme(value);
    writePreference(THEME_KEY, value);
  };

  const chooseSize = (value: TextSize) => {
    setTextSize(value);
    applyTextSize(value);
    writePreference(TEXT_SIZE_KEY, value);
  };

  return (
    <header className="relative z-20 border-b border-border bg-surface sm:sticky sm:top-0" data-testid="app-header">
      <div className="mx-auto flex max-w-[1720px] flex-wrap items-center gap-x-4 gap-y-2 px-4 py-2.5">
        <div className="flex min-w-0 flex-1 items-center gap-3">
          {logo && (
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary text-primary-foreground" aria-hidden="true">
              {logo}
            </span>
          )}
          <div className="min-w-0">
            {React.createElement(
              titleAs,
              { className: "truncate font-display text-base font-bold leading-tight text-foreground" },
              title,
            )}
            {subtitle && <p className="hidden truncate text-sm text-muted-foreground sm:block">{subtitle}</p>}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {children}

          <div role="group" aria-label="Theme" className="flex rounded-md border border-border p-0.5">
            {THEME_OPTIONS.map(({ value, label, Icon }) => (
              <button
                key={value}
                type="button"
                aria-label={label}
                title={label}
                aria-pressed={theme === value}
                data-testid={`theme-${value}`}
                onClick={() => chooseTheme(value)}
                className={cn(
                  "flex h-8 w-8 items-center justify-center rounded text-muted-foreground transition-colors hover:bg-surface-hover hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  theme === value && "bg-primary text-primary-foreground hover:bg-primary hover:text-primary-foreground",
                )}
              >
                <Icon className="h-4 w-4" aria-hidden="true" />
              </button>
            ))}
          </div>

          <div role="group" aria-label="Text size" className="flex rounded-md border border-border p-0.5">
            {SIZE_OPTIONS.map(({ value, text, label }) => (
              <button
                key={value}
                type="button"
                aria-label={label}
                title={label}
                aria-pressed={textSize === value}
                data-testid={`text-size-${value}`}
                onClick={() => chooseSize(value)}
                className={cn(
                  "flex h-8 min-w-8 items-center justify-center rounded px-1.5 text-sm font-semibold text-muted-foreground transition-colors hover:bg-surface-hover hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  textSize === value && "bg-primary text-primary-foreground hover:bg-primary hover:text-primary-foreground",
                )}
              >
                {text}
              </button>
            ))}
          </div>

          {keyStatus && onKeyClick && (
            <button
              type="button"
              onClick={onKeyClick}
              data-testid="api-key-button"
              data-key-status={keyStatus}
              aria-label={KEY_LABEL[keyStatus]}
              title={KEY_LABEL[keyStatus]}
              className="flex h-9 items-center gap-2 rounded-md border border-border px-2.5 text-sm text-foreground transition-colors hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <KeyRound className="h-4 w-4" aria-hidden="true" />
              <span className={cn("h-2.5 w-2.5 rounded-full", KEY_DOT[keyStatus])} aria-hidden="true" />
              <span className="hidden md:inline">{keyStatus === "live" ? "Live" : keyStatus === "error" ? "Key error" : "Offline"}</span>
            </button>
          )}

          <button
            type="button"
            onClick={onHelp}
            data-testid="help-button"
            aria-label="Help (press ?)"
            title="Help (press ?)"
            aria-keyshortcuts="?"
            className="flex h-9 w-9 items-center justify-center rounded-md border border-border text-foreground transition-colors hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <HelpCircle className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      </div>
    </header>
  );
}
