# Recordatorios de citas por WhatsApp + MySQL

Sistema para un negocio con citas (consultorio, barbería, taller…) que **manda recordatorios por WhatsApp** a los clientes desde una base de datos MySQL y **guarda sus respuestas**: si el cliente contesta "1" o "sí", la cita queda confirmada; si contesta "2" o "no puedo", queda cancelada. Todo pasa por Python, que hace de intermediario entre MySQL y la WhatsApp Cloud API de Meta.

```
 MySQL (Workbench)          Python                         WhatsApp Cloud API
 ┌──────────────┐   lee    ┌─────────────────────┐  POST   ┌──────────────┐
 │ cita         │ ───────► │ main.py             │ ──────► │ /messages    │ ──► cliente
 │ cliente      │          │  recordatorios      │         └──────────────┘
 │ mensaje      │ ◄─────── │ app/webhook.py      │ ◄────── webhook (respuestas
 │ historial    │ actualiza│  (Flask)            │          y estados de entrega)
 └──────────────┘          └─────────────────────┘
```

## Qué hace

- **Recordatorios automáticos**: busca las citas pendientes de mañana (ventana configurable) y manda una plantilla aprobada con nombre, servicio, día y hora.
- **Confirmación o cancelación por respuesta**: entiende "1", "sí", "confirmo", "2", "no puedo", "cancelar", y botones de respuesta rápida.
- **Baja**: si el cliente escribe "BAJA", deja de recibir mensajes (`acepta_whatsapp = FALSE`).
- **Bitácora completa**: cada mensaje enviado y recibido queda en la tabla `mensaje`, y su estado avanza solo con los webhooks de Meta (enviado → entregado → leído, o fallido con el error).
- **Historial de citas**: un trigger guarda cada cambio de estado en `cita_historial`.
- **Reportes**: tasa de confirmación por servicio y mensajes por día, con vistas de SQL.
- **Seguro**: valida la firma `X-Hub-Signature-256` de cada webhook, ignora webhooks repetidos y no guarda llaves en el código.
- **Modo simulación** (`DRY_RUN=true`): funciona completo sin cuenta de Meta; imprime lo que mandaría.

## Estructura

```
sql/
  01_esquema.sql               Tablas, llaves, restricciones y triggers
  02_vistas_procedimientos.sql Vistas de reportes y procedimientos almacenados
  03_datos_prueba.sql          Clientes, servicios y citas de ejemplo
  04_usuario_app.sql           Usuario de MySQL con permisos mínimos para la app
app/
  config.py                    Lee el .env
  db.py                        Consultas a MySQL (siempre parametrizadas)
  whatsapp.py                  Cliente de la Cloud API y validación de firma
  servicios.py                 Lógica: recordatorios, interpretar respuestas, webhook
  webhook.py                   Servidor Flask (GET verificación, POST eventos)
main.py                        Línea de comandos
scripts/simular_respuesta.py   Simula respuestas de clientes y estados de entrega
tests/                         Pruebas con pytest (no necesitan MySQL ni Meta)
```

## Base de datos

| Tabla | Para qué |
| --- | --- |
| `cliente` | Nombre, teléfono (formato `521XXXXXXXXXX`) y si aceptó recibir WhatsApp |
| `servicio` | Servicios, duración y precio |
| `cita` | Fecha, estado (`pendiente → recordada → confirmada / cancelada`) y cuándo se recordó y respondió |
| `mensaje` | Todos los mensajes, con el `wa_message_id` de Meta y su estado de entrega |
| `cita_historial` | Cambios de estado de cada cita (lo llena un trigger) |

Procedimientos: `sp_citas_por_recordar(desde_horas, hasta_horas)` y `sp_cita_esperando_respuesta(telefono)`. Vistas: `v_citas_detalle`, `v_tasa_confirmacion`, `v_resumen_mensajes`.

## Instalación

### 1. MySQL con Workbench

1. Abre MySQL Workbench y conéctate a tu servidor local.
2. **File → Open SQL Script**, abre `sql/01_esquema.sql` y ejecútalo completo (el rayo).
3. Repite con `02_vistas_procedimientos.sql`, `03_datos_prueba.sql` y `04_usuario_app.sql`.
4. En `04_usuario_app.sql` cambia la contraseña antes de ejecutarlo.
5. Para ver el diagrama: **Database → Reverse Engineer** y elige `citas_whatsapp`.

### 2. Python

```bash
python -m venv venv
venv\Scripts\activate            # Windows  (Linux/Mac: source venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env           # Linux/Mac: cp .env.example .env
```

Pon en `.env` la contraseña de MySQL. Con `DRY_RUN=true` ya puedes probar todo sin Meta:

```bash
python main.py recordatorios                 # manda (simula) los recordatorios de mañana
python main.py servidor                      # en otra terminal: levanta el webhook
python scripts/simular_respuesta.py 5212220000001 "sí"        # Ana confirma
python scripts/simular_respuesta.py 5212220000002 "no puedo"  # Carlos cancela
python main.py reporte
```

### 3. WhatsApp Cloud API (para mandar mensajes reales)

1. En [developers.facebook.com](https://developers.facebook.com) crea una app de tipo **Business** y agrégale el producto **WhatsApp**.
2. En **WhatsApp → API Setup** copia el **token temporal** y el **Phone number ID** a tu `.env` (`WA_ACCESS_TOKEN`, `WA_PHONE_NUMBER_ID`).
3. En esa misma pantalla agrega tu número en **To** como destinatario de prueba, y pon ese número en la tabla `cliente`.
4. En **WhatsApp Manager → Plantillas de mensajes** crea una plantilla de categoría **Utilidad**:
   - Nombre: `recordatorio_cita` · Idioma: Español (MEX)
   - Cuerpo: `Hola {{1}}, te recordamos tu cita de {{2}} el {{3}} a las {{4}}. Responde 1 para confirmar o 2 para cancelar.`
   - Opcional: botones de respuesta rápida "1 Confirmar" y "2 Cancelar".
5. Expón tu webhook a internet, por ejemplo con `ngrok http 5000`.
6. En **WhatsApp → Configuration → Webhook** pon `https://TU-URL.ngrok-free.app/webhook` y el mismo `WA_VERIFY_TOKEN` de tu `.env`. Suscríbete al campo **messages**.
7. Copia el **App secret** (App settings → Basic) en `WA_APP_SECRET`.
8. Cambia `DRY_RUN=false` y corre `python main.py recordatorios`.

Notas de la API:

- Fuera de la ventana de 24 h solo se pueden mandar **plantillas aprobadas**. Las respuestas automáticas usan texto libre porque el cliente acaba de escribir.
- El token temporal dura 24 h. Para algo permanente, crea un **usuario del sistema** en Business Manager y genera un token sin vencimiento.
- La versión de la Graph API está en `WA_API_VERSION` (`v27.0`); cámbiala ahí cuando Meta saque otra.

## Comandos

| Comando | Qué hace |
| --- | --- |
| `python main.py recordatorios [--desde 20 --hasta 28] [--cada 30]` | Envía recordatorios de las citas entre 20 y 28 h a futuro; `--cada` lo repite cada N minutos |
| `python main.py servidor [--puerto 5000]` | Levanta el webhook |
| `python main.py cliente Nombre "Apellidos" 5212221234567` | Registra un cliente |
| `python main.py agendar 5212221234567 1 "2026-12-10 10:30"` | Agenda una cita (teléfono, id de servicio, fecha) |
| `python main.py texto 5212221234567 "Mensaje"` | Texto libre (solo dentro de la ventana de 24 h) |
| `python main.py reporte` | Tasa de confirmación, mensajes por día y próximas citas |

## Pruebas

```bash
pytest
```

Prueban la interpretación de respuestas, el formato de los mensajes, la firma del webhook, el flujo recordatorio → confirmación/cancelación, los webhooks duplicados y el manejo de errores de la API.

## Tecnologías

Python 3.12 · MySQL 8 / Workbench · WhatsApp Cloud API (Graph API) · Flask · mysql-connector-python · pytest
