r"""Gera os artigos de diegola.com.br/dicas/ a partir dos textos em Desktop\diegola\dicas-fonte\*.txt.

Uso: python dicas.py            (gera tudo em ofertas-site\dicas e atualiza o sitemap.xml)

Formato de cada .txt:
    titulo: Título que aparece na página (a pergunta que a pessoa busca)
    seo: Título da aba / do Google (até ~60 letras)
    descricao: Resumo de 1 a 2 frases pro Google (até ~155 letras)
    nicho: promo | eletronicos
           (orquidea, gato, cachorro e autismo foram desligados em 08/12/2026: o site virou só de promoções.
            Artigo com esses nichos não é gerado; a página antiga vira redirecionamento pra /promocoes/.)
    data: 2026-11-18
        atualizado: 2026-12-26   (opcional: só quando o texto mudou de verdade)
        vencido: sim             (opcional: data que já passou; a página fica no ar, mas sai do sitemap)
    ---
    Texto. Linha em branco separa parágrafos.
    ## Subtítulo      ### Subtítulo menor      - item      1. item numerado
    **negrito**   [texto](link)
    > Caixa de destaque (alerta, dica)
    [[grupo]]                       chamada pro grupo do Telegram + página de promoções
    [[ofertas: Título | regex | regex_fora]]   ofertas ao vivo que batem com a regex (separar com " | ", a regex usa | colado)
    [[cupons: shopee]]              cupons válidos da loja (shopee, mercadolivre, amazon, aliexpress ou todas)
    ?? Pergunta                     (na parte de dúvidas; o parágrafo seguinte é a resposta e entra no FAQ do Google)
"""
import html, json, re, sys
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent
FONTE = SITE.parent / "dicas-fonte"
SAIDA = SITE / "dicas"
DOM = "https://diegola.com.br"
TELEGRAM = "https://t.me/promocoestecnologia"
VERSAO = "4"

NICHOS = {
    "eletronicos": ("Eletrônicos: guias de compra", "#d93a00"),
    "promo": ("Promoções e cupons", "#d93a00"),
}
ORDEM = ["eletronicos", "promo"]
# nichos desligados em 08/12/2026 (site só de promoções): o artigo vira redirecionamento
DESLIGADOS = {"orquidea", "gato", "cachorro", "autismo"}
ORG = {"@type": "Organization", "@id": DOM + "/#org", "name": "Diegola", "url": DOM + "/",
       "logo": {"@type": "ImageObject", "url": DOM + "/assets/logo-v2.png", "width": 1024, "height": 1024},
       "sameAs": [TELEGRAM]}
MESES = "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split()


def esc(s):
    return html.escape(str(s), quote=True)


def inline(s):
    s = esc(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)

    def link(m):
        texto, url = m.group(1), html.unescape(m.group(2))
        fora = url.startswith("http") and "diegola.com.br" not in url
        rel = ' target="_blank" rel="noopener' + (' sponsored nofollow' if re.search(r"amazon|mercadoli|shopee|aliexpress|kiwify", url) else '') + '"' if fora else ""
        return f'<a href="{esc(url)}"{rel}>{texto}</a>'

    return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, s)


def ler(arq):
    bruto = arq.read_text(encoding="utf-8-sig")
    cab, _, corpo = bruto.partition("\n---\n")
    meta = {}
    for linha in cab.splitlines():
        if ":" in linha:
            k, _, v = linha.partition(":")
            meta[k.strip()] = v.strip()
    meta["slug"] = arq.stem
    meta["corpo"] = corpo.strip()
    for k in ("titulo", "seo", "descricao", "nicho", "data"):
        if not meta.get(k):
            sys.exit(f"ERRO: {arq.name} sem '{k}'")
    if meta["nicho"] in DESLIGADOS:
        return meta
    if meta["nicho"] not in NICHOS:
        sys.exit(f"ERRO: {arq.name} nicho desconhecido {meta['nicho']}")
    return meta


def pagina_redirecionar(destino="/promocoes/"):
    """Página leve que manda pra outro lugar (mantém o ?src= dos links antigos dos vídeos). Usada nas páginas desligadas."""
    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Promoções de hoje | Diegola</title>
<link rel="canonical" href="{DOM}{destino}">
<meta http-equiv="refresh" content="0; url={destino}">
<script>location.replace("{destino}" + location.search + location.hash);</script>
</head><body style="font-family:Arial,sans-serif;padding:40px;text-align:center">
<p>Esta página mudou. Veja as <a href="{destino}">promoções de hoje</a> ou entre no <a href="{TELEGRAM}">grupo do Telegram</a>.</p>
</body></html>
"""


def bloco_grupo():
    return ('<aside class="cta-grupo"><div><div class="olho">Grátis · Telegram</div>'
            '<h3>Receba as promoções no celular, na hora que aparecem</h3>'
            '<p>O grupo Diegola Promoções posta o dia todo ofertas e cupons da Amazon, Shopee e Mercado Livre. Entrar é grátis e dá pra silenciar quando quiser.</p>'
            f'<div class="acoes"><a class="bt amarelo" href="{TELEGRAM}" target="_blank" rel="noopener">Entrar no grupo grátis →</a>'
            '<a class="bt linha" href="/promocoes/?src=dicas">Ver promoções de hoje</a></div></div></aside>')


def bloco_categoria(slug):
    """Chamada pra página /ofertas/<slug>/ (ofertas de eletrônicos escritas no HTML, atualizadas a cada 2h)."""
    from ofertas_estaticas import CATEGORIAS, minusc
    cat = next((c for c in CATEGORIAS if c[0] == slug), None)
    if not cat:
        sys.exit(f"ERRO: [[categoria: {slug}]] não existe em ofertas_estaticas.CATEGORIAS")
    return (f'<aside class="cta-grupo cta-categoria"><div><div class="olho">Atualizado ao longo do dia</div>'
            f'<h3>{esc(cat[2].split(":")[0])}</h3><p>As ofertas de {esc(minusc(cat[1]))} que passaram no filtro hoje, com preço e loja, numa página só.</p>'
            f'<div class="acoes"><a class="bt amarelo" href="/ofertas/{slug}/?src=dicas">Ver {esc(minusc(cat[1]))} em promoção →</a>'
            f'<a class="bt linha" href="{TELEGRAM}" target="_blank" rel="noopener">Receber no Telegram</a></div></div></aside>')


def corpo_html(meta):
    linhas = meta["corpo"].split("\n")
    out, faq, toc = [], [], []
    lista = None
    par = []
    pergunta = None
    tabela = []
    n_h2 = 0

    def fecha_tabela():
        nonlocal tabela
        if tabela:
            linhas_t = [[c.strip() for c in t.strip("|").split("|")] for t in tabela if not re.fullmatch(r"\|?[\s:|-]+\|?", t)]
            cab, resto = linhas_t[0], linhas_t[1:]
            out.append('<div class="tabela"><table><thead><tr>' + "".join(f"<th>{inline(c)}</th>" for c in cab) + "</tr></thead><tbody>"
                       + "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in resto) + "</tbody></table></div>")
            tabela = []

    def fecha_par():
        nonlocal par, pergunta
        if par:
            texto = " ".join(par)
            out.append(f"<p>{inline(texto)}</p>")
            if pergunta:
                faq.append((pergunta, re.sub(r"\*\*|\[([^\]]+)\]\([^)]+\)", lambda m: m.group(1) or "", texto)))
                pergunta = None
            par = []

    def fecha_lista():
        nonlocal lista
        if lista:
            tag, itens = lista
            out.append(f"<{tag}>" + "".join(f"<li>{inline(i)}</li>" for i in itens) + f"</{tag}>")
            lista = None

    for linha in linhas:
        l = linha.strip()
        if l.startswith("|"):
            fecha_par(); fecha_lista(); tabela.append(l); continue
        fecha_tabela()
        if not l:
            fecha_par(); fecha_lista(); continue
        m = re.match(r"^\[\[(\w+)(?::\s*(.*))?\]\]$", l)
        if m:
            fecha_par(); fecha_lista()
            tipo, arg = m.group(1), (m.group(2) or "").strip()
            if tipo == "ebook":
                pass  # e-books saíram do site em 08/12/2026
            elif tipo == "grupo":
                out.append(bloco_grupo())
            elif tipo == "categoria":
                out.append(bloco_categoria(arg))
            elif tipo == "ofertas":
                partes = [p.strip() for p in re.split(r"\s\|(?=\s)", arg)]  # separador com espaços; a regex usa | sem espaço
                tit, busca = partes[0], partes[1]
                fora = partes[2] if len(partes) > 2 else ""
                loja = partes[3] if len(partes) > 3 else ""
                teto = partes[4] if len(partes) > 4 else ""  # preço máximo em reais (ex.: 100)
                out.append(f'<div class="ao-vivo ofertas" data-busca="{esc(busca)}" data-fora="{esc(fora)}" data-loja="{esc(loja)}" data-max="{esc(teto)}"><div class="cab"><div class="olho">Atualizado sozinho, várias vezes por dia</div><h3>{esc(tit)}</h3></div><div class="grade"><div class="esq"></div><div class="esq"></div><div class="esq"></div><div class="esq"></div></div><p class="aviso">Preços e estoque mudam rápido: confira o valor final na loja antes de comprar. Links de afiliado: você paga o mesmo e uma parte ajuda o site.</p></div>')
            elif tipo == "cupons":
                out.append(f'<div class="ao-vivo cupons" data-loja="{esc(arg)}"><div class="cab"><div class="olho">Atualizado de hora em hora</div><h3>Cupons válidos agora</h3></div><div class="lista-cupons"><div class="esq"></div><div class="esq"></div></div></div>')
            continue
        if l.startswith("?? "):
            fecha_par(); fecha_lista()
            pergunta = l[3:].strip()
            out.append(f"<h3 class=\"pergunta\">{inline(pergunta)}</h3>")
            continue
        if l.startswith("### "):
            fecha_par(); fecha_lista(); out.append(f"<h3>{inline(l[4:])}</h3>"); continue
        if l.startswith("## "):
            fecha_par(); fecha_lista()
            n_h2 += 1
            t = l[3:].strip()
            ident = re.sub(r"[^a-z0-9]+", "-", t.lower().translate(str.maketrans("áàâãéêíóôõúüç", "aaaaeeiooouuc"))).strip("-")[:50]
            toc.append((ident, t))
            out.append(f'<h2 id="{ident}">{inline(t)}</h2>')
            continue
        if l.startswith("> "):
            fecha_par(); fecha_lista(); out.append(f'<div class="destaque">{inline(l[2:])}</div>'); continue
        mm = re.match(r"^(-|\d+\.)\s+(.*)$", l)
        if mm:
            fecha_par()
            tag = "ul" if mm.group(1) == "-" else "ol"
            if not lista or lista[0] != tag:
                fecha_lista(); lista = (tag, [])
            lista[1].append(mm.group(2)); continue
        fecha_lista()
        par.append(l)
    fecha_par(); fecha_lista(); fecha_tabela()
    # chamada final, depois das dúvidas
    fim = "" if meta.get("sem_grupo") else bloco_grupo()
    if fim and not (out and out[-1] == fim):
        out.append(fim)
    return "\n".join(out), faq, toc


def data_br(iso):
    a, m, d = iso.split("-")
    return f"{int(d)} de {MESES[int(m) - 1]} de {a}"


TOPO = ('<header class="topo"><div class="w"><a class="marca" href="/">DIEGOLA</a><nav aria-label="Seções">'
        '<a href="/ofertas/">Eletrônicos</a><a href="/promocoes/">Promoções</a><a href="/dicas/"{d}>Dicas</a><a class="tg" href="' + TELEGRAM + '" target="_blank" rel="noopener">Telegram</a></nav></div></header>')
RODAPE = ('<footer class="rodape"><div class="w"><span>© 2026 Diegola · Preços e estoque mudam rápido: confira o valor final na loja. '
          'Links de lojas são de afiliado: você paga o mesmo e uma parte ajuda o site. Como associado da Amazon, ganho com compras qualificadas.</span>'
          f'<span><a href="/sobre/">Sobre</a><a href="/promocoes/">Promoções</a><a href="/ofertas/">Eletrônicos</a><a href="/dicas/">Dicas</a><a href="{TELEGRAM}" target="_blank" rel="noopener">Telegram</a><a href="/privacidade/">Privacidade</a></span></div></footer>'
          '<script src="/assets/contador.js?v=1" defer></script>')
CABECA = ('<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
          '<link rel="icon" type="image/png" href="/assets/logo-64.png"><link rel="apple-touch-icon" href="/assets/logo-192.png">'
          '<meta name="theme-color" content="#d93a00">'
          '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
          '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Albert+Sans:wght@400;500;600&family=Poppins:wght@600;700;800&display=swap">'
          f'<link rel="stylesheet" href="/assets/site.css?v=4"><link rel="stylesheet" href="/dicas/dicas.css?v={VERSAO}"><link rel="stylesheet" href="/assets/eletro.css?v=4">')


def pagina(meta, todos):
    nicho = meta["nicho"]
    nome_nicho, cor = NICHOS[nicho]
    corpo, faq, toc = corpo_html(meta)
    url = f"{DOM}/dicas/{meta['slug']}/"
    logo = DOM + "/assets/logo-v2.png"
    imagem = logo
    grafo = [
        ORG,
        {"@type": "Article", "@id": url + "#artigo", "url": url, "headline": meta["titulo"], "description": meta["descricao"],
         "datePublished": meta["data"], "dateModified": meta.get("atualizado", meta["data"]), "inLanguage": "pt-BR",
         "mainEntityOfPage": url, "image": [imagem, logo] if imagem != logo else [logo],
         "author": {"@type": "Person", "name": "Diego (Diegola)", "url": DOM + "/sobre/"}, "publisher": {"@id": DOM + "/#org"},
         "isPartOf": {"@id": DOM + "/#site"}},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Diegola", "item": DOM + "/"},
            {"@type": "ListItem", "position": 2, "name": "Dicas", "item": DOM + "/dicas/"},
            {"@type": "ListItem", "position": 3, "name": meta["titulo"], "item": url}]},
    ]
    if faq:
        grafo.append({"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]})
    ld = json.dumps({"@context": "https://schema.org", "@graph": grafo}, ensure_ascii=False).replace("</", "<\\/")
    indice = ""
    if len(toc) >= 3:
        indice = '<nav class="indice" aria-label="Neste artigo"><b>Neste artigo</b><ol>' + "".join(f'<li><a href="#{i}">{inline(t)}</a></li>' for i, t in toc) + "</ol></nav>"
    todos = [a for a in todos if not a.get("vencido")]  # não indicar data que já passou
    # rodízio: cada guia indica os 6 seguintes, para todos receberem links (antes os 4 primeiros levavam tudo)
    grupo = [a for a in todos if a["nicho"] == nicho]
    i = next((k for k, a in enumerate(grupo) if a["slug"] == meta["slug"]), -1)
    irmaos = [a for a in grupo[i + 1:] + grupo[:max(i, 0)]][:6]
    if not irmaos:
        irmaos = [a for a in todos if a["slug"] != meta["slug"]][:3]
    leia = ""
    if irmaos:
        leia = '<section class="leia"><h2>Leia também</h2><div class="cards">' + "".join(
            f'<a class="card-dica" href="/dicas/{a["slug"]}/" style="--cor:{NICHOS[a["nicho"]][1]}"><span class="tag">{esc(NICHOS[a["nicho"]][0])}</span><b>{esc(a["titulo"])}</b><span class="ir">Ler →</span></a>'
            for a in irmaos) + "</div></section>"
    precisa_js = "ao-vivo" in corpo
    return f"""<!doctype html>
<html lang="pt-BR"><head>{CABECA}
<title>{esc(meta['seo'])}</title>
<meta name="description" content="{esc(meta['descricao'])}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="article"><meta property="og:site_name" content="Diegola"><meta property="og:url" content="{url}">
<meta property="og:title" content="{esc(meta['titulo'])}"><meta property="og:description" content="{esc(meta['descricao'])}"><meta property="og:image" content="{imagem}">
<meta name="twitter:card" content="summary">
<script type="application/ld+json">{ld}</script>
</head><body style="--cor:{cor}">
{TOPO.format(d='')}
<main class="w artigo">
<nav class="trilha" aria-label="Você está em"><a href="/">Início</a> › <a href="/dicas/">Dicas</a> › <a href="/dicas/#{nicho}">{esc(nome_nicho)}</a></nav>
<header class="cab-artigo"><span class="tag">{esc(nome_nicho)}</span><h1>{esc(meta['titulo'])}</h1><p class="linha-fina">{esc(meta['descricao'])}</p>
<div class="data">Por <a href="/sobre/">Diego (Diegola)</a> · atualizado em {data_br(meta.get('atualizado', meta['data']))}</div></header>
{indice}
<article class="texto">
{corpo}
</article>
{leia}
</main>
{RODAPE}
{'<script src="/dicas/dicas.js?v=' + VERSAO + '" defer></script>' if precisa_js else ''}
</body></html>
"""


def hub(todos):
    grupos = ""
    blocos = [(n, *NICHOS[n], [a for a in todos if a["nicho"] == n and not a.get("vencido")]) for n in ORDEM]
    blocos.append(("passadas", "Datas que já passaram", "#6b6b70", [a for a in todos if a.get("vencido")]))
    for n, nome, cor, arts in blocos:
        if not arts:
            continue
        grupos += (f'<section class="grupo" id="{n}" style="--cor:{cor}"><h2>{esc(nome)}</h2><div class="cards">' + "".join(
            f'<a class="card-dica" href="/dicas/{a["slug"]}/"><b>{esc(a["titulo"])}</b><p>{esc(a["descricao"])}</p><span class="ir">Ler →</span></a>' for a in arts) + "</div></section>")
    itens = [{"@type": "ListItem", "position": i + 1, "url": f"{DOM}/dicas/{a['slug']}/", "name": a["titulo"]} for i, a in enumerate(a for a in todos if not a.get("vencido"))]
    ld = json.dumps({"@context": "https://schema.org", "@graph": [ORG, {
        "@type": "CollectionPage", "name": "Dicas Diegola", "url": DOM + "/dicas/", "inLanguage": "pt-BR",
        "isPartOf": {"@id": DOM + "/#site"}, "publisher": {"@id": DOM + "/#org"},
        "breadcrumb": {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Diegola", "item": DOM + "/"},
            {"@type": "ListItem", "position": 2, "name": "Dicas", "item": DOM + "/dicas/"}]},
        "mainEntity": {"@type": "ItemList", "itemListElement": itens}}]}, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="pt-BR"><head>{CABECA}
<title>Dicas Diegola: guias de compra, cupons e datas de promoção</title>
<meta name="description" content="Guias de compra de eletrônicos (celular, placa de vídeo, SSD, memória, monitor), cupons da Shopee e do Mercado Livre e as datas de promoção do ano.">
<link rel="canonical" href="{DOM}/dicas/">
<meta property="og:type" content="website"><meta property="og:site_name" content="Diegola"><meta property="og:title" content="Dicas Diegola"><meta property="og:image" content="{DOM}/assets/logo-v2.png">
<script type="application/ld+json">{ld}</script>
</head><body>
{TOPO.format(d=' class="ativo"')}
<main class="w hub">
<section class="cabeca-hub"><div class="olho">Dicas</div><h1>Compre melhor e pague menos.</h1>
<p>Guias de compra de eletrônicos, cupons e as datas de promoção do ano: cada artigo responde uma pergunta de verdade, sem enrolação.</p></section>
{grupos}
{bloco_grupo()}
</main>
{RODAPE}
</body></html>
"""


def atualizar_sitemap(todos):
    todos = [a for a in todos if not a.get("vencido")]
    arq = SITE / "sitemap.xml"
    txt = arq.read_text(encoding="utf-8")
    txt = re.sub(r"\s*<url><loc>https://diegola\.com\.br/dicas/[^<]*</loc>.*?</url>", "", txt)
    novas = [f"  <url><loc>{DOM}/dicas/</loc><lastmod>{max(a.get('atualizado', a['data']) for a in todos)}</lastmod></url>"]
    novas += [f"  <url><loc>{DOM}/dicas/{a['slug']}/</loc><lastmod>{a.get('atualizado', a['data'])}</lastmod></url>" for a in todos]
    txt = txt.replace("</urlset>", "\n".join(novas) + "\n</urlset>")
    arq.write_text(txt, encoding="utf-8")


def main():
    lidos = [ler(a) for a in sorted(FONTE.glob("*.txt"))]
    todos = [a for a in lidos if a["nicho"] not in DESLIGADOS]
    for a in lidos:
        if a["nicho"] in DESLIGADOS:  # artigo de nicho desligado: só redireciona (tem link antigo de vídeo)
            d = SAIDA / a["slug"]
            d.mkdir(parents=True, exist_ok=True)
            (d / "index.html").write_text(pagina_redirecionar("/promocoes/"), encoding="utf-8")
            print(f"-> {a['slug']}  (redireciona pra /promocoes/)")
    todos.sort(key=lambda a: (ORDEM.index(a["nicho"]), a.get("ordem", "9"), a["slug"]))
    SAIDA.mkdir(exist_ok=True)
    for a in todos:
        d = SAIDA / a["slug"]
        d.mkdir(exist_ok=True)
        (d / "index.html").write_text(pagina(a, todos), encoding="utf-8")
        palavras = len(re.findall(r"\w+", a["corpo"]))
        print(f"OK {a['slug']}  ({palavras} palavras)")
    (SAIDA / "index.html").write_text(hub(todos), encoding="utf-8")
    atualizar_sitemap(todos)
    gerar_llms(todos)
    print(f"{len(todos)} artigos + /dicas/ + sitemap + llms.txt")


def gerar_llms(todos):
    """Resumo do site pra robôs de IA (ChatGPT, Perplexity, Claude, Google) acharem e citarem as páginas certas."""
    from ofertas_estaticas import CATEGORIAS
    l = ["# Diegola", "",
         "> Site brasileiro de promoções do Diego (Diegola), com foco em eletrônicos: celular, placa de vídeo, memória RAM, SSD, "
         "mouse, teclado, headset, monitor, notebook e console na Amazon, Shopee e Mercado Livre, "
         "atualizados ao longo do dia. Conteúdo em português do Brasil. Links de lojas são de afiliado.", "",
         "## Eletrônicos em promoção (atualizado ao longo do dia)", "",
         f"- [Todos os eletrônicos em promoção]({DOM}/ofertas/): as melhores ofertas de cada categoria."]
    l += [f"- [{c[2]}]({DOM}/ofertas/{c[0]}/)" for c in CATEGORIAS]
    l += ["", "## Páginas principais", "",
         f"- [Promoções de hoje]({DOM}/promocoes/): todas as ofertas.",
         f"- [Dicas]({DOM}/dicas/): todos os artigos.",
         f"- [Sobre]({DOM}/sobre/): quem faz o site e contato.",
         f"- [Grupo Diegola Promoções no Telegram]({TELEGRAM}): as ofertas e cupons na hora que aparecem, grátis."]
    for n in ORDEM:
        arts = [a for a in todos if a["nicho"] == n]
        if arts:
            l += ["", f"## Artigos: {NICHOS[n][0]}", ""]
            l += [f"- [{a['titulo']}]({DOM}/dicas/{a['slug']}/): {a['descricao']}" for a in arts]
    (SITE / "llms.txt").write_text("\n".join(l) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
