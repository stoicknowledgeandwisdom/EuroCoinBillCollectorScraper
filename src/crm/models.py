"""
CRM Data Models

Defines the core data models for the EuroCoinBillCollector CRM system.
Uses SQLModel for database ORM with PostgreSQL support.
"""

from datetime import datetime
from typing import Optional, List
from enum import Enum
from sqlmodel import SQLModel, Field, Relationship, Column, Text, ARRAY, String
from sqlalchemy import DateTime, func


class CommunicationChannel(str, Enum):
    """Communication channels available for contact"""
    EMAIL = "email"
    PHONE = "phone"
    SMS = "sms"
    WHATSAPP = "whatsapp"
    TELEGRAM = "telegram"
    FACEBOOK = "facebook"
    INSTAGRAM = "instagram"
    LINKEDIN = "linkedin"
    TWITTER = "twitter"
    FORUM = "forum"
    WEBSITE = "website"
    AUCTION_PLATFORM = "auction_platform"


class CommunicationDirection(str, Enum):
    """Direction of communication"""
    INBOUND = "inbound"
    OUTBOUND = "outbound"


class CommunicationStatus(str, Enum):
    """Status of communication"""
    PENDING = "pending"
    SENT = "sent"
    DELIVERED = "delivered"
    READ = "read"
    REPLIED = "replied"
    FAILED = "failed"
    BOUNCED = "bounced"


class ConsentScope(str, Enum):
    """Scope of consent for platform preferences"""
    MARKETING = "marketing"
    TRANSACTIONAL = "transactional"
    ANALYTICS = "analytics"
    PROFILING = "profiling"
    ALL = "all"


class LegalBasis(str, Enum):
    """GDPR legal basis for data processing"""
    CONSENT = "consent"
    CONTRACT = "contract"
    LEGAL_OBLIGATION = "legal_obligation"
    VITAL_INTERESTS = "vital_interests"
    PUBLIC_TASK = "public_task"
    LEGITIMATE_INTERESTS = "legitimate_interests"


# Timestamp field definitions for reuse
def get_created_at_field():
    return Field(
        default_factory=datetime.utcnow,
        sa_column=Column(DateTime(timezone=True), server_default=func.now()),
        description="Timestamp when record was created"
    )

def get_updated_at_field():
    return Field(
        default_factory=datetime.utcnow,
        sa_column=Column(
            DateTime(timezone=True), 
            server_default=func.now(), 
            onupdate=func.now()
        ),
        description="Timestamp when record was last updated"
    )


class Collector(SQLModel, table=True):
    """
    Collector model representing a coin/bill collector contact.
    
    Stores basic information about collectors including their location,
    tags for categorization, and GDPR compliance data.
    """
    __tablename__ = "collectors"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(max_length=255, description="Collector's name or alias")
    country: str = Field(
        max_length=2, 
        regex="^[A-Z]{2}$",
        description="ISO 3166-1 alpha-2 country code"
    )
    tags: List[str] = Field(
        default_factory=list,
        sa_column=Column(ARRAY(String)),
        description="Tags for categorizing collector (e.g., 'euro_coins', 'banknotes', 'vintage')"
    )
    legal_basis: LegalBasis = Field(
        default=LegalBasis.LEGITIMATE_INTERESTS,
        description="GDPR legal basis for processing this collector's data"
    )
    source_url: Optional[str] = Field(
        default=None,
        max_length=2048,
        description="URL where collector information was discovered"
    )
    created_at: datetime = get_created_at_field()
    updated_at: datetime = get_updated_at_field()
    
    # Relationships
    communications: List["Communication"] = Relationship(
        back_populates="collector",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"}
    )
    platform_preferences: List["PlatformPref"] = Relationship(
        back_populates="collector",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"}
    )
    lead_scores: List["LeadScore"] = Relationship(
        back_populates="collector",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"}
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "name": "EuroCollector123",
                "country": "DE",
                "tags": ["euro_coins", "commemorative", "high_value"],
                "legal_basis": "legitimate_interests",
                "source_url": "https://forum.example.com/user/eurocollector123"
            }
        }
    }


class Communication(SQLModel, table=True):
    """
    Communication model for tracking all interactions with collectors.
    
    Records both inbound and outbound communications across various channels
    with full audit trail and status tracking.
    """
    __tablename__ = "communications"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    collector_id: int = Field(foreign_key="collectors.id", description="Reference to collector")
    channel: CommunicationChannel = Field(description="Communication channel used")
    direction: CommunicationDirection = Field(description="Direction of communication")
    body: str = Field(
        sa_column=Column(Text),
        description="Content of the communication"
    )
    ts: datetime = Field(
        default_factory=datetime.utcnow,
        sa_column=Column(DateTime(timezone=True)),
        description="Timestamp when communication occurred"
    )
    status: CommunicationStatus = Field(
        default=CommunicationStatus.PENDING,
        description="Current status of the communication"
    )
    
    # Optional metadata fields
    subject: Optional[str] = Field(
        default=None,
        max_length=500,
        description="Subject line for email communications"
    )
    thread_id: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Thread identifier for grouping related communications"
    )
    external_id: Optional[str] = Field(
        default=None,
        max_length=100,
        description="External system identifier (e.g., email message ID)"
    )
    extra_metadata: Optional[str] = Field(
        default=None,
        sa_column=Column(Text),
        description="Additional metadata as JSON string"
    )
    created_at: datetime = get_created_at_field()
    updated_at: datetime = get_updated_at_field()
    
    # Relationships
    collector: Collector = Relationship(back_populates="communications")

    model_config = {
        "json_schema_extra": {
            "example": {
                "collector_id": 1,
                "channel": "email",
                "direction": "outbound",
                "body": "Hello! I noticed your interest in euro commemorative coins...",
                "status": "sent",
                "subject": "Euro Commemorative Coins Collection"
            }
        }
    }


class PlatformPref(SQLModel, table=True):
    """
    Platform preferences for collector communication and consent management.
    
    Tracks how and where collectors prefer to be contacted, along with
    their consent scope for different types of communications.
    """
    __tablename__ = "platform_preferences"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    collector_id: int = Field(foreign_key="collectors.id", description="Reference to collector")
    channel: CommunicationChannel = Field(description="Preferred communication channel")
    handle: str = Field(
        max_length=255,
        description="Platform-specific handle/identifier (email, username, phone, etc.)"
    )
    consent_scope: ConsentScope = Field(
        default=ConsentScope.TRANSACTIONAL,
        description="Scope of consent for this communication channel"
    )
    
    # Preference settings
    is_primary: bool = Field(
        default=False,
        description="Whether this is the primary contact method"
    )
    is_verified: bool = Field(
        default=False,
        description="Whether this contact method has been verified"
    )
    is_active: bool = Field(
        default=True,
        description="Whether this contact method is currently active"
    )
    
    # Consent tracking
    consent_date: Optional[datetime] = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True)),
        description="When consent was granted for this channel"
    )
    consent_ip: Optional[str] = Field(
        default=None,
        max_length=45,
        description="IP address when consent was granted (for audit)"
    )
    created_at: datetime = get_created_at_field()
    updated_at: datetime = get_updated_at_field()
    
    # Relationships
    collector: Collector = Relationship(back_populates="platform_preferences")

    model_config = {
        "json_schema_extra": {
            "example": {
                "collector_id": 1,
                "channel": "email",
                "handle": "collector@example.com",
                "consent_scope": "marketing",
                "is_primary": True,
                "is_verified": True
            }
        }
    }


class LeadScore(SQLModel, table=True):
    """
    Lead scoring model for ranking collector engagement and potential.
    
    Tracks dynamic scoring based on various factors like communication
    frequency, response rates, and engagement levels.
    """
    __tablename__ = "lead_scores"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    collector_id: int = Field(
        foreign_key="collectors.id", 
        description="Reference to collector",
        unique=True  # One active score per collector
    )
    score: int = Field(
        ge=0, 
        le=100,
        description="Lead score from 0-100"
    )
    last_updated: datetime = Field(
        default_factory=datetime.utcnow,
        sa_column=Column(DateTime(timezone=True)),
        description="When the score was last calculated"
    )
    
    # Scoring factors (for transparency and debugging)
    engagement_score: Optional[int] = Field(
        default=None,
        ge=0,
        le=100,
        description="Score based on engagement metrics"
    )
    recency_score: Optional[int] = Field(
        default=None,
        ge=0,
        le=100,
        description="Score based on recent activity"
    )
    frequency_score: Optional[int] = Field(
        default=None,
        ge=0,
        le=100,
        description="Score based on communication frequency"
    )
    quality_score: Optional[int] = Field(
        default=None,
        ge=0,
        le=100,
        description="Score based on interaction quality"
    )
    
    # Scoring metadata
    calculation_method: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Method/algorithm used for score calculation"
    )
    factors_json: Optional[str] = Field(
        default=None,
        sa_column=Column(Text),
        description="JSON string with detailed scoring factors"
    )
    created_at: datetime = get_created_at_field()
    updated_at: datetime = get_updated_at_field()
    
    # Relationships
    collector: Collector = Relationship(back_populates="lead_scores")

    model_config = {
        "json_schema_extra": {
            "example": {
                "collector_id": 1,
                "score": 85,
                "engagement_score": 90,
                "recency_score": 80,
                "frequency_score": 85,
                "quality_score": 90,
                "calculation_method": "weighted_average_v1"
            }
        }
    }


# Additional utility models for reference data

class Country(SQLModel, table=True):
    """ISO country reference data"""
    __tablename__ = "countries"
    
    code: str = Field(primary_key=True, max_length=2, description="ISO 3166-1 alpha-2 code")
    name: str = Field(max_length=255, description="Country name")
    name_official: Optional[str] = Field(default=None, max_length=255, description="Official country name")
    region: Optional[str] = Field(default=None, max_length=100, description="Geographic region")
    subregion: Optional[str] = Field(default=None, max_length=100, description="Geographic subregion")
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "code": "DE",
                "name": "Germany",
                "name_official": "Federal Republic of Germany",
                "region": "Europe",
                "subregion": "Western Europe"
            }
        }
    }


class Tag(SQLModel, table=True):
    """Reference data for collector tags"""
    __tablename__ = "tags"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(max_length=100, unique=True, description="Tag name")
    category: Optional[str] = Field(default=None, max_length=50, description="Tag category")
    description: Optional[str] = Field(default=None, max_length=500, description="Tag description")
    is_active: bool = Field(default=True, description="Whether tag is active")
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        sa_column=Column(DateTime(timezone=True), server_default=func.now())
    )
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "name": "euro_coins",
                "category": "currency_type",
                "description": "Collectors interested in Euro coins",
                "is_active": True
            }
        }
    }

