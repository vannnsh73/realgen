import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        primary: {
          DEFAULT: "#004541",
          container: "#115e59",
          fixed: "#abefe8",
          "fixed-dim": "#8fd3cc",
        },
        "on-primary": {
          DEFAULT: "#ffffff",
          container: "#91d5ce",
          fixed: "#00201e",
          "fixed-variant": "#00504b",
        },
        secondary: {
          DEFAULT: "#855300",
          container: "#fea619",
          fixed: "#ffddb8",
          "fixed-dim": "#ffb95f",
        },
        "on-secondary": {
          DEFAULT: "#ffffff",
          container: "#684000",
          fixed: "#2a1700",
          "fixed-variant": "#653e00",
        },
        tertiary: {
          DEFAULT: "#353d52",
          container: "#4c546a",
          fixed: "#dae2fd",
          "fixed-dim": "#bec6e0",
        },
        "on-tertiary": {
          DEFAULT: "#ffffff",
          container: "#c1c8e2",
          fixed: "#131b2e",
          "fixed-variant": "#3f465c",
        },
        surface: {
          DEFAULT: "#f8f9ff",
          dim: "#cbdbf5",
          bright: "#f8f9ff",
          tint: "#216963",
          variant: "#d3e4fe",
          "container-lowest": "#ffffff",
          "container-low": "#eff4ff",
          container: "#e5eeff",
          "container-high": "#dce9ff",
          "container-highest": "#d3e4fe",
        },
        "on-surface": {
          DEFAULT: "#0b1c30",
          variant: "#3f4947",
        },
        outline: {
          DEFAULT: "#6f7977",
          variant: "#bec9c7",
        },
        error: {
          DEFAULT: "#ba1a1a",
          container: "#ffdad6",
        },
        "on-error": {
          DEFAULT: "#ffffff",
          container: "#93000a",
        },
        background: "#f8f9ff",
        "on-background": "#0b1c30",
      },
      borderRadius: {
        DEFAULT: "0.5rem",
        sm: "0.25rem",
        md: "0.75rem",
        lg: "1rem",
        xl: "1.5rem",
        full: "9999px",
      },
      fontFamily: {
        sans: ["'Hanken Grotesk'", "sans-serif"],
        headline: ["'Manrope'", "sans-serif"],
        body: ["'Hanken Grotesk'", "sans-serif"],
      },
      spacing: {
        "space-xs": "0.25rem",
        "space-sm": "0.5rem",
        "space-md": "1rem",
        "space-lg": "1.5rem",
        "space-xl": "2rem",
        "gutter-desktop": "1.5rem",
        "margin-desktop": "2rem",
      },
    },
  },
  plugins: [],
};

export default config;
