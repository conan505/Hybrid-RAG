"""Cloudflare R2 storage service.

R2 is S3-compatible, so we use boto3 with a custom endpoint.
Why R2? $0 egress fees (vs S3's expensive egress).
"""

import uuid
from datetime import datetime

import boto3
from botocore.config import Config

from app.config import get_settings

# Global client - reused across requests
_s3_client = None


def get_r2_client():
    """Get or create R2 client.
    
    Uses boto3 (AWS SDK) with Cloudflare's S3-compatible endpoint.
    """
    global _s3_client
    
    if _s3_client is None:
        settings = get_settings()
        
        if not all([
            settings.r2_account_id,
            settings.r2_access_key_id,
            settings.r2_secret_access_key,
        ]):
            raise RuntimeError("R2 credentials not configured")
        
        _s3_client = boto3.client(
            "s3",
            endpoint_url=f"https://{settings.r2_account_id}.r2.cloudflarestorage.com",
            aws_access_key_id=settings.r2_access_key_id,
            aws_secret_access_key=settings.r2_secret_access_key,
            config=Config(
                signature_version="s3v4",
                retries={"max_attempts": 3, "mode": "standard"},
            ),
        )
    
    return _s3_client


def generate_r2_key(filename: str) -> str:
    """Generate a unique R2 object key.
    
    Format: documents/2024/01/15/{uuid}_{filename}
    
    Why this structure?
    - documents/ prefix groups all uploads
    - Date folders help with organization and lifecycle rules
    - UUID prefix prevents collisions if same filename uploaded twice
    """
    now = datetime.utcnow()
    unique_id = str(uuid.uuid4())[:8]  # First 8 chars of UUID
    
    # Sanitize filename (basic - remove path separators)
    safe_filename = filename.replace("/", "_").replace("\\", "_")
    
    return f"documents/{now.year}/{now.month:02d}/{now.day:02d}/{unique_id}_{safe_filename}"


async def upload_to_r2(
    file_content: bytes,
    filename: str,
    content_type: str,
) -> str:
    """Upload a file to R2.
    
    Args:
        file_content: Raw file bytes
        filename: Original filename (used to generate key)
        content_type: MIME type (e.g., application/pdf)
    
    Returns:
        The R2 object key (path) where file was stored
    
    Note: boto3 is synchronous, but upload is fast enough
    that we don't need to run in thread pool for MVP.
    For production, consider using aioboto3.
    """
    settings = get_settings()
    client = get_r2_client()
    
    r2_key = generate_r2_key(filename)
    
    client.put_object(
        Bucket=settings.r2_bucket_name,
        Key=r2_key,
        Body=file_content,
        ContentType=content_type,
    )
    
    return r2_key


async def download_from_r2(r2_key: str) -> bytes:
    """Download a file from R2.
    
    Args:
        r2_key: The object key (path) in R2
    
    Returns:
        Raw file bytes
    """
    settings = get_settings()
    client = get_r2_client()
    
    response = client.get_object(
        Bucket=settings.r2_bucket_name,
        Key=r2_key,
    )
    
    return response["Body"].read()


async def delete_from_r2(r2_key: str) -> None:
    """Delete a file from R2.
    
    Args:
        r2_key: The object key (path) to delete
    """
    settings = get_settings()
    client = get_r2_client()
    
    client.delete_object(
        Bucket=settings.r2_bucket_name,
        Key=r2_key,
    )

