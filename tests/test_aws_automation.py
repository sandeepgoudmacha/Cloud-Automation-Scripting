"""Unit tests for the Cloud Automation Scripting Toolkit.

All AWS calls are mocked — no real AWS resources are created or modified.
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

# Ensure project root is on sys.path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.utils.config import AppConfig, AWSConfig, DefaultsConfig
from scripts.utils.notification import NotificationPayload, format_email_body, format_email_subject


# ---------------------------------------------------------------------------
# Config tests
# ---------------------------------------------------------------------------
class TestAppConfig(unittest.TestCase):
    def test_load_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            AppConfig.load("nonexistent_config.yaml")

    def test_from_dict_empty_profile_becomes_none(self):
        data = {"aws": {"region": "us-east-1", "profile": ""}}
        cfg = AppConfig.from_dict(data)
        self.assertIsNone(cfg.aws.profile)

    def test_from_dict_with_profile(self):
        data = {"aws": {"region": "eu-west-1", "profile": "myprofile"}}
        cfg = AppConfig.from_dict(data)
        self.assertEqual(cfg.aws.profile, "myprofile")

    def test_defaults(self):
        cfg = AppConfig()
        self.assertEqual(cfg.defaults.ec2_instance_type, "t3.micro")
        self.assertIsInstance(cfg.defaults.ec2_security_group_ids, list)
        self.assertEqual(len(cfg.defaults.ec2_security_group_ids), 0)


# ---------------------------------------------------------------------------
# Notification tests
# ---------------------------------------------------------------------------
class TestNotification(unittest.TestCase):
    def test_format_email_subject_success(self):
        p = NotificationPayload("EC2", "create", "SUCCESS", "i-123", "ok", "us-east-1")
        subj = format_email_subject(p)
        self.assertIn("EC2", subj)
        self.assertIn("SUCCESS", subj)
        self.assertTrue(len(subj) <= 100)

    def test_format_email_subject_error(self):
        p = NotificationPayload("S3", "delete-bucket", "ERROR", "my-bucket", "fail", "us-east-1")
        subj = format_email_subject(p)
        self.assertIn("ERROR", subj)

    def test_format_email_body_contains_details(self):
        p = NotificationPayload("Lambda", "invoke", "SUCCESS", "my-func", "invoked", "ap-south-1")
        body = format_email_body(p)
        self.assertIn("Lambda", body)
        self.assertIn("invoke", body)
        self.assertIn("my-func", body)
        self.assertIn("SUCCESS", body)

    @patch("scripts.utils.notification.boto3")
    def test_sns_notifier_disabled(self, mock_boto3):
        from scripts.utils.notification import SNSNotifier
        notifier = SNSNotifier("us-east-1", "arn:aws:sns:us-east-1:123:topic", enabled=False)
        p = NotificationPayload("EC2", "stop", "SUCCESS", "i-123", "stopped", "us-east-1")
        self.assertFalse(notifier.send(p))

    @patch("scripts.utils.notification.boto3")
    def test_sns_notifier_send_success(self, mock_boto3):
        from scripts.utils.notification import SNSNotifier
        mock_session = MagicMock()
        mock_client = MagicMock()
        mock_session.client.return_value = mock_client
        notifier = SNSNotifier("us-east-1", "arn:aws:sns:us-east-1:123:topic", session=mock_session)
        p = NotificationPayload("EC2", "create", "SUCCESS", "i-123", "created", "us-east-1")
        self.assertTrue(notifier.send(p))
        mock_client.publish.assert_called_once()


# ---------------------------------------------------------------------------
# AWSAutomationTool tests (mocked boto3 clients)
# ---------------------------------------------------------------------------
class TestAWSAutomationTool(unittest.TestCase):
    @patch("boto3.Session")
    @patch("scripts.utils.notification.boto3")
    def setUp(self, mock_notif_boto, mock_boto_session_cls):
        self.mock_session = MagicMock()
        mock_boto_session_cls.return_value = self.mock_session

        self.mock_ec2 = MagicMock()
        self.mock_s3 = MagicMock()
        self.mock_lambda = MagicMock()
        self.mock_iam = MagicMock()
        self.mock_sns = MagicMock()

        def client_side_effect(service, **kwargs):
            return {"ec2": self.mock_ec2, "s3": self.mock_s3,
                    "lambda": self.mock_lambda, "iam": self.mock_iam,
                    "sns": self.mock_sns}.get(service, MagicMock())

        self.mock_session.client.side_effect = client_side_effect

        from scripts.aws_automation import AWSAutomationTool
        cfg = AppConfig.from_dict({
            "aws": {"region": "us-east-1", "profile": ""},
            "notifications": {"enabled": False, "sns_topic_arn": ""},
            "logging": {"level": "DEBUG", "file": "logs/test.log"},
        })
        self.tool = AWSAutomationTool(cfg)

    # -- EC2 --
    def test_ec2_create_success(self):
        self.mock_ec2.run_instances.return_value = {
            "Instances": [{"InstanceId": "i-abc123"}]
        }
        result = self.tool.ec2_create("ami-test", "t3.micro", None, "test", [], None, None, None, 1)
        self.assertTrue(result.success)
        self.assertIn("i-abc123", result.message)

    def test_ec2_create_failure(self):
        from botocore.exceptions import ClientError
        self.mock_ec2.run_instances.side_effect = ClientError(
            {"Error": {"Code": "InvalidAMIID", "Message": "bad ami"}}, "RunInstances"
        )
        result = self.tool.ec2_create("ami-bad", "t3.micro", None, None, [], None, None, None, 1)
        self.assertFalse(result.success)

    def test_ec2_stop(self):
        self.mock_ec2.stop_instances.return_value = {}
        result = self.tool.ec2_stop("i-abc123")
        self.assertTrue(result.success)

    def test_ec2_start(self):
        self.mock_ec2.start_instances.return_value = {}
        result = self.tool.ec2_start("i-abc123")
        self.assertTrue(result.success)

    def test_ec2_terminate(self):
        self.mock_ec2.terminate_instances.return_value = {}
        result = self.tool.ec2_terminate("i-abc123")
        self.assertTrue(result.success)

    def test_ec2_list(self):
        mock_paginator = MagicMock()
        mock_paginator.paginate.return_value = [
            {"Reservations": [{"Instances": [
                {"InstanceId": "i-1", "State": {"Name": "running"}, "InstanceType": "t3.micro", "Tags": [{"Key": "Name", "Value": "web"}]}
            ]}]}
        ]
        self.mock_ec2.get_paginator.return_value = mock_paginator
        result = self.tool.ec2_list()
        self.assertTrue(result.success)
        self.assertIn("1 instance", result.message)

    # -- S3 --
    def test_s3_create_bucket(self):
        self.mock_s3.create_bucket.return_value = {}
        result = self.tool.s3_create_bucket("test-bucket")
        self.assertTrue(result.success)

    def test_s3_list_buckets(self):
        self.mock_s3.list_buckets.return_value = {"Buckets": [{"Name": "b1", "CreationDate": "2026-01-01"}]}
        result = self.tool.s3_list_buckets()
        self.assertTrue(result.success)
        self.assertIn("1 bucket", result.message)

    def test_s3_delete_bucket(self):
        self.mock_s3.delete_bucket.return_value = {}
        result = self.tool.s3_delete_bucket("test-bucket", force=False)
        self.assertTrue(result.success)

    # -- Lambda --
    def test_lambda_list(self):
        mock_paginator = MagicMock()
        mock_paginator.paginate.return_value = [
            {"Functions": [{"FunctionName": "fn1", "Runtime": "python3.11", "MemorySize": 128, "LastModified": "2026-01-01"}]}
        ]
        self.mock_lambda.get_paginator.return_value = mock_paginator
        result = self.tool.lambda_list()
        self.assertTrue(result.success)
        self.assertIn("1 function", result.message)

    def test_lambda_delete(self):
        self.mock_lambda.delete_function.return_value = {}
        result = self.tool.lambda_delete("fn1")
        self.assertTrue(result.success)

    # -- IAM --
    def test_iam_create_user(self):
        self.mock_iam.create_user.return_value = {}
        result = self.tool.iam_create_user("testuser")
        self.assertTrue(result.success)
        self.assertIn("testuser", result.message)

    def test_iam_delete_user(self):
        self.mock_iam.delete_user.return_value = {}
        result = self.tool.iam_delete_user("testuser")
        self.assertTrue(result.success)

    def test_iam_attach_policy(self):
        self.mock_iam.attach_user_policy.return_value = {}
        result = self.tool.iam_attach_policy("testuser", "arn:aws:iam::aws:policy/ReadOnlyAccess")
        self.assertTrue(result.success)

    def test_iam_detach_policy(self):
        self.mock_iam.detach_user_policy.return_value = {}
        result = self.tool.iam_detach_policy("testuser", "arn:aws:iam::aws:policy/ReadOnlyAccess")
        self.assertTrue(result.success)

    def test_iam_list_users(self):
        mock_paginator = MagicMock()
        mock_paginator.paginate.return_value = [
            {"Users": [{"UserName": "admin", "UserId": "A1", "CreateDate": "2026-01-01"}]}
        ]
        self.mock_iam.get_paginator.return_value = mock_paginator
        result = self.tool.iam_list_users()
        self.assertTrue(result.success)
        self.assertIn("1 user", result.message)

    def test_iam_create_user_already_exists(self):
        from botocore.exceptions import ClientError
        self.mock_iam.create_user.side_effect = ClientError(
            {"Error": {"Code": "EntityAlreadyExists", "Message": "exists"}}, "CreateUser"
        )
        result = self.tool.iam_create_user("existing")
        self.assertFalse(result.success)


# ---------------------------------------------------------------------------
# CLI / argparse tests
# ---------------------------------------------------------------------------
class TestCLI(unittest.TestCase):
    def test_dry_run_flag_parsed(self):
        from scripts.aws_automation import build_parser
        parser = build_parser()
        args = parser.parse_args(["--dry-run", "ec2", "list"])
        self.assertTrue(args.dry_run)
        self.assertEqual(args.service, "ec2")
        self.assertEqual(args.action, "list")

    def test_yes_flag_parsed(self):
        from scripts.aws_automation import build_parser
        parser = build_parser()
        args = parser.parse_args(["-y", "ec2", "terminate", "--instance-id", "i-123"])
        self.assertTrue(args.yes)

    def test_iam_subcommand_parsed(self):
        from scripts.aws_automation import build_parser
        parser = build_parser()
        args = parser.parse_args(["iam", "create-user", "--username", "bob"])
        self.assertEqual(args.service, "iam")
        self.assertEqual(args.action, "create-user")
        self.assertEqual(args.username, "bob")

    def test_confirm_action_skip(self):
        from scripts.aws_automation import confirm_action
        self.assertTrue(confirm_action("EC2", "terminate", "i-123", skip=True))


if __name__ == "__main__":
    unittest.main()
