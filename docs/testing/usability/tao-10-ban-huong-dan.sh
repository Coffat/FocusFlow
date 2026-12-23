#!/usr/bin/env bash
# Dựng 10 bản hướng dẫn Vòng 2, mỗi bản một mã P11..P20, dùng chung một link Google Form.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p huong-dan-vong-2
for n in $(seq 11 20); do
  typst compile --input "ma=P$n" huong-dan-nguoi-tham-gia-vong-2.typ "huong-dan-vong-2/FocusFlow-huong-dan-P$n.pdf" &
done
wait
typst compile huong-dan-nguoi-tham-gia-vong-2.typ
