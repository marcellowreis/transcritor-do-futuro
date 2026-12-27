# -*- coding: utf-8 -*-
"""
Transcritor do Futuro? — dicionário de correções.
O Whisper erra siglas e termos técnicos sempre do mesmo jeito (ex.: "CBS e BS" no lugar de "CBS e IBS").
O arquivo "correcoes.txt", na pasta do robô, guarda as trocas: uma por linha, no formato  errado => certo
As trocas são aplicadas na hora de gerar as saídas; a transcrição guardada continua original.
Por isso, depois de editar o arquivo, basta transcrever de novo com "Reaproveitar transcrição já feita".
"""
import re
from pathlib import Path

PASTA_APP = Path(__file__).resolve().parent
ARQ = PASTA_APP / 'correcoes.txt'

PADRAO = """# Dicionário de correções do Transcritor do Futuro?
#
# Uma troca por linha:   errado => certo
# - vale a palavra inteira (não troca pedaço de palavra) e não liga para maiúscula/minúscula
# - a ordem importa: as trocas são feitas de cima para baixo
# - linhas começando com # são comentários
# Depois de editar, salve e transcreva de novo com "Reaproveitar transcrição já feita" marcado.

# --- Reforma Tributária (IBS e CBS)
BS e BS => IBS e CBS
CBS e CBS => CBS e IBS
CBS e BES => CBS e IBS
CBS/BS => CBS/IBS
BS => IBS
BES => IBS
C-Class Trib => cClassTrib
C Class Trib => cClassTrib
CClass Trib => cClassTrib
cClass Trib => cClassTrib
CEClass Trib => cClassTrib
Sexta básica => Cesta básica
Sesta básica => Cesta básica
Sesta Basca => Cesta básica
Sesta base => Cesta básica
alíquitas => alíquotas
alíquita => alíquota
lei do complementar => Lei Complementar

# --- tributos de hoje
fisicofins => PIS/Cofins
físico fins => PIS/Cofins
PIS Cofins => PIS/Cofins
CMS => ICMS

# --- cadastro e sistemas
MCM => NCM
MCMs => NCMs
NCN => NCM
NCNs => NCMs
LCM => NCM
N semes => NCMs
RP => ERP
RPs => ERPs

# --- órgãos e documentos
Anbisa => Anvisa
na visa => na Anvisa
SEBAS => CEBAS
Nexo => Anexo
Lexus 5 => Anexo 5

# --- português
sectoriais => setoriais
sectorial => setorial
ítems => itens
"""

_cache = {'mtime': None, 'regras': []}


def garantir_arquivo():
    if not ARQ.exists():
        try:
            ARQ.write_text(PADRAO, encoding='utf-8')
        except OSError:
            pass
    return ARQ


def _compilar(errado):
    partes = [re.escape(p) for p in errado.split()]
    corpo = r'\s+'.join(partes)
    return re.compile(r'(?<![\w/])' + corpo + r'(?![\w/])', re.I)


def ler_regras(texto=None):
    if texto is None:
        garantir_arquivo()
        try:
            mt = ARQ.stat().st_mtime
            if _cache['mtime'] == mt:
                return _cache['regras']
            texto = ARQ.read_text(encoding='utf-8-sig')
        except OSError:
            texto, mt = PADRAO, None
    else:
        mt = None
    regras = []
    for linha in texto.splitlines():
        linha = linha.strip()
        if not linha or linha.startswith('#') or '=>' not in linha:
            continue
        errado, certo = [x.strip() for x in linha.split('=>', 1)]
        if errado:
            regras.append((_compilar(errado), certo))
    if mt is not None:
        _cache.update(mtime=mt, regras=regras)
    return regras


# repetição em sequência: "Tá? Tá? Tá? Tá?" -> "Tá?"  /  "olha só, olha só, olha só" -> "olha só,"
_REPET = re.compile(r'(?<!\w)((?:[\w\-]+[?!.,]?)(?:\s+[\w\-]+[?!.,]?){0,2})(?:\s+\1){2,}(?!\w)', re.I)


def tirar_repeticoes(txt):
    anterior = None
    while anterior != txt:
        anterior = txt
        txt = _REPET.sub(r'\1', txt)
    return txt


def corrigir_texto(txt, regras=None):
    regras = ler_regras() if regras is None else regras
    n = 0
    txt = tirar_repeticoes(txt)
    for rx, certo in regras:
        txt, k = rx.subn(certo, txt)
        n += k
    return txt, n


def corrigir_segmentos(segs, regras=None):
    """devolve (nova lista de segmentos, nº de trocas). Não altera a lista original."""
    regras = ler_regras() if regras is None else regras
    novos, total = [], 0
    for s in segs:
        t, n = corrigir_texto(s.get('txt', ''), regras)
        total += n
        novos.append(dict(s, txt=t))
    return novos, total


# ponto no meio da frase: o detector de fala corta o áudio numa pausa e o Whisper fecha a frase com ponto
# ("essa é a aula de número 6. aqui dos regimes"). Se a palavra seguinte começa com minúscula, o ponto sai.
_MINUSC = 'a-záàâãéêíóôõúüç'
_PONTO_MEIO = re.compile(r'(?<!\.)\.\s+(?=[' + _MINUSC + r'])')


def ajustar_pontuacao(segs):
    novos = [dict(s) for s in segs]
    for i, s in enumerate(novos):
        t = _PONTO_MEIO.sub(' ', s.get('txt', ''))
        if i + 1 < len(novos):
            prox = novos[i + 1].get('txt', '').lstrip()
            if prox and prox[0] in 'abcdefghijklmnopqrstuvwxyzáàâãéêíóôõúüç' and re.search(r'(?<!\.)\.$', t.rstrip()):
                t = t.rstrip()[:-1]
        s['txt'] = t
    return novos
