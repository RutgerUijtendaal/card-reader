from typing import Any

from rest_framework.exceptions import ValidationError
from rest_framework.request import Request


def request_object(request: Request) -> dict[str, Any]:
    """Accept JSON objects and multipart QueryDicts, not arrays or scalars."""
    data = request.data
    if not isinstance(data, dict):
        raise ValidationError({"detail": "Expected an object."})
    return data
