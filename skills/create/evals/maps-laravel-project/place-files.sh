#!/usr/bin/env bash
set -eu
cp -R "$(dirname "$0")/../../../../tests/samples/laravel/." .
# 答えになるファイルは渡さない。
rm -f expected.txt functions.txt
git init -q . && git add -A && git -c user.name=t -c user.email=t@example.com commit -qm "最初"
