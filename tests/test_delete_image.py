import json

from src.handlers import delete_image


def test_delete_image_handler_returns_400_when_image_id_missing():
    response = delete_image.handler({"pathParameters": {}}, None)
    assert response["statusCode"] == 400
    assert json.loads(response["body"])["message"] == "imageId is required."


def test_delete_image_handler_returns_400_when_image_id_blank():
    response = delete_image.handler({"pathParameters": {"imageId": "   "}}, None)
    assert response["statusCode"] == 400
    assert json.loads(response["body"])["message"] == "imageId is required."


def test_delete_image_handler_returns_404_when_not_found(monkeypatch):
    monkeypatch.setattr(delete_image, "delete_image_service", lambda image_id: False)

    response = delete_image.handler({"pathParameters": {"imageId": "img-1"}}, None)
    assert response["statusCode"] == 404
    assert json.loads(response["body"])["message"] == "Image not found."


def test_delete_image_handler_returns_500_on_service_error(monkeypatch):
    def failing_service(image_id):
        raise RuntimeError("failure")

    monkeypatch.setattr(delete_image, "delete_image_service", failing_service)

    response = delete_image.handler({"pathParameters": {"imageId": "img-1"}}, None)
    assert response["statusCode"] == 500
    assert json.loads(response["body"])["message"] == "Failed to delete image."


def test_delete_image_handler_returns_200_when_deleted(monkeypatch):
    monkeypatch.setattr(delete_image, "delete_image_service", lambda image_id: True)

    response = delete_image.handler({"pathParameters": {"imageId": "img-1"}}, None)
    assert response["statusCode"] == 200
    assert json.loads(response["body"]) == {"message": "Image deleted successfully"}
