# DevOps for Data Engineering · Module 7: Containers and infrastructure as code: Docker and Terraform for data platforms
# The code from the video, in the order it is shown.

# ---- A production Dockerfile for the pipeline
# (shown, not run) Shown in the video, not run.
# FROM python:3.12-slim AS base
# ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
# WORKDIR /app
# 
# # 1. dependencies first: this layer is cached until requirements change
# COPY requirements.lock .
# RUN pip install --no-cache-dir -r requirements.lock
# 
# # 2. then the code: changes often, rebuilds in seconds
# COPY shopflow/ shopflow/
# COPY dbt/ dbt/
# 
# # 3. never run as root
# RUN useradd --create-home pipeline
# USER pipeline
# 
# ENTRYPOINT ["python", "-m", "shopflow.run"]
# CMD ["--date", "today"]

