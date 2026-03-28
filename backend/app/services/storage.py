"""Cloud Storage service for audio and report files (Phase 9)."""

import logging
import uuid
from typing import Optional

logger = logging.getLogger(__name__)


def upload_audio_to_gcs(
    bucket_name: str,
    audio_bytes: bytes,
    content_type: str = "audio/webm",
    prefix: str = "audio",
) -> str:
    """
    Upload audio bytes to GCS. Returns the gs:// URL.
    Path: {prefix}/{uuid}.webm
    """
    try:
        from google.cloud import storage

        client = storage.Client()
        bucket = client.bucket(bucket_name)
        blob_name = f"{prefix}/{uuid.uuid4().hex}.webm"
        blob = bucket.blob(blob_name)
        blob.upload_from_string(
            audio_bytes,
            content_type=content_type,
        )
        return f"gs://{bucket_name}/{blob_name}"
    except ImportError:
        logger.warning("google-cloud-storage not installed")
        raise RuntimeError("GCS not available: pip install google-cloud-storage") from None
    except Exception as e:
        logger.exception("GCS upload failed: %s", e)
        raise RuntimeError(f"GCS upload failed: {e}") from e


def upload_pdf_to_gcs(
    bucket_name: str,
    pdf_bytes: bytes,
    report_id: str,
    prefix: str = "reports",
) -> str:
    """
    Upload PDF to GCS. Returns the gs:// URL.
    Path: {prefix}/{report_id}.pdf
    """
    try:
        from google.cloud import storage

        client = storage.Client()
        bucket = client.bucket(bucket_name)
        blob_name = f"{prefix}/{report_id}.pdf"
        blob = bucket.blob(blob_name)
        blob.upload_from_string(
            pdf_bytes,
            content_type="application/pdf",
        )
        return f"gs://{bucket_name}/{blob_name}"
    except ImportError:
        raise RuntimeError("GCS not available") from None
    except Exception as e:
        logger.exception("GCS PDF upload failed: %s", e)
        raise RuntimeError(f"GCS upload failed: {e}") from e


def generate_signed_url(gs_url: str, expiration_minutes: int = 15) -> Optional[str]:
    """
    Generate a signed URL for a GCS object. Returns None if not configured.
    """
    if not gs_url.startswith("gs://"):
        return None
    try:
        from google.cloud import storage
        from urllib.parse import urlparse

        parsed = urlparse(gs_url)
        bucket_name = parsed.netloc
        blob_name = parsed.path.lstrip("/")
        client = storage.Client()
        bucket = client.bucket(bucket_name)
        blob = bucket.blob(blob_name)
        url = blob.generate_signed_url(
            version="v4",
            expiration=expiration_minutes * 60,
            method="GET",
        )
        return url
    except Exception as e:
        logger.warning("Could not generate signed URL: %s", e)
        return None
