# Campaign Engine - Automation & Scheduler

## Overview

The Campaign Engine is a comprehensive automation system for the EuroCoinBillCollector CRM that handles personalized marketing campaigns with intelligent follow-up sequences. It integrates with multiple communication channels and provides sophisticated targeting and analytics.

## Key Features

### ✅ Template-Based Content Generation
- **Jinja2 Templates**: Reads templates from `/data/templates/{channel}/{locale}.md`
- **Personalization**: Dynamic content based on collector data, tags, and behavior
- **Multi-Language**: Automatic locale detection with fallback support
- **Custom Filters**: Built-in filters for name formatting, currency, and time

### ✅ Celery Integration  
- **Asynchronous Processing**: All campaign sends are processed via Celery queues
- **Rate Limiting**: Configurable rate limits per communication channel
- **Queue Management**: Separate queues for different channels and priorities
- **Error Handling**: Robust error handling with retry mechanisms

### ✅ Follow-Up Ladder Automation
- **Automated Sequences**: D-3, D-7, D-14, D-30 follow-up stages
- **Smart Scheduling**: Automatic scheduling of next stage in sequence
- **Configurable Stages**: Campaigns can define which stages to use
- **Response Tracking**: Tracks engagement to optimize follow-up timing

### ✅ APScheduler Integration
- **Nightly Refresh**: Automated lead scoring and campaign scheduling
- **Recurring Campaigns**: Cron-based campaign execution
- **Lead Scoring**: Dynamic scoring based on engagement metrics
- **Auto-Campaigns**: Intelligent campaign triggers based on lead scores

## Architecture

```
Campaign Engine
├── TemplateEngine (Jinja2)
│   ├── Template Loading
│   ├── Personalization
│   └── Multi-locale Support
├── CampaignEngine (Core)
│   ├── Campaign Management
│   ├── Execution Logic
│   └── Statistics
├── Celery Integration
│   ├── Task Queues
│   ├── Rate Limiting
│   └── Error Handling
└── APScheduler
    ├── Recurring Jobs
    ├── Nightly Refresh
    └── Auto-scheduling
```

## Campaign Configuration

### CampaignConfig Parameters

```python
CampaignConfig(
    name="welcome_series",                    # Unique campaign identifier
    campaign_type=CampaignType.WELCOME,       # Type of campaign
    channels=[EMAIL, FACEBOOK],               # Communication channels
    locales=["en", "de", "fr"],              # Supported languages
    target_tags=["euro_coins"],              # Target collector tags
    target_countries=["DE", "FR", "IT"],     # Geographic targeting
    min_lead_score=30,                       # Minimum lead score
    max_lead_score=80,                       # Maximum lead score
    consent_scopes=[MARKETING],              # Required consent types
    follow_up_enabled=True,                  # Enable follow-up sequence
    follow_up_stages=[D_MINUS_3, D_MINUS_7], # Follow-up stages
    schedule_cron="0 10 * * MON",           # Recurring schedule
    cooldown_days=7                         # Days between same campaign
)
```

## Template Structure

### Template Organization
```
data/templates/
├── email/
│   ├── en/
│   │   ├── welcome.md
│   │   ├── welcome_d_minus_3.md
│   │   ├── nurture.md
│   │   └── reactivation.md
│   └── de/
│       ├── welcome.md
│       └── nurture.md
└── facebook/
    └── en/
        └── nurture.md
```

### Template Format
Templates use Jinja2 syntax with a special subject line format:

```markdown
Subject: Welcome {{ collector.name | format_name }}!

Dear {{ collector.name | format_name }},

Welcome to our community! Based on your interests in 
{% for tag in collector.tags %}{{ tag }}{% if not loop.last %}, {% endif %}{% endfor %},
we have some exciting opportunities.

{% if collector.country == "DE" %}
Special content for German collectors...
{% endif %}

Best regards,
The Team
```

### Available Variables
- `collector`: Full collector object with all properties
- `channel`: Communication channel (email, facebook, etc.)
- `locale`: Current locale (en, de, fr, etc.)
- `campaign_type`: Type of campaign (welcome, nurture, etc.)
- `stage`: Follow-up stage (initial, d_minus_3, etc.)
- `current_date`: Current timestamp
- Custom variables from `personalization_vars`

### Custom Filters
- `format_name`: Intelligent name formatting for greetings
- `format_currency`: Currency formatting (EUR by default)
- `time_ago`: Human-readable time differences

## Follow-Up Ladder

The campaign engine supports intelligent follow-up sequences:

1. **Initial**: First campaign message
2. **D-3**: 3 days after initial
3. **D-7**: 7 days after initial (4 days after D-3)
4. **D-14**: 14 days after initial (7 days after D-7)
5. **D-30**: 30 days after initial (16 days after D-14)

Each stage can have its own template and targeting logic.

## Celery Configuration

### Queue Structure
- `campaigns`: Default campaign queue
- `campaign_email`: Email-specific processing
- `campaign_social`: Social media campaigns
- `campaign_priority`: High-priority channels (SMS, WhatsApp)
- `campaign_analytics`: Performance tracking
- `campaign_cleanup`: Maintenance tasks

### Rate Limiting
```python
# Examples of rate limits per channel
EMAIL: 200 messages/minute
FACEBOOK: 50 messages/minute  
WHATSAPP: 30 messages/minute
SMS: 20 messages/minute
```

## Usage Examples

### Basic Setup
```python
from src.automation import create_campaign_engine
from src.automation.celery_config import create_celery_app

# Setup
celery_app = create_celery_app()
messaging_gateways = {
    CommunicationChannel.EMAIL: YourEmailGateway(config),
    CommunicationChannel.FACEBOOK: YourFacebookGateway(config),
}

engine = create_campaign_engine(celery_app, messaging_gateways)
await engine.start()
```

### Custom Campaign
```python
config = CampaignConfig(
    name="spring_promotion",
    campaign_type=CampaignType.PROMOTIONAL,
    channels=[CommunicationChannel.EMAIL],
    locales=["en", "de"],
    target_tags=["commemorative"],
    min_lead_score=50,
    personalization_vars={
        "discount_percent": 20,
        "promo_code": "SPRING2024"
    }
)

engine.register_campaign(config)
```

### Manual Execution
```python
# Execute for specific collectors
count = await engine.execute_campaign(
    "spring_promotion", 
    target_collectors=[1, 2, 3, 4, 5]
)
```

### Performance Monitoring
```python
stats = engine.get_campaign_stats("spring_promotion")
print(f"Success rate: {stats['success_rate']:.1f}%")
print(f"Total sent: {stats['total_executions']}")
```

## Nightly Refresh Job

The nightly refresh job (scheduled at 2 AM daily) performs:

1. **Lead Score Recalculation**: Updates scores based on recent activity
2. **Auto-Campaign Scheduling**: Triggers campaigns for qualifying leads  
3. **Performance Analytics**: Generates campaign performance reports
4. **Cleanup**: Removes old execution records and temporary data

### Lead Scoring Algorithm
```python
# Base scoring factors
base_score = 50
engagement_boost = min(inbound_messages * 10, 30)
recency_boost = 10 if recent_activity else 0
tag_boost = matching_valuable_tags * 5

final_score = min(100, max(0, 
    base_score + engagement_boost + recency_boost + tag_boost
))
```

## Deployment & Scaling

### Production Setup
1. **Redis/RabbitMQ**: For Celery message broker
2. **Worker Processes**: Separate workers for different queues
3. **Beat Scheduler**: For recurring campaigns and nightly refresh
4. **Monitoring**: Campaign performance and queue health
5. **Template Storage**: Reliable storage for template files

### Scaling Considerations
- **Queue Separation**: Different workers for email vs social media
- **Rate Limiting**: Respect platform API limits
- **Database Performance**: Efficient queries for large collector bases
- **Template Caching**: Cache rendered templates for performance
- **Error Handling**: Comprehensive logging and alerting

## Integration Points

### CRM Models
- `Collector`: Target audience with tags and preferences
- `Communication`: Message history and tracking
- `PlatformPref`: Channel preferences and consent
- `LeadScore`: Dynamic scoring for targeting

### Messaging Gateways
- Integrates with existing gateway architecture
- Supports all communication channels
- Handles rate limiting and error responses

### GDPR Compliance
- Respects consent scopes and preferences
- Automatic unsubscribe handling
- Data retention policies for campaign data

## Monitoring & Analytics

### Key Metrics
- **Delivery Rates**: Successful message delivery by channel
- **Engagement Rates**: Opens, clicks, responses by campaign
- **Conversion Funnel**: Performance across follow-up stages
- **Lead Score Impact**: Correlation between scores and engagement
- **Channel Performance**: Comparative effectiveness by channel

### Reporting
- Real-time campaign statistics
- Weekly performance summaries
- A/B testing results
- ROI analysis and optimization recommendations

## Troubleshooting

### Common Issues
1. **Template Not Found**: Check file paths and locale fallbacks
2. **Celery Tasks Failing**: Verify broker connection and worker status
3. **Rate Limit Exceeded**: Adjust rate limits in configuration
4. **Low Engagement**: Review targeting criteria and content
5. **Scheduling Issues**: Check APScheduler configuration and timezone

### Debugging Tools
- Campaign execution logs
- Template rendering test utilities
- Celery task monitoring
- Performance analytics dashboard

This campaign engine provides a robust foundation for automated, personalized marketing at scale while maintaining GDPR compliance and respecting user preferences.

