"""
AWS S3 Helper Module
────────────────────
Provides clean wrapper functions using boto3 to upload logs to S3,
download compliance files, and query object metadata (like ETag or LastModified)
to detect real-time data updates without downloading whole files.
"""
import os
import boto3
from botocore.exceptions import ClientError
from typing import Optional, Tuple, Dict, Any

# Load environment variables if python-dotenv is installed
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

def get_s3_client():
    """
    Initializes and returns a boto3 S3 client.
    First tries explicit environment variables, then falls back to standard
    AWS CLI credentials config profiles (~/.aws/credentials).
    """
    aws_access_key = os.getenv("AWS_ACCESS_KEY_ID")
    aws_secret_key = os.getenv("AWS_SECRET_ACCESS_KEY")
    aws_session_token = os.getenv("AWS_SESSION_TOKEN")
    region_name = os.getenv("AWS_DEFAULT_REGION", "us-east-1")

    if aws_access_key and aws_secret_key:
        return boto3.client(
            "s3",
            aws_access_key_id=aws_access_key,
            aws_secret_access_key=aws_secret_key,
            aws_session_token=aws_session_token,
            region_name=region_name
        )
    # Fallback to default credentials resolver (IAM Role, profile, etc.)
    return boto3.client("s3", region_name=region_name)

def upload_file_to_s3(local_path: str, bucket: str, s3_key: str) -> bool:
    """
    Uploads a local file to a specific S3 key in the bucket.
    """
    print(f"[AWS S3] Uploading '{local_path}' to 's3://{bucket}/{s3_key}'...")
    try:
        s3 = get_s3_client()
        s3.upload_file(local_path, bucket, s3_key)
        print(f"[AWS S3] Successfully uploaded '{local_path}' to 's3://{bucket}/{s3_key}'")
        return True
    except ClientError as e:
        print(f"[AWS S3] Failed to upload to S3: {e}")
        return False
    except Exception as e:
        print(f"[AWS S3] Unexpected error during upload: {e}")
        return False

def download_file_from_s3(bucket: str, s3_key: str, local_path: str) -> bool:
    """
    Downloads a file from S3 to a local file path.
    """
    print(f"[AWS S3] Downloading 's3://{bucket}/{s3_key}' to '{local_path}'...")
    try:
        # Ensure parent folder exists
        os.makedirs(os.path.dirname(os.path.abspath(local_path)), exist_ok=True)
        s3 = get_s3_client()
        s3.download_file(bucket, s3_key, local_path)
        print(f"[AWS S3] Successfully downloaded 's3://{bucket}/{s3_key}' to '{local_path}'")
        return True
    except ClientError as e:
        print(f"[AWS S3] Failed to download from S3: {e}")
        return False
    except Exception as e:
        print(f"[AWS S3] Unexpected error during download: {e}")
        return False

def read_s3_object_content(bucket: str, s3_key: str) -> Optional[str]:
    """
    Reads S3 object content directly into a string. Helpful for retrieving small JSONs.
    """
    try:
        s3 = get_s3_client()
        response = s3.get_object(Bucket=bucket, Key=s3_key)
        return response["Body"].read().decode("utf-8")
    except ClientError as e:
        print(f"[AWS S3] Failed to read from S3: {e}")
        return None
    except Exception as e:
        print(f"[AWS S3] Error reading object: {e}")
        return None

def write_s3_object_content(bucket: str, s3_key: str, content: str) -> bool:
    """
    Writes a string directly to an S3 key.
    """
    try:
        s3 = get_s3_client()
        s3.put_object(Bucket=bucket, Key=s3_key, Body=content, ContentType="application/json")
        return True
    except ClientError as e:
        print(f"[AWS S3] Failed to write object to S3: {e}")
        return False
    except Exception as e:
        print(f"[AWS S3] Error writing object: {e}")
        return False

def get_s3_object_metadata(bucket: str, s3_key: str) -> Optional[Dict[str, Any]]:
    """
    Fetches the metadata (head_object) of an S3 key.
    This is extremely fast and costs negligible resource since it avoids downloading the file.
    Returns None if the object does not exist.
    """
    try:
        s3 = get_s3_client()
        response = s3.head_object(Bucket=bucket, Key=s3_key)
        return response
    except ClientError as e:
        # Object not found is common during initial setup, return None gracefully
        error_code = e.response.get("Error", {}).get("Code", "")
        if error_code in ("404", "NoSuchKey"):
            return None
        print(f"[AWS S3] HeadObject error for 's3://{bucket}/{s3_key}': {e}")
        return None
    except Exception as e:
        print(f"[AWS S3] Unexpected metadata query error: {e}")
        return None

def get_s3_object_etag(bucket: str, s3_key: str) -> Optional[str]:
    """
    Extracts the ETag (hash of the file content) from S3 object metadata.
    Perfect for verifying if a file was modified without downloading it.
    """
    metadata = get_s3_object_metadata(bucket, s3_key)
    if metadata:
        # Strip outer quotes from ETag, e.g. '"a5d1b32f..."' -> 'a5d1b32f...'
        return metadata.get("ETag", "").replace('"', '')
    return None

def check_s3_connection(bucket: str) -> Tuple[bool, str]:
    """
    Validates whether the current AWS credentials can read from the specified bucket.
    """
    try:
        s3 = get_s3_client()
        s3.list_objects_v2(Bucket=bucket, MaxKeys=1)
        return True, "AWS Connection Successful"
    except ClientError as e:
        return False, f"AWS Error: {e.response.get('Error', {}).get('Message', str(e))}"
    except Exception as e:
        return False, f"Connection Failed: {str(e)}"
