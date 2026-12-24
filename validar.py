#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
validar.py — porteiro de deploy da LP missaocantonfair.com.

Roda como build command do Netlify. Sai com codigo 1 quando encontra ERRO,
e o Netlify cancela a publicacao. AVISO nao bloqueia.

A regra que orienta o que e ERRO e o que e AVISO:
  ERRO   = defeito objetivo, ou regressao que custa posicionamento organico.
  AVISO  = qualidade que vale melhorar, mas cuja ausencia nao quebra nada.

Nao precisa de dependencia externa. Python 3.8+.
"""
import os, re, sys, json, glob, html, collections, datetime, unicodedata, xml.dom.minidom
import trava_avaliacoes

# ---------------------------------------------------------------- configuracao
DOMINIO = "https://missaocantonfair.com"

# Fatos canonicos. Se um destes mudar na vida real, muda AQUI e o validador
# passa a exigir o valor novo em todo o site. Fonte: fatos_canonicos_amo.md
NAP = {
    "telefone_fixo":  "+55-49-3316-1858",
    "cnpj":           "33.541.159/0001-72",
    "razao_social":   "Agência de Viagens Jamila Umar Ltda",
    "cep":            "89802-211",
    "cidade":         "Chapecó",
}

# Os unicos telefones que podem aparecer no site, so digitos (com 55 na frente).
# Fixo, WhatsApp Turismo e WhatsApp Corporativo. Qualquer outro numero e erro.
TELEFONES = {
    "554933161858",    # fixo da loja
    "5549999380070",   # WhatsApp AMO Turismo (desde 15/10/2026; antes era o do Corporativo)
    "5549998005666",   # WhatsApp AMO Corporativo e missoes (desde 15/10/2026; antes era o do Turismo)
    "5549998020177",   # WhatsApp Kadidia Umar (CEO) — confirmado pelo Yossa em 06/08/2026
}

# Arquivos que nao sao pagina de conteudo e ficam de fora de quase tudo.
ISENTOS = {"./google06948f8d5d62d0b6.html", "./404.html", "./ai-info.html"}

# Diretorios que o validador nunca percorre.
IGNORAR_DIRS = {".git", "node_modules", "_to_delete", "img", "assets", "site", "build"}

# Tipos de no que representam a empresa. aggregateRating neles e self-serving.
TIPOS_ORG = {"Organization", "LocalBusiness", "TravelAgency", "Corporation", "TravelAgencyBusiness"}

# Frases que o site nunca pode publicar. Cada uma ja foi ao ar ou quase foi, e
# ficava num verificador (checar_fatos.py + fatos.json) que vivia so no
# ambiente efemero da sessao de julho e se perdeu. Portado do amoembarque.com em 27/09/2026 (mesma entidade, mesmas regras):
# o que protege o site mora no repositorio. Casa sobre o TEXTO da pagina (sem
# tags, entidades resolvidas), inclusive o que esta dentro do JSON-LD.
FRASES_PROIBIDAS = [
    # 24/12/2026: a isencao de visto foi prorrogada em 01/12/2026 e este site passou 23 dias dizendo o prazo velho.
    # Frase que tambem traz 2028 esta contando a prorrogacao, e passa.
    (r"(visto|isen[cç][aã]o)(?![^.]{0,300}2028)[^.]{0,160}(31 de dezembro de 2026|31[/.]12[/.](20)?26|(fim|final) de 2026|at[eé] dezembro de 2026)"
     r"|(31 de dezembro de 2026|31[/.]12[/.](20)?26|(fim|final) de 2026|at[eé] dezembro de 2026)(?![^.]{0,300}2028)[^.]{0,160}(sem visto|isen[cç][aã]o)"
     r"|prorroga[cç][aã]o ainda n[aã]o",
     "a isencao de visto da China vale ate 31/12/2028 (aviso do MRE da China de 01/12/2026)."),
    (r"(avalia[cç](ão|ao|[oõ]es)|depoimentos?|relatos?)( nominais| reais)?( e)? verificad[ao]s?\b",
     "nao ha prova de verificacao das avaliacoes. Escrever 'avaliacoes no Google'."),
    # 18/11/2026 (copiada do validar.py do amoembarque.com): na Canton Fair de outubro de 2026 os clientes
    # da AMO foram em viagens individuais; nao houve grupo da AMO (fatos-canonicos 2.1, 16/11/2026).
    (r"miss(ão|ao|ões|oes)[^.?!<]{0,40}\b(outubro|out\.?/?) ?(de )?2026"
     r"|miss(ão|ao)( empresarial)? Canton Fair (out(ubro)?\.?/? ?)?2026"
     r"|(?<!houve )grupo[^.?!<]{0,30}\boutubro (de )?2026"
     r"|outubro (de )?2026[^.?!<]{0,40}\b(a AMO|nosso grupo)[^.?!<]{0,20}(levou|acompanhou|organizou|embarcou)"
     r"|grupo (da )?AMO[^.?!<]{0,60}outubro (de )?2026"
     r"|outubro (de )?2026[^.?!<]{0,60}(grupo (da )?AMO|miss[aã]o (da )?AMO|acompanhad[ao]s? pela AMO)"
     r"|21/10 a 0?5/11|21 de outubro a 5 de novembro de 2026"
     r"|miss[aã]o (da )?(AMO )?(Embarque )?(na |[àa] |da )140[ªa]",
     "Canton Fair de outubro de 2026 descrita como missao ou grupo da AMO: os clientes foram em viagens "
     "individuais, separadas; nao houve grupo (fatos-canonicos 2.1 do amoembarque.com)."),
    # Ficha M1, Aditivo 4 (16/11/2026): saida fixa em GRU sobrou no llms.txt e no ai-info depois da regra de
    # 12/10/2026 (saida calculada para cada participante).
    (r"(parte|sai|sa[ií]da|partida)[^.|<]{0,40}S[aã]o Paulo \(GRU\)"
     r"|De S[aã]o Paulo \(GRU\), ponto de sa[ií]da",
     "saida das missoes e calculada para cada participante; nunca 'sempre em GRU' nem saida fixa de Sao Paulo."),
    (r"(embarque|sa[ií]da|partida|ponto de encontro)( da miss[aã]o)? [ée] sempre (em|de|no|do) (S[aã]o Paulo|GRU|Guarulhos|Chapec[oó])",
     "saida fixa: a AMO calcula a saida de cada participante a partir da cidade dele (copiada do validar.py do "
     "amoembarque.com, 16/11/2026)."),
    # Ficha M1 (16/11/2026): a missao de outubro de 2026 foi de 21/10 a 05/11/2026 e esta encerrada.
    # Primeira alternativa-grupo = trava da Ficha A2 do site principal; as demais sao as formas proprias
    # do microsite. O padrao casa sobre texto_corrido (sem tags, entidades resolvidas).
    (r"[Oo]utubro (de )?2026 n[aã]o d[aá]"
     r"|[Oo]utubro 2026 n[aã]o vai dar"
     r"|(Pacote oficial|pacote oficial) 2026"
     r"|(miss[aã]o|edi[cç][aã]o) (de )?(outubro de )?2026[^.<]{0,40}(em aberto|grupo em forma[cç][aã]o|garant|vagas? (abertas|limitadas))"
     r"|(em aberto|garanta sua vaga|vagas limitadas)[^.<]{0,40}(Miss[aã]o Canton Fair|edi[cç][aã]o de outubro) (de )?2026"
     r"|Vagas limitadas\s*[—–-]\s*Miss[aã]o Canton Fair Out(ubro)?\s?/\s?2026"
     r"|Miss[aã]o Canton Fair Out(ubro)?\s?/\s?2026\s*[—–-]\s*Vagas limitadas"
     r"|(outubro( de)?|out/) ?2026[^.<]{0,40}est[aá] com vagas abertas"
     r"|140[ªa] edi[cç][aã]o[^.<]{0,60}est[aá] com vagas abertas"
     r"|Quer ir [àa] Canton Fair\s+(em )?outubro( de)? 2026"
     r"|grupo aberto para outubro( de)? 2026"
     r"|Out/2026 em organiza[cç][aã]o"
     r"|inscri[cç][oõ]es abertas[^.<]{0,60}2026|2026[^.<]{0,60}inscri[cç][oõ]es abertas"
     r"|Miss[aã]o Canton Fair 2026\s*[—–-]\s*vagas"
     r"|140[ªa] edi[cç][aã]o(?:(?!14[12][ªa] edi)[^<]){0,200}?Grupo AMO aberto",
     "missao de outubro de 2026 tratada como aberta: a edicao foi de 21/10 a 05/11/2026 e esta encerrada; "
     "quem chega vai para o grupo de abril de 2027 (/corporativo/canton-fair/missao/)."),
    (r"Serafim Enoss", "grafia do aeroporto: o equipamento publico e 'Serafin Enoss Bertaso', com N "
                       "(fatos canonicos, 27/07/2026)."),
    (r"(?<!n[aã]o [eé] )necess[aá]rio visto chin[eê]s|isen[cç][aã]o bilateral de visto",
     "China: a isencao e unilateral chinesa, sem visto ate 31/12/2028 (aviso do MRE da China de 01/12/2026)."),
    (r"M[eé]xico n[aã]o exige visto|Canc[uú]n sem visto|entrada m[uú]ltipla no e-?visa",
     "Mexico exige visto; o e-Visa e de entrada unica e so por via aerea (registro de documentacao)."),
    (r"AMO emite (o )?visto|garantimos o visto|a AMO garante o visto",
     "a AMO orienta e acompanha; quem emite visto e o consulado."),
    (r"Top ?Seller Orinter (2023[-/](20)?24\b|2023 e 2024(?! e 2025))",
     "redacao canonica do premio: 'Top Seller Orinter 2023, 2024 e 2025'."),
    (r"ag[eê]ncia de viage(m|ns) para mulheres",
     "a categoria e 'agencia de viagens'; 'formada 100% por mulheres' e atributo de quem conduz, "
     "nunca publico-alvo."),
    (r"(AMO Embarque|A AMO|a ag[eê]ncia|Chapec[oó]-SC)\s+(planeja viagens|planeja esse roteiro|atua|"
     r"atende \w+|opera|existe|trabalha as duas modalidades)?\s*h[aá] mais de 15 anos",
     "os 15 anos sao de experiencia no turismo das fundadoras; a agencia propria e de 2019 "
     "(decisao do Yossa, 06/08/2026). Escrever 'mais de 15 anos de experiencia no turismo'."),
    (r"15\s*\+?\s*anos,? (de (opera[cç][aã]o|atua[cç][aã]o|ag[eê]ncia|mercado)|atendendo \w+|depois, a ag[eê]ncia)",
     "mesma regra: operacao/atuacao/agencia/mercado atribuem os 15 anos a empresa, que existe desde 2019."),
    (r"estabelecida (h[aá]|com) (mais de )?\+?\s*15",
     "mesma regra: 'estabelecida ha 15 anos' fala do CNPJ, que e de 2019."),
    (r"\+ ?15 anos (levando|abrindo|de experi[eê]ncia em miss)",
     "missoes empresariais sao desde 2012; '+15 anos em missoes a China' contradiz o proprio site."),
    (r"trabalha o Nordeste h[aá]",
     "extrapolacao regional da experiencia canonica (caso Maragogi, 25/07/2026)."),
]

# Fatos que vencem. Quando a data passa, o texto fica errado no ar sozinho.
# (descricao, data de validade publicada pela fonte, regex que acha a afirmacao)
FATOS_COM_PRAZO = [
    # Prorrogada em 01/12/2026: https://cs.mfa.gov.cn/zyxx/202612/t20261201_12070696.html (relida em 24/12/2026)
    ("isencao de visto da China para brasileiros (Ministerio das Relacoes Exteriores da China)",
     datetime.date(2028, 12, 31),
     r"China[^.]{0,80}(sem visto|isen[cç][aã]o de visto)|(sem visto|isen[cç][aã]o de visto)[^.]{0,80}China"),
]
PRAZO_AVISO_DIAS = 90

# Emoji de verdade. Nao inclui ★ ✓ → ◆, que sao simbolos usados na marca.
EMOJI = re.compile("[\U0001F000-\U0001FAFF️]")

HOJE = datetime.date.today()

erros, avisos = [], []
def erro(arq, msg):  erros.append((arq, msg))
def aviso(arq, msg): avisos.append((arq, msg))


def texto_corrido(texto):
    """Texto da pagina sem tags (o conteudo do JSON-LD continua, porque tambem e
    publicado), entidades resolvidas e espacos colapsados. E onde frase proibida
    se procura: tag no meio da frase nao pode esconder a frase."""
    t = re.sub(r"<(style)[^>]*>.*?</\1>", " ", texto, flags=re.S)
    # alt, meta description, og/twitter e aria-label tambem sao publicados (e
    # lidos por buscador e IA): entram na varredura junto com o corpo.
    atributos = " ".join(re.findall(r'(?:alt|content|title|aria-label)="([^"]*)"', t))
    t = re.sub(r"<[^>]+>", " ", t) + " " + atributos
    return re.sub(r"\s+", " ", html.unescape(t))


def texto_normalizado(texto):
    """Texto visivel da pagina, sem acento e sem pontuacao. Serve para conferir
    se o que esta declarado no schema realmente aparece na tela."""
    t = re.sub(r"<(script|style|noscript).*?</\1>", " ", texto, flags=re.S)
    t = re.sub(r"<!--.*?-->", " ", t, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", t)
    return normalizar(t)


def normalizar(t):
    t = html.unescape(t)
    t = unicodedata.normalize("NFKD", t.lower()).encode("ascii", "ignore").decode()
    t = re.sub(r"[^a-z0-9 ]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def paginas_html():
    out = []
    for root, dirs, files in os.walk("."):
        dirs[:] = [d for d in dirs if d not in IGNORAR_DIRS]
        for f in sorted(files):
            if f.endswith(".html"):
                out.append(os.path.join(root, f))
    return out


def caminho_local(url):
    """URL absoluta do proprio dominio -> caminho no disco, ou None se for externa.

    A Netlify serve URL limpa: /corporativo/canton-fair/ai-info responde por
    ai-info.html. Por isso testamos as tres formas antes de dizer que nao existe.
    """
    if not url.startswith(DOMINIO):
        return None
    rel = url[len(DOMINIO):].split("?")[0].split("#")[0]
    candidatos = []
    if rel.endswith("/") or rel == "":
        candidatos.append("." + rel + "index.html")
    else:
        candidatos += ["." + rel, "." + rel + ".html", "." + rel + "/index.html"]
    for c in candidatos:
        if os.path.isfile(c):
            return c
    return candidatos[0]


def blocos_jsonld(texto):
    return re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', texto, re.S)


def nos_do_bloco(dados):
    if isinstance(dados, dict):
        return dados.get("@graph") or [dados]
    if isinstance(dados, list):
        return dados
    return []


def ofertas_recursivas(obj, achados=None):
    """Toda oferta em qualquer profundidade: Offer, AggregateOffer, listas, catalogos."""
    if achados is None:
        achados = []
    if isinstance(obj, dict):
        t = obj.get("@type")
        t = set(t) if isinstance(t, list) else ({t} if t else set())
        if t & {"Offer", "AggregateOffer"} or any(k in obj for k in ("price", "lowPrice", "priceValidUntil")):
            achados.append(obj)
        for v in obj.values():
            ofertas_recursivas(v, achados)
    elif isinstance(obj, list):
        for v in obj:
            ofertas_recursivas(v, achados)
    return achados


def avaliacoes_recursivas(no, caminho="", achados=None):
    """Procura QUALQUER construcao de avaliacao em JSON-LD, em qualquer
    profundidade e em qualquer tipo de no. A regra antiga so olhava
    aggregateRating em no de organizacao e nao pegaria um Review solto nem um
    rating pendurado em Product/Service/Event."""
    if achados is None:
        achados = []
    if isinstance(no, dict):
        t = no.get("@type")
        if isinstance(t, str) and t in ("Review", "AggregateRating", "Rating", "UserReview"):
            achados.append((caminho or "raiz", "@type=" + t))
        for k, v in no.items():
            if k in ("aggregateRating", "review", "reviews", "ratingValue",
                     "reviewCount", "ratingCount", "bestRating", "worstRating",
                     "reviewRating", "reviewBody"):
                achados.append((caminho + "." + k, str(v)[:80]))
            avaliacoes_recursivas(v, caminho + "." + k, achados)
    elif isinstance(no, list):
        for i, x in enumerate(no):
            avaliacoes_recursivas(x, caminho + "[%d]" % i, achados)
    return achados


# Nomes de arquivo que varias imagens diferentes compartilham (miniaturas do
# YouTube, por exemplo). Alts diferentes ai sao esperados, nao contradicao.
IMAGENS_SEM_ALT_UNICO = {"hqdefault.jpg", "mqdefault.jpg", "maxresdefault.jpg", "default.jpg"}

# Abaixo disso, os dois alts falam de coisas diferentes o bastante para que o
# nome proprio exclusivo de cada um seja contradicao, e nao parafrase.
LIMITE_ALT_SEMELHANTE = 0.25

PALAVRAS_GENERICAS = set("""
AMO Embarque Chapeco SC Brasil A O E Da De Do Das Dos Em Na No Com Para Uma Um
Foto Imagem Agencia Viagens Viagem Turismo Corporativo Missao Canton Fair
""".split())


def arquivo_base(src):
    """Nome do arquivo da imagem, sem o sufixo de largura do srcset."""
    base = os.path.basename(src.split("?")[0])
    return re.sub(r"-(320|480|640|800|1024|1200|1360)(\.(webp|jpg|jpeg|png|avif))$", r"\2", base)


def nomes_proprios(t):
    """Substantivos proprios de um alt — o que faz dele uma afirmacao factual.
    A primeira palavra e descartada: maiuscula de inicio de frase nao e nome
    proprio, e confundir as duas transforma parafrase em contradicao."""
    t = unicodedata.normalize("NFC", html.unescape(t)).strip()
    t = re.sub(r"^\S+\s*", "", t)
    achados = re.findall(r"\b[A-Z][^\W\d_]+", t, re.UNICODE)
    return {w for w in achados if w not in PALAVRAS_GENERICAS}


def conteudo(t):
    """Palavras de conteudo de um alt, para medir o quanto dois alts falam da
    mesma coisa."""
    vazias = set("a o e de da do das dos em na no nas nos com para por um uma "
                 "os as ao aos que se sua seu suas seus onde ate entre sobre "
                 "foto imagem".split())
    return {w for w in normalizar(t).split() if w not in vazias and len(w) > 2}


def tipos(no):
    t = no.get("@type")
    return set(t) if isinstance(t, list) else ({t} if t else set())


# ----------------------------------------------------------------- verificacao
def main():
    paginas = paginas_html()
    if not paginas:
        print("nenhum HTML encontrado — o validador esta rodando na pasta errada?")
        return 1

    titulos = collections.Counter()
    ids_evento = collections.defaultdict(set)   # @id -> {(start, end)}
    alts_por_imagem = collections.defaultdict(set)  # arquivo de imagem -> {(alt, pagina)}
    heros = collections.defaultdict(list)           # imagem de hero -> [paginas]
    urls_indexaveis = set()

    paginas_com_prazo = collections.defaultdict(list)  # fato com validade -> [paginas]
    for p in paginas:
        s = open(p, encoding="utf-8", errors="ignore").read()
        isento = p in ISENTOS

        # --- inventario de imagens (alt e hero) ------------------------------
        for tag in re.findall(r"<img[^>]*>", s):
            m_src = re.search(r'src="([^"]+)"', tag)
            m_alt = re.search(r'alt="([^"]*)"', tag)
            if not m_src or not m_alt:
                continue
            base = arquivo_base(m_src.group(1))
            alts_por_imagem[base].add((html.unescape(m_alt.group(1)).strip(), p))
            if 'class="photo-main"' in tag and not isento:
                heros[base].append(p)

        # --- meta robots -----------------------------------------------------
        m = re.search(r'<meta\s+name="robots"[^>]*content="([^"]*)"', s, re.I)
        conteudo_robots = m.group(1).lower() if m else ""
        indexavel = "noindex" not in conteudo_robots

        if not isento:
            if not m:
                erro(p, 'sem <meta name="robots">. Pagina indexavel precisa declarar, no minimo, '
                        'index, follow, max-image-preview:large — senao o Google so autoriza miniatura pequena.')
            elif indexavel and "max-image-preview:large" not in conteudo_robots:
                erro(p, "meta robots sem max-image-preview:large. Sem isso a pagina perde direito a previa "
                        "de imagem grande no resultado de busca.")

        if not indexavel or isento:
            continue   # daqui pra baixo so vale para pagina que quer ranquear

        # --- basico de SEO ---------------------------------------------------
        t = re.search(r"^<title>(.*?)</title>", s, re.M)
        if not t:
            erro(p, "sem <title>.")
        else:
            titulos[t.group(1)] += 1
            if len(t.group(1)) > 65:
                aviso(p, "title com %d caracteres (o Google corta perto de 60)." % len(t.group(1)))

        if not re.search(r'<meta\s+name="description"', s, re.I):
            erro(p, "sem meta description.")

        canon = re.findall(r'<link[^>]+rel="canonical"[^>]*href="([^"]+)"', s, re.I)
        if not canon:
            erro(p, "sem canonical.")
        elif len(canon) > 1:
            erro(p, "canonical duplicada (%d tags)." % len(canon))
        elif not canon[0].startswith(DOMINIO):
            erro(p, "canonical aponta para fora do dominio: %s" % canon[0])
        else:
            urls_indexaveis.add(canon[0])

        n_h1 = len(re.findall(r"<h1[\s>]", s, re.I))
        if n_h1 != 1:
            aviso(p, "%d tags <h1> (o ideal e exatamente 1)." % n_h1)

        # comentarios saem antes: o texto "<img>" dentro de um <!-- --> nao e uma tag
        sem_comentario = re.sub(r"<!--.*?-->", "", s, flags=re.S)
        for tag in re.finditer(r"<img\b[^>]*>", sem_comentario):
            if "alt=" not in tag.group(0):
                erro(p, "<img> sem alt: %s" % tag.group(0)[:80])

        # --- links internos quebrados ---------------------------------------
        # Ancora para id que nao existe e link para pagina que nao existe nao
        # dao erro em lugar nenhum: o visitante clica e nada acontece, e o
        # crawler segue para o vazio. Achado real: o botao "Ver depoimentos"
        # do hub de turismo apontava para #depoimentos, secao inexistente.
        ids_da_pagina = set(re.findall(r'id="([^"]+)"', s))
        for href in re.findall(r'<a\b[^>]*href="([^"]+)"', s):
            # URL absoluta do proprio dominio conta como link interno.
            if href.startswith(DOMINIO):
                href = href[len(DOMINIO):] or "/"
            if href.startswith("#") and len(href) > 1:
                if href[1:] not in ids_da_pagina:
                    erro(p, "link para ancora inexistente nesta pagina: %s" % href)
            elif href.startswith("/") and not href.startswith("//"):
                caminho, _, ancora = href.partition("#")
                alvo = caminho_local(DOMINIO + caminho)
                if alvo and not os.path.isfile(alvo):
                    erro(p, "link interno para pagina que nao existe: %s" % href)
                elif alvo and ancora:
                    destino = open(alvo, encoding="utf-8", errors="ignore").read()
                    if ancora not in set(re.findall(r'id="([^"]+)"', destino)):
                        erro(p, "link aponta para a ancora #%s de %s, que nao existe naquela pagina."
                                % (ancora, caminho))

        # --- emoji (regra da marca) -----------------------------------------
        achado = EMOJI.search(s)
        if achado:
            erro(p, "emoji encontrado (%r). A marca usa icones proprios, nunca emoji." % achado.group(0))

        # --- avaliacoes de clientes ------------------------------------------
        for _p in trava_avaliacoes.conferir(s):
            erro(p, _p)

        # --- frases proibidas (fatos canonicos) ------------------------------
        _txt = texto_corrido(s)
        for _re, _motivo in FRASES_PROIBIDAS:
            _m = re.search(_re, _txt, re.I)
            if _m:
                erro(p, "frase proibida %r: %s" % (_m.group(0), _motivo))
        for _desc, _ate, _re in FATOS_COM_PRAZO:
            if re.search(_re, _txt, re.I):
                paginas_com_prazo[_desc].append(p)

        # --- medicao de acesso ----------------------------------------------
        # Pagina publicada sem o script do Umami e pagina cega: some do relatorio
        # sem avisar ninguem. Erro de proposito, e nao aviso.
        if "cloud.umami.is/script.js" not in s:
            erro(p, "sem o script de medicao do Umami. Pagina indexavel sem medicao some do "
                    "relatorio sem que ninguem perceba.")

        # O GA4 so chegou a este dominio em 28/08/2026. Ate entao o microsite
        # tinha apenas Umami, e quem saltava daqui para o amoembarque.com
        # chegava la como referral de um dominio nosso, com a origem real
        # (ChatGPT, Google, Instagram) perdida no salto. A ausencia nao doia:
        # o relatorio simplesmente nao mostrava esta metade do trafego, e
        # ninguem sente falta do que nunca viu. Por isso e erro, nao aviso.
        if "G-TKW7ZSSV34" not in s:
            erro(p, "sem a tag do GA4 (G-TKW7ZSSV34). Sem ela esta pagina some do relatorio "
                    "e quem sai daqui para o amoembarque.com chega la como referral de um "
                    "dominio nosso, com a origem real perdida no salto.")
        elif "linker: { domains" not in s:
            erro(p, "tem GA4 mas nao tem o linker entre dominios. Sem o linker a visita que "
                    "comeca aqui e termina no amoembarque.com vira duas sessoes, e a segunda "
                    "nasce sem origem.")
        elif "amo_optout" not in s:
            erro(p, "tem GA4 mas nao recebe a oposicao vinda do dominio irmao. localStorage "
                    "nao atravessa dominio: sem ler amo_optout=1 da URL, esta pagina mede "
                    "justamente quem desligou a medicao em amoembarque.com/privacidade/.")

        # --- microdata de avaliacao -----------------------------------------
        sem_comentario_aval = re.sub(r"<!--.*?-->", " ", s, flags=re.S)
        for padrao, nome in (
            ('itemprop="aggregateRating"', "microdata aggregateRating"),
            ('itemprop="ratingValue"', "microdata ratingValue"),
            ('itemprop="reviewCount"', "microdata reviewCount"),
            ('itemprop="ratingCount"', "microdata ratingCount"),
            ('itemprop="review"', "microdata review"),
            ("schema.org/AggregateRating", "itemtype AggregateRating"),
            ("schema.org/Review", "itemtype Review"),
            ('property="v:rating"', "RDFa v:rating"),
            ('class="hreview', "microformato hReview"),
            ('class="rating"', "microformato rating"),
        ):
            if padrao in sem_comentario_aval:
                erro(p, "%s encontrado (%s). Avaliacao sobre a propria empresa no proprio site e "
                        "self-serving e inelegivel para review snippet — a nota do Google fica so "
                        "como texto visivel, sem marcacao." % (nome, padrao))

        # --- og:image --------------------------------------------------------
        for og in re.findall(r'<meta property="og:image" content="([^"]+)"', s):
            destino = caminho_local(og)
            if destino and not os.path.isfile(destino):
                erro(p, "og:image aponta para arquivo inexistente: %s" % og)

        # --- JSON-LD ---------------------------------------------------------
        for bruto in blocos_jsonld(s):
            duplicadas = []

            def detector(pares):
                c = collections.Counter(k for k, _ in pares)
                d = [k for k, v in c.items() if v > 1]
                if d:
                    duplicadas.append(d)
                return dict(pares)

            try:
                dados = json.loads(bruto, object_pairs_hook=detector)
            except Exception as e:
                erro(p, "JSON-LD invalido: %s" % e)
                continue
            for d in duplicadas:
                erro(p, "JSON-LD com propriedade unica duplicada: %s. O Google invalida o no inteiro." % d)

            for no in nos_do_bloco(dados):
                if not isinstance(no, dict):
                    continue
                tp = tipos(no)

                # 18/11/2026 (auditor): Event da propria feira (nome "Canton Fair ...", sem "Missao"/"grupo")
                # com a AMO como organizer diz a maquina que a AMO organizou a feira. Quem organiza e o
                # China Foreign Trade Centre (#ccpit em amoembarque.com/corporativo/canton-fair/datas/).
                if "Event" in tp:
                    _nome = str(no.get("name", ""))
                    _org = no.get("organizer")
                    _orgs = _org if isinstance(_org, list) else [_org]
                    if ("Canton Fair" in _nome and not re.search(r"miss[aã]o|grupo", _nome, re.I)
                            and any(isinstance(o, dict) and o.get("@id") == "https://amoembarque.com/#organizacao"
                                    for o in _orgs)):
                        erro(p, "Event %r com a AMO Embarque como organizer: o organizador da feira e o China "
                                "Foreign Trade Centre; a AMO so organiza o grupo dela." % _nome)

                if "FAQPage" in tp:
                    visivel_norm = texto_normalizado(s)
                    for q in no.get("mainEntity", []):
                        if not isinstance(q, dict):
                            continue
                        pergunta = (q.get("name") or "").strip()
                        resposta = ((q.get("acceptedAnswer") or {}).get("text") or "").strip()
                        if not pergunta:
                            erro(p, "FAQPage com Question sem 'name'.")
                            continue
                        if len(pergunta) > 150:
                            aviso(p, "pergunta de FAQ com %d caracteres: %r... Pergunta longa demais "
                                     "costuma ser conteudo colado por engano dentro do 'name'."
                                     % (len(pergunta), pergunta[:80]))
                        if normalizar(pergunta) not in visivel_norm:
                            erro(p, "pergunta de FAQ existe no schema mas nao aparece no texto visivel: %r. "
                                    "O Google exige que o conteudo marcado esteja visivel na pagina."
                                    % pergunta[:110])
                        if resposta:
                            palavras = [w for w in normalizar(resposta).split() if len(w) > 4]
                            if palavras:
                                cob = sum(1 for w in palavras if w in visivel_norm) / len(palavras)
                                if cob < 0.95:
                                    erro(p, "resposta de FAQ divergente do que esta na pagina (%.0f%% do "
                                            "conteudo visivel) na pergunta %r." % (cob * 100, pergunta[:80]))

                for onde, o_que in avaliacoes_recursivas(no):
                    erro(p, "avaliacao em JSON-LD no no %s, em %s (%s). Politica do Google: entidade "
                            "que controla as avaliacoes sobre si mesma e inelegivel para review "
                            "snippet. A nota do Google fica so como texto visivel."
                            % ("/".join(sorted(tp)) or "sem @type", onde, o_que))

                if "Event" in tp:
                    for obrig in ("name", "startDate", "location"):
                        if obrig not in no:
                            erro(p, "Event '%s' sem propriedade obrigatoria '%s'." % (no.get("name"), obrig))
                    if no.get("@id"):
                        ids_evento[no["@id"]].add((no.get("startDate"), no.get("endDate")))
                    fim = no.get("endDate") or no.get("startDate")
                    if isinstance(fim, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", fim):
                        if datetime.date.fromisoformat(fim) < HOJE:
                            aviso(p, "Event '%s' ja terminou em %s — confirme se ainda deve estar publicado."
                                  % (no.get("name"), fim))

                for img in ([no["image"]] if isinstance(no.get("image"), str) else []):
                    destino = caminho_local(img)
                    if destino and not os.path.isfile(destino):
                        erro(p, "image de schema aponta para arquivo inexistente: %s" % img)

                # offers pode estar aninhada em AggregateOffer, hasOfferCatalog,
                # itemListElement... entao a varredura precisa ser recursiva.
                for of in ofertas_recursivas(no):
                    tem_preco = any(k in of for k in ("price", "lowPrice", "highPrice"))
                    if tem_preco and "priceCurrency" not in of:
                        erro(p, "oferta com preco e sem priceCurrency.")
                    pvu = of.get("priceValidUntil")
                    if isinstance(pvu, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", pvu):
                        if datetime.date.fromisoformat(pvu) < HOJE:
                            erro(p, "priceValidUntil vencido em %s. Preco vencido no ar quebra a promessa "
                                    "de /politica-de-precos/ e sinaliza oferta expirada ao Google." % pvu)

        # --- NAP -------------------------------------------------------------
        for bruto_tel in re.findall(r'(?:tel:|\+55)[\d\-\s\(\)\.]{8,20}', s):
            digitos = re.sub(r"\D", "", bruto_tel)
            if len(digitos) >= 12 and digitos.startswith("55") and digitos[:13] not in TELEFONES:
                erro(p, "telefone %s nao esta na lista de numeros canonicos da AMO." % bruto_tel.strip())
        # formato visivel brasileiro: (49) 3316-1858 / (49) 99800-5666
        for visivel in re.findall(r"\(\d{2}\)\s?\d{4,5}[-\s]?\d{4}", s):
            if "55" + re.sub(r"\D", "", visivel) not in TELEFONES:
                erro(p, "telefone visivel %s nao esta na lista de numeros canonicos da AMO." % visivel)
        for chave in ("cnpj", "razao_social", "cep"):
            valor = NAP[chave]
            marcador = {"cnpj": "CNPJ", "razao_social": "Jamila Umar Ltda", "cep": "89802"}[chave]
            if marcador in s and valor not in s:
                erro(p, "%s divergente do fato canonico (%s)." % (chave, valor))

    # --- titulos repetidos ---------------------------------------------------
    for titulo, n in titulos.items():
        if n > 1:
            erro("(global)", "<title> repetido em %d paginas: %r" % (n, titulo))

    # --- mesmo @id com dados diferentes --------------------------------------
    for ident, datas in ids_evento.items():
        if len(datas) > 1:
            erro("(global)", "@id %s declarado com datas diferentes: %s. Duas verdades para a mesma "
                             "entidade e o que faz a IA nao citar nenhuma." % (ident, sorted(datas)))

    # --- sitemap -------------------------------------------------------------
    if not os.path.isfile("sitemap.xml"):
        erro("(global)", "sitemap.xml nao existe.")
    else:
        bruto = open("sitemap.xml", encoding="utf-8").read()
        try:
            xml.dom.minidom.parseString(bruto)
        except Exception as e:
            erro("sitemap.xml", "XML invalido: %s" % e)
        no_sitemap = set(re.findall(r"<loc>([^<]+)</loc>", bruto))
        for u in sorted(no_sitemap):
            destino = caminho_local(u)
            if destino and not os.path.isfile(destino):
                erro("sitemap.xml", "URL no sitemap sem arquivo correspondente: %s" % u)
        for u in sorted(urls_indexaveis - no_sitemap):
            aviso("sitemap.xml", "pagina indexavel fora do sitemap: %s" % u)
        for img in sorted(set(re.findall(r"<image:loc>([^<]+)</image:loc>", bruto))):
            if not img.startswith(DOMINIO):
                erro("sitemap.xml", "imagem de outro dominio no sitemap: %s" % img)
            elif not os.path.isfile(caminho_local(img)):
                erro("sitemap.xml", "imagem no sitemap sem arquivo: %s" % img)

        # --- lastmod conferido contra o git ---------------------------------
        # Medido em 28/08/2026: as seis URLs diziam 2026-08-03 depois de tres
        # commits de conteudo. O microsite passou quase um mes dizendo ao
        # rastreador que nada tinha mudado, justo no dominio que ganha as
        # impressoes do Google e alimenta o ChatGPT pelo indice do Bing.
        # O atualizar_sitemap.py roda ANTES deste validador no build e corrige
        # sozinho; se ainda assim a data nao bater, o problema e nele, e ai o
        # deploy tem mesmo que parar.
        try:
            import atualizar_sitemap
            if atualizar_sitemap.conferir(corrigir=False) != 0:
                erro("sitemap.xml",
                     "lastmod nao bate com o git (as datas divergentes estao listadas "
                     "logo acima). Rode 'python3 atualizar_sitemap.py --corrigir' e faca "
                     "commit. Lastmod errado atrasa o rastreio do site inteiro.")
        except ImportError:
            erro("(global)", "atualizar_sitemap.py nao existe. Sem ele o lastmod congela, "
                             "que foi o defeito medido em 28/08.")

        # --- imagem declarada em mais de uma pagina --------------------------
        # Regra herdada do amoembarque.com, onde 53% das requisicoes do
        # Googlebot eram imagem e so 32% HTML: a mesma foto convidada varias
        # vezes gasta orcamento de rastreio que faltaria para o HTML.
        vezes = {}
        for bloco in re.findall(r"<url>.*?</url>", bruto, re.S):
            for img in set(re.findall(r"<image:loc>([^<]+)</image:loc>", bloco)):
                vezes[img] = vezes.get(img, 0) + 1
        for img, n in sorted(vezes.items()):
            if n > 1:
                aviso("sitemap.xml",
                      "a imagem %s esta declarada em %d paginas. Cada imagem rende mais "
                      "convidada uma vez so, na pagina mais importante em que aparece."
                      % (img.split("/")[-1], n))

    # --- frases proibidas no llms.txt ----------------------------------------
    for _arq in ("llms.txt", "sitemap.xml"):   # sitemap: legendas de imagem tambem sao texto publicado
        if not os.path.isfile(_arq):
            continue
        _tl = html.unescape(open(_arq, encoding="utf-8").read())
        for _re, _motivo in FRASES_PROIBIDAS:
            _m = re.search(_re, _tl, re.I)
            if _m:
                erro(_arq, "frase proibida %r: %s" % (_m.group(0), _motivo))
        if _arq == "llms.txt":
            for _p in trava_avaliacoes.conferir(_tl, pagina=False):
                erro(_arq, _p)
            for _desc, _ate, _rp in FATOS_COM_PRAZO:
                if re.search(_rp, _tl, re.I):
                    paginas_com_prazo[_desc].append("llms.txt")

    # --- fatos com prazo de validade -----------------------------------------
    # Nasceu da mesma perda: o registro de vistos tinha "revisar ate 25/10/2026"
    # e nada no repositorio cobrava a data. Faltando 90 dias, avisa; vencida,
    # reprova ate alguem reconferir na fonte e atualizar a data aqui e no texto.
    for _desc, _ate, _re in FATOS_COM_PRAZO:
        _pags = paginas_com_prazo.get(_desc, [])
        if not _pags:
            continue
        _dias = (_ate - HOJE).days
        if _dias < 0:
            erro("(global)", "%s venceu em %s e %d pagina(s) ainda afirmam a regra: %s. Reconferir na "
                             "fonte oficial e atualizar texto e FATOS_COM_PRAZO." % (_desc, _ate, len(_pags), ", ".join(_pags[:6])))
        elif _dias <= PRAZO_AVISO_DIAS:
            aviso("(global)", "%s vence em %s (%d dias). %d pagina(s) dependem dela: %s. Reconferir na fonte "
                              "e registrar a data de conferencia." % (_desc, _ate, _dias, len(_pags), ", ".join(_pags[:6])))

    # --- robots.txt ----------------------------------------------------------
    if not os.path.isfile("robots.txt"):
        erro("(global)", "robots.txt nao existe.")
    else:
        r = open("robots.txt", encoding="utf-8").read()
        if "Disallow: /" in re.sub(r"Disallow:\s*$", "", r, flags=re.M):
            erro("robots.txt", "existe um Disallow: / — isso tira o site inteiro da busca.")
        if "sitemap.xml" not in r.lower():
            aviso("robots.txt", "nao declara o Sitemap.")
        for bot in ("GPTBot", "PerplexityBot", "ClaudeBot", "Bingbot", "Google-Extended"):
            if bot not in r:
                aviso("robots.txt", "crawler de IA %s nao esta declarado." % bot)

    # --- coerencia dos textos alternativos -----------------------------------
    # Um mesmo arquivo de imagem descrito de dois jeitos incompativeis significa
    # que pelo menos um dos dois alts esta errado.
    for base, conjunto in sorted(alts_por_imagem.items()):
        if base in IMAGENS_SEM_ALT_UNICO:
            continue
        textos = sorted({a for a, _ in conjunto if a})
        if len(textos) < 2:
            continue
        parou = False
        for i in range(len(textos)):
            if parou:
                break
            for j in range(i + 1, len(textos)):
                na, nb = nomes_proprios(textos[i]), nomes_proprios(textos[j])
                so_a, so_b = na - nb, nb - na
                ca, cb = conteudo(textos[i]), conteudo(textos[j])
                uniao = ca | cb
                semelhanca = len(ca & cb) / len(uniao) if uniao else 1.0
                if so_a and so_b and semelhanca < LIMITE_ALT_SEMELHANTE:
                    onde = sorted({pg for a, pg in conjunto if a in (textos[i], textos[j])})
                    aviso("(global)",
                          "a imagem %s e descrita de duas formas que se contradizem: "
                          "%r (cita %s) e %r (cita %s). Em %s. "
                          "Um dos dois alts descreve uma foto que nao e essa — confira a imagem antes de publicar."
                          % (base, textos[i], ", ".join(sorted(so_a)),
                             textos[j], ", ".join(sorted(so_b)), ", ".join(onde)))
                    parou = True
                    break

    # --- imagem principal repetida entre paginas -----------------------------
    for base, onde in sorted(heros.items()):
        if len(onde) > 1:
            aviso("(global)",
                  "a mesma imagem de destaque (%s) abre %d paginas: %s. "
                  "Se a repeticao for proposital, tudo bem; se nao for, cada pagina "
                  "ganha mais com uma imagem propria."
                  % (base, len(onde), ", ".join(sorted(onde))))

    # --- relatorio -----------------------------------------------------------
    largura = 78
    print("=" * largura)
    print("VALIDADOR AMO — %d paginas verificadas em %s" % (len(paginas), HOJE.isoformat()))
    print("=" * largura)
    if avisos:
        print("\nAVISOS (%d) — nao bloqueiam o deploy:\n" % len(avisos))
        for arq, msg in avisos:
            print("  ~ %s\n      %s" % (arq, msg))
    if erros:
        print("\nERROS (%d) — o deploy foi cancelado:\n" % len(erros))
        for arq, msg in erros:
            print("  X %s\n      %s" % (arq, msg))
        print("\n" + "=" * largura)
        print("REPROVADO. Corrija os %d erros acima e faca push de novo." % len(erros))
        print("=" * largura)
        return 1
    print("\n" + "=" * largura)
    print("APROVADO — nenhum erro. %d aviso(s)." % len(avisos))
    print("=" * largura)
    return 0


if __name__ == "__main__":
    sys.exit(main())
