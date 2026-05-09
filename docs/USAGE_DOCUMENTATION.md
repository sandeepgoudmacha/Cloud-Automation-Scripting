# Cloud Automation Scripting Toolkit
## Complete Usage Documentation

## Executive Summary

The **Cloud Automation Scripting Toolkit** is a professional, production-grade Python-based automation platform designed for managing AWS cloud resources programmatically. It provides a unified command-line interface (CLI) for orchestrating EC2, S3, Lambda, and IAM operations with built-in safety mechanisms, comprehensive logging, and intelligent alerting capabilities.

### Key Value Propositions

| Feature | Benefit |
|---------|---------|
| **Multi-Service Support** | Manage EC2, S3, Lambda, and IAM from one unified CLI |
| **Safety First** | Dry-run mode, confirmation prompts, and force-delete protection |
| **Intelligent Alerts** | SNS email notifications for all critical actions |
| **Cross-Platform** | Runs on Linux, macOS, and Windows with native scheduling |
| **Zero-Config Automation** | Define all tasks in YAML—no script editing needed |
| **Production Ready** | Full unit test coverage and professional logging |

---

## Table of Contents

1. [Quick Start (5 Minutes)](#quick-start)
2. [Installation](#installation)
3. [Configuration](#configuration)
4. [Command Reference](#command-reference)
   - [AI Natural Language Operations](#ai-natural-language-operations)
   - [EC2 Operations](#ec2-operations)
   - [S3 Operations](#s3-operations)
   - [Lambda Operations](#lambda-operations)
   - [IAM Operations](#iam-operations)
   - [Testing & Utilities](#testing--utilities)
5. [Scheduling (Automation)](#scheduling)
6. [Real-World Examples](#real-world-examples)
7. [Troubleshooting & FAQs](#troubleshooting--faqs)
8. [Best Practices](#best-practices)
9. [Appendices](#appendices)

---

## Quick Start

### Prerequisites

- **Python 3.11+** (check with `python --version`)
- **AWS Credentials** configured on your system (Environment variables, IAM Role, or Shared credentials file)
- **Terminal** access (Bash, Zsh, PowerShell, or CMD)

### 60-Second Setup

```bash
# 1. Clone/download the project
cd cloud_automation_scripting_project

# 2. Install dependencies
pip install -r requirements.txt

# 3. Set up configuration
cp config.example.yaml config.yaml
# Now edit config.yaml with your AWS region and SNS topic

# 4. Verify installation
python -m unittest discover -s tests -v

# 5. Run your first command
python scripts/aws_automation.py ec2 list
```

### Verify Everything Works

```bash
# Test AWS connectivity (lists EC2 instances)
$ python scripts/aws_automation.py ec2 list

# Expected output:
# 2026-05-06 10:15:32 | INFO | EC2 | list | Listing instances
# Found 0 instance(s)
# []
```

✅ **You're ready to start automating!**

---

## Installation

### Step 1: Verify Python Version

```bash
$ python --version
Python 3.11.5        # ✅ Good
```

If you don't have Python 3.11+, download it from [python.org](https://www.python.org/downloads/).

### Step 2: Clone or Download the Project

```bash
# Using Git
git clone <repository-url>
cd cloud_automation_scripting_project

# Or simply extract the ZIP file and navigate to it
```

### Step 3: Install Dependencies

```bash
# Option A: Using pip (recommended)
pip install -r requirements.txt

# Option B: Using pip with --user flag (no admin needed)
pip install --user -r requirements.txt

# Option C: Using a virtual environment (best practice)
python -m venv venv
source venv/bin/activate    # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Step 4: Verify Dependencies

```bash
# Check that boto3 and PyYAML are installed
python -c "import boto3; import yaml; print('✅ All dependencies installed')"
```

### Step 5: Configure AWS Credentials

The toolkit uses AWS credentials from one of these sources (in order of priority):

1. **Environment Variables**
   ```bash
   export AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE
   export AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY
   export AWS_DEFAULT_REGION=ap-south-1
   ```

2. **AWS Credentials File** (`~/.aws/credentials`)
   ```ini
   [default]
   aws_access_key_id = AKIAIOSFODNN7EXAMPLE
   aws_secret_access_key = wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY
   ```

3. **IAM Role** (if running on EC2)
   - No configuration needed; AWS automatically provides credentials

### Step 6: Run Tests

```bash
# Run all unit tests
python -m unittest discover -s tests -v

# Run a specific test
python -m unittest tests.test_aws_automation.TestAWSAutomationTool -v
```

**Expected output:**
```
test_create_instances (tests.test_aws_automation.TestEC2Operations) ... ok
test_list_instances (tests.test_aws_automation.TestEC2Operations) ... ok
...
Ran 42 tests in 3.245s
OK
```

---

## Configuration

### Configuration File Overview

The toolkit reads its configuration from `config.yaml`. Create this file by copying the template:

```bash
cp config.example.yaml config.yaml
```

### Configuration Structure

#### 1. AI Configuration (`ai` section)

```yaml
ai:
  groq_api_key: "gsk_YourAPIKeyHere..."
  model: "llama-3.1-8b-instant"
```

| Setting | Purpose | Example |
|---------|---------|---------|
| `groq_api_key` | API key for the Groq LLM service | `gsk_abc123...` |
| `model` | AI model to use for translations | `llama-3.1-8b-instant` |

#### 2. AWS Connection (`aws` section)

```yaml
aws:
  region: ap-south-1         # Primary AWS region
  profile: ""                # Optional AWS CLI profile (leave empty for default)
```

| Setting | Purpose | Example |
|---------|---------|---------|
| `region` | Target AWS region for all operations | `us-east-1`, `eu-west-1`, `ap-south-1` |
| `profile` | Named AWS CLI profile | `production`, `staging`, or leave blank |

**Common AWS Regions:**
- `us-east-1` — US East (N. Virginia)
- `us-west-2` — US West (Oregon)
- `eu-west-1` — EU (Ireland)
- `ap-south-1` — Asia Pacific (Mumbai)
- `ap-southeast-1` — Asia Pacific (Singapore)

#### 2. Notifications (`notifications` section)

```yaml
notifications:
  enabled: true
  sns_topic_arn: "arn:aws:sns:ap-south-1:013579168699:cloud-automation-alert"
  sender_name: "Cloud Automation Bot"
```

| Setting | Purpose | Example |
|---------|---------|---------|
| `enabled` | Enable/disable email alerts | `true` or `false` |
| `sns_topic_arn` | SNS topic for notifications | See [AWS SNS Setup](#aws-sns-setup) |
| `sender_name` | Display name in emails | Any friendly name |

**To find your SNS Topic ARN:**
```bash
aws sns list-topics --region ap-south-1 --query 'Topics[].TopicArn'
```

#### 3. Logging (`logging` section)

```yaml
logging:
  level: INFO                 # DEBUG, INFO, WARNING, ERROR
  file: logs/cloud_automation.log
  max_bytes: 1048576          # 1 MB per file
  backup_count: 5             # Keep last 5 rotated files
```

| Setting | Purpose | Example |
|---------|---------|---------|
| `level` | Logging verbosity | `DEBUG` (verbose) → `ERROR` (errors only) |
| `file` | Log file path | `logs/cloud_automation.log` |
| `max_bytes` | Rotate when file exceeds this size | `1048576` = 1 MB |
| `backup_count` | Number of rotated backups to keep | `5` (oldest deleted) |

#### 4. Resource Defaults (`defaults` section)

```yaml
defaults:
  # EC2 Defaults
  ec2_instance_type: t3.micro
  ec2_ami: "ami-034a8236c75419857"      # Ubuntu 22.04 LTS in ap-south-1
  ec2_key_name: "automation-key"
  ec2_security_group_ids: []            # List like ["sg-123", "sg-456"]
  ec2_subnet_id: ""
  
  # S3 Defaults
  s3_bucket_acl: private
```

Use these defaults to avoid repeating options on every command.

**To find available AMIs in your region:**
```bash
aws ec2 describe-images --owners amazon --filters \
  "Name=root-device-type,Values=ebs" \
  "Name=virtualization-type,Values=hvm" \
  --region ap-south-1 --query 'Images[0:5].[ImageId,Name]' --output table
```

#### 5. Task Schedules (`schedules` section)

```yaml
schedules:
  - name: "NightlyStopInstances"
    schedule: "0 22 * * *"    # Cron format (10 PM daily)
    command: "ec2 stop --instance-id i-0123456789abcdef0"
    enabled: false            # Set to true to activate

  - name: "QuickHealthCheck"
    schedule: "every 5m"      # Every 5 minutes (Windows: minimum 1 min)
    command: "ec2 list"
    enabled: false

  - name: "OneTimeCleanup"
    schedule: "0 21 * * *"
    command: "ec2 terminate --instance-id i-0edcfa995e8dd453c"
    once: true                # Runs once, then disables itself
    enabled: false
```

**Schedule Format Options:**

| Format | Example | Notes |
|--------|---------|-------|
| **Cron** | `0 22 * * *` | Standard cron syntax: `min hour day month dow` |
| **Friendly** | `every 10s` | Supports: `every Xs`, `every Xm`, `every Xh` |

**Cron Quick Reference:**
```
┌───────────── minute (0-59)
│ ┌───────────── hour (0-23)
│ │ ┌───────────── day of month (1-31)
│ │ │ ┌───────────── month (1-12)
│ │ │ │ ┌───────────── day of week (0-7, 0=Sunday)
│ │ │ │ │
│ │ │ │ │
* * * * *
```

**Common Cron Patterns:**
| Pattern | Meaning |
|---------|---------|
| `0 8 * * *` | Every day at 8:00 AM |
| `0 22 * * *` | Every day at 10:00 PM |
| `0 8 * * 1` | Every Monday at 8:00 AM |
| `*/30 * * * *` | Every 30 minutes |
| `0 0 1 * *` | 1st of every month at midnight |

### Example: Complete Production Configuration

```yaml
aws:
  region: us-east-1
  profile: production

notifications:
  enabled: true
  sns_topic_arn: "arn:aws:sns:us-east-1:123456789012:prod-alerts"
  sender_name: "Production Automation Bot"

logging:
  level: INFO
  file: /var/log/cloud_automation.log
  max_bytes: 5242880           # 5 MB
  backup_count: 10

defaults:
  ec2_instance_type: t3.small
  ec2_ami: "ami-0c02fb670928566fb"  # Ubuntu 22.04 LTS in us-east-1
  ec2_key_name: "prod-automation-key"
  ec2_security_group_ids: ["sg-0123456789abcdef0"]
  ec2_subnet_id: "subnet-0123456789abcdef0"
  s3_bucket_acl: private

schedules:
  - name: "MorningInstanceStart"
    schedule: "0 8 * * 1-5"    # 8 AM Mon-Fri
    command: "ec2 start --all"
    enabled: true

  - name: "EvningInstanceStop"
    schedule: "0 18 * * 1-5"   # 6 PM Mon-Fri
    command: "ec2 stop --all"
    enabled: true

  - name: "WeeklyBackup"
    schedule: "0 2 * * 0"      # 2 AM Sunday
    command: "s3 upload --bucket backups --file data.tar.gz --key weekly/$(date +%Y%m%d).tar.gz"
    enabled: true
```

---

## Command Reference

### Global Flags

Every command supports these global options:

```bash
python scripts/aws_automation.py [GLOBAL_FLAGS] SERVICE ACTION [SERVICE_OPTIONS]
```

| Flag | Purpose | Example |
|------|---------|---------|
| `--config PATH` | Path to config file | `--config /etc/cloud-automation.yaml` |
| `--dry-run` | Preview action without executing | `--dry-run ec2 terminate --instance-id i-123` |
| `-y, --yes` | Skip confirmation prompts | `-y s3 delete-bucket --bucket old-data` |

### Dry-Run Mode: Safe Previews

Test commands without making actual changes:

```bash
# Preview what would happen
$ python scripts/aws_automation.py --dry-run ec2 create --name "TestInstance" --count 1
[DRY-RUN] Would create 1 EC2 instance(s):
  - Name: TestInstance
  - Instance Type: t3.micro
  - AMI: ami-034a8236c75419857

# Actually create it
$ python scripts/aws_automation.py ec2 create --name "TestInstance" --count 1
```

---

## AI Natural Language Operations

The toolkit features a built-in Natural Language interface powered by the Groq API (`llama-3.1-8b-instant`). This allows you to manage your AWS resources using plain English without memorizing CLI arguments.

### Command Syntax

```bash
python scripts/aws_automation.py ai "Your plain English request"
```

### Examples

```bash
# EC2 Creation
python scripts/aws_automation.py ai "Spin up two t3.micro EC2 instances named 'Temporary'"

# S3 Deletion
python scripts/aws_automation.py ai "Delete my 'old-logs' S3 bucket and force delete everything inside it"

# IAM Listing
python scripts/aws_automation.py ai "List all my IAM roles"
```

**How it works:**
1. The AI translates your prompt into strict, valid arguments.
2. It displays the intended command (e.g., `ec2 create --name Temporary --count 2`).
3. It asks for your explicit `[y/N]` confirmation before executing it.

> **Note:** Requires `groq_api_key` to be set in `config.yaml` or via the `GROQ_API_KEY` environment variable.

---

## EC2 Operations

### Command Syntax

```bash
python scripts/aws_automation.py ec2 ACTION [OPTIONS]
```

### Available Actions

#### `list` — List All Instances

Shows all running, stopped, and terminated instances in your region.

```bash
$ python scripts/aws_automation.py ec2 list
```

**Output:**
```
2026-05-06 10:15:32 | INFO | EC2 | list | Listing instances
Found 3 instance(s)

[
  {
    "InstanceId": "i-0a1b2c3d4e5f67890",
    "InstanceType": "t3.micro",
    "State": "running",
    "LaunchTime": "2026-05-06 10:10:15+00:00",
    "Tags": {"Name": "WebServer"}
  },
  ...
]
```

#### `create` — Launch New Instances

```bash
# Create 1 instance with default settings
python scripts/aws_automation.py ec2 create --name "MyApp" --count 1

# Create 3 instances with custom settings
python scripts/aws_automation.py ec2 create \
  --name "LoadBalancers" \
  --count 3 \
  --instance-type t3.small \
  --ami ami-0c02fb670928566fb \
  --key-name my-key-pair

# Dry run to preview
python scripts/aws_automation.py --dry-run ec2 create --name "TestApp" --count 1
```

**Options:**
| Option | Required | Default | Example |
|--------|----------|---------|---------|
| `--name` | Yes | N/A | `--name "WebServer"` |
| `--count` | No | 1 | `--count 3` |
| `--instance-type` | No | t3.micro | `--instance-type t3.small` |
| `--ami` | No | config.yaml | `--ami ami-0c02fb670928566fb` |
| `--key-name` | No | config.yaml | `--key-name my-key-pair` |
| `--security-group-ids` | No | config.yaml | `--security-group-ids sg-123,sg-456` |
| `--subnet-id` | No | config.yaml | `--subnet-id subnet-123` |

#### `start` — Start Stopped Instances

```bash
# Start a single instance
python scripts/aws_automation.py ec2 start --instance-id i-0a1b2c3d4e5f67890

# Start all stopped instances
python scripts/aws_automation.py ec2 start --all
```

#### `stop` — Stop Running Instances

```bash
# Stop a single instance
python scripts/aws_automation.py ec2 stop --instance-id i-0a1b2c3d4e5f67890

# Stop all instances
python scripts/aws_automation.py ec2 stop --all
```

#### `reboot` — Restart Instances

```bash
# Reboot a single instance (keeps it running)
python scripts/aws_automation.py ec2 reboot --instance-id i-0a1b2c3d4e5f67890

# Reboot all instances
python scripts/aws_automation.py ec2 reboot --all
```

#### `terminate` — Permanently Delete Instances

⚠️ **WARNING: This action is irreversible!**

```bash
# Terminate with confirmation prompt
python scripts/aws_automation.py ec2 terminate --instance-id i-0a1b2c3d4e5f67890
# Output: ⚠️ Confirm EC2 terminate on 'i-0a1b2c3d4e5f67890'? [y/N]: 

# Skip confirmation (use with caution!)
python scripts/aws_automation.py -y ec2 terminate --instance-id i-0a1b2c3d4e5f67890

# Terminate all instances
python scripts/aws_automation.py -y ec2 terminate --all

# Preview first (always recommended)
python scripts/aws_automation.py --dry-run ec2 terminate --instance-id i-0a1b2c3d4e5f67890
```

---

## S3 Operations

### Command Syntax

```bash
python scripts/aws_automation.py s3 ACTION [OPTIONS]
```

### Available Actions

#### `list-buckets` — List All Buckets

```bash
$ python scripts/aws_automation.py s3 list-buckets
```

**Output:**
```
Found 2 bucket(s)

[
  {
    "BucketName": "my-application-data",
    "CreationDate": "2026-04-15 08:30:21+00:00"
  },
  {
    "BucketName": "project-backups",
    "CreationDate": "2026-03-20 14:45:32+00:00"
  }
]
```

#### `list-objects` — List Files in a Bucket

```bash
# List all objects
python scripts/aws_automation.py s3 list-objects --bucket my-data-bucket

# List objects with a specific prefix
python scripts/aws_automation.py s3 list-objects --bucket my-data-bucket --prefix "2026/05/"
```

**Output:**
```
Found 5 object(s) in bucket 'my-data-bucket'

[
  {
    "Key": "app/config.json",
    "LastModified": "2026-05-06 10:15:32+00:00",
    "Size": 2048
  },
  ...
]
```

#### `create-bucket` — Create a New Bucket

```bash
# Create with private ACL (default)
python scripts/aws_automation.py s3 create-bucket --bucket my-new-bucket

# Create with public ACL
python scripts/aws_automation.py s3 create-bucket --bucket my-public-bucket --acl public-read

# Preview first
python scripts/aws_automation.py --dry-run s3 create-bucket --bucket my-new-bucket
```

**Output:**
```
Bucket 'my-new-bucket' created successfully in region 'ap-south-1'
```

#### `upload` — Upload Files to S3

```bash
# Upload a local file
python scripts/aws_automation.py s3 upload \
  --bucket my-data-bucket \
  --file local_data.json \
  --key data/local_data.json

# Upload with dry-run preview
python scripts/aws_automation.py --dry-run s3 upload \
  --bucket my-data-bucket \
  --file backup.tar.gz \
  --key backups/2026-05-06.tar.gz
```

**Options:**
| Option | Required | Example |
|--------|----------|---------|
| `--bucket` | Yes | `--bucket my-data-bucket` |
| `--file` | Yes | `--file ./data/export.json` |
| `--key` | Yes | `--key data/export.json` |

#### `download` — Download Files from S3

```bash
# Download from S3 to local machine
python scripts/aws_automation.py s3 download \
  --bucket my-data-bucket \
  --key data/export.json \
  --dest ./export.json

# Download to specific directory
python scripts/aws_automation.py s3 download \
  --bucket backups \
  --key weekly/2026-05-06.tar.gz \
  --dest ./local_backups/weekly.tar.gz
```

**Options:**
| Option | Required | Example |
|--------|----------|---------|
| `--bucket` | Yes | `--bucket my-data-bucket` |
| `--key` | Yes | `--key path/to/file.json` |
| `--dest` | Yes | `--dest ./local/file.json` |

#### `delete-bucket` — Delete Buckets

⚠️ **WARNING: Requires buckets to be empty!**

```bash
# Delete a single empty bucket
python scripts/aws_automation.py s3 delete-bucket --bucket old-temp-bucket

# Delete bucket and force-empty it first
python scripts/aws_automation.py s3 delete-bucket --bucket old-data --force

# Delete with confirmation (uses -y flag)
python scripts/aws_automation.py -y s3 delete-bucket --bucket old-data --force

# Delete ALL buckets (⚠️ use with extreme caution!)
python scripts/aws_automation.py -y s3 delete-bucket --all --force

# Always preview first!
python scripts/aws_automation.py --dry-run s3 delete-bucket --bucket old-temp --force
```

**Options:**
| Option | Purpose |
|--------|---------|
| `--bucket` | Single bucket name |
| `--all` | Delete all buckets |
| `--force` | Force-empty before deleting |

---

## Lambda Operations

### Command Syntax

```bash
python scripts/aws_automation.py lambda ACTION [OPTIONS]
```

### Prerequisites

Before deploying Lambda functions, you need:
1. **Function code** packaged in a `.zip` file
2. **Execution role** that Lambda can assume

### Setup Steps

#### Step 1: Create the Execution Role

Create a trust policy file:

```bash
# Create trust policy (trust-policy.json already exists in the project)
cat > trust-policy.json << 'EOF'
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "lambda.amazonaws.com"
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
EOF

# Create the IAM role
python scripts/aws_automation.py iam create-role \
  --role-name "MyLambdaExecutionRole" \
  --assume-role-policy-file "trust-policy.json"
```

#### Step 2: Package Your Code

```bash
# Create a simple Lambda function
cat > index.py << 'EOF'
def handler(event, context):
    return {
        'statusCode': 200,
        'body': 'Hello from Lambda!'
    }
EOF

# Create a zip file
zip function.zip index.py
```

#### Step 3: Deploy the Function

```bash
python scripts/aws_automation.py lambda create \
  --function-name "MyFunction" \
  --zip-file "./function.zip" \
  --handler "index.handler" \
  --role-name "MyLambdaExecutionRole"
```

### Available Actions

#### `create` — Deploy a New Lambda Function

```bash
python scripts/aws_automation.py lambda create \
  --function-name "ProcessImages" \
  --zip-file "./code.zip" \
  --handler "image_processor.handler" \
  --role-name "LambdaExecutionRole" \
  --runtime "python3.11" \
  --timeout 60 \
  --memory 512
```

**Options:**
| Option | Required | Default | Example |
|--------|----------|---------|---------|
| `--function-name` | Yes | N/A | `--function-name "MyApp"` |
| `--zip-file` | Yes | N/A | `--zip-file "./code.zip"` |
| `--handler` | Yes | N/A | `--handler "index.handler"` |
| `--role-name` | Yes | N/A | `--role-name "ExecutionRole"` |
| `--runtime` | No | python3.11 | `--runtime "nodejs18.x"` |
| `--timeout` | No | 30 | `--timeout 300` |
| `--memory` | No | 128 | `--memory 1024` |

#### `list` — List All Functions

```bash
$ python scripts/aws_automation.py lambda list
```

**Output:**
```
Found 2 function(s)

[
  {
    "FunctionName": "ProcessImages",
    "Runtime": "python3.11",
    "Handler": "image_processor.handler",
    "Timeout": 60,
    "MemorySize": 512,
    "LastModified": "2026-05-06 10:15:32"
  },
  ...
]
```

#### `invoke` — Test/Run a Function

```bash
# Invoke with simple payload
python scripts/aws_automation.py lambda invoke \
  --function-name "MyFunction" \
  --payload '{"message": "Hello!"}'

# Invoke with payload from file
python scripts/aws_automation.py lambda invoke \
  --function-name "MyFunction" \
  --payload-file "./examples/payload.json"
```

**Output:**
```
Response from MyFunction:
{
  "statusCode": 200,
  "body": "Function executed successfully"
}
```

#### `update-code` — Deploy New Version

```bash
# Update function code
python scripts/aws_automation.py lambda update-code \
  --function-name "MyFunction" \
  --zip-file "./new-code.zip"
```

#### `update-config` — Modify Settings

```bash
# Update memory, timeout, or other settings
python scripts/aws_automation.py lambda update-config \
  --function-name "MyFunction" \
  --memory 1024 \
  --timeout 300 \
  --handler "new_handler.handler"
```

#### `delete` — Remove Function

⚠️ **WARNING: Irreversible!**

```bash
# Delete with confirmation
python scripts/aws_automation.py lambda delete --function-name "OldFunction"

# Skip confirmation
python scripts/aws_automation.py -y lambda delete --function-name "OldFunction"
```

---

## IAM Operations

### Command Syntax

```bash
python scripts/aws_automation.py iam ACTION [OPTIONS]
```

### Available Actions

#### `list-users` — List All IAM Users

```bash
$ python scripts/aws_automation.py iam list-users
```

**Output:**
```
Found 2 user(s)

[
  {
    "UserName": "automation-bot",
    "UserId": "AIDAQGKLBVO5TIK6WI6FM",
    "CreateDate": "2026-05-06 04:32:17+00:00"
  },
  ...
]
```

#### `create-user` — Create a New IAM User

```bash
python scripts/aws_automation.py iam create-user --user-name "app-service-account"
```

#### `delete-user` — Remove an IAM User

⚠️ **User must have no attached policies or access keys!**

```bash
python scripts/aws_automation.py -y iam delete-user --user-name "old-account"
```

#### `create-role` — Create IAM Role

Needed for Lambda functions, EC2 instances, and other services.

```bash
# Using a trust policy file (recommended)
python scripts/aws_automation.py iam create-role \
  --role-name "MyLambdaRole" \
  --assume-role-policy-file "trust-policy.json"
```

#### `list-users` — List Roles

```bash
python scripts/aws_automation.py iam list-roles
```

#### `attach-policy` — Grant Permissions

```bash
# Attach a managed policy
python scripts/aws_automation.py iam attach-policy \
  --user-name "automation-bot" \
  --policy-arn "arn:aws:iam::aws:policy/AmazonEC2FullAccess"
```

#### `detach-policy` — Remove Permissions

```bash
python scripts/aws_automation.py iam detach-policy \
  --user-name "automation-bot" \
  --policy-arn "arn:aws:iam::aws:policy/AmazonEC2FullAccess"
```

---

## Testing & Utilities

### Test Notifications

Send a test email alert to verify SNS configuration:

```bash
python scripts/aws_automation.py test-alert --message "Testing cloud automation notifications"
```

**Expected email:**
```
Subject: ✅ Cloud Automation — Test Message

Message: Testing cloud automation notifications
Timestamp: 2026-05-06 10:15:32 UTC
```

### Get Scheduling Information

#### Show Cron Entries (Linux/macOS)

```bash
bash scripts/setup_cron.sh
```

**Output:**
```
============================================================
 Cloud Automation — Configured Schedules
============================================================
# TASK: NightlyStopInstances
0 22 * * * python scripts/aws_automation.py -y ec2 stop --instance-id i-0123456789abcdef0

# TASK: DailyHealthCheck
0 9 * * * python scripts/aws_automation.py ec2 list
...
```

#### Show Windows Tasks

```bash
powershell -ExecutionPolicy Bypass -File scripts/setup_scheduled_task.ps1 list
```

---

## Scheduling

Automate tasks by defining schedules in `config.yaml`. The toolkit provides native scheduling support for both Linux/macOS (Cron) and Windows (Task Scheduler).

### Natural Language Scheduling (AI)

You can easily schedule tasks using plain English if you have configured the `ai` module (see [AI Natural Language Operations](#ai-natural-language-operations)).

When you use the AI to schedule a task, it automatically appends the task to `config.yaml` and registers it with your operating system's scheduler (Cron or Task Scheduler) in the background!

```bash
# Schedule a daily task
python scripts/aws_automation.py ai "Schedule a task named 'NightlyStop' to stop all EC2 instances every day at 11 PM"

# Schedule a one-time task
python scripts/aws_automation.py ai "Schedule a one-time task to terminate my i-1234567890abcdef0 instance at 3 AM"
```

### Overview

```
┌─────────────────────────────────────────────────────────┐
│  config.yaml (Task Definitions)                         │
│  - Schedule in Cron format or friendly syntax           │
│  - Command to run (e.g., "ec2 stop --all")              │
│  - Enable/disable individual tasks                      │
└──────────────────┬──────────────────────────────────────┘
                   │
        ┌──────────┴──────────┐
        ▼                     ▼
   Linux/macOS            Windows
   Cron Scheduler     Task Scheduler
   (via setup_cron.sh) (via setup_scheduled_task.ps1)
```

### Scheduling on Linux/macOS

#### Step 1: Define Tasks in `config.yaml`

```yaml
schedules:
  - name: "MorningStart"
    schedule: "0 8 * * 1-5"    # Mon-Fri 8 AM
    command: "ec2 start --all"
    enabled: true

  - name: "EvningStop"
    schedule: "0 18 * * 1-5"   # Mon-Fri 6 PM
    command: "ec2 stop --all"
    enabled: true
```

#### Step 2: Install Cron Entries

```bash
# View the entries that will be installed
bash scripts/setup_cron.sh

# Install them
bash scripts/setup_cron.sh --install

# Verify they were added
crontab -l
```

#### Step 3: Remove Tasks (if needed)

```bash
# Remove a specific task
bash scripts/setup_cron.sh --remove MorningStart

# Or manually edit
crontab -e
```

#### Monitoring Cron Execution

Check logs to see if tasks ran:

```bash
# On macOS
log stream --predicate 'eventMessage contains "cloud_automation"'

# On Linux
tail -f logs/cloud_automation.log
```

### Scheduling on Windows

#### Step 1: Define Tasks in `config.yaml`

```yaml
schedules:
  - name: "DailyBackup"
    schedule: "0 2 * * *"      # 2 AM daily
    command: "s3 upload --bucket backups --file data.bak --key $(Get-Date -Format yyyyMMdd).bak"
    enabled: true

  - name: "QuickHealthCheck"
    schedule: "every 5m"       # Every 5 minutes
    command: "ec2 list"
    enabled: true
```

#### High-Frequency Execution (`every Xs`)

Standard cron and Windows Task Scheduler only run as fast as 1 minute. If you need sub-minute execution (e.g., `every 10s`), you can run the toolkit in a continuous background loop using the `--run-high-freq` flag.

1. Define a task with the `every Xs` syntax:
```yaml
  - name: "SuperFastCheck"
    schedule: "every 10s"
    command: "ec2 list"
    enabled: true
```
2. Run the command manually or inside a screen/tmux session:
```bash
python scripts/aws_automation.py --run-high-freq
```
The script will stay running in the foreground and dispatch background processes exactly on the second intervals specified.

> [!TIP]
> **No Administrator Privileges Required!** The setup script configures tasks to run securely with your user privileges in the background without triggering UAC prompts.

#### Step 2: Install Scheduled Tasks

```powershell
powershell -ExecutionPolicy Bypass `
  -File scripts\setup_scheduled_task.ps1 -Action install
```

#### Step 3: Verify Installation

```powershell
# List all Cloud Automation tasks
Get-ScheduledTask | Where-Object {$_.TaskName -like "CloudAutomation_*"} | `
  Select-Object TaskName, State, Triggers
```

#### Step 4: Remove Tasks (if needed)

```powershell
powershell -ExecutionPolicy Bypass `
  -File scripts\setup_scheduled_task.ps1 -Action remove -TaskName "DailyBackup"
```

### Task Lifecycle

#### Understanding "once" Tasks

Some tasks should run only once and then disable themselves (e.g., one-time cleanup):

```yaml
schedules:
  - name: "OneTimeEnvironmentCleanup"
    schedule: "0 3 * * 0"      # 3 AM Sunday
    command: "ec2 terminate --instance-id i-0edcfa995e8dd453c"
    once: true                 # Auto-disable after running once!
    enabled: true
```

The toolkit will:
1. Run the task at the scheduled time
2. Automatically disable it in `config.yaml`
3. Next schedule check skips it

#### Checking Execution History

**Linux/macOS:**
```bash
tail -f logs/cloud_automation.log | grep "FastHealthCheck"
```

**Windows:**
```powershell
Get-WinEvent -LogPath "C:\Windows\System32\winevt\Logs\System.evtx" `
  | Where-Object {$_.Message -like "*cloud_automation*"}
```

---

## Real-World Examples

### Example 1: Daily EC2 Start/Stop

**Scenario:** Start instances at 8 AM, stop at 6 PM (Mon-Fri only)

```yaml
# config.yaml
schedules:
  - name: "MorningStart"
    schedule: "0 8 * * 1-5"     # Monday-Friday 8 AM
    command: "ec2 start --all"
    enabled: true

  - name: "EveningStop"
    schedule: "0 18 * * 1-5"    # Monday-Friday 6 PM
    command: "ec2 stop --all"
    enabled: true
```

**Installation:**
```bash
# Linux/macOS
bash scripts/setup_cron.sh --install

# Windows
powershell -ExecutionPolicy Bypass -File scripts\setup_scheduled_task.ps1 -Action install
```

### Example 2: Automated Daily Backups

**Scenario:** Backup database daily at 2 AM, upload to S3

```bash
# Create backup script
cat > backup.sh << 'EOF'
#!/bin/bash
BACKUP_FILE="backup-$(date +%Y%m%d).tar.gz"
tar -czf "$BACKUP_FILE" /var/www/myapp
echo "Backup created: $BACKUP_FILE"
EOF

chmod +x backup.sh
```

```yaml
# config.yaml
schedules:
  - name: "DailyDatabaseBackup"
    schedule: "0 2 * * *"       # 2 AM daily
    command: "s3 upload --bucket company-backups --file backup-$(date +\\%Y\\%m\\%d).tar.gz --key db/backup-$(date +\\%Y\\%m\\%d).tar.gz"
    enabled: true
```

**Install:**
```bash
bash scripts/setup_cron.sh --install
```

### Example 3: Weekly Health Checks

**Scenario:** Check all services weekly, list EC2/S3/Lambda, email report

```yaml
# config.yaml
schedules:
  - name: "WeeklyHealthCheck"
    schedule: "0 9 * * 1"       # Monday 9 AM
    command: "ec2 list"
    enabled: true
```

**Run manually to see what it reports:**
```bash
python scripts/aws_automation.py ec2 list
```

### Example 4: Environment Teardown

**Scenario:** Clean up test environment on Friday 6 PM, auto-disable

```yaml
schedules:
  - name: "WeeklyTestCleanup"
    schedule: "0 18 * * 5"      # Friday 6 PM
    command: "ec2 terminate --all --dry-run"  # Use --dry-run for safety!
    once: true
    enabled: true
```

**Manual test:**
```bash
python scripts/aws_automation.py --dry-run ec2 terminate --all
```

### Example 5: Multi-Step Workflow

Run multiple commands in sequence via a wrapper script:

```bash
# Create workflow.sh
cat > workflow.sh << 'EOF'
#!/bin/bash
set -e

echo "Starting multi-step workflow..."

# Step 1: List current instances
python scripts/aws_automation.py ec2 list

# Step 2: Create a new instance
python scripts/aws_automation.py ec2 create --name "WorkflowTest" --count 1

# Step 3: Upload config to S3
python scripts/aws_automation.py s3 upload \
  --bucket my-configs \
  --file config.yaml \
  --key workflow/config-$(date +%Y%m%d).yaml

echo "Workflow complete!"
EOF

chmod +x workflow.sh
```

**Add to schedules:**
```yaml
schedules:
  - name: "MultiStepWorkflow"
    schedule: "0 12 * * 1"      # Monday noon
    command: "bash /path/to/workflow.sh"    # Absolute path recommended
    enabled: true
```

---

## Troubleshooting & FAQs

### Common Issues

#### ❌ "AWS credentials not found"

**Problem:** Script can't connect to AWS

**Solutions:**

1. **Check AWS credentials are configured:**
   ```bash
   aws sts get-caller-identity
   ```
   If this fails, configure credentials:
   ```bash
   aws configure
   ```

2. **Check environment variables:**
   ```bash
   echo $AWS_ACCESS_KEY_ID
   echo $AWS_SECRET_ACCESS_KEY
   ```

3. **Check credentials file:**
   ```bash
   cat ~/.aws/credentials
   ```

4. **If running on EC2, verify IAM role:**
   ```bash
   curl http://169.254.169.254/latest/meta-data/iam/security-credentials/
   ```

---

#### ❌ "ModuleNotFoundError: No module named 'boto3'"

**Problem:** Dependencies not installed

**Solution:**
```bash
pip install -r requirements.txt

# Verify installation
python -c "import boto3; print('✅ boto3 installed')"
```

---

#### ❌ "config.yaml not found"

**Problem:** Configuration file missing

**Solution:**
```bash
cp config.example.yaml config.yaml
# Edit config.yaml with your settings
```

---

#### ❌ "No such region: ap-south-1"

**Problem:** Invalid AWS region in config

**Solution:**
```bash
# List valid regions
aws ec2 describe-regions --query 'Regions[].RegionName' --output table

# Update config.yaml with a valid region
# e.g., us-east-1, eu-west-1, ap-southeast-1
```

---

#### ❌ "SNS topic not found"

**Problem:** Invalid SNS topic ARN

**Solution:**
```bash
# List your SNS topics
aws sns list-topics --region ap-south-1 --query 'Topics[].TopicArn'

# Update config.yaml with correct ARN
```

---

#### ❌ "Instance i-xxx does not exist"

**Problem:** Instance ID is wrong or already terminated

**Solution:**
```bash
# List all instances to find correct ID
python scripts/aws_automation.py ec2 list

# Copy the correct InstanceId and try again
python scripts/aws_automation.py ec2 stop --instance-id i-0correct1d
```

---

#### ❌ "Bucket already exists"

**Problem:** S3 bucket name is already taken (bucket names are globally unique)

**Solution:**
```bash
# Try a different bucket name with timestamp
python scripts/aws_automation.py s3 create-bucket --bucket my-unique-bucket-$(date +%s)
```

---

#### ❌ "Permission denied" or "Access is denied" errors

**Problem:** Insufficient permissions to perform the requested action.

**Solutions:**

1. **On Windows (Task Scheduler):**
   If you see "Access is denied" while running `setup_scheduled_task.ps1`, you are likely running in a standard terminal. 
   - Close your current terminal.
   - Right-click **PowerShell** and select **Run as Administrator**.
   - Navigate back to the project folder and retry the command.

2. **On AWS (IAM):**
   Check what permissions the user/role has:
   ```bash
   aws iam get-user-policy --user-name <USERNAME> --policy-name <POLICY>
   ```

Attach necessary policy:
```bash
# For EC2 full access
aws iam attach-user-policy \
  --user-name your-user \
  --policy-arn arn:aws:iam::aws:policy/AmazonEC2FullAccess

# For S3 full access
aws iam attach-user-policy \
  --user-name your-user \
  --policy-arn arn:aws:iam::aws:policy/AmazonS3FullAccess
```

---

### FAQ

#### Q: Can I run multiple commands in sequence?

**A:** Yes, create a wrapper script:
```bash
#!/bin/bash
python scripts/aws_automation.py ec2 list
python scripts/aws_automation.py s3 list-buckets
python scripts/aws_automation.py iam list-users
```

Then add to schedules:
```yaml
command: "bash /path/to/wrapper.sh"
```

---

#### Q: How do I use different AWS accounts?

**A:** Use the `profile` setting in config.yaml:

```bash
# Create named profiles first
aws configure --profile production
aws configure --profile staging
```

```yaml
# config.yaml for production
aws:
  region: us-east-1
  profile: production

# config.yaml for staging
aws:
  region: us-east-1
  profile: staging
```

---

#### Q: Can I schedule sub-minute intervals?

**A:** 
- **Linux/macOS:** Yes, use `every 10s`, `every 30s`, etc.
- **Windows:** Minimum is 1 minute

---

#### Q: What if a scheduled task fails?

**A:** 
1. Check the log file: `tail -f logs/cloud_automation.log`
2. Look for SNS notifications (if email alerts are enabled)
3. Check AWS credentials are still valid
4. Run the command manually to see the error:
   ```bash
   python scripts/aws_automation.py ec2 list
   ```

---

#### Q: Can I test commands without making changes?

**A:** Yes! Use `--dry-run`:
```bash
python scripts/aws_automation.py --dry-run ec2 terminate --instance-id i-xxx
```

---

#### Q: How do I know if a task ran?

**A:** 
1. Check logs: `grep TaskName logs/cloud_automation.log`
2. Check SNS emails (if enabled)
3. Verify AWS resource state manually

---

#### Q: Can I run this in a Docker container?

**A:** Yes! Create a `Dockerfile`:

```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY . .

RUN pip install -r requirements.txt

ENV AWS_DEFAULT_REGION=ap-south-1
CMD ["python", "scripts/aws_automation.py", "--help"]
```

Build and run:
```bash
docker build -t cloud-automation .
docker run -e AWS_ACCESS_KEY_ID=xxx -e AWS_SECRET_ACCESS_KEY=yyy cloud-automation ec2 list
```

---

#### Q: Can I integrate with other tools (monitoring, ITSM)?

**A:** The toolkit outputs JSON by default, so it's easy to integrate:

```bash
# Capture JSON output
python scripts/aws_automation.py ec2 list | jq '.[] | select(.State=="running")'

# Send to webhook
python scripts/aws_automation.py ec2 list | curl -X POST -d @- https://webhook.site/xxx
```

---

## Best Practices

### 1. Always Use Dry-Run for Destructive Operations

```bash
# ❌ Bad: No preview
python scripts/aws_automation.py -y ec2 terminate --all

# ✅ Good: Preview first
python scripts/aws_automation.py --dry-run ec2 terminate --all
python scripts/aws_automation.py -y ec2 terminate --all
```

### 2. Use Configuration for Consistency

```bash
# ❌ Bad: Repeating options
python scripts/aws_automation.py ec2 create --name A --instance-type t3.small
python scripts/aws_automation.py ec2 create --name B --instance-type t3.small

# ✅ Good: Set defaults in config.yaml
python scripts/aws_automation.py ec2 create --name A
python scripts/aws_automation.py ec2 create --name B
```

### 3. Enable Notifications for Production

```yaml
# config.yaml - production
notifications:
  enabled: true
  sns_topic_arn: "arn:aws:sns:us-east-1:123456789012:prod-alerts"
  sender_name: "Production Automation Bot"
```

### 4. Rotate Logs to Prevent Disk Issues

```yaml
# config.yaml
logging:
  max_bytes: 5242880        # 5 MB per file
  backup_count: 10          # Keep 10 rotated files
```

### 5. Use Role-Based Access for Automated Tasks

Create a dedicated IAM user with minimal permissions:

```bash
# Create user
python scripts/aws_automation.py iam create-user --user-name automation-bot

# Attach only needed policies
python scripts/aws_automation.py iam attach-policy \
  --user-name automation-bot \
  --policy-arn arn:aws:iam::aws:policy/AmazonEC2ReadOnlyAccess

python scripts/aws_automation.py iam attach-policy \
  --user-name automation-bot \
  --policy-arn arn:aws:iam::aws:policy/AmazonS3ReadOnlyAccess
```

### 6. Name Resources Meaningfully

```bash
# ❌ Bad: Generic names
python scripts/aws_automation.py ec2 create --name "Server" --count 1

# ✅ Good: Descriptive names with prefix/suffix
python scripts/aws_automation.py ec2 create --name "prod-api-server-01" --count 1
python scripts/aws_automation.py ec2 create --name "staging-db-backup" --count 1
```

### 7. Document Custom Schedules

```yaml
schedules:
  # ✅ Good: Clear purpose and owner
  - name: "DailyProductionBackup"
    schedule: "0 2 * * *"         # 2 AM UTC daily
    command: "s3 upload --bucket prod-backups --file db.sql --key $(date +%Y%m%d).sql"
    enabled: true
    # Owner: DevOps Team
    # Purpose: Daily database backup retention
    # Rollback: Manual restore from S3 via AWS Console
```

### 8. Monitor and Alert

```yaml
# config.yaml - monitor everything
logging:
  level: INFO               # Captures all actions
  file: /var/log/cloud_automation.log
```

```bash
# Monitor in real-time
tail -f /var/log/cloud_automation.log | grep ERROR
```

---

## Appendices

### Appendix A: AWS IAM Policy Templates

#### For EC2 Management

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "ec2:DescribeInstances",
        "ec2:RunInstances",
        "ec2:StartInstances",
        "ec2:StopInstances",
        "ec2:RebootInstances",
        "ec2:TerminateInstances",
        "ec2:DescribeImages",
        "ec2:DescribeSecurityGroups",
        "ec2:DescribeSubnets"
      ],
      "Resource": "*"
    }
  ]
}
```

#### For S3 Management

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:ListAllMyBuckets",
        "s3:GetBucketLocation",
        "s3:CreateBucket",
        "s3:DeleteBucket",
        "s3:ListBucket",
        "s3:GetObject",
        "s3:PutObject",
        "s3:DeleteObject"
      ],
      "Resource": "*"
    }
  ]
}
```

#### For Lambda Management

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "lambda:ListFunctions",
        "lambda:CreateFunction",
        "lambda:UpdateFunctionCode",
        "lambda:UpdateFunctionConfiguration",
        "lambda:InvokeFunction",
        "lambda:DeleteFunction",
        "iam:PassRole"
      ],
      "Resource": "*"
    }
  ]
}
```

---

### Appendix B: Cron Schedule Examples

| Use Case | Cron | Friendly |
|----------|------|----------|
| Every minute | `* * * * *` | `every 1m` |
| Every 5 minutes | `*/5 * * * *` | `every 5m` |
| Every hour | `0 * * * *` | `every 1h` |
| Every 4 hours | `0 */4 * * *` | `every 4h` |
| Daily at 8 AM | `0 8 * * *` | N/A |
| Daily at 8 PM | `0 20 * * *` | N/A |
| Monday 8 AM | `0 8 * * 1` | N/A |
| 1st of month | `0 0 1 * *` | N/A |
| Every Sunday | `0 0 * * 0` | N/A |
| Mon-Fri 9 AM | `0 9 * * 1-5` | N/A |

---

### Appendix C: AWS Region Codes

| Region | Code |
|--------|------|
| US East (N. Virginia) | `us-east-1` |
| US East (Ohio) | `us-east-2` |
| US West (N. California) | `us-west-1` |
| US West (Oregon) | `us-west-2` |
| Asia Pacific (Mumbai) | `ap-south-1` |
| Asia Pacific (Singapore) | `ap-southeast-1` |
| Asia Pacific (Sydney) | `ap-southeast-2` |
| Asia Pacific (Tokyo) | `ap-northeast-1` |
| EU (Ireland) | `eu-west-1` |
| EU (Frankfurt) | `eu-central-1` |
| EU (London) | `eu-west-2` |

---

### Appendix D: Quick Command Reference

```bash
# EC2
python scripts/aws_automation.py ec2 list
python scripts/aws_automation.py ec2 create --name "Instance" --count 1
python scripts/aws_automation.py ec2 start --all
python scripts/aws_automation.py ec2 stop --all
python scripts/aws_automation.py ec2 reboot --instance-id i-xxx
python scripts/aws_automation.py -y ec2 terminate --instance-id i-xxx

# S3
python scripts/aws_automation.py s3 list-buckets
python scripts/aws_automation.py s3 list-objects --bucket my-bucket
python scripts/aws_automation.py s3 create-bucket --bucket my-bucket
python scripts/aws_automation.py s3 upload --bucket my-bucket --file local.txt --key remote.txt
python scripts/aws_automation.py s3 download --bucket my-bucket --key remote.txt --dest local.txt
python scripts/aws_automation.py -y s3 delete-bucket --bucket my-bucket --force

# Lambda
python scripts/aws_automation.py lambda list
python scripts/aws_automation.py lambda create --function-name Func --zip-file code.zip --handler index.handler --role-name Role
python scripts/aws_automation.py lambda invoke --function-name Func --payload '{"key":"value"}'
python scripts/aws_automation.py lambda update-code --function-name Func --zip-file code.zip
python scripts/aws_automation.py -y lambda delete --function-name Func

# IAM
python scripts/aws_automation.py iam list-users
python scripts/aws_automation.py iam create-user --user-name user
python scripts/aws_automation.py iam create-role --role-name role --assume-role-policy-file policy.json
python scripts/aws_automation.py iam attach-policy --user-name user --policy-arn arn:aws:iam::aws:policy/Policy
python scripts/aws_automation.py -y iam delete-user --user-name user

# Scheduling
bash scripts/setup_cron.sh --install                           # Install cron (Linux/macOS)
powershell -ExecutionPolicy Bypass -File scripts\setup_scheduled_task.ps1 -Action install  # Install tasks (Windows)

# Testing
python scripts/aws_automation.py test-alert --message "Test message"
```

---

### Appendix E: Security Checklist

- [ ] AWS credentials are configured (not hardcoded)
- [ ] Credentials have minimal required permissions
- [ ] Notifications are enabled for production
- [ ] Logging is configured with rotation
- [ ] Dry-run is used before destructive operations
- [ ] `config.yaml` is not committed to version control (add to `.gitignore`)
- [ ] SNS topic permissions are restricted to admins
- [ ] Log files are stored securely (not in web-accessible directory)
- [ ] Scheduled tasks run with appropriate user permissions
- [ ] Regular backups of important configurations exist
- [ ] Incident response plan is documented
- [ ] Access logs are monitored regularly

---

### Appendix F: Troubleshooting Decision Tree

```
Problem?
├─ AWS Credentials Error?
│  └─ Run: aws sts get-caller-identity
│     ├─ Works? → Check IAM permissions
│     └─ Fails? → Run: aws configure
│
├─ Module Not Found Error?
│  └─ Run: pip install -r requirements.txt
│
├─ config.yaml Not Found?
│  └─ Run: cp config.example.yaml config.yaml
│
├─ Invalid Region?
│  └─ Run: aws ec2 describe-regions --query 'Regions[].RegionName'
│
├─ SNS Topic Not Found?
│  └─ Run: aws sns list-topics
│
├─ Resource Not Found (Instance/Bucket/etc)?
│  └─ Run: python scripts/aws_automation.py <service> list
│
├─ Permission Denied?
│  └─ Check IAM policy → Attach necessary policy
│
└─ Scheduled Task Didn't Run?
   └─ Check:
      ├─ Is task enabled in config.yaml?
      ├─ Is schedule syntax correct?
      ├─ Check logs: tail -f logs/cloud_automation.log
      └─ Run task manually to see error
```

---

### Appendix G: Glossary

| Term | Definition |
|------|-----------|
| **AMI** | Amazon Machine Image — a template for EC2 instances |
| **ARN** | Amazon Resource Name — unique identifier for AWS resources |
| **Boto3** | AWS SDK for Python |
| **CLI** | Command-Line Interface |
| **Cron** | Unix job scheduler |
| **Dry Run** | Preview mode that shows what would happen without making changes |
| **EC2** | Elastic Compute Cloud — AWS virtual machines |
| **IAM** | Identity and Access Management — AWS user/role permissions |
| **Lambda** | Serverless compute service |
| **S3** | Simple Storage Service — AWS file storage |
| **SNS** | Simple Notification Service — AWS messaging service |
| **YAML** | Configuration file format (human-readable) |

---

## Support & Contact

For issues, questions, or feature requests:

1. **Check the Troubleshooting section** (most issues are covered)
2. **Run with debug logging:** Update config.yaml: `level: DEBUG`
3. **Review logs:** `tail -f logs/cloud_automation.log`
4. **Run tests:** `python -m unittest discover -s tests -v`
5. **Contact:** [Your support contact]

---

## Changelog

### Version 1.0.0 (May 2026)
- ✅ Initial release
- ✅ Multi-service support (EC2, S3, Lambda, IAM)
- ✅ Cross-platform scheduling (Linux/macOS Cron, Windows Task Scheduler)
- ✅ Comprehensive unit tests
- ✅ SNS email notifications
- ✅ Professional logging with rotation

---



