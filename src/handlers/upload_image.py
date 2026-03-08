import base64
import json
import uuid
from datetime import datetime, timezone

from src.config import DYNAMODB_TABLE_NAME, S3_BUCKET_NAME
from src.services.aws_clients import get_dynamodb_resource, get_s3_client

ALLOWED_FILE_EXTENSIONS = {"jpg", "jpeg", "png", "gif"}
MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024


def _response(status_code: int, body: dict) -> dict:
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def _parse_body(event: dict) -> dict:
    body = event.get("body", {})
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except json.JSONDecodeError as exc:
            raise ValueError("Request body must be valid JSON.") from exc

    if not isinstance(body, dict):
        raise ValueError("Request body must be a JSON object.")

    return body


def _validate_input(payload: dict) -> dict:
    required_fields = ["userId", "title", "tags", "imageBase64", "fileExtension"]
    missing_fields = [field for field in required_fields if field not in payload]
    if missing_fields:
        raise ValueError(f"Missing required fields: {', '.join(missing_fields)}")

    user_id = payload["userId"]
    title = payload["title"]
    tags = payload["tags"]
    image_base64 = payload["imageBase64"]
    file_extension = str(payload["fileExtension"]).strip().lstrip(".").lower()

    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("userId must be a non-empty string.")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("title must be a non-empty string.")
    if not isinstance(tags, list):
        raise ValueError("tags must be an array.")
    if not all(isinstance(tag, str) for tag in tags):
        raise ValueError("tags must contain only strings.")
    if not isinstance(image_base64, str) or not image_base64.strip():
        raise ValueError("imageBase64 must be a non-empty base64 string.")
    if not file_extension:
        raise ValueError("fileExtension must be a non-empty string.")
    if file_extension not in ALLOWED_FILE_EXTENSIONS:
        raise ValueError(
            "fileExtension must be one of: jpg, jpeg, png, gif."
        )

    try:
        image_bytes = base64.b64decode(image_base64, validate=True)
    except Exception as exc:
        raise ValueError("imageBase64 is not valid base64.") from exc
    if len(image_bytes) > MAX_IMAGE_SIZE_BYTES:
        raise ValueError("Decoded image size exceeds 5 MB limit.")

    return {
        "userId": user_id.strip(),
        "title": title.strip(),
        "tags": tags,
        "imageBytes": image_bytes,
        "fileExtension": file_extension,
    }


def handler(event, context):
    try:
        payload = _parse_body(event or {})
        validated_data = _validate_input(payload)
    except ValueError as exc:
        return _response(400, {"message": str(exc)})

    image_id = str(uuid.uuid4())
    s3_key = f"images/{image_id}.{validated_data['fileExtension']}"
    created_at = datetime.now(timezone.utc).isoformat()

    try:
        s3_client = get_s3_client()
        dynamodb = get_dynamodb_resource()
        table = dynamodb.Table(DYNAMODB_TABLE_NAME)

        s3_client.put_object(
            Bucket=S3_BUCKET_NAME,
            Key=s3_key,
            Body=validated_data["imageBytes"],
        )
        try:
            table.put_item(
                Item={
                    "imageId": image_id,
                    "userId": validated_data["userId"],
                    "title": validated_data["title"],
                    "tags": validated_data["tags"],
                    "s3Key": s3_key,
                    "createdAt": created_at,
                }
            )
        except Exception:
            try:
                s3_client.delete_object(Bucket=S3_BUCKET_NAME, Key=s3_key)
            except Exception:
                pass
            return _response(500, {"message": "Failed to upload image."})
    except Exception:
        return _response(500, {"message": "Failed to upload image."})

    return _response(
        201,
        {"imageId": image_id, "message": "Image uploaded successfully"},
    )
