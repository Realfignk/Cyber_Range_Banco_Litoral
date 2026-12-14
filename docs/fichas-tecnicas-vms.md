# Fichas técnicas de las máquinas virtuales

Los recursos y las IP son los declarados en el inventario. Los puertos son
previstos por la configuración; antes de presentarlos como activos, hay que
confirmarlos en la VM con `ss -lntup`, PowerShell o el estado de Compose.

## Plataforma

| Capa | Tecnología |
|---|---|
| Hipervisor | KVM/QEMU mediante libvirt |
| Gestión de VMs | Vagrant con `vagrant-libvirt` |
| Configuración | Ansible |
| Contenedores | Docker Engine y Docker Compose |
| Tipo de cyber range | Híbrido: VMs y prototipo Wi-Fi físico BL-16. El caso físico fue previamente probado; su integración con el clon KVM no está revalidada. |

## Recursos y servicios

| VM | Sistema operativo | CPU / RAM | Disco virtual | IP / segmento | Servicios previstos y puertos |
|---|---|---:|---:|---|---|
| BSR-LINUX01 | Debian 13 | 2 vCPU / 1.5 GiB | 12 GiB | `192.168.152.10/24`, Operación | BankSec HTTP 80/HTTPS 443; SSH 22; Zabbix Agent 10050. MariaDB 3306 solo en redes internas Docker. |
| BSR-WINDOWS01 | Windows Server 2025 Standard Evaluation | 2 vCPU / 2 GiB | 64 GiB | `192.168.152.20/24`, Operación | AD DS/DNS: 53, 88, 389, 445; WinRM HTTPS 5986; Zabbix Agent 10050. Confirmar los servicios después de promover AD. |
| BSR-SECURITY01 | Debian 13 | 2 vCPU / 1.5 GiB | 12 GiB | `192.168.152.30/24`, Operación | Apache/OSINT HTTP 80; Zabbix; servidor NFS para BL-06B (RPC/2049 según servicio activo). |
| BSR-CAMERA01 | Debian 13 | 1 vCPU / 1 GiB | 12 GiB | `192.168.152.40/24`, Operación | MediaMTX/HLS 8888. El segundo adaptador hacia el AP dedicado requiere una comprobación en KVM. BL-16 fue previamente probado en VMware. |
| BSR-UTILIDADES01 | Debian 13 | 2 vCPU / 2 GiB | 12 GiB | `192.168.153.10/24`, Utilidades | Contenedores BL-04A/B y BL-08; cliente BL-15. vsftpd TCP 21, API HTTP TCP 8080, OpenSSL TLS TCP 4433. |
| BSR-UTILIDADES02 | Debian 13 | 1 vCPU / 1 GiB | 12 GiB | `192.168.153.11/24`, Utilidades | Servidor BL-15 TCP 15015; alberga los artefactos asignados a BL-09/10/12/13. |

Los seis nodos suman 9 GiB de RAM y unos 124 GiB de capacidad virtual (cinco
Debian de 12 GiB y Windows de 64 GiB). El espacio físico requerido depende de
los discos dispersos, imágenes, bases de datos y evidencias.

## Topología

```mermaid
flowchart LR
  H[Anfitrión KVM/libvirt\nVagrant + Ansible]
  subgraph O[Operación 192.168.152.0/24\nAislada, sin gateway/DHCP/NAT]
    L[Linux01 .10\nBankSec]
    W[Windows01 .20\nAD DS / DNS]
    S[Security01 .30\nZabbix / OSINT / NFS]
    C[Camera01 .40\nMediaMTX / HLS]
  end
  subgraph U[Utilidades 192.168.153.0/24\nAislada, sin gateway/DHCP/NAT]
    U1[Utilidades01 .10\nBL-04A/B, BL-08, cliente BL-15]
    U2[Utilidades02 .11\nservidor BL-15, BL-09/10/12/13]
  end
  H --- O
  H --- U
  W -. DNS/AD .- L
  S -. monitoriza .- L
  S -. monitoriza .- W
  U1 -. TCP 15015 .- U2
  C -. HLS con autorización .- L
  AP[AP dedicado + cámara física\nBL-16 previamente probado] -. segundo adaptador .- C
```

BL-16 integra el prototipo físico y la cámara Wi-Fi mediante un AP dedicado.
El caso se marca como previamente probado en el entorno anterior. La topología
de KVM reserva un segundo adaptador para Camera01; antes de usarlo hay que
comprobar que no cree una ruta por defecto y guardar evidencia del resultado
en ese hipervisor.

## Acceso y comprobación

El anfitrión administra las VMs por SSH; Windows usa WinRM HTTPS. No se
documentan contraseñas ni claves privadas aquí. Se generan credenciales
propias para cada clon y se guardan fuera de Git, con Ansible Vault cuando
corresponda.

Para verificar una ejecución, registrar fecha, nombre/IP, SO, interfaces y
rutas, puertos en escucha, servicios activos y hashes de imágenes/artefactos.
En Linux usar `cat /etc/os-release`, `ip -br addr`, `ip route`, `ss -lntup`,
`systemctl` y `docker compose ps`. En Windows usar `Get-ComputerInfo`,
`Get-NetIPConfiguration`, `Get-NetTCPConnection -State Listen` y
`Get-Service`. Distinguir siempre entre “declarado”, “desplegado” y
“verificado”.

Para el estado de los 23 casos, consulta el
[registro del cyber range](estado-casos-vulnerables-migracion.md) y la
[documentación general](documentacion-cyber-range.md).
