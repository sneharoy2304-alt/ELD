"""One error shape, one client-side handler: {"error": {code, message, field}}."""
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_default


class ApiError(Exception):
    status = 400
    code = "bad_request"

    def __init__(self, message, field=None, status=None, code=None):
        self.message = message
        self.field = field
        if status is not None:
            self.status = status
        if code is not None:
            self.code = code
        super().__init__(message)


def api_error_response(code, message, field=None, status=400):
    body = {"error": {"code": code, "message": message, "field": field}}
    return Response(body, status=status)


def error_handler(exc, context):
    if isinstance(exc, ApiError):
        return api_error_response(exc.code, exc.message, exc.field, exc.status)
    response = drf_default(exc, context)
    if response is not None:
        response.data = {"error": {
            "code": "error",
            "message": str(response.data),
            "field": None,
        }}
    return response
