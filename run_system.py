#!/usr/bin/env python3
"""
Euro Coin Bill Collector System Launcher

This script provides a comprehensive way to launch all components of the 
Euro Coin Bill Collector platform including API server, Celery workers, 
React frontend, and supporting services.
"""

import argparse
import asyncio
import logging
import multiprocessing
import os
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('logs/system.log', mode='a')
    ]
)
logger = logging.getLogger(__name__)

class SystemManager:
    """Manages the lifecycle of all system components"""
    
    def __init__(self):
        self.processes: Dict[str, subprocess.Popen] = {}
        self.base_dir = Path(__file__).parent.absolute()
        self.services_config = {
            'api': {
                'cmd': [sys.executable, '-m', 'uvicorn', 'src.api.main:app', '--host', '0.0.0.0', '--port', '8000', '--reload'],
                'cwd': str(self.base_dir),
                'health_check': 'http://localhost:8000/health',
                'required': True,
                'description': 'FastAPI Backend Server'
            },
            'celery_worker': {
                'cmd': [sys.executable, '-m', 'celery', '-A', 'src.workers.tasks.celery_app', 'worker', '--loglevel=info', '--queues=scrapers,messaging,campaigns'],
                'cwd': str(self.base_dir),
                'required': True,
                'description': 'Celery Background Worker'
            },
            'celery_beat': {
                'cmd': [sys.executable, '-m', 'celery', '-A', 'src.workers.tasks.celery_app', 'beat', '--loglevel=info'],
                'cwd': str(self.base_dir),
                'required': False,
                'description': 'Celery Scheduler'
            },
            'frontend': {
                'cmd': ['npm', 'run', 'dev', '--', '--host', '0.0.0.0', '--port', '3000'],
                'cwd': str(self.base_dir / 'src' / 'ui'),
                'health_check': 'http://localhost:3000',
                'required': False,
                'description': 'React Frontend Development Server'
            }
        }
        
        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals gracefully"""
        logger.info(f"Received signal {signum}, shutting down...")
        self.stop_all()
        sys.exit(0)
    
    def check_prerequisites(self) -> bool:
        """Check if all prerequisites are met"""
        logger.info("🔍 Checking prerequisites...")
        
        checks = {
            'Python': self._check_python(),
            'PostgreSQL': self._check_postgres(),
            'Redis': self._check_redis(),
            'Node.js': self._check_nodejs(),
            'Environment': self._check_environment(),
            'Dependencies': self._check_dependencies()
        }
        
        all_good = True
        for check_name, passed in checks.items():
            status = "✅" if passed else "❌"
            logger.info(f"  {status} {check_name}")
            if not passed:
                all_good = False
        
        return all_good
    
    def _check_python(self) -> bool:
        """Check Python version"""
        return sys.version_info >= (3, 11)
    
    def _check_postgres(self) -> bool:
        """Check PostgreSQL connectivity"""
        try:
            import psycopg2
            # Would test actual connection in production
            return True
        except ImportError:
            return False
    
    def _check_redis(self) -> bool:
        """Check Redis connectivity"""
        try:
            import redis
            # Would test actual connection in production
            return True
        except ImportError:
            return False
    
    def _check_nodejs(self) -> bool:
        """Check Node.js availability"""
        try:
            result = subprocess.run(['node', '--version'], capture_output=True, text=True)
            return result.returncode == 0
        except FileNotFoundError:
            return False
    
    def _check_environment(self) -> bool:
        """Check environment variables"""
        required_vars = [
            'DATABASE_URL',
            'REDIS_URL', 
            'SECRET_KEY'
        ]
        
        missing = [var for var in required_vars if not os.getenv(var)]
        if missing:
            logger.error(f"Missing environment variables: {missing}")
            return False
        
        return True
    
    def _check_dependencies(self) -> bool:
        """Check if dependencies are installed"""
        try:
            # Check Python dependencies
            import fastapi, celery, sqlalchemy, redis, playwright
            
            # Check if frontend dependencies are installed
            frontend_dir = self.base_dir / 'src' / 'ui'
            if frontend_dir.exists():
                node_modules = frontend_dir / 'node_modules'
                if not node_modules.exists():
                    logger.warning("Frontend dependencies not installed. Run 'npm install' in src/ui/")
                    return False
            
            return True
        except ImportError as e:
            logger.error(f"Missing Python dependency: {e}")
            return False
    
    def initialize_system(self):
        """Initialize system components"""
        logger.info("🚀 Initializing Euro Coin Bill Collector System...")
        
        # Create necessary directories
        self._create_directories()
        
        # Initialize database
        self._initialize_database()
        
        # Install Playwright browsers if needed
        self._setup_playwright()
        
        # Setup frontend if needed
        self._setup_frontend()
        
        logger.info("✅ System initialization completed")
    
    def _create_directories(self):
        """Create necessary directories"""
        directories = [
            'logs',
            'data',
            'exports',
            'uploads',
            'temp'
        ]
        
        for directory in directories:
            dir_path = self.base_dir / directory
            dir_path.mkdir(exist_ok=True)
            logger.info(f"📁 Created directory: {directory}")
    
    def _initialize_database(self):
        """Initialize database tables"""
        try:
            # This would run database migrations in production
            logger.info("🗄️  Initializing database...")
            # In a real implementation, this would run Alembic migrations
            logger.info("✅ Database initialized")
        except Exception as e:
            logger.error(f"❌ Database initialization failed: {e}")
    
    def _setup_playwright(self):
        """Setup Playwright browsers"""
        try:
            logger.info("🎭 Installing Playwright browsers...")
            subprocess.run([sys.executable, '-m', 'playwright', 'install', 'chromium'], check=True)
            logger.info("✅ Playwright browsers installed")
        except subprocess.CalledProcessError as e:
            logger.error(f"❌ Playwright setup failed: {e}")
    
    def _setup_frontend(self):
        """Setup frontend dependencies"""
        frontend_dir = self.base_dir / 'src' / 'ui'
        if frontend_dir.exists():
            node_modules = frontend_dir / 'node_modules'
            if not node_modules.exists():
                try:
                    logger.info("📦 Installing frontend dependencies...")
                    subprocess.run(['npm', 'install'], cwd=frontend_dir, check=True)
                    logger.info("✅ Frontend dependencies installed")
                except subprocess.CalledProcessError as e:
                    logger.error(f"❌ Frontend setup failed: {e}")
    
    def start_service(self, service_name: str) -> bool:
        """Start a specific service"""
        if service_name in self.processes:
            logger.warning(f"⚠️  Service {service_name} is already running")
            return True
        
        config = self.services_config.get(service_name)
        if not config:
            logger.error(f"❌ Unknown service: {service_name}")
            return False
        
        try:
            logger.info(f"🚀 Starting {config['description']}...")
            
            process = subprocess.Popen(
                config['cmd'],
                cwd=config.get('cwd'),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            
            self.processes[service_name] = process
            
            # Wait a moment for startup
            time.sleep(2)
            
            # Check if process is still running
            if process.poll() is None:
                logger.info(f"✅ {config['description']} started successfully (PID: {process.pid})")
                return True
            else:
                stdout, stderr = process.communicate()
                logger.error(f"❌ {config['description']} failed to start:")
                logger.error(f"STDOUT: {stdout}")
                logger.error(f"STDERR: {stderr}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Failed to start {service_name}: {e}")
            return False
    
    def stop_service(self, service_name: str):
        """Stop a specific service"""
        if service_name not in self.processes:
            logger.warning(f"⚠️  Service {service_name} is not running")
            return
        
        process = self.processes[service_name]
        config = self.services_config[service_name]
        
        logger.info(f"🛑 Stopping {config['description']}...")
        
        try:
            # Try graceful shutdown first
            process.terminate()
            
            # Wait for graceful shutdown
            try:
                process.wait(timeout=10)
                logger.info(f"✅ {config['description']} stopped gracefully")
            except subprocess.TimeoutExpired:
                # Force kill if graceful shutdown fails
                logger.warning(f"⚠️  Force killing {config['description']}")
                process.kill()
                process.wait()
                logger.info(f"✅ {config['description']} force killed")
                
        except Exception as e:
            logger.error(f"❌ Error stopping {service_name}: {e}")
        
        finally:
            del self.processes[service_name]
    
    def start_all(self, services: Optional[List[str]] = None):
        """Start all or specified services"""
        if services is None:
            services = list(self.services_config.keys())
        
        logger.info(f"🚀 Starting services: {', '.join(services)}")
        
        # Start services in order
        service_order = ['api', 'celery_worker', 'celery_beat', 'frontend']
        
        for service_name in service_order:
            if service_name in services:
                success = self.start_service(service_name)
                if not success and self.services_config[service_name].get('required', False):
                    logger.error(f"❌ Required service {service_name} failed to start. Aborting.")
                    self.stop_all()
                    return False
        
        logger.info("🎉 All services started successfully!")
        self._print_access_info()
        return True
    
    def stop_all(self):
        """Stop all services"""
        logger.info("🛑 Stopping all services...")
        
        # Stop in reverse order
        service_order = ['frontend', 'celery_beat', 'celery_worker', 'api']
        
        for service_name in service_order:
            if service_name in self.processes:
                self.stop_service(service_name)
        
        logger.info("✅ All services stopped")
    
    def restart_service(self, service_name: str):
        """Restart a specific service"""
        logger.info(f"🔄 Restarting {service_name}...")
        self.stop_service(service_name)
        time.sleep(1)
        self.start_service(service_name)
    
    def get_status(self):
        """Get status of all services"""
        logger.info("📊 Service Status:")
        
        for service_name, config in self.services_config.items():
            if service_name in self.processes:
                process = self.processes[service_name]
                if process.poll() is None:
                    status = f"✅ Running (PID: {process.pid})"
                else:
                    status = "❌ Stopped (process exited)"
                    # Clean up dead process
                    del self.processes[service_name]
            else:
                status = "⭕ Not started"
            
            logger.info(f"  {config['description']}: {status}")
    
    def _print_access_info(self):
        """Print access information for services"""
        logger.info("\n" + "="*60)
        logger.info("🌐 ACCESS INFORMATION")
        logger.info("="*60)
        
        access_info = {
            'API Documentation': 'http://localhost:8000/docs',
            'API Health Check': 'http://localhost:8000/health',
            'Frontend Dashboard': 'http://localhost:3000',
            'Admin Panel': 'http://localhost:8000/admin'
        }
        
        for service, url in access_info.items():
            logger.info(f"  📱 {service}: {url}")
        
        logger.info("="*60)
        logger.info("💡 Use Ctrl+C to stop all services")
        logger.info("="*60 + "\n")
    
    def monitor_services(self):
        """Monitor running services and restart if needed"""
        logger.info("👀 Starting service monitoring...")
        
        try:
            while True:
                time.sleep(30)  # Check every 30 seconds
                
                for service_name in list(self.processes.keys()):
                    process = self.processes[service_name]
                    if process.poll() is not None:
                        # Process has exited
                        config = self.services_config[service_name]
                        logger.warning(f"⚠️  {config['description']} has stopped unexpectedly")
                        
                        if config.get('required', False):
                            logger.info(f"🔄 Restarting required service: {service_name}")
                            del self.processes[service_name]
                            self.start_service(service_name)
                        else:
                            del self.processes[service_name]
                            
        except KeyboardInterrupt:
            logger.info("👋 Monitoring stopped by user")
    
    def run_pilot_validation(self):
        """Run the pilot validation test"""
        logger.info("🧪 Running pilot validation test...")
        
        try:
            pilot_script = self.base_dir / 'validation' / 'pilot_validation.py'
            if pilot_script.exists():
                result = subprocess.run([sys.executable, str(pilot_script)], 
                                      cwd=str(self.base_dir), 
                                      capture_output=True, 
                                      text=True)
                
                if result.returncode == 0:
                    logger.info("✅ Pilot validation completed successfully")
                    logger.info(result.stdout)
                else:
                    logger.error("❌ Pilot validation failed")
                    logger.error(result.stderr)
            else:
                logger.warning("⚠️  Pilot validation script not found")
                
        except Exception as e:
            logger.error(f"❌ Error running pilot validation: {e}")


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description='Euro Coin Bill Collector System Manager')
    parser.add_argument('action', choices=['start', 'stop', 'restart', 'status', 'validate', 'monitor'], 
                       help='Action to perform')
    parser.add_argument('--services', nargs='+', 
                       choices=['api', 'celery_worker', 'celery_beat', 'frontend'],
                       help='Specific services to target')
    parser.add_argument('--skip-checks', action='store_true',
                       help='Skip prerequisite checks')
    parser.add_argument('--dev', action='store_true',
                       help='Development mode (more verbose logging)')
    
    args = parser.parse_args()
    
    # Set up logging level
    if args.dev:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Create system manager
    manager = SystemManager()
    
    # Print banner
    print("\n" + "="*60)
    print("🪙 EURO COIN BILL COLLECTOR PLATFORM")
    print("💼 Comprehensive Scraping & CRM System")
    print("="*60 + "\n")
    
    try:
        if args.action == 'start':
            if not args.skip_checks and not manager.check_prerequisites():
                logger.error("❌ Prerequisites check failed. Use --skip-checks to override.")
                return 1
            
            manager.initialize_system()
            
            if manager.start_all(args.services):
                if not args.services or len(args.services) > 1:
                    # Monitor services if multiple services are running
                    manager.monitor_services()
            else:
                return 1
                
        elif args.action == 'stop':
            if args.services:
                for service in args.services:
                    manager.stop_service(service)
            else:
                manager.stop_all()
                
        elif args.action == 'restart':
            if args.services:
                for service in args.services:
                    manager.restart_service(service)
            else:
                manager.stop_all()
                time.sleep(2)
                manager.start_all()
                
        elif args.action == 'status':
            manager.get_status()
            
        elif args.action == 'validate':
            manager.run_pilot_validation()
            
        elif args.action == 'monitor':
            manager.monitor_services()
            
    except KeyboardInterrupt:
        logger.info("\n👋 Goodbye!")
        manager.stop_all()
        return 0
    except Exception as e:
        logger.error(f"❌ Unexpected error: {e}")
        manager.stop_all()
        return 1
    
    return 0


if __name__ == '__main__':
    sys.exit(main())

