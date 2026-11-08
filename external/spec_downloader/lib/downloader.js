const axios = require("axios");
const cheerio = require("cheerio");
const fs = require("fs");
const path = require("path");

// ─── Helpers ──────────────────────────────────────────────────────────────────

/**
 * Sleep for the given number of milliseconds.
 */
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/**
 * Fetch HTML from a URL and return the response body string.
 */
async function fetchPage(url, timeoutMs) {
  const { data } = await axios.get(url, {
    timeout: timeoutMs,
    headers: {
      "User-Agent":
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
      Accept:
        "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    },
  });
  return data;
}

/**
 * Parse HTML and extract all PDF download links.
 * Returns an array of { name, url } objects (de-duplicated by URL).
 */
function extractPdfLinks(html, origin) {
  const $ = cheerio.load(html);
  const seen = new Set();
  const links = [];

  // Find all anchor tags whose href ends with .pdf (case-insensitive)
  $("a[href]").each((_, el) => {
    const href = $(el).attr("href");
    if (!href || !/\.pdf$/i.test(href)) return;

    // Resolve relative URLs
    const absoluteUrl = href.startsWith("http")
      ? href
      : `${origin}${href}`;

    // De-duplicate by URL
    if (seen.has(absoluteUrl)) return;
    seen.add(absoluteUrl);

    // Derive a filename from the URL path
    const fileName = path.basename(new URL(absoluteUrl).pathname);
    links.push({ name: fileName, url: absoluteUrl });
  });

  return links;
}

/**
 * Download a single file to the given directory.
 * Retries up to maxRetries on failure.
 */
async function downloadFile(fileUrl, destDir, fileName, timeoutMs, maxRetries) {
  const filePath = path.join(destDir, fileName);

  // Skip if already downloaded
  if (fs.existsSync(filePath)) {
    console.log(`  ⏭  Already exists: ${fileName}`);
    return { fileName, status: "skipped" };
  }

  for (let attempt = 1; attempt <= maxRetries; attempt++) {
    try {
      const response = await axios.get(fileUrl, {
        responseType: "arraybuffer",
        timeout: timeoutMs,
        headers: {
          "User-Agent":
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        },
      });

      fs.writeFileSync(filePath, response.data);
      console.log(`  ✅ Downloaded: ${fileName}`);
      return { fileName, status: "ok" };
    } catch (err) {
      const isLast = attempt === maxRetries;
      console.error(
        `  ❌ ${isLast ? "Failed" : "Retrying"} (${attempt}/${maxRetries}): ${fileName} — ${err.message}`
      );
      if (isLast) return { fileName, status: "failed", error: err.message };
      await sleep(1000 * attempt);
    }
  }
}

/**
 * Process a batch of download tasks with limited concurrency.
 */
async function downloadBatch(tasks, destDir, config) {
  const results = [];
  for (let i = 0; i < tasks.length; i += config.CONCURRENCY) {
    const chunk = tasks.slice(i, i + config.CONCURRENCY);
    const chunkResults = await Promise.all(
      chunk.map((t) =>
        downloadFile(t.url, destDir, t.name, config.REQUEST_TIMEOUT_MS, config.MAX_RETRIES)
      )
    );
    results.push(...chunkResults);

    // Polite delay between batches
    if (i + config.CONCURRENCY < tasks.length) {
      await sleep(config.BATCH_DELAY_MS);
    }
  }
  return results;
}

// ─── Public API ───────────────────────────────────────────────────────────────

/**
 * Scrape a single subdomain page and download all PDFs found.
 * @param {string} subdomain - The subdomain path segment (e.g. "spec-t")
 * @param {object} config    - Configuration object with BASE_URL, ORIGIN, DOWNLOAD_DIR, etc.
 * @returns {object} Summary { subdomain, total, ok, skipped, failed }
 */
async function processSubdomain(subdomain, config) {
  const pageUrl = `${config.BASE_URL}/${subdomain}`;
  console.log(`\n${"═".repeat(60)}`);
  console.log(`📂 Subdomain: ${subdomain}`);
  console.log(`🔗 URL: ${pageUrl}`);
  console.log(`${"═".repeat(60)}`);

  // Step 1: Fetch the page
  let html;
  try {
    html = await fetchPage(pageUrl, config.REQUEST_TIMEOUT_MS);
  } catch (err) {
    console.error(`  ❌ Failed to fetch page: ${err.message}`);
    return { subdomain, total: 0, ok: 0, skipped: 0, failed: 0, error: err.message };
  }

  // Step 2: Extract PDF links (de-duplicated)
  const pdfLinks = extractPdfLinks(html, config.ORIGIN);
  console.log(`  📄 Found ${pdfLinks.length} unique PDF(s)`);

  if (pdfLinks.length === 0) {
    return { subdomain, total: 0, ok: 0, skipped: 0, failed: 0 };
  }

  // Step 3: Ensure download directory exists
  const destDir = path.join(config.DOWNLOAD_DIR, subdomain);
  fs.mkdirSync(destDir, { recursive: true });

  // Step 4: Download all PDFs
  const results = await downloadBatch(pdfLinks, destDir, config);

  // Step 5: Summarize
  const ok = results.filter((r) => r.status === "ok").length;
  const skipped = results.filter((r) => r.status === "skipped").length;
  const failed = results.filter((r) => r.status === "failed").length;

  return { subdomain, total: pdfLinks.length, ok, skipped, failed };
}

/**
 * Run the full download pipeline for all subdomains in the config.
 * @param {object} config - Configuration object
 */
async function run(config) {
  console.log("🚀 Spec PDF Downloader");
  console.log(`📁 Download directory: ${config.DOWNLOAD_DIR}`);
  console.log(`🌐 Subdomains: ${config.SUBDOMAINS.join(", ")}`);

  const summaries = [];

  for (const subdomain of config.SUBDOMAINS) {
    const result = await processSubdomain(subdomain, config);
    summaries.push(result);
  }

  // Final report
  console.log(`\n${"═".repeat(60)}`);
  console.log("📊 DOWNLOAD SUMMARY");
  console.log(`${"═".repeat(60)}`);
  console.log(
    `${"Subdomain".padEnd(55)} ${"Total".padStart(6)} ${"OK".padStart(6)} ${"Skip".padStart(6)} ${"Fail".padStart(6)}`
  );
  console.log("-".repeat(85));

  let grandTotal = 0,
    grandOk = 0,
    grandSkip = 0,
    grandFail = 0;

  for (const s of summaries) {
    console.log(
      `${s.subdomain.padEnd(55)} ${String(s.total).padStart(6)} ${String(s.ok).padStart(6)} ${String(s.skipped).padStart(6)} ${String(s.failed).padStart(6)}`
    );
    grandTotal += s.total;
    grandOk += s.ok;
    grandSkip += s.skipped;
    grandFail += s.failed;
  }

  console.log("-".repeat(85));
  console.log(
    `${"TOTAL".padEnd(55)} ${String(grandTotal).padStart(6)} ${String(grandOk).padStart(6)} ${String(grandSkip).padStart(6)} ${String(grandFail).padStart(6)}`
  );
  console.log("");

  if (grandFail > 0) {
    console.log(
      "⚠️  Some downloads failed. Re-run to retry (already-downloaded files will be skipped)."
    );
  } else {
    console.log("✅ All done!");
  }
}

module.exports = { run, processSubdomain, extractPdfLinks, fetchPage };
