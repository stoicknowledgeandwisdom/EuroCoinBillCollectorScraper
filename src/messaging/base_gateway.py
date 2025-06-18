"""
Base Gateway Abstract Class
===========================

Defines the common interface and data structures for all messaging gateways.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Optional, Any, Union
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class MessageType(Enum):
    """Types of messages supported across platforms"""
    TEXT = "text"
    IMAGE = "image" 
    VIDEO = "video"
    AUDIO = "audio"
    DOCUMENT = "document"
    LOCATION = "location"
    CONTACT = "contact"
    TEMPLATE = "template"  # For WhatsApp/structured messages

@dataclass
class MessageResponse:
    """Standardized response from message operations"""
    success: bool
    message_id: Optional[str] = None
    platform_response: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    timestamp: Optional[datetime] = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.utcnow()

@dataclass 
class QuotaInfo:
    """Platform quota/rate limit information"""
    remaining: int
    total: int
    reset_time: Optional[datetime] = None
    time_window: Optional[str] = None  # e.g., "hour", "day", "month"

@dataclass
class Message:
    """Universal message structure"""
    content: str
    message_type: MessageType = MessageType.TEXT
    recipient: Optional[str] = None
    subject: Optional[str] = None  # For email
    attachments: Optional[List[str]] = None
    metadata: Optional[Dict[str, Any]] = None

class BaseGateway(ABC):
    """
    Abstract base class for all messaging gateways.
    
    Provides common interface that all platform-specific gateways must implement.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize gateway with platform-specific configuration.
        
        Args:
            config: Dictionary containing API keys, endpoints, and other settings
        """
        self.config = config
        self.platform_name = self.__class__.__name__.replace('Gateway', '').lower()
        self.logger = logging.getLogger(f"{__name__}.{self.platform_name}")
        
    @abstractmethod
    async def send_message(self, message: Message) -> MessageResponse:
        """
        Send a message through the platform.
        
        Args:
            message: Message object containing content and metadata
            
        Returns:
            MessageResponse with success status and platform response
        """
        pass
    
    @abstractmethod 
    async def fetch_replies(self, message_id: Optional[str] = None, 
                          since: Optional[datetime] = None) -> List[Message]:
        """
        Fetch replies/responses from the platform.
        
        Args:
            message_id: Specific message to fetch replies for (optional)
            since: Fetch messages since this timestamp (optional)
            
        Returns:
            List of Message objects representing replies
        """
        pass
    
    @abstractmethod
    async def get_quota(self) -> QuotaInfo:
        """
        Get current API quota/rate limit status.
        
        Returns:
            QuotaInfo object with remaining quota and reset information
        """
        pass
    
    def validate_config(self, required_keys: List[str]) -> bool:
        """
        Validate that required configuration keys are present.
        
        Args:
            required_keys: List of required configuration keys
            
        Returns:
            True if all required keys present, False otherwise
        """
        missing_keys = [key for key in required_keys if key not in self.config]
        if missing_keys:
            self.logger.error(f"Missing required config keys: {missing_keys}")
            return False
        return True
    
    def log_operation(self, operation: str, success: bool, details: Optional[str] = None):
        """
        Log gateway operations for monitoring and debugging.
        
        Args:
            operation: Name of the operation (send_message, fetch_replies, etc.)
            success: Whether the operation succeeded
            details: Additional details about the operation
        """
        level = logging.INFO if success else logging.ERROR
        message = f"{self.platform_name.title()} {operation}: {'SUCCESS' if success else 'FAILED'}"
        if details:
            message += f" - {details}"
        self.logger.log(level, message)

