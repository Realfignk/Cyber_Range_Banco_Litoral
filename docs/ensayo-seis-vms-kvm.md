# Ensayo de despliegue de seis VMs en KVM

El ensayo usa un clon Git local nuevo, los lotes offline y las cajas
existentes. Los binarios, volúmenes, certificados privados y contraseñas
se preparan en `artefactos/` del clon. El repositorio remoto puede
permanecer vacío durante este ensayo.

Reserva dos redes privadas para el clon. En el ensayo `r1` fueron
`192.168.156.0/24` para Operación y `192.168.157.0/24` para Utilidades.
Configura en el inventario nombres de red, puentes y dominios libvirt
propios. Verifica que no se solapen con rutas del anfitrión. Genera y
valida ambos XML con `make redes-xml` y `virt-xml-validate`. Registra y
arranca únicamente esas redes, y confirma su aislamiento con `make redes`.

## Secuencia de arranque y Ansible

| Etapa | Vagrant | Ansible y comprobación |
|---|---|---|
| 1. Linux01 | Perfil `base`, ISO de cloud-init y clave nueva | `site.yml`, `piloto-docker.yml`, `banksec.yml` con `banksec_portal=true`. Verificar HTTPS, MariaDB y login. |
| 2. Windows01 e identidad | Perfil `windows`, caja previa a la promoción | Verificar IP y certificado nuevo con `preparar_winrm_ensayo.py`, ejecutar `ad-dns.yml` y `ad-usuario-prueba.yml`. Aplicar `ad-linux.yml` a Linux01 y probar los dos accesos SSH. |
| 3. Security01 | Perfil `seguridad`, ISO y clave propias | Docker offline, Zabbix, agentes de Linux y Windows, OSINT y avisos locales. Se puede instalar el servidor primero con `-e zabbix_verificar_agentes=false`. |
| 4. Utilidades01 y 02 | Perfiles `utilidades01` y `utilidades02` | Docker offline en ambas, `utilidades01-base.yml` para HTTPS y `utilidades.yml` para la consulta ficticia entre las dos. |
| 5. Camera01 | Perfil `camara`, ISO y clave propias | Solo Debian base y Docker. La integración con la cámara se verifica aparte. |

Para las Debian, prepara una ISO por nodo con
`aprovisionamiento/preparar_caja_debian.py --solo-iso` y el inventario
del ensayo. El usuario de QEMU debe poder atravesar el directorio donde
están las ISO. Mantén las claves privadas con permisos `0600`. Para
arrancar cada perfil, usa:

```sh
sh aprovisionamiento/vagrant_entrega.sh r1 base validate
sh aprovisionamiento/vagrant_entrega.sh r1 base up
```

El lanzador guarda estado por perfil. `BANCO_VAGRANT_HOME_LOCAL` puede
apuntar al directorio existente que contiene las cajas y plugins locales.
El proveedor obtiene la IPv4 de Windows a través del agente QEMU. Ansible
usa WinRM HTTPS con el certificado del ensayo. La caja Windows actual
es una captura previa a AD y requiere su credencial de instalación
privada. Consulta la [guía de Windows](windows2025-kvm.md) y la
[guía de Zabbix](zabbix-kvm.md) para sus insumos offline.

El ensayo comprueba el arranque desde una copia nueva. Para acreditar
una restauración completa en otro anfitrión también hay que entregar
las cajas y los lotes verificados y repetir esta secuencia allí.

## Resultado de r1

El clon local `f6864c3` completó las cinco etapas con sus seis dominios
KVM. BankSec verificó TLS, CSRF, login y MariaDB. Windows conservó WinRM
HTTPS después de la promoción y Linux aceptó sesiones SSH nuevas con
la cuenta del dominio y con la clave local. Zabbix comprobó métricas de
ambos equipos y los avisos locales 24 y 25. Se verificaron por HTTP y
SHA-256 los cuatro materiales OSINT y la consigna. Las dos Utilidades
completaron la consulta ficticia, y Camera01 arrancó con Docker y
Compose, cero imágenes y cero contenedores.

Para la continuación se usó Docker Compose con rutas absolutas y `sudo`
porque el directorio de BankSec es privado. Al finalizar se conservaron
los seis discos de ensayo. Utilidades01 y Utilidades02 quedaron apagadas
para liberar RAM. El resumen está en `00-resumen-ensayo-r1.log` dentro
del directorio de evidencias del clon.
