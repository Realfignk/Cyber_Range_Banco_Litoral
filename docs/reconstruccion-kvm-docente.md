# Reconstrucción de `bsr-eval01` en KVM

Este procedimiento levanta el portal revisado en una Debian independiente.
Sirve para comprobar el aprovisionamiento offline, HTTPS, MariaDB y la
reconstrucción por VM. El inventario de esta prueba contiene un solo nodo.

## Insumos del anfitrión

- Linux con KVM, libvirt en `qemu:///system`, Docker, Ansible y PyYAML.
  Se usan `openssl`, `genisoimage`, `virt-xml-validate`, `ssh` y `flock`.
  El usuario necesita acceso a los sockets de libvirt y Docker.
- La imagen local `banco-litoral-herramientas:vagrant-libvirt-trixie`,
  preparada con `aprovisionamiento/Dockerfile.vagrant` en un anfitrión de
  preparación o importada desde un archivo de imagen.
- Los artefactos locales indicados en la tabla. El repositorio contiene los
  playbooks, las definiciones y los scripts. Los binarios offline se
  entregan por separado junto con sus sumas.

| Ruta relativa al repositorio | Insumo |
|---|---|
| `artefactos/cajas/` | Caja Debian 13 para libvirt, QCOW2 original y `SHA512SUMS` para preparar la ISO de cloud-init |
| `artefactos/paquetes-qemu/` | Paquete `qemu-guest-agent` para Debian 13 amd64 y su `SHA256SUMS` |
| `artefactos/docker-piloto/` | `debs/`, `nginx.tar`, `nginx.id` y `SHA256SUMS` |
| `artefactos/banksec-portal/` | `imagenes.tar`, `imagenes.json`, `init-portal.sql` y `SHA256SUMS` de la revisión comprobada |

## Preparar la red y las credenciales

Desde la raíz del repositorio, comprueba que el anfitrión puede dedicar
`192.168.154.0/24` al ensayo. Genera las claves SSH y TLS localmente.

```sh
make validar-evaluacion red-evaluacion-xml
virt-xml-validate artefactos/redes/evaluacion.xml network
(cd artefactos/paquetes-qemu && sha256sum -c SHA256SUMS)
sha_agente=$(awk 'NR == 1 {print $1}' artefactos/paquetes-qemu/SHA256SUMS)
python3 aprovisionamiento/preparar_caja_debian.py \
  artefactos/cajas/debian-13-genericcloud-amd64.qcow2 artefactos/cajas/SHA512SUMS \
  --solo-iso --inventario configuracion/inventories/evaluacion.yml \
  --nodo bsr-eval01 --destino artefactos/cajas-evaluacion \
  --paquete-agente artefactos/paquetes-qemu/qemu-guest-agent_*.deb \
  --sha256-agente "$sha_agente"
python3 aprovisionamiento/preparar_tls_banksec.py \
  --inventario configuracion/inventories/evaluacion.yml --nodo bsr-eval01 \
  --destino artefactos/evaluacion-tls
```

La ISO se genera una vez. Para una reconstrucción en el mismo anfitrión,
reutiliza la ISO, la clave del administrador y la CA de evaluación ya
creadas. Si la red todavía no está definida, registra y activa únicamente
la de evaluación. Si ya está activa, ejecuta directamente la comprobación.

```sh
virsh -c qemu:///system net-define artefactos/redes/evaluacion.xml
virsh -c qemu:///system net-start banco-litoral-evaluacion
python3 aprovisionamiento/validar_redes.py --evaluacion --libvirt
```

## Arrancar y aprovisionar

Registra la caja una sola vez en el Vagrant local del proyecto. A
continuación, arranca la instancia y aprovisiónala. El script verifica
la IP, la interfaz y la huella SSH a través de libvirt antes de aplicar
Ansible. Los dos playbooks usan los lotes offline y la VM conserva su red
sin puerta de enlace.

```sh
sh aprovisionamiento/vagrant_evaluacion.sh primera caja
sh aprovisionamiento/vagrant_evaluacion.sh primera validate
sh aprovisionamiento/vagrant_evaluacion.sh primera up
sh aprovisionamiento/aprovisionar_evaluacion.sh primera
curl --noproxy '*' --cacert artefactos/evaluacion-tls/ca.crt \
  --fail https://192.168.154.10/health
```

El HTTPS del portal también responde en `/login`. Ansible comprueba
MariaDB por la red Docker interna. El estado local de Vagrant y el disco
de cada instancia se identifican por el nombre que recibe el script.

## Reconstruir conservando la primera instancia

Apaga ordenadamente `primera` y usa un identificador nuevo. Vagrant
creará otro dominio y otro disco desde la caja. Después Ansible cargará
los paquetes e imágenes y creará otro volumen MariaDB en ese disco. El
lanzador comprueba que ninguna otra instancia esté conectada a la red de
evaluación antes de usar `192.168.154.10`.

```sh
sh aprovisionamiento/vagrant_evaluacion.sh primera halt
sh aprovisionamiento/vagrant_evaluacion.sh reconstruccion up
sh aprovisionamiento/aprovisionar_evaluacion.sh reconstruccion
curl --noproxy '*' --cacert artefactos/evaluacion-tls/ca.crt \
  --fail https://192.168.154.10/health
```

Para volver a `primera`, apaga `reconstruccion` con el mismo script y
arranca `primera`. Este procedimiento recupera un estado inicial a partir
del esquema y las imágenes. Los datos de una sesión de evaluación previa
siguen en el disco de su instancia apagada.

## Resultado del ensayo local

El 12 de diciembre de 2026 se reconstruyó `bsr-eval01` con otro UUID,
otro disco y otra huella SSH. La segunda instancia instaló Docker y el
portal mediante Ansible sin salida a Internet. MariaDB respondió a
`SELECT 1` y la cuenta de prueba de la primera instancia estaba ausente
antes de crear una nueva. Desde el anfitrión, `/health` y el panel del
cliente autenticado devolvieron HTTP 200 por HTTPS con certificado validado.

En la segunda instancia se comprobó que la línea base, vmnet8 y la red
personal resultaban inalcanzables. La línea base conservó su UUID, su
identificador de arranque y su respuesta HTTPS. Al cierre, `primera`
quedó apagada con sus datos y `reconstruccion` quedó disponible en
`https://192.168.154.10`.

Los registros locales están en `artefactos/evidencias/`. Los archivos
`evaluacion-reconstruccion-vagrant.log`,
`evaluacion-reconstruccion-ansible.log` y
`evaluacion-reconstruccion-verificacion.log` documentan el arranque, el
aprovisionamiento y las comprobaciones finales.
