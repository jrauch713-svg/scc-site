#!/usr/bin/env bash
# Copies the published files, and nothing else, into cloudflare/dist.
set -euo pipefail
cd "$(dirname "$0")/.."
rm -rf cloudflare/dist && mkdir -p cloudflare/dist/images
cp ./*.html badge.webp llms.txt robots.txt sitemap.xml 271245fa54f799088fa75c2deb0f90c3.txt cloudflare/dist/
cp images/*.webp cloudflare/dist/images/
n=$(find cloudflare/dist -type f | wc -l)
[[ $n -eq 18 ]] || { echo "expected 18 files, got $n" >&2; exit 1; }
