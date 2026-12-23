# Demo

The test app (`tests/testapp`) on a file database, with 300 clients, 250 sales and 30 deliveries.

```bash
uv run python examples/demo/seed.py
uv run python -m django runserver --settings=examples.demo.settings
```

Open http://127.0.0.1:8000/admin/ and log in as `admin` / `admin`. The same admins with live validation switched on
are under http://127.0.0.1:8000/live/. Delete `examples/demo/demo.sqlite3` to start over.
