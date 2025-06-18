#!/usr/bin/env pwsh
# Euro Coin Collector Scraper - Setup Script
# ==========================================

Write-Host "🚀 Setting up Euro Coin Collector Scraper..." -ForegroundColor Green

# Check Python version
Write-Host "📋 Checking Python version..." -ForegroundColor Blue
$pythonVersion = python --version 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Python not found. Please install Python 3.11 or higher." -ForegroundColor Red
    exit 1
}
Write-Host "✅ Found: $pythonVersion" -ForegroundColor Green

# Create virtual environment
Write-Host "🔧 Creating virtual environment..." -ForegroundColor Blue
if (Test-Path ".venv") {
    Write-Host "⚠️  Virtual environment already exists. Skipping creation." -ForegroundColor Yellow
} else {
    python -m venv .venv
    if ($LASTEXITCODE -eq 0) {
        Write-Host "✅ Virtual environment created successfully" -ForegroundColor Green
    } else {
        Write-Host "❌ Failed to create virtual environment" -ForegroundColor Red
        exit 1
    }
}

# Activate virtual environment
Write-Host "🔌 Activating virtual environment..." -ForegroundColor Blue
try {
    & ".\.venv\Scripts\Activate.ps1"
    Write-Host "✅ Virtual environment activated" -ForegroundColor Green
} catch {
    Write-Host "⚠️  Could not activate virtual environment. You may need to run:" -ForegroundColor Yellow
    Write-Host "   Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser" -ForegroundColor Cyan
    Write-Host "Then run this script again." -ForegroundColor Cyan
    exit 1
}

# Upgrade pip
Write-Host "📦 Upgrading pip..." -ForegroundColor Blue
python -m pip install --upgrade pip

# Install dependencies
Write-Host "📚 Installing dependencies..." -ForegroundColor Blue
pip install -r requirements.txt

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Dependencies installed successfully" -ForegroundColor Green
} else {
    Write-Host "❌ Failed to install dependencies" -ForegroundColor Red
    exit 1
}

# Install Playwright browsers
Write-Host "🎭 Installing Playwright browsers..." -ForegroundColor Blue
playwright install

# Create necessary directories
Write-Host "📁 Creating necessary directories..." -ForegroundColor Blue
$directories = @("logs", "uploads", "models", "data/exports")
foreach ($dir in $directories) {
    if (!(Test-Path $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
        Write-Host "✅ Created directory: $dir" -ForegroundColor Green
    }
}

# Install pre-commit hooks
Write-Host "🔗 Installing pre-commit hooks..." -ForegroundColor Blue
pre-commit install

Write-Host ""
Write-Host "🎉 Setup completed successfully!" -ForegroundColor Green
Write-Host ""
Write-Host "📋 Next steps:" -ForegroundColor Cyan
Write-Host "1. Configure your .env file with actual API keys and database settings" -ForegroundColor White
Write-Host "2. Set up PostgreSQL and Redis (use Docker Compose: docker-compose -f infra/compose.yml up -d)" -ForegroundColor White
Write-Host "3. Run database migrations: alembic upgrade head" -ForegroundColor White
Write-Host "4. Start the system: python run_system.py start" -ForegroundColor White
Write-Host "5. Visit http://localhost:8000/docs for API documentation" -ForegroundColor White
Write-Host ""
Write-Host "🔧 Useful commands:" -ForegroundColor Cyan
Write-Host "   python run_system.py --help    # See all available commands" -ForegroundColor White
Write-Host "   python pilot_validation.py     # Run pilot validation" -ForegroundColor White
Write-Host "   pytest tests/                  # Run test suite" -ForegroundColor White
Write-Host ""

