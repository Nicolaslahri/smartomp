FROM python:3.12-slim
RUN pip install --no-cache-dir aiohttp==3.10.10 trafilatura==1.12.2
COPY proxy.py /app/proxy.py
CMD ["python", "-u", "/app/proxy.py"]
