/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#101a22",
        panel: "#17242d",
        mint: "#8be0bd",
        paper: "#f2f4ef",
      },
    },
  },
  plugins: [],
};
