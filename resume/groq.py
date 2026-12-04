import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings


class GroqError(Exception):
    pass


STRICT_MODELS = {"openai/gpt-oss-20b", "openai/gpt-oss-120b", "qwen/qwen3.8-27b"}


def object_schema(**properties):
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


def array_schema(items):
    return {"type": "array", "items": items}


def generate_json(instructions, data, schema, *, name, output_tokens=4096):
    if not settings.GROQ_API_KEY:
        raise GroqError("AI generation is unavailable right now. Try again later.")
    content = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
    if len(content.encode("utf-8")) > 96_000:
        raise GroqError("This request is too long for AI generation. Shorten the text and try again.")
    model = settings.GROQ_MODEL
    response_format = {"type": "json_object"}
    if model in STRICT_MODELS:
        response_format = {
            "type": "json_schema",
            "json_schema": {
                "name": name, "strict": True, "schema": schema,
            },
        }
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": content},
        ],
        "response_format": response_format,
        "max_completion_tokens": output_tokens,
    }
    if model in {"openai/gpt-oss-20b", "openai/gpt-oss-120b"}:
        payload["reasoning_effort"] = "low"
    if model not in STRICT_MODELS:
        payload["temperature"] = 0
    request = Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {settings.GROQ_API_KEY}",
            "Content-Type": "application/json",
            "User-Agent": "Selected-Works/1.0",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=15) as response:
            choice = json.load(response)["choices"][0]
        if choice["finish_reason"] != "stop":
            raise GroqError("AI processing did not finish. Try again.")
        result = json.loads(choice["message"]["content"])
    except HTTPError as error:
        retry_after = error.headers.get("Retry-After", "")
        if error.code == 429 and len(retry_after) <= 6 and retry_after.isdecimal():
            seconds = max(1, int(retry_after))
            unit = "second" if seconds == 1 else "seconds"
            raise GroqError(f"The AI service is temporarily rate limited. Try again in {seconds} {unit}.") from error
        messages = {
            401: "AI generation is unavailable right now. Try again later.",
            403: "AI generation is unavailable right now. Try again later.",
            404: "AI generation is unavailable right now. Try again later.",
            429: "The AI service is temporarily rate limited. Wait a moment and try again.",
        }
        raise GroqError(messages.get(error.code, "The AI service could not complete the request. Try again shortly.")) from error
    except (URLError, TimeoutError, ValueError, KeyError, IndexError, TypeError) as error:
        raise GroqError("The AI service could not complete the request. Try again shortly.") from error
    if not isinstance(result, dict):
        raise GroqError("The AI service returned an invalid response. Try again.")
    return result
