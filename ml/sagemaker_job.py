"""Train on SageMaker AI and deploy a serverless endpoint.  OWNER: M2
Usage: python ml/sagemaker_job.py --role arn:aws:iam::<acct>:role/<SageMakerRole> --bucket <bucket>
"""
import argparse
import sagemaker
from sagemaker.sklearn import SKLearn
from sagemaker.serverless import ServerlessInferenceConfig

p = argparse.ArgumentParser()
p.add_argument("--role", required=True)
p.add_argument("--bucket", required=True)
a = p.parse_args()

sess = sagemaker.Session()
train_s3 = sess.upload_data("data/train.csv", bucket=a.bucket, key_prefix="datasets")
est = SKLearn(entry_point="train.py", source_dir="ml", framework_version="1.2-1", py_version="py3",
              instance_type="ml.m5.large", instance_count=1, role=a.role)
est.fit({"train": train_s3.rsplit("/", 1)[0]})

model = est.create_model(entry_point="inference.py", source_dir="ml")
predictor = model.deploy(serverless_inference_config=ServerlessInferenceConfig(memory_size_in_mb=2048, max_concurrency=5),
                         endpoint_name="shelterpulse-forecast")
print("endpoint:", predictor.endpoint_name)
print("Set SageMakerEndpoint=shelterpulse-forecast and UseSageMaker=true in sam deploy")
