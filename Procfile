web: python manage.py migrate --noinput && gunicorn etuition_project.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 2 --threads 4 --timeout 60
