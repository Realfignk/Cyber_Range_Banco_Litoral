# Estado de los casos vulnerables para la migración a KVM

Este documento registra el estado comunicado por el equipo antes de cargar las
configuraciones en las VMs KVM. «Presente en VMware» refleja lo informado por
el equipo y no significa que el caso se haya vuelto a comprobar en VMware ni
que ya esté desplegado en KVM. Los estados se deben cambiar después de importar
cada caso y verificarlo en el clon de evaluación.

| Caso | Debilidad descrita | Referencia | Estado reportado | Falta para cerrarlo |
|---|---|---|---|---|
| BL-01 | Material de OSINT interno con metadatos, correo, usuarios, páginas y comentarios ficticios. `robots.txt` dará pistas a BL-03A y BL-07B, el comentario HTML del dashboard a BL-02B y el CSS a BL-03B | Documental | Material preparado; se planea añadir las pistas al sitio | Cargar los materiales y registrar URL, códigos HTTP y SHA-256. Confirmar desde Kali que cada pista esté publicada y sea localizable |
| BL-02A | Un cliente autenticado puede acceder a funciones o datos reservados al auditor | CWE-862, por confirmar con el flujo concreto | Pendiente de cargar | Probar el acceso con cliente y auditor, registrar respuestas y evento de auditoría |
| BL-02B | Inyección de contenido JavaScript en la búsqueda de clientes. Un comentario HTML en el dashboard de empleado señalará la ruta de resumen | CWE-79 | Reportado en VMware; se planea añadir la pista al dashboard | Cargar en KVM y registrar la pista, solicitud, respuesta y comportamiento en navegador con cuenta ficticia |
| BL-03A | Ruta no indexada `/diagnostico/red` ofrece una función de ping cuya entrada permite encadenar comandos del sistema. `robots.txt` dará una pista a la ruta | CWE-78 | Reportado en VMware; se planea añadir la pista a `robots.txt` | Cargar en KVM y registrar la pista, control de acceso, solicitud, salida y auditoría con prueba controlada |
| BL-03B | Búsqueda de auditoría altera una operación de sistema. Una pista en el CSS hará referencia a `/auditor/auditoria/exportado/buscar` | CWE-78 | Reportado en VMware; se planea añadir la pista al CSS | Cargar en KVM y registrar que el CSS publicado contiene la pista, además de la entrada, salida y auditoría de la prueba controlada |
| BL-04A | Servicio con Log4Shell | CVE-2021-44228 | Reportado en VMware | Verificar versión, configuración vulnerable y respuesta del servicio en KVM |
| BL-04B | Servicio con Heartbleed | CVE-2014-0160 | Reportado en VMware | Verificar versión, configuración vulnerable y resultado de una prueba controlada en KVM |
| BL-05A | `banksec_ops` puede abrir `journalctl` como root sin contraseña; el paginador interactivo puede permitir salir del visor con privilegios | CWE-269 (gestión de privilegios) | Reportado en VMware | Cargar en KVM y guardar regla sudoers, `sudo -l`, identidad efectiva y resultado de la prueba autorizada |
| BL-05B | Servicio Windows con ruta no entrecomillada y permisos de escritura excesivos | CWE-428 para búsqueda de ruta; CWE-732 para permisos, revisar cuál se evalúa | Reportado en VMware | Cargar en KVM y guardar configuración del servicio, ACL y evidencia de impacto controlado |
| BL-06A | Clave privada de una cuenta compartida expuesta en otro equipo | CWE-321 es discutible; revisar CWE de protección/exposición de credenciales | Reportado en VMware | Cargar en KVM y guardar propietario, permisos, ubicación de la clave y resultado de autenticación de laboratorio |
| BL-06B | Exportación NFS permite que root del cliente conserve privilegios en el servidor | CWE-732 o CWE-250, según el énfasis del caso | Reportado en VMware | Cargar en KVM y documentar exportación, montaje, identidad efectiva y permisos del recurso |
| BL-07A | Cuenta de dominio configurada sin preautenticación Kerberos | CWE-287 como referencia general; describir la condición Kerberos concreta | Reportado en VMware | Cargar en KVM y guardar atributo de la cuenta y evidencia controlada de solicitud sin credenciales previas |
| BL-07B | Credenciales ficticias incluidas en `robots.txt` como exposición accidental | CWE-798 | Reportado en VMware; se planea incorporar las credenciales como pista OSINT | Cargar en KVM y registrar ubicación, permisos y autenticación con la cuenta ficticia |
| BL-08 | Servicio FTP con versión asociada al backdoor de vsftpd 2.3.4 | CVE-2011-2523 | Reportado en VMware | Cargar en KVM y comprobar versión, servicio aislado y evidencia de detección/impacto autorizada |
| BL-09 | Biblioteca de espacio de usuario mediante `ld.so.preload` oculta nombres marcados | CWE-706 propuesta, requiere confirmar pertinencia | Reportado en VMware | Cargar en KVM y guardar hash, configuración de preload, diferencia de visibilidad y procedimiento de limpieza |
| BL-10 | Programa C susceptible a desbordamiento que termina de forma anormal | CWE-120 | Reportado en VMware; el alcance excluye explotación | Cargar en KVM y guardar fuente o hash del binario, compilador, entrada de prueba y diagnóstico del fallo |
| BL-11A | Tarea programada como SYSTEM ejecuta un script modificable por usuarios sin privilegios | CWE-732 para permisos; CWE-250 para ejecución privilegiada, revisar el principal | Reportado en VMware | Cargar en KVM y guardar tarea, ACL, identidad que modifica y evidencia de ejecución controlada |
| BL-11B | Trabajo cron privilegiado ejecuta un script con permisos excesivos | CWE-732 | Reportado en VMware | Cargar en KVM y guardar cron, propietario/modo del script y evidencia de ejecución controlada |
| BL-12 | Servicio de prueba procesa trabajo sin límite suficiente de concurrencia/recursos | CWE-770 propuesta | Reportado en VMware | Cargar en KVM y guardar configuración, mediciones antes/durante/después y recuperación |
| BL-13 | Simulador benigno crea área de trabajo, copia un archivo de prueba e intenta envío ficticio | Comportamiento simulado, no malware real | Reportado en VMware | Cargar en KVM y guardar hash, análisis estático, registro local y alerta/detección si aplica |
| BL-14 | Correo ficticio usado para evaluar reconocimiento y reporte de señales | Ingeniería social, caso documental | Material preparado | Confirmar publicación en KVM y definir respuesta esperada y rúbrica del participante |
| BL-15 | Servicio TCP intercambia un dato ficticio clasificado como sensible en texto claro | CWE-319 | Reportado en VMware | Cargar en KVM y guardar clasificación ficticia, tráfico capturado en el segmento privado y análisis del contenido |
| BL-16 | Prototipo físico sujeto a tramas de desautenticación y compatibilidad PMF | Debilidad de configuración/protocolo; CWE pendiente de justificar | Prototipo reportado | Prueba física y documentación de configuración, resultado y límites del prototipo |

## Secuencia de cierre

Para cada caso, conservar una copia del estado antes de cargarlo, ejecutar el
playbook limitado a la VM prevista, verificar que el servicio siga en el estado
esperado y completar la evidencia indicada. Registrar fecha, VM, IP, versión o
hash del artefacto, comandos de verificación, resultado y ruta de la evidencia.
El estado «cerrado» requiere una comprobación en KVM; la presencia previa en
VMware por sí sola no acredita el clon.

Las referencias CWE marcadas para revisión son propuestas de clasificación, no
asignaciones finales. En particular, separar la causa técnica de su impacto
cuando un caso combina una configuración débil con ejecución privilegiada.
