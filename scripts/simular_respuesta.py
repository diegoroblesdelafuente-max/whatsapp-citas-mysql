"""Simula que un cliente responde por WhatsApp, sin necesidad de Meta.

Manda al webhook local el mismo JSON que mandaría Meta.

  python scripts/simular_respuesta.py 5212220000001 "1"
  python scripts/simular_respuesta.py 5212220000002 "cancelar"
  python scripts/simular_respuesta.py --estado read wamid.SIMULADO.xxxx
"""
import argparse
import hashlib
import hmac
import json
import os
import sys
import time
import uuid

import requests
from dotenv import load_dotenv

load_dotenv()


def payload_mensaje(telefono: str, texto: str) -> dict:
  return {
      "object": "whatsapp_business_account",
      "entry": [{"id": "WABA_ID", "changes": [{"field": "messages", "value": {
          "messaging_product": "whatsapp",
          "metadata": {"display_phone_number": "15550000000", "phone_number_id": "PHONE_ID"},
          "contacts": [{"profile": {"name": "Cliente"}, "wa_id": telefono}],
          "messages": [{
              "from": telefono,
              "id": f"wamid.ENTRANTE.{uuid.uuid4().hex[:16]}",
              "timestamp": str(int(time.time())),
              "type": "text",
              "text": {"body": texto},
          }],
      }}]}],
  }


def payload_estado(wamid: str, estado: str) -> dict:
  return {
      "object": "whatsapp_business_account",
      "entry": [{"id": "WABA_ID", "changes": [{"field": "messages", "value": {
          "messaging_product": "whatsapp",
          "metadata": {"display_phone_number": "15550000000", "phone_number_id": "PHONE_ID"},
          "statuses": [{"id": wamid, "status": estado, "timestamp": str(int(time.time())),
                        "recipient_id": "0"}],
      }}]}],
  }


def main():
  p = argparse.ArgumentParser()
  p.add_argument("telefono_o_wamid")
  p.add_argument("texto", nargs="?", default="1")
  p.add_argument("--estado", choices=["sent", "delivered", "read", "failed"])
  p.add_argument("--url", default="http://localhost:5000/webhook")
  a = p.parse_args()

  payload = payload_estado(a.telefono_o_wamid, a.estado) if a.estado else payload_mensaje(a.telefono_o_wamid, a.texto)
  cuerpo = json.dumps(payload).encode()
  headers = {"Content-Type": "application/json"}
  secreto = os.getenv("WA_APP_SECRET", "")
  if secreto:
    headers["X-Hub-Signature-256"] = "sha256=" + hmac.new(secreto.encode(), cuerpo, hashlib.sha256).hexdigest()

  r = requests.post(a.url, data=cuerpo, headers=headers, timeout=10)
  print(r.status_code, r.text)
  sys.exit(0 if r.ok else 1)


if __name__ == "__main__":
  main()
