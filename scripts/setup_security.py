#!/usr/bin/env python3
"""
Security Setup Script for Euro Coin Collector Scraper

This script helps set up the security tools and configuration for the project.
"""

import os
import subprocess
import sys
import shutil
from pathlib import Path


def run_command(command, description="", check=True):
    """Run a shell command with error handling."""
    print(f"🔧 {description}")
    print(f"   Running: {command}")
    
    try:
        result = subprocess.run(
            command,
            shell=True,
            check=check,
            capture_output=True,
            text=True
        )
        if result.stdout:
            print(f"   ✅ {result.stdout.strip()}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"   ❌ Error: {e}")
        if e.stderr:
            print(f"   ❌ {e.stderr.strip()}")
        return False


def check_command_exists(command):
    """Check if a command exists in the system."""
    return shutil.which(command) is not None


def install_security_tools():
    """Install security tools and dependencies."""
    print("🛡️  Installing Security Tools")
    print("=" * 50)
    
    # Check Python version
    python_version = sys.version_info
    if python_version < (3, 11):
        print(f"❌ Python 3.11+ required, found {python_version.major}.{python_version.minor}")
        return False
    
    print(f"✅ Python {python_version.major}.{python_version.minor}.{python_version.micro}")
    
    # Install pip requirements
    security_requirements = [
        "requirements_security.txt",
        "requirements_scrapers.txt",
        "requirements_gdpr.txt",
        "requirements_messaging.txt",
        "requirements_lead_scoring.txt"
    ]
    
    for req_file in security_requirements:
        if os.path.exists(req_file):
            if not run_command(
                f"pip install -r {req_file}",
                f"Installing {req_file}",
                check=False
            ):
                print(f"⚠️  Warning: Failed to install {req_file}")
    
    # Install pre-commit hooks
    if not run_command("pre-commit --version", "Checking pre-commit", check=False):
        run_command("pip install pre-commit", "Installing pre-commit")
    
    if not run_command("pre-commit install", "Installing pre-commit hooks"):
        return False
    
    print("\n✅ Security tools installation complete!")
    return True


def setup_environment():
    """Set up environment configuration."""
    print("\n🔧 Setting up Environment Configuration")
    print("=" * 50)
    
    env_template = ".env.template"
    env_file = ".env"
    
    if not os.path.exists(env_template):
        print(f"❌ Environment template {env_template} not found")
        return False
    
    if not os.path.exists(env_file):
        shutil.copy(env_template, env_file)
        print(f"✅ Created {env_file} from template")
        print("⚠️  Please edit .env file with your actual values")
    else:
        print(f"✅ {env_file} already exists")
    
    # Add .env to .gitignore if not already there
    gitignore_path = ".gitignore"
    if os.path.exists(gitignore_path):
        with open(gitignore_path, 'r') as f:
            gitignore_content = f.read()
        
        if ".env" not in gitignore_content:
            with open(gitignore_path, 'a') as f:
                f.write("\n# Environment variables\n.env\n")
            print("✅ Added .env to .gitignore")
    
    return True


def setup_docker_volumes():
    """Set up Docker volume directories."""
    print("\n🐳 Setting up Docker Volumes")
    print("=" * 50)
    
    volume_dirs = [
        "infra/volumes/postgres",
        "infra/volumes/redis", 
        "infra/volumes/logs",
        "infra/volumes/cache"
    ]
    
    for vol_dir in volume_dirs:
        os.makedirs(vol_dir, exist_ok=True)
        print(f"✅ Created volume directory: {vol_dir}")
    
    return True


def run_security_checks():
    """Run initial security scans."""
    print("\n🔍 Running Initial Security Checks")
    print("=" * 50)
    
    # Run pre-commit on all files
    if not run_command(
        "pre-commit run --all-files",
        "Running pre-commit hooks on all files",
        check=False
    ):
        print("⚠️  Some pre-commit checks failed - this is normal for initial setup")
    
    # Run individual security tools
    security_commands = [
        ("bandit -r src/ || true", "Running Bandit security scan"),
        ("safety check || true", "Running Safety dependency check"),
        ("gitleaks detect --source=. || true", "Running Gitleaks secrets scan"),
    ]
    
    for command, description in security_commands:
        run_command(command, description, check=False)
    
    return True


def check_docker_setup():
    """Check Docker and Docker Compose setup."""
    print("\n🐳 Checking Docker Setup")
    print("=" * 50)
    
    if not check_command_exists("docker"):
        print("❌ Docker not found. Please install Docker.")
        return False
    
    if not check_command_exists("docker-compose"):
        print("❌ Docker Compose not found. Please install Docker Compose.")
        return False
    
    # Test Docker
    if not run_command("docker --version", "Checking Docker version"):
        return False
    
    if not run_command("docker-compose --version", "Checking Docker Compose version"):
        return False
    
    print("✅ Docker setup verified")
    return True


def display_next_steps():
    """Display next steps for the user."""
    print("\n🎉 Security Setup Complete!")
    print("=" * 50)
    print("""
Next Steps:

1. 📝 Configure Environment:
   - Edit .env file with your actual API keys and secrets
   - Never commit the .env file to version control

2. 🔧 Run Security Tools:
   - Run: pre-commit run --all-files
   - Fix any issues found by the security tools

3. 🐳 Docker Setup:
   - Build containers: docker-compose -f infra/compose.yml build
   - Run services: docker-compose -f infra/compose.yml up -d

4. 📊 GitHub Integration:
   - Push your changes to trigger CI/CD pipeline
   - Check GitHub Security tab for vulnerability reports

5. 📚 Documentation:
   - Read docs/security_setup.md for detailed information
   - Review security best practices

6. 🔄 Regular Maintenance:
   - Review Dependabot PRs weekly
   - Update security tools monthly
   - Run security audits quarterly

Security Tools Available:
- bandit (Python security linter)
- semgrep (Static analysis)
- safety (Dependency vulnerabilities)
- gitleaks (Secrets detection)
- trivy (Container scanning)
- pre-commit (Automated checks)

For help: See docs/security_setup.md or contact the security team.
    """)


def main():
    """Main setup function."""
    print("🛡️  Euro Coin Collector Scraper - Security Setup")
    print("=" * 60)
    print("This script will set up security tools and configuration.")
    print()
    
    # Change to project root directory
    script_dir = Path(__file__).parent
    project_root = script_dir.parent
    os.chdir(project_root)
    print(f"📁 Working directory: {os.getcwd()}")
    
    # Run setup steps
    steps = [
        ("Installing Security Tools", install_security_tools),
        ("Setting up Environment", setup_environment),
        ("Setting up Docker Volumes", setup_docker_volumes),
        ("Checking Docker Setup", check_docker_setup),
        ("Running Security Checks", run_security_checks),
    ]
    
    success = True
    for step_name, step_func in steps:
        try:
            if not step_func():
                print(f"❌ {step_name} failed")
                success = False
                break
        except Exception as e:
            print(f"❌ {step_name} failed with error: {e}")
            success = False
            break
    
    if success:
        display_next_steps()
        print("\n✅ Security setup completed successfully!")
        return 0
    else:
        print("\n❌ Security setup failed. Please check the errors above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())

