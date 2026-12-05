FROM python:3.12-slim
WORKDIR /src
COPY project.zip ./
RUN python -c "import zipfile;zipfile.ZipFile('project.zip').extractall('/app')"
WORKDIR /app
RUN pip install --no-cache-dir -r requirements.txt -r requirements-pdf.txt -r requirements-postgres.txt
RUN useradd --create-home --uid 10001 docbot && chown -R docbot:docbot /app
USER docbot
CMD ["python", "bot.py"]
