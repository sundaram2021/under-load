import { defineConfig } from "vite";
export default defineConfig({
  base: "./",
  server: { fs: { allow: [".", "../results"] } },
  build: { assetsInlineLimit: 0 },
});
