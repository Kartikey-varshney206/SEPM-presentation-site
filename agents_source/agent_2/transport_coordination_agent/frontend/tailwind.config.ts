import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        canvas: "#F6F8FA",
        ink: "#141923",
        slatecopy: "#526075",
        steel: {
          DEFAULT: "#4F78BD",
          dark: "#3E63A3",
          soft: "#EBF1FA",
        },
        amberSignal: "#E5B324",
        metroPurple: "#7E3AF2",
        safeMint: "#169B6A",
      },
      fontFamily: {
        sans: ["var(--font-plus-jakarta)", "system-ui", "sans-serif"],
        mono: ["var(--font-jetbrains-mono)", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
