"""
GDPR Erasure Service

Handles the "Right to be Forgotten" requests by anonymizing or deleting
personal identifiable information (PII) on user request in compliance with GDPR.
"""

import hashlib
import json
import logging
import sqlite3
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
import os
import re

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


class ErasureType(Enum):
    """Types of erasure that can be performed"""
    ANONYMIZE = "anonymize"
    DELETE = "delete"
    PSEUDONYMIZE = "pseudonymize"


class ErasureStatus(Enum):
    """Status of erasure request"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class ErasureRequest:
    """Data class for erasure requests"""
    id: str
    user_id_hash: str
    user_email_hash: str
    erasure_type: ErasureType
    status: ErasureStatus
    reason: str = ""
    requested_at: datetime = None
    completed_at: Optional[datetime] = None
    affected_records: int = 0
    verification_token: Optional[str] = None
    created_at: datetime = None
    updated_at: datetime = None
    
    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.utcnow()
        if self.updated_at is None:
            self.updated_at = datetime.utcnow()
        if self.requested_at is None:
            self.requested_at = datetime.utcnow()


@dataclass
class AnonymizationRule:
    """Rule for anonymizing specific data types"""
    field_name: str
    table_name: str
    anonymization_method: str  # 'hash', 'replace', 'delete', 'pseudonymize'
    replacement_value: Optional[str] = None
    preserve_format: bool = False


class ErasureService:
    """Service for handling GDPR erasure requests"""
    
    def __init__(self, db_path: str = "data/erasure.db"):
        """
        Initialize erasure service
        
        Args:
            db_path: Path to SQLite database for tracking erasure requests
        """
        self.db_path = db_path
        self._init_database()
        self._init_anonymization_rules()
        
    def _init_database(self):
        """Initialize the erasure tracking database"""
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS erasure_requests (
                    id TEXT PRIMARY KEY,
                    user_id_hash TEXT NOT NULL,
                    user_email_hash TEXT NOT NULL,
                    erasure_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    reason TEXT,
                    requested_at TEXT NOT NULL,
                    completed_at TEXT,
                    affected_records INTEGER DEFAULT 0,
                    verification_token TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_user_erasure 
                ON erasure_requests(user_id_hash)
            """)
            
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_status 
                ON erasure_requests(status)
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS data_inventory (
                    id TEXT PRIMARY KEY,
                    table_name TEXT NOT NULL,
                    column_name TEXT NOT NULL,
                    data_type TEXT NOT NULL,
                    contains_pii BOOLEAN NOT NULL,
                    retention_period_days INTEGER,
                    anonymization_method TEXT,
                    created_at TEXT NOT NULL
                )
            """)
    
    def _init_anonymization_rules(self):
        """Initialize default anonymization rules"""
        self.anonymization_rules = [
            AnonymizationRule("email", "users", "hash"),
            AnonymizationRule("phone", "users", "replace", "XXXXX"),
            AnonymizationRule("address", "users", "replace", "REDACTED"),
            AnonymizationRule("name", "users", "replace", "Anonymous User"),
            AnonymizationRule("ip_address", "user_sessions", "hash"),
            AnonymizationRule("credit_card", "payments", "replace", "XXXX-XXXX-XXXX-XXXX"),
            AnonymizationRule("ssn", "users", "replace", "XXX-XX-XXXX"),
            AnonymizationRule("birth_date", "users", "replace", "1900-01-01"),
            AnonymizationRule("postal_code", "addresses", "pseudonymize"),
        ]
    
    def _hash_identifier(self, identifier: str) -> str:
        """Hash personal identifier for privacy"""
        return hashlib.sha256(identifier.encode()).hexdigest()
    
    def register_data_inventory(self, table_name: str, column_name: str, 
                              data_type: str, contains_pii: bool,
                              retention_period_days: Optional[int] = None,
                              anonymization_method: Optional[str] = None):
        """
        Register data inventory for GDPR compliance tracking
        
        Args:
            table_name: Name of the database table
            column_name: Name of the column
            data_type: Type of data stored
            contains_pii: Whether column contains PII
            retention_period_days: How long to retain data
            anonymization_method: Method to anonymize data
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO data_inventory 
                (id, table_name, column_name, data_type, contains_pii, 
                 retention_period_days, anonymization_method, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                str(uuid.uuid4()),
                table_name,
                column_name,
                data_type,
                contains_pii,
                retention_period_days,
                anonymization_method,
                datetime.utcnow().isoformat()
            ))
        
        logger.info(f"Registered data inventory: {table_name}.{column_name}")
    
    def create_erasure_request(self, user_id: str, user_email: str,
                             erasure_type: ErasureType, reason: str = "") -> ErasureRequest:
        """
        Create a new erasure request
        
        Args:
            user_id: User identifier
            user_email: User email address
            erasure_type: Type of erasure to perform
            reason: Reason for erasure request
            
        Returns:
            ErasureRequest: Created erasure request
        """
        request_id = str(uuid.uuid4())
        user_id_hash = self._hash_identifier(user_id)
        email_hash = self._hash_identifier(user_email)
        verification_token = str(uuid.uuid4())
        
        request = ErasureRequest(
            id=request_id,
            user_id_hash=user_id_hash,
            user_email_hash=email_hash,
            erasure_type=erasure_type,
            status=ErasureStatus.PENDING,
            reason=reason,
            verification_token=verification_token
        )
        
        self._save_erasure_request(request)
        
        logger.info(f"Created erasure request {request_id} for type {erasure_type.value}")
        
        return request
    
    def _save_erasure_request(self, request: ErasureRequest):
        """Save erasure request to database"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO erasure_requests 
                (id, user_id_hash, user_email_hash, erasure_type, status, reason,
                 requested_at, completed_at, affected_records, verification_token,
                 created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                request.id,
                request.user_id_hash,
                request.user_email_hash,
                request.erasure_type.value,
                request.status.value,
                request.reason,
                request.requested_at.isoformat(),
                request.completed_at.isoformat() if request.completed_at else None,
                request.affected_records,
                request.verification_token,
                request.created_at.isoformat(),
                request.updated_at.isoformat()
            ))
    
    def get_erasure_request(self, request_id: str) -> Optional[ErasureRequest]:
        """Get erasure request by ID"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM erasure_requests WHERE id = ?",
                (request_id,)
            )
            row = cursor.fetchone()
            
            if row:
                return self._row_to_erasure_request(row)
            return None
    
    def _row_to_erasure_request(self, row: sqlite3.Row) -> ErasureRequest:
        """Convert database row to ErasureRequest"""
        return ErasureRequest(
            id=row['id'],
            user_id_hash=row['user_id_hash'],
            user_email_hash=row['user_email_hash'],
            erasure_type=ErasureType(row['erasure_type']),
            status=ErasureStatus(row['status']),
            reason=row['reason'] or "",
            requested_at=datetime.fromisoformat(row['requested_at']),
            completed_at=datetime.fromisoformat(row['completed_at']) if row['completed_at'] else None,
            affected_records=row['affected_records'],
            verification_token=row['verification_token'],
            created_at=datetime.fromisoformat(row['created_at']),
            updated_at=datetime.fromisoformat(row['updated_at'])
        )
    
    def verify_erasure_request(self, token: str) -> bool:
        """
        Verify erasure request with token
        
        Args:
            token: Verification token
            
        Returns:
            bool: True if verification successful
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT id FROM erasure_requests WHERE verification_token = ? AND status = ?",
                (token, ErasureStatus.PENDING.value)
            )
            row = cursor.fetchone()
            
            if row:
                # Update status to in_progress
                conn.execute(
                    "UPDATE erasure_requests SET status = ?, updated_at = ? WHERE id = ?",
                    (ErasureStatus.IN_PROGRESS.value, datetime.utcnow().isoformat(), row[0])
                )
                
                logger.info(f"Erasure request verified: {row[0]}")
                return True
            
            return False
    
    def process_erasure_request(self, request_id: str, 
                              target_databases: List[str] = None) -> bool:
        """
        Process an erasure request
        
        Args:
            request_id: ID of the erasure request
            target_databases: List of database paths to process
            
        Returns:
            bool: True if successful
        """
        request = self.get_erasure_request(request_id)
        if not request or request.status != ErasureStatus.IN_PROGRESS:
            logger.error(f"Invalid erasure request: {request_id}")
            return False
        
        try:
            affected_records = 0
            
            if target_databases is None:
                target_databases = ["data/consent.db", "data/users.db", "data/sessions.db"]
            
            for db_path in target_databases:
                if os.path.exists(db_path):
                    affected_records += self._process_database_erasure(
                        db_path, request.user_id_hash, request.erasure_type
                    )
            
            # Update request status
            request.status = ErasureStatus.COMPLETED
            request.completed_at = datetime.utcnow()
            request.affected_records = affected_records
            request.updated_at = datetime.utcnow()
            
            self._save_erasure_request(request)
            
            logger.info(f"Erasure request completed: {request_id}, affected {affected_records} records")
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to process erasure request {request_id}: {e}")
            
            # Update request status to failed
            request.status = ErasureStatus.FAILED
            request.updated_at = datetime.utcnow()
            self._save_erasure_request(request)
            
            return False
    
    def _process_database_erasure(self, db_path: str, user_id_hash: str, 
                                erasure_type: ErasureType) -> int:
        """
        Process erasure for a specific database
        
        Args:
            db_path: Path to database
            user_id_hash: Hashed user ID
            erasure_type: Type of erasure to perform
            
        Returns:
            int: Number of affected records
        """
        affected_records = 0
        
        with sqlite3.connect(db_path) as conn:
            # Get all tables in the database
            cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = [row[0] for row in cursor.fetchall()]
            
            for table in tables:
                # Get table schema
                cursor = conn.execute(f"PRAGMA table_info({table})")
                columns = [(row[1], row[2]) for row in cursor.fetchall()]
                
                # Check if table has user_id_hash column
                if any(col[0] == 'user_id_hash' for col in columns):
                    if erasure_type == ErasureType.DELETE:
                        affected_records += self._delete_user_records(conn, table, user_id_hash)
                    elif erasure_type == ErasureType.ANONYMIZE:
                        affected_records += self._anonymize_user_records(conn, table, user_id_hash, columns)
                    elif erasure_type == ErasureType.PSEUDONYMIZE:
                        affected_records += self._pseudonymize_user_records(conn, table, user_id_hash, columns)
        
        return affected_records
    
    def _delete_user_records(self, conn: sqlite3.Connection, table: str, user_id_hash: str) -> int:
        """Delete all records for a user"""
        cursor = conn.execute(f"DELETE FROM {table} WHERE user_id_hash = ?", (user_id_hash,))
        return cursor.rowcount
    
    def _anonymize_user_records(self, conn: sqlite3.Connection, table: str, 
                              user_id_hash: str, columns: List[Tuple[str, str]]) -> int:
        """Anonymize records for a user"""
        affected_records = 0
        
        # Build anonymization update query
        anonymization_updates = []
        
        for rule in self.anonymization_rules:
            if rule.table_name == table:
                column_exists = any(col[0] == rule.field_name for col in columns)
                if column_exists:
                    if rule.anonymization_method == "hash":
                        anonymization_updates.append(f"{rule.field_name} = 'HASHED_' || substr(user_id_hash, 1, 8)")
                    elif rule.anonymization_method == "replace":
                        anonymization_updates.append(f"{rule.field_name} = '{rule.replacement_value}'")
                    elif rule.anonymization_method == "delete":
                        anonymization_updates.append(f"{rule.field_name} = NULL")
        
        if anonymization_updates:
            update_query = f"""
                UPDATE {table} 
                SET {', '.join(anonymization_updates)}, updated_at = ?
                WHERE user_id_hash = ?
            """
            cursor = conn.execute(update_query, (datetime.utcnow().isoformat(), user_id_hash))
            affected_records = cursor.rowcount
        
        return affected_records
    
    def _pseudonymize_user_records(self, conn: sqlite3.Connection, table: str,
                                 user_id_hash: str, columns: List[Tuple[str, str]]) -> int:
        """Pseudonymize records for a user"""
        affected_records = 0
        
        # Generate pseudonym based on user hash
        pseudonym = f"USER_{user_id_hash[:8]}"
        
        pseudonymization_updates = []
        
        for rule in self.anonymization_rules:
            if rule.table_name == table and rule.anonymization_method == "pseudonymize":
                column_exists = any(col[0] == rule.field_name for col in columns)
                if column_exists:
                    pseudonymization_updates.append(f"{rule.field_name} = '{pseudonym}_{rule.field_name}'")
        
        if pseudonymization_updates:
            update_query = f"""
                UPDATE {table} 
                SET {', '.join(pseudonymization_updates)}, updated_at = ?
                WHERE user_id_hash = ?
            """
            cursor = conn.execute(update_query, (datetime.utcnow().isoformat(), user_id_hash))
            affected_records = cursor.rowcount
        
        return affected_records
    
    def get_user_data_inventory(self, user_id: str) -> Dict[str, Any]:
        """
        Get inventory of user data across all systems
        
        Args:
            user_id: User identifier
            
        Returns:
            Dict containing data inventory
        """
        user_id_hash = self._hash_identifier(user_id)
        inventory = {
            'user_id_hash': user_id_hash,
            'data_locations': [],
            'estimated_records': 0,
            'data_types': set()
        }
        
        # Check different databases for user data
        databases = ["data/consent.db", "data/users.db", "data/sessions.db"]
        
        for db_path in databases:
            if os.path.exists(db_path):
                db_inventory = self._scan_database_for_user(db_path, user_id_hash)
                if db_inventory['record_count'] > 0:
                    inventory['data_locations'].append({
                        'database': db_path,
                        'tables': db_inventory['tables'],
                        'record_count': db_inventory['record_count']
                    })
                    inventory['estimated_records'] += db_inventory['record_count']
                    inventory['data_types'].update(db_inventory['data_types'])
        
        inventory['data_types'] = list(inventory['data_types'])
        
        return inventory
    
    def _scan_database_for_user(self, db_path: str, user_id_hash: str) -> Dict[str, Any]:
        """Scan database for user data"""
        inventory = {
            'tables': [],
            'record_count': 0,
            'data_types': set()
        }
        
        try:
            with sqlite3.connect(db_path) as conn:
                # Get all tables
                cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
                tables = [row[0] for row in cursor.fetchall()]
                
                for table in tables:
                    # Check if table has user_id_hash column
                    cursor = conn.execute(f"PRAGMA table_info({table})")
                    columns = [row[1] for row in cursor.fetchall()]
                    
                    if 'user_id_hash' in columns:
                        # Count user records
                        cursor = conn.execute(
                            f"SELECT COUNT(*) FROM {table} WHERE user_id_hash = ?",
                            (user_id_hash,)
                        )
                        count = cursor.fetchone()[0]
                        
                        if count > 0:
                            inventory['tables'].append({
                                'name': table,
                                'record_count': count,
                                'columns': columns
                            })
                            inventory['record_count'] += count
                            
                            # Identify potential PII columns
                            for col in columns:
                                if any(pii in col.lower() for pii in ['email', 'phone', 'address', 'name']):
                                    inventory['data_types'].add(col)
                                    
        except Exception as e:
            logger.error(f"Error scanning database {db_path}: {e}")
        
        return inventory
    
    def get_erasure_requests_by_user(self, user_id: str) -> List[ErasureRequest]:
        """Get all erasure requests for a user"""
        user_id_hash = self._hash_identifier(user_id)
        
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM erasure_requests WHERE user_id_hash = ? ORDER BY created_at DESC",
                (user_id_hash,)
            )
            rows = cursor.fetchall()
            
            return [self._row_to_erasure_request(row) for row in rows]
    
    def cancel_erasure_request(self, request_id: str) -> bool:
        """Cancel a pending erasure request"""
        request = self.get_erasure_request(request_id)
        if not request or request.status not in [ErasureStatus.PENDING, ErasureStatus.IN_PROGRESS]:
            return False
        
        request.status = ErasureStatus.CANCELLED
        request.updated_at = datetime.utcnow()
        
        self._save_erasure_request(request)
        
        logger.info(f"Erasure request cancelled: {request_id}")
        
        return True
    
    def get_erasure_statistics(self) -> Dict[str, Any]:
        """Get statistics about erasure requests"""
        with sqlite3.connect(self.db_path) as conn:
            stats = {}
            
            # Count by status
            cursor = conn.execute("""
                SELECT status, COUNT(*) as count 
                FROM erasure_requests 
                GROUP BY status
            """)
            stats['by_status'] = dict(cursor.fetchall())
            
            # Count by type
            cursor = conn.execute("""
                SELECT erasure_type, COUNT(*) as count 
                FROM erasure_requests 
                GROUP BY erasure_type
            """)
            stats['by_type'] = dict(cursor.fetchall())
            
            # Total affected records
            cursor = conn.execute("""
                SELECT SUM(affected_records) as total 
                FROM erasure_requests 
                WHERE status = ?
            """, (ErasureStatus.COMPLETED.value,))
            result = cursor.fetchone()
            stats['total_records_processed'] = result[0] if result[0] else 0
            
            # Recent activity (last 30 days)
            thirty_days_ago = (datetime.utcnow() - timedelta(days=30)).isoformat()
            cursor = conn.execute("""
                SELECT COUNT(*) as count 
                FROM erasure_requests 
                WHERE created_at >= ?
            """, (thirty_days_ago,))
            stats['recent_requests'] = cursor.fetchone()[0]
            
            return stats


def create_erasure_service(db_path: str = "data/erasure.db") -> ErasureService:
    """Factory function to create ErasureService instance"""
    return ErasureService(db_path)


# Example usage
if __name__ == "__main__":
    # Create erasure service
    service = create_erasure_service()
    
    # Register some data inventory
    service.register_data_inventory("users", "email", "VARCHAR", True, 
                                   retention_period_days=2555, 
                                   anonymization_method="hash")
    
    service.register_data_inventory("users", "phone", "VARCHAR", True,
                                   anonymization_method="replace")
    
    # Create erasure request
    request = service.create_erasure_request(
        user_id="user123@example.com",
        user_email="user123@example.com",
        erasure_type=ErasureType.ANONYMIZE,
        reason="User requested account deletion"
    )
    
    print(f"Created erasure request: {request.id}")
    print(f"Verification token: {request.verification_token}")
    
    # Verify and process request
    if service.verify_erasure_request(request.verification_token):
        print("Request verified")
        
        # Get user data inventory
        inventory = service.get_user_data_inventory("user123@example.com")
        print(f"User data inventory: {inventory}")
        
        # Process the request
        success = service.process_erasure_request(request.id)
        print(f"Processing result: {success}")
    
    # Get statistics
    stats = service.get_erasure_statistics()
    print(f"Erasure statistics: {stats}")

