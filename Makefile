.DEFAULT_GOAL := validar
INVENTARIO := configuracion/inventories/hosts.yml
INVENTARIO_EVAL := configuracion/inventories/evaluacion.yml
XML_REDES := artefactos/redes
BANCO_PILOTO_ISO ?= $(CURDIR)/artefactos/cajas/piloto-cidata-agente.iso

.PHONY: validar redes-xml redes up lote-banksec lote-portal-banksec red-evaluacion-xml validar-evaluacion
validar:
	python3 aprovisionamiento/validar_redes.py
	ansible-playbook -i $(INVENTARIO) configuracion/site.yml --syntax-check
	ansible-playbook -i $(INVENTARIO) configuracion/piloto-docker.yml --syntax-check
	ansible-playbook -i $(INVENTARIO) configuracion/banksec.yml --syntax-check
ifneq ($(wildcard configuracion/utilidades.yml),)
	ansible-playbook -i $(INVENTARIO) configuracion/utilidades.yml --syntax-check
endif
	ansible-playbook -i $(INVENTARIO) configuracion/osint.yml --syntax-check
	ansible-playbook -i $(INVENTARIO) configuracion/camara.yml --syntax-check
	ansible-playbook -i $(INVENTARIO) configuracion/registro-local.yml --syntax-check
	ansible-playbook -i $(INVENTARIO) configuracion/ad-dns.yml --syntax-check
	ansible-playbook -i $(INVENTARIO) configuracion/verificar-winrm.yml --syntax-check
	docker compose -f contenedores/piloto/compose.yaml config -q
	docker compose -f contenedores/banksec/compose.yaml config --no-interpolate -q
	docker compose -f contenedores/banksec/compose.yaml -f contenedores/banksec/compose.portal.yaml config --no-interpolate -q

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
	cp artefactos/banksec-portal/fuente/init-portal.sql artefactos/banksec-portal/init-portal.sql
	cd artefactos/banksec-portal && sha256sum imagenes.tar imagenes.json init-portal.sql > SHA256SUMS

redes-xml:
	install -d $(XML_REDES)
	python3 aprovisionamiento/validar_redes.py --xml operacion > $(XML_REDES)/operacion.xml
	python3 aprovisionamiento/validar_redes.py --xml utilidades > $(XML_REDES)/utilidades.xml

redes:
	python3 aprovisionamiento/validar_redes.py --libvirt

up: redes
	test -r "$(BANCO_PILOTO_ISO)"
	BANCO_PILOTO_ISO="$(BANCO_PILOTO_ISO)" vagrant up bsr-linux01 --provider=libvirt
