# Cyber Range Banco Litoral

Guía de requisitos, preparación y despliegue del rango en KVM/libvirt con
Vagrant, Ansible y Docker. Sigue las secciones en orden. Las máquinas del
laboratorio permanecen en redes privadas aisladas; las descargas se preparan
en el anfitrión antes del despliegue.

La descripción del diseño y los estados de evaluación está en
[`docs/documentacion-cyber-range.md`](docs/documentacion-cyber-range.md). Las
condiciones para las pruebas están en
[`docs/reglas-de-compromiso.md`](docs/reglas-de-compromiso.md).

## Requisitos del anfitrión

Se necesita un anfitrión Linux x86-64 con:

- CPU con virtualización habilitada, /dev/kvm y acceso a qemu:///system.
- KVM/QEMU, libvirt, virsh, Vagrant y el proveedor vagrant-libvirt.
- Docker Engine y Docker Compose v2. Se usan para preparar lotes de imágenes,
  paquetes y las herramientas locales de Vagrant.
- Ansible, Python 3, PyYAML, pywinrm, Make, Git y Git LFS.
- Las colecciones fijadas en configuracion/requirements.yml.
- Conectividad a Internet en el anfitrión durante la preparación de cajas,
  paquetes, imágenes y colecciones. Las VMs no necesitan Internet.
- Aproximadamente 9 GiB de RAM para las seis VMs encendidas y espacio para
  unos 124 GiB de disco virtual, más artefactos y datos.

Instala las colecciones Ansible:

~~~sh
ansible-galaxy collection install -r configuracion/requirements.yml
~~~

Instala el proveedor de libvirt para Vagrant si todavía no aparece en la
salida de vagrant plugin list:

~~~sh
vagrant plugin install vagrant-libvirt
~~~

El helper que Vagrant usa para crear las VMs Debian se prepara una vez con
Docker y necesita acceso a los repositorios Debian durante su construcción:

~~~sh
docker build -f aprovisionamiento/Dockerfile.vagrant \
  -t banco-litoral-herramientas:vagrant-libvirt-trixie .
~~~

Verifica KVM y Vagrant antes de continuar:

~~~sh
test -r /dev/kvm
virsh -c qemu:///system list --all
vagrant plugin list
~~~

## Redes e inventario

El inventario de configuracion/inventories/hosts.yml asigna estas direcciones:

| VM | IP | Segmento |
|---|---:|---|
| BSR-LINUX01 | 192.168.152.10/24 | Operación |
| BSR-WINDOWS01 | 192.168.152.20/24 | Operación |
| BSR-SECURITY01 | 192.168.152.30/24 | Operación |
| BSR-CAMERA01 | 192.168.152.40/24 | Operación |
| BSR-UTILIDADES01 | 192.168.153.10/24 | Utilidades |
| BSR-UTILIDADES02 | 192.168.153.11/24 | Utilidades |

Las redes libvirt son banco-litoral-operacion y banco-litoral-utilidades. No
tienen DHCP, DNS, NAT ni reenvío entre segmentos. Las VMs no deben tener rutas
por defecto. Como excepción acotada, Docker habilita el reenvío IPv4 dentro de
BSR-UTILIDADES02 para publicar el puerto privado de BL-12; la VM continúa sin
gateway ni salida del laboratorio.
Camera01 puede recibir un segundo adaptador en puente a un AP dedicado cuando
se habilite la prueba física.

`make preparar-redes` genera, define y activa estas dos redes aisladas. Es
idempotente: si una red ya existe, primero valida que conserve exactamente el
aislamiento esperado; se detiene si encuentra una definición distinta.
`make up` ejecuta este paso automáticamente. Para prepararlas manualmente:

~~~sh
make redes-xml
make preparar-redes
make redes
~~~

El usuario debe tener permiso para administrar libvirt del sistema. No se
redefinen redes existentes que no coincidan con los XML esperados.

## Comandos del proyecto

| Comando | Función |
|---|---|
| make validar | Valida inventario, sintaxis de Ansible y configuración de Compose; no crea ni modifica VMs. |
| vagrant validate | Valida la sintaxis de Vagrantfile. |
| make redes-xml | Genera los XML de las dos redes a partir del inventario. |
| make redes | Comprueba que las redes aisladas estén activas y coincidan con el inventario. |
| make preparar-redes | Define/activa las redes aisladas del proyecto; valida primero cualquier definición existente. `make up` lo ejecuta automáticamente. |
| make preflight | Comprueba el lote NFS y la presencia del TAR de Utilidades01; no verifica todos los insumos locales de las seis VMs. |
| make preflight-piloto | Verifica el manifiesto y los paquetes offline de Docker/Compose para Linux01. |
| make preflight-utilidades01 | Verifica el TAR y SHA-256 de las imágenes base de Utilidades01. |
| make preflight-camera | Comprueba que exista el archivo privado de cámara y que sus permisos sean 0600. |
| make up | Ejecuta preflight, levanta las seis VMs en orden y aplica automáticamente todas las configuraciones importadas por sus agregadores Ansible. Incluye Camera01. |
| make up VM | Levanta y aprovisiona solo una VM: linux01, windows01, security01, utilidades01, utilidades02 o camera01. También acepta bsr-linux01, etc. |
| make up-sin-camara | Levanta y aprovisiona Linux01, Windows01, Security01, Utilidades01 y Utilidades02. |
| make up-linux01, make up-windows01, make up-security01, make up-utilidades01, make up-utilidades02, make up-camera01 | Levanta y aprovisiona solo la VM indicada. |
| make stop | Detiene las seis VMs y conserva sus discos. |
| make down | Destruye las seis VMs y elimina todos sus discos. Es destructivo. |
| make down VM | Destruye solo la VM indicada y elimina su disco; admite los mismos nombres que make up VM. |
| make nfs-lote | Genera el lote offline de NFS en un anfitrión Debian conectado. |
| make lote-banksec, make lote-portal-banksec | Construye y guarda las imágenes Docker de BankSec desde las ruedas locales. |
| make lote-utilidades01 | Construye el TAR local de imágenes base de Utilidades01. |
| make lote-bl12 | Verifica y carga la base Python LFS y construye el TAR de BL-12 sin red. |

make up no descarga cajas, artefactos, paquetes ni secretos. Una vez preparados,
los agregadores configuracion/bsr-*.yml aplican automáticamente la configuración
de cada máquina. make up VM opera solo en ese nodo y presupone disponibles sus
dependencias.

## Preparación del clon y de los insumos

### 1. Clonar el repositorio y descargar Git LFS

~~~sh
git clone https://github.com/Realfignk/Cyber_Range_Banco_Litoral.git
cd Cyber_Range_Banco_Litoral
git lfs install
git lfs pull
git lfs status
~~~

Git LFS entrega las imágenes de Utilidades01, el lote NFS y el binario de
MediaMTX. Verifica sus manifiestos:

~~~sh
(cd artefactos/utilidades01-base && sha256sum --strict -c SHA256SUMS)
(cd artefactos/nfs-offline && sha256sum --strict -c SHA256SUMS)
(cd artefactos/mediamtx && sha256sum --strict -c SHA256SUMS)
~~~

Los materiales OSINT y el simulador local benigno de BL-13 están versionados
directamente en Git y tienen sus propios SHA256SUMS. El binario separado
`artefactos/registro-local/ssh.install` no está incluido: el playbook actual lo
espera para BL-13, así que un clon limpio necesita que el equipo proporcione un
artefacto aprobado para análisis estático antes de aplicar esa etapa. No se
ejecuta `ssh.install`.

### Caja local Debian 13

El proyecto usa una caja local que no se distribuye en Git. Descarga la imagen
Debian cloud amd64 y SHA512SUMS desde el
[directorio oficial de Debian](https://cloud.debian.org/images/cloud/trixie/latest/)
y guárdalos en artefactos/cajas/. En un anfitrión Debian 13 con qemu-img,
genisoimage, python3-yaml y ssh-keygen:

~~~sh
mkdir -p artefactos/paquetes-qemu
(cd artefactos/paquetes-qemu && apt-get download qemu-guest-agent)
sha256_agente=$(apt-cache show --no-all-versions qemu-guest-agent | awk '/^SHA256:/ {print $2; exit}')
python3 aprovisionamiento/preparar_caja_debian.py \
  artefactos/cajas/debian-13-genericcloud-amd64.qcow2 \
  artefactos/cajas/SHA512SUMS \
  --paquete-agente artefactos/paquetes-qemu/qemu-guest-agent_*.deb \
  --sha256-agente "$sha256_agente"
vagrant box add --name banco-litoral/debian13 --provider libvirt \
  artefactos/cajas/debian13-libvirt-amd64.box
vagrant box list
~~~

El script verifica hashes, crea la caja y genera la ISO cloud-init y la clave
SSH local. No subas la caja, ISO ni clave privada a Git.
La lista de Vagrant debe mostrar `banco-litoral/debian13 (libvirt, 0)`.
Los objetivos de Debian usan esa misma caja registrada en el `VAGRANT_HOME`
del anfitrión; el contenedor de herramientas comparte en solo lectura su
directorio `boxes`, aunque conserva separado el estado de cada VM.
Al levantar Security01, las VMs de Utilidades o Camera01, el wrapper copia su
ISO cloud-init a `$HOME/libvirt-images/` para que QEMU pueda leerla bajo la
política de AppArmor de libvirt. Puede cambiarse ese destino con
`BANCO_LIBVIRT_MEDIA_HOME`; el wrapper instala el medio con permisos de lectura
para libvirt.

### 3. Preparar Windows Server 2025

Se requiere una ISO licenciada de Windows Server 2025, medios VirtIO, la caja
Vagrant local llamada banco-litoral/windows2025-local y variables privadas
para WinRM/AD. Sigue [Windows Server 2025 en KVM](docs/windows2025-kvm.md)
para crear la caja, habilitar WinRM HTTPS y registrarla. Guarda certificados,
contraseñas y Vault fuera de Git, bajo artefactos/windows/.

Registra la caja local y confirma ambos nombres antes de levantar el rango:

~~~sh
vagrant box add --name banco-litoral/windows2025-local --provider libvirt \
  artefactos/windows/windows2025-libvirt-local.box
vagrant box list
~~~

La lista debe mostrar `banco-litoral/debian13` y
`banco-litoral/windows2025-local`, ambos para `libvirt`.

### 4. Preparar paquetes, imágenes y secretos locales

Las VMs están aisladas; los insumos que no están en Git se generan o descargan
en el anfitrión. Antes de `make up`, comprueba los siguientes archivos:

| Insumo local | Ubicación y preparación |
|---|---|
| Paquetes Docker/Compose para Debian aisladas | artefactos/docker-piloto/; se prepara desde un anfitrión Debian conectado. |
| Demonio cron para BL-11B | `artefactos/cron-offline/cron-debs.tar`, con SHA-256; se prepara en un anfitrión Debian 13 amd64 conectado y se distribuye con Git LFS. |
| Ruedas Python e imágenes para BankSec | artefactos/banksec/ y artefactos/banksec-portal/; sigue [BankSec base](#banksec-base-y-mariadb-sin-internet-en-el-clon) y [portal de evaluación](#portal-completo-de-evaluación-desde-la-fuente-versionada). |
| Certificados de BankSec y Utilidades01 | artefactos/banksec-tls/ y artefactos/utilidades01-tls/; son locales al clon. |
| Agentes Zabbix y paquetes del servidor | artefactos/zabbix-offline/; prepara el lote según [Zabbix en Security01](#zabbix-en-security01) y docs/zabbix-kvm.md. |
| Paquetes NFS para BL-06B | Incluidos en artefactos/nfs-offline/ mediante Git LFS; verifica SHA256SUMS. |
| Imágenes Docker BL-04A, BL-04B y BL-08 | Incluidas en artefactos/utilidades01-base/ mediante Git LFS; verifica SHA256SUMS. |
| MediaMTX de Camera01 | Incluido en artefactos/mediamtx/ mediante Git LFS; verifica SHA256SUMS. |
| Variables WinRM, AD, Zabbix y otros secretos | Archivos locales cifrados con Ansible Vault en artefactos/; nunca los agregues a Git. |
| Artefacto estático separado de BL-13 | `artefactos/registro-local/ssh.install` no se distribuye por Git; el playbook actual lo requiere. El equipo debe proporcionar una versión aprobada antes del aprovisionamiento de esa etapa. No ejecutar el archivo. |
| Credenciales y datos RTSP de la cámara | artefactos/camara/camara.yml, modo 0600; se prepara desde la plantilla configuracion/camara.local.yml.example y queda fuera de Git. |

El código fuente del portal que se construye está versionado en
`artefactos/banksec-portal/fuente/app/`. Las ruedas Python, las imágenes
generadas y otros insumos locales de `artefactos/banksec-portal/` no se
incluyen automáticamente en Git; consulta la sección de construcción del
portal para prepararlos en el anfitrión.

La imagen base `python:3.13-slim` para BL-12 se distribuye en
`artefactos/bl12-base/` con Git LFS. Para generar el lote inicial en un
anfitrión con Docker e Internet, ejecuta desde la raíz del repositorio:

```sh
docker pull --platform linux/amd64 python:3.13-slim
mkdir -p artefactos/bl12-base
docker save --platform linux/amd64 \
  --output artefactos/bl12-base/python-3.13-slim.tar python:3.13-slim
python3 aprovisionamiento/identificar_ids_imagen.py \
  artefactos/bl12-base/python-3.13-slim.tar python:3.13-slim \
  > artefactos/bl12-base/IMAGE-ID
(cd artefactos/bl12-base && sha256sum python-3.13-slim.tar IMAGE-ID > SHA256SUMS)
git lfs install
git add .gitattributes .gitignore README.md Makefile \
  artefactos/bl12-base/python-3.13-slim.tar \
  artefactos/bl12-base/IMAGE-ID artefactos/bl12-base/SHA256SUMS
git lfs ls-files
```

`IMAGE-ID` registra los digests de configuración y de manifiesto OCI del TAR
cuando ambos están disponibles. Docker puede mostrar cualquiera de ellos como
`IMAGE ID` según el almacén de imágenes del anfitrión.

Confirma que `git lfs ls-files` liste el TAR, revisa el manifiesto y crea el
commit para que el evaluador pueda descargar esta imagen base. Después,
`make up utilidades02` verifica y carga el TAR, construye BL-12 offline en el
anfitrión y transfiere la imagen final a la VM. El contenedor queda limitado a
128 MiB, 0.5 CPU y 16 procesos, y solo publica el puerto 8088 en la IP privada
de BSR-UTILIDADES02.

El preflight general solo revisa algunos lotes. Cada playbook comprueba los
insumos propios que necesita; prepara todos los requisitos de la VM antes de
iniciarla. Para regenerar lotes, consulta la guía de cada servicio: [Zabbix](docs/zabbix-kvm.md),
[Windows](docs/windows2025-kvm.md) y [despliegue por etapas](docs/guia-despliegue-evaluador.md).

### Crear los archivos privados que no se descargan con Git LFS

Los playbooks generan automáticamente las contraseñas de las cuentas de
prueba de BankSec, Zabbix y AD. No hay que crear esos archivos a mano. Sí hay
que preparar certificados, credenciales WinRM/AD y la configuración local de
cámara. Los siguientes comandos crean los directorios y certificados TLS de
BankSec y Utilidades01:

~~~sh
mkdir -p artefactos/banksec-tls artefactos/utilidades01-tls
python3 aprovisionamiento/preparar_tls_banksec.py
python3 aprovisionamiento/preparar_tls_banksec.py \
  --nodo bsr-utilidades01 --destino artefactos/utilidades01-tls
~~~

El preparador de Windows crea `artefactos/windows/bsr-windows01/winrm.vars.yml`,
la CA y los medios locales. Sigue [Windows Server 2025 en KVM](docs/windows2025-kvm.md).
Usa esos valores para crear un Vault local:

~~~sh
mkdir -p artefactos/windows/bsr-windows01
umask 077
openssl rand -base64 32 > artefactos/.vault_pass
ansible-vault create --vault-password-file artefactos/.vault_pass \
  artefactos/ansible.vault.yml
~~~

En el editor que abre Ansible Vault incluye `banco_winrm_usuario_inicial`,
`vault_ad_dsrm_password` y `vault_bl06a_password_mant`. Usa la cuenta local
inicial de Windows y contraseñas únicas para DSRM y `mant`. Los datos de
conexión WinRM (`ansible_user`, `ansible_password` y
`ansible_winrm_ca_trust_path`) permanecen en el archivo privado
`winrm.vars.yml` creado por el preparador; no los copies al Vault global.
Protege ambos archivos y la contraseña del Vault; quedan fuera de Git.

El objetivo `make up-windows01` prepara por QEMU Guest Agent la IP fija y el
listener HTTPS de WinRM, actualiza la ruta del certificado recién emitido en
los archivos privados y carga `winrm.vars.yml` automáticamente. Así, el primer
aprovisionamiento no requiere iniciar sesión en la consola de Windows. Para
pasar el Vault a todos los playbooks:

~~~sh
ANSIBLE_OPTS='--vault-password-file artefactos/.vault_pass -e @artefactos/ansible.vault.yml' \
  make up
~~~

Make usa las llaves privadas de cada Debian desde `artefactos/cajas*/` y el
usuario `debian` al ejecutar sus playbooks. Si una llave tiene otra ruta,
puedes cambiarla con `ANSIBLE_LINUX01_OPTS`, `ANSIBLE_SECURITY01_OPTS`,
`ANSIBLE_UTILIDADES01_OPTS`, `ANSIBLE_UTILIDADES02_OPTS` o
`ANSIBLE_CAMERA01_OPTS`. Para reintentar Windows después de promoverlo al
dominio, cambia `WINDOWS_ANSIBLE_OPTS` para cargar
`winrm-dominio.vars.yml` en lugar de `winrm.vars.yml`.

Después de promover Windows a controlador de dominio, configura
`artefactos/windows/bsr-windows01/winrm-dominio.vars.yml` con la credencial
del administrador de dominio. Créalo y edítalo localmente:

~~~sh
install -m 0600 /dev/null artefactos/windows/bsr-windows01/winrm-dominio.vars.yml
$EDITOR artefactos/windows/bsr-windows01/winrm-dominio.vars.yml
~~~

El contenido tiene esta forma, con la contraseña real del administrador:

~~~yaml
ansible_user: 'BANCOLITORAL\Administrator'
ansible_password: 'CONTRASENA_LOCAL_PRIVADA'
~~~

Linux01 lee ese archivo local para unir su cuenta de máquina al dominio. En
ejecuciones posteriores, cambia `banco_winrm_usuario_inicial` en el Vault a la
cuenta de dominio, ya que Windows ya no está en el estado inicial. En ese caso,
indica `WINDOWS_ANSIBLE_OPTS='-e @artefactos/windows/bsr-windows01/winrm-dominio.vars.yml'`
al repetir el objetivo; el preparador también actualiza la confianza TLS de ese
archivo.

El lote de Zabbix se genera en `artefactos/zabbix-offline/` según
[`docs/zabbix-kvm.md`](docs/zabbix-kvm.md); el lote NFS y sus hashes se
descargan con Git LFS. Si hay que regenerar NFS, prepara primero
`artefactos/zabbix-offline/security.status` desde Security01 y ejecuta
`sudo make nfs-lote` en Debian 13 amd64 conectado. La plantilla de cámara se
copia y completa como se describe en la sección siguiente.

#### Preparar el lote offline de cron para BL-11B

La caja Debian 13 mínima no incluye cron. Prepara este pequeño lote en un
anfitrión Debian 13 amd64 con acceso al repositorio de paquetes; el playbook
validará las sumas, instalará solo los `.deb` locales y habilitará cron antes
de registrar la tarea:

~~~sh
tmp=$(mktemp -d)
mkdir -p "$tmp/debs" artefactos/cron-offline
(cd "$tmp" && apt-get download cron cron-daemon-common sensible-utils)
mv "$tmp"/*.deb "$tmp/debs/"
(cd "$tmp" && sha256sum debs/*.deb > DEBS-SHA256SUMS)
tar -C "$tmp" -cf artefactos/cron-offline/cron-debs.tar debs DEBS-SHA256SUMS
(cd artefactos/cron-offline && sha256sum cron-debs.tar > SHA256SUMS)
rm -rf "$tmp"
git lfs install
git add .gitattributes .gitignore README.md Makefile \
  configuracion/maquinas/bsr-linux01.yml artefactos/cron-offline/cron-debs.tar \
  artefactos/cron-offline/SHA256SUMS
git lfs ls-files
~~~

Verifica que `git lfs ls-files` muestre `cron-debs.tar` y que
`sha256sum --strict -c artefactos/cron-offline/SHA256SUMS` pase. Si `apt-get
download` no puede resolver el mirror, repite la preparación cuando el anfitrión
recupere conectividad DNS; no conectes la VM del laboratorio a Internet.

### 5. Preparar MediaMTX y la configuración privada de cámara

El anfitrión necesita Internet para obtener el binario; Camera01 no. Si debes
actualizarlo, elige una versión concreta en
[MediaMTX Releases](https://github.com/bluenviron/mediamtx/releases), descarga
el archivo mediamtx_v<VERSION>_linux_amd64.tar.gz y reemplaza X.Y.Z:

~~~sh
VERSION=X.Y.Z
curl -fL \
  "https://github.com/bluenviron/mediamtx/releases/download/v$VERSION/mediamtx_v$VERSION_linux_amd64.tar.gz" \
  -o "/tmp/mediamtx_v$VERSION_linux_amd64.tar.gz"
tar -xzf "/tmp/mediamtx_v$VERSION_linux_amd64.tar.gz" -C /tmp mediamtx
install -m 0755 /tmp/mediamtx artefactos/mediamtx/mediamtx
(cd artefactos/mediamtx && sha256sum mediamtx > SHA256SUMS)
~~~

Prueba la URL RTSP completa con VLC o ffplay desde un equipo que alcance la
cámara. Copia la plantilla a artefactos/camara/camara.yml, registra IP,
usuario, contraseña, puerto y ruta exacta, actualiza mediamtx_sha256 con el
hash de MediaMTX y protege el archivo:

~~~sh
install -m 0600 configuracion/camara.local.yml.example artefactos/camara/camara.yml
$EDITOR artefactos/camara/camara.yml
chmod 0600 artefactos/camara/camara.yml
sha256sum artefactos/mediamtx/mediamtx
~~~

No publiques la URL RTSP completa ni el archivo local de cámara. Para el
puente al AP, identifica una interfaz del anfitrión conectada al AP. El puente
Wi-Fi puede requerir soporte de 4-address/WDS; si no funciona, usa Ethernet
dedicada o un adaptador Wi-Fi pasado directamente a la VM. make up también
puede ejecutarse sin la cámara con make up-sin-camara.

## Despliegue integral

### 1. Validar la preparación

Desde la raíz del clon, antes de crear las VMs:

~~~sh
make validar
vagrant validate
make preflight
make preflight-utilidades01
make preflight-piloto
make preflight-camera
~~~

Si aún no existen las redes, sigue los comandos de la sección Redes e
inventario para generarlas y activarlas. Después confirma que están listas:

~~~sh
make redes
virsh -c qemu:///system net-list --all
~~~

### 2. Levantar y configurar todo

Cuando estén registradas las cajas Vagrant y preparados los artefactos,
paquetes y secretos locales, ejecuta:

~~~sh
make up
~~~

El objetivo crea/inicia Windows01, Linux01, Security01, Utilidades01,
Utilidades02 y Camera01, en ese orden, y aplica automáticamente el agregador
Ansible completo de cada nodo. Incluye AD/DNS y usuario de prueba, Docker
offline, BankSec con el portal completo, Zabbix, OSINT, NFS, los servicios de
Utilidades, BL-12, BL-13 y MediaMTX. Las VMs no descargan paquetes ni imágenes
de Internet. BL-12 ya tiene contenedor, límites y unidad systemd definidos;
el smoke test de `/salud` y una solicitud `/work` respondió, pero falta
comprobar la degradación acotada y recuperación. BL-16 queda como previamente
probado; repetirlo sobre KVM requiere además que la cámara y el AP estén
disponibles y que la interfaz puente se haya configurado.

Consulta [`docs/documentacion-cyber-range.md`](docs/documentacion-cyber-range.md)
para la arquitectura, nodos, operación y resumen de estado de los 23 casos.
Los estados detallados y la evidencia que falta se mantienen en
[`docs/estado-casos-vulnerables-migracion.md`](docs/estado-casos-vulnerables-migracion.md).

Si una etapa falla, revisa primero el mensaje de Ansible/Vagrant y el insumo
local que señala; después puedes volver a ejecutar el mismo objetivo para que
Vagrant y Ansible completen o reapliquen la configuración.

### 3. Operar una sola VM

Para crear/iniciar y aprovisionar solo un nodo, usa uno de estos comandos:

~~~sh
make up linux01
make up windows01
make up security01
make up utilidades01
make up utilidades02
make up camera01
~~~

También se acepta el nombre completo, por ejemplo `make up bsr-linux01`. El
objetivo individual no inicia las demás VMs. Linux01 necesita que Windows01
ya tenga AD/DNS disponible. Para el segundo adaptador puente de Camera01,
indica la interfaz física del anfitrión:

~~~sh
BANCO_CAMERA_BRIDGE=eno1 make up camera01
~~~

Sustituye `eno1` por la interfaz adecuada. El puente Wi-Fi puede requerir
soporte 4-address/WDS; Ethernet dedicada o pasar un adaptador Wi-Fi directamente
a la VM puede ser necesario.

### 4. Detener o eliminar

`make stop` detiene las seis VMs y conserva sus discos. Para eliminar una VM y
su disco, especifica el nodo:

~~~sh
make down linux01
~~~

Para destruir todas las VMs y eliminar todos sus discos virtuales:

~~~sh
make down
~~~

`make down` no elimina el repositorio ni los artefactos locales, pero sí es una
operación destructiva sobre las VMs y sus discos. Conserva un respaldo antes
de usarlo si necesitas mantener el estado actual.

## Lote offline de Docker para el piloto

En Debian conectado, conserva el estado de paquetes requerido por el piloto
en artefactos/docker-piloto/dpkg-status. A continuación descarga paquetes e
imagen al anfitrión:

~~~sh
lote="$PWD/artefactos/docker-piloto"
mkdir -p "$lote/debs/partial"
apt-get --download-only --no-install-recommends \
  -o Debug::NoLocking=1 -o "Dir::State::status=$lote/dpkg-status" \
  -o "Dir::Cache::archives=$lote/debs" install docker.io docker-cli docker-compose
docker pull --platform linux/amd64 nginx:stable-alpine
docker save --output "$lote/nginx.tar" nginx:stable-alpine
config_imagen=$(tar -xOf "$lote/nginx.tar" manifest.json | \
  python3 -c 'import json,sys; print(json.load(sys.stdin)[0]["Config"])')
tar -xOf "$lote/nginx.tar" "$config_imagen" | sha256sum | \
  awk '{print "sha256:" $1}' > "$lote/nginx.id"
(cd "$lote" && sha256sum debs/*.deb nginx.tar nginx.id > SHA256SUMS)
~~~

Este lote se usa para los nodos Debian aislados. Los demás lotes Docker y
BankSec se preparan en el anfitrión como se describe en [BankSec base](#banksec-base-y-mariadb-sin-internet-en-el-clon)
y [portal completo](#portal-completo-de-evaluación-desde-la-fuente-versionada).

## BankSec base y MariaDB sin Internet en el clon

Preparar wheels e imágenes en el anfitrión con Docker e Internet:

~~~sh
mkdir -p artefactos/banksec/wheels
for imagen in python:3.13-slim mariadb:11.8 nginx:stable-alpine; do
  docker pull --platform linux/amd64 "$imagen"
done
docker run --rm --pull=never --user "$(id -u):$(id -g)" \
  --mount "type=bind,src=$PWD/contenedores/banksec/requirements.txt,dst=/requirements.txt,readonly" \
  --mount "type=bind,src=$PWD/artefactos/banksec/wheels,dst=/wheels" \
  python:3.13-slim python -m pip download --only-binary=:all: --dest /wheels -r /requirements.txt
make lote-banksec
~~~

El lote se importa sin descargar ni construir dentro de BSR-LINUX01. Los
certificados de laboratorio se generan localmente con
python3 aprovisionamiento/preparar_tls_banksec.py.

### Portal completo de evaluación desde la fuente versionada

Para crear el lote del portal desde
`artefactos/banksec-portal/fuente/app/`, descarga las imágenes base y las
ruedas correspondientes en el anfitrión. Los cambios hechos en esta carpeta
son los que entran en la imagen `banco-litoral/banksec-portal:1`:

~~~sh
lote="$PWD/artefactos/banksec-portal"
mkdir -p "$lote/wheels"
docker pull --platform linux/amd64 python:3.13-slim
docker pull --platform linux/amd64 mariadb:11.8
docker pull --platform linux/amd64 nginx:stable-alpine
docker run --rm --pull=never --user "$(id -u):$(id -g)" \
  --mount "type=bind,src=$PWD/contenedores/banksec/requirements-portal.txt,dst=/requirements.txt,readonly" \
  --mount "type=bind,src=$lote/wheels,dst=/wheels" \
  python:3.13-slim python -m pip download --only-binary=:all: --dest /wheels -r /requirements.txt
make lote-portal-banksec
~~~

## Zabbix en Security01

Prepara los paquetes Debian y el MSI de Zabbix Agent 2 en el anfitrión
siguiendo docs/zabbix-kvm.md. El servidor, los agentes y avisos locales se
despliegan con los agregadores de Security01, Linux01 y Windows01. Las variables
y credenciales de Zabbix se guardan en archivos locales protegidos con Vault.

## Windows Server 2025 en KVM

La caja Windows, WinRM HTTPS, AD y DNS requieren una ISO licenciada, VirtIO y
variables locales de WinRM/AD. Sigue docs/windows2025-kvm.md para preparar
y registrar la caja banco-litoral/windows2025-local antes de make up.

## Cámara y red física

Camera01 necesita el binario MediaMTX (entregado por Git LFS), la configuración
local privada, y un AP accesible por su segundo adaptador. El archivo
artefactos/camara/camara.yml no se versiona. Para levantar solo este nodo:
make up-camera01; para hacerlo con puente, define BANCO_CAMERA_BRIDGE con la
interfaz del anfitrión conectada al AP. No se debe añadir una ruta por
defecto ni salida general a Internet a la VM.
