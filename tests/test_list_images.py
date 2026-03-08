import base64
import json

from src.handlers import list_images


def _encode_token(value: dict) -> str:
    return base64.b64encode(json.dumps(value).encode("utf-8")).decode("utf-8")


def test_list_images_handler_success_defaults(monkeypatch):
    def fake_list_images_service(**kwargs):
        assert kwargs["limit"] == 20
        assert kwargs["last_evaluated_key"] is None
        assert kwargs["user_id"] is None
        assert kwargs["tag"] is None
        return [{"imageId": "img-1"}], {"imageId": "img-1"}

    monkeypatch.setattr(list_images, "list_images_service", fake_list_images_service)

    response = list_images.handler({}, None)

    assert response["statusCode"] == 200
    body = json.loads(response["body"])
    assert body["items"] == [{"imageId": "img-1"}]
    assert json.loads(base64.b64decode(body["lastEvaluatedKey"]).decode("utf-8")) == {
        "imageId": "img-1"
    }


def test_list_images_handler_passes_filters_and_pagination(monkeypatch):
    expected_last_key = {"imageId": "img-2"}
    encoded_last_key = _encode_token(expected_last_key)

    def fake_list_images_service(**kwargs):
        assert kwargs["limit"] == 5
        assert kwargs["last_evaluated_key"] == expected_last_key
        assert kwargs["user_id"] == "user-1"
        assert kwargs["tag"] == "cat"
        return [], None

    monkeypatch.setattr(list_images, "list_images_service", fake_list_images_service)

    response = list_images.handler(
        {
            "queryStringParameters": {
                "limit": "5",
                "lastEvaluatedKey": encoded_last_key,
                "userId": "user-1",
                "tag": "cat",
            }
        },
        None,
    )

    assert response["statusCode"] == 200
    body = json.loads(response["body"])
    assert body["items"] == []
    assert body["lastEvaluatedKey"] is None


def test_list_images_handler_rejects_invalid_limit():
    response = list_images.handler({"queryStringParameters": {"limit": "0"}}, None)
    assert response["statusCode"] == 400
    assert "positive integer" in json.loads(response["body"])["message"]


def test_list_images_handler_rejects_invalid_pagination_token():
    response = list_images.handler(
        {"queryStringParameters": {"lastEvaluatedKey": "not-valid-base64"}},
        None,
    )
    assert response["statusCode"] == 400
    assert "base64-encoded JSON" in json.loads(response["body"])["message"]


def test_list_images_handler_returns_500_on_service_error(monkeypatch):
    def failing_service(**kwargs):
        raise RuntimeError("service failure")

    monkeypatch.setattr(list_images, "list_images_service", failing_service)

    response = list_images.handler({}, None)
    assert response["statusCode"] == 500
    assert json.loads(response["body"])["message"] == "Failed to list images."
