# EyeSphere Phase 2 Production-Readiness Implementation Plan

## Objective

Make EyeSphere Phase 2 production-ready within 14 working days:

- Days 1-9: implementation, remediation, UI hardening, resilience, and load-balancer setup.
- Days 10-14: stress, load, soak, spike, failover, security, and recovery testing only.

No new feature development is allowed during the stress-testing period. The existing
critical and high security findings in `SECURITY_VULNERABILITIES_REPORT.md` are
release-blocking. The production settings must not be changed until secrets,
authorization, and cookie/JWT behavior have been verified.

## Current Baseline

- Django 6.0.1 monolith with Django REST Framework and server-rendered templates.
- Gunicorn on Render; PostgreSQL on Neon; optional Redis/Celery and read replica.
- Existing security risks include `DEBUG=True`, wildcard hosts, JWT storage exposure,
  missing object-level authorization, unrestricted endpoints, weak exception handling,
  missing rate limiting, and refresh-token rotation gaps.
- Preserve the existing patient, optometrist, doctor, and admin workflows unless a
  security or reliability requirement requires a change.

## Success Criteria

Release is approved only when all of the following are demonstrated:

- All critical and high security findings are closed and re-tested.
- Production is free of sample keys and development settings.
- Every patient, examination, prescription, report, and appointment API enforces
  authentication and object-level authorization.
- The application runs behind a load balancer with at least two healthy web instances.
- Database and Redis are externalized; no SQLite or local-memory session state is used
  for production-critical data.
- Health checks cover application readiness and required dependencies.
- Monitoring, structured audit logs, alerts, backups, and rollback are operational.
- The UI passes responsive, keyboard, accessibility, and browser regression checks.
- Stress testing meets the agreed capacity target, with no unresolved severe data,
  security, or availability defects.

## Day-by-Day Plan

### Day 1 - Baseline and Release Controls

- Freeze the production deployment and create a release branch.
- Run Django deployment checks, dependency audits, migration checks, and the existing test suites.
- Capture baseline response times, error rates, and database/Redis requirements.
- Create environment-variable inventory and remove secrets from source control.
- Establish staging, production-like data, rollback, and issue-tracking procedures.
- Define capacity targets with the business owner: peak concurrent users, throughput,
  response-time limits, and acceptable error rate.

**Exit:** test and security baseline recorded; staging environment available.

### Day 2 - Production Configuration and Secrets

- Set `DEBUG=False`, explicit `ALLOWED_HOSTS`, exact trusted origins, HTTPS redirects,
  HSTS, secure cookies, session/CSRF cookie hardening, and secure proxy-header handling.
- Add environment validation so required secrets fail startup when missing.
- Rotate Django, JWT, database, SMTP, Redis, OAuth, and integration credentials.
- Prevent credential and exception detail exposure in logs and responses.
- Configure restrictive CSP and security headers after inventorying inline scripts/styles.
- Pin Python and dependency versions and add a reproducible build process.

**Exit:** `python manage.py check --deploy` passes without development settings.

### Day 3 - Authentication, Token, and Session Hardening

- Move JWT authentication to secure, httpOnly, SameSite cookies or use server-backed
  sessions for template workflows. Do not retain access/refresh tokens in localStorage.
- Rotate and blacklist refresh tokens; define short access-token and refresh-token lifetimes.
- Add logout invalidation and password-change session invalidation.
- Implement login, password-reset, and OTP/enrollment rate limits.
- Apply strong password validation, confirmation checks, and account-lockout controls.
- Centralize authentication configuration and remove CSRF bypasses that weaken endpoints.

**Exit:** login, refresh, logout, and account-recovery flows pass security tests.

### Day 4 - Authorization and Sensitive Data Protection

- Remediate CVE-003 through CVE-008: require authentication and role checks on every
  endpoint, including list, detail, create, update, delete, PDF, and export routes.
- Add object-level ownership checks for patients, optometrists, doctors, and examinations.
- Ensure users cannot enumerate or mutate records belonging to another principal.
- Remove passwords and sensitive fields from serializers and unnecessary template context.
- Add query scoping for patient history and all medical reports.
- Use atomic transactions for multi-table examination, appointment, and redemption updates.

**Exit:** role and ownership matrix passes both positive and negative authorization tests.

### Day 5 - API Safety and Data Integrity

- Add DRF throttling, pagination, bounded ordering/filtering, and maximum upload sizes.
- Validate all medical fields, identifiers, dates, enums, file types, and form boundaries.
- Replace broad exception responses with safe generic client messages and internal tracing.
- Add transaction, migration, and rollback tests for all financial and clinical write flows.
- Protect file and media downloads with authorization and avoid serving unverified paths.
- Move report/media storage to durable object storage with private signed URLs if local disk
  is used only for ephemeral staging.

**Exit:** malformed input, oversized payload, enumeration, and unsafe download tests pass.

### Day 6 - UI and Responsive Production Hardening

- Audit the landing, login, registration, dashboards, appointment, examination, PDF,
  and mobile/vision-test workflows on desktop and mobile breakpoints.
- Fix layout overflow, modal/navigation issues, unreadable text, inconsistent spacing,
  touch targets, and long/empty/loading/error states.
- Apply accessible labels, focus states, keyboard navigation, visible form errors,
  skip links, dialog semantics, color contrast, and reduced-motion support.
- Remove stale or duplicated UI elements and add clear disabled/loading/success/failure feedback.
- Preserve accessibility during PDF/download flows and template-to-JavaScript interactions.

**Exit:** visual review complete and WCAG 2.1 AA keyboard/contrast checks pass.

### Day 7 - Observability, Audit, and Operations

- Add `/health/live` and `/health/ready` endpoints with dependency-aware readiness.
- Configure structured request and application logs with correlation IDs.
- Record authentication, role changes, record access, exports, and administrative actions
  without storing passwords or unnecessary medical data in logs.
- Configure uptime, latency, 5xx, database, Redis, worker, disk, backup, and certificate alerts.
- Document runbooks for application restart, database outage, Redis outage, deploy rollback,
  key rotation, incident response, and data recovery.
- Add readiness startup order for web, Celery, Redis, migrations, and database replica settings.

**Exit:** synthetic monitoring and alert routing verified in staging.

### Day 8 - Load-Balancer and Fault-Tolerance Architecture

Deploy a layer-7 load balancer ahead of at least two Gunicorn web instances:

- Distribute traffic using health-aware least-connections or round-robin routing.
- Keep state off web-process memory: shared Redis/cache and database-backed sessions.
- Configure HTTPS termination, TLS renewal, HTTP-to-HTTPS redirects, timeouts,
  connection limits, request-size limits, and WAF/rate-limit rules where supported.
- Add independent web-instance health checks and automatic unhealthy-instance removal.
- Configure graceful shutdown and rolling deployment so sessions and in-flight requests survive.
- Ensure Celery workers, Redis, migrations, and database connections are separately scaled.
- For the current Render deployment, use managed load balancing or a supported
  cloud edge/load-balancer service; an application replica must not share a local SQLite
  database or local cache.
- Add database backup/PITR and a replica/failover procedure; clearly document whether
  read-replica routing is failover-capable or read-scaling only.

**Exit:** one web instance can be stopped without request loss or session invalidation.

### Day 9 - Final Remediation, Security Regression, and Go/No-Go

- Remediate CVE-011 through CVE-024 as applicable: generic errors, transaction boundaries,
  server-side role checks, field validation, pagination, host/CORS policy, audit logging,
  timezone, duplicate-exam, CSRF, confirmation, and model defaults.
- Run migration test, backup/restore test, rollback test, and deployment smoke test.
- Run Bandit, dependency/SCA audit, OWASP ZAP baseline, Django deploy checks, and authorization tests.
- Freeze the release: test data, configuration, runbooks, and evidence are stored together.
- Conduct an explicit go/no-go review with engineering, product, security, and operations approval.

**Exit:** only the five stress-testing days remain before release; no feature work remains.

## Stress-Testing Period - Days 10-14

This period is reserved exclusively for stress and resilience testing. One defect may be
fixed when required to protect the release, but feature changes are prohibited.

### Day 10 - Load and Capacity Testing

- Establish a repeatable k6/JMeter/Locust or equivalent test suite.
- Exercise representative patient, optometrist, doctor, PDF, appointment, upload,
  login, and search flows.
- Run ramp-up, sustained-load, and capacity-boundary tests.
- Capture p50/p95/p99 latency, throughput, error rate, CPU, memory, DB/Redis latency,
  connection pools, and worker queue depth.
- Target thresholds must be agreed on Day 1; suggested starting gates are p95 < 2 seconds,
  0-1% HTTP 5xx under normal capacity, and no database connection saturation.

**Exit:** target capacity is proven or a bottleneck is isolated and corrected.

### Day 11 - Spike and Endurance Testing

- Run sudden 2x-5x traffic spikes and immediate ramp-down.
- Run a multi-hour soak test at expected peak plus a margin agreed by operations.
- Check for memory growth, thread/process leaks, session growth, queue growth,
  database locks, log volume, and file-descriptor exhaustion.
- Repeat representative transactions during the soak to verify data consistency.

**Exit:** no progressive resource leak or data inconsistency; auto-scaling and backpressure work.

### Day 12 - Failover and Fault Injection

- Stop one web instance and repeat normal traffic.
- Drain, restart, and roll a web instance one at a time.
- Fail the Redis/cache dependency and verify the approved fallback behavior.
- Fail or delay database access and confirm timeouts and safe error responses.
- Stop/start a Celery worker and verify queued jobs recover or remain durable.
- Test database read-replica lag or replica removal where applicable.
- Validate backup restore, DNS/TLS, and one controlled application rollback.

**Exit:** recovery time and request impact meet the production fault-tolerance objectives.

### Day 13 - Security and Abuse Testing

- Run authenticated/unauthenticated, cross-role, ID-enumeration, replay, and CSRF tests.
- Test login/reset throttles, malformed JWTs, expired/rotated refresh tokens,
  cookie/session boundaries, file uploads, PDF access, and API pagination limits.
- Re-run OWASP ZAP, Bandit, dependency scans, and any approved penetration test.
- Verify no secrets, stack traces, personal data, or medical records leak through
  responses, logs, exports, or monitoring.

**Exit:** no unresolved critical/high findings or exploitable authorization defects.

### Day 14 - Final Soak, Disaster-Rehearsal, and Sign-Off

- Re-run a final representative load test through the load-balanced production-like stack.
- Execute a final backup restore and application rollback rehearsal.
- Verify monitoring, alerts, escalation, incident contacts, and audit evidence.
- Close stress defects or document a risk acceptance explicitly signed by stakeholders.
- Produce a go/no-go report, release checklist, release tag, and deployment window.

**Exit:** production deployment authorization or a concrete, owned remediation plan.

## Test Matrix

| Area | Required verification |
|---|---|
| Authentication | Login, MFA/OTP if present, refresh, logout, password reset, lockout |
| Authorization | Patient/doctor/optometrist/admin cross-role and object-ownership matrix |
| UI | Desktop/mobile layouts, keyboard use, contrast, forms, PDFs, loading/error states |
| API | Validation, pagination, throttling, uploads, serialization, exception safety |
| Database | Migration, transaction, read-replica consistency, PITR, restore |
| Cache | Redis loss, cache loss, session continuity, worker broker recovery |
| Load balancing | Multiple instances, health removal, rolling restart, no sticky-session dependency |
| Backup/recovery | Restore, rollback, DNS/TLS, incident runbooks |
| Security | ZAP, Bandit, SCA, penetration, abuse, secret and log review |
| Capacity | Ramp, sustained load, spikes, soak, and agreed p95/p99 targets |

## Deployment and Release Procedure

1. Deploy database migrations using the release procedure and capture a rollback point.
2. Deploy two or more web instances behind the load balancer.
3. Register/verify readiness checks before routing traffic.
4. Deploy or restart Celery workers separately.
5. Run authentication, authorization, appointment, PDF, and payment/redeem smoke tests.
6. Shift traffic gradually or use an environment cutover if the platform supports it.
7. Monitor 5xx, latency, database saturation, Redis health, and queue lag continuously.
8. Hold rollback readiness through the agreed observation window.

## Production Readiness Checklist

- [ ] Secrets are removed from source control and rotated.
- [ ] `DEBUG=False`, exact hosts/origins, HTTPS, HSTS, secure cookies, and CSP are active.
- [ ] JWT/cookies, refresh rotation, logout, throttling, and password controls are verified.
- [ ] Server-side role and record-ownership authorization covers all routes.
- [ ] All serializer, form, upload, and date/identifier validation is present.
- [ ] Audit logging and monitoring do not expose sensitive values.
- [ ] Shared Redis/session state and PostgreSQL external storage are available.
- [ ] Private media storage or signed URLs are enabled.
- [ ] At least two web instances are behind a health-aware load balancer.
- [ ] Backup/PITR, restore, and rollback procedures are documented and tested.
- [ ] UI/responsive/accessibility regression suite is green.
- [ ] Critical/high CVEs are closed and all five stress-test days pass release gates.
