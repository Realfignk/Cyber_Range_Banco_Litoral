# BL-06A: acceso SSH compartido entre Windows y Linux

El playbook `configuracion/bl06a-clave-compartida.yml` crea una llave Ed25519
en el nodo de control, configura `mant` como destino SSH en BSR-LINUX01 e
instala el cliente OpenSSH en BSR-WINDOWS01. Copia la clave privada a Windows
para que la cuenta local `mant` pueda autenticarse en Linux. Esta reproducción
representa la exposición intencional de una credencial compartida.

El inventario KVM usa `bsr-linux01` (`192.168.152.10`) y `bsr-windows01`
(`192.168.152.20`). El playbook comprueba esos nombres e IPs antes de cambiar
los equipos. La llave local queda en `artefactos/bl06a/`, excluida de Git. La
contraseña de la cuenta local de Windows se proporciona mediante una variable
cifrada de Ansible Vault llamada `vault_bl06a_password_mant`.

## Antes de aplicar

Comprueba el paquete SSH y que el acceso WinRM de Windows funcione. Si el
cliente OpenSSH no está instalado en Windows, `Add-WindowsCapability` necesitará
que el componente esté disponible localmente o que se proporcione un origen de
Features on Demand compatible. El playbook no activa un servidor SSH en Windows
ni añade una regla de firewall allí; el flujo previsto es Windows hacia Linux.

Revisa los destinos en el inventario y comprueba la sintaxis:

```sh
ANSIBLE_LOCAL_TEMP=/tmp ansible-playbook \
  -i configuracion/inventories/hosts.yml \
  configuracion/bl06a-clave-compartida.yml --syntax-check
```

Después de crear un archivo Vault local con la variable requerida, ejecuta el
playbook en dos etapas. Esto permite conservar la dependencia de la clave
pública generada entre ambas etapas:

```sh
ansible-playbook -i configuracion/inventories/hosts.yml \
  configuracion/bl06a-clave-compartida.yml --limit localhost
ansible-playbook -i configuracion/inventories/hosts.yml \
  configuracion/bl06a-clave-compartida.yml --limit bsr-linux01 \
  -u debian --private-key artefactos/cajas/piloto_ed25519
ansible-playbook -i configuracion/inventories/hosts.yml \
  configuracion/bl06a-clave-compartida.yml --limit bsr-windows01 \
  -e @artefactos/windows/bsr-windows01/winrm-dominio.vars.yml \
  -e @artefactos/bl06a/vault.yml --ask-vault-pass
```

La conexión del playbook a Windows continúa usando WinRM. La llave que copia a
Windows se usa después desde la cuenta `mant` para conectar por SSH a Linux. La
prueba de extremo a extremo debe ejecutarse tras aplicar las tres etapas y
registrar `hostname` e identidad remota, sin incluir el contenido de la llave
privada en las evidencias.

El estado de KVM permanece detenido hasta que se inicien las VMs. Este
playbook solo fue validado sintácticamente y no se ha aplicado.
