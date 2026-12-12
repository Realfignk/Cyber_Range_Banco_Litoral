# Banco Litoral como código

Primera etapa de la entrega. Replica los seis nodos del inventario, la
separación en dos segmentos y la memoria de referencia. Sigue la estructura
de RAÍZ con aprovisionamiento, configuración y contenedores separados.

| Capa | Archivo |
|---|---|
| Inventario compartido por Vagrant y Ansible | `configuracion/inventories/hosts.yml` |
| Creación de VMs VMware | `Vagrantfile` |
| Base Debian y comprobación de WinRM | `configuracion/site.yml` |
| Validación previa de redes privadas | `aprovisionamiento/validar_redes.py` |
| Piloto Docker con respuesta fija en `/health` | `contenedores/piloto/compose.yaml` |

## Redes del clon

| Segmento | Referencia actual | Clon propuesto |
|---|---|---|
| Operación | vmnet8, 192.168.20.0/24 | vmnet16, 192.168.152.0/24 |
| Utilidades | vmnet9, 192.168.151.0/24 | vmnet17, 192.168.153.0/24 |

Los números finales de cada IP se conservan. El clon usa subredes distintas
para evitar colisiones con los originales. El inventario es el lugar para
ajustar los valores si el anfitrión receptor usa esas subredes.
Los seis nodos suman 9 GiB de RAM asignada. El piloto arranca uno por defecto.

Prepara ambos vmnet como redes solo-anfitrión, sin NAT. Antes de aprovisionar,
comprueba en la primera VM que el proveedor dejó un único adaptador, que no
hay rutas por defecto IPv4 ni IPv6 y que la VM alcanza solo los destinos
autorizados del laboratorio. La validación de archivos no sustituye esa
comprobación. La cámara física requiere su propio ensayo y conexión local.

## Primer arranque, cuando se autorice

1. Tener instalado Vagrant, el proveedor `vmware_desktop` y VMware Utility.
   Registrar cajas locales limpias `banco-litoral/debian13` y
   `banco-litoral/windows2025` para ese proveedor. Elegir medios de Windows
   autorizados. Preparar SSH con claves propias en Debian y WinRM HTTPS con
   certificado válido para la IP de inventario en Windows.
2. Ejecutar `make validar` y `vagrant validate` para comprobar los archivos.
   `make redes` revisa la configuración VMware en Linux.
3. Ejecutar `make up NODO=bsr-linux01` para arrancar una sola Debian de
   referencia. Vagrant administra el ciclo de vida. En este primer piloto,
   asignar la IPv4 del inventario en la consola de VMware sin puerta de enlace.
4. Verificar el aislamiento y la huella SSH de la VM. Ejecutar Ansible con
   el inventario del clon, el usuario y la llave propios de la caja, y el
   límite `--limit bsr-linux01`. Para Windows, proporcionar las credenciales
   por Ansible Vault en un archivo local excluido de Git.
5. Si Docker y la imagen local `nginx:stable-alpine` están disponibles, ejecutar
   `docker compose up -d` desde `contenedores/piloto/` en la VM de prueba.
   `curl -fsS http://127.0.0.1:18080/health` comprueba la respuesta fija.

## Plan de automatización

| Etapa | Qué se incorporará | Cómo se acepta |
|---|---|---|
| 1. Cajas y redes | Cajas limpias Debian 13 y Windows Server 2025 para VMware. Vagrant administra las seis VMs y asigna los segmentos. | Arrancar primero una Debian. Confirmar el adaptador, el aislamiento y el acceso por SSH. Añadir Windows y validar WinRM HTTPS. |
| 2. Identidad y datos | Ansible configura AD y DNS en Windows, cuentas ficticias, identidad de los nodos y certificados de laboratorio. | Consultar DNS desde Linux y comprobar una sesión de prueba autorizada. |
| 3. Servicios base | Ansible prepara Docker y Compose. BankSec se construye desde el Dockerfile de la línea base aprobada, y MariaDB parte de datos ficticios. Añadir Zabbix y publicar OSINT y el correo simulado. | Cotejar la revisión y ejecutar las pruebas de HTTPS, login, auditoría, métricas y OSINT. |
| 4. Cámara y Utilidades | Generar la configuración de MediaMTX y obtener sus credenciales desde Vault. Configurar BL-15 con cliente en Utilidades01 y servidor systemd en Utilidades02, ambos con datos ficticios y en el segmento privado. | Verificar HLS y permisos en BankSec. Documentar la reproducción una vez conectada la cámara. Cotejar el intercambio de BL-15 en su segmento. |
| 5. Entrega reproducible | Publicar el código y un manifiesto versionado. Preparar cajas, imágenes base, paquetes y colecciones de Ansible para una instalación sin Internet en las VMs. | Desde un clon nuevo, levantar, verificar, repetir Ansible y retirar solo las instancias de prueba. Validar cada hipervisor antes de ofrecerlo al docente. |

El `make up` actual arranca el piloto de VMware. La integración automática
de Vagrant, Ansible y Compose, y la retirada controlada quedan por implementar.

BL-12 se documenta como un ensayo Python bajo demanda que se consulta por
loopback. BL-13 puede reutilizarse como un artefacto opcional una vez
identificada su revisión y comprobado que trabaja con datos ficticios en un
entorno sin salida de red. El expediente privado conserva la evidencia y
la restauración de los casos intencionales.

Git contiene código, plantillas y parámetros de ejemplo. Las credenciales,
cajas y artefactos se gestionan fuera del repositorio. Cada artefacto de
entrega se identifica por versión, proveedor o arquitectura, y SHA-256.
