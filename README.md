# fc_new_to_mail

Avisa por mail las facturas de proveedor cuyo campo Studio **Origen/Forma de
Pago** (`x_studio_origenforma_de_pago`, selección `ML` / `TC` / `OTRO`) en
`account.move` vale **OTRO** — son las que no se pagan por Mercado Libre ni
Tarjeta de Crédito y requieren gestión manual del pago.

## Flujo

1. **Aviso inmediato** (`aviso_facturas_otro.py`, pensado para cron cada
   5-10 min): busca facturas de proveedor (`move_type = 'in_invoice'`, sin
   notas de crédito) con `x_studio_origenforma_de_pago = 'OTRO'` que
   todavía no estén en `state/avisos_otro_enviados.txt`, manda un mail por
   cada una con
   los datos del pago a realizar (proveedor, importe, vencimiento, tipo de
   costo, link a la factura en Odoo) y las marca como avisadas.
2. **Resumen semanal** (`resumen_semanal_otro.py`, pensado para cron los
   martes a las 7:00): busca todas las facturas OTRO con
   `x_studio_estado_pagos_factura != 'approved'` (Impaga / Pago Parcial /
   Pendiente de Aprobación / sin estado) y manda un único mail con el
   detalle y el total por moneda. No lleva dedup — es la foto completa de lo
   pendiente en ese momento, se espera que se repitan facturas de una semana
   a la otra mientras sigan sin pagar.

Ambos mails van, por ahora, a `leandro.velasco@alltrack.com.ar` (ver
`email.destinatarios` en `config.yaml`).

## Por qué el campo correcto es `x_studio_estado_pagos_factura`, no `payment_state`

Igual que el resto del sistema de facturas/pagos de Alltrack (ver
`../../odoo/payment_approval/ESTADO_PROYECTO.md`), el campo nativo
`payment_state` de Odoo depende de la conciliación bancaria real, que en la
práctica casi nunca se completa para pagos con múltiples medios — quedaría
"En proceso" para facturas que el negocio ya considera pagadas. El campo
Studio `x_studio_estado_pagos_factura` (`to_approve` / `Not Paid` /
`partial` / `approved`) es el que ya usa el resto del sistema como fuente de
verdad de "¿está pagada?" y es compatible con facturas todavía en borrador
(`state = 'draft'`) — relevante porque `fc_to_odoo` siempre carga las
facturas en borrador, nunca las confirma solo.

## Instalación

```bash
python -m venv venv
venv/bin/pip install -r requirements.txt  # o venv\Scripts\pip en Windows

cp config.example.yaml config.yaml
# editar config.yaml con los destinatarios reales si hace falta
```

## Credenciales necesarias

Este proyecto **no tiene credenciales propias**: reutiliza las de dos
proyectos hermanos dentro de `administracion/proveedores/` para no duplicar
secretos.

### Odoo

Lee `../fc_to_odoo/.env` (`ODOO_URL`, `ODOO_DB`, `ODOO_USERNAME`,
`ODOO_API_KEY`). Si en algún servidor `fc_to_odoo` no está clonado como
carpeta hermana con ese nombre exacto (puede pasar — ver
`C:\Proyectos\MIGRACION_SERVIDOR.md`, donde `fc_to_odoo` terminó en
`/home/alltrack/facturacion` en el servidor nuevo en vez de su ruta
"natural"), ajustar `odoo.env_path` en `config.yaml`.

### Gmail (envío)

Usa la Service Account `mail-to-folder@alltrack-labs.iam.gserviceaccount.com`
que ya usan `fc_mail_to_folder` y `procesa_resumen_tc`
(`../fc_mail_to_folder/credentials/service-account.json`). El scope
`gmail.send` ya está habilitado por domain-wide delegation para esa Service
Account (Client ID `116532886105894743175`) desde que se configuró para
`procesa_resumen_tc` — **no hace falta ningún paso nuevo en Google
Workspace**, alcanza con que el remitente configurado
(`email.remitente` en `config.yaml`) sea un mailbox real del dominio
`alltrack.com.ar`.

**Nunca commitear `config.yaml`** (tiene direcciones de email; ya está en
`.gitignore`). Las credenciales en sí viven en los proyectos hermanos, no
acá.

## Ejecución manual

```bash
python aviso_facturas_otro.py
python resumen_semanal_otro.py
```

Loguea en `logs/fc_new_to_mail.log`.

## Deploy y cron en el servidor

Mismo patrón que `fc_to_odoo` / `procesa_resumen_tc`: al pushear a `main`,
GitHub Actions (`.github/workflows/deploy.yml`) se conecta por SSH al
servidor de Alltrack (`136.80.75.170`, usuario `alltrack`) y hace
`git pull` + `pip install`. El cron sigue corriendo con el código
actualizado automáticamente (son scripts que corren y terminan, no hay
servicio que reiniciar).

Requiere un secret `DEPLOY_SSH_KEY` en el repo de GitHub con la clave
privada SSH autorizada en el servidor (deploy key dedicada, una por repo —
ver `C:\Proyectos\MIGRACION_SERVIDOR.md`).

Setup de un servidor nuevo (una sola vez):

```bash
bash setup_servidor.sh <url-repo-github>
```

Cron a instalar (`crontab -e`, revisar que no se dupliquen con otras líneas
ya existentes del server):

```
*/10 * * * * cd /home/alltrack/administracion/proveedores/fc_new_to_mail && venv/bin/python aviso_facturas_otro.py >> logs/cron.log 2>&1
0 7 * * 2    cd /home/alltrack/administracion/proveedores/fc_new_to_mail && venv/bin/python resumen_semanal_otro.py >> logs/cron.log 2>&1
```

## Estructura

```
config.yaml              Destinatarios de mail, rutas a credenciales de proyectos hermanos
config.py                Carga de config.yaml
odoo_client.py           Cliente XML-RPC + consultas de facturas OTRO (nuevas / impagas)
mailer.py                Cliente Gmail + armado del HTML de ambos mails
estado.py                Dedup de avisos ya enviados (state/avisos_otro_enviados.txt)
aviso_facturas_otro.py   Script 1: aviso inmediato (cron cada 5-10 min)
resumen_semanal_otro.py  Script 2: resumen semanal de impagas (cron martes 07:00)
state/                   Facturas ya avisadas (no versionado)
logs/                    Logs (no versionado)
```
