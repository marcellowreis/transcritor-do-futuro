# -*- coding: utf-8 -*-
"""Transcritor do Futuro? — grava os arquivos de saída de cada áudio."""
import json
import re
from datetime import datetime
from pathlib import Path

import analise as A
from versao import VERSAO

PASTA_APP = Path(__file__).resolve().parent
EXT_VIDEO = ('.mp4', '.mkv', '.mov', '.avi', '.webm', '.mpeg', '.mpg', '.3gp')

SAIDAS = [  # chave, rótulo na tela, padrão
    ('txt',    'TXT em blocos com tempo', True),
    ('linhas', 'TXT linha a linha', False),
    ('srt',    'Legenda (SRT)',                                 True),
    ('leitor', 'Leitor interativo (HTML com o áudio)', True),
    ('resumo', 'Resumo (TXT)',                                  True),
    ('quiz',   'Quiz com gabarito (TXT)',                       True),
    ('prompt', 'Prompt para IA (TXT)', False),
]

def nome_seguro(nome):
    nome = re.sub(r'[<>:"/\\|?*\x00-\x1f]', ' ', nome)
    return re.sub(r'\s+', ' ', nome).strip(' .') or 'audio'

def pasta_destino(arquivo, pasta_saida=None):
    arquivo = Path(arquivo)
    base = Path(pasta_saida) if pasta_saida else arquivo.parent / 'Transcrições'
    return base / nome_seguro(arquivo.stem)

def caminho_dados(arquivo, pasta_saida=None):
    p = pasta_destino(arquivo, pasta_saida)
    return p / (nome_seguro(Path(arquivo).stem) + '_dados.json')

def salvar_dados(arquivo, segs_brutos, duracao, modelo, idioma, pasta_saida=None):
    p = caminho_dados(arquivo, pasta_saida)
    p.parent.mkdir(parents=True, exist_ok=True)
    json.dump({'versao': VERSAO, 'arquivo': str(Path(arquivo).resolve()), 'duracao': duracao, 'modelo': modelo, 'idioma': idioma,
               'gerado': datetime.now().strftime('%d/%m/%Y %H:%M'), 'segs': segs_brutos},
              open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    return p

def carregar_dados(arquivo, pasta_saida=None):
    p = caminho_dados(arquivo, pasta_saida)
    if p.exists():
        try:
            return json.load(open(p, encoding='utf-8'))
        except Exception:
            return None
    return None

def gerar_saidas(arquivo, dados, opcoes):
    """
    dados: dict de salvar_dados (segs brutos do motor). opcoes: {'txt':bool,..., 'K':int, 'N':int, 'resumo_on':bool, 'quiz_on':bool, 'pasta_saida':str|None}
    Devolve {'pasta': Path, 'arquivos': {chave: Path}, 'analise': {...}}
    """
    arquivo = Path(arquivo)
    pasta = pasta_destino(arquivo, opcoes.get('pasta_saida'))
    pasta.mkdir(parents=True, exist_ok=True)
    nome = nome_seguro(arquivo.stem)
    segs = A.dividir_segmentos(dados['segs'])
    dur = dados.get('duracao') or (segs[-1]['fim'] if segs else 0)
    K, N = int(opcoes.get('K', 4)), int(opcoes.get('N', 5))
    quer_resumo = opcoes.get('resumo_on', True) and (opcoes.get('resumo') or opcoes.get('leitor'))
    quer_quiz = opcoes.get('quiz_on', True) and (opcoes.get('quiz') or opcoes.get('leitor'))
    an = A.analisar(segs, dur, K, N, bool(quer_resumo), bool(quer_quiz))
    prompt = A.montar_prompt(segs, dur, K, N, bool(opcoes.get('resumo_on', True)), bool(opcoes.get('quiz_on', True)))
    feitos = {}

    def grava(chave, sufixo, conteudo):
        p = pasta / f"{nome}{sufixo}"
        p.write_text(conteudo, encoding='utf-8-sig' if sufixo.endswith('.txt') else 'utf-8')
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
    return {'pasta': pasta, 'arquivos': feitos, 'analise': an, 'segs': segs}
