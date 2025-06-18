# CRM Database Setup Guide

This document provides instructions for setting up and managing the EuroCoinBillCollector CRM database layer.

## Overview

The CRM system uses:
- **SQLModel** for database ORM (built on SQLAlchemy 2.0)
- **PostgreSQL** as the primary database
- **Alembic** for database migrations
- **Pydantic** for data validation

## Database Models

### Core Models

#### Collector
Represents a coin/bill collector contact with GDPR compliance.

**Fields:**
- `id`: Primary key
- `name`: Collector's name or alias  
- `country`: ISO 3166-1 alpha-2 country code
- `tags`: Array of tags for categorization
- `legal_basis`: GDPR legal basis (consent, legitimate_interests, etc.)
- `source_url`: URL where collector was discovered
- `created_at`, `updated_at`: Timestamps

#### Communication
Tracks all interactions with collectors across various channels.

**Fields:**
- `id`: Primary key
- `collector_id`: Foreign key to Collector
- `channel`: Communication channel (email, phone, forum, etc.)
- `direction`: Inbound or outbound
- `body`: Communication content
- `ts`: When communication occurred
- `status`: pending, sent, delivered, read, replied, failed, bounced
- `subject`, `thread_id`, `external_id`: Optional metadata
- `extra_metadata`: JSON string for additional data
- `created_at`, `updated_at`: Timestamps

#### PlatformPref
Platform preferences and consent management for collectors.

**Fields:**
- `id`: Primary key
- `collector_id`: Foreign key to Collector
- `channel`: Communication channel
- `handle`: Platform-specific identifier (email, username, etc.)
- `consent_scope`: marketing, transactional, analytics, profiling, all
- `is_primary`, `is_verified`, `is_active`: Boolean flags
- `consent_date`: When consent was granted
- `consent_ip`: IP address for audit trail
- `created_at`, `updated_at`: Timestamps

#### LeadScore
Dynamic scoring for ranking collector engagement and potential.

**Fields:**
- `id`: Primary key
- `collector_id`: Foreign key to Collector (unique)
- `score`: Overall score (0-100)
- `last_updated`: When score was calculated
- `engagement_score`, `recency_score`, `frequency_score`, `quality_score`: Component scores
- `calculation_method`: Algorithm used
- `factors_json`: Detailed scoring factors as JSON
- `created_at`, `updated_at`: Timestamps

### Reference Models

#### Country
ISO 3166-1 alpha-2 country reference data.

#### Tag
Predefined tags for collector categorization with categories like:
- currency_type: euro_coins, commemorative_coins, etc.
- era: ancient, medieval, modern, contemporary
- condition: mint_condition, high_grade, circulated
- value_range: budget_collector, mid_range, high_value
- specialization: error_coins, silver_coins, mint_sets
- geographic: eurozone_focus, german_states, nordic_countries
- behavior: active_trader, forum_participant, auction_bidder
- communication: email_preferred, multilingual, english_speaker

## Database Setup

### Prerequisites

1. Install dependencies:
```bash
pip install -r requirements_scrapers.txt
```

2. Set up PostgreSQL database:
```sql
CREATE DATABASE euro_collector_crm;
CREATE USER crm_user WITH PASSWORD 'crm_password';
GRANT ALL PRIVILEGES ON DATABASE euro_collector_crm TO crm_user;
```

3. Set environment variable (optional):
```bash
export DATABASE_URL="postgresql://crm_user:crm_password@localhost:5432/euro_collector_crm"
```

### Running Migrations

1. Navigate to migrations directory:
```bash
cd infra/migrations
```

2. Run migrations:
```bash
# For offline mode (generates SQL)
alembic upgrade head --sql

# For online mode (applies to database)
alembic upgrade head
```

### Seeding Reference Data

Run the seed script to populate countries and initial tags:

```bash
python scripts/seed_reference_data.py
```

## Usage Examples

### Database Connection

```python
from src.crm.database import DatabaseManager

# Initialize database manager
db_manager = DatabaseManager(echo=True)

# Create tables (if needed)
db_manager.create_tables()

# Get session
with next(db_manager.get_session()) as session:
    # Your database operations here
    pass
```

### Creating a Collector

```python
from src.crm.models import Collector, LegalBasis
from src.crm.database import get_db_session

collector = Collector(
    name="EuroCollector123",
    country="DE",
    tags=["euro_coins", "commemorative", "high_value"],
    legal_basis=LegalBasis.LEGITIMATE_INTERESTS,
    source_url="https://forum.example.com/user/eurocollector123"
)

with next(get_db_session()) as session:
    session.add(collector)
    session.commit()
    session.refresh(collector)
    print(f"Created collector with ID: {collector.id}")
```

### Adding Communication

```python
from src.crm.models import Communication, CommunicationChannel, CommunicationDirection

communication = Communication(
    collector_id=1,
    channel=CommunicationChannel.EMAIL,
    direction=CommunicationDirection.OUTBOUND,
    body="Hello! I noticed your interest in euro commemorative coins...",
    subject="Euro Commemorative Coins Collection"
)

with next(get_db_session()) as session:
    session.add(communication)
    session.commit()
```

### Querying Data

```python
from sqlmodel import select
from src.crm.models import Collector, Communication

# Get all collectors from Germany
with next(get_db_session()) as session:
    statement = select(Collector).where(Collector.country == "DE")
    german_collectors = session.exec(statement).all()

# Get collector with communications
with next(get_db_session()) as session:
    statement = select(Collector).where(Collector.id == 1)
    collector = session.exec(statement).first()
    
    if collector:
        print(f"Collector: {collector.name}")
        print(f"Communications: {len(collector.communications)}")
        for comm in collector.communications:
            print(f"  - {comm.channel}: {comm.subject}")
```

## Migration Management

### Creating New Migrations

1. Make changes to models in `src/crm/models.py`
2. Generate migration:
```bash
cd infra/migrations
alembic revision --autogenerate -m "Description of changes"
```

3. Review and edit the generated migration file
4. Apply migration:
```bash
alembic upgrade head
```

### Migration Commands

```bash
# Show current revision
alembic current

# Show migration history
alembic history

# Upgrade to specific revision
alembic upgrade <revision>

# Downgrade to specific revision  
alembic downgrade <revision>

# Show SQL for migration
alembic upgrade head --sql
```

## GDPR Compliance

The CRM system includes GDPR compliance features:

1. **Legal Basis Tracking**: Each collector record includes the legal basis for processing
2. **Consent Management**: Platform preferences track consent scope and dates
3. **Audit Trail**: IP addresses and timestamps for consent actions
4. **Data Portability**: Models support easy export of collector data
5. **Right to Erasure**: Relationships configured for cascading deletes

## Performance Considerations

The database includes indexes on frequently queried fields:
- `communications.collector_id`
- `communications.ts` 
- `communications.status`
- `platform_preferences.collector_id`
- `platform_preferences.channel`
- `lead_scores.collector_id`
- `lead_scores.score`

## Security Notes

1. Always use environment variables for database credentials
2. Use connection pooling for production deployments
3. Regular backups of collector data
4. Monitor database performance and query patterns
5. Consider encryption for sensitive collector information

## Troubleshooting

### Common Issues

1. **Import errors**: Ensure `src` directory is in Python path
2. **Migration conflicts**: Use `alembic merge` for conflicting heads
3. **Connection errors**: Verify PostgreSQL is running and credentials are correct
4. **Performance issues**: Check query patterns and consider adding indexes

### Database Reset

To completely reset the database:

```bash
# Drop all tables
alembic downgrade base

# Re-run migrations
alembic upgrade head

# Re-seed reference data
python scripts/seed_reference_data.py
```

