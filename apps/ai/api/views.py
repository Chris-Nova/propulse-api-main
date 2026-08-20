import json
import traceback
import urllib.request
import urllib.error

from django.conf import settings
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated

from apps.common.response_utils import (
    success_response,
    error_response,
    server_error_response,
    validation_error_response,
    StandardResponseCodes,
    StandardResponseMessages,
)

ANTHROPIC_API_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"
DEFAULT_MODEL = "claude-sonnet-4-20250514"
DEFAULT_MAX_TOKENS = 1000


class ClaudeChatView(APIView):
    """
    POST /ai/chat/
    Proxy authenticated requests to the Anthropic Messages API.

    Request body:
    {
        "messages": [{"role": "user", "content": "..."}],   # required
        "system":   "You are ...",                           # optional
        "max_tokens": 1000                                   # optional
    }

    Response body (on success):
    {
        "success": true,
        "code": "ai_response",
        "message": "AI response generated successfully",
        "data": { "content": "Claude's reply as a string" }
    }
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            messages = request.data.get("messages")
            system = request.data.get("system", "")
            max_tokens = request.data.get("max_tokens", DEFAULT_MAX_TOKENS)

            # ── Validation ────────────────────────────────────────────────────
            if not messages or not isinstance(messages, list):
                return validation_error_response(
                    errors={"messages": "A non-empty list of messages is required."}
                )

            for i, msg in enumerate(messages):
                if not isinstance(msg, dict) or "role" not in msg or "content" not in msg:
                    return validation_error_response(
                        errors={
                            f"messages[{i}]": "Each message must have 'role' and 'content' keys."
                        }
                    )
                if msg["role"] not in ("user", "assistant"):
                    return validation_error_response(
                        errors={
                            f"messages[{i}].role": "Role must be 'user' or 'assistant'."
                        }
                    )

            # ── Build Anthropic request payload ────────────────────────────────
            payload = {
                "model": DEFAULT_MODEL,
                "max_tokens": int(max_tokens),
                "messages": messages,
            }
            if system:
                payload["system"] = system

            api_key = getattr(settings, "ANTHROPIC_API_KEY", None)
            if not api_key:
                return server_error_response(
                    message="Anthropic API key is not configured on the server."
                )

            # ── Call Anthropic ─────────────────────────────────────────────────
            req = urllib.request.Request(
                ANTHROPIC_API_URL,
                data=json.dumps(payload).encode("utf-8"),
                method="POST",
                headers={
                    "Content-Type": "application/json",
                    "x-api-key": api_key,
                    "anthropic-version": ANTHROPIC_VERSION,
                },
            )

            with urllib.request.urlopen(req, timeout=60) as resp:
                response_data = json.loads(resp.read().decode("utf-8"))

            # ── Extract text from content blocks ───────────────────────────────
            content_blocks = response_data.get("content", [])
            reply_text = "".join(
                block.get("text", "")
                for block in content_blocks
                if block.get("type") == "text"
            )

            return success_response(
                data={"content": reply_text},
                message="AI response generated successfully",
                response_code="ai_response",
            )

        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            print(f"Anthropic HTTP error {e.code}: {body}")

            if e.code == 401:
                return error_response(
                    message="Invalid Anthropic API key. Please check your server configuration.",
                    response_code="ai_auth_error",
                    status_code=502,
                )
            if e.code == 429:
                return error_response(
                    message="Anthropic rate limit reached. Please try again in a moment.",
                    response_code="ai_rate_limit",
                    status_code=429,
                )
            if e.code == 400:
                return error_response(
                    message="Bad request sent to Anthropic API.",
                    response_code="ai_bad_request",
                    status_code=400,
                )
            return server_error_response(
                message=f"Anthropic API error ({e.code})."
            )

        except urllib.error.URLError as e:
            print(f"Network error calling Anthropic: {e.reason}")
            return server_error_response(
                message="Could not reach Anthropic API. Please check your network."
            )

        except Exception:
            print(f"Unexpected AI error:\n{traceback.format_exc()}")
            return server_error_response()
