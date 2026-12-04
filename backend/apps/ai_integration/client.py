"""Centralized HTTP client for the external Flask AI microservice."""
import json
import logging
import time

import httpx
from django.conf import settings

from apps.common.exceptions import DomainError, ExternalServiceError

logger = logging.getLogger(__name__)


class AIServiceClientError(DomainError):
    """Raised when the AI service rejects input (400/413/422) or auth (401)."""


class AIClient:
    """Thread-safe HTTP wrapper around the Sanai'i AI Flask microservice."""

    def _timeout(self) -> httpx.Timeout:
        return httpx.Timeout(
            connect=settings.AI_SERVICE_CONNECT_TIMEOUT,
            read=settings.AI_SERVICE_READ_TIMEOUT,
            write=settings.AI_SERVICE_READ_TIMEOUT,
            pool=settings.AI_SERVICE_CONNECT_TIMEOUT,
        )

    def _headers(self) -> dict[str, str]:
        headers: dict[str, str] = {}
        if settings.AI_SERVICE_API_KEY:
            headers["X-API-Key"] = settings.AI_SERVICE_API_KEY
        return headers

    def _url(self, path: str) -> str:
        return f"{settings.AI_SERVICE_URL}/{path.lstrip('/')}"

    def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: dict | None = None,
        data: dict | None = None,
        files: dict | None = None,
        allow_retry: bool = True,
    ) -> dict:
        max_attempts = (settings.AI_SERVICE_MAX_RETRIES + 1) if allow_retry else 1
        last_exc: Exception | None = None

        for attempt in range(1, max_attempts + 1):
            try:
                with httpx.Client(timeout=self._timeout()) as client:
                    resp = client.request(
                        method=method,
                        url=self._url(path),
                        headers=self._headers(),
                        json=json_body,
                        data=data,
                        files=files,
                    )
                if resp.status_code in (502, 504) and attempt < max_attempts:
                    time.sleep(0.2 * attempt)
                    continue
                return self._handle_response(path, resp)
            except (httpx.ConnectError, httpx.TimeoutException, httpx.TransportError) as exc:
                last_exc = exc
                logger.warning("AI service transport error on %s (attempt %s/%s): %s", path, attempt, max_attempts, type(exc).__name__)
                if attempt < max_attempts:
                    time.sleep(0.2 * attempt)

        raise ExternalServiceError(
            "AI service is currently unavailable.",
            code="ai_service_unavailable",
            details={"endpoint": path, "reason": type(last_exc).__name__ if last_exc else "unknown"},
        )

    @staticmethod
    def _handle_response(path: str, resp: httpx.Response) -> dict:
        try:
            payload = resp.json()
        except ValueError:
            payload = {"error": resp.text[:200]}

        if 200 <= resp.status_code < 300:
            return payload

        err_msg = payload.get("error") or payload.get("detail") or f"AI service returned HTTP {resp.status_code}"
        if resp.status_code == 422:
            raise AIServiceClientError(
                err_msg,
                code="ai_unclassifiable",
                status_code=422,
                details={"endpoint": path},
            )
        if resp.status_code == 413:
            raise AIServiceClientError(
                "Uploaded file exceeds AI service 8 MB limit.",
                code="ai_payload_too_large",
                status_code=413,
                details={"endpoint": path},
            )
        if resp.status_code == 400:
            raise AIServiceClientError(
                err_msg,
                code="ai_invalid_input",
                status_code=400,
                details={"endpoint": path},
            )
        if resp.status_code == 401:
            logger.error("AI service authentication rejected (401) on %s", path)
            raise ExternalServiceError("AI service authentication failed.", code="ai_auth_error")
        if resp.status_code == 503:
            raise ExternalServiceError(
                "AI models are not ready yet.",
                code="ai_models_unavailable",
                details={"endpoint": path},
            )
        logger.error("AI service error HTTP %s on %s", resp.status_code, path)
        raise ExternalServiceError(
            "AI service encountered an internal error.",
            code="ai_internal_error",
            details={"endpoint": path, "upstream_status": resp.status_code},
        )

    def health(self) -> dict:
        try:
            return self._request("GET", "/health", allow_retry=False)
        except DomainError as exc:
            return {"status": "unavailable", "code": exc.code}

    def post_json(self, path: str, payload: dict, *, allow_retry: bool = True) -> dict:
        return self._request("POST", path, json_body=payload, allow_retry=allow_retry)

    def post_multipart(self, path: str, *, data: dict, files: dict | None = None, allow_retry: bool = False) -> dict:
        return self._request("POST", path, data=data, files=files, allow_retry=allow_retry)

    def verify_id(
        self,
        *,
        form_data: dict,
        id_image_bytes: bytes | None = None,
        image_filename: str = "id.jpg",
        application_id: str | None = None,
        commit: bool = False,
    ) -> dict:
        """Call POST /verify-id without logging sensitive fields."""
        if id_image_bytes is None:
            json_payload: dict = {"form": form_data, "commit": bool(commit)}
            if application_id is not None:
                json_payload["application_id"] = str(application_id)
            return self.post_json("/verify-id", json_payload, allow_retry=False)

        form_payload = {
            "form": json.dumps(form_data, ensure_ascii=False),
            "commit": "true" if commit else "false",
        }
        if application_id is not None:
            form_payload["application_id"] = str(application_id)

        files = {"id_image": (image_filename, id_image_bytes, "image/jpeg")}
        return self.post_multipart("/verify-id", data=form_payload, files=files, allow_retry=False)


ai_client = AIClient()
