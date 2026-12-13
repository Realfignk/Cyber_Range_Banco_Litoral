# Imágenes vulnerables de Utilidades01 en KVM

El lote LFS `artefactos/utilidades01-base/imagenes.tar` es la revisión que
el equipo preparó para BL-04A, BL-04B y BL-08. Esta guía no inspecciona ni
reconstruye el TAR: `SHA256SUMS` y `imagenes.json` identifican exactamente
lo que el playbook instala. El certificado de servidor y su clave se montan
fuera de las imágenes; la CA privada permanece en el anfitrión.

| Imagen | Función | Dirección en KVM |
|---|---|---|
| `banksec-ftp:1.0` | Caso BL-08, servicio de transferencia | Puerto y comprobación definidos por Compose y la ficha BL-08 |
| `banksec-portal:1.0` | Caso BL-04A, aplicación | Puerto y comprobación definidos por Compose y la ficha BL-04A |
| `banksec-tls:1.0` | Caso BL-04B, servicio TLS | Puerto y comprobación definidos por Compose y la ficha BL-04B |

Las etiquetas conservan nombres históricos. No infieras el servicio o la
versión vulnerable a partir de la etiqueta: usa el manifiesto, la salida de
`docker image inspect` y la ficha del caso como evidencia.

## Desplegar la revisión ya preparada

Confirma que Git LFS descargó el objeto real y que el manifiesto coincide.
El objetivo `make lote-utilidades01` construye imágenes desde
`contenedores/utilidades01/base/` y puede reemplazar el lote de evaluación;
no lo ejecutes para reconstruir la copia entregada por el equipo. Úsalo
solo si se decidió regenerar esas imágenes y actualizar su evidencia.

```sh
python3 aprovisionamiento/preparar_tls_banksec.py \
  --nodo bsr-utilidades01 --destino artefactos/utilidades01-tls
sh aprovisionamiento/vagrant_debian.sh utilidades01 up
sh aprovisionamiento/aprovisionar_debian_docker.sh utilidades01
ansible-playbook -i configuracion/inventories/hosts.yml configuracion/utilidades01-base.yml \
  -u debian --private-key artefactos/cajas-utilidades01/piloto_ed25519
```

Para ejecutar Ansible, usa la huella SSH de la VM comprobada en
`artefactos/cajas-utilidades01/known_hosts`. Docker y Compose deben estar
instalados mediante `configuracion/docker-debian.yml`. Ansible comprueba
el lote antes y después de transferirlo, importa las imágenes cuyos IDs
cambiaron y aplica Compose con las descargas desactivadas.

El playbook valida hashes e IDs antes y después de transferir el lote,
carga solo imágenes locales y aplica Compose con `pull` y `build`
desactivados. Conserva `imagenes.tar`, `imagenes.json` y `SHA256SUMS`
juntos para reconstruir una revisión exacta. La evidencia funcional de cada
servicio debe incluir el digest de imagen activo, la versión comprobada
dentro del servicio y su resultado observable; que Compose indique `Up` no
cierra por sí solo BL-04A/B ni BL-08.

El ensayo del 12 de diciembre de 2026 verificó una revisión anterior de
servicios base. Esa evidencia no acredita las imágenes vulnerables actuales;
el nuevo TAR debe desplegarse y verificarse desde un clon KVM limpio.

## Servicio BL-15 entre Utilidades01 y Utilidades02

El servidor de datos ficticios se gestiona con la unidad
`banco-litoral-referencias.service`. Escucha en `192.168.153.11:15015`
y acepta solicitudes de `192.168.153.10`, la IP de Utilidades01. Ambas
direcciones se obtienen del inventario KVM.

El servidor Python corre como `banco-litoral-referencias.service` en
Utilidades02. El cliente oficial es `configuracion/maquinas/cliente.bin`;
Ansible lo instala detrás del lanzador `consulta-referencias` en
Utilidades01. Las dos direcciones salen del inventario. Ejecuta el playbook
en cada VM con su propia clave SSH comprobada:

```sh
ansible-playbook -i configuracion/inventories/hosts.yml configuracion/utilidades.yml \
  --limit bsr-utilidades01 -u debian --private-key artefactos/cajas-utilidades01/piloto_ed25519
ansible-playbook -i configuracion/inventories/hosts.yml configuracion/utilidades.yml \
  --limit bsr-utilidades02 -u debian --private-key artefactos/cajas-utilidades02/piloto_ed25519
```

El cliente recibió el registro ficticio `BL-DEMO-015` el 12 de diciembre
de 2026. El resultado está en `artefactos/evidencias/bl15-extremo-a-extremo-kvm.log`.
