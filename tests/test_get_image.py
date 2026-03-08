import json

from src.handlers import get_image


def test_get_image_handler_returns_400_when_image_id_missing():
    response = get_image.handler({"pathParameters": {}}, None)
    assert response["statusCode"] == 400
    assert json.loads(response["body"])["message"] == "imageId is required."


def test_get_image_handler_returns_400_when_image_id_blank():
    response = get_image.handler({"pathParameters": {"imageId": "   "}}, None)
    assert response["statusCode"] == 400
    assert json.loads(response["body"])["message"] == "imageId is required."


def test_get_image_handler_returns_404_when_not_found(monkeypatch):
    monkeypatch.setattr(get_image, "get_image_service", lambda image_id: None)

    response = get_image.handler({"pathParameters": {"imageId": "img-1"}}, None)
    assert response["statusCode"] == 404
    assert json.loads(response["body"])["message"] == "Image not found."


def test_get_image_handler_returns_500_on_service_error(monkeypatch):
    def failing_service(image_id):
        raise RuntimeError("failure")

    monkeypatch.setattr(get_image, "get_image_service", failing_service)

    response = get_image.handler({"pathParameters": {"imageId": "img-1"}}, None)
    assert response["statusCode"] == 500
    assert json.loads(response["body"])["message"] == "Failed to get image."


def test_get_image_handler_returns_200_with_image_data(monkeypatch):
    image_data = {
        "imageId": "img-1",
        "userId": "user-1",
        "title": "Sample",
        "tags": ["cat"],
        "s3Key": "images/img-1.png",
        "createdAt": "2026-03-08T00:00:00+00:00",
        "downloadUrl": "https://example.local/presigned",
    }
    monkeypatch.setattr(get_image, "get_image_service", lambda image_id: image_data)

    response = get_image.handler({"pathParameters": {"imageId": "img-1"}}, None)
    assert response["statusCode"] == 200
    assert json.loads(response["body"]) == image_data
