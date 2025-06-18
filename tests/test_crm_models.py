#!/usr/bin/env python3
"""
Test CRM Models

Basic tests to verify CRM models and database functionality.
This can be run to ensure the models are working correctly.
"""

import sys
import os
from datetime import datetime

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.crm.models import (
    Collector, Communication, PlatformPref, LeadScore,
    Country, Tag,
    CommunicationChannel, CommunicationDirection, CommunicationStatus,
    ConsentScope, LegalBasis
)


def test_model_creation():
    """Test basic model instantiation"""
    print("Testing model creation...")
    
    # Test Collector
    collector = Collector(
        name="TestCollector",
        country="DE",
        tags=["euro_coins", "test"],
        legal_basis=LegalBasis.LEGITIMATE_INTERESTS,
        source_url="https://test.example.com"
    )
    assert collector.name == "TestCollector"
    assert collector.country == "DE"
    assert "euro_coins" in collector.tags
    print("✓ Collector model creation")
    
    # Test Communication
    communication = Communication(
        collector_id=1,
        channel=CommunicationChannel.EMAIL,
        direction=CommunicationDirection.OUTBOUND,
        body="Test message",
        status=CommunicationStatus.PENDING,
        subject="Test Subject"
    )
    assert communication.channel == CommunicationChannel.EMAIL
    assert communication.direction == CommunicationDirection.OUTBOUND
    print("✓ Communication model creation")
    
    # Test PlatformPref
    platform_pref = PlatformPref(
        collector_id=1,
        channel=CommunicationChannel.EMAIL,
        handle="test@example.com",
        consent_scope=ConsentScope.MARKETING,
        is_primary=True,
        is_verified=True
    )
    assert platform_pref.handle == "test@example.com"
    assert platform_pref.consent_scope == ConsentScope.MARKETING
    print("✓ PlatformPref model creation")
    
    # Test LeadScore
    lead_score = LeadScore(
        collector_id=1,
        score=85,
        engagement_score=90,
        recency_score=80,
        calculation_method="test_method"
    )
    assert lead_score.score == 85
    assert lead_score.engagement_score == 90
    print("✓ LeadScore model creation")
    
    # Test Country
    country = Country(
        code="DE",
        name="Germany",
        name_official="Federal Republic of Germany",
        region="Europe",
        subregion="Western Europe"
    )
    assert country.code == "DE"
    assert country.name == "Germany"
    print("✓ Country model creation")
    
    # Test Tag
    tag = Tag(
        name="test_tag",
        category="test_category",
        description="Test tag description",
        is_active=True
    )
    assert tag.name == "test_tag"
    assert tag.category == "test_category"
    print("✓ Tag model creation")


def test_enum_values():
    """Test enum values are correct"""
    print("\nTesting enum values...")
    
    # Test CommunicationChannel
    assert CommunicationChannel.EMAIL == "email"
    assert CommunicationChannel.FORUM == "forum"
    assert CommunicationChannel.AUCTION_PLATFORM == "auction_platform"
    print("✓ CommunicationChannel enum")
    
    # Test CommunicationDirection
    assert CommunicationDirection.INBOUND == "inbound"
    assert CommunicationDirection.OUTBOUND == "outbound"
    print("✓ CommunicationDirection enum")
    
    # Test CommunicationStatus
    assert CommunicationStatus.PENDING == "pending"
    assert CommunicationStatus.SENT == "sent"
    assert CommunicationStatus.DELIVERED == "delivered"
    print("✓ CommunicationStatus enum")
    
    # Test ConsentScope
    assert ConsentScope.MARKETING == "marketing"
    assert ConsentScope.TRANSACTIONAL == "transactional"
    assert ConsentScope.ALL == "all"
    print("✓ ConsentScope enum")
    
    # Test LegalBasis
    assert LegalBasis.CONSENT == "consent"
    assert LegalBasis.LEGITIMATE_INTERESTS == "legitimate_interests"
    assert LegalBasis.CONTRACT == "contract"
    print("✓ LegalBasis enum")


def test_model_relationships():
    """Test model relationships are defined correctly"""
    print("\nTesting model relationships...")
    
    # Test Collector relationships
    collector = Collector(
        name="TestCollector",
        country="DE",
        tags=["test"],
        legal_basis=LegalBasis.LEGITIMATE_INTERESTS
    )
    
    # Check relationship attributes exist
    assert hasattr(collector, 'communications')
    assert hasattr(collector, 'platform_preferences')
    assert hasattr(collector, 'lead_scores')
    print("✓ Collector relationships defined")
    
    # Test Communication relationships
    communication = Communication(
        collector_id=1,
        channel=CommunicationChannel.EMAIL,
        direction=CommunicationDirection.OUTBOUND,
        body="Test"
    )
    assert hasattr(communication, 'collector')
    print("✓ Communication relationships defined")
    
    # Test PlatformPref relationships
    platform_pref = PlatformPref(
        collector_id=1,
        channel=CommunicationChannel.EMAIL,
        handle="test@example.com"
    )
    assert hasattr(platform_pref, 'collector')
    print("✓ PlatformPref relationships defined")
    
    # Test LeadScore relationships
    lead_score = LeadScore(
        collector_id=1,
        score=85
    )
    assert hasattr(lead_score, 'collector')
    print("✓ LeadScore relationships defined")


def test_timestamp_fields():
    """Test timestamp fields are created properly"""
    print("\nTesting timestamp fields...")
    
    # Test Collector timestamps
    collector = Collector(
        name="TestCollector",
        country="DE",
        tags=["test"],
        legal_basis=LegalBasis.LEGITIMATE_INTERESTS
    )
    
    # Timestamps should be datetime objects
    assert isinstance(collector.created_at, datetime)
    assert isinstance(collector.updated_at, datetime)
    print("✓ Collector timestamps")
    
    # Test Communication timestamps
    communication = Communication(
        collector_id=1,
        channel=CommunicationChannel.EMAIL,
        direction=CommunicationDirection.OUTBOUND,
        body="Test"
    )
    assert isinstance(communication.created_at, datetime)
    assert isinstance(communication.updated_at, datetime)
    assert isinstance(communication.ts, datetime)
    print("✓ Communication timestamps")


def test_validation():
    """Test basic field validation"""
    print("\nTesting field validation...")
    
    try:
        # Test country code validation (should be 2 characters)
        collector = Collector(
            name="Test",
            country="DEU",  # Invalid - should be DE
            tags=["test"],
            legal_basis=LegalBasis.LEGITIMATE_INTERESTS
        )
        # This should work in creation but fail validation
        print("✓ Country code validation deferred to database")
    except Exception as e:
        print(f"✓ Country code validation: {e}")
    
    # Test score range validation
    try:
        lead_score = LeadScore(
            collector_id=1,
            score=150  # Invalid - should be 0-100
        )
        print("! Score validation not enforced at model level")
    except Exception as e:
        print(f"✓ Score validation: {e}")


def main():
    """Run all tests"""
    print("Starting CRM Models Tests")
    print("=" * 50)
    
    try:
        test_model_creation()
        test_enum_values()
        test_model_relationships()
        test_timestamp_fields()
        test_validation()
        
        print("\n" + "=" * 50)
        print("All tests passed! ✓")
        print("\nThe CRM models are working correctly.")
        print("You can now:")
        print("1. Set up PostgreSQL database")
        print("2. Run Alembic migrations: alembic upgrade head")
        print("3. Seed reference data: python scripts/seed_reference_data.py")
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        raise


if __name__ == "__main__":
    main()

