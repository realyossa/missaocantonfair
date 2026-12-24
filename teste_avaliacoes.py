#!/usr/bin/env python3
"""Prova da trava_avaliacoes.py e da trava do visto. Nada e escrito: as paginas sao alteradas so em memoria.
Uso: python3 teste_avaliacoes.py   (sai 1 se algum falso passar ou algum texto correto for reprovado)"""
import re, sys
sys.dont_write_bytecode = True
import trava_avaliacoes as t, validar as v

L = lambda p: open(p, encoding="utf-8").read()
idx, desc, guia, tec, fases, ai, llms = (L(p) for p in (
    "index.html", "descubra.html", "guia-canton-fair.html", "tecnologias-canton-fair-2026.html",
    "fases-canton-fair-outubro-2026.html", "ai-info.html", "llms.txt"))
ED, PO, MO = (t.REGISTRO[i]["falas"][0] for i in t.REGISTRO)


def troca(s, a, b):
    assert a in s, "o teste ficou velho, nao achei: " + a[:60]
    return s.replace(a, b, 1)


G = lambda x: troca(guia, "</body>", x + "</body>")
LD = lambda x: G('<script type="application/ld+json">{"@type":"Thing","description":"%s"}</script>' % x)
CARTAO = ('<div class=%s %s><div aria-label="5 de 5 estrelas"></div><p class="tc-text">"%s"</p>'
          '<div class="tc-name">%s</div>%s</div>')
FALA = "Voltei com três fornecedores fechados e recomendo muito."
FALSOS = {
    "palavra trocada": troca(idx, "experiência fantástica", "experiência incrível"),
    "palavra a mais": troca(idx, "somente surpresas positivas", "somente surpresas muito positivas"),
    "nome trocado": troca(idx, 'tc-name">Monica Massolini', 'tc-name">Marcos Pereira'),
    "id trocado": troca(idx, 'data-avaliacao="monica-massolini"', 'data-avaliacao="edimar-niec"'),
    "cargo inventado no cartao": troca(idx, 'tc-role">Participante da missão', 'tc-role">Empresário, Canton Fair 2025'),
    "estrelas a menos": troca(desc, 'aria-label="5 de 5 estrelas"', 'aria-label="4 de 5 estrelas"'),
    "estrelas desenhadas a menos": troca(desc, "★★★★★", "★★★★"),
    "paragrafo extra em cartao real": troca(idx, 'surpresas positivas."</p>', 'surpresas positivas."</p><p>Fechei três fornecedores.</p>'),
    "foto em cartao real": troca(idx, 'surpresas positivas."</p>', 'surpresas positivas."</p><img src="x.webp" alt="Monica">'),
    "cartao sem id": G(CARTAO % ('"tc"', "", FALA, "Carlos Souza", "")),
    "cartao com id inventado": G(CARTAO % ('"tc"', 'data-avaliacao="carlos"', FALA, "Carlos Souza", "")),
    "cartao com aspas simples na classe": G(CARTAO % ("'tc'", "", "Nota dez", "Carlos Souza", "")),
    "cartao com classe composta": G('<article class="card tc destaque"><p>Equipe nota dez</p></article>'),
    "nome solto com classe de cartao": G('<div class="tc-name">Carlos Souza</div>'),
    "fala real com outro autor": G('<p>"%s"</p><p>Carlos Souza</p>' % ED),
    "fala real com outro autor na mesma linha": G('<p>"%s" Carlos Souza</p>' % MO),
    "cargo inventado no cite": troca(guia, "Edimar Niec, participante da missão", "Edimar Niec, empresário, Canton Fair 2025"),
    "autor novo no cite": troca(guia, "<cite>— Edimar Niec", "<cite>— Carlos Souza"),
    "blockquote falso com nome real": G("<blockquote>%s Edimar Niec</blockquote>" % FALA),
    "blockquote sem aspas": G("<blockquote>%s Carlos Souza</blockquote>" % FALA),
    "nome real em frase inventada": G("<p>Edimar Niec fechou três contratos com a AMO.</p>"),
    "aspas retas": G('<p>"%s"</p>' % FALA), "aspas curvas": G("<p>“%s”</p>" % FALA), "aspas francesas": G("<p>«%s»</p>" % FALA),
    "aspas simples retas": G("<p>'%s'</p>" % FALA), "aspas simples curvas": G("<p>‘%s’</p>" % FALA),
    "aspas em codigo": G("<p>&ldquo;%s&rdquo;</p>" % FALA),
    "negrito no meio": G('<p>"Voltei com <strong>três fornecedores fechados e recomendo muito mesmo</strong>"</p>'),
    "aspas entre dois paragrafos": G('<p>"Voltei com três fornecedores fechados.</p><p>Recomendo muito."</p>'),
    "fala curta assinada": G('<p>"Nota dez!" — Carlos Souza</p>'),
    "fala sem aspas com assinatura": G("<p>%s</p><p>— Carlos Souza, empresário</p>" % FALA),
    "estrelas soltas": G('<div><span>★★★★★</span><p>Equipe nota dez</p></div>'),
    "JSON-LD com fala": LD('Cliente disse: “%s”' % FALA), "JSON-LD com nome": LD("Edimar Niec aprovou a viagem"),
    "description com fala": troca(guia, '<meta name="description" content="', '<meta name="description" content="“%s” ' % FALA),
    "alt com fala": G('<img src="x.webp" alt="“%s” Carlos">' % FALA),
    "quiz com fala mudada": troca(desc, "proof:'\"Foi uma experiência fantástica", "proof:'\"Foi uma experiência incrível"),
    "quiz com autor novo": re.sub(r"(proof:'\"[^\"]*\"\s*—\s*)Edimar Niec", r"\1Carlos Souza", desc, count=1),
    "quiz com cargo inventado": troca(desc, "Edimar Niec, participante da missão'", "Edimar Niec, empresário'"),
    "fala em noscript": G('<noscript><p>"%s"</p></noscript>' % FALA),
    "pessoa sem prova": G("<p>Dr. Ivanor Alba viajou com a AMO.</p>"),
}
FALSOS_TXT = {
    "llms: fala mudada": troca(llms, "experiência fantástica", "experiência incrível"),
    "llms: outro autor": troca(llms, "**Monica Massolini** — China", "**Carlos Souza** — China"),
    "llms: cargo inventado": troca(llms, "**Edimar Niec** — Participante da missão", "**Edimar Niec** — Empresário"),
    "llms: fala nova": llms + '\n**Carlos Souza**\n"%s"\n' % FALA,
    "llms: pessoa sem prova": llms + "\nGisele Groff, cliente.\n",
}
CORRETOS = {
    "inicio": idx, "quiz": desc, "guia": guia, "tecnologias": tec, "fases": fases, "informacoes para IA": ai,
    "citacao registrada nova": G('<div class="art-quote"><p>"%s"</p><cite>— Monica Massolini, China</cite></div>' % MO),
    "segundo trecho registrado": G('<div class="art-quote"><p>"%s"</p><cite>— FinanceiroPortilhiotti Portilhiotti</cite></div>'
                                   % t.REGISTRO["financeiroportilhiotti-portilhiotti"]["falas"][1]),
    "termos curtos": G('<p>O estande diz "sample order" e "MOQ".</p>'),
    "nome oficial da feira": G('<p>O nome oficial é "China Import and Export Fair".</p>'),
    "polegadas": G('<p>Televisores de 55" e 65", e monitores de 27".</p>'), "uma polegada": G('<p>Tela de 55" em oferta.</p>'),
    "apostrofo": G("<p>A caixa d'água e o copo d'água da fábrica.</p>"),
    "travessao no texto": G("<p>A feira tem três fases — a primeira é de tecnologia.</p>"),
    "lista com hifen": G("<p>- Guia da Canton Fair (como funciona)</p>"),
    "frase da agencia parecida com fala": G("<p>A AMO Embarque foi fundada em 2019, em Chapecó.</p>"),
    "sigla explicada": G('<p>"MOQ" — Minimum Order Quantity, o pedido mínimo.</p>'),
    "nome da socia": G("<p>Jamila Umar conduz a missão desde 2012.</p>"),
    "cliente confirmada de sobrenome parecido": G("<p>Simone Wundervald</p>"),
    "comentario interno": G('<!-- "anotação interna que ninguém lê, com mais de 25 letras" -->'),
    "JavaScript comum": G("<script>alert('Preencha o seu nome para continuar');q=document.querySelector(\"a[href='#contato-da-amo-embarque']\");</script>"),
}
falhas = []


def mostra(bom, grupo, nome, det=""):
    print("%s %-8s %s%s" % ("ok   " if bom else "FALHA", grupo, nome, "" if bom else "  " + det[:200]))
    if not bom:
        falhas.append(nome)


for grupo, casos, pagina in (("falso", FALSOS, True), ("falso", FALSOS_TXT, False),
                             ("correto", CORRETOS, True), ("correto", {"llms": llms, "llms: lista de nomes": llms + "\n- Silveira Industrial\n- Jamila Umar, fundadora\n"}, False)):
    for nome, s in casos.items():
        achou = t.conferir(s, pagina)
        mostra(bool(achou) == (grupo == "falso"), grupo, nome, str(achou))
FRASES = {
    True: ("Sem visto para brasileiros até 31/12/2026", "a isenção de visto está declarada até 31 de dezembro de 2026",
           "isenção de visto até 31/12/26", "sem visto até o fim de 2026", "sem visto até dezembro de 2026", "isenção de visto até 31.12.2026", "Até 31/12/2026, brasileiro entra sem visto",
           "a regra depende de prorrogação ainda não anunciada", "160 avaliações verificadas"),
    False: ("Sem visto por até 30 dias, regra válida até 31/12/2028", "avaliações verificáveis no Google",
            "a isenção de visto venceria em 31/12/2026 e foi prorrogada até 31/12/2028"),
}
for quer, textos in FRASES.items():
    for x in textos:
        mostra(any(re.search(rx, x, re.I) for rx, _ in v.FRASES_PROIBIDAS) == quer, "frase", x)
print("\nTRAVA DE AVALIACOES: " + ("FALHOU em %d" % len(falhas) if falhas else "tudo certo") +
      " (%d falsos, %d corretos, %d frases)" % (len(FALSOS) + len(FALSOS_TXT), len(CORRETOS) + 2, sum(map(len, FRASES.values()))))
sys.exit(bool(falhas))
