#!/usr/bin/env bash
# PR #4 (ревью) и PR #5 (сложность, концерты) лежат в разных ветках, а у владельца окажутся вместе.
# Поэтому робот проверяет их пробное слияние — только в рабочей копии CI, в репозиторий ничего не отправляется.
# Когда PR #4 уже слит (или ветки больше нет), шаг ничего не делает.
set -eu
B=${1:-review-2026-12-24}
if ! git ls-remote --exit-code --heads origin "$B" > /dev/null; then echo "ветки $B нет — проверяем как есть"; exit 0; fi
git fetch -q origin "$B"
git -c user.name=ci -c user.email=ci@users.noreply.github.com merge --no-edit FETCH_HEAD
git log --oneline -1
