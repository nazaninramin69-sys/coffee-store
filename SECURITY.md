# Security policy

Coffee Store V2.0 is a reference backend; it is not certified for real customer data or payments. Use mock payment and console SMS only in a local development/test environment. Production-configured staging has real payment/SMS disabled and must remain restricted until the go-live gates in [docs/RELEASE_CHECKLIST.md](docs/RELEASE_CHECKLIST.md) are met.

Do not publish secrets, OTPs, raw tokens, customer data, database dumps or exploit details in public issues. Report suspected security issues privately to the repository maintainer using GitHub private vulnerability reporting if enabled, or an established private maintainer contact. Include the affected version, a minimal reproduction using synthetic data, and impact. No guaranteed response time or external security review is implied.
