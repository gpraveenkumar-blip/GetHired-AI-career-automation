"""Common provider interface + shared HTTP/retry/error-normalization plumbing."""
from __future__ import annotations

import abc
import asyncio
import json
import logging
import time
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import settings
from app.core.errors import (
    ProviderAuthError,
    ProviderError,
    ProviderRateLimitError,
    ProviderTimeoutError,
    ValidationError,
)
from app.llm.interfaces import (
    ConnectionResult,
    LLMRequest,
    LLMResponse,
    ModelInfo,
    ProviderCapabilities,
    ProviderConfig,
)

logger = logging.getLogger("gethired.llm")


def _retry_after_seconds(headers) -> Optional[float]:
    """Parse Retry-After (seconds or HTTP date) and Groq's 2m59.56s format."""
    import re

    raw = headers.get("retry-after") or headers.get("x-ratelimit-reset-requests")
    if not raw:
        return None
    value = str(raw).strip()
    try:
        return max(0.0, float(value))
    except ValueError:
        pass
    match = re.fullmatch(r"(?:([0-9.]+)m)?(?:([0-9.]+)s)?", value)
    if match and (match.group(1) or match.group(2)):
        return float(match.group(1) or 0) * 60 + float(match.group(2) or 0)
    return None


class BaseProvider(abc.ABC):
    """Every adapter implements these five operations. Nothing more is assumed."""

    provider_key: str = "base"
    label: str = "Base"
    default_base_url: str = ""
    requires_api_key: bool = True
    is_local: bool = False
    category: str = "cloud"
    default_models: List[str] = []
    default_headers: Dict[str, str] = {}
    chat_path: str = "/chat/completions"
    models_path: str = "/models"

    def __init__(self, config: ProviderConfig, transport: Optional[httpx.AsyncBaseTransport] = None) -> None:
        self.config = config
        self.base_url = (config.base_url or self.default_base_url).rstrip("/")
        self.api_key = config.api_key
        self.timeout = config.timeout_seconds or settings.LLM_TIMEOUT_SECONDS
        self.max_retries = config.max_retries if config.max_retries is not None else settings.LLM_MAX_RETRIES
        self._transport = transport

    # -- helpers ---------------------------------------------------------
    def _headers(self) -> Dict[str, str]:
        headers: Dict[str, str] = {"Content-Type": "application/json", "Accept": "application/json"}
        headers.update(self.default_headers)
        if self.api_key:
            if self.config.auth_type == "header":
                headers[self.config.auth_header or "X-API-Key"] = self.api_key
            else:
                headers["Authorization"] = f"Bearer {self.api_key}"
        headers.update({k: v for k, v in (self.config.extra_headers or {}).items() if v})
        return headers

    def _url(self, path: str) -> str:
        if not self.base_url:
            raise ProviderError(f"{self.label}: base URL is not configured")
        if path.startswith("http"):
            return path
        if not path.startswith("/"):
            path = "/" + path
        return f"{self.base_url}{path}"

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            timeout=httpx.Timeout(self.timeout, connect=min(10.0, self.timeout)),
            transport=self._transport,
            follow_redirects=False,
        )

    def _normalize_http_error(self, response: httpx.Response, body: str) -> ProviderError:
        message = self._extract_error_message(body) or f"HTTP {response.status_code}"
        # Never echo credentials if a provider reflects them back.
        message = message[:400]
        if response.status_code in (401, 403):
            return ProviderAuthError(f"{self.label} rejected the credential: {message}")
        if response.status_code == 429:
            return ProviderRateLimitError(f"{self.label} rate limit reached: {message}")
        if response.status_code >= 500:
            return ProviderError(f"{self.label} is unavailable: {message}")
        return ProviderError(f"{self.label} request failed: {message}", status_code=400)

    @staticmethod
    def _extract_error_message(body: str) -> str:
        try:
            data = json.loads(body)
        except (ValueError, TypeError):
            return body.strip()[:300]
        if isinstance(data, dict):
            err = data.get("error")
            if isinstance(err, dict):
                return str(err.get("message") or err.get("code") or "")[:300]
            if isinstance(err, str):
                return err[:300]
            for key in ("message", "detail", "error_description"):
                if isinstance(data.get(key), str):
                    return data[key][:300]
        return ""

    async def _post(self, path: str, payload: Dict[str, Any], *, headers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        url = self._url(path)
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                async with self._client() as client:
                    response = await client.post(url, json=payload, headers=headers or self._headers())
                if response.status_code >= 400:
                    error = self._normalize_http_error(response, response.text)
                    retry_after = _retry_after_seconds(response.headers)
                    if retry_after is not None:
                        error.details["retry_after"] = retry_after
                    raise error
                try:
                    data = response.json()
                except ValueError as exc:
                    raise ProviderError(f"{self.label} returned a non-JSON response") from exc
                routed_via = response.headers.get("x-routed-via")
                if routed_via and isinstance(data, dict):
                    data["_routed_via"] = routed_via
                return data
            except (ProviderAuthError, ValidationError):
                raise
            except ProviderRateLimitError as exc:
                last_error = exc
                if attempt >= self.max_retries:
                    raise
                wait = min(float(exc.details.get("retry_after") or 1.0), settings.QUOTA_RETRY_MAX_SECONDS)
                if wait > 0:
                    await asyncio.sleep(wait)
            except ProviderTimeoutError:
                raise
            except httpx.TimeoutException as exc:
                last_error = ProviderTimeoutError(f"{self.label} timed out after {self.timeout}s")
                if attempt >= self.max_retries:
                    raise last_error from exc
            except httpx.HTTPError as exc:
                last_error = ProviderError(f"{self.label} connection failed: {exc.__class__.__name__}")
                if attempt >= self.max_retries:
                    raise last_error from exc
        raise last_error or ProviderError(f"{self.label} request failed")

    async def _get(self, path: str, *, params: Optional[Dict[str, Any]] = None,
                   headers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        url = self._url(path)
        try:
            async with self._client() as client:
                response = await client.get(url, params=params, headers=headers or self._headers())
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError(f"{self.label} timed out after {self.timeout}s") from exc
        except httpx.HTTPError as exc:
            raise ProviderError(f"{self.label} connection failed: {exc.__class__.__name__}") from exc
        if response.status_code >= 400:
            raise self._normalize_http_error(response, response.text)
        try:
            return response.json()
        except ValueError as exc:
            raise ProviderError(f"{self.label} returned a non-JSON response") from exc

    # -- interface -------------------------------------------------------
    @abc.abstractmethod
    async def generate(self, request: LLMRequest) -> LLMResponse:
        ...

    @abc.abstractmethod
    async def list_models(self) -> List[ModelInfo]:
        ...

    @abc.abstractmethod
    async def get_capabilities(self, model: Optional[str] = None) -> ProviderCapabilities:
        ...

    async def validate_connection(self) -> ConnectionResult:
        started = time.perf_counter()
        try:
            models = await self.list_models()
            latency = int((time.perf_counter() - started) * 1000)
            return ConnectionResult(
                ok=True, provider=self.provider_key,
                message=f"Connected to {self.label}" + (f" — {len(models)} models available" if models else ""),
                latency_ms=latency, models_count=len(models),
            )
        except ProviderAuthError as exc:
            return ConnectionResult(ok=False, provider=self.provider_key, message=exc.message,
                                    latency_ms=int((time.perf_counter() - started) * 1000))
        except ProviderError as exc:
            return ConnectionResult(ok=False, provider=self.provider_key, message=exc.message,
                                    latency_ms=int((time.perf_counter() - started) * 1000))

    async def generate_structured(self, request: LLMRequest, schema: Dict[str, Any]) -> LLMResponse:
        """Ask for JSON using the strongest mechanism the model supports."""
        from app.llm.structured_output import parse_structured_response

        caps = await self.get_capabilities(request.model)
        prepared = request.model_copy(deep=True)
        prepared.response_schema = schema
        prepared.json_mode = True
        if caps.json_schema:
            prepared.metadata["response_format"] = {"type": "json_schema", "json_schema": {
                "name": "gethired_output", "schema": schema, "strict": False}}
        elif caps.structured_output:
            prepared.metadata["response_format"] = {"type": "json_object"}
        else:
            prepared.metadata["json_instructions"] = True

        response = await self.generate(prepared)
        # Lenient parse: the content models have defaults, and the pipelines run
        # stricter semantic checks with a repair retry. A missing key alone
        # must not abort the request before that retry can happen.
        response.structured = parse_structured_response(response.text, schema, strict=False)
        return response
