$ErrorActionPreference = 'Stop'
$raiz = $PSScriptRoot
$config = Get-Content (Join-Path $raiz 'winrm.json') -Raw | ConvertFrom-Json
$logDir = Join-Path $env:ProgramData 'BancoLitoral'
New-Item -Path $logDir -ItemType Directory -Force | Out-Null
$log = Join-Path $logDir 'winrm-bootstrap.log'

function Write-Etapa([string] $mensaje) {
    Add-Content -LiteralPath $log -Value "$(Get-Date -Format o) $mensaje"
}

try {
    Write-Etapa 'Instalando controladores VirtIO.'
    foreach ($driver in @('NetKVM\2k25\amd64\netkvm.inf', 'vioserial\2k25\amd64\vioser.inf')) {
        $inf = Join-Path $raiz $driver
        & pnputil.exe /add-driver $inf /install | Add-Content -LiteralPath $log
        if ($LASTEXITCODE -notin @(0, 3010)) { throw "pnputil devolvió $LASTEXITCODE en $driver" }
    }

    $msi = Join-Path $raiz 'guest-agent\qemu-ga-x86_64.msi'
    $install = Start-Process msiexec.exe -ArgumentList @('/i', "`"$msi`"", '/qn', '/norestart') -PassThru -Wait
    if ($install.ExitCode -notin @(0, 3010)) { throw "QEMU Guest Agent MSI devolvió $($install.ExitCode)" }
    Set-Service QEMU-GA -StartupType Automatic
    Start-Service QEMU-GA

    for ($i = 0; $i -lt 30; $i++) {
        $nic = @(Get-NetAdapter | Where-Object { ($_.MacAddress -replace '[-:]','') -ieq $config.mac })
        if ($nic.Count -eq 1) { break }
        Start-Sleep -Seconds 2
    }
    if ($nic.Count -ne 1) { throw 'No se encontró el adaptador VirtIO del inventario.' }
    $indice = $nic[0].ifIndex
    Set-NetIPInterface -InterfaceIndex $indice -AddressFamily IPv4 -Dhcp Disabled
    if (-not (Get-NetIPAddress -InterfaceIndex $indice -IPAddress $config.ip -ErrorAction SilentlyContinue)) {
        New-NetIPAddress -InterfaceIndex $indice -IPAddress $config.ip -PrefixLength $config.prefijo | Out-Null
    }
    Set-DnsClientServerAddress -InterfaceIndex $indice -ResetServerAddresses
    $rutas = @(Get-NetRoute -PolicyStore ActiveStore | Where-Object {
        $_.DestinationPrefix -in @('0.0.0.0/0', '::/0')
    })
    if ($rutas) { throw 'El servidor tiene una ruta por defecto inesperada.' }
    Write-Etapa 'IPv4 privada establecida sin puerta de enlace.'

    Set-LocalUser -Name Administrator -Password (ConvertTo-SecureString $config.administrador -AsPlainText -Force)
    Import-Certificate -FilePath (Join-Path $raiz 'ca.cer') -CertStoreLocation Cert:\LocalMachine\Root | Out-Null
    $pfxPass = ConvertTo-SecureString $config.pfx -AsPlainText -Force
    $cert = Import-PfxCertificate -FilePath (Join-Path $raiz 'winrm.pfx') -Password $pfxPass `
        -CertStoreLocation Cert:\LocalMachine\My
    if (-not $cert.HasPrivateKey) { throw 'El certificado WinRM carece de clave privada.' }

    Enable-PSRemoting -Force -SkipNetworkProfileCheck | Out-Null
    Set-Item WSMan:\localhost\Service\AllowUnencrypted $false
    Set-Item WSMan:\localhost\Service\Auth\Basic $false
    Set-Item WSMan:\localhost\Service\Auth\Negotiate $true
    New-Item -Path WSMan:\localhost\Listener -Transport HTTPS -Address '*' `
        -HostName $config.dns -CertificateThumbPrint $cert.Thumbprint -Force | Out-Null
    Get-NetFirewallRule -Name 'BancoLitoral-WinRM-HTTPS' -ErrorAction SilentlyContinue | Remove-NetFirewallRule
    New-NetFirewallRule -Name 'BancoLitoral-WinRM-HTTPS' -DisplayName 'WinRM HTTPS del controlador Banco Litoral' `
        -Direction Inbound -Action Allow -Profile Any -Protocol TCP -LocalPort 5986 `
        -LocalAddress $config.ip -RemoteAddress $config.controlador | Out-Null
    Get-ChildItem WSMan:\localhost\Listener | Where-Object { 'Transport=HTTP' -in $_.Keys } | Remove-Item -Recurse -Force
    Get-NetFirewallRule -Name 'WINRM-HTTP-In-TCP*' -ErrorAction SilentlyContinue | Disable-NetFirewallRule
    Set-Service WinRM -StartupType Automatic
    Write-Etapa 'WinRM HTTPS listo para el anfitrión autorizado.'
} catch {
    Write-Etapa "ERROR: $($_.Exception.Message)"
    throw
}
