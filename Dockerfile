FROM python:3.12-slim
WORKDIR /src
COPY c0 c1 c2 c3 c4 c5 ./
RUN python -c "import base64,zipfile,io;d=b''.join(open('c%d'%i,'rb').read() for i in range(6));zipfile.ZipFile(io.BytesIO(base64.b64decode(d))).extractall('/app')"
WORKDIR /app/doctor_bot_project
RUN pip install --no-cache-dir -r requirements.txt -r requirements-pdf.txt -r requirements-postgres.txt
CMD ["python", "bot.py"]
