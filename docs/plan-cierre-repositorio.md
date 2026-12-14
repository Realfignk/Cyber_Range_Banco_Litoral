# Plan para cerrar el repositorio de Banco Litoral

## Objetivo

Que una persona docente pueda clonar el repositorio, preparar los insumos
indicados, desplegar las seis VMs KVM en redes aisladas, comprobar los casos
del ejercicio y restaurar el laboratorio si un caso deja un servicio
inestable.

El plan se ejecuta por etapas. No conviene empezar una prueba limpia hasta
que estén resueltos los bloqueos de artefactos y automatización de la fase 2.

## Estado de partida

| Área | Estado actual | Cierre requerido |
|---|---|---|
| KVM, Vagrant y Ansible | Inventario de seis VMs y dos redes aisladas; `make up` y objetivos individuales están definidos; `make stop` conserva discos y `make down` los destruye | Completar preflight de insumos locales y probar desde clon limpio |
| BankSec | Portal y MariaDB se reconstruyen desde la fuente versionada | Repetir la suite del portal desde clon limpio y registrar hashes/resultados |
| Utilidades01 | TAR con imágenes BL-04A, BL-04B y BL-08 en Git LFS; playbook carga TAR y Compose | Confirmar que el playbook y sus comprobaciones corresponden a estas imágenes y probar cada servicio |
| BL-15 | Servicio desplegado en Utilidades02 y cliente oficial instalado en Utilidades01; el cliente rechaza la respuesta del servidor | Alinear la respuesta con lo que espera `cliente.bin`, repetir la consulta y guardar PCAP saneado |
| BL-12 | Servicio en contenedor con límites; `/salud` y una petición `/work` respondieron HTTP 200 | Medir degradación acotada y recuperación; el smoke test no acredita CWE-770 |
| BL-16 | Previamente probado en VMware; automatización MediaMTX presente en el repositorio | Mantener el estado histórico; documentar por separado una revalidación KVM si es requisito de entrega |
| Casos Windows | El equipo reporta que BL-05B, BL-06A, BL-07A y BL-11A pasaron en Windows KVM | Adjuntar salidas saneadas y evidencia por caso al paquete de entrega |
| BL-04A/B y BL-08 | El equipo reporta que comprobó las versiones de los servicios | Relacionar versiones con digest y guardar la comprobación reproducible del comportamiento |
| NFS BL-06B | Playbook y lote offline verificado están en el repositorio; el TAR está en Git LFS | Confirmar instalación en Security01 durante la prueba integral del clon |
| Documentación | Guía del evaluador, catálogo, fichas de VMs, reglas de compromiso y documento general del range | Completar evidencia de cada caso, ensayo integral desde clon limpio y reporte posterior a la evaluación |

## Fase 1: congelar y ordenar el cambio actual

1. Confirmar que `consulta-referencias` ejecuta el `cliente.bin` copiado por
   Ansible y que el servicio usa las IP del inventario. El despliegue actual
   deja el servicio activo, pero el cliente rechaza su respuesta; resolver
   esa incompatibilidad antes de cerrar BL-15.
2. Confirmar que `artefactos/utilidades01-base/imagenes.tar` se descarga como
   objeto LFS real y que su manifiesto coincide. No reconstruirlo con
   `make lote-utilidades01` durante esta fase: ese objetivo crea otra revisión
   desde los Dockerfiles del repositorio.
3. Mantener los documentos de estado separados entre casos reportados como
   verificados por el equipo, casos previamente probados en otro entorno y
   evidencia aún pendiente. Adjuntar después las salidas saneadas.
4. Confirmar que no se versionan claves privadas, credenciales reales,
   certificados privados, discos ni evidencia local. Mantener esos materiales
   en un paquete privado con manifiesto SHA-256.
5. Confirmar la revisión en Git y publicarla. El estado actual tiene cambios
   locales sin commit; el TAR LFS ya está versionado.

**Criterio de salida:** un clon nuevo obtiene los archivos rastreados, el
objeto LFS y los documentos sin mezclas de estado anterior.

## Fase 2: cerrar los bloqueos de automatización

1. Preparar una lista única de artefactos requeridos por cada etapa: caja
   Debian, agente QEMU, lotes Docker, wheels e imágenes BankSec, Windows/VirtIO,
   WinRM, AD, Zabbix, NFS, OSINT, BL-13, certificados y MediaMTX.
2. Generar SHA-256 para cada lote y documentar quién lo prepara, si necesita
   Internet en el anfitrión y en qué carpeta local debe quedar.
3. En un clon limpio, ejecutar `git lfs pull` y comprobar
   `artefactos/nfs-offline/SHA256SUMS`. Si cambia la base Debian de Security01,
   regenerar el lote desde un anfitrión conectado con `sudo make nfs-lote`.
   El playbook instala desde el lote local con las fuentes APT deshabilitadas.
4. Revisar las comprobaciones de `utilidades01-base.yml` contra la revisión
   actual de las tres imágenes. Separar una prueba de disponibilidad del
   servicio de la prueba que acredita la versión/CVE del caso.
5. Terminar la instalación de `cliente.bin` en BL-15 y documentar cómo se
   ejecuta el comando desde Utilidades01. No volver al cliente Python como
   cliente oficial.
6. El Makefile ya ejecuta el arranque y los agregadores por nodo en orden,
   y los objetivos `make up-<vm>` limitan Ansible a la VM indicada. Completar
   el preflight con los manifiestos restantes y confirmar qué servicios
   aceptan iniciar cuando no hay cámara física conectada.
7. `make stop` detiene las seis VMs conservando discos y datos. `make down` y
   `make down-<vm>` son destructivos y usan Vagrant para eliminar la VM y sus
   discos; eliminan los datos guardados dentro de esos discos. Conserva aparte los
   snapshots que quieras mantener.
8. Añadir una acción separada de restauración por VM. `make up-linux01` inicia
   y reaplica la configuración idempotente, pero no revierte daños de una
   prueba; la restauración debe seleccionar un snapshot explícitamente.

**Criterio de salida:** los playbooks ya no dependen de APT/Internet invitado,
los requisitos de ejecución están enumerados y no hay discrepancia entre
artefactos y verificadores.

## Fase 3: verificar BL-12 en contenedor aislado

1. Verificar el TAR base LFS y generar la imagen del servicio con
   `make lote-bl12`.
2. Desplegar solamente en BSR-UTILIDADES02 y comprobar `/salud` y el estado
   de la unidad systemd.
3. Antes de una prueba de carga, definir un número fijo de solicitudes y una
   duración breve; mantener los límites de memoria, CPU y procesos del
   contenedor.
4. Capturar línea base, degradación o reinicio del contenedor, recuperación
   del endpoint y estado de las VMs vecinas.
5. Restaurar el snapshot limpio o retirar el contenedor después de la prueba.

**Criterio de salida:** la degradación y la recuperación quedan registradas
sin afectar BankSec, Zabbix ni otros servicios. La QA sintética permanece
documentada como control defensivo separado.

## Fase 4: cerrar BL-16 como integración de hardware

1. Recuperar del VMware original la configuración que sí mostraba el vídeo:
   ruta HLS de Nginx, upstream, encabezados de sesión y configuración de
   MediaMTX. Copiar configuración sin trasladar contraseñas privadas.
2. Sustituir las IP VMware por las del inventario KVM, en particular
   `BSR-CAMERA01 = 192.168.152.40` y HLS `:8888`.
3. Configurar la topología acordada: un segundo adaptador de Camera01 en puente hacia
   un AP dedicado al laboratorio, con la cámara conectada al mismo AP. Ese AP
   debe estar aislado de la red personal/Internet, permitir tráfico entre
   clientes y no entregar una ruta por defecto a Camera01. Mantener separado
   el adaptador KVM de Operación.
4. Confirmar primero el hardware del anfitrión. La documentación de libvirt
   advierte que una interfaz Wi-Fi en modo estación normalmente no se conecta
   a un puente Linux; el puente transparente requiere compatibilidad de
   4-address/WDS en ambos extremos. Si el Wi-Fi del anfitrión no lo permite,
   usar un adaptador Ethernet dedicado conectado a ese AP/switch o pasar un
   adaptador Wi-Fi compatible directamente a Camera01. Fuentes: [nota de
   redes de libvirt](https://wiki.libvirt.org/Networking) y [documentación
   de 4-address/WDS de Linux Wireless](https://wireless.docs.kernel.org/en/latest/en/users/documentation/iw.html).
5. Guardar IP, usuario, contraseña, ruta RTSP y hash en el archivo local
   ignorado `artefactos/camara/camara.yml` con modo `0600`; ejecutar el
   agregador `make up-camera01`.
6. Integrar en BankSec la ruta `/camara/` con autorización de sesión y proxy
   HLS. Confirmar empleado autorizado, cliente denegado, anónimo denegado,
   lista HLS y segmento real.
7. Reiniciar BSR-CAMERA01 y comprobar que systemd restablece MediaMTX y que
   el flujo vuelve a estar disponible. Documentar también el caso de cámara
   apagada o fuera de alcance.

**Criterio de salida:** el vídeo se reproduce desde el portal KVM con la
cuenta autorizada, las otras sesiones se bloquean y el servicio vuelve tras
un reinicio de la VM.

## Fase 5: preparar la reconstrucción limpia

1. Crear una copia nueva del repositorio en otra ruta y ejecutar la descarga
   de LFS. El repositorio será el paquete ejecutable del laboratorio; la
   documentación será el único material adicional que se entrega al docente.
2. Preparar el anfitrión desde los requisitos del evaluador. Confirmar KVM,
   libvirt, Vagrant, colecciones Ansible, espacio y memoria.
3. Crear las dos redes aisladas y validar subred, MAC, gateway y reenvío antes
   de encender máquinas.
4. Crear primero BSR-LINUX01 y comprobar BankSec/MariaDB. Después iniciar
   Windows/AD, Security/Zabbix, Utilidades01/02 y Camera01 en etapas.
5. Aplicar configuraciones por VM con sus credenciales/llaves y registrar el
   resultado de cada playbook.
6. Ejecutar verificaciones funcionales de los casos desde el equipo evaluador
   o una VM de prueba conectada solo al segmento de Operación/Utilidades que
   corresponda.
7. Apagar una copia de prueba, restaurarla desde snapshot/caja y repetir las
   comprobaciones que validan recuperación.

Usa esta cobertura para que no queden casos fuera de la repetición final:

| Grupo | Casos y ubicación prevista | Evidencia de cierre |
|---|---|---|
| OSINT y señuelos | BL-01/BL-14 en Security01; pistas relacionadas con BL-02B, BL-03A, BL-03B y BL-07B en BankSec | URL/HTTP, SHA-256, metadatos y correo ficticio; respuesta esperada del participante para BL-14 |
| Portal | BL-02A, BL-02B, BL-03A, BL-03B y BL-07B en BSR-LINUX01 | cuenta/rol usado, solicitud, resultado esperado, log de auditoría y hash de la imagen del portal |
| Aplicaciones/servicios con CVE | BL-04A, BL-04B y BL-08 en contenedores de Utilidades01 | ID de imagen, versión del servicio, escaneo/diagnóstico autorizado y comprobación observable |
| Linux/Windows | BL-05A y BL-11B en Linux01; BL-05B, BL-07A y BL-11A en Windows01 | configuración y permisos, identidad efectiva, logs y resultado controlado |
| Acceso entre nodos | BL-06A entre Windows01/Linux01; BL-06B en NFS de Security01; BL-15 entre Utilidades01/02 | ACL/llaves o exportación, IP origen/destino y evidencia de acceso/paquete en tránsito |
| Utilidades02 | BL-09, BL-10 y BL-13 | hash/configuración de rootkit y restauración; diagnóstico del binario sin explotación; análisis estático y alerta del simulador benigno |
| Disponibilidad | BL-12 en servicio aislado | recurso limitado, degradación medible, protección del anfitrión y recuperación |
| Hardware | BL-16 con cámara física y Camera01 | conexión, reproducción HLS y autorización por rol, con reinicio y recuperación |

La matriz completa debe señalar en cada caso `implementado`, `verificado KVM`,
`documental` o `pendiente`, y enlazar la evidencia guardada.

**Criterio de salida:** los seis nodos y casos previstos se recrean desde el
clon y los artefactos documentados, y se restaura al menos una vez cada clase
de estado persistente (VM, contenedor y volumen de base de datos).

## Fase 6: empaquetar y entregar

1. Publicar el código en Git y distribuir los artefactos grandes mediante
   Git LFS o un paquete de descarga separado. No incluir discos de VM ni
   secretos.
2. Entregar el manifiesto de SHA-256, la guía del evaluador, prerequisitos,
   orden de arranque, credenciales ficticias permitidas, comandos de prueba,
   recuperación y contactos/responsables.
3. Etiquetar una versión de entrega y guardar la salida de una prueba desde
   clon limpio como evidencia de reproducibilidad.
4. Marcar cada caso como `implementado`, `verificado KVM`, `documental` o
   `pendiente`; no equiparar “playbook sin error” con “vulnerabilidad
   demostrada”.

## Decisiones acordadas

1. **BL-12:** su ubicación definitiva es BSR-UTILIDADES02. El servicio,
   contenedor limitado y lote offline están definidos; falta probar el
   despliegue desde clon limpio y guardar evidencia de degradación y recuperación.
2. **BL-16:** Camera01 tendrá un segundo adaptador opcional en puente/macvtap
   hacia el AP dedicado, con la cámara en el mismo AP. La plantilla HTTPS ya
   protege `/camara/` y reenvía HLS a MediaMTX; falta configurar la interfaz
   del AP y verificar el flujo físico.
3. **Entrega:** el repositorio contiene código, playbooks y los artefactos de
   laboratorio seleccionados; al docente se le entrega la documentación.
   Medios licenciados, secretos y discos/cajas generadas siguen fuera de Git.
4. **Automatización:** `make up` levanta las seis VMs y configura sus servicios.
   `make up-<vm>` aprovisiona una VM individual. `make stop` conserva discos;
   `make down` y `make down-<vm>` eliminan VMs y discos; los snapshots asociados
   pueden perderse. La restauración desde una copia de snapshot es separada.

## Orden recomendado de trabajo

Empezar por las **Fases 1 y 2**: ordenar los cambios actuales, comprobar el
TAR LFS y cerrar los bloqueos offline. BL-12 ya está integrado; queda su
verificación funcional en clon limpio. Después probar la topología física de
BL-16 y ejecutar la prueba integral desde otro clon.
