"""
Database Connection and Session Management

Provides database connection utilities and session management for the CRM system.
"""

import os
from typing import Generator, Optional
from sqlmodel import create_engine, Session, SQLModel
from sqlalchemy.engine import Engine


# Database configuration
DEFAULT_DATABASE_URL = "postgresql://crm_user:crm_password@localhost:5432/euro_collector_crm"


def get_database_url() -> str:
    """Get database URL from environment or use default"""
    return os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)


def create_db_engine(database_url: Optional[str] = None, echo: bool = False) -> Engine:
    """
    Create database engine
    
    Args:
        database_url: Database connection URL
        echo: Whether to echo SQL statements for debugging
        
    Returns:
        SQLAlchemy Engine instance
    """
    if database_url is None:
        database_url = get_database_url()
    
    # Connection arguments for PostgreSQL
    connect_args = {}
    
    engine = create_engine(
        database_url,
        echo=echo,
        connect_args=connect_args,
        pool_pre_ping=True,  # Verify connections before use
        pool_recycle=3600,   # Recycle connections every hour
    )
    
    return engine


def create_tables(engine: Engine) -> None:
    """
    Create all tables defined in SQLModel metadata
    
    Args:
        engine: Database engine
    """
    SQLModel.metadata.create_all(engine)


def get_session(engine: Engine) -> Generator[Session, None, None]:
    """
    Get database session (generator for dependency injection)
    
    Args:
        engine: Database engine
        
    Yields:
        Database session
    """
    with Session(engine) as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()


class DatabaseManager:
    """Database management utility class"""
    
    def __init__(self, database_url: Optional[str] = None, echo: bool = False):
        """
        Initialize database manager
        
        Args:
            database_url: Database connection URL
            echo: Whether to echo SQL statements
        """
        self.database_url = database_url or get_database_url()
        self.engine = create_db_engine(self.database_url, echo=echo)
    
    def create_tables(self) -> None:
        """Create all database tables"""
        create_tables(self.engine)
    
    def get_session(self) -> Generator[Session, None, None]:
        """Get database session"""
        yield from get_session(self.engine)
    
    def execute_sql(self, sql: str) -> None:
        """
        Execute raw SQL statement
        
        Args:
            sql: SQL statement to execute
        """
        with Session(self.engine) as session:
            session.exec(sql)
            session.commit()


# Global database manager instance
db_manager: Optional[DatabaseManager] = None


def get_db_manager(database_url: Optional[str] = None, echo: bool = False) -> DatabaseManager:
    """
    Get or create global database manager instance
    
    Args:
        database_url: Database connection URL
        echo: Whether to echo SQL statements
        
    Returns:
        DatabaseManager instance
    """
    global db_manager
    
    if db_manager is None:
        db_manager = DatabaseManager(database_url, echo)
    
    return db_manager


def get_db_session() -> Generator[Session, None, None]:
    """
    Get database session (convenience function)
    
    Yields:
        Database session
    """
    manager = get_db_manager()
    yield from manager.get_session()


# Example usage and testing
if __name__ == "__main__":
    # Create database manager
    manager = DatabaseManager(echo=True)
    
    # Create tables
    manager.create_tables()
    
    print("Database tables created successfully!")
    
    # Test session
    with next(manager.get_session()) as session:
        print(f"Database connection successful: {session.bind.url}")

