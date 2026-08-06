import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
<<<<<<< HEAD
    host: '0.0.0.0',
    port: 3000,
=======
    port: 5173,
>>>>>>> ba52db59a9e373c8edb5144296e6009ce3343566
  },
});
