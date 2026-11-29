#!/usr/bin/env bash
# Новая задача: work/NNNN-<slug>/intent.md из шаблона.
# Использование: scripts/new_work.sh claim-cancel
set -euo pipefail
cd "$(dirname "$0")/.."
slug="${1:?Укажите slug задачи, например claim-cancel}"
if [[ ! "$slug" =~ ^[a-z0-9]+(-[a-z0-9]+)*$ ]]; then
  echo "slug: строчные латинские буквы, цифры и дефисы" >&2
  exit 1
fi
last=$(find work -maxdepth 1 -type d -name '[0-9][0-9][0-9][0-9]-*' | sed 's|work/||' | cut -c1-4 | sort | tail -n1)
next=$(printf '%04d' $((10#${last:-0} + 1)))
dir="work/$next-$slug"
mkdir -p "$dir"
cp templates/intent.md "$dir/intent.md"
echo "$dir/intent.md"
