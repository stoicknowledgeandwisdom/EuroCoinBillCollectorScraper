# Pilot Launch & Iterative Improvement Validation

This documentation covers **Step 15** of the project plan: running a limited scraper scope with validation of deliverability, consent capture, and unsubscribe flows.

## Overview

The pilot validation script tests the complete email marketing pipeline with strict limitations:
- **≤ 3 sites** for scraping (eBay, Catawiki, phpBB forums)
- **≤ 100 contacts** maximum
- Full GDPR compliance validation
- Email deliverability testing
- Unsubscribe flow validation
- Automated issue logging for Sprint 2

## Quick Start

### 1. Setup Configuration

Copy the template configuration:
```bash
cp pilot_config.template.json pilot_config.json
```

Edit `pilot_config.json` with your settings:
- SMTP credentials for email testing
- Test recipient email addresses
- GitHub repository details for issue tracking

### 2. Install Dependencies

Ensure all required packages are installed:
```bash
pip install -r requirements.txt
pip install -r requirements_scrapers.txt
pip install -r requirements_messaging.txt
```

### 3. Run Pilot Validation

**Dry run** (no emails sent):
```bash
python pilot_validation.py --dry-run
```

**Full validation**:
```bash
python pilot_validation.py --config pilot_config.json
```

## Validation Phases

### Phase 1: Limited Scraping
- Scrapes maximum 3 sites (configurable)
- Limits to 10 URLs per site
- Conservative rate limiting (2 seconds between requests)
- Caps total contacts at 100
- Logs scraping failures and success metrics

### Phase 2: Consent Capture Validation
- Tests GDPR consent management system
- Validates double opt-in email flow
- Simulates consent confirmation process
- Tracks consent success/failure rates
- Ensures proper consent record storage

### Phase 3: Email Deliverability Testing
- Sends test emails to configured recipients
- Tracks delivery success rates
- Validates SMTP configuration
- Tests email content rendering
- Includes unsubscribe links in test emails

### Phase 4: Unsubscribe Flow Validation
- Tests consent withdrawal functionality
- Validates unsubscribe link processing
- Ensures GDPR compliance for opt-out
- Tracks unsubscribe success rates

### Phase 5: Reporting & Issue Logging
- Generates comprehensive validation report
- Identifies issues with severity levels
- Prepares GitHub issues for Sprint 2
- Provides actionable feedback for improvements

## Configuration Options

### Email Configuration
```json
{
  "email_config": {
    "smtp_host": "smtp.gmail.com",
    "smtp_port": 587,
    "username": "your-email@gmail.com", 
    "password": "your-app-password",
    "from_email": "noreply@eurocoinbillcollector.com",
    "use_tls": true,
    "daily_limit": 100
  }
}
```

### Scraping Limits
```json
{
  "max_sites": 3,
  "max_contacts": 100,
  "target_sites": ["ebay", "catawiki", "forum_phpbb"]
}
```

### Validation Settings
```json
{
  "validation_timeout": 300,
  "deliverability_check_delay": 60,
  "test_recipients": [
    "test@yourdomain.com",
    "validation@yourdomain.com"
  ]
}
```

### GitHub Integration
```json
{
  "github_config": {
    "repo": "your-org/eurocoinbillcollector",
    "token": "github_personal_access_token_here",
    "project_board": "Sprint 2"
  }
}
```

## Output Files

### Validation Report
- `pilot_validation_report_YYYYMMDD_HHMMSS.json` - Comprehensive results
- Contains metrics, issues, and detailed validation results
- Machine-readable format for further analysis

### Databases
- `pilot_validation.db` - Scraped contacts and validation data
- `pilot_consent.db` - GDPR consent records and tracking
- SQLite format for easy inspection and testing

### Logs
- `pilot_validation.log` - Detailed execution logs
- Includes all phases, errors, and debug information
- Useful for troubleshooting validation issues

## Validation Metrics

### Success Criteria
- **Scraping Success Rate**: > 80% of attempted URLs
- **Email Delivery Rate**: > 90% successful delivery
- **Consent Capture Rate**: > 95% successful consent creation
- **Unsubscribe Success Rate**: 100% successful opt-out

### Issue Severity Levels
- **High**: System failures, GDPR compliance issues, delivery failures > 50%
- **Medium**: Performance issues, delivery failures 10-50%, partial functionality loss
- **Low**: Minor issues, warnings, optimization opportunities

## Sprint 2 Issue Categories

Issues are automatically categorized for Sprint 2 backlog:

### Scraping Issues
- Site-specific scraping failures
- Rate limiting problems
- Data quality issues
- Performance bottlenecks

### Email Deliverability Issues
- SMTP configuration problems
- Delivery rate issues
- Content rendering problems
- Authentication failures

### Consent Management Issues
- GDPR compliance gaps
- Double opt-in flow failures
- Consent storage problems
- Legal basis validation

### Unsubscribe Flow Issues
- Opt-out functionality failures
- Link generation problems
- Consent withdrawal issues
- User experience problems

## Security Considerations

### Email Security
- Uses TLS encryption for SMTP
- App passwords instead of main credentials
- No plain text password storage
- Rate limiting to prevent abuse

### Data Protection
- PII filtering in logs
- Encrypted consent storage
- Hashed user identifiers
- GDPR-compliant data handling

### Access Control
- GitHub token authentication
- Limited pilot scope
- Test environment isolation
- Audit trail for all operations

## Troubleshooting

### Common Issues

**SMTP Authentication Failures**:
- Verify app password is correct
- Check Gmail "Less secure app access" settings
- Ensure 2FA is enabled with app passwords

**Scraping Timeouts**:
- Check internet connectivity
- Verify target sites are accessible
- Increase timeout values in configuration

**Missing Dependencies**:
```bash
pip install sqlmodel fastapi jinja2 celery dkim
```

**Database Errors**:
- Ensure write permissions in working directory
- Check disk space for SQLite databases
- Verify database file paths in configuration

### Debug Mode

Enable debug logging:
```python
logging.getLogger().setLevel(logging.DEBUG)
```

## Next Steps

After pilot validation:

1. **Review Generated Report**: Analyze metrics and identified issues
2. **Sprint 2 Planning**: Use GitHub issues for sprint backlog
3. **Configuration Tuning**: Adjust limits based on pilot results
4. **Scale Testing**: Gradually increase limits for production
5. **Monitoring Setup**: Implement continuous validation monitoring

## Support

For issues with pilot validation:
1. Check the generated log files
2. Review the validation report
3. Verify configuration settings
4. Test with dry-run mode first
5. Create GitHub issues for bugs/improvements

---

This pilot validation ensures a controlled, measurable approach to validating the complete email marketing pipeline before full deployment.

