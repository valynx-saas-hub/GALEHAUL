from __future__ import annotations

from rest_framework.exceptions import Throttled
from rest_framework.response import Response
from rest_framework.views import exception_handler


def api_exception_handler(exc, context):
    if isinstance(exc, Throttled):
        wait = int(exc.wait) if exc.wait else 60
        response = Response(
            {
                "error": {
                    "code": "rate_limited",
                    "message": f"Too many requests. Wait about {wait} seconds, then retry.",
                }
            },
            status=429,
        )
        response["Retry-After"] = str(wait)
        return response

    response = exception_handler(exc, context)
    if response is not None:
        if not isinstance(response.data, dict) or "error" not in response.data:
            response.data = {
                "error": {
                    "code": "request_failed",
                    "message": "The request could not be completed.",
                }
            }
        return response

    return Response(
        {
            "error": {
                "code": "server_error",
                "message": "The analysis service hit an unexpected error. Retry shortly.",
            }
        },
        status=500,
    )
