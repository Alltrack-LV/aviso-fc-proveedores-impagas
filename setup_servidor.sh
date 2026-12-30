#!/bin/bash
# Correr UNA VEZ como usuario alltrack en el servidor (136.80.75.170).
# Ejemplo: bash setup_servidor.sh <url-repo-github>
#
# Requiere que fc_to_odoo y fc_mail_to_folder ya esten clonados como
# hermanos de esta carpeta (se reutilizan sus credenciales, ver
# config.yaml) - si en este servidor viven en otra ruta, ajustar
# odoo.env_path / credenciales.service_account_json en config.yaml.

set -e

REPO_URL="$1"
APP_DIR="/home/alltrack/administracion/proveedores/fc_new_to_mail"

if [ -z "$REPO_URL" ]; then
  echo "Uso: bash setup_servidor.sh <url-repo-github>"
  exit 1
fi

git clone "$REPO_URL" "$APP_DIR"
cd "$APP_DIR"

python3 -m venv venv
venv/bin/pip install -r requirements.txt

mkdir -p logs state

echo ""
echo "=== Setup completo ==="
echo ""
echo "Pasos manuales pendientes:"
echo "1. Copiar config.yaml (ver config.example.yaml) a $APP_DIR/config.yaml"
echo "2. Confirmar que ../fc_to_odoo/.env y ../fc_mail_to_folder/credentials/service-account.json existen"
echo "3. Corrida manual de validacion:"
echo "     venv/bin/python aviso_facturas_otro.py"
echo "     venv/bin/python resumen_semanal_otro.py"
echo "4. Instalar el cron (crontab -e), revisando que no se dupliquen lineas existentes:"
echo "     */10 * * * * cd $APP_DIR && $APP_DIR/venv/bin/python aviso_facturas_otro.py >> $APP_DIR/logs/cron.log 2>&1"
echo "     0 7 * * 2    cd $APP_DIR && $APP_DIR/venv/bin/python resumen_semanal_otro.py >> $APP_DIR/logs/cron.log 2>&1"
