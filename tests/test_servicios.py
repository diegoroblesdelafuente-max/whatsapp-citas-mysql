"""Pruebas que no necesitan MySQL ni Meta: usan un repositorio falso en memoria."""
import hashlib
import hmac
import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.servicios import (enviar_recordatorios, fecha_legible, interpretar_respuesta,
                           procesar_webhook)
from app.whatsapp import ClienteWhatsApp, ErrorWhatsApp, firma_valida


class RepoFalso:
  def __init__(self):
    manana = datetime.now() + timedelta(hours=24)
    self.clientes = {"5212220000001": {"id_cliente": 1, "nombre": "Ana", "acepta_whatsapp": True}}
    self.citas = [{"id_cita": 10, "id_cliente": 1, "cliente": "Ana López", "nombre_cliente": "Ana",
                   "telefono": "5212220000001", "servicio": "Consulta general",
                   "fecha_hora": manana, "estado": "pendiente"}]
    self.mensajes = []
    self.estados_mensaje = {}

  def citas_por_recordar(self, d, h):
    return [c for c in self.citas if c["estado"] == "pendiente"]

  def cita_esperando_respuesta(self, tel):
    return next((c for c in self.citas if c["telefono"] == tel and c["estado"] == "recordada"), None)

  def marcar_recordada(self, id_cita):
    self._cita(id_cita)["estado"] = "recordada"

  def responder_cita(self, id_cita, estado):
    self._cita(id_cita)["estado"] = estado

  def cliente_por_telefono(self, tel):
    return self.clientes.get(tel)

  def baja_whatsapp(self, tel):
    self.clientes[tel]["acepta_whatsapp"] = False

  def registrar_mensaje(self, **kw):
    if kw.get("wa_message_id") and any(m["wa_message_id"] == kw["wa_message_id"] for m in self.mensajes):
      return 0
    self.mensajes.append(kw)
    return len(self.mensajes)

  def actualizar_estado_mensaje(self, wamid, estado, error=None):
    self.estados_mensaje[wamid] = estado
    return 1

  def _cita(self, id_cita):
    return next(c for c in self.citas if c["id_cita"] == id_cita)


def webhook_texto(tel, texto, wamid="wamid.X1"):
  return {"object": "whatsapp_business_account", "entry": [{"changes": [{"value": {
      "messages": [{"from": tel, "id": wamid, "type": "text", "text": {"body": texto}}]}}]}]}


# ---------- Interpretación de respuestas ----------
def test_interpretar_respuestas():
  assert interpretar_respuesta("1") == "confirmar"
  assert interpretar_respuesta("Sí, ahí estaré") == "confirmar"
  assert interpretar_respuesta("CONFIRMO") == "confirmar"
  assert interpretar_respuesta("2") == "cancelar"
  assert interpretar_respuesta("No puedo ir") == "cancelar"
  assert interpretar_respuesta("cancelar por favor") == "cancelar"
  assert interpretar_respuesta("BAJA") == "baja"
  assert interpretar_respuesta("¿a qué hora era?") is None
  assert interpretar_respuesta("") is None


def test_fecha_legible():
  assert fecha_legible(datetime(2026, 12, 8, 10, 30)) == ("martes 8 de diciembre", "10:30")


# ---------- Cliente de WhatsApp ----------
def test_payload_de_plantilla():
  wa = ClienteWhatsApp("t", "123", simulacion=True)
  wa.enviar_plantilla("5212220000001", "recordatorio_cita", "es_MX", ["Ana", "Consulta", "lunes", "10:00"])
  enviado = wa.enviados_simulados[0]
  assert enviado["type"] == "template"
  assert enviado["template"]["language"]["code"] == "es_MX"
  assert [p["text"] for p in enviado["template"]["components"][0]["parameters"]] == ["Ana", "Consulta", "lunes", "10:00"]


def test_botones_maximo_tres():
  wa = ClienteWhatsApp("t", "123", simulacion=True)
  try:
    wa.enviar_botones("521", "x", [("a", "A"), ("b", "B"), ("c", "C"), ("d", "D")])
    assert False, "debió fallar"
  except ValueError:
    pass


def test_firma_webhook():
  cuerpo = b'{"object":"whatsapp_business_account"}'
  firma = "sha256=" + hmac.new(b"secreto", cuerpo, hashlib.sha256).hexdigest()
  assert firma_valida(cuerpo, firma, "secreto")
  assert not firma_valida(cuerpo, "sha256=falsa", "secreto")
  assert not firma_valida(cuerpo, None, "secreto")


# ---------- Flujo completo ----------
def test_recordatorio_y_confirmacion():
  repo, wa = RepoFalso(), ClienteWhatsApp("t", "123", simulacion=True)
  r = enviar_recordatorios(repo, wa, "recordatorio_cita", "es_MX")
  assert r["enviados"] == 1 and repo.citas[0]["estado"] == "recordada"

  acciones = procesar_webhook(repo, wa, webhook_texto("5212220000001", "1"), "Consultorio")
  assert acciones == ["confirmada"]
  assert repo.citas[0]["estado"] == "confirmada"
  assert "confirmada" in wa.enviados_simulados[-1]["text"]["body"]


def test_cancelacion():
  repo, wa = RepoFalso(), ClienteWhatsApp("t", "123", simulacion=True)
  enviar_recordatorios(repo, wa, "recordatorio_cita", "es_MX")
  procesar_webhook(repo, wa, webhook_texto("5212220000001", "no puedo"), "Consultorio")
  assert repo.citas[0]["estado"] == "cancelada"


def test_webhook_duplicado_no_se_procesa_dos_veces():
  repo, wa = RepoFalso(), ClienteWhatsApp("t", "123", simulacion=True)
  enviar_recordatorios(repo, wa, "recordatorio_cita", "es_MX")
  carga = webhook_texto("5212220000001", "1", wamid="wamid.REPETIDO")
  assert procesar_webhook(repo, wa, carga, "C") == ["confirmada"]
  assert procesar_webhook(repo, wa, carga, "C") == ["duplicado"]


def test_estado_de_entrega():
  repo, wa = RepoFalso(), ClienteWhatsApp("t", "123", simulacion=True)
  carga = {"object": "whatsapp_business_account", "entry": [{"changes": [{"value": {
      "statuses": [{"id": "wamid.ABC", "status": "read"}]}}]}]}
  assert procesar_webhook(repo, wa, carga, "C") == ["estado:leido"]
  assert repo.estados_mensaje["wamid.ABC"] == "leido"


def test_error_de_envio_se_registra():
  class WaQueFalla(ClienteWhatsApp):
    def enviar_plantilla(self, *a, **k):
      raise ErrorWhatsApp("Recipient phone number not in allowed list (código 131030)", 131030)

  repo = RepoFalso()
  r = enviar_recordatorios(repo, WaQueFalla("t", "1"), "recordatorio_cita", "es_MX")
  assert r["fallidos"] == 1
  assert repo.mensajes[-1]["estado"] == "fallido"
  assert repo.citas[0]["estado"] == "pendiente"   # se reintentará en la próxima corrida
