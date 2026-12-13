# Añadir configuración con Ansible

Los playbooks de extensión están en `configuracion/maquinas/`. Cada archivo se
limita a un host del inventario y valida su nombre, sistema operativo e IP antes
de ejecutar tareas. El archivo `configuracion/configurar-maquinas.yml` los
incluye en un solo punto de entrada.

## Añadir tareas

Edita el playbook de la máquina correspondiente y agrega tareas debajo de la
comprobación de identidad. Para Debian, el playbook usa `become: true`, así que
las tareas administrativas se ejecutan con privilegios elevados. Para Windows,
usa módulos de `ansible.windows` y la conexión WinRM ya definida en el
inventario.

Por ejemplo, para copiar un archivo Linux que guardaste en
`configuracion/files/ajuste.conf`:

```yaml
- name: Copiar un archivo de configuración
  ansible.builtin.copy:
    src: "{{ playbook_dir }}/../files/ajuste.conf"
    dest: /etc/ajuste.conf
    owner: root
    group: root
    mode: '0644'
```

Para instalar un paquete en Debian:

```yaml
- name: Instalar una herramienta
  ansible.builtin.apt:
    name: nombre-paquete
    state: present
    update_cache: false
```

Para copiar un archivo de texto a Windows:

```yaml
- name: Crear un archivo de configuración en Windows
  ansible.windows.win_copy:
    content: "configuracion: valor\n"
    dest: 'C:\\ProgramData\\Banco Litoral\\config.yml'
```

Guarda contraseñas y otros secretos en Ansible Vault o en archivos locales
ignorados por Git. No los escribas directamente en el inventario ni en estos
playbooks.

## Validar y ejecutar

Desde la raíz del repositorio, usa el inventario KVM. La validación de sintaxis
y la lista de hosts no realizan conexiones ni cambian las VMs:

```sh
ANSIBLE_LOCAL_TEMP=/tmp ansible-playbook \
  -i configuracion/inventories/hosts.yml \
  configuracion/configurar-maquinas.yml --syntax-check

ANSIBLE_LOCAL_TEMP=/tmp ansible-playbook \
  -i configuracion/inventories/hosts.yml \
  configuracion/configurar-maquinas.yml --list-hosts
```

Para aplicar cambios a una sola Debian, usa su llave privada local y limita el
playbook al host. Por ejemplo:

```sh
ANSIBLE_LOCAL_TEMP=/tmp ansible-playbook \
  -i configuracion/inventories/hosts.yml \
  configuracion/configurar-maquinas.yml \
  --limit bsr-linux01 -u debian \
  --private-key artefactos/cajas/piloto_ed25519
```

El acceso a Windows requiere las variables WinRM locales del entorno. Para
configurarlo, sigue `docs/windows2025-kvm.md` y ejecuta el archivo individual
`configuracion/maquinas/bsr-windows01.yml` con esas variables. El playbook
agregado sirve para incorporar varios equipos, siempre que el usuario de
conexión y las credenciales estén definidos por host en el inventario.

Para revisar una modificación antes de aplicarla, añade `--check --diff` al
comando. Algunos módulos pueden no mostrar todos sus cambios en modo de
comprobación, así que revisa su salida antes de ejecutar sin esas opciones.
