# NGINX Blue/Green Deployment - Operations Runbook

## Overview

This runbook provides guidance for operators responding to alerts from the NGINX Blue/Green deployment monitoring system. The system automatically detects failover events and high error rates, sending notifications to Slack when intervention may be required.

## Alert Types and Response Procedures

### Failover Alert: "Failover Detected"

**What it means:**
- The primary pool (Blue) has failed and traffic has automatically switched to the backup pool (Green)
- NGINX detected health check failures or upstream errors and activated the backup

**Example Alert:**
```
Failover Detected: Blue → Green
Automatic failover occurred at 2025-10-30 14:23:15

• Previous Pool: blue
• Current Pool: green
• Action Required: Check health of blue pool

Traffic is now being served by the green pool.
```

**Immediate Actions:**
1. **Verify the failover** - Check that traffic is flowing normally:
   ```bash
   curl -s http://localhost:8080/version | grep X-App-Pool
   # Should show "X-App-Pool: green"
   ```

2. **Check Blue pool health**:
   ```bash
   # Check Blue container status
   docker logs app-blue --tail 50
   
   # Test Blue directly
   curl -s http://localhost:8081/healthz
   ```

3. **Investigate the root cause**:
   - Check application logs for errors
   - Review resource usage (CPU, memory)
   - Check for recent deployments or changes

**Recovery Actions:**
1. **If Blue is healthy again:**
   ```bash
   # Test Blue service
   curl -s http://localhost:8081/version
   
   # Check Blue health endpoint
   curl -s http://localhost:8081/healthz
   ```

2. **Restart Blue if needed:**
   ```bash
   docker-compose restart app_blue
   ```

3. **Monitor recovery:**
   - Watch logs: `docker-compose logs -f app_blue`
   - NGINX will automatically switch back when Blue passes health checks

**When to escalate:**
- Blue container won't start after restart
- Repeated failovers (> 3 in 1 hour)
- Green pool also showing signs of distress

---

### Error Rate Alert: "High Error Rate"

**What it means:**
- The current upstream is returning too many 5xx errors
- Error rate exceeds the configured threshold (default: 2%)
- Based on a sliding window of recent requests (default: 200 requests)

**Example Alert:**
```
High Error Rate: 5.2%
Error rate threshold breached at 2025-10-30 14:25:30

• Current Error Rate: 5.2%
• Threshold: 2%
• Window Size: 200 requests
• Current Pool: blue

Actions:
1. Check upstream application logs
2. Consider manual pool toggle if issues persist
3. Investigate root cause of 5xx errors
```

**Immediate Actions:**
1. **Check current pool status**:
   ```bash
   # See which pool is active
   curl -s -I http://localhost:8080/version | grep X-App-Pool
   
   # Check error rate in real time
   for i in {1..10}; do curl -s -o /dev/null -w "%{http_code} " http://localhost:8080/version; sleep 1; done
   ```

2. **Examine application logs**:
   ```bash
   # If blue pool is active
   docker logs app-blue --tail 100
   
   # If green pool is active  
   docker logs app-green --tail 100
   ```

3. **Check system resources**:
   ```bash
   # Check container stats
   docker stats --no-stream
   
   # Check NGINX logs
   docker logs nginx-lb --tail 50
   ```

**Mitigation Actions:**
1. **If errors are isolated to one pool:**
   ```bash
   # Force failover by stopping the problematic pool temporarily
   docker-compose stop app_blue  # if blue is causing errors
   # or
   docker-compose stop app_green  # if green is causing errors
   
   # Start it back up after investigation
   docker-compose start app_blue
   ```

2. **If both pools are affected:**
   - This indicates a systemic issue (database, external service, etc.)
   - Check external dependencies
   - Review recent deployments
   - Consider rolling back recent changes

**When to escalate:**
- Error rate remains high (>5%) for more than 10 minutes
- Both pools showing high error rates
- Errors affecting critical business functions

---

### Recovery Alert: "Service Recovery"

**What it means:**
- Error rate has returned to normal levels
- System has self-recovered or manual intervention was successful

**Actions:**
- Monitor for stability over next 15-30 minutes
- Document any actions taken during the incident
- Review logs to understand what caused the issue

---

## Maintenance Mode

### Enabling Maintenance Mode

To suppress alerts during planned maintenance:

1. **Set maintenance mode in environment:**
   ```bash
   echo "MAINTENANCE_MODE=true" >> .env
   docker-compose restart alert_watcher
   ```

2. **Verify maintenance mode is active:**
   ```bash
   docker logs alert-watcher | grep MAINTENANCE
   ```

### Disabling Maintenance Mode

```bash
# Remove or set to false in .env
sed -i 's/MAINTENANCE_MODE=true/MAINTENANCE_MODE=false/' .env
docker-compose restart alert_watcher
```

---

## Troubleshooting the Monitoring System

### Alert Watcher Not Sending Notifications

1. **Check Slack webhook configuration:**
   ```bash
   # Verify webhook URL is set
   grep SLACK_WEBHOOK_URL .env
   
   # Test webhook manually
   docker exec alert-watcher python watcher.py --test
   ```

2. **Check alert cooldowns:**
   - Alerts are rate-limited (default: 5 minutes between same alert types)
   - Check logs: `docker logs alert-watcher | grep COOLDOWN`

3. **Verify log parsing:**
   ```bash
   # Check NGINX log format
   docker exec nginx-lb tail -5 /var/log/nginx/access.log
   
   # Check watcher parsing
   docker logs alert-watcher | grep "parse\|ERROR"
   ```

### No Logs in NGINX

1. **Check log volume mounting:**
   ```bash
   docker inspect nginx-lb | grep -A5 "Mounts"
   docker inspect alert-watcher | grep -A5 "Mounts"
   ```

2. **Verify log format:**
   ```bash
   # Check NGINX config
   docker exec nginx-lb cat /etc/nginx/conf.d/default.conf | grep -A5 "log_format"
   ```

### High False Positive Rate

1. **Adjust thresholds in `.env`:**
   ```bash
   ERROR_RATE_THRESHOLD=5         # Increase from 2% to 5%
   WINDOW_SIZE=500               # Increase window size
   ALERT_COOLDOWN_SEC=600        # Increase cooldown to 10 minutes
   ```

2. **Restart watcher to apply changes:**
   ```bash
   docker-compose restart alert_watcher
   ```

---

## Emergency Procedures

### Complete System Failure

If both pools are down:

1. **Check container status:**
   ```bash
   docker-compose ps
   ```

2. **Restart all services:**
   ```bash
   docker-compose down
   docker-compose up -d
   ```

3. **Monitor startup:**
   ```bash
   watch docker-compose ps
   ```

### Disable Monitoring Temporarily

If monitoring is causing issues:

```bash
# Stop the watcher
docker-compose stop alert_watcher

# Restart without watcher
docker-compose up -d nginx app_blue app_green
```

### Manual Pool Toggle

To manually switch pools (requires pool balancing):

```bash
# Stop primary pool to force failover
docker-compose stop app_blue

# Verify traffic switched to green
curl -s http://localhost:8080/version | grep X-App-Pool

# Restart blue when ready
docker-compose start app_blue
```

---

## Monitoring Dashboard Commands

### Real-time Monitoring

```bash
# Watch traffic routing
watch -n 1 'curl -s http://localhost:8080/version | grep -E "X-App-Pool|X-Release-Id"'

# Monitor error rates
watch -n 5 'for i in {1..20}; do curl -s -o /dev/null -w "%{http_code} "; done; echo'

# Watch container health
watch docker-compose ps
```

### Log Analysis

```bash
# Count recent errors by pool
docker exec nginx-lb tail -1000 /var/log/nginx/access.log | grep "status=5" | cut -d' ' -f3 | sort | uniq -c

# Average response times
docker exec nginx-lb tail -1000 /var/log/nginx/access.log | grep -o "request_time=[0-9.]*" | cut -d= -f2 | awk '{s+=$1; c++} END {print "Avg:", s/c}'

# Recent failover events
docker logs alert-watcher | grep FAILOVER | tail -10
```