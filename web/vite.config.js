import { defineConfig } from "vite";
import { swSurumu } from "./surum_eklentisi.js";

export default defineConfig({
  base: "./",
  plugins: [swSurumu()],
  test: {
    environment: "jsdom",
    include: ["tests/**/*.test.js"],
  },
});
