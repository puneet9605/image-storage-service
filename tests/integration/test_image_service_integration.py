import uuid

import pytest
from botocore.exceptions import ClientError

from src.config import DYNAMODB_TABLE_NAME, S3_BUCKET_NAME
from src.services.aws_clients import get_dynamodb_resource, get_s3_client
from src.services.image_service import delete_image, get_image, list_images, upload_image

pytestmark = pytest.mark.integration

TEST_TITLE_PREFIX = "it-"


def _iter_table_items(table):
    scan_kwargs = {}
    while True:
        response = table.scan(**scan_kwargs)
        for item in response.get("Items", []):
            yield item
        last_key = response.get("LastEvaluatedKey")
        if not last_key:
            break
        scan_kwargs["ExclusiveStartKey"] = last_key


def _cleanup_integration_data():
    s3_client = get_s3_client()
    dynamodb = get_dynamodb_resource()
    table = dynamodb.Table(DYNAMODB_TABLE_NAME)

    for item in _iter_table_items(table):
        if not str(item.get("title", "")).startswith(TEST_TITLE_PREFIX):
            continue

        image_id = item.get("imageId")
        s3_key = item.get("s3Key")
        if image_id:
            table.delete_item(Key={"imageId": image_id})
        if s3_key:
            try:
                s3_client.delete_object(Bucket=S3_BUCKET_NAME, Key=s3_key)
            except Exception:
                pass


@pytest.fixture(autouse=True)
def cleanup_before_and_after():
    _cleanup_integration_data()
    yield
    _cleanup_integration_data()


def test_upload_image_integration():
    s3_client = get_s3_client()
    dynamodb = get_dynamodb_resource()
    table = dynamodb.Table(DYNAMODB_TABLE_NAME)

    suffix = uuid.uuid4().hex
    image_id, s3_key, _created_at = upload_image(
        user_id=f"user-{suffix}",
        title=f"{TEST_TITLE_PREFIX}upload-{suffix}",
        tags=["integration", "upload"],
        image_bytes=b"integration-image-bytes",
        file_extension="png",
    )

    assert image_id

    s3_client.head_object(Bucket=S3_BUCKET_NAME, Key=s3_key)
    item = table.get_item(Key={"imageId": image_id}).get("Item")
    assert item is not None


def test_get_image_integration():
    suffix = uuid.uuid4().hex
    expected_user_id = f"user-{suffix}"
    expected_title = f"{TEST_TITLE_PREFIX}get-{suffix}"
    expected_tags = ["integration", "get"]

    image_id, s3_key, created_at = upload_image(
        user_id=expected_user_id,
        title=expected_title,
        tags=expected_tags,
        image_bytes=b"integration-image-bytes",
        file_extension="jpg",
    )

    result = get_image(image_id)

    assert result is not None
    assert result["imageId"] == image_id
    assert result["userId"] == expected_user_id
    assert result["title"] == expected_title
    assert result["tags"] == expected_tags
    assert result["s3Key"] == s3_key
    assert result["createdAt"] == created_at
    assert result["downloadUrl"]


def test_list_images_integration():
    suffix = uuid.uuid4().hex
    target_user = f"user-target-{suffix}"
    other_user = f"user-other-{suffix}"

    upload_image(
        user_id=target_user,
        title=f"{TEST_TITLE_PREFIX}list-1-{suffix}",
        tags=["integration", "list"],
        image_bytes=b"img-1",
        file_extension="png",
    )
    upload_image(
        user_id=target_user,
        title=f"{TEST_TITLE_PREFIX}list-2-{suffix}",
        tags=["integration", "list"],
        image_bytes=b"img-2",
        file_extension="png",
    )
    upload_image(
        user_id=other_user,
        title=f"{TEST_TITLE_PREFIX}list-3-{suffix}",
        tags=["integration", "list"],
        image_bytes=b"img-3",
        file_extension="png",
    )

    items, _last_key = list_images(limit=50, user_id=target_user)

    assert len(items) >= 2
    assert all(item["userId"] == target_user for item in items)


def test_delete_image_integration():
    s3_client = get_s3_client()
    dynamodb = get_dynamodb_resource()
    table = dynamodb.Table(DYNAMODB_TABLE_NAME)

    suffix = uuid.uuid4().hex
    image_id, s3_key, _created_at = upload_image(
        user_id=f"user-{suffix}",
        title=f"{TEST_TITLE_PREFIX}delete-{suffix}",
        tags=["integration", "delete"],
        image_bytes=b"delete-me",
        file_extension="gif",
    )

    deleted = delete_image(image_id)
    assert deleted is True

    item = table.get_item(Key={"imageId": image_id}).get("Item")
    assert item is None

    with pytest.raises(ClientError):
        s3_client.head_object(Bucket=S3_BUCKET_NAME, Key=s3_key)
