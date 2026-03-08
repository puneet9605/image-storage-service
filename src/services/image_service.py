import uuid
import logging
from datetime import datetime, timezone

from boto3.dynamodb.conditions import Attr, Key

from src.config import DYNAMODB_TABLE_NAME, S3_BUCKET_NAME
from src.services.aws_clients import get_dynamodb_resource, get_s3_client

logger = logging.getLogger(__name__)


def upload_image(user_id: str, title: str, tags: list, image_bytes: bytes, file_extension: str):
    image_id = str(uuid.uuid4())
    s3_key = f"images/{image_id}.{file_extension}"
    created_at = datetime.now(timezone.utc).isoformat()

    s3_client = get_s3_client()
    dynamodb = get_dynamodb_resource()
    table = dynamodb.Table(DYNAMODB_TABLE_NAME)

    s3_client.put_object(
        Bucket=S3_BUCKET_NAME,
        Key=s3_key,
        Body=image_bytes,
    )
    try:
        table.put_item(
            Item={
                "imageId": image_id,
                "userId": user_id,
                "title": title,
                "tags": tags,
                "s3Key": s3_key,
                "createdAt": created_at,
            }
        )
    except Exception:
        try:
            s3_client.delete_object(Bucket=S3_BUCKET_NAME, Key=s3_key)
        except Exception:
            logger.exception("Failed to clean up S3 object after DynamoDB write failure.")
        raise

    return image_id, s3_key, created_at


def _to_image_metadata(item: dict) -> dict:
    return {
        "imageId": item.get("imageId"),
        "userId": item.get("userId"),
        "title": item.get("title"),
        "tags": item.get("tags", []),
        "s3Key": item.get("s3Key"),
        "createdAt": item.get("createdAt"),
    }


def list_images(limit: int, last_evaluated_key=None, user_id=None, tag=None):
    dynamodb = get_dynamodb_resource()
    table = dynamodb.Table(DYNAMODB_TABLE_NAME)

    if user_id:
        query_kwargs = {
            "IndexName": "userId-createdAt-index",
            "KeyConditionExpression": Key("userId").eq(user_id),
            "Limit": limit,
        }
        if last_evaluated_key:
            query_kwargs["ExclusiveStartKey"] = last_evaluated_key
        if tag:
            query_kwargs["FilterExpression"] = Attr("tags").contains(tag)

        result = table.query(**query_kwargs)
    else:
        scan_kwargs = {"Limit": limit}
        if last_evaluated_key:
            scan_kwargs["ExclusiveStartKey"] = last_evaluated_key
        if tag:
            scan_kwargs["FilterExpression"] = Attr("tags").contains(tag)

        result = table.scan(**scan_kwargs)

    items = [_to_image_metadata(item) for item in result.get("Items", [])]
    return items, result.get("LastEvaluatedKey")


def get_image(image_id: str):
    dynamodb = get_dynamodb_resource()
    s3_client = get_s3_client()
    table = dynamodb.Table(DYNAMODB_TABLE_NAME)

    result = table.get_item(Key={"imageId": image_id})
    item = result.get("Item")
    if not item:
        return None

    metadata = _to_image_metadata(item)
    download_url = s3_client.generate_presigned_url(
        "get_object",
        Params={"Bucket": S3_BUCKET_NAME, "Key": metadata["s3Key"]},
        ExpiresIn=3600,
    )

    return {
        **metadata,
        "downloadUrl": download_url,
    }


def delete_image(image_id: str) -> bool:
    dynamodb = get_dynamodb_resource()
    s3_client = get_s3_client()
    table = dynamodb.Table(DYNAMODB_TABLE_NAME)

    result = table.get_item(Key={"imageId": image_id})
    item = result.get("Item")
    if not item:
        return False

    metadata = _to_image_metadata(item)
    s3_client.delete_object(Bucket=S3_BUCKET_NAME, Key=metadata["s3Key"])
    table.delete_item(Key={"imageId": image_id})
    return True
