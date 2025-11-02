# NGINX-Slack-Alert

*HNG13 DevOps Stage-3 task: phase 2 of the Stage 2 task.* **For Phase 1 reference, please check this [repo](https://github.com/Muturi-002/NGINX-Docker-Compose)** 

A robust Blue/Green deployment implementation using NGINX as a load balancer with automatic failover capabilities and real-time Slack notifications for operational monitoring.

## Features

- **Automatic Failover**: Blue to Green with zero downtime
- **Real-time Monitoring**: Log-based monitoring of pool health and error rates
- **Slack Alerting**: Instant notifications for failovers and high error rates
- **Operational Visibility**: Detailed logging with pool, release, and upstream information
- **Alert Management**: Configurable thresholds and cooldown periods
- **Maintenance Mode**: Suppress alerts during planned maintenance


## Quick Start
### 1. Setup Environment
- Environment variables
```bash
# Copy and configure environment
cp .env.example .env
```
- Python environment
```python
# Set up virtual environment
python3 -m venv .venv
source .venv/bin/activate

pip install --upgrade pip
pip install -r requirements.txt
```
### 2. Configure Slack Integration
1. Create a Slack webhook:
   - Go to your Slack workspace settings
   - Navigate to "Incoming Webhooks"
   - Create a new webhook for your channel
   - Copy the webhook URL

2. Update `.env` with your webhook:
   ```bash
   SLACK_WEBHOOK_URL=https://hooks.slack.com/services/YOUR/WEBHOOK/URL
   ```
### 3. Deploy Services
```bash
# Deploy all services including monitoring
./manage.sh deploy

# Check service status
./manage.sh status
```

### 4. Test the Setup
```bash
# Test basic functionality
./test.sh baseline

# Test Slack integration
docker exec alert-watcher python watcher.py --test

# Test failover and alerting
./test.sh chaos
```

## Monitoring and Alerts
### Alert Types
The system monitors and alerts on:

1. **Failover Events**
   - Triggered when traffic switches between Blue and Green pools
   - Indicates primary pool failure
   - Automatic recovery when primary becomes healthy

2. **High Error Rates**
   - Triggered when 5xx error rate exceeds threshold (default: 2%)
   - Based on sliding window (default: 200 requests)
   - Indicates application or upstream issues

3. **Service Recovery**
   - Triggered when error rates return to normal
   - Confirms system stability

### Monitoring Endpoints
- **Main Service**: http://localhost:8080/version
- **Blue Direct**: http://localhost:8081/version  
- **Green Direct**: http://localhost:8082/version
- **NGINX Status**: http://localhost:8080/nginx-status

### Real-time Monitoring
```bash
# Watch traffic routing in real-time
watch -n 1 'curl -s http://localhost:8080/version | grep X-App-Pool'

# Monitor error rates
watch -n 5 'for i in {1..20}; do curl -s -o /dev/null -w "%{http_code} " http://localhost:8080/version; done; echo'

# View alert watcher logs
docker logs -f alert-watcher
```

## Configuration
### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `SLACK_WEBHOOK_URL` | - | Slack incoming webhook URL (required) |
| `ERROR_RATE_THRESHOLD` | 2 | Error rate percentage to trigger alerts |
| `WINDOW_SIZE` | 200 | Number of requests in sliding window |
| `ALERT_COOLDOWN_SEC` | 300 | Cooldown between same alert types (seconds) |
| `MAINTENANCE_MODE` | false | Suppress alerts during maintenance |

### Log Format

NGINX logs are formatted to capture:
- Timestamp
- Pool name (blue/green)
- Release ID
- Upstream status
- Upstream address
- Request and upstream response times

Example log entry:
```
2025-10-30T14:23:15+00:00 pool=blue release=v1.0.0 status=200 upstream=172.18.0.3:3000 request_time=0.123 upstream_time=0.098
```

## Testing and Chaos Engineering
### Automated Testing

```bash
# Run all tests
./test.sh all

# Individual test types
./test.sh baseline    
./test.sh chaos       
./test.sh headers     
./test.sh direct      
```

### Manual Chaos Testing
```bash
# Start chaos on Blue pool (triggers failover)
./manage.sh chaos-start

# Monitor failover in real-time
watch -n 1 'curl -s http://localhost:8080/version | grep X-App-Pool'

# Stop chaos
./manage.sh chaos-stop
```

### Error Rate Testing
```bash
# Simulate high error rates
for i in {1..10}; do 
  curl -s http://localhost:8081/chaos/start?mode=error
  curl -s http://localhost:8080/version
done

# Check Slack for error rate alert
```

## Maintenance and Operations
### Maintenance Mode
Enable maintenance mode to suppress alerts during planned work:

```bash
# Enable maintenance mode
echo "MAINTENANCE_MODE=true" >> .env
docker-compose restart alert_watcher

# Disable maintenance mode
sed -i 's/MAINTENANCE_MODE=true/MAINTENANCE_MODE=false/' .env
docker-compose restart alert_watcher
```

### Managing Services

```bash
# View service status
./manage.sh status

# View logs
./manage.sh logs [service_name]

# Test endpoints
./manage.sh test

# Stop all services
./manage.sh stop
```

### Troubleshooting

See the comprehensive [Operations Runbook](runbook.md) for:
- Alert response procedures
- Troubleshooting guides
- Emergency procedures

## Project Structure
```
NGINX-Slack-Alert/
├── .env                        # Environment variables (runtime config)
├── .env.example                # Environment template
├── .gitignore                  # Git ignore rules
├── docker-compose.yml          # Service orchestration
├── DOCUMENTATION.md            # Architecture documentation (Phase 1)
├── manage.sh                   # Deployment & management script
├── README.md                   # Project documentation
├── requirements.txt            # Python dependencies
├── runbook.md                  # Operations runbook
├── test.sh                     # Testing suite
├── watcher.py                  # Log monitoring & Slack alerts
└── nginx/
    └── nginx.conf.template     # NGINX load balancer config
```
## Verification Screenshots

For submission validation, ensure you capture:

1. **Slack Failover Alert** - Screenshot of Slack message when Blue fails and Green takes over
2. **Slack Error Rate Alert** - Screenshot of Slack message for high error rate threshold breach  
3. **NGINX Log Structure** - Screenshot showing structured log format with pool, release, timing data

## Requirements Met

**Nginx Logging**: Custom format captures pool, release, upstream status, and timing  
**Log Monitoring**: Python service tails logs and parses pool information  
**Failover Detection**: Alerts when traffic switches between Blue and Green  
**Error Rate Monitoring**: Tracks 5xx errors in sliding window with configurable thresholds  
**Slack Integration**: Posts formatted alerts with cooldown management  
**Configuration**: Environment-based configuration for webhooks and thresholds  
**Runbook**: Comprehensive operational documentation  
**Stage 2 Compatibility**: All existing functionality preserved

## Test Script

How to use the test script (already executable; no need of changing file permissions):
1. **Save the script** to a file named `test.sh`
2. **Make it executable**: `chmod +x test.sh`
3. **Run all tests**: `./test.sh all`
4. **Run individual tests**: `./test.sh baseline`, `./test.sh chaos`, etc.

## Screenshot References
### Slack Alert- failover event
![Failover](./Screenshot from 2025-11-02 13-57-07.png)
### Slack Alert- High Error Rate
![Error Rate](image.png)
![Error Rate 2](./Screenshot from 2025-11-02 13-58-51.png)
### Container Logs