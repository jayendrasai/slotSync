/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        civic: {
          50: '#f0f5fa',
          100: '#dce7f3',
          200: '#bfd3e8',
          500: '#1d4f7a',
          600: '#153d61',
          700: '#0f2942',
          800: '#0a1d30',
          900: '#061320',
        },
        saffron: {
          50: '#fffbeb',
          100: '#fef3c7',
          500: '#d97706',
          600: '#b45309',
        },
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', 'Inter', 'system-ui', '-apple-system', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
