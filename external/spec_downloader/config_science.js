/**
 * Configuration for the "ครุภัณฑ์วิทยาศาสตร์" (science equipment) spec PDF downloader.
 * Edit these values to control behavior.
 */

module.exports = {
  // Base URL for the subdomain pages
  BASE_URL:
    "https://qcontrol.dld.go.th/index.php/th/dawnhold/spekh/spekh-khruphanth-withyasastr",

  // Origin for resolving relative PDF hrefs
  ORIGIN: "https://qcontrol.dld.go.th",

  // Local directory where downloaded PDFs will be stored.
  // A subfolder per subdomain will be created automatically.
  DOWNLOAD_DIR: "E:\\side_projects\\spec_downloader\\downloads_science",

  // List of subdomains to scrape.
  // Each entry is the last path segment.
  SUBDOMAINS: [
    "spec-khruphanth-withyasastr-pii-2570",
    "spec-khruphanth-withyasastr-pi-2569",
    // Add more subdomains here as needed
  ],

  // Concurrency: how many PDFs to download in parallel per subdomain
  CONCURRENCY: 3,

  // Delay (ms) between batches to avoid hammering the server
  BATCH_DELAY_MS: 500,

  // HTTP request timeout (ms)
  REQUEST_TIMEOUT_MS: 30000,

  // Retry count for failed downloads
  MAX_RETRIES: 3,
};
