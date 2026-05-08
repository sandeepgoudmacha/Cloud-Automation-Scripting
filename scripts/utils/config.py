from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

@dataclass
class AWSConfig:
    region: str = "ap-south-1"
    profile: Optional[str] = None


@dataclass
class AIConfig:
    groq_api_key: str = ""
    model: str = "llama-3.1-8b-instant"



@dataclass
class NotificationConfig:
    enabled: bool = True
    sns_topic_arn: str = ""
    sender_name: str = "Cloud Automation Bot"


@dataclass
class LoggingConfig:
    level: str = "INFO"
    file: str = "logs/cloud_automation.log"
    max_bytes: int = 1_048_576
    backup_count: int = 5


@dataclass
class DefaultsConfig:
    ec2_instance_type: str = "t3.micro"
    ec2_ami: str = ""
    ec2_key_name: str = ""
    ec2_security_group_ids: List[str] = field(default_factory=list)
    ec2_subnet_id: str = ""
    s3_bucket_acl: str = "private"


@dataclass
class ScheduleEntry:
    name: str
    schedule: str  # Cron format or Time for Windows
    command: str   # The service and action, e.g., "ec2 list" or "ec2 stop --instance-id i-xxx"
    enabled: bool = True
    once: bool = False


@dataclass
class AppConfig:
    aws: AWSConfig = field(default_factory=AWSConfig)
    notifications: NotificationConfig = field(default_factory=NotificationConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)
    defaults: DefaultsConfig = field(default_factory=DefaultsConfig)
    ai: AIConfig = field(default_factory=AIConfig)
    schedules: List[ScheduleEntry] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AppConfig":
        config = cls(
            aws=AWSConfig(**data.get("aws", {})),
            notifications=NotificationConfig(**data.get("notifications", {})),
            defaults=DefaultsConfig(**data.get("defaults", {})),
            logging=LoggingConfig(**data.get("logging", {})),
            ai=AIConfig(**data.get("ai", {})),
            schedules=[ScheduleEntry(**s) for s in data.get("schedules", [])]
        )
        # Normalize empty profile
        if config.aws.profile == "":
            config.aws.profile = None
        return config

    @staticmethod
    def load(path: str) -> "AppConfig":
        config_path = Path(path)
        if not config_path.exists():
            raise FileNotFoundError(f"Config file not found: {path}")
        with config_path.open("r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        return AppConfig.from_dict(data)
