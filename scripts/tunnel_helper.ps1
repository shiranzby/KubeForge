# KubeForge One-Click Windows SSH Tunnel Launcher (8 Core + 12 Optional = 20 Ports)
# Default 8 Core Ports:
#   10088 Kuboard v3 | 8080 Jenkins LTS | 13000 Grafana | 18080 kubeforge-go
#   18086 kubeforge-frontend | 18443 Argo CD | 19090 Prometheus | 19093 Alertmanager
# Optional 12 Lab Ports (-WithOptionalPorts):
#   17000 Ceph Dashboard | 15672 RabbitMQ UI | 18082 Kafka UI | 18085 Harbor
#   18444 Rancher | 19097 Tekton UI | 20001 Kiali | 15601 Kibana
#   18088 SkyWalking UI | 18089 Pinpoint Web | 18090 Open WebUI | 11434 Ollama API
# Usage:
#   powershell -ExecutionPolicy Bypass -File scripts/tunnel_helper.ps1 -User <VM_USER> -KeyPath "$HOME\.ssh\id_k8s_learn"
#   Add -WithOptionalPorts for Ch 14..22 labs (17000/15672/18082/18085/18444/19097/20001/15601/18088/18089/18090/11434).
param(
  [string]$Project = "",
  [string]$Zone    = "us-central1-a",
  [string]$VmName  = "k8s-mgr",
  [string]$User    = $env:USERNAME,
  [string]$KeyPath = "",
  [switch]$WithOptionalPorts
)

$ErrorActionPreference = "Stop"

if (-not $Project) {
  $envProj = $env:GCP_PROJECT
  if ($envProj) {
    $Project = $envProj
  } else {
    try {
      $gcProj = (& gcloud config get-value project 2>$null | Out-String).Trim()
      if ($gcProj -and $gcProj -ne "(unset)") {
        $Project = $gcProj
      }
    } catch {}
  }
  if (-not $Project) {
    $Project = "k8s-learn-shy"
    Write-Host "No -Project given; falling back to default '$Project'." -ForegroundColor DarkGray
  }
}

Write-Host "Fetching ephemeral external IP of $VmName ($Project / $Zone)..." -ForegroundColor Cyan
$mgrIp = (& gcloud compute instances describe $VmName --zone=$Zone --project=$Project --format="value(networkInterfaces[0].accessConfigs[0].natIP)" | Out-String).Trim()
if (-not $mgrIp) {
  throw "$VmName has no external IP (is it TERMINATED?). Start it with: gcloud compute instances start $VmName --zone=$Zone --project=$Project"
}

$sshArgs = @("-N", "-o", "ServerAliveInterval=30", "-o", "ServerAliveCountMax=3")
if ($KeyPath -and (Test-Path $KeyPath)) {
  $sshArgs += @("-i", $KeyPath)
} elseif ($KeyPath) {
  Write-Warning "KeyPath '$KeyPath' not found; falling back to default SSH agent/keys."
}

$tunnels = @(
  @{ Port = 10088; Label = "Kuboard v3         : http://127.0.0.1:10088" },
  @{ Port = 8080;  Label = "Jenkins LTS        : http://127.0.0.1:8080" },
  @{ Port = 13000; Label = "Grafana            : http://127.0.0.1:13000" },
  @{ Port = 18080; Label = "kubeforge-go (pf)  : http://127.0.0.1:18080" },
  @{ Port = 18086; Label = "kubeforge-web (pf) : http://127.0.0.1:18086" },
  @{ Port = 18443; Label = "Argo CD UI         : https://127.0.0.1:18443" },
  @{ Port = 19090; Label = "Prometheus         : http://127.0.0.1:19090" },
  @{ Port = 19093; Label = "Alertmanager       : http://127.0.0.1:19093" }
)

if ($WithOptionalPorts) {
  $tunnels += @(
    @{ Port = 17000; Label = "Ceph Dashboard     : http://127.0.0.1:17000" },
    @{ Port = 15672; Label = "RabbitMQ UI        : http://127.0.0.1:15672" },
    @{ Port = 18082; Label = "Kafka UI           : http://127.0.0.1:18082" },
    @{ Port = 18085; Label = "Harbor             : http://127.0.0.1:18085" },
    @{ Port = 18444; Label = "Rancher            : https://127.0.0.1:18444" },
    @{ Port = 19097; Label = "Tekton UI          : http://127.0.0.1:19097" },
    @{ Port = 20001; Label = "Kiali Mesh         : http://127.0.0.1:20001" },
    @{ Port = 15601; Label = "Kibana             : http://127.0.0.1:15601" },
    @{ Port = 18088; Label = "SkyWalking UI      : http://127.0.0.1:18088" },
    @{ Port = 18089; Label = "Pinpoint Web       : http://127.0.0.1:18089" },
    @{ Port = 18090; Label = "Open WebUI         : http://127.0.0.1:18090" },
    @{ Port = 11434; Label = "Ollama API         : http://127.0.0.1:11434" }
  )
}

Write-Host "Opening encrypted SSH -L tunnels to $User@$mgrIp (note: IP changes after VM restart)..." -ForegroundColor Green
foreach ($t in $tunnels) {
  Write-Host ("  " + $t.Label)
  $sshArgs += @("-L", "$($t.Port):127.0.0.1:$($t.Port)")
}
if (-not $WithOptionalPorts) {
  Write-Host "Tip: Pass -WithOptionalPorts for 12 lab ports: 17000,15672,18082,18085,18444,19097,20001,15601,18088,18089,18090,11434." -ForegroundColor DarkGray
}
Write-Host "Press Ctrl+C to close tunnels cleanly." -ForegroundColor Yellow

$sshArgs += "$User@$mgrIp"
& ssh @sshArgs
