import base64
import json

from src.handlers import upload_image


def test_upload_image_handler_success(monkeypatch):
    def fake_upload_image_service(**kwargs):
        assert kwargs["user_id"] == "user-1"
        assert kwargs["title"] == "Sample image"
        assert kwargs["tags"] == ["sample", "test"]
        assert kwargs["image_bytes"] == b"image-bytes"
        assert kwargs["file_extension"] == "png"
        return "fixed-image-id", "images/fixed-image-id.png", "2026-03-08T00:00:00+00:00"

    monkeypatch.setattr(upload_image, "upload_image_service", fake_upload_image_service)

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
    def failing_upload_image_service(**kwargs):
        raise RuntimeError("service failure")

    monkeypatch.setattr(upload_image, "upload_image_service", failing_upload_image_service)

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
