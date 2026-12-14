# Roda a missão do Meta_GPT no PC, com o mesmo Ollama do Johnny 5 (nada sai do PC).
#   .\rodar_missao.ps1 <pedido_id> <proposito>      ex.: .\rodar_missao.ps1 20261214-105345-claude-e7f63f MRPG_MOD2
# Propósitos ficam em Johnny5_saidas\propositos\<nome>.md. O parecer sai em
# Johnny5_saidas\pareceres\<pedido_id>\parecer.md, em quarentena (você revisa antes de mandar a qualquer nuvem).
param([Parameter(Mandatory)][string]$Pedido, [Parameter(Mandatory)][string]$Proposito)
$saidas = Join-Path $HOME "DAISUGI_TECNOLOGIAS\Johnny5_saidas"
$estado = (Get-Content (Join-Path $saidas "pedidos\$Pedido.json") -Raw | ConvertFrom-Json).estado
if ($estado -eq "lendo") { throw "O Johnny 5 ainda está lendo este pedido. Espere terminar (um modelo por vez)." }
docker run --rm --network johnny5_interna --memory 2g --read-only --tmpfs /tmp `
  -v "${saidas}:/saidas" -v "${PSScriptRoot}:/missoes:ro" `
  johnny5:latest python /missoes/missao.py $Pedido "/saidas/propositos/$Proposito.md"
