# Cloud Automation Scripting Toolkit

A professional, end-to-end AWS automation toolkit built with **Python**, featuring **Bash** and **PowerShell** helpers for scheduling. This toolkit is designed for reliability, transparency, and ease of use.

## Core Features

- **Multi-Service Support**: 
  - **EC2**: Create, start, stop, reboot, describe, list, and terminate instances.
  - **S3**: Create buckets, upload/download files, list buckets/objects, and delete buckets (with force empty).
  - **Lambda**: Create, update code/config, invoke, list, and delete functions.
  - **IAM**: Create/delete users, attach/detach policies, create roles, and list users.
- **Safety First**:
  - **Dry Run Mode**: Use `--dry-run` to see what a command would do without actually executing it.
  - **Confirmation Prompts**: Destructive actions (like terminating instances or deleting buckets) require manual confirmation unless the `-y/--yes` flag is used.
- **Robust Communication**:
  - **Formatted Email Alerts**: Sends human-readable notifications via AWS SNS to admins for all major actions and errors.
  - **Professional Logging**: Detailed logs with timestamps and status levels, including rotating file logs to prevent disk space issues.
- **Automation Ready**:
  - **Dynamic Scheduling**: Define all tasks and timings directly in `config.yaml` without touching script files.
  - **High-Frequency Execution**: Support for sub-minute intervals (e.g., `every 10s`).
  - **Cross-platform**: Support for Cron (Linux/macOS) and Task Scheduler (Windows).
  - **Auto-Cleanup**: One-time scheduled tasks (`once: true`) automatically disable themselves after executing.
- **AI-Powered Interface**:
  - **Natural Language CLI**: Control AWS using plain English via the Groq API (e.g., `python scripts/aws_automation.py ai "Stop all EC2 instances"`).
- **Production Quality**: Comprehensive unit tests with mocked AWS calls ensure logic correctness.

## Project Structure

```text
cloud_automation_scripting_project/
├── config.example.yaml     # Configuration template
├── requirements.txt        # Python dependencies
├── README.md               # Project overview
├── .gitignore              # Git exclusion rules
├── docs/
│   └── usage.md            # Detailed command reference
├── examples/
│   ├── sample_output.txt   # Real CLI output examples
│   ├── sample_email.txt    # Example of the formatted email alert
│   └── payload.json        # Sample Lambda invocation payload
├── scripts/
│   ├── aws_automation.py   # Main CLI tool
│   ├── setup_cron.sh       # Linux/macOS scheduling helper
│   ├── setup_scheduled_task.ps1 # Windows scheduling helper
│   └── utils/
│       ├── config.py       # Configuration management
│       ├── logger_setup.py # Logging initialization
│       └── notification.py # SNS notification logic
└── tests/
    └── test_aws_automation.py # Comprehensive unit tests
```

## Getting Started

### 1. Prerequisites
- Python 3.11+
- AWS Credentials configured (Environment variables, Shared credentials file, or IAM Role)

### 2. Installation
```bash
pip install -r requirements.txt
```

### 3. Configuration
Copy the template and update it with your settings:
```bash
cp config.example.yaml config.yaml
```
Key settings to update in `config.yaml`:
- `aws.region`: Your target AWS region (e.g., `ap-south-1`).
- `notifications.sns_topic_arn`: The ARN of your SNS topic for email alerts.

### 4. Verification
Run the built-in tests to ensure everything is set up correctly:
```bash
python -m unittest discover -s tests -v
```

## Usage Examples

### List Resources
```bash
python scripts/aws_automation.py ec2 list
python scripts/aws_automation.py s3 list-buckets
python scripts/aws_automation.py iam list-users
```

### Natural Language AI CLI
```bash
python scripts/aws_automation.py ai "Spin up two t3.micro EC2 instances named 'Temporary'"
```

### Safe Operations (Dry Run)
```bash
python scripts/aws_automation.py --dry-run ec2 terminate --instance-id i-0123456789abcdef0
```

### Destructive Operations (Force/Skip Confirmation)
```bash
python scripts/aws_automation.py -y s3 delete-bucket --bucket my-temporary-bucket --force
```

### Test Notifications
```bash
python scripts/aws_automation.py test-alert --message "Testing the notification system"
```

## Scheduling

### Linux/macOS (Cron)
```bash
bash scripts/setup_cron.sh --install
```

### Windows (Task Scheduler)
Run PowerShell as Administrator:
```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup_scheduled_task.ps1 -Action install
```

## Deliverables
- **Script Folder**: Modular and extensible Python code.
- **Usage Documentation**: Detailed guides in `docs/`.
- **Example Outputs**: Real-world scenarios in `examples/`.
- **Testing Suite**: 100% pass-rate unit tests.
