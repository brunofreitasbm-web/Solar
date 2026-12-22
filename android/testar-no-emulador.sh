#!/usr/bin/env bash
# Instala o APK num emulador sem internet e exige que o painel abra, na primeira vez e ao reabrir.
set -euo pipefail
apk=$1
pacote=com.solar.roi
limite_s=240

adb install -r "$apk"
adb shell svc wifi disable
adb shell svc data disable

# O log é gravado o tempo todo: se o emulador cair no meio, o motivo continua no arquivo.
gravar_log() {
  adb wait-for-device
  adb logcat -c
  adb logcat >logcat.txt 2>&1 &
  gravador=$!
}

diagnosticar() {
  echo "$1: NÃO abriu"
  grep -E "SolarROI|chromium|AndroidRuntime|FATAL|lowmemorykiller|Fatal signal|$pacote" logcat.txt | tail -80 || true
  timeout 20 adb exec-out screencap -p >tela.png || true
  timeout 10 adb shell cat /proc/meminfo | head -3 || true
}

abrir() {
  gravar_log
  adb shell am start -n "$pacote/.MainActivity"
  for _ in $(seq $((limite_s / 3))); do
    sleep 3
    if grep -q "SolarROI.*: pronto" logcat.txt; then kill "$gravador"; echo "$1: abriu"; return 0; fi
    if grep -q "FATAL EXCEPTION" logcat.txt; then break; fi
    if ! kill -0 "$gravador" 2>/dev/null; then echo "A conexão com o emulador caiu."; adb devices; break; fi
  done
  diagnosticar "$1"
  return 1
}

abrir "primeira abertura"
adb shell am force-stop "$pacote"
abrir "segunda abertura"
sleep 3
adb exec-out screencap -p > tela.png
