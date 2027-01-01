#!/bin/bash
# Instala o Conecta Controle só para este usuário (não precisa de senha).
#   ./instala.sh            instala ou atualiza
#   ./instala.sh --remove   desinstala
set -e
aqui=$(cd "$(dirname "$0")" && pwd)
bin=$HOME/.local/bin/conecta-controle
menu=${XDG_DATA_HOME:-$HOME/.local/share}/applications/io.github.yberudev.ConectaControle.desktop

if [ "$1" = --remove ]; then
    rm -f "$bin" "$menu"
    echo "Conecta Controle removido."
    exit
fi
if ! /usr/bin/python3 -c 'import gi; gi.require_version("Gtk", "3.0")' 2>/dev/null; then
    echo "Falta uma peça. Rode: sudo apt install python3-gi gir1.2-gtk-3.0 bluez"
    exit 1
fi
install -Dm755 "$aqui/conecta_controle.py" "$bin"
mkdir -p "$(dirname "$menu")"
cat > "$menu" <<FIM
[Desktop Entry]
Type=Application
Name=Conecta Controle
Comment=Conecta o controle de PlayStation por Bluetooth do jeito certo
Exec="$bin"
Icon=input-gaming
Categories=Settings;HardwareSettings;
Keywords=controle;ps4;ps5;bluetooth;gamepad;joystick;
Terminal=false
FIM
echo "Pronto! Procure por \"Conecta Controle\" no menu."
