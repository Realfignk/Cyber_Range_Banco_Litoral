# Documentación general del cyber range Banco Litoral

Actualizado: 14 de diciembre de 2026. Este documento describe la infraestructura,
su despliegue y el estado de los casos evaluables. La documentación específica
del prototipo físico se mantiene aparte y no se duplica aquí.

## Propósito y alcance

Banco Litoral es un cyber range educativo para que un equipo evaluador practique
reconocimiento, revisión de controles, análisis de servicios y manejo de
evidencia en una infraestructura ficticia. Los nombres, cuentas, correos,
registros y datos de aplicación deben ser ficticios. Las pruebas se restringen
a los segmentos del laboratorio y a los recursos expresamente incluidos en el
alcance.

El range es híbrido: seis máquinas virtuales Linux/Windows y, para BL-16, una
cámara Wi-Fi y un punto de acceso de laboratorio. El prototipo físico tiene su
propia documentación. Su operación no se describe como parte de este documento.

## Arquitectura y red

La virtualización usa KVM/QEMU administrado por libvirt. Vagrant crea las VMs,
Ansible aplica la configuración y Docker Compose ejecuta los servicios
contenedorizados. Make ofrece objetivos generales e individuales. No se usa un
gestor central de rangos (RLMS) en la implementación actual.

| Segmento | Red | Miembros | Propiedades previstas |
|---|---|---|---|
| Operación | `192.168.152.0/24` | Linux01 `.10`, Windows01 `.20`, Security01 `.30`, Camera01 `.40` | Red privada de libvirt, sin DHCP, NAT, DNS ni ruta por defecto. Windows01 ofrece DNS del dominio a los nodos configurados para usarlo. |
| Utilidades | `192.168.153.0/24` | Utilidades01 `.10`, Utilidades02 `.11` | Red privada separada, sin salida a Internet ni ruta por defecto. Contiene los servicios de evaluación asignados a Utilidades. |

Las redes se validan con `make validar-redes` y `make redes`. La separación
entre los dos segmentos debe comprobarse en el anfitrión con las herramientas
de libvirt. Docker puede habilitar forwarding dentro de una VM para publicar
un puerto de contenedor en su interfaz de laboratorio; esto no debe crear una
pasarela entre segmentos ni una ruta externa.

```mermaid
flowchart LR
  H[Anfitrión Linux<br/>KVM/libvirt, Vagrant, Ansible]
  subgraph O[Operación 192.168.152.0/24]
    L[BSR-LINUX01 .10<br/>BankSec, MariaDB, BL-02/03/05A/07B/11B]
    W[BSR-WINDOWS01 .20<br/>AD DS, DNS, BL-05B/06A/07A/11A]
    S[BSR-SECURITY01 .30<br/>Zabbix, OSINT, NFS BL-06B]
    C[BSR-CAMERA01 .40<br/>MediaMTX/HLS para BL-16]
  end
  subgraph U[Utilidades 192.168.153.0/24]
    U1[BSR-UTILIDADES01 .10<br/>BL-04A/B, BL-08, cliente BL-15]
    U2[BSR-UTILIDADES02 .11<br/>servidor BL-15, BL-09/10/12/13]
  end
  H --- O
  H --- U
  W -. AD/DNS .- L
  S -. monitorización .- L
  S -. monitorización .- W
  U1 -. TCP 15015 .- U2
  C -. vídeo autenticado .- L
```

## Nodos y servicios

Las versiones exactas se fijan en las cajas y los artefactos locales indicados
en el README. La tabla resume la configuración del inventario; confirma puertos
y estados activos con `ss -lntup`, `docker compose ps`, `Get-Service` y el
inventario de libvirt antes de una evaluación.

| Nodo | Sistema | Recursos declarados | Función en el ejercicio |
|---|---|---:|---|
| BSR-LINUX01 | Debian 13 | 2 vCPU, 1.5 GiB RAM, disco 12 GiB | Portal BankSec, MariaDB en red interna Docker, Zabbix Agent, servicios y configuraciones Linux. HTTPS/443 y SSH/22; MariaDB no se publica a la red. |
| BSR-WINDOWS01 | Windows Server 2025 Evaluation | 2 vCPU, 2 GiB RAM, disco 64 GiB | AD DS y DNS del dominio de laboratorio; WinRM HTTPS para Ansible; casos Windows. No se configuró RDP expuesto a la red del range. |
| BSR-SECURITY01 | Debian 13 | 2 vCPU, 1.5 GiB RAM, disco 12 GiB | Zabbix Server, publicación OSINT y NFS para BL-06B. SSH/22, HTTP/80 y puertos de NFS/RPC según servicios activos. |
| BSR-CAMERA01 | Debian 13 | 1 vCPU, 1 GiB RAM, disco 12 GiB | MediaMTX y publicación HLS para la integración física BL-16. La interfaz puente al AP dedicado se activa solo para la prueba correspondiente. |
| BSR-UTILIDADES01 | Debian 13 | 2 vCPU, 2 GiB RAM, disco 12 GiB | Contenedores FTP, portal legado y TLS asociados a BL-04A/B y BL-08; cliente oficial de BL-15. Puertos publicados documentados por Compose: 21, 8080 y 4433. |
| BSR-UTILIDADES02 | Debian 13 | 1 vCPU, 1 GiB RAM, disco 12 GiB | Servidor BL-15 por TCP/15015 y artefactos asignados a BL-09/10/12/13. BL-12 publica TCP/8088 dentro de la red de utilidades. |

La RAM total declarada es 9 GiB. Los discos son virtuales y su consumo físico
depende de las imágenes, volúmenes y datos escritos durante la evaluación.

## Aprovisionamiento y uso

El repositorio contiene inventario, redes, Vagrantfile, playbooks, roles,
plantillas Compose, servicios y documentación. El arranque estándar está
automatizado, pero depende de insumos locales que no se distribuyen en Git,
como cajas Vagrant, secretos, certificados, algunos paquetes offline y la
configuración privada de cámara. El README contiene la lista previa completa.

Desde la raíz del repositorio:

```sh
make validar
make preflight
make up
```

`make up` levanta y aprovisiona las seis VMs en serie. Para una sola VM se usa
`make up linux01`, `make up windows01`, `make up security01`,
`make up utilidades01`, `make up utilidades02` o `make up camera01`. Los nombres
`bsr-linux01`, etc., también son válidos. `make stop` apaga las VMs y conserva
discos. `make down` elimina todas las VMs y discos; `make down <vm>` elimina
solo la indicada. `make up <vm>` vuelve a aplicar configuración, pero no
restaura un snapshot ni deshace cambios de una prueba.

Las redes aisladas no descargan paquetes o imágenes al arrancar. Git LFS lleva
artefactos seleccionados; el README indica cómo obtener y registrar cajas,
paquetes, imágenes y secretos privados. Antes de declarar reproducible un
despliegue, se debe repetir `make up` desde un clon limpio con esos insumos y
guardar el resultado por etapa.

## Gestión y fuentes de evidencia

| Fuente | Uso | Ruta o consulta conocida |
|---|---|---|
| Zabbix en Security01 | Métricas y eventos de los agentes configurados | Revisar Latest data, Problems y el historial de eventos en la interfaz del servidor. Las reglas de avisos locales se describen en `docs/zabbix-kvm.md`. |
| Auditoría BankSec | Eventos de acceso y movimientos del portal | Exportación configurada en `/opt/banksec/logs/auditoria_export.log`; el contenedor la ve como `/var/log/banksec/auditoria_export.log`. |
| Servicios Docker | Estado, reinicios y mensajes de contenedores | `docker compose ps` y `docker compose logs` dentro de la VM, usando el archivo Compose del servicio. |
| Servicios systemd | Arranque, fallos y recuperación de servicios Linux | `systemctl status <unidad>` y `journalctl -u <unidad>`. Para BL-15, unidad `banco-litoral-referencias.service`; para BL-12, `banco-litoral-bl12.service`. |
| Apache/OSINT | Peticiones y errores del portal informativo | En Debian, revisar `/var/log/apache2/access.log` y `/var/log/apache2/error.log`, y confirmar que la configuración de Apache no haya cambiado esas rutas. |
| Windows | Tareas programadas y servicios | Task Scheduler y Windows Event Viewer; guardar exportaciones de eventos de la ejecución evaluada. |
| Captura de BL-15 | Solicitud y respuesta TCP sin cifrar en segmento privado | Capturar únicamente en el segmento `192.168.153.0/24`; retirar datos personales y secretos antes de compartir el PCAP. |

No existe todavía una ruta única del repositorio para evidencias de todas las
VMs. La evidencia final debe almacenarse fuera de los secretos y añadirse al
paquete de entrega solo después de sanearla. No versionar contraseñas, llaves,
cookies, certificados privados, discos ni trazas con datos reales.

## Estado de los casos

Los estados separan la existencia de una configuración de la comprobación del
resultado. “Verificado por el equipo” refleja el resultado comunicado por el
equipo, aunque todavía falte adjuntar evidencia reproducible al paquete de
entrega. “Previamente probado” conserva un ensayo histórico y no afirma que la
integración actual de KVM esté revalidada.

| Caso | Estado actual | Evidencia o paso pendiente |
|---|---|---|
| BL-01 | Materiales previamente comprobados en una copia restaurada; pendiente repetir en el clon KVM | HTTP, hashes y localización de los materiales desde la red de evaluación KVM. |
| BL-02A | Pendiente de prueba funcional documentada | Acceso como cliente frente a recurso de auditor y resultado de autorización. |
| BL-02B | Pendiente de prueba funcional documentada | Pista publicada, comportamiento del navegador y resultado con cuenta ficticia. |
| BL-03A | Pendiente de prueba funcional documentada | Ruta publicada y validación controlada del resultado, con auditoría. |
| BL-03B | Pendiente de prueba funcional documentada | Pista CSS publicada y comportamiento del buscador en el clon. |
| BL-04A | Versión comprobada por el equipo; caso no cerrado documentalmente | Salida de versión/digest y confirmación reproducible del comportamiento. |
| BL-04B | Versión comprobada por el equipo; caso no cerrado documentalmente | Salida de versión/digest y confirmación reproducible del comportamiento. |
| BL-05A | Pendiente de adjuntar evidencia del clon | Usuario, regla sudoers, permisos y prueba registrada en Linux01. |
| BL-05B | Verificado por el equipo en Windows KVM | Adjuntar exportación de configuración/ACL y evidencia de la prueba aprobada. |
| BL-06A | Verificado por el equipo en Windows/Linux KVM | Adjuntar huella/ACL y evidencia de acceso entre nodos sin incluir la clave privada. |
| BL-06B | Pendiente de evidencia integral | Exportación NFS, montaje autorizado e identidad efectiva en el servidor. |
| BL-07A | Verificado por el equipo en Windows KVM | Adjuntar atributo de cuenta y evidencia saneada del análisis. |
| BL-07B | Pendiente de prueba documentada en el clon | Respuesta pública de `robots.txt`, pista y acceso con cuenta ficticia. |
| BL-08 | Versión comprobada por el equipo; caso no cerrado documentalmente | Digest/versión del servicio y prueba no destructiva documentada. |
| BL-09 | Pendiente de validar en Utilidades02 | Hash, configuración de preload, diferencia de listado y recuperación. |
| BL-10 | Pendiente de adjuntar hallazgo y diagnóstico | Hash, identificación del binario y diagnóstico reproducible del fallo; no se requiere explotación. |
| BL-11A | Verificado por el equipo en Windows KVM | Adjuntar tarea, ACL y evidencia del contexto de ejecución con datos saneados. |
| BL-11B | Pendiente de comprobar ejecución en Linux01 | Estado de cron, permisos del script y registro de una ejecución inocua. |
| BL-12 | Smoke test observado; evidencia funcional pendiente | `/salud` y una petición `/work` respondieron HTTP 200. Falta demostrar degradación limitada y recuperación con una prueba aprobada. |
| BL-13 | Pendiente de artefacto distribuible y de confirmar detección | El clon limpio no contiene `ssh.install`, que el playbook actual requiere. El archivo local quedó fuera de Git tras la revisión estática. Definir un artefacto seguro/distribuible y comprobar el ciclo de alerta Zabbix. No ejecutar `ssh.install`. |
| BL-14 | Material preparado; evaluación pendiente | Rúbrica, canal de reporte y evidencia de decisión del participante. |
| BL-15 | Pendiente; cliente y servidor no están alineados | El servicio responde con el protocolo actualizado, pero `cliente.bin` rechaza esa respuesta. Corregir compatibilidad y luego guardar PCAP saneado. |
| BL-16 | Previamente probado | Se conserva el ensayo anterior de VMware. Para el clon KVM, documentar la integración y repetir la comprobación si se requiere acreditar ese entorno. |

Los cuatro casos asignados a Windows (BL-05B, BL-06A, BL-07A y BL-11A) se
marcan como verificados a partir de la confirmación del equipo del 14 de
diciembre de 2026. Las evidencias de cierre todavía deben incorporarse al
paquete documental. Para BL-04A, BL-04B y BL-08 se verificaron versiones, lo
cual no sustituye la evidencia completa del caso.

## Reglas de evaluación y recuperación

1. Leer el alcance, confirmar que se opera contra las IP y cuentas del
   inventario y registrar fecha, anfitrión y revisión del repositorio.
2. Usar exclusivamente datos ficticios y la red de laboratorio. La cámara y
   el AP se consideran un segmento físico separado que requiere autorización
   expresa antes de habilitar el adaptador puente.
3. Registrar el artefacto (versión y SHA-256), configuración relevante,
   solicitud/respuesta, logs y resultado. Eliminar secretos y datos personales
   de la evidencia.
4. Detener una prueba si afecta a servicios fuera del caso, produce una carga
   sostenida, cambia el estado de otra VM o sale del segmento previsto.
5. Para un servicio inestable, conservar logs y evidencia, detener la VM
   afectada ordenadamente y reconstruirla desde su caja/snapshot limpio según
   la guía. `make down <vm>` elimina el disco y los datos de esa VM, así que
   debe usarse solo cuando la destrucción y recreación sean intencionales.

## Documentos relacionados

- [README e instalación](../README.md)
- [Guía de despliegue del evaluador](guia-despliegue-evaluador.md)
- [Reglas de compromiso](reglas-de-compromiso.md)
- [Fichas técnicas y topología](fichas-tecnicas-vms.md)
- [Estado detallado por caso](estado-casos-vulnerables-migracion.md)
- [Catálogo técnico para participantes](catalogo-vulnerabilidades-pentester.md)
- [Zabbix en KVM](zabbix-kvm.md)
- [Servicios de Utilidades01](utilidades01-kvm.md)
- [Windows Server 2025 en KVM](windows2025-kvm.md)
