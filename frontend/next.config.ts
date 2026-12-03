import type { NextConfig } from "next";
const config: NextConfig = {
  devIndicators: false,
  output: "export",
  trailingSlash: true,
  images: { unoptimized: true },
  ...(process.env.AEGISFS_PLAYWRIGHT === "1" ? { distDir: "node_modules/.cache/aegisfs-playwright-next" } : {}),
};
export default config;
