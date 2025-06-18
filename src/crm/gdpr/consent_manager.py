"""
GDPR Consent Manager

Handles CRUD operations for consent records and implements double opt-in email routine
for GDPR compliance. Ensures proper consent tracking and management.
"""

import hashlib
import json
import logging
import smtplib
import uuid
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from enum import Enum
import sqlite3
import os

# Configure logging to exclude PII
class NoPersonalDataFilter(logging.Filter):
    """Filter to prevent PII from being logged"""
    
    PII_PATTERNS = [
        'email', 'phone', 'address', 'name', 'ssn', 'id_number',
        'birth_date', 'postal_code', 'ip_address'
    ]
    
    def filter(self, record):
        if hasattr(record, 'msg'):
            msg_lower = str(record.msg).lower()
            for pattern in self.PII_PATTERNS:
                if pattern in msg_lower:
                    record.msg = "[PII_FILTERED] " + record.msg
                    break
        return True

# Setup logging with PII filter
logger = logging.getLogger(__name__)
logger.addFilter(NoPersonalDataFilter())


class ConsentType(Enum):
    """Types of consent that can be granted"""
    MARKETING = "marketing"
    ANALYTICS = "analytics" 
    ESSENTIAL = "essential"
    PROFILING = "profiling"
    THIRD_PARTY_SHARING = "third_party_sharing"


class ConsentStatus(Enum):
    """Status of consent"""
    PENDING = "pending"
    GRANTED = "granted"
    WITHDRAWN = "withdrawn"
    EXPIRED = "expired"


@dataclass
class ConsentRecord:
    """Data class for consent records"""
    id: str
    user_id_hash: str  # Hashed user identifier
    consent_type: ConsentType
    status: ConsentStatus
    granted_at: Optional[datetime] = None
    withdrawn_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    purpose: str = ""
    legal_basis: str = ""
    opt_in_method: str = ""
    ip_address_hash: Optional[str] = None
    user_agent_hash: Optional[str] = None
    created_at: datetime = None
    updated_at: datetime = None
    
    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.utcnow()
        if self.updated_at is None:
            self.updated_at = datetime.utcnow()


class ConsentManager:
    """Manages GDPR consent records and double opt-in processes"""
    
    def __init__(self, db_path: str = "data/consent.db", 
                 smtp_config: Optional[Dict[str, Any]] = None):
        """
        Initialize consent manager
        
        Args:
            db_path: Path to SQLite database
            smtp_config: SMTP configuration for sending emails
        """
        self.db_path = db_path
        self.smtp_config = smtp_config or {}
        self._init_database()
        self._pending_confirmations = {}  # Store pending double opt-in tokens
        
    def _init_database(self):
        """Initialize the consent database"""
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS consent_records (
                    id TEXT PRIMARY KEY,
                    user_id_hash TEXT NOT NULL,
                    consent_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    granted_at TEXT,
                    withdrawn_at TEXT,
                    expires_at TEXT,
                    purpose TEXT,
                    legal_basis TEXT,
                    opt_in_method TEXT,
                    ip_address_hash TEXT,
                    user_agent_hash TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_user_consent 
                ON consent_records(user_id_hash, consent_type)
            """)
            
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_status 
                ON consent_records(status)
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS double_optin_tokens (
                    token TEXT PRIMARY KEY,
                    user_email_hash TEXT NOT NULL,
                    consent_data TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL
                )
            """)
    
    def _hash_identifier(self, identifier: str) -> str:
        """Hash personal identifier for privacy"""
        return hashlib.sha256(identifier.encode()).hexdigest()
    
    def create_consent_record(self, user_id: str, consent_type: ConsentType,
                            purpose: str, legal_basis: str = "consent",
                            opt_in_method: str = "web_form",
                            ip_address: Optional[str] = None,
                            user_agent: Optional[str] = None,
                            expires_days: Optional[int] = None) -> ConsentRecord:
        """
        Create a new consent record
        
        Args:
            user_id: User identifier (will be hashed)
            consent_type: Type of consent
            purpose: Purpose of data processing
            legal_basis: Legal basis for processing
            opt_in_method: Method used for opt-in
            ip_address: User's IP address (will be hashed)
            user_agent: User's browser agent (will be hashed)
            expires_days: Days until consent expires
            
        Returns:
            ConsentRecord: Created consent record
        """
        record_id = str(uuid.uuid4())
        user_id_hash = self._hash_identifier(user_id)
        
        expires_at = None
        if expires_days:
            expires_at = datetime.utcnow() + timedelta(days=expires_days)
        
        ip_hash = None
        if ip_address:
            ip_hash = self._hash_identifier(ip_address)
            
        agent_hash = None
        if user_agent:
            agent_hash = self._hash_identifier(user_agent)
        
        record = ConsentRecord(
            id=record_id,
            user_id_hash=user_id_hash,
            consent_type=consent_type,
            status=ConsentStatus.PENDING,
            purpose=purpose,
            legal_basis=legal_basis,
            opt_in_method=opt_in_method,
            ip_address_hash=ip_hash,
            user_agent_hash=agent_hash,
            expires_at=expires_at
        )
        
        self._save_consent_record(record)
        logger.info(f"Created consent record {record_id} for consent type {consent_type.value}")
        
        return record
    
    def _save_consent_record(self, record: ConsentRecord):
        """Save consent record to database"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO consent_records 
                (id, user_id_hash, consent_type, status, granted_at, withdrawn_at, 
                 expires_at, purpose, legal_basis, opt_in_method, ip_address_hash, 
                 user_agent_hash, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                record.id,
                record.user_id_hash,
                record.consent_type.value,
                record.status.value,
                record.granted_at.isoformat() if record.granted_at else None,
                record.withdrawn_at.isoformat() if record.withdrawn_at else None,
                record.expires_at.isoformat() if record.expires_at else None,
                record.purpose,
                record.legal_basis,
                record.opt_in_method,
                record.ip_address_hash,
                record.user_agent_hash,
                record.created_at.isoformat(),
                record.updated_at.isoformat()
            ))
    
    def get_consent_record(self, record_id: str) -> Optional[ConsentRecord]:
        """Get consent record by ID"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM consent_records WHERE id = ?", 
                (record_id,)
            )
            row = cursor.fetchone()
            
            if row:
                return self._row_to_consent_record(row)
            return None
    
    def get_user_consents(self, user_id: str) -> List[ConsentRecord]:
        """Get all consent records for a user"""
        user_id_hash = self._hash_identifier(user_id)
        
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM consent_records WHERE user_id_hash = ? ORDER BY created_at DESC",
                (user_id_hash,)
            )
            rows = cursor.fetchall()
            
            return [self._row_to_consent_record(row) for row in rows]
    
    def _row_to_consent_record(self, row: sqlite3.Row) -> ConsentRecord:
        """Convert database row to ConsentRecord"""
        return ConsentRecord(
            id=row['id'],
            user_id_hash=row['user_id_hash'],
            consent_type=ConsentType(row['consent_type']),
            status=ConsentStatus(row['status']),
            granted_at=datetime.fromisoformat(row['granted_at']) if row['granted_at'] else None,
            withdrawn_at=datetime.fromisoformat(row['withdrawn_at']) if row['withdrawn_at'] else None,
            expires_at=datetime.fromisoformat(row['expires_at']) if row['expires_at'] else None,
            purpose=row['purpose'],
            legal_basis=row['legal_basis'],
            opt_in_method=row['opt_in_method'],
            ip_address_hash=row['ip_address_hash'],
            user_agent_hash=row['user_agent_hash'],
            created_at=datetime.fromisoformat(row['created_at']),
            updated_at=datetime.fromisoformat(row['updated_at'])
        )
    
    def grant_consent(self, record_id: str) -> bool:
        """Grant consent for a pending record"""
        record = self.get_consent_record(record_id)
        if not record or record.status != ConsentStatus.PENDING:
            return False
        
        record.status = ConsentStatus.GRANTED
        record.granted_at = datetime.utcnow()
        record.updated_at = datetime.utcnow()
        
        self._save_consent_record(record)
        logger.info(f"Consent granted for record {record_id}")
        
        return True
    
    def withdraw_consent(self, user_id: str, consent_type: ConsentType) -> bool:
        """Withdraw consent for a specific type"""
        user_consents = self.get_user_consents(user_id)
        
        for record in user_consents:
            if (record.consent_type == consent_type and 
                record.status == ConsentStatus.GRANTED):
                
                record.status = ConsentStatus.WITHDRAWN
                record.withdrawn_at = datetime.utcnow()
                record.updated_at = datetime.utcnow()
                
                self._save_consent_record(record)
                logger.info(f"Consent withdrawn for user consent type {consent_type.value}")
                
                return True
        
        return False
    
    def initiate_double_optin(self, email: str, consent_data: Dict[str, Any]) -> str:
        """
        Initiate double opt-in process
        
        Args:
            email: User's email address
            consent_data: Data about the consent being requested
            
        Returns:
            str: Confirmation token
        """
        token = str(uuid.uuid4())
        email_hash = self._hash_identifier(email)
        
        # Store pending confirmation
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT INTO double_optin_tokens 
                (token, user_email_hash, consent_data, created_at, expires_at)
                VALUES (?, ?, ?, ?, ?)
            """, (
                token,
                email_hash,
                json.dumps(consent_data),
                datetime.utcnow().isoformat(),
                (datetime.utcnow() + timedelta(hours=24)).isoformat()
            ))
        
        # Send confirmation email
        self._send_confirmation_email(email, token)
        
        logger.info(f"Double opt-in initiated for email hash {email_hash[:8]}...")
        
        return token
    
    def _send_confirmation_email(self, email: str, token: str):
        """Send double opt-in confirmation email"""
        if not self.smtp_config:
            logger.warning("SMTP not configured, skipping email send")
            return
        
        try:
            msg = MIMEMultipart()
            msg['From'] = self.smtp_config.get('from_email', 'noreply@example.com')
            msg['To'] = email
            msg['Subject'] = "Please confirm your consent"
            
            # Create confirmation URL (this would be your actual domain)
            confirmation_url = f"https://yourapp.com/consent/confirm?token={token}"
            
            body = f"""
            Please confirm your consent by clicking the link below:
            
            {confirmation_url}
            
            This link will expire in 24 hours.
            
            If you did not request this, please ignore this email.
            """
            
            msg.attach(MIMEText(body, 'plain'))
            
            with smtplib.SMTP(
                self.smtp_config.get('host', 'localhost'),
                self.smtp_config.get('port', 587)
            ) as server:
                if self.smtp_config.get('use_tls', True):
                    server.starttls()
                
                if 'username' in self.smtp_config:
                    server.login(
                        self.smtp_config['username'],
                        self.smtp_config['password']
                    )
                
                server.send_message(msg)
            
            logger.info("Double opt-in confirmation email sent")
            
        except Exception as e:
            logger.error(f"Failed to send confirmation email: {e}")
    
    def confirm_double_optin(self, token: str) -> bool:
        """
        Confirm double opt-in with token
        
        Args:
            token: Confirmation token
            
        Returns:
            bool: True if confirmation successful
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("""
                SELECT * FROM double_optin_tokens 
                WHERE token = ? AND expires_at > ?
            """, (token, datetime.utcnow().isoformat()))
            
            row = cursor.fetchone()
            
            if not row:
                logger.warning("Invalid or expired confirmation token")
                return False
            
            # Parse consent data and create record
            consent_data = json.loads(row['consent_data'])
            
            # Create the actual consent record
            record = self.create_consent_record(**consent_data)
            self.grant_consent(record.id)
            
            # Remove the token
            conn.execute("DELETE FROM double_optin_tokens WHERE token = ?", (token,))
            
            logger.info("Double opt-in confirmed successfully")
            
            return True
    
    def cleanup_expired_tokens(self):
        """Clean up expired double opt-in tokens"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("""
                DELETE FROM double_optin_tokens 
                WHERE expires_at < ?
            """, (datetime.utcnow().isoformat(),))
            
            deleted_count = cursor.rowcount
            logger.info(f"Cleaned up {deleted_count} expired confirmation tokens")
    
    def get_consent_summary(self, user_id: str) -> Dict[str, Any]:
        """Get summary of user's current consents"""
        consents = self.get_user_consents(user_id)
        
        summary = {
            'total_consents': len(consents),
            'active_consents': [],
            'withdrawn_consents': [],
            'expired_consents': []
        }
        
        now = datetime.utcnow()
        
        for consent in consents:
            consent_info = {
                'type': consent.consent_type.value,
                'status': consent.status.value,
                'granted_at': consent.granted_at.isoformat() if consent.granted_at else None,
                'purpose': consent.purpose
            }
            
            if consent.status == ConsentStatus.GRANTED:
                if consent.expires_at and consent.expires_at < now:
                    consent_info['status'] = 'expired'
                    summary['expired_consents'].append(consent_info)
                else:
                    summary['active_consents'].append(consent_info)
            elif consent.status == ConsentStatus.WITHDRAWN:
                summary['withdrawn_consents'].append(consent_info)
        
        return summary


def create_consent_manager(db_path: str = "data/consent.db", 
                          smtp_config: Optional[Dict[str, Any]] = None) -> ConsentManager:
    """Factory function to create ConsentManager instance"""
    return ConsentManager(db_path, smtp_config)


# Example usage
if __name__ == "__main__":
    # Example SMTP configuration
    smtp_config = {
        'host': 'smtp.gmail.com',
        'port': 587,
        'use_tls': True,
        'username': 'your-email@gmail.com',
        'password': 'your-app-password'
    }
    
    # Create consent manager
    manager = create_consent_manager(smtp_config=smtp_config)
    
    # Create a consent record
    record = manager.create_consent_record(
        user_id="user123@example.com",
        consent_type=ConsentType.MARKETING,
        purpose="Send marketing emails about coin collecting deals",
        opt_in_method="website_form"
    )
    
    print(f"Created consent record: {record.id}")
    
    # Grant consent
    manager.grant_consent(record.id)
    
    # Get user consent summary
    summary = manager.get_consent_summary("user123@example.com")
    print(f"Consent summary: {summary}")

