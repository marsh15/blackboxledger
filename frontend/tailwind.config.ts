import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#0A0A0C",
        line: "#1E1E2A",
        panel: "#111116",
        mint: "#00F5A0",
        coral: "#FF4D6D",
        cyan: "#4D9EFF"
      }
    }
  },
  plugins: []
};

export default config;
