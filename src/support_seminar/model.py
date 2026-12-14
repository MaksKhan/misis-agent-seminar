"""Kaggle Model Proxy client and JSON helpers."""
import json
from urllib.parse import urlparse

from openai import AsyncOpenAI


def kaggle_client() -> AsyncOpenAI:
    """Read the existing Kaggle login and obtain a short-lived proxy token in memory."""
    try:
        from kaggle import api
        from kagglesdk.models.types.model_proxy_api_service import ApiCreateDefaultModelProxyTokenRequest
    except ImportError as error:
        raise ValueError("Установи профиль: python -m pip install -e '.[kaggle]'.") from error

    with api.build_kaggle_client() as kaggle:
        credentials = kaggle.models.model_proxy_api_client.create_default_model_proxy_token(
            ApiCreateDefaultModelProxyTokenRequest(),
        )
    base = credentials.base_uri.rstrip("/")
    endpoint = urlparse(base)
    if endpoint.scheme != "https" or not (endpoint.hostname or "").endswith((".kaggle.com", ".kaggle.net")):
        raise ValueError("Kaggle Model Proxy вернул неожиданный адрес.")
    if not endpoint.path.endswith("/openapi"):
        base += "/openapi"
    return AsyncOpenAI(base_url=base, api_key=credentials.token, max_retries=0, timeout=35.0)


def json_text(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def json_object(text: str) -> dict:
    value = text.strip()
    if value.startswith("\x60\x60\x60") and value.endswith("\x60\x60\x60"):
        lines = value.splitlines()
        value = "\n".join(lines[1:-1])
    result = json.loads(value)
    if not isinstance(result, dict):
        raise ValueError("Expected a JSON object")
    return result
