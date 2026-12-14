# Estado de los casos del cyber range

Actualizado: 14 de diciembre de 2026. Este registro distingue la
configuración presente, las pruebas comunicadas por el equipo y la evidencia
que aún falta guardar. “Verificado por el equipo” es una confirmación reportada
por sus integrantes; no implica que una captura o log ya esté archivado en el
repositorio. No se consideran verificados los casos restantes por el solo hecho
de que su playbook pase.

| Caso | Debilidad o actividad | Referencia | Estado actual | Qué falta para cerrar documentalmente |
|---|---|---|---|---|
| BL-01 | Materiales ficticios de OSINT interno | Documental | Materiales previamente comprobados en una copia restaurada; pendiente repetir en KVM | Respuesta HTTP, hashes y localización de indicios desde la red de evaluación KVM. |
| BL-02A | Autorización incorrecta entre roles o recursos | CWE-862 propuesta | Pendiente | Evidencia de acceso como cliente y respuesta del recurso reservado al auditor. |
| BL-02B | XSS en resumen de clientes | CWE-79 | Pendiente | Pista publicada, solicitud, respuesta y resultado en navegador con cuenta ficticia. |
| BL-03A | Inyección de comandos desde diagnóstico de red | CWE-78 | Pendiente | Ruta/pista, prueba acotada, salida y registro de auditoría. |
| BL-03B | Inyección de comandos desde búsqueda de auditoría | CWE-78 | Pendiente | Pista CSS, resultado controlado y log relacionado. |
| BL-04A | Aplicación con Log4Shell | CVE-2021-44228 | Versión comprobada por el equipo; evidencia del caso pendiente | Digest, versión efectiva y prueba no destructiva documentada. |
| BL-04B | Servicio asociado a Heartbleed | CVE-2014-0160 | Versión comprobada por el equipo; evidencia del caso pendiente | Digest, versión efectiva y comprobación documentada. |
| BL-05A | `banksec_ops` puede ejecutar `journalctl` mediante sudo | CWE-269 propuesta | Pendiente | `sudo -l`, regla instalada y evidencia de prueba autorizada en Linux01. |
| BL-05B | Servicio Windows con ruta no entrecomillada y ACL amplia | CWE-428 / CWE-732, según el aspecto evaluado | Verificado por el equipo en Windows KVM | Incorporar configuración del servicio, ACL y salida saneada de la prueba. |
| BL-06A | Clave de cuenta de mantenimiento compartida entre Windows y Linux | CWE-321 propuesta | Verificado por el equipo en Windows/Linux KVM | Incorporar evidencia de permisos/autenticación; nunca adjuntar la clave privada. |
| BL-06B | Exportación NFS con conservación de privilegios root | CWE-732 o CWE-250, según el énfasis | Pendiente | Exportación, montaje y evidencia de identidad/permisos en ambos nodos. |
| BL-07A | Cuenta de dominio sin preautenticación Kerberos | CWE-287 propuesta | Verificado por el equipo en Windows KVM | Adjuntar atributo y evidencia saneada de la prueba aprobada. |
| BL-07B | Credenciales ficticias expuestas mediante pista OSINT | CWE-798 | Pendiente | Verificar `robots.txt`, pista y autenticación en el clon. |
| BL-08 | Servicio FTP asociado a vsftpd 2.3.4 | CVE-2011-2523 | Versión comprobada por el equipo; evidencia del caso pendiente | Digest y salida de identificación de versión, además de una prueba no destructiva. |
| BL-09 | Biblioteca de usuario cargada mediante `ld.so.preload` | CWE-706 propuesta | Pendiente | Hash, archivo de preload, diferencia observable y procedimiento de limpieza. |
| BL-10 | Programa C susceptible a desbordamiento; alcance limitado a diagnóstico de fallo | CWE-120 | Pendiente | Hash, compilador/artefacto y diagnóstico reproducible; no requiere explotación. |
| BL-11A | Tarea Windows privilegiada con script modificable | CWE-732 / CWE-250 | Verificado por el equipo en Windows KVM | Adjuntar tarea, ACL y registro de marcador inocuo. |
| BL-11B | Cron privilegiado ejecuta script con permisos excesivos | CWE-732 | Pendiente | Confirmar que cron se ejecuta cada cinco minutos y guardar un registro inocuo. |
| BL-12 | Servicio sin límite funcional suficiente de concurrencia/recursos | CWE-770 propuesta | Smoke test observado; caso funcional pendiente | `/salud` y una petición `/work` respondieron HTTP 200; falta prueba acotada de degradación y recuperación. |
| BL-13 | Simulador benigno para análisis y detección | Comportamiento simulado | Pendiente de artefacto distribuible y alerta | El clon limpio no recibe `ssh.install`, aunque el playbook actual lo requiere. Definir un artefacto seguro que se pueda distribuir y adjuntar evidencia Zabbix. No ejecutar `ssh.install`. |
| BL-14 | Correo ficticio de ingeniería social | Caso documental | Material preparado; evaluación pendiente | Rúbrica, decisión esperada, canal de reporte y resultado del participante. |
| BL-15 | Registro ficticio por TCP sin cifrar | CWE-319 | Pendiente; incompatibilidad cliente-servidor | `cliente.bin` rechaza la respuesta actual del servidor. Alinear protocolo y obtener PCAP saneado. |
| BL-16 | Prueba física de cámara Wi-Fi y protección PMF | Debilidad de configuración/protocolo | Previamente probado | El ensayo previo se conserva como histórico. Repetir y guardar evidencia si se debe acreditar el clon KVM. |

## Reglas para cambiar el estado

- **Configurado:** hay playbook, código o imagen que declara el caso.
- **Smoke test:** el servicio respondió a una comprobación básica; esto no
  demuestra el comportamiento vulnerable o el objetivo completo.
- **Verificado por el equipo:** el equipo reportó una prueba satisfactoria. Se
  conserva como tal hasta que la evidencia se adjunte al paquete de entrega.
- **Previamente probado:** existe una prueba anterior en otro entorno. No se
  atribuye automáticamente a la versión KVM actual.
- **Cerrado:** existe evidencia repetible de la versión evaluada, resultado,
  fecha y recuperación cuando corresponde.
- **Pendiente:** falta la prueba funcional, su evidencia, o ambas.

Las pruebas de Windows para BL-05B, BL-06A, BL-07A y BL-11A se marcan como
verificadas según la confirmación del equipo del 14 de diciembre de 2026. Las
versiones de BL-04A, BL-04B y BL-08 también se reportan comprobadas, pero esa
verificación de versión no acredita por sí sola el comportamiento del caso.

La revisión funcional más reciente de BL-15 confirma que el servidor de
Utilidades02 está activo y responde al protocolo configurado. El cliente oficial
de Utilidades01 no acepta esa respuesta; por lo tanto, el intercambio
cliente-servidor no está cerrado. BL-16 queda como previamente probado, no como
pendiente de prueba histórica.
