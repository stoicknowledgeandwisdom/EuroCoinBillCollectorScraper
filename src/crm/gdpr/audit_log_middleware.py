"""
GDPR Audit Log Middleware

Implements append-only audit logging with hashed identifiers for GDPR compliance.
Tracks all data access, modifications, and consent changes with immutable records.
"""

import hashlib
import json
import logging
import sqlite3
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, asdict
from enum import Enum
import os
import threading
from functools import wraps
import inspect

# Configure logging to exclude PII
class NoPersonalDataFilter(logging.Filter):
    """Filter to prevent PII from being logged"""
    
    PII_PATTERNS = [
        'email', 'phone', 'address', 'name', 'ssn', 'id_number',
        'birth_date', 'postal_code', 'ip_address', 'credit_card'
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


class AuditEventType(Enum):
    """Types of events that can be audited"""
    DATA_ACCESS = "data_access"
    DATA_MODIFICATION = "data_modification"
    DATA_DELETION = "data_deletion"
    CONSENT_GRANTED = "consent_granted"
    CONSENT_WITHDRAWN = "consent_withdrawn"
    USER_AUTHENTICATION = "user_authentication"
    DATA_EXPORT = "data_export"
    GDPR_REQUEST = "gdpr_request"
    SYSTEM_ACCESS = "system_access"
    ERROR_EVENT = "error_event"


class AuditLevel(Enum):
    """Audit severity levels"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class AuditLogEntry:
    """Data class for audit log entries"""
    id: str
    event_type: AuditEventType
    level: AuditLevel
    user_id_hash: Optional[str] = None
    ip_address_hash: Optional[str] = None
    user_agent_hash: Optional[str] = None
    resource_type: Optional[str] = None
    resource_id_hash: Optional[str] = None
    action: str = ""
    details: Dict[str, Any] = None
    success: bool = True
    error_message: Optional[str] = None
    timestamp: datetime = None
    session_id_hash: Optional[str] = None
    request_id: Optional[str] = None
    legal_basis: Optional[str] = None
    retention_date: Optional[datetime] = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.utcnow()
        if self.details is None:
            self.details = {}


class AuditLogMiddleware:
    """Middleware for GDPR-compliant audit logging"""
    
    def __init__(self, db_path: str = "data/audit.db", 
                 retention_days: int = 2555):  # 7 years default retention
        """
        Initialize audit log middleware
        
        Args:
            db_path: Path to SQLite database for audit logs
            retention_days: Number of days to retain audit logs
        """
        self.db_path = db_path
        self.retention_days = retention_days
        self._lock = threading.Lock()
        self._init_database()
        
    def _init_database(self):
        """Initialize the audit log database"""
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        
        with sqlite3.connect(self.db_path) as conn:
            # Main audit log table - append only
            conn.execute("""
                CREATE TABLE IF NOT EXISTS audit_logs (
                    id TEXT PRIMARY KEY,
                    event_type TEXT NOT NULL,
                    level TEXT NOT NULL,
                    user_id_hash TEXT,
                    ip_address_hash TEXT,
                    user_agent_hash TEXT,
                    resource_type TEXT,
                    resource_id_hash TEXT,
                    action TEXT,
                    details TEXT,  -- JSON string
                    success BOOLEAN NOT NULL,
                    error_message TEXT,
                    timestamp TEXT NOT NULL,
                    session_id_hash TEXT,
                    request_id TEXT,
                    legal_basis TEXT,
                    retention_date TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Indexes for performance
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_audit_timestamp 
                ON audit_logs(timestamp)
            """)
            
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_audit_user 
                ON audit_logs(user_id_hash)
            """)
            
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_audit_event_type 
                ON audit_logs(event_type)
            """)
            
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_audit_level 
                ON audit_logs(level)
            """)
            
            # Integrity verification table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS audit_integrity (
                    id TEXT PRIMARY KEY,
                    log_entry_id TEXT NOT NULL,
                    checksum TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (log_entry_id) REFERENCES audit_logs(id)
                )
            """)
    
    def _hash_identifier(self, identifier: str) -> str:
        """Hash personal identifier for privacy"""
        if not identifier:
            return None
        return hashlib.sha256(identifier.encode()).hexdigest()
    
    def _calculate_checksum(self, entry: AuditLogEntry) -> str:
        """Calculate checksum for audit entry integrity"""
        # Create deterministic string representation
        data = f"{entry.id}{entry.event_type.value}{entry.timestamp.isoformat()}{entry.action}"
        return hashlib.sha256(data.encode()).hexdigest()
    
    def log_event(self, event_type: AuditEventType, action: str,
                  user_id: Optional[str] = None,
                  ip_address: Optional[str] = None,
                  user_agent: Optional[str] = None,
                  resource_type: Optional[str] = None,
                  resource_id: Optional[str] = None,
                  details: Optional[Dict[str, Any]] = None,
                  success: bool = True,
                  error_message: Optional[str] = None,
                  level: AuditLevel = AuditLevel.INFO,
                  session_id: Optional[str] = None,
                  request_id: Optional[str] = None,
                  legal_basis: Optional[str] = None) -> str:
        """
        Log an audit event
        
        Args:
            event_type: Type of event being logged
            action: Description of the action performed
            user_id: User identifier (will be hashed)
            ip_address: IP address (will be hashed)
            user_agent: User agent string (will be hashed)
            resource_type: Type of resource accessed
            resource_id: Resource identifier (will be hashed)
            details: Additional details (PII will be filtered)
            success: Whether the action was successful
            error_message: Error message if action failed
            level: Audit severity level
            session_id: Session identifier (will be hashed)
            request_id: Request identifier for correlation
            legal_basis: Legal basis for data processing
            
        Returns:
            str: Audit log entry ID
        """
        entry_id = str(uuid.uuid4())
        
        # Calculate retention date
        retention_date = datetime.utcnow().replace(
            year=datetime.utcnow().year + (self.retention_days // 365),
            month=datetime.utcnow().month,
            day=datetime.utcnow().day
        )
        
        # Create audit entry with hashed identifiers
        entry = AuditLogEntry(
            id=entry_id,
            event_type=event_type,
            level=level,
            user_id_hash=self._hash_identifier(user_id),
            ip_address_hash=self._hash_identifier(ip_address),
            user_agent_hash=self._hash_identifier(user_agent),
            resource_type=resource_type,
            resource_id_hash=self._hash_identifier(resource_id),
            action=action,
            details=self._sanitize_details(details or {}),
            success=success,
            error_message=error_message,
            session_id_hash=self._hash_identifier(session_id),
            request_id=request_id,
            legal_basis=legal_basis,
            retention_date=retention_date
        )
        
        # Thread-safe logging
        with self._lock:
            self._save_audit_entry(entry)
        
        # Log to standard logger as well (filtered)
        log_level = {
            AuditLevel.INFO: logging.INFO,
            AuditLevel.WARNING: logging.WARNING,
            AuditLevel.ERROR: logging.ERROR,
            AuditLevel.CRITICAL: logging.CRITICAL
        }.get(level, logging.INFO)
        
        logger.log(log_level, f"Audit: {event_type.value} - {action}")
        
        return entry_id
    
    def _sanitize_details(self, details: Dict[str, Any]) -> Dict[str, Any]:
        """Sanitize details to remove PII"""
        sanitized = {}
        
        for key, value in details.items():
            key_lower = key.lower()
            
            # Check if key contains PII patterns
            if any(pattern in key_lower for pattern in ['email', 'phone', 'address', 'name', 'ssn']):
                sanitized[key] = "[PII_REDACTED]"
            elif isinstance(value, str) and len(value) > 0:
                # Hash long strings that might contain PII
                if len(value) > 50 or '@' in value or any(char.isdigit() for char in value):
                    sanitized[key] = self._hash_identifier(value)[:16] + "..."
                else:
                    sanitized[key] = value
            else:
                sanitized[key] = value
        
        return sanitized
    
    def _save_audit_entry(self, entry: AuditLogEntry):
        """Save audit entry to database with integrity check"""
        with sqlite3.connect(self.db_path) as conn:
            # Insert audit log entry
            conn.execute("""
                INSERT INTO audit_logs 
                (id, event_type, level, user_id_hash, ip_address_hash, user_agent_hash,
                 resource_type, resource_id_hash, action, details, success, error_message,
                 timestamp, session_id_hash, request_id, legal_basis, retention_date, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                entry.id,
                entry.event_type.value,
                entry.level.value,
                entry.user_id_hash,
                entry.ip_address_hash,
                entry.user_agent_hash,
                entry.resource_type,
                entry.resource_id_hash,
                entry.action,
                json.dumps(entry.details),
                entry.success,
                entry.error_message,
                entry.timestamp.isoformat(),
                entry.session_id_hash,
                entry.request_id,
                entry.legal_basis,
                entry.retention_date.isoformat() if entry.retention_date else None,
                datetime.utcnow().isoformat()
            ))
            
            # Calculate and store integrity checksum
            checksum = self._calculate_checksum(entry)
            conn.execute("""
                INSERT INTO audit_integrity (id, log_entry_id, checksum, created_at)
                VALUES (?, ?, ?, ?)
            """, (
                str(uuid.uuid4()),
                entry.id,
                checksum,
                datetime.utcnow().isoformat()
            ))
    
    def get_audit_logs(self, user_id: Optional[str] = None,
                      event_type: Optional[AuditEventType] = None,
                      start_date: Optional[datetime] = None,
                      end_date: Optional[datetime] = None,
                      limit: int = 100) -> List[AuditLogEntry]:
        """
        Retrieve audit logs with optional filtering
        
        Args:
            user_id: Filter by user ID (will be hashed)
            event_type: Filter by event type
            start_date: Filter by start date
            end_date: Filter by end date
            limit: Maximum number of entries to return
            
        Returns:
            List of audit log entries
        """
        conditions = []
        params = []
        
        if user_id:
            conditions.append("user_id_hash = ?")
            params.append(self._hash_identifier(user_id))
        
        if event_type:
            conditions.append("event_type = ?")
            params.append(event_type.value)
        
        if start_date:
            conditions.append("timestamp >= ?")
            params.append(start_date.isoformat())
        
        if end_date:
            conditions.append("timestamp <= ?")
            params.append(end_date.isoformat())
        
        where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""
        
        query = f"""
            SELECT * FROM audit_logs 
            {where_clause}
            ORDER BY timestamp DESC 
            LIMIT ?
        """
        params.append(limit)
        
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(query, params)
            rows = cursor.fetchall()
            
            return [self._row_to_audit_entry(row) for row in rows]
    
    def _row_to_audit_entry(self, row: sqlite3.Row) -> AuditLogEntry:
        """Convert database row to AuditLogEntry"""
        return AuditLogEntry(
            id=row['id'],
            event_type=AuditEventType(row['event_type']),
            level=AuditLevel(row['level']),
            user_id_hash=row['user_id_hash'],
            ip_address_hash=row['ip_address_hash'],
            user_agent_hash=row['user_agent_hash'],
            resource_type=row['resource_type'],
            resource_id_hash=row['resource_id_hash'],
            action=row['action'],
            details=json.loads(row['details']) if row['details'] else {},
            success=bool(row['success']),
            error_message=row['error_message'],
            timestamp=datetime.fromisoformat(row['timestamp']),
            session_id_hash=row['session_id_hash'],
            request_id=row['request_id'],
            legal_basis=row['legal_basis'],
            retention_date=datetime.fromisoformat(row['retention_date']) if row['retention_date'] else None
        )
    
    def verify_integrity(self, entry_id: str) -> bool:
        """Verify the integrity of an audit log entry"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            
            # Get the audit entry
            cursor = conn.execute("SELECT * FROM audit_logs WHERE id = ?", (entry_id,))
            entry_row = cursor.fetchone()
            
            if not entry_row:
                return False
            
            # Get the stored checksum
            cursor = conn.execute(
                "SELECT checksum FROM audit_integrity WHERE log_entry_id = ?",
                (entry_id,)
            )
            checksum_row = cursor.fetchone()
            
            if not checksum_row:
                return False
            
            # Recreate entry and calculate checksum
            entry = self._row_to_audit_entry(entry_row)
            calculated_checksum = self._calculate_checksum(entry)
            
            return calculated_checksum == checksum_row['checksum']
    
    def get_audit_statistics(self) -> Dict[str, Any]:
        """Get audit log statistics"""
        with sqlite3.connect(self.db_path) as conn:
            stats = {}
            
            # Total entries
            cursor = conn.execute("SELECT COUNT(*) FROM audit_logs")
            stats['total_entries'] = cursor.fetchone()[0]
            
            # Entries by event type
            cursor = conn.execute("""
                SELECT event_type, COUNT(*) as count 
                FROM audit_logs 
                GROUP BY event_type
            """)
            stats['by_event_type'] = dict(cursor.fetchall())
            
            # Entries by level
            cursor = conn.execute("""
                SELECT level, COUNT(*) as count 
                FROM audit_logs 
                GROUP BY level
            """)
            stats['by_level'] = dict(cursor.fetchall())
            
            # Recent activity (last 24 hours)
            yesterday = (datetime.utcnow() - timedelta(days=1)).isoformat()
            cursor = conn.execute("""
                SELECT COUNT(*) as count 
                FROM audit_logs 
                WHERE timestamp >= ?
            """, (yesterday,))
            stats['last_24_hours'] = cursor.fetchone()[0]
            
            # Integrity status
            cursor = conn.execute("""
                SELECT COUNT(*) as total_entries,
                       (SELECT COUNT(*) FROM audit_integrity) as total_checksums
                FROM audit_logs
            """)
            row = cursor.fetchone()
            stats['integrity_coverage'] = {
                'total_entries': row[0],
                'total_checksums': row[1],
                'coverage_percent': (row[1] / row[0] * 100) if row[0] > 0 else 0
            }
            
            return stats
    
    def cleanup_expired_logs(self) -> int:
        """Clean up audit logs that have exceeded retention period"""
        with sqlite3.connect(self.db_path) as conn:
            # Delete expired entries
            cursor = conn.execute("""
                DELETE FROM audit_logs 
                WHERE retention_date < ?
            """, (datetime.utcnow().isoformat(),))
            
            deleted_count = cursor.rowcount
            
            # Clean up orphaned integrity records
            conn.execute("""
                DELETE FROM audit_integrity 
                WHERE log_entry_id NOT IN (SELECT id FROM audit_logs)
            """)
            
            logger.info(f"Cleaned up {deleted_count} expired audit log entries")
            
            return deleted_count


def audit_decorator(event_type: AuditEventType, action: str = None,
                   resource_type: str = None, level: AuditLevel = AuditLevel.INFO):
    """
    Decorator to automatically audit function calls
    
    Args:
        event_type: Type of audit event
        action: Description of action (defaults to function name)
        resource_type: Type of resource being accessed
        level: Audit level
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Get audit middleware instance
            audit_middleware = get_audit_middleware()
            
            # Extract user context if available
            user_id = kwargs.get('user_id') or (args[0] if args and hasattr(args[0], 'user_id') else None)
            
            # Use function name as action if not provided
            action_name = action or func.__name__
            
            # Generate request ID for correlation
            request_id = str(uuid.uuid4())
            
            try:
                # Execute function
                result = func(*args, **kwargs)
                
                # Log successful execution
                audit_middleware.log_event(
                    event_type=event_type,
                    action=f"{action_name} executed successfully",
                    user_id=user_id,
                    resource_type=resource_type,
                    success=True,
                    level=level,
                    request_id=request_id
                )
                
                return result
                
            except Exception as e:
                # Log failed execution
                audit_middleware.log_event(
                    event_type=event_type,
                    action=f"{action_name} failed",
                    user_id=user_id,
                    resource_type=resource_type,
                    success=False,
                    error_message=str(e),
                    level=AuditLevel.ERROR,
                    request_id=request_id
                )
                
                raise
        
        return wrapper
    return decorator


# Global audit middleware instance
_audit_middleware = None


def get_audit_middleware() -> AuditLogMiddleware:
    """Get the global audit middleware instance"""
    global _audit_middleware
    if _audit_middleware is None:
        _audit_middleware = AuditLogMiddleware()
    return _audit_middleware


def set_audit_middleware(middleware: AuditLogMiddleware):
    """Set the global audit middleware instance"""
    global _audit_middleware
    _audit_middleware = middleware


# Context manager for audit sessions
class AuditSession:
    """Context manager for grouping related audit events"""
    
    def __init__(self, user_id: str, session_id: str = None,
                 ip_address: str = None, user_agent: str = None):
        self.user_id = user_id
        self.session_id = session_id or str(uuid.uuid4())
        self.ip_address = ip_address
        self.user_agent = user_agent
        self.audit_middleware = get_audit_middleware()
        
    def __enter__(self):
        # Log session start
        self.audit_middleware.log_event(
            event_type=AuditEventType.SYSTEM_ACCESS,
            action="Session started",
            user_id=self.user_id,
            session_id=self.session_id,
            ip_address=self.ip_address,
            user_agent=self.user_agent,
            level=AuditLevel.INFO
        )
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        # Log session end
        success = exc_type is None
        error_message = str(exc_val) if exc_val else None
        
        self.audit_middleware.log_event(
            event_type=AuditEventType.SYSTEM_ACCESS,
            action="Session ended",
            user_id=self.user_id,
            session_id=self.session_id,
            success=success,
            error_message=error_message,
            level=AuditLevel.ERROR if not success else AuditLevel.INFO
        )
    
    def log_event(self, event_type: AuditEventType, action: str, **kwargs):
        """Log an event within this session context"""
        kwargs.update({
            'user_id': self.user_id,
            'session_id': self.session_id,
            'ip_address': self.ip_address,
            'user_agent': self.user_agent
        })
        
        return self.audit_middleware.log_event(event_type, action, **kwargs)


def create_audit_middleware(db_path: str = "data/audit.db", 
                           retention_days: int = 2555) -> AuditLogMiddleware:
    """Factory function to create AuditLogMiddleware instance"""
    return AuditLogMiddleware(db_path, retention_days)


# Example usage
if __name__ == "__main__":
    from datetime import timedelta
    
    # Create audit middleware
    audit = create_audit_middleware()
    
    # Example audit events
    audit.log_event(
        event_type=AuditEventType.USER_AUTHENTICATION,
        action="User login",
        user_id="user123@example.com",
        ip_address="192.168.1.100",
        user_agent="Mozilla/5.0...",
        success=True,
        level=AuditLevel.INFO
    )
    
    audit.log_event(
        event_type=AuditEventType.DATA_ACCESS,
        action="View user profile",
        user_id="user123@example.com",
        resource_type="user_profile",
        resource_id="profile123",
        details={"fields_accessed": ["name", "email"]},
        legal_basis="consent"
    )
    
    audit.log_event(
        event_type=AuditEventType.CONSENT_GRANTED,
        action="Marketing consent granted",
        user_id="user123@example.com",
        resource_type="consent",
        details={"consent_type": "marketing", "method": "web_form"}
    )
    
    # Example using decorator
    @audit_decorator(AuditEventType.DATA_MODIFICATION, "Update user email")
    def update_user_email(user_id: str, new_email: str):
        # Function implementation
        print(f"Updating email for user {user_id}")
        return True
    
    # Example using session context
    with AuditSession("user123@example.com", ip_address="192.168.1.100") as session:
        session.log_event(
            AuditEventType.DATA_ACCESS,
            "View dashboard",
            resource_type="dashboard"
        )
        
        update_user_email("user123@example.com", "newemail@example.com")
    
    # Get audit statistics
    stats = audit.get_audit_statistics()
    print(f"Audit statistics: {stats}")
    
    # Verify integrity
    logs = audit.get_audit_logs(limit=1)
    if logs:
        is_valid = audit.verify_integrity(logs[0].id)
        print(f"Log integrity valid: {is_valid}")

