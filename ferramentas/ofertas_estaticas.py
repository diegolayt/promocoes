r"""Páginas de oferta de ELETRÔNICOS com as ofertas escritas no HTML (o Google e as IAs leem; JavaScript não precisa).

Gera:
  ofertas/<categoria>/index.html   (celular, placa de vídeo, memória RAM, SSD, mouse, teclado, headset, monitor, notebook, console)
  ofertas/index.html               (todas as categorias, com as 4 melhores de cada)
E preenche os blocos marcados com <!--ELETRONICOS:inicio--> ... <!--ELETRONICOS:fim--> em:
  index.html (home) e promocoes/index.html (dentro do #grade, o app.js troca pelas ao vivo).
(As páginas de e-book saíram do site em 08/12/2026 e viraram redirecionamento: não são mais preenchidas.)

Quem roda é o GitHub Actions (.github/workflows/ofertas.yml), com a cópia deste arquivo que está no repositório:
mudou algo aqui, em dicas.py ou em _textos-ofertas, envie para o diegolayt/promocoes, senão o site continua com a versão antiga.

Uso:
  python ofertas_estaticas.py              gera tudo (lê os feeds do bot no GitHub)
  python ofertas_estaticas.py --publicar   gera e envia pro GitHub (diegolayt/promocoes)
"""
import html, json, math, re, subprocess, sys, time, unicodedata, urllib.request
from urllib.parse import quote, urlparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SITE = AQUI.parent
DOM = "https://diegola.com.br"
TELEGRAM = "https://t.me/promocoestecnologia"
BOT = "https://raw.githubusercontent.com/diegolayt/diegola-promocoes-bot/main/data/"
FEEDS = [BOT + n + ".json" for n in ["feed", "feed.eletronicos", "feed.radar", "feed.mercadolivre", "vitrine.mercadolivre", "vitrine.shopee"]] + [DOM + "/data/amazon.json", DOM + "/data/mercadolivre.json"]
# 26/12/2026: feed.radar entrou (é o único com Amazon atual) e o AliExpress saiu (decisão de 21/12, igual ao promocoes/app.js).
LOJAS = {"amazon": "Amazon", "mercadolivre": "Mercado Livre", "shopee": "Shopee", "kabum": "KaBuM!", "magalu": "Magalu"}
BR = timezone(timedelta(hours=-3))
VALIDADE_DIAS = 5
POR_PAGINA = 24
MINIMO_OFERTAS = 100

ACESSORIO = r"capa|capinha|pel[ií]cula|suporte|cabo|adaptador|case\b|skin|adesivo|limpeza|r[eé]plica|usad[oa]|seminov|recondicionad|vitrine"
# slug, nome curto, título da página, regex que entra, regex que sai, preço mínimo, dicas (texto fixo, curto)
CATEGORIAS = [
    ("celular", "Celular", "Celular em promoção hoje",
     r"\b(smartphone|celular|iphone ?1\d|galaxy [asmz]\d|redmi|poco [xfmc]\d|moto g\d|motorola (edge|g\d))",
     ACESSORIO + r"|fone|smartwatch|rel[oó]gio|lente|power ?bank|bateria externa|trip[eé]|gimbal|carregador|controle|ring light|microfone|bast[aã]o|\bbml\b", 300,
     ["Para uso comum, 6 GB de RAM e 128 GB são confortáveis, e 8 GB com 256 GB duram mais anos; 4 GB já sofrem com WhatsApp e redes sociais abertos juntos.",
      "Confira se o modelo é a versão global ou nacional (garantia no Brasil) e se vem carregador na caixa.",
      "O preço \"de\" do anúncio nem sempre foi cobrado de verdade: compare com o histórico em um comparador antes de fechar."]),
    ("placa-de-video", "Placa de vídeo", "Placa de vídeo em promoção hoje",
     r"placa de v[ií]deo|\brtx ?\d{4}|\brx ?\d{4}|geforce|radeon|\bgtx ?\d{3,4}|\barc a\d{3}",
     ACESSORIO + r"|riser|cooler|notebook|pc gamer|computador|kit|gabinete|fonte \d|monitor|2048 ?sp|rx ?5[89]0\b", 400,
     ["Antes de comprar, confira se a fonte do PC aguenta (watts e conector PCIe) e se a placa cabe no gabinete (comprimento em mm).",
      "Para jogar em 1080p, 8 GB de memória de vídeo é o mínimo hoje; para 1440p, prefira 12 GB ou mais.",
      "Desconfie de placa muito abaixo do preço em vendedor sem reputação: compre de loja oficial ou com muitas vendas."]),
    ("memoria-ram", "Memória RAM", "Memória RAM em promoção hoje",
     r"mem[oó]ria (ram|ddr|desktop|notebook|gamer)|\bddr[345]\b",
     ACESSORIO + r"|cart[aã]o|pen ?drive|micro ?sd|celular|smartphone|notebook gamer|\bpc\b|computador|placa de v[ií]deo|placa m[aã]e|processador|kit upgrade", 60,
     ["DDR4 e DDR5 não são compatíveis entre si: veja qual a sua placa-mãe aceita antes de comprar.",
      "Para notebook, o formato é SODIMM; para PC de mesa, DIMM. O anúncio sempre diz qual é.",
      "Dois pentes iguais (dual channel) rendem mais que um pente só com a mesma capacidade."]),
    ("ssd", "SSD", "SSD em promoção hoje",
     r"\bssd\b|\bnvme\b",
     ACESSORIO + r"|gaveta|notebook|\bpc\b|computador|celular|dissipador|cart[aã]o", 80,
     ["SSD NVMe (M.2) é muito mais rápido que SATA, mas só funciona se o PC ou notebook tiver o encaixe M.2 NVMe.",
      "Para Windows e jogos, 1 TB é o tamanho mais equilibrado. Para comparar ofertas, veja o preço por GB em cada uma.",
      "Prefira marca conhecida com garantia no Brasil: SSD barato demais de marca desconhecida costuma ter capacidade falsa."]),
    ("mouse", "Mouse", "Mouse em promoção hoje",
     r"\bmouse\b",
     ACESSORIO + r"|mouse ?pad|mousepad|kit|combo|teclado e mouse|bungee|grip|feet|pez", 30,
     ["Mouse sem fio de 2,4 GHz (com receptor USB) tem menos atraso que o Bluetooth: melhor para jogar.",
      "Para jogos, procure sensor com DPI ajustável e peso abaixo de 80 g; para trabalho, conforto e bateria importam mais.",
      "Confira se o anúncio é do modelo original: mouse gamer famoso tem muita cópia em marketplace."]),
    ("teclado", "Teclado", "Teclado em promoção hoje",
     r"\bteclado",
     ACESSORIO + r"|piano|musical|tablet|keycap|tecla avulsa|switch avulso|kit|combo|mouse", 50,
     ["Teclado mecânico dura mais e tem switch trocável em muitos modelos; o de membrana é mais barato e silencioso.",
      "Layout ABNT2 tem o Ç; o padrão americano (ANSI) não. Confira no anúncio.",
      "Formato 75% ou TKL (sem teclado numérico) libera espaço na mesa para o mouse."]),
    ("headset", "Headset e fone", "Headset e fone de ouvido em promoção hoje",
     r"headset|fone de ouvido|fone bluetooth|fone sem fio|earbuds|airpods|galaxy buds|\bjbl tune",
     ACESSORIO + r"|estojo|almofada|espuma|ponteira|^microfone", 40,
     ["Para chamadas e jogos online, headset com microfone dedicado capta a voz melhor que fone bluetooth comum.",
      "Cancelamento de ruído ativo (ANC) faz diferença em ônibus e metrô; no anúncio procure ANC, não só isolamento.",
      "Bluetooth 5.0 ou mais novo segura melhor a conexão e gasta menos bateria."]),
    ("monitor", "Monitor", "Monitor em promoção hoje",
     r"\bmonitor\b",
     ACESSORIO + r"|bab[aá]|card[ií]ac|press[aã]o|bra[cç]o|glicose|monitoramento|card[ií]o|de sinais|est[uú]dio|caixa de som|retorno", 300,
     ["Para jogos, 144 Hz ou mais deixa tudo mais fluido; para trabalho, resolução e tamanho importam mais.",
      "Painel IPS tem cores melhores; VA tem preto mais profundo; TN é o mais barato e o que tem as piores cores.",
      "Em 27 polegadas, a resolução 1440p (QHD) fica bem mais nítida que 1080p."]),
    ("notebook", "Notebook", "Notebook em promoção hoje",
     r"\bnotebook|\blaptop|macbook|chromebook",
     ACESSORIO + r"|mochila|bolsa|cooler|base|carregador|fonte|teclado|bateria|tela para|dobradi|^mem[oó]ria|^ssd\b|mouse|hub|dock|mesa|apoio", 1000,
     ["Para estudo e trabalho, 8 GB de RAM e SSD já resolvem; 16 GB se você deixa muitas abas e programas abertos.",
      "Notebook com HD (disco comum) no lugar de SSD fica lento: evite mesmo se for mais barato.",
      "Para jogar, o que manda é a placa de vídeo dedicada (RTX ou RX), não só o processador."]),
    ("console", "Console", "Console em promoção hoje: PS5, Xbox e Switch",
     r"^(console |bundle |sony |microsoft |novo |video ?game )*(playstation ?5|ps5\b|xbox series|nintendo switch)",  # no começo: "Jogo X - PS5" não é console
     ACESSORIO + r"|controle|jogo|game\b|m[ií]dia|headset|carregador|base|dock|cooler|volante|cart[aã]o|gift|assinatura|ventoinha", 1000,
     ["A versão digital (sem leitor de disco) sai mais barata, mas os jogos só podem ser comprados na loja online.",
      "Compre de loja oficial ou vendedor com muitas vendas: console é alvo comum de anúncio falso.",
      "Confira se o pacote inclui jogo ou controle extra: às vezes compensa mais que o desconto sozinho."]),
]


# guia de compra em /dicas/ ligado a cada categoria (só entra se o artigo existir)
GUIAS = {"placa-de-video": "placa-de-video-custo-beneficio", "memoria-ram": "memoria-ram-ddr4-ou-ddr5", "ssd": "ssd-nvme-ou-sata",
         "celular": "celular-custo-beneficio", "mouse": "mouse-gamer-barato", "monitor": "monitor-gamer-barato",
         "headset": "melhor-fone-bluetooth-barato", "notebook": "volta-as-aulas"}
GUIAS_HOME = ["volta-as-aulas", "fonte-para-rtx-5060", "placa-de-video-para-ryzen-5-5500", "memoria-ram-ddr4-ou-ddr5", "ssd-nvme-ou-sata"]  # além de celular e placa de vídeo


def guia_html(slug):
    g = GUIAS.get(slug)
    if not g or not (SITE / "dicas" / g / "index.html").exists():
        return ""
    t = (SITE / "dicas" / g / "index.html").read_text(encoding="utf-8")
    m = re.search(r"<h1>(.*?)</h1>", t)
    return f'<p class="guia-link"><b>Guia completo:</b> <a href="/dicas/{g}/">{m.group(1) if m else "como escolher"}</a></p>'


# títulos e descrições próprios pro Google (as outras categorias usam o padrão)
titulo_seo = {"celular": "Celular em promoção hoje: ofertas por preço | Diegola",
              "placa-de-video": "Placa de vídeo em promoção hoje: RTX e RX | Diegola"}
descricao_seo = {"celular": "Celular em promoção hoje, com preço e loja de cada oferta, e o que esperar de RAM, câmera e atualização em cada faixa de preço.",
                 "placa-de-video": "Placa de vídeo em promoção hoje, com preço e loja, e uma tabela de RTX e RX com o menor preço que achamos e a fonte mínima de cada uma."}


def texto_extra(slug):
    """Texto próprio da categoria: ferramentas/_textos-ofertas/<slug>.md, no mesmo formato dos artigos.
    (Fica aqui, e não em dicas-fonte, porque o GitHub Actions precisa ler. O "_" faz o Pages não publicar a pasta.)"""
    arq = AQUI / "_textos-ofertas" / f"{slug}.md"
    if not arq.exists():
        return ""
    from dicas import corpo_html
    return corpo_html({"corpo": arq.read_text(encoding="utf-8-sig").strip(), "sem_grupo": True})[0]


def minusc(s):
    """'Memória RAM' -> 'memória RAM', 'SSD' -> 'SSD' (sigla fica em maiúscula)."""
    return " ".join(p if p.isupper() else p.lower() for p in s.split())


def sem_acento(s):
    return unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower()


def esc(s):
    return html.escape(str(s), quote=True)


def real(v):
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def baixar(url):
    for tentativa in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "diegola-site"})
            with urllib.request.urlopen(req, timeout=40) as r:
                dados = json.loads(r.read().decode("utf-8"))
            return dados if isinstance(dados, list) else (dados.get("itens") or dados.get("ofertas") or [])
        except Exception as e:
            print("  aviso: falhou", url.rsplit("/", 1)[-1], e)
            time.sleep(3 * (tentativa + 1))
    return []


def carregar():
    agora = datetime.now(timezone.utc)
    vistos, saida = set(), []
    for u in FEEDS:
        for x in baixar(u):
            try:
                preco = float(x.get("preco") or 0)
            except (TypeError, ValueError):
                continue
            link, titulo = x.get("link") or "", (x.get("titulo") or "").strip()
            if not (preco > 0 and link_da_loja(link, x.get("loja")) and titulo and x.get("loja") in LOJAS and x.get("imagem")):
                continue
            quando = x.get("publicadoEm") or x.get("precoEm") or ""
            try:
                dt = datetime.fromisoformat(quando.replace("Z", "+00:00"))
                if agora - dt > timedelta(days=VALIDADE_DIAS):
                    continue
            except ValueError:
                dt = None
            chave = re.sub(r"\W+", " ", sem_acento(titulo))[:48]
            if chave in vistos:
                continue
            vistos.add(chave)
            try:
                de = float(x.get("precoDe") or 0)
            except (TypeError, ValueError):
                de = 0
            de = de if de > preco else 0
            off = round((1 - preco / de) * 100) if de else 0
            if off > 70:  # "de" inflado pelo vendedor: a oferta fica, sem o desconto
                de = off = 0
            if acima_do_teto(sem_acento(titulo), preco):
                continue
            saida.append({"titulo": titulo, "t": sem_acento(titulo), "loja": x["loja"], "link": link, "imagem": foto_leve(x["imagem"]), "preco": preco,
                          "de": de, "off": off, "nota": float(x.get("nota") or 0), "vendidos": int(float(x.get("vendidos") or 0)),
                          "oficial": bool(x.get("lojaOficial")), "quando": dt})
    return saida


# Mesmas travas do promocoes/app.js: mudou aqui, mude lá.
DOMINIOS = {"mercadolivre": ("mercadolivre.com.br", "mercadolivre.com", "meli.la"), "amazon": ("amazon.com.br", "amzn.to"),
            "shopee": ("shopee.com.br", "shope.ee"), "kabum": ("kabum.com.br",), "magalu": ("magazineluiza.com.br", "magazinevoce.com.br", "magalu.com")}
# Preço máximo para ser chamado de promoção, por placa (tabela do guia placa-de-video-custo-beneficio, 26/12/2026).
TETO_DE_PRECO = [(r"rtx ?5060 ?ti.*16 ?gb", 5600), (r"rtx ?5060 ?ti", 4600), (r"rtx ?5060", 3800), (r"rtx ?5070(?! ?ti)", 7000),
                 (r"rx ?9070(?! ?xt)", 7000), (r"rx ?9060 ?xt.*16 ?gb", 4600), (r"rx ?7600(?! ?xt)", 3000), (r"rx ?9050", 2720), (r"rtx ?3050", 1760),
                 (r"rtx ?3060(?! ?ti)", 3100)]  # 3060: menor preço achado em 28/12/2026 (Terabyte)


def link_da_loja(link, loja):
    """Só link https da própria loja: feed adulterado não leva o visitante para outro site."""
    u = urlparse(link)
    h = u.hostname or ""
    return u.scheme == "https" and any(h == d or h.endswith("." + d) for d in DOMINIOS.get(loja, ()))


def acima_do_teto(t, preco):
    if re.search(r"notebook|laptop|\bpc\b|computador", t):
        return False
    return next((preco > teto for placa, teto in TETO_DE_PRECO if re.search(placa, t)), False)


def foto_leve(url):
    """Miniatura da loja: a foto original passa de 1 MB."""
    if re.fullmatch(r"https://(cf\.shopee\.com\.br|down-br\.img\.susercontent\.com)/file/[\w-]+", url):
        return url + "_tn.webp"
    if "mlstatic.com" in url:
        return re.sub(r"-F\.(jpg|webp)$", "-O.webp", url)
    return url.replace("._AC_SL500_.", "._AC_SL300_.")


RESERVA = {k: f"/assets/lojas/{k}.png" for k in ("amazon", "shopee", "mercadolivre", "kabum", "magalu")}


def tamanho_foto(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 diegola-site"})
        with urllib.request.urlopen(req, timeout=15) as r:
            return len(r.read())
    except Exception:
        return 0


def acertar_foto(o):
    """Foto do Telegram (telesco.pe) expira em 1 a 2 dias e traz a arte de outros canais: usa a da Amazon pelo código
    do produto. Sem foto da loja, a oferta não entra."""
    if "telesco.pe" not in o["imagem"]:
        return
    m = re.search(r"/dp/(\w{10})", o["link"])
    amz = f"https://m.media-amazon.com/images/P/{m.group(1)}.01._SL300_.jpg" if m else ""
    t = tamanho_foto(amz) if amz else 0
    # sem foto, a Amazon devolve um gif de 43 bytes; 0 = falhou a rede agora
    o["imagem"] = amz if t > 1500 else ""
    o["sem_foto"] = m.group(1) if m and 0 < t <= 1500 else ""


def reserva(o):
    return f"""onerror="this.onerror=null;this.src='{RESERVA[o["loja"]]}'" """


def pontos(o):
    return o["off"] + o["nota"] * 4 + math.log10(o["vendidos"] + 1) * 4 + (6 if o["oficial"] else 0)


def da_categoria(todas, cat):
    _, _, _, entra, sai, minimo, _ = cat
    e, s = re.compile(entra), re.compile(sai + r"|placa-?m[aã]e|processador|\bcpu\b|projetor|(?<!apple )airpods")
    # o tipo do produto vem no começo do título; no fim o AliExpress lista "compatível com celular, PS5..."
    lista = [o for o in todas if e.search(o["t"][:45]) and not s.search(o["t"]) and o["preco"] >= minimo]
    return sorted(lista, key=pontos, reverse=True)


def numeros(o):
    """Nota e vendas, só quando a loja informa."""
    p = [f'★ {str(round(o["nota"], 1)).replace(".", ",")}'] if o["nota"] >= 4 else []
    if o["vendidos"] >= 100:
        p.append(f'{o["vendidos"] // 1000} mil+ vendidos' if o["vendidos"] >= 1000 else f'{o["vendidos"]}+ vendidos')
    return " · ".join(p)


def vitrine_topo(ofertas):
    """As 9 ofertas do topo da home (3 de cada loja), já no HTML e com link direto pro produto."""
    return "".join(
        f'<a class="item" href="{esc(o["link"])}" target="_blank" rel="sponsored nofollow noopener">'
        f'<img src="{esc(o["imagem"])}" alt="" {reserva(o)}referrerpolicy="no-referrer" width="160" height="160">'
        + (f'<span class="off">-{o["off"]}%</span>' if o["off"] >= 5 else "") +
        f'<span class="nome">{esc(o["titulo"])}</span><span class="valor">{real(o["preco"])}</span><span class="onde">{LOJAS[o["loja"]]}</span></a>'
        for o in ofertas)


def por_gb(o):
    """Preço por GB de SSD e memória RAM, calculado da capacidade escrita no título."""
    kit = re.search(r"\b([2-8]) ?x ?(\d+) ?gb", o["t"])
    gb = max([int(n) * (1000 if u == "tb" else 1) for n, u in re.findall(r"\b(\d+) ?(gb|tb)\b", o["t"])]
             + ([int(kit[1]) * int(kit[2])] if kit else []), default=0)
    return f"{real(o['preco'] / gb)} por GB" if gb else ""


def nas_lojas(lojas):
    """['Amazon', 'Mercado Livre'] -> 'na Amazon e no Mercado Livre'"""
    p = [("no " if l in ("Mercado Livre", "KaBuM!") else "na ") + l for l in lojas[:3]]
    return ", ".join(p[:-1]) + " e " + p[-1] if len(p) > 1 else p[0]


def card(o, com_gb=False):
    off = f'<span class="off">-{o["off"]}%</span>' if o["off"] >= 5 else ""
    de = f"<s>{real(o['de'])}</s>" if o["de"] else ""
    linha = " · ".join(x for x in (por_gb(o) if com_gb else "", numeros(o)) if x)
    prova = f'<span class="prova">{linha}</span>' if linha else ""
    return (f'<a class="card" href="{esc(o["link"])}" target="_blank" rel="sponsored nofollow noopener">{off}'
            f'<div class="foto"><img src="{esc(o["imagem"])}" alt="{esc(o["titulo"][:90])}" {reserva(o)}loading="lazy" referrerpolicy="no-referrer" width="300" height="300"></div>'
            f'<div class="info"><span class="loja">{LOJAS[o["loja"]]}</span><span class="nome">{esc(o["titulo"])}</span>'
            f'{prova}<div class="valor"><b>{real(o["preco"])}</b>{de}</div></div></a>')


def cartao_promo(o):
    """Mesmo formato do cartão que o promocoes/app.js desenha (o app troca pelas ao vivo quando carrega)."""
    selo = f'<span class="selo-desconto">−{o["off"]}%<small>OFF</small></span>' if o["off"] >= 5 else ""
    de = f'<span class="preco-de">{real(o["de"])}</span>' if o["de"] else ""
    eco = f'<span class="economia">Você economiza {real(o["de"] - o["preco"])}</span>' if o["de"] and o["off"] >= 5 else ""
    nota = f'<span class="etiqueta nota"><b>★</b> {str(round(o["nota"], 1)).replace(".", ",")}</span>' if o["nota"] >= 4 else ""
    return (f'<article class="cartao"><div class="cartao-foto"><img src="{esc(o["imagem"])}" alt="" {reserva(o)}loading="lazy" referrerpolicy="no-referrer">{selo}</div>'
            f'<div class="cartao-corpo"><div class="cartao-meta"><span class="loja">{LOJAS[o["loja"]]}</span></div>'
            f'<h3 class="cartao-titulo"><a href="{esc(o["link"])}" target="_blank" rel="sponsored nofollow noopener">{esc(o["titulo"])}</a></h3>'
            f'<div class="etiquetas">{nota}</div><div class="precos"><span class="preco">{real(o["preco"])}</span>{de}{eco}</div>'
            f'<span class="ir" aria-hidden="true">Ver oferta</span></div></article>')


def card_sem_preco(o):
    """Produto do Mercado Livre sem preço informado: o valor atual só aparece na loja."""
    prova = f'<span class="prova">{numeros(o)}</span>' if numeros(o) else ""
    return (f'<a class="card" href="{esc(o["link"])}" target="_blank" rel="sponsored nofollow noopener">'
            f'<div class="foto"><img src="{esc(o["imagem"])}" alt="{esc(o["titulo"][:90])}" {reserva(o)}loading="lazy" referrerpolicy="no-referrer" width="300" height="300"></div>'
            f'<div class="info"><span class="loja">{LOJAS[o["loja"]]}</span><span class="nome">{esc(o["titulo"])}</span>'
            f'{prova}<div class="valor"><span class="ver-preco">Ver preço na loja</span></div></div></a>')


def catalogo_ml():
    """data/mercadolivre-catalogo.json: produtos sem preço (o Mercado Livre não informa mais o preço ao robô)."""
    arq = SITE / "data" / "mercadolivre-catalogo.json"
    if not arq.exists():
        return []
    return [{"titulo": x["titulo"], "t": sem_acento(x["titulo"]), "loja": "mercadolivre", "link": x["link"], "imagem": x["imagem"], "preco": 1e9, "off": 0,
             "nota": float(x.get("nota") or 0), "vendidos": int(x.get("vendidos") or 0), "oficial": bool(x.get("lojaOficial"))}
            for x in json.loads(arq.read_text(encoding="utf-8")) if link_da_loja(x["link"], "mercadolivre")]


def mais_no_ml(slug, ja):
    cat = next(c for c in CATEGORIAS if c[0] == slug)
    lista = [o for o in da_categoria(catalogo_ml(), cat) if o["link"].split("?")[0] not in ja][:12]
    if not lista:
        return ""
    return (f'<section class="ao-vivo ofertas"><div class="cab"><h2>Mais {esc(minusc(cat[1]))} no Mercado Livre</h2></div>'
            f'<div class="grade">{"".join(card_sem_preco(o) for o in lista)}</div>'
            '<p class="aviso">O Mercado Livre não nos informa o preço destes: veja o valor de hoje na loja.</p></section>')


def chips(ativo=""):
    return ('<nav class="chips-eletro" aria-label="Eletrônicos em promoção">' + "".join(
        f'<a href="/ofertas/{c[0]}/"{" class=ativo" if c[0] == ativo else ""}>{esc(c[1])}</a>' for c in CATEGORIAS) + "</nav>")


def agora_txt():
    a = datetime.now(BR)
    return a, f"{a.day:02d}/{a.month:02d}/{a.year} às {a.hour}h{a.minute:02d}"


def pagina_categoria(cat, lista, cabeca, topo, rodape, org):
    slug, curto, titulo, *_, dicas = cat
    url = f"{DOM}/ofertas/{slug}/"
    a, quando = agora_txt()
    top = lista[:POR_PAGINA]
    if slug == "celular":  # "celular até 1500 reais" é a busca que mais traz gente
        top = sorted(top, key=lambda o: o["preco"] > 1500)
    ate = sum(o["preco"] <= 1500 for o in top) if slug == "celular" else 0
    lojas = sorted({LOJAS[o["loja"]] for o in top})
    maior = max((o["off"] for o in top), default=0)
    menor = min((o["preco"] for o in top), default=0)
    if top:
        resposta = (f"{len(top)} {'oferta' if len(top) == 1 else 'ofertas'} de {minusc(curto)} a partir de {real(menor)}. Lojas: {', '.join(lojas)}."
                    + (f" Até {maior}% abaixo do preço anterior informado pela loja." if maior >= 5 else "")
                    + (f" {ate} {'custa' if ate == 1 else 'custam'} até R$ 1.500 e {'aparece' if ate == 1 else 'aparecem'} primeiro." if ate else ""))
    else:
        resposta = f"Nenhuma oferta de {minusc(curto)} passou no nosso filtro em {quando}. Veja abaixo o que conferir antes de comprar."
    ld = json.dumps({"@context": "https://schema.org", "@graph": [org, {
        "@type": "CollectionPage", "@id": url, "url": url, "name": titulo, "inLanguage": "pt-BR", "dateModified": a.isoformat(timespec="minutes"),
        "isPartOf": {"@id": DOM + "/#site"}, "publisher": {"@id": DOM + "/#org"},
        "breadcrumb": {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Diegola", "item": DOM + "/"},
            {"@type": "ListItem", "position": 2, "name": "Promoções", "item": DOM + "/promocoes/"},
            {"@type": "ListItem", "position": 3, "name": curto, "item": url}]}}]}, ensure_ascii=False).replace("</", "<\\/")
    seo = f"{titulo.split(':')[0]} | Diegola"
    if len(seo) > 60:
        seo = titulo[:60]
    if titulo_seo.get(slug):
        seo = titulo_seo[slug]
    desc = descricao_seo.get(slug) or (f"{curto} em promoção" + (" " + nas_lojas(lojas) if lojas else "")
                                       + ": ofertas com preço, loja e hora da atualização, mais o que conferir antes de comprar.")
    capa = next((o["imagem"] for o in top if "telesco.pe" not in o["imagem"] and o["imagem"].startswith("http")), DOM + "/assets/logo-v2.png")
    grade = "".join(card(o, slug in ("ssd", "memoria-ram")) for o in top) or '<p>Nenhuma oferta boa dessa categoria agora. Veja as <a href="/promocoes/">promoções de hoje</a>.</p>'
    return f"""<!doctype html>
<html lang="pt-BR"><head>{cabeca}
<title>{esc(seo)}</title>
<meta name="description" content="{esc(desc[:160])}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website"><meta property="og:site_name" content="Diegola"><meta property="og:url" content="{url}">
<meta property="og:title" content="{esc(titulo)}"><meta property="og:description" content="{esc(desc[:160])}"><meta property="og:image" content="{esc(capa)}">
<meta name="twitter:card" content="summary">
<script type="application/ld+json">{ld}</script>
</head><body style="--cor:#d93a00">
{topo.format(d='')}
<main class="w artigo pagina-ofertas">
<nav class="trilha" aria-label="Você está em"><a href="/">Início</a> › <a href="/promocoes/">Promoções</a> › {esc(curto)}</nav>
{chips(slug)}
<header class="cab-artigo"><span class="tag">Eletrônicos</span><h1>{esc(titulo)}</h1>
<p class="linha-fina">{esc(resposta)}</p>
<div class="data">Atualizado em {quando}</div></header>
{guia_html(slug)}
<section class="ao-vivo ofertas"><div class="grade">{grade}</div>
<a class="mais" href="/promocoes/?q={quote(minusc(curto).split(" e ")[0])}">Buscar {esc(minusc(curto))} em todas as promoções →</a>
<p class="aviso">Preços e estoque mudam rápido: confira o valor final na loja antes de comprar. Links de afiliado: você paga o mesmo e uma parte ajuda o site.</p></section>
{mais_no_ml(slug, {o["link"].split("?")[0] for o in top})}
<article class="texto"><h2 id="antes">O que conferir antes de comprar {esc(minusc(curto))}</h2><ul>{''.join(f'<li>{esc(d)}</li>' for d in dicas)}</ul>{texto_extra(slug)}</article>
<aside class="cta-grupo"><div><div class="olho">Grátis · Telegram</div><h3>Receba as promoções de eletrônicos na hora que aparecem</h3>
<p>O grupo Diegola Promoções posta o dia todo celular, placa de vídeo, SSD, memória, periféricos e cupons. Entrar é grátis e dá pra silenciar quando quiser.</p>
<div class="acoes"><a class="bt amarelo" href="{TELEGRAM}" target="_blank" rel="noopener">Entrar no grupo grátis →</a><a class="bt linha" href="/promocoes/?src=ofertas-{slug}">Ver todas as promoções</a></div></div></aside>
</main>
{rodape}
</body></html>
"""


def pagina_hub(por_cat, cabeca, topo, rodape, org):
    url = DOM + "/ofertas/"
    a, quando = agora_txt()
    blocos = ""
    for cat in CATEGORIAS:
        lista = por_cat[cat[0]][:4]
        if not lista:
            continue
        blocos += (f'<section class="ao-vivo ofertas"><div class="cab"><h2><a href="/ofertas/{cat[0]}/">{esc(cat[2].split(":")[0])}</a></h2></div>'
                   f'<div class="grade">{"".join(card(o) for o in lista)}</div><a class="mais" href="/ofertas/{cat[0]}/">Ver todas de {esc(minusc(cat[1]))} →</a></section>')
    ld = json.dumps({"@context": "https://schema.org", "@graph": [org, {
        "@type": "CollectionPage", "url": url, "name": "Eletrônicos em promoção hoje", "inLanguage": "pt-BR", "dateModified": a.isoformat(timespec="minutes"),
        "isPartOf": {"@id": DOM + "/#site"},
        "mainEntity": {"@type": "ItemList", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": c[2], "url": f"{DOM}/ofertas/{c[0]}/"} for i, c in enumerate(CATEGORIAS)]}}]}, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="pt-BR"><head>{cabeca}
<title>Eletrônicos em promoção hoje: celular, PC e games | Diegola</title>
<meta name="description" content="Celular, placa de vídeo, memória RAM, SSD, mouse, teclado, headset, monitor, notebook e console em promoção, com preço, loja e hora da atualização.">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website"><meta property="og:site_name" content="Diegola"><meta property="og:title" content="Eletrônicos em promoção hoje"><meta property="og:image" content="{DOM}/assets/logo-v2.png">
<script type="application/ld+json">{ld}</script>
</head><body style="--cor:#d93a00">
{topo.format(d='')}
<main class="w artigo pagina-ofertas">
<nav class="trilha" aria-label="Você está em"><a href="/">Início</a> › <a href="/promocoes/">Promoções</a> › Eletrônicos</nav>
<header class="cab-artigo"><span class="tag">Ofertas</span><h1>Eletrônicos em promoção hoje</h1>
<p class="linha-fina">As melhores ofertas de celular, PC e games de hoje, {quando}, separadas por categoria, com preço e loja.</p>
<p class="aviso-afiliado">Publicidade: links de afiliado. Se você comprar, podemos receber comissão, sem custo extra.</p></header>
{chips()}
{blocos}
</main>
{rodape}
</body></html>
"""


def guias_home():
    """Links diretos da home pros guias (o Google chega neles pela página mais visitada)."""
    links = []
    for g in dict.fromkeys(["celular-custo-beneficio", "placa-de-video-custo-beneficio", *GUIAS_HOME]):
        arq = SITE / "dicas" / g / "index.html"
        m = re.search(r"<h1>(.*?)</h1>", arq.read_text(encoding="utf-8")) if arq.exists() else None
        if m:
            links.append(f'<li><a href="/dicas/{g}/">{m.group(1)}</a></li>')
    return f'<h3>Guias de compra</h3><ul class="guias-home">{"".join(links)}</ul>'


# Prioridade do Diegola: Mercado Livre > Amazon > Shopee. É a ordem das vagas da home; loja sem oferta passa a vaga
# para a próxima da lista (27/12/2026: ordenar só por nota e vendas enchia tudo de Shopee, a única que manda esses números).
PRIORIDADE = ["mercadolivre", "amazon", "kabum", "magalu", "shopee"]
VAGAS = ["mercadolivre", "amazon", "shopee"]  # 3 de cada a cada 9 (pedido de 27/12/2026)
# Eletrônicos sem página própria que também podem aparecer na home.
EXTRA_HOME = re.compile(r"\b(tablet|smartwatch|projetor|power ?bank|caixa de som|smart tv|roteador|webcam|echo dot|alexa|ryzen \d)")


def revezar_lojas(lista):
    """Uma oferta de cada loja por vez, na ordem de PRIORIDADE; dentro da loja, a melhor primeiro."""
    filas = [[o for o in lista if o["loja"] == loja] for loja in PRIORIDADE]
    return [f[i] for i in range(max(map(len, filas), default=0)) for f in filas if i < len(f)]


def misturar(grupos, n, usados):
    """n ofertas seguindo as VAGAS por loja e variando o tipo de produto, sem repetir as que já estão em `usados`."""
    mistura, por_tipo = [], {}
    for vaga in range(n):
        loja = VAGAS[vaga % len(VAGAS)]
        for l in [loja] + [x for x in PRIORIDADE if x != loja]:
            opcoes = [(por_tipo.get(tipo, 0), -pontos(o), k, tipo, o) for k, (tipo, lista) in enumerate(grupos.items())
                      for o in lista if o["loja"] == l and o["link"] not in usados and o["preco"] <= 5000]
            if opcoes:
                *_, tipo, o = min(opcoes, key=lambda x: x[:3])
                por_tipo[tipo] = por_tipo.get(tipo, 0) + 1
                usados.add(o["link"]); mistura.append(o)
                break
    return mistura


def bloco_vitrine(por_cat, n=8, origem="home", usados=()):
    """Bloco curto (chips + melhores ofertas de eletrônicos) pra home."""
    mistura = misturar(por_cat, n, set(usados))
    _, quando = agora_txt()
    return (f'<section class="ao-vivo ofertas vitrine-eletro"><div class="cab"><div class="olho">Atualizado em {quando}</div>'
            f'<h2>Mais eletrônicos em promoção</h2></div>{chips()}<div class="grade">{"".join(card(o) for o in mistura)}</div>'
            f'<a class="mais" href="/ofertas/?src={origem}">Ver todos os eletrônicos em promoção →</a>'
            + guias_home() +
            '<p class="aviso">Links de afiliado: você paga o mesmo e uma parte ajuda o site. Confira o preço final na loja.</p></section>')


def sem_hora(t):
    """Página sem as datas de geração: serve pra saber se algo mudou de verdade."""
    return re.sub(r'\d{2}/\d{2}/\d{4} às \d+h\d{2}|"dateModified": "[^"]*"', "", t)


def preencher(arq, conteudo, nome="ELETRONICOS"):
    if not arq.exists():
        return False
    t = arq.read_text(encoding="utf-8")
    marca = re.compile(rf"<!--{nome}:inicio-->.*?<!--{nome}:fim-->", re.S)
    if not marca.search(t):
        print("  aviso: sem marcador em", arq)
        return False
    arq.write_text(marca.sub(lambda _: f"<!--{nome}:inicio-->{conteudo}<!--{nome}:fim-->", t), encoding="utf-8")
    return True


def atualizar_sitemap(iguais=()):
    """lastmod só muda nas páginas em que as ofertas ou o texto mudaram (data falsa faz o Google ignorar o campo)."""
    arq = SITE / "sitemap.xml"
    t = arq.read_text(encoding="utf-8")
    antes = dict(re.findall(r"<loc>([^<]*)</loc>\s*<lastmod>([^<]*)", t))
    t = re.sub(r"\s*<url><loc>https://diegola\.com\.br/ofertas/[^<]*</loc>.*?</url>", "", t)
    hoje = datetime.now(BR).date().isoformat()
    novas = []
    for u in [f"{DOM}/ofertas/"] + [f"{DOM}/ofertas/{c[0]}/" for c in CATEGORIAS]:
        novas.append(f"  <url><loc>{u}</loc><lastmod>{antes.get(u, hoje) if u in iguais else hoje}</lastmod></url>")
    for u in (f"{DOM}/", f"{DOM}/promocoes/"):
        if u not in iguais:
            t = re.sub(rf"(<loc>{re.escape(u)}</loc>\s*<lastmod>)[^<]*", r"\g<1>" + hoje, t)
    t = t.replace("</urlset>", "\n".join(novas) + "\n</urlset>")
    arq.write_text(t, encoding="utf-8")


def main():
    sys.path.insert(0, str(AQUI))
    from dicas import CABECA, TOPO, RODAPE, ORG
    print("Baixando ofertas...")
    todas = carregar()
    print(f"{len(todas)} ofertas válidas")
    if len(todas) < MINIMO_OFERTAS:  # feeds fora do ar: melhor manter a página anterior do que publicar vazia
        sys.exit(f"ERRO: só {len(todas)} ofertas válidas (mínimo {MINIMO_OFERTAS}). Nada foi alterado.")
    por_cat = {c[0]: da_categoria(todas, c) for c in CATEGORIAS}
    with ThreadPoolExecutor(12) as grupo:  # em paralelo: uma por uma levava minutos
        list(grupo.map(acertar_foto, todas))
    por_cat = {k: revezar_lojas([o for o in l if o["imagem"]]) for k, l in por_cat.items()}
    ja = {o["link"] for l in por_cat.values() for o in l}
    extra = [o for o in todas if o["imagem"] and o["link"] not in ja and EXTRA_HOME.search(o["t"][:45])
             and not re.search(ACESSORIO, o["t"]) and o["preco"] >= 50]
    grupos_home = {**por_cat, **{m: [o for o in extra if EXTRA_HOME.search(o["t"][:45]).group(1).split(" ")[0] == m]
                                 for m in sorted({EXTRA_HOME.search(o["t"][:45]).group(1).split(" ")[0] for o in extra})}}
    # O promocoes/app.js lê esta lista para não mostrar oferta sem foto.
    sem_foto = SITE / "ofertas" / "sem-foto.json"
    sem_foto.write_text(json.dumps(sorted({o["sem_foto"] for o in todas if o.get("sem_foto")})), encoding="utf-8")
    arquivos, iguais = [(sem_foto, "ofertas/sem-foto.json")], set()

    def gravar(arq, texto, url):
        if arq.exists() and sem_hora(arq.read_text(encoding="utf-8")) == sem_hora(texto):
            iguais.add(url)
        arq.write_text(texto, encoding="utf-8")

    for c in CATEGORIAS:
        d = SITE / "ofertas" / c[0]
        d.mkdir(parents=True, exist_ok=True)
        gravar(d / "index.html", pagina_categoria(c, por_cat[c[0]], CABECA, TOPO, RODAPE, ORG), f"{DOM}/ofertas/{c[0]}/")
        arquivos.append((d / "index.html", f"ofertas/{c[0]}/index.html"))
        print(f"  {c[0]:<15} {len(por_cat[c[0]]):>4} ofertas")
    gravar(SITE / "ofertas" / "index.html", pagina_hub(por_cat, CABECA, TOPO, RODAPE, ORG), DOM + "/ofertas/")
    arquivos.append((SITE / "ofertas" / "index.html", "ofertas/index.html"))
    fixas = {DOM + "/": SITE / "index.html", DOM + "/promocoes/": SITE / "promocoes" / "index.html"}
    antes = {u: sem_hora(a.read_text(encoding="utf-8")) for u, a in fixas.items()}
    usados = set()
    topo_home = misturar(grupos_home, 9, usados)
    preencher(SITE / "index.html", vitrine_topo(topo_home), "TOPO")
    if preencher(SITE / "index.html", bloco_vitrine(grupos_home, 12, "home", usados)):
        arquivos.append((SITE / "index.html", "index.html"))
    if preencher(SITE / "promocoes" / "index.html", "".join(cartao_promo(o) for o in revezar_lojas(sorted(
            [o for c in CATEGORIAS for o in por_cat[c[0]][:3]], key=pontos, reverse=True)))):
        arquivos.append((SITE / "promocoes" / "index.html", "promocoes/index.html"))
    iguais |= {u for u, a in fixas.items() if sem_hora(a.read_text(encoding="utf-8")) == antes[u]}
    atualizar_sitemap(iguais)
    arquivos.append((SITE / "sitemap.xml", "sitemap.xml"))
    print(f"ok: {len(arquivos)} arquivos")
    if "--publicar" in sys.argv:
        args = [f"{local}={destino}" for local, destino in arquivos]
        subprocess.run([sys.executable, str(AQUI / "publicar_github.py"), "diegolayt/promocoes", "Ofertas de eletrônicos atualizadas", *args], check=True)


if __name__ == "__main__":
    main()
