# Servicios base de Utilidades01 en KVM

Las tres imágenes usan la base local de Nginx 1.30.9 identificada en
`contenedores/utilidades01/base/nginx-base.id`. Se ejecutan con UID 101,
sistema de archivos de solo lectura y sin capacidades de Linux. El
certificado de servidor y su clave se montan fuera de las imágenes.
La CA privada permanece en el anfitrión.

| Imagen | Función | Dirección en KVM |
|---|---|---|
| `banksec-ftp:1.0` | Descarga HTTPS de un comunicado ficticio de solo lectura | `https://192.168.153.10:9443/archivos/comunicado.txt` |
| `banksec-portal:1.0` | Página interna estática | `http://127.0.0.1:8080/` desde la VM |
| `banksec-tls:1.0` | Entrada HTTPS al portal | `https://192.168.153.10:8443/` |

Las etiquetas conservan los nombres históricos. El manifiesto de este
lote identifica las tres imágenes base de Nginx que se despliegan en KVM.
La etiqueta `banksec-ftp:1.0` corresponde aquí a la descarga HTTPS.

## Reconstruir y aplicar una revisión

Edita el Dockerfile, las configuraciones o el contenido de ejemplo en
`contenedores/utilidades01/base/`. Los tres destinos del Dockerfile
se construyen en el anfitrión con la imagen base ya presente. El comando
guarda los servicios en `artefactos/utilidades01-base/imagenes.tar`, registra
sus IDs en `imagenes.json` y genera `SHA256SUMS`.

```sh
make lote-utilidades01
python3 aprovisionamiento/preparar_tls_banksec.py \
  --nodo bsr-utilidades01 --destino artefactos/utilidades01-tls
sh aprovisionamiento/vagrant_debian.sh utilidades01 up
ansible-playbook -i configuracion/inventories/hosts.yml configuracion/utilidades01-base.yml \
  -u debian --private-key artefactos/cajas-utilidades01/piloto_ed25519
```

Para ejecutar Ansible, usa la huella SSH de la VM comprobada en
`artefactos/cajas-utilidades01/known_hosts`. Docker y Compose deben estar
instalados mediante `configuracion/docker-debian.yml`. Ansible comprueba
el lote antes y después de transferirlo, importa las imágenes cuyos IDs
cambiaron y aplica Compose con las descargas desactivadas.

Ansible comprueba el portal desde loopback, la coincidencia de su contenido
al pasar por la pasarela y la descarga del comunicado. Ambas comprobaciones
HTTPS usan `artefactos/utilidades01-tls/ca.crt` para validar el certificado.
Conserva el lote y su manifiesto juntos cuando quieras reconstruir una
revisión exacta en otro anfitrión.

El ensayo del 12 de diciembre de 2026 verificó los tres servicios y el
rechazo de escrituras en el servicio de descarga. La segunda pasada de
Ansible terminó con `changed=0` y `failed=0` y está registrada en
`artefactos/evidencias/utilidades01-repeticion-kvm.log`.

## Servicio de referencias en Utilidades02

El servidor de datos ficticios se gestiona con la unidad
`banco-litoral-referencias.service`. Escucha en `192.168.153.11:15015`
y acepta solicitudes de `192.168.153.10`, la IP de Utilidades01. Ambas
direcciones se obtienen del inventario KVM.

El cliente y el servidor se distribuyen con un mismo módulo Python de
protocolo. El cliente usa `consulta-referencias` en Utilidades01. Para
aprovisionar solo el servidor, limita el playbook a Utilidades02 y
autentica por SSH con la huella de la VM comprobada.

```sh
ansible-playbook -i configuracion/inventories/hosts.yml configuracion/utilidades.yml \
  --limit bsr-utilidades02 -u debian --private-key artefactos/cajas-utilidades02/piloto_ed25519
```

El cliente recibió el registro ficticio `BL-DEMO-015` el 12 de diciembre
de 2026. El resultado está en `artefactos/evidencias/bl15-extremo-a-extremo-kvm.log`.
