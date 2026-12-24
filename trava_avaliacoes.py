#!/usr/bin/env python3
"""Trava de avaliacoes de clientes (24/12/2026). O validar.py chama conferir().

O microsite publicou quatro depoimentos sem prova de origem. Esta trava nao procura fala falsa: ela retira
da pagina os depoimentos identicos ao REGISTRO (fala, nome, rotulo e estrelas) e reprova qualquer rastro de
depoimento no que sobra. Rastro e:
  - cartao (classe tc ou art-quote), <cite>, <blockquote>, <q> ou final de quiz diferente do registro;
  - nome de quem esta no registro, ou pedaco da fala, fora do lugar;
  - texto longo entre aspas, de qualquer tipo, ou curto com assinatura ("..." - Nome Sobrenome);
  - aspas que abrem e nao fecham no mesmo bloco; linha de assinatura solta; estrelas fora de cartao.
Vale para texto visivel, alt, title, meta, aria-label, JSON-LD e llms.txt.

Fala nova: abrir o perfil da AMO no Google, copiar palavra por palavra e registrar aqui e em
dados/avaliacoes/avaliacoes.json do repositorio AMO-EMBARQUE, que e a fonte.
Texto longo entre aspas que nao e fala de cliente (titulo, nome oficial): registrar em ASPAS_LIVRES.

O QUE ELA NAO PEGA: fala escrita como texto comum, sem aspas, sem assinatura e fora de cartao; fala curta
entre aspas sem assinatura; fala dentro de imagem ou SVG; e texto montado por JavaScript fora do `proof:` do quiz.
Assinatura, aqui, e so travessao + Nome Sobrenome. Nao pega nome entre parenteses, antes da fala ou no bloco
seguinte, so o primeiro nome, "/" ou segundo travessao depois do nome, "> —" no llms.txt, aspas ‹ ›, nome com
acento diferente, nem title ou foto de fundo em cartao real. Por isso ela nao dispensa a leitura de quem publica.
"""
import html, json, re
from html.parser import HTMLParser

REGISTRO = {
    "edimar-niec": {"nome": "Edimar Niec", "estrelas": 5, "rotulo": "Participante da missão", "falas": (
        "Foi uma experiência fantástica, tivemos uma atenção especial da Amo embarque em todos os trechos da "
        "viagem. Parabéns a todos os organizadores desta missão.",
        "Foi uma experiência fantástica, tivemos uma atenção especial da Amo embarque em todos os trechos da viagem.")},
    "financeiroportilhiotti-portilhiotti": {"nome": "FinanceiroPortilhiotti Portilhiotti", "estrelas": 5, "rotulo": None, "falas": (
        "Também pude conhecer pessoas maravilhosas, que além de compartilhar os mesmos objetivos profissionais, "
        "em busca de novas oportunidades, compartilhamos muitas memorias boas.",
        "Agradeço a Amo Embarque por cuidar de cada detalhe dessa viagem.")},
    "monica-massolini": {"nome": "Monica Massolini", "estrelas": 5, "rotulo": "China", "falas": (
        "A Amo Embarque foi perfeita na organização da nossa viagem à China. Todos os aspectos dentro do "
        "esperado e somente surpresas positivas.",)},
}
ASPAS_LIVRES = {
    "Top Seller Orinter 2023, 2024 e 2025",
    "Amo Embarque Agência de Viagens e Turismo em Chapecó",
    "China Import and Export Fair",
}
SEM_PROVA = re.compile(r"Boroni|Adriana Wundervald|Jacqueline Trevisan|Zilio Dalla|Gisele Groff|Ivanor Alba", re.I)
ASPAS_MIN = 25
INLINE = {"a", "abbr", "b", "br", "em", "font", "i", "mark", "s", "small", "span", "strong", "sub", "sup", "u", "wbr"}
VAZIAS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
FORA = {"script", "style", "svg"}
PARTES = re.compile(r"^tc-(text|name|role|stars|person)$")
NOME = r"[A-ZÀ-Ý][\wà-ÿ.]*(?: (?:d[aeo]s? )?[A-ZÀ-Ý][\wà-ÿ.]*)+"
ASSINATURA = re.compile(r"^[—–]\s*%s(?:\s*[,(·|].*)?$" % NOME)
LONGAS = [re.compile(x) for x in (r'"([^"\n]*)"', r"“([^”\n]*)”", r"„([^“”\n]*)[“”]", r"«([^»\n]*)»", r"‘([^’\n]*)’(?!\w)",
                                  r"(?<![\w])'([^'\n]+)'(?!\w)")]
CURTA = re.compile(r"""["“«‘'][^"“”«»\n]*\w\s+\w[^"“”«»\n]*["”»’']\s*[—–-]\s*%s""" % NOME)
limpo = lambda t: re.sub(r"\s+", " ", t).strip()


class No:
    def __init__(self, tag, attrs=(), pai=None):
        self.tag, self.attrs, self.pai, self.filhos = tag, {k: v or "" for k, v in attrs}, pai, []
        self.classes = self.attrs.get("class", "").split()

    def todos(self):
        yield self
        for f in self.filhos:
            if isinstance(f, No):
                yield from f.todos()

    def texto(self):
        """Texto visivel; so elemento de bloco quebra linha."""
        if self.tag in FORA:
            return ""
        t = "".join(f if isinstance(f, str) else f.texto() for f in self.filhos)
        return " " if self.tag == "br" else t if self.tag in INLINE else "\n" + t + "\n"


class Leitor(HTMLParser):
    def __init__(self, s):
        super().__init__(convert_charrefs=True)
        self.raiz = self.no = No("raiz")
        self.feed(s)
        self.close()

    def handle_starttag(self, tag, attrs):
        n = No(tag, attrs, self.no)
        self.no.filhos.append(n)
        if tag not in VAZIAS:
            self.no = n

    def handle_startendtag(self, tag, attrs):
        self.no.filhos.append(No(tag, attrs, self.no))

    def handle_endtag(self, tag):
        n = self.no
        while n and n.tag != tag:
            n = n.pai
        if n and n.pai:
            self.no = n.pai

    def handle_data(self, d):
        self.no.filhos.append(re.sub(r"\s+", " ", d) if self.no.tag not in FORA else d)


def _assinado(r):
    return r["nome"] + (", " + r["rotulo"][0].lower() + r["rotulo"][1:] if r["rotulo"] and " " in r["rotulo"] else
                        ", " + r["rotulo"] if r["rotulo"] else "")


def _estrelas(n):
    rot = [m.group(1) for x in n.todos() for m in [re.match(r"(\d) de 5 estrelas$", x.attrs.get("aria-label", ""))] if m]
    return rot, n.texto().count("★")


def _cartao_igual(n):
    r = REGISTRO.get(n.attrs.get("data-avaliacao", ""))
    if not r or any(x.tag == "img" for x in n.todos()):
        return False
    rot, sinais = _estrelas(n)
    if rot != [str(r["estrelas"])] or sinais not in (0, r["estrelas"]):
        return False
    t = limpo(n.texto().replace("★", " "))
    return any(t == limpo('"%s" %s %s' % (f, r["nome"], r["rotulo"] or "")) for f in r["falas"])


def _citacao_igual(n):
    t = limpo(n.texto())
    return any(t == '"%s" — %s' % (f, _assinado(r)) for r in REGISTRO.values() for f in r["falas"])


def _rastros(linha, onde):
    """Rastro de depoimento numa linha de texto que ja nao tem os depoimentos do registro."""
    out, t = [], limpo(linha)
    if not t:
        return out
    m = SEM_PROVA.search(t)
    if m:
        out.append("%s cita %r, pessoa sem avaliacao comprovada no Google." % (onde, m.group(0)))
    baixo = t.lower()
    for r in REGISTRO.values():
        if r["nome"].lower() in baixo:
            out.append("%s cita %s fora de um depoimento igual ao registro: %r." % (onde, r["nome"], t[:90]))
        if any(" ".join(f.split()[:6]).lower() in baixo for f in r["falas"]):
            out.append("%s traz fala de %s com texto, autor ou formato diferente do registro: %r." % (onde, r["nome"], t[:90]))
    for rx in LONGAS:
        for q in rx.findall(t):
            q = limpo(q)
            if len(q) >= ASPAS_MIN and " " in q and q not in ASPAS_LIVRES:
                out.append("%s tem texto entre aspas sem registro: %r. Fala de cliente entra no REGISTRO com o texto do "
                           "Google; titulo ou nome oficial entra em ASPAS_LIVRES (trava_avaliacoes.py)." % (onde, q[:90]))
    if CURTA.search(t) or ASSINATURA.match(t):
        out.append("%s tem fala assinada sem registro: %r." % (onde, t[:90]))
    sem_medida = re.sub(r'(?<=\d)"', "", t)
    if (t.count('"') % 2 and sem_medida.count('"') % 2) or t.count("“") != t.count("”") or t.count("«") != t.count("»"):
        out.append("%s abre aspas e nao fecha no mesmo bloco: %r." % (onde, t[:90]))
    return out


def _textos_json(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, (list, dict)):
        for v in (o.values() if isinstance(o, dict) else o):
            yield from _textos_json(v)


def _pagina(s):
    out, raiz = [], Leitor(s).raiz
    # 1. depoimentos: iguais ao registro saem da arvore; diferentes reprovam
    for n in list(raiz.todos()):
        tipo = "cartao" if "tc" in n.classes else "citacao" if "art-quote" in n.classes else None
        if tipo:
            if not (_cartao_igual(n) if tipo == "cartao" else _citacao_igual(n)):
                out.append("%s de depoimento diferente do REGISTRO (trava_avaliacoes.py): %r." % (tipo, limpo(n.texto())[:90]))
            n.pai.filhos[n.pai.filhos.index(n)] = " "
    # 2. o que sobra nao pode ter rastro
    for n in raiz.todos():
        if n.tag in ("cite", "blockquote", "q") or any(PARTES.match(c) for c in n.classes):
            out.append("<%s class=%r> de depoimento fora de um cartao do registro: %r."
                       % (n.tag, " ".join(n.classes), limpo(n.texto())[:90]))
        if re.search(r"\b\d de 5 estrelas", n.attrs.get("aria-label", "")):
            out.append("estrelas de avaliacao fora de um cartao do registro.")
        if n.tag not in FORA and any(isinstance(f, str) and "★★" in f for f in n.filhos):
            if not re.search(r"4,8|aval", (n.pai or n).texto()):
                out.append("estrelas de avaliacao soltas: %r." % limpo((n.pai or n).texto())[:90])
        for a in ("alt", "title", "content", "aria-label", "placeholder"):
            if a in n.attrs:
                out += _rastros(n.attrs[a], "<%s %s>" % (n.tag, a))
        if n.tag == "script":
            codigo = "".join(f for f in n.filhos if isinstance(f, str))
            if "ld+json" in n.attrs.get("type", ""):
                try:
                    textos = list(_textos_json(json.loads(codigo)))
                except ValueError:
                    textos = []          # JSON invalido ja reprova em outra parte do validar.py
                for t in textos:
                    for l in re.sub(r"<[^>]+>", " ", html.unescape(t)).split("\n"):
                        out += _rastros(l, "JSON-LD")
            else:
                for r in REGISTRO.values():
                    for f in r["falas"]:
                        codigo = codigo.replace("proof:'\"%s\" — %s'" % (f, _assinado(r)), "")
                c = limpo(html.unescape(codigo))
                if re.search(r"\bproof\s*:", c):
                    out.append("final do quiz (proof:) diferente do REGISTRO: %r." % c[re.search(r"\bproof\s*:", c).start():][:90])
                if SEM_PROVA.search(c) or any(r["nome"] in c or any(" ".join(f.split()[:6]) in c for f in r["falas"])
                                              for r in REGISTRO.values()):
                    out.append("script cita cliente ou fala fora do final do quiz registrado.")
    for l in raiz.texto().split("\n"):
        out += _rastros(l, "texto")
    return out


def _texto_puro(s):
    for r in REGISTRO.values():
        for f in r["falas"]:
            bloco = "**%s**%s\n\"%s\"\n" % (r["nome"], " — " + r["rotulo"] if r["rotulo"] else "", f)
            s = ("\n" + s).replace("\n" + bloco, "\n")[1:] if ("\n" + s).startswith("\n" + bloco) else s.replace("\n" + bloco, "\n")
    out = []
    for l in s.split("\n"):
        out += _rastros(l.replace("**", ""), "texto")
    return out


def conferir(texto, pagina=True):
    """Lista de problemas de avaliacao. pagina=False para texto puro (llms.txt)."""
    vistos = []
    for x in (_pagina(texto) if pagina else _texto_puro(texto)):
        if x not in vistos:
            vistos.append(x)
    return vistos
