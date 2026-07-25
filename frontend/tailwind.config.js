/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: {
          DEFAULT: "#0f2540",
          light: "#1c3a5e",
          deep: "#0a1a2f",
        },
        amber: { accent: "#e8a33d" },
        duty: {
          off: "#94a3b8",
          sleeper: "#6366f1",
          driving: "#0ea5e9",
          onduty: "#e8a33d",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
      },
    },
  },
  plugins: [],
};
