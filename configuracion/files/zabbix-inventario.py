#!/usr/bin/env python3
"""Registra los agentes del inventario y comprueba su historial reciente."""

import json
from pathlib import Path
import sys
import time
import urllib.request

URL = "http://127.0.0.1/zabbix/api_jsonrpc.php"
ADMIN = Path("/etc/zabbix/banco-admin.password")


class ErrorAPI(RuntimeError):
    pass


def api(method, params, token=None):
    headers = {"Content-Type": "application/json-rpc"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(
        URL,
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
        headers,
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        payload = json.load(response)
    if "error" in payload:
        error = payload["error"]
        raise ErrorAPI(f"{method}: {error['message']} {error.get('data', '')}")
    return payload["result"]


def main():
    password = ADMIN.read_text().strip()
    try:
        token = api("user.login", {"username": "Admin", "password": password})
    except ErrorAPI:
        default = "zabbix"
        token = api("user.login", {"username": "Admin", "password": default})
        user = api("user.get", {"filter": {"username": "Admin"}, "output": ["userid"]}, token)[0]
        api("user.update", {"userid": user["userid"], "passwd": password,
                            "current_passwd": default}, token)
        token = api("user.login", {"username": "Admin", "password": password})

    name = "Banco Litoral KVM"
    groups = api("hostgroup.get", {"filter": {"name": name}}, token)
    groupid = groups[0]["groupid"] if groups else api("hostgroup.create", {"name": name}, token)["groupids"][0]
    items = []
    for target in sys.argv[1:]:
        host, ip = target.split("=", 1)
        interface = {"type": 1, "main": 1, "useip": 1, "ip": ip, "dns": "", "port": "10050"}
        hosts = api("host.get", {"filter": {"host": host}, "selectInterfaces": "extend"}, token)
        if hosts:
            hostid = hosts[0]["hostid"]
            interfaces = [row for row in hosts[0]["interfaces"]
                          if row["type"] == "1" and row["main"] == "1"]
            if len(interfaces) != 1 or interfaces[0]["ip"] != ip:
                raise RuntimeError(f"{host}: revisar la interfaz existente en Zabbix")
            interfaceid = interfaces[0]["interfaceid"]
        else:
            hostid = api("host.create", {"host": host, "groups": [{"groupid": groupid}],
                                         "interfaces": [interface]}, token)["hostids"][0]
            interfaceid = api("hostinterface.get", {"hostids": [hostid]}, token)[0]["interfaceid"]
        for key, label in (("agent.ping", "Agente disponible"), ("system.uptime", "Tiempo de actividad")):
            existing = api("item.get", {"hostids": [hostid], "filter": {"key_": key}}, token)
            if existing:
                itemid = existing[0]["itemid"]
            else:
                itemid = api("item.create", {"name": label, "key_": key, "hostid": hostid,
                                             "interfaceid": interfaceid, "type": 0,
                                             "value_type": 3, "delay": "30s"}, token)["itemids"][0]
            items.append((host, key, itemid))

    pending = items
    deadline = time.monotonic() + 135
    while pending and time.monotonic() < deadline:
        waiting = []
        for host, key, itemid in pending:
            rows = api("history.get", {"history": 3, "itemids": [itemid], "sortfield": "clock",
                                       "sortorder": "DESC", "limit": 2}, token)
            if len(rows) != 2 or time.time() - int(rows[0]["clock"]) > 90:
                waiting.append((host, key, itemid))
                continue
            newest, previous = map(lambda row: int(row["value"]), rows)
            if (key == "agent.ping" and newest == previous == 1) or (key == "system.uptime" and newest > previous):
                interval = int(rows[0]["clock"]) - int(rows[1]["clock"])
                print(f"OK {host} {key} valor={newest} anterior={previous} separación={interval}s", flush=True)
            else:
                waiting.append((host, key, itemid))
        pending = waiting
        if pending:
            time.sleep(5)
    if pending:
        raise SystemExit("Sin dos muestras recientes válidas: " + ", ".join(f"{host} {key}" for host, key, _ in pending))


if __name__ == "__main__":
    main()
