#!/usr/bin/env python3
"""
Integration Tests with Docker Compose

Tests that spin up real services using Docker Compose and verify integration between:
- Database connectivity and migrations
- Redis for rate limiting
- Message processing pipelines
- Full CRM workflows
"""

import pytest
import asyncio
import time
import subprocess
import psycopg2
import redis
from datetime import datetime, timedelta
from sqlmodel import create_engine, Session, SQLModel
from typing import Dict, Any

from src.crm.models import Collector, Communication, PlatformPref, LegalBasis
from src.crm.database import DatabaseManager
from src.messaging.email_gateway import EmailGateway
from src.messaging.rate_limiter import RateLimiter


@pytest.fixture(scope="module")
def docker_compose_setup():
    """Set up Docker Compose services for integration testing."""
    compose_file = "infra/compose.test.yml"
    
    # Check if Docker is available
    try:
        subprocess.run(["docker", "--version"], check=True, capture_output=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        pytest.skip("Docker not available")
    
    # Start services
    try:
        subprocess.run([
            "docker-compose", "-f", compose_file, 
            "up", "-d", "database", "redis"
        ], check=True, capture_output=True)
        
        # Wait for services to be ready
        _wait_for_services()
        
        yield {
            "database_url": "postgresql://test_user:test_password@localhost:5433/test_db",
            "redis_url": "redis://localhost:6380/0"
        }
        
    finally:
        # Cleanup
        subprocess.run([
            "docker-compose", "-f", compose_file, "down", "-v"
        ], capture_output=True)


def _wait_for_services(max_wait: int = 60, check_interval: int = 2):
    """Wait for Docker services to be ready."""
    start_time = time.time()
    
    while time.time() - start_time < max_wait:
        # Check PostgreSQL
        try:
            conn = psycopg2.connect(
                host="localhost",
                port=5433,
                database="test_db",
                user="test_user",
                password="test_password"
            )
            conn.close()
            postgres_ready = True
        except:
            postgres_ready = False
        
        # Check Redis
        try:
            r = redis.Redis(host="localhost", port=6380, db=0)
            r.ping()
            redis_ready = True
        except:
            redis_ready = False
        
        if postgres_ready and redis_ready:
            return
        
        time.sleep(check_interval)
    
    raise RuntimeError("Services not ready within timeout")


@pytest.fixture
def test_database(docker_compose_setup):
    """Create test database connection."""
    database_url = docker_compose_setup["database_url"]
    engine = create_engine(database_url)
    
    # Create all tables
    SQLModel.metadata.create_all(engine)
    
    yield engine
    
    # Cleanup
    SQLModel.metadata.drop_all(engine)


@pytest.fixture
def test_redis(docker_compose_setup):
    """Create test Redis connection."""
    redis_url = docker_compose_setup["redis_url"]
    r = redis.from_url(redis_url)
    
    # Clear Redis
    r.flushall()
    
    yield r
    
    # Cleanup
    r.flushall()


class TestDatabaseIntegration:
    """Test database integration with real PostgreSQL."""

    @pytest.mark.integration
    def test_database_connection(self, test_database):
        """Test basic database connectivity."""
        with Session(test_database) as session:
            # Simple query to test connection
            result = session.exec("SELECT 1 as test").first()
            assert result.test == 1

    @pytest.mark.integration
    def test_create_collector_with_relationships(self, test_database):
        """Test creating collector with full relationship chain."""
        with Session(test_database) as session:
            # Create collector
            collector = Collector(
                name="Integration Test Collector",
                country="DE",
                tags=["euro_coins", "integration_test"],
                legal_basis=LegalBasis.LEGITIMATE_INTERESTS,
                source_url="https://test-integration.example.com"
            )
            session.add(collector)
            session.commit()
            session.refresh(collector)
            
            # Create communication
            communication = Communication(
                collector_id=collector.id,
                channel="email",
                direction="outbound",
                body="Welcome to our collector network!",
                subject="Welcome"
            )
            session.add(communication)
            
            # Create platform preference
            platform_pref = PlatformPref(
                collector_id=collector.id,
                channel="email",
                handle="integration@test.com",
                consent_scope="marketing",
                is_verified=True
            )
            session.add(platform_pref)
            
            session.commit()
            
            # Verify relationships
            session.refresh(collector)
            assert len(collector.communications) == 1
            assert len(collector.platform_preferences) == 1
            assert collector.communications[0].body == "Welcome to our collector network!"
            assert collector.platform_preferences[0].handle == "integration@test.com"

    @pytest.mark.integration
    def test_database_transaction_rollback(self, test_database):
        """Test database transaction rollback functionality."""
        with Session(test_database) as session:
            try:
                # Create collector
                collector = Collector(
                    name="Test Rollback",
                    country="DE",
                    legal_basis=LegalBasis.LEGITIMATE_INTERESTS
                )
                session.add(collector)
                session.commit()
                
                collector_id = collector.id
                
                # Start new transaction that will fail
                collector2 = Collector(
                    name="Test Rollback 2",
                    country="INVALID",  # This should cause constraint violation
                    legal_basis=LegalBasis.LEGITIMATE_INTERESTS
                )
                session.add(collector2)
                
                # This should fail
                session.commit()
                
            except Exception:
                session.rollback()
                
                # Verify first collector still exists
                existing_collector = session.get(Collector, collector_id)
                assert existing_collector is not None
                assert existing_collector.name == "Test Rollback"

    @pytest.mark.integration
    def test_concurrent_database_access(self, test_database):
        """Test concurrent database access."""
        def create_collectors(start_idx: int, count: int):
            with Session(test_database) as session:
                for i in range(start_idx, start_idx + count):
                    collector = Collector(
                        name=f"Concurrent Collector {i}",
                        country="DE",
                        tags=[f"tag_{i}"],
                        legal_basis=LegalBasis.LEGITIMATE_INTERESTS
                    )
                    session.add(collector)
                session.commit()
        
        # Create collectors concurrently
        import threading
        threads = []
        for i in range(0, 20, 5):
            thread = threading.Thread(target=create_collectors, args=(i, 5))
            threads.append(thread)
            thread.start()
        
        # Wait for all threads
        for thread in threads:
            thread.join()
        
        # Verify all collectors were created
        with Session(test_database) as session:
            collectors = session.exec(
                "SELECT COUNT(*) as count FROM collectors WHERE name LIKE 'Concurrent Collector%'"
            ).first()
            assert collectors.count == 20


class TestRedisIntegration:
    """Test Redis integration for rate limiting and caching."""

    @pytest.mark.integration
    def test_redis_connection(self, test_redis):
        """Test basic Redis connectivity."""
        test_redis.set("test_key", "test_value")
        value = test_redis.get("test_key")
        assert value.decode() == "test_value"

    @pytest.mark.integration
    async def test_rate_limiter_integration(self, test_redis):
        """Test rate limiter with real Redis."""
        redis_url = f"redis://localhost:6380/0"
        rate_limiter = RateLimiter(redis_url)
        
        # Test rate limiting
        key = "test_rate_limit"
        limit = 5
        window = 60
        
        # Make requests up to limit
        for i in range(limit):
            allowed = await rate_limiter.check_rate_limit(key, limit, window)
            assert allowed is True
            await rate_limiter.increment_counter(key, window)
        
        # Next request should be blocked
        allowed = await rate_limiter.check_rate_limit(key, limit, window)
        assert allowed is False

    @pytest.mark.integration
    async def test_rate_limiter_expiration(self, test_redis):
        """Test rate limiter key expiration."""
        redis_url = f"redis://localhost:6380/0"
        rate_limiter = RateLimiter(redis_url)
        
        key = "test_expiration"
        window = 2  # 2 seconds
        
        # Make request
        await rate_limiter.increment_counter(key, window)
        
        # Key should exist
        assert test_redis.exists(f"rate_limit:{key}") == 1
        
        # Wait for expiration
        time.sleep(3)
        
        # Key should be expired
        assert test_redis.exists(f"rate_limit:{key}") == 0

    @pytest.mark.integration
    async def test_redis_pipeline_operations(self, test_redis):
        """Test Redis pipeline operations for batch processing."""
        redis_url = f"redis://localhost:6380/0"
        rate_limiter = RateLimiter(redis_url)
        
        # Test multiple operations in pipeline
        keys = [f"pipeline_test_{i}" for i in range(10)]
        
        # Use pipeline for batch operations
        pipe = test_redis.pipeline()
        for key in keys:
            pipe.set(f"test:{key}", "value")
            pipe.expire(f"test:{key}", 60)
        results = pipe.execute()
        
        # Verify all operations succeeded
        assert all(results)
        
        # Verify keys exist
        for key in keys:
            assert test_redis.exists(f"test:{key}") == 1


class TestFullStackIntegration:
    """Test full stack integration across all components."""

    @pytest.mark.integration
    @pytest.mark.slow
    async def test_complete_collector_workflow(self, test_database, test_redis):
        """Test complete collector workflow from creation to communication."""
        # 1. Create collector in database
        with Session(test_database) as session:
            collector = Collector(
                name="Full Stack Test Collector",
                country="DE",
                tags=["euro_coins", "full_stack_test"],
                legal_basis=LegalBasis.LEGITIMATE_INTERESTS,
                source_url="https://test-fullstack.example.com"
            )
            session.add(collector)
            session.commit()
            session.refresh(collector)
            
            # 2. Add platform preference
            platform_pref = PlatformPref(
                collector_id=collector.id,
                channel="email",
                handle="fullstack@test.com",
                consent_scope="marketing",
                is_verified=True
            )
            session.add(platform_pref)
            session.commit()
        
        # 3. Test rate-limited messaging
        redis_url = f"redis://localhost:6380/0"
        rate_limiter = RateLimiter(redis_url)
        
        # 4. Simulate message sending with rate limiting
        for i in range(3):
            key = f"email:fullstack@test.com"
            allowed = await rate_limiter.check_rate_limit(key, 5, 60)
            assert allowed is True
            
            # Record communication in database
            with Session(test_database) as session:
                communication = Communication(
                    collector_id=collector.id,
                    channel="email",
                    direction="outbound",
                    body=f"Test message {i + 1}",
                    subject=f"Test Subject {i + 1}",
                    status="sent"
                )
                session.add(communication)
                session.commit()
            
            await rate_limiter.increment_counter(key, 60)
        
        # 5. Verify final state
        with Session(test_database) as session:
            final_collector = session.get(Collector, collector.id)
            assert len(final_collector.communications) == 3
            assert len(final_collector.platform_preferences) == 1
            
            # Check communication history
            communications = final_collector.communications
            assert all(comm.status == "sent" for comm in communications)
            assert all("Test message" in comm.body for comm in communications)

    @pytest.mark.integration
    async def test_data_consistency_under_load(self, test_database, test_redis):
        """Test data consistency under concurrent load."""
        import threading
        import random
        
        def worker_thread(worker_id: int, iterations: int):
            """Worker thread for concurrent operations."""
            for i in range(iterations):
                with Session(test_database) as session:
                    # Create collector
                    collector = Collector(
                        name=f"Load Test Collector {worker_id}-{i}",
                        country=random.choice(["DE", "FR", "ES", "IT"]),
                        tags=[f"worker_{worker_id}", f"iteration_{i}"],
                        legal_basis=LegalBasis.LEGITIMATE_INTERESTS
                    )
                    session.add(collector)
                    session.commit()
                    session.refresh(collector)
                    
                    # Add communication
                    communication = Communication(
                        collector_id=collector.id,
                        channel="email",
                        direction="outbound",
                        body=f"Load test message from worker {worker_id}, iteration {i}",
                        status="pending"
                    )
                    session.add(communication)
                    session.commit()
                
                # Small delay to prevent overwhelming
                time.sleep(0.01)
        
        # Run concurrent workers
        workers = []
        for worker_id in range(5):
            worker = threading.Thread(
                target=worker_thread, 
                args=(worker_id, 10)
            )
            workers.append(worker)
            worker.start()
        
        # Wait for all workers
        for worker in workers:
            worker.join()
        
        # Verify data consistency
        with Session(test_database) as session:
            # Count collectors
            collector_count = session.exec(
                "SELECT COUNT(*) as count FROM collectors WHERE name LIKE 'Load Test Collector%'"
            ).first()
            assert collector_count.count == 50  # 5 workers * 10 iterations
            
            # Count communications
            comm_count = session.exec(
                "SELECT COUNT(*) as count FROM communications WHERE body LIKE 'Load test message%'"
            ).first()
            assert comm_count.count == 50
            
            # Verify referential integrity
            orphaned_comms = session.exec("""
                SELECT COUNT(*) as count FROM communications c 
                LEFT JOIN collectors col ON c.collector_id = col.id 
                WHERE col.id IS NULL
            """).first()
            assert orphaned_comms.count == 0

    @pytest.mark.integration
    def test_database_migration_compatibility(self, test_database):
        """Test database schema migration compatibility."""
        with Session(test_database) as session:
            # Test that all expected tables exist
            tables_query = """
                SELECT table_name FROM information_schema.tables 
                WHERE table_schema = 'public'
            """
            result = session.exec(tables_query)
            table_names = {row.table_name for row in result}
            
            expected_tables = {
                'collectors', 'communications', 'platform_preferences', 
                'lead_scores', 'countries', 'tags'
            }
            
            assert expected_tables.issubset(table_names)
            
            # Test that all expected columns exist in collectors table
            columns_query = """
                SELECT column_name FROM information_schema.columns 
                WHERE table_name = 'collectors'
            """
            result = session.exec(columns_query)
            column_names = {row.column_name for row in result}
            
            expected_columns = {
                'id', 'name', 'country', 'tags', 'legal_basis', 
                'source_url', 'created_at', 'updated_at'
            }
            
            assert expected_columns.issubset(column_names)

    @pytest.mark.integration
    async def test_performance_benchmarks(self, test_database, test_redis):
        """Test performance benchmarks for key operations."""
        # Benchmark database operations
        start_time = time.time()
        
        with Session(test_database) as session:
            # Create 100 collectors
            collectors = []
            for i in range(100):
                collector = Collector(
                    name=f"Benchmark Collector {i}",
                    country="DE",
                    tags=["benchmark", f"batch_{i//10}"],
                    legal_basis=LegalBasis.LEGITIMATE_INTERESTS
                )
                collectors.append(collector)
            
            session.add_all(collectors)
            session.commit()
        
        db_insert_time = time.time() - start_time
        
        # Benchmark Redis operations
        start_time = time.time()
        
        r = redis.from_url("redis://localhost:6380/0")
        pipe = r.pipeline()
        
        for i in range(100):
            pipe.set(f"benchmark_key_{i}", f"value_{i}")
        
        pipe.execute()
        redis_insert_time = time.time() - start_time
        
        # Benchmark queries
        start_time = time.time()
        
        with Session(test_database) as session:
            # Query with filter and join
            result = session.exec("""
                SELECT c.name, COUNT(comm.id) as comm_count 
                FROM collectors c 
                LEFT JOIN communications comm ON c.id = comm.collector_id 
                WHERE c.name LIKE 'Benchmark%'
                GROUP BY c.id, c.name
            """)
            results = list(result)
        
        query_time = time.time() - start_time
        
        # Assert reasonable performance (adjust thresholds as needed)
        assert db_insert_time < 5.0, f"Database insert too slow: {db_insert_time}s"
        assert redis_insert_time < 1.0, f"Redis insert too slow: {redis_insert_time}s"
        assert query_time < 2.0, f"Query too slow: {query_time}s"
        assert len(results) == 100, "Query returned wrong number of results"


class TestErrorHandlingIntegration:
    """Test error handling in integration scenarios."""

    @pytest.mark.integration
    def test_database_connection_failure_recovery(self, docker_compose_setup):
        """Test recovery from database connection failures."""
        # Create database manager with retry logic
        db_manager = DatabaseManager(
            docker_compose_setup["database_url"],
            echo=False
        )
        
        # Test normal operation
        with next(db_manager.get_session()) as session:
            collector = Collector(
                name="Connection Test",
                country="DE",
                legal_basis=LegalBasis.LEGITIMATE_INTERESTS
            )
            session.add(collector)
            session.commit()
        
        # Simulate connection issues by using invalid URL
        bad_manager = DatabaseManager(
            "postgresql://invalid:invalid@localhost:9999/invalid",
            echo=False
        )
        
        # Should handle connection error gracefully
        try:
            with next(bad_manager.get_session()) as session:
                pass
        except Exception as e:
            assert "connection" in str(e).lower() or "timeout" in str(e).lower()

    @pytest.mark.integration
    async def test_redis_connection_failure_handling(self):
        """Test Redis connection failure handling."""
        # Test with invalid Redis URL
        rate_limiter = RateLimiter("redis://localhost:9999/0")
        
        # Should handle Redis connection errors gracefully
        try:
            allowed = await rate_limiter.check_rate_limit("test", 10, 60)
            # Should default to allowing requests when Redis is unavailable
            assert allowed is True
        except Exception as e:
            # Or raise a specific exception we can handle
            assert "connection" in str(e).lower() or "timeout" in str(e).lower()

    @pytest.mark.integration
    def test_data_integrity_on_partial_failures(self, test_database):
        """Test data integrity when partial operations fail."""
        with Session(test_database) as session:
            try:
                # Create collector
                collector = Collector(
                    name="Integrity Test",
                    country="DE",
                    legal_basis=LegalBasis.LEGITIMATE_INTERESTS
                )
                session.add(collector)
                session.flush()  # Get ID without committing
                
                # Create valid communication
                comm1 = Communication(
                    collector_id=collector.id,
                    channel="email",
                    direction="outbound",
                    body="Valid message"
                )
                session.add(comm1)
                
                # Create invalid communication (should fail)
                comm2 = Communication(
                    collector_id=999999,  # Non-existent collector
                    channel="email",
                    direction="outbound",
                    body="Invalid message"
                )
                session.add(comm2)
                
                # This should fail and rollback everything
                session.commit()
                
            except Exception:
                session.rollback()
                
                # Verify nothing was committed
                count = session.exec(
                    "SELECT COUNT(*) as count FROM collectors WHERE name = 'Integrity Test'"
                ).first()
                assert count.count == 0
                
                count = session.exec(
                    "SELECT COUNT(*) as count FROM communications WHERE body LIKE '%message'"
                ).first()
                assert count.count == 0

