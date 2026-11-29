"""Collect application, stage, executor, and optional task data via Spark REST."""

from collections.abc import Mapping
import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen

from ..exceptions import CollectionError
from .base import BaseCollector, Capability


class SparkRestCollector(BaseCollector):
    """Read Spark's documented ``/api/v1`` monitoring endpoints.

    ``base_url`` is the Spark UI or History Server root, with or without the
    ``/api/v1`` suffix. Authentication is optional and supplied through
    caller-owned headers; credentials embedded in URLs are rejected. Task
    retrieval is optional and uses the REST API's offset/length pagination.
    """

    def __init__(
        self,
        base_url: str | None,
        application_id: str | None = None,
        *,
        timeout: float = 5.0,
        headers: Mapping[str, str] | None = None,
        include_tasks: bool = False,
        page_size: int = 1000,
        application_limit: int = 100,
    ) -> None:
        self.base_url = base_url.strip().rstrip("/") if isinstance(base_url, str) else None
        self.application_id = application_id.strip() if isinstance(application_id, str) else None
        self.timeout = timeout
        self.headers = dict(headers or {})
        self.include_tasks = include_tasks
        self.page_size = page_size
        self.application_limit = application_limit
        self._api_root, self._url_error = self._normalize_base_url(self.base_url)
        self._configuration_error = self._validate_options()

    @property
    def name(self) -> str:
        return "spark_rest"

    @property
    def capabilities(self) -> Mapping[str, Capability]:
        if self._configuration_error:
            unavailable = Capability(False, self._configuration_error)
            return {
                "applications": unavailable,
                "stages": unavailable,
                "executors": unavailable,
                "tasks": unavailable,
            }
        if self._url_error:
            unavailable = Capability(False, self._url_error)
            return {
                "applications": unavailable,
                "stages": unavailable,
                "executors": unavailable,
                "tasks": unavailable,
            }

        has_application = bool(self.application_id)
        return {
            "applications": Capability(True),
            "stages": Capability(
                has_application,
                None if has_application else "Set application_id to collect stages",
            ),
            "executors": Capability(
                has_application,
                None if has_application else "Set application_id to collect executors",
            ),
            "tasks": Capability(
                has_application and self.include_tasks,
                None
                if has_application and self.include_tasks
                else "Set application_id and include_tasks=True to collect tasks",
            ),
        }

    def collect(self) -> dict[str, Any]:
        """Return available endpoint data and reasons for unavailable endpoints."""
        result: dict[str, Any] = {
            "application_id": self.application_id,
            "applications": [],
            "stages": [],
            "executors": [],
            "tasks": {},
            "unavailable_endpoints": {},
        }
        if self._configuration_error or self._url_error:
            reason = self._configuration_error or self._url_error or "Invalid REST configuration"
            result["unavailable_endpoints"]["/applications"] = reason
            return result

        applications_path = "/applications"
        applications = self._get_list(
            applications_path,
            params={"limit": self.application_limit},
            unavailable=result["unavailable_endpoints"],
        )
        if applications is None:
            return result
        result["applications"] = applications

        application_id = self.application_id
        if application_id is None and len(applications) == 1:
            discovered_id = applications[0].get("id")
            if isinstance(discovered_id, str) and discovered_id:
                application_id = discovered_id
                result["application_id"] = application_id

        if not application_id:
            reason = "Set application_id when the server lists zero or multiple applications"
            result["unavailable_endpoints"]["/applications/{appId}/stages"] = reason
            result["unavailable_endpoints"]["/applications/{appId}/allexecutors"] = reason
            return result

        encoded_app_id = quote(application_id, safe="/")
        app_path = f"/applications/{encoded_app_id}"
        stages_path = f"{app_path}/stages"
        executors_path = f"{app_path}/allexecutors"
        stages = self._get_list(stages_path, unavailable=result["unavailable_endpoints"])
        executors = self._get_list(
            executors_path,
            unavailable=result["unavailable_endpoints"],
        )
        if stages is not None:
            result["stages"] = stages

        if executors is not None:
            result["executors"] = executors

        if self.include_tasks and stages is not None:
            for stage in stages:
                stage_id = stage.get("stageId")
                attempt_id = stage.get("attemptId")
                if not isinstance(stage_id, int) or not isinstance(attempt_id, int):
                    continue
                task_path = f"{app_path}/stages/{stage_id}/{attempt_id}/taskList"
                tasks = self._get_paginated_list(
                    task_path,
                    unavailable=result["unavailable_endpoints"],
                )
                if tasks is not None:
                    result["tasks"][f"{stage_id}:{attempt_id}"] = tasks

        return result

    def _get_list(
        self,
        path: str,
        *,
        params: Mapping[str, int] | None = None,
        unavailable: dict[str, str],
    ) -> list[dict[str, Any]] | None:
        payload = self._request_json(path, params=params)
        if isinstance(payload, Exception):
            unavailable[path] = str(payload)
            return None
        if not isinstance(payload, list) or any(not isinstance(item, dict) for item in payload):
            unavailable[path] = "Endpoint returned an unexpected JSON shape"
            return None
        return payload

    def _get_paginated_list(
        self,
        path: str,
        *,
        unavailable: dict[str, str],
    ) -> list[dict[str, Any]] | None:
        """Fetch task-list pages until Spark returns a short page."""
        records: list[dict[str, Any]] = []
        offset = 0
        while True:
            payload = self._request_json(
                path,
                params={"offset": offset, "length": self.page_size},
            )
            if isinstance(payload, Exception):
                unavailable[f"{path}?offset={offset}"] = str(payload)
                return None
            if not isinstance(payload, list) or any(not isinstance(item, dict) for item in payload):
                unavailable[f"{path}?offset={offset}"] = "Endpoint returned an unexpected JSON shape"
                return None
            records.extend(payload)
            if len(payload) < self.page_size:
                return records
            offset += len(payload)

    def _request_json(
        self,
        path: str,
        *,
        params: Mapping[str, int] | None = None,
    ) -> Any | Exception:
        if self._api_root is None:
            return CollectionError(self._url_error or "Spark REST URL is unavailable")

        query = f"?{urlencode(params)}" if params else ""
        request = Request(
            f"{self._api_root}{path}{query}",
            headers={"Accept": "application/json", **self.headers},
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            detail = f"HTTP {exc.code} {exc.reason}"
            if exc.code in (401, 403):
                detail += " (check caller-supplied authentication headers)"
            return CollectionError(detail)
        except URLError as exc:
            if isinstance(exc.reason, TimeoutError):
                return CollectionError("Spark REST request timed out")
            reason_type = type(exc.reason).__name__
            return CollectionError(f"Spark REST request failed ({reason_type})")
        except TimeoutError:
            return CollectionError("Spark REST request timed out")
        except (UnicodeError, json.JSONDecodeError):
            return CollectionError("Spark REST endpoint returned invalid JSON")
        except OSError as exc:
            return CollectionError(f"Spark REST request failed ({type(exc).__name__})")

    @staticmethod
    def _normalize_base_url(base_url: str | None) -> tuple[str | None, str | None]:
        if not base_url:
            return None, "No Spark REST URL was configured"
        try:
            parsed = urlsplit(base_url)
        except ValueError:
            return None, "Spark REST URL is malformed"
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            return None, "Spark REST URL must use http or https and include a host"
        if parsed.username is not None or parsed.password is not None:
            return None, "Credentials must be supplied through headers, not embedded in the URL"
        if parsed.query or parsed.fragment:
            return None, "Spark REST base URL must not include a query or fragment"

        path = parsed.path.rstrip("/")
        if not path.endswith("/api/v1"):
            path += "/api/v1"
        api_root = urlunsplit((parsed.scheme, parsed.netloc, path, "", ""))
        return api_root, None

    def _validate_options(self) -> str | None:
        if isinstance(self.timeout, bool) or not isinstance(self.timeout, (int, float)):
            return "timeout must be a positive number"
        if self.timeout <= 0:
            return "timeout must be a positive number"
        if not isinstance(self.include_tasks, bool):
            return "include_tasks must be a bool"
        if isinstance(self.page_size, bool) or not isinstance(self.page_size, int) or self.page_size <= 0:
            return "page_size must be a positive integer"
        if (
            isinstance(self.application_limit, bool)
            or not isinstance(self.application_limit, int)
            or self.application_limit <= 0
        ):
            return "application_limit must be a positive integer"
        if any(not isinstance(key, str) or not isinstance(value, str) for key, value in self.headers.items()):
            return "HTTP header names and values must be strings"
        return None


__all__ = ["SparkRestCollector"]
