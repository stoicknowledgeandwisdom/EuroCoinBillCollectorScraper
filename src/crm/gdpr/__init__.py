"""
GDPR Compliance Framework

This module provides comprehensive GDPR compliance functionality including:
- Consent management with double opt-in
- Data erasure service (Right to be Forgotten)
- Audit logging with PII protection
- Data portability (Right to Data Portability)
- Encryption at rest with Doppler key management

All modules implement strict PII protection in logging and follow GDPR best practices.
"""

from .consent_manager import (
    ConsentManager,
    ConsentType,
    ConsentStatus,
    ConsentRecord,
    create_consent_manager
)

from .erasure_service import (
    ErasureService,
    ErasureType,
    ErasureStatus,
    ErasureRequest,
    AnonymizationRule,
    create_erasure_service
)

from .audit_log_middleware import (
    AuditLogMiddleware,
    AuditEventType,
    AuditLevel,
    AuditLogEntry,
    AuditSession,
    audit_decorator,
    create_audit_middleware,
    get_audit_middleware,
    set_audit_middleware
)

from .data_portability import (
    DataPortabilityService,
    ExportFormat,
    ExportStatus,
    ExportRequest,
    create_data_portability_service
)

from .data_encryption import (
    DataEncryption,
    DopplerKeyManager,
    EncryptedData,
    EncryptionKey,
    EncryptedSQLiteStorage,
    create_encryption_service
)

# Version information
__version__ = "1.0.0"
__author__ = "Euro Coin & Bill Collector Scraper Platform"
__description__ = "GDPR Compliance Framework"

# Export main classes for easy importing
__all__ = [
    # Consent Management
    'ConsentManager',
    'ConsentType',
    'ConsentStatus', 
    'ConsentRecord',
    'create_consent_manager',
    
    # Data Erasure
    'ErasureService',
    'ErasureType',
    'ErasureStatus',
    'ErasureRequest',
    'AnonymizationRule',
    'create_erasure_service',
    
    # Audit Logging
    'AuditLogMiddleware',
    'AuditEventType',
    'AuditLevel',
    'AuditLogEntry',
    'AuditSession',
    'audit_decorator',
    'create_audit_middleware',
    'get_audit_middleware',
    'set_audit_middleware',
    
    # Data Portability
    'DataPortabilityService',
    'ExportFormat',
    'ExportStatus',
    'ExportRequest',
    'create_data_portability_service',
    
    # Data Encryption
    'DataEncryption',
    'DopplerKeyManager',
    'EncryptedData',
    'EncryptionKey',
    'EncryptedSQLiteStorage',
    'create_encryption_service',
]


def get_gdpr_services(doppler_token=None):
    """
    Convenience function to get all GDPR services configured together
    
    Args:
        doppler_token: Optional Doppler token for encryption key management
        
    Returns:
        dict: Dictionary containing all GDPR service instances
    """
    return {
        'consent_manager': create_consent_manager(),
        'erasure_service': create_erasure_service(),
        'audit_middleware': create_audit_middleware(),
        'data_portability': create_data_portability_service(),
        'encryption_service': create_encryption_service(doppler_token)
    }


def setup_gdpr_logging():
    """
    Set up GDPR-compliant logging across all modules
    """
    import logging
    from .consent_manager import NoPersonalDataFilter
    
    # Get root logger
    root_logger = logging.getLogger()
    
    # Add PII filter to all handlers
    pii_filter = NoPersonalDataFilter()
    for handler in root_logger.handlers:
        handler.addFilter(pii_filter)
    
    # Set up audit middleware as global instance
    audit_middleware = create_audit_middleware()
    set_audit_middleware(audit_middleware)
    
    return audit_middleware


# Module-level configuration
GDPR_CONFIG = {
    'default_retention_days': 2555,  # 7 years
    'audit_retention_days': 2555,   # 7 years
    'export_retention_days': 7,     # 1 week
    'consent_expiry_days': 730,     # 2 years
    'encryption_key_rotation_days': 365  # 1 year
}


class GDPRCompliance:
    """
    Main GDPR compliance orchestrator class
    
    Provides high-level interface for GDPR operations
    """
    
    def __init__(self, doppler_token=None):
        """
        Initialize GDPR compliance framework
        
        Args:
            doppler_token: Optional Doppler token for encryption
        """
        self.services = get_gdpr_services(doppler_token)
        self.audit = setup_gdpr_logging()
        
    def record_consent(self, user_id, user_email, consent_types, purpose):
        """
        Record user consent with full audit trail
        
        Args:
            user_id: User identifier
            user_email: User email address
            consent_types: List of consent types
            purpose: Purpose of data processing
            
        Returns:
            List of consent record IDs
        """
        consent_ids = []
        
        for consent_type in consent_types:
            # Create consent record
            record = self.services['consent_manager'].create_consent_record(
                user_id=user_id,
                consent_type=consent_type,
                purpose=purpose
            )
            
            # Audit the consent
            self.audit.log_event(
                event_type=AuditEventType.CONSENT_GRANTED,
                action=f"Consent recorded for {consent_type.value}",
                user_id=user_id,
                resource_type="consent",
                resource_id=record.id,
                legal_basis="consent"
            )
            
            consent_ids.append(record.id)
        
        return consent_ids
    
    def process_erasure_request(self, user_id, user_email, erasure_type="anonymize"):
        """
        Process right to be forgotten request
        
        Args:
            user_id: User identifier
            user_email: User email address
            erasure_type: Type of erasure (anonymize, delete, pseudonymize)
            
        Returns:
            Erasure request ID
        """
        # Create erasure request
        request = self.services['erasure_service'].create_erasure_request(
            user_id=user_id,
            user_email=user_email,
            erasure_type=ErasureType(erasure_type),
            reason="User requested data deletion"
        )
        
        # Audit the request
        self.audit.log_event(
            event_type=AuditEventType.GDPR_REQUEST,
            action="Data erasure request created",
            user_id=user_id,
            resource_type="erasure_request",
            resource_id=request.id,
            legal_basis="user_request"
        )
        
        return request.id
    
    def export_user_data(self, user_id, user_email, export_format="json"):
        """
        Export user data for portability
        
        Args:
            user_id: User identifier
            user_email: User email address
            export_format: Export format (json, csv, xml, zip)
            
        Returns:
            Export request ID
        """
        # Create export request
        request = self.services['data_portability'].create_export_request(
            user_id=user_id,
            user_email=user_email,
            export_format=ExportFormat(export_format)
        )
        
        # Audit the request
        self.audit.log_event(
            event_type=AuditEventType.DATA_EXPORT,
            action="Data export request created",
            user_id=user_id,
            resource_type="export_request",
            resource_id=request.id,
            legal_basis="user_request"
        )
        
        return request.id
    
    def get_compliance_status(self, user_id):
        """
        Get comprehensive compliance status for a user
        
        Args:
            user_id: User identifier
            
        Returns:
            Dictionary with compliance status
        """
        status = {
            'user_id_hash': self.services['encryption_service']._hash_identifier(user_id),
            'consents': self.services['consent_manager'].get_consent_summary(user_id),
            'erasure_requests': len(self.services['erasure_service'].get_erasure_requests_by_user(user_id)),
            'export_requests': len(self.services['data_portability'].get_user_export_requests(user_id)),
            'data_inventory': self.services['erasure_service'].get_user_data_inventory(user_id)
        }
        
        # Audit the status check
        self.audit.log_event(
            event_type=AuditEventType.DATA_ACCESS,
            action="Compliance status checked",
            user_id=user_id,
            resource_type="compliance_status",
            legal_basis="legitimate_interest"
        )
        
        return status


# Quick setup function for new projects
def quick_setup(doppler_token=None):
    """
    Quick setup function for GDPR compliance
    
    Args:
        doppler_token: Optional Doppler token
        
    Returns:
        GDPRCompliance instance
    """
    return GDPRCompliance(doppler_token)

