# Guía reproducible para el evaluador

Esta guía reconstruye el cyber range Banco Litoral en KVM/libvirt desde un
clon del repositorio. Mantiene las redes privadas sin puerta de enlace ni
NAT y aplica las configuraciones vulnerables mediante Ansible. La cámara
física se deja como etapa final porque requiere que el hardware esté
encendido y conectado a una red que pueda alcanzar BSR-CAMERA01.

La arquitectura, las reglas, los nodos y el estado consolidado de los casos
están en [`documentacion-cyber-range.md`](documentacion-cyber-range.md) y
[`reglas-de-compromiso.md`](reglas-de-compromiso.md).

## Estado y límites de lo que se acredita

- El repositorio y sus playbooks son la fuente de configuración. `make up`
  ejecuta los seis objetivos individuales en orden; cada VM tiene un
  agregador Ansible dedicado en `configuracion/bsr-*.yml`. `make stop` conserva
  discos. `make down` destruye VMs y discos; `make down-<vm>` retira una sola.
  Antes del despliegue completo, ejecuta `git lfs pull` y verifica los hashes
  del lote NFS y de las imágenes de Utilidades01.
- El lote LFS `artefactos/utilidades01-base/imagenes.tar` contiene las
  imágenes revisadas que el equipo preparó para BL-04A, BL-04B y BL-08.
  `configuracion/utilidades01-base.yml` valida sus SHA-256 e IDs, las carga
  sin descargar nada y levanta Compose. La presencia del lote en Git no
  sustituye la comprobación de servicios en el clon recién desplegado.
- BL-15 usa `configuracion/maquinas/cliente.bin` como cliente oficial en
  BSR-UTILIDADES01 y el servidor Python administrado por systemd en
  BSR-UTILIDADES02. El despliegue actualizado dejó el servicio activo, pero el
  cliente oficial rechaza la respuesta. BL-15 permanece pendiente hasta
  resolver la compatibilidad y registrar el tráfico de prueba.
- BL-12 ya tiene un servicio intencionalmente sin límite de concurrencia,
  empaquetado en un contenedor con límites de recursos y systemd en
  BSR-UTILIDADES02. Falta desplegarlo desde un clon limpio y reunir evidencia
  funcional de degradación acotada y recuperación.
- BL-16 queda como previamente probado en el entorno anterior. La conexión
  física del AP/cámara al clon KVM y la revalidación de extremo a extremo deben
  registrarse si la entrega necesita acreditar específicamente KVM.

## Requisitos del anfitrión

Usa un anfitrión Linux x86-64 con virtualización KVM habilitada, acceso a
`/dev/kvm` y `qemu:///system`, libvirt, Vagrant con el proveedor
`vagrant-libvirt`, Git LFS, Docker, Make, Python 3, Ansible y las
colecciones Ansible del proyecto. Para los perfiles Debian se requiere la
imagen de herramientas `banco-litoral-herramientas:vagrant-libvirt-trixie`
o una instalación local equivalente de Vagrant/libvirt. Para Windows se
requieren además `ansible.windows`, `microsoft.ad`, la ISO Windows Server
2025 licenciada para el laboratorio y la ISO VirtIO.

Las versiones de colecciones están fijadas en
`configuracion/requirements.yml`. Si el anfitrión de control puede acceder
a Galaxy al prepararse, instálalas una vez con:

```sh
ansible-galaxy collection install -r configuracion/requirements.yml
```

En un anfitrión sin Internet, entrega esas colecciones en un bundle
verificado e instala las colecciones desde ese bundle en la ruta de
colecciones de Ansible. La imagen auxiliar para Vagrant Debian se construye desde
`aprovisionamiento/Dockerfile.vagrant`; el perfil Windows está documentado
en su propia guía.

Reserva memoria para los seis nodos a la vez: el inventario suma 9 GiB,
además del anfitrión y sus servicios. Los discos son dispersos, pero el
tamaño virtual previsto ronda 124 GiB (cinco Debian de 12 GiB y Windows de
64 GiB); deja espacio adicional para artefactos, bases de datos y evidencia.
El proyecto no necesita salida a Internet dentro de las VMs; el anfitrión
de preparación sí necesita obtener una vez los insumos que no estén en el
clon.

## Qué aporta Git y qué debe preparar el docente

Clona incluyendo Git LFS. El lote de Utilidades01 ocupa cientos de MiB y,
si se clona sin LFS, se recibe un archivo puntero en lugar del TAR.

```sh
git lfs install
git clone https://github.com/Realfignk/Cyber_Range_Banco_Litoral.git
cd Cyber_Range_Banco_Litoral
git lfs pull
git lfs status
make validar
```

Git contiene código, playbooks, Compose, inventario y `cliente.bin`. Los
insumos de ejecución se preparan localmente bajo `artefactos/`, que está
fuera de Git salvo los artefactos LFS seleccionados. **No copies todo
`artefactos/` a un repositorio público**: ahí pueden existir claves, CA,
credenciales, discos, cajas, logs y evidencia.

Antes de desplegar, prepara y verifica solo los lotes requeridos por las
etapas que se ejecutarán:

| Etapa | Material local necesario | Referencia del procedimiento |
|---|---|---|
| Debian/KVM | imagen Debian cloud amd64, `SHA512SUMS`, paquete `qemu-guest-agent`, caja local, ISOs cloud-init y claves por VM | [README](../README.md) |
| Docker offline | paquetes Debian y manifiesto SHA-256 para Docker/Compose | [README](../README.md), secciones de lotes offline |
| BankSec | wheels Python del portal, imágenes base de MariaDB/Nginx y TLS/CA del clon | [reconstrucción de BankSec](reconstruccion-kvm-docente.md) |
| Windows/AD | ISO Server 2025, ISO VirtIO, caja o disco local, certificado/CA WinRM y contraseñas en Vault | [Windows Server 2025](windows2025-kvm.md) |
| Zabbix | paquetes Linux offline, MSI Agent 2, manifiestos y credenciales locales | [Zabbix](zabbix-kvm.md) |
| OSINT | cuatro materiales ficticios ya versionados en `artefactos/osint/`; manifiesto `SHA256SUMS` | [checklist de documentación](checklist-documentacion-proyecto.md) |
| BL-12 | base `python:3.13-slim` en `artefactos/bl12-base/` mediante Git LFS; el objetivo `make lote-bl12` genera la imagen de servicio local | Este documento, sección BL-12 |
| BL-13/QA sintética | `simulador`, `simulador.c`, `registro-senuelo.log` y `SHA256SUMS` en `artefactos/registro-local/` | [Zabbix](zabbix-kvm.md) |
| BL-04A/B y BL-08 | `imagenes.tar`, `imagenes.json`, `SHA256SUMS` en `artefactos/utilidades01-base/` | Lote LFS del repositorio; validar antes de usar |
| BL-15 | cliente oficial versionado en `configuracion/maquinas/cliente.bin` (ELF x86-64 estático); no requiere paquetes de ejecución aparte | Esta guía, etapa de Utilidades |
| BL-16 | binario MediaMTX, su hash y `artefactos/camara/camara.yml` local con IP, usuario, contraseña y ruta RTSP | Etapa final de cámara |

Genera contraseñas y claves nuevas para cada instancia docente; guárdalas
fuera de Git y cifra variables sensibles con Ansible Vault. No reutilices
claves privadas de VMware ni contraseñas reales.

## Direcciones y segmentos

| VM | IPv4 | Segmento | Servicios previstos |
|---|---:|---|---|
| BSR-LINUX01 | `192.168.152.10/24` | Operación | BankSec, MariaDB en redes Docker, SSH, agente Zabbix |
| BSR-WINDOWS01 | `192.168.152.20/24` | Operación | AD DS, DNS, WinRM HTTPS, agente Zabbix |
| BSR-SECURITY01 | `192.168.152.30/24` | Operación | Zabbix, Apache para OSINT, NFS de BL-06B |
| BSR-CAMERA01 | `192.168.152.40/24` | Operación | MediaMTX/HLS; el segundo adaptador al AP de cámara está pendiente |
| BSR-UTILIDADES01 | `192.168.153.10/24` | Utilidades | contenedores BL-04A/B y BL-08, cliente BL-15 |
| BSR-UTILIDADES02 | `192.168.153.11/24` | Utilidades | servidor BL-15, BL-09, BL-10, BL-12 y BL-13 |

Las redes libvirt actuales son `banco-litoral-operacion`
(`192.168.152.0/24`) y `banco-litoral-utilidades` (`192.168.153.0/24`). No
tienen DHCP, gateway, DNS ni NAT. Las Debian no deben tener rutas por defecto
IPv4 o IPv6. El controlador Ansible usa la primera IP de cada subred desde el
anfitrión. BL-16 agregará a Camera01 un segundo adaptador hacia un AP
dedicado; este adaptador no debe dar salida general ni crear una ruta por
defecto.

## Procedimiento de despliegue

### 1. Validar el clon y preparar redes

```sh
make validar
vagrant validate
make redes-xml
```

Si las redes aún no existen en libvirt, defínelas e inícialas. Si ya están
definidas, comprueba `virsh net-info` antes de volver a definirlas.

```sh
virsh -c qemu:///system net-define artefactos/redes/operacion.xml
virsh -c qemu:///system net-define artefactos/redes/utilidades.xml
virsh -c qemu:///system net-start banco-litoral-operacion
virsh -c qemu:///system net-start banco-litoral-utilidades
make redes
```

Confirma la subred y el modo aislado con `virsh -c qemu:///system net-dumpxml
banco-litoral-operacion` y `... net-dumpxml banco-litoral-utilidades`.
No continúes si aparece reenvío, NAT o una red distinta a la del inventario.

### 2. Desplegar las seis VMs

Antes del primer `make up`, prepara la caja Debian y los insumos del evaluador
según el README y [la guía de Windows](windows2025-kvm.md). Deben existir las
dos redes aisladas de libvirt y los lotes offline que exigen los playbooks.
El preflight incluye el TAR NFS y las imágenes de Utilidades01; otros archivos
locales (caja, Vault, certificados, ruedas y paquetes) se validan en sus
playbooks.

```sh
make preflight
make preflight-utilidades01
# Rango sin BL-16 mientras se preparan MediaMTX y las credenciales de cámara
make up-sin-camara
# Rango completo, incluida Camera01
make up
```

El rango suma 9 GiB de RAM. `make up-sin-camara` inicia en serie Windows,
Linux, Security, Utilidades01 y Utilidades02. `make up` añade Camera01 al
final; verifica que el anfitrión tenga memoria
para mantener encendidas las VMs previas mientras crea las siguientes. Cada
objetivo individual, como `make up-security01`, inicia y aprovisiona solo ese
nodo. Para Camera01, `BANCO_CAMERA_BRIDGE=<dispositivo>` añade el segundo
adaptador físico sin configurar su IP dentro del invitado.

```sh
make up-linux01
make up-windows01
make up-security01
make up-utilidades01
make up-utilidades02
make up-camera01

# Detener y conservar discos
make stop
# Destruir las VMs y sus discos
make down
# O retirar un nodo
make down-utilidades02
```

Si se cambió una VM o un caso deja de funcionar, `make up-<vm>` vuelve a
aplicar Ansible sin restaurar snapshots ni borrar volúmenes. Para restaurar
una VM se selecciona su snapshot explícitamente en libvirt. `make down` es destructivo: elimina las VMs y sus discos; conserva las
redes y los artefactos locales. Los snapshots asociados a una VM podrían
perderse al destruirla; conserva una copia si quieres restaurarlos después.

### 3. Crear BSR-WINDOWS01 y preparar AD/DNS

Sigue [Windows Server 2025 en KVM](windows2025-kvm.md): prepara el disco y
el dominio con la ISO del docente y VirtIO, habilita WinRM HTTPS y ejecuta
`configuracion/verificar-winrm.yml`. Después aplica AD/DNS con las variables
cifradas que exige `configuracion/ad-dns.yml`. Comprueba el reinicio, WinRM
y el registro SRV LDAP desde BSR-LINUX01 antes de unir Linux al dominio.

### 4. Aplicar la base Linux y BankSec

Usa las huellas SSH comprobadas y `debian` para las Debian. Primero aplica
`configuracion/site.yml` a los Linux y valida WinRM de Windows. Instala
Docker en los cuatro nodos secundarios con el helper anterior; para
BSR-LINUX01 usa el lote del piloto y
`configuracion/piloto-docker.yml`. Después construye el portal en el
controlador a partir del código versionado y wheels offline, y despliega
BankSec/MariaDB siguiendo la sección [Portal completo de evaluación](../README.md#portal-completo-de-evaluación-desde-la-fuente-versionada).
No cambies el volumen de MariaDB para resolver un 502: primero verifica el
estado de los servicios y la resolución del nombre `db` en Compose.

Une solo BSR-LINUX01 al dominio con `configuracion/ad-linux.yml` y la cuenta
de prueba creada por `configuracion/ad-usuario-prueba.yml`. Conserva el
acceso local por clave mientras validas el acceso de dominio.

### 5. Aprovisionar Security01, Zabbix y OSINT

Aplica en este orden:

```sh
ansible-playbook -i configuracion/inventories/hosts.yml configuracion/zabbix-agentes.yml --limit bsr-linux01 -u debian --private-key artefactos/cajas/piloto_ed25519
ansible-playbook -i configuracion/inventories/hosts.yml configuracion/zabbix-agentes.yml --limit bsr-windows01 -e @artefactos/windows/bsr-windows01/winrm-dominio.vars.yml
ansible-playbook -i configuracion/inventories/hosts.yml configuracion/zabbix-servidor.yml -u debian --private-key artefactos/cajas-seguridad/piloto_ed25519
ansible-playbook -i configuracion/inventories/hosts.yml configuracion/zabbix-avisos.yml -u debian --private-key artefactos/cajas-seguridad/piloto_ed25519
ansible-playbook -i configuracion/inventories/hosts.yml configuracion/osint.yml -u debian --private-key artefactos/cajas-seguridad/piloto_ed25519
```

Sigue [Zabbix en KVM](zabbix-kvm.md) para preparar los paquetes y variables.
Al finalizar, exige métricas recientes para Linux y Windows, aviso de
apertura y recuperación en el receptor local, HTTP 200 y hashes correctos
de los cuatro materiales OSINT.

### 6. Aplicar los casos de las VMs de Utilidades

Primero instala Docker/Compose en Utilidades01 y Utilidades02. Comprueba
`artefactos/utilidades01-base/SHA256SUMS`, luego despliega el TAR revisado:

```sh
git lfs pull
(cd artefactos/utilidades01-base && sha256sum --strict -c SHA256SUMS)
ansible-playbook -i configuracion/inventories/hosts.yml configuracion/utilidades01-base.yml \
  --limit bsr-utilidades01 -u debian --private-key artefactos/cajas-utilidades01/piloto_ed25519
```

Registra `docker image inspect`, `docker compose ps` y las comprobaciones
de cada puerto/servicio para demostrar que las imágenes LFS realmente
quedaron desplegadas. Para BL-15, aplica el playbook a ambos extremos:

```sh
ansible-playbook -i configuracion/inventories/hosts.yml configuracion/utilidades.yml \
  --limit bsr-utilidades01 -u debian --private-key artefactos/cajas-utilidades01/piloto_ed25519
ansible-playbook -i configuracion/inventories/hosts.yml configuracion/utilidades.yml \
  --limit bsr-utilidades02 -u debian --private-key artefactos/cajas-utilidades02/piloto_ed25519
```

El servidor queda habilitado por systemd en Utilidades02. El cliente
`consulta-referencias` ejecuta el binario oficial `cliente.bin` en
Utilidades01 y recibe las direcciones `192.168.153.10` y `.11` del
inventario. Ejecuta la consulta y guarda su salida y los estados de systemd
como evidencia.

Aplica después las configuraciones por máquina una VM a la vez y con su
clave/credencial. Security01 requiere el lote NFS de ocho paquetes, que se
instala desde el disco local sin consultar APT. Windows requiere las variables
WinRM del clon.

```sh
ansible-playbook -i configuracion/inventories/hosts.yml configuracion/configurar-maquinas.yml \
  --limit bsr-linux01 -u debian --private-key artefactos/cajas/piloto_ed25519
ansible-playbook -i configuracion/inventories/hosts.yml configuracion/configurar-maquinas.yml \
  --limit bsr-utilidades02 -u debian --private-key artefactos/cajas-utilidades02/piloto_ed25519
ansible-playbook -i configuracion/inventories/hosts.yml configuracion/configurar-maquinas.yml \
  --limit bsr-windows01 -e @artefactos/windows/bsr-windows01/winrm-dominio.vars.yml
```

Este playbook instala configuraciones deliberadamente vulnerables del
ejercicio. Ejecútalo únicamente sobre el clon aislado y después de guardar
un snapshot limpio. BL-06A usa un secreto local de Vault y se aplica con el
playbook independiente `configuracion/bl06a-clave-compartida.yml`. BL-06B
requiere el lote NFS offline. Si falta cualquier insumo, limita el
despliegue a las máquinas preparadas y registra el caso como pendiente.

Para BL-13 y la comprobación defensiva actual de BL-12, verifica el bundle
versionado `artefactos/registro-local/` y despliega el simulador, luego ejecuta la QA
desde Security01:

```sh
ansible-playbook -i configuracion/inventories/hosts.yml configuracion/registro-local.yml \
  --limit bsr-utilidades02 -u debian --private-key artefactos/cajas-utilidades02/piloto_ed25519
ansible-playbook -i configuracion/inventories/hosts.yml configuracion/qa-bl12-bl13.yml \
  --limit bsr-security01 -u debian --private-key artefactos/cajas-seguridad/piloto_ed25519
```

Sigue la sección correspondiente de [Zabbix en KVM](zabbix-kvm.md) para
los detalles de las alertas y las sumas. No registres la prueba defensiva
como evidencia de que BL-12 ya es vulnerable.

### 7. BL-16, etapa final

El playbook `configuracion/camara.yml` instala MediaMTX en BSR-CAMERA01,
verifica el hash del binario y crea la unidad systemd. Requiere fijar
`mediamtx_sha256` y preparar el archivo local `artefactos/camara/camara.yml`
con la IP, usuario, contraseña, puerto y ruta RTSP de la cámara. La copia
real no se versiona. Para ver vídeo, la cámara debe estar encendida y
alcanzable desde BSR-CAMERA01. La topología acordada agrega un segundo
adaptador en puente hacia un AP dedicado al laboratorio, con la cámara en
el mismo AP. Ese AP debe permitir comunicación entre los dos clientes y no
dar ruta por defecto a Camera01.

Comprueba primero el adaptador físico del anfitrión. Libvirt advierte que
una interfaz Wi-Fi en modo estación normalmente no puede conectarse a un
puente Linux; el puente transparente requiere soporte compatible de
4-address/WDS en el adaptador y en el AP. Si no se cumple, usa Ethernet
dedicada hacia el AP/switch o pasa un adaptador Wi-Fi compatible directamente
a Camera01. Referencias: [redes de libvirt](https://wiki.libvirt.org/Networking)
y [4-address/WDS de Linux Wireless](https://wireless.docs.kernel.org/en/latest/en/users/documentation/iw.html).

Copia y protege el archivo de ejemplo; completa sus valores con la dirección
y credenciales de la cámara. Conserva `camara_habilitada: false` si solo vas a
preparar MediaMTX; el hash del binario sigue siendo obligatorio. El preflight
exige que el archivo exista y tenga permisos `0600`:

```sh
mkdir -p artefactos/camara
install -m 0600 configuracion/camara.local.yml.example artefactos/camara/camara.yml
$EDITOR artefactos/camara/camara.yml
chmod 0600 artefactos/camara/camara.yml
```

`camara_rtsp_path` debe ser exactamente la parte que sigue a IP y puerto en la
URL RTSP que ya funciona en el reproductor. Por ejemplo, si esa URL termina
en `:554/live/ch00_0`, el valor es `/live/ch00_0`. No encontré esa ruta RTSP
en los archivos versionados, así que hay que copiarla del URL que ya probaron.
El playbook arma `rtsp://usuario:contraseña@IP:puerto/ruta` y codifica los
caracteres especiales de usuario y contraseña para que no rompan la URL.

Después de preparar la VM Camera01, ejecuta:

```sh
make up-camera01
# Si el archivo local tiene otro nombre o ruta:
make up-camera01 CAMARA_CONFIG=/ruta/privada/camara.yml
```

Una vez instalado, systemd tiene `enabled: true` y vuelve a iniciar MediaMTX
cuando BSR-CAMERA01 arranca. `make up-camera01` inicia solo Camera01 y aplica este playbook. Si se define
`BANCO_CAMERA_BRIDGE` con el dispositivo del anfitrión conectado al AP, Vagrant
añade un segundo adaptador sin configurarlo dentro del invitado. La dirección
IP de ese segmento debe definirse cuando se conozca el AP; no debe agregar una
ruta por defecto. Repite el playbook solo si cambian el binario o la configuración.

La plantilla Nginx/HTTPS publica `/camara/` con subsolicitud al endpoint de
autorización de BankSec y proxy a `192.168.152.40:8888`. No copies
contraseñas de la cámara dentro del repositorio: la copia local de
`camara.yml` se mantiene fuera de Git y con permisos `0600`. La ruta está integrada en configuración, pero aún requiere validar la
sintaxis y una reproducción real desde el clon. La prueba de cierre debe
comprobar `/camara/`, la lista HLS y un segmento con sesión de empleado
(permitido) y cliente/anónimo (denegados). No se debe marcar como resuelto
solo porque MediaMTX esté activo.

## BL-12: contenedor funcional y evidencia pendiente

`make up utilidades02` usa `make lote-bl12` para cargar la imagen base
verificada `python:3.13-slim`, construir `banco-litoral/bl12:1` sin red en el
anfitrión y guardar el TAR que Ansible transfiere a BSR-UTILIDADES02. El
agregador de esa VM aplica `configuracion/bl12.yml`, que instala Compose y la
unidad `banco-litoral-bl12.service`. El contenedor publica TCP 8088 solamente
en `192.168.153.11`, usa una bridge Docker sin masquerade y tiene límites de
128 MiB, 0.5 CPU y 16 procesos. El reenvío IPv4 del motor Docker se habilita
solo en Utilidades02 para publicar ese puerto; la VM sigue sin ruta por defecto.

El servicio ofrece `/salud` y `/work`. El segundo reserva memoria por solicitud
y crea un hilo por conexión sin límite de concurrencia en la aplicación. Los
límites del contenedor protegen la VM y el resto del rango; no eliminan la
debilidad que evalúa BL-12.

La implementación está en el repositorio, pero el caso solo se acredita al
registrar la prueba controlada en el clon: estado inicial, degradación o
reinicio del contenedor dentro de sus límites, recuperación del endpoint y
estado de los otros servicios. No se deben usar datos reales ni una carga
abierta o sin límite. La QA sintética en Security01 sigue siendo una prueba
defensiva aparte y no sustituye la evidencia funcional de este servicio.

## Verificación y recuperación

Después de cada fase guarda la salida de Ansible, fecha UTC, hashes de los
insumos y estado de las VMs. Comprueba redes y dominios con:

```sh
make redes
virsh -c qemu:///system list --all
virsh -c qemu:///system domiflist banco-litoral-iac-bsr-linux01
```

Para una falla, primero consulta el estado y los logs; no ejecutes `vagrant
destroy`, `docker compose down -v` ni borres discos/volúmenes como primera
respuesta.

| Síntoma | Comprobación inicial | Recuperación segura |
|---|---|---|
| `make up` informa que falta la ISO | comprobar `artefactos/cajas/piloto-cidata-agente.iso` y la caja Debian registrada | regenerar ISO siguiendo el README; no volver a bajar/recrear el disco si ya arranca |
| Vagrant indica nombre de dominio ocupado | comprobar `virsh list --all`, perfil y `VAGRANT_DOTFILE_PATH` | usar el mismo estado Vagrant que creó el dominio; no borrar el dominio a mano |
| Ansible no conecta por SSH/WinRM | comparar IP/MAC/red con inventario, revisar agente QEMU, hora y `known_hosts` | corregir insumo/credencial en Vault; mantener el disco y volver a ejecutar el playbook limitado |
| IP del puente Docker falta o `/health` devuelve 502 | `docker compose ps`, `docker network inspect`, logs de `app`, `nginx` y MariaDB | confirmar IP/puente actual, salud de DB y redes; reiniciar solo servicio/red requerida y repetir health; preservar el volumen MariaDB |
| El TAR no se valida o falta una imagen | confirmar `git lfs pull`, `git lfs status`, `sha256sum -c SHA256SUMS` y `imagenes.json` | recuperar el objeto LFS correcto o regenerar TAR/manifiesto desde las imágenes conocidas; no usar etiquetas de una revisión distinta |
| Zabbix no recibe métricas | validar agente, firewall de Windows, hora, IP de Security01 y dos muestras nuevas | arreglar agente/colección offline y volver a correr `zabbix-agentes.yml`; conservar DB de Zabbix |
| Servicio NFS no se instala | falta el lote `artefactos/nfs-offline/nfs-debs.tar`, falla su hash o la VM no coincide con Debian 13 amd64 | ejecutar `git lfs pull`, comprobar `sha256sum --strict -c SHA256SUMS` dentro del directorio del lote y volver a aplicar el playbook offline; si Security01 cambió de paquetes, regenerar el lote con `sudo make nfs-lote` |
| Cámara sin señal | revisar la IP/ruta del archivo local `artefactos/camara/camara.yml`, la segunda interfaz, conectividad al AP y logs de MediaMTX | corregir IP/credenciales/ruta RTSP o el enlace al AP; no modificar la red aislada general para obtener Internet |

Si una VM queda inconsistente, apágala ordenadamente y restaura su snapshot
limpio o crea otro disco/instancia desde la caja. Conserva el disco dañado
y los logs como evidencia hasta confirmar que la reconstrucción está
operativa. Para BankSec, las bases de datos viven en un volumen Docker:
respáldalo antes de recrear servicios y nunca lo elimines con `-v` si se
quieren conservar datos.

## Pendientes para declarar la entrega reproducible

- Ejecutar la guía desde un clon limpio y guardar un log único por etapa.
- Incorporar a la evidencia las versiones ya comprobadas por el equipo para
  BL-04A, BL-04B y BL-08, junto con digest y resultado de la comprobación del
  caso.
- Cerrar BL-12 con el caso funcional aislado y su evidencia, o documentar
  formalmente que se entrega solo el control sintético.
- BL-16 fue previamente probado; documentar por separado cualquier repetición
  de la integración física en KVM.
- Resolver la incompatibilidad entre el protocolo del servidor BL-15 y el
  cliente oficial antes de capturar la evidencia final.
- Completar el paquete de insumos offline para Windows, Zabbix, AD, NFS,
  TLS, OSINT y BankSec y añadir manifiestos/hashes.
- Hacer una restauración final desde snapshot/caja siguiendo estas
  instrucciones antes de entregar al docente.
