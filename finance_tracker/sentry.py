"""Sentry error reporting that keeps personal and financial data private."""

import logging

import sentry_sdk
from sentry_sdk.integrations.logging import LoggingIntegration

# Only these event fields are sent. Request URLs, headers, bodies, users, and
# breadcrumbs are left out because they can hold names, amounts, or tokens.
SAFE_EVENT_FIELDS = (
    "event_id",
    "timestamp",
    "level",
    "platform",
    "logger",
    "transaction",
    "transaction_info",
    "release",
    "environment",
    "server_name",
    "sdk",
    "modules",
)
SAFE_FRAME_FIELDS = (
    "filename",
    "abs_path",
    "function",
    "module",
    "lineno",
    "pre_context",
    "context_line",
    "post_context",
    "in_app",
)


def _safe_exception(value):
    """Keep the type and stack; messages can quote emails or database rows."""
    frames = (value.get("stacktrace") or {}).get("frames") or []
    return {
        "type": value.get("type"),
        "module": value.get("module"),
        "stacktrace": {
            "frames": [
                {key: frame[key] for key in SAFE_FRAME_FIELDS if key in frame}
                for frame in frames
            ]
        },
    }


def scrub_event(event, hint):
    safe = {key: event[key] for key in SAFE_EVENT_FIELDS if key in event}
    if event.get("exception"):
        safe["exception"] = {
            "values": [_safe_exception(v) for v in event["exception"]["values"]]
        }
    if event.get("logentry"):
        # The template only, without the values that were filled in.
        safe["logentry"] = {"message": event["logentry"].get("message")}
    if event.get("request"):
        safe["request"] = {"method": event["request"].get("method")}
    return safe


def init_sentry(dsn, environment="production", **options):
    sentry_sdk.init(
        dsn=dsn,
        environment=environment,
        before_send=scrub_event,
        before_send_log=lambda log, hint: None,
        before_send_metric=lambda metric, hint: None,
        max_breadcrumbs=0,
        max_request_body_size="never",
        auto_session_tracking=False,
        integrations=[LoggingIntegration(level=None, event_level=logging.ERROR)],
        **options,
    )
