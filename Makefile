.DEFAULT_GOAL := validar
INVENTARIO := configuracion/inventories/hosts.yml
INVENTARIO_EVAL := configuracion/inventories/evaluacion.yml
XML_REDES := artefactos/redes
BANCO_PILOTO_ISO ?= $(CURDIR)/artefactos/cajas/piloto-cidata-agente.iso
VAGRANT ?= vagrant
ANSIBLE_PLAYBOOK ?= ansible-playbook
ANSIBLE_OPTS ?=
WINDOWS_ANSIBLE_OPTS ?= -e @artefactos/windows/bsr-windows01/winrm.vars.yml
ANSIBLE_LINUX01_OPTS ?= -u debian --private-key artefactos/cajas/piloto_ed25519
ANSIBLE_SECURITY01_OPTS ?= -u debian --private-key artefactos/cajas-seguridad/piloto_ed25519
ANSIBLE_UTILIDADES01_OPTS ?= -u debian --private-key artefactos/cajas-utilidades01/piloto_ed25519
ANSIBLE_UTILIDADES02_OPTS ?= -u debian --private-key artefactos/cajas-utilidades02/piloto_ed25519
ANSIBLE_CAMERA01_OPTS ?= -u debian --private-key artefactos/cajas-camara/piloto_ed25519
CAMARA_CONFIG ?= artefactos/camara/camara.yml
CAMARA_EXTRA_VARS = $(if $(wildcard $(CAMARA_CONFIG)),-e @$(CAMARA_CONFIG),)
VM_CORTAS := linux01 windows01 security01 utilidades01 utilidades02 camera01
VM_ALIAS := $(VM_CORTAS) $(addprefix bsr-,$(VM_CORTAS))
VM_ARGUMENTOS := $(filter $(VM_ALIAS),$(MAKECMDGOALS))
VM_SOLICITADA := $(patsubst bsr-%,%,$(VM_ARGUMENTOS))
COMANDOS_RANGO := $(filter up down,$(MAKECMDGOALS))

ifneq ($(COMANDOS_RANGO),)
ifneq ($(words $(COMANDOS_RANGO)),1)
$(error Usa make up [VM] o make down [VM], de a uno)
endif
ifneq ($(words $(filter-out up down $(VM_ALIAS),$(MAKECMDGOALS))),0)
$(error VM/comando no reconocido. Usa: $(VM_CORTAS))
endif
ifneq ($(words $(VM_SOLICITADA)),0)
ifneq ($(words $(VM_SOLICITADA)),1)
$(error Indica una sola VM: $(VM_CORTAS))
endif
ifneq ($(words $(VM_ARGUMENTOS)),$(words $(sort $(VM_ARGUMENTOS))))
$(error No repitas el alias de una VM)
endif
endif
endif

VAGRANT_WINDOWS_ENV = BANCO_VAGRANT_PERFIL=windows VAGRANT_DEFAULT_PROVIDER=libvirt
VAGRANT_BASE_ENV = BANCO_VAGRANT_PERFIL=base VAGRANT_DEFAULT_PROVIDER=libvirt

.PHONY: validar redes-xml redes preparar-redes preflight preflight-cron preflight-utilidades01 preflight-camera preflight-piloto up up-range up-sin-camara up-linux01 up-windows01 up-security01 up-utilidades01 up-utilidades02 up-camera01 down down-range down-linux01 down-windows01 down-security01 down-utilidades01 down-utilidades02 down-camera01 stop nfs-lote lote-banksec lote-portal-banksec lote-utilidades01 lote-bl12 red-evaluacion-xml validar-evaluacion $(VM_ALIAS)
validar:
	python3 aprovisionamiento/validar_redes.py
	ansible-playbook -i $(INVENTARIO) configuracion/site.yml --syntax-check
	ansible-playbook -i $(INVENTARIO) configuracion/piloto-docker.yml --syntax-check
	ansible-playbook -i $(INVENTARIO) configuracion/docker-debian.yml --syntax-check
	ansible-playbook -i $(INVENTARIO) configuracion/zabbix-agentes.yml --syntax-check
	ansible-playbook -i $(INVENTARIO) configuracion/zabbix-servidor.yml --syntax-check
	ansible-playbook -i $(INVENTARIO) configuracion/zabbix-avisos.yml --syntax-check
	ansible-playbook -i $(INVENTARIO) configuracion/banksec.yml --syntax-check
ifneq ($(wildcard configuracion/utilidades.yml),)
	ansible-playbook -i $(INVENTARIO) configuracion/utilidades.yml --syntax-check
endif
	ansible-playbook -i $(INVENTARIO) configuracion/osint.yml --syntax-check
	ansible-playbook -i $(INVENTARIO) configuracion/utilidades01-base.yml --syntax-check
	ansible-playbook -i $(INVENTARIO) configuracion/camara.yml --syntax-check
	ansible-playbook -i $(INVENTARIO) configuracion/registro-local.yml --syntax-check
	ansible-playbook -i $(INVENTARIO) configuracion/qa-bl12-bl13.yml --syntax-check
	ansible-playbook -i $(INVENTARIO) configuracion/ad-dns.yml --syntax-check
	ansible-playbook -i $(INVENTARIO) configuracion/ad-usuario-prueba.yml --syntax-check
	ansible-playbook -i $(INVENTARIO) configuracion/ad-linux.yml --syntax-check
	ansible-playbook -i $(INVENTARIO) configuracion/verificar-winrm.yml --syntax-check
	ansible-playbook -i $(INVENTARIO) configuracion/configurar-maquinas.yml --syntax-check
	$(ANSIBLE_PLAYBOOK) -i $(INVENTARIO) configuracion/bsr-linux01.yml --syntax-check
	$(ANSIBLE_PLAYBOOK) -i $(INVENTARIO) configuracion/bsr-windows01.yml --syntax-check
	$(ANSIBLE_PLAYBOOK) -i $(INVENTARIO) configuracion/bsr-security01.yml --syntax-check
	$(ANSIBLE_PLAYBOOK) -i $(INVENTARIO) configuracion/bsr-utilidades01.yml --syntax-check
	$(ANSIBLE_PLAYBOOK) -i $(INVENTARIO) configuracion/bsr-utilidades02.yml --syntax-check
	$(ANSIBLE_PLAYBOOK) -i $(INVENTARIO) configuracion/bl12.yml --syntax-check
	$(ANSIBLE_PLAYBOOK) -i $(INVENTARIO) configuracion/bsr-camera01.yml --syntax-check
	$(ANSIBLE_PLAYBOOK) -i $(INVENTARIO) configuracion/up-range.yml --syntax-check
	ansible-playbook -i $(INVENTARIO) configuracion/bl06a-clave-compartida.yml --syntax-check
	$(ANSIBLE_PLAYBOOK) -i $(INVENTARIO) configuracion/nfs-bl06b.yml --syntax-check
	docker compose -f contenedores/piloto/compose.yaml config -q
	docker compose -f contenedores/banksec/compose.yaml config --no-interpolate -q
	docker compose -f contenedores/banksec/compose.yaml -f contenedores/banksec/compose.portal.yaml config --no-interpolate -q
	docker compose -f contenedores/utilidades01/base/compose.yaml config -q

validar-evaluacion:
	python3 aprovisionamiento/validar_redes.py --evaluacion
	ansible-playbook -i $(INVENTARIO_EVAL) configuracion/piloto-docker.yml --syntax-check
	ansible-playbook -i $(INVENTARIO_EVAL) configuracion/banksec.yml --syntax-check

red-evaluacion-xml:
	install -d $(XML_REDES)
	python3 aprovisionamiento/validar_redes.py --evaluacion --xml evaluacion > $(XML_REDES)/evaluacion.xml

lote-banksec:
	docker build --platform linux/amd64 --network=none --pull=false \
	  --build-context "paquetes=$(CURDIR)/artefactos/banksec/wheels" \
	  -t banco-litoral/banksec-base:1 contenedores/banksec
	docker save --platform linux/amd64 --output artefactos/banksec/imagenes.tar \
	  banco-litoral/banksec-base:1 mariadb:11.8 nginx:stable-alpine
	python3 aprovisionamiento/identificar_imagenes_banksec.py artefactos/banksec/imagenes.tar > artefactos/banksec/imagenes.json
	cd artefactos/banksec && sha256sum imagenes.tar imagenes.json > SHA256SUMS

lote-portal-banksec:
	docker build --platform linux/amd64 --network=none --pull=false \
	  --build-context "paquetes=$(CURDIR)/artefactos/banksec-portal/wheels" \
	  --build-context "portal=$(CURDIR)/artefactos/banksec-portal/fuente/app" \
	  -f contenedores/banksec/portal.Dockerfile -t banco-litoral/banksec-portal:1 contenedores/banksec
	docker save --platform linux/amd64 --output artefactos/banksec-portal/imagenes.tar \
	  banco-litoral/banksec-portal:1 mariadb:11.8 nginx:stable-alpine
	python3 aprovisionamiento/identificar_imagenes_banksec.py --portal artefactos/banksec-portal/imagenes.tar > artefactos/banksec-portal/imagenes.json
	cp contenedores/banksec/init-portal.sql artefactos/banksec-portal/init-portal.sql
	cd artefactos/banksec-portal && sha256sum imagenes.tar imagenes.json init-portal.sql > SHA256SUMS

lote-utilidades01:
	install -d artefactos/utilidades01-base
	docker image tag "$$(cat contenedores/utilidades01/base/nginx-base.id)" banco-litoral/utilidades-nginx-base:1
	for par in transferencia:ftp portal:portal pasarela:tls; do \
	  docker build --platform linux/amd64 --network=none --pull=false --target "$${par%:*}" \
	    --tag "banksec-$${par#*:}:1.0" contenedores/utilidades01/base || exit; \
	done
	docker save --output artefactos/utilidades01-base/imagenes.tar \
	  banksec-ftp:1.0 banksec-portal:1.0 banksec-tls:1.0
	python3 aprovisionamiento/identificar_imagenes_banksec.py --utilidades artefactos/utilidades01-base/imagenes.tar > artefactos/utilidades01-base/imagenes.json
	cd artefactos/utilidades01-base && sha256sum imagenes.tar imagenes.json > SHA256SUMS

lote-bl12:
	test -s artefactos/bl12-base/python-3.13-slim.tar || (echo 'Falta el TAR LFS de python:3.13-slim. Sigue las instrucciones del README y ejecuta git lfs pull.' >&2; exit 1)
	(cd artefactos/bl12-base && sha256sum --strict -c SHA256SUMS)
	docker load --input artefactos/bl12-base/python-3.13-slim.tar
	@actual="$$(docker image inspect --format '{{.Id}}' python:3.13-slim)"; \
	grep -Fxq "$$actual" artefactos/bl12-base/IMAGE-ID || { \
	  echo "ID Docker no coincide con los IDs del TAR: $$actual" >&2; exit 1; }
	install -d artefactos/bl12
	docker build --platform linux/amd64 --network=none --pull=false \
	  -f contenedores/bl12/Dockerfile -t banco-litoral/bl12:1 contenedores/bl12
	docker save --platform linux/amd64 --output artefactos/bl12/imagen.tar banco-litoral/bl12:1
	python3 aprovisionamiento/identificar_ids_imagen.py artefactos/bl12/imagen.tar banco-litoral/bl12:1 > artefactos/bl12/imagen.id
	cd artefactos/bl12 && sha256sum imagen.tar imagen.id > SHA256SUMS

redes-xml:
	install -d $(XML_REDES)
	python3 aprovisionamiento/validar_redes.py --xml operacion > $(XML_REDES)/operacion.xml
	python3 aprovisionamiento/validar_redes.py --xml utilidades > $(XML_REDES)/utilidades.xml

redes:
	python3 aprovisionamiento/validar_redes.py --libvirt

preparar-redes:
	python3 aprovisionamiento/preparar_redes.py

preflight: preflight-cron
	test -s artefactos/nfs-offline/nfs-debs.tar || (echo 'Falta el lote offline NFS; prepara Debian 13 amd64 conectado con make nfs-lote y versiona el resultado con Git LFS.' >&2; exit 1)
	(cd artefactos/nfs-offline && sha256sum --strict -c SHA256SUMS)
	test -s artefactos/utilidades01-base/imagenes.tar

preflight-cron:
	test -s artefactos/cron-offline/cron-debs.tar || (echo 'Falta el lote offline de cron para BL-11B; consulta la sección de paquetes cron en README.md.' >&2; exit 1)
	(cd artefactos/cron-offline && sha256sum --strict -c SHA256SUMS)

up:
	@if [ -n "$(VM_SOLICITADA)" ]; then \
	  $(MAKE) up-$(VM_SOLICITADA); \
	else \
	  $(MAKE) up-range; \
	fi

up-range: preflight preflight-utilidades01 preflight-camera preflight-piloto preparar-redes
	$(MAKE) up-windows01
	$(MAKE) up-linux01
	$(MAKE) up-security01
	$(MAKE) up-utilidades01
	$(MAKE) up-utilidades02
	$(MAKE) up-camera01

up-sin-camara: preflight preflight-utilidades01 preflight-piloto preparar-redes
	$(MAKE) up-windows01
	$(MAKE) up-linux01
	$(MAKE) up-security01
	$(MAKE) up-utilidades01
	$(MAKE) up-utilidades02

up-linux01: preflight-piloto preflight-cron preparar-redes
	test -r "$(BANCO_PILOTO_ISO)"
	$(VAGRANT_BASE_ENV) BANCO_PILOTO_ISO="$(BANCO_PILOTO_ISO)" $(VAGRANT) up bsr-linux01 --provider=libvirt
	$(ANSIBLE_PLAYBOOK) -i $(INVENTARIO) configuracion/bsr-linux01.yml --limit 'bsr-linux01,localhost' $(ANSIBLE_LINUX01_OPTS) -e banksec_portal=true $(ANSIBLE_OPTS)

up-windows01: preparar-redes
	$(VAGRANT_WINDOWS_ENV) $(VAGRANT) up bsr-windows01 --provider=libvirt --no-provision
	python3 aprovisionamiento/preparar_winrm_ensayo.py $(INVENTARIO) artefactos/windows/bsr-windows01/ca.crt
	$(ANSIBLE_PLAYBOOK) -i $(INVENTARIO) configuracion/bsr-windows01.yml --limit 'bsr-windows01,localhost' $(WINDOWS_ANSIBLE_OPTS) $(ANSIBLE_OPTS)

up-security01: preflight preparar-redes
	sh aprovisionamiento/vagrant_debian.sh seguridad preparar
	sh aprovisionamiento/vagrant_debian.sh seguridad validate
	sh aprovisionamiento/vagrant_debian.sh seguridad up
	sh aprovisionamiento/aprovisionar_debian_docker.sh seguridad
	$(ANSIBLE_PLAYBOOK) -i $(INVENTARIO) configuracion/bsr-security01.yml --limit bsr-security01 $(ANSIBLE_SECURITY01_OPTS) $(ANSIBLE_OPTS)

up-utilidades01: preflight-utilidades01 preparar-redes
	sh aprovisionamiento/vagrant_debian.sh utilidades01 preparar
	sh aprovisionamiento/vagrant_debian.sh utilidades01 validate
	sh aprovisionamiento/vagrant_debian.sh utilidades01 up
	sh aprovisionamiento/aprovisionar_debian_docker.sh utilidades01
	$(ANSIBLE_PLAYBOOK) -i $(INVENTARIO) configuracion/bsr-utilidades01.yml --limit bsr-utilidades01 $(ANSIBLE_UTILIDADES01_OPTS) $(ANSIBLE_OPTS)

up-utilidades02: preparar-redes
	$(MAKE) lote-bl12
	sh aprovisionamiento/vagrant_debian.sh utilidades02 preparar
	sh aprovisionamiento/vagrant_debian.sh utilidades02 validate
	sh aprovisionamiento/vagrant_debian.sh utilidades02 up
	sh aprovisionamiento/aprovisionar_debian_docker.sh utilidades02
	$(ANSIBLE_PLAYBOOK) -i $(INVENTARIO) configuracion/bsr-utilidades02.yml --limit bsr-utilidades02 $(ANSIBLE_UTILIDADES02_OPTS) $(ANSIBLE_OPTS)

up-camera01: preflight-camera preparar-redes
	sh aprovisionamiento/vagrant_debian.sh camara preparar
	sh aprovisionamiento/vagrant_debian.sh camara validate
	sh aprovisionamiento/vagrant_debian.sh camara up
	sh aprovisionamiento/aprovisionar_debian_docker.sh camara
	$(ANSIBLE_PLAYBOOK) -i $(INVENTARIO) configuracion/bsr-camera01.yml --limit bsr-camera01 $(ANSIBLE_CAMERA01_OPTS) $(CAMARA_EXTRA_VARS) $(ANSIBLE_OPTS)

nfs-lote:
	sh aprovisionamiento/preparar_lote_nfs.sh

preflight-utilidades01:
	test -s artefactos/utilidades01-base/imagenes.tar
	(cd artefactos/utilidades01-base && sha256sum --strict -c SHA256SUMS)

preflight-piloto:
	test -s artefactos/docker-piloto/SHA256SUMS || (echo 'Falta el lote offline de Docker/Compose para BSR-LINUX01; prepara artefactos/docker-piloto antes de iniciar la VM.' >&2; exit 1)
	(cd artefactos/docker-piloto && sha256sum --strict -c SHA256SUMS)

preflight-camera:
	test -s "$(CAMARA_CONFIG)" || (echo 'Falta el archivo privado de cámara. Copia configuracion/camara.local.yml.example a artefactos/camara/camara.yml y complétalo.' >&2; exit 1)
	test "$$(stat -c %a "$(CAMARA_CONFIG)")" = 600 || (echo 'El archivo de cámara debe tener permisos 0600.' >&2; exit 1)

# stop conserva VMs y discos. down es destructivo y elimina discos de las VMs.
stop:
	-$(VAGRANT_BASE_ENV) $(VAGRANT) halt bsr-linux01
	-$(VAGRANT_WINDOWS_ENV) $(VAGRANT) halt bsr-windows01
	-sh aprovisionamiento/vagrant_debian.sh seguridad halt
	-sh aprovisionamiento/vagrant_debian.sh utilidades01 halt
	-sh aprovisionamiento/vagrant_debian.sh utilidades02 halt
	-sh aprovisionamiento/vagrant_debian.sh camara halt

down:
	@if [ -n "$(VM_SOLICITADA)" ]; then \
	  $(MAKE) down-$(VM_SOLICITADA); \
	else \
	  $(MAKE) down-range; \
	fi

down-range:
	sh aprovisionamiento/destruir_rango.sh

down-linux01:
	$(VAGRANT_BASE_ENV) $(VAGRANT) destroy -f bsr-linux01

down-windows01:
	$(VAGRANT_WINDOWS_ENV) $(VAGRANT) destroy -f bsr-windows01

down-security01:
	sh aprovisionamiento/vagrant_debian.sh seguridad destroy

down-utilidades01:
	sh aprovisionamiento/vagrant_debian.sh utilidades01 destroy

down-utilidades02:
	sh aprovisionamiento/vagrant_debian.sh utilidades02 destroy

down-camera01:
	sh aprovisionamiento/vagrant_debian.sh camara destroy

$(VM_ALIAS):
	@if [ -z "$(COMANDOS_RANGO)" ]; then \
	  echo 'Usa make up $@ o make down $@.' >&2; exit 2; \
	fi
