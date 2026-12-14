# The question bank is Wayfarer's (generated offline from Wikivoyage), copied from a pinned
# Wayfarer release so the two apps ask the same, reviewed questions. Bump the tag to take a
# newer bank.
FROM ghcr.io/jessewolcott/airplanemode-wayfarer:0.2.2 AS wayfarer

FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=wayfarer /app/bank/questions.json.gz bank/questions.json.gz
# Run unprivileged. Party Quiz keeps nothing on disk: rooms and games live in memory.
RUN useradd --system --uid 10001 quiz
USER quiz
EXPOSE 8000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
