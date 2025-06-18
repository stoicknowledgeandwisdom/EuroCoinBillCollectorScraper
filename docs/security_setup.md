# Security Hardening & DevSecOps Setup

This document outlines the comprehensive security hardening and DevSecOps implementation for the Euro Coin Collector Scraper project.

## Overview

We have implemented a multi-layered security approach that includes:

- ✅ **Static Application Security Testing (SAST)** with Bandit and Semgrep
- ✅ **Secrets Detection** with Gitleaks
- ✅ **Container Security Scanning** with Trivy
- ✅ **Dependency Vulnerability Scanning** with Safety
- ✅ **Pre-commit Hooks** for code quality and security
- ✅ **Automated Dependency Updates** with Dependabot
- ✅ **Secure Docker Containers** with non-root users and read-only filesystems

## Security Tools Implementation

### 1. Static Application Security Testing (SAST)

#### Bandit
- **Purpose**: Scans Python code for common security issues
- **Configuration**: `.banditrc` and `pyproject.toml`
- **CI Integration**: Runs on every push and PR
- **Exclusions**: Test files and specific false positives

#### Semgrep
- **Purpose**: Advanced static analysis for security vulnerabilities
- **Configuration**: Uses default rules with auto-configuration
- **CI Integration**: Integrated in GitHub Actions workflow
- **Coverage**: Detects OWASP Top 10 vulnerabilities

### 2. Secrets Detection

#### Gitleaks
- **Purpose**: Scans Git repository for leaked secrets and credentials
- **Configuration**: `.gitleaks.toml` with custom rules
- **Features**:
  - Detects API keys, passwords, tokens
  - Custom rules for Euro coin collector specific credentials
  - Allowlist for test data and examples
  - Historical scanning of entire Git history

### 3. Container Security

#### Trivy
- **Purpose**: Comprehensive vulnerability scanner for containers
- **Features**:
  - Base image vulnerability scanning
  - Application dependency scanning
  - Filesystem scanning
  - Integration with GitHub Security tab

#### Docker Security Hardening
- **Non-root users**: All containers run as non-privileged users
- **Read-only filesystems**: Container root filesystems are read-only
- **Capability dropping**: Minimal Linux capabilities
- **Resource limits**: CPU and memory constraints
- **Security options**: No new privileges, seccomp profiles

### 4. Dependency Management

#### Safety
- **Purpose**: Scans Python dependencies for known vulnerabilities
- **Integration**: Pre-commit hooks and CI pipeline
- **Database**: Uses PyUp.io vulnerability database

#### Dependabot
- **Purpose**: Automated dependency updates
- **Configuration**: `.github/dependabot.yml`
- **Features**:
  - Weekly security updates
  - Grouped updates by category
  - Automatic PR creation
  - Integration with security tools

### 5. Pre-commit Hooks

Comprehensive pre-commit configuration includes:

```yaml
# Code Quality
- black (formatting)
- isort (import sorting)
- mypy (type checking)
- flake8 (linting)
- pydocstyle (docstring checking)

# Security
- bandit (security linting)
- gitleaks (secrets detection)
- semgrep (SAST)
- safety (dependency scanning)

# Infrastructure
- hadolint (Dockerfile linting)
- prettier (YAML formatting)
- shellcheck (shell script linting)
```

## CI/CD Security Pipeline

### GitHub Actions Workflow

Our security workflow (`.github/workflows/security.yml`) includes:

1. **Security Scan Job**:
   - Bandit security scanning
   - Semgrep analysis
   - Safety dependency checking
   - SARIF report upload to GitHub Security tab

2. **Secrets Scan Job**:
   - Gitleaks secrets detection
   - Full repository history scanning

3. **Docker Security Job**:
   - Trivy container scanning
   - Base image vulnerability assessment
   - Filesystem security analysis

4. **Code Quality Job**:
   - Black formatting verification
   - isort import checking
   - MyPy type validation
   - PyLint code analysis

### Scheduled Security Scans

- **Weekly automated scans** every Monday at 2 AM
- **Triggered on**: Push to main/master/develop branches
- **PR validation**: Security checks on all pull requests

## Docker Compose Security Features

### Container Hardening

```yaml
# Security hardening features in compose.yml
security_opt:
  - no-new-privileges:true
  - seccomp:unconfined

cap_drop:
  - ALL

user: "1001:1001"  # Non-root user
read_only: true    # Read-only filesystem

tmpfs:
  - /tmp:noexec,nosuid,size=100m
```

### Network Security
- **Custom bridge network** with isolated subnet
- **No external exposure** except through reverse proxy
- **Internal service communication** only

### Resource Constraints
- **CPU limits**: Prevent resource exhaustion
- **Memory limits**: Protect against memory leaks
- **Storage limits**: Constrain temporary filesystem usage

## Environment Security

### Secrets Management
- **Environment variables**: Stored in `.env` file (not committed)
- **Template provided**: `.env.template` with placeholder values
- **Secret rotation**: Documented procedures for key rotation

### Encryption
- **At-rest encryption**: Database and Redis encryption
- **In-transit encryption**: TLS for all external communications
- **Key management**: Separate encryption keys for different purposes

## GDPR and Compliance

### Data Protection
- **Audit logging**: Comprehensive audit trail for data access
- **Data encryption**: Personal data encrypted with strong algorithms
- **Consent management**: Granular consent tracking
- **Data portability**: Export functionality for user data
- **Right to erasure**: Secure data deletion procedures

### Security Headers
- **CORS configuration**: Restrictive cross-origin policies
- **Security headers**: CSP, HSTS, X-Frame-Options
- **Rate limiting**: Protection against abuse

## Installation and Setup

### 1. Install Security Tools

```bash
# Install pre-commit
pip install pre-commit

# Install security requirements
pip install -r requirements_security.txt

# Install pre-commit hooks
pre-commit install
```

### 2. Configure Environment

```bash
# Copy environment template
cp .env.template .env

# Edit .env with your actual values
# NEVER commit the .env file
```

### 3. Run Security Scans Locally

```bash
# Run all pre-commit hooks
pre-commit run --all-files

# Run specific security tools
bandit -r src/
semgrep --config=auto src/
safety check
gitleaks detect --source=.
```

### 4. Docker Security Setup

```bash
# Build secure containers
docker-compose -f infra/compose.yml build

# Run with security hardening
docker-compose -f infra/compose.yml up -d

# Scan containers with Trivy
trivy image euro-coin-scraper:latest
```

## Security Monitoring

### Continuous Monitoring
- **GitHub Security tab**: Centralized vulnerability dashboard
- **SARIF reports**: Standardized security findings format
- **Artifact storage**: Security reports archived for analysis

### Alerts and Notifications
- **Security advisories**: Automated Dependabot alerts
- **CI failures**: Immediate notification on security issues
- **Scheduled reports**: Weekly security status updates

## Security Policies

### Code Review Requirements
- **Security team review**: Required for security-related changes
- **Automated checks**: All security tools must pass
- **Documentation updates**: Security documentation must be updated

### Incident Response
- **Vulnerability disclosure**: Responsible disclosure process
- **Patch management**: Rapid response to security vulnerabilities
- **Security updates**: Prioritized over feature development

## Maintenance and Updates

### Regular Tasks
- **Weekly**: Review Dependabot PRs
- **Monthly**: Update security tool configurations
- **Quarterly**: Security audit and penetration testing
- **Annually**: Full security architecture review

### Tool Updates
- **Security tools**: Keep scanners updated to latest versions
- **Base images**: Regular Docker base image updates
- **Dependencies**: Automated updates with security prioritization

## Best Practices

### Development
1. **Never commit secrets** - Use environment variables
2. **Run pre-commit hooks** - Fix issues before pushing
3. **Review security findings** - Don't ignore security warnings
4. **Test security features** - Include security tests in test suite

### Deployment
1. **Use secure defaults** - Follow principle of least privilege
2. **Monitor security metrics** - Track security KPIs
3. **Regular updates** - Keep all components updated
4. **Backup strategies** - Secure backup and recovery procedures

### Operations
1. **Log security events** - Comprehensive audit logging
2. **Monitor for anomalies** - Automated threat detection
3. **Incident response** - Well-defined response procedures
4. **Regular assessments** - Periodic security evaluations

## Compliance and Reporting

### Security Reports
- **SARIF format**: Standardized security findings
- **Dashboard integration**: GitHub Security tab
- **Trend analysis**: Historical security metrics
- **Compliance reports**: GDPR and regulatory compliance

### Audit Trail
- **Code changes**: All security-related changes tracked
- **Tool configurations**: Version-controlled security configs
- **Access logs**: Comprehensive access logging
- **Incident reports**: Documented security incidents

## Troubleshooting

### Common Issues

#### Pre-commit Hook Failures
```bash
# Update pre-commit hooks
pre-commit autoupdate

# Clear pre-commit cache
pre-commit clean
```

#### False Positives
- **Bandit**: Add `# nosec` comments with justification
- **Semgrep**: Configure exclusions in `pyproject.toml`
- **Gitleaks**: Update allowlist in `.gitleaks.toml`

#### Container Security Issues
- **Permission denied**: Check user IDs and file permissions
- **Read-only filesystem**: Ensure writable paths use tmpfs
- **Network connectivity**: Verify Docker network configuration

### Getting Help

For security-related questions or issues:
1. Check the documentation in `docs/`
2. Review GitHub Issues and Discussions
3. Contact the security team
4. Follow responsible disclosure for vulnerabilities

---

**Note**: This security setup represents industry best practices for DevSecOps. Regular reviews and updates are essential to maintain security posture.

