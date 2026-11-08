# Lab API Observer

Automated Puppeteer-based network and API traffic inspector.

## Project Structure

```
lab-api-observer/
├── src/
│   └── observer.js         # Main interception logic & runner
├── captures/
│   ├── raw/                # HAR or unparsed traffic dumps
│   ├── requests/           # Serialized outgoing API requests
│   ├── responses/          # Serialized incoming API responses
│   └── screenshots/        # Visual snapshots during inspection
├── notes/
│   ├── workflow.md         # Step-by-step user journey & recording logs
│   ├── endpoints.md        # Catalog of discovered API routes
│   └── findings.md         # Analysis notes and schema reverse engineering
├── .gitignore
├── package.json
└── README.md
```

## Getting Started

1. Install dependencies:
   ```bash
   npm install
   ```

2. Start the observer:
   ```bash
   npm start
   ```
