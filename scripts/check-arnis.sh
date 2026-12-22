#!/usr/bin/env bash
# Проверяет, что bin/arnis-mac-universal на месте и это ровно версия 3.6.0.
set -euo pipefail
cd "$(dirname "$0")/.."
BIN=bin/arnis-mac-universal
SHA=002e77a23cb972287813d0db6e627af7ea60c4554576043d4bfd310a81945ede
if [[ ! -x $BIN ]]; then
  echo "Нет $BIN. Скачайте arnis-mac-universal.tar.gz из релиза v3.6.0 и распакуйте в bin/:" >&2
  echo "https://github.com/louis-e/arnis/releases/tag/v3.6.0" >&2
  exit 1
fi
echo "$SHA  $BIN" | shasum -a 256 -c - >/dev/null || { echo "Не совпал sha256 у $BIN" >&2; exit 1; }
