from __future__ import annotations

import json
import platform
import textwrap
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

import boto3
from botocore.exceptions import BotoCoreError, ClientError


@dataclass
class NotificationPayload:
    service: str
    action: str
    status: str
    resource: str
    message: str
    region: str
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"))
    hostname: str = field(default_factory=platform.node)


def format_email_body(payload: NotificationPayload, sender_name: str = "Cloud Automation Bot") -> str:
    """Format a human-readable email body for SNS notifications."""
    status_icon = "✅" if payload.status == "SUCCESS" else "❌"
    border = "=" * 60

    body = textwrap.dedent(f"""\
        {border}
          {sender_name} — Operation Report
        {border}

        Status   : {status_icon} {payload.status}
        Service  : {payload.service}
        Action   : {payload.action}
        Resource : {payload.resource}
        Region   : {payload.region}

        {"-" * 60}
        Details:
        {payload.message}
        {"-" * 60}

        Timestamp : {payload.timestamp}
        Host      : {payload.hostname}

        {border}
        This is an automated notification from the Cloud Automation
        Scripting Toolkit. Do not reply to this email.
        {border}
    """)
    return body


def format_email_subject(payload: NotificationPayload) -> str:
    """Build a concise subject line (SNS truncates at 100 chars)."""
    prefix = "✅" if payload.status == "SUCCESS" else "❌"
    subject = f"{prefix} [{payload.service}] {payload.action} — {payload.status}"
    return subject[:100]


class SNSNotifier:
    def __init__(
        self,
        region: str,
        topic_arn: str,
        enabled: bool = True,
        session: Optional[boto3.Session] = None,
        sender_name: str = "Cloud Automation Bot",
    ):
        self.region = region
        self.topic_arn = topic_arn
        self.enabled = enabled
        self.sender_name = sender_name
        session = session or boto3.Session()
        self.client = session.client("sns", region_name=region)

    def send(self, payload: NotificationPayload) -> bool:
        if not self.enabled or not self.topic_arn:
            return False

        subject = format_email_subject(payload)
        body = format_email_body(payload, self.sender_name)

        try:
            self.client.publish(TopicArn=self.topic_arn, Subject=subject, Message=body)
            return True
        except (ClientError, BotoCoreError):
            return False
