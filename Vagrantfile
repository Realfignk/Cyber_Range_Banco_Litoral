# frozen_string_literal: true

require "yaml"
require "ipaddr"

class ArranqueQemu < Vagrant.plugin("2", :communicator)
  def initialize(machine)
    @machine = machine
  end

  def ready?
    driver = @machine.provider.driver
    dominio = driver.get_domain
    # El primer arranque puede tener una IPv4 APIPA; Make la normaliza por QEMU Guest Agent.
    dominio && !driver.get_ipaddress(dominio).nil?
  end

  def wait_for_ready(timeout)
    limite = Process.clock_gettime(Process::CLOCK_MONOTONIC) + timeout
    until Process.clock_gettime(Process::CLOCK_MONOTONIC) >= limite
      return true if ready?

      sleep 2
    end
    false
  end
end

class ArranqueQemuPlugin < Vagrant.plugin("2")
  name "Arranque de Windows por agente QEMU"
  communicator("banco-qemu") { ArranqueQemu }
end

perfil = ENV.fetch("BANCO_VAGRANT_PERFIL", "base")
archivo, nombre, prefijo, subdir = {
  "base" => ["hosts.yml", "bsr-linux01", "banco-litoral-iac", "cajas"],
  "evaluacion" => ["evaluacion.yml", "bsr-eval01", "banco-litoral-eval", "cajas-evaluacion"],
  "seguridad" => ["hosts.yml", "bsr-security01", "banco-litoral-iac-", "cajas-seguridad"],
  "camara" => ["hosts.yml", "bsr-camera01", "banco-litoral-iac-", "cajas-camara"],
  "utilidades01" => ["hosts.yml", "bsr-utilidades01", "banco-litoral-iac-", "cajas-utilidades01"],
  "utilidades02" => ["hosts.yml", "bsr-utilidades02", "banco-litoral-iac-", "cajas-utilidades02"],
  "windows" => ["hosts.yml", "bsr-windows01", "banco-litoral-iac-", nil]
}.fetch(perfil)
if perfil == "evaluacion" && ENV.key?("BANCO_EVALUACION_INSTANCIA")
  instancia = ENV.fetch("BANCO_EVALUACION_INSTANCIA")
  raise ArgumentError, "Identificador de instancia de evaluación inválido" unless /\A[a-z0-9][a-z0-9-]{0,23}\z/.match?(instancia)

  prefijo = "#{prefijo}-#{instancia}-"
end
if ENV.key?("BANCO_VAGRANT_PREFIJO_ENSAYO")
  prefijo = ENV.fetch("BANCO_VAGRANT_PREFIJO_ENSAYO")
  raise ArgumentError, "Prefijo de ensayo inválido" unless /\Abanco-litoral-ensayo-[a-z0-9]+-\z/.match?(prefijo)
end
inventario = YAML.safe_load(File.read(File.join(__dir__, "configuracion", "inventories", archivo))).fetch("all")
redes = inventario.fetch("vars").fetch("banco_redes")
windows = perfil == "windows"
nodo = inventario.fetch("children").fetch(windows ? "windows" : "linux").fetch("hosts").fetch(nombre)
red = redes.fetch(nodo.fetch("segmento"))
mascara = IPAddr.new("255.255.255.255").mask(IPAddr.new(red.fetch("subred")).prefix).to_s
cajas = File.join(__dir__, "artefactos", subdir || "windows")
prefijo_env = perfil == "base" ? "BANCO_PILOTO" : "BANCO_#{perfil.upcase}"
iso_piloto = ENV.fetch("#{prefijo_env}_ISO", File.join(cajas, "piloto-cidata-agente.iso"))

Vagrant.configure("2") do |config|
  config.vm.box_check_update = false
  config.vm.synced_folder ".", "/vagrant", disabled: true

  config.vm.define nombre do |maquina|
    if windows
      maquina.vm.box = "banco-litoral/windows2025-local"
      # El ensayo prepara la IP y WinRM por el agente QEMU antes de Ansible.
      maquina.vm.communicator = "banco-qemu"
      maquina.ssh.host = nodo.fetch("ansible_host")
    else
      maquina.vm.box = "banco-litoral/debian13"
      maquina.ssh.username = "debian"
      maquina.ssh.private_key_path = ENV.fetch("#{prefijo_env}_SSH_KEY", File.join(cajas, "piloto_ed25519"))
      maquina.ssh.insert_key = false
    end
    maquina.vm.network "private_network",
      ip: nodo.fetch("ansible_host"),
      auto_config: false,
      libvirt__network_name: red.fetch("red_libvirt"),
      libvirt__netmask: mascara,
      libvirt__forward_mode: "none",
      libvirt__dhcp_enabled: false,
      libvirt__mac: nodo.fetch("mac_libvirt"),
      libvirt__always_destroy: false

    if perfil == "camara" && ENV["BANCO_CAMERA_BRIDGE"] && !ENV["BANCO_CAMERA_BRIDGE"].empty?
      maquina.vm.network :public_network,
        dev: ENV.fetch("BANCO_CAMERA_BRIDGE"),
        mode: "bridge",
        type: "bridge",
        mac: nodo.fetch("mac_camara_libvirt", "52:54:00:15:30:40"),
        auto_config: false
    end

    maquina.vm.provider "libvirt" do |libvirt|
      libvirt.uri = "qemu:///system"
      libvirt.driver = "kvm"
      libvirt.default_prefix = prefijo
      libvirt.memory = nodo.fetch("memoria_mib")
      libvirt.cpus = nodo.fetch("cpu")
      libvirt.mgmt_attach = false
      libvirt.qemu_use_agent = true
      if windows
        libvirt.machine_type = "q35"
        libvirt.disk_bus = "sata"
        libvirt.nic_model_type = "virtio"
      else
        libvirt.storage :file, device: :cdrom, path: iso_piloto
      end
    end
  end
end
