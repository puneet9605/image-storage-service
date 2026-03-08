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

    def put_item(self, **kwargs):
        self.put_item_calls.append(kwargs)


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
