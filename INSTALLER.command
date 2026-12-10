#!/bin/bash
# Installation de « Excel vers Garmin » sur Mac.
# Double-clique sur ce fichier dans le Finder (voir README.md si le Mac le bloque).

set -u
cd "$(dirname "$0")" || exit 1
APPDIR="$(pwd)"
PY_VERSION="3.14.6"
PY_PKG_URL="https://www.python.org/ftp/python/${PY_VERSION}/python-${PY_VERSION}-macos11.pkg"

finir() {
    echo
    read -r -p " Appuie sur Entrée pour fermer cette fenêtre. " _
    exit "$1"
}

echo
echo " ============================================"
echo "    Installation de \"Excel vers Garmin\""
echo " ============================================"
echo

# --- 1. Trouver un Python récent avec Tkinter (fenêtres) --------------------
# Le python3 fourni par Apple (/usr/bin/python3) a un Tkinter trop ancien : on ne l'utilise pas.
trouver_python() {
    local candidats p
    candidats="$(ls -d /Library/Frameworks/Python.framework/Versions/3.*/bin/python3 2>/dev/null | sort -t. -k3,3nr)
/opt/homebrew/bin/python3
/usr/local/bin/python3"
    while IFS= read -r p; do
        [ -n "$p" ] && [ -x "$p" ] || continue
        if "$p" -c 'import sys, tkinter; sys.exit(0 if sys.version_info >= (3, 10) and tkinter.TkVersion >= 8.6 else 1)' >/dev/null 2>&1; then
            echo "$p"
            return 0
        fi
    done <<< "$candidats"
    return 1
}

PY="$(trouver_python)"
if [ -z "$PY" ]; then
    echo " Python (version officielle) n'est pas installé : téléchargement en cours..."
    PKG="${TMPDIR:-/tmp}/python-${PY_VERSION}.pkg"
    if curl -fL --progress-bar -o "$PKG" "$PY_PKG_URL"; then
        echo
        echo " L'installateur de Python va s'ouvrir : clique sur Continuer, Accepter puis Installer"
        echo " (le Mac demande ton mot de passe de session : c'est normal)."
        echo " Quand c'est terminé, ferme l'installateur : la suite continue toute seule."
        open -W "$PKG"
        PY="$(trouver_python)"
    fi
fi
if [ -z "$PY" ]; then
    echo
    echo " [ERREUR] Python n'a pas pu être installé automatiquement."
    echo " La page de téléchargement va s'ouvrir : installe la dernière version pour macOS,"
    echo " puis relance INSTALLER.command."
    open "https://www.python.org/downloads/macos/"
    finir 1
fi
echo " Python trouvé : $("$PY" --version)"

# --- 2. Environnement de l'appli ---------------------------------------------
if [ ! -x ".venv/bin/python" ]; then
    echo " Préparation de l'appli..."
    if ! "$PY" -m venv .venv; then
        echo " [ERREUR] Impossible de préparer l'environnement Python."
        finir 1
    fi
fi
echo " Téléchargement des composants (1 à 2 minutes)..."
if ! .venv/bin/python -m pip install --quiet --disable-pip-version-check --upgrade -r requirements.txt; then
    echo " [ERREUR] Le téléchargement a échoué. Vérifie la connexion Internet et relance."
    finir 1
fi

# --- 3. Vérification rapide ----------------------------------------------------
if ! .venv/bin/python -m unittest discover -s tests >/dev/null 2>&1; then
    echo " [ATTENTION] Les tests internes ont échoué : préviens la personne qui t'a donné l'appli."
fi

# --- 4. Application « Excel vers Garmin » sur le Bureau ---------------------
APP="$HOME/Desktop/Excel vers Garmin.app"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS"
cat > "$APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleExecutable</key><string>ExcelVersGarmin</string>
    <key>CFBundleIdentifier</key><string>local.excel-vers-garmin</string>
    <key>CFBundleName</key><string>Excel vers Garmin</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleShortVersionString</key><string>1.0</string>
</dict>
</plist>
PLIST
cat > "$APP/Contents/MacOS/ExcelVersGarmin" <<LAUNCHER
#!/bin/bash
cd "$APPDIR" || exit 1
exec "$APPDIR/.venv/bin/python" "$APPDIR/lancer.pyw" "\$@"
LAUNCHER
chmod +x "$APP/Contents/MacOS/ExcelVersGarmin"

echo
echo " ============================================"
echo "  Installation terminée !"
echo "  Double-clique sur \"Excel vers Garmin\" sur le Bureau."
echo "  (Ne déplace pas ce dossier : l'appli du Bureau l'utilise.)"
echo " ============================================"
open "$APP"
finir 0
