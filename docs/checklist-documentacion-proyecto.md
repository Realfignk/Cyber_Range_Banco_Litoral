# Checklist de documentación del cyber range

Actualizado: 14 de diciembre de 2026. Este checklist cubre el cyber range y
su evaluación. La ficha documental del prototipo físico está terminada por
separado y no se vuelve a desarrollar aquí.

| Entregable | Estado | Trabajo restante |
|---|---|---|
| Arquitectura y tipo de range | Documentado en `documentacion-cyber-range.md` y `fichas-tecnicas-vms.md` | Confirmar las interfaces reales después de la instalación limpia, en especial el segundo adaptador de Camera01. |
| Direccionamiento, servicios y VMs | Inventario, topología y fichas documentados | Completar evidencia observada de versiones, puertos y estado por VM en el paquete de entrega. |
| Automatización e IaC | Vagrant/libvirt, Ansible, Compose y objetivos Make están documentados | Completar un `make up` desde clon limpio con todos los insumos y guardar salida por etapa. |
| Preparación offline | README identifica cajas, artefactos, Git LFS, paquetes y secretos externos | Validar en el clon limpio que cada lote LFS/local corresponda a los manifiestos publicados. |
| Catálogo y matriz de los 23 casos | Catálogo técnico y estado por caso presentes | Adjuntar evidencia de cierre; no cambiar pendientes a verificados por tener playbook o smoke test. |
| Pruebas Windows | El equipo reporta éxito para BL-05B, BL-06A, BL-07A y BL-11A | Guardar salidas saneadas de configuración y prueba en el paquete de evidencia. |
| BL-04A, BL-04B y BL-08 | El equipo reporta que las versiones fueron comprobadas | Asociar versiones a digests y documentar una comprobación del comportamiento por servicio. |
| BL-12 | Imagen, contenedor y servicio desplegados; smoke test de `/salud` y `/work` respondido | Medir degradación acotada y recuperación dentro de la VM/servicio aislado y conservar datos antes/durante/después. |
| BL-13 | Simulador y documentación estática presentes | Confirmar la evidencia de alerta y recuperación de Zabbix. `ssh.install` queda para análisis estático y no se ejecuta. |
| BL-15 | Servicio activo, pero cliente oficial rechaza la respuesta | Alinear cliente y servidor; luego guardar una captura limitada al segmento de utilidades y sanear el PCAP. |
| BL-16 | Previamente probado en el entorno anterior | Registrar aparte la integración y cualquier revalidación en KVM si se requiere. |
| Reglas de compromiso | Se documentan en `reglas-de-compromiso.md` | Añadir fechas, contacto responsable y ventana de evaluación cuando se acuerden. |
| Evidencia y trazabilidad | Rutas y formatos de origen descritos | Acordar un destino único, control de acceso y retención para la evidencia entregable. |
| Alineación NICE | Capas de herramienta y competencias descritas de forma funcional | Hacer el mapeo formal a las versiones vigentes del NICE Framework y al currículo si el entregable académico lo exige. |
| Reporte técnico y ejecutivo del pentest | Pendiente de la evaluación cruzada | Preparar los reportes después de recibir hallazgos y evidencia del equipo evaluador. |
| Documentación del prototipo | Completa fuera de este paquete de documentación del range, según el equipo | Incorporarla como anexo separado a la entrega académica, si corresponde. |

## Criterios de estado

- **Documentado:** existe una descripción para que otra persona entienda el
  diseño o el procedimiento.
- **Desplegado:** la configuración o artefacto se aplicó a una VM o servicio.
- **Smoke test:** responde una comprobación básica, sin acreditar el caso.
- **Verificado por el equipo:** el equipo informa que la prueba pasó; archivar
  la evidencia antes de usar “cerrado”.
- **Previamente probado:** el caso funcionó en una ejecución anterior o en otro
  hipervisor; no se generaliza al clon KVM.
- **Cerrado:** una evidencia repetible identifica entorno, fecha, artefacto,
  resultado y recuperación.
