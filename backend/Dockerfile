FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd --create-home polka && mkdir -p media staticfiles && chown -R polka:polka /app
USER polka
EXPOSE 8000
CMD ["sh","/app/entrypoint.sh"]
