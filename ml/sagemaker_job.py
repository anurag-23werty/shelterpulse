"""Train on SageMaker AI and deploy a serverless endpoint.  OWNER: M2
Run `make data` first. Needs sagemaker<3 (v3 removed the SKLearn estimator).
Usage: python ml/sagemaker_job.py --role arn:aws:iam::<acct>:role/<SageMakerRole> --bucket <bucket>
"""
import argparse
import sagemaker
from sagemaker.serverless import ServerlessInferenceConfig
from sagemaker.sklearn import SKLearn

ENDPOINT = "shelterpulse-forecast"
CODE = dict(source_dir="ml", dependencies=["src/shelterpulse"])   # same feature + model code as the Lambda

p = argparse.ArgumentParser()
p.add_argument("--role", required=True)
p.add_argument("--bucket", required=True)
a = p.parse_args()

sess = sagemaker.Session()
train_s3 = sess.upload_data("data/train.csv", bucket=a.bucket, key_prefix="datasets")
est = SKLearn(entry_point="train.py", framework_version="1.2-1", py_version="py3", instance_type="ml.m5.large",
              instance_count=1, role=a.role, sagemaker_session=sess, **CODE)
est.fit({"train": train_s3.rsplit("/", 1)[0]})

model = est.create_model(entry_point="inference.py", **CODE)
predictor = model.deploy(endpoint_name=ENDPOINT, serverless_inference_config=ServerlessInferenceConfig(
    memory_size_in_mb=2048, max_concurrency=5))
print("endpoint:", predictor.endpoint_name)
print(f"Now: sam deploy --parameter-overrides UseSageMaker=true SageMakerEndpoint={ENDPOINT}")
