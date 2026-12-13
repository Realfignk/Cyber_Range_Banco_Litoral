# Estado para probar un clon limpio

Actualizado: 13 de diciembre de 2026.

## Resultado de la revisión

La automatización del rango y sus configuraciones están en Git. El lote NFS
está completo: contiene ocho paquetes para Debian 13 amd64, incluidos
`nfs-common`, `nfs-kernel-server`, `rpcbind` y dependencias. El SHA-256 del
TAR coincide con su manifiesto. Los TAR de NFS y de las imágenes de
Utilidades01 están administrados con Git LFS.

En el árbol de trabajo actual pasaron:

- `make validar`: sintaxis de playbooks y Compose, e inventario de seis VMs.
- `make preflight`: existencia de los lotes NFS y Utilidades01 y SHA-256 NFS.
- `ruby -c Vagrantfile`.
- `python3 aprovisionamiento/validar_redes.py --libvirt` validó la definición
  de las redes cuando se ejecutó previamente en el anfitrión KVM.

Para ejecutar `make validar` en este entorno fue necesario dirigir los
temporales de Ansible a `/tmp`, porque no permite escribir en `~/.ansible`.
`vagrant validate` no pudo completarse aquí: el Vagrant instalado intenta
escribir su archivo global de plugins bajo `/usr/share/vagrant-plugins`, una
ruta de solo lectura en este entorno. No es una falla de sintaxis de
`Vagrantfile`; Ruby sí lo analizó correctamente.

La validación estática no equivale a levantar el rango. La prueba anterior de
un clon limpio se detuvo antes de crear VMs porque no tenía la ISO de
cloud-init ni la caja Debian local. Desde entonces se completó y versionó el
lote NFS, pero todavía no se ha repetido el despliegue completo desde un clon
nuevo.

## Qué contiene Git y qué debe prepararse por separado

El repositorio contiene los playbooks, el inventario, las definiciones de red,
Compose y la documentación. Git LFS distribuye las imágenes de Utilidades01 y
el lote NFS. Antes de clonar, publicar los commits y objetos LFS locales. En
el clon, instalar Git LFS y ejecutar `git lfs pull`.

Los insumos ignorados por Git que hacen falta para un despliegue integral son:

- Caja Debian, ISO de cloud-init, paquete de QEMU Guest Agent y claves SSH
  locales para las VMs.
- Paquetes offline de Docker y Zabbix, imágenes base y ruedas Python de
  BankSec, y certificados/secretos locales de la aplicación.
- ISO/controladores y credenciales/certificados de WinRM para Windows
  Server 2025. La ISO licenciada y las claves no se suben al repositorio.
- Paquetes offline de Zabbix y credenciales locales; los materiales OSINT de
  BL-01/BL-14 y el simulador benigno de BL-13 ya están versionados con sus
  manifiestos.
- Binario MediaMTX y archivo privado `artefactos/camara/camara.yml` con
  IP, usuario, contraseña, puerto y ruta RTSP. El archivo debe tener modo
  `0600`. Antes de llenarlo, probar la URL completa en VLC desde la red de la
  cámara y confirmar que muestra vídeo.

Los artefactos del árbol actual pueden existir en el anfitrión aunque no se
incluyan en un clon de Git. No copiar `artefactos/` completo al repositorio:
contiene credenciales, claves privadas, medios licenciados, cajas, discos,
certificados privados y evidencias.

## Pendientes para cerrar el ensayo integral

1. Publicar los commits locales y los objetos LFS pendientes en `origin/main`.
2. Preparar los insumos locales enumerados arriba y verificar sus manifiestos.
3. Descargar un clon nuevo, ejecutar `git lfs pull`, `make validar` y
   `make preflight`.
4. Ejecutar `make up-linux01` y continuar por etapas; después probar `make up`
   para iniciar y aprovisionar las seis VMs en serie. Guardar un registro por
   etapa y verificar BankSec, AD/DNS, Zabbix, OSINT, NFS y los servicios de
   Utilidades01/02.
5. Para BL-16, conectar el segundo adaptador de Camera01 al AP dedicado,
   arrancar la cámara y validar RTSP, HLS y autorización desde BankSec. La
   cámara física y el puente no están acreditados desde el clon.
6. BL-12 todavía requiere evidencia funcional reproducible de CWE-770. La
   prueba defensiva sintética existente no cierra ese caso.

La definición de `make up` cubre las seis VMs; cada `make up-<vm>` permite
aprovisionar una individualmente. `make down` destruye VMs y discos, mientras
`make stop` solo las apaga. No ejecutar el ensayo sobre las VMs VMware.
