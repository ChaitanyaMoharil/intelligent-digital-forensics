#!/usr/bin/env bash
# Create MinIO buckets used by IDF.
# Requires: mc (MinIO client), MinIO already running.

set -euo pipefail

MINIO_URL="${MINIO_URL:-http://localhost:9000}"
MINIO_ROOT_USER="${MINIO_ROOT_USER:-idf_minio}"
MINIO_ROOT_PASSWORD="${MINIO_ROOT_PASSWORD:-changeme}"
BUCKET="${EVIDENCE_BUCKET:-evidence}"

mc alias set idf "$MINIO_URL" "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD"
mc mb --ignore-existing "idf/$BUCKET"
echo "Bucket ready: $BUCKET"
