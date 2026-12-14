# The broker (broker/broker.py): SSH to the devices, the only place that can decrypt their secrets. Build context is
# the repo root (compose.yml): it takes the profiles from the web app (one source for the commands).
# Two packages, fixed versions (CLAUDE.md): asyncssh for SSH and SFTP (verworfen: ssh as a subprocess, paramiko),
# pyrage for the age encryption (asymmetric: the web service only seals, only the broker opens).
FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7
COPY broker/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt && rm /tmp/requirements.txt
WORKDIR /app
COPY broker/ /app/broker/
COPY web/app/device_profiles.py /app/broker/device_profiles.py
COPY runner/sealbox.py /app/broker/sealbox.py
# A user without an entry in /etc/passwd: asyncssh asks for the local name, and nothing of a home is read.
ENV USER=broker LOGNAME=broker HOME=/nonexistent
USER 65532:65532
CMD ["python", "-u", "-m", "broker.broker"]
