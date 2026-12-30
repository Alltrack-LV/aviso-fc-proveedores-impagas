# Estado del proyecto — fc_new_to_mail

> Este archivo es el punto de partida para retomar el trabajo en cualquier PC.
> Leerlo al inicio de una sesión nueva antes de pedirle contexto al usuario.
> Actualizarlo (sobre todo "Historial reciente" y "Próximos pasos") cada vez
> que se hace un cambio relevante.

## Qué es esto

Ver `leeme.txt` para el resumen de una línea, `README.md` para instalación
y detalle técnico completo. En corto: avisa por mail las facturas de
proveedor con el campo Studio "Origen/Forma de Pago"
(`x_studio_origenforma_de_pago`) en `OTRO` — inmediato por cada factura
nueva, y un resumen semanal (martes 7:00) de las que sigan sin pagar.

Pedido original del usuario (2026-12-30):
> - Cada vez que se genere una factura nueva con "Origen/Forma de Pago" con
>   valor OTRO debe mandar un correo estructurado al encargado de
>   administración con la información del nuevo pago que hay que realizar
> - 1 vez por semana (en principio los martes a las 7:00) el proceso debe
>   mandar un correo con el detalle de las facturas con el campo
>   "Origen/Forma de Pago" que no estén pagas

## Decisiones tomadas (con el usuario, 2026-12-30)

- **Arquitectura:** script externo (polling + Gmail API) en
  `administracion/proveedores`, no un módulo de Odoo. Se eligió este camino
  en vez de enganchar `create()`/`write()` de `account.move` en el addon
  `payment_approval_status` (que hubiera dado detección instantánea con el
  mailserver propio de Odoo) porque es el mismo patrón que ya usan los 7
  procesos hermanos de esta carpeta (cron + XML-RPC + Gmail API), sin
  necesitar deploy manual contra el servidor Odoo de producción.
- **Destinatario:** `leandro.velasco@alltrack.com.ar` por ahora ("en
  principio" — el usuario puede pedir que se sume/cambie el encargado real
  de administración más adelante, está centralizado en
  `email.destinatarios` de `config.yaml`).
- **Alcance del resumen semanal:** solo facturas con
  `x_studio_origenforma_de_pago = 'OTRO'` (no ML/TC), igual recorte que el
  aviso inmediato.
- **Definición de "no pagada":** `x_studio_estado_pagos_factura != 'approved'`
  (incluye Impaga, Pago Parcial, Pendiente de Aprobación, y sin estado).
  Se usa este campo Studio y no el nativo `payment_state` por el mismo
  motivo documentado en `../../odoo/payment_approval/ESTADO_PROYECTO.md`
  (la conciliación bancaria real casi nunca se completa en pagos
  multi-medio) — además es el único de los dos que ya tiene valor en
  facturas todavía en borrador.

## Ronda de ajustes de formato (2026-12-30, mismo día, tras ver el mail de prueba)

Feedback del usuario después de recibir el primer mail de resumen semanal:
- Título (`<h2>`) y asunto del resumen semanal pasan a
  **"Facturas Proveedores Pendientes de Pago"** (antes "Facturas OTRO
  pendientes de pago").
- Se saca la línea `"N factura(s) con Origen/Forma de Pago = OTRO sin
  pagar."` del cuerpo del mail.
- Paleta de colores: se reemplaza el azul genérico heredado de
  `procesa_resumen_tc/src/mailer.py` por los colores institucionales de
  Alltrack ya usados en el mail de notificación de pago a proveedores
  (naranja `#F37021` / gris `#333333` — ver
  `../../odoo/payment_approval/payment_approval_status/data/mail_template_vendor_payment_notification.xml`).
  Se aplicó a **ambos** mails (aviso inmediato y resumen semanal) para
  consistencia visual, aunque el pedido solo mencionaba el resumen. Se
  armó un envoltorio común (`mailer._envolver_card`) con tarjeta blanca,
  franja superior gris y pie institucional, para no duplicar el layout
  entre los dos templates.
- **Se sacan las notas de crédito de proveedor del alcance**: ambos
  avisos ahora filtran solo `move_type = 'in_invoice'` (antes incluía
  también `in_refund`) — ver `odoo_client.TIPOS_FACTURA_PROVEEDOR`.

Validado: se regeneró el HTML del resumen contra las facturas OTRO
impagas reales y se confirmó por código que el título nuevo está, la
línea de conteo ya no aparece, y la paleta naranja está presente.
Reenviado el mail real dos veces más a pedido del usuario (24 y luego 21
y 18 facturas impagas — el número baja de corrida en corrida porque hay
facturas OTRO pagándose en vivo en Odoo mientras se probaba, no es un
bug de la query).

## Remitente (2026-12-30, mismo día)

El usuario pidió usar **`pago.proveedores@alltrack.com.ar`** como
remitente (`email.remitente` en `config.yaml`), en vez de
`leandro.velasco@alltrack.com.ar`. Es la misma casilla que ya usa
`email_from` en el mail nativo de Odoo de notificación de pago a
proveedores (ver
`../../odoo/payment_approval/payment_approval_status/data/mail_template_vendor_payment_notification.xml`),
así que las respuestas de los destinatarios (cuando se sume el
proveedor/encargado real) van a esa misma casilla consistente en todos
los mails de pagos de Alltrack. Validado en vivo: la Service Account
pudo impersonar este mailbox sin ningún paso adicional en Google
Workspace (domain-wide delegation ya cubre cualquier mailbox del
dominio, no solo el que se usó para habilitar el scope `gmail.send`).
El destinatario (`email.destinatarios`) sigue siendo
`leandro.velasco@alltrack.com.ar`, sin cambios.

## Decisiones técnicas propias

- **Campo real confirmado contra Odoo** (no documentado en ningún repo
  local, se consultó por XML-RPC `ir.model.fields` /
  `ir.model.fields.selection`): el campo se llama
  `x_studio_origenforma_de_pago` (ojo, sin barra ni espacios en el nombre
  técnico), selección `ML` / `TC` / `OTRO`.
- **`move_type` incluido:** solo `in_invoice` (facturas de proveedor). En
  la primera versión se incluía también `in_refund` (notas de crédito),
  pero el usuario pidió (2026-12-30) dejarlas afuera de ambos avisos — ver
  `odoo_client.TIPOS_FACTURA_PROVEEDOR`. No se filtra por `state` — las
  facturas que carga `fc_to_odoo` quedan en `draft` a propósito (nunca se
  confirman solas, ver `fc_to_odoo/leeme.txt`), y el pedido es avisar
  "cada vez que se genere una factura nueva", borrador incluido. Se
  confirmó contra un caso real (id 3733, `state='draft'`, ya tenía
  `x_studio_estado_pagos_factura` = `'Not Paid'`).
- **Dedup del aviso inmediato: archivo de estado local, no campo nuevo en
  Odoo.** Un id de factura por línea en `state/avisos_otro_enviados.txt`,
  mismo mecanismo que `fc_ml_to_folder/state/invoice_alerts_sent.txt`. Se
  prefirió esto a agregar un campo Studio tipo
  `x_studio_notificacion_otro_enviada` para no tocar el esquema de Odoo
  (sin deploy ahí, sin afectar otros procesos que leen `account.move`). Si
  se pierde `state/` (no está versionado) se reenviarían avisos de
  facturas viejas una sola vez — riesgo aceptado, bajo impacto.
- **Credenciales reutilizadas, no duplicadas** (mismo patrón que
  `procesa_resumen_tc`):
  - Odoo: lee `../fc_to_odoo/.env` (ruta configurable vía
    `odoo.env_path` en `config.yaml` por si en algún servidor `fc_to_odoo`
    vive en otra ruta — ver nota de `MIGRACION_SERVIDOR.md` sobre
    `fc_to_odoo` terminando en `/home/alltrack/facturacion` en el server
    nuevo en vez de su ruta "natural"; se dejó este path configurable para
    no heredar ese mismo problema de raíz).
  - Gmail: reutiliza
    `../fc_mail_to_folder/credentials/service-account.json`. El scope
    `gmail.send` **ya está habilitado** por domain-wide delegation para
    esa Service Account (se habilitó cuando se armó `procesa_resumen_tc`,
    confirmado leyendo su README) — no hace falta ningún paso nuevo en
    Google Workspace para que este proyecto mande mail.
- **Link a la factura en el mail:** URL clásica
  `{ODOO_URL}/web#id={id}&model=account.move&view_type=form` en vez del
  slug nuevo de Odoo 19 (`/odoo/vendor-bills/...`) porque es estable
  independientemente de la configuración de la app/slug y no requiere
  conocer el id de la acción.

## Pendientes / no hecho todavía en esta sesión

- [x] **Se prellenó `state/avisos_otro_enviados.txt`** con las 311
  facturas OTRO que ya existían en Odoo al momento de armar el proyecto
  (se confirmó contra Odoo real que había 311, no solo las 30 impagas) —
  sin este paso, la primera corrida de `aviso_facturas_otro.py` en el
  servidor hubiera mandado 311 mails de golpe. **Ojo:** este archivo no
  está versionado (`.gitignore`) — si se clona el repo en el servidor
  nuevo hay que volver a copiarlo a mano (o volver a correr el mismo
  prellenado) antes de prender el cron ahí, si no se quiere repetir el
  aviso de las 311 facturas viejas.
- [x] **Se corrió en vivo `aviso_facturas_otro.py`** contra Odoo real
  (venv local, config.yaml real): con el estado ya prellenado, no
  encontró facturas nuevas y no mandó ningún mail — comportamiento
  esperado, confirma que el flujo de detección + dedup funciona sin
  falsos positivos.
- [x] **Se corrió en vivo `resumen_semanal_otro.py`** (confirmado por el
  usuario antes de enviarlo, por ser un mail real): mandó el resumen de
  las 30 facturas OTRO impagas a `leandro.velasco@alltrack.com.ar` sin
  error. Queda pendiente que el usuario confirme que el formato del mail
  (HTML) le sirve tal cual llegó.
- [ ] **No se creó el repo de GitHub** ni se configuró el deploy
  (`DEPLOY_SSH_KEY`, deploy key de lectura en el server para clonar) — el
  push a GitHub está bloqueado para Claude en este tipo de sesión, queda a
  cargo de Leandro (mismo patrón que el resto de los repos de
  `Alltrack-LV`, ver `MIGRACION_SERVIDOR.md`).
- [ ] **No se instaló nada en el servidor** (136.80.75.170): ni el clone,
  ni el venv, ni el cron. `setup_servidor.sh` queda listo para correrlo una
  vez exista el repo.
- [ ] Confirmar con el usuario si el destinatario final es realmente
  `leandro.velasco@alltrack.com.ar` a secas, o si en algún momento hay que
  sumar/cambiar al encargado real de administración (el pedido original
  decía "encargado de administración" en genérico).
- [ ] Confirmar visualmente el formato del mail (HTML) contra un caso real
  — no se armó ningún mail de prueba real, solo se escribió el template.

## Próxima sesión: por dónde seguir

1. Confirmar con el usuario que el formato del mail de resumen semanal
   (ya recibido en `leandro.velasco@alltrack.com.ar`, ver historial de
   2026-12-30) le sirve tal cual, o ajustar `mailer.construir_html_resumen`
   / `construir_html_aviso` según feedback.
2. Pedirle a Leandro que cree el repo en GitHub (`Alltrack-LV/...`) y
   pushear.
3. Seguir el flujo de deploy de `MIGRACION_SERVIDOR.md` /
   `setup_servidor.sh` para levantarlo en 136.80.75.170 — **copiar
   `state/avisos_otro_enviados.txt` al servidor nuevo** (no viaja con
   `git clone`, no está versionado) antes de prender el cron ahí, para no
   repetir el aviso de las 311 facturas OTRO viejas.
