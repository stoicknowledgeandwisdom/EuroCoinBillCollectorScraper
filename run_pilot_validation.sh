#!/bin/bash
#
# Pilot Validation Runner Script
# ==============================
#
# Runs the pilot validation with different configurations for 
# EuroCoinBillCollector Step 15: Pilot Launch & Iterative Improvement
#

set -e

# Default configuration
CONFIG_FILE="pilot_config.json"
DRY_RUN=false
VERBOSE=false

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Function to show usage
show_usage() {
    cat << EOF
Usage: $0 [OPTIONS]

Run EuroCoinBillCollector Pilot Validation (Step 15)

OPTIONS:
    -c, --config FILE       Configuration file (default: pilot_config.json)
    -d, --dry-run          Run without sending actual emails
    -v, --verbose          Enable verbose logging
    -h, --help             Show this help message
    --setup                Setup pilot validation environment
    --clean                Clean up pilot validation files
    --report               Show latest validation report

EXAMPLES:
    $0 --dry-run                    # Safe dry run
    $0 --config prod_config.json    # Use production config
    $0 --setup                      # Setup environment first
    $0 --clean && $0 --dry-run      # Clean and run

VALIDATION PHASES:
    1. Limited Scraping (≤ 3 sites, ≤ 100 contacts)
    2. GDPR Consent Capture Testing  
    3. Email Deliverability Validation
    4. Unsubscribe Flow Testing
    5. GitHub Issue Creation for Sprint 2

EOF
}

# Function to setup pilot validation environment
setup_environment() {
    print_status "Setting up pilot validation environment..."
    
    # Create required directories
    mkdir -p data
    mkdir -p logs
    
    # Check if configuration exists
    if [ ! -f "$CONFIG_FILE" ]; then
        if [ -f "pilot_config.template.json" ]; then
            print_status "Creating configuration from template..."
            cp pilot_config.template.json "$CONFIG_FILE"
            print_warning "Please edit $CONFIG_FILE with your settings before running validation"
        else
            print_error "No configuration template found. Please create $CONFIG_FILE"
            exit 1
        fi
    fi
    
    # Check Python dependencies
    print_status "Checking Python dependencies..."
    python -c "
import sys
required_modules = [
    'asyncio', 'json', 'sqlite3', 'pathlib', 
    'smtplib', 'email', 'datetime', 'typing'
]

try:
    # Check basic modules
    for module in required_modules:
        __import__(module)
    
    # Check src modules availability
    sys.path.append('src')
    from scrapers import create_spider
    from crm.gdpr.consent_manager import ConsentManager
    from messaging.email_gateway import EmailGateway
    from messaging.base_gateway import Message
    from crm.models import CommunicationChannel
    
    print('✓ All required dependencies available')
except ImportError as e:
    print(f'✗ Missing dependency: {e}')
    sys.exit(1)
"
    
    if [ $? -eq 0 ]; then
        print_success "Environment setup completed successfully"
    else
        print_error "Environment setup failed - please check dependencies"
        exit 1
    fi
}

# Function to clean up pilot validation files
cleanup_files() {
    print_status "Cleaning up pilot validation files..."
    
    # Remove databases
    rm -f data/pilot_validation.db data/pilot_consent.db
    
    # Remove old reports (keep last 5)
    ls -t pilot_validation_report_*.json 2>/dev/null | tail -n +6 | xargs rm -f
    
    # Remove old logs (keep last 5)  
    ls -t pilot_validation.log.* 2>/dev/null | tail -n +6 | xargs rm -f
    
    print_success "Cleanup completed"
}

# Function to show latest validation report
show_report() {
    LATEST_REPORT=$(ls -t pilot_validation_report_*.json 2>/dev/null | head -1)
    
    if [ -z "$LATEST_REPORT" ]; then
        print_warning "No validation reports found"
        return
    fi
    
    print_status "Latest Validation Report: $LATEST_REPORT"
    echo
    
    # Extract and display summary using Python
    python -c "
import json
import sys

try:
    with open('$LATEST_REPORT', 'r') as f:
        report = json.load(f)
    
    summary = report.get('validation_summary', {})
    scraping = report.get('scraping_results', {})
    issues = report.get('issues', [])
    
    print('=' * 60)
    print('PILOT VALIDATION REPORT SUMMARY')
    print('=' * 60)
    print(f'Duration: {summary.get(\"duration_seconds\", 0):.1f} seconds')
    print(f'Total Issues: {summary.get(\"total_issues\", 0)}')
    print(f'High Severity: {summary.get(\"high_severity_issues\", 0)}')
    print(f'Contacts Scraped: {scraping.get(\"total_contacts\", 0)}')
    print(f'Sites Tested: {scraping.get(\"sites_tested\", 0)}')
    
    if issues:
        print('\nTop Issues:')
        for issue in issues[:3]:
            severity = issue.get('severity', 'unknown').upper()
            title = issue.get('title', 'Unknown')
            print(f'  [{severity}] {title}')
    
    print('=' * 60)
    
except Exception as e:
    print(f'Error reading report: {e}')
    sys.exit(1)
"
}

# Function to validate configuration
validate_config() {
    if [ ! -f "$CONFIG_FILE" ]; then
        print_error "Configuration file not found: $CONFIG_FILE"
        print_status "Run with --setup to create a configuration file"
        exit 1
    fi
    
    # Basic JSON validation
    python -c "
import json
try:
    with open('$CONFIG_FILE', 'r') as f:
        config = json.load(f)
    print('✓ Configuration file is valid JSON')
except json.JSONDecodeError as e:
    print(f'✗ Invalid JSON in configuration: {e}')
    exit(1)
except Exception as e:
    print(f'✗ Error reading configuration: {e}')
    exit(1)
"
    
    if [ $? -ne 0 ]; then
        exit 1
    fi
}

# Function to run pilot validation
run_validation() {
    print_status "Starting EuroCoinBillCollector Pilot Validation..."
    print_status "Configuration: $CONFIG_FILE"
    
    if [ "$DRY_RUN" = true ]; then
        print_warning "Running in DRY RUN mode - no emails will be sent"
    fi
    
    # Build command
    CMD="python pilot_validation.py --config $CONFIG_FILE"
    
    if [ "$DRY_RUN" = true ]; then
        CMD="$CMD --dry-run"
    fi
    
    if [ "$VERBOSE" = true ]; then
        CMD="$CMD --verbose"
    fi
    
    # Run validation
    print_status "Executing: $CMD"
    echo
    
    if eval $CMD; then
        print_success "Pilot validation completed successfully"
        echo
        print_status "Generated files:"
        ls -la pilot_validation_report_*.json 2>/dev/null | tail -1
        ls -la data/pilot_*.db 2>/dev/null
        ls -la pilot_validation.log 2>/dev/null
    else
        print_error "Pilot validation failed"
        exit 1
    fi
}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        -c|--config)
            CONFIG_FILE="$2"
            shift 2
            ;;
        -d|--dry-run)
            DRY_RUN=true
            shift
            ;;
        -v|--verbose)
            VERBOSE=true
            shift
            ;;
        --setup)
            setup_environment
            exit 0
            ;;
        --clean)
            cleanup_files
            exit 0
            ;;
        --report)
            show_report
            exit 0
            ;;
        -h|--help)
            show_usage
            exit 0
            ;;
        *)
            print_error "Unknown option: $1"
            show_usage
            exit 1
            ;;
    esac
done

# Main execution
print_status "EuroCoinBillCollector Pilot Validation Runner"
print_status "Step 15: Pilot Launch & Iterative Improvement"
echo

# Validate configuration
validate_config

# Run the validation
run_validation

print_success "Pilot validation process completed!"
print_status "Review the generated report and check GitHub issues for Sprint 2 planning"

