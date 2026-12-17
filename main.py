"""Punto de entrada. Ejemplos:

  python main.py recordatorios              # manda recordatorios de las citas de mañana
  python main.py recordatorios --cada 30    # lo repite cada 30 minutos
  python main.py servidor                   # levanta el webhook en el puerto 5000
  python main.py texto 5212221234567 "Hola" # texto libre (solo dentro de la ventana de 24 h)
  python main.py cliente Ana "López" 5212221234567
  python main.py agendar 5212221234567 1 "2026-12-10 10:30"
  python main.py reporte
"""
import argparse
import sys
import time
from datetime import datetime

import mysql.connector

from app.config import config
from app.db import Repositorio, conexion
from app.servicios import enviar_recordatorios, enviar_texto_libre
from app.whatsapp import ClienteWhatsApp, ErrorWhatsApp


def cliente_wa() -> ClienteWhatsApp:
  return ClienteWhatsApp(config.wa_token, config.wa_phone_number_id,
                         config.wa_api_version, config.modo_simulacion)


def cmd_recordatorios(args):
  wa = cliente_wa()
  while True:
    with conexion() as cnx:
      r = enviar_recordatorios(Repositorio(cnx), wa, config.wa_plantilla, config.wa_idioma,
                               args.desde, args.hasta)
    print(f"[{datetime.now():%H:%M}] Enviados: {r['enviados']}  Fallidos: {r['fallidos']}")
    for id_cita, cliente, estado in r["detalle"]:
      print(f"   cita {id_cita} · {cliente} · {estado}")
    if not args.cada:
      break
    time.sleep(args.cada * 60)


def cmd_servidor(args):
  from app.webhook import crear_app
  modo = "SIMULACIÓN (no se llama a Meta)" if config.modo_simulacion else "REAL"
  print(f"Webhook en http://0.0.0.0:{args.puerto}/webhook · modo {modo}")
  crear_app().run(host="0.0.0.0", port=args.puerto)


def cmd_texto(args):
  with conexion() as cnx:
    wamid = enviar_texto_libre(Repositorio(cnx), cliente_wa(), args.telefono, args.mensaje)
  print(f"Enviado: {wamid}")


def cmd_cliente(args):
  with conexion() as cnx:
    nuevo = Repositorio(cnx).registrar_cliente(args.nombre, args.apellidos, args.telefono)
  print(f"Cliente registrado con id {nuevo}")


def cmd_agendar(args):
  fecha = datetime.strptime(args.fecha, "%Y-%m-%d %H:%M")
  with conexion() as cnx:
    nuevo = Repositorio(cnx).agendar(args.telefono, args.servicio, fecha, args.notas)
  print(f"Cita {nuevo} agendada para {fecha:%d/%m/%Y %H:%M}")


def cmd_reporte(_args):
  with conexion() as cnx:
    r = Repositorio(cnx).reporte()
  print("\nTasa de confirmación por servicio")
  for f in r["confirmacion"]:
    print(f"  {f['servicio']:<22} recordadas {f['recordadas']:>3}  confirmadas {f['confirmadas']:>3}  "
          f"canceladas {f['canceladas']:>3}  {(str(f['porcentaje_confirmacion']) + '%') if f['porcentaje_confirmacion'] is not None else '—'}")
  print("\nMensajes por día")
  for f in r["mensajes"]:
    print(f"  {f['dia']}  {f['direccion']:<9} {f['estado']:<10} {f['total']}")
  print("\nPróximas citas")
  for f in r["proximas"]:
    print(f"  #{f['id_cita']:<4} {f['fecha_hora']:%d/%m %H:%M}  {f['cliente']:<24} {f['servicio']:<20} {f['estado']}")


def main():
  p = argparse.ArgumentParser(description="Recordatorios de citas por WhatsApp + MySQL")
  sub = p.add_subparsers(dest="comando", required=True)

  r = sub.add_parser("recordatorios", help="Envía recordatorios de citas próximas")
  r.add_argument("--desde", type=int, default=20, help="Horas mínimas antes de la cita (20)")
  r.add_argument("--hasta", type=int, default=28, help="Horas máximas antes de la cita (28)")
  r.add_argument("--cada", type=int, default=0, help="Repetir cada N minutos (0 = una vez)")
  r.set_defaults(func=cmd_recordatorios)

  s = sub.add_parser("servidor", help="Levanta el webhook")
  s.add_argument("--puerto", type=int, default=5000)
  s.set_defaults(func=cmd_servidor)

  t = sub.add_parser("texto", help="Envía un texto libre")
  t.add_argument("telefono")
  t.add_argument("mensaje")
  t.set_defaults(func=cmd_texto)

  c = sub.add_parser("cliente", help="Registra un cliente")
  c.add_argument("nombre")
  c.add_argument("apellidos")
  c.add_argument("telefono")
  c.set_defaults(func=cmd_cliente)

  a = sub.add_parser("agendar", help="Agenda una cita")
  a.add_argument("telefono")
  a.add_argument("servicio", type=int, help="id_servicio")
  a.add_argument("fecha", help='"AAAA-MM-DD HH:MM"')
  a.add_argument("--notas")
  a.set_defaults(func=cmd_agendar)

  sub.add_parser("reporte", help="Muestra estadísticas").set_defaults(func=cmd_reporte)

  args = p.parse_args()
  try:
    args.func(args)
  except ErrorWhatsApp as e:
    sys.exit(f"Error de WhatsApp: {e}")
  except mysql.connector.Error as e:
    sys.exit(f"Error de MySQL: {e.msg}")
  except ValueError as e:
    sys.exit(f"Error: {e}")


if __name__ == "__main__":
  main()
