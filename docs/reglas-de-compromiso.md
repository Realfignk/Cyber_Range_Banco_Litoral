# Reglas de compromiso del cyber range Banco Litoral

## Autorización y objetivo

Estas reglas rigen la evaluación del laboratorio ficticio Banco Litoral. Solo
puede probarse la infraestructura preparada para el ejercicio y solo durante
la ventana autorizada por el equipo responsable. El propósito es identificar,
demostrar de forma acotada y reportar debilidades, no mantener acceso ni
afectar sistemas externos.

**Responsable y contacto durante la prueba:** pendiente de completar antes de
la evaluación.

**Ventana autorizada:** pendiente de acordar.

## Alcance técnico

| Red | Alcance | Notas |
|---|---|---|
| Operación | `192.168.152.0/24` | Linux01 `.10`, Windows01 `.20`, Security01 `.30`, Camera01 `.40`. |
| Utilidades | `192.168.153.0/24` | Utilidades01 `.10` y Utilidades02 `.11`. |
| Hardware BL-16 | AP y cámara de laboratorio | Fuera de alcance hasta que el equipo habilite por escrito la interfaz puente y confirme que el AP es dedicado. El estado del caso es “previamente probado”. |

No se autoriza escanear, autenticar ni enviar tráfico a otras redes, Internet,
infraestructura personal, redes bancarias reales o direcciones distintas de las
indicadas. Una ruta o IP presente en material ficticio no amplía el alcance.

## Actividades permitidas

- Descubrimiento y enumeración de servicios en las dos subredes autorizadas,
  con tasa moderada y sin técnicas de evasión.
- Revisión de páginas, archivos OSINT y configuraciones que el ejercicio
  publique deliberadamente.
- Pruebas de autorización y autenticación con cuentas ficticias entregadas
  para el laboratorio.
- Validaciones no destructivas de versiones y configuraciones vulnerables.
- Captura pasiva de BL-15 solo en `192.168.153.0/24`, usando exclusivamente
  el registro ficticio del ejercicio.
- Pruebas de disponibilidad únicamente contra BL-12, dentro de límites,
  duración y cantidad de concurrencia aprobados por el responsable.
- Revisión estática de artefactos de BL-13. `ssh.install` no se ejecuta.
- Comprobación de logs, eventos y alertas defensivas en Security01.

## Actividades no permitidas

- Probar cualquier dirección fuera del inventario del laboratorio.
- Usar credenciales, datos personales, claves o tokens reales.
- Ejecutar `ssh.install`, cargas descargadas, ransomware, propagación,
  persistencia, robo de credenciales o movimiento fuera de las VMs del rango.
- Explotar BL-10 más allá del diagnóstico acotado acordado. No se requiere
  obtener control de flujo, shellcode ni ejecución de comandos.
- Ejecutar cargas de disponibilidad contra BankSec, Zabbix, AD/DNS, servicios
  de otros casos, redes del anfitrión o equipos del otro grupo.
- Alterar evidencia, borrar logs, cambiar el reloj, desactivar controles o
  cambiar redes/ACL sin aprobación del responsable.
- Conectar Camera01 en modo puente al AP hasta confirmar el SSID físico y la
  autorización de esa prueba.

## Condiciones previas

Antes de cada sesión, el evaluador debe registrar:

1. Fecha, integrantes, equipo de control, revisión Git y entorno/hipervisor.
2. VMs encendidas, IPs, estado inicial de servicios y almacenamiento.
3. Cuentas ficticias entregadas y roles habilitados, sin escribir contraseñas
   en capturas o reportes.
4. Confirmación de que las redes libvirt son privadas y no tienen una ruta
   externa. Verificar la interfaz física por separado si BL-16 entra en alcance.
5. Límite de frecuencia y duración para las comprobaciones de disponibilidad.
   Si no se acordó un límite, no se ejecuta esa prueba.
6. Ruta protegida donde se guardará la evidencia y quién podrá leerla.

## Evidencia

Por hallazgo, conservar fecha/hora, caso, host/IP, versión o digest, cuenta y
rol usado, pasos de validación, respuesta observada, log relacionado, impacto
acotado y recomendación. Para PCAPs, filtrar el intervalo necesario y
comprobar que solo contengan valores ficticios. Redactar cookies, contraseñas,
claves, nombres personales y detalles del anfitrión. Calcular SHA-256 de los
artefactos de evidencia y guardar una copia sin modificar.

No guardar evidencia sensible en Git. La ubicación de entrega se debe acordar
con el responsable antes de iniciar; el repositorio no define una ruta única
para archivos de evidencia por sesión.

## Parada y recuperación

Detener de inmediato la prueba y avisar al responsable si aparece tráfico
fuera de alcance, una VM distinta pierde servicio, la CPU/memoria sube de forma
sostenida, se pierden datos, el servicio no se recupera o el AP/cámara deja de
estar disponible.

Conservar primero logs y estado del servicio. Para detener sin eliminar datos,
usar `make stop` o apagar la VM afectada ordenadamente. `make down <vm>` destruye
la VM y su disco; solo se usa cuando la destrucción y reconstrucción han sido
aprobadas. `make up <vm>` vuelve a aplicar Ansible, pero no revierte por sí
mismo una explotación ni restaura un snapshot. Registrar el método y el
resultado de cualquier recuperación.

## Aceptación

El equipo evaluador confirma que leyó el alcance y respetará las reglas antes
de iniciar.

**Evaluador responsable:** ____________________  **Fecha:** __________

**Responsable del laboratorio:** ______________  **Fecha:** __________
