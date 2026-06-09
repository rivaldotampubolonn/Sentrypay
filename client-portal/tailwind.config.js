export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        nexus: {
          50: "#f8fafc",
          200: "#bae6fd",
          500: "#0ea5e9",
          700: "#0369a1",
          900: "#082f49"
        },
        alert: {
          500: "#dc2626",
          700: "#991b1b"
        }
      },
      fontFamily: {
        heading: ["Poppins", "sans-serif"],
        body: ["Manrope", "sans-serif"]
      },
      keyframes: {
        pulseSoft: {
          "0%, 100%": { opacity: "1" },
          "50%": { opacity: "0.65" }
        }
      },
      animation: {
        pulseSoft: "pulseSoft 2.2s ease-in-out infinite"
      }
    }
  },
  plugins: []
};
