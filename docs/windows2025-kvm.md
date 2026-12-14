# Windows Server 2025 en KVM antes de AD y DNS

El candidato se instala en un disco nuevo de 64 GiB con controlador SATA,
un adaptador NetKVM y un canal para QEMU Guest Agent. Usa Windows Server
2025 Standard Evaluation con escritorio, índice 2 del `install.wim` del
medio local en inglés. El inventario asigna `192.168.152.20/24` en
`banco-litoral-operacion` y reserva `192.168.152.1` para el controlador
Ansible. Windows queda en un grupo de trabajo, sin Internet ni puerta de
enlace.

## Instalación desde los medios locales

En el anfitrión se necesitan libvirt, KVM, `qemu-img`, OpenSSL, 7-Zip,
`genisoimage` y la colección `ansible.windows`. La preparación comprueba
los SHA-256 de las dos ISO e incluye los controladores NetKVM y VirtIO
Serial para Server 2025 amd64 y el MSI del agente en el medio auxiliar. Las
rutas de ejemplo corresponden a los medios del laboratorio.

```sh
python3 aprovisionamiento/preparar_windows_kvm.py \
  /ruta/SERVER_EVAL_x64FRE_en-us.iso /ruta/virtio-win.iso
make redes
virt-xml-validate artefactos/windows/bsr-windows01/dominio.xml domain
virsh -c qemu:///system define artefactos/windows/bsr-windows01/dominio.xml
virsh -c qemu:///system start banco-litoral-iac-bsr-windows01
```

El medio auxiliar contiene una contraseña de instalación y el certificado
del servidor con su clave. Se conserva en el anfitrión como artefacto
privado. La CA se genera localmente y la clave de la CA permanece fuera de
la VM. Tras la instalación se expulsan ambas ISO del dominio.

## Comprobar WinRM antes de la promoción

El bootstrap habilita WinRM HTTPS en TCP 5986 con autenticación Negotiate
para el anfitrión `192.168.152.1`. El certificado contiene la IPv4 del
inventario en su SAN. Ansible valida la CA y usa NTLM para la cuenta local.
Ejecuta el playbook de solo lectura una vez que el instalador y el primer
inicio de sesión hayan terminado.

```sh
export NO_PROXY=192.168.152.20
ansible-playbook -i configuracion/inventories/hosts.yml \
  configuracion/verificar-winrm.yml --limit bsr-windows01 \
  -e @artefactos/windows/bsr-windows01/winrm.vars.yml
```

El playbook exige `pong`, comprueba la edición, el grupo de trabajo, el
adaptador, la ausencia de rutas por defecto y el listener HTTPS. También
comprueba que AD DS y DNS siguen sin instalar. El archivo de variables de
WinRM tiene permisos `0600` y debe permanecer en el anfitrión o guardarse
en el Vault privado correspondiente.

## Capturar la caja local

Después de verificar WinRM, apaga ordenadamente el candidato. El
empaquetador verifica que el dominio esté apagado y que el disco sea el
del candidato de este repositorio. Genera la caja en
`artefactos/windows/windows2025-libvirt-local.box` y su SHA-256.

```sh
virsh -c qemu:///system change-media banco-litoral-iac-bsr-windows01 sdb --eject --live --config
virsh -c qemu:///system change-media banco-litoral-iac-bsr-windows01 sdc --eject --live --config
virsh -c qemu:///system shutdown banco-litoral-iac-bsr-windows01 --mode agent
# Esperar a que domstate informe que el dominio está apagado.
python3 aprovisionamiento/empaquetar_windows_kvm.py
```

La caja local conserva la identidad, IP y secretos de esta instalación.
Es un respaldo privado anterior a AD, con una sola instancia activa por
IP. Para otro anfitrión, el procedimiento desde ISO genera credenciales y
certificados propios. Una caja genérica para distribución requeriría un
proceso de generalización y validación por separado.

Para registrar la caja en Vagrant se usa el nombre
`banco-litoral/windows2025-local` y el proveedor `libvirt`. En el anfitrión
del ensayo, `aprovisionamiento/Dockerfile.vagrant-windows` añade el cliente
WinRM a una imagen de herramientas separada de la usada para Debian.

En un anfitrión nuevo, registra la caja local y confirma que Vagrant reconoce
el proveedor antes de ejecutar `make up`:

```sh
vagrant box add --name banco-litoral/windows2025-local --provider libvirt \
  artefactos/windows/windows2025-libvirt-local.box
vagrant box list
```

## Evidencia del ensayo local

El 12 de diciembre de 2026 Ansible recibió `pong` por WinRM HTTPS con
certificado validado. El invitado se identificó como Microsoft Windows
Server 2025 Standard Evaluation, compilación `26100.32230`, en `WORKGROUP`.
Se verificaron el adaptador Red Hat VirtIO, el agente QEMU en ejecución,
la IPv4 `192.168.152.20/24`, el listener 5986 limitado al controlador y
la ausencia de rutas por defecto o servicios de AD DS y DNS. El registro
está en `artefactos/evidencias/windows-winrm-validacion-final.log`.
Tras la captura, Windows volvió a arrancar desde su disco SATA con los
dos medios expulsados. Ansible volvió a recibir `pong` con la misma CA.
La evidencia está en `artefactos/evidencias/windows-winrm-reinicio-directo.log`.
La caja pasó la comprobación SHA-256, se registró en Vagrant para
`libvirt` y pasó `vagrant validate`. El registro está en
`artefactos/evidencias/windows-caja-vagrant-validacion.log`.

## Promover el clon y comprobar DNS

Conservar `windows2025-libvirt-local.box` y su manifiesto fuera de Git.
La promoción opera sobre el disco activo del clon. Para iniciarla,
proporcionar la CA WinRM, la contraseña de instalación del clon y el
usuario de conexión inicial `BSR-WINDOWS01\Administrator` mediante
`banco_winrm_usuario_inicial`. Guardar `vault_ad_dsrm_password` en un
archivo local cifrado con Ansible Vault.

```sh
export NO_PROXY=192.168.152.20
a=artefactos/windows/bsr-windows01
(cd artefactos/windows && sha256sum -c windows2025-libvirt-local.box.sha256)
make redes
ansible-playbook -i configuracion/inventories/hosts.yml \
  configuracion/ad-dns.yml --limit bsr-windows01 \
  -e "@$a/winrm-promocion.vars.yml" -e "@$a/vault-ad.yml" \
  --vault-password-file "$a/vault-ad.password"
```

El playbook instala los componentes locales, crea el bosque y solicita el
reinicio del dominio KVM mediante el agente de QEMU. La conexión posterior
usa `BANCOLITORAL\Administrator` y valida la misma CA HTTPS. Para una
ejecución sobre el controlador ya promovido, usar ese usuario como
`banco_winrm_usuario_inicial`. La contraseña DSRM se usa para recuperación
de AD. El archivo de contraseña de Vault se mantiene privado.

En BSR-LINUX01 del clon, comprobar el anuncio LDAP y la dirección del
controlador consultando directamente el DNS de Windows:

```sh
host -W 5 -t SRV _ldap._tcp.dc._msdcs.ad.bancolitoral.lab 192.168.152.20
host -W 5 -t A bsr-windows01.ad.bancolitoral.lab 192.168.152.20
```

El SRV esperado apunta a `bsr-windows01.ad.bancolitoral.lab.` en el puerto
389 y el registro A devuelve `192.168.152.20`.

La consulta del 12 de diciembre de 2026 desde BSR-LINUX01 devolvió el
controlador con prioridad `0`, peso `100` y puerto `389`. Los registros
del ensayo están en `artefactos/evidencias/windows-ad-promocion-kvm.log`,
`artefactos/evidencias/windows-ad-winrm-dominio.log` y
`artefactos/evidencias/linux01-dns-ad-kvm.log`. La suma SHA-256 de la caja
previa coincidió antes y después de la promoción.

La revalidación posterior confirmó WinRM HTTPS con `BANCOLITORAL\Administrator`
y cotejó desde BSR-LINUX01 tanto el SRV como los registros A de Windows01 y
Linux01. Los resultados están en
`artefactos/evidencias/windows-ad-winrm-revalidacion.log` y
`artefactos/evidencias/linux01-dns-ad-revalidacion.log`.
## Unión de BSR-LINUX01 al dominio

El playbook `configuracion/ad-linux.yml` instala adcli, SSSD y Kerberos
desde el lote offline `artefactos/ad-linux/`. El lote contiene `debs/`,
`paquetes.tar` y `SHA256SUMS`. Prepáralo con el estado de `/var/lib/dpkg/status`
de la Debian y las dependencias de `adcli`, `sssd-ad`, `sssd-tools`,
`libnss-sss`, `libpam-sss` y `krb5-user` mediante el mismo flujo APT offline
que se usa para Docker y Zabbix.

Desde la raíz del repositorio, crea la cuenta de prueba en KVM con el
inventario y las credenciales de WinRM. Aplica después el playbook de unión
con la clave SSH de la Debian y una huella SSH comprobada:

```sh
ansible-playbook -i configuracion/inventories/hosts.yml configuracion/ad-usuario-prueba.yml \
  -e @artefactos/windows/bsr-windows01/winrm-dominio.vars.yml
ansible-playbook -i configuracion/inventories/hosts.yml configuracion/ad-linux.yml \
  -u debian --private-key artefactos/cajas/piloto_ed25519
sh aprovisionamiento/verificar_ad_linux.sh
```

Ansible usa la contraseña del archivo privado de WinRM para la unión inicial.
La variable `banco_ad_clave_union` permite usar otra credencial de unión y
`banco_ad_usuario_union` cambia la cuenta. El playbook comprueba la clave de
máquina antes de intentar unir de nuevo el nodo. La contraseña de
`usuario.prueba` se guarda en `artefactos/ad-linux/usuario-prueba.password`
con permisos `0600`. Una cuenta existente conserva su contraseña.

El 12 de diciembre de 2026 se comprobó el acceso de
`usuario.prueba@ad.bancolitoral.lab` mediante una conexión SSH exclusiva
por contraseña y el de `debian` mediante una conexión nueva por clave. El
registro es `artefactos/evidencias/ad-linux-ssh-kvm.log`.
