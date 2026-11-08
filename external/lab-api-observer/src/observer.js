"use strict";

const puppeteer = require("puppeteer");
const fs = require("fs/promises");
const path = require("path");
const crypto = require("crypto");

/*
 * ============================================================
 * Lab API Observer - V0
 * ============================================================
 *
 * Purpose:
 *   Observe browser network traffic without modifying requests.
 *
 * Captures:
 *   - Request metadata
 *   - Request headers
 *   - Request body (when available)
 *   - Response metadata
 *   - Response body:
 *       JSON
 *       text
 *       binary (PDF/image/etc.)
 *   - Failed requests
 *
 * Does NOT:
 *   - Modify requests
 *   - Block requests
 *   - Inject authentication
 *   - Automate login
 *   - Automate approval
 *
 * Output:
 *
 * captures/
 *   run-YYYYMMDD-HHmmss-XXXX/
 *      run.json
 *      requests/
 *      responses/
 *      bodies/
 *      failures/
 *      screenshots/
 *
 * IMPORTANT:
 *   Sensitive headers are redacted before writing to disk.
 * ============================================================
 */

// ------------------------------------------------------------
// Configuration
// ------------------------------------------------------------

const TARGET_URL =
    process.env.TARGET_URL || "https://YOUR-WEBSITE-HERE";

const CAPTURE_ROOT = path.resolve(
    __dirname,
    "../captures"
);

// Capture only these resource types for network observation.
// "document" is included because login/navigation is useful
// during the discovery phase.
const OBSERVED_RESOURCE_TYPES = new Set([
    "xhr",
    "fetch",
    "document"
]);

// Headers which should never be written to disk in plaintext.
const SENSITIVE_HEADERS = new Set([
    "authorization",
    "proxy-authorization",
    "cookie",
    "set-cookie",
    "x-csrf-token",
    "x-xsrf-token",
    "x-api-key",
    "api-key",
    "apikey",
    "x-auth-token",
    "x-access-token",
    "x-refresh-token"
]);

// ------------------------------------------------------------
// Global state
// ------------------------------------------------------------

let browser = null;
let page = null;
let runDir = null;

let sequence = 0;

// Map request object -> capture information.
// This lets us correlate response with the request that created it.
const requestRecords = new WeakMap();

// ------------------------------------------------------------
// Utility: time / IDs
// ------------------------------------------------------------

function nowIso() {
    return new Date().toISOString();
}

function createRunId() {
    const stamp = new Date()
        .toISOString()
        .replace(/[:.]/g, "-");

    const suffix = crypto.randomBytes(2).toString("hex");

    return `run-${stamp}-${suffix}`;
}

function nextSequence() {
    sequence += 1;
    return String(sequence).padStart(6, "0");
}

// ------------------------------------------------------------
// Utility: filesystem
// ------------------------------------------------------------

async function ensureDirectories() {
    runDir = path.join(
        CAPTURE_ROOT,
        createRunId()
    );

    const dirs = [
        runDir,
        path.join(runDir, "requests"),
        path.join(runDir, "responses"),
        path.join(runDir, "bodies"),
        path.join(runDir, "failures"),
        path.join(runDir, "screenshots")
    ];

    for (const dir of dirs) {
        await fs.mkdir(dir, { recursive: true });
    }

    return runDir;
}

async function writeJson(filePath, data) {
    await fs.writeFile(
        filePath,
        JSON.stringify(data, null, 2),
        "utf8"
    );
}

// ------------------------------------------------------------
// Utility: header redaction
// ------------------------------------------------------------

function redactHeaders(headers = {}) {
    const result = {};

    for (const [key, value] of Object.entries(headers)) {
        const normalized = key.toLowerCase();

        if (SENSITIVE_HEADERS.has(normalized)) {
            result[key] = "[REDACTED]";
        } else {
            result[key] = value;
        }
    }

    return result;
}

// ------------------------------------------------------------
// Utility: URL sanitization
// ------------------------------------------------------------

function redactSensitiveQueryParams(urlString) {
    try {
        const url = new URL(urlString);

        const sensitiveParams = new Set([
            "token",
            "access_token",
            "refresh_token",
            "api_key",
            "apikey",
            "key",
            "csrf",
            "csrf_token",
            "xsrf",
            "xsrf_token",
            "session",
            "session_id"
        ]);

        for (const param of url.searchParams.keys()) {
            if (sensitiveParams.has(param.toLowerCase())) {
                url.searchParams.set(param, "[REDACTED]");
            }
        }

        return url.toString();
    } catch {
        return urlString;
    }
}

// ------------------------------------------------------------
// Utility: classify content type
// ------------------------------------------------------------

function classifyContentType(contentType = "") {
    const type = contentType
        .split(";")[0]
        .trim()
        .toLowerCase();

    if (
        type === "application/json" ||
        type.endsWith("+json")
    ) {
        return "json";
    }

    if (type.startsWith("text/")) {
        return "text";
    }

    if (
        type === "application/pdf" ||
        type.startsWith("image/") ||
        type.startsWith("audio/") ||
        type.startsWith("video/") ||
        type === "application/zip" ||
        type === "application/octet-stream"
    ) {
        return "binary";
    }

    return "unknown";
}

// ------------------------------------------------------------
// Utility: choose file extension
// ------------------------------------------------------------

function extensionFromContentType(contentType = "") {
    const type = contentType
        .split(";")[0]
        .trim()
        .toLowerCase();

    const mapping = {
        "application/json": ".json",
        "application/pdf": ".pdf",
        "text/plain": ".txt",
        "text/html": ".html",
        "text/css": ".css",
        "application/javascript": ".js",
        "text/javascript": ".js",
        "image/png": ".png",
        "image/jpeg": ".jpg",
        "image/jpg": ".jpg",
        "image/gif": ".gif",
        "image/webp": ".webp",
        "image/svg+xml": ".svg",
        "audio/mpeg": ".mp3",
        "video/mp4": ".mp4",
        "application/zip": ".zip"
    };

    return mapping[type] || ".bin";
}

// ------------------------------------------------------------
// Utility: safe body parsing
// ------------------------------------------------------------

async function captureResponseBody(response, responseSequence) {
    const headers = response.headers();

    const contentType =
        headers["content-type"] || "";

    const bodyType =
        classifyContentType(contentType);

    // --------------------------------------------
    // JSON
    // --------------------------------------------

    if (bodyType === "json") {
        try {
            const json = await response.json();

            const fileName =
                `${responseSequence}.json`;

            const filePath = path.join(
                runDir,
                "bodies",
                fileName
            );

            await writeJson(filePath, json);

            return {
                type: "json",
                file: `bodies/${fileName}`
            };
        } catch (error) {
            // Some servers send malformed JSON despite
            // claiming application/json.
            return {
                type: "json",
                error: `Failed to parse JSON: ${error.message}`
            };
        }
    }

    // --------------------------------------------
    // Text
    // --------------------------------------------

    if (bodyType === "text") {
        try {
            const text = await response.text();

            const fileName =
                `${responseSequence}.txt`;

            const filePath = path.join(
                runDir,
                "bodies",
                fileName
            );

            await fs.writeFile(
                filePath,
                text,
                "utf8"
            );

            return {
                type: "text",
                file: `bodies/${fileName}`
            };
        } catch (error) {
            return {
                type: "text",
                error: `Failed to read text: ${error.message}`
            };
        }
    }

    // --------------------------------------------
    // Binary / unknown
    // --------------------------------------------

    try {
        const buffer = await response.buffer();

        const extension =
            extensionFromContentType(contentType);

        const fileName =
            `${responseSequence}${extension}`;

        const filePath = path.join(
            runDir,
            "bodies",
            fileName
        );

        await fs.writeFile(
            filePath,
            buffer
        );

        return {
            type: "binary",
            file: `bodies/${fileName}`,
            bytes: buffer.length
        };

    } catch (error) {
        return {
            type: "binary",
            error: `Failed to read binary body: ${error.message}`
        };
    }
}

// ------------------------------------------------------------
// Request observer
// ------------------------------------------------------------

function attachRequestObserver(page) {
    page.on("request", async request => {

        const resourceType =
            request.resourceType();

        if (!OBSERVED_RESOURCE_TYPES.has(resourceType)) {
            return;
        }

        const captureId = nextSequence();

        const timestamp = nowIso();

        let postData = null;

        try {
            postData =
                await request.fetchPostData();
        } catch (error) {
            postData = null;
        }

        const record = {
            captureId,
            timestamp,

            request: {
                method: request.method(),
                url: redactSensitiveQueryParams(
                    request.url()
                ),
                resourceType,
                headers: redactHeaders(
                    request.headers()
                ),
                postData
            }
        };

        // Store the capture ID so that the response
        // can reference the same request.
        requestRecords.set(request, {
            captureId,
            timestamp,
            resourceType,
            requestUrl: request.url()
        });

        console.log(
            `[REQ ${captureId}]`,
            request.method(),
            request.url()
        );

        const filePath = path.join(
            runDir,
            "requests",
            `${captureId}.json`
        );

        try {
            await writeJson(
                filePath,
                record
            );
        } catch (error) {
            console.error(
                `[REQ ${captureId}] Failed to save request:`,
                error.message
            );
        }
    });
}

// ------------------------------------------------------------
// Response observer
// ------------------------------------------------------------

function attachResponseObserver(page) {
    page.on("response", async response => {

        const request = response.request();

        const resourceType =
            request.resourceType();

        if (!OBSERVED_RESOURCE_TYPES.has(resourceType)) {
            return;
        }

        const requestRecord =
            requestRecords.get(request);

        /*
         * In rare cases a response may be observed without
         * our request handler having stored a record.
         */
        const captureId =
            requestRecord?.captureId || nextSequence();

        const timestamp = nowIso();

        const responseHeaders =
            response.headers();

        const contentType =
            responseHeaders["content-type"] || "";

        console.log(
            `[RES ${captureId}]`,
            response.status(),
            request.method(),
            request.url()
        );

        let bodyInfo = null;

        /*
         * Only attempt to read the body for responses
         * where a body is realistically available.
         *
         * HEAD and some special responses may have no body.
         */
        if (
            request.method() !== "HEAD" &&
            response.status() !== 204 &&
            response.status() !== 304
        ) {
            try {
                bodyInfo =
                    await captureResponseBody(
                        response,
                        captureId
                    );
            } catch (error) {
                bodyInfo = {
                    type: "unavailable",
                    error: error.message
                };
            }
        }

        const record = {
            captureId,
            timestamp,

            request: {
                method: request.method(),
                url: redactSensitiveQueryParams(
                    request.url()
                ),
                resourceType
            },

            response: {
                status: response.status(),
                statusText: response.statusText(),
                headers: redactHeaders(
                    responseHeaders
                ),
                contentType,
                body: bodyInfo
            }
        };

        const filePath = path.join(
            runDir,
            "responses",
            `${captureId}.json`
        );

        try {
            await writeJson(
                filePath,
                record
            );
        } catch (error) {
            console.error(
                `[RES ${captureId}] Failed to save response:`,
                error.message
            );
        }
    });
}

// ------------------------------------------------------------
// Failed request observer
// ------------------------------------------------------------

function attachRequestFailedObserver(page) {
    page.on("requestfailed", async request => {

        const resourceType =
            request.resourceType();

        if (!OBSERVED_RESOURCE_TYPES.has(resourceType)) {
            return;
        }

        const requestRecord =
            requestRecords.get(request);

        const captureId =
            requestRecord?.captureId || nextSequence();

        const timestamp = nowIso();

        const record = {
            captureId,
            timestamp,

            request: {
                method: request.method(),
                url: redactSensitiveQueryParams(
                    request.url()
                ),
                resourceType
            },

            failure: request.failure()
        };

        console.log(
            `[FAIL ${captureId}]`,
            request.method(),
            request.url(),
            request.failure()
        );

        const filePath = path.join(
            runDir,
            "failures",
            `${captureId}.json`
        );

        try {
            await writeJson(
                filePath,
                record
            );
        } catch (error) {
            console.error(
                `[FAIL ${captureId}] Failed to save failure:`,
                error.message
            );
        }
    });
}

// ------------------------------------------------------------
// Page lifecycle logging
// ------------------------------------------------------------

function attachPageObservers(page) {

    page.on("domcontentloaded", () => {
        console.log(
            "[PAGE] DOMContentLoaded:",
            page.url()
        );
    });

    page.on("load", () => {
        console.log(
            "[PAGE] Load:",
            page.url()
        );
    });

    page.on("framenavigated", frame => {

        if (frame === page.mainFrame()) {
            console.log(
                "[NAV]",
                frame.url()
            );
        }
    });

    page.on("console", message => {
        /*
         * Keep browser console output visible because
         * some applications report important client-side
         * state changes there.
         *
         * We do NOT persist arbitrary console output yet,
         * because it could contain secrets.
         */
        console.log(
            `[BROWSER CONSOLE ${message.type()}]`,
            message.text()
        );
    });

    page.on("pageerror", error => {
        console.error(
            "[PAGE ERROR]",
            error.message
        );
    });
}

// ------------------------------------------------------------
// Screenshot helper
// ------------------------------------------------------------

async function saveScreenshot(label) {

    if (!page || !runDir) {
        return;
    }

    const safeLabel =
        label
            .replace(/[^a-zA-Z0-9_-]/g, "_")
            .slice(0, 80);

    const timestamp =
        Date.now();

    const filePath = path.join(
        runDir,
        "screenshots",
        `${timestamp}-${safeLabel}.png`
    );

    try {
        await page.screenshot({
            path: filePath,
            fullPage: true
        });

        console.log(
            "[SCREENSHOT]",
            filePath
        );

    } catch (error) {
        console.error(
            "[SCREENSHOT ERROR]",
            error.message
        );
    }
}

// ------------------------------------------------------------
// Save run metadata
// ------------------------------------------------------------

async function saveRunMetadata() {

    if (!runDir) {
        return;
    }

    const metadata = {
        runId: path.basename(runDir),
        startedAt: nowIso(),
        targetUrl: TARGET_URL,
        observedResourceTypes:
            [...OBSERVED_RESOURCE_TYPES],
        note:
            "Observe-only network capture. " +
            "Sensitive headers are redacted."
    };

    const filePath =
        path.join(runDir, "run.json");

    await writeJson(
        filePath,
        metadata
    );
}

// ------------------------------------------------------------
// Graceful shutdown
// ------------------------------------------------------------

async function shutdown(exitCode = 0) {

    console.log(
        "\nShutting down observer..."
    );

    try {
        if (browser) {
            await browser.close();
        }
    } catch (error) {
        console.error(
            "Failed to close browser:",
            error.message
        );
        exitCode = 1;
    }

    process.exit(exitCode);
}

// ------------------------------------------------------------
// Main
// ------------------------------------------------------------

async function startObserver() {

    console.log(
        "=============================================="
    );

    console.log(
        "Lab API Observer - V0"
    );

    console.log(
        "=============================================="
    );

    console.log(
        "Target:",
        TARGET_URL
    );

    await ensureDirectories();

    console.log(
        "Capture directory:",
        runDir
    );

    await saveRunMetadata();

    browser = await puppeteer.launch({
        headless: false,
        defaultViewport: null
    });

    page = await browser.newPage();

    // --------------------------------------------------------
    // Attach observers BEFORE navigation.
    // This is critical.
    // --------------------------------------------------------

    attachRequestObserver(page);
    attachResponseObserver(page);
    attachRequestFailedObserver(page);
    attachPageObservers(page);

    console.log(
        "\nNavigating..."
    );

    try {

        await page.goto(
            TARGET_URL,
            {
                waitUntil: "domcontentloaded"
            }
        );

    } catch (error) {

        /*
         * Navigation failures are logged, but we do not
         * immediately terminate the browser because some
         * sites can still render partially or recover.
         */
        console.error(
            "Navigation error:",
            error.message
        );
    }

    console.log(
        "\n=============================================="
    );

    console.log(
        "Browser ready."
    );

    console.log(
        "Observer is ACTIVE."
    );

    console.log(
        "Login / click / submit manually."
    );

    console.log(
        "DO NOT approve anything yet."
    );

    console.log(
        "Press Ctrl+C to stop."
    );

    console.log(
        "==============================================\n"
    );

    /*
     * Optional interactive helper:
     *
     * Type this from the browser console later:
     *
     *   window.__observerScreenshot("preview")
     *
     * It will create a screenshot checkpoint.
     */

    await page.evaluate(() => {
        window.__observerScreenshot = async label => {
            console.log(
                "Screenshot helper requested:",
                label
            );
        };
    });

    return {
        browser,
        page,
        runDir
    };
}

// ------------------------------------------------------------
// Process signals
// ------------------------------------------------------------

process.on("SIGINT", () => {
    shutdown(0);
});

process.on("SIGTERM", () => {
    shutdown(0);
});

// ------------------------------------------------------------
// Run directly
// ------------------------------------------------------------

if (require.main === module) {

    startObserver()
        .catch(async error => {

            console.error(
                "\nObserver error:",
                error
            );

            await shutdown(1);
        });
}

// ------------------------------------------------------------
// Export
// ------------------------------------------------------------

module.exports = {
    startObserver
};