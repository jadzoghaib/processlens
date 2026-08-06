import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

// base matches the GitHub Pages project path
export default defineConfig({
  base: '/processlens/',
  plugins: [react(), tailwindcss()],
  build: {
    rollupOptions: {
      // Split the heavy vendors out of the app chunk: they change far less often
      // than app code, so a rebuild no longer invalidates ~700 kB of otherwise
      // cacheable JS. Matched on resolved module path rather than bare specifier
      // — the object form misses `react/jsx-runtime` and emits an empty chunk.
      output: {
        manualChunks(id: string) {
          if (!id.includes('node_modules')) return;
          if (/node_modules[\\/](recharts|d3-|internmap|victory-)/.test(id)) return 'charts';
          if (/node_modules[\\/](framer-motion|motion-dom|motion-utils)/.test(id)) return 'motion';
          if (/node_modules[\\/](react|react-dom|scheduler)[\\/]/.test(id)) return 'react';
        },
      },
    },
  },
});
