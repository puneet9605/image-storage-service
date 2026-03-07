#!/usr/bin/env bash

set -euo pipefail

ENDPOINT_URL="http://localhost:4566"
REGION="us-east-1"
BUCKET_NAME="image-service-bucket"
TABLE_NAME="Images"

echo "Initializing LocalStack resources..."
echo "Endpoint: ${ENDPOINT_URL}"
echo "Region: ${REGION}"

echo "Checking S3 bucket: ${BUCKET_NAME}"
if aws --endpoint-url "${ENDPOINT_URL}" --region "${REGION}" s3api head-bucket --bucket "${BUCKET_NAME}" >/dev/null 2>&1; then
  echo "S3 bucket already exists: ${BUCKET_NAME}"
else
  echo "Creating S3 bucket: ${BUCKET_NAME}"
  aws --endpoint-url "${ENDPOINT_URL}" --region "${REGION}" s3api create-bucket \
    --bucket "${BUCKET_NAME}" >/dev/null
  echo "S3 bucket created: ${BUCKET_NAME}"
fi

echo "Checking DynamoDB table: ${TABLE_NAME}"
if aws --endpoint-url "${ENDPOINT_URL}" --region "${REGION}" dynamodb describe-table --table-name "${TABLE_NAME}" >/dev/null 2>&1; then
  echo "DynamoDB table already exists: ${TABLE_NAME}"
else
  echo "Creating DynamoDB table: ${TABLE_NAME}"
  aws --endpoint-url "${ENDPOINT_URL}" --region "${REGION}" dynamodb create-table \
    --table-name "${TABLE_NAME}" \
    --attribute-definitions \
      AttributeName=imageId,AttributeType=S \
      AttributeName=userId,AttributeType=S \
      AttributeName=createdAt,AttributeType=S \
    --key-schema \
      AttributeName=imageId,KeyType=HASH \
    --billing-mode PAY_PER_REQUEST \
    --global-secondary-indexes \
      "IndexName=userId-createdAt-index,KeySchema=[{AttributeName=userId,KeyType=HASH},{AttributeName=createdAt,KeyType=RANGE}],Projection={ProjectionType=ALL}" \
    >/dev/null

  aws --endpoint-url "${ENDPOINT_URL}" --region "${REGION}" dynamodb wait table-exists \
    --table-name "${TABLE_NAME}"
  echo "DynamoDB table created: ${TABLE_NAME}"
fi

echo "Local resource initialization complete."
