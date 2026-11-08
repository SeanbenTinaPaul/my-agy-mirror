/**
 * Entry point for downloading "ครุภัณฑ์วิทยาศาสตร์" (science equipment) spec PDFs.
 * Uses config from ./config_science.js
 */
const config = require("./config_science");
const { run } = require("./lib/downloader");

run(config).catch((err) => {
  console.error("Fatal error:", err);
  process.exit(1);
});
