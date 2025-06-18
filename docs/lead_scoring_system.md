# Lead Scoring System Documentation

## Overview

The Lead Scoring System is an advanced CRM component that automatically evaluates and scores collectors based on their communication patterns, sentiment, and engagement metrics. It uses machine learning and natural language processing to identify high-potential leads and trigger real-time notifications.

## Key Features

### 1. NLP Sentiment Analysis
- **HuggingFace Integration**: Uses `distiluse-base-multilingual-cased` model for semantic sentiment analysis
- **Multilingual Support**: Analyzes sentiment in multiple languages
- **Fallback System**: Gracefully falls back to keyword-based analysis if ML model fails
- **Contextual Understanding**: Compares messages against positive/negative reference patterns

### 2. Engagement Weight Calculation
- **Reply Time Analysis**: Scores based on response speed (faster = higher engagement)
- **Message Length Scoring**: Longer messages indicate higher engagement
- **Channel Preferences**: Different communication channels have different weight multipliers
- **Communication Frequency**: Regular communication patterns boost scores

### 3. Domain Authority Scoring
- **Email Domain Analysis**: Evaluates professional vs personal email domains
- **TLD Authority**: Government (.gov), educational (.edu), and organizational (.org) domains get higher scores
- **Corporate Domain Detection**: Custom business domains score higher than free email providers
- **Professional Pattern Recognition**: Identifies corporate email patterns

### 4. Webhook Notifications
- **Hot Lead Alerts**: Automatic notifications when scores exceed threshold (default: 75)
- **Score Change Alerts**: Notifications for significant score changes (±10 points)
- **Real-time Updates**: Immediate UI updates via webhook integration
- **Structured Payloads**: JSON payloads with detailed scoring factors

## Architecture

### Core Components

1. **SentimentAnalyzer**: NLP-based sentiment analysis with embedding similarity
2. **DomainAuthorityAnalyzer**: Email domain authority evaluation
3. **EngagementAnalyzer**: Communication pattern analysis
4. **LeadScoringEngine**: Main orchestrator that combines all scoring factors

### Scoring Algorithm

The final score (0-100) is calculated using weighted factors:

```
Final Score = (
    Sentiment Score × 20% +
    Engagement Score × 25% +
    Recency Score × 15% +
    Frequency Score × 15% +
    Quality Score × 15% +
    Domain Authority × 10%
) × Channel Weight Multiplier
```

### Channel Weights

Different communication channels have different importance multipliers:

- **Auction Platform**: 1.3 (highest - direct business interest)
- **Phone**: 1.2 (personal, high commitment)
- **LinkedIn**: 1.1 (professional network)
- **Email**: 1.0 (standard baseline)
- **Website**: 0.9 (moderate engagement)
- **WhatsApp**: 0.9 (personal but informal)
- **Forum**: 0.8 (community engagement)
- **Telegram**: 0.8 (messaging platform)
- **SMS**: 0.7 (brief communication)
- **Facebook**: 0.6 (social network)
- **Instagram**: 0.5 (visual platform)
- **Twitter**: 0.4 (lowest - brief, public)

## Usage

### Basic Usage

```python
from src.crm.lead_scoring import score_collector_by_id, batch_score_collectors

# Score a single collector
result = await score_collector_by_id(
    collector_id=123,
    webhook_url="https://your-ui.com/webhook/leads"
)

# Score all collectors
await batch_score_collectors(
    webhook_url="https://your-ui.com/webhook/leads"
)
```

### Advanced Usage

```python
from src.crm.lead_scoring import LeadScoringEngine
from src.crm.database import get_db_session

# Initialize scoring engine
engine = LeadScoringEngine()
await engine.initialize(webhook_url="https://your-ui.com/webhook/leads")

# Score with custom session
with next(get_db_session()) as session:
    lead_score = await engine.score_collector(123, session)
    
    if lead_score:
        print(f"Score: {lead_score.score}")
        print(f"Factors: {lead_score.factors_json}")
```

### Command Line Interface

```bash
# Score a single collector
python src/crm/lead_scoring.py 123 https://your-ui.com/webhook/leads

# Score all collectors
python src/crm/lead_scoring.py --batch https://your-ui.com/webhook/leads
```

## Configuration

### Environment Variables

```bash
# Database connection (inherited from main CRM config)
DATABASE_URL=postgresql://user:pass@localhost:5432/crm_db

# Optional: Custom hot lead threshold
HOT_LEAD_THRESHOLD=75

# Optional: Webhook timeout
WEBHOOK_TIMEOUT=10
```

### Hot Lead Threshold

The default threshold for hot lead notifications is 75/100. Collectors scoring 75 or above will trigger immediate webhook notifications to the UI.

## Webhook Integration

### Webhook Payload Structure

```json
{
  "collector_id": 123,
  "score": 85,
  "score_change": 15,
  "factors": {
    "sentiment_score": 0.8,
    "engagement_score": 0.9,
    "recency_score": 1.0,
    "frequency_score": 0.7,
    "quality_score": 0.85,
    "domain_authority_score": 0.6,
    "channel_weight": 1.1,
    "total_score": 85
  },
  "timestamp": "2024-01-15T10:30:00Z",
  "is_hot_lead": true
}
```

### Webhook Requirements

- **Endpoint**: Must accept POST requests
- **Content-Type**: application/json
- **Response**: Should return 2xx status for success
- **Timeout**: 10 seconds (configurable)
- **Retry**: No automatic retry (fire-and-forget)

## Database Schema

The system uses the existing `LeadScore` table with the following key fields:

- `collector_id`: Foreign key to collectors table
- `score`: Final score (0-100)
- `engagement_score`: Engagement component (0-100)
- `recency_score`: Recency component (0-100)
- `frequency_score`: Frequency component (0-100)
- `quality_score`: Quality component (0-100)
- `factors_json`: Detailed scoring factors as JSON
- `calculation_method`: Algorithm version ("nlp_engagement_v1")
- `last_updated`: Timestamp of last score calculation

## Performance Considerations

### Model Loading

- The HuggingFace model (~500MB) is downloaded on first use
- Model loading is done asynchronously to avoid blocking
- Models are cached locally for subsequent uses
- Fallback to keyword analysis if model loading fails

### Async Processing

- All scoring operations are fully asynchronous
- Database operations use connection pooling
- Webhook notifications are non-blocking
- Batch processing handles large datasets efficiently

### Scalability

- Can process thousands of collectors in batch mode
- Individual collector scoring completes in <1 second
- Memory usage scales with number of communications per collector
- CPU usage depends on sentiment analysis method (embedding vs keyword)

## Error Handling

### Graceful Degradation

1. **Model Loading Failure**: Falls back to keyword-based sentiment analysis
2. **Database Errors**: Transactions are rolled back, errors logged
3. **Webhook Failures**: Logged but don't block scoring process
4. **Missing Data**: Handles collectors with no communications gracefully

### Logging

The system provides comprehensive logging:

- **INFO**: Successful operations, score updates
- **WARNING**: Non-critical issues (webhook failures, missing data)
- **ERROR**: Critical failures (database errors, model failures)
- **DEBUG**: Detailed operational information

## Monitoring and Debugging

### Score Transparency

All scoring factors are stored in `factors_json` for debugging:

```python
import json
from src.crm.models import LeadScore

# Get detailed scoring breakdown
lead_score = session.get(LeadScore, collector_id)
factors = json.loads(lead_score.factors_json)

print(f"Sentiment: {factors['sentiment_score']}")
print(f"Engagement: {factors['engagement_score']}")
print(f"Domain Authority: {factors['domain_authority_score']}")
```

### Performance Monitoring

Key metrics to monitor:

- **Scoring Latency**: Time per collector scoring
- **Model Load Time**: HuggingFace model initialization
- **Webhook Success Rate**: Percentage of successful notifications
- **Error Rate**: Failed scoring operations
- **Hot Lead Rate**: Percentage of collectors scoring >75

## Best Practices

### Data Quality

1. **Clean Communication Data**: Ensure communication records have proper timestamps and content
2. **Verify Email Addresses**: Validate email formats in platform preferences
3. **Consistent Channels**: Use standardized channel enumeration
4. **Regular Updates**: Run scoring regularly to maintain current scores

### Performance Optimization

1. **Batch Processing**: Use batch scoring for large datasets
2. **Incremental Updates**: Score only collectors with new communications
3. **Model Caching**: Ensure HuggingFace models are properly cached
4. **Database Indexing**: Index frequently queried fields

### Security Considerations

1. **Webhook Security**: Use HTTPS for webhook endpoints
2. **Authentication**: Implement webhook authentication if needed
3. **Data Privacy**: Ensure sentiment analysis complies with privacy policies
4. **Access Control**: Restrict access to scoring functions

## Troubleshooting

### Common Issues

1. **Model Download Fails**
   - Check internet connectivity
   - Verify disk space for model cache
   - Check HuggingFace service status

2. **Low Scores Despite Active Communication**
   - Verify communication directions (inbound vs outbound)
   - Check message content quality
   - Review channel weights

3. **Webhook Notifications Not Received**
   - Verify webhook URL accessibility
   - Check webhook endpoint logs
   - Confirm JSON payload parsing

4. **Performance Issues**
   - Monitor database connection pool
   - Check model loading times
   - Review batch processing sizes

### Debug Mode

Enable detailed logging for troubleshooting:

```python
import logging
logging.getLogger('src.crm.lead_scoring').setLevel(logging.DEBUG)
```

## Future Enhancements

### Planned Features

1. **Machine Learning Training**: Train custom models on historical conversion data
2. **Behavioral Analysis**: Track website interaction patterns
3. **Predictive Modeling**: Forecast future engagement probability
4. **A/B Testing**: Test different scoring algorithms
5. **Real-time Streaming**: Process communications as they arrive

### Integration Opportunities

1. **Marketing Automation**: Trigger email campaigns for hot leads
2. **Sales CRM**: Sync scores with external CRM systems
3. **Analytics Dashboard**: Real-time scoring visualizations
4. **Mobile Notifications**: Push notifications for hot leads

