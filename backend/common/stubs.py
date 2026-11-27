"""Placeholder response for endpoints whose use case has not been built yet.

Every endpoint in the API already exists, with its URL and request/response format defined,
so the frontend and backend can be built in parallel. Until its use case is implemented an
endpoint answers 501 Not Implemented. Replace the `return not_implemented(...)` line when you
build the use case.
"""

from rest_framework import status
from rest_framework.response import Response


def not_implemented(use_case: str) -> Response:
    return Response(
        {"detail": f"Not implemented yet: {use_case}."},
        status=status.HTTP_501_NOT_IMPLEMENTED,
    )
