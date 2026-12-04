FROM python:3.12-slim
WORKDIR /src
COPY e?? ./
RUN python -c "import base64,glob,io,zipfile;d=b''.join(open(f,'rb').read() for f in sorted(glob.glob('e??')));zipfile.ZipFile(io.BytesIO(base64.b64decode(d))).extractall('/app')"
WORKDIR /app/proj
RUN pip install --no-cache-dir -r requirements.txt -r requirements-pdf.txt -r requirements-postgres.txt
CMD ["python", "bot.py"]
