# frozen_string_literal: true

require "yaml"

inventario = YAML.safe_load(File.read(File.join(__dir__, "configuracion", "inventories", "hosts.yml"))).fetch("all")
redes = inventario.fetch("vars").fetch("banco_redes")
cajas = {
  "linux" => "banco-litoral/debian13",
  "windows" => "banco-litoral/windows2025"
}

Vagrant.configure("2") do |config|
  config.vm.box_check_update = false
  config.vm.synced_folder ".", "/vagrant", disabled: true

  inventario.fetch("children").each do |grupo, datos|
    datos.fetch("hosts").each do |nombre, nodo|
      config.vm.define nombre do |maquina|
        maquina.vm.box = cajas.fetch(grupo)
        # Ansible usa la IP privada después de configurar el invitado.
        maquina.vm.communicator = "none"

        maquina.vm.provider "vmware_desktop" do |vmware|
          vmware.linked_clone = false
          vmware.vmx["displayName"] = "IAC-#{nombre.upcase}"
          vmware.vmx["memsize"] = nodo.fetch("memoria_mib").to_s
          vmware.vmx["numvcpus"] = nodo.fetch("cpu").to_s
          vmware.vmx["ethernet0.present"] = "TRUE"
          vmware.vmx["ethernet0.connectionType"] = "custom"
          vmware.vmx["ethernet0.vnet"] = redes.fetch(nodo.fetch("segmento")).fetch("vmnet")
          (1..9).each { |indice| vmware.vmx["ethernet#{indice}.present"] = "FALSE" }
        end
      end
    end
  end
end
