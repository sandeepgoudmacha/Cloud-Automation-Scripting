#!/usr/bin/env bash
set -euo pipefail

# ==========================================================================
#  Cron Setup Helper — Cloud Automation Scripting Toolkit
#  Reads tasks from config.yaml
# ==========================================================================

# Detect Python binary
if command -v python3 >/dev/null 2>&1; then
    PYTHON_BIN="python3"
elif command -v python >/dev/null 2>&1; then
    PYTHON_BIN="python"
else
    echo "Error: Python not found. Please install Python 3."
    exit 1
fi

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CONFIG_PATH="${CONFIG_PATH:-$PROJECT_ROOT/config.yaml}"
SCRIPT="$PROJECT_ROOT/scripts/aws_automation.py"

# Fetch entries from Python
ENTRIES=$($PYTHON_BIN "$SCRIPT" --config "$CONFIG_PATH" --get-cron)

if [[ "${1:-}" == "--install" ]]; then
    echo "Installing cron entries from config..."
    (crontab -l 2>/dev/null | awk '
        /^# TASK: / { next }
        /aws_automation\.py/ { next }
        { print }
    ' | grep -v "$SCRIPT" || true; echo "$ENTRIES") | crontab -
    echo "Done. Current crontab:"
    crontab -l
    exit 0
fi

if [[ "${1:-}" == "--remove-all" ]]; then
    echo "Removing all cloud automation tasks from crontab..."
    NEW_CRON=$(crontab -l 2>/dev/null | awk '
        /^# TASK: / { skip=1; next }
        skip && /^# TASK: / { skip=0 }
        skip && !/aws_automation\.py/ { skip=0 }
        !skip { print }
    ' | grep -v "$SCRIPT" || true)
    
    if [[ -z "$NEW_CRON" ]]; then
        crontab -r 2>/dev/null || true
    else
        echo "$NEW_CRON" | crontab -
    fi
    echo "Done. All toolkit tasks removed."
    exit 0
fi

if [[ "${1:-}" == "--remove" ]]; then
    TASK_NAME="${2:-}"
    if [[ -z "$TASK_NAME" ]]; then
        echo "Error: Please specify the task name to remove."
        echo "Example: bash $0 --remove NightlyStopInstances"
        exit 1
    fi
    echo "Removing task: $TASK_NAME"
    # This works by removing the # TASK: name line and the immediate following line(s)
    # Since we can have multiple lines for "every Xs" tasks, we filter based on the script path
    # and use awk to remove the block starting with the task comment.
    crontab -l 2>/dev/null | awk -v name="$TASK_NAME" '
        $0 ~ "# TASK: " name { skip=1; next }
        skip && /^# TASK: / { skip=0 }
        skip && !/aws_automation\.py/ { skip=0 }
        !skip { print }
    ' | crontab -
    echo "Done. Task $TASK_NAME removed if it existed."
    exit 0
fi

echo "============================================================"
echo " Cloud Automation — Configured Schedules"
echo "============================================================"
if [[ -z "$ENTRIES" ]]; then
    echo "No enabled schedules found in $CONFIG_PATH."
else
    echo "$ENTRIES"
fi
echo "------------------------------------------------------------"
echo "To install these entries automatically, run:"
echo "   bash $0 --install"
echo ""
echo "To remove a specific task:"
echo "   bash $0 --remove TASK_NAME"
echo ""
echo "To remove all tasks:"
echo "   bash $0 --remove-all"
echo "============================================================"
