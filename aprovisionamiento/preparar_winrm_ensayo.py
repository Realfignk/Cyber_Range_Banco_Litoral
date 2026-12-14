"""Asigna IP y WinRM HTTPS a una copia Windows de ensayo en KVM."""

import argparse
import base64
from ipaddress import IPv4Address, IPv4Network
import json
from pathlib import Path
import re
import ssl
import subprocess
import time

import yaml


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventario", type=Path)
    parser.add_argument("certificado", type=Path)
    args = parser.parse_args()
    todos = yaml.safe_load(args.inventario.read_text())["all"]
    windows = todos["children"]["windows"]["hosts"]["bsr-windows01"]
    dominio = windows["banco_windows_libvirt_dominio"]
    red = todos["vars"]["banco_redes"]["operacion"]
    mac = windows["mac_libvirt"]
    ip = IPv4Address(windows["ansible_host"])
    controlador = IPv4Address(windows["banco_winrm_controlador"])
    subred = IPv4Network(red["subred"])
    fqdn = "bsr-windows01." + todos["vars"]["banco_dominio_ad"]
    if dominio != "banco-litoral-iac-bsr-windows01" and not re.fullmatch(
        r"banco-litoral-ensayo-[a-z0-9]+-bsr-windows01", dominio
    ):
        parser.error("El dominio libvirt debe ser una copia de ensayo identificada.")
    if not re.fullmatch(r"[a-z0-9.-]+", fqdn) or not re.fullmatch(r"(?:[0-9a-f]{2}:){5}[0-9a-f]{2}", mac):
        parser.error("Nombres o MAC inválidos.")
    if ip not in subred or controlador != subred.network_address + 1:
        parser.error("IP del control o de Windows fuera del segmento esperado.")

    virsh = ["virsh", "-c", "qemu:///system"]
    filas = subprocess.check_output([*virsh, "domiflist", dominio], text=True).splitlines()[2:]
    interfaces = [fila.split() for fila in filas if fila.strip()]
    if len(interfaces) != 1 or interfaces[0][2] != red["red_libvirt"] or interfaces[0][-1] != mac:
        parser.error("La VM no tiene exactamente la interfaz privada del inventario.")

    def agente(orden, **argumentos):
        return json.loads(subprocess.check_output([
            *virsh, "qemu-agent-command", dominio, "--timeout", "8",
            json.dumps({"execute": orden, "arguments": argumentos})
        ], text=True, stderr=subprocess.PIPE))["return"]

    script = f"""
$ErrorActionPreference = 'Stop'
$nic = @(Get-NetAdapter | Where-Object {{ ($_.MacAddress -replace '[-:]','') -ieq '{mac.replace(":", "")}' }})
if ($nic.Count -ne 1) {{ throw 'El adaptador del ensayo no es único' }}
$i = $nic[0].ifIndex
Set-NetIPInterface -InterfaceIndex $i -AddressFamily IPv4 -Dhcp Disabled
Get-NetIPAddress -InterfaceIndex $i -AddressFamily IPv4 |
    Where-Object {{ $_.IPAddress -ne '{ip}' }} |
    Remove-NetIPAddress -Confirm:$false
if (-not (Get-NetIPAddress -InterfaceIndex $i -IPAddress '{ip}' -ErrorAction SilentlyContinue)) {{
    New-NetIPAddress -InterfaceIndex $i -IPAddress '{ip}' -PrefixLength {subred.prefixlen} | Out-Null
}}
Set-DnsClientServerAddress -InterfaceIndex $i -ResetServerAddresses
if (Get-NetRoute | Where-Object {{ $_.DestinationPrefix -in @('0.0.0.0/0', '::/0') }}) {{
    throw 'La copia tiene una ruta por defecto'
}}
$cert = New-SelfSignedCertificate -Type SSLServerAuthentication -Subject 'CN={fqdn}' `
    -TextExtension @('2.5.29.17={{text}}DNS={fqdn}&IPAddress={ip}') `
    -KeyAlgorithm RSA -KeyLength 3072 -HashAlgorithm SHA256 `
    -CertStoreLocation Cert:\\LocalMachine\\My
Get-ChildItem WSMan:\\localhost\\Listener | Remove-Item -Recurse -Force
New-Item -Path WSMan:\\localhost\\Listener -Transport HTTPS -Address '*' `
    -HostName '{fqdn}' -CertificateThumbPrint $cert.Thumbprint -Force | Out-Null
Get-NetFirewallRule -Name 'BancoLitoral-WinRM-HTTPS' -ErrorAction SilentlyContinue | Remove-NetFirewallRule
New-NetFirewallRule -Name 'BancoLitoral-WinRM-HTTPS' -DisplayName 'WinRM HTTPS del controlador Banco Litoral' `
    -Direction Inbound -Action Allow -Profile Any -Protocol TCP -LocalPort 5986 `
    -LocalAddress '{ip}' -RemoteAddress '{controlador}' | Out-Null
Set-Service WinRM -StartupType Automatic
Restart-Service WinRM
'CERT=' + [Convert]::ToBase64String($cert.RawData)
"""
    for intento in range(100):
        try:
            agente("guest-ping")
            break
        except subprocess.CalledProcessError:
            if intento == 99:
                raise
            time.sleep(3)
    comando = base64.b64encode(script.encode("utf-16le")).decode("ascii")
    pid = agente("guest-exec", path=r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe",
                 arg=["-NoProfile", "-NonInteractive", "-EncodedCommand", comando], **{"capture-output": True})["pid"]
    for _ in range(60):
        estado = agente("guest-exec-status", pid=pid)
        if estado["exited"]:
            break
        time.sleep(2)
    else:
        raise SystemExit("Tiempo agotado al preparar WinRM en la copia.")
    salida = base64.b64decode(estado.get("out-data", "")).decode(errors="replace")
    if estado.get("exitcode") != 0:
        error = base64.b64decode(estado.get("err-data", "")).decode(errors="replace")
        raise SystemExit(error or salida or "Falló la preparación de WinRM.")
    cert = re.search(r"^CERT=([A-Za-z0-9+/=]+)", salida, re.MULTILINE)
    if not cert:
        raise SystemExit("Windows no devolvió el certificado del ensayo.")
    args.certificado.write_text(ssl.DER_cert_to_PEM_cert(base64.b64decode(cert.group(1))))
    args.certificado.chmod(0o600)
    subprocess.run(["openssl", "verify", "-CAfile", str(args.certificado),
                    "-verify_ip", str(ip), str(args.certificado)], check=True)
    archivos_winrm = [args.certificado.with_name("winrm.vars.yml"),
                      args.certificado.with_name("winrm-dominio.vars.yml")]
    actualizados = []
    for variables_winrm in archivos_winrm:
        if not variables_winrm.is_file():
            continue
        datos_winrm = yaml.safe_load(variables_winrm.read_text()) or {}
        datos_winrm["ansible_winrm_ca_trust_path"] = str(args.certificado.resolve())
        variables_winrm.write_text(yaml.safe_dump(datos_winrm, sort_keys=True))
        variables_winrm.chmod(0o600)
        actualizados.append(variables_winrm)
    if not actualizados or not any(ruta.name == "winrm.vars.yml" for ruta in actualizados):
        raise SystemExit(f"Falta el archivo privado de credenciales WinRM: {archivos_winrm[0]}")
    print(f"WinRM HTTPS preparado en {ip} y limitado a {controlador}.")
    print("Ruta de confianza actualizada en: " + ", ".join(map(str, actualizados)))


if __name__ == "__main__":
    main()
