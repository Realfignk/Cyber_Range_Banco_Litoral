# frozen_string_literal: true

require "yaml"
require "ipaddr"

perfil = ENV.fetch("BANCO_VAGRANT_PERFIL", "base")
archivo, nombre, prefijo, subdir = {
  "base" => ["hosts.yml", "bsr-linux01", "banco-litoral-iac", "cajas"],
  "evaluacion" => ["evaluacion.yml", "bsr-eval01", "banco-litoral-eval", "cajas-evaluacion"],
  "seguridad" => ["hosts.yml", "bsr-security01", "banco-litoral-iac-", "cajas-seguridad"]
}.fetch(perfil)
if perfil == "evaluacion" && ENV.key?("BANCO_EVALUACION_INSTANCIA")
  instancia = ENV.fetch("BANCO_EVALUACION_INSTANCIA")
  raise ArgumentError, "Identificador de instancia de evaluación inválido" unless /\A[a-z0-9][a-z0-9-]{0,23}\z/.match?(instancia)

  prefijo = "#{prefijo}-#{instancia}-"
end
inventario = YAML.safe_load(File.read(File.join(__dir__, "configuracion", "inventories", archivo))).fetch("all")
redes = inventario.fetch("vars").fetch("banco_redes")
nodo = inventario.fetch("children").fetch("linux").fetch("hosts").fetch(nombre)
red = redes.fetch(nodo.fetch("segmento"))
mascara = IPAddr.new("255.255.255.255").mask(IPAddr.new(red.fetch("subred")).prefix).to_s
cajas = File.join(__dir__, "artefactos", subdir)
prefijo_env = {"base" => "BANCO_PILOTO", "evaluacion" => "BANCO_EVALUACION", "seguridad" => "BANCO_SEGURIDAD"}.fetch(perfil)
iso_piloto = ENV.fetch("#{prefijo_env}_ISO", File.join(cajas, "piloto-cidata-agente.iso"))

Vagrant.configure("2") do |config|
  config.vm.box_check_update = false
  config.vm.synced_folder ".", "/vagrant", disabled: true

  config.vm.define nombre do |maquina|
    maquina.vm.box = "banco-litoral/debian13"
    # Cloud-init configura la IP y la clave SSH desde la ISO local.
    maquina.ssh.username = "debian"
    maquina.ssh.private_key_path = ENV.fetch("#{prefijo_env}_SSH_KEY", File.join(cajas, "piloto_ed25519"))
    maquina.ssh.insert_key = false
    maquina.vm.network "private_network",
      ip: nodo.fetch("ansible_host"),
      auto_config: false,
      libvirt__network_name: red.fetch("red_libvirt"),
      libvirt__netmask: mascara,
      libvirt__forward_mode: "none",
      libvirt__dhcp_enabled: false,
      libvirt__mac: nodo.fetch("mac_libvirt"),
      libvirt__always_destroy: false

    maquina.vm.provider "libvirt" do |libvirt|
      libvirt.uri = "qemu:///system"
      libvirt.driver = "kvm"
      libvirt.default_prefix = prefijo
      libvirt.memory = nodo.fetch("memoria_mib")
      libvirt.cpus = nodo.fetch("cpu")
      libvirt.mgmt_attach = false
      libvirt.qemu_use_agent = true
      libvirt.storage :file, device: :cdrom, path: iso_piloto
    end
  end
end
