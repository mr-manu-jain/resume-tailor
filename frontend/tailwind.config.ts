import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
    "./lib/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Custom dark palette tuned for resume tailoring UI.
        ink: {
          50: "#f5f6fa",
          100: "#dadde6",
          200: "#aab1c2",
          300: "#7d8398",
          400: "#525a73",
          500: "#363c50",
          600: "#272c3d",
          700: "#1c2030",
          800: "#141826",
          900: "#0b0f1a",
        },
        accent: {
          400: "#7c93ff",
          500: "#5b75ff",
          600: "#3d59ee",
        },
        success: {
          400: "#34d399",
          500: "#10b981",
        },
        warning: {
          400: "#fbbf24",
          500: "#f59e0b",
        },
        danger: {
          400: "#f87171",
          500: "#ef4444",
        },
      },
      boxShadow: {
        glow: "0 0 0 1px rgba(124, 147, 255, 0.18), 0 8px 24px -8px rgba(124, 147, 255, 0.35)",
      },
      fontFamily: {
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
