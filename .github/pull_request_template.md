## What this changes

<!-- One or two sentences. Which use case(s)? e.g. "Implements UC9 Log Eaten Food." -->

## Checklist

- [ ] Business logic is in `services.py`, not in views (controllers stay thin)
- [ ] Removed the endpoint's line from `STUBBED_ENDPOINTS` (backend/common/tests/test_api_contract.py) and added real tests
- [ ] New or changed models have a migration (`makemigrations`), and I pulled `main` first
- [ ] Tested in the browser with `docker compose up`
- [ ] No request takes more than 1 second in the logs (NFR: 4 seconds per action)
