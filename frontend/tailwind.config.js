/** @type {import('tailwindcss').Config} */
export default { content: ["./index.html", "./src/**/*.{ts,tsx}", "../shared/components/src/**/*.{ts,tsx}"], theme: { extend: { colors: { canvas: "var(--canvas)", ink: "var(--ink)" } } }, plugins: [] };

