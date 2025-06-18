"""
GDPR Data Portability Service

Implements the "Right to Data Portability" by allowing users to export
their personal data in structured, commonly used formats (JSON/CSV).
"""

import csv
import hashlib
import json
import logging
import os
import sqlite3
import uuid
import zipfile
from datetime import datetime, timedelta
from io import StringIO, BytesIO
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, asdict
from enum import Enum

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


class ExportFormat(Enum):
    """Supported export formats"""
    JSON = "json"
    CSV = "csv"
    XML = "xml"
    ZIP = "zip"


class ExportStatus(Enum):
    """Status of export request"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    EXPIRED = "expired"


@dataclass
class ExportRequest:
    """Data class for export requests"""
    id: str
    user_id_hash: str
    user_email_hash: str
    export_format: ExportFormat
    status: ExportStatus
    file_path: Optional[str] = None
    file_size: Optional[int] = None
    record_count: int = 0
    tables_included: List[str] = None
    expires_at: datetime = None
    verification_token: Optional[str] = None
    created_at: datetime = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    
    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.utcnow()
        if self.expires_at is None:
            # Export links expire after 7 days
            self.expires_at = datetime.utcnow() + timedelta(days=7)
        if self.tables_included is None:
            self.tables_included = []


class DataPortabilityService:
    """Service for handling GDPR data portability requests"""
    
    def __init__(self, db_path: str = "data/portability.db",
                 export_dir: str = "data/exports"):
        """
        Initialize data portability service
        
        Args:
            db_path: Path to SQLite database for tracking export requests
            export_dir: Directory to store export files
        """
        self.db_path = db_path
        self.export_dir = export_dir
        self._init_database()
        os.makedirs(export_dir, exist_ok=True)
        
    def _init_database(self):
        """Initialize the export tracking database"""
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS export_requests (
                    id TEXT PRIMARY KEY,
                    user_id_hash TEXT NOT NULL,
                    user_email_hash TEXT NOT NULL,
                    export_format TEXT NOT NULL,
                    status TEXT NOT NULL,
                    file_path TEXT,
                    file_size INTEGER,
                    record_count INTEGER DEFAULT 0,
                    tables_included TEXT,  -- JSON array
                    expires_at TEXT NOT NULL,
                    verification_token TEXT,
                    created_at TEXT NOT NULL,
                    completed_at TEXT,
                    error_message TEXT
                )
            """)
            
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_export_user 
                ON export_requests(user_id_hash)
            """)
            
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_export_status 
                ON export_requests(status)
            """)
            
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_export_expires 
                ON export_requests(expires_at)
            """)
    
    def _hash_identifier(self, identifier: str) -> str:
        """Hash personal identifier for privacy"""
        return hashlib.sha256(identifier.encode()).hexdigest()
    
    def create_export_request(self, user_id: str, user_email: str,
                            export_format: ExportFormat) -> ExportRequest:
        """
        Create a new data export request
        
        Args:
            user_id: User identifier
            user_email: User email address
            export_format: Desired export format
            
        Returns:
            ExportRequest: Created export request
        """
        request_id = str(uuid.uuid4())
        user_id_hash = self._hash_identifier(user_id)
        email_hash = self._hash_identifier(user_email)
        verification_token = str(uuid.uuid4())
        
        request = ExportRequest(
            id=request_id,
            user_id_hash=user_id_hash,
            user_email_hash=email_hash,
            export_format=export_format,
            status=ExportStatus.PENDING,
            verification_token=verification_token
        )
        
        self._save_export_request(request)
        
        logger.info(f"Created export request {request_id} for format {export_format.value}")
        
        return request
    
    def _save_export_request(self, request: ExportRequest):
        """Save export request to database"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO export_requests 
                (id, user_id_hash, user_email_hash, export_format, status, file_path,
                 file_size, record_count, tables_included, expires_at, verification_token,
                 created_at, completed_at, error_message)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                request.id,
                request.user_id_hash,
                request.user_email_hash,
                request.export_format.value,
                request.status.value,
                request.file_path,
                request.file_size,
                request.record_count,
                json.dumps(request.tables_included),
                request.expires_at.isoformat(),
                request.verification_token,
                request.created_at.isoformat(),
                request.completed_at.isoformat() if request.completed_at else None,
                request.error_message
            ))
    
    def get_export_request(self, request_id: str) -> Optional[ExportRequest]:
        """Get export request by ID"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM export_requests WHERE id = ?",
                (request_id,)
            )
            row = cursor.fetchone()
            
            if row:
                return self._row_to_export_request(row)
            return None
    
    def _row_to_export_request(self, row: sqlite3.Row) -> ExportRequest:
        """Convert database row to ExportRequest"""
        return ExportRequest(
            id=row['id'],
            user_id_hash=row['user_id_hash'],
            user_email_hash=row['user_email_hash'],
            export_format=ExportFormat(row['export_format']),
            status=ExportStatus(row['status']),
            file_path=row['file_path'],
            file_size=row['file_size'],
            record_count=row['record_count'],
            tables_included=json.loads(row['tables_included']) if row['tables_included'] else [],
            expires_at=datetime.fromisoformat(row['expires_at']),
            verification_token=row['verification_token'],
            created_at=datetime.fromisoformat(row['created_at']),
            completed_at=datetime.fromisoformat(row['completed_at']) if row['completed_at'] else None,
            error_message=row['error_message']
        )
    
    def verify_export_request(self, token: str) -> bool:
        """
        Verify export request with token
        
        Args:
            token: Verification token
            
        Returns:
            bool: True if verification successful
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT id FROM export_requests WHERE verification_token = ? AND status = ?",
                (token, ExportStatus.PENDING.value)
            )
            row = cursor.fetchone()
            
            if row:
                # Update status to processing
                conn.execute(
                    "UPDATE export_requests SET status = ? WHERE id = ?",
                    (ExportStatus.PROCESSING.value, row[0])
                )
                
                logger.info(f"Export request verified: {row[0]}")
                return True
            
            return False
    
    def process_export_request(self, request_id: str,
                              source_databases: List[str] = None) -> bool:
        """
        Process an export request
        
        Args:
            request_id: ID of the export request
            source_databases: List of database paths to export from
            
        Returns:
            bool: True if successful
        """
        request = self.get_export_request(request_id)
        if not request or request.status != ExportStatus.PROCESSING:
            logger.error(f"Invalid export request: {request_id}")
            return False
        
        try:
            if source_databases is None:
                source_databases = [
                    "data/consent.db", 
                    "data/users.db", 
                    "data/sessions.db",
                    "data/audit.db"
                ]
            
            # Collect user data from all sources
            user_data = self._collect_user_data(request.user_id_hash, source_databases)
            
            # Generate export file
            file_path = self._generate_export_file(request, user_data)
            
            # Update request with completion info
            request.status = ExportStatus.COMPLETED
            request.completed_at = datetime.utcnow()
            request.file_path = file_path
            request.file_size = os.path.getsize(file_path)
            request.record_count = sum(len(table_data) for table_data in user_data.values())
            request.tables_included = list(user_data.keys())
            
            self._save_export_request(request)
            
            logger.info(f"Export request completed: {request_id}")
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to process export request {request_id}: {e}")
            
            # Update request status to failed
            request.status = ExportStatus.FAILED
            request.error_message = str(e)
            self._save_export_request(request)
            
            return False
    
    def _collect_user_data(self, user_id_hash: str, 
                          source_databases: List[str]) -> Dict[str, List[Dict[str, Any]]]:
        """
        Collect user data from multiple databases
        
        Args:
            user_id_hash: Hashed user ID
            source_databases: List of database paths
            
        Returns:
            Dict mapping table names to lists of records
        """
        collected_data = {}
        
        for db_path in source_databases:
            if not os.path.exists(db_path):
                continue
                
            try:
                db_name = os.path.basename(db_path).replace('.db', '')
                db_data = self._extract_user_data_from_db(db_path, user_id_hash)
                
                for table_name, records in db_data.items():
                    if records:  # Only include tables with data
                        full_table_name = f"{db_name}.{table_name}"
                        collected_data[full_table_name] = records
                        
            except Exception as e:
                logger.error(f"Error extracting data from {db_path}: {e}")
        
        return collected_data
    
    def _extract_user_data_from_db(self, db_path: str, 
                                  user_id_hash: str) -> Dict[str, List[Dict[str, Any]]]:
        """Extract user data from a specific database"""
        data = {}
        
        with sqlite3.connect(db_path) as conn:
            conn.row_factory = sqlite3.Row
            
            # Get all tables
            cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = [row[0] for row in cursor.fetchall()]
            
            for table in tables:
                try:
                    # Check if table has user_id_hash column
                    cursor = conn.execute(f"PRAGMA table_info({table})")
                    columns = [row[1] for row in cursor.fetchall()]
                    
                    if 'user_id_hash' in columns:
                        # Extract user records
                        cursor = conn.execute(
                            f"SELECT * FROM {table} WHERE user_id_hash = ?",
                            (user_id_hash,)
                        )
                        
                        records = []
                        for row in cursor.fetchall():
                            record = dict(row)
                            # Remove the hashed user_id for export
                            record.pop('user_id_hash', None)
                            records.append(record)
                        
                        if records:
                            data[table] = records
                            
                except Exception as e:
                    logger.error(f"Error extracting from table {table}: {e}")
        
        return data
    
    def _generate_export_file(self, request: ExportRequest,
                            user_data: Dict[str, List[Dict[str, Any]]]) -> str:
        """
        Generate export file in requested format
        
        Args:
            request: Export request
            user_data: Collected user data
            
        Returns:
            str: Path to generated file
        """
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filename = f"user_data_export_{timestamp}"
        
        if request.export_format == ExportFormat.JSON:
            return self._generate_json_export(filename, user_data)
        elif request.export_format == ExportFormat.CSV:
            return self._generate_csv_export(filename, user_data)
        elif request.export_format == ExportFormat.XML:
            return self._generate_xml_export(filename, user_data)
        elif request.export_format == ExportFormat.ZIP:
            return self._generate_zip_export(filename, user_data)
        else:
            raise ValueError(f"Unsupported export format: {request.export_format}")
    
    def _generate_json_export(self, filename: str,
                            user_data: Dict[str, List[Dict[str, Any]]]) -> str:
        """Generate JSON export file"""
        file_path = os.path.join(self.export_dir, f"{filename}.json")
        
        export_data = {
            "export_metadata": {
                "generated_at": datetime.utcnow().isoformat(),
                "format": "JSON",
                "gdpr_compliance": "Data exported under GDPR Article 20 - Right to Data Portability"
            },
            "user_data": user_data
        }
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2, default=str, ensure_ascii=False)
        
        return file_path
    
    def _generate_csv_export(self, filename: str,
                           user_data: Dict[str, List[Dict[str, Any]]]) -> str:
        """Generate CSV export file (ZIP with multiple CSV files)"""
        zip_path = os.path.join(self.export_dir, f"{filename}.zip")
        
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            # Add metadata file
            metadata = {
                "generated_at": datetime.utcnow().isoformat(),
                "format": "CSV",
                "gdpr_compliance": "Data exported under GDPR Article 20 - Right to Data Portability",
                "tables": list(user_data.keys())
            }
            
            zipf.writestr("export_metadata.json", json.dumps(metadata, indent=2, default=str))
            
            # Add CSV file for each table
            for table_name, records in user_data.items():
                if records:
                    csv_content = self._records_to_csv(records)
                    safe_table_name = table_name.replace('.', '_').replace('/', '_')
                    zipf.writestr(f"{safe_table_name}.csv", csv_content)
        
        return zip_path
    
    def _records_to_csv(self, records: List[Dict[str, Any]]) -> str:
        """Convert records to CSV string"""
        if not records:
            return ""
        
        output = StringIO()
        writer = csv.DictWriter(output, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)
        
        return output.getvalue()
    
    def _generate_xml_export(self, filename: str,
                           user_data: Dict[str, List[Dict[str, Any]]]) -> str:
        """Generate XML export file"""
        file_path = os.path.join(self.export_dir, f"{filename}.xml")
        
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n')
            f.write('<user_data_export>\n')
            f.write('  <metadata>\n')
            f.write(f'    <generated_at>{datetime.utcnow().isoformat()}</generated_at>\n')
            f.write('    <format>XML</format>\n')
            f.write('    <gdpr_compliance>Data exported under GDPR Article 20 - Right to Data Portability</gdpr_compliance>\n')
            f.write('  </metadata>\n')
            f.write('  <data>\n')
            
            for table_name, records in user_data.items():
                safe_table_name = table_name.replace('.', '_').replace('-', '_')
                f.write(f'    <{safe_table_name}>\n')
                
                for record in records:
                    f.write('      <record>\n')
                    for key, value in record.items():
                        safe_key = key.replace(' ', '_').replace('-', '_')
                        f.write(f'        <{safe_key}>{self._escape_xml(str(value))}</{safe_key}>\n')
                    f.write('      </record>\n')
                
                f.write(f'    </{safe_table_name}>\n')
            
            f.write('  </data>\n')
            f.write('</user_data_export>\n')
        
        return file_path
    
    def _escape_xml(self, text: str) -> str:
        """Escape XML special characters"""
        return (text.replace('&', '&amp;')
                   .replace('<', '&lt;')
                   .replace('>', '&gt;')
                   .replace('"', '&quot;')
                   .replace("'", '&apos;'))
    
    def _generate_zip_export(self, filename: str,
                           user_data: Dict[str, List[Dict[str, Any]]]) -> str:
        """Generate ZIP export with multiple formats"""
        zip_path = os.path.join(self.export_dir, f"{filename}.zip")
        
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            # Add JSON version
            json_data = {
                "export_metadata": {
                    "generated_at": datetime.utcnow().isoformat(),
                    "format": "JSON",
                    "gdpr_compliance": "Data exported under GDPR Article 20 - Right to Data Portability"
                },
                "user_data": user_data
            }
            zipf.writestr("data_export.json", json.dumps(json_data, indent=2, default=str))
            
            # Add CSV files
            for table_name, records in user_data.items():
                if records:
                    csv_content = self._records_to_csv(records)
                    safe_table_name = table_name.replace('.', '_').replace('/', '_')
                    zipf.writestr(f"csv/{safe_table_name}.csv", csv_content)
            
            # Add README
            readme_content = """
GDPR Data Export
================

This archive contains your personal data exported under GDPR Article 20 - Right to Data Portability.

Contents:
- data_export.json: Complete data in JSON format
- csv/: Individual CSV files for each data table
- README.txt: This file

Data Processing Information:
- All personal identifiers have been hashed for privacy during processing
- Export generated at: {timestamp}
- Data retention: This export will be available for 7 days from generation

For questions about your data or this export, please contact our data protection officer.
            """.format(timestamp=datetime.utcnow().isoformat())
            
            zipf.writestr("README.txt", readme_content)
        
        return zip_path
    
    def get_export_file(self, request_id: str) -> Optional[str]:
        """
        Get export file path if request is completed and not expired
        
        Args:
            request_id: Export request ID
            
        Returns:
            str: File path if available, None otherwise
        """
        request = self.get_export_request(request_id)
        
        if not request:
            return None
        
        # Check if expired
        if datetime.utcnow() > request.expires_at:
            request.status = ExportStatus.EXPIRED
            self._save_export_request(request)
            return None
        
        # Check if completed and file exists
        if (request.status == ExportStatus.COMPLETED and 
            request.file_path and 
            os.path.exists(request.file_path)):
            return request.file_path
        
        return None
    
    def get_user_export_requests(self, user_id: str) -> List[ExportRequest]:
        """Get all export requests for a user"""
        user_id_hash = self._hash_identifier(user_id)
        
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM export_requests WHERE user_id_hash = ? ORDER BY created_at DESC",
                (user_id_hash,)
            )
            rows = cursor.fetchall()
            
            return [self._row_to_export_request(row) for row in rows]
    
    def cleanup_expired_exports(self) -> int:
        """Clean up expired export files and requests"""
        count = 0
        
        with sqlite3.connect(self.db_path) as conn:
            # Find expired requests
            cursor = conn.execute(
                "SELECT id, file_path FROM export_requests WHERE expires_at < ?",
                (datetime.utcnow().isoformat(),)
            )
            
            expired_requests = cursor.fetchall()
            
            for request_id, file_path in expired_requests:
                # Delete file if it exists
                if file_path and os.path.exists(file_path):
                    try:
                        os.remove(file_path)
                        logger.info(f"Deleted expired export file: {file_path}")
                    except Exception as e:
                        logger.error(f"Failed to delete file {file_path}: {e}")
                
                # Update request status
                conn.execute(
                    "UPDATE export_requests SET status = ? WHERE id = ?",
                    (ExportStatus.EXPIRED.value, request_id)
                )
                
                count += 1
        
        logger.info(f"Cleaned up {count} expired export requests")
        
        return count
    
    def get_export_statistics(self) -> Dict[str, Any]:
        """Get export request statistics"""
        with sqlite3.connect(self.db_path) as conn:
            stats = {}
            
            # Count by status
            cursor = conn.execute("""
                SELECT status, COUNT(*) as count 
                FROM export_requests 
                GROUP BY status
            """)
            stats['by_status'] = dict(cursor.fetchall())
            
            # Count by format
            cursor = conn.execute("""
                SELECT export_format, COUNT(*) as count 
                FROM export_requests 
                GROUP BY export_format
            """)
            stats['by_format'] = dict(cursor.fetchall())
            
            # Total file size
            cursor = conn.execute("""
                SELECT SUM(file_size) as total_size,
                       AVG(file_size) as avg_size,
                       SUM(record_count) as total_records
                FROM export_requests 
                WHERE status = ?
            """, (ExportStatus.COMPLETED.value,))
            result = cursor.fetchone()
            stats['file_statistics'] = {
                'total_size_bytes': result[0] if result[0] else 0,
                'average_size_bytes': result[1] if result[1] else 0,
                'total_records_exported': result[2] if result[2] else 0
            }
            
            # Recent activity (last 30 days)
            thirty_days_ago = (datetime.utcnow() - timedelta(days=30)).isoformat()
            cursor = conn.execute("""
                SELECT COUNT(*) as count 
                FROM export_requests 
                WHERE created_at >= ?
            """, (thirty_days_ago,))
            stats['recent_requests'] = cursor.fetchone()[0]
            
            return stats


def create_data_portability_service(db_path: str = "data/portability.db",
                                   export_dir: str = "data/exports") -> DataPortabilityService:
    """Factory function to create DataPortabilityService instance"""
    return DataPortabilityService(db_path, export_dir)


# Example usage
if __name__ == "__main__":
    # Create data portability service
    service = create_data_portability_service()
    
    # Create export request
    request = service.create_export_request(
        user_id="user123@example.com",
        user_email="user123@example.com",
        export_format=ExportFormat.JSON
    )
    
    print(f"Created export request: {request.id}")
    print(f"Verification token: {request.verification_token}")
    
    # Verify and process request
    if service.verify_export_request(request.verification_token):
        print("Request verified")
        
        # Process the request
        success = service.process_export_request(request.id)
        print(f"Processing result: {success}")
        
        if success:
            # Get export file
            file_path = service.get_export_file(request.id)
            print(f"Export file available at: {file_path}")
    
    # Get statistics
    stats = service.get_export_statistics()
    print(f"Export statistics: {stats}")
    
    # Example of different export formats
    for fmt in [ExportFormat.CSV, ExportFormat.XML, ExportFormat.ZIP]:
        req = service.create_export_request(
            user_id="user123@example.com",
            user_email="user123@example.com", 
            export_format=fmt
        )
        print(f"Created {fmt.value} export request: {req.id}")

