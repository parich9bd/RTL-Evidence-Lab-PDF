# Test-only image; never referenced by the operator's fixed IMAGE constant.
FROM rtl-pdf-worker:phase113a2
COPY probe.py /worker/probe.py
ENTRYPOINT ["/usr/bin/env", "-i", "PATH=/usr/local/bin:/usr/bin:/bin", "HOME=/tmp", "TMPDIR=/tmp", "LANG=C.UTF-8", "PYTHONNOUSERSITE=1", "/usr/local/bin/python", "-I", "/worker/probe.py"]
