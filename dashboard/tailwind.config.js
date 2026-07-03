/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        navy: {
          DEFAULT: "#0D1B2A",
          panel: "#132238",
          light: "#1B2F4A",
        },
        gold: {
          DEFAULT: "#C9A227",
          bright: "#E3C563",
          dim: "#8A6F1E",
        },
      },
      fontFamily: {
        display: ["'Cormorant Garamond'", "serif"],
        mono: ["'IBM Plex Mono'", "monospace"],
        body: ["Inter", "sans-serif"],
      },
    },
  },
  plugins: [],
};
