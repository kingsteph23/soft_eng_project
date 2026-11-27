"""Gunicorn (production app server) settings."""

import os

bind = "0.0.0.0:8000"
# 3 workers fits the 2 GB / 2 vCPU t4g.small with MySQL on the same server.
workers = int(os.environ.get("GUNICORN_WORKERS", "3"))
# A request is killed after 30 s. The NFR target is 4 s; the request-timing log flags > 1 s.
timeout = 30
# Restart workers now and then, which keeps memory use flat over weeks of uptime.
max_requests = 1000
max_requests_jitter = 100
accesslog = "-"
errorlog = "-"
