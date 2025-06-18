"""
Lead Scoring System for CRM
============================

Implements advanced lead scoring using:
- NLP sentiment analysis via HuggingFace "distiluse-base-multilingual" embeddings
- Engagement weight calculation (reply_time, message_length, channel)
- Domain authority scoring for email addresses
- Webhook notifications to UI for hot leads

The scoring system analyzes communication patterns and content to identify
high-potential leads automatically.
"""

import asyncio
import json
import logging
import re
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, asdict
from email.utils import parseaddr
from urllib.parse import urlparse

import aiohttp
import numpy as np
from sqlmodel import Session, select, or_
from sentence_transformers import SentenceTransformer

from .models import (
    Collector, Communication, LeadScore, PlatformPref,
    CommunicationChannel, CommunicationDirection, CommunicationStatus
)
from .database import get_db_session

logger = logging.getLogger(__name__)


@dataclass
class ScoringFactors:
    """Detailed scoring factors for transparency and debugging"""
    sentiment_score: float = 0.0
    engagement_score: float = 0.0  
    recency_score: float = 0.0
    frequency_score: float = 0.0
    quality_score: float = 0.0
    domain_authority_score: float = 0.0
    channel_weight: float = 1.0
    total_score: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON storage"""
        return asdict(self)


@dataclass
class WebhookPayload:
    """Payload structure for webhook notifications"""
    collector_id: int
    score: int
    score_change: int
    factors: Dict[str, Any]
    timestamp: datetime
    is_hot_lead: bool
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            "collector_id": self.collector_id,
            "score": self.score,
            "score_change": self.score_change,
            "factors": self.factors,
            "timestamp": self.timestamp.isoformat(),
            "is_hot_lead": self.is_hot_lead
        }


class SentimentAnalyzer:
    """NLP sentiment analyzer using HuggingFace embeddings"""
    
    def __init__(self):
        self.model_name = "distiluse-base-multilingual-cased"
        self.model = None
        self._positive_keywords = [
            "interested", "buy", "purchase", "collect", "collection", "want", "need",
            "valuable", "rare", "special", "invest", "investment", "budget", "price",
            "excellent", "perfect", "beautiful", "amazing", "love", "fantastic"
        ]
        self._negative_keywords = [
            "not interested", "no thanks", "spam", "stop", "unsubscribe", "busy",
            "expensive", "overpriced", "fake", "scam", "poor quality", "damaged"
        ]
    
    async def initialize(self):
        """Initialize the sentence transformer model"""
        if self.model is None:
            try:
                # Load model in a separate thread to avoid blocking
                loop = asyncio.get_event_loop()
                self.model = await loop.run_in_executor(
                    None, SentenceTransformer, self.model_name
                )
                logger.info(f"Loaded sentiment model: {self.model_name}")
            except Exception as e:
                logger.error(f"Failed to load sentiment model: {e}")
                # Fallback to keyword-based analysis
                self.model = None
    
    async def analyze_sentiment(self, text: str) -> Tuple[float, Dict[str, Any]]:
        """
        Analyze sentiment of text using embeddings or keyword fallback
        
        Args:
            text: Text to analyze
            
        Returns:
            Tuple of (sentiment_score, analysis_details)
            sentiment_score: Float between 0.0-1.0 (0=negative, 0.5=neutral, 1.0=positive)
        """
        if not text or not text.strip():
            return 0.5, {"method": "empty_text", "score": 0.5}
        
        text = text.lower().strip()
        
        if self.model:
            return await self._embedding_sentiment(text)
        else:
            return self._keyword_sentiment(text)
    
    async def _embedding_sentiment(self, text: str) -> Tuple[float, Dict[str, Any]]:
        """Analyze sentiment using sentence embeddings"""
        try:
            # Create positive and negative reference sentences
            positive_refs = [
                "I am very interested in buying this collection",
                "This looks valuable and I want to purchase it",
                "I love collecting these items"
            ]
            negative_refs = [
                "I am not interested in this offer",
                "This is too expensive for me",
                "I don't want to buy anything"
            ]
            
            # Get embeddings in executor to avoid blocking
            loop = asyncio.get_event_loop()
            
            async def get_embeddings():
                text_embedding = await loop.run_in_executor(
                    None, self.model.encode, [text]
                )
                pos_embeddings = await loop.run_in_executor(
                    None, self.model.encode, positive_refs
                )
                neg_embeddings = await loop.run_in_executor(
                    None, self.model.encode, negative_refs
                )
                return text_embedding[0], pos_embeddings, neg_embeddings
            
            text_emb, pos_embs, neg_embs = await get_embeddings()
            
            # Calculate cosine similarities
            pos_similarities = [
                np.dot(text_emb, pos_emb) / (np.linalg.norm(text_emb) * np.linalg.norm(pos_emb))
                for pos_emb in pos_embs
            ]
            neg_similarities = [
                np.dot(text_emb, neg_emb) / (np.linalg.norm(text_emb) * np.linalg.norm(neg_emb))
                for neg_emb in neg_embs
            ]
            
            avg_pos_sim = np.mean(pos_similarities)
            avg_neg_sim = np.mean(neg_similarities)
            
            # Convert to 0-1 scale (sigmoid-like transformation)
            # Higher positive similarity = higher score
            # Higher negative similarity = lower score
            sentiment_score = max(0.0, min(1.0, 0.5 + (avg_pos_sim - avg_neg_sim) * 0.5))
            
            return sentiment_score, {
                "method": "embedding",
                "pos_similarity": float(avg_pos_sim),
                "neg_similarity": float(avg_neg_sim),
                "score": sentiment_score
            }
            
        except Exception as e:
            logger.error(f"Embedding sentiment analysis failed: {e}")
            return self._keyword_sentiment(text)
    
    def _keyword_sentiment(self, text: str) -> Tuple[float, Dict[str, Any]]:
        """Fallback keyword-based sentiment analysis"""
        positive_count = sum(1 for keyword in self._positive_keywords if keyword in text)
        negative_count = sum(1 for keyword in self._negative_keywords if keyword in text)
        
        if positive_count == 0 and negative_count == 0:
            # Check for question marks (engagement indicators)
            question_count = text.count('?')
            exclamation_count = text.count('!')
            
            if question_count > 0 or exclamation_count > 0:
                sentiment_score = 0.6  # Slightly positive for engagement
            else:
                sentiment_score = 0.5  # Neutral
        else:
            # Calculate ratio-based score
            total_indicators = positive_count + negative_count
            sentiment_score = positive_count / total_indicators if total_indicators > 0 else 0.5
        
        return sentiment_score, {
            "method": "keyword",
            "positive_keywords": positive_count,
            "negative_keywords": negative_count,
            "score": sentiment_score
        }


class DomainAuthorityAnalyzer:
    """Analyzes domain authority for email addresses"""
    
    # High-authority domains (business/professional)
    HIGH_AUTHORITY_DOMAINS = {
        'gmail.com': 0.7, 'outlook.com': 0.6, 'hotmail.com': 0.5,
        'yahoo.com': 0.5, 'apple.com': 0.8, 'me.com': 0.7,
        'protonmail.com': 0.8, 'fastmail.com': 0.8
    }
    
    # Government and educational domains get high scores
    HIGH_AUTHORITY_TLDS = {'.gov', '.edu', '.mil', '.org'}
    
    def analyze_domain_authority(self, email: str) -> Tuple[float, Dict[str, Any]]:
        """
        Analyze domain authority of email address
        
        Args:
            email: Email address to analyze
            
        Returns:
            Tuple of (authority_score, analysis_details)
            authority_score: Float between 0.0-1.0
        """
        if not email or '@' not in email:
            return 0.0, {"error": "invalid_email", "score": 0.0}
        
        try:
            name, domain = parseaddr(email)[1].split('@')
            domain = domain.lower()
            
            # Check known high-authority domains
            if domain in self.HIGH_AUTHORITY_DOMAINS:
                score = self.HIGH_AUTHORITY_DOMAINS[domain]
                return score, {
                    "domain": domain,
                    "type": "known_provider",
                    "score": score
                }
            
            # Check TLD-based authority
            for tld in self.HIGH_AUTHORITY_TLDS:
                if domain.endswith(tld):
                    score = 0.9
                    return score, {
                        "domain": domain,
                        "type": "high_authority_tld",
                        "tld": tld,
                        "score": score
                    }
            
            # Custom domain analysis
            if '.' in domain:
                parts = domain.split('.')
                if len(parts) >= 2:
                    # Corporate domains (non-free email providers)
                    # Heuristic: longer domains are often more professional
                    base_score = 0.6 if len(parts) == 2 else 0.7
                    
                    # Bonus for certain patterns
                    if any(word in domain for word in ['corp', 'company', 'inc', 'ltd', 'gmbh']):
                        base_score += 0.1
                    
                    score = min(0.9, base_score)
                    return score, {
                        "domain": domain,
                        "type": "custom_domain",
                        "score": score
                    }
            
            # Default for unknown domains
            return 0.4, {
                "domain": domain,
                "type": "unknown",
                "score": 0.4
            }
            
        except Exception as e:
            logger.error(f"Domain authority analysis failed for {email}: {e}")
            return 0.3, {"error": str(e), "score": 0.3}


class EngagementAnalyzer:
    """Analyzes engagement patterns from communications"""
    
    # Channel weights (importance multipliers)
    CHANNEL_WEIGHTS = {
        CommunicationChannel.EMAIL: 1.0,
        CommunicationChannel.PHONE: 1.2,
        CommunicationChannel.WHATSAPP: 0.9,
        CommunicationChannel.TELEGRAM: 0.8,
        CommunicationChannel.SMS: 0.7,
        CommunicationChannel.LINKEDIN: 1.1,
        CommunicationChannel.FACEBOOK: 0.6,
        CommunicationChannel.INSTAGRAM: 0.5,
        CommunicationChannel.TWITTER: 0.4,
        CommunicationChannel.FORUM: 0.8,
        CommunicationChannel.WEBSITE: 0.9,
        CommunicationChannel.AUCTION_PLATFORM: 1.3
    }
    
    def analyze_engagement(self, communications: List[Communication]) -> Tuple[float, Dict[str, Any]]:
        """
        Analyze engagement based on communication patterns
        
        Args:
            communications: List of communications to analyze
            
        Returns:
            Tuple of (engagement_score, analysis_details)
            engagement_score: Float between 0.0-1.0
        """
        if not communications:
            return 0.0, {"error": "no_communications", "score": 0.0}
        
        # Separate inbound and outbound communications
        inbound = [c for c in communications if c.direction == CommunicationDirection.INBOUND]
        outbound = [c for c in communications if c.direction == CommunicationDirection.OUTBOUND]
        
        if not inbound and not outbound:
            return 0.0, {"error": "no_valid_communications", "score": 0.0}
        
        # Calculate reply time scores
        reply_time_score = self._calculate_reply_time_score(inbound, outbound)
        
        # Calculate message length scores
        length_score = self._calculate_message_length_score(inbound)
        
        # Calculate channel diversity and preference scores
        channel_score = self._calculate_channel_score(communications)
        
        # Calculate frequency score
        frequency_score = self._calculate_frequency_score(communications)
        
        # Weighted average
        engagement_score = (
            reply_time_score * 0.3 +
            length_score * 0.25 +
            channel_score * 0.25 +
            frequency_score * 0.2
        )
        
        return engagement_score, {
            "reply_time_score": reply_time_score,
            "length_score": length_score,
            "channel_score": channel_score,
            "frequency_score": frequency_score,
            "total_score": engagement_score,
            "inbound_count": len(inbound),
            "outbound_count": len(outbound)
        }
    
    def _calculate_reply_time_score(self, inbound: List[Communication], 
                                  outbound: List[Communication]) -> float:
        """Calculate score based on reply times"""
        if not inbound or not outbound:
            return 0.5  # Neutral if no conversation flow
        
        reply_times = []
        
        # Find reply pairs (outbound after inbound)
        for out_msg in outbound:
            # Find the most recent inbound message before this outbound
            relevant_inbound = [
                in_msg for in_msg in inbound 
                if in_msg.ts < out_msg.ts
            ]
            
            if relevant_inbound:
                latest_inbound = max(relevant_inbound, key=lambda x: x.ts)
                reply_time = (out_msg.ts - latest_inbound.ts).total_seconds() / 3600  # hours
                reply_times.append(reply_time)
        
        if not reply_times:
            return 0.3  # No clear reply pattern
        
        avg_reply_time = sum(reply_times) / len(reply_times)
        
        # Score based on reply speed (faster = more engaged)
        if avg_reply_time <= 1:  # Within 1 hour
            return 1.0
        elif avg_reply_time <= 6:  # Within 6 hours
            return 0.8
        elif avg_reply_time <= 24:  # Within 1 day
            return 0.6
        elif avg_reply_time <= 72:  # Within 3 days
            return 0.4
        else:
            return 0.2
    
    def _calculate_message_length_score(self, inbound: List[Communication]) -> float:
        """Calculate score based on message lengths (longer = more engaged)"""
        if not inbound:
            return 0.3
        
        lengths = [len(msg.body) for msg in inbound]
        avg_length = sum(lengths) / len(lengths)
        
        # Score based on average message length
        if avg_length >= 200:  # Detailed messages
            return 1.0
        elif avg_length >= 100:  # Medium messages
            return 0.8
        elif avg_length >= 50:   # Short but substantial
            return 0.6
        elif avg_length >= 20:   # Brief messages
            return 0.4
        else:                    # Very short (likely low engagement)
            return 0.2
    
    def _calculate_channel_score(self, communications: List[Communication]) -> float:
        """Calculate score based on communication channels used"""
        if not communications:
            return 0.0
        
        # Get unique channels and their weights
        channels_used = set(comm.channel for comm in communications)
        channel_weights = [self.CHANNEL_WEIGHTS.get(channel, 0.5) for channel in channels_used]
        
        if not channel_weights:
            return 0.5
        
        # Higher weight channels indicate more serious engagement
        avg_channel_weight = sum(channel_weights) / len(channel_weights)
        
        # Bonus for using multiple channels (indicates commitment)
        channel_diversity_bonus = min(0.2, len(channels_used) * 0.05)
        
        return min(1.0, avg_channel_weight + channel_diversity_bonus)
    
    def _calculate_frequency_score(self, communications: List[Communication]) -> float:
        """Calculate score based on communication frequency"""
        if not communications:
            return 0.0
        
        # Get time range of communications
        timestamps = [comm.ts for comm in communications]
        if len(timestamps) == 1:
            return 0.5  # Single communication
        
        time_range = (max(timestamps) - min(timestamps)).days
        if time_range == 0:
            time_range = 1  # Same day communications
        
        communications_per_day = len(communications) / time_range
        
        # Score based on frequency
        if communications_per_day >= 2:     # Multiple per day
            return 1.0
        elif communications_per_day >= 1:   # Daily
            return 0.9
        elif communications_per_day >= 0.5: # Every other day
            return 0.7
        elif communications_per_day >= 0.2: # Weekly
            return 0.5
        else:                               # Less frequent
            return 0.3


class LeadScoringEngine:
    """Main lead scoring engine that coordinates all scoring components"""
    
    def __init__(self):
        self.sentiment_analyzer = SentimentAnalyzer()
        self.domain_analyzer = DomainAuthorityAnalyzer()
        self.engagement_analyzer = EngagementAnalyzer()
        self.webhook_url = None
        self.hot_lead_threshold = 75  # Score threshold for hot leads
    
    async def initialize(self, webhook_url: Optional[str] = None):
        """Initialize the scoring engine"""
        await self.sentiment_analyzer.initialize()
        self.webhook_url = webhook_url
        logger.info("Lead scoring engine initialized")
    
    async def score_collector(self, collector_id: int, session: Session) -> Optional[LeadScore]:
        """
        Score a collector based on all available data
        
        Args:
            collector_id: ID of collector to score
            session: Database session
            
        Returns:
            Updated LeadScore object or None if scoring failed
        """
        try:
            # Get collector and communications
            collector = session.get(Collector, collector_id)
            if not collector:
                logger.error(f"Collector {collector_id} not found")
                return None
            
            # Get all communications for this collector
            stmt = select(Communication).where(Communication.collector_id == collector_id)
            communications = session.exec(stmt).all()
            
            # Get platform preferences (for email domain analysis)
            stmt = select(PlatformPref).where(PlatformPref.collector_id == collector_id)
            platform_prefs = session.exec(stmt).all()
            
            # Initialize scoring factors
            factors = ScoringFactors()
            
            # 1. Sentiment Analysis
            if communications:
                sentiment_scores = []
                for comm in communications:
                    if comm.direction == CommunicationDirection.INBOUND and comm.body:
                        score, details = await self.sentiment_analyzer.analyze_sentiment(comm.body)
                        sentiment_scores.append(score)
                
                factors.sentiment_score = sum(sentiment_scores) / len(sentiment_scores) if sentiment_scores else 0.5
            
            # 2. Engagement Analysis
            engagement_score, engagement_details = self.engagement_analyzer.analyze_engagement(communications)
            factors.engagement_score = engagement_score
            
            # 3. Domain Authority (for emails)
            email_prefs = [p for p in platform_prefs if p.channel == CommunicationChannel.EMAIL]
            if email_prefs:
                domain_scores = []
                for pref in email_prefs:
                    score, details = self.domain_analyzer.analyze_domain_authority(pref.handle)
                    domain_scores.append(score)
                factors.domain_authority_score = max(domain_scores) if domain_scores else 0.0
            
            # 4. Recency Score (based on latest communication)
            if communications:
                latest_comm = max(communications, key=lambda x: x.ts)
                days_since = (datetime.utcnow() - latest_comm.ts).days
                
                if days_since <= 1:
                    factors.recency_score = 1.0
                elif days_since <= 7:
                    factors.recency_score = 0.8
                elif days_since <= 30:
                    factors.recency_score = 0.6
                elif days_since <= 90:
                    factors.recency_score = 0.4
                else:
                    factors.recency_score = 0.2
            
            # 5. Frequency Score (communication frequency)
            if len(communications) >= 2:
                time_span_days = (max(comm.ts for comm in communications) - 
                                min(comm.ts for comm in communications)).days or 1
                frequency = len(communications) / time_span_days
                
                if frequency >= 1:      # Daily or more
                    factors.frequency_score = 1.0
                elif frequency >= 0.5:  # Every other day
                    factors.frequency_score = 0.8
                elif frequency >= 0.2:  # Weekly
                    factors.frequency_score = 0.6
                elif frequency >= 0.1:  # Every 10 days
                    factors.frequency_score = 0.4
                else:
                    factors.frequency_score = 0.2
            else:
                factors.frequency_score = 0.3  # Single or no communications
            
            # 6. Quality Score (combination of message quality indicators)
            quality_indicators = []
            
            # Professional communication channels
            professional_channels = {
                CommunicationChannel.EMAIL, CommunicationChannel.LINKEDIN,
                CommunicationChannel.PHONE, CommunicationChannel.AUCTION_PLATFORM
            }
            has_professional = any(c.channel in professional_channels for c in communications)
            if has_professional:
                quality_indicators.append(0.8)
            
            # Verified contact methods
            verified_prefs = [p for p in platform_prefs if p.is_verified]
            if verified_prefs:
                quality_indicators.append(0.7)
            
            # Response to outbound communications
            has_responses = any(c.direction == CommunicationDirection.INBOUND for c in communications)
            if has_responses:
                quality_indicators.append(0.9)
            
            factors.quality_score = sum(quality_indicators) / len(quality_indicators) if quality_indicators else 0.5
            
            # 7. Channel Weight (based on preferred channels)
            if communications:
                channel_weights = [
                    self.engagement_analyzer.CHANNEL_WEIGHTS.get(c.channel, 0.5)
                    for c in communications
                ]
                factors.channel_weight = sum(channel_weights) / len(channel_weights)
            
            # Calculate final score (weighted average)
            final_score = (
                factors.sentiment_score * 20 +      # 20% sentiment
                factors.engagement_score * 25 +     # 25% engagement  
                factors.recency_score * 15 +        # 15% recency
                factors.frequency_score * 15 +      # 15% frequency
                factors.quality_score * 15 +        # 15% quality
                factors.domain_authority_score * 10 # 10% domain authority
            ) * factors.channel_weight  # Apply channel weight multiplier
            
            factors.total_score = max(0, min(100, int(final_score)))
            
            # Update or create LeadScore record
            stmt = select(LeadScore).where(LeadScore.collector_id == collector_id)
            existing_score = session.exec(stmt).first()
            
            if existing_score:
                old_score = existing_score.score
                existing_score.score = factors.total_score
                existing_score.engagement_score = int(factors.engagement_score * 100)
                existing_score.recency_score = int(factors.recency_score * 100)
                existing_score.frequency_score = int(factors.frequency_score * 100)
                existing_score.quality_score = int(factors.quality_score * 100)
                existing_score.last_updated = datetime.utcnow()
                existing_score.calculation_method = "nlp_engagement_v1"
                existing_score.factors_json = json.dumps(factors.to_dict())
                
                lead_score = existing_score
                score_change = factors.total_score - old_score
            else:
                lead_score = LeadScore(
                    collector_id=collector_id,
                    score=factors.total_score,
                    engagement_score=int(factors.engagement_score * 100),
                    recency_score=int(factors.recency_score * 100),
                    frequency_score=int(factors.frequency_score * 100),
                    quality_score=int(factors.quality_score * 100),
                    calculation_method="nlp_engagement_v1",
                    factors_json=json.dumps(factors.to_dict())
                )
                session.add(lead_score)
                score_change = factors.total_score
            
            session.commit()
            session.refresh(lead_score)
            
            # Trigger webhook for hot leads
            is_hot_lead = factors.total_score >= self.hot_lead_threshold
            if is_hot_lead or abs(score_change) >= 10:  # Hot lead or significant change
                await self._trigger_webhook(collector_id, factors.total_score, score_change, 
                                          factors.to_dict(), is_hot_lead)
            
            logger.info(f"Scored collector {collector_id}: {factors.total_score} "
                       f"(change: {score_change:+d})")
            
            return lead_score
            
        except Exception as e:
            logger.error(f"Failed to score collector {collector_id}: {e}")
            session.rollback()
            return None
    
    async def _trigger_webhook(self, collector_id: int, score: int, score_change: int, 
                              factors: Dict[str, Any], is_hot_lead: bool):
        """Trigger webhook notification to UI"""
        if not self.webhook_url:
            logger.debug("No webhook URL configured, skipping notification")
            return
        
        payload = WebhookPayload(
            collector_id=collector_id,
            score=score,
            score_change=score_change,
            factors=factors,
            timestamp=datetime.utcnow(),
            is_hot_lead=is_hot_lead
        )
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    self.webhook_url,
                    json=payload.to_dict(),
                    headers={"Content-Type": "application/json"},
                    timeout=aiohttp.ClientTimeout(total=10)
                ) as response:
                    if response.status == 200:
                        logger.info(f"Webhook notification sent for collector {collector_id}")
                    else:
                        logger.warning(f"Webhook returned status {response.status}")
                        
        except Exception as e:
            logger.error(f"Failed to send webhook notification: {e}")
    
    async def score_all_collectors(self):
        """Score all collectors in the database"""
        logger.info("Starting batch scoring of all collectors")
        
        try:
            with next(get_db_session()) as session:
                # Get all collector IDs
                stmt = select(Collector.id)
                collector_ids = session.exec(stmt).all()
                
                scored_count = 0
                for collector_id in collector_ids:
                    try:
                        result = await self.score_collector(collector_id, session)
                        if result:
                            scored_count += 1
                    except Exception as e:
                        logger.error(f"Failed to score collector {collector_id}: {e}")
                        continue
                
                logger.info(f"Batch scoring completed: {scored_count}/{len(collector_ids)} collectors scored")
                
        except Exception as e:
            logger.error(f"Batch scoring failed: {e}")


# Convenience functions for external use

async def score_collector_by_id(collector_id: int, webhook_url: Optional[str] = None) -> Optional[LeadScore]:
    """
    Score a single collector by ID
    
    Args:
        collector_id: ID of collector to score
        webhook_url: Optional webhook URL for notifications
        
    Returns:
        LeadScore object or None if failed
    """
    engine = LeadScoringEngine()
    await engine.initialize(webhook_url)
    
    with next(get_db_session()) as session:
        return await engine.score_collector(collector_id, session)


async def batch_score_collectors(webhook_url: Optional[str] = None):
    """
    Score all collectors in the database
    
    Args:
        webhook_url: Optional webhook URL for notifications
    """
    engine = LeadScoringEngine()
    await engine.initialize(webhook_url)
    await engine.score_all_collectors()


# CLI interface for testing
if __name__ == "__main__":
    import sys
    import os
    
    async def main():
        if len(sys.argv) < 2:
            print("Usage: python lead_scoring.py <collector_id> [webhook_url]")
            print("       python lead_scoring.py --batch [webhook_url]")
            return
        
        if sys.argv[1] == "--batch":
            webhook_url = sys.argv[2] if len(sys.argv) > 2 else None
            await batch_score_collectors(webhook_url)
        else:
            collector_id = int(sys.argv[1])
            webhook_url = sys.argv[2] if len(sys.argv) > 2 else None
            
            result = await score_collector_by_id(collector_id, webhook_url)
            if result:
                print(f"Collector {collector_id} scored: {result.score}")
                if result.factors_json:
                    factors = json.loads(result.factors_json)
                    print("Scoring factors:")
                    for key, value in factors.items():
                        print(f"  {key}: {value}")
            else:
                print(f"Failed to score collector {collector_id}")
    
    asyncio.run(main())

