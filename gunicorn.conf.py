import multiprocessing

bind = "0.0.0.0:5000"

workers = 4
threads = 2
worker_class = "gthread"

max_requests = 1000
max_requests_jitter = 100

timeout = 120
keepalive = 5

accesslog = "-"
errorlog = "-"
loglevel = "info"

preload_app = True

worker_connections = 1000

graceful_timeout = 30

proc_name = "grp-inventory-backend"
