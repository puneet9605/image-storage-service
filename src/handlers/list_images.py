import base64
import json
import logging

from src.services.image_service import list_images as list_images_service

logger = logging.getLogger(__name__)


def _response(status_code: int, body: dict) -> dict:
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def _parse_limit(query_params: dict) -> int:
    raw_limit = query_params.get("limit")
    if raw_limit in (None, ""):
        return 20

    try:
        limit = int(raw_limit)
    except (TypeError, ValueError) as exc:
        raise ValueError("limit must be a positive integer.") from exc

    if limit <= 0:
        raise ValueError("limit must be a positive integer.")

    return limit


def _decode_pagination_token(encoded_token):
    if not encoded_token:
        return None

    try:
        decoded_bytes = base64.b64decode(encoded_token)
        decoded = json.loads(decoded_bytes.decode("utf-8"))
    except Exception as exc:
        raise ValueError("lastEvaluatedKey must be a valid base64-encoded JSON string.") from exc

    if not isinstance(decoded, dict):
        raise ValueError("lastEvaluatedKey must decode to a JSON object.")

    return decoded


def _encode_pagination_token(last_evaluated_key):
    if not last_evaluated_key:
        return None

    token_json = json.dumps(last_evaluated_key)
    return base64.b64encode(token_json.encode("utf-8")).decode("utf-8")


def handler(event, context):
    query_params = (event or {}).get("queryStringParameters") or {}

    user_id = query_params.get("userId") or None
    tag = query_params.get("tag") or None

    try:
        limit = _parse_limit(query_params)
        last_evaluated_key = _decode_pagination_token(query_params.get("lastEvaluatedKey"))
    except ValueError as exc:
        return _response(400, {"message": str(exc)})

    try:
        items, next_key = list_images_service(
            limit=limit,
            last_evaluated_key=last_evaluated_key,
            user_id=user_id,
            tag=tag,
        )
    except Exception:
        logger.exception("Unexpected error while listing images.")
        return _response(500, {"message": "Failed to list images."})

    return _response(
        200,
        {
            "items": items,
            "lastEvaluatedKey": _encode_pagination_token(next_key),
        },
    )
