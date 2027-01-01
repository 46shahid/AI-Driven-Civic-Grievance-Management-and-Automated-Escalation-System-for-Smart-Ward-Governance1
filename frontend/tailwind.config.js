/** Colours are CSS variables (src/index.css), so light and dark share one set of class names. */
const v = (name) => `rgb(var(--${name}) / <alpha-value>)`;

/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: { sans: ['"Inter Variable"', "Inter", "system-ui", "sans-serif"] },
      colors: {
        canvas: v("canvas"), surface: v("surface"), raised: v("raised"), line: v("line"),
        ink: v("ink"), muted: v("muted"), brand: v("brand"), solid: v("solid"), navy: v("navy"),
        good: v("good"), warn: v("warn"), bad: v("bad"), info: v("info"),
      },
      boxShadow: {
        card: "0 1px 2px rgb(13 18 48 / 0.04), 0 4px 16px -8px rgb(13 18 48 / 0.08)",
        pop: "0 12px 40px -12px rgb(13 18 48 / 0.35)",
      },
      keyframes: { rise: { from: { opacity: 0, transform: "translateY(6px)" }, to: { opacity: 1, transform: "none" } } },
      animation: { rise: "rise .28s ease-out both" },
    },
  },
  plugins: [],
};
