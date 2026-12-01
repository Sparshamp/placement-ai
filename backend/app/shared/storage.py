"""MinIO (S3-compatible) helpers for student resumes."""
from __future__ import annotations

import os
from functools import lru_cache

from botocore.client import Config
from dotenv import load_dotenv

load_dotenv()

MINIO_ENDPOINT = os.environ.get("MINIO_ENDPOINT", "localhost:9000")
MINIO_ROOT_USER = os.environ.get("MINIO_ROOT_USER", "minio_admin")
MINIO_ROOT_PASSWORD = os.environ.get("MINIO_ROOT_PASSWORD", "minio_password")
MINIO_RESUME_BUCKET = os.environ.get("MINIO_RESUME_BUCKET", "student-resumes")
MINIO_SECURE = os.environ.get("MINIO_SECURE", "false").lower() == "true"


@lru_cache(maxsize=1)
def get_s3_client():
    import boto3

    scheme = "https" if MINIO_SECURE else "http"
    return boto3.client(
        "s3",
        endpoint_url=f"{scheme}://{MINIO_ENDPOINT}",
        aws_access_key_id=MINIO_ROOT_USER,
        aws_secret_access_key=MINIO_ROOT_PASSWORD,
        config=Config(signature_version="s3v4"),
        region_name="us-east-1",
    )


def ensure_resume_bucket() -> None:
    s3 = get_s3_client()
    existing = [b["Name"] for b in s3.list_buckets().get("Buckets", [])]
    if MINIO_RESUME_BUCKET not in existing:
        s3.create_bucket(Bucket=MINIO_RESUME_BUCKET)


def put_resume(object_key: str, data: bytes, content_type: str, filename: str) -> str:
    ensure_resume_bucket()
    get_s3_client().put_object(
        Bucket=MINIO_RESUME_BUCKET,
        Key=object_key,
        Body=data,
        ContentType=content_type or "application/octet-stream",
        Metadata={"filename": filename[:200]},
    )
    return object_key


def get_resume(object_key: str) -> tuple[bytes, str]:
    resp = get_s3_client().get_object(Bucket=MINIO_RESUME_BUCKET, Key=object_key)
    body = resp["Body"].read()
    content_type = resp.get("ContentType") or "application/octet-stream"
    return body, content_type


def delete_resume(object_key: str) -> None:
    get_s3_client().delete_object(Bucket=MINIO_RESUME_BUCKET, Key=object_key)
