# Three-minute demonstration

1. Follow README setup. Show the example menu, cents and required protein. Point out that no customer audio or real POS account is involved.
2. Run `docker compose exec api python -m app.demo`. Watch two plates trigger a protein question. Add chicken for both and two Cokes. Replace one Coke with Sprite. Read back two chicken jollof, one Coke, one Sprite, $33.60 including the sample tax. Only an explicit yes queues the snapshot. Show the simulated receipt and unpaid status.
3. In a separate disposable test database run `python -m pytest -q tests/test_twilio.py tests/test_clover.py`. Explain the signed media replay and why a lost response goes to review.
4. Show the two performance results side by side. The close burst missed the first target. Explain why this test says nothing about real speech latency or kitchen visibility. Close with the staff acceptance checklist.
