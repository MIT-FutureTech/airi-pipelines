import preact from "@preact/preset-vite";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [preact()],
  build: {
    outDir: "dist/share",
    copyPublicDir: false,
    lib: {
      entry: "src/mockups/main.tsx",
      formats: ["iife"],
      name: "landingPageMockups",
      fileName: () => "mockups.js",
      cssFileName: "mockups",
    },
  },
});
