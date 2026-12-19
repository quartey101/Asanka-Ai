# Sandbox deployment and incidents

## Local release

Keep .env out of source control. Set unique credentials, use a password made of URL-safe characters and keep localhost ports private. Rotate tokens on suspected exposure, restart both containers. Validate the rendered configuration with docker compose config -q. Use docker compose logs --tail 100 api worker and check /ready. Never paste raw environment, access logs, caller IDs or audio into tickets. Local development uses the same DB role for migration and runtime. Do not expose it remotely.

## AWS staging only

1. In a dedicated account and region, prepare two public subnets for an internet-facing ALB and two private subnets with outbound HTTPS for tasks. Supply ACM certificate, DNS, monitored SNS topic with confirmed subscription and private ECR. Use a small budget alarm. Build with `docker buildx build --platform linux/amd64 -t "$IMAGE" --push backend` only for your authorized registry. Pin by digest.
2. Create an AWS Secrets Manager secret with a JSON object. String keys are DATABASE_URL, PUBLIC_URL, TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, STAFF_NUMBER, METRICS_TOKEN, KHAYA_API_KEY, GOOGLE_ADC_JSON (serialized Google credential document, use "{}" while mocked), SPEECH_MODE, CLOVER_MODE, CLOVER_API_KEY, CLOVER_MERCHANT_ID and CLOVER_ORDER_TYPE. Set both modes to mock. No real callers. The execution role reads this one secret. Use a dedicated short-lived credential where feasible. Review [ECS injection](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/secrets-envvar-secrets-manager.html).
3. Validate with `cfn-lint infra/stack.yml`. Review a CloudFormation change set with Count=0 before execution. Parameter names are Vpc, Public, Private, Certificate, Image, AlertTopic, AppSecret and Count. Approve IAM creation only after review. Charges start even at zero tasks. Expect the health alarm during bootstrap.
4. From an authorized private maintenance task attached to BootstrapSecurityGroup, use the RDS managed administrator secret to create separate migration and login roles for database asanka. Set a verified TLS connection using the RDS CA and endpoint. Run alembic upgrade head as schema owner. Grant runtime CONNECT, schema USAGE, tables SELECT/INSERT/UPDATE and sequence USAGE, no DDL. Use maintenance credentials for approved menu replacement. Configure DATABASE_URL for runtime only. Include the RDS CA bundle in the image for sslmode=verify-full. Verify encrypted connectivity and least privilege before proceeding.
5. Update Count to 1. Point DNS at the ALB, check probes, test the alert subscription, run signed sandbox checks from VERIFY.md. Force a fresh deployment after rotating secrets. Use an upstream rate limit before public use. One task and a single-AZ database are sandbox choices. A task restart interrupts calls. Set Twilio's fallback to a staffed number and test it. Health checks do not verify provider credentials.
6. Roll back to the previous digest after checking schema compatibility. Drain calls before any migration. Restore a snapshot to an isolated DB for a recovery drill. Stop worker traffic until receipts have been compared with merchant history. Never replay a restored queue blindly. Retain snapshots per approved policy and remove idle staging resources.

## Staff response

A caller hearing “recorded” has local confirmation only. If worker alerts fire, route calls to employees. Review only the affected order. In a restricted database console use:
```sql
SELECT id,confirmed,status,attempts,total,pos_id,destination FROM orders
WHERE status IN ('review','failed','sending','queued') ORDER BY confirmed;
```
Use order_items ordered by id for names, quantities and choices. Keep employee access private. Run `python -m app.worker reconcile` to quarantine expired sends. For an uncertain create compare timestamp, location, pickup type, items, modifiers, totals and an independent operator record. If a unique matching receipt is established, use `python -m app.worker inspect --order LOCAL_ID --staff-verified-receipt CLOVER_ID` to verify existence and bind it. The command trusts the operator's content check. For a known receipt omit the final flag to refresh remote state. Unresolved or conflicting results require manual intervention. No automatic replay or payments. Monitor backlog even if no alarms fire. Repair credentials or catalog data and have staff handle definitive failures. Check kitchen and cashier status directly.

Stop forwarding on degraded recognition. Switch Twilio to staff, drain active sessions, compare provider delay and errors, validate consent and retention policy before any diagnostic capture. Disable recording and transcript logging. Review retention of call IDs and cart snapshots with the restaurant.
