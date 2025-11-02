#!/usr/bin/env python3
import os
import re
import sys
import time
import io
import json
import requests
from collections import deque
from datetime import datetime

# Configuration
LOG_FILE = os.getenv('NGINX_LOG_FILE', '/var/log/nginx/access.log')
SLACK_WEBHOOK = os.getenv('SLACK_WEBHOOK_URL')
ERROR_THRESHOLD = float(os.getenv('ERROR_RATE_THRESHOLD', '2'))
WINDOW_SIZE = int(os.getenv('WINDOW_SIZE', '200'))
COOLDOWN = int(os.getenv('ALERT_COOLDOWN_SEC', '300'))
MAINTENANCE = os.getenv('MAINTENANCE_MODE', 'false').lower() == 'true'

# State
current_pool = None
requests_window = deque(maxlen=WINDOW_SIZE)
last_alerts = {}

def send_slack_alert(alert_type, title, message, color="warning"):
    """Send alert to Slack with cooldown and timestamps"""
    if MAINTENANCE or not SLACK_WEBHOOK:
        print(f"[SKIP] Alert skipped - MAINTENANCE={MAINTENANCE}, WEBHOOK_SET={bool(SLACK_WEBHOOK)}")
        return
    
    now = datetime.now()
    if alert_type in last_alerts:
        if (now - last_alerts[alert_type]).total_seconds() < COOLDOWN:
            print(f"[COOLDOWN] Skipping {alert_type} alert (cooldown: {COOLDOWN}s)")
            return
    
    # Format timestamp for display
    timestamp = now.strftime("%Y-%m-%d %H:%M:%S UTC")
    unix_timestamp = int(now.timestamp())
    
    # Enhanced message with timestamp
    enhanced_message = f"{message}\n\n*Alert Time:* {timestamp}"
    
    payload = {
        "attachments": [{
            "color": color,
            "title": f"🚨 {title}",
            "text": enhanced_message,
            "footer": "NGINX Monitor | Blue/Green Deployment",
            "ts": unix_timestamp,
            "fields": [
                {
                    "title": "Alert Type",
                    "value": alert_type.replace("_", " ").title(),
                    "short": True
                },
                {
                    "title": "Timestamp",
                    "value": f"<!date^{unix_timestamp}^{{date_short_pretty}} at {{time}}|{timestamp}>",
                    "short": True
                }
            ]
        }]
    }
    
    # Output JSON payload for debugging
    print(f"[JSON] Slack payload for {alert_type}:")
    print(json.dumps(payload, indent=2))
    
    try:
        response = requests.post(SLACK_WEBHOOK, json=payload, timeout=10)
        print(f"[HTTP] Slack API response: {response.status_code}")
        
        if response.status_code == 200:
            last_alerts[alert_type] = now
            print(f"[SLACK] ✅ {timestamp} - {title}")
        else:
            print(f"[ERROR] Slack API returned status {response.status_code}")
            if response.text:
                print(f"[ERROR] Response body: {response.text}")
    except Exception as e:
        print(f"[ERROR] Slack request failed: {e}")

def process_log_line(line):
    """Process a single log line"""
    global current_pool
    
    # Parse log: timestamp pool=X release=Y status=Z upstream=A request_time=B upstream_time=C
    match = re.search(r'pool=(\w+).*status=(\d+)', line)
    if not match:
        print(f"[DEBUG] Failed to parse log line: {line[:100]}...")
        return
    
    pool, status = match.groups()
    status_code = int(status)
    
    print(f"[LOG] Processed: pool={pool}, status={status_code}")
    
    # Track error rate
    requests_window.append(status_code >= 500)
    
    # Check for failover
    if current_pool and current_pool != pool:
        print(f"[FAILOVER] Detected pool change: {current_pool} → {pool}")
        send_slack_alert(
            "failover",
            f"Failover Detected: {current_pool} → {pool}",
            f"🔄 **Automatic failover occurred**\n\n"
            f"• **Previous Pool:** {current_pool}\n"
            f"• **Current Pool:** {pool}\n"
            f"• **Action Required:** Check health of {current_pool} pool\n\n"
            f"Traffic is now being served by the {pool} pool.",
            "danger"
        )
    current_pool = pool
    
    # Check error rate
    if len(requests_window) >= 10:
        error_rate = (sum(requests_window) / len(requests_window)) * 100
        print(f"[METRICS] Error rate: {error_rate:.1f}% (threshold: {ERROR_THRESHOLD}%)")
        
        if error_rate > ERROR_THRESHOLD:
            print(f"[ERROR_RATE] Threshold breached: {error_rate:.1f}% > {ERROR_THRESHOLD}%")
            send_slack_alert(
                "error_rate",
                f"High Error Rate: {error_rate:.1f}%",
                f"⚠️ **Error rate threshold breached**\n\n"
                f"• **Current Error Rate:** {error_rate:.1f}%\n"
                f"• **Threshold:** {ERROR_THRESHOLD}%\n"
                f"• **Window Size:** {len(requests_window)} requests\n"
                f"• **Current Pool:** {pool}\n\n"
                f"**Actions:**\n"
                f"1. Check upstream application logs\n"
                f"2. Consider manual pool toggle if issues persist\n"
                f"3. Investigate root cause of 5xx errors",
                "warning"
            )

def main():
    if len(sys.argv) > 1 and sys.argv[1] == '--test':
        if SLACK_WEBHOOK:
            send_slack_alert(
                "test", 
                "Test Alert - NGINX Monitor", 
                f"✅ **Slack integration test successful**\n\n"
                f"• **Monitor Status:** Active\n"
                f"• **Log File:** {LOG_FILE}\n"
                f"• **Error Threshold:** {ERROR_THRESHOLD}%\n"
                f"• **Window Size:** {WINDOW_SIZE} requests\n"
                f"• **Cooldown:** {COOLDOWN} seconds\n\n"
                f"This is a test message to verify Slack webhook connectivity.",
                "good"
            )
        else:
            print("[ERROR] SLACK_WEBHOOK_URL not configured")
        return
    
    if len(sys.argv) > 1 and sys.argv[1] == '--test-single':
        if SLACK_WEBHOOK:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")
            send_slack_alert(
                "test_single", 
                "Quick Test Alert", 
                f"🔔 Simple test alert sent at {timestamp}",
                "good"
            )
        return
    
    if len(sys.argv) > 1 and sys.argv[1] == '--json-only':
        print("[JSON-ONLY] Generating sample JSON payloads without sending to Slack...")
        
        # Sample Failover Alert JSON
        print("\n" + "="*50)
        print("SAMPLE FAILOVER ALERT JSON:")
        print("="*50)
        
        now = datetime.now()
        timestamp = now.strftime("%Y-%m-%d %H:%M:%S UTC")
        unix_timestamp = int(now.timestamp())
        
        failover_payload = {
            "attachments": [{
                "color": "danger",
                "title": "🚨 Failover Detected: blue → green",
                "text": f"🔄 **Automatic failover occurred**\n\n• **Previous Pool:** blue\n• **Current Pool:** green\n• **Action Required:** Check health of blue pool\n\nTraffic is now being served by the green pool.\n\n*Alert Time:* {timestamp}",
                "footer": "NGINX Monitor | Blue/Green Deployment",
                "ts": unix_timestamp,
                "fields": [
                    {"title": "Alert Type", "value": "Failover", "short": True},
                    {"title": "Timestamp", "value": f"<!date^{unix_timestamp}^{{date_short_pretty}} at {{time}}|{timestamp}>", "short": True}
                ]
            }]
        }
        print(json.dumps(failover_payload, indent=2))
        
        # Sample Error Rate Alert JSON
        print("\n" + "="*50)
        print("SAMPLE ERROR RATE ALERT JSON:")
        print("="*50)
        
        error_payload = {
            "attachments": [{
                "color": "warning",
                "title": "🚨 High Error Rate: 15.3%",
                "text": f"⚠️ **Error rate threshold breached**\n\n• **Current Error Rate:** 15.3%\n• **Threshold:** 2%\n• **Window Size:** 200 requests\n• **Current Pool:** blue\n\n**Actions:**\n1. Check upstream application logs\n2. Consider manual pool toggle if issues persist\n3. Investigate root cause of 5xx errors\n\n*Alert Time:* {timestamp}",
                "footer": "NGINX Monitor | Blue/Green Deployment",
                "ts": unix_timestamp,
                "fields": [
                    {"title": "Alert Type", "value": "Error Rate", "short": True},
                    {"title": "Timestamp", "value": f"<!date^{unix_timestamp}^{{date_short_pretty}} at {{time}}|{timestamp}>", "short": True}
                ]
            }]
        }
        print(json.dumps(error_payload, indent=2))
        
        # Sample Test Alert JSON
        print("\n" + "="*50)
        print("SAMPLE TEST ALERT JSON:")
        print("="*50)
        
        test_payload = {
            "attachments": [{
                "color": "good",
                "title": "🚨 Test Alert - NGINX Monitor",
                "text": f"✅ **Slack integration test successful**\n\n• **Monitor Status:** Active\n• **Log File:** {LOG_FILE}\n• **Error Threshold:** {ERROR_THRESHOLD}%\n• **Window Size:** {WINDOW_SIZE} requests\n• **Cooldown:** {COOLDOWN} seconds\n\nThis is a test message to verify Slack webhook connectivity.\n\n*Alert Time:* {timestamp}",
                "footer": "NGINX Monitor | Blue/Green Deployment",
                "ts": unix_timestamp,
                "fields": [
                    {"title": "Alert Type", "value": "Test", "short": True},
                    {"title": "Timestamp", "value": f"<!date^{unix_timestamp}^{{date_short_pretty}} at {{time}}|{timestamp}>", "short": True}
                ]
            }]
        }
        print(json.dumps(test_payload, indent=2))
        print("\n" + "="*50)
        return
    
    startup_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")
    print(f"[START] {startup_time} - Watching {LOG_FILE}")
    
    try:
        with open(LOG_FILE, 'r') as f:
            # Try to seek to end, but don't fail if file is not seekable
            try:
                f.seek(0, 2)
            except (OSError, io.UnsupportedOperation):
                print("[INFO] File not seekable, reading from current position")
            
            while True:
                line = f.readline()
                if line:
                    process_log_line(line.strip())
                else:
                    time.sleep(0.1)
    except FileNotFoundError:
        print(f"[ERROR] Log file not found: {LOG_FILE}")
        time.sleep(5)
        main()
    except KeyboardInterrupt:
        print("\n[STOP] Shutting down")

if __name__ == '__main__':
    main()