# Image Storage Service

## Project Overview
Image Storage Service is a backend API for uploading, listing, retrieving, and deleting images.

- Image binary data is stored in Amazon S3.
- Image metadata is stored in Amazon DynamoDB.
- The project runs locally against LocalStack for development and testing.

## Architecture Overview
The codebase follows a simple layered architecture:

`handlers -> service layer -> AWS clients`

- **Handlers (`src/handlers`)**: Lambda-style request parsing, input validation, and HTTP response formatting.
- **Service layer (`src/services/image_service.py`)**: Core business workflows for upload, list, get, and delete.
- **AWS clients (`src/services/aws_clients.py`)**: Centralized boto3 client/resource creation using environment-driven config.

## Metadata Model
Each image metadata record in DynamoDB (`Images` table) uses this structure:

- `imageId` (partition key)
- `userId`
- `title`
- `tags`
- `s3Key`
- `createdAt`

## API Endpoints
### POST /images
Uploads an image and stores metadata.

Request body:
```json
{
  "userId": "user-123",
  "title": "Sunset",
  "tags": ["nature", "travel"],
  "imageBase64": "iVBORw0KGgoAAAANSUhEUgAA...",
  "fileExtension": "png"
}
```

Success response (`201`):
```json
{
  "imageId": "b0f4c6e8-1a34-4fca-a5e8-0a7d0f0b2abc",
  "message": "Image uploaded successfully"
}
```

### GET /images
Lists image metadata with optional filters and pagination.

Query parameters:
- `userId` (optional)
- `tag` (optional)
- `limit` (optional, default `20`)
- `lastEvaluatedKey` (optional, base64-encoded JSON token)

Example response (`200`):
```json
{
  "items": [
    {
      "imageId": "b0f4c6e8-1a34-4fca-a5e8-0a7d0f0b2abc",
      "userId": "user-123",
      "title": "Sunset",
      "tags": ["nature", "travel"],
      "s3Key": "images/b0f4c6e8-1a34-4fca-a5e8-0a7d0f0b2abc.png",
      "createdAt": "2026-03-08T12:00:00+00:00"
    }
  ],
  "lastEvaluatedKey": "eyJpbWFnZUlkIjogImIwZjRjNmU4LTFhMzQtNGZjYS1hNWU4LTBhN2QwZjBiMmFiYyJ9"
}
```

### GET /images/{imageId}
Retrieves image metadata and a presigned download URL.

Success response (`200`):
```json
{
  "imageId": "b0f4c6e8-1a34-4fca-a5e8-0a7d0f0b2abc",
  "userId": "user-123",
  "title": "Sunset",
  "tags": ["nature", "travel"],
  "s3Key": "images/b0f4c6e8-1a34-4fca-a5e8-0a7d0f0b2abc.png",
  "createdAt": "2026-03-08T12:00:00+00:00",
  "downloadUrl": "https://..."
}
```

Not found (`404`):
```json
{
  "message": "Image not found."
}
```

### DELETE /images/{imageId}
Deletes the S3 object and DynamoDB metadata record.

Success response (`200`):
```json
{
  "message": "Image deleted successfully"
}
```

## Pagination
`GET /images` supports DynamoDB-style pagination:

- `limit`: maximum number of items to return (must be a positive integer).
- `lastEvaluatedKey`: opaque continuation token returned by the previous page.
- The token is a base64-encoded JSON representation of DynamoDB `LastEvaluatedKey`.

Use the returned `lastEvaluatedKey` in the next request to continue scanning/querying.

## Local Development
### Prerequisites
- Python 3.10+
- Docker Desktop
- LocalStack (via Docker Compose)
- AWS CLI

### Setup
```bash
docker compose up -d
chmod +x create_resources.sh
./create_resources.sh
```

Install Python dependencies:
```bash
pip install -r requirements.txt
```

## Testing
### Unit tests
Unit tests cover:
- handler behavior and response mapping
- input validation and error handling
- service logic with mocked AWS dependencies

Run:
```bash
pytest
```

### Integration tests
Integration tests run against LocalStack and validate real S3 + DynamoDB operations at the service layer.

Run:
```bash
pytest -m integration
```

## Logging
The project uses Python module-level logging (`logging.getLogger(__name__)`).

Handlers log unexpected exceptions with `logger.exception(...)`. Service-level cleanup failures are also logged. In a real AWS deployment, these logs would flow to CloudWatch.

## Design Decisions
- **Base64 uploads**: keeps the initial API contract simple for Lambda-style JSON payloads.
- **UUID image IDs**: avoids collisions and removes centralized ID coordination.
- **S3 object key pattern**: `images/{imageId}.{fileExtension}` for predictable object naming.
- **DynamoDB secondary index**: `userId-createdAt-index` supports user-centric listing efficiently.
- **Tag filtering**: implemented as DynamoDB filter expression on list operations.

## Future Improvements
- Add authentication/authorization per user.
- Improve tag querying with a dedicated tag index strategy.
- Generate and store thumbnails for faster UI rendering.
- Add S3 lifecycle policies for archival/cleanup.
- Serve downloads through CDN distribution.
