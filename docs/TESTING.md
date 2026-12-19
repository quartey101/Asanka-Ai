# Test strategy

Unit test parsing, audio, pricing and adapters with fixed fixtures. Integrate against migrated Postgres, signed HTTP and socket clients. Inject failures before and after remote writes. Exercise simultaneous callers, replay, disconnects and stale menus. Use a dedicated isolated database for load. Follow METRICS.md for holdout rules. Sandbox acceptance requires independent staff observation and reconciliation, including a negative test with a disconnected display.
