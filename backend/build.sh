#!/usr/bin/env bash
# exit on error
set -o errexit

pip install --upgrade pip
pip install -r requirements.txt

# Set PYTHONPATH to current directory
export PYTHONPATH="${PYTHONPATH}:$(pwd)"

python manage.py collectstatic --no-input
python manage.py migrate

# Rebuild Elasticsearch index during deploy when configured (never blocks deploy on failure)
case "${USE_ELASTICSEARCH:-false}" in
  [Tt][Rr][Uu][Ee]|1|[Yy][Ee][Ss])
    if [ -n "${ELASTICSEARCH_URL:-}" ]; then
      echo "Rebuilding Elasticsearch course index..."
      python manage.py search_index --rebuild -f || echo "Warning: Elasticsearch index rebuild failed; continuing deploy with PostgreSQL fallback."
    fi
    ;;
esac
