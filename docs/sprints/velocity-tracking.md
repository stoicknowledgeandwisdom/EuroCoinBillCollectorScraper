# Velocity Tracking - EuroCoin Bill Collector Scraper

## Overview

This document outlines the velocity tracking methodology for the EuroCoin Bill Collector Scraper project using GitHub Projects as the primary tool for measurement and analysis.

## Tracking Methodology

### Story Point Estimation
- **Fibonacci Scale:** 1, 2, 3, 5, 8, 13, 21
- **Planning Poker:** Team-based estimation sessions
- **Reference Stories:** Baseline tasks for calibration

### Velocity Calculation
```
Sprint Velocity = Total Story Points Completed / Sprint Duration
Team Velocity = Average of last 3 sprints
```

## GitHub Projects Configuration

### Board Structure
1. **Backlog:** All planned work items
2. **Sprint Backlog:** Current sprint work
3. **In Progress:** Active development
4. **Review:** Code review and testing
5. **Done:** Completed items

### Custom Fields
- Story Points (Number)
- Sprint Assignment (Select)
- Priority (Select: High, Medium, Low)
- Component (Select: Scraper, CRM, Messaging, etc.)
- Assignee (Person)

### Velocity Metrics Dashboard

#### Sprint 0 Target Metrics
- **Duration:** 1 week (5 days)
- **Target Velocity:** 15-20 story points
- **Focus:** Foundation setup and architecture

#### Sprint 1-4 Target Metrics
- **Duration:** 2 weeks (10 days each)
- **Target Velocity:** 25-35 story points per sprint
- **Focus:** Feature development and integration

#### Sprint 5 Target Metrics
- **Duration:** 1 week (5 days)
- **Target Velocity:** 15-20 story points
- **Focus:** Deployment and go-live activities

## Velocity Tracking Template

### Sprint Velocity Report
```markdown
## Sprint [N] Velocity Report

**Sprint Duration:** [Start Date] to [End Date]
**Planned Points:** [Number]
**Completed Points:** [Number]
**Completion Rate:** [Percentage]

### Burndown Analysis
- Day 1: [Points Remaining]
- Day 2: [Points Remaining]
- ...
- Final: [Points Remaining]

### Velocity Trends
- Current Sprint: [Points]
- Previous Sprint: [Points]
- 3-Sprint Average: [Points]

### Factors Affecting Velocity
- Technical challenges
- Scope changes
- External dependencies
- Team availability
```

## Velocity Indicators

### Green Indicators (Healthy Velocity)
- ✅ Consistent sprint completion (90%+ of planned points)
- ✅ Stable velocity trend (±15% variance)
- ✅ Minimal scope creep (<10% of sprint)
- ✅ Technical debt under control

### Yellow Indicators (Monitor Closely)
- ⚠️ Sprint completion rate 70-89%
- ⚠️ Velocity variance 15-25%
- ⚠️ Scope changes 10-20% of sprint
- ⚠️ Increasing technical debt

### Red Indicators (Action Required)
- ❌ Sprint completion rate <70%
- ❌ Velocity variance >25%
- ❌ Scope changes >20% of sprint
- ❌ Significant technical debt accumulation

## Action Items for Velocity Improvement

### Low Velocity Actions
1. Break down large stories into smaller tasks
2. Address technical debt during sprint planning
3. Improve estimation accuracy through retrospectives
4. Identify and remove impediments

### High Velocity Sustainability
1. Maintain code quality standards
2. Invest in automation and tooling
3. Regular knowledge sharing sessions
4. Prevent team burnout through sustainable pace

## Reporting Schedule

- **Daily:** Burndown chart updates
- **Weekly:** Mid-sprint velocity check
- **End of Sprint:** Complete velocity report
- **Monthly:** Velocity trend analysis and planning adjustments

## GitHub Projects Automation

### Automated Workflows
```yaml
# Example workflow for velocity tracking
name: Sprint Velocity Tracking
on:
  issues:
    types: [closed]
  pull_request:
    types: [closed]

jobs:
  update-velocity:
    runs-on: ubuntu-latest
    steps:
      - name: Update Sprint Metrics
        uses: github/project-automation@v1
        with:
          project-url: ${{ secrets.PROJECT_URL }}
          github-token: ${{ secrets.GITHUB_TOKEN }}
```

## Integration with Retrospectives

Velocity data feeds directly into sprint retrospectives:
- **What went well:** High velocity periods and contributing factors
- **What could improve:** Low velocity periods and root causes
- **Action items:** Specific improvements to velocity and process

## Historical Velocity Data

### Sprint Velocity History
| Sprint | Planned | Completed | Velocity | Completion % |
|--------|---------|-----------|----------|--------------|
| 0      | TBD     | TBD       | TBD      | TBD%         |
| 1      | TBD     | TBD       | TBD      | TBD%         |
| 2      | TBD     | TBD       | TBD      | TBD%         |
| 3      | TBD     | TBD       | TBD      | TBD%         |
| 4      | TBD     | TBD       | TBD      | TBD%         |
| 5      | TBD     | TBD       | TBD      | TBD%         |

*Table will be updated as sprints complete*

---

**Last Updated:** [Date]  
**Next Review:** [Date]  
**Owner:** Product Owner / Scrum Master

