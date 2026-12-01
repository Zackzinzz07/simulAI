"""Extração e parsing de cadernos e gabaritos da Consulplan e Instituto ACCESS.

Camada de parsing (CLAUDE.md 1.2): funções puras e isoladas. Sem banco de dados.
"""

from collections import Counter
import html as _html
from pathlib import Path
import re
import subprocess
from typing import Any
import unicodedata

Q_RX = re.compile(
    r"^\s*(?:QUEST[ÃA]O|Quest[ãa]o)\s*(?:N[º°.]?\s*)?(\d{1,3})\s*[-–.:]?\s*(.*)$",
    re.M,
)
ALT_RX = re.compile(r"^\s*\(?([A-E])\)\s*(.*)$")
RUIDO = re.compile(
    r"^\s*(\d{1,3}|CONCURSO P[ÚU]BLICO.*|CARGO:.*|ORGANIZADOR.*|INSTITUTO|"
    r"CONSULPLAN|TIPO \d.*|.*\bTIPO\s*0?\d\s*[–-].*|BRANCA.*|\(M\)|\(T\)|"
    r"www\..*|Organizadora:?|.*Prova aplicada.*|Rascunho|RASCUNHO|[a-z])\s*$"
)
FIGURA = re.compile(
    r"\b(figura|imagem|ilustra[çc][ãa]o|diagrama|esquema|gr[áa]fico|print|"
    r"tela (a seguir|abaixo|apresentada)|janela (a seguir|abaixo)|"
    r"screenshot|observe a|conforme mostrado)\b",
    re.I,
)
PRECISA_ANEXO = re.compile(
    r"(c[óo]digo|script|trecho|tabela|comando|programa|instru[çc][ãa]o|"
    r"consulta|query|algoritmo|fun[çc][ãa]o|classe|arquivo|sa[íi]da)"
    r"[^.?!]{0,70}(a seguir|abaixo|seguinte)|(a seguir|abaixo|seguinte)"
    r"[^.?!]{0,40}(c[óo]digo|script|trecho|tabela|comando|programa|"
    r"consulta|query|algoritmo)",
    re.I,
)
TITULO = re.compile(r"^\s*([A-ZÇÃÕÁÉÍÓÚÂÊÔ][A-ZÇÃÕÁÉÍÓÚÂÊÔ ,/–-]{4,70})\s*$", re.M)
LIXO = re.compile(r"[\uA000-\uABFF\uE000-\uF8FF\uFFFD\u0080-\u009F]")
SUJO = re.compile(
    r" - \d{1,3} - |CONCURSO P[ÚU]BLICO|MINIST[ÉE]RIO P[ÚU]BLICO DO ESTADO|"
    r"\bESPEC[ÍI]FICOS\b|DE SERVIDOR DO|\bCARGO:|TIPO \d"
)
REF_FORA = re.compile(
    r"(c[óo]digo|comando|script|trecho|tabela|figura|texto|consulta|"
    r"instru[çc][ãa]o|programa|quest[ãa]o|enunciado|imagem|exemplo)"
    r"( sql| acima)? anterior|anteriormente (apresentad|mostrad|descrit|citad)|"
    r"(c[óo]digo|tabela|figura|comando|script) acima|\bacima\b.{0,20}(c[óo]digo|tabela)",
    re.I,
)
ANEXO_FIM = re.compile(
    r"(c[óo]digo|script|trecho|tabela|comando|programa|consulta|query|"
    r"algoritmo|figura|imagem|modelo|esquema|estrutura)[^.?!]{0,50}(a seguir|abaixo|seguinte)s?\s*[:.?]?",
    re.I,
)
_PAR = re.compile(r"(?<![\d/])(\d{1,3})\s*(?:[-–.:]\s*|\s+)([A-E#X*])(?=\s|$)")
_NAO_CARGO = re.compile(
    r"GABARITO|quest[õo]es com|negrito|demais permaneceram|CONCURSO P[ÚU]BLICO|"
    r"^\s*\d+\s*$|INSTITUTO CONSULPLAN|ORGANIZAÇÃO: INSTITUTO ACCESS|"
    r"BANCO DO ESTADO|EDITAL N[º°]|DIA \d{2}/\d{2}/\d{4}|\*?\s*Quest[ãa]o anulada|"
    r"UNIVERSIDADE FEDERAL|L[íi]ngua Portuguesa|Racioc[íi]nio L[óo]gico",
    re.I,
)
_W = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>')
_P = re.compile(r'<page width="([\d.]+)" height="([\d.]+)">(.*?)</page>', re.S)
STOP_WORDS = set("DE DA DO DAS DOS E EM A O AREA CARGO TIPO PROVA EMPREGO APOIO ESPECIALIZADO".split())

TOPICOS = {
    "1. Tecnologia da Informação e sistemas de informação": (
        r"sistemas? de informacao|data ?warehous|data ?mining|garimpagem|mineracao de dados|\bolap\b|\betl\b|"
        r"business intelligence|\bbi\b|visualizacao de dados|\berp\b|gestao integrada|sistemas? integrados? de gestao|"
        r"cadeia de suprimentos|supply chain|\bscm\b|\bcrm\b|gestao de dados|recursos de informacao|data ?mart|"
        r"sistemas? de apoio a decisao"
    ),
    "2. Gerenciamento de serviços de TI (ITIL, COBIT, monitoramento)": (
        r"\bitil\b|\bcobit\b|zabbix|\bcacti\b|nagios|gerenciamento de (servicos|incidentes?|problemas?|mudancas?|"
        r"configurac|liberac|nivel de servico|capacidade|disponibilidade|continuidade)|gestao de "
        r"(incidentes?|problemas?|mudancas?)|acordo de nivel|\bsla\b|central de servicos|service desk|\bcmdb\b|governanca de ti"
    ),
    "3. Bancos de dados": (
        r"banco[s]? de dados|\bsgbd\b|\bsql\b|mysql|postgres|modelo relacional|normalizac|forma normal|\b[123]fn\b|"
        r"chave (primaria|estrangeira|candidata)|entidade.relacionamento|\bddl\b|\bdml\b|\bselect\b.*\bfrom\b|"
        r"inner join|left join|group by|stored procedure|\btrigger\b|integridade referencial|\bacid\b|\bnosql\b|"
        r"mongodb|tupla|cardinalidade|oracle database"
    ),
    "4. Aplicações web (Java, Python, PHP, HTML, XML, JavaScript)": (
        r"\bjava\b|\bpython\b|\bphp\b|\bhtml5?\b|\bxml\b|javascript|\bjsp\b|\bservlet|\bcss3?\b|\bajax\b|\bdom\b|"
        r"aplicac(ao|oes) web|\bjson\b|\bxsd\b|\bdtd\b|\btag(s)? html|\bjvm\b|\bflask\b|\bdjango\b|\blaravel\b|"
        r"\bnode\.?js\b|\breact\b|\bangular\b"
    ),
    "5. Servidores web e redes de computadores": (
        r"\bapache\b|\bnginx\b|\btomcat\b|servidor(es)? web|\btcp\b|\budp\b|\bip(v[46])?\b|modelo osi|camada de "
        r"(rede|enlace|transporte|aplicacao|sessao|apresentacao)|roteador|roteamento|\bswitch(es)?\b|\bhubs?\b|"
        r"\bbridges?\b|\bgateway|repetidor|\bdns\b|\bdhcp\b|\bnat\b|\bldap\b|\bsamba\b|\bradius\b|\bvpn\b|\bvoip\b|"
        r"telefonia (sobre|ip)|\bsnmp\b|sniffer|wireshark|\bwi-?fi\b|802\.\d+|redes? sem fio|ethernet|mascara de (sub)?rede|"
        r"sub-?rede|\bcidr\b|\bospf\b|\bbgp\b|\brip\b|multicast|\bqos\b|\bproxy|topologia|\bhttps?\b|\bftp\b|\bsmtp\b|"
        r"\bpop3\b|\bimap\b|\barp\b|\bicmp\b|fibra optica|par trancado|peer.to.peer|\bp2p\b|streaming|\blan\b|\bwan\b|"
        r"\bvlan\b|\bwpa[23]?\b|\bwep\b|redes? de computadores|protocolos? de (rede|comunicacao)|controle de acesso ao meio|\bcsma"
    ),
    "6. Sistemas operacionais (Linux e Windows)": (
        r"\blinux\b|\bgnu\b|\bubuntu\b|\bdebian\b|red hat|\bshell\b|\bbash\b|\bkernel\b|escalonamento|deadlock|impasse|"
        r"memoria virtual|paginacao|\bext[34]\b|\bxfs\b|\bntfs\b|\bfat(32)?\b|sistemas? de arquivos|registro do windows|"
        r"\bregedit\b|\bchmod\b|\bchown\b|\bsudo\b|\bcron(tab)?\b|\bsystemd\b|windows server|active directory|"
        r"sistemas? operaciona|gerencia de (processos|memoria)|comunicacao entre processos|interprocessos|\bthreads?\b|"
        r"\bgrep\b|\bpowershell\b|\blogs? do sistema"
    ),
    "7. Arquitetura de computadores e virtualização": (
        r"arquitetura de computadores|organizacao de computadores|hierarquia de memoria|memoria cache|\bcache\b|"
        r"multiprocess|monoprocess|processador|\bcpu\b|\brisc\b|\bcisc\b|barramento|\bdma\b|entrada e saida|"
        r"portas? logicas?|logica digital|algebra booleana|tabela verdade|virtualizac|hypervisor|hipervisor|"
        r"\bvmware\b|\bkvm\b|hyper-v|virtualbox|\bxen\b|maquinas? virtua|\braid\b"
    ),
    "7. Segurança da informação, backup e certificação digital": (
        r"seguranca da informacao|criptograf|\baes\b|\brsa\b|\bdes\b|\bmd5\b|\bsha-?\d*\b|\bhash\b|certificad[oa] digital|"
        r"assinatura digital|\bicp\b|\bfirewall|\bids\b|\bips\b|\bdmz\b|antiv[ií]rus|antispam|\bmalware|\bvirus\b|"
        r"cavalo de troia|trojan|\bworm|ransomware|phishing|spoofing|spyware|keylogger|\bbotnet|negacao de servico|\bddos\b|"
        r"ataques? (de |por )?(negacao|dos\b)|sql injection|\bxss\b|\bbackup|copias? de seguranca|plano de contingencia|"
        r"vulnerabilidade|analise de riscos?|iso/?(iec)? ?2700\d|confidencialidade|engenharia social|autenticacao|ataque"
    ),
    "8. Computação em nuvem e DevOps": (
        r"computacao em nuvem|\bnuvem\b|\bcloud\b|\biaas\b|\bpaas\b|\bsaas\b|\bs3\b|block storage|conteiner|container|"
        r"\bdocker\b|kubernetes|\bk8s\b|\bci/cd\b|integracao continua|entrega continua|\bdevops\b|"
        r"infraestrutura como codigo|\biac\b|terraform|ansible|serverless|\baws\b|\bazure\b"
    ),
}

TOPICO_SLUGS = {
    "1. Tecnologia da Informação e sistemas de informação": "sistemas-de-informacao",
    "2. Gerenciamento de serviços de TI (ITIL, COBIT, monitoramento)": "gerenciamento-de-servicos-ti",
    "3. Bancos de dados": "banco-de-dados",
    "4. Aplicações web (Java, Python, PHP, HTML, XML, JavaScript)": "linguagens-programacao",
    "5. Servidores web e redes de computadores": "redes-de-computadores",
    "6. Sistemas operacionais (Linux e Windows)": "sistemas-operacionais",
    "7. Arquitetura de computadores e virtualização": "arquitetura-computadores",
    "7. Segurança da informação, backup e certificação digital": "seguranca-da-informacao",
    "8. Computação em nuvem e DevOps": "computacao-em-nuvem",
}

RX = {k: re.compile(v) for k, v in TOPICOS.items()}
FORA_TI = re.compile(
    r"\b(word|excel|powerpoint|libreoffice|writer|calc|impress|planilha|atalho|"
    r"outlook|navegador|google chrome|firefox|microsoft edge|microsoft 365|office)\b|"
    r"\bandroid\b|\bios\b|\bkotlin\b|\bswift\b|\buml\b|\bscrum\b|\bkanban\b|\bxp\b|pmbok|"
    r"casos? de uso|ponto[s]? de funcao|\bcmmi\b|mps\.?br|diagrama de (classes|sequencia|atividades)|"
    r"engenharia de requisitos|levantamento de requisitos|analise de sistemas?|ciclo de vida do software|"
    r"design patterns?|padr(ao|oes) de projeto"
)
FORA_LEI = re.compile(
    r"\blei (n|complementar|organica|estadual|municipal|federal|distrital|geral)|\blgpd\b|decreto|"
    r"constituicao|licitac|estatuto|comissao de etica|servidor(a|es)? public|regimento|improbidade|"
    r"processo administrativo|administracao publica"
)


def norm(t: str) -> str:
    """Tira acentos e coloca em maiúsculas."""
    t_norm = unicodedata.normalize("NFKD", (t or "").upper())
    return "".join(c for c in t_norm if not unicodedata.combining(c))


def norm_lower(t: str) -> str:
    """Tira acentos e coloca em minúsculas."""
    t_norm = unicodedata.normalize("NFKD", (t or "").lower())
    return "".join(c for c in t_norm if not unicodedata.combining(c))


def tokens(s: str) -> set[str]:
    """Conjunto de tokens significativos para matching de cargo/órgão."""
    return {w for w in re.findall(r"[A-Z0-9]{2,}", norm(s)) if w not in STOP_WORDS}


def limpo(s: str) -> str:
    """Higieniza caracteres de ligadura, lixo unicode e quebras."""
    s = unicodedata.normalize("NFKC", s or "").replace("fi ", "fi ")
    s = re.sub(r"(?<=\w)fi (?=[a-záéíóúçãõ])", "fi", s) if "\ufb01" in (s or "") else s
    s = LIXO.sub("", s)
    s = "".join(c for c in s if not (unicodedata.category(c) in ("So", "Co", "Cn", "Cf") and c not in "©®°"))
    s = re.sub(r"[⊙⊗●◦⊿∎■□▪▫\u0400-\u04FF]", "", s)
    s = re.sub(r"\s*-\s*\d{1,3}\s*-\s*$", "", s)
    return re.sub(r"\s+", " ", s).strip()


def limpo_preservando_linhas(s: str) -> str:
    """`limpo`, mas mantendo a quebra entre parágrafos."""
    return "\n".join(limpo(linha) for linha in s.split("\n") if linha.strip())


def incompleta(en: str) -> bool:
    """Verifica se o enunciado faz referência a anexo ou texto ausente."""
    if REF_FORA.search(en):
        return True
    m = None
    for m in ANEXO_FIM.finditer(en):
        pass
    return bool(m) and len(en) - m.end() < 25


def contaminada(en: str, alts: dict[str, str]) -> bool:
    """Detecta se há texto de cabeçalho/rodapé vazando no enunciado ou opções."""
    txt = " ".join(alts.values())
    if SUJO.search(txt) or SUJO.search(en):
        return True
    tam = sorted(len(v) for v in alts.values())
    return not tam or (tam[-1] > 240 and tam[-1] > 6 * max(tam[len(tam) // 2], 1))


def secao_padrao(titulo: str) -> str | None:
    """Categoriza o título em seção padronizada."""
    n = norm(titulo)
    if re.search(r"LINGUA PORTUGUESA|PORTUGUES\b", n):
        return "portugues"
    if re.search(r"RACIOCINIO|MATEMATICA", n):
        return "logica"
    if re.search(r"LEGISLACAO|DIREITO|ETICA|ATUALIDADES|REGIMENTO|LEI ORGANICA|CONHECIMENTOS GERAIS|ADMINISTRACAO PUBLICA|REALIDADE|GERAIS", n):
        return "legislacao"
    if re.search(r"NOCOES DE INFORMATICA|INFORMATICA BASICA|^\s*INFORMATICA\s*$", n):
        return "informatica_basica"
    if re.search(r"CONHECIMENTOS? ESPECIFICOS?|ESPECIFICOS? DO CARGO|CONHECIMENTOS DO CARGO", n):
        return "especifico"
    return None


def classificar_cristalina(enunciado: str, alternativas: dict[str, str]) -> tuple[str | None, int]:
    """Classifica questão de TI em um dos 8 tópicos de Cristalina."""
    alvo_en = norm_lower(re.sub(r"https?://\S+", " ", enunciado))
    alvo_alt = norm_lower(re.sub(r"https?://\S+", " ", " ".join(alternativas.values())))
    if FORA_LEI.search(alvo_en) or FORA_TI.search(alvo_en):
        return None, 0
    placar: dict[str, int] = {}
    for k, rx in RX.items():
        e = len(rx.findall(alvo_en))
        a = len(rx.findall(alvo_alt))
        if e or a:
            placar[k] = 2 * e + a
    placar = {k: v for k, v in placar.items() if v >= 2}
    if not placar:
        return None, 0
    melhor = max(placar, key=lambda k: placar[k])
    return melhor, placar[melhor]


def pdf_txt(path: Path | str, *flags: str) -> str:
    """Extrai texto do PDF via pdftotext."""
    cmd = ["pdftotext", *flags, str(path), "-"]
    return subprocess.run(cmd, capture_output=True, text=True, errors="replace").stdout


def pdf_image_counts(path: Path | str) -> dict[int, int]:
    """Conta imagens por página do PDF via pdfimages."""
    out = subprocess.run(["pdfimages", "-list", str(path)], capture_output=True, text=True, errors="replace").stdout
    c = Counter()
    for l in out.splitlines()[2:]:
        p = l.split()
        if p and p[0].isdigit():
            c[int(p[0])] += 1
    return dict(c)


def paginas_em_ordem(path: Path | str) -> list[list[str]]:
    """Extrai linhas ordenadas respeitando layout de 1 ou 2 colunas."""
    bbox = subprocess.run(["pdftotext", "-bbox", str(path), "-"], capture_output=True, text=True, errors="replace").stdout
    res: list[list[str]] = []
    for m in _P.finditer(bbox):
        larg, alt = float(m.group(1)), float(m.group(2))
        ws = [(float(a), float(b), float(c), float(d), _html.unescape(e)) for a, b, c, d, e in _W.findall(m.group(3))]
        miolo = [w for w in ws if alt * 0.08 < w[1] < alt * 0.92]
        n_linhas = len({round(w[1] / 4) for w in miolo}) or 1
        melhor_x, menos = larg / 2, 10**9
        for x in range(int(larg * 0.40), int(larg * 0.60)):
            c = sum(1 for w in miolo if w[0] < x < w[2])
            if c < menos:
                menos, melhor_x = c, x
        duas = menos <= max(2, n_linhas * 0.06)
        if duas:
            por_y: dict[int, list] = {}
            for w in miolo:
                por_y.setdefault(round(w[1] / 3), []).append(w)
            vaos = [min(d) - max(e) for ws_l in por_y.values() for e, d in [([w[2] for w in ws_l if (w[0] + w[2]) / 2 < melhor_x], [w[0] for w in ws_l if (w[0] + w[2]) / 2 >= melhor_x])] if e and d]
            vaos.sort()
            if vaos and vaos[len(vaos) // 2] < 9:
                duas = False
        colunas = [[w for w in ws if (w[0] + w[2]) / 2 < melhor_x], [w for w in ws if (w[0] + w[2]) / 2 >= melhor_x]] if duas else [ws]
        linhas: list[str] = []
        for col in colunas:
            grupos: dict[float, list] = {}
            for w in sorted(col, key=lambda w: (w[1], w[0])):
                k = next((k for k in grupos if abs(k - w[1]) < 3.5), None)
                grupos.setdefault(k if k is not None else w[1], []).append(w)
            for k in sorted(grupos):
                linhas.append(" ".join(w[4] for w in sorted(grupos[k], key=lambda w: w[0])))
        res.append(linhas)
    return res


def extrair_prova(path: Path | str) -> tuple[list[dict], str]:
    """Extrai questões estruturadas do PDF da prova."""
    txt = pdf_txt(path)
    paginas = paginas_em_ordem(path)
    linhas, paginas_de = [], []
    for np, pag in enumerate(paginas, 1):
        for l in pag:
            linhas.append(l)
            paginas_de.append(np)
    lista = pdf_image_counts(path)
    base = Counter(lista.values()).most_common(1)[0][0] if lista else 0
    img_extra = {p for p, n in lista.items() if n > base}
    freq = Counter(x.strip() for pag in paginas for x in set(pag))
    repetidas = {l for l, c in freq.items() if c >= max(3, len(paginas) * 0.3) and len(l) > 3}
    numerado = sum(1 for l in linhas if re.match(Q_RX.pattern, l)) >= 5

    qs: dict[int, dict] = {}
    atual, secao, secao_titulo, ultimo, contexto = None, None, None, 0, set()

    for i, l in enumerate(linhas):
        s = l.strip()
        if not s or s in repetidas:
            continue
        if re.search(r"PROVA (DISCURSIVA|DE ESTUDO DE CASOS|PR[ÁA]TICA)|ORIENTA[ÇC][ÕO]ES GERAIS|^RASCUNHO$", s) and len(qs) > 10:
            break
        tit = TITULO.match(l)
        if tit and secao_padrao(tit.group(1)) and not re.match(Q_RX.pattern, l):
            secao = secao_padrao(tit.group(1))
            secao_titulo = tit.group(1).strip()
            continue
        ctx = re.search(r"quest(?:ão|ões|oes)\s+(?:de\s+)?(\d{1,3})(?:[^.]{0,30}?(?:a|e|até)\s+(\d{1,3}))?", s, re.I)
        if ctx and re.search(r"respond|utilize|consider|texto|leia|para as|para a|observe|analise", s, re.I) and not re.match(r"\(?[A-E]\)", s):
            a, b = int(ctx.group(1)), int(ctx.group(2) or ctx.group(1))
            if a <= b <= a + 15:
                contexto.update(range(a, b + 1))
            atual = None
            continue
        m = re.match(Q_RX.pattern, l)
        n_nu = int(s) if (not numerado and re.fullmatch(r"\d{1,3}", s)) else None
        if m or (n_nu is not None and ultimo < n_nu <= ultimo + 3):
            n = int(m.group(1)) if m else n_nu
            if n is not None and n <= ultimo and len(qs) > 10:
                break
            if n is not None:
                ultimo = n
                atual = {"numero": n, "linhas": [m.group(2)] if (m and m.group(2)) else [], "pagina": paginas_de[i], "secao": secao, "secao_titulo": secao_titulo}
                qs[n] = atual
                continue
        if atual is not None and not RUIDO.match(l):
            atual["linhas"].append(s)

    saida: list[dict] = []
    for n, q in sorted(qs.items()):
        en, alts, cur = [], {}, None
        for bruta in q["linhas"]:
            partes = [bruta]
            if re.match(r"\(?A\)", bruta) or (cur and re.match(r"\(?[B-E]\)", bruta)):
                partes = [x.strip() for x in re.split(r"(?<=\s)(?=\(?[B-E]\)\s)", bruta) if x.strip()]
            for l_sub in partes:
                a = ALT_RX.match(l_sub)
                if a and a.group(1) == chr(ord("A") + len(alts)):
                    cur = a.group(1)
                    alts[cur] = a.group(2).strip()
                    continue
                if cur:
                    alts[cur] = (alts[cur] + " " + l_sub).strip()
                else:
                    en.append(l_sub)
        if len(alts) in (4, 5) and en:
            en_str = re.sub(r"(?<=[a-záéíóúçãõâê])-\s+(?=[a-záéíóúçãõâê])", "", " ".join(en))
            alts_clean = {k: re.sub(r"(?<=[a-záéíóúçãõâê])-\s+(?=[a-záéíóúçãõâê])", "", v) for k, v in alts.items()}
            imagem = bool(FIGURA.search(en_str)) or (q["pagina"] in img_extra and bool(PRECISA_ANEXO.search(en_str)))
            vazia = any(not v for v in alts_clean.values()) or max(len(v) for v in alts_clean.values()) > 900
            saida.append({
                "numero": n,
                "enunciado": en_str,
                "alternativas": alts_clean,
                "secao": q["secao"],
                "secao_titulo": q["secao_titulo"],
                "pagina": q["pagina"],
                "imagem": imagem or vazia,
                "depende_contexto": n in contexto,
            })
    return saida, txt


def extrair_gabaritos(path: Path | str) -> tuple[str, list[dict]]:
    """Extrai seções de gabarito (cargo, tipo, mapa de respostas)."""
    t = pdf_txt(path, "-layout")
    cab, secoes, buf, cur, em_tabela = [], [], [], None, False
    for l in t.replace("\f", "\n").split("\n"):
        if not l.strip():
            continue
        pares = _PAR.findall(l)
        if len(pares) >= 1 and re.fullmatch(r"(\s*\d{1,3}\s*(?:[-–.:]\s*|\s+)[A-E#X*0]?\s*)+", l):
            min_num = min(int(a) for a, _ in pares)
            if not em_tabela and (cur is None or min_num == 1):
                limpo_buf = [x for x in buf if not _NAO_CARGO.search(x) and not re.search(r"^\s*DE \d{2} DE", x, re.I)]
                idx = [i for i, x in enumerate(limpo_buf) if re.search(r"(CARGO|EMPREGO|FUN[ÇC][ÃA]O|[ÁA]REA DE CONHECIMENTO|EIXO TECNOL[ÓO]GICO)(/ESPECIALIDADE)?\s*:", x)]
                if idx:
                    limpo_buf = limpo_buf[idx[-1] :]
                else:
                    it = [i for i, x in enumerate(limpo_buf) if re.search(r"TIPO\s*0?\d|PROVA\s*0?\d", x)]
                    if it:
                        limpo_buf = limpo_buf[max(0, it[-1] - 1) :]
                titulo = " ".join(limpo_buf)
                m = re.search(r"(?:TIPO|PROVA)\s*0?(\d)", titulo)
                cargo = re.sub(r"(PROVA\s*[–-]?\s*)?TIPO\s*0?\d.*", "", titulo)
                cargo = re.sub(r"\s+", " ", re.sub(r"(CARGO|EMPREGO|FUN[ÇC][ÃA]O|[ÁA]REA DE CONHECIMENTO|EIXO TECNOL[ÓO]GICO)(/ESPECIALIDADE)?\s*:", "", cargo)).strip(" –-")
                if not cargo and cur:
                    cargo = cur["cargo"]
                cur = {"cargo": cargo, "tipo": int(m.group(1)) if m else 1, "respostas": {}}
                secoes.append(cur)
                buf = []
                em_tabela = True
            elif not em_tabela:
                em_tabela = True
                buf = []
            if cur is not None:
                for a, b in pares:
                    cur["respostas"].setdefault(int(a), b)
        else:
            if not secoes:
                cab.append(l)
            if em_tabela:
                em_tabela = False
                buf = []
            buf.append(l.strip())
    return " ".join(cab), [s for s in secoes if s["respostas"]]


def casar(prova_txt: str, slug: str, secoes: list[dict]) -> tuple[dict | None, float, int, str]:
    """Casa caderno de prova com a seção correspondente no gabarito."""
    rodape = re.findall(
        r"(?:CARGO|EMPREGO|FUN[ÇC][ÃA]O)[^:\n]{0,15}:\s*([^\n\x0c]{5,120}(?:\n[ \t]*[^\n\x0c]{5,80})?)|[ÁA]rea de Conhecimento:\s*(.{4,80})|Eixo Tecnol[óo]gico:\s*(.{4,80})",
        prova_txt[:6000] + prova_txt[-4000:],
    )
    alvo_txt = " ".join([next(x for x in r if x) for r in rodape][:1]).replace("\n", " ").strip()
    if not alvo_txt:
        m_capa = re.search(r"CADERNO DE PROVA[^\n]*\n+(?:(?:TIPO|PROVA)\s*0?\d[^\n]*\n+)?\s*([A-ZÇÃÕÁÉÍÓÚÂÊÔ /–-]{5,80})", prova_txt[:3000])
        alvo_txt = m_capa.group(1).strip() if m_capa else prova_txt[:400]
    alvo, slug_t = tokens(alvo_txt), tokens(slug.replace("-", " ").replace("_", " "))
    achados = (
        re.findall(r"TIPO\s*0?(\d)\s*[–-]", prova_txt)
        + re.findall(r"Tipo\s*0?(\d)\s*[–-]", prova_txt)
        + re.findall(r"CADERNO DE PROVA.*\b(?:TIPO|PROVA)\s*0?(\d)", prova_txt)
        + re.findall(r"-\s*(\d)\s*$", alvo_txt)
    )
    tipo = int(Counter(achados).most_common(1)[0][0]) if achados else 1
    melhor, nota, chave = None, 0.0, -1.0
    for s in secoes:
        if s["tipo"] != tipo:
            continue
        tk = tokens(s["cargo"])
        if not tk:
            continue
        cob = len(tk & (alvo | slug_t)) / len(tk)
        k = cob + 0.5 * len(tk & alvo) / max(1, len(alvo)) + (2 if len(alvo) >= 3 and alvo <= tk else 0)
        if k > chave:
            melhor, nota, chave = s, cob, k
    return melhor, nota, tipo, alvo_txt


def processar(pasta: Path | str, arquivo_prova: str = "prova.pdf") -> tuple[list[dict], dict[str, Any]]:
    """Processa pasta contendo prova.pdf e gabarito.pdf."""
    p = Path(pasta)
    slug = p.name if arquivo_prova == "prova.pdf" else f"{p.name}/{arquivo_prova}"
    prova_path = p / arquivo_prova
    if not prova_path.exists():
        return [], {"slug": slug, "status": "sem_prova"}
    qs, txt = extrair_prova(prova_path)
    info: dict[str, Any] = {"slug": slug, "n_extraidas": len(qs)}
    gab_path = p / "gabarito.pdf"
    if not gab_path.exists():
        gab_path = p / "gabarito_pos_recursos.pdf"
        if not gab_path.exists():
            gab_path = p / "gabarito_definitivo_retificado.pdf"
            if not gab_path.exists():
                info["status"] = "sem_gabarito"
                return qs, info
    cab, secs = extrair_gabaritos(gab_path)
    info["cab"] = re.sub(r"\s+", " ", cab)[:140]
    if not secs:
        info["status"] = "gabarito_sem_secoes"
        return qs, info
    s, nota, tipo, alvo = casar(txt, Path(arquivo_prova).stem if arquivo_prova != "prova.pdf" else p.name, secs)
    info.update(tipo=tipo, nota=round(nota, 2), cargo_prova=alvo[:80], cargo_gab=(s or {}).get("cargo", "")[:90])
    al, tk = tokens(alvo), (tokens(s["cargo"]) if s else set())
    if not s or not (nota >= 0.99 or (len(al) >= 3 and al <= tk) or (len(tk & al) >= 3 and len(tk & al) / len(tk) >= 0.7)):
        info["status"] = "gabarito_nao_casou"
        return qs, info
    GEN = set("CONCURSO PUBLICO PUBLICA GABARITO POS RECURSO RECURSOS MUNICIPAL MUNICIPIO PREFEITURA CAMARA EDITAL QUESTOES FORAM ANULADAS NEGRITO TIVERAM ALTERNATIVA RESPOSTA ALTERADA DEMAIS PERMANECERAM INALTERADAS COM PROVIMENTO CARGOS PARA SERVIDOR ESTADO ORGANIZACAO INSTITUTO ACCESS UNIVERSIDADE FEDERAL BANCO BANESTES UFAC UNIPAMPA".split())
    cap, ct = tokens(txt[:900]) - GEN, tokens(cab) - GEN
    if cap and ct and not (cap & ct):
        info["status"] = "orgao_diferente"
        return qs, info
    ok = sum(1 for q in qs if s["respostas"].get(q["numero"]) and s["respostas"].get(q["numero"]) in q["alternativas"])
    for q in qs:
        q["gabarito"] = s["respostas"].get(q["numero"])
    info["com_gabarito"] = ok
    info["status"] = "ok" if qs and ok / len(qs) >= 0.7 else "cobertura_baixa"
    return qs, info
