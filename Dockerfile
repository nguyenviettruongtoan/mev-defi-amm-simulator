FROM python:3.11-slim@sha256:460ebf263e489b10d56154d7e3f4380623a3dbbb28c1c71d49a0a9766864801d
ENV OPENBLAS_NUM_THREADS=1
WORKDIR /lab
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src src
COPY tests tests
COPY PAPER.md .
CMD ["python","-m","src.report"]
