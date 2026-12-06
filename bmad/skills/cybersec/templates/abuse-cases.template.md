# Abuse Cases — {{PROJECT_NAME}}

**Version:** {{VERSION}} · **Date:** {{DATE}} · **Project ASVS level:** {{L1/L2/L3}}

> These are misuse scenarios against the designed features. Each expected behavior becomes an
> acceptance criterion on the owning story, and each case becomes a planned security test
> there. The dev tool runs them under the project test policy. Nothing here is executed by
> planning.

| ABU | Feature / map | Category | Scenario (attacker does…) | Preconditions | Expected safe behavior (AC) | OWASP | ASVS 5.0 | Critical? | Test level | Owning story |
|-----|---------------|----------|---------------------------|---------------|-----------------------------|-------|----------|-----------|------------|--------------|
| ABU-01 | {{FEATURE or BP-NN step}} | {{Authorization}} | {{changes order_id in GET /orders/{id} to another customer's}} | {{logged-in customer}} | {{returns 404, no data, event `authz.denied` logged}} | {{A01 / API1}} | {{V8}} | {{yes/no}} | {{integration}} | {{1.3 or unassigned}} |

## Coverage

| Feature | Categories covered | Categories N/A (reason) |
|---------|--------------------|-------------------------|
| {{FEATURE}} | {{auth, authz, business logic}} | {{files — no upload}} |

## Change log

| Version | Date | Change |
|---------|------|--------|
