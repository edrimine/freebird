"""Read-only Graph transport. Adapters and credentials are trusted local configuration."""
import importlib
import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
from .common import OutlookError

BASE = "https://graph.microsoft.com/v1.0"
PREFER = 'IdType="ImmutableId", outlook.body-content-type="text"'


class GraphError(OutlookError):
    def __init__(self, status, code="graph_error"):
        self.status = status
        self.graph_code = code
        super().__init__("graph_" + str(status), f"Graph request failed (HTTP {status}); check authentication, permissions, or retry later.")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def symbol(reference):
    module, separator, name = reference.partition(":")
    if not separator or not module or not name:
        raise OutlookError("adapter", "Adapter must be an importable module:callable.")
    try:
        return getattr(importlib.import_module(module), name)
    except (ImportError, AttributeError):
        raise OutlookError("adapter", "Cannot import configured adapter; inspect work integration instructions.") from None


def check_url(url, base=BASE):
    target, expected = urlsplit(url), urlsplit(base)
    if (target.scheme != "https" or target.netloc != expected.netloc or target.username
            or target.password or target.fragment or not target.path.startswith("/v1.0/")):
        raise OutlookError("unsafe_graph_url", "Rejected Graph continuation or request URL.")


class Graph:
    def __init__(self, config, transport=None, sleep=time.sleep):
        self.config = config
        self.sleep = sleep
        self.base = config.get("graph_base", BASE).rstrip("/")
        self.transport = transport
        if self.transport is None and config.get("http_adapter"):
            self.transport = symbol(config["http_adapter"])
        self.token_provider = None
        if self.transport is None:
            if not config.get("token_provider"):
                raise OutlookError("adapter", "Configure an existing HTTP adapter or token provider before live sync.")
            self.token_provider = symbol(config["token_provider"])
            self.transport = self._http_get

    def _http_get(self, url, headers):
        # Obtain a token per request so the existing provider can refresh its own cache.
        try:
            token = self.token_provider()
        except Exception:
            raise OutlookError("authentication", "Existing token provider failed; authenticate in the work environment.") from None
        if not isinstance(token, str) or not token or "\n" in token or "\r" in token:
            raise OutlookError("authentication", "Token provider must return a nonempty bearer token string.")
        request = urllib.request.Request(url, headers={**headers, "Authorization": "Bearer " + token}, method="GET")
        opener = urllib.request.build_opener(NoRedirect())
        try:
            response = opener.open(request, timeout=30)
        except urllib.error.HTTPError as error:
            response = error
        except (urllib.error.URLError, TimeoutError, OSError):
            raise OutlookError("network", "Graph connection failed; no checkpoint was advanced for this page.") from None
        with response:
            payload = response.read(20_000_001)
            if len(payload) > 20_000_000:
                raise OutlookError("graph_format", "Graph response exceeds the bounded response limit.")
            try:
                data = json.loads(payload)
            except (ValueError, UnicodeError):
                data = {}
            return {"status": response.code, "headers": dict(response.headers), "body": data}

    def get(self, path):
        url = self.base + path if path.startswith("/") else path
        check_url(url, self.base)
        for attempt in range(4):
            try:
                response = self.transport(url, {"Prefer": PREFER, "Accept": "application/json"})
            except OutlookError:
                raise
            except Exception:
                raise OutlookError("adapter", "Configured Graph adapter failed; adapter details suppressed to protect credentials.") from None
            if not isinstance(response, dict) or not isinstance(response.get("status"), int):
                raise OutlookError("adapter", "HTTP adapter must return status, headers, and body.")
            status, body = response["status"], response.get("body", {})
            if status == 200:
                if not isinstance(body, dict):
                    raise OutlookError("graph_format", "Expected a Graph JSON object.")
                return body
            if status in (429, 502, 503, 504) and attempt < 3:
                headers = {k.lower(): v for k, v in response.get("headers", {}).items()}
                retry = headers.get("retry-after")
                delay = 2 ** attempt
                if retry is not None:
                    try:
                        delay = max(0, float(retry))
                    except (ValueError, TypeError):
                        try:
                            delay = max(0, (parsedate_to_datetime(retry) - datetime.now(timezone.utc)).total_seconds())
                        except (ValueError, TypeError):
                            pass
                # Never retry earlier than requested. Long waits yield control to the caller.
                if delay > 60:
                    raise OutlookError("retry_later", "Graph requested a wait longer than 60 seconds; retry sync later.")
                self.sleep(delay)
                continue
            error = body.get("error", {}) if isinstance(body, dict) else {}
            code = error.get("code", "graph_error") if isinstance(error, dict) else "graph_error"
            raise GraphError(status, code)

    def verify_account(self):
        expected = self.config.get("expected_account", "").casefold()
        if not expected:
            raise OutlookError("account", "Set expected_account before live access.")
        me = self.get("/me?$select=id,mail,userPrincipalName")
        aliases = [str(me.get(k) or "").casefold() for k in ("id", "mail", "userPrincipalName")]
        if expected not in aliases or not me.get("id"):
            raise OutlookError("account_mismatch", "Authenticated mailbox does not match expected_account.")
        return me["id"]
