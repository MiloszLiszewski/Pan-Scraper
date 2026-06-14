FROM python:3.13-slim

WORKDIR /app

# ensure Python uses UTF-8 for stdio and set container locale
ENV PYTHONIOENCODING=utf-8
ENV LANG=C.UTF-8
ENV LC_ALL=C.UTF-8

COPY requirements.txt .  
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 5000