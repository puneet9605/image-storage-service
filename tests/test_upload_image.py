import base64
import json

from src.handlers import upload_image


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


class FakeDynamoResource:
    def __init__(self, table):
        self._table = table
        self.table_names = []

    def Table(self, table_name):
        self.table_names.append(table_name)
        return self._table


def test_upload_image_handler_success(monkeypatch):
    fake_s3 = FakeS3Client()
    fake_table = FakeDynamoTable()
    fake_dynamo = FakeDynamoResource(fake_table)

    monkeypatch.setattr(upload_image, "get_s3_client", lambda: fake_s3)
    monkeypatch.setattr(upload_image, "get_dynamodb_resource", lambda: fake_dynamo)
    monkeypatch.setattr(upload_image.uuid, "uuid4", lambda: "fixed-image-id")

    payload = {
        "userId": "user-1",
        "title": "Sample image",
        "tags": ["sample", "test"],
        "imageBase64": base64.b64encode(b"image-bytes").decode("utf-8"),
        "fileExtension": "png",
    }
    event = {"body": json.dumps(payload)}

    response = upload_image.handler(event, None)

    assert response["statusCode"] == 201
    body = json.loads(response["body"])
    assert body == {
        "imageId": "fixed-image-id",
        "message": "Image uploaded successfully",
    }

    assert len(fake_s3.put_object_calls) == 1
    s3_call = fake_s3.put_object_calls[0]
    assert s3_call["Bucket"] == "image-service-bucket"
    assert s3_call["Key"] == "images/fixed-image-id.png"
    assert s3_call["Body"] == b"image-bytes"

    assert fake_dynamo.table_names == ["Images"]
    assert len(fake_table.put_item_calls) == 1
    item = fake_table.put_item_calls[0]["Item"]
    assert item["imageId"] == "fixed-image-id"
    assert item["userId"] == "user-1"
    assert item["title"] == "Sample image"
    assert item["tags"] == ["sample", "test"]
    assert item["s3Key"] == "images/fixed-image-id.png"
    assert isinstance(item["createdAt"], str)


def test_upload_image_handler_invalid_json():
    response = upload_image.handler({"body": "{invalid"}, None)
    assert response["statusCode"] == 400
    assert "valid JSON" in json.loads(response["body"])["message"]


def test_upload_image_handler_missing_fields():
    response = upload_image.handler({"body": json.dumps({"userId": "u1"})}, None)
    assert response["statusCode"] == 400
    assert "Missing required fields" in json.loads(response["body"])["message"]


def test_upload_image_handler_invalid_base64():
    event = {
        "body": json.dumps(
            {
                "userId": "u1",
                "title": "t1",
                "tags": [],
                "imageBase64": "not-base64",
                "fileExtension": "jpg",
            }
        )
    }

    response = upload_image.handler(event, None)
    assert response["statusCode"] == 400
    assert "not valid base64" in json.loads(response["body"])["message"]


def test_upload_image_handler_invalid_file_extension():
    event = {
        "body": json.dumps(
            {
                "userId": "u1",
                "title": "t1",
                "tags": [],
                "imageBase64": base64.b64encode(b"image-bytes").decode("utf-8"),
                "fileExtension": "bmp",
            }
        )
    }

    response = upload_image.handler(event, None)
    assert response["statusCode"] == 400
    assert "must be one of: jpg, jpeg, png, gif" in json.loads(response["body"])["message"]


def test_upload_image_handler_rejects_image_larger_than_5mb():
    oversized_bytes = b"a" * (5 * 1024 * 1024 + 1)
    event = {
        "body": json.dumps(
            {
                "userId": "u1",
                "title": "t1",
                "tags": [],
                "imageBase64": base64.b64encode(oversized_bytes).decode("utf-8"),
                "fileExtension": "jpg",
            }
        )
    }

    response = upload_image.handler(event, None)
    assert response["statusCode"] == 400
    assert "exceeds 5 MB limit" in json.loads(response["body"])["message"]


def test_upload_image_handler_returns_500_on_s3_failure(monkeypatch):
    class FailingS3Client:
        def put_object(self, **kwargs):
            raise RuntimeError("s3 failure")

    fake_table = FakeDynamoTable()
    fake_dynamo = FakeDynamoResource(fake_table)

    monkeypatch.setattr(upload_image, "get_s3_client", lambda: FailingS3Client())
    monkeypatch.setattr(upload_image, "get_dynamodb_resource", lambda: fake_dynamo)

    payload = {
        "userId": "user-1",
        "title": "Sample image",
        "tags": [],
        "imageBase64": base64.b64encode(b"image-bytes").decode("utf-8"),
        "fileExtension": "png",
    }
    event = {"body": json.dumps(payload)}

    response = upload_image.handler(event, None)
    assert response["statusCode"] == 500
    assert json.loads(response["body"])["message"] == "Failed to upload image."


def test_upload_image_handler_cleans_up_s3_if_dynamodb_write_fails(monkeypatch):
    class FailingDynamoTable:
        def put_item(self, **kwargs):
            raise RuntimeError("ddb failure")

    fake_s3 = FakeS3Client()
    fake_dynamo = FakeDynamoResource(FailingDynamoTable())

    monkeypatch.setattr(upload_image, "get_s3_client", lambda: fake_s3)
    monkeypatch.setattr(upload_image, "get_dynamodb_resource", lambda: fake_dynamo)
    monkeypatch.setattr(upload_image.uuid, "uuid4", lambda: "fixed-image-id")

    payload = {
        "userId": "user-1",
        "title": "Sample image",
        "tags": [],
        "imageBase64": base64.b64encode(b"image-bytes").decode("utf-8"),
        "fileExtension": "png",
    }
    event = {"body": json.dumps(payload)}

    response = upload_image.handler(event, None)

    assert response["statusCode"] == 500
    assert len(fake_s3.put_object_calls) == 1
    assert len(fake_s3.delete_object_calls) == 1
    assert fake_s3.delete_object_calls[0] == {
        "Bucket": "image-service-bucket",
        "Key": "images/fixed-image-id.png",
    }
