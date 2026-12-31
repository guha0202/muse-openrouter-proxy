"""
Minimal Muse Code 1.5.5 -> OpenAI-compatible gateway proxy.
- GET  /muse-code/models -> Returns model catalog compatible with Muse Code 1.5.5
- GET  /muse-code/config -> Returns empty JSON config
- POST /v1/responses     -> Forwards requests to UPSTREAM + UPSTREAM_PATH with Bearer key

Env:
  GATEWAY_API_KEY       Required. Your OpenRouter / upstream API key
  GATEWAY_BASE_URL      Optional. Default: https://openrouter.ai/api/v1
  PROXY_PORT            Optional. Default: 8914
  PROXY_UPSTREAM_PATH   Optional. Default: /responses (set /chat/completions for chat-style APIs)
  PROXY_MODELS          Optional. Comma-separated model IDs
  PROXY_MODEL_REWRITES  Optional. JSON map for model aliasing
  PROXY_USER_AGENT      Optional. Default: Muse/1.0.1
"""
import os
import json
import http.server
import urllib.request
import urllib.error

API_KEY = os.environ.get("GATEWAY_API_KEY", "").strip()
UPSTREAM = os.environ.get("GATEWAY_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
PORT = int(os.environ.get("PROXY_PORT", "8914"))
UPSTREAM_PATH = os.environ.get("PROXY_UPSTREAM_PATH", "/responses")

DEFAULT_MODELS = [
    # Flagship / Reasoning & Coding
    "anthropic/claude-opus-5.5",
    "anthropic/claude-sonnet-5.5",
    "openai/gpt-6.3-astra",
    "openai/gpt-6.2-sol",
    "google/gemini-4-neon",
    "google/gemini-4-carbon",
    "moonshotai/kimi-k3.1-pro",

    # Cost-effective / Fast
    "deepseek/deepseek-v4.1-flash-1214",
    "deepseek/deepseek-v4.1-flash",
    "tencent/hy4.1-flash",
    "z-ai/glm-5.3-flash",
    "openai/gpt-6-luna",
    "moonshotai/kimi-k3.2-flash",
    "google/gemini-4-hydrogen",
    "meta/muse-ember-1.1",

    # Free (:free)
    "z-ai/glm-5.3:free",
    "nvidia/nemotron-3-ultra:free",
    "nvidia/nemotron-3.5-super-vl:free",
    "nvidia/nemotron-3.5-lightning:free",
    "recursive/flint-1.1:free",
    "google/gemma-4-31b:free",
    "google/gemma-4-26b-a4b:free",
]

MODELS = [
    m.strip()
    for m in os.environ.get("PROXY_MODELS", ",".join(DEFAULT_MODELS)).split(",")
    if m.strip()
]
MODEL_REWRITES = json.loads(os.environ.get("PROXY_MODEL_REWRITES", "{}"))
USER_AGENT = os.environ.get("PROXY_USER_AGENT", "Muse/1.0.1")


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _send_json(self, code: int, payload: dict):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        print(f"[GET] {self.path}", flush=True)
        if "models" in self.path or "model" in self.path:
            rows = [
                {
                    "model_id": m,
                    "display_label": m,
                    "provider_id": "meta",
                    "profile_id": "tbh",
                    "visibility": "visible",
                    "release_date": None,
                    "display_order": i,
                    "is_current": (i == 0),
                    "is_default": (i == 0),
                    "roles": [],
                    "context_limit": 128000,
                    "output_limit": 16384,
                    "description": None,
                    "cost": None,
                    "reasoning_effort_variants": None,
                    "supports_video": False,
                    "supports_image_generation": False,
                    "supports_3d_generation": False,
                    "background_agent_model": None,
                }
                for i, m in enumerate(MODELS)
            ]
            data = [
                {
                    "id": m,
                    "modelId": m,
                    "displayLabel": m,
                    "providerId": "meta",
                    "profileId": "tbh",
                    "visibility": "visible",
                    "visible": True,
                    "isActive": (i == 0),
                    "isDefault": (i == 0),
                    "contextLimit": 128000,
                    "outputLimit": 16384,
                }
                for i, m in enumerate(MODELS)
            ]
            self._send_json(200, {
                "schema_version": 3,
                "provider_id": "meta",
                "profile_id": "tbh",
                "source": "provider_catalog",
                "rows": rows,
                "data": data,
            })
            return

        if "config" in self.path:
            self._send_json(200, {})
            return

        self.send_response(404)
        self.end_headers()
        self.wfile.write(b"Not Found")

    def do_POST(self):
        print(f"[POST] {self.path}", flush=True)
        length = int(self.headers.get("Content-Length", 0) or 0)
        body = self.rfile.read(length) if length else b""

        try:
            j = json.loads(body)
            if j.get("model") in MODEL_REWRITES:
                j["model"] = MODEL_REWRITES[j["model"]]
            body = json.dumps(j).encode("utf-8")
        except Exception:
            pass

        target = UPSTREAM + UPSTREAM_PATH
        try:
            req = urllib.request.Request(
                target,
                data=body,
                headers={
                    "Authorization": f"Bearer {API_KEY}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "User-Agent": USER_AGENT,
                },
            )
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
                self.send_response(r.status)
                for k, v in r.headers.items():
                    if k.lower() not in ["transfer-encoding", "connection", "content-encoding", "content-length"]:
                        self.send_header(k, v)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(data)
        except urllib.error.HTTPError as e:
            data = e.read()
            self.send_response(e.code)
            for k, v in e.headers.items():
                if k.lower() not in ["transfer-encoding", "connection", "content-encoding", "content-length"]:
                    self.send_header(k, v)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(data)
        except Exception as e:
            self._send_json(502, {"error": str(e)})

    def log_message(self, *args, **kwargs):
        pass


if __name__ == "__main__":
    if not API_KEY:
        print("[WARN] GATEWAY_API_KEY is not set!", flush=True)
    print(f"proxy -> {UPSTREAM}{UPSTREAM_PATH} on http://127.0.0.1:{PORT}", flush=True)
    http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
