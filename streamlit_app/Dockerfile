FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN pip install --upgrade pip && pip install \
    "streamlit==1.39.0" \
    "pandas==2.2.3" \
    "plotly==5.24.1" \
    "requests==2.32.3"

COPY streamlit_app /app/streamlit_app

EXPOSE 8501

CMD ["streamlit", "run", "streamlit_app/dashboard.py", "--server.port=8501", "--server.address=0.0.0.0"]
