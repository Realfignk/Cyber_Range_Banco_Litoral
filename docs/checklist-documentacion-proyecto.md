# Revisión de documentación del proyecto

Esta revisión contrasta el repositorio con los entregables del Proyecto
Integrador y la guía de cyber ranges. El inventario describe el estado visible
en el repositorio al 12 de diciembre de 2026. Los casos vulnerables que todavía
están en proceso de carga quedan como pendientes hasta probarlos en KVM.

## Entregables y estado

| Entregable | Estado en el repositorio | Qué falta para cerrarlo |
|---|---|---|
| Ficha técnica del cyber range | Parcial. El README y las guías describen KVM/libvirt, Vagrant, Ansible, Docker, redes, despliegues y algunos servicios | Consolidar en una ficha los nodos, sistema operativo y versión, IP/máscara, servicios y puertos, cuentas señuelo, ubicación de logs y restauración |
| Diagrama de red | Parcial. El inventario declara dos segmentos privados e IPs | Añadir diagrama legible con anfitrión, puentes, segmentos, VMs, IPs, servicios, accesos de administración y cámara física cuando se integre |
| Tipo y capas NICE del range | Parcial. El proyecto combina VMs y prototipo físico, con KVM/libvirt, Vagrant, Ansible y Docker descritos en la guía | Declarar y justificar formalmente «híbrido»; enumerar infraestructura subyacente, hipervisor/virtualización, orquestación y nodos objetivo. Indicar si hay RLMS o que no se usa |
| Automatización e IaC | Parcial. Hay Vagrant, playbooks y Compose, con validación de sintaxis y algunos despliegues ensayados | Documentar desde clon limpio el ciclo completo, credenciales externas, dependencias offline, arranque, comprobación, apagado y destrucción. Probarlo en otro anfitrión |
| Matriz de 16 elementos / 23 casos | Parcial. Está la matriz y hay un estado de casos reportado por el equipo | Tras la carga, corregir filas contra el comportamiento real, fijar referencias CWE/CVE justificadas, objetivo pedagógico, VM, prerequisitos, acceso, evidencia, reinicio y estado verificado |
| Evidencia por caso | Parcial. Hay registros de infraestructura y materiales, más una lista de evidencia pendiente por caso | Guardar por caso fecha, host/IP, versión/hash, configuración relevante, pasos autorizados, resultado, logs/capturas/PCAP y limpieza o restauración. No incluir secretos reales |
| Logs y trazabilidad | Parcial. Zabbix y registros locales están descritos; existen rutas de evidencias fuera del repositorio | Inventariar rutas por VM, retención, sincronización horaria, qué eventos se centralizan y cómo exportarlos para el evaluador |
| Ficha del prototipo físico | Pendiente de completar en la documentación del repositorio | Plataforma y componentes, BOM/costo, diagrama, principio de funcionamiento, firmware/configuración, manual, fotografías, seguridad y resultado de prueba en laboratorio |
| Integración hardware con el range | Pendiente de cámara y validación física | Documentar el punto de integración requerido, conexión, IP/configuración, acceso autorizado, prueba con el prototipo y evidencia. La guía requiere indicar en qué fase del pentest se usó |
| Reglas de compromiso y acceso | No se encontró un documento consolidado en `docs/` | Preparar alcance/IPs, ventanas, técnicas permitidas/prohibidas, datos ficticios, contactos, límites de carga, autorización, manejo de evidencia, parada de emergencia y procedimiento de restauración |
| Plan de prueba del equipo evaluador | Pendiente para el pentest cruzado | Metodología, alcance/restricciones, hipótesis, herramientas aprobadas, criterio de éxito y plan de registro de evidencia |
| Autoevaluación NICE | No se encontró checklist completo en `docs/` | Completar caso de uso, ubicación, nivel operativo, currículo, NICE/PTES/OWASP, evaluación individual/equipo, repetición de escenarios, registro/replay y capacidad de usuarios |
| Reporte técnico del pentest | Es una fase posterior, todavía no realizada según el alcance acordado | Metodología y evidencia por fase, hallazgo-riesgo-PoC-mitigación, CVSS, anexos y uso/evidencia del prototipo |
| Reporte ejecutivo y mitigaciones | Fase posterior al pentest | Resumen para dirección, riesgos priorizados, impacto y roadmap de mitigación |
| Guía de instalación para docente | Parcial. Hay instrucciones para KVM y despliegue de componentes | Probar siguiendo el repositorio desde cero en una máquina limpia, completar faltantes de insumos offline y documentar resultados esperados y resolución de fallos |

## Documentación que ya existe

- `README.md` describe arquitectura, redes, fases de despliegue y pruebas de
  varios servicios.
- `docs/reconstruccion-kvm-docente.md` explica preparación, aprovisionamiento y
  reconstrucción del portal en una instancia de evaluación.
- `docs/windows2025-kvm.md`, `docs/zabbix-kvm.md` y
  `docs/utilidades01-kvm.md` detallan componentes específicos y evidencia de
  ensayos.
- `docs/estado-casos-vulnerables-migracion.md` mantiene los estados informados
  para los 23 casos y qué evidencia falta.
- `docs/configurar-maquinas-ansible.md` explica cómo extender los playbooks.

## Orden recomendado para cerrar la documentación

1. Congelar una copia del estado actual del repositorio antes de incorporar los
   cambios de vulnerabilidades.
2. Terminar la carga y verificación de los casos en KVM. Registrar evidencia
   mientras se prueba cada uno.
3. Actualizar fichas por VM y la matriz con versiones, puertos, cuentas
   señuelo, logs y restauración observados.
4. Completar el diagrama de red, la ficha NICE, la autoevaluación y las reglas
   de compromiso para el equipo evaluador.
5. Repetir la instalación desde un clon limpio y confirmar el procedimiento de
   recuperación.
6. Completar la ficha del prototipo y la prueba de integración física cuando
   la cámara esté disponible.
7. Elaborar el reporte técnico y ejecutivo después del pentest cruzado, con
   hallazgos y mitigaciones basados en evidencia real.

## Criterio de estado

Usar «diseñado» para una propuesta, «cargado» para una configuración copiada,
«verificado» solo cuando exista una prueba repetible en la VM de evaluación y
«restaurado» cuando se haya probado volver al estado previsto. Un archivo de
configuración o una salida de sintaxis de Ansible por sí solos no acreditan el
funcionamiento de una vulnerabilidad.
