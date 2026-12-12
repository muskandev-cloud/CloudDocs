import boto3
import os
import traceback
from pathlib import Path
from dotenv import load_dotenv
from botocore.exceptions import ClientError

# Load .env file from the project folder
env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path, override=True)

print("========== AWS S3 CONNECTION TEST ==========")

# Check AWS environment variables
required_variables = [
    "AWS_ACCESS_KEY_ID",
    "AWS_SECRET_ACCESS_KEY",
    "AWS_REGION",
    "S3_BUCKET_NAME"
]

print("\nChecking AWS configuration...")

for variable in required_variables:
    value = os.getenv(variable)
    print(f"{variable}: {'FOUND' if value else 'MISSING'}")

# Get bucket name
bucket_name = os.getenv("S3_BUCKET_NAME")

print("\nBucket value:", bucket_name)

# Check missing variables
if any(not os.getenv(variable) for variable in required_variables):
    print("\nERROR: One or more AWS variables are missing.")
    print("Please check your .env file.")

else:
    try:
        print("\nConnecting to AWS S3...")

        # Create S3 client
        s3_client = boto3.client(
            "s3",
            aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
            aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
            region_name=os.getenv("AWS_DEFAULT_REGION", "ap-south-1")
        )

        # Test bucket connection
        bucket_name = os.getenv("S3_BUCKET_NAME")
        s3_client.head_bucket(Bucket=bucket_name)

        

        print("\nSUCCESS! AWS S3 CONNECTION ESTABLISHED!")
        print("Bucket Name:", bucket_name)
        print("Region:", os.getenv("AWS_REGION"))

    except ClientError as error:
        print("\nAWS SERVICE ERROR:")
        print(error)

    except Exception as error:
        print("\nUNEXPECTED ERROR:")
        print(error)
        traceback.print_exc()

print("\n========== TEST COMPLETED ==========")
