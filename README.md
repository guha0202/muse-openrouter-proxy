# Muse Code 1.5.5 Custom Provider Proxy (OpenRouter / OpenAI-Compatible)

Route Muse Code 1.5.5 requests through a lightweight local Python proxy to OpenRouter or any OpenAI-compatible gateway, with working /model selection.

## Why model_catalog is in settings.json

Muse Code 1.5.5 requires the HTTP /muse-code/models response to contain a data array (otherwise it fails with Provider returned malformed response data). However, it defaults fetched rows to "visibility": "hidden", causing /model to report model catalog has no visible models.

Declaring model_catalog directly in ~/.config/muse/settings.json with "visibility": "visible" resolves this cleanly.

## Quick Start

1. Start the proxy:
   cp .env.example .env
   # Edit .env and set GATEWAY_API_KEY
   set -a; source .env; set +a
   python3 proxy.py

2. Configure Muse Code:
   Copy settings.example.json to ~/.config/muse/settings.json (or merge endpoint_transport and model_catalog into your existing file).

3. Run Muse Code:
   muse --model z-ai/glm-5.3:free
   Inside the CLI, run /model to switch between your configured models.
