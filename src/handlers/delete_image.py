import json
import logging

from src.services.image_service import delete_image as delete_image_service

logger = logging.getLogger(__name__)


def _response(status_code: int, body: dict) -> dict:
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def _get_image_id(event: dict) -> str:
    path_parameters = (event or {}).get("pathParameters") or {}
    image_id = path_parameters.get("imageId")
    if not isinstance(image_id, str) or not image_id.strip():
        raise ValueError("imageId is required.")
    return image_id.strip()


def handler(event, context):
    try:
        image_id = _get_image_id(event or {})
    except ValueError as exc:
        return _response(400, {"message": str(exc)})

    try:
        deleted = delete_image_service(image_id)
        if not deleted:
            return _response(404, {"message": "Image not found."})
    except Exception:
        logger.exception("Unexpected error while deleting image.")
        return _response(500, {"message": "Failed to delete image."})

    return _response(200, {"message": "Image deleted successfully"})
