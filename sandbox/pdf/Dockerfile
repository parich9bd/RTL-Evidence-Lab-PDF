FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f

COPY sandbox/pdf/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt && rm /tmp/requirements.txt
WORKDIR /worker
COPY api/pdf_worker.py /worker/api/pdf_worker.py
COPY src/extract.py /worker/src/extract.py
USER 65532:65532
ENTRYPOINT ["/usr/bin/env", "-i", "PATH=/usr/local/bin:/usr/bin:/bin", "HOME=/tmp", "TMPDIR=/tmp", "LANG=C.UTF-8", "PYTHONNOUSERSITE=1", "/usr/local/bin/python", "-I", "/worker/api/pdf_worker.py", "--pipe"]
