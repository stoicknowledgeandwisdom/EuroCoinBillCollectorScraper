# GDPR Compliance Framework

A comprehensive GDPR compliance framework for the Euro Coin & Bill Collector Scraper Platform, implementing all major GDPR requirements including consent management, data erasure, audit logging, data portability, and encryption at rest.

## Features

### 🔐 **Consent Management** (`consent_manager.py`)
- CRUD operations for consent records
- Double opt-in email verification
- Granular consent types (marketing, analytics, essential, profiling, third-party sharing)
- Consent expiration and withdrawal tracking
- Comprehensive audit trail

### 🗑️ **Data Erasure Service** (`erasure_service.py`)
- Right to be Forgotten implementation
- Multiple erasure types: anonymize, delete, pseudonymize
- Data inventory tracking
- Verification tokens for secure erasure
- Cross-database data removal

### 📊 **Audit Log Middleware** (`audit_log_middleware.py`)
- Append-only audit logging
- Hashed personal identifiers
- Comprehensive event tracking
- Integrity verification with checksums
- PII-filtered logging
- Decorator and context manager support

### 📤 **Data Portability** (`data_portability.py`)
- Right to Data Portability implementation
- Multiple export formats: JSON, CSV, XML, ZIP
- Secure download links with expiration
- Cross-database data collection
- GDPR-compliant export metadata

### 🔒 **Data Encryption** (`data_encryption.py`)
- Fernet encryption for data at rest
- Doppler key management integration
- Automatic field-level encryption
- Key rotation and caching
- Encrypted SQLite storage wrapper

## Installation

1. Install required dependencies:
```bash
pip install -r requirements_gdpr.txt
```

2. Set up Doppler token (optional, for encryption key management):
```bash
export DOPPLER_TOKEN="your-doppler-token"
```

## Quick Start

### Basic Usage

```python
from src.crm.gdpr import quick_setup, ConsentType, ErasureType, ExportFormat

# Initialize GDPR compliance framework
gdpr = quick_setup(doppler_token="your-doppler-token")  # Token optional

# Record user consent
consent_ids = gdpr.record_consent(
    user_id="user@example.com",
    user_email="user@example.com", 
    consent_types=[ConsentType.MARKETING, ConsentType.ANALYTICS],
    purpose="Provide personalized coin collecting recommendations"
)

# Process erasure request
erasure_id = gdpr.process_erasure_request(
    user_id="user@example.com",
    user_email="user@example.com",
    erasure_type="anonymize"
)

# Export user data
export_id = gdpr.export_user_data(
    user_id="user@example.com",
    user_email="user@example.com",
    export_format="json"
)

# Check compliance status
status = gdpr.get_compliance_status("user@example.com")
print(status)
```

### Individual Service Usage

```python
from src.crm.gdpr import (
    create_consent_manager,
    create_erasure_service,
    create_audit_middleware,
    create_data_portability_service,
    create_encryption_service
)

# Consent management
consent_manager = create_consent_manager()
record = consent_manager.create_consent_record(
    user_id="user@example.com",
    consent_type=ConsentType.MARKETING,
    purpose="Send newsletter"
)

# Data encryption
encryption = create_encryption_service()
encrypted_data = encryption.encrypt_string("sensitive data")
decrypted_data = encryption.decrypt_string(encrypted_data)

# Audit logging with decorator
from src.crm.gdpr import audit_decorator, AuditEventType

@audit_decorator(AuditEventType.DATA_ACCESS, "View user profile")
def get_user_profile(user_id):
    # Your function logic here
    return {"profile": "data"}
```

## Architecture

### PII Protection
All modules implement strict PII protection:
- **NoPersonalDataFilter**: Automatically filters PII from logs
- **Hashed Identifiers**: All user identifiers are hashed before storage
- **Encrypted Storage**: Sensitive data encrypted at rest using Fernet

### Data Flow
```
User Request → Consent Check → Audit Log → Process Data → Encrypt Storage
              ↓
         Compliance Check ← Retention Policy ← Access Control
```

### Database Structure
- **consent.db**: Consent records and double opt-in tokens
- **erasure.db**: Erasure requests and data inventory
- **audit.db**: Audit logs with integrity checks
- **portability.db**: Export requests and metadata
- **encrypted_*.db**: Application data with field-level encryption

## Configuration

### GDPR Configuration
```python
from src.crm.gdpr import GDPR_CONFIG

# Default retention periods (in days)
GDPR_CONFIG = {
    'default_retention_days': 2555,  # 7 years
    'audit_retention_days': 2555,    # 7 years  
    'export_retention_days': 7,      # 1 week
    'consent_expiry_days': 730,      # 2 years
    'encryption_key_rotation_days': 365  # 1 year
}
```

### Logging Setup
```python
from src.crm.gdpr import setup_gdpr_logging

# Set up PII-filtered logging across all modules
audit_middleware = setup_gdpr_logging()
```

## API Reference

### ConsentManager
- `create_consent_record()` - Create new consent record
- `grant_consent()` - Grant pending consent
- `withdraw_consent()` - Withdraw granted consent
- `initiate_double_optin()` - Start double opt-in process
- `get_consent_summary()` - Get user consent overview

### ErasureService
- `create_erasure_request()` - Create erasure request
- `verify_erasure_request()` - Verify with token
- `process_erasure_request()` - Execute erasure
- `get_user_data_inventory()` - Get data inventory

### AuditLogMiddleware
- `log_event()` - Log audit event
- `get_audit_logs()` - Retrieve audit logs
- `verify_integrity()` - Verify log integrity
- `cleanup_expired_logs()` - Clean up old logs

### DataPortabilityService
- `create_export_request()` - Create export request
- `verify_export_request()` - Verify with token
- `process_export_request()` - Generate export
- `get_export_file()` - Download export file

### DataEncryption
- `encrypt_string()` / `decrypt_string()` - String encryption
- `encrypt_dict()` / `decrypt_dict()` - Dictionary encryption
- `encrypt_data()` / `decrypt_data()` - Raw data encryption

## Compliance Features

### GDPR Articles Covered
- **Article 6**: Lawful basis for processing
- **Article 7**: Conditions for consent
- **Article 13-14**: Information to be provided
- **Article 15**: Right of access
- **Article 16**: Right to rectification
- **Article 17**: Right to erasure (Right to be Forgotten)
- **Article 18**: Right to restriction of processing
- **Article 20**: Right to data portability
- **Article 21**: Right to object
- **Article 25**: Data protection by design and by default
- **Article 32**: Security of processing
- **Article 35**: Data protection impact assessment

### Security Measures
- ✅ Encryption at rest (Fernet)
- ✅ Hashed personal identifiers
- ✅ Secure key management (Doppler)
- ✅ Audit trail integrity
- ✅ PII logging protection
- ✅ Access control implementation
- ✅ Data retention policies
- ✅ Secure data deletion

## Testing

Run the PII logging compliance tests:
```bash
python -m pytest tests/test_pii_logging_compliance.py -v
```

### Test Coverage
- PII filter functionality
- Consent management compliance
- Erasure service compliance  
- Audit middleware compliance
- Data portability compliance
- Error logging compliance
- Integration tests

## Documentation

- **Privacy Policy**: `docs/privacy_policy.md`
- **DPIA**: `docs/dpia.txt` (Data Protection Impact Assessment)
- **Risk Register**: `docs/risk_register.xlsx`

## Legal Considerations

### Data Processing Legal Bases
1. **Consent**: Marketing, optional features
2. **Contract**: Core service delivery
3. **Legitimate Interest**: Security, fraud prevention
4. **Legal Obligation**: Compliance requirements

### Retention Periods
- **User Data**: Until account deletion + 30 days
- **Audit Logs**: 7 years (legal compliance)
- **Transaction Records**: 7 years (accounting)
- **Export Files**: 7 days (security)

## Deployment

### Production Checklist
- [ ] Configure Doppler token
- [ ] Set up log rotation
- [ ] Configure SMTP for double opt-in
- [ ] Set retention policies
- [ ] Enable audit logging
- [ ] Test PII filtering
- [ ] Verify encryption
- [ ] Review privacy policy
- [ ] Complete DPIA
- [ ] Train staff on GDPR procedures

### Environment Variables
```bash
DOPPLER_TOKEN=your-doppler-token
GDPR_ENVIRONMENT=production
GDPR_LOG_LEVEL=INFO
GDPR_RETENTION_DAYS=2555
```

## Support

For questions about GDPR compliance or this framework:
- **Technical Issues**: Create GitHub issue
- **Privacy Questions**: Contact Data Protection Officer
- **Legal Questions**: Contact Legal Team

## License

This GDPR compliance framework is part of the Euro Coin & Bill Collector Scraper Platform and follows the same licensing terms.

---

**⚠️ Important**: This framework provides tools for GDPR compliance but does not guarantee compliance. Organizations must conduct their own legal review and ensure proper implementation according to their specific requirements and jurisdiction.

