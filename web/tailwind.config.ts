import type { Config } from "tailwindcss";
import preset from "./shared/design-tokens/tailwind-preset.cjs";

const config: Config = {
  presets: [preset as Config],
  content: [
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
};

export default config;
