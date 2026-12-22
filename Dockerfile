FROM python:3.14.2-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DJANGO_DEBUG=0 PORT=8000

RUN useradd --create-home app && mkdir /app && chown app:app /app
WORKDIR /app

COPY requirements-prod.txt .
RUN pip install --no-cache-dir -r requirements-prod.txt

USER app
COPY --chown=app:app . .

# The Pokémon data is read-only for visitors, so the seeded database ships inside the image.
# The key here only satisfies settings during the build; the real one is set at runtime.
RUN export DJANGO_SECRET_KEY=build-only \
    && python manage.py migrate --verbosity 0 \
    && python manage.py import_pokemon_json \
    && python manage.py collectstatic --noinput --ignore fixtures

EXPOSE 8000
# gunicorn binds to 0.0.0.0:$PORT by itself.
CMD ["gunicorn", "PokeDatabase.wsgi", "--workers", "2", "--threads", "4", "--worker-tmp-dir", "/dev/shm", "--access-logfile", "-"]
