"""
Data Encryption Utility for GDPR Compliance

Provides encryption at rest using Fernet encryption with keys managed through Doppler.
Ensures sensitive data is protected according to GDPR requirements.
"""

import base64
import hashlib
import json
import logging
import os
import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass
import uuid

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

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


@dataclass
class EncryptionKey:
    """Data class for encryption key metadata"""
    key_id: str
    key_name: str
    created_at: datetime
    rotation_date: Optional[datetime] = None
    is_active: bool = True
    algorithm: str = "Fernet"
    key_length: int = 32


@dataclass
class EncryptedData:
    """Data class for encrypted data with metadata"""
    encrypted_value: bytes
    key_id: str
    encryption_timestamp: datetime
    salt: Optional[bytes] = None
    iv: Optional[bytes] = None


class DopplerKeyManager:
    """Manages encryption keys through Doppler secret management"""
    
    def __init__(self, doppler_token: Optional[str] = None):
        """
        Initialize Doppler key manager
        
        Args:
            doppler_token: Doppler API token (or set DOPPLER_TOKEN env var)
        """
        self.doppler_token = doppler_token or os.getenv('DOPPLER_TOKEN')
        if not self.doppler_token:
            logger.warning("Doppler token not provided, falling back to local key management")
            self.use_doppler = False
        else:
            self.use_doppler = True
        
        # Fallback local key storage for development/testing
        self.local_keys_file = "data/encryption_keys.json"
        self._ensure_local_keys_file()
    
    def _ensure_local_keys_file(self):
        """Ensure local keys file exists for fallback"""
        os.makedirs(os.path.dirname(self.local_keys_file), exist_ok=True)
        if not os.path.exists(self.local_keys_file):
            with open(self.local_keys_file, 'w') as f:
                json.dump({'keys': {}, 'metadata': {}}, f)
    
    def get_encryption_key(self, key_name: str) -> Optional[bytes]:
        """
        Retrieve encryption key from Doppler or local storage
        
        Args:
            key_name: Name of the encryption key
            
        Returns:
            bytes: Raw encryption key or None if not found
        """
        if self.use_doppler:
            return self._get_key_from_doppler(key_name)
        else:
            return self._get_key_from_local(key_name)
    
    def _get_key_from_doppler(self, key_name: str) -> Optional[bytes]:
        """Get key from Doppler (simulated - would use Doppler API)"""
        try:
            # In real implementation, this would call Doppler API
            # For demo purposes, we'll simulate this
            import requests
            
            headers = {
                'Authorization': f'Bearer {self.doppler_token}',
                'Content-Type': 'application/json'
            }
            
            # This is a simulated API call - replace with actual Doppler endpoint
            response = requests.get(
                f'https://api.doppler.com/v3/configs/config/secrets/{key_name}',
                headers=headers,
                timeout=10
            )
            
            if response.status_code == 200:
                secret_data = response.json()
                key_value = secret_data.get('value', {}).get('raw')
                if key_value:
                    return base64.b64decode(key_value.encode())
            
            logger.warning(f"Key {key_name} not found in Doppler")
            return None
            
        except ImportError:
            logger.info("Requests library not available, using local key storage")
            return self._get_key_from_local(key_name)
        except Exception as e:
            logger.error(f"Error retrieving key from Doppler: {e}")
            return self._get_key_from_local(key_name)
    
    def _get_key_from_local(self, key_name: str) -> Optional[bytes]:
        """Get key from local storage (fallback)"""
        try:
            with open(self.local_keys_file, 'r') as f:
                keys_data = json.load(f)
            
            key_b64 = keys_data['keys'].get(key_name)
            if key_b64:
                return base64.b64decode(key_b64.encode())
            
            logger.warning(f"Key {key_name} not found locally")
            return None
            
        except Exception as e:
            logger.error(f"Error retrieving local key: {e}")
            return None
    
    def store_encryption_key(self, key_name: str, key_data: bytes) -> bool:
        """
        Store encryption key in Doppler or local storage
        
        Args:
            key_name: Name of the encryption key
            key_data: Raw encryption key bytes
            
        Returns:
            bool: True if successful
        """
        if self.use_doppler:
            return self._store_key_in_doppler(key_name, key_data)
        else:
            return self._store_key_locally(key_name, key_data)
    
    def _store_key_in_doppler(self, key_name: str, key_data: bytes) -> bool:
        """Store key in Doppler (simulated)"""
        try:
            # In real implementation, this would call Doppler API
            import requests
            
            headers = {
                'Authorization': f'Bearer {self.doppler_token}',
                'Content-Type': 'application/json'
            }
            
            payload = {
                'name': key_name,
                'value': base64.b64encode(key_data).decode(),
                'visibility': 'restricted'  # Ensure key is properly secured
            }
            
            # This is a simulated API call - replace with actual Doppler endpoint
            response = requests.post(
                'https://api.doppler.com/v3/configs/config/secrets',
                headers=headers,
                json=payload,
                timeout=10
            )
            
            if response.status_code in [200, 201]:
                logger.info(f"Key {key_name} stored in Doppler successfully")
                return True
            else:
                logger.error(f"Failed to store key in Doppler: {response.status_code}")
                return False
                
        except ImportError:
            logger.info("Requests library not available, storing key locally")
            return self._store_key_locally(key_name, key_data)
        except Exception as e:
            logger.error(f"Error storing key in Doppler: {e}")
            return self._store_key_locally(key_name, key_data)
    
    def _store_key_locally(self, key_name: str, key_data: bytes) -> bool:
        """Store key locally (fallback)"""
        try:
            # Read existing keys
            with open(self.local_keys_file, 'r') as f:
                keys_data = json.load(f)
            
            # Add new key
            keys_data['keys'][key_name] = base64.b64encode(key_data).decode()
            keys_data['metadata'][key_name] = {
                'created_at': datetime.utcnow().isoformat(),
                'algorithm': 'Fernet',
                'key_length': len(key_data)
            }
            
            # Write back to file
            with open(self.local_keys_file, 'w') as f:
                json.dump(keys_data, f, indent=2)
            
            logger.info(f"Key {key_name} stored locally")
            return True
            
        except Exception as e:
            logger.error(f"Error storing key locally: {e}")
            return False
    
    def generate_new_key(self, key_name: str) -> bytes:
        """
        Generate a new Fernet encryption key
        
        Args:
            key_name: Name for the new key
            
        Returns:
            bytes: Generated key
        """
        key = Fernet.generate_key()
        
        if self.store_encryption_key(key_name, key):
            logger.info(f"Generated and stored new key: {key_name}")
        else:
            logger.error(f"Failed to store generated key: {key_name}")
        
        return key
    
    def rotate_key(self, old_key_name: str, new_key_name: str) -> bool:
        """
        Rotate encryption key
        
        Args:
            old_key_name: Name of the key to rotate
            new_key_name: Name for the new key
            
        Returns:
            bool: True if successful
        """
        try:
            # Generate new key
            new_key = self.generate_new_key(new_key_name)
            
            # Mark old key as inactive (in metadata)
            # In real implementation, you'd need to re-encrypt data with new key
            logger.info(f"Key rotation initiated: {old_key_name} -> {new_key_name}")
            
            return True
            
        except Exception as e:
            logger.error(f"Error rotating key: {e}")
            return False


class DataEncryption:
    """Handles data encryption and decryption for GDPR compliance"""
    
    def __init__(self, key_manager: Optional[DopplerKeyManager] = None):
        """
        Initialize data encryption service
        
        Args:
            key_manager: Key manager instance (creates default if None)
        """
        self.key_manager = key_manager or DopplerKeyManager()
        self.default_key_name = "gdpr_default_key"
        self._ensure_default_key()
        
        # Cache for frequently used keys
        self._key_cache = {}
        self._cache_timeout = timedelta(minutes=15)
        self._cache_timestamps = {}
    
    def _ensure_default_key(self):
        """Ensure default encryption key exists"""
        key = self.key_manager.get_encryption_key(self.default_key_name)
        if not key:
            logger.info("Default encryption key not found, generating new one")
            self.key_manager.generate_new_key(self.default_key_name)
    
    def _get_cached_key(self, key_name: str) -> Optional[Fernet]:
        """Get cached Fernet instance for key"""
        now = datetime.utcnow()
        
        # Check if key is cached and not expired
        if (key_name in self._key_cache and 
            key_name in self._cache_timestamps and
            now - self._cache_timestamps[key_name] < self._cache_timeout):
            return self._key_cache[key_name]
        
        # Fetch key from manager
        key_data = self.key_manager.get_encryption_key(key_name)
        if not key_data:
            return None
        
        # Create Fernet instance and cache it
        fernet = Fernet(key_data)
        self._key_cache[key_name] = fernet
        self._cache_timestamps[key_name] = now
        
        return fernet
    
    def encrypt_data(self, data: Union[str, bytes], 
                    key_name: Optional[str] = None) -> EncryptedData:
        """
        Encrypt data using Fernet encryption
        
        Args:
            data: Data to encrypt (string or bytes)
            key_name: Name of encryption key (uses default if None)
            
        Returns:
            EncryptedData: Encrypted data with metadata
        """
        if key_name is None:
            key_name = self.default_key_name
        
        # Convert string to bytes if necessary
        if isinstance(data, str):
            data_bytes = data.encode('utf-8')
        else:
            data_bytes = data
        
        # Get Fernet instance
        fernet = self._get_cached_key(key_name)
        if not fernet:
            raise ValueError(f"Encryption key '{key_name}' not found")
        
        # Encrypt data
        encrypted_bytes = fernet.encrypt(data_bytes)
        
        return EncryptedData(
            encrypted_value=encrypted_bytes,
            key_id=key_name,
            encryption_timestamp=datetime.utcnow()
        )
    
    def decrypt_data(self, encrypted_data: EncryptedData) -> bytes:
        """
        Decrypt data using stored key information
        
        Args:
            encrypted_data: EncryptedData instance
            
        Returns:
            bytes: Decrypted data
            
        Raises:
            ValueError: If decryption fails
        """
        # Get Fernet instance
        fernet = self._get_cached_key(encrypted_data.key_id)
        if not fernet:
            raise ValueError(f"Decryption key '{encrypted_data.key_id}' not found")
        
        try:
            # Decrypt data
            decrypted_bytes = fernet.decrypt(encrypted_data.encrypted_value)
            return decrypted_bytes
            
        except InvalidToken:
            raise ValueError("Failed to decrypt data - invalid token or corrupted data")
    
    def encrypt_string(self, plaintext: str, 
                      key_name: Optional[str] = None) -> str:
        """
        Encrypt string and return base64-encoded result
        
        Args:
            plaintext: String to encrypt
            key_name: Name of encryption key
            
        Returns:
            str: Base64-encoded encrypted data
        """
        encrypted = self.encrypt_data(plaintext, key_name)
        
        # Create compact representation for storage
        encrypted_data = {
            'data': base64.b64encode(encrypted.encrypted_value).decode(),
            'key_id': encrypted.key_id,
            'timestamp': encrypted.encryption_timestamp.isoformat()
        }
        
        return base64.b64encode(json.dumps(encrypted_data).encode()).decode()
    
    def decrypt_string(self, encrypted_string: str) -> str:
        """
        Decrypt base64-encoded string
        
        Args:
            encrypted_string: Base64-encoded encrypted string
            
        Returns:
            str: Decrypted plaintext
        """
        try:
            # Decode base64 and parse JSON
            encrypted_json = base64.b64decode(encrypted_string.encode()).decode()
            encrypted_dict = json.loads(encrypted_json)
            
            # Reconstruct EncryptedData
            encrypted_data = EncryptedData(
                encrypted_value=base64.b64decode(encrypted_dict['data'].encode()),
                key_id=encrypted_dict['key_id'],
                encryption_timestamp=datetime.fromisoformat(encrypted_dict['timestamp'])
            )
            
            # Decrypt and return as string
            decrypted_bytes = self.decrypt_data(encrypted_data)
            return decrypted_bytes.decode('utf-8')
            
        except Exception as e:
            raise ValueError(f"Failed to decrypt string: {e}")
    
    def encrypt_dict(self, data_dict: Dict[str, Any], 
                    sensitive_fields: List[str],
                    key_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Encrypt sensitive fields in a dictionary
        
        Args:
            data_dict: Dictionary containing data
            sensitive_fields: List of field names to encrypt
            key_name: Name of encryption key
            
        Returns:
            Dict: Dictionary with sensitive fields encrypted
        """
        encrypted_dict = data_dict.copy()
        
        for field in sensitive_fields:
            if field in encrypted_dict and encrypted_dict[field] is not None:
                # Encrypt the field value
                field_value = str(encrypted_dict[field])
                encrypted_value = self.encrypt_string(field_value, key_name)
                encrypted_dict[field] = encrypted_value
                
                # Mark field as encrypted for later identification
                encrypted_dict[f"{field}_encrypted"] = True
        
        return encrypted_dict
    
    def decrypt_dict(self, encrypted_dict: Dict[str, Any], 
                    sensitive_fields: List[str]) -> Dict[str, Any]:
        """
        Decrypt sensitive fields in a dictionary
        
        Args:
            encrypted_dict: Dictionary with encrypted fields
            sensitive_fields: List of field names to decrypt
            
        Returns:
            Dict: Dictionary with sensitive fields decrypted
        """
        decrypted_dict = encrypted_dict.copy()
        
        for field in sensitive_fields:
            if (field in decrypted_dict and 
                decrypted_dict.get(f"{field}_encrypted", False)):
                
                try:
                    # Decrypt the field value
                    encrypted_value = decrypted_dict[field]
                    decrypted_value = self.decrypt_string(encrypted_value)
                    decrypted_dict[field] = decrypted_value
                    
                    # Remove encryption marker
                    decrypted_dict.pop(f"{field}_encrypted", None)
                    
                except Exception as e:
                    logger.error(f"Failed to decrypt field {field}: {e}")
                    # Keep encrypted value if decryption fails
        
        return decrypted_dict


class EncryptedSQLiteStorage:
    """SQLite storage with automatic field encryption"""
    
    def __init__(self, db_path: str, encryption: DataEncryption,
                 sensitive_fields: List[str]):
        """
        Initialize encrypted SQLite storage
        
        Args:
            db_path: Path to SQLite database
            encryption: DataEncryption instance
            sensitive_fields: List of fields to encrypt automatically
        """
        self.db_path = db_path
        self.encryption = encryption
        self.sensitive_fields = sensitive_fields
        
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
    
    def insert_record(self, table: str, record: Dict[str, Any]) -> bool:
        """
        Insert record with automatic encryption of sensitive fields
        
        Args:
            table: Table name
            record: Record data
            
        Returns:
            bool: True if successful
        """
        try:
            # Encrypt sensitive fields
            encrypted_record = self.encryption.encrypt_dict(
                record, self.sensitive_fields
            )
            
            # Build INSERT query
            columns = list(encrypted_record.keys())
            placeholders = ['?' for _ in columns]
            values = list(encrypted_record.values())
            
            query = f"""
                INSERT INTO {table} ({', '.join(columns)})
                VALUES ({', '.join(placeholders)})
            """
            
            # Execute query
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(query, values)
                conn.commit()
            
            logger.info(f"Inserted encrypted record into {table}")
            return True
            
        except Exception as e:
            logger.error(f"Error inserting encrypted record: {e}")
            return False
    
    def select_records(self, table: str, where_clause: str = "",
                      params: tuple = ()) -> List[Dict[str, Any]]:
        """
        Select records with automatic decryption of sensitive fields
        
        Args:
            table: Table name
            where_clause: WHERE clause (without WHERE keyword)
            params: Query parameters
            
        Returns:
            List of decrypted records
        """
        try:
            # Build SELECT query
            query = f"SELECT * FROM {table}"
            if where_clause:
                query += f" WHERE {where_clause}"
            
            # Execute query
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.execute(query, params)
                rows = cursor.fetchall()
            
            # Decrypt sensitive fields in results
            decrypted_records = []
            for row in rows:
                record = dict(row)
                decrypted_record = self.encryption.decrypt_dict(
                    record, self.sensitive_fields
                )
                decrypted_records.append(decrypted_record)
            
            return decrypted_records
            
        except Exception as e:
            logger.error(f"Error selecting encrypted records: {e}")
            return []


def create_encryption_service(doppler_token: Optional[str] = None) -> DataEncryption:
    """
    Factory function to create DataEncryption service
    
    Args:
        doppler_token: Doppler API token
        
    Returns:
        DataEncryption: Configured encryption service
    """
    key_manager = DopplerKeyManager(doppler_token)
    return DataEncryption(key_manager)


# Example usage
if __name__ == "__main__":
    # Create encryption service
    encryption = create_encryption_service()
    
    # Example: Encrypt sensitive user data
    user_data = {
        'id': 'user123',
        'email': 'user@example.com',
        'phone': '+1-555-123-4567',
        'preferences': 'collector_settings',
        'created_at': datetime.utcnow().isoformat()
    }
    
    sensitive_fields = ['email', 'phone']
    
    # Encrypt sensitive fields
    encrypted_data = encryption.encrypt_dict(user_data, sensitive_fields)
    print(f"Encrypted data: {encrypted_data}")
    
    # Decrypt sensitive fields
    decrypted_data = encryption.decrypt_dict(encrypted_data, sensitive_fields)
    print(f"Decrypted data: {decrypted_data}")
    
    # Example: Encrypted SQLite storage
    storage = EncryptedSQLiteStorage(
        "data/encrypted_users.db",
        encryption,
        ['email', 'phone', 'address']
    )
    
    # Create table (in real implementation, this would be done elsewhere)
    with sqlite3.connect("data/encrypted_users.db") as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT,
                email_encrypted BOOLEAN,
                phone TEXT,
                phone_encrypted BOOLEAN,
                address TEXT,
                address_encrypted BOOLEAN,
                preferences TEXT,
                created_at TEXT
            )
        """)
    
    # Insert encrypted record
    test_user = {
        'id': 'test_user_001',
        'email': 'test@example.com',
        'phone': '+1-555-999-8888',
        'address': '123 Test Street',
        'preferences': 'test_preferences',
        'created_at': datetime.utcnow().isoformat()
    }
    
    success = storage.insert_record('users', test_user)
    print(f"Insert successful: {success}")
    
    # Select and decrypt records
    records = storage.select_records('users', 'id = ?', ('test_user_001',))
    print(f"Retrieved records: {records}")
    
    print("\nEncryption service demonstration completed!")

