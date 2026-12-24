"""
setup_aws.py

Creates all AWS resources needed for the collections orchestration system.

What it does:
  1. Creates S3 bucket for OCR screenshots (ap-south-1)
  2. Sets bucket lifecycle policy (auto-delete screenshots after 90 days)
  3. Checks Bedrock model access for Claude 3.5 Sonnet
  4. Prints the bucket name to paste into n8n wf_ocr_screenshot nodes

Run from repo root:
  PowerShell: python scripts/setup_aws.py
"""

import boto3
import json
import os
import sys
from botocore.exceptions import ClientError

# ── Config ────────────────────────────────────────────────────────────────────

REGION = "ap-south-1"
BUCKET_NAME = os.environ.get("S3_BUCKET", "")
BEDROCK_MODEL_ID = "global.anthropic.claude-sonnet-4-6"


# ── S3 ────────────────────────────────────────────────────────────────────────

def create_s3_bucket(s3_client, bucket_name):
    print(f"Creating S3 bucket: {bucket_name} ...")
    try:
        s3_client.create_bucket(
            Bucket=bucket_name,
            CreateBucketConfiguration={"LocationConstraint": REGION},
        )
        print(f"  ✓ Bucket created: {bucket_name}")
    except ClientError as e:
        code = e.response["Error"]["Code"]
        if code in ("BucketAlreadyOwnedByYou", "BucketAlreadyExists"):
            print(f"  ✓ Bucket already exists: {bucket_name}")
        else:
            print(f"  ✗ Failed: {e}")
            sys.exit(1)


def set_bucket_lifecycle(s3_client, bucket_name):
    print("Setting lifecycle policy (auto-delete screenshots after 90 days) ...")
    try:
        s3_client.put_bucket_lifecycle_configuration(
            Bucket=bucket_name,
            LifecycleConfiguration={
                "Rules": [
                    {
                        "ID": "delete-old-screenshots",
                        "Status": "Enabled",
                        "Filter": {"Prefix": "screenshots/"},
                        "Expiration": {"Days": 90},
                    }
                ]
            },
        )
        print("  ✓ Lifecycle policy set (screenshots/ → delete after 90 days)")
    except ClientError as e:
        print(f"  ⚠️  Could not set lifecycle policy: {e}")


def block_public_access(s3_client, bucket_name):
    print("Blocking all public access ...")
    try:
        s3_client.put_public_access_block(
            Bucket=bucket_name,
            PublicAccessBlockConfiguration={
                "BlockPublicAcls": True,
                "IgnorePublicAcls": True,
                "BlockPublicPolicy": True,
                "RestrictPublicBuckets": True,
            },
        )
        print("  ✓ Public access blocked")
    except ClientError as e:
        print(f"  ⚠️  Could not block public access: {e}")


# ── Bedrock ───────────────────────────────────────────────────────────────────

def check_bedrock_access(bedrock_client):
    print(f"\nChecking Bedrock model access: {BEDROCK_MODEL_ID} ...")
    try:
        resp = bedrock_client.get_foundation_model(modelIdentifier=BEDROCK_MODEL_ID)
        model = resp.get("modelDetails", {})
        status = model.get("modelLifecycle", {}).get("status", "UNKNOWN")
        print(f"  Model status: {status}")

        # Check if we can actually invoke it
        invoke_client = boto3.client("bedrock-runtime", region_name=REGION)
        test_body = json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 10,
            "messages": [{"role": "user", "content": "hi"}],
        })
        invoke_client.invoke_model(
            modelId=BEDROCK_MODEL_ID,
            body=test_body,
            contentType="application/json",
            accept="application/json",
        )
        print("  ✓ Bedrock Claude 3.5 Sonnet — access confirmed, invocation works")
        return True

    except ClientError as e:
        code = e.response["Error"]["Code"]
        if code == "AccessDeniedException":
            print("  ✗ Access denied — model not enabled in your account.")
            print("  → Fix: AWS Console → Bedrock → Model access → ap-south-1")
            print(f"    Enable: {BEDROCK_MODEL_ID}")
            return False
        elif code == "ValidationException":
            print(f"  ✗ Model ID not valid in this region: {e}")
            return False
        else:
            print(f"  ✗ Unexpected error: {e}")
            return False


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    print(f"AWS Region: {REGION}\n")

    # Get AWS account ID for unique bucket name
    sts = boto3.client("sts", region_name=REGION)
    try:
        account_id = sts.get_caller_identity()["Account"]
        print(f"AWS Account: {account_id}\n")
    except ClientError as e:
        print(f"ERROR: Could not authenticate with AWS: {e}")
        print("Check your AWS credentials are configured.")
        sys.exit(1)

    bucket_name = BUCKET_NAME
    if not bucket_name:
        print("ERROR: choose a bucket name first, for example: S3_BUCKET=your-name-collections python scripts/setup_aws.py")
        sys.exit(1)

    # S3 setup
    s3 = boto3.client("s3", region_name=REGION)
    create_s3_bucket(s3, bucket_name)
    block_public_access(s3, bucket_name)
    set_bucket_lifecycle(s3, bucket_name)

    # Bedrock check
    bedrock = boto3.client("bedrock", region_name=REGION)
    bedrock_ok = check_bedrock_access(bedrock)

    # Summary
    print("\n" + "─" * 60)
    print("AWS Setup Summary")
    print("─" * 60)
    print(f"S3 Bucket:  {bucket_name}")
    print(f"Region:     {REGION}")
    print(f"Bedrock:    {'✓ Ready' if bedrock_ok else '✗ Needs manual model access enable'}")
    print()
    print("Next steps:")
    print(f"1. Add S3_BUCKET={bucket_name} to .env")
    print(f"   wf_ocr_screenshot reads from $env.S3_BUCKET — no manual node edits needed")
    if not bedrock_ok:
        print()
        print("2. Enable Bedrock model access manually:")
        print("   AWS Console → Bedrock → Model access → ap-south-1")
        print(f"   Enable: {BEDROCK_MODEL_ID}")


if __name__ == "__main__":
    main()
