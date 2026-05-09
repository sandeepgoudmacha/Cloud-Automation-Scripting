# Detailed Usage Reference

## Global Flags

| Flag | Description |
| --- | --- |
| `--config PATH` | Path to the YAML configuration file (default: `config.yaml`). |
| `--dry-run` | Shows what would happen without making any actual AWS calls. |
| `-y, --yes` | Skips the confirmation prompt for destructive actions. |

---

## Service: EC2 (Elastic Compute Cloud)

### `list`
Lists all instances in the configured region.
```bash
python scripts/aws_automation.py ec2 list
```

### `create`
Launches new EC2 instances using the default AMI and instance type from `config.yaml`.
```bash
python scripts/aws_automation.py ec2 create --name "ProductionInstance" --count 1
```

### `start` / `stop` / `reboot` / `terminate`
Manages instance state. You can target a single instance or use `--all`.
```bash
# Target one instance
python scripts/aws_automation.py ec2 stop --instance-id i-0edcfa995e8dd453c
python scripts/aws_automation.py -y ec2 terminate --instance-id i-0edcfa995e8dd453c
# Target ALL instances
python scripts/aws_automation.py ec2 stop --all
python scripts/aws_automation.py -y ec2 terminate --all
```

---

## Service: S3 (Simple Storage Service)

### `list-buckets`
Lists all S3 buckets in the account.
```bash
python scripts/aws_automation.py s3 list-buckets
```

### `list-objects`
Lists objects within a specific bucket.
```bash
python scripts/aws_automation.py s3 list-objects --bucket my-bucket-name
```

### `create-bucket`
Creates a new S3 bucket.
```bash
python scripts/aws_automation.py s3 create-bucket --bucket my-new-bucket
```

### `upload` / `download`
```bash
python scripts/aws_automation.py s3 upload --bucket my-bucket --file local.txt --key remote.txt
python scripts/aws_automation.py s3 download --bucket my-bucket --key remote.txt --dest local_copy.txt
```

### `delete-bucket`
Deletes a bucket. Use `--force` to empty it first. You can target a single bucket or use `--all`.
```bash
# Delete one bucket
python scripts/aws_automation.py s3 delete-bucket --bucket my-bucket --force

# Delete ALL buckets
python scripts/aws_automation.py s3 delete-bucket --all --force
```

---

## Service: Lambda (Serverless Functions)

Deploying a Lambda function requires two prerequisites: a `.zip` file with your code and an **IAM Role** that Lambda can assume.

### 1. Prepare your Code (`code.zip`)
Lambda needs your code in a compressed format.
```bash
# 1. Create a simple python handler
echo "def handler(event, context): return {'body': 'Hello!'}" > index.py

# 2. Zip the file
zip code.zip index.py
```

### 2. Create an IAM Execution Role
Lambda functions cannot run without a role. Use the toolkit to create one:
```bash
# 1. Create a trust policy file
echo '{"Version": "2012-10-17","Statement": [{"Effect": "Allow","Principal": {"Service": "lambda.amazonaws.com"},"Action": "sts:AssumeRole"}]}' > trust-policy.json

# 2. Register the role
python scripts/aws_automation.py iam create-role --role-name "MyLambdaExecutionRole" --assume-role-policy-file "trust-policy.json"
```
*Note: Copy the ARN returned by this command (e.g., `arn:aws:iam::123456789012:role/MyLambdaExecutionRole`).*

### 3. Deploy the Function
Now you can create the function using the zip and the role ARN:
```bash
python scripts/aws_automation.py lambda create \
  --function-name "my-func" \
  --runtime "python3.11" \
  --role-arn "YOUR_ROLE_ARN_HERE" \
  --handler "index.handler" \
  --zip-file "code.zip"
```

### 4. Management Commands

| Action | Command |
| --- | --- |
| **List** | `python scripts/aws_automation.py lambda list` |
| **Invoke** | `python scripts/aws_automation.py lambda invoke --function-name "my-func"` |
| **Delete** | `python scripts/aws_automation.py lambda delete --function-name "my-func"` |

---

## Service: IAM (Identity and Access Management)

### `list-users`
Lists all IAM users in the account.
```bash
python scripts/aws_automation.py iam list-users
```

### `create-user` / `delete-user`
```bash
python scripts/aws_automation.py iam create-user --username "new-admin"
python scripts/aws_automation.py -y iam delete-user --username "old-admin"
```

### `attach-policy` / `detach-policy`
```bash
python scripts/aws_automation.py iam attach-policy \
  --username "new-admin" \
  --policy-arn "arn:aws:iam::aws:policy/AdministratorAccess"
```

---

## Notifications

The toolkit sends formatted email alerts via SNS for the following events:
- **Success**: When any state-changing operation completes successfully.
- **Failure**: When an AWS operation fails (e.g., Permission Denied, Resource Not Found).
- **Critical Errors**: Unexpected script crashes or configuration errors.

### Manual Test
Verify your SNS setup:
```bash
python scripts/aws_automation.py test-alert --message "This is a test notification."
```

# Automated Scheduling Guide

The toolkit provides a professional, data-driven scheduling system. Instead of manually editing crontabs or the Windows Task Scheduler, you define your tasks in `config.yaml` and use the provided helper scripts to sync them to your operating system.

---

## 1. Configuration (`config.yaml`)

All tasks are defined under the `schedules` key.

### Schedule Formats
- **Standard Cron**: `min hour day month weekday` (e.g., `0 22 * * *` for 10 PM daily).
- **High Frequency**: `every Xs` (e.g., `every 10s` for execution every 10 seconds).

### Example Entries
```yaml
schedules:
  - name: "NightlyStop"
    schedule: "0 22 * * *"
    command: "ec2 stop --instance-id i-012345"
    enabled: true

  - name: "RealTimeMonitor"
    schedule: "every 10s"
    command: "lambda list"
    enabled: true
```

---

## 2. Windows Management (Task Scheduler)

On Windows, the toolkit uses the native **Task Scheduler**. 

> [!IMPORTANT]
> You must run these commands in a **PowerShell** terminal with **Administrator** privileges.

| Goal | Command |
| --- | --- |
| **Install / Update** | `powershell -File scripts/setup_scheduled_task.ps1 -Action install` |
| **List Active Tasks** | `powershell -File scripts/setup_scheduled_task.ps1 -Action list` |
| **Remove a Specific Task** | `powershell -File scripts/setup_scheduled_task.ps1 -Action remove -TaskName YourTaskName` |
| **Remove All Tasks** | `powershell -File scripts/setup_scheduled_task.ps1 -Action remove` |

---

## 3. Linux & macOS Management (Cron)

On Unix-based systems, the toolkit manages entries in your user's **crontab**.

| Goal | Command |
| --- | --- |
| **Preview Entries** | `bash scripts/setup_cron.sh` |
| **Install / Update** | `bash scripts/setup_cron.sh --install` |
| **Remove a Specific Task** | `bash scripts/setup_cron.sh --remove YourTaskName` |
| **Remove All Tasks** | `bash scripts/setup_cron.sh --remove-all` |
| **Manual Edit** | `crontab -e` (Not recommended, use the helper script instead) |

---

## 📅 Appendix: Understanding Cron Syntax

The toolkit uses the standard **Cron** format for scheduling (except for `every Xs` tasks). A cron string has 5 fields separated by spaces:

```text
┌───────────── minute (0 - 59)
│ ┌─────────── hour (0 - 23)
│ │ ┌───────── day of the month (1 - 31)
│ │ │ ┌─────── month (1 - 12)
│ │ │ │ ┌───── day of the week (0 - 6) (0 is Sunday)
│ │ │ │ │
* * * * *
```

### Common Examples:
- `* * * * *` : Every minute.
- `0 * * * *` : Every hour (at the top of the hour).
- `0 0 * * *` : Every day at midnight.
- `0 8 * * 1` : Every Monday at 8:00 AM.
- `0 18 * * *`: Every day at 6:00 PM.

---

## 5. High-Frequency Runner (Sub-Minute Tasks)

If you need tasks to run faster than 1 minute (e.g., every 10 seconds), Windows Task Scheduler cannot handle them. Instead, use the built-in **Background Runner**:

```bash
# Start the runner for any tasks with "every Xs" in config.yaml
python scripts/aws_automation.py --run-high-freq
```

---

## 5. How to Update or Cancel a Task

The toolkit is designed to be "sync-based":

1.  **To Update**: Change the `schedule` or `command` in `config.yaml` and run the **Install** command for your OS. The script will replace the old version with the new one.
2.  **To Cancel**: Change `enabled: true` to `enabled: false` in `config.yaml` and run the **Install** command. The script will automatically detect it is disabled and remove it from your system.
3.  **To Verify**: 
    - On Windows, open **Task Scheduler Library** and look for the `CloudAutomation_` prefix.
    - On Linux/macOS, run `crontab -l`.

