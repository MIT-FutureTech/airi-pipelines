import preact from "@preact/preset-vite";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [preact()],
  build: {
    copyPublicDir: false,
    lib: {
      entry: "src/main.tsx",
      formats: ["iife"],
      name: "riskRepositoryLandingPage",
      fileName: () => "landing-page.js",
      cssFileName: "landing-page",
    },
  },
});
