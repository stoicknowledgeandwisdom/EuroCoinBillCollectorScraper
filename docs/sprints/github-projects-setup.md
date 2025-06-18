# GitHub Projects Setup Guide - EuroCoin Bill Collector Scraper

## Overview
This guide provides step-by-step instructions for setting up GitHub Projects to track velocity and manage sprints for the EuroCoin Bill Collector Scraper project.

## Prerequisites
- GitHub repository with admin access
- GitHub Projects (Beta) enabled
- Team members with appropriate permissions

## Step 1: Create GitHub Project

### 1.1 Navigate to Projects
1. Go to your GitHub repository
2. Click on the "Projects" tab
3. Click "New project"
4. Select "Board" view
5. Name: "EuroCoin Bill Collector Scraper - Sprint Management"

### 1.2 Configure Project Settings
- **Visibility:** Private (recommended for proprietary projects)
- **Description:** "Sprint-based project management for EuroCoin Bill Collector Scraper development"
- **README:** Link to `/docs/sprints/README.md`

## Step 2: Configure Board Columns

### 2.1 Default Columns Setup
Create the following columns in order:

1. **📋 Backlog**
   - All planned work items
   - Prioritized by product owner

2. **🚀 Sprint Backlog**
   - Current sprint work items
   - Committed stories for active sprint

3. **🔄 In Progress**
   - Items currently being worked on
   - Assigned to team members

4. **👀 Review**
   - Code review and testing
   - Awaiting stakeholder approval

5. **✅ Done**
   - Completed items
   - Meets definition of done

### 2.2 Column Automation
Configure automation rules for each column:

**In Progress:**
- Auto-assign when item moves to column
- Set status to "In Progress"

**Review:**
- Require assignee
- Auto-create pull request link

**Done:**
- Auto-close linked issues
- Update completion timestamp

## Step 3: Configure Custom Fields

### 3.1 Required Custom Fields

#### Story Points (Number)
- **Type:** Number
- **Range:** 1-21 (Fibonacci sequence)
- **Default:** 0
- **Required:** Yes

#### Sprint (Select)
- **Type:** Single select
- **Options:**
  - Sprint 0 (Foundation)
  - Sprint 1 (Core Dev 1)
  - Sprint 2 (Core Dev 2)
  - Sprint 3 (Integration)
  - Sprint 4 (Automation)
  - Sprint 5 (Deployment)
  - Backlog
- **Default:** Backlog

#### Priority (Select)
- **Type:** Single select
- **Options:**
  - 🔴 High
  - 🟡 Medium
  - 🟢 Low
- **Default:** Medium

#### Component (Select)
- **Type:** Single select
- **Options:**
  - 🕷️ Web Scraper
  - 🏢 CRM Integration
  - 📧 Messaging System
  - 🔒 Security & Compliance
  - 🚀 Deployment & Infrastructure
  - 📊 Analytics & Reporting
  - 🧪 Testing & QA
- **Default:** None

#### Effort (Select)
- **Type:** Single select
- **Options:**
  - XS (< 1 day)
  - S (1-2 days)
  - M (3-5 days)
  - L (1-2 weeks)
  - XL (> 2 weeks)
- **Default:** S

### 3.2 Optional Custom Fields

#### Epic (Text)
- **Type:** Text
- **Description:** Epic or theme identifier

#### Acceptance Criteria (Text)
- **Type:** Text
- **Description:** Definition of done for the item

#### Dependencies (Text)
- **Type:** Text
- **Description:** Blocked by or blocking other items

## Step 4: Create Issue Templates

### 4.1 User Story Template
Create `.github/ISSUE_TEMPLATE/user-story.md`:

```markdown
---
name: User Story
about: Create a user story for development
title: 'As a [persona], I want [goal] so that [benefit]'
labels: ['user-story']
assignees: ''
---

## User Story
As a [persona], I want [goal] so that [benefit].

## Acceptance Criteria
- [ ] Criterion 1
- [ ] Criterion 2
- [ ] Criterion 3

## Story Points
Estimate: [1, 2, 3, 5, 8, 13, 21]

## Definition of Done
- [ ] Code is written and tested
- [ ] Code review completed
- [ ] Documentation updated
- [ ] Deployed to development environment

## Additional Context
Add any other context or screenshots about the feature request here.
```

### 4.2 Bug Template
Create `.github/ISSUE_TEMPLATE/bug-report.md`:

```markdown
---
name: Bug Report
about: Create a report to help us improve
title: '[BUG] '
labels: ['bug']
assignees: ''
---

## Bug Description
A clear and concise description of what the bug is.

## Steps to Reproduce
1. Go to '...'
2. Click on '....'
3. Scroll down to '....'
4. See error

## Expected Behavior
A clear and concise description of what you expected to happen.

## Actual Behavior
A clear and concise description of what actually happened.

## Environment
- OS: [e.g. Windows 10, macOS 12]
- Browser: [e.g. Chrome 96, Firefox 95]
- Version: [e.g. 22]

## Story Points
Estimate: [1, 2, 3, 5, 8, 13, 21]

## Priority
- [ ] High
- [ ] Medium
- [ ] Low

## Additional Context
Add any other context about the problem here.
```

## Step 5: Configure Project Views

### 5.1 Sprint Board View
- **Name:** "Current Sprint"
- **Filter:** `sprint:"Sprint [Current]"`
- **Group by:** Status
- **Sort by:** Priority (High to Low)

### 5.2 Velocity Tracking View
- **Name:** "Velocity Dashboard"
- **Type:** Table view
- **Columns:** Title, Sprint, Story Points, Status, Assignee
- **Filter:** `is:closed`
- **Group by:** Sprint

### 5.3 Backlog View
- **Name:** "Product Backlog"
- **Filter:** `sprint:Backlog`
- **Sort by:** Priority, Story Points
- **Group by:** Component

## Step 6: Automation Workflows

### 6.1 Create Workflow File
Create `.github/workflows/project-automation.yml`:

```yaml
name: Project Automation

on:
  issues:
    types: [opened, closed, reopened]
  pull_request:
    types: [opened, closed, merged]

jobs:
  update-project:
    runs-on: ubuntu-latest
    steps:
      - name: Add to Project
        uses: actions/add-to-project@v0.4.0
        with:
          project-url: https://github.com/users/YOUR_USERNAME/projects/PROJECT_NUMBER
          github-token: ${{ secrets.GITHUB_TOKEN }}

      - name: Update Sprint Metrics
        if: github.event.action == 'closed'
        run: |
          echo "Updating velocity metrics for closed issue"
          # Add script to update velocity tracking
```

### 6.2 Velocity Calculation Script
Create `scripts/calculate-velocity.py`:

```python
#!/usr/bin/env python3
"""
Calculate sprint velocity from GitHub Projects data
"""

import os
import requests
from datetime import datetime, timedelta

def calculate_sprint_velocity(project_id, sprint_name):
    """Calculate velocity for a specific sprint"""
    # GitHub GraphQL API call to fetch sprint data
    # Implementation details...
    pass

def update_velocity_tracking():
    """Update velocity tracking documentation"""
    # Update velocity-tracking.md with current data
    pass

if __name__ == "__main__":
    # Run velocity calculations
    pass
```

## Step 7: Team Onboarding

### 7.1 Team Permissions
Ensure team members have appropriate access:
- **Product Owner:** Admin access to project
- **Scrum Master:** Admin access to project
- **Developers:** Write access to project
- **Stakeholders:** Read access to project

### 7.2 Training Materials
Create training documentation:
- How to create and estimate user stories
- How to update story status
- How to track progress during sprints
- How to use burndown charts

## Step 8: Sprint Workflow

### 8.1 Sprint Planning Process
1. Move items from Backlog to Sprint Backlog
2. Assign story points and team members
3. Set sprint milestone dates
4. Create sprint planning notes

### 8.2 Daily Standup Process
1. Review In Progress items
2. Update story status
3. Identify and log blockers
4. Adjust assignments if needed

### 8.3 Sprint Review Process
1. Demonstrate completed features
2. Update Done column with completions
3. Calculate sprint velocity
4. Document lessons learned

### 8.4 Sprint Retrospective Process
1. Review velocity metrics
2. Identify improvement opportunities
3. Create action items for next sprint
4. Update process documentation

## Troubleshooting

### Common Issues
- **Stories not appearing in project:** Check if issue is properly linked to repository
- **Automation not working:** Verify workflow permissions and secrets
- **Velocity calculations incorrect:** Ensure story points are properly assigned

### Support Resources
- [GitHub Projects Documentation](https://docs.github.com/en/issues/planning-and-tracking-with-projects)
- [GitHub Actions Documentation](https://docs.github.com/en/actions)
- Project team Slack channel: #eurocoin-dev

---

**Configuration Guide Version:** 1.0  
**Last Updated:** [Date]  
**Next Review:** [Date]

