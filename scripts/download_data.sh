#!/bin/sh
set -eu

mkdir -p data/raw

for year in 2024 2025 2026; do
  curl -L "https://seshat.datasd.org/development_permits/approvals_issued_${year}_datasd.csv" \
    -o "data/raw/approvals_issued_${year}.csv"
done

