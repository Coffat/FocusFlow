#!/usr/bin/env bash
# Dựng 10 bản hướng dẫn Vòng 1 (đo lại), mỗi bản một mã P21..P30.
# Dùng: bash tao-10-ban-huong-dan-vong-1.sh [link-google-form-khác]
set -euo pipefail
cd "$(dirname "$0")"
phieu="${1:-https://docs.google.com/forms/d/e/1FAIpQLSe-q2ziKdtX0nMafYFzc4uPE9Jt8wGm6FJJurXvNFGkelNMuA/viewform}"
args=(--input "phieu=$phieu")
mkdir -p huong-dan-vong-1-do-lai
for n in $(seq 21 30); do
  typst compile "${args[@]}" --input "ma=P$n" huong-dan-nguoi-tham-gia-vong-1.typ "huong-dan-vong-1-do-lai/FocusFlow-huong-dan-P$n.pdf"
done
typst compile "${args[@]}" huong-dan-nguoi-tham-gia-vong-1.typ
