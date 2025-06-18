"""
CRM Package

Contains models and business logic for Customer Relationship Management
focused on coin and banknote collectors.
"""

from .models import (
    Collector,
    Communication,
    PlatformPref,
    LeadScore,
    Country,
    Tag,
    CommunicationChannel,
    CommunicationDirection,
    CommunicationStatus,
    ConsentScope,
    LegalBasis,
)

__all__ = [
    "Collector",
    "Communication", 
    "PlatformPref",
    "LeadScore",
    "Country",
    "Tag",
    "CommunicationChannel",
    "CommunicationDirection",
    "CommunicationStatus",
    "ConsentScope",
    "LegalBasis",
]

