import boto3
import os

from src.config import AWS_ENDPOINT_URL, AWS_REGION


def _credentials_kwargs() -> dict:
    access_key_id = os.getenv("AWS_ACCESS_KEY_ID")
    secret_access_key = os.getenv("AWS_SECRET_ACCESS_KEY")
    session_token = os.getenv("AWS_SESSION_TOKEN")

    if (access_key_id and not secret_access_key) or (secret_access_key and not access_key_id):
        raise RuntimeError(
            "Both AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY must be set together."
        )

    credentials_config = {}
    if access_key_id and secret_access_key:
        credentials_config["aws_access_key_id"] = access_key_id
        credentials_config["aws_secret_access_key"] = secret_access_key
        if session_token:
            credentials_config["aws_session_token"] = session_token

    return credentials_config


def _client_kwargs() -> dict:
    client_config = {
        "region_name": AWS_REGION,
        "endpoint_url": AWS_ENDPOINT_URL,
        **_credentials_kwargs(),
    }
    return client_config


def get_s3_client():
    try:
        return boto3.client("s3", **_client_kwargs())
    except Exception as exc:
        raise RuntimeError("Failed to create S3 client") from exc


def get_dynamodb_resource():
    try:
        return boto3.resource("dynamodb", **_client_kwargs())
    except Exception as exc:
        raise RuntimeError("Failed to create DynamoDB resource") from exc
