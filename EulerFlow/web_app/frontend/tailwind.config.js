/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        euler: {
          ink: '#27231f',
          graphite: '#3b3731',
          paper: '#f7f3ec',
          vellum: '#eee8dc',
          mist: '#d8d0c4',
          sage: '#6e8378',
          copper: '#c66a42',
          amber: '#d9c7a7',
          blue: '#405b68',
        },
      },
      fontFamily: {
        sans: [
          'Inter',
          'ui-sans-serif',
          'system-ui',
          '-apple-system',
          'BlinkMacSystemFont',
          'Segoe UI',
          'sans-serif',
        ],
        serif: [
          'Georgia',
          'Cambria',
          'Times New Roman',
          'serif',
        ],
      },
      boxShadow: {
        euler: '0 24px 70px rgba(39, 35, 31, 0.12)',
        soft: '0 10px 30px rgba(39, 35, 31, 0.08)',
      },
    },
  },
  plugins: [],
}
