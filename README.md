# Banco Litoral como código

Esta primera versión reúne la infraestructura base de Banco Litoral para
KVM/libvirt, con Vagrant, Ansible y Docker Compose. El inventario define seis
nodos en dos segmentos privados. BL-16 tendrá un segundo adaptador de
Camera01 en puente hacia un AP dedicado, separado de esos segmentos.

`make up` arranca y aprovisiona las seis VMs; los
objetivos `make up-linux01`, `make up-windows01`, `make up-security01`,
`make up-utilidades01`, `make up-utilidades02` y `make up-camera01` permiten
iniciar y aprovisionar una VM individual. `make stop` detiene el rango sin
borrar discos; `make down` destruye las seis VMs y sus discos. También hay
objetivos `make down-<vm>` para retirar una sola VM. La automatización y el
lote offline de NFS están preparados. Un clon necesita además los objetos
Git LFS y los insumos locales que no se publican, como cajas, medios,
credenciales, certificados y paquetes offline; consulta la guía del evaluador.

## Estado de la entrega

- **Verificado en KVM.** BSR-LINUX01 con el portal BankSec y MariaDB,
  BSR-WINDOWS01 con Active Directory y DNS, y reconstrucción de una instancia
  independiente del portal con disco y volumen propios.
- **Monitoreo verificado en KVM.** Zabbix en BSR-SECURITY01 recibe
  `agent.ping` y `system.uptime` de BSR-LINUX01 y BSR-WINDOWS01. El receptor
  local de Security01 registró los avisos de apertura y recuperación.
- **Acceso de dominio verificado en KVM.** BSR-LINUX01 está unido a
  `ad.bancolitoral.lab`. Se comprobaron dos sesiones SSH nuevas, una con
  la clave de `debian` y otra con la contraseña de `usuario.prueba`.
- **OSINT verificado en KVM.** El panel de Security01 enlaza cuatro archivos
  comprobados por HTTP y SHA-256 desde el anfitrión y BSR-LINUX01.
- **Imágenes de Utilidades01 disponibles.** El lote LFS
  `artefactos/utilidades01-base/imagenes.tar` contiene las imágenes preparadas
  por el equipo para BL-04A, BL-04B y BL-08. El playbook verifica hashes e IDs,
  y las importa sin Internet. Queda pendiente acreditar su despliegue y
  funcionamiento en un clon KVM limpio.
- **BL-15.** La automatización instala el cliente oficial `cliente.bin` en
  Utilidades01 y el servidor Python con systemd en Utilidades02. La prueba
  funcional ya se hizo en VMware; falta volver a capturarla en KVM desde un
  clon limpio.
- **Pendiente en KVM.** BL-12 solo tiene una prueba defensiva sintética, no un
  caso CWE-770 funcional. BL-16 requiere integrar y verificar la conectividad
  de la cámara física y la ruta HLS/autorización desde BankSec.
- **Estado de las VMs principales al 13 de diciembre de 2026.** Los seis
  dominios están definidos en libvirt; solo BSR-LINUX01 está encendida ahora.
  Los demás nodos están apagados y conservan sus discos.
- Las guías detallan los lotes offline necesarios. Las cajas, imágenes de
  sistemas, credenciales y evidencia se conservan fuera del repositorio; el
  TAR de Utilidades01 y el lote offline de NFS son las excepciones de artefactos
  distribuidas con Git LFS.

## Preparar una descarga nueva

### Política offline del laboratorio

Las VMs del rango no se conectan a Internet ni reciben un adaptador NAT
temporal. El acceso a Internet se usa únicamente en el anfitrión de
preparación para descargar paquetes Debian, imágenes Docker, ruedas Python y
medios permitidos. Esos insumos se guardan en `artefactos/`, se verifican con
SHA-256 y se transfieren/importan mediante Ansible. Una vez preparados, el
despliegue y las pruebas se ejecutan con las redes privadas aisladas.

Flujo recomendado:

1. En el anfitrión conectado, generar los lotes con los procedimientos de
   Docker, BankSec, Zabbix y NFS de este README y sus guías. Los comandos
   `apt-get --download-only`, `docker pull` y `docker save` descargan en el
   anfitrión; no se ejecutan dentro de las VMs.
2. Revisar los manifiestos SHA-256 de cada lote y conservar las versiones
   utilizadas. Los lotes NFS y Utilidades01 ya están en Git LFS; los demás
   insumos locales aún deben prepararse por cada anfitrión o publicarse en un
   almacenamiento de artefactos autorizado.
3. En el anfitrión KVM, ejecutar `make validar`, `make preflight` y luego
   aprovisionar las VMs. Los playbooks instalan desde los paquetes locales y
   cargan las imágenes sin hacer `apt update` ni `docker pull` dentro de ellas.
4. Comprobar que las VMs carecen de ruta por defecto y que los servicios
   requeridos responden en la red aislada.

### Qué ya viene en el repositorio

Git incluye el código, inventarios, playbooks, Compose, scripts, plantillas y
guías. Git LFS distribuye los lotes de imágenes y paquetes, además del binario
MediaMTX para Camera01:

| Recurso | Cómo obtenerlo y comprobarlo |
|---|---|
| Imágenes de BL-04A, BL-04B y BL-08 | `git lfs pull`; verifica `artefactos/utilidades01-base/SHA256SUMS`. |
| Paquetes NFS de BL-06B | `git lfs pull`; verifica `artefactos/nfs-offline/SHA256SUMS`. Incluye `nfs-common`, `nfs-kernel-server`, `rpcbind` y dependencias para Debian 13 amd64. |
| MediaMTX para Camera01 | `git lfs pull`; verifica `artefactos/mediamtx/SHA256SUMS`. El archivo de credenciales y la URL RTSP se preparan localmente y no se versionan. |
| Material OSINT de BL-01/BL-14 | Incluido en `artefactos/osint/`; comprueba los cuatro archivos con `sha256sum --strict -c artefactos/osint/SHA256SUMS`. El bundle Git se puede inspeccionar sin red. |
| Simulador benigno de BL-13 | Incluido en `artefactos/registro-local/`; verifica binario, fuente y señuelo con `sha256sum --strict -c artefactos/registro-local/SHA256SUMS`. El envío es simulado y no usa red. |
| Cliente BL-15 y automatización | Ya versionados en `configuracion/maquinas/` y los playbooks indicados en la guía. |

En cada clon:

```sh
git lfs install
git lfs pull
make validar
make preflight
```

`make preflight` revisa el lote NFS y las imágenes de Utilidades01; no verifica
todos los insumos privados que necesitan los demás servicios.

### Insumos que no se descargan de Git

No subas discos, medios licenciados, claves privadas, contraseñas ni archivos
con credenciales. Prepáralos localmente en las rutas indicadas:

| Insumo local | Cómo obtenerlo o prepararlo |
|---|---|
| Debian 13, caja e ISO cloud-init | Descarga la imagen cloud oficial y `SHA512SUMS`; instala las herramientas indicadas en [Caja local Debian 13](#caja-local-debian-13), descarga `qemu-guest-agent` con APT y ejecuta `aprovisionamiento/preparar_caja_debian.py`. Registra la caja con `vagrant box add --name banco-litoral/debian13 --provider libvirt artefactos/cajas/debian13-libvirt-amd64.box`. Comprueba `vagrant box list`. |
| Windows Server 2025 y VirtIO | Usa un medio licenciado propio y controladores VirtIO; sigue [Windows en KVM](docs/windows2025-kvm.md) para crear la caja local. Regístrala como `banco-litoral/windows2025-local`. Crea las variables WinRM/AD con Ansible Vault. |
| Paquetes de Docker para Debian aisladas | Genera `artefactos/docker-piloto/` en un anfitrión Debian conectado con las instrucciones de [Lote offline de Docker](#lote-offline-de-docker-para-el-piloto). |
| Imágenes y ruedas de BankSec | En un anfitrión con Docker e Internet, ejecuta las instrucciones de [BankSec base](#banksec-base-y-mariadb-sin-internet-en-el-clon) y [portal completo](#portal-completo-de-evaluación-desde-la-fuente-versionada). Mantén los TAR, ruedas y TLS dentro de `artefactos/`, no en Git. |
| Zabbix | Descarga el MSI de Agent 2 desde Zabbix y crea los lotes Debian usando los estados `linux.status` y `security.status`; sigue [Zabbix en KVM](docs/zabbix-kvm.md). Genera credenciales locales nuevas. |
| Datos de cámara | Prueba la URL RTSP con VLC; luego separa IP, usuario, contraseña, puerto y ruta en `artefactos/camara/camara.yml`, modo `0600`. Ese archivo es privado y no se versiona. El binario MediaMTX se obtiene con Git LFS como se explica abajo. |

La plantilla de cámara puede permanecer con `camara_habilitada: false` hasta
la prueba física, pero el aprovisionamiento de Camera01 aún exige el binario,
su hash y el archivo local. Como `make up` incluye Camera01, esos tres
requisitos deben estar preparados para ejecutar el objetivo general. Mientras
se completa BL-16, `make up-sin-camara` levanta Windows01, Linux01, Security01
y ambas VMs de Utilidades en serie sin iniciar Camera01. También puedes usar
los objetivos individuales `make up-<vm>`.

Después de preparar cada insumo, ejecuta sus `sha256sum --check` según su guía.
No ejecutes `make up` hasta que las cajas estén registradas, las dos redes
aisladas estén disponibles y los archivos locales requeridos por las VMs que
vas a iniciar existan.

| Capa | Archivo |
|---|---|
| Inventario compartido por Vagrant y Ansible | `configuracion/inventories/hosts.yml` |
| Creación de la Debian piloto en KVM | `Vagrantfile` |
| Base Debian y comprobación de WinRM | `configuracion/site.yml` |
| Instalación offline de Docker y comprobación HTTP del piloto | `configuracion/piloto-docker.yml` |
| Despliegue base de BankSec y MariaDB | `configuracion/banksec.yml` |
| Active Directory y DNS del clon | `configuracion/ad-dns.yml` |
| Validación previa de redes privadas | `aprovisionamiento/validar_redes.py` |
| Piloto Docker con respuesta fija en `/health` | `contenedores/piloto/compose.yaml` |
| Publicación de materiales ficticios en Security01 | `configuracion/osint.yml` |
| Retransmisión HLS en Camera01 | `configuracion/camara.yml` |
| NFS de BL-06B | `configuracion/nfs-bl06b.yml`; lote offline preparado con `sudo make nfs-lote` en Debian 13 amd64 y transferido mediante Git LFS |
| Despliegue del lote vulnerable de Utilidades01 | [`docs/utilidades01-kvm.md`](docs/utilidades01-kvm.md) |
| Preparación del simulador de registro local | `configuracion/registro-local.yml` |
| Playbooks para añadir configuración a cinco VMs | [`docs/configurar-maquinas-ansible.md`](docs/configurar-maquinas-ansible.md) |
| Estado actual de la preparación para clonar y probar | [`docs/revision-clon-limpio-kvm.md`](docs/revision-clon-limpio-kvm.md) |
| Despliegue reproducible, verificación y recuperación para el evaluador | [`docs/guia-despliegue-evaluador.md`](docs/guia-despliegue-evaluador.md) |
| Plan ordenado para cerrar automatización, casos y entrega | [`docs/plan-cierre-repositorio.md`](docs/plan-cierre-repositorio.md) |
| Estado reportado de los 23 casos antes de cargarlos en KVM | [`docs/estado-casos-vulnerables-migracion.md`](docs/estado-casos-vulnerables-migracion.md) |
| Fichas técnicas de las VMs y topología | [`docs/fichas-tecnicas-vms.md`](docs/fichas-tecnicas-vms.md) |
| Revisión de los entregables de documentación del proyecto | [`docs/checklist-documentacion-proyecto.md`](docs/checklist-documentacion-proyecto.md) |
| Preparación de BL-06A con una clave SSH compartida | [`docs/bl06a-clave-compartida.md`](docs/bl06a-clave-compartida.md) |

## Redes del clon

| Segmento | Referencia actual | Clon propuesto |
|---|---|---|
| Operación | vmnet8, 192.168.20.0/24 | `banco-litoral-operacion`, 192.168.152.0/24 |
| Utilidades | vmnet9, 192.168.151.0/24 | `banco-litoral-utilidades`, 192.168.153.0/24 |

Los números finales de cada IP se conservan. El clon usa subredes distintas
para evitar colisiones con los originales. El inventario es el lugar para
ajustar los valores si el anfitrión receptor usa esas subredes.
Los seis nodos proyectados suman 9 GiB de RAM. El piloto usa 1,5 GiB y 2 vCPU.

`make redes-xml` genera ambas definiciones desde el inventario. Cada red
tiene un puente distinto con la primera IP de su subred para administración
desde el anfitrión y carece de reenvío, NAT, DNS y DHCP de libvirt. Vagrant
deshabilita su adaptador adicional de administración. La Debian piloto se
conecta únicamente a Operación. Utilidades queda preparada para una fase
posterior.

## Caja local Debian 13

Descargar `debian-13-genericcloud-amd64.qcow2` y `SHA512SUMS` del
[directorio oficial de imágenes de Debian](https://cloud.debian.org/images/cloud/trixie/latest/)
en `artefactos/cajas/`. Con `python3-yaml`, `qemu-img`, `genisoimage` y
`ssh-keygen` disponibles en el anfitrión Debian 13, ejecutar desde el
repositorio:

```sh
mkdir -p artefactos/paquetes-qemu
(cd artefactos/paquetes-qemu && apt-get download qemu-guest-agent)
sha256_agente=$(apt-cache show --no-all-versions qemu-guest-agent | awk '/^SHA256:/ {print $2; exit}')
python3 aprovisionamiento/preparar_caja_debian.py \
  artefactos/cajas/debian-13-genericcloud-amd64.qcow2 artefactos/cajas/SHA512SUMS \
  --paquete-agente artefactos/paquetes-qemu/qemu-guest-agent_*.deb \
  --sha256-agente "$sha256_agente"
vagrant box add --name banco-litoral/debian13 --provider libvirt \
  artefactos/cajas/debian13-libvirt-amd64.box
VAGRANT_DEFAULT_PROVIDER=libvirt vagrant validate
```

El script verifica los hashes de la imagen y del paquete. Prepara una caja
de 12 GiB virtuales y la ISO `piloto-cidata-agente.iso`. En el primer
arranque, cloud-init configura la IP, habilita la clave SSH pública del
usuario `debian` e instala e inicia `qemu-guest-agent` desde la ISO.
Vagrant consulta la IP fija por el canal virtio y usa esa dirección para
comprobar SSH. La clave privada, la caja y la ISO permanecen en
`artefactos/`, excluido de Git. Para usar una caja ya registrada, añadir
`--solo-iso` al comando de preparación.

`aprovisionamiento/Dockerfile.vagrant` instala Vagrant y `vagrant-libvirt`
en un contenedor para la validación estática. Se puede ejecutar con la red
deshabilitada, el repositorio montado en solo lectura y un directorio local
escribible para `VAGRANT_HOME`. La caja registrada se guarda en ese
directorio. El contenedor de validación puede operar sin acceso a KVM ni al
socket de libvirt.

## Debian auxiliares con Docker

Los perfiles `seguridad`, `camara`, `utilidades01` y `utilidades02` usan la
misma caja Debian 13. Cada VM conserva su disco, su ISO de cloud-init y su
clave SSH. El inventario establece la IP, la MAC y el segmento privado de
cada perfil. Los perfiles requieren la caja Debian registrada, el agente de
QEMU y las redes libvirt activas como se describe arriba.

Con el lote offline de Docker del piloto preparado, ejecuta estos pasos
para cada perfil que necesites. Sustituye `camara` por el perfil correspondiente.

```sh
sh aprovisionamiento/vagrant_debian.sh camara preparar
sh aprovisionamiento/vagrant_debian.sh camara validate
sh aprovisionamiento/vagrant_debian.sh camara up
sh aprovisionamiento/aprovisionar_debian_docker.sh camara
```

El aprovisionamiento compara el segmento, la MAC y la IP con libvirt,
verifica la clave SSH a través del agente de QEMU y comprueba los SHA-256
de los paquetes en el anfitrión y en la VM. Docker queda habilitado al
arrancar. La comprobación final exige cero imágenes y cero contenedores.
Para liberar memoria, ejecuta `sh aprovisionamiento/vagrant_debian.sh camara halt`.

## Primer arranque, cuando se autorice

1. Tener instalado Vagrant, el complemento `vagrant-libvirt` y acceso a
   `qemu:///system`. Registrar la caja local en el `VAGRANT_HOME` que usará
   el anfitrión y confirmar que QEMU puede leer la ISO de cloud-init.
2. Ejecutar `make validar`, `vagrant validate` y `make redes-xml`.
   En el primer ensayo, comprobar que los nombres de las redes se pueden
   dedicar a este proyecto y definirlas con
   `virsh --connect qemu:///system net-define artefactos/redes/operacion.xml`
   y la misma orden para `utilidades.xml`. Iniciar ambas con `virsh`
   `net-start` en esa misma conexión. `make redes` coteja las redes activas.
3. Ejecutar `make up-linux01` para arrancar y aprovisionar solo `bsr-linux01`.
   En el primer arranque,
   cloud-init debe asignar `192.168.152.10/24` sin puerta de enlace.
   `BANCO_PILOTO_ISO` permite indicar otra ubicación para la ISO.
4. Verificar un solo adaptador, ausencia de rutas por defecto IPv4 e IPv6,
   aislamiento de Utilidades y la red personal, y huella SSH de la VM.
   Ejecutar Ansible con
   el inventario del clon, el usuario `debian`, la clave `piloto_ed25519` y el
   límite `--limit bsr-linux01`. Para Windows, proporcionar las credenciales
   por Ansible Vault en un archivo local excluido de Git.
5. Preparar el lote offline y aplicar `configuracion/piloto-docker.yml`
   únicamente a `bsr-linux01`. El playbook instala Docker y Compose,
   importa Nginx y comprueba `/health` desde la Debian.

### Resultado del piloto en KVM

El 12 de diciembre de 2026 arrancó `bsr-linux01` con Debian 13.8. Cloud-init
terminó con `DataSourceNoCloud`, configuró `192.168.152.10/24` y permitió
iniciar sesión por SSH como `debian`. Libvirt mostró un solo adaptador en
Operación. La VM carecía de rutas por defecto IPv4 e IPv6 y no tenía ruta
hacia Utilidades, vmnet8 ni la red personal. El registro local está en
`artefactos/evidencias/primer-arranque-bsr-linux01.log`.

En el ensayo inicial, `vagrant-libvirt` 0.12.2 buscaba una concesión DHCP
aunque cloud-init ya había configurado la IP fija. El piloto se recreó con
el agente de QEMU y el comunicador SSH configurados. El registro del
rearranque de Vagrant está en
`artefactos/evidencias/vagrant-agente-rearranque.log`.

### Lote offline de Docker para el piloto

En el anfitrión Debian 13, guardar el estado de paquetes del piloto en
`artefactos/docker-piloto/dpkg-status` con una lectura por SSH de
`/var/lib/dpkg/status`. APT usa ese inventario para resolver las dependencias
que faltan en la Debian. Desde la raíz del repositorio y con Docker en el
anfitrión, preparar el lote:

```sh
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
```

Una vez verificada la huella SSH del piloto, ejecutar ambos playbooks desde
el controlador. El segundo coteja el manifiesto en el anfitrión y en la VM
antes de instalar paquetes o cargar la imagen.

```sh
for playbook in site piloto-docker; do
  ansible-playbook -i configuracion/inventories/hosts.yml \
    "configuracion/$playbook.yml" --limit bsr-linux01 -u debian \
    --private-key artefactos/cajas/piloto_ed25519 || break
done
```

El playbook consulta `http://127.0.0.1/health` dentro del contenedor de
Nginx. El piloto usa una red Docker interna sin puertos publicados y con
el reenvío IP desactivado. La segunda pasada de los playbooks debe
informar `changed=0`.

En el ensayo del 12 de diciembre de 2026, ambos playbooks terminaron con
`changed=0` y `failed=0` en la repetición. Nginx devolvió HTTP 200.
Los registros quedaron en `artefactos/evidencias/aprovisionamiento-piloto-repeticion.log`
y `artefactos/evidencias/verificacion-aprovisionamiento-piloto.log`.

### BankSec base y MariaDB sin Internet en el clon

La base de BankSec sigue el servicio Flask mínimo de la guía original y
usa un esquema MariaDB nuevo. La portada y los endpoints de salud están
disponibles por HTTPS en la IP privada de Operación. Los módulos del portal
completo requieren una copia limpia del código y sus migraciones o esquema.

Preparar las dependencias en el anfitrión desde la raíz del repositorio:

```sh
mkdir -p artefactos/banksec/wheels
for imagen in python:3.13-slim mariadb:11.8 nginx:stable-alpine; do
  docker pull --platform linux/amd64 "$imagen" || break
done
docker run --rm --pull=never --user "$(id -u):$(id -g)" \
  --mount "type=bind,src=$PWD/contenedores/banksec/requirements.txt,dst=/requirements.txt,readonly" \
  --mount "type=bind,src=$PWD/artefactos/banksec/wheels,dst=/wheels" \
  python:3.13-slim python -m pip download --only-binary=:all: --dest /wheels -r /requirements.txt
make lote-banksec
```

`make lote-banksec` usa las imágenes y los paquetes descargados. La
compilación desactiva la red para la instalación de dependencias. Guardar
el tar y su manifiesto para repetir el despliegue con las mismas imágenes.
Ansible compara las sumas antes de importar en la Debian y Compose arranca
con `pull: never`. El proxy interno y la aplicación comparten una red interna.
MariaDB se conecta únicamente a la red interna de backend junto a la app.
El proxy TLS escucha en `192.168.152.10:443` y conecta con el proxy
interno mediante un socket Unix. La dirección se toma del inventario.

```sh
python3 aprovisionamiento/preparar_tls_banksec.py
make redes && ansible-playbook -i configuracion/inventories/hosts.yml \
  configuracion/banksec.yml --limit bsr-linux01 -u debian \
  --private-key artefactos/cajas/piloto_ed25519
```

El despliegue inicial genera credenciales en `/opt/banco-litoral/banksec/.env`
con permisos `0600`. Conservar ese archivo junto al volumen de MariaDB
para restaurar el clon. La clave de la CA queda en `artefactos/banksec-tls/`
en el anfitrión. El certificado público `ca.crt` sirve para validar HTTPS.
El playbook verifica `/health` y `/health/db` a través de Nginx desde el
anfitrión. El segundo endpoint usa la cuenta de la app para ejecutar
`SELECT 1` en MariaDB.

En el ensayo del 12 de diciembre de 2026, ambos endpoints devolvieron
HTTP 200. Una comprobación independiente leyó el esquema inicial de
`banklitoral` con la cuenta `banksec` y confirmó MariaDB 11.8.10. La segunda
pasada del playbook terminó con `changed=0` y `failed=0`. Los registros
locales son `artefactos/evidencias/banksec-base-verificacion.log` y
`artefactos/evidencias/banksec-base-repeticion.log`.

El ensayo de HTTPS de la aplicación mínima verificó ambos endpoints con
la CA del clon desde el anfitrión. Los puertos TCP 80 y 3306 resultaron
inaccesibles. El registro está en
`artefactos/evidencias/banksec-https-verificacion.log`.

### Portal completo de evaluación desde la fuente versionada

La fuente que construye el portal de evaluación está en
`contenedores/banksec/portal/`, incluido `diagnostics.py` con la ruta
`/diagnostico/red`. Esa ruta necesitó una barra inicial para que Flask
arrancara. El Dockerfile copia esta fuente al contenedor; los cambios en
plantillas y `static/` también forman parte de la imagen. Esta revisión incluye
casos intencionalmente vulnerables y es solo para el laboratorio aislado.
`preparar_portal_banksec.py` se conserva para preparar una revisión separada
desde un comprimido; ya no es la fuente que usa el objetivo de Make.

```sh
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
make redes && ansible-playbook -i configuracion/inventories/hosts.yml \
  configuracion/banksec.yml --limit bsr-linux01 -e banksec_portal=true \
  -u debian --private-key artefactos/cajas/piloto_ed25519
```

El portal usa el volumen `banco-litoral-banksec_mariadb_portal`, además
de la configuración privada `.env.portal` en la Debian. El volumen de
la aplicación mínima se conserva para recuperar ese despliegue. Usar
`-e banksec_portal=true` al reaplicar el perfil completo. En este perfil
`/health/db` se verifica por la red Docker interna y devuelve `404` desde
el proxy HTTPS, conforme al control de la aplicación.

Al desplegar el perfil completo se crea una cuenta administradora ficticia y
dos cuentas ficticias para cada uno de los roles empleado, auditor y cliente.
La cuenta `admin.demo01` usa la contraseña ficticia `admin`. Las demás
contraseñas se generan una sola vez y se guardan con permisos `0600` en
`artefactos/banksec-portal/cuentas-iniciales.json`, excluido de Git. El
playbook conserva esas credenciales en ejecuciones posteriores y no cambia
las cuentas que ya existan.

Desde el anfitrión, comprobar el inicio de sesión con una cuenta de prueba:

```sh
python3 aprovisionamiento/verificar_login_banksec.py https://192.168.152.10 \
  --ca artefactos/banksec-tls/ca.crt --rol cliente
```

El ensayo del 12 de diciembre de 2026 pasó 213 pruebas unitarias en un
contenedor sin red. Se comprobó el inicio de sesión por HTTPS con el
cliente ficticio `portal.prueba`, el acceso a su panel y el evento de
auditoría mediante la conexión de lectura. El registro está en
`artefactos/evidencias/banksec-portal-login.log`. La segunda pasada del
playbook quedó en `changed=0` y `failed=0`.

El 13 de diciembre de 2026, la versión desde `contenedores/banksec/portal/`
se reconstruyó sin red y se desplegó en BSR-LINUX01. `/health` y `/health/db`
pasaron desde el proxy interno y por HTTPS; el playbook creó siete cuentas
ficticias y terminó con `failed=0`. Estas comprobaciones acreditan el arranque,
la conexión SQL y la siembra de cuentas, no el comportamiento de cada caso
vulnerable.

### Instancia KVM separada

El perfil `evaluacion` define `bsr-eval01`, con `192.168.154.10/24`,
2 vCPU y 1,5 GiB de RAM. Su red `banco-litoral-evaluacion` usa el puente
`virbr-bl-eval`, con `192.168.154.1` para administración desde el anfitrión.
La red carece de DHCP, DNS de libvirt y reenvío. El perfil reutiliza la caja
Debian y los lotes offline revisados. Cloud-init y HTTPS usan credenciales
y certificados propios en `artefactos/cajas-evaluacion/` y
`artefactos/evaluacion-tls/`.

La [guía de reconstrucción para el docente](docs/reconstruccion-kvm-docente.md)
recoge los artefactos offline, el arranque y el procedimiento de sustitución
con otro disco. El portal revisado usa el proyecto `banco-litoral-evaluacion`
y el volumen `banco-litoral-evaluacion_mariadb_portal` de cada VM.

Este perfil usa la revisión del portal comprobada con las pruebas de
autenticación y control de acceso. El comprimido con el código original
se conserva fuera del flujo de aprovisionamiento.

## Plan de automatización

| Etapa | Qué se incorporará | Cómo se acepta |
|---|---|---|
| 1. Cajas y redes | Cajas limpias Debian 13 y Windows Server 2025 para libvirt. Vagrant define primero una Debian y después se integran los demás nodos. | Confirmar el adaptador, el aislamiento y el acceso por SSH. Añadir Windows y validar WinRM HTTPS. |
| 2. Identidad y datos | Ansible configura AD y DNS en Windows, cuentas ficticias, identidad de los nodos y certificados de laboratorio. | Consultar DNS desde Linux y comprobar una sesión de prueba autorizada. |
| 3. Servicios base | Ansible prepara Docker y Compose. El portal Banco Litoral se construye desde el Dockerfile de la línea base aprobada y MariaDB parte de datos ficticios. Añadir Zabbix y publicar OSINT y el correo simulado. | Cotejar la revisión y ejecutar las pruebas de HTTPS, login, auditoría, métricas y OSINT. |
| 4. Cámara y Utilidades | Generar la configuración de MediaMTX desde el archivo local con los datos de cámara. Configurar el servicio de referencias con cliente en Utilidades01 y servidor systemd en Utilidades02, ambos con datos ficticios y en el segmento privado. | Verificar HLS y permisos en el portal. Documentar la reproducción una vez conectada la cámara. Cotejar el intercambio de referencias en su segmento. |
| 5. Entrega reproducible | Publicar el código y un manifiesto versionado. Preparar cajas, imágenes base, paquetes y colecciones de Ansible para una instalación sin Internet en las VMs. | Desde un clon nuevo, levantar, verificar, repetir Ansible y retirar solo las instancias de prueba. Validar cada hipervisor antes de ofrecerlo al docente. |

`make up` levanta y configura las seis VMs en orden. Cada nodo tiene un
agregador Ansible `configuracion/bsr-<nodo>.yml`. `make stop` conserva los
discos; `make down` destruye VMs y discos. El lote NFS ya está generado,
verificado y versionado con Git LFS; un clon debe descargarlo con `git lfs
pull` junto con las imágenes de Utilidades01.

BL-12 se plantea como contenedor aislado y limitado en BSR-UTILIDADES02; falta
cerrar el artefacto funcional y capturar evidencia de degradación controlada
y recuperación. Los materiales ficticios OSINT y el simulador benigno de
BL-13 están versionados y tienen manifiestos SHA-256. El expediente privado
conserva la evidencia y la restauración de los casos intencionales.

Git contiene código, plantillas y parámetros de ejemplo. Las credenciales,
cajas y artefactos se gestionan fuera del repositorio. Cada artefacto de
entrega se identifica por versión, proveedor o arquitectura, y SHA-256.

## Caja Windows y Active Directory

La [guía de instalación y WinRM en KVM](docs/windows2025-kvm.md) recoge
la preparación desde ISO, el control previo a la promoción y la captura
privada de la caja.

`configuracion/ad-dns.yml` está dirigido a `bsr-windows01`
(`192.168.152.20`). Prepara el bosque `ad.bancolitoral.lab` con el nombre
NetBIOS propuesto `BANCOLITORAL`. Crea los registros A de BankSec, Security01
y Camera01 con las IP del inventario y comprueba las resoluciones A y el
registro SRV LDAP en el DNS del clon. El controlador registra su propio
nombre como parte de la promoción a AD.

Antes de usar el playbook, preparar:

- Una caja local `banco-litoral/windows2025-local` para `libvirt` a partir de
  Windows Server 2025 autorizado. Preparar los controladores VirtIO de
  disco y red antes de incorporarla al Vagrantfile. La caja debe iniciar como servidor
  independiente, con los componentes de AD DS y DNS disponibles sin Internet.
  La VM de prueba usa su IPv4 del inventario en el segmento de operación,
  sin puerta de enlace por defecto.
- Para reproducir la edición actual, seleccionar **Windows Server 2025
  Standard con escritorio**. En el medio de evaluación en inglés que se
  verificó en el anfitrión, corresponde al índice **2** de `install.wim`.
  Comprobar el índice al usar otro medio y conservar el SHA-256 de la ISO
  junto a los archivos locales en `artefactos/windows/`.
- Un listener **WinRM HTTPS en TCP 5986**. El certificado debe incluir la
  IPv4 de la VM en su SAN y la CA de laboratorio debe ser de confianza en
  el controlador Ansible. Limitar la regla de firewall al controlador
  y comprobar que se aplica también con el perfil de dominio. Comprobar
  el acceso con NTLM sobre HTTPS antes y después de la promoción.
- Un archivo privado cifrado con Ansible Vault con `ansible_user`,
  `ansible_password` y `vault_ad_dsrm_password`. Usar credenciales propias
  del clon y una contraseña DSRM distinta. Si el controlador necesita
  cargar explícitamente la CA, definir `ansible_winrm_ca_trust_path` con
  la ruta local al PEM público de la CA.
- En el controlador, `pywinrm` y las colecciones fijadas en
  `configuracion/requirements.yml`.

La primera prueba es `ansible.windows.win_ping` desde el controlador hacia
`bsr-windows01` usando el inventario y las credenciales del clon. La
[guía de Windows en KVM](docs/windows2025-kvm.md#promover-el-clon-y-comprobar-dns)
documenta el cambio de identidad de WinRM durante el reinicio y la
verificación posterior del SRV desde BSR-LINUX01.

## Nombres de la entrega

`Banco Litoral` es el nombre visible del entorno y del portal.
`banco-litoral` es el identificador para directorios y unidades nuevas.
Los servicios se nombran por su función. El catálogo privado mantiene los
códigos de la consigna. `BankSec` identifica la instalación anterior y sus
registros históricos.

## Zabbix en Security01

La [guía de Zabbix en KVM](docs/zabbix-kvm.md) describe el lote offline,
el aprovisionamiento del servidor y de los agentes Linux y Windows, y la
consulta del panel por un túnel SSH.

## Materiales de Security01, Camera01 y Utilidades02

Estos playbooks se aplican por separado al inventario del clon. Antes de
usarlos, verifica que Ansible llega a la VM indicada y que el nodo carece
de rutas por defecto IPv4 e IPv6.

| Playbook | Archivos y requisitos | Resultado esperado |
|---|---|---|
| `configuracion/osint.yml` | Apache instalado con los paquetes offline. Los cuatro materiales ficticios ya están en `artefactos/osint/` y su manifiesto en `SHA256SUMS`. | Publica los cuatro originales y el panel de comunicados en `/osint/`. Descarga cada archivo desde el anfitrión y compara su SHA-256. |
| `configuracion/nfs-bl06b.yml` | Lote de `nfs-kernel-server` y dependencias en `artefactos/nfs-offline/nfs-debs.tar`, preparado con `sudo make nfs-lote` en Debian 13 amd64; SHA-256 en `SHA256SUMS`. | Instala NFS sin consultar APT en Security01 y configura el export de BL-06B. |
| `configuracion/camara.yml` | Binario MediaMTX en `artefactos/mediamtx/mediamtx` y archivo privado `artefactos/camara/camara.yml` con su hash y los datos RTSP; modo `0600`. | Instala y habilita el servicio. HLS escucha en la IP de Camera01 y autoriza lectura desde Linux01. La reproducción se verifica con la cámara conectada y el proxy del portal configurado. |
| `configuracion/registro-local.yml` | El simulador, la fuente, el señuelo y `SHA256SUMS` ya están versionados en `artefactos/registro-local/`. | Instala en Utilidades02 el simulador y el señuelo verificados. En Security01, `configuracion/qa-bl12-bl13.yml` comprueba la detección y el control defensivo de disponibilidad. |

### Cámara: comprobar la URL y guardar credenciales

Antes de aprovisionar Camera01, prueba la URL RTSP completa desde VLC en un equipo conectado a la red de la cámara: **Medio → Abrir ubicación de red**. Confirma que aparece el vídeo en vivo. No guardes ni compartas esa URL completa porque contiene credenciales.

Copia `configuracion/camara.local.yml.example` a `artefactos/camara/camara.yml` y separa de la URL probada la IP, usuario, contraseña, puerto y ruta. Por ejemplo, en `rtsp://usuario:clave@192.168.1.50:554/live/ch00_0`, `camara_rtsp_path` es `/live/ch00_0`. Conserva `camara_habilitada: true`, revisa el SHA-256 local de MediaMTX y deja el archivo con modo `0600`. `make up-camera01` lo pasa a Ansible; nunca agregues la copia privada a Git.

### Lote offline de NFS para BL-06B

El paquete se genera contra el estado de paquetes de BSR-SECURITY01. Si necesitas renovarlo, primero actualiza `security.status` desde esa VM y luego crea y comprueba el lote:

```sh
ssh -i artefactos/cajas-seguridad/piloto_ed25519 debian@192.168.152.30 \
  'sudo cat /var/lib/dpkg/status' > artefactos/zabbix-offline/security.status
sudo make nfs-lote
(cd artefactos/nfs-offline && sha256sum --strict -c SHA256SUMS)
tar -tf artefactos/nfs-offline/nfs-debs.tar
```

Versiona el TAR con Git LFS y su manifiesto normal en Git:

```sh
git lfs install
git add artefactos/nfs-offline/nfs-debs.tar artefactos/nfs-offline/SHA256SUMS
git lfs ls-files
git diff --cached --stat
git commit -m "Añade lote offline de NFS"
```

La mayoría de `artefactos/` se mantiene fuera de Git. Se versionan explícitamente
los paquetes NFS, las imágenes de Utilidades01 y el binario de MediaMTX con Git
LFS; los manifiestos SHA-256 y los materiales ficticios OSINT y BL-13 usan Git
normal. La IP y las credenciales de la cámara se guardan en
`artefactos/camara/camara.yml`, fuera de Git y con modo `0600`.

#### MediaMTX para Camera01

El binario distribuido es el lanzamiento oficial independiente para Linux y la
arquitectura de la VM (Debian 13 amd64). El anfitrión necesita Internet para
descargarlo; la VM no. Elige una versión concreta en
[MediaMTX Releases](https://github.com/bluenviron/mediamtx/releases), descarga
el archivo `mediamtx_v<VERSION>_linux_amd64.tar.gz` y prepara el artefacto desde
la raíz del repositorio:

```sh
VERSION=X.Y.Z # reemplázalo con la versión elegida, sin la letra v
curl -fL \
  "https://github.com/bluenviron/mediamtx/releases/download/v${VERSION}/mediamtx_v${VERSION}_linux_amd64.tar.gz" \
  -o "/tmp/mediamtx_v${VERSION}_linux_amd64.tar.gz"
tar -tzf "/tmp/mediamtx_v${VERSION}_linux_amd64.tar.gz"
tar -xzf "/tmp/mediamtx_v${VERSION}_linux_amd64.tar.gz" -C /tmp mediamtx
mkdir -p artefactos/mediamtx
install -m 0755 /tmp/mediamtx artefactos/mediamtx/mediamtx
(cd artefactos/mediamtx && sha256sum mediamtx > SHA256SUMS)
sha256sum --strict -c artefactos/mediamtx/SHA256SUMS
```

El binario se versiona con Git LFS y su manifiesto con Git normal. Para añadir
una revisión nueva, confirma que `.gitattributes` mantiene el filtro LFS de
`artefactos/mediamtx/mediamtx` y que `.gitignore` permite el binario y
`SHA256SUMS`; después agrega ambos archivos al commit. En cada clon,
`git lfs pull` descarga el binario. Para preparar la VM antes de conectar el
hardware, deja
`camara_habilitada: false` en ese archivo; el hash del binario sigue siendo
obligatorio.

El panel OSINT de KVM está en `http://192.168.152.30/osint/` y no requiere
inicio de sesión dentro de la red de Operación. La página muestra la IP
del DNS del inventario KVM. El índice de texto conserva la IP del entorno
original para mantener su SHA-256.

La publicación y la descarga de los cuatro materiales quedaron registradas
en `artefactos/evidencias/osint-publicacion-kvm.log`. La comprobación desde
la red del laboratorio quedó en `artefactos/evidencias/osint-desde-linux01-kvm.log`.
