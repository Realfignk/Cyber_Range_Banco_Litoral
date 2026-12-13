# Zabbix en KVM

BSR-SECURITY01 aloja Zabbix Server, PostgreSQL y Apache. PostgreSQL y
el puerto del servidor de Zabbix escuchan en loopback. El panel web
acepta conexiones locales y se puede consultar mediante un túnel SSH.
Los agentes de BSR-LINUX01 y BSR-WINDOWS01 escuchan en su IP privada y
solo admiten comprobaciones de BSR-SECURITY01. Las IP salen del inventario.

## Preparar los insumos

En el anfitrión Debian, prepara `artefactos/zabbix-offline/`. Obtén el MSI
amd64 de Agent 2 7.0.22 del sitio oficial de Zabbix. Guarda como
`linux.status` y `security.status` el contenido de `/var/lib/dpkg/status`
leído desde las respectivas Debian por SSH con la huella comprobada.
Esos archivos sirven para que APT resuelva las dependencias de cada VM.

Desde la raíz del repositorio, con acceso a los repositorios Debian en
el anfitrión:

```sh
lote="$PWD/artefactos/zabbix-offline"
mkdir -p "$lote/linux-debs/partial" "$lote/security-debs/partial"
apt-get -y --download-only --no-install-recommends -o Debug::NoLocking=1 \
  -o "Dir::State::status=$lote/linux.status" \
  -o "Dir::Cache::archives=$lote/linux-debs" install zabbix-agent2
apt-get -y --download-only --no-install-recommends -o Debug::NoLocking=1 \
  -o "Dir::State::status=$lote/security.status" \
  -o "Dir::Cache::archives=$lote/security-debs" install \
  zabbix-server-pgsql zabbix-frontend-php postgresql apache2 libapache2-mod-php \
  php-pgsql php-gd php-bcmath php-mbstring php-xml
(
  cd "$lote" || exit
  sha256sum linux-debs/*.deb zabbix_agent2-7.0.22-windows-amd64-openssl.msi > SHA256SUMS-agentes
  tar -cf security-debs.tar security-debs/*.deb
  sha256sum security-debs/*.deb security-debs.tar > SHA256SUMS-servidor
)
```

Conserva el lote y sus manifiestos para reconstruir la misma versión.
Los playbooks comprueban los paquetes antes de instalarlos offline.

## Aplicar Ansible

Primero valida las redes con `make redes`. Usa la clave SSH de cada
Debian y un archivo `known_hosts` comprobado. Las credenciales y la CA
de WinRM del Windows promovido se obtienen de su archivo privado.

```sh
ansible-playbook -i configuracion/inventories/hosts.yml configuracion/zabbix-agentes.yml \
  --limit bsr-linux01 -u debian --private-key artefactos/cajas/piloto_ed25519
ansible-playbook -i configuracion/inventories/hosts.yml configuracion/zabbix-agentes.yml \
  --limit bsr-windows01 -e @artefactos/windows/bsr-windows01/winrm-dominio.vars.yml
ansible-playbook -i configuracion/inventories/hosts.yml configuracion/zabbix-servidor.yml \
  -u debian --private-key artefactos/cajas-seguridad/piloto_ed25519
```

El playbook del servidor inicializa la base de datos, genera las
contraseñas locales y registra los dos nodos con `agent.ping` y
`system.uptime` cada 30 segundos. La verificación exige dos muestras
por ítem y comprueba que el último dato esté al día. Conserva los
archivos privados `db.password` y `admin.password` junto con el respaldo
de PostgreSQL. Git excluye todo el directorio `artefactos/`.

Para consultar el panel, abre un túnel autenticado hacia Security01:

```sh
ssh -N -L 127.0.0.1:8080:127.0.0.1:80 \
  -i artefactos/cajas-seguridad/piloto_ed25519 debian@192.168.152.30
```

El panel se abre en `http://127.0.0.1:8080/zabbix/`. El usuario es
`Admin` y la contraseña está en `artefactos/zabbix-offline/admin.password`.

## Probar los avisos locales

Con el servidor ya aprovisionado y su huella SSH comprobada, ejecuta:

```sh
ansible-playbook -i configuracion/inventories/hosts.yml configuracion/zabbix-avisos.yml \
  -u debian --private-key artefactos/cajas-seguridad/piloto_ed25519
```

El playbook usa `bsr.qa.alerta`, un ítem sintético de BSR-WINDOWS01 que
recibe valores desde la API local. Crea una acción filtrada por el
disparador de la prueba, junto con un webhook y un destinatario temporales.
El receptor HTTP escucha en `127.0.0.1` dentro de Security01. La prueba
envía los valores `0`, `1` y `0` para establecer el estado inicial, abrir
el problema y recuperarlo sin detener ningún agente.

Cada aviso debe figurar como enviado en la API de Zabbix y coincidir con
el evento recibido por el webhook. El receptor guarda los eventos con su
hora UTC en `/var/log/banco-litoral/zabbix-avisos.jsonl`. Ansible muestra
los identificadores de evento y envío. Al finalizar, el disparador queda
en estado OK y se retiran el medio, el destinatario y la acción temporal.

## Evidencia del 12 de diciembre de 2026

Zabbix 7.0.22 almacenó dos muestras recientes por métrica en los dos nodos.
`agent.ping` devolvió 1 en ambas muestras y `system.uptime` aumentó 30
segundos entre lecturas. El panel devolvió HTTP 403 desde la red de Operación
y la API respondió desde la VM. BankSec siguió devolviendo HTTP 200 en
`/health` por HTTPS.

Los registros de Ansible quedaron en `artefactos/evidencias/` con los
nombres `zabbix-servidor-kvm.log`, `zabbix-agente-linux.log` y
`zabbix-agente-windows.log`.

En la prueba de avisos, el receptor de Security01 registró la apertura
del evento 24 a las 18:16:09 y su recuperación, evento 25, a las 18:16:11
hora de Ciudad de México. Zabbix marcó los envíos 1 y 2 como entregados.
PostgreSQL confirmó el enlace entre los eventos, el disparador en OK y
cero acciones, medios, grupos y usuarios temporales. Los registros
quedaron en `artefactos/evidencias/zabbix-avisos-kvm.log` y
`artefactos/evidencias/zabbix-avisos-receptor.log`.

## Comprobaciones defensivas de BL-12 y BL-13

Prepara `artefactos/registro-local/` con `simulador.c` y
`registro-senuelo.log` de la revisión inventariada. En el anfitrión Debian
compila con el compilador C local y genera el manifiesto:

```sh
cd artefactos/registro-local
cc -std=c11 -Wall -Wextra -Werror -O2 -static simulador.c -o simulador
sha256sum simulador simulador.c registro-senuelo.log > SHA256SUMS
```

Desde la raíz del repositorio, con las huellas SSH de KVM comprobadas,
aplica `configuracion/qa-bl12-bl13.yml` a Security01 y
`configuracion/registro-local.yml` a Utilidades02 para distribuir la misma
revisión. Security01 verifica las sumas y ejecuta el simulador en un
directorio temporal, como usuario sin privilegios y con red privada de proceso.
El agente local escucha en loopback y observa el marcador.

El control defensivo BL-12 admite una operación, rechaza el exceso con
HTTP 503 y `Retry-After`, mantiene `/health` en HTTP 200 y admite otra
operación cuando se libera el cupo. El verificador registra en Zabbix el
resultado observado del control. La demostración funcional de CWE-770
sigue pendiente según la consigna.

El registro `artefactos/evidencias/bl12-bl13-qa-kvm.log` contiene el ensayo
del 12 de diciembre de 2026. BL-13 abrió el evento 26 y se recuperó con el
27. El control BL-12 abrió el evento 28 y se recuperó con el 29.
