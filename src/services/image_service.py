import uuid
from datetime import datetime, timezone

from src.config import DYNAMODB_TABLE_NAME, S3_BUCKET_NAME
from src.services.aws_clients import get_dynamodb_resource, get_s3_client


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
            pass
        raise

    return image_id, s3_key, created_at
