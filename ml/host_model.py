"""Host the already trained model on a SageMaker serverless endpoint (no training job).  OWNER: M2

Use this when the account has no quota for training instances; ml/sagemaker_job.py does train + deploy.
Usage: python ml/host_model.py --role <SageMaker role ARN> --bucket <bucket the role can read>
"""
import argparse
import io
import pathlib
import tarfile
import time
import boto3

ROOT = pathlib.Path(__file__).resolve().parents[1]
ENDPOINT = "shelterpulse-forecast"
IMAGE = "783357654285.dkr.ecr.ap-southeast-2.amazonaws.com/sagemaker-scikit-learn:1.2-1-cpu-py3"   # AWS's own image, Sydney
FILES = {"model.json": "src/shelterpulse/model.json", "code/inference.py": "ml/inference.py",
         "code/shelterpulse/__init__.py": "src/shelterpulse/__init__.py",
         "code/shelterpulse/forecast_model.py": "src/shelterpulse/forecast_model.py"}


def bundle():
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, path in FILES.items():
            tar.add(ROOT / path, arcname=name)
    return buf.getvalue()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--role", required=True)
    p.add_argument("--bucket", required=True)
    a = p.parse_args()
    sm, name = boto3.client("sagemaker"), f"{ENDPOINT}-{time.strftime('%Y%m%d-%H%M%S')}"
    key = f"shelterpulse/{name}/model.tar.gz"
    boto3.client("s3").put_object(Bucket=a.bucket, Key=key, Body=bundle())
    sm.create_model(ModelName=name, ExecutionRoleArn=a.role, PrimaryContainer={
        "Image": IMAGE, "ModelDataUrl": f"s3://{a.bucket}/{key}",
        "Environment": {"SAGEMAKER_PROGRAM": "inference.py", "SAGEMAKER_SUBMIT_DIRECTORY": "/opt/ml/model/code"}})
    sm.create_endpoint_config(EndpointConfigName=name, ProductionVariants=[{
        "VariantName": "main", "ModelName": name, "ServerlessConfig": {"MemorySizeInMB": 2048, "MaxConcurrency": 2}}])
    exists = sm.list_endpoints(NameContains=ENDPOINT)["Endpoints"]
    (sm.update_endpoint if any(e["EndpointName"] == ENDPOINT for e in exists) else sm.create_endpoint)(
        EndpointName=ENDPOINT, EndpointConfigName=name)
    sm.get_waiter("endpoint_in_service").wait(EndpointName=ENDPOINT, WaiterConfig={"Delay": 15, "MaxAttempts": 36})
    print("endpoint in service:", ENDPOINT)


if __name__ == "__main__":
    main()
