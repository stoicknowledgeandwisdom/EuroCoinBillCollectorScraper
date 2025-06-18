#!/usr/bin/env python3
"""
Unit Tests for CRM Models

Comprehensive unit tests for all CRM models including:
- Model validation
- Relationship handling
- Enum validation
- Edge cases and error conditions
"""

import pytest
from datetime import datetime, timedelta
from typing import List
from sqlmodel import Session, select
from sqlalchemy.exc import IntegrityError

from src.crm.models import (
    Collector, Communication, PlatformPref, LeadScore, Country, Tag,
    CommunicationChannel, CommunicationDirection, CommunicationStatus,
    ConsentScope, LegalBasis
)


class TestCollectorModel:
    """Test cases for the Collector model."""

    def test_collector_creation(self, test_db_session, sample_collector_data):
        """Test basic collector creation."""
        collector = Collector(**sample_collector_data)
        test_db_session.add(collector)
        test_db_session.commit()
        
        assert collector.id is not None
        assert collector.name == sample_collector_data["name"]
        assert collector.country == sample_collector_data["country"]
        assert collector.tags == sample_collector_data["tags"]
        assert collector.legal_basis == sample_collector_data["legal_basis"]
        assert collector.created_at is not None
        assert collector.updated_at is not None

    def test_collector_validation_country_code(self, test_db_session):
        """Test country code validation."""
        # Valid 2-character country code
        collector = Collector(
            name="Test",
            country="DE",
            legal_basis=LegalBasis.LEGITIMATE_INTERESTS
        )
        test_db_session.add(collector)
        test_db_session.commit()
        assert collector.country == "DE"

    def test_collector_tags_handling(self, test_db_session):
        """Test tags array handling."""
        collector = Collector(
            name="Test",
            country="DE",
            tags=["euro_coins", "commemorative", "rare"],
            legal_basis=LegalBasis.LEGITIMATE_INTERESTS
        )
        test_db_session.add(collector)
        test_db_session.commit()
        
        assert len(collector.tags) == 3
        assert "euro_coins" in collector.tags
        assert "commemorative" in collector.tags
        assert "rare" in collector.tags

    def test_collector_empty_tags(self, test_db_session):
        """Test collector with empty tags."""
        collector = Collector(
            name="Test",
            country="DE",
            tags=[],
            legal_basis=LegalBasis.LEGITIMATE_INTERESTS
        )
        test_db_session.add(collector)
        test_db_session.commit()
        
        assert collector.tags == []

    def test_collector_legal_basis_enum(self, test_db_session):
        """Test legal basis enum validation."""
        for legal_basis in LegalBasis:
            collector = Collector(
                name=f"Test_{legal_basis.value}",
                country="DE",
                legal_basis=legal_basis
            )
            test_db_session.add(collector)
            test_db_session.commit()
            assert collector.legal_basis == legal_basis

    def test_collector_relationships(self, test_db_session, sample_collector):
        """Test collector relationships are properly defined."""
        assert hasattr(sample_collector, 'communications')
        assert hasattr(sample_collector, 'platform_preferences')
        assert hasattr(sample_collector, 'lead_scores')
        
        # Should start with empty relationships
        assert len(sample_collector.communications) == 0
        assert len(sample_collector.platform_preferences) == 0
        assert len(sample_collector.lead_scores) == 0

    def test_collector_source_url_optional(self, test_db_session):
        """Test that source_url is optional."""
        collector = Collector(
            name="Test",
            country="DE",
            legal_basis=LegalBasis.LEGITIMATE_INTERESTS
        )
        test_db_session.add(collector)
        test_db_session.commit()
        
        assert collector.source_url is None

    def test_collector_timestamps(self, test_db_session):
        """Test that timestamps are automatically set."""
        before_creation = datetime.utcnow()
        
        collector = Collector(
            name="Test",
            country="DE",
            legal_basis=LegalBasis.LEGITIMATE_INTERESTS
        )
        test_db_session.add(collector)
        test_db_session.commit()
        
        after_creation = datetime.utcnow()
        
        assert before_creation <= collector.created_at <= after_creation
        assert before_creation <= collector.updated_at <= after_creation


class TestCommunicationModel:
    """Test cases for the Communication model."""

    def test_communication_creation(self, test_db_session, sample_collector, sample_communication_data):
        """Test basic communication creation."""
        communication_data = sample_communication_data.copy()
        communication_data["collector_id"] = sample_collector.id
        
        communication = Communication(**communication_data)
        test_db_session.add(communication)
        test_db_session.commit()
        
        assert communication.id is not None
        assert communication.collector_id == sample_collector.id
        assert communication.channel == sample_communication_data["channel"]
        assert communication.direction == sample_communication_data["direction"]
        assert communication.body == sample_communication_data["body"]
        assert communication.status == sample_communication_data["status"]

    def test_communication_channel_enum(self, test_db_session, sample_collector):
        """Test communication channel enum validation."""
        for channel in CommunicationChannel:
            communication = Communication(
                collector_id=sample_collector.id,
                channel=channel,
                direction=CommunicationDirection.OUTBOUND,
                body=f"Test message via {channel.value}"
            )
            test_db_session.add(communication)
            test_db_session.commit()
            assert communication.channel == channel

    def test_communication_direction_enum(self, test_db_session, sample_collector):
        """Test communication direction enum validation."""
        for direction in CommunicationDirection:
            communication = Communication(
                collector_id=sample_collector.id,
                channel=CommunicationChannel.EMAIL,
                direction=direction,
                body=f"Test {direction.value} message"
            )
            test_db_session.add(communication)
            test_db_session.commit()
            assert communication.direction == direction

    def test_communication_status_enum(self, test_db_session, sample_collector):
        """Test communication status enum validation."""
        for status in CommunicationStatus:
            communication = Communication(
                collector_id=sample_collector.id,
                channel=CommunicationChannel.EMAIL,
                direction=CommunicationDirection.OUTBOUND,
                body="Test message",
                status=status
            )
            test_db_session.add(communication)
            test_db_session.commit()
            assert communication.status == status

    def test_communication_optional_fields(self, test_db_session, sample_collector):
        """Test optional communication fields."""
        communication = Communication(
            collector_id=sample_collector.id,
            channel=CommunicationChannel.EMAIL,
            direction=CommunicationDirection.OUTBOUND,
            body="Test message",
            subject="Test Subject",
            thread_id="thread_123",
            external_id="ext_456",
            extra_metadata='{"key": "value"}'
        )
        test_db_session.add(communication)
        test_db_session.commit()
        
        assert communication.subject == "Test Subject"
        assert communication.thread_id == "thread_123"
        assert communication.external_id == "ext_456"
        assert communication.extra_metadata == '{"key": "value"}'

    def test_communication_relationship_to_collector(self, test_db_session, sample_collector):
        """Test communication relationship to collector."""
        communication = Communication(
            collector_id=sample_collector.id,
            channel=CommunicationChannel.EMAIL,
            direction=CommunicationDirection.OUTBOUND,
            body="Test message"
        )
        test_db_session.add(communication)
        test_db_session.commit()
        
        # Test relationship
        assert communication.collector.id == sample_collector.id
        assert communication.collector.name == sample_collector.name

    def test_communication_timestamp_fields(self, test_db_session, sample_collector):
        """Test communication timestamp fields."""
        before_creation = datetime.utcnow()
        
        communication = Communication(
            collector_id=sample_collector.id,
            channel=CommunicationChannel.EMAIL,
            direction=CommunicationDirection.OUTBOUND,
            body="Test message"
        )
        test_db_session.add(communication)
        test_db_session.commit()
        
        after_creation = datetime.utcnow()
        
        assert before_creation <= communication.ts <= after_creation
        assert before_creation <= communication.created_at <= after_creation
        assert before_creation <= communication.updated_at <= after_creation


class TestPlatformPrefModel:
    """Test cases for the PlatformPref model."""

    def test_platform_pref_creation(self, test_db_session, sample_collector):
        """Test basic platform preference creation."""
        platform_pref = PlatformPref(
            collector_id=sample_collector.id,
            channel=CommunicationChannel.EMAIL,
            handle="test@example.com",
            consent_scope=ConsentScope.MARKETING,
            is_primary=True,
            is_verified=True
        )
        test_db_session.add(platform_pref)
        test_db_session.commit()
        
        assert platform_pref.id is not None
        assert platform_pref.collector_id == sample_collector.id
        assert platform_pref.channel == CommunicationChannel.EMAIL
        assert platform_pref.handle == "test@example.com"
        assert platform_pref.consent_scope == ConsentScope.MARKETING
        assert platform_pref.is_primary is True
        assert platform_pref.is_verified is True

    def test_platform_pref_consent_scope_enum(self, test_db_session, sample_collector):
        """Test consent scope enum validation."""
        for scope in ConsentScope:
            platform_pref = PlatformPref(
                collector_id=sample_collector.id,
                channel=CommunicationChannel.EMAIL,
                handle=f"test_{scope.value}@example.com",
                consent_scope=scope
            )
            test_db_session.add(platform_pref)
            test_db_session.commit()
            assert platform_pref.consent_scope == scope

    def test_platform_pref_defaults(self, test_db_session, sample_collector):
        """Test platform preference default values."""
        platform_pref = PlatformPref(
            collector_id=sample_collector.id,
            channel=CommunicationChannel.EMAIL,
            handle="test@example.com"
        )
        test_db_session.add(platform_pref)
        test_db_session.commit()
        
        assert platform_pref.consent_scope == ConsentScope.TRANSACTIONAL
        assert platform_pref.is_primary is False
        assert platform_pref.is_verified is False
        assert platform_pref.is_active is True
        assert platform_pref.consent_date is None
        assert platform_pref.consent_ip is None

    def test_platform_pref_consent_tracking(self, test_db_session, sample_collector):
        """Test consent tracking fields."""
        consent_date = datetime.utcnow()
        consent_ip = "192.168.1.1"
        
        platform_pref = PlatformPref(
            collector_id=sample_collector.id,
            channel=CommunicationChannel.EMAIL,
            handle="test@example.com",
            consent_date=consent_date,
            consent_ip=consent_ip
        )
        test_db_session.add(platform_pref)
        test_db_session.commit()
        
        assert platform_pref.consent_date == consent_date
        assert platform_pref.consent_ip == consent_ip

    def test_platform_pref_relationship_to_collector(self, test_db_session, sample_collector):
        """Test platform preference relationship to collector."""
        platform_pref = PlatformPref(
            collector_id=sample_collector.id,
            channel=CommunicationChannel.EMAIL,
            handle="test@example.com"
        )
        test_db_session.add(platform_pref)
        test_db_session.commit()
        
        assert platform_pref.collector.id == sample_collector.id
        assert platform_pref.collector.name == sample_collector.name


class TestLeadScoreModel:
    """Test cases for the LeadScore model."""

    def test_lead_score_creation(self, test_db_session, sample_collector):
        """Test basic lead score creation."""
        lead_score = LeadScore(
            collector_id=sample_collector.id,
            score=85,
            engagement_score=90,
            recency_score=80,
            frequency_score=85,
            quality_score=90,
            calculation_method="weighted_average_v1"
        )
        test_db_session.add(lead_score)
        test_db_session.commit()
        
        assert lead_score.id is not None
        assert lead_score.collector_id == sample_collector.id
        assert lead_score.score == 85
        assert lead_score.engagement_score == 90
        assert lead_score.recency_score == 80
        assert lead_score.frequency_score == 85
        assert lead_score.quality_score == 90
        assert lead_score.calculation_method == "weighted_average_v1"

    def test_lead_score_range_validation(self, test_db_session, sample_collector):
        """Test score range validation (0-100)."""
        # Valid scores
        for score in [0, 50, 100]:
            lead_score = LeadScore(
                collector_id=sample_collector.id,
                score=score
            )
            test_db_session.add(lead_score)
            test_db_session.commit()
            assert lead_score.score == score

    def test_lead_score_optional_fields(self, test_db_session, sample_collector):
        """Test optional lead score fields."""
        lead_score = LeadScore(
            collector_id=sample_collector.id,
            score=75,
            factors_json='{"recency_days": 30, "interaction_count": 5}'
        )
        test_db_session.add(lead_score)
        test_db_session.commit()
        
        assert lead_score.factors_json == '{"recency_days": 30, "interaction_count": 5}'
        assert lead_score.engagement_score is None
        assert lead_score.calculation_method is None

    def test_lead_score_timestamp(self, test_db_session, sample_collector):
        """Test lead score timestamp handling."""
        before_creation = datetime.utcnow()
        
        lead_score = LeadScore(
            collector_id=sample_collector.id,
            score=75
        )
        test_db_session.add(lead_score)
        test_db_session.commit()
        
        after_creation = datetime.utcnow()
        
        assert before_creation <= lead_score.last_updated <= after_creation
        assert before_creation <= lead_score.created_at <= after_creation
        assert before_creation <= lead_score.updated_at <= after_creation

    def test_lead_score_relationship_to_collector(self, test_db_session, sample_collector):
        """Test lead score relationship to collector."""
        lead_score = LeadScore(
            collector_id=sample_collector.id,
            score=75
        )
        test_db_session.add(lead_score)
        test_db_session.commit()
        
        assert lead_score.collector.id == sample_collector.id
        assert lead_score.collector.name == sample_collector.name


class TestCountryModel:
    """Test cases for the Country model."""

    def test_country_creation(self, test_db_session):
        """Test basic country creation."""
        country = Country(
            code="DE",
            name="Germany",
            name_official="Federal Republic of Germany",
            region="Europe",
            subregion="Western Europe"
        )
        test_db_session.add(country)
        test_db_session.commit()
        
        assert country.code == "DE"
        assert country.name == "Germany"
        assert country.name_official == "Federal Republic of Germany"
        assert country.region == "Europe"
        assert country.subregion == "Western Europe"

    def test_country_minimal_creation(self, test_db_session):
        """Test country creation with minimal required fields."""
        country = Country(
            code="FR",
            name="France"
        )
        test_db_session.add(country)
        test_db_session.commit()
        
        assert country.code == "FR"
        assert country.name == "France"
        assert country.name_official is None
        assert country.region is None
        assert country.subregion is None

    def test_country_code_primary_key(self, test_db_session):
        """Test that country code serves as primary key."""
        country1 = Country(code="ES", name="Spain")
        test_db_session.add(country1)
        test_db_session.commit()
        
        # Attempt to create duplicate should fail
        country2 = Country(code="ES", name="Spain Duplicate")
        test_db_session.add(country2)
        
        with pytest.raises(IntegrityError):
            test_db_session.commit()


class TestTagModel:
    """Test cases for the Tag model."""

    def test_tag_creation(self, test_db_session):
        """Test basic tag creation."""
        tag = Tag(
            name="euro_coins",
            category="currency_type",
            description="Collectors interested in Euro coins",
            is_active=True
        )
        test_db_session.add(tag)
        test_db_session.commit()
        
        assert tag.id is not None
        assert tag.name == "euro_coins"
        assert tag.category == "currency_type"
        assert tag.description == "Collectors interested in Euro coins"
        assert tag.is_active is True
        assert tag.created_at is not None

    def test_tag_defaults(self, test_db_session):
        """Test tag default values."""
        tag = Tag(name="commemorative")
        test_db_session.add(tag)
        test_db_session.commit()
        
        assert tag.category is None
        assert tag.description is None
        assert tag.is_active is True

    def test_tag_unique_name(self, test_db_session):
        """Test that tag names must be unique."""
        tag1 = Tag(name="unique_tag")
        test_db_session.add(tag1)
        test_db_session.commit()
        
        # Attempt to create duplicate should fail
        tag2 = Tag(name="unique_tag")
        test_db_session.add(tag2)
        
        with pytest.raises(IntegrityError):
            test_db_session.commit()


class TestModelRelationships:
    """Test model relationships and cascading operations."""

    def test_collector_cascade_delete_communications(self, test_db_session, sample_collector):
        """Test that deleting collector cascades to communications."""
        # Create communication
        communication = Communication(
            collector_id=sample_collector.id,
            channel=CommunicationChannel.EMAIL,
            direction=CommunicationDirection.OUTBOUND,
            body="Test message"
        )
        test_db_session.add(communication)
        test_db_session.commit()
        
        communication_id = communication.id
        
        # Delete collector
        test_db_session.delete(sample_collector)
        test_db_session.commit()
        
        # Communication should be deleted
        deleted_communication = test_db_session.get(Communication, communication_id)
        assert deleted_communication is None

    def test_collector_cascade_delete_platform_prefs(self, test_db_session, sample_collector):
        """Test that deleting collector cascades to platform preferences."""
        # Create platform preference
        platform_pref = PlatformPref(
            collector_id=sample_collector.id,
            channel=CommunicationChannel.EMAIL,
            handle="test@example.com"
        )
        test_db_session.add(platform_pref)
        test_db_session.commit()
        
        platform_pref_id = platform_pref.id
        
        # Delete collector
        test_db_session.delete(sample_collector)
        test_db_session.commit()
        
        # Platform preference should be deleted
        deleted_platform_pref = test_db_session.get(PlatformPref, platform_pref_id)
        assert deleted_platform_pref is None

    def test_collector_cascade_delete_lead_scores(self, test_db_session, sample_collector):
        """Test that deleting collector cascades to lead scores."""
        # Create lead score
        lead_score = LeadScore(
            collector_id=sample_collector.id,
            score=75
        )
        test_db_session.add(lead_score)
        test_db_session.commit()
        
        lead_score_id = lead_score.id
        
        # Delete collector
        test_db_session.delete(sample_collector)
        test_db_session.commit()
        
        # Lead score should be deleted
        deleted_lead_score = test_db_session.get(LeadScore, lead_score_id)
        assert deleted_lead_score is None

    def test_collector_with_multiple_relationships(self, test_db_session, sample_collector):
        """Test collector with multiple related records."""
        # Create multiple communications
        for i in range(3):
            communication = Communication(
                collector_id=sample_collector.id,
                channel=CommunicationChannel.EMAIL,
                direction=CommunicationDirection.OUTBOUND,
                body=f"Test message {i}"
            )
            test_db_session.add(communication)
        
        # Create multiple platform preferences
        for channel in [CommunicationChannel.EMAIL, CommunicationChannel.WHATSAPP]:
            platform_pref = PlatformPref(
                collector_id=sample_collector.id,
                channel=channel,
                handle=f"test_{channel.value}@example.com"
            )
            test_db_session.add(platform_pref)
        
        # Create lead score
        lead_score = LeadScore(
            collector_id=sample_collector.id,
            score=85
        )
        test_db_session.add(lead_score)
        
        test_db_session.commit()
        
        # Refresh to get relationships
        test_db_session.refresh(sample_collector)
        
        assert len(sample_collector.communications) == 3
        assert len(sample_collector.platform_preferences) == 2
        assert len(sample_collector.lead_scores) == 1


class TestEnumValidation:
    """Test enum validation and values."""

    def test_communication_channel_values(self):
        """Test CommunicationChannel enum values."""
        expected_values = {
            "email", "phone", "sms", "whatsapp", "telegram",
            "facebook", "instagram", "linkedin", "twitter",
            "forum", "website", "auction_platform"
        }
        actual_values = {channel.value for channel in CommunicationChannel}
        assert actual_values == expected_values

    def test_communication_direction_values(self):
        """Test CommunicationDirection enum values."""
        expected_values = {"inbound", "outbound"}
        actual_values = {direction.value for direction in CommunicationDirection}
        assert actual_values == expected_values

    def test_communication_status_values(self):
        """Test CommunicationStatus enum values."""
        expected_values = {
            "pending", "sent", "delivered", "read", "replied", "failed", "bounced"
        }
        actual_values = {status.value for status in CommunicationStatus}
        assert actual_values == expected_values

    def test_consent_scope_values(self):
        """Test ConsentScope enum values."""
        expected_values = {"marketing", "transactional", "analytics", "profiling", "all"}
        actual_values = {scope.value for scope in ConsentScope}
        assert actual_values == expected_values

    def test_legal_basis_values(self):
        """Test LegalBasis enum values."""
        expected_values = {
            "consent", "contract", "legal_obligation",
            "vital_interests", "public_task", "legitimate_interests"
        }
        actual_values = {basis.value for basis in LegalBasis}
        assert actual_values == expected_values


class TestModelValidationEdgeCases:
    """Test model validation edge cases."""

    def test_empty_string_fields(self, test_db_session):
        """Test handling of empty string fields."""
        collector = Collector(
            name="",  # Empty name should be allowed
            country="DE",
            legal_basis=LegalBasis.LEGITIMATE_INTERESTS
        )
        test_db_session.add(collector)
        test_db_session.commit()
        assert collector.name == ""

    def test_unicode_characters(self, test_db_session):
        """Test handling of Unicode characters."""
        collector = Collector(
            name="Müller 🪙 Collector",
            country="DE",
            tags=["euro_coins", "münzen", "🇩🇪"],
            legal_basis=LegalBasis.LEGITIMATE_INTERESTS
        )
        test_db_session.add(collector)
        test_db_session.commit()
        
        assert "Müller 🪙 Collector" in collector.name
        assert "münzen" in collector.tags
        assert "🇩🇪" in collector.tags

    def test_very_long_strings(self, test_db_session):
        """Test handling of very long strings within limits."""
        long_name = "X" * 254  # Just under the 255 limit
        collector = Collector(
            name=long_name,
            country="DE",
            legal_basis=LegalBasis.LEGITIMATE_INTERESTS
        )
        test_db_session.add(collector)
        test_db_session.commit()
        assert collector.name == long_name

