#!/usr/bin/env python3
"""Comprueba la apertura y recuperación mediante un receptor HTTP de loopback."""

import fcntl
import json
import secrets
import sys
import threading
import time
from contextlib import ExitStack
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen

HOST = "BSR-WINDOWS01"
KEY = "bsr.qa.alerta"
NAME = "BSR QA - prueba de apertura y recuperación"
MARK = "Prueba sintética gestionada por Ansible KVM"
LOOPBACK = "127.0.0.1,::1"
ADMIN = Path("/etc/zabbix/banco-admin.password")
RECEPCIONES = Path("/var/log/banco-litoral/zabbix-avisos.jsonl")
URL = "http://127.0.0.1/zabbix/api_jsonrpc.php"

def api(method, **params):
    return request(method, params)


def request(method, params):
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    headers = {"Content-Type": "application/json-rpc"}
    if method != "user.login":
        headers["Authorization"] = "Bearer " + token
    req = Request(URL, json.dumps(body).encode(), headers)
    with urlopen(req, timeout=15) as stream:
        result = json.load(stream)
    if "error" in result:
        raise RuntimeError(f"{method}: {result['error'].get('data', result['error']['message'])}")
    return result["result"]


def one(rows, label):
    if len(rows) != 1:
        raise RuntimeError(f"{label}: se esperaba un resultado, encontrados {len(rows)}")
    return rows[0]


def esperar(label, consulta, segundos=120):
    fin = time.monotonic() + segundos
    while True:
        valor = consulta()
        if valor:
            return valor
        if time.monotonic() >= fin:
            raise RuntimeError("Tiempo agotado: " + label)
        time.sleep(2)


def preparar_disparador(hostid):
    items = api("item.get", hostids=[hostid], filter={"key_": KEY},
                output=["itemid", "description", "type", "value_type", "status", "trapper_hosts"])
    if items:
        item = one(items, KEY)
        if (item["description"], item["type"], item["value_type"], item["status"]) != (MARK, "2", "3", "0") or (
            item["trapper_hosts"] not in ("127.0.0.1", LOOPBACK)
        ):
            raise RuntimeError("Ya existe un ítem distinto con la clave de prueba")
        iid = item["itemid"]
        if item["trapper_hosts"] != LOOPBACK:
            api("item.update", itemid=iid, trapper_hosts=LOOPBACK)
    else:
        iid = api("item.create", hostid=hostid, name=NAME, key_=KEY, type=2, value_type=3,
                  delay="0", history="1d", trends="0", description=MARK,
                  trapper_hosts=LOOPBACK)["itemids"][0]
    expr = f"last(/{HOST}/{KEY})=1"
    triggers = api("trigger.get", hostids=[hostid], filter={"description": NAME},
                   expandExpression=True, output=["triggerid", "comments", "expression", "status"])
    if triggers:
        trigger = one(triggers, NAME)
        if (trigger["comments"], trigger["expression"], trigger["status"]) != (MARK, expr, "0"):
            raise RuntimeError("El disparador existente difiere del de prueba")
        tid = trigger["triggerid"]
    else:
        tid = api("trigger.create", description=NAME, expression=expr, comments=MARK,
                  priority=1, tags=[{"tag": "prueba", "value": "cyber-range"}])["triggerids"][0]

    return iid, tid


def alerta(iid, tid, verificar_aviso):
    def enviar(value):
        row = one(request("history.push", [{"itemid": iid, "value": value}])["data"], KEY)
        if "error" in row:
            return row["error"]
        return None

    def estado():
        return one(api("trigger.get", triggerids=[tid], output=["value", "state"]), NAME)

    def problemas():
        return api("event.get", source=0, object=0, objectids=[tid], value=1,
                   output=["eventid", "r_eventid"], sortfield="eventid", sortorder="DESC", limit=1)

    # El primer envío puede adelantarse a la propagación de la configuración.
    def iniciar():
        error = enviar(0)
        if error:
            print("Esperando aceptación del ítem:", error, flush=True)
        return not error

    start = int(time.time())
    esperar("aceptación del valor inicial", iniciar)
    def sano():
        history = api("history.get", itemids=[iid], history=3, time_from=start,
                      output=["value"], sortfield="clock", sortorder="DESC", limit=1)
        trigger = estado()
        return history and history[0]["value"] == "0" and (trigger["value"], trigger["state"]) == ("0", "0")

    esperar("muestra inicial y disparador OK", sano)
    anteriores = problemas()
    ultimo = int(anteriores[0]["eventid"]) if anteriores else 0

    def problema_nuevo():
        filas = problemas()
        if filas and int(filas[0]["eventid"]) > ultimo and filas[0]["r_eventid"] == "0":
            return filas[0]["eventid"]

    try:
        error = enviar(1)
        if error:
            raise RuntimeError(error)
        eid = esperar("evento PROBLEM nuevo", problema_nuevo)
        print(f"PROBLEM evento {eid}", flush=True)
        verificar_aviso("apertura", eid)
    finally:
        error = enviar(0)
        if error:
            raise RuntimeError("Falló la recuperación del ítem: " + error)

    def recuperacion():
        evento = one(api("event.get", eventids=[eid], output=["r_eventid"]), "evento original")
        if evento["r_eventid"] != "0" and estado()["value"] == "0":
            return evento["r_eventid"]

    rid = esperar("recuperación enlazada al problema", recuperacion)
    print(f"OK  Problema {eid} cerrado por recuperación {rid}", flush=True)
    verificar_aviso("recuperacion", rid)

def avisos(hostid):
    recibidos = {}
    iid, tid = preparar_disparador(hostid)
    codigo = secrets.token_hex(16)
    nombre = "BSR QA avisos " + codigo[:12]
    destino = "/" + codigo

    class Receptor(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            if self.path != destino:
                self.send_error(404)
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 2048:
                    raise ValueError("Tamaño fuera de rango")
                payload = json.loads(self.rfile.read(size))
                fase, evento = payload["fase"], payload["evento"]
                if fase not in ("apertura", "recuperacion") or not isinstance(evento, str) or not evento.isdecimal():
                    raise ValueError("Aviso inesperado")
            except (KeyError, TypeError, ValueError):
                self.send_error(400)
                return
            hora = datetime.now(timezone.utc).isoformat(timespec="seconds")
            with RECEPCIONES.open("a", encoding="utf-8") as archivo:
                archivo.write(json.dumps({"hora_utc": hora, "prueba": codigo[:12],
                                          "fase": fase, "evento": evento}) + "\n")
            recibidos[(fase, evento)] = hora
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"{}")

    with ThreadingHTTPServer(("127.0.0.1", 0), Receptor) as receptor, ExitStack() as cleanup:
        thread = threading.Thread(target=receptor.serve_forever, daemon=True)
        thread.start()
        cleanup.callback(receptor.shutdown)
        url = f"http://127.0.0.1:{receptor.server_port}{destino}"

        def crear(objeto, nombre_ids, **params):
            identificador = api(objeto + ".create", **params)[nombre_ids][0]
            cleanup.callback(request, objeto + ".delete", [identificador])
            return identificador

        host = one(api("host.get", hostids=[hostid], output=["hostid"],
                       selectHostGroups=["groupid"]), HOST)
        mid = crear("mediatype", "mediatypeids", name=nombre, type=4, status=0, timeout="5s",
                    script=(
                        'var params = JSON.parse(value);\n'
                        'var client = new HttpRequest();\n'
                        'client.addHeader("Content-Type: application/json");\n'
                        'client.post(params.url, JSON.stringify({fase: params.fase, evento: params.evento}));\n'
                        'if (client.getStatus() !== 200) { throw "El receptor rechazó el aviso"; }\n'
                        'return "{}";'
                    ),
                    parameters=[{"name": "url", "value": url},
                                {"name": "fase", "value": "{ALERT.SUBJECT}"},
                                {"name": "evento", "value": "{ALERT.MESSAGE}"}])
        gid = crear("usergroup", "usrgrpids", name=nombre, gui_access=3,
                    hostgroup_rights=[{"id": group["groupid"], "permission": 2}
                                      for group in host["hostgroups"]])
        uid = crear("user", "userids", username="bsr_qa_" + codigo[:12],
                    passwd=secrets.token_urlsafe(32), roleid="1", usrgrps=[{"usrgrpid": gid}],
                    medias=[{"mediatypeid": mid, "sendto": ["receptor-local"], "active": 0,
                             "severity": 63, "period": "1-7,00:00-24:00"}])

        def operacion(fase, evento):
            return {"operationtype": 0, "opmessage_usr": [{"userid": uid}],
                    "opmessage": {"mediatypeid": mid, "default_msg": 0,
                                  "subject": fase, "message": evento}}

        aid = crear("action", "actionids", name=nombre, eventsource=0, status=0,
                    filter={"evaltype": 0, "conditions": [
                        {"conditiontype": 2, "operator": 0, "value": tid}
                    ]},
                    operations=[operacion("apertura", "{EVENT.ID}")],
                    recovery_operations=[operacion("recuperacion", "{EVENT.RECOVERY.ID}")])

        def verificar(fase, evento):
            def entregado():
                filas = api("alert.get", actionids=[aid], eventids=[evento], mediatypeids=[mid],
                            output=["alertid", "status", "error"])
                for fila in filas:
                    if fila["status"] == "2":
                        raise RuntimeError(f"Falló el aviso de {fase}: {fila['error']}")
                    if fila["status"] == "1" and (fase, evento) in recibidos:
                        return fila["alertid"]

            alerta_id = esperar(f"aviso de {fase} recibido y registrado como enviado", entregado)
            print(f"OK  Aviso de {fase}: evento {evento}, envío {alerta_id}, "
                  f"recibido en BSR-SECURITY01 a las {recibidos[(fase, evento)]}", flush=True)

        print("Esperando la sincronización de la acción con el servidor Zabbix", flush=True)
        time.sleep(65)
        alerta(iid, tid, verificar)
    print("OK  Configuración temporal de avisos retirada", flush=True)


if __name__ == "__main__":
    try:
        with Path("/run/lock/banco-zabbix-avisos.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            token = api("user.login", username="Admin", password=ADMIN.read_text().strip())
            try:
                host = one(api("host.get", filter={"host": HOST}, output=["hostid", "status"]), HOST)
                if host["status"] != "0":
                    raise RuntimeError("El nodo de la prueba está deshabilitado")
                avisos(host["hostid"])
            finally:
                request("user.logout", [])
    except (OSError, RuntimeError, ValueError) as exc:
        sys.exit(f"FALLO  {exc}")
