#!/bin/sh

# Run database migrations
flask db upgrade

# Set the number of workers (default to 1 if not set)
WORKERS=${WORKERS:-1}

# --preload loads the app once in gunicorn's master so several workers share its memory. With one worker
# it only adds a second copy of the app in the master (about 60 MB), so a single worker loads it itself.
# The gevent worker patches networking before loading the app either way (and wsgi.py does too).
PRELOAD=""
if [ "$WORKERS" -gt 1 ]; then
    PRELOAD="--preload"
fi

# Give memory back after a large response: glibc otherwise keeps what a PDF sheet (11 MB) used, about 30 MB a worker.
export MALLOC_MMAP_THRESHOLD_="${MALLOC_MMAP_THRESHOLD_:-131072}"
export MALLOC_TRIM_THRESHOLD_="${MALLOC_TRIM_THRESHOLD_:-131072}"

exec gunicorn -k gevent $PRELOAD -w "$WORKERS" -b 0.0.0.0:8000 --timeout 120 wsgi:application
