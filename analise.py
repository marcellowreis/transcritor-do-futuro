# -*- coding: utf-8 -*-
"""
Transcritor do Futuro? — análise do texto transcrito.
Recebe a lista de segmentos [{'ini': s, 'fim': s, 'txt': '...'}] e gera:
  - TXT em blocos com tempo (modelo TurboScribe), TXT linha a linha, legenda SRT
  - fatos citados (leis, artigos, anexos, percentuais, datas, anos) e termos técnicos
  - resumo por partes (linha do tempo) e quiz (primeiro dos fatos, depois "complete a frase")
  - prompt para resumo/quiz com IA
Não depende de bibliotecas externas.
"""
import math
import random
import re
import unicodedata
from collections import Counter

# ---------------------------------------------------------------- utilidades
def fmt(s):
    s = max(0, int(s)); h, m, ss = s // 3600, s % 3600 // 60, s % 60
    return (f"{h:02d}:" if h else "") + f"{m:02d}:{ss:02d}"

def fmt_curto(s):
    s = max(0, int(s)); h, m, ss = s // 3600, s % 3600 // 60, s % 60
    return f"{h}:{m:02d}:{ss:02d}" if h else f"{m}:{ss:02d}"

def fmt_srt(s):
    ms = int(round((s % 1) * 1000)); s = int(s)
    if ms == 1000: s, ms = s + 1, 0
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d},{ms:03d}"

def norm(w):
    w = unicodedata.normalize('NFD', str(w).lower())
    return ''.join(c for c in w if unicodedata.category(c) != 'Mn')

def seg_de_tempo(t):
    """'mm:ss' ou 'hh:mm:ss' -> segundos"""
    total = 0
    for p in str(t or '0').split(':'):
        try: total = total * 60 + float(p)
        except ValueError: total = total * 60
    return total

_STOP_TXT = (
 "a o e é de da do das dos em no na nos nas um uma uns umas que se por para pra pro com sem mas ou como mais menos muito muita muitos muitas "
 "ao aos à às este esta estes estas esse essa esses essas isso isto aquilo aquele aquela aqui ali lá ai aí já não sim também só ser estar ter "
 "haver eu tu ele ela nós vós eles elas você vocês me te se nos lhe lhes meu minha seu sua nosso nossa dele dela deles delas foi era são está "
 "estão tem têm vai vou vamos fazer faz feito tá né então assim gente porque pois quando onde qual quais quem tipo coisa coisas cara olha ok "
 "bom bem certo agora tudo todo toda todos todas outro outra outros outras mesmo mesma ainda depois antes sobre entre até cada pode podem posso "
 "poder tenho temos estou estamos seja sendo sido fica ficar vez vezes pessoal galera beleza aula vídeo exemplo forma questão parte caso dia "
 "hoje lado jeito dizer diz falar falando falei vemos ver vendo veja olhar tão quanto porém nesse nessa neste nesta desse dessa deste desta num "
 "numa pelo pela pelos pelas acho acaba acabar precisa preciso precisamos sei saber sabe bastante sempre nunca alguma algum alguns algumas nada "
 "nenhum nenhuma lembrando efetivamente basicamente realmente justamente exatamente simplesmente inclusive importante possa possam pode-se ter "
 "tinha teria seria será serão estava fazendo tendo indo vindo vem veio deu dar dá colocar coloca entendeu entenderam certinho ah eh hum uhum "
 "professor professora aulas vejam vejo identificar observar especificamente naturalmente principalmente trazendo trouxe momento situação ponto "
 "pontos aspecto aspectos disposição informação informações dentro olhem item itens tiver teve tenha")
STOP = {norm(w) for w in _STOP_TXT.split()}

RE_PALAVRA = re.compile(r"[A-Za-zÀ-ÿ0-9]+(?:-[A-Za-zÀ-ÿ]+)?")
def palavras_de(t): return RE_PALAVRA.findall(t)

def chave(w):
    n = norm(w)
    if len(n) >= 4 and n.endswith('s') and not n.endswith('ss'): n = n[:-1]
    return n

def valida(w):
    n = norm(w)
    if re.search(r'(.)\1{3,}', n) or n.isdigit(): return False
    if re.fullmatch(r'[A-ZÀ-Ý]{2,}', w): return n not in STOP
    return len(n) >= 4 and n not in STOP and chave(w) not in STOP

# ---------------------------------------------------------------- texto
def texto_corrido(segs): return re.sub(r'\s+', ' ', ' '.join(s['txt'] for s in segs)).strip()
def contar_palavras(segs): return len(texto_corrido(segs).split())

def estrutura_blocos(segs):
    """Blocos curtos, como no TurboScribe: ~20 s a 1 min, fechando numa pausa ou num fim de frase.
    Cada bloco é um parágrafo (o formato com 'pars' continua, para o Leitor)."""
    blocos, bl, ultimo_fim = [], None, 0
    for i, s in enumerate(segs):
        if bl is None:
            bl = {'ini': s['ini'], 'fim': s['fim'], 'pars': [[i]]}; ultimo_fim = s['fim']; continue
        pausa = s['ini'] - ultimo_fim
        dur = s['ini'] - bl['ini']
        ant = segs[i - 1]['txt'].strip()
        fim_frase = bool(re.search(r'(?<!\.)[.!?]$', ant))  # reticências ("item da...") não contam como fim de frase
        if (fim_frase and pausa > 1.0 and dur >= 20) or (fim_frase and dur >= 45) or (pausa > 3 and dur >= 20) or dur >= 90 or pausa > 6:
            blocos.append(bl); bl = {'ini': s['ini'], 'fim': s['fim'], 'pars': [[i]]}
        else:
            bl['pars'][0].append(i); bl['fim'] = s['fim']
        ultimo_fim = s['fim']
    if bl is not None:
        if blocos and bl['fim'] - bl['ini'] < 10:  # sobra curtinha no fim: junta com o bloco anterior
            blocos[-1]['pars'][0].extend(bl['pars'][0]); blocos[-1]['fim'] = bl['fim']
        else:
            blocos.append(bl)
    return blocos

def texto_blocos(segs):
    if not segs: return ''
    partes = ['(Transcrito pelo Transcritor do Futuro?)', '']
    for b in estrutura_blocos(segs):
        partes.append(f"({fmt_curto(b['ini'])} - {fmt_curto(b['fim'])})")
        partes.append('\n\n'.join(re.sub(r'\s+', ' ', ' '.join(segs[i]['txt'] for i in p)).strip() for p in b['pars']))
        partes.append('')
    return '\n'.join(partes).rstrip() + '\n'

def texto_linhas(segs): return '\n'.join(f"[{fmt(s['ini'])}] {s['txt']}" for s in segs) + '\n'

def texto_srt(segs):
    out = []
    for i, s in enumerate(segs, 1):
        out.append(f"{i}\n{fmt_srt(s['ini'])} --> {fmt_srt(s['fim'])}\n{s['txt']}\n")
    return '\n'.join(out)

def frases_com_tempo(segs):
    frases, atual = [], None
    for s in segs:
        if atual is None: atual = {'ini': s['ini'], 'txt': ''}
        atual['txt'] += (' ' if atual['txt'] else '') + s['txt']
        if re.search(r'[.!?…]$', s['txt'].strip()) or len(atual['txt']) > 260:
            frases.append(atual); atual = None
    if atual: frases.append(atual)
    for f in frases: f['txt'] = re.sub(r'\s+', ' ', f['txt']).strip()
    return frases

# ---------------------------------------------------------------- fatos citados
NUM_PAL = {'um':1,'uma':1,'primeiro':1,'dois':2,'duas':2,'segundo':2,'tres':3,'terceiro':3,'quatro':4,'quarto':4,'cinco':5,'quinto':5,
           'seis':6,'sexto':6,'sete':7,'setimo':7,'oito':8,'oitavo':8,'nove':9,'nono':9,'dez':10,'decimo':10,'onze':11,'doze':12,
           'treze':13,'catorze':14,'quatorze':14,'quinze':15}
DEZ_PAL = {'dez':10,'vinte':20,'trinta':30,'quarenta':40,'cinquenta':50,'sessenta':60,'setenta':70,'oitenta':80,'noventa':90,'cem':100}
MESES = ['janeiro','fevereiro','marco','abril','maio','junho','julho','agosto','setembro','outubro','novembro','dezembro']
TIPOS = {'lei': 'Lei', 'artigo': 'Artigo', 'anexo': 'Anexo', 'pct': 'Percentual', 'data': 'Data', 'ano': 'Ano'}
TERMOS = [('IBS', r'\bIBS\b', 0), ('CBS', r'\bCBS\b', 0), ('ISS', r'\bISS(QN)?\b', 0), ('ICMS', r'\bICMS\b', 0), ('IPI', r'\bIPI\b', 0),
          ('PIS/COFINS', r'\bPIS\b|\bCOFINS\b|pis\s*cofins', re.I), ('IS (Imposto Seletivo)', r'imposto seletivo', re.I),
          ('NCM', r'\bNCMs?\b', 0), ('NBS', r'\bNBSs?\b', 0), ('CST', r'\bCSTs?\b', 0), ('cClassTrib', r'c\s*class\s*trib', re.I),
          ('CFOP', r'\bCFOPs?\b', 0), ('NF-e', r'\bNF-?e\b|nota fiscal eletr', re.I), ('NFS-e', r'\bNFS-?e\b', re.I), ('CT-e', r'\bCT-?e\b', 0),
          ('SPED', r'\bSPED\b', 0), ('EFD', r'\bEFD\b', 0), ('XML', r'\bXML\b', 0), ('CNPJ', r'\bCNPJ\b', 0), ('CNAE', r'\bCNAE\b', 0),
          ('Simples Nacional', r'simples nacional', re.I), ('Split payment', r'split payment', re.I), ('Crédito', r'\bcr[eé]ditos?\b', re.I),
          ('Reforma Tributária', r'reforma tribut[aá]ria', re.I)]
TERMOS = [(n, re.compile(p, f)) for n, p, f in TERMOS]
SIGLAS_IGNORAR = {'OK', 'EU', 'TV', 'UM', 'DO', 'DA', 'DE', 'EM', 'NO', 'NA', 'OU', 'AI', 'EUA'}

def romano(n):
    r = ''
    for a, s in [(10, 'X'), (9, 'IX'), (5, 'V'), (4, 'IV'), (1, 'I')]:
        while n >= a: r += s; n -= a
    return r

def de_romano(s):
    m = {'I': 1, 'V': 5, 'X': 10, 'L': 50}; t = 0
    for i, c in enumerate(s):
        a, b = m[c], m.get(s[i + 1], 0) if i + 1 < len(s) else 0
        t += -a if a < b else a
    return t

RE_LC = re.compile(r'\b(?:lei complementar|LC)\s*(?:n[ºo°.]*\s*|n[úu]mero\s+)?(\d{2,3})(?:\s*(?:/|,?\s*de)\s*((?:19|20)\d{2}))?', re.I)
RE_EC = re.compile(r'\bemenda constitucional\s*(?:n[ºo°.]*\s*|n[úu]mero\s+)?(\d{2,3})', re.I)
RE_LEI = re.compile(r'\blei\s+(?:n[ºo°.]*\s*|n[úu]mero\s+)?(\d{1,2}\.\d{3}|\d{4,5})(?:\s*(?:/|,?\s*de)\s*((?:19|20)\d{2}))?', re.I)
RE_DATA = re.compile(r'\b(\d{1,2})º?\s+de\s+([A-Za-zçÇ]+)\s+de\s+((?:19|20)\d{2})')
RE_ART = re.compile(r'\b(?:[Aa]rtigo|ARTIGO|[Aa]rt\.)\s*(\d{1,4}|[A-Za-zéÉ]+)(?:\s*[º°])?(?:\s*-?\s*([A-H])(?![A-Za-zÀ-ÿ]))?')
RE_ANEXO = re.compile(r'\b[Aa]nexo\s+(\d{1,2}(?!\d|[.,]\d)|[IVXL]{1,5}(?![A-Za-zÀ-ÿ])|[A-Za-zúÚ]+)')
RE_PCT = re.compile(r'(\d{1,3}(?:[.,]\d{1,2})?)\s*(?:%|por\s*cento)', re.I)
RE_PCT_PAL = re.compile(r'\b(dez|vinte|trinta|quarenta|cinquenta|sessenta|setenta|oitenta|noventa|cem)\s+por\s*cento', re.I)
RE_ANO = re.compile(r'(?<!\d[ .\-/])(?<![\d.\-/])\b(20[0-5]\d)\b(?![.\-/]?\d)')
CONTEXTO_ANO = re.compile(r'(?:\b(?:em|at[ée]|desde|partir de|ano de|ano|anos|in[íi]cio de|final de|fim de|meados de|entre|e|vigor em|vig[êe]ncia em)|\d+[ºo°]?\s+de)\s*$', re.I)
TEM_FATO = re.compile(r'lei complementar|\bLC\s*\d|artigo\s*\d|\bart\.\s*\d|anexo\s+\S|\d\s*(%|por\s*cento)|\b(19|20)\d{2}\b', re.I)

def _antes(txt, idx):
    ws = txt[max(0, idx - 60):idx].strip().split()[-3:]
    return ' '.join(ws).lstrip(',.;:')

def extrair_fatos(segs):
    frases = frases_com_tempo(segs)
    mapa = {}
    def add(tipo, ch, rotulo, valor, f, literal, contexto=''):
        k = (tipo, ch); x = mapa.get(k)
        if not x:
            x = mapa[k] = {'tipo': tipo, 'chave': ch, 'rotulo': rotulo, 'valor': valor, 'vezes': 0, 'tempos': [], 'ocorr': [], 'contexto': ''}
        x['vezes'] += 1; x['tempos'].append(f['ini']); x['ocorr'].append({'frase': f, 'literal': literal})
        if not x['contexto'] and contexto: x['contexto'] = contexto
        return x
    for f in frases:
        txt = f['txt']; t = txt; lei_da_frase = [None]
        def branco(m): return ' ' * len(m.group(0))
        def f_lc(m):
            x = add('lei', 'LC' + m.group(1), 'LC ' + m.group(1), int(m.group(1)), f, m.group(0))
            if m.group(2): x['ano'] = m.group(2)
            lei_da_frase[0] = lei_da_frase[0] or x
            return branco(m)
        t = RE_LC.sub(f_lc, t)
        t = RE_EC.sub(lambda m: (add('lei', 'EC' + m.group(1), 'EC ' + m.group(1), int(m.group(1)), f, m.group(0)), branco(m))[1], t)
        def f_lei(m):
            n = m.group(1).replace('.', '')
            x = add('lei', 'L' + n, 'Lei ' + m.group(1), int(n), f, m.group(0))
            if m.group(2): x['ano'] = m.group(2)
            return branco(m)
        t = RE_LEI.sub(f_lei, t)
        def f_data(m):
            mes = norm(m.group(2))
            if mes not in MESES: return m.group(0)
            r = f"{int(m.group(1)):02d}/{MESES.index(mes) + 1:02d}/{m.group(3)}"
            add('data', r, r, m.group(3), f, m.group(0), _antes(txt, txt.find(m.group(0))))
            return branco(m)
        t = RE_DATA.sub(f_data, t)
        for m in RE_ART.finditer(txt):
            n, letra = m.group(1), m.group(2)
            num = int(n) if n.isdigit() else NUM_PAL.get(norm(n))
            if not num: continue
            r = f"Art. {num}" + (f"-{letra}" if letra else '')
            x = add('artigo', r, r, num, f, m.group(0))
            if lei_da_frase[0] and not x.get('lei'): x['lei'] = lei_da_frase[0]['rotulo']
        for m in RE_ANEXO.finditer(txt):
            n = m.group(1)
            if n.isdigit(): num = int(n)
            elif re.fullmatch(r'[IVXL]+', n): num = de_romano(n)
            elif norm(n) == 'unico': num = 0
            else: num = NUM_PAL.get(norm(n))
            if num is None or num > 30: continue
            r = 'Anexo Único' if num == 0 else 'Anexo ' + romano(num)
            add('anexo', r, r, num, f, m.group(0))
        for m in RE_PCT.finditer(t):
            val = float(m.group(1).replace(',', '.'))
            if not (0 < val <= 100): continue
            r = (f"{val:g}").replace('.', ',') + '%'
            add('pct', r, r, val, f, m.group(0), _antes(txt, txt.find(m.group(0))))
        for m in RE_PCT_PAL.finditer(t):
            val = DEZ_PAL[norm(m.group(1))]; r = f"{val}%"
            add('pct', r, r, val, f, m.group(0), _antes(txt, txt.find(m.group(0))))
        for m in RE_ANO.finditer(t):
            # só conta como ano quando vem num jeito de falar de data/prazo ("em 2027", "até 2033", "nº 6 de 2026"),
            # para não virar fato um "aula de 2006" que na verdade era "aula de número 6"
            if not CONTEXTO_ANO.search(t[max(0, m.start() - 30):m.start()]):
                continue
            add('ano', m.group(1), m.group(1), int(m.group(1)), f, m.group(0), _antes(txt, m.start()))
    for x in mapa.values():
        if x.get('ano'): x['rotulo'] += '/' + x['ano']
        if x['tipo'] == 'artigo' and x.get('lei') and not x['contexto']: x['contexto'] = 'da ' + x['lei']
    lista = sorted(mapa.values(), key=lambda x: (-x['vezes'], x['tempos'][0]))
    # termos técnicos e siglas
    termos = {}
    for s in segs:
        for nome, rx in TERMOS:
            if rx.search(s['txt']):
                x = termos.setdefault(nome, {'nome': nome, 'vezes': 0, 'ini': s['ini']}); x['vezes'] += 1
        for sg in re.findall(r'\b[A-Z]{3,6}\b', s['txt']):
            if sg in SIGLAS_IGNORAR or any(rx.search(sg) for _, rx in TERMOS) or re.search(r'CBS|IBS|ICMS|ISS|IPI|PIS', sg): continue
            x = termos.setdefault(sg, {'nome': sg, 'vezes': 0, 'ini': s['ini'], 'sigla': True}); x['vezes'] += 1
    lista_termos = sorted([x for x in termos.values() if not x.get('sigla') or x['vezes'] >= 3], key=lambda x: -x['vezes'])[:12]
    return {'lista': lista, 'termos': lista_termos}

# ---------------------------------------------------------------- resumo por partes
def _contagem(textos):
    tf, forma = Counter(), {}
    for t in textos:
        for w in palavras_de(t):
            if not valida(w): continue
            n = chave(w); tf[n] += 1
            fw = re.sub(r's$', '', w) if re.fullmatch(r'[A-ZÀ-Ý]{2,}s?', w) else w.lower()
            forma.setdefault(n, Counter())[fw] += 1
    return tf, forma

def _melhor_forma(forma, n):
    c = forma.get(n)
    return c.most_common(1)[0][0] if c else n

def _pontuar(f, peso):
    ws = palavras_de(f['txt']); n = len(ws)
    if n < 10 or re.search(r'(.)\1{4,}', f['txt']): return -1
    sc = sum(peso(chave(w)) for w in ws if valida(w))
    sc = sc / n ** 0.6
    if n > 60: sc *= 0.5
    if re.match(r'[A-ZÀ-Ý]', f['txt']): sc *= 1.15
    if re.search(r'(\.\.\.|…)$', f['txt']): sc *= 0.6
    if TEM_FATO.search(f['txt']): sc *= 1.5
    return sc

def resumir(segs, K, duracao=None):
    frases = frases_com_tempo(segs)
    gtf, gforma = _contagem(f['txt'] for f in frases)
    dur = duracao or (segs[-1]['fim'] if segs else 1) or 1
    partes = [{'ini': dur * i / K, 'fim': dur * (i + 1) / K, 'frases': []} for i in range(K)]
    for f in frases: partes[min(K - 1, int(f['ini'] / dur * K))]['frases'].append(f)
    conts = [_contagem(f['txt'] for f in p['frases'])[0] for p in partes]
    df = Counter(n for c in conts for n in c)
    usados = set()
    for p, tf in zip(partes, conts):
        peso = lambda n, tf=tf: tf.get(n, 0) * math.log(1 + K / (df.get(n) or 1)) + 0.15 * gtf.get(n, 0)
        chaves = sorted(tf, key=lambda n: -peso(n))
        tit = [n for n in chaves if n not in usados][:3]; usados.update(tit)
        p['titulo'] = ' · '.join(_melhor_forma(gforma, n)[:1].upper() + _melhor_forma(gforma, n)[1:] for n in (tit or chaves[:3])) or 'Trecho'
        melhor, ms = None, -1
        for f in p['frases']:
            sc = _pontuar(f, peso)
            if sc > ms: ms, melhor = sc, f
        p['resumo'] = melhor['txt'] if melhor else (p['frases'][0]['txt'] if p['frases'] else '')
        p['t_resumo'] = melhor['ini'] if melhor else p['ini']
        del p['frases']
    palavras_chave = [_melhor_forma(gforma, n) for n, _ in gtf.most_common(8)]
    return {'ia': False, 'partes': partes, 'palavras_chave': palavras_chave}

# ---------------------------------------------------------------- quiz
def _rotulo_quiz(x): return re.sub(r'/\d{4}$', '', x['rotulo']) if x['tipo'] == 'lei' else x['rotulo']

def _distratores(x, fatos, rnd):
    mesmos = list(dict.fromkeys(_rotulo_quiz(o) for o in fatos['lista'] if o['tipo'] == x['tipo'] and o['chave'] != x['chave']))
    rnd.shuffle(mesmos)
    out, certa = [], _rotulo_quiz(x)
    def pega(arr):
        for v in arr:
            if len(out) < 3 and v not in out and v != certa: out.append(v)
    pega(mesmos)
    v = x['valor']
    if x['tipo'] == 'pct':
        cand = sorted([n for n in (5, 10, 20, 25, 30, 40, 50, 60, 70, 80, 90, 100) if n != v], key=lambda n: abs(n - v))[:5]
        pega([f"{n}%" for n in cand])
    elif x['tipo'] == 'artigo':
        d = [v + (k if rnd.random() < .5 else -k) for k in (1, 2, 3, 4, 5, 7, 9, 11)]; rnd.shuffle(d)
        pega([f"Art. {n}" for n in d if n > 0])
    elif x['tipo'] == 'anexo':
        d = [n for n in range(1, 11) if n != v and abs(n - v) <= 4]; rnd.shuffle(d)
        pega(['Anexo ' + romano(n) for n in d])
    elif x['tipo'] == 'lei':
        pref = 'EC ' if x['chave'].startswith('EC') else 'LC '
        d = [n for n in (87, 116, 123, 155, 214, 227) if n != v]; rnd.shuffle(d)
        pega([pref + str(n) for n in d])
    elif x['tipo'] == 'ano':
        d = [1, 2, 3, -1, -2]; rnd.shuffle(d); pega([str(v + k) for k in d])
    elif x['tipo'] == 'data':
        dd, mm, aa = x['rotulo'].split('/')
        pega([f"{dd}/{mm}/{int(aa) + 1}", f"{dd}/{mm}/{int(aa) - 1}", f"01/01/{aa}", f"30/06/{aa}"])
    return out

def _cortar(txt, n=260):
    return txt if len(txt) <= n else re.sub(r'\s\S*$', '', txt[:n - 3]) + '…'

def _quiz_fatos(N, fatos, usadas, rnd):
    perguntas, usados_fato = [], set()
    filas = {}
    for x in fatos['lista']: filas.setdefault(x['tipo'], []).append(x)
    ordem = [t for t in ('pct', 'artigo', 'anexo', 'lei', 'data', 'ano') if t in filas]
    rodada = 0
    while len(perguntas) < N and any(filas[t] for t in ordem):
        tp = ordem[rodada % len(ordem)]; rodada += 1
        if not filas[tp]: continue
        x = filas[tp].pop(0)
        oc = next((o for o in x['ocorr'] if len(palavras_de(' '.join(o['frase']['txt'].split(o['literal'])))) >= 10 and o['frase']['ini'] not in usadas), None)
        if not oc: continue
        certa = _rotulo_quiz(x); opc = _distratores(x, fatos, rnd)
        if len(opc) < 3: continue
        txt = _cortar(oc['frase']['txt'])
        lacuna = txt.replace(oc['literal'], '_____')
        if '_____' not in lacuna: continue
        usados_fato.add((x['tipo'], x['chave'])); usadas.add(oc['frase']['ini'])
        opcoes = [certa] + opc; rnd.shuffle(opcoes)
        ini = oc['frase']['ini']
        perguntas.append({'ini': ini, 'pergunta': f"Complete conforme a aula ({fmt(ini)}): “{lacuna}”", 'opcoes': opcoes,
                          'correta': opcoes.index(certa), 'explicacao': f"Aos {fmt(ini)}: “{txt}”"})
    return perguntas

def _quiz_palavras(N, segs, usadas, rnd, duracao):
    if N <= 0: return []
    frases = frases_com_tempo(segs)
    gtf, gforma = _contagem(f['txt'] for f in frases)
    termos = [n for n, c in gtf.most_common() if c >= 2]
    peso = lambda n: gtf.get(n, 0)
    cands = [(f, _pontuar(f, peso)) for f in frases]
    cands = [(f, sc) for f, sc in cands if sc > 0 and f['ini'] not in usadas]
    dur = duracao or 1
    fatias = [[] for _ in range(N)]
    for f, sc in cands: fatias[min(N - 1, int(f['ini'] / dur * N))].append((f, sc))
    usados, perguntas = set(), []
    def tentar(lista):
        for f, _ in sorted(lista, key=lambda c: -c[1]):
            if f['ini'] in usadas: continue
            todas = palavras_de(f['txt'])
            if len(todas) < 12: continue
            ks = [chave(w) for w in todas]
            ws = [w for w in todas if valida(w) and chave(w) in termos and chave(w) not in usados and ks.count(chave(w)) == 1]
            if not ws: continue
            alvo = max(ws, key=lambda w: peso(chave(w))); k = chave(alvo)
            distr = [t for t in termos if t != k and t not in ks][:12]
            if len(distr) < 3: continue
            txt = _cortar(f['txt'], 240)
            lacuna, n = re.subn(r'(^|[^A-Za-zÀ-ÿ])' + re.escape(alvo) + r'(?![A-Za-zÀ-ÿ])', r'\1_____', txt, count=1)
            if not n: continue
            usados.add(k); usadas.add(f['ini'])
            certa = _melhor_forma(gforma, k)
            opcoes = [certa] + [_melhor_forma(gforma, t) for t in rnd.sample(distr, 3)]; rnd.shuffle(opcoes)
            perguntas.append({'ini': f['ini'], 'pergunta': f"Complete o trecho ({fmt(f['ini'])}): “{lacuna}”", 'opcoes': opcoes,
                              'correta': opcoes.index(certa), 'explicacao': f"Aos {fmt(f['ini'])}: “{txt}”"})
            return True
        return False
    for l in fatias:
        if len(perguntas) < N: tentar(l)
    extra = 0
    while len(perguntas) < N and extra < N and tentar(cands): extra += 1
    return perguntas[:N]

def gerar_quiz(segs, fatos, N, duracao=None, semente=None):
    rnd = random.Random(semente)
    usadas = set()
    qf = _quiz_fatos(N, fatos, usadas, rnd)
    qp = _quiz_palavras(N - len(qf), segs, usadas, rnd, duracao or (segs[-1]['fim'] if segs else 1))
    return sorted(qf + qp, key=lambda q: q['ini'])

def texto_quiz(quiz):
    if not quiz: return 'Não deu para montar perguntas automáticas com este áudio.\n'
    linhas = []
    for i, q in enumerate(quiz, 1):
        linhas.append(f"{i}. {q['pergunta']}")
        linhas += [f"   {'ABCD'[k]}) {o}" for k, o in enumerate(q['opcoes'])]
        linhas.append('')
    linhas.append('GABARITO')
    linhas += [f"{i}. {'ABCD'[q['correta']]} — {q.get('explicacao', '')}" for i, q in enumerate(quiz, 1)]
    return '\n'.join(linhas) + '\n'

def texto_resumo(nome, resumo, fatos):
    t = [f"RESUMO — {nome}", "(Transcritor do Futuro?)", ""]
    if resumo.get('texto'): t += [resumo['texto'], ""]
    if fatos['lista']:
        t.append('FATOS CITADOS')
        for x in fatos['lista'][:25]:
            ctx = f" ({x['contexto']}…)" if x['contexto'] else ''
            t.append(f"- {x['rotulo']}{ctx} — {', '.join(fmt(s) for s in x['tempos'][:5])}")
        t.append('')
    if fatos['termos']:
        t += ['TERMOS E ASSUNTOS', ' · '.join(f"{x['nome']} ({x['vezes']}x)" for x in fatos['termos']), '']
    t.append('LINHA DO TEMPO')
    for i, p in enumerate(resumo['partes'], 1):
        t.append(f"{i}. ({fmt_curto(p['ini'])} - {fmt_curto(p['fim'])}) {p['titulo']}")
        t.append(f"   {p['resumo']}")
    return '\n'.join(t) + '\n'

# ---------------------------------------------------------------- prompt para IA
def montar_prompt(segs, duracao, K, N, quer_resumo=True, quer_quiz=True):
    campos = []
    if quer_resumo:
        campos.append('"resumo":"um parágrafo de 3 a 5 frases","partes":[{"inicio":"mm:ss","fim":"mm:ss","titulo":"até 5 palavras","resumo":"até 28 palavras"}]')
    if quer_quiz:
        campos.append('"quiz":[{"pergunta":"...","opcoes":["A","B","C","D"],"correta":0,"explicacao":"uma frase","minuto":"mm:ss"}]')
    p = (f"Você vai receber a transcrição automática de um áudio de {fmt(duracao)} (pode ter erros de reconhecimento: corrija pelo contexto).\n"
         "Responda em português, de forma simples, para quem é e para quem não é da área:\n\n"
         "A) RESUMO: até 5 parágrafos curtos.\nB) TÓPICOS: os assuntos em ordem, com o minuto aproximado.\n"
         "C) No final, um bloco JSON válido (sem comentários) neste formato:\n{" + ','.join(campos) + "}\n")
    if quer_resumo: p += f"- Use exatamente {K} partes, cobrindo o áudio inteiro em ordem.\n"
    if quer_quiz:
        p += (f"- Faça exatamente {N} perguntas de múltipla escolha com 4 opções; \"correta\" é o índice (0 a 3) da opção certa. "
              "Varie a posição da resposta certa. Em \"minuto\", o momento do áudio de onde saiu a pergunta.\n")
    return p + "\nTRANSCRIÇÃO COM TEMPO:\n" + '\n'.join(f"[{fmt(s['ini'])}] {s['txt']}" for s in segs) + '\n'

# ---------------------------------------------------------------- pacote completo para o leitor
def analisar(segs, duracao, K=4, N=5, quer_resumo=True, quer_quiz=True):
    fatos = extrair_fatos(segs)
    resumo = resumir(segs, K, duracao) if quer_resumo else None
    quiz = gerar_quiz(segs, fatos, N, duracao) if quer_quiz else None
    return {'fatos': fatos, 'resumo': resumo, 'quiz': quiz}

def fatos_para_json(fatos):
    """remove as referências às frases (o leitor só precisa de rótulo, contexto, tempos)."""
    return {'lista': [{k: v for k, v in x.items() if k != 'ocorr'} for x in fatos['lista']], 'termos': fatos['termos']}

# ---------------------------------------------------------------- divisão em frases
def dividir_segmentos(segs, max_chars=170):
    """quebra trechos longos do detector de fala em frases, com o tempo proporcional ao tamanho do texto."""
    out = []
    for s in segs:
        txt = s['txt'].strip()
        if len(txt) <= max_chars:
            out.append(dict(s)); continue
        frases = [f for f in re.split(r'(?<=[.!?…])\s+', txt) if f]
        pedacos = []
        for f in frases:
            while len(f) > max_chars:  # frase enorme sem ponto: quebra em vírgula ou espaço
                corte = max(f.rfind(', ', 0, max_chars), f.rfind(' ', 0, max_chars))
                corte = corte if corte > 40 else max_chars
                pedacos.append(f[:corte + 1].strip()); f = f[corte + 1:].strip()
            if f: pedacos.append(f)
        total = sum(len(p) for p in pedacos) or 1
        dur = s['fim'] - s['ini']; acc = 0
        for p in pedacos:
            ini = s['ini'] + dur * acc / total; acc += len(p)
            out.append({'ini': round(ini, 2), 'fim': round(s['ini'] + dur * acc / total, 2), 'txt': p})
    return out
