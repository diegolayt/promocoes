r"""Avisa quando uma fonte de ofertas passa de 48 h sem novidade.

Uso:
  python fontes_paradas.py            só mostra a situação de cada fonte
  python fontes_paradas.py --avisar   (GitHub Actions) abre, atualiza ou fecha uma issue no repositório

O GitHub manda e-mail quando a issue abre, quando outra fonte para e quando tudo volta. Fonte que continua parada
não gera e-mail novo a cada rodada. Só usa GITHUB_TOKEN e GITHUB_REPOSITORY, que o próprio Actions fornece.
"""
import json, os, re, sys, urllib.request
from datetime import datetime, timedelta, timezone

from ofertas_estaticas import BOT, BR, DOM, baixar

LIMITE = timedelta(hours=48)
FONTES = {
    "Shopee (bot)": [BOT + "feed.json", BOT + "feed.eletronicos.json"],
    "Shopee (vitrine)": [BOT + "vitrine.shopee.json"],
    "Amazon (radar)": [BOT + "feed.radar.json"],
    "Amazon (vitrine)": [DOM + "/data/amazon.json"],
    "Mercado Livre (bot)": [BOT + "feed.mercadolivre.json", BOT + "vitrine.mercadolivre.json"],
    "Mercado Livre (vitrine)": [DOM + "/data/mercadolivre.json"],
}
TITULO = "Fonte de ofertas parada há mais de 48 h"
ROBO = "github-actions[bot]"


def mais_nova(itens, loja):
    datas = []
    for x in itens:
        if x.get("loja") != loja:
            continue
        try:
            d = datetime.fromisoformat((x.get("publicadoEm") or x.get("precoEm") or "").replace("Z", "+00:00"))
        except ValueError:
            continue
        datas.append(d if d.tzinfo else d.replace(tzinfo=BR))
    return max(datas, default=None)


def situacao(agora):
    """{fonte: data da oferta mais nova}; None = não deu para ler agora (não conta como parada nem como normal)."""
    saida = {}
    for nome, urls in FONTES.items():
        loja = {"S": "shopee", "A": "amazon", "M": "mercadolivre"}[nome[0]]
        saida[nome] = mais_nova([x for u in urls for x in baixar(u)], loja)
    return saida


def decidir(fontes, antes, agora):
    """Fontes paradas agora. As que não deu para ler ficam como estavam no último aviso."""
    return {n for n, d in fontes.items() if (n in antes if d is None else agora - d > LIMITE)}


def texto(paradas, fontes, dono):
    linhas = [f"@{dono}, estas fontes estão há mais de 48 h sem oferta nova:", ""]
    for n in sorted(paradas):
        d = fontes[n]
        linhas.append(f"- **{n}**: última oferta em {d.astimezone(BR):%d/%m/%Y às %Hh%M}" if d else f"- **{n}**: sem data (não deu para ler agora)")
    linhas += ["", "O site continua no ar com as outras fontes. Esta issue fecha sozinha quando todas voltarem.",
               f"<!-- paradas: {json.dumps(sorted(paradas))} -->"]
    return "\n".join(linhas)


def api(metodo, caminho, corpo=None):
    req = urllib.request.Request(f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}{caminho}", method=metodo,
                                 data=json.dumps(corpo).encode() if corpo is not None else None,
                                 headers={"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "Accept": "application/vnd.github+json",
                                          "User-Agent": "diegola-site", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read().decode("utf-8"))


def avisar(fontes, agora):
    # o repositório é público: só vale issue aberta pelo próprio robô
    abertas = [i for i in api("GET", "/issues?state=open&per_page=100") if i["title"] == TITULO and i["user"]["login"] == ROBO]
    issue = abertas[0] if abertas else None
    m = re.search(r"<!-- paradas: (\[.*?\]) -->", (issue or {}).get("body") or "")
    antes = set(json.loads(m.group(1))) if m else set()
    paradas = decidir(fontes, antes, agora)
    corpo = texto(paradas, fontes, os.environ["GITHUB_REPOSITORY"].split("/")[0])
    if not issue:
        if paradas:
            print("issue aberta:", api("POST", "/issues", {"title": TITULO, "body": corpo})["html_url"])
        return
    n = f"/issues/{issue['number']}"
    if not paradas:
        api("POST", n + "/comments", {"body": "Todas as fontes voltaram a ter oferta nova."})
        api("PATCH", n, {"state": "closed"})
        print("issue fechada")
    elif paradas != antes:
        api("PATCH", n, {"body": corpo})
        if paradas - antes:
            api("POST", n + "/comments", {"body": "Parou também: " + ", ".join(sorted(paradas - antes)) + "."})
        print("issue atualizada")
    else:
        print("nada mudou desde o último aviso")


def main():
    agora = datetime.now(timezone.utc)
    fontes = situacao(agora)
    for n, d in fontes.items():
        estado = "não deu para ler" if d is None else ("PARADA" if agora - d > LIMITE else "ok")
        print(f"  {n:<24} {estado:<17} {d.astimezone(BR).strftime('%d/%m/%Y %H:%M') if d else ''}")
    if "--avisar" in sys.argv:
        avisar(fontes, agora)


if __name__ == "__main__":
    main()
