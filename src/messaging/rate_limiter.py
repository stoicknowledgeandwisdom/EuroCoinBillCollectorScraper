"""
Redis-Based Rate Limiting System
================================

Implements token bucket rate limiting using Redis for distributed rate limiting
across multiple platform messaging gateways.
"""

import asyncio
import time
import functools
import logging
from typing import Dict, Optional, Callable, Any
from dataclasses import dataclass
from datetime import datetime, timedelta

try:
    import redis.asyncio as redis
    REDIS_AVAILABLE = True
except ImportError:
    redis = None
    REDIS_AVAILABLE = False

logger = logging.getLogger(__name__)

@dataclass
class RateLimit:
    """Rate limit configuration"""
    requests_per_window: int
    window_seconds: int
    burst_allowance: Optional[int] = None  # Allow burst above normal rate
    
    def __post_init__(self):
        if self.burst_allowance is None:
            self.burst_allowance = self.requests_per_window

class RateLimiter:
    """
    Distributed rate limiter using Redis token bucket algorithm.
    
    Features:
    - Token bucket algorithm for smooth rate limiting
    - Redis-based distributed state
    - Platform-specific rate limits
    - Graceful degradation without Redis
    """
    
    def __init__(self, redis_url: str = "redis://localhost:6379/0", 
                 key_prefix: str = "messaging:ratelimit"):
        """
        Initialize rate limiter.
        
        Args:
            redis_url: Redis connection URL
            key_prefix: Prefix for Redis keys
        """
        self.redis_url = redis_url
        self.key_prefix = key_prefix
        self._redis_client: Optional[redis.Redis] = None
        self._fallback_counters: Dict[str, Dict[str, Any]] = {}  # In-memory fallback
        
    async def _get_redis_client(self) -> Optional[redis.Redis]:
        """Get or create Redis client."""
        if not REDIS_AVAILABLE:
            logger.warning("Redis not available, using in-memory rate limiting")
            return None
            
        if self._redis_client is None:
            try:
                self._redis_client = redis.from_url(self.redis_url)
                # Test connection
                await self._redis_client.ping()
                logger.info("Redis rate limiter connected")
            except Exception as e:
                logger.error(f"Failed to connect to Redis: {e}")
                self._redis_client = None
                
        return self._redis_client
        
    def _get_redis_key(self, platform: str, identifier: str = "default") -> str:
        """Generate Redis key for rate limit bucket."""
        return f"{self.key_prefix}:{platform}:{identifier}"
        
    async def _check_rate_limit_redis(self, key: str, rate_limit: RateLimit) -> bool:
        """Check rate limit using Redis token bucket."""
        client = await self._get_redis_client()
        if not client:
            return await self._check_rate_limit_fallback(key, rate_limit)
            
        try:
            # Lua script for atomic token bucket operations
            lua_script = """
            local key = KEYS[1]
            local capacity = tonumber(ARGV[1])
            local tokens = tonumber(ARGV[2])
            local window = tonumber(ARGV[3])
            local requested = tonumber(ARGV[4])
            local now = tonumber(ARGV[5])
            
            local bucket = redis.call('HMGET', key, 'tokens', 'last_refill')
            local current_tokens = tonumber(bucket[1]) or capacity
            local last_refill = tonumber(bucket[2]) or now
            
            -- Calculate tokens to add based on time elapsed
            local elapsed = math.max(0, now - last_refill)
            local tokens_to_add = math.floor(elapsed * tokens / window)
            current_tokens = math.min(capacity, current_tokens + tokens_to_add)
            
            -- Check if we can fulfill the request
            if current_tokens >= requested then
                current_tokens = current_tokens - requested
                redis.call('HMSET', key, 'tokens', current_tokens, 'last_refill', now)
                redis.call('EXPIRE', key, window * 2)
                return {1, current_tokens}
            else
                redis.call('HMSET', key, 'tokens', current_tokens, 'last_refill', now)  
                redis.call('EXPIRE', key, window * 2)
                return {0, current_tokens}
            end
            """
            
            now = time.time()
            result = await client.eval(
                lua_script, 1, key,
                rate_limit.burst_allowance,  # capacity
                rate_limit.requests_per_window,  # tokens per window
                rate_limit.window_seconds,  # window
                1,  # requested tokens
                now
            )
            
            allowed, remaining = result
            return bool(allowed)
            
        except Exception as e:
            logger.error(f"Redis rate limiting failed: {e}")
            return await self._check_rate_limit_fallback(key, rate_limit)
            
    async def _check_rate_limit_fallback(self, key: str, rate_limit: RateLimit) -> bool:
        """Fallback in-memory rate limiting."""
        now = time.time()
        
        if key not in self._fallback_counters:
            self._fallback_counters[key] = {
                'tokens': rate_limit.burst_allowance,
                'last_refill': now
            }
            
        bucket = self._fallback_counters[key]
        
        # Calculate tokens to add
        elapsed = now - bucket['last_refill']
        tokens_to_add = elapsed * rate_limit.requests_per_window / rate_limit.window_seconds
        bucket['tokens'] = min(rate_limit.burst_allowance, bucket['tokens'] + tokens_to_add)
        bucket['last_refill'] = now
        
        # Check if we can fulfill request
        if bucket['tokens'] >= 1:
            bucket['tokens'] -= 1
            return True
        return False
        
    async def check_rate_limit(self, platform: str, rate_limit: RateLimit, 
                             identifier: str = "default") -> bool:
        """
        Check if request is within rate limit.
        
        Args:
            platform: Platform name (email, facebook, etc.)
            rate_limit: Rate limit configuration
            identifier: Additional identifier (user ID, account, etc.)
            
        Returns:
            True if request allowed, False if rate limited
        """
        key = self._get_redis_key(platform, identifier)
        return await self._check_rate_limit_redis(key, rate_limit)
        
    async def get_remaining_quota(self, platform: str, rate_limit: RateLimit,
                                identifier: str = "default") -> int:
        """
        Get remaining tokens in the bucket.
        
        Args:
            platform: Platform name
            rate_limit: Rate limit configuration  
            identifier: Additional identifier
            
        Returns:
            Number of remaining tokens
        """
        client = await self._get_redis_client()
        key = self._get_redis_key(platform, identifier)
        
        if client:
            try:
                bucket = await client.hmget(key, 'tokens', 'last_refill')
                if bucket[0] is not None:
                    current_tokens = float(bucket[0])
                    last_refill = float(bucket[1]) if bucket[1] else time.time()
                    
                    # Calculate current tokens after refill
                    now = time.time()
                    elapsed = max(0, now - last_refill)
                    tokens_to_add = elapsed * rate_limit.requests_per_window / rate_limit.window_seconds
                    current_tokens = min(rate_limit.burst_allowance, current_tokens + tokens_to_add)
                    
                    return int(current_tokens)
            except Exception as e:
                logger.error(f"Failed to get remaining quota from Redis: {e}")
                
        # Fallback
        if key in self._fallback_counters:
            return int(self._fallback_counters[key]['tokens'])
        return rate_limit.burst_allowance
        
    async def close(self):
        """Close Redis connection."""
        if self._redis_client:
            await self._redis_client.close()

# Pre-defined rate limits for different platforms
PLATFORM_RATE_LIMITS = {
    'email': RateLimit(100, 3600),  # 100 emails per hour
    'facebook': RateLimit(200, 3600, 300),  # 200/hour, burst 300
    'instagram': RateLimit(200, 3600, 300),  # Same as Facebook (shared API)
    'x': RateLimit(300, 900),  # 300 per 15 minutes (Twitter API v2)
    'whatsapp': RateLimit(1000, 86400),  # 1000 per day
    'telegram': RateLimit(30, 1),  # 30 per second
    'ebay': RateLimit(5000, 86400)  # 5000 per day
}

def rate_limit(platform: str, identifier_func: Optional[Callable] = None):
    """
    Decorator for rate limiting messaging gateway methods.
    
    Args:
        platform: Platform name to get rate limits for
        identifier_func: Function to extract identifier from method args
        
    Example:
        @rate_limit('email')
        async def send_message(self, message):
            ...
            
        @rate_limit('facebook', lambda self, msg: msg.recipient)
        async def send_message(self, message):
            ...
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(self, *args, **kwargs):
            # Get rate limiter from gateway instance
            if not hasattr(self, '_rate_limiter'):
                redis_url = self.config.get('redis_url', 'redis://localhost:6379/0')
                self._rate_limiter = RateLimiter(redis_url)
                
            # Get rate limit config
            rate_limit_config = PLATFORM_RATE_LIMITS.get(platform)
            if not rate_limit_config:
                logger.warning(f"No rate limit defined for platform: {platform}")
                return await func(self, *args, **kwargs)
                
            # Extract identifier if function provided
            identifier = "default"
            if identifier_func:
                try:
                    identifier = identifier_func(self, *args, **kwargs)
                except Exception as e:
                    logger.warning(f"Failed to extract rate limit identifier: {e}")
                    
            # Check rate limit
            allowed = await self._rate_limiter.check_rate_limit(
                platform, rate_limit_config, identifier
            )
            
            if not allowed:
                from .base_gateway import MessageResponse
                logger.warning(f"Rate limit exceeded for {platform}:{identifier}")
                return MessageResponse(
                    success=False,
                    error=f"Rate limit exceeded for {platform}"
                )
                
            # Execute original function
            return await func(self, *args, **kwargs)
            
        return wrapper
    return decorator

