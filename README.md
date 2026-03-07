# Image Storage Service

This project implements a serverless backend service for uploading, storing, retrieving, and deleting images using AWS services such as S3, DynamoDB, API Gateway, and Lambda.

## Local Development

LocalStack is used to emulate AWS services locally during development.

Start LocalStack:
```bash
docker compose up -d
```

Stop LocalStack:
```bash
docker compose down
```

## Initialize Local Resources

```bash
docker compose up -d
chmod +x create_resources.sh
./create_resources.sh
```
