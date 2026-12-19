# Pre-demo verification for #54

**Release status — incomplete.** Tested commit `54414bf` on 19 December 2026. The local Compose build used MySQL, FastAPI and nginx. Edge used a fresh browser context for each seeded account, with service workers disabled for network inspection. Only localhost traffic was allowed, so external map tiles and the public HTTPS endpoint were outside this run.

## Browser observations

| Check from [the security plan](security-test-plan.md#3-manual-checks-before-the-demo-10-minutes-browser-devtools) | Evidence | Result |
|---|---|---|
| Cookie and local storage | Both accounts received `ff_access` with HttpOnly, Secure and SameSite Strict. Local storage had zero entries. Signing out removed the cookie. | Passed locally |
| Network | All 7 field and 13 admin API response bodies were readable. None contained a JWT. | Passed for the observed requests |
| Console | No CSP violation messages appeared on sign-in, My day, dashboard, jobs, customers, schedule, users or map. The root response lacked CSP, so these observations cannot demonstrate policy enforcement. | Recheck after #42 |
| Response headers | The local root response omitted Content-Security-Policy, X-Content-Type-Options, X-Frame-Options and Referrer-Policy. HSTS requires a separate check on the public HTTPS host. | Blocked by #42 and deployment verification |
| API logs | Checked 45 local API log lines. No matches for the seeded password, JWT pattern, bearer value or named session and XSRF cookie assignments. | Passed for the sample |

Start the local demo at [the sign-in page](http://localhost/login). In an anonymous session, the root URL rendered only the FieldForce shell. The sign-in page worked for both roles.

## Automated evidence

These assertions exercise the application through its test transport. They do not replace deployment checks.

- A11 verifies that a signed-out session returns 401.
- C1 verifies that a cookie-authenticated write without the CSRF header returns 400 with `CSRF_FAILED`.
- Z4 verifies that access to another worker's report and files returns 404. Job detail and history return 403 as documented. The field screen selects jobs from the current worker's list and does not expose a job ID in the browser URL.

## Outstanding evidence

Keep #54 open. The browser checks need repeating after the proxy headers ship, including the HTTPS host and the remaining screen states. The manual session and CSRF checks still need deployment evidence. No ZAP baseline report was produced. High and Medium finding counts are unknown.
