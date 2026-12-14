"""Missão do Meta_GPT sobre as leituras do Johnny 5 (Etapa 2, local).

  python missao.py <pedido_id> <PROPOSITO.md>     gera saidas/pareceres/<pedido_id>/parecer.md
  python missao.py autoteste

Roda num container na rede johnny5_interna (mesmo Ollama do Johnny 5, nada sai do PC).
Lê só leitura.md das leituras do pedido; o parecer nasce em quarentena (restrito_local):
o humano revisa e decide, como faz com as leituras. Este código não guarda dados.
"""
import datetime as dt
import json
import os
import sys
import urllib.request
from pathlib import Path

SAIDAS = Path(os.environ.get("SAIDAS", "/saidas"))
OLLAMA = os.environ.get("JOHNNY5_OLLAMA", "http://johnny5-ollama:11434")
MODELO = os.environ.get("MISSAO_MODELO", "qwen2.5:7b")
USAVEIS = ("lida", "divergente")
# shortcut: corta cada texto para caber no num_ctx 4096; quebrar em partes se o parecer sair raso.
MAX_LEITURA, MAX_EXTRATO = 7000, 1500

EXTRAIR = """Você ajuda a cumprir um PROPÓSITO usando a leitura de UM documento.
PROPÓSITO:
{proposito}

LEITURA DO DOCUMENTO "{nome}" (status do Johnny 5: {status}):
{texto}

Liste só os fatos deste documento que importam para o propósito: números, datas, valores, partes,
condições, com a parte do documento de onde vieram. Não invente nada. Se nada importa, responda: NADA."""

CONSOLIDAR = """Você é o relator. Cumpra o PROPÓSITO usando só os fatos abaixo, tirados dos documentos.
PROPÓSITO:
{proposito}

FATOS POR DOCUMENTO:
{fatos}

Escreva em português, com estas seções:
1. O que os documentos confirmam (cite o documento)
2. O que os documentos contradizem ou põem em risco
3. O que falta saber (documentos ou dados que não apareceram)
4. Parecer (direto, com o grau de confiança)
5. Resumo para leigo (5 linhas)
Não invente fatos. Se algo não está nos fatos, diga que não está."""


def chamar(prompt: str) -> str:
    corpo = json.dumps({"model": MODELO, "prompt": prompt, "stream": False,
                        "options": {"num_ctx": 4096, "temperature": 0}}).encode()
    req = urllib.request.Request(f"{OLLAMA}/api/generate", corpo, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as r:
        return json.loads(r.read())["response"].strip()


def leituras(pedido: dict):
    for a in pedido["arquivos"]:
        md = SAIDAS / "leituras" / a["sha256"][:16] / "leitura.md"
        nome = a["arquivo"].replace("\\", "/").rsplit("/", 1)[-1]
        yield nome, a["status"], (md.read_text(encoding="utf-8") if a["status"] in USAVEIS and md.is_file() else None)


def missao(pedido_id: str, proposito_md: str) -> Path:
    pedido = json.loads((SAIDAS / "pedidos" / f"{pedido_id}.json").read_text(encoding="utf-8"))
    proposito = Path(proposito_md).read_text(encoding="utf-8").strip()
    fatos, fora = [], []
    for nome, status, texto in leituras(pedido):
        if texto is None:
            fora.append(f"- {nome} ({status}): fora do parecer")
            continue
        print(f"lendo para o propósito: {nome}", flush=True)
        r = chamar(EXTRAIR.format(proposito=proposito, nome=nome, status=status, texto=texto[:MAX_LEITURA]))
        if r.upper() != "NADA":
            aviso = " [DIVERGENTE: os dois leitores discordaram]" if status == "divergente" else ""
            fatos.append(f"## {nome}{aviso}\n{r[:MAX_EXTRATO]}")
    print("consolidando o parecer", flush=True)
    parecer = chamar(CONSOLIDAR.format(proposito=proposito, fatos="\n\n".join(fatos) or "(nenhum fato relevante)"))
    destino = SAIDAS / "pareceres" / pedido_id
    destino.mkdir(parents=True, exist_ok=True)
    cab = (f"<!-- classificacao: restrito_local | em quarentena | modelo local {MODELO} | "
           f"{dt.datetime.now().isoformat(timespec='seconds')} | pedido {pedido_id} -->\n"
           f"# Parecer da missão (RASCUNHO para revisão humana)\n\n"
           f"Usou {len(fatos)} documento(s) com fatos relevantes; pedido em estado '{pedido['estado']}'.\n"
           + ("\n".join(fora) + "\n" if fora else "") + "\n")
    (destino / "parecer.md").write_text(cab + parecer + "\n\n---\n# Fatos usados\n\n" + "\n\n".join(fatos) + "\n",
                                        encoding="utf-8")
    print(f"parecer: pareceres/{pedido_id}/parecer.md (em quarentena)")
    return destino / "parecer.md"


def autoteste():
    import tempfile
    global SAIDAS, chamar
    with tempfile.TemporaryDirectory() as t:
        SAIDAS = Path(t)
        (SAIDAS / "pedidos").mkdir()
        arqs = [("a" * 64, "lida", "valor 100"), ("b" * 64, "divergente", "data 2026"),
                ("c" * 64, "falha", None), ("d" * 64, "lida", "sem relação")]
        for sha, _, txt in arqs:
            if txt:
                (SAIDAS / "leituras" / sha[:16]).mkdir(parents=True)
                (SAIDAS / "leituras" / sha[:16] / "leitura.md").write_text(txt, encoding="utf-8")
        ped = {"id": "p1", "estado": "quarentena",
               "arquivos": [{"arquivo": f"X/doc{i}.pdf", "sha256": s, "status": st} for i, (s, st, _) in enumerate(arqs)]}
        (SAIDAS / "pedidos" / "p1.json").write_text(json.dumps(ped), encoding="utf-8")
        (SAIDAS / "prop.md").write_text("checar valores", encoding="utf-8")
        vistos = []
        chamar = lambda p: (vistos.append(p), "NADA" if "sem relação" in p else "fato X")[1]
        txt = missao("p1", str(SAIDAS / "prop.md")).read_text(encoding="utf-8")
        assert "restrito_local" in txt and "doc2.pdf (falha): fora do parecer" in txt
        assert "## doc0.pdf\n" in txt and "doc1.pdf [DIVERGENTE" in txt and "## doc3.pdf" not in txt
        assert len(vistos) == 4 and "checar valores" in vistos[-1]
    print("autoteste ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["autoteste"]:
        autoteste()
    elif len(sys.argv) == 3:
        missao(*sys.argv[1:])
    else:
        sys.exit(__doc__)
