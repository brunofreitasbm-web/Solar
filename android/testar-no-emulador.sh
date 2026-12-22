#!/usr/bin/env bash
# Instala o APK num emulador sem internet e exige que o painel abra, na primeira vez e ao reabrir.
set -euo pipefail
apk=$1
pacote=com.solar.roi
limite_s=240

adb install -r "$apk"
adb shell svc wifi disable
adb shell svc data disable

abrir() {
  adb logcat -c
  adb shell am start -n "$pacote/.MainActivity"
  for _ in $(seq $((limite_s / 3))); do
    log=$(adb logcat -d)
    if grep -q "SolarROI.*: pronto" <<<"$log"; then echo "$1: abriu"; return 0; fi
    if grep -q "FATAL EXCEPTION" <<<"$log"; then break; fi
    sleep 3
  done
  echo "$1: NÃO abriu"
  adb logcat -d | grep -E "SolarROI|chromium|AndroidRuntime|FATAL" | tail -60
  adb exec-out screencap -p > tela.png
  return 1
}

abrir "primeira abertura"
adb shell am force-stop "$pacote"
abrir "segunda abertura"
sleep 3
adb exec-out screencap -p > tela.png
