"""One isolated POST. The launcher owns validation, reservations and publication."""
import http.client
import json
import os
import sys


ERROR_FIELDS = {
    "type": ("invalid_request_error", "authentication_error", "permission_error", "rate_limit_error",
             "insufficient_quota", "service_unavailable_error", "server_error"),
    "code": ("unsupported_parameter", "unsupported_value", "unknown_parameter", "invalid_value",
             "invalid_type", "missing_required_parameter", "invalid_image", "invalid_image_format",
             "content_policy_violation", "moderation_blocked", "model_not_found", "invalid_api_key",
             "rate_limit_exceeded", "insufficient_quota", "credit_balance_exhausted",
             "project_spend_limit_exceeded", "organization_spend_limit_exceeded", "api_key_spend_limit_exceeded",
             "organization_usage_limit_exceeded", "slow_down", "server_is_overloaded"),
    "param": ("model", "prompt", "images", "store", "size", "n", "quality", "complexity", "moderation",
              "output_format", "output_compression", "background", "stream", "partial_images", "frame_count",
              "frame_duration_ms", "svg", "svg.model", "svg.reasoning", "svg.reasoning.effort"),
}


def known_error(error):
    if not isinstance(error, dict):
        return {}
    return {name: error[name] for name, choices in ERROR_FIELDS.items() if error.get(name) in choices}


def rejection(response):
    # Keep provider text inside the isolated process. Never forward a raw body.
    limit = 16 * 1024
    body = response.read(limit + 1)
    if len(body) > limit:
        return {}
    try:
        data = json.loads(body)
    except (ValueError, RecursionError):
        return {}
    return known_error(data.get("error")) if isinstance(data, dict) else {}


def main():
    endpoint = {"generate": "generations", "edit": "edits"}[sys.argv[1]]
    headers = {"Authorization": "Bearer " + os.environ.pop("OPENAI_API_KEY"),
               "Content-Type": "application/json"}
    connection = http.client.HTTPSConnection("api.openai.com", timeout=600)
    try:
        connection.request("POST", f"/v1/images/{endpoint}", sys.stdin.buffer.read(), headers)
        response = connection.getresponse()
        print(response.status, flush=True)
        if response.status == 200:
            while chunk := response.read1(65536):
                sys.stdout.buffer.write(chunk)
                sys.stdout.buffer.flush()
        elif 400 <= response.status <= 599:
            print(json.dumps(rejection(response)))
    finally:
        connection.close()


if __name__ == "__main__":
    main()
