# IND appointment checker — minimal image, Python stdlib only
FROM python:3.12-alpine

WORKDIR /app

COPY check_ind.py .

# Default config path inside container; override by mounting config.json
ENV IND_CONFIG=/app/config.json

# Run as non-root
RUN adduser -D appuser && chown -R appuser:appuser /app
USER appuser

ENTRYPOINT ["python3", "check_ind.py"]
CMD []
