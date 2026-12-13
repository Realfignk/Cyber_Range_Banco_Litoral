$ErrorActionPreference = 'Stop'

$Ansible.Result = [ordered]@{
    equipo     = $env:COMPUTERNAME
    identidad  = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
    powershell = $PSVersionTable.PSVersion.ToString()
    hora_utc   = [DateTime]::UtcNow.ToString('o')
}
$Ansible.Changed = $false
