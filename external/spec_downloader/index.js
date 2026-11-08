/**
 * Entry point for downloading "วัสดุวิทยาศาสตร์" (material) spec PDFs.
 * Uses config from ./config.js
 */
const config = require("./config");
const { run } = require("./lib/downloader");

run(config).catch((err) => {
  console.error("Fatal error:", err);
  process.exit(1);
});
