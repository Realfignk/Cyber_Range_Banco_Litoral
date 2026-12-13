# Revisión para probar un clon limpio

Fecha de revisión: 13 de diciembre de 2026.

## Qué se validó

- `make validar`: inventario de seis nodos, sintaxis de los playbooks y
  configuración de Compose.
- `vagrant validate`: Vagrantfile válido.
- `python3 aprovisionamiento/validar_redes.py --libvirt`: las redes de
  Operación (`192.168.152.0/24`) y Utilidades (`192.168.153.0/24`) coinciden
  con el inventario y libvirt las marca aisladas.
- Se descargó un clon nuevo desde GitHub y coincidió con el `main` publicado.
  Git LFS entregó la imagen de Utilidades01 completa (435 MiB); `make validar`
  también pasó desde ese clon.
- `make up` desde el clon validó las redes y se detuvo antes de Vagrant porque
  no existe `artefactos/cajas/piloto-cidata-agente.iso` en la descarga.
- Despliegue actual de BankSec en BSR-LINUX01: `/health` y `/health/db`
  respondieron correctamente por HTTPS y desde el proxy interno. El sembrador
  creó siete cuentas ficticias y la ejecución final de Ansible terminó con
  `failed=0`.

El acceso al hipervisor mostró los seis dominios principales definidos. Al
terminar esta revisión, solo BSR-LINUX01 estaba encendida; Security01,
Windows01, Camera01, Utilidades01 y Utilidades02 estaban apagadas. Esto es el
estado de ejecución actual, no una afirmación de que no conserven discos o
configuración.

## Configuración y casos que ya tienen evidencia en KVM

| Área | Qué existe o se verificó | Límite de la evidencia actual |
|---|---|---|
| BankSec y MariaDB | Código versionado en `contenedores/banksec/portal/`; imagen reconstruida offline; login, cuentas ficticias, `/health` y `/health/db` verificados en BSR-LINUX01. | Los chequeos de salud y login no demuestran por sí solos cada vulnerabilidad web. BL-02A, BL-02B, BL-03A, BL-03B y BL-07B requieren pruebas funcionales y evidencias por caso. |
| BL-01 y BL-14 | Panel OSINT publicado en Security01; cuatro materiales respondieron HTTP 200 y sus SHA-256 coincidieron. | Los materiales están bajo `artefactos/osint/`, fuera de Git; deben entregarse como lote o incorporarse como materiales ficticios versionados. Falta cerrar la rúbrica de BL-14. |
| AD, DNS y acceso Linux | Evidencia previa de AD/DNS en Windows01, unión de Linux01 y login SSH de `usuario.prueba`. | Windows01 y Security01 están apagadas ahora; para repetir se requieren la caja, el ISO autorizado y credenciales locales. |
| Zabbix | Evidencia de métricas de Linux y Windows y de avisos locales de apertura y recuperación. | Los paquetes y secretos de Zabbix son locales y están excluidos de Git; deben prepararse según `docs/zabbix-kvm.md`. |
| Utilidades01 | El lote LFS `artefactos/utilidades01-base/imagenes.tar` fue actualizado para los casos BL-04A, BL-04B y BL-08; el playbook lo carga por hash e ID. | La verificación anterior correspondía a imágenes base. Falta repetir el despliegue desde el LFS actual en un clon KVM y obtener evidencia de versión/función para cada servicio. |
| BL-12 y BL-13 | La prueba defensiva de BL-12 respondió 503 al exceso, mantuvo `/health` y recuperó el cupo. El simulador benigno de BL-13 generó indicador y eventos de Zabbix. | El caso funcional de CWE-770 para BL-12 sigue pendiente. Los materiales ejecutables de BL-13 están en `artefactos/registro-local/`, fuera de Git. |
| BL-15 | El servidor Python/systemd y el cliente `cliente.bin` están versionados/configurados para el inventario del clon; la prueba anterior en VMware usó el binario oficial según el equipo. | Aplicar el rol actualizado en KVM y guardar la captura/análisis del tráfico en claro. |
| Configuración adicional | Hay playbooks en `configuracion/maquinas/` para Linux, Windows y NFS; se corrigieron las rutas fuente de archivos y el usuario de Utilidades02 a `debian`. | No se encontró evidencia de que `configuracion/configurar-maquinas.yml` se haya aplicado al clon principal. El playbook de Security01 ya usa el procedimiento offline; todavía falta generar y versionar `artefactos/nfs-offline/nfs-debs.tar` con `sudo make nfs-lote`. |
| BL-16 | VM Camera01 y automatización base disponibles. | La cámara física, la red Wi-Fi del prototipo y la validación de video quedan pendientes. |

El estado reportado originalmente antes de migrar los casos está en
[`estado-casos-vulnerables-migracion.md`](estado-casos-vulnerables-migracion.md).
No debe interpretarse como resultado de una prueba funcional en el clon.

## Qué recibe un clon de Git y qué queda fuera

`artefactos/` ocupa aproximadamente 38 GiB en este anfitrión y está excluido
de Git en su mayor parte. No se debe copiar la carpeta completa a GitHub:
contiene cajas y discos de VM, ISOs, evidencias, claves privadas, certificados,
credenciales, paquetes offline y lotes de imágenes. La excepción versionada es
`artefactos/utilidades01-base/imagenes.tar`, administrada con Git LFS.

Un clon que solo descargue Git todavía necesita preparar los insumos locales:

- Caja Debian 13, paquete `qemu-guest-agent`, ISO cloud-init y claves de cada
  nodo. Las cajas e ISOs no se incluyen.
- ISO/caja local de Windows Server 2025, controladores VirtIO, credenciales
  WinRM y certificado de laboratorio.
- Paquetes Docker, Nginx y dependencias para las Debian aisladas.
- Imágenes base de Docker y ruedas Python para construir BankSec offline.
- Certificados y claves TLS generados para el clon.
- Lotes Zabbix y NFS necesarios para instalar en Debian sin Internet.
- Material OSINT de `artefactos/osint/` y materiales de BL-13 de
  `artefactos/registro-local/`.

Las guías existentes contienen procedimientos de preparación para varios de
estos lotes. Antes de empezar el clon, instalar Git LFS (`git lfs install`) y
obtener el lote rastreado con `git lfs pull`. Verificar cada paquete mediante
su manifiesto SHA-256. No incluir claves privadas, contraseñas, discos, cajas
ni evidencia en el repositorio.

## Bloqueos para la prueba desde GitHub

1. El clon descargado no tiene la caja Debian ni la ISO de cloud-init; `make up`
   falla antes de crear una VM. Hace falta seguir la sección “Caja local Debian
   13” de `README.md` y generar los artefactos por nodo.
2. `artefactos/` del clon solo contiene el archivo rastreado por LFS. Para
   desplegar BankSec, Zabbix, OSINT, Windows y los servicios aislados hacen
   falta paquetes, ruedas, certificados, cajas/ISO y materiales indicados en
   las guías. Las claves, credenciales, discos, evidencias e ISO de Windows
   deben prepararse localmente, no subirse a Git.
3. No hay un comando único para levantar las seis VMs. `make up` arranca solo
   BSR-LINUX01; el ensayo secuencial está descrito en
   [`ensayo-seis-vms-kvm.md`](ensayo-seis-vms-kvm.md).
4. Se necesita un paquete offline para NFS antes de aplicar el playbook de
   Security01 que crea BL-06B.
5. Los perfiles de cámara y Windows requieren insumos privados o físicos;
   tampoco se deben arrancar todos los nodos simultáneamente por el consumo de
   RAM.

La descarga y validación estática desde GitHub ya están probadas. El siguiente
paso es preparar los artefactos locales del primer nodo y ejecutar `make up`
desde el clon temporal. Después se podrá continuar con el ensayo de seis VMs
por etapas, usando una red y un prefijo de dominios exclusivos del clon y sin
modificar VMware.
