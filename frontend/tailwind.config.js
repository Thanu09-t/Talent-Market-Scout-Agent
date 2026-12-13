/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: {
          950: "#0A1628",
          900: "#0F2038",
          800: "#162C4E",
          700: "#243F66",
          600: "#3B5984",
        },
        accent: {
          600: "#1D4ED8",
          500: "#2563EB",
          400: "#3B82F6",
          100: "#DBEAFE",
          50: "#EFF6FF",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "BlinkMacSystemFont", "Segoe UI", "Roboto", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
    },
  },
  plugins: [],
};
