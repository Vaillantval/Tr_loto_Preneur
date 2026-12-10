#!/bin/sh
# Construit l'APK release signé et le publie en release GitHub « latest ».
#
#   API_BASE_URL=https://lotopreneur.ht ./scripts/release_android.sh
#
# Prérequis : android/key.properties (ou variables ANDROID_KEYSTORE_*), gh connecté au dépôt.
# L'asset s'appelle toujours lotopreneur.apk : le lien
# https://github.com/<dépôt>/releases/latest/download/lotopreneur.apk pointe donc toujours
# vers la dernière version (lien par défaut de /app/android/ côté site).
set -eu
cd "$(dirname "$0")/.."
: "${API_BASE_URL:?Définir API_BASE_URL (adresse du serveur, sans / final)}"
if [ ! -f android/key.properties ] && [ -z "${ANDROID_KEYSTORE_PATH:-}" ]; then
    echo "Clé de signature absente : android/key.properties ou ANDROID_KEYSTORE_PATH." >&2
    exit 1
fi
VERSION=$(sed -n 's/^version: *//p' pubspec.yaml)   # ex. 1.0.0+1
NAME=${VERSION%%+*}
BUILD=${VERSION##*+}
TAG="android-v$NAME"

flutter build apk --release --flavor lotopreneur \
    --dart-define=APP_FLAVOR=lotopreneur --dart-define=API_BASE_URL="$API_BASE_URL"
cp build/app/outputs/flutter-apk/app-lotopreneur-release.apk build/lotopreneur.apk
SHA=$(sha256sum build/lotopreneur.apk | cut -d' ' -f1)

gh release create "$TAG" build/lotopreneur.apk \
    --title "LotoPreneur Android $NAME (build $BUILD)" \
    --notes "APK Android $NAME (build $BUILD) — serveur : $API_BASE_URL
SHA-256 : \`$SHA\`
Installation : https://github.com/$(gh repo view --json nameWithOwner -q .nameWithOwner)/releases/latest/download/lotopreneur.apk" \
    --latest
echo "Publié : $TAG — SHA-256 $SHA"
