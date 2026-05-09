from __future__ import annotations

import argparse
import base64
import json
import logging
import os
import sys
import zipfile
from datetime import datetime
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.utils.config import AppConfig
from scripts.utils.logger_setup import setup_logger
from scripts.utils.notification import NotificationPayload, SNSNotifier

# Global placeholders for AWS exceptions to keep startup fast
ClientError = Exception
BotoCoreError = Exception
S3UploadFailedError = Exception


@dataclass
class ScheduleEntry:
    name: str
    schedule: str
    command: str
    enabled: bool = True
    once: bool = False


@dataclass
class OperationResult:
    service: str
    action: str
    resource: str
    message: str
    success: bool
    data: Optional[Dict[str, Any]] = None


class DateTimeEncoder(json.JSONEncoder):
    def default(self, o):
        if isinstance(o, datetime):
            return o.isoformat()
        return super().default(o)


def parse_csv(value: Optional[str]) -> List[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def parse_kv_pairs(value: Optional[str]) -> Dict[str, str]:
    if not value:
        return {}
    result: Dict[str, str] = {}
    for part in value.split(","):
        if not part.strip():
            continue
        if "=" not in part:
            raise ValueError(f"Invalid key=value pair: {part}")
        k, v = part.split("=", 1)
        result[k.strip()] = v.strip()
    return result


def read_text_file(path: Optional[str]) -> Optional[str]:
    if not path:
        return None
    return Path(path).read_text(encoding="utf-8")


def read_binary_file(path: str) -> bytes:
    return Path(path).read_bytes()


def bytes_to_temp_zip(zip_path: str) -> bytes:
    return Path(zip_path).read_bytes()


class AWSAutomationTool:
    def __init__(self, config: AppConfig, config_path: str = "config.yaml"):
        import boto3
        import botocore.exceptions
        import boto3.exceptions
        global ClientError, BotoCoreError, S3UploadFailedError
        ClientError = botocore.exceptions.ClientError
        BotoCoreError = botocore.exceptions.BotoCoreError
        S3UploadFailedError = boto3.exceptions.S3UploadFailedError
        
        self.config = config
        self.config_path = config_path
        self.logger = setup_logger(
            name="cloud-automation",
            log_file=config.logging.file,
            level=config.logging.level,
            max_bytes=config.logging.max_bytes,
            backup_count=config.logging.backup_count,
        )

        session_kwargs: Dict[str, Any] = {}
        if config.aws.profile:
            session_kwargs["profile_name"] = config.aws.profile

        self.session = boto3.Session(**session_kwargs)
        self.region = config.aws.region

        self.ec2 = self.session.client("ec2", region_name=self.region)
        self.s3 = self.session.client("s3", region_name=self.region)
        self.lambda_client = self.session.client("lambda", region_name=self.region)
        self.iam = self.session.client("iam")
        self.sns = self.session.client("sns", region_name=self.region)

        self.notifier = SNSNotifier(
            region=self.region,
            topic_arn=config.notifications.sns_topic_arn,
            enabled=config.notifications.enabled,
            session=self.session,
            sender_name=config.notifications.sender_name,
        )

    def _notify(self, result: OperationResult) -> None:
        if not self.config.notifications.enabled:
            return
        
        # Don't notify for successful "list" or "describe" operations to avoid spam
        if result.success and result.action in ["list", "describe", "list-buckets", "list-roles"]:
            return

        payload = NotificationPayload(
            service=result.service,
            action=result.action,
            status="SUCCESS" if result.success else "ERROR",
            resource=result.resource,
            message=result.message,
            region=self.region,
        )
        sent = self.notifier.send(payload)
        if sent:
            self.logger.info("Notification sent to SNS topic %s", self.config.notifications.sns_topic_arn)
        else:
            self.logger.warning("Failed to send SNS notification")

    def disable_task(self, task_name: str) -> None:
        """Disables a task in the config.yaml file."""
        try:
            with open(self.config_path, 'r') as f:
                data = yaml.safe_load(f)
            
            for task in data.get('schedules', []):
                if task.get('name') == task_name:
                    task['enabled'] = False
                    self.logger.info("Task '%s' has been automatically disabled (run-once).", task_name)
                    break
            
            with open(self.config_path, 'w') as f:
                yaml.safe_dump(data, f, sort_keys=False)
        except Exception as e:
            self.logger.error("Failed to disable task '%s': %s", task_name, e)

    def schedule_add(self, name: str, schedule: str, command: str, once: bool) -> OperationResult:
        """Appends a new schedule to the config file and triggers OS registration."""
        try:
            # Append safely to preserve comments
            with open(self.config_path, "a", encoding="utf-8") as f:
                f.write(f"\n  - name: \"{name}\"\n")
                f.write(f"    schedule: \"{schedule}\"\n")
                f.write(f"    command: \"{command}\"\n")
                if once:
                    f.write("    once: true\n")
                f.write("    enabled: true\n")
            
            self.logger.info("Schedule | add | Added task %s to config", name)
            
            # Auto trigger OS registration
            import platform
            import subprocess
            if platform.system() == "Windows":
                ps_script = os.path.join(os.path.dirname(os.path.dirname(__file__)), "scripts", "setup_scheduled_task.ps1")
                self.logger.info("Schedule | add | Registering with Windows Task Scheduler...")
                # Note: -Wait is not easily possible with Run as limited without showing window.
                # Just call it and let it register
                subprocess.run(["powershell", "-ExecutionPolicy", "Bypass", "-File", ps_script, "-Action", "install"])
            else:
                sh_script = os.path.join(os.path.dirname(os.path.dirname(__file__)), "scripts", "setup_cron.sh")
                self.logger.info("Schedule | add | Registering with Linux/macOS Cron...")
                subprocess.run(["bash", sh_script, "--install"])
                
            return OperationResult("Schedule", "add", name, f"Task '{name}' added and registered successfully.", True)
        except Exception as e:
            return OperationResult("Schedule", "add", name, f"Failed to add schedule: {e}", False)

    def _log_and_notify(self, result: OperationResult) -> OperationResult:
        level = self.logger.info if result.success else self.logger.error
        level("%s | %s | %s", result.service, result.action, result.message)
        self._notify(result)
        return result

    def ec2_create(
        self,
        ami: Optional[str],
        instance_type: Optional[str],
        key_name: Optional[str],
        name: Optional[str],
        security_group_ids: List[str],
        subnet_id: Optional[str],
        user_data_file: Optional[str],
        iam_instance_profile: Optional[str],
        count: int,
    ) -> OperationResult:
        ami = ami or self.config.defaults.ec2_ami
        instance_type = instance_type or self.config.defaults.ec2_instance_type
        key_name = key_name or self.config.defaults.ec2_key_name or None
        
        if not ami:
            return OperationResult("EC2", "create", "N/A", "Failed to create instance: No AMI specified (and no default AMI in config)", False)
        if not security_group_ids:
            security_group_ids = self.config.defaults.ec2_security_group_ids
        subnet_id = subnet_id or self.config.defaults.ec2_subnet_id or None
        user_data = read_text_file(user_data_file)

        params: Dict[str, Any] = {
            "ImageId": ami,
            "InstanceType": instance_type,
            "MinCount": count,
            "MaxCount": count,
        }
        if key_name:
            params["KeyName"] = key_name
        if security_group_ids:
            params["SecurityGroupIds"] = security_group_ids
        if subnet_id:
            params["SubnetId"] = subnet_id
        if user_data:
            params["UserData"] = user_data
        if iam_instance_profile:
            params["IamInstanceProfile"] = {"Name": iam_instance_profile}

        try:
            self.logger.info("EC2 | create | Launching %s instance(s)", count)
            response = self.ec2.run_instances(**params)
            instance_ids = [i["InstanceId"] for i in response["Instances"]]
            if name:
                self.ec2.create_tags(
                    Resources=instance_ids,
                    Tags=[{"Key": "Name", "Value": name}],
                )
            return self._log_and_notify(
                OperationResult(
                    service="EC2",
                    action="create",
                    resource=",".join(instance_ids),
                    message=f"Instance(s) launched successfully: {', '.join(instance_ids)}",
                    success=True,
                    data={"instance_ids": instance_ids},
                )
            )
        except (ClientError, BotoCoreError) as exc:
            return self._log_and_notify(
                OperationResult(
                    service="EC2",
                    action="create",
                    resource=ami,
                    message=f"Failed to create instance: {exc}",
                    success=False,
                )
            )

    def ec2_start(self, instance_id: Optional[str] = None, all_instances: bool = False) -> OperationResult:
        try:
            ids = []
            if all_instances:
                self.logger.info("EC2 | start | Finding all instances to start")
                response = self.ec2.describe_instances(Filters=[{'Name': 'instance-state-name', 'Values': ['stopped']}])
                for res in response["Reservations"]:
                    for inst in res["Instances"]:
                        ids.append(inst["InstanceId"])
                if not ids:
                    return OperationResult("EC2", "start", "all", "No stopped instances found to start", True)
                resource_name = f"all ({len(ids)} instances)"
            elif instance_id:
                ids = [instance_id]
                resource_name = instance_id
            else:
                return OperationResult("EC2", "start", "N/A", "Must specify --instance-id or --all", False)

            self.logger.info("EC2 | start | Starting %s", resource_name)
            self.ec2.start_instances(InstanceIds=ids)
            return self._log_and_notify(OperationResult("EC2", "start", resource_name, f"Instance(s) {resource_name} started successfully", True, {"instance_ids": ids}))
        except (ClientError, BotoCoreError) as exc:
            return self._log_and_notify(OperationResult("EC2", "start", instance_id or "all", f"Failed to start: {exc}", False))

    def ec2_stop(self, instance_id: Optional[str] = None, all_instances: bool = False) -> OperationResult:
        try:
            ids = []
            if all_instances:
                self.logger.info("EC2 | stop | Finding all instances to stop")
                response = self.ec2.describe_instances(Filters=[{'Name': 'instance-state-name', 'Values': ['running', 'pending']}])
                for res in response["Reservations"]:
                    for inst in res["Instances"]:
                        ids.append(inst["InstanceId"])
                if not ids:
                    return OperationResult("EC2", "stop", "all", "No running instances found to stop", True)
                resource_name = f"all ({len(ids)} instances)"
            elif instance_id:
                ids = [instance_id]
                resource_name = instance_id
            else:
                return OperationResult("EC2", "stop", "N/A", "Must specify --instance-id or --all", False)

            self.logger.info("EC2 | stop | Stopping %s", resource_name)
            self.ec2.stop_instances(InstanceIds=ids)
            return self._log_and_notify(OperationResult("EC2", "stop", resource_name, f"Instance(s) {resource_name} stopped successfully", True, {"instance_ids": ids}))
        except (ClientError, BotoCoreError) as exc:
            return self._log_and_notify(OperationResult("EC2", "stop", instance_id or "all", f"Failed to stop: {exc}", False))

    def ec2_reboot(self, instance_id: Optional[str] = None, all_instances: bool = False) -> OperationResult:
        try:
            ids = []
            if all_instances:
                self.logger.info("EC2 | reboot | Finding all instances to reboot")
                response = self.ec2.describe_instances(Filters=[{'Name': 'instance-state-name', 'Values': ['running']}])
                for res in response["Reservations"]:
                    for inst in res["Instances"]:
                        ids.append(inst["InstanceId"])
                if not ids:
                    return OperationResult("EC2", "reboot", "all", "No running instances found to reboot", True)
                resource_name = f"all ({len(ids)} instances)"
            elif instance_id:
                ids = [instance_id]
                resource_name = instance_id
            else:
                return OperationResult("EC2", "reboot", "N/A", "Must specify --instance-id or --all", False)

            self.logger.info("EC2 | reboot | Rebooting %s", resource_name)
            self.ec2.reboot_instances(InstanceIds=ids)
            return self._log_and_notify(OperationResult("EC2", "reboot", resource_name, f"Instance(s) {resource_name} rebooted successfully", True, {"instance_ids": ids}))
        except (ClientError, BotoCoreError) as exc:
            return self._log_and_notify(OperationResult("EC2", "reboot", instance_id or "all", f"Failed to reboot: {exc}", False))

    def ec2_terminate(self, instance_id: Optional[str] = None, all_instances: bool = False) -> OperationResult:
        try:
            ids = []
            if all_instances:
                self.logger.info("EC2 | terminate | Finding all instances to terminate")
                response = self.ec2.describe_instances()
                for res in response["Reservations"]:
                    for inst in res["Instances"]:
                        if inst["State"]["Name"] != "terminated":
                            ids.append(inst["InstanceId"])
                if not ids:
                    return OperationResult("EC2", "terminate", "all", "No instances found to terminate", True)
                resource_name = f"all ({len(ids)} instances)"
            elif instance_id:
                ids = [instance_id]
                resource_name = instance_id
            else:
                return OperationResult("EC2", "terminate", "N/A", "Must specify --instance-id or --all", False)

            self.logger.info("EC2 | terminate | Terminating %s", resource_name)
            self.ec2.terminate_instances(InstanceIds=ids)
            return self._log_and_notify(OperationResult("EC2", "terminate", resource_name, f"Instance(s) {resource_name} terminated successfully", True, {"instance_ids": ids}))
        except (ClientError, BotoCoreError) as exc:
            return self._log_and_notify(OperationResult("EC2", "terminate", instance_id or "all", f"Failed to terminate: {exc}", False))

    def ec2_describe(self, instance_id: str) -> OperationResult:
        try:
            self.logger.info("EC2 | describe | Fetching details for instance %s", instance_id)
            response = self.ec2.describe_instances(InstanceIds=[instance_id])
            reservations = response.get("Reservations", [])
            instance = reservations[0]["Instances"][0] if reservations else {}
            message = json.dumps(
                {
                    "InstanceId": instance.get("InstanceId"),
                    "State": instance.get("State", {}).get("Name"),
                    "InstanceType": instance.get("InstanceType"),
                    "PublicIpAddress": instance.get("PublicIpAddress"),
                    "PrivateIpAddress": instance.get("PrivateIpAddress"),
                },
                indent=2,
                cls=DateTimeEncoder,
            )
            return self._log_and_notify(OperationResult("EC2", "describe", instance_id, message, True, {"raw": response}))
        except (ClientError, BotoCoreError, IndexError, KeyError) as exc:
            return self._log_and_notify(OperationResult("EC2", "describe", instance_id, f"Failed to describe instance: {exc}", False))

    def s3_create_bucket(self, bucket: str, acl: Optional[str] = None) -> OperationResult:
        acl = acl or self.config.defaults.s3_bucket_acl
        try:
            self.logger.info("S3 | create-bucket | Creating bucket %s", bucket)
            params: Dict[str, Any] = {"Bucket": bucket}
            if self.region != "us-east-1":
                params["CreateBucketConfiguration"] = {"LocationConstraint": self.region}
            if acl:
                params["ACL"] = acl
            self.s3.create_bucket(**params)
            return self._log_and_notify(OperationResult("S3", "create-bucket", bucket, f"Bucket {bucket} created successfully", True))
        except (ClientError, BotoCoreError) as exc:
            return self._log_and_notify(OperationResult("S3", "create-bucket", bucket, f"Failed to create bucket: {exc}", False))

    def s3_upload(self, bucket: str, file_path: str, key: Optional[str]) -> OperationResult:
        key = key or Path(file_path).name
        try:
            self.logger.info("S3 | upload | Uploading %s to s3://%s/%s", file_path, bucket, key)
            self.s3.upload_file(file_path, bucket, key)
            return self._log_and_notify(OperationResult("S3", "upload", f"s3://{bucket}/{key}", f"Uploaded {file_path} to s3://{bucket}/{key}", True))
        except (ClientError, BotoCoreError, S3UploadFailedError, FileNotFoundError) as exc:
            return self._log_and_notify(OperationResult("S3", "upload", f"s3://{bucket}/{key}", f"Failed to upload file: {exc}", False))

    def s3_download(self, bucket: str, key: str, dest: str) -> OperationResult:
        try:
            self.logger.info("S3 | download | Downloading s3://%s/%s to %s", bucket, key, dest)
            self.s3.download_file(bucket, key, dest)
            return self._log_and_notify(OperationResult("S3", "download", f"s3://{bucket}/{key}", f"Downloaded to {dest}", True))
        except (ClientError, BotoCoreError) as exc:
            return self._log_and_notify(OperationResult("S3", "download", f"s3://{bucket}/{key}", f"Failed to download file: {exc}", False))

    def _empty_bucket(self, bucket: str) -> None:
        paginator = self.s3.get_paginator("list_object_versions")
        for page in paginator.paginate(Bucket=bucket):
            delete_items = []
            for version in page.get("Versions", []):
                delete_items.append({"Key": version["Key"], "VersionId": version["VersionId"]})
            for marker in page.get("DeleteMarkers", []):
                delete_items.append({"Key": marker["Key"], "VersionId": marker["VersionId"]})
            if delete_items:
                self.s3.delete_objects(Bucket=bucket, Delete={"Objects": delete_items, "Quiet": True})

    def s3_delete_bucket(self, bucket: Optional[str] = None, force: bool = False, all_buckets: bool = False) -> OperationResult:
        try:
            buckets_to_delete = []
            if all_buckets:
                self.logger.info("S3 | delete-bucket | Finding all buckets to delete")
                response = self.s3.list_buckets()
                buckets_to_delete = [b["Name"] for b in response.get("Buckets", [])]
                if not buckets_to_delete:
                    return OperationResult("S3", "delete-bucket", "all", "No buckets found to delete", True)
                resource_name = f"all ({len(buckets_to_delete)} buckets)"
            elif bucket:
                buckets_to_delete = [bucket]
                resource_name = bucket
            else:
                return OperationResult("S3", "delete-bucket", "N/A", "Must specify --bucket or --all", False)

            for b_name in buckets_to_delete:
                self.logger.info("S3 | delete-bucket | Deleting bucket %s", b_name)
                if force:
                    self._empty_bucket(b_name)
                self.s3.delete_bucket(Bucket=b_name)

            return self._log_and_notify(OperationResult("S3", "delete-bucket", resource_name, f"Bucket(s) {resource_name} deleted successfully", True, {"deleted_buckets": buckets_to_delete}))
        except (ClientError, BotoCoreError) as exc:
            return self._log_and_notify(OperationResult("S3", "delete-bucket", bucket or "all", f"Failed to delete bucket: {exc}", False))

    def lambda_create(
        self,
        function_name: str,
        runtime: str,
        role_arn: str,
        handler: str,
        zip_file: str,
        timeout: int,
        memory_size: int,
        env_vars: Dict[str, str],
    ) -> OperationResult:
        try:
            self.logger.info("Lambda | create | Creating function %s", function_name)
            payload = read_binary_file(zip_file)
            kwargs: Dict[str, Any] = {
                "FunctionName": function_name,
                "Runtime": runtime,
                "Role": role_arn,
                "Handler": handler,
                "Code": {"ZipFile": payload},
                "Timeout": timeout,
                "MemorySize": memory_size,
                "Publish": True,
            }
            if env_vars:
                kwargs["Environment"] = {"Variables": env_vars}
            self.lambda_client.create_function(**kwargs)
            return self._log_and_notify(OperationResult("Lambda", "create", function_name, f"Lambda function {function_name} created successfully", True))
        except (ClientError, BotoCoreError, FileNotFoundError) as exc:
            return self._log_and_notify(OperationResult("Lambda", "create", function_name, f"Failed to create Lambda function: {exc}", False))

    def lambda_update_code(self, function_name: str, zip_file: str, publish: bool) -> OperationResult:
        try:
            self.logger.info("Lambda | update-code | Updating code for %s", function_name)
            payload = read_binary_file(zip_file)
            self.lambda_client.update_function_code(FunctionName=function_name, ZipFile=payload, Publish=publish)
            return self._log_and_notify(OperationResult("Lambda", "update-code", function_name, f"Lambda code updated successfully", True))
        except (ClientError, BotoCoreError, FileNotFoundError) as exc:
            return self._log_and_notify(OperationResult("Lambda", "update-code", function_name, f"Failed to update Lambda code: {exc}", False))

    def lambda_update_config(
        self,
        function_name: str,
        timeout: Optional[int],
        memory_size: Optional[int],
        role_arn: Optional[str],
        handler: Optional[str],
        runtime: Optional[str],
        env_vars: Dict[str, str],
    ) -> OperationResult:
        try:
            self.logger.info("Lambda | update-config | Updating configuration for %s", function_name)
            kwargs: Dict[str, Any] = {"FunctionName": function_name}
            if timeout is not None:
                kwargs["Timeout"] = timeout
            if memory_size is not None:
                kwargs["MemorySize"] = memory_size
            if role_arn:
                kwargs["Role"] = role_arn
            if handler:
                kwargs["Handler"] = handler
            if runtime:
                kwargs["Runtime"] = runtime
            if env_vars:
                kwargs["Environment"] = {"Variables": env_vars}
            self.lambda_client.update_function_configuration(**kwargs)
            return self._log_and_notify(OperationResult("Lambda", "update-config", function_name, "Lambda configuration updated successfully", True))
        except (ClientError, BotoCoreError) as exc:
            return self._log_and_notify(OperationResult("Lambda", "update-config", function_name, f"Failed to update Lambda configuration: {exc}", False))

    def lambda_invoke(self, function_name: str, payload_file: Optional[str]) -> OperationResult:
        try:
            self.logger.info("Lambda | invoke | Invoking function %s", function_name)
            payload = read_binary_file(payload_file) if payload_file else b"{}"
            response = self.lambda_client.invoke(
                FunctionName=function_name,
                InvocationType="RequestResponse",
                Payload=payload,
            )
            response_body = response["Payload"].read().decode("utf-8")
            return self._log_and_notify(OperationResult("Lambda", "invoke", function_name, response_body, True, {"response": response_body}))
        except (ClientError, BotoCoreError, FileNotFoundError) as exc:
            return self._log_and_notify(OperationResult("Lambda", "invoke", function_name, f"Failed to invoke Lambda: {exc}", False))

    def lambda_delete(self, function_name: str) -> OperationResult:
        try:
            self.logger.info("Lambda | delete | Deleting function %s", function_name)
            self.lambda_client.delete_function(FunctionName=function_name)
            return self._log_and_notify(OperationResult("Lambda", "delete", function_name, f"Lambda function {function_name} deleted successfully", True))
        except (ClientError, BotoCoreError) as exc:
            return self._log_and_notify(OperationResult("Lambda", "delete", function_name, f"Failed to delete Lambda function: {exc}", False))

    # ── IAM Operations ──────────────────────────────────────────────

    def iam_create_user(self, username: str) -> OperationResult:
        try:
            self.logger.info("IAM | create-user | Creating user %s", username)
            self.iam.create_user(UserName=username)
            return self._log_and_notify(OperationResult("IAM", "create-user", username, f"IAM user {username} created successfully", True))
        except (ClientError, BotoCoreError) as exc:
            return self._log_and_notify(OperationResult("IAM", "create-user", username, f"Failed to create IAM user: {exc}", False))

    def iam_delete_user(self, username: str) -> OperationResult:
        try:
            self.logger.info("IAM | delete-user | Deleting user %s", username)
            self.iam.delete_user(UserName=username)
            return self._log_and_notify(OperationResult("IAM", "delete-user", username, f"IAM user {username} deleted successfully", True))
        except (ClientError, BotoCoreError) as exc:
            return self._log_and_notify(OperationResult("IAM", "delete-user", username, f"Failed to delete IAM user: {exc}", False))

    def iam_attach_policy(self, username: str, policy_arn: str) -> OperationResult:
        try:
            self.logger.info("IAM | attach-policy | Attaching %s to %s", policy_arn, username)
            self.iam.attach_user_policy(UserName=username, PolicyArn=policy_arn)
            return self._log_and_notify(OperationResult("IAM", "attach-policy", username, f"Policy {policy_arn} attached to {username}", True))
        except (ClientError, BotoCoreError) as exc:
            return self._log_and_notify(OperationResult("IAM", "attach-policy", username, f"Failed to attach policy: {exc}", False))

    def iam_detach_policy(self, username: str, policy_arn: str) -> OperationResult:
        try:
            self.logger.info("IAM | detach-policy | Detaching %s from %s", policy_arn, username)
            self.iam.detach_user_policy(UserName=username, PolicyArn=policy_arn)
            return self._log_and_notify(OperationResult("IAM", "detach-policy", username, f"Policy {policy_arn} detached from {username}", True))
        except (ClientError, BotoCoreError) as exc:
            return self._log_and_notify(OperationResult("IAM", "detach-policy", username, f"Failed to detach policy: {exc}", False))

    def iam_create_role(self, role_name: str, assume_role_policy_file: str) -> OperationResult:
        try:
            self.logger.info("IAM | create-role | Creating role %s", role_name)
            policy_doc = read_text_file(assume_role_policy_file)
            self.iam.create_role(RoleName=role_name, AssumeRolePolicyDocument=policy_doc)
            return self._log_and_notify(OperationResult("IAM", "create-role", role_name, f"IAM role {role_name} created successfully", True))
        except (ClientError, BotoCoreError, FileNotFoundError) as exc:
            return self._log_and_notify(OperationResult("IAM", "create-role", role_name, f"Failed to create IAM role: {exc}", False))

    def iam_list_users(self) -> OperationResult:
        try:
            self.logger.info("IAM | list-users | Listing IAM users")
            paginator = self.iam.get_paginator("list_users")
            users = []
            for page in paginator.paginate():
                for u in page["Users"]:
                    users.append({"UserName": u["UserName"], "UserId": u["UserId"], "CreateDate": str(u["CreateDate"])})
            msg = json.dumps(users, indent=2, cls=DateTimeEncoder)
            return self._log_and_notify(OperationResult("IAM", "list-users", "all", f"Found {len(users)} user(s)", True, {"users": users}))
        except (ClientError, BotoCoreError) as exc:
            return self._log_and_notify(OperationResult("IAM", "list-users", "all", f"Failed to list IAM users: {exc}", False))

    def iam_list_roles(self) -> OperationResult:
        try:
            self.logger.info("IAM | list-roles | Listing IAM roles")
            paginator = self.iam.get_paginator("list_roles")
            roles = []
            for page in paginator.paginate():
                for r in page["Roles"]:
                    roles.append({"RoleName": r["RoleName"], "Arn": r["Arn"], "CreateDate": str(r["CreateDate"])})
            msg = json.dumps(roles, indent=2, cls=DateTimeEncoder)
            return self._log_and_notify(OperationResult("IAM", "list-roles", "all", f"Found {len(roles)} role(s)\n{msg}", True, {"roles": roles}))
        except (ClientError, BotoCoreError) as exc:
            return self._log_and_notify(OperationResult("IAM", "list-roles", "all", f"Failed to list IAM roles: {exc}", False))

    # ── AI Operations ───────────────────────────────────────────────

    def process_ai_command(self, prompt: str, skip_confirm: bool) -> OperationResult:
        import urllib.request
        import json
        import shlex
        import subprocess

        api_key = os.environ.get("GROQ_API_KEY") or self.config.ai.groq_api_key
        if not api_key:
            return OperationResult("AI", "parse", "prompt", "GROQ_API_KEY is not set in environment or config.yaml", False)
        
        model = os.environ.get("GROQ_MODEL") or self.config.ai.model or "llama-3.1-8b-instant"

        system_prompt = '''You are an AI assistant for a Cloud Automation CLI toolkit.
The user will provide a natural language request to manage AWS.
Your goal is to translate this request into a JSON array of string arguments that can be passed to our CLI.

The CLI supports the following structure:
ec2 create [--ami AMI] [--instance-type TYPE] [--key-name KEY] [--name NAME] [--count N]
ec2 start/stop/reboot/terminate [--instance-id ID | --all]
ec2 describe --instance-id ID
ec2 list
s3 create-bucket --bucket NAME
s3 upload --bucket NAME --file PATH
s3 download --bucket NAME --key KEY --dest PATH
s3 delete-bucket [--bucket NAME | --all] [--force]
s3 list-buckets
s3 list-objects --bucket NAME
lambda create/update-code/update-config/invoke/delete/list
iam create-user/delete-user/attach-policy/detach-policy/create-role/list-users/list-roles
schedule add [--name NAME] [--schedule SCHEDULE] [--command "CLI_COMMAND"] [--once]

Rules for Scheduling:
If the user asks to schedule something, use 'schedule add'. 
Translate their natural language time to a STRICT 5-FIELD standard Linux cron schedule (minute hour day month weekday).
Examples: "0 17 * * *" for 5:00 PM, "50 15 * * *" for 3:50 PM. NEVER USE 6 FIELDS.
Alternatively, use friendly syntax like "every 10s".
The --command argument MUST contain the internal CLI command (e.g., "ec2 list"). 
Include --once if they specify it should only happen once.

Rules:
1. ONLY return a JSON array of strings. Do NOT output markdown formatting like ```json ... ```.
2. The array should represent the exact arguments you would pass after 'aws_automation.py'.
3. Example output: ["ec2", "create", "--name", "Testing", "--count", "2", "--instance-type", "t3.micro"]
'''

        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.0
        }

        self.logger.info("AI | parse | Sending prompt to Groq: %s", prompt)
        
        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "User-Agent": "CloudAutomationCLI/1.0"
            }
        )

        try:
            with urllib.request.urlopen(req) as response:
                resp_data = json.loads(response.read().decode("utf-8"))
                content = resp_data["choices"][0]["message"]["content"].strip()
                
                # Strip markdown code blocks if the model ignored the instructions
                if content.startswith("```json"):
                    content = content[7:]
                if content.startswith("```"):
                    content = content[3:]
                if content.endswith("```"):
                    content = content[:-3]
                
                parsed_args = json.loads(content.strip())
                if not isinstance(parsed_args, list):
                    raise ValueError("Output is not a JSON array")
        except Exception as e:
            return OperationResult("AI", "parse", "prompt", f"Failed to get or parse AI response: {e}\nResponse was: {content if 'content' in locals() else 'None'}", False)

        cmd_str = " ".join(shlex.quote(a) for a in parsed_args)
        print(f"\n[AI] Suggests Command: python aws_automation.py {cmd_str}\n")
        
        if not skip_confirm:
            answer = input("Execute this command? [y/N]: ").strip().lower()
            if answer not in ("y", "yes"):
                return OperationResult("AI", "execute", "command", "Aborted by user.", True)
        
        # Add the config flag so it uses the same config
        # and execute it within the same python environment
        cmd_args = [sys.executable, os.path.abspath(__file__), "--config", self.config_path]
        if skip_confirm:
            cmd_args.append("-y")
        cmd_args.extend(parsed_args)
        
        print("Executing...\n")
        subprocess.call(cmd_args)
        
        return OperationResult("AI", "execute", "command", "AI command execution completed.", True)

    # ── List Operations ─────────────────────────────────────────────

    def ec2_list(self) -> OperationResult:
        try:
            self.logger.info("EC2 | list | Listing instances")
            paginator = self.ec2.get_paginator("describe_instances")
            instances = []
            for page in paginator.paginate():
                for res in page["Reservations"]:
                    for inst in res["Instances"]:
                        name = ""
                        for tag in inst.get("Tags", []):
                            if tag["Key"] == "Name":
                                name = tag["Value"]
                        instances.append({
                            "InstanceId": inst["InstanceId"],
                            "State": inst["State"]["Name"],
                            "Type": inst["InstanceType"],
                            "Name": name,
                            "PublicIP": inst.get("PublicIpAddress", ""),
                            "PrivateIP": inst.get("PrivateIpAddress", ""),
                        })
            msg = json.dumps(instances, indent=2, cls=DateTimeEncoder)
            return OperationResult("EC2", "list", "all", f"Found {len(instances)} instance(s)\n{msg}", True, {"instances": instances})
        except (ClientError, BotoCoreError) as exc:
            return self._log_and_notify(OperationResult("EC2", "list", "all", f"Failed to list instances: {exc}", False))

    def s3_list_buckets(self) -> OperationResult:
        try:
            self.logger.info("S3 | list-buckets | Listing buckets")
            response = self.s3.list_buckets()
            buckets = [{"Name": b["Name"], "CreationDate": str(b["CreationDate"])} for b in response.get("Buckets", [])]
            msg = json.dumps(buckets, indent=2, cls=DateTimeEncoder)
            return OperationResult("S3", "list-buckets", "all", f"Found {len(buckets)} bucket(s)\n{msg}", True, {"buckets": buckets})
        except (ClientError, BotoCoreError) as exc:
            return self._log_and_notify(OperationResult("S3", "list-buckets", "all", f"Failed to list buckets: {exc}", False))

    def s3_list_objects(self, bucket: str) -> OperationResult:
        try:
            self.logger.info("S3 | list-objects | Listing objects in %s", bucket)
            paginator = self.s3.get_paginator("list_objects_v2")
            objects = []
            for page in paginator.paginate(Bucket=bucket):
                for obj in page.get("Contents", []):
                    objects.append({"Key": obj["Key"], "Size": obj["Size"], "LastModified": str(obj["LastModified"])})
            msg = json.dumps(objects, indent=2, cls=DateTimeEncoder)
            return OperationResult("S3", "list-objects", bucket, f"Found {len(objects)} object(s)\n{msg}", True, {"objects": objects})
        except (ClientError, BotoCoreError) as exc:
            return self._log_and_notify(OperationResult("S3", "list-objects", bucket, f"Failed to list objects: {exc}", False))

    def lambda_list(self) -> OperationResult:
        try:
            self.logger.info("Lambda | list | Listing functions")
            paginator = self.lambda_client.get_paginator("list_functions")
            functions = []
            for page in paginator.paginate():
                for fn in page["Functions"]:
                    functions.append({"FunctionName": fn["FunctionName"], "Runtime": fn.get("Runtime", "N/A"), "MemorySize": fn["MemorySize"], "LastModified": fn["LastModified"]})
            msg = json.dumps(functions, indent=2, cls=DateTimeEncoder)
            return OperationResult("Lambda", "list", "all", f"Found {len(functions)} function(s)\n{msg}", True, {"functions": functions})
        except (ClientError, BotoCoreError) as exc:
            return self._log_and_notify(OperationResult("Lambda", "list", "all", f"Failed to list functions: {exc}", False))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Cloud Automation Scripting Toolkit",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--config", default="config.yaml", help="Path to YAML config file")
    parser.add_argument("--dry-run", action="store_true", help="Show what would happen without executing")
    parser.add_argument("-y", "--yes", action="store_true", help="Skip confirmation prompts for destructive actions")
    parser.add_argument("--task-name", help="Internal flag to track task name for run-once support")

    # Internal helper flags for scheduling scripts
    parser.add_argument("--get-cron", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--get-win-tasks", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--run-high-freq", action="store_true", help="Run a background loop for sub-minute tasks")

    subparsers = parser.add_subparsers(dest="service")
    
    # AI Parser
    ai_parser = subparsers.add_parser("ai", help="Natural Language CLI using Groq")
    ai_parser.add_argument("prompt", help="The natural language command you want to run")

    # Test alert parser
    test_parser = subparsers.add_parser("test-alert")
    test_parser.add_argument("--message", default="Test alert from Cloud Automation Toolkit", help="Message to send")

    # EC2
    ec2 = subparsers.add_parser("ec2", help="EC2 operations")
    ec2_sub = ec2.add_subparsers(dest="action", required=True)

    ec2_create = ec2_sub.add_parser("create", help="Create EC2 instance")
    ec2_create.add_argument("--ami", default=None, help="AMI ID (defaults to config value)")
    ec2_create.add_argument("--instance-type", default=None)
    ec2_create.add_argument("--key-name", default=None)
    ec2_create.add_argument("--name", default=None)
    ec2_create.add_argument("--security-group-ids", default="")
    ec2_create.add_argument("--subnet-id", default=None)
    ec2_create.add_argument("--user-data-file", default=None)
    ec2_create.add_argument("--iam-instance-profile", default=None)
    ec2_create.add_argument("--count", type=int, default=1)

    for action_name in ["start", "stop", "reboot", "terminate"]:
        p = ec2_sub.add_parser(action_name, help=f"{action_name.capitalize()} EC2 instance(s)")
        p.add_argument("--instance-id", help="Specific instance ID")
        p.add_argument("--all", action="store_true", help=f"{action_name.capitalize()} ALL instances in region")
    
    p_desc = ec2_sub.add_parser("describe", help="Describe EC2 instance")
    p_desc.add_argument("--instance-id", required=True)

    ec2_sub.add_parser("list", help="List all EC2 instances")

    # S3
    s3 = subparsers.add_parser("s3", help="S3 operations")
    s3_sub = s3.add_subparsers(dest="action", required=True)

    s3_create = s3_sub.add_parser("create-bucket", help="Create S3 bucket")
    s3_create.add_argument("--bucket", required=True)
    s3_create.add_argument("--acl", default=None)

    s3_upload = s3_sub.add_parser("upload", help="Upload file to S3")
    s3_upload.add_argument("--bucket", required=True)
    s3_upload.add_argument("--file", required=True)
    s3_upload.add_argument("--key", default=None)

    s3_download = s3_sub.add_parser("download", help="Download file from S3")
    s3_download.add_argument("--bucket", required=True)
    s3_download.add_argument("--key", required=True)
    s3_download.add_argument("--dest", required=True)

    s3_delete = s3_sub.add_parser("delete-bucket", help="Delete bucket(s)")
    s3_delete.add_argument("--bucket", help="Specific bucket name")
    s3_delete.add_argument("--all", action="store_true", help="Delete ALL buckets in account")
    s3_delete.add_argument("--force", action="store_true", help="Empty bucket(s) before deleting")

    s3_sub.add_parser("list-buckets", help="List all S3 buckets")

    s3_list_obj = s3_sub.add_parser("list-objects", help="List objects in a bucket")
    s3_list_obj.add_argument("--bucket", required=True)

    # Lambda
    lam = subparsers.add_parser("lambda", help="Lambda operations")
    lam_sub = lam.add_subparsers(dest="action", required=True)

    lam_create = lam_sub.add_parser("create", help="Create Lambda function")
    lam_create.add_argument("--function-name", required=True)
    lam_create.add_argument("--runtime", default="python3.11")
    lam_create.add_argument("--role-arn", required=True)
    lam_create.add_argument("--handler", default="app.lambda_handler")
    lam_create.add_argument("--zip-file", required=True)
    lam_create.add_argument("--timeout", type=int, default=30)
    lam_create.add_argument("--memory-size", type=int, default=128)
    lam_create.add_argument("--env", default="", help="Comma-separated key=value pairs")

    lam_update_code = lam_sub.add_parser("update-code", help="Update Lambda code")
    lam_update_code.add_argument("--function-name", required=True)
    lam_update_code.add_argument("--zip-file", required=True)
    lam_update_code.add_argument("--publish", action="store_true", default=False)

    lam_update_config = lam_sub.add_parser("update-config", help="Update Lambda config")
    lam_update_config.add_argument("--function-name", required=True)
    lam_update_config.add_argument("--timeout", type=int, default=None)
    lam_update_config.add_argument("--memory-size", type=int, default=None)
    lam_update_config.add_argument("--role-arn", default=None)
    lam_update_config.add_argument("--handler", default=None)
    lam_update_config.add_argument("--runtime", default=None)
    lam_update_config.add_argument("--env", default="", help="Comma-separated key=value pairs")

    lam_invoke = lam_sub.add_parser("invoke", help="Invoke Lambda")
    lam_invoke.add_argument("--function-name", required=True)
    lam_invoke.add_argument("--payload-file", default=None)

    lam_delete = lam_sub.add_parser("delete", help="Delete Lambda function")
    lam_delete.add_argument("--function-name", required=True)

    lam_sub.add_parser("list", help="List all Lambda functions")

    # IAM
    iam = subparsers.add_parser("iam", help="IAM operations")
    iam_sub = iam.add_subparsers(dest="action", required=True)

    iam_cu = iam_sub.add_parser("create-user", help="Create IAM user")
    iam_cu.add_argument("--username", required=True)

    iam_du = iam_sub.add_parser("delete-user", help="Delete IAM user")
    iam_du.add_argument("--username", required=True)

    iam_ap = iam_sub.add_parser("attach-policy", help="Attach policy to user")
    iam_ap.add_argument("--username", required=True)
    iam_ap.add_argument("--policy-arn", required=True)

    iam_dp = iam_sub.add_parser("detach-policy", help="Detach policy from user")
    iam_dp.add_argument("--username", required=True)
    iam_dp.add_argument("--policy-arn", required=True)

    iam_cr = iam_sub.add_parser("create-role", help="Create IAM role")
    iam_cr.add_argument("--role-name", required=True)
    iam_cr.add_argument("--assume-role-policy-file", required=True)

    iam_sub.add_parser("list-users", help="List all IAM users")
    iam_sub.add_parser("list-roles", help="List all IAM roles")

    # Schedule
    sched = subparsers.add_parser("schedule", help="Scheduling operations")
    sched_sub = sched.add_subparsers(dest="action", required=True)
    
    sched_add = sched_sub.add_parser("add", help="Add a new schedule to config and system")
    sched_add.add_argument("--name", required=True, help="Name of the task")
    sched_add.add_argument("--schedule", required=True, help="Cron or friendly syntax (every Xs)")
    sched_add.add_argument("--command", required=True, help="Internal CLI command to run (e.g. 'ec2 list')")
    sched_add.add_argument("--once", action="store_true", help="Auto-disable task after one run")

    return parser


DESTRUCTIVE_ACTIONS = {
    ("ec2", "terminate"),
    ("s3", "delete-bucket"),
    ("lambda", "delete"),
    ("iam", "delete-user"),
}


def confirm_action(service: str, action: str, resource: str, skip: bool = False) -> bool:
    """Ask the user to confirm a destructive action."""
    if skip:
        return True
    answer = input(f"⚠️  Confirm {service} {action} on '{resource}'? [y/N]: ").strip().lower()
    return answer in ("y", "yes")


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    try:
        config = AppConfig.load(args.config)
    except Exception as exc:
        print(f"Failed to load config: {exc}", file=sys.stderr)
        return 2

    dry_run = args.dry_run
    skip_confirm = args.yes

    # 1. Check for internal scheduling helpers first

    if args.get_cron:
        python_bin = sys.executable
        script_path = os.path.abspath(__file__)
        cfg_path = os.path.abspath(args.config)
        for s in config.schedules:
            if not s.enabled:
                continue
            
            # Support "every Xs" format
            if s.schedule.startswith("every ") and s.schedule.endswith("s"):
                try:
                    seconds = int(s.schedule.replace("every ", "").replace("s", ""))
                    if seconds < 1 or seconds >= 60:
                        raise ValueError("Seconds must be between 1 and 59")
                    
                    # Generate multiple cron lines with sleep offsets
                    print(f"# TASK: {s.name}")
                    for offset in range(0, 60, seconds):
                        sleep_cmd = f"sleep {offset}; " if offset > 0 else ""
                        cmd_prefix = f" --task-name '{s.name}'" if s.once else ""
                        print(f"* * * * * {sleep_cmd}{python_bin} {script_path} --config {cfg_path} -y{cmd_prefix} {s.command}")
                except ValueError:
                    print(f"# ERROR: Invalid second interval in '{s.name}'", file=sys.stderr)
            else:
                # Standard cron format
                cmd_prefix = f" --task-name '{s.name}'" if s.once else ""
                print(f"# TASK: {s.name}")
                print(f"{s.schedule} {python_bin} {script_path} --config {cfg_path} -y{cmd_prefix} {s.command}")
        return 0

    if args.get_win_tasks:
        for s in config.schedules:
            if s.enabled:
                # Format: Name|Schedule|Command|IntervalSeconds|OnceFlag
                interval = "0"
                sched = s.schedule
                if s.schedule.startswith("every ") and s.schedule.endswith("s"):
                    interval = s.schedule.replace("every ", "").replace("s", "")
                    sched = "HIGH_FREQ" # Flag for PowerShell
                
                once = "1" if s.once else "0"
                print(f"{s.name}|{sched}|{s.command}|{interval}|{once}")
        return 0

    if args.run_high_freq:
        import time
        import subprocess
        
        # Find all high-frequency tasks
        hf_tasks = [s for s in config.schedules if s.enabled and s.schedule.startswith("every ") and s.schedule.endswith("s")]
        
        if not hf_tasks:
            print("No high-frequency tasks (every Xs) found in config.")
            return 0
            
        print(f"🚀 Starting High-Frequency Runner for {len(hf_tasks)} task(s)...")
        print("Press Ctrl+C to stop.")
        
        # Parse intervals
        tasks_with_intervals = []
        for t in hf_tasks:
            try:
                raw = t.schedule.replace("every ", "")
                if raw.endswith("s"):
                    seconds = int(raw.replace("s", ""))
                elif raw.endswith("m"):
                    seconds = int(raw.replace("m", "")) * 60
                elif raw.endswith("h"):
                    seconds = int(raw.replace("h", "")) * 3600
                else:
                    continue
                
                tasks_with_intervals.append({"task": t, "interval": seconds, "last_run": 0})
                print(f" - {t.name}: every {raw} ({seconds}s)")
            except ValueError:
                continue
        
        python_bin = sys.executable
        script_path = os.path.abspath(__file__)
        cfg_path = os.path.abspath(args.config)

        try:
            while True:
                now = time.time()
                for item in tasks_with_intervals:
                    if now - item["last_run"] >= item["interval"]:
                        t = item["task"]
                        print(f"[{time.strftime('%H:%M:%S')}] Executing: {t.name} -> {t.command}")
                        # Run command in a separate process
                        cmd_suffix = f' --task-name "{t.name}"' if t.once else ""
                        full_cmd = f'"{python_bin}" "{script_path}" --config "{cfg_path}" -y {t.command}{cmd_suffix}'
                        subprocess.Popen(full_cmd, shell=True)
                        item["last_run"] = now
                time.sleep(1)
        except KeyboardInterrupt:
            print("\nRunner stopped.")
            return 0

    tool = AWSAutomationTool(config, config_path=args.config)

    try:
        if args.service == "ai":
            result = tool.process_ai_command(args.prompt, skip_confirm)

        elif args.service == "test-alert":
            if dry_run:
                print("[DRY-RUN] Would send test alert via SNS")
                return 0
            test_result = OperationResult(
                service="System",
                action="test-alert",
                resource="SNS",
                message=args.message,
                success=True,
            )
            tool._notify(test_result)
            result = test_result

        elif args.service == "ec2":
            if args.action == "list":
                result = tool.ec2_list()
            elif args.action == "create":
                if dry_run:
                    print(f"[DRY-RUN] Would create EC2 instance: ami={args.ami}, type={args.instance_type or config.defaults.ec2_instance_type}")
                    return 0
                result = tool.ec2_create(
                    ami=args.ami,
                    instance_type=args.instance_type,
                    key_name=args.key_name,
                    name=args.name,
                    security_group_ids=parse_csv(args.security_group_ids),
                    subnet_id=args.subnet_id,
                    user_data_file=args.user_data_file,
                    iam_instance_profile=args.iam_instance_profile,
                    count=args.count,
                )
            elif args.action == "start":
                if dry_run:
                    print(f"[DRY-RUN] Would start {'all instances' if args.all else args.instance_id}")
                    return 0
                result = tool.ec2_start(args.instance_id, args.all)
            elif args.action == "stop":
                if dry_run:
                    print(f"[DRY-RUN] Would stop {'all instances' if args.all else args.instance_id}")
                    return 0
                if args.all and not confirm_action("EC2", "stop", "ALL instances", skip_confirm):
                    print("Aborted.")
                    return 0
                result = tool.ec2_stop(args.instance_id, args.all)
            elif args.action == "reboot":
                if dry_run:
                    print(f"[DRY-RUN] Would reboot {'all instances' if args.all else args.instance_id}")
                    return 0
                result = tool.ec2_reboot(args.instance_id, args.all)
            elif args.action == "terminate":
                if dry_run:
                    print(f"[DRY-RUN] Would terminate {'all instances' if args.all else args.instance_id}")
                    return 0
                target = "ALL instances" if args.all else args.instance_id
                if not confirm_action("EC2", "terminate", target, skip_confirm):
                    print("Aborted.")
                    return 0
                result = tool.ec2_terminate(args.instance_id, args.all)
            elif args.action == "describe":
                result = tool.ec2_describe(args.instance_id)
            else:
                raise ValueError(f"Unsupported EC2 action: {args.action}")

        elif args.service == "s3":
            if args.action == "list-buckets":
                result = tool.s3_list_buckets()
            elif args.action == "list-objects":
                result = tool.s3_list_objects(args.bucket)
            elif args.action == "create-bucket":
                if dry_run:
                    print(f"[DRY-RUN] Would create S3 bucket: {args.bucket}")
                    return 0
                result = tool.s3_create_bucket(args.bucket, args.acl)
            elif args.action == "upload":
                if dry_run:
                    print(f"[DRY-RUN] Would upload {args.file} to s3://{args.bucket}/{args.key or args.file}")
                    return 0
                result = tool.s3_upload(args.bucket, args.file, args.key)
            elif args.action == "download":
                if dry_run:
                    print(f"[DRY-RUN] Would download s3://{args.bucket}/{args.key} to {args.dest}")
                    return 0
                result = tool.s3_download(args.bucket, args.key, args.dest)
            elif args.action == "delete-bucket":
                if dry_run:
                    print(f"[DRY-RUN] Would delete S3 bucket: {'all' if args.all else args.bucket} (force={args.force})")
                    return 0
                target = "ALL buckets" if args.all else args.bucket
                if not confirm_action("S3", "delete-bucket", target, skip_confirm):
                    print("Aborted.")
                    return 0
                result = tool.s3_delete_bucket(args.bucket, args.force, args.all)
            else:
                raise ValueError(f"Unsupported S3 action: {args.action}")

        elif args.service == "lambda":
            if args.action == "list":
                result = tool.lambda_list()
            elif args.action == "create":
                if dry_run:
                    print(f"[DRY-RUN] Would create Lambda function: {args.function_name}")
                    return 0
                result = tool.lambda_create(
                    function_name=args.function_name,
                    runtime=args.runtime,
                    role_arn=args.role_arn,
                    handler=args.handler,
                    zip_file=args.zip_file,
                    timeout=args.timeout,
                    memory_size=args.memory_size,
                    env_vars=parse_kv_pairs(args.env),
                )
            elif args.action == "update-code":
                if dry_run:
                    print(f"[DRY-RUN] Would update code for Lambda: {args.function_name}")
                    return 0
                result = tool.lambda_update_code(args.function_name, args.zip_file, args.publish)
            elif args.action == "update-config":
                if dry_run:
                    print(f"[DRY-RUN] Would update config for Lambda: {args.function_name}")
                    return 0
                result = tool.lambda_update_config(
                    function_name=args.function_name,
                    timeout=args.timeout,
                    memory_size=args.memory_size,
                    role_arn=args.role_arn,
                    handler=args.handler,
                    runtime=args.runtime,
                    env_vars=parse_kv_pairs(args.env),
                )
            elif args.action == "invoke":
                if dry_run:
                    print(f"[DRY-RUN] Would invoke Lambda: {args.function_name}")
                    return 0
                result = tool.lambda_invoke(args.function_name, args.payload_file)
            elif args.action == "delete":
                if dry_run:
                    print(f"[DRY-RUN] Would delete Lambda: {args.function_name}")
                    return 0
                if not confirm_action("Lambda", "delete", args.function_name, skip_confirm):
                    print("Aborted.")
                    return 0
                result = tool.lambda_delete(args.function_name)
            else:
                raise ValueError(f"Unsupported Lambda action: {args.action}")

        elif args.service == "iam":
            if args.action == "list-users":
                result = tool.iam_list_users()
            elif args.action == "list-roles":
                result = tool.iam_list_roles()
            elif args.action == "create-user":
                if dry_run:
                    print(f"[DRY-RUN] Would create IAM user: {args.username}")
                    return 0
                result = tool.iam_create_user(args.username)
            elif args.action == "delete-user":
                if dry_run:
                    print(f"[DRY-RUN] Would delete IAM user: {args.username}")
                    return 0
                if not confirm_action("IAM", "delete-user", args.username, skip_confirm):
                    print("Aborted.")
                    return 0
                result = tool.iam_delete_user(args.username)
            elif args.action == "attach-policy":
                if dry_run:
                    print(f"[DRY-RUN] Would attach {args.policy_arn} to {args.username}")
                    return 0
                result = tool.iam_attach_policy(args.username, args.policy_arn)
            elif args.action == "detach-policy":
                if dry_run:
                    print(f"[DRY-RUN] Would detach {args.policy_arn} from {args.username}")
                    return 0
                result = tool.iam_detach_policy(args.username, args.policy_arn)
            elif args.action == "create-role":
                if dry_run:
                    print(f"[DRY-RUN] Would create IAM role: {args.role_name}")
                    return 0
                result = tool.iam_create_role(args.role_name, args.assume_role_policy_file)
            else:
                raise ValueError(f"Unsupported IAM action: {args.action}")

        elif args.service == "schedule":
            if args.action == "add":
                if dry_run:
                    print(f"[DRY-RUN] Would add schedule: {args.name} running '{args.command}' at '{args.schedule}'")
                    return 0
                result = tool.schedule_add(args.name, args.schedule, args.command, args.once)
            else:
                raise ValueError(f"Unsupported schedule action: {args.action}")

        else:
            raise ValueError(f"Unsupported service: {args.service}")

        if result.success:
            print(result.message)
            if result.data:
                print(json.dumps(result.data, indent=2, cls=DateTimeEncoder))
            return 0
        print(result.message, file=sys.stderr)
        # Handle run-once disabling
        if args.task_name:
            tool.disable_task(args.task_name)
            
        return 0 if result.success else 1

    except Exception as exc:
        # Final safety net with notification
        fail_result = OperationResult(
            service=getattr(args, "service", "Unknown"),
            action=getattr(args, "action", "Unknown"),
            resource="",
            message=f"Unexpected fatal error: {exc}",
            success=False,
        )
        try:
            tool._notify(fail_result)
        except Exception:
            pass
        print(fail_result.message, file=sys.stderr)
        tool.logger.exception("Unhandled exception")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
