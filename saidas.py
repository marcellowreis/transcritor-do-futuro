# -*- coding: utf-8 -*-
"""Transcritor do Futuro? — grava os arquivos de saída de cada áudio."""
import hashlib
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

import analise as A
import correcoes as C
from versao import VERSAO

PASTA_APP = Path(__file__).resolve().parent
EXT_VIDEO = ('.mp4', '.mkv', '.mov', '.avi', '.webm', '.mpeg', '.mpg', '.3gp')

SAIDAS = [  # chave, rótulo na tela, padrão
    ('txt',    'TXT em blocos com tempo', True),
    ('linhas', 'TXT linha a linha', False),
    ('srt',    'Legenda (SRT) — para vídeo', False),
    ('leitor', 'Leitor interativo (HTML com o áudio)', True),
    ('resumo', 'Resumo (TXT)', False),
    ('quiz',   'Quiz com gabarito (TXT)', False),
    ('prompt', 'Prompt para IA (TXT)', False),
]

LIMITE_CAMINHO = 230  # o Windows recusa caminhos com mais de 260 caracteres; fica uma folga
PASTA_DADOS = PASTA_APP / 'transcricoes'      # transcrições salvas (para reaproveitar, continuar e buscar)
PASTA_RECUPERACAO = PASTA_APP / 'recuperacao'  # andamento de transcrições interrompidas

MODOS_PASTA = [  # chave, rótulo na tela
    ('junto',    'Na mesma pasta do áudio (sem criar pasta)'),
    ('subpasta', 'Numa pasta "Transcrições" ao lado do áudio'),
    ('outra',    'Numa pasta que eu escolher:'),
]

def nome_seguro(nome):
    nome = re.sub(r'[<>:"/\\|?*\x00-\x1f]', ' ', nome)
    return re.sub(r'\s+', ' ', nome).strip(' .') or 'audio'

def _cortar_nome(nome, n):
    nome = nome_seguro(nome)
    return nome if len(nome) <= n else nome[:n].rstrip(' ._-')

def pasta_destino(arquivo, modo='junto', pasta_outra=None):
    arquivo = Path(arquivo)
    if modo == 'outra' and pasta_outra:
        return Path(pasta_outra)
    if modo == 'subpasta':
        base = arquivo.parent / 'Transcrições'
        folga = LIMITE_CAMINHO - len(str(base.resolve())) - 50
        return base / _cortar_nome(arquivo.stem, max(20, min(60, folga)))
    return arquivo.parent

def prefixo_arquivos(arquivo, modo='junto', pasta_outra=None):
    """nome base dos arquivos de saída: o nome do áudio, encurtado só se o caminho passar do limite do Windows."""
    pasta = pasta_destino(arquivo, modo, pasta_outra)
    folga = LIMITE_CAMINHO - len(str(pasta.resolve())) - 22  # o maior sufixo ("_linha_a_linha.txt") tem ~20 caracteres
    return _cortar_nome(Path(arquivo).stem, max(12, folga))

def caminho_win(p):
    """no Windows, caminhos longos precisam do prefixo \\\\?\\ para abrir mesmo passando de 260 caracteres."""
    p = Path(p)
    if sys.platform.startswith('win'):
        s = str(p.resolve())
        if len(s) >= 240 and not s.startswith('\\\\?\\'):
            return '\\\\?\\' + s
    return str(p)

def _id_arquivo(arquivo):
    """identifica o áudio pelo nome e tamanho (continua valendo se você mover o arquivo de pasta)."""
    p = Path(arquivo)
    return hashlib.md5(f"{p.name.lower()}|{p.stat().st_size}".encode('utf-8')).hexdigest()[:12]

def caminho_dados(arquivo):
    return PASTA_DADOS / f"{_cortar_nome(Path(arquivo).stem, 60)}_{_id_arquivo(arquivo)}.json"

def salvar_dados(arquivo, segs_brutos, duracao, modelo, idioma, extra=None):
    PASTA_DADOS.mkdir(parents=True, exist_ok=True)
    d = {'versao': VERSAO, 'arquivo': str(Path(arquivo).resolve()), 'duracao': duracao, 'modelo': modelo, 'idioma': idioma,
         'gerado': datetime.now().strftime('%d/%m/%Y %H:%M'), 'segs': segs_brutos}
    if extra:
        d.update(extra)
    p = caminho_dados(arquivo)
    tmp = p.with_suffix('.tmp')
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=0)
    os.replace(tmp, p)
    return p

def carregar_dados(arquivo):
    try:
        p = caminho_dados(arquivo)
    except OSError:
        return None
    cands = [p]
    # versão 1.0.0 guardava o _dados.json em "Transcrições\<nome>\"
    velho = Path(arquivo).parent / 'Transcrições' / nome_seguro(Path(arquivo).stem) / (nome_seguro(Path(arquivo).stem) + '_dados.json')
    cands.append(velho)
    for c in cands:
        try:
            if os.path.exists(caminho_win(c)):
                with open(caminho_win(c), encoding='utf-8') as f:
                    return json.load(f)
        except Exception:
            continue
    return None

def marcar_leitor(arquivo, caminho_leitor):
    """guarda dentro da transcrição onde ficou o Leitor (usado pela busca em todas as aulas)."""
    d = carregar_dados(arquivo)
    if d is not None:
        d['leitor'] = str(caminho_leitor) if caminho_leitor else None
        salvar_dados(arquivo, d['segs'], d.get('duracao'), d.get('modelo'), d.get('idioma'),
                     {k: v for k, v in d.items() if k not in ('segs', 'duracao', 'modelo', 'idioma', 'versao', 'arquivo', 'gerado')})

# ---------------------------------------------------------------- andamento (continuar de onde parou)
def _arq_andamento(arquivo):
    return PASTA_RECUPERACAO / f'andamento_{_id_arquivo(arquivo)}.json'

def salvar_andamento(arquivo, segs, feito_s, modelo_id, idioma):
    try:
        PASTA_RECUPERACAO.mkdir(parents=True, exist_ok=True)
        tmp = _arq_andamento(arquivo).with_suffix('.tmp')
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump({'arquivo': str(Path(arquivo).resolve()), 'feito': feito_s, 'modelo': modelo_id, 'idioma': idioma, 'segs': segs}, f, ensure_ascii=False)
        os.replace(tmp, _arq_andamento(arquivo))
    except OSError:
        pass

def ler_andamento(arquivo, modelo_id, idioma):
    try:
        with open(_arq_andamento(arquivo), encoding='utf-8') as f:
            a = json.load(f)
        if a.get('modelo') == modelo_id and a.get('idioma') == idioma and a.get('segs'):
            return a
    except Exception:
        pass
    return None

def apagar_andamento(arquivo):
    try:
        _arq_andamento(arquivo).unlink()
    except OSError:
        pass

def gerar_saidas(arquivo, dados, opcoes):
    """
    dados: dict de salvar_dados (segs brutos do motor). opcoes: {'txt':bool,..., 'K':int, 'N':int, 'resumo_on':bool, 'quiz_on':bool, 'pasta_modo':'junto'|'subpasta'|'outra', 'pasta_saida':str|None}
    Devolve {'pasta': Path, 'arquivos': {chave: Path}, 'analise': {...}}
    """
    arquivo = Path(arquivo)
    modo, outra = opcoes.get('pasta_modo', 'junto'), opcoes.get('pasta_saida')
    pasta = pasta_destino(arquivo, modo, outra)
    os.makedirs(caminho_win(pasta), exist_ok=True)
    nome = prefixo_arquivos(arquivo, modo, outra)
    brutos, n_corr = (C.corrigir_segmentos(dados['segs']) if opcoes.get('corrigir', True) else (dados['segs'], 0))
    segs = A.dividir_segmentos(C.ajustar_pontuacao(brutos))
    dur = dados.get('duracao') or (segs[-1]['fim'] if segs else 0)
    K, N = int(opcoes.get('K', 4)), int(opcoes.get('N', 5))
    quer_resumo = opcoes.get('resumo_on', True) and (opcoes.get('resumo') or opcoes.get('leitor'))
    quer_quiz = opcoes.get('quiz_on', True) and (opcoes.get('quiz') or opcoes.get('leitor'))
    an = A.analisar(segs, dur, K, N, bool(quer_resumo), bool(quer_quiz))
    prompt = A.montar_prompt(segs, dur, K, N, bool(opcoes.get('resumo_on', True)), bool(opcoes.get('quiz_on', True)))
    feitos = {}

    def grava(chave, sufixo, conteudo):
        p = pasta / f"{nome}{sufixo}"
        with open(caminho_win(p), 'w', encoding='utf-8-sig' if sufixo.endswith('.txt') else 'utf-8', newline='') as f:
            f.write(conteudo)
        feitos[chave] = p

    if opcoes.get('txt'):    grava('txt', '.txt', A.texto_blocos(segs))
    if opcoes.get('linhas'): grava('linhas', '_linha_a_linha.txt', A.texto_linhas(segs))
    if opcoes.get('srt'):    grava('srt', '.srt', A.texto_srt(segs))
    if opcoes.get('resumo') and an['resumo']: grava('resumo', '_resumo.txt', A.texto_resumo(arquivo.stem, an['resumo'], an['fatos']))
    if opcoes.get('quiz') and an['quiz'] is not None: grava('quiz', '_quiz.txt', A.texto_quiz(an['quiz']))
    if opcoes.get('prompt'): grava('prompt', '_prompt_IA.txt', prompt)
    if opcoes.get('leitor'):
        dados_html = {
            'nome': arquivo.stem, 'arquivo': arquivo.name, 'duracao': dur, 'palavras': A.contar_palavras(segs),
            'modelo': dados.get('modelo', ''), 'gerado': dados.get('gerado', ''),
            'midia': arquivo.resolve().as_uri(), 'video': arquivo.suffix.lower() in EXT_VIDEO,
            'segs': segs, 'fatos': A.fatos_para_json(an['fatos']), 'resumo': an['resumo'], 'quiz': an['quiz'], 'prompt': prompt,
        }
        js = json.dumps(dados_html, ensure_ascii=False).replace('</', '<\\/')
        modelo_html = (PASTA_APP / 'leitor_template.html').read_text(encoding='utf-8')
        grava('leitor', '_leitor.html', modelo_html.replace('__DADOS__', js))
    marcar_leitor(arquivo, feitos.get('leitor'))
    return {'pasta': pasta, 'arquivos': feitos, 'analise': an, 'segs': segs, 'correcoes': n_corr}
