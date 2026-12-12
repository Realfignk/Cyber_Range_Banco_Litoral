.DEFAULT_GOAL := validar
INVENTARIO := configuracion/inventories/hosts.yml
VMWARE_REDES ?= /etc/vmware/networking
NODO ?= bsr-linux01

.PHONY: validar redes up
validar:
	python3 aprovisionamiento/validar_redes.py
	ansible-playbook -i $(INVENTARIO) configuracion/site.yml --syntax-check
	docker compose -f contenedores/piloto/compose.yaml config -q

redes:
	python3 aprovisionamiento/validar_redes.py --vmware "$(VMWARE_REDES)"

up: redes
	vagrant up "$(NODO)" --provider=vmware_desktop
