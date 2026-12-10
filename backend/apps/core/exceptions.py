from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status
import logging

logger = logging.getLogger(__name__)


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        logger.exception("Unhandled API exception: %s", exc)
        return Response(
            {
                "detail": "An internal server error occurred. Please try again later.",
                "status_code": status.HTTP_500_INTERNAL_SERVER_ERROR,
                "errors": {},
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    data = response.data
    if isinstance(data, dict):
        detail = data.get("detail")
        if detail:
            payload = {
                "detail": str(detail),
                "status_code": response.status_code,
                "errors": {k: v for k, v in data.items() if k != "detail"},
            }
        else:
            first_error = next(iter(data.values()), "Validation error.")
            if isinstance(first_error, list) and first_error:
                msg = str(first_error[0])
            else:
                msg = str(first_error)
            payload = {
                "detail": msg,
                "status_code": response.status_code,
                "errors": data,
            }
    elif isinstance(data, list):
        payload = {
            "detail": str(data[0]) if data else "Request error.",
            "status_code": response.status_code,
            "errors": {"non_field_errors": data},
        }
    else:
        payload = {
            "detail": str(data),
            "status_code": response.status_code,
            "errors": {},
        }

    response.data = payload
    return response
