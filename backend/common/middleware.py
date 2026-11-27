"""Request timing, for the non-functional requirement "every action completes within 4 seconds".

Every response gets a `Server-Timing` header (visible in the browser's Network tab), and any
request slower than SLOW_REQUEST_MS (default 1000 ms) is logged as a warning, so slow endpoints
are noticed long before they reach the 4-second limit.
"""

import logging
import time

from django.conf import settings

logger = logging.getLogger("performance")


class RequestTimingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = time.perf_counter()
        response = self.get_response(request)
        elapsed_ms = (time.perf_counter() - start) * 1000
        response["Server-Timing"] = f"app;dur={elapsed_ms:.1f}"
        if elapsed_ms > settings.SLOW_REQUEST_MS:
            logger.warning(
                "Slow request: %s %s took %.0f ms (limit for warnings: %s ms, NFR limit: 4000 ms)",
                request.method,
                request.path,
                elapsed_ms,
                settings.SLOW_REQUEST_MS,
            )
        return response
