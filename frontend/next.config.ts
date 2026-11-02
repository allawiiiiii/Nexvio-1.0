import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Bygger en fristående server som körs i Docker i produktion
  output: "standalone",
};

export default nextConfig;
