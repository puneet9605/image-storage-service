import pytest

from src.services import image_service


class FakeS3Client:
    def __init__(self):
        self.put_object_calls = []
        self.delete_object_calls = []

    def put_object(self, **kwargs):
        self.put_object_calls.append(kwargs)

    def delete_object(self, **kwargs):
        self.delete_object_calls.append(kwargs)


class FakeDynamoTable:
    def __init__(self):
        self.put_item_calls = []
        self.query_calls = []
        self.scan_calls = []
        self.query_result = {"Items": []}
        self.scan_result = {"Items": []}

    def put_item(self, **kwargs):
        self.put_item_calls.append(kwargs)

    def query(self, **kwargs):
        self.query_calls.append(kwargs)
        return self.query_result

    def scan(self, **kwargs):
        self.scan_calls.append(kwargs)
        return self.scan_result


class FailingDynamoTable:
    def put_item(self, **kwargs):
        raise RuntimeError("ddb failure")


class FakeDynamoResource:
    def __init__(self, table):
        self._table = table
        self.table_names = []

    def Table(self, table_name):
        self.table_names.append(table_name)
        return self._table


def test_upload_image_service_success(monkeypatch):
    fake_s3 = FakeS3Client()
    fake_table = FakeDynamoTable()
    fake_dynamo = FakeDynamoResource(fake_table)

    monkeypatch.setattr(image_service, "get_s3_client", lambda: fake_s3)
    monkeypatch.setattr(image_service, "get_dynamodb_resource", lambda: fake_dynamo)
    monkeypatch.setattr(image_service.uuid, "uuid4", lambda: "fixed-image-id")

    image_id, s3_key, created_at = image_service.upload_image(
        user_id="user-1",
        title="Sample image",
        tags=["sample"],
        image_bytes=b"image-bytes",
        file_extension="png",
    )

    assert image_id == "fixed-image-id"
    assert s3_key == "images/fixed-image-id.png"
    assert isinstance(created_at, str)
    assert fake_dynamo.table_names == ["Images"]
    assert len(fake_s3.put_object_calls) == 1
    assert fake_s3.put_object_calls[0] == {
        "Bucket": "image-service-bucket",
        "Key": "images/fixed-image-id.png",
        "Body": b"image-bytes",
    }
    assert len(fake_table.put_item_calls) == 1
    assert fake_table.put_item_calls[0]["Item"]["imageId"] == "fixed-image-id"


def test_upload_image_service_cleans_up_s3_on_dynamodb_failure(monkeypatch):
    fake_s3 = FakeS3Client()
    fake_dynamo = FakeDynamoResource(FailingDynamoTable())

    monkeypatch.setattr(image_service, "get_s3_client", lambda: fake_s3)
    monkeypatch.setattr(image_service, "get_dynamodb_resource", lambda: fake_dynamo)
    monkeypatch.setattr(image_service.uuid, "uuid4", lambda: "fixed-image-id")

    with pytest.raises(RuntimeError):
        image_service.upload_image(
            user_id="user-1",
            title="Sample image",
            tags=[],
            image_bytes=b"image-bytes",
            file_extension="png",
        )

    assert len(fake_s3.put_object_calls) == 1
    assert len(fake_s3.delete_object_calls) == 1
    assert fake_s3.delete_object_calls[0] == {
        "Bucket": "image-service-bucket",
        "Key": "images/fixed-image-id.png",
    }


def test_list_images_service_uses_scan_without_filters(monkeypatch):
    fake_table = FakeDynamoTable()
    fake_table.scan_result = {
        "Items": [
            {
                "imageId": "img-1",
                "userId": "user-1",
                "title": "t1",
                "tags": ["a"],
                "s3Key": "images/img-1.png",
                "createdAt": "2026-03-08T00:00:00+00:00",
                "extraField": "ignored",
            }
        ],
        "LastEvaluatedKey": {"imageId": "img-1"},
    }
    fake_dynamo = FakeDynamoResource(fake_table)
    monkeypatch.setattr(image_service, "get_dynamodb_resource", lambda: fake_dynamo)

    items, last_key = image_service.list_images(limit=20)

    assert fake_dynamo.table_names == ["Images"]
    assert len(fake_table.scan_calls) == 1
    assert fake_table.scan_calls[0]["Limit"] == 20
    assert items == [
        {
            "imageId": "img-1",
            "userId": "user-1",
            "title": "t1",
            "tags": ["a"],
            "s3Key": "images/img-1.png",
            "createdAt": "2026-03-08T00:00:00+00:00",
        }
    ]
    assert last_key == {"imageId": "img-1"}


def test_list_images_service_uses_query_for_user_id(monkeypatch):
    fake_table = FakeDynamoTable()
    fake_table.query_result = {"Items": [], "LastEvaluatedKey": None}
    fake_dynamo = FakeDynamoResource(fake_table)
    monkeypatch.setattr(image_service, "get_dynamodb_resource", lambda: fake_dynamo)

    last_key = {"imageId": "img-20"}
    image_service.list_images(limit=10, user_id="user-1", last_evaluated_key=last_key)

    assert len(fake_table.query_calls) == 1
    query_call = fake_table.query_calls[0]
    assert query_call["IndexName"] == "userId-createdAt-index"
    assert query_call["Limit"] == 10
    assert query_call["ExclusiveStartKey"] == last_key
    assert "KeyConditionExpression" in query_call
    assert "FilterExpression" not in query_call
    assert len(fake_table.scan_calls) == 0


def test_list_images_service_applies_tag_filter_with_user_id(monkeypatch):
    fake_table = FakeDynamoTable()
    fake_dynamo = FakeDynamoResource(fake_table)
    monkeypatch.setattr(image_service, "get_dynamodb_resource", lambda: fake_dynamo)

    image_service.list_images(limit=5, user_id="user-1", tag="cat")

    assert len(fake_table.query_calls) == 1
    query_call = fake_table.query_calls[0]
    assert "FilterExpression" in query_call
    assert len(fake_table.scan_calls) == 0


def test_list_images_service_uses_scan_with_tag_only(monkeypatch):
    fake_table = FakeDynamoTable()
    fake_dynamo = FakeDynamoResource(fake_table)
    monkeypatch.setattr(image_service, "get_dynamodb_resource", lambda: fake_dynamo)

    image_service.list_images(limit=15, tag="cat")

    assert len(fake_table.scan_calls) == 1
    scan_call = fake_table.scan_calls[0]
    assert scan_call["Limit"] == 15
    assert "FilterExpression" in scan_call
    assert len(fake_table.query_calls) == 0
