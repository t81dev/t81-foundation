# Documentation Search Index

The `docs/site/search/` directory contains the search index and related helpers for the docs site. Treat this README as the entry point before touching the generated files.

## Key files
- `build_index.js` – the Node.js generator that writes `search_index.json` using Cheerio and Lunr.
- `search.js` – wiring for the client-side search experience; it loads the generated JSON tokens to serve instant results.
- `search.css` – styles for the search experience.
- `search_index.json` – machine-generated tokens; do not edit manually.

## Workflow reminders
- The `Build Search Index` job in `.github/workflows/documentation.yml` regenerates the index and opens an automated pull request.
- To regenerate locally, install `cheerio@1.0.0-rc.12` and `lunr@2.3.9` in this directory and run `node build_index.js`.
- Use this README when someone asks for search improvements so the team knows not to hand-edit the generated artifacts. Instead, update the source markdown and rebuild.
