/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        bg: {
          primary: "var(--bg-primary)",
          sidebar: "var(--bg-sidebar)",
          card: "var(--bg-card)",
          secondary: "var(--bg-secondary)",
        },
        brand: {
          purple: "#8B5CF6",
          blue: "#6366F1",
          cyan: "#22D3EE",
        },
        semantic: {
          success: "#34D399",
          warning: "#F59E0B",
          danger: "#F87171",
        },
        text: {
          primary: "var(--text-primary)",
          secondary: "var(--text-secondary)",
        },
        border: {
          subtle: "var(--border-subtle)",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
        heading: ["Manrope", "Inter", "system-ui", "sans-serif"],
      },
      boxShadow: {
        card: "0 8px 30px rgba(0, 0, 0, 0.35)",
        glow: "0 0 24px rgba(139, 92, 246, 0.22)",
      },
    },
  },
  plugins: [],
};
