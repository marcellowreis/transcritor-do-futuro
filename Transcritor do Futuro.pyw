# -*- coding: utf-8 -*-
"""
Transcritor do Futuro? — robô de transcrição de áudio e vídeo.
Transcreve no próprio computador (Whisper via sherpa-onnx), em lote, e gera TXT em blocos com tempo,
legenda SRT, resumo com os fatos citados, quiz e um Leitor interativo (HTML) com o áudio sincronizado ao texto.
"""
import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

PASTA_APP = Path(__file__).resolve().parent
sys.path.insert(0, str(PASTA_APP))
from versao import VERSAO, DATA  # noqa: E402

ARQ_CONFIG = PASTA_APP / 'config.json'

# cores (mesma paleta do site)
BG, CARD, CARD2, LINHA = '#0b1630', '#101f42', '#0d1a38', '#22386a'
TINTA, TINTA2, SUAVE = '#eef2fa', '#c3cde3', '#8fa0c4'
AMBAR, ROSA, AZUL, VERDE = '#ffb627', '#ff5d8f', '#4cc9f0', '#3ddc84'
FONTE = 'Segoe UI'

AJUDA = """TRANSCRITOR DO FUTURO? — COMO USAR

1. ADICIONE OS ARQUIVOS
   [+ Arquivos] escolhe um ou vários áudios/vídeos de uma vez (MP3, WAV, M4A, MP4, MKV...).
   [+ Pasta] adiciona todos os áudios/vídeos de uma pasta. Pode ir somando aos poucos.

2. ESCOLHA AS OPÇÕES
   Modelo: "Preciso (turbo)" acerta mais (pontuação, números, leis). "Rápido (base)" é umas
   3 vezes mais rápido, mas erra mais palavras. Na 1ª vez o robô baixa o modelo (uma vez só).
   Resumo: em quantas partes dividir a linha do tempo. Quiz: quantas perguntas.
   Saídas: marque os arquivos que quer receber.

3. TRANSCREVER
   [▶ Transcrever] processa a fila inteira, um arquivo por vez. [■ Cancelar] para no meio
   (o que já terminou fica salvo). Dê dois cliques num arquivo pronto para abrir o Leitor.

ONDE FICAM OS ARQUIVOS
   Por padrão, na mesma pasta do áudio, com o mesmo nome (ex.: Aula 01.mp3 -> Aula 01.txt),
   sem criar pasta nova. Marque só as saídas que quiser: se marcar só o TXT, sai só o TXT.
   Também dá para salvar numa pasta "Transcrições" ao lado do áudio ou numa pasta escolhida.
   A transcrição em si fica guardada na pasta "transcricoes" do robô (para reaproveitar,
   continuar e buscar), sem bagunçar a pasta das suas aulas.

LEITOR INTERATIVO (HTML)
   Abre no Chrome/Edge: o áudio toca junto com o texto, a frase falada fica destacada,
   clique numa frase para ouvir dali, busca no texto, fatos citados (leis, artigos,
   anexos, percentuais, datas), linha do tempo e quiz. Botões para gerar resumo e quiz
   reescritos com IA (Claude ou ChatGPT) em um clique.
   Atalhos no Leitor: Espaço = tocar/pausar · ← / → = voltar/avançar 5 s.

CONTINUAR DE ONDE PAROU
   O robô guarda o andamento a cada 2 minutos. Se você cancelar, der erro ou o computador
   desligar, na próxima vez ele continua daquele ponto (no mesmo modelo e idioma).

VELOCIDADE
   Depende do processador: tudo roda no seu computador, sem servidor. Em computador
   mais antigo, prefira o modelo "Rápido (base)". Deixe o notebook no carregador e, numa
   aula longa, feche o que não estiver usando. O robô avisa se a memória estiver quase cheia.
   "Núcleos": deixe em Automático; se quiser, teste outros números e compare a velocidade
   que aparece na tela (ex.: "1.5x o tempo real").

DICIONÁRIO DE CORREÇÕES
   O Whisper erra siglas sempre do mesmo jeito (ex.: "CBS e BS" no lugar de "CBS e IBS").
   O robô corrige isso pelo arquivo correcoes.txt (botão "Editar..." ou Ferramentas).
   Uma troca por linha:  errado => certo. Depois de editar, transcreva de novo com
   "Reaproveitar" marcado: ele refaz as saídas em segundos, já corrigidas.

REAPROVEITAR
   Se o arquivo já foi transcrito, o robô reaproveita a transcrição e só refaz resumo,
   quiz e saídas (rápido). Para forçar uma nova transcrição, desmarque "Reaproveitar".

BUSCAR EM TODAS AS AULAS  [F3]
   Procura uma palavra em todas as transcrições já feitas e mostra a aula e o minuto.
   Dois cliques no resultado abre o Leitor já naquele ponto.

REDE BLOQUEADA (EMPRESA)
   Se o download do modelo não funcionar, baixe em outra rede e copie a pasta "modelos"
   para cá, ou use Modelos > Importar arquivo do modelo (.tar.bz2 e silero_vad.onnx).

ATALHOS: Ctrl+O adicionar arquivos · F3 buscar · F5 transcrever · F1 ajuda · ESC sair
"""


class App:
    def __init__(self, raiz):
        self.raiz = raiz
        self.fila = []            # [{'caminho': Path, 'iid': str, 'dur': float|None, 'status': str, 'pasta': Path|None}]
        self.msgs = queue.Queue()
        self.rodando = False
        self.cancelar = threading.Event()
        self.cfg = self._ler_config()
        self._estilo()
        self._montar()
        self._atalhos()
        self.raiz.after(100, self._processar_msgs)
        self.raiz.after(300, self._checar_dependencias)

    # ------------------------------------------------------------ configuração
    def _ler_config(self):
        try:
            return json.load(open(ARQ_CONFIG, encoding='utf-8'))
        except Exception:
            return {}

    def _salvar_config(self):
        cfg = {'modelo': self.v_modelo.get(), 'idioma': self.v_idioma.get(), 'nucleos': self.v_nucleos.get(), 'resumo_on': self.v_resumo.get(), 'K': self.v_K.get(),
               'quiz_on': self.v_quiz.get(), 'N': self.v_N.get(), 'reaproveitar': self.v_reap.get(), 'corrigir': self.v_corrigir.get(), 'pasta_modo': self.v_pasta_modo.get(),
               'pasta_saida': self.v_pasta.get(), 'saidas': {k: v.get() for k, v in self.v_saidas.items()}, 'ultima_pasta': self.cfg.get('ultima_pasta', '')}
        try:
            json.dump(cfg, open(ARQ_CONFIG, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        except Exception:
            pass

    # ------------------------------------------------------------ visual
    def _estilo(self):
        r = self.raiz
        r.title(f'Transcritor do Futuro?  ·  v{VERSAO}')
        r.configure(bg=BG)
        r.geometry('1180x800')
        r.minsize(980, 680)
        st = ttk.Style(r)
        st.theme_use('clam')
        st.configure('.', background=CARD, foreground=TINTA, fieldbackground=CARD2, bordercolor=LINHA, lightcolor=CARD, darkcolor=CARD, font=(FONTE, 10))
        st.configure('TFrame', background=CARD)
        st.configure('Fundo.TFrame', background=BG)
        st.configure('TLabel', background=CARD, foreground=TINTA)
        st.configure('Suave.TLabel', background=CARD, foreground=SUAVE, font=(FONTE, 9))
        st.configure('Titulo.TLabel', background=CARD, foreground=AMBAR, font=(FONTE, 9, 'bold'))
        st.configure('TCheckbutton', background=CARD, foreground=TINTA, indicatorbackground=CARD2, indicatorforeground=AMBAR)
        st.map('TCheckbutton', background=[('active', CARD)], indicatorbackground=[('selected', CARD2)])
        st.configure('TRadiobutton', background=CARD, foreground=TINTA, indicatorbackground=CARD2, indicatorforeground=AMBAR)
        st.map('TRadiobutton', background=[('active', CARD)])
        st.configure('TCombobox', fieldbackground=CARD2, background=CARD2, foreground=TINTA, arrowcolor=AMBAR, selectbackground=CARD2, selectforeground=TINTA)
        st.map('TCombobox', fieldbackground=[('readonly', CARD2)], foreground=[('readonly', TINTA)])
        r.option_add('*TCombobox*Listbox.background', CARD2)
        r.option_add('*TCombobox*Listbox.foreground', TINTA)
        r.option_add('*TCombobox*Listbox.selectBackground', AMBAR)
        r.option_add('*TCombobox*Listbox.selectForeground', '#1a1200')
        st.configure('TSpinbox', fieldbackground=CARD2, foreground=TINTA, arrowcolor=AMBAR, background=CARD2)
        st.configure('Treeview', background=CARD2, fieldbackground=CARD2, foreground=TINTA, rowheight=26, bordercolor=LINHA, font=(FONTE, 10))
        st.configure('Treeview.Heading', background=CARD, foreground=SUAVE, font=(FONTE, 9, 'bold'), bordercolor=LINHA, relief='flat')
        st.map('Treeview', background=[('selected', '#1d335f')], foreground=[('selected', TINTA)])
        st.map('Treeview.Heading', background=[('active', CARD)])
        st.configure('Horizontal.TProgressbar', troughcolor=CARD2, background=AMBAR, bordercolor=LINHA, lightcolor=AMBAR, darkcolor=AMBAR)
        st.configure('Vertical.TScrollbar', background=CARD, troughcolor=CARD2, arrowcolor=SUAVE, bordercolor=LINHA)

    def _botao(self, pai, texto, cmd, cor=AMBAR, fg='#1a1200', **kw):
        b = tk.Button(pai, text=texto, command=cmd, bg=cor, fg=fg, activebackground=cor, activeforeground=fg, relief='flat', bd=0,
                      font=(FONTE, 10, 'bold'), padx=14, pady=7, cursor='hand2', disabledforeground='#5d6d92', **kw)
        return b

    def _botao_sec(self, pai, texto, cmd):
        return tk.Button(pai, text=texto, command=cmd, bg=CARD2, fg=TINTA2, activebackground=LINHA, activeforeground=TINTA, relief='flat', bd=0,
                         highlightthickness=1, highlightbackground=LINHA, font=(FONTE, 10), padx=12, pady=6, cursor='hand2', disabledforeground='#5d6d92')

    def _card(self, pai, titulo):
        f = tk.Frame(pai, bg=CARD, highlightthickness=1, highlightbackground=LINHA)
        tk.Label(f, text=titulo, bg=CARD, fg=AMBAR, font=(FONTE, 9, 'bold')).pack(anchor='w', padx=14, pady=(10, 4))
        corpo = tk.Frame(f, bg=CARD)
        corpo.pack(fill='both', expand=True, padx=14, pady=(0, 12))
        return f, corpo

    def _montar(self):
        r = self.raiz
        # menu
        menu = tk.Menu(r)
        m_arq = tk.Menu(menu, tearoff=0)
        m_arq.add_command(label='Adicionar arquivos...    Ctrl+O', command=self.add_arquivos)
        m_arq.add_command(label='Adicionar pasta...', command=self.add_pasta)
        m_arq.add_separator()
        m_arq.add_command(label='Sair    ESC', command=self.sair)
        menu.add_cascade(label='Arquivo', menu=m_arq)
        m_mod = tk.Menu(menu, tearoff=0)
        m_mod.add_command(label='Baixar o modelo escolhido', command=lambda: self.baixar_modelo(self._modelo_id(), depois=None))
        m_mod.add_command(label='Importar arquivo do modelo (.tar.bz2 / silero_vad.onnx)...', command=self.importar_modelo)
        m_mod.add_command(label='Abrir a pasta de modelos', command=lambda: self.abrir_pasta(self._pasta_modelos()))
        menu.add_cascade(label='Modelos', menu=m_mod)
        m_fer = tk.Menu(menu, tearoff=0)
        m_fer.add_command(label='Buscar em todas as transcrições...    F3', command=self.janela_busca)
        m_fer.add_command(label='Editar dicionário de correções...', command=self.editar_correcoes)
        menu.add_cascade(label='Ferramentas', menu=m_fer)
        m_aj = tk.Menu(menu, tearoff=0)
        m_aj.add_command(label='Como usar    F1', command=self.ajuda)
        m_aj.add_command(label='Sobre', command=lambda: messagebox.showinfo('Sobre', f'Transcritor do Futuro?\nVersão {VERSAO} ({DATA})\n\nTranscrição no seu computador com Whisper (OpenAI) via sherpa-onnx.\nO áudio não sai da sua máquina.'))
        menu.add_cascade(label='Ajuda', menu=m_aj)
        r.config(menu=menu)

        # cabeçalho
        topo = tk.Frame(r, bg=CARD2, highlightthickness=0)
        topo.pack(fill='x')
        logo = tk.Canvas(topo, width=40, height=40, bg=CARD2, highlightthickness=0)
        logo.create_rectangle(2, 2, 38, 38, fill=AMBAR, outline=AMBAR)
        for i, h in enumerate((10, 18, 26, 16)):
            x = 9 + i * 6.5
            logo.create_rectangle(x, 20 - h / 2, x + 3.5, 20 + h / 2, fill='#1a1200', outline='#1a1200')
        logo.pack(side='left', padx=(18, 10), pady=12)
        tt = tk.Frame(topo, bg=CARD2)
        tt.pack(side='left')
        tk.Label(tt, text='Transcritor do Futuro?', bg=CARD2, fg=TINTA, font=(FONTE, 15, 'bold')).pack(anchor='w')
        tk.Label(tt, text='áudio e vídeo em texto, resumo e quiz · roda no seu computador', bg=CARD2, fg=SUAVE, font=(FONTE, 9)).pack(anchor='w')
        tk.Label(topo, text=f'v{VERSAO}', bg=CARD2, fg=SUAVE, font=(FONTE, 9)).pack(side='right', padx=18)
        self.l_modelo = tk.Label(topo, text='', bg=CARD2, fg=SUAVE, font=(FONTE, 9))
        self.l_modelo.pack(side='right', padx=6)

        corpo = tk.Frame(r, bg=BG)
        corpo.pack(fill='both', expand=True, padx=14, pady=12)
        corpo.columnconfigure(0, weight=3)
        corpo.columnconfigure(1, weight=2)
        corpo.rowconfigure(0, weight=1)

        # --- coluna da esquerda: fila de arquivos + execução
        esq = tk.Frame(corpo, bg=BG)
        esq.grid(row=0, column=0, sticky='nsew', padx=(0, 10))
        esq.rowconfigure(0, weight=3)
        esq.rowconfigure(1, weight=2)
        esq.columnconfigure(0, weight=1)

        c1, b1 = self._card(esq, '1 · ARQUIVOS PARA TRANSCREVER')
        c1.grid(row=0, column=0, sticky='nsew')
        bar = tk.Frame(b1, bg=CARD)
        bar.pack(fill='x', pady=(0, 8))
        self._botao(bar, '+ Arquivos', self.add_arquivos).pack(side='left')
        self._botao_sec(bar, '+ Pasta', self.add_pasta).pack(side='left', padx=6)
        self._botao_sec(bar, 'Remover', self.remover).pack(side='left')
        self._botao_sec(bar, 'Limpar', self.limpar).pack(side='left', padx=6)
        self.l_total = tk.Label(bar, text='', bg=CARD, fg=SUAVE, font=(FONTE, 9))
        self.l_total.pack(side='right')
        fr = tk.Frame(b1, bg=CARD)
        fr.pack(fill='both', expand=True)
        self.tree = ttk.Treeview(fr, columns=('dur', 'status'), show='tree headings', selectmode='extended')
        self.tree.heading('#0', text='Arquivo', anchor='w')
        self.tree.heading('dur', text='Duração', anchor='center')
        self.tree.heading('status', text='Situação', anchor='w')
        self.tree.column('#0', width=330, anchor='w')
        self.tree.column('dur', width=80, anchor='center', stretch=False)
        self.tree.column('status', width=230, anchor='w')
        sb = ttk.Scrollbar(fr, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        self.tree.tag_configure('ok', foreground=VERDE)
        self.tree.tag_configure('erro', foreground=ROSA)
        self.tree.tag_configure('rodando', foreground=AMBAR)
        self.tree.bind('<Double-1>', self._duplo_clique)
        self.tree.bind('<Delete>', lambda e: self.remover())
        tk.Label(b1, text='Dois cliques num arquivo pronto abre o Leitor interativo.', bg=CARD, fg=SUAVE, font=(FONTE, 9)).pack(anchor='w', pady=(6, 0))

        c3, b3 = self._card(esq, '3 · TRANSCRIÇÃO')
        c3.grid(row=1, column=0, sticky='nsew', pady=(10, 0))
        bar3 = tk.Frame(b3, bg=CARD)
        bar3.pack(fill='x')
        self.b_ir = self._botao(bar3, '▶  Transcrever', self.iniciar)
        self.b_ir.pack(side='left')
        self.b_cancelar = self._botao(bar3, '■  Cancelar', self.cancelar_tudo, cor=ROSA, fg='#2b0412', state='disabled')
        self.b_cancelar.pack(side='left', padx=6)
        self.b_pasta = self._botao(bar3, '📂  Abrir pasta', self.abrir_saida, cor=VERDE, fg='#032b14')
        self.b_pasta.pack(side='left')
        self.l_status = tk.Label(b3, text='Adicione arquivos e clique em Transcrever.', bg=CARD, fg=TINTA2, font=(FONTE, 10), anchor='w', justify='left')
        self.l_status.pack(fill='x', pady=(10, 4))
        self.pb_arq = ttk.Progressbar(b3, mode='determinate', maximum=100)
        self.pb_arq.pack(fill='x')
        self.l_geral = tk.Label(b3, text='', bg=CARD, fg=SUAVE, font=(FONTE, 9), anchor='w')
        self.l_geral.pack(fill='x', pady=(8, 2))
        self.pb_geral = ttk.Progressbar(b3, mode='determinate', maximum=100)
        self.pb_geral.pack(fill='x')
        fl = tk.Frame(b3, bg=CARD)
        fl.pack(fill='both', expand=True, pady=(10, 0))
        self.log = tk.Text(fl, height=6, bg=CARD2, fg=TINTA2, insertbackground=TINTA, relief='flat', font=('Consolas', 9), wrap='word',
                           highlightthickness=1, highlightbackground=LINHA)
        sbl = ttk.Scrollbar(fl, orient='vertical', command=self.log.yview)
        self.log.configure(yscrollcommand=sbl.set, state='disabled')
        self.log.pack(side='left', fill='both', expand=True)
        sbl.pack(side='right', fill='y')
        self.log.tag_configure('erro', foreground=ROSA)
        self.log.tag_configure('ok', foreground=VERDE)

        # --- coluna da direita: opções
        dir_ = tk.Frame(corpo, bg=BG)
        dir_.grid(row=0, column=1, sticky='nsew')
        c2, b2 = self._card(dir_, '2 · OPÇÕES')
        c2.pack(fill='both', expand=True)
        import motor_transcricao as M
        self.M = M
        self.nomes_modelo = {v['nome']: k for k, v in M.MODELOS.items()}
        g = tk.Frame(b2, bg=CARD)
        g.pack(fill='x')
        g.columnconfigure(1, weight=1)
        tk.Label(g, text='Modelo', bg=CARD, fg=TINTA2).grid(row=0, column=0, sticky='w', pady=4)
        self.v_modelo = tk.StringVar(value=self.cfg.get('modelo') if self.cfg.get('modelo') in self.nomes_modelo else M.MODELOS['turbo']['nome'])
        cb = ttk.Combobox(g, textvariable=self.v_modelo, values=list(self.nomes_modelo), state='readonly')
        cb.grid(row=0, column=1, sticky='ew', padx=(10, 0), pady=4)
        cb.bind('<<ComboboxSelected>>', lambda e: self._atualiza_modelo())
        tk.Label(g, text='Idioma', bg=CARD, fg=TINTA2).grid(row=1, column=0, sticky='w', pady=4)
        self.v_idioma = tk.StringVar(value=self.cfg.get('idioma') if self.cfg.get('idioma') in M.IDIOMAS else 'Português')
        ttk.Combobox(g, textvariable=self.v_idioma, values=list(M.IDIOMAS), state='readonly').grid(row=1, column=1, sticky='ew', padx=(10, 0), pady=4)
        tk.Label(g, text='Núcleos', bg=CARD, fg=TINTA2).grid(row=2, column=0, sticky='w', pady=4)
        n_cpu = os.cpu_count() or 2
        self.op_nucleos = [f'Automático ({M.nucleos_auto()})'] + [str(i) for i in range(1, n_cpu + 1)]
        self.v_nucleos = tk.StringVar(value=self.cfg.get('nucleos') if self.cfg.get('nucleos') in self.op_nucleos else self.op_nucleos[0])
        ttk.Combobox(g, textvariable=self.v_nucleos, values=self.op_nucleos, state='readonly').grid(row=2, column=1, sticky='ew', padx=(10, 0), pady=4)

        tk.Frame(b2, bg=LINHA, height=1).pack(fill='x', pady=10)
        g2 = tk.Frame(b2, bg=CARD)
        g2.pack(fill='x')
        self.v_resumo = tk.BooleanVar(value=self.cfg.get('resumo_on', True))
        self.v_K = tk.IntVar(value=self.cfg.get('K', 4))
        self.v_quiz = tk.BooleanVar(value=self.cfg.get('quiz_on', True))
        self.v_N = tk.IntVar(value=self.cfg.get('N', 5))
        ttk.Checkbutton(g2, text='Resumo em', variable=self.v_resumo).grid(row=0, column=0, sticky='w', pady=3)
        ttk.Spinbox(g2, from_=3, to=8, textvariable=self.v_K, width=4, state='readonly').grid(row=0, column=1, padx=6)
        tk.Label(g2, text='partes', bg=CARD, fg=TINTA2).grid(row=0, column=2, sticky='w')
        ttk.Checkbutton(g2, text='Quiz com', variable=self.v_quiz).grid(row=1, column=0, sticky='w', pady=3)
        ttk.Spinbox(g2, values=(3, 5, 8, 10, 15, 20), textvariable=self.v_N, width=4, state='readonly').grid(row=1, column=1, padx=6)
        tk.Label(g2, text='perguntas', bg=CARD, fg=TINTA2).grid(row=1, column=2, sticky='w')
        self.v_reap = tk.BooleanVar(value=self.cfg.get('reaproveitar', True))
        ttk.Checkbutton(g2, text='Reaproveitar transcrição já feita', variable=self.v_reap).grid(row=2, column=0, columnspan=3, sticky='w', pady=3)
        self.v_corrigir = tk.BooleanVar(value=self.cfg.get('corrigir', True))
        ttk.Checkbutton(g2, text='Corrigir siglas (dicionário)', variable=self.v_corrigir).grid(row=3, column=0, columnspan=2, sticky='w', pady=3)
        ttk.Button(g2, text='Editar...', command=self.editar_correcoes).grid(row=3, column=2, sticky='w', padx=6)

        tk.Frame(b2, bg=LINHA, height=1).pack(fill='x', pady=10)
        tk.Label(b2, text='Arquivos de saída', bg=CARD, fg=TINTA2).pack(anchor='w')
        import saidas as S
        self.S = S
        salvo = self.cfg.get('saidas', {})
        self.v_saidas = {}
        for k, rot, pad in S.SAIDAS:
            v = tk.BooleanVar(value=salvo.get(k, pad))
            self.v_saidas[k] = v
            ttk.Checkbutton(b2, text=rot, variable=v).pack(anchor='w', pady=1)

        tk.Frame(b2, bg=LINHA, height=1).pack(fill='x', pady=10)
        tk.Label(b2, text='Onde salvar', bg=CARD, fg=TINTA2).pack(anchor='w')
        modo_salvo = self.cfg.get('pasta_modo', 'junto')
        self.v_pasta_modo = tk.StringVar(value=modo_salvo if modo_salvo in ('junto', 'subpasta', 'outra') else 'junto')
        self.v_pasta = tk.StringVar(value=self.cfg.get('pasta_saida', ''))
        for chave_modo, rotulo_modo in S.MODOS_PASTA[:2]:
            ttk.Radiobutton(b2, text=rotulo_modo, value=chave_modo, variable=self.v_pasta_modo).pack(anchor='w', pady=1)
        lp = tk.Frame(b2, bg=CARD)
        lp.pack(fill='x', pady=1)
        ttk.Radiobutton(lp, text=S.MODOS_PASTA[2][1], value='outra', variable=self.v_pasta_modo).pack(side='left')
        self._botao_sec(lp, 'Escolher...', self.escolher_pasta_saida).pack(side='right')
        tk.Label(b2, textvariable=self.v_pasta, bg=CARD, fg=SUAVE, font=(FONTE, 8), anchor='w', wraplength=380, justify='left').pack(fill='x')

        tk.Frame(b2, bg=LINHA, height=1).pack(fill='x', pady=10)
        rod = tk.Frame(b2, bg=CARD)
        rod.pack(fill='x')
        self._botao_sec(rod, '🔎  Buscar em todas as aulas (F3)', self.janela_busca).pack(side='left')
        self._botao_sec(rod, '?  Ajuda (F1)', self.ajuda).pack(side='right')
        self._atualiza_modelo()

    def _atalhos(self):
        r = self.raiz
        r.bind('<Control-o>', lambda e: self.add_arquivos())
        r.bind('<F1>', lambda e: self.ajuda())
        r.bind('<F3>', lambda e: self.janela_busca())
        r.bind('<F5>', lambda e: self.iniciar())
        r.bind('<Escape>', lambda e: self.sair())
        r.protocol('WM_DELETE_WINDOW', self.sair)

    # ------------------------------------------------------------ utilidades
    def _threads(self):
        v = self.v_nucleos.get()
        return int(v) if v.isdigit() else self.M.nucleos_auto()

    def _modelo_id(self):
        return self.nomes_modelo.get(self.v_modelo.get(), 'turbo')

    def _pasta_modelos(self):
        self.M.PASTA_MODELOS.mkdir(parents=True, exist_ok=True)
        return self.M.PASTA_MODELOS

    def _atualiza_modelo(self):
        mid = self._modelo_id()
        if self.M.modelo_instalado(mid) and self.M.vad_instalado():
            self.l_modelo.config(text=f'● modelo {mid} instalado', fg=VERDE)
        else:
            self.l_modelo.config(text=f'○ modelo {mid} não baixado ({self.M.MODELOS[mid]["mb"]} MB, baixa na 1ª vez)', fg=AMBAR)

    def escrever(self, txt, tag=None):
        self.log.configure(state='normal')
        self.log.insert('end', time.strftime('[%H:%M:%S] ') + txt + '\n', tag)
        self.log.see('end')
        self.log.configure(state='disabled')

    def abrir_pasta(self, p):
        p = str(p)
        try:
            if sys.platform.startswith('win'):
                os.startfile(p)
            elif sys.platform == 'darwin':
                subprocess.Popen(['open', p])
            else:
                subprocess.Popen(['xdg-open', p])
        except Exception as e:
            messagebox.showerror('Abrir pasta', str(e))

    def abrir_leitor(self, html, t=None):
        uri = Path(html).resolve().as_uri()
        if t:
            # o Windows perde o "#t=" ao abrir arquivo direto; uma página-ponte redireciona com o minuto
            ponte = Path(tempfile.gettempdir()) / 'transcritor_abrir.html'
            ponte.write_text(f'<!DOCTYPE html><meta charset="utf-8"><script>location.replace({json.dumps(uri + f"#t={t:.1f}")})</script>', encoding='utf-8')
            uri = ponte.as_uri()
        if sys.platform.startswith('win'):
            try:
                os.startfile(uri)
                return
            except Exception:
                pass
        webbrowser.open(uri)

    def _fmt(self, s):
        if s is None:
            return '—'
        s = int(s)
        return (f'{s // 3600}:' if s >= 3600 else '') + f'{s % 3600 // 60:02d}:{s % 60:02d}'

    def _atualiza_total(self):
        tot = sum(i['dur'] or 0 for i in self.fila)
        self.l_total.config(text=f'{len(self.fila)} arquivo(s) · {self._fmt(tot)} de áudio' if self.fila else '')

    # ------------------------------------------------------------ fila
    def _adicionar(self, caminhos):
        ja = {str(i['caminho']) for i in self.fila}
        novos = 0
        for c in caminhos:
            c = Path(c)
            if str(c) in ja or c.suffix.lower() not in self.M.EXTENSOES:
                continue
            dur = self.M.duracao_arquivo(c)
            iid = self.tree.insert('', 'end', text='  ' + c.name, values=(self._fmt(dur), 'na fila'))
            feito = self.S.carregar_dados(c)
            item = {'caminho': c, 'iid': iid, 'dur': dur, 'status': 'fila', 'pasta': None}
            if feito:
                self.tree.set(iid, 'status', 'já transcrito (reaproveita)')
            else:
                try:
                    a = self.S.ler_andamento(c, self._modelo_id(), self.M.IDIOMAS[self.v_idioma.get()])
                except Exception:
                    a = None
                if a:
                    self.tree.set(iid, 'status', f'parou em {self._fmt(a["segs"][-1]["fim"])} (continua de lá)')
            self.fila.append(item)
            novos += 1
            ja.add(str(c))
        if novos:
            self.cfg['ultima_pasta'] = str(Path(caminhos[0]).parent)
            self.escrever(f'{novos} arquivo(s) adicionado(s).')
        self._atualiza_total()

    def add_arquivos(self):
        if self.rodando:
            return
        tipos = [('Áudio e vídeo', ' '.join('*' + e for e in self.M.EXTENSOES)), ('Todos os arquivos', '*.*')]
        arqs = filedialog.askopenfilenames(title='Escolha os áudios/vídeos', filetypes=tipos, initialdir=self.cfg.get('ultima_pasta') or None)
        if arqs:
            self._adicionar(list(arqs))

    def add_pasta(self):
        if self.rodando:
            return
        p = filedialog.askdirectory(title='Escolha a pasta com os áudios/vídeos', initialdir=self.cfg.get('ultima_pasta') or None)
        if p:
            arqs = sorted(str(x) for x in Path(p).iterdir() if x.is_file() and x.suffix.lower() in self.M.EXTENSOES)
            if not arqs:
                messagebox.showinfo('Adicionar pasta', 'Não achei áudio nem vídeo nessa pasta.')
            self._adicionar(arqs)

    def remover(self):
        if self.rodando:
            return
        sel = set(self.tree.selection())
        for iid in sel:
            self.tree.delete(iid)
        self.fila = [i for i in self.fila if i['iid'] not in sel]
        self._atualiza_total()

    def limpar(self):
        if self.rodando:
            return
        self.tree.delete(*self.tree.get_children())
        self.fila = []
        self._atualiza_total()

    def _duplo_clique(self, e):
        iid = self.tree.identify_row(e.y)
        item = next((i for i in self.fila if i['iid'] == iid), None)
        if not item:
            return
        html = item.get('leitor')
        if not html:
            d = self.S.carregar_dados(item['caminho']) or {}
            cand = d.get('leitor')
            html = cand if cand and os.path.exists(self.S.caminho_win(cand)) else None
        if html:
            self.abrir_leitor(html)
        else:
            messagebox.showinfo('Leitor', 'Este arquivo ainda não tem Leitor. Transcreva primeiro (com a saída "Leitor interativo" marcada).')

    def escolher_pasta_saida(self):
        p = filedialog.askdirectory(title='Onde salvar as transcrições')
        if p:
            self.v_pasta.set(p)
            self.v_pasta_modo.set('outra')

    def _pasta_saida(self):
        return self.v_pasta.get() if self.v_pasta_modo.get() == 'outra' and self.v_pasta.get() else None

    def _modo_pasta(self):
        return 'outra' if self._pasta_saida() else ('subpasta' if self.v_pasta_modo.get() == 'subpasta' else 'junto')

    def abrir_saida(self):
        sel = self.tree.selection()
        item = next((i for i in self.fila if sel and i['iid'] == sel[0]), None) or next((i for i in reversed(self.fila) if i.get('pasta')), None)
        if item:
            p = item.get('pasta') or self.S.pasta_destino(item['caminho'], self._modo_pasta(), self._pasta_saida())
            if not Path(p).exists():
                p = Path(p).parent
            if Path(p).exists():
                return self.abrir_pasta(p)
        if self._pasta_saida():
            return self.abrir_pasta(self._pasta_saida())
        messagebox.showinfo('Abrir pasta', 'Nenhuma transcrição feita ainda.')

    # ------------------------------------------------------------ dependências e modelos
    def _checar_dependencias(self):
        faltam = []
        for mod, pip in (('sherpa_onnx', 'sherpa-onnx'), ('av', 'av'), ('numpy', 'numpy')):
            try:
                __import__(mod)
            except Exception:
                faltam.append(pip)
        if faltam:
            self.escrever('Faltam bibliotecas: ' + ', '.join(faltam) + '. Rode o "instalar.bat" (ou: pip install ' + ' '.join(faltam) + ').', 'erro')
            messagebox.showwarning('Bibliotecas', 'Faltam bibliotecas para transcrever:\n\n  ' + '\n  '.join(faltam) +
                                   '\n\nFeche o robô, rode o "instalar.bat" que está na pasta do robô e abra de novo.')

    def baixar_modelo(self, mid, depois=None):
        if self.rodando:
            return
        M = self.M
        if M.modelo_instalado(mid) and M.vad_instalado():
            if depois:
                depois()
            else:
                messagebox.showinfo('Modelo', 'Este modelo já está instalado.')
            return
        self._travar(True)
        self.cancelar.clear()
        self.escrever(f'Baixando o modelo {mid} ({M.MODELOS[mid]["mb"]} MB) do GitHub (k2-fsa/sherpa-onnx)...')

        def prog(lidos, total):
            self.msgs.put(('download', lidos, total))

        def tarefa():
            try:
                M.baixar_modelo(mid, prog, self.cancelar.is_set)
                self.msgs.put(('modelo_ok', mid, depois))
            except M.Cancelado:
                self.msgs.put(('fim_cancelado', 'Download cancelado.'))
            except Exception as e:
                self.msgs.put(('modelo_erro', f'{type(e).__name__}: {e}'))
        threading.Thread(target=tarefa, daemon=True).start()

    def importar_modelo(self):
        if self.rodando:
            return
        arqs = filedialog.askopenfilenames(title='Arquivo(s) do modelo', filetypes=[('Modelo', '*.tar.bz2 *.onnx'), ('Todos', '*.*')])
        if not arqs:
            return
        self._travar(True)

        def tarefa():
            try:
                for a in arqs:
                    r = self.M.importar_modelo_arquivo(a, lambda l, t: self.msgs.put(('download', l, t)))
                    self.msgs.put(('log', f'Importado: {Path(a).name} ({r})', 'ok'))
                self.msgs.put(('modelo_ok', None, None))
            except Exception as e:
                self.msgs.put(('modelo_erro', str(e)))
        threading.Thread(target=tarefa, daemon=True).start()

    # ------------------------------------------------------------ execução
    def _travar(self, rodando):
        self.rodando = rodando
        self.b_ir.config(state='disabled' if rodando else 'normal')
        self.b_cancelar.config(state='normal' if rodando else 'disabled')

    def opcoes(self):
        o = {k: v.get() for k, v in self.v_saidas.items()}
        o.update(corrigir=self.v_corrigir.get(), K=int(self.v_K.get()), N=int(self.v_N.get()), resumo_on=self.v_resumo.get(), quiz_on=self.v_quiz.get(), pasta_modo=self._modo_pasta(), pasta_saida=self._pasta_saida())
        return o

    def editar_correcoes(self):
        import correcoes as C
        arq = C.garantir_arquivo()
        try:
            if sys.platform.startswith('win'):
                subprocess.Popen(['notepad.exe', str(arq)])
            elif sys.platform == 'darwin':
                subprocess.Popen(['open', '-t', str(arq)])
            else:
                subprocess.Popen(['xdg-open', str(arq)])
        except Exception as e:
            messagebox.showerror('Dicionário', f'Não consegui abrir o arquivo:\n{arq}\n\n{e}')
            return
        self.escrever('Dicionário aberto. Depois de salvar, transcreva de novo com "Reaproveitar" marcado para aplicar as correções.')

    def iniciar(self):
        if self.rodando:
            return
        pend = [i for i in self.fila if i['status'] != 'ok'] or self.fila
        if not pend:
            messagebox.showinfo('Transcrever', 'Adicione pelo menos um arquivo (botão "+ Arquivos").')
            return
        if not any(v.get() for v in self.v_saidas.values()):
            messagebox.showinfo('Transcrever', 'Marque pelo menos um arquivo de saída.')
            return
        self._salvar_config()
        mid = self._modelo_id()
        precisa_modelo = not (self.v_reap.get() and all(self.S.carregar_dados(i['caminho']) for i in pend))
        if precisa_modelo and not (self.M.modelo_instalado(mid) and self.M.vad_instalado()):
            if messagebox.askyesno('Baixar o modelo', f'O modelo "{self.v_modelo.get()}" ainda não está no computador.\n\n'
                                   f'Baixar agora? São cerca de {self.M.MODELOS[mid]["mb"]} MB, só na primeira vez.\n'
                                   'Depois o robô funciona sem internet.'):
                self.baixar_modelo(mid, depois=self.iniciar)
            return
        self._travar(True)
        self.cancelar.clear()
        opc = self.opcoes()
        idioma = self.M.IDIOMAS[self.v_idioma.get()]
        reap = self.v_reap.get()
        nome_modelo = self.v_modelo.get().split(' — ')[0]
        threads = self._threads()
        self.escrever(f'Usando {threads} núcleo(s) do processador · modelo {nome_modelo}.')
        if not (reap and not precisa_modelo):
            for aviso in self.M.avisos_do_computador():
                self.escrever('Aviso: ' + aviso, 'erro')
        threading.Thread(target=self._trabalho, args=(pend, mid, nome_modelo, idioma, opc, reap, threads), daemon=True).start()

    def cancelar_tudo(self):
        if self.rodando:
            self.cancelar.set()
            self.l_status.config(text='Cancelando... (termina o trecho atual)')

    def _trabalho(self, itens, mid, nome_modelo, idioma, opc, reap, threads):
        M, S, put = self.M, self.S, self.msgs.put
        total_audio = sum(i['dur'] or 0 for i in itens) or 1
        feito_audio = 0
        t_inicio = time.time()
        for n, item in enumerate(itens, 1):
            if self.cancelar.is_set():
                break
            c, iid = item['caminho'], item['iid']
            dur = item['dur'] or 0
            acumulados = []
            try:
                dados = S.carregar_dados(c) if reap else None
                if dados:
                    put(('item', iid, 'reaproveitando a transcrição...', 'rodando'))
                    put(('log', f'[{n}/{len(itens)}] {c.name}: transcrição já existe, refazendo só as saídas.', None))
                else:
                    put(('item', iid, 'lendo o áudio...', 'rodando'))
                    put(('status', f'[{n}/{len(itens)}] {c.name} · lendo o áudio...', 0))
                    audio = M.carregar_audio(c, lambda t, tot: put(('status', f'[{n}/{len(itens)}] {c.name} · lendo o áudio... {self._fmt(t)}', 0)), self.cancelar.is_set)
                    dur = len(audio) / M.TAXA
                    # continua de onde parou, se uma transcrição anterior foi interrompida
                    andamento = S.ler_andamento(c, mid, idioma)
                    inicio = 0.0
                    if andamento:
                        acumulados = list(andamento['segs'])
                        inicio = float(andamento['segs'][-1]['fim'])
                        put(('log', f'[{n}/{len(itens)}] {c.name}: continuando de onde parou ({self._fmt(inicio)}).', 'ok'))
                    t0 = time.time()
                    ultimo = [0]
                    salvo = [time.time()]
                    avisou = [False]

                    def prog(feito, tot, seg, n=n, c=c, iid=iid, t0=t0, base=feito_audio, inicio=inicio):
                        agora = time.time()
                        if seg is not None:
                            acumulados.append(seg)
                            if agora - salvo[0] > 120:  # guarda o andamento a cada 2 minutos
                                salvo[0] = agora
                                S.salvar_andamento(c, acumulados, feito, mid, idioma)
                        if seg is None and agora - ultimo[0] < 0.5:
                            return
                        ultimo[0] = agora
                        pct = feito / tot * 100 if tot else 0
                        gasto = agora - t0
                        andou = feito - inicio
                        eta = gasto / andou * (tot - feito) if andou > 15 else None
                        vel = andou / gasto if gasto > 1 else 0
                        txt = f'[{n}/{len(itens)}] {c.name} · {self._fmt(feito)} de {self._fmt(tot)} ({pct:.0f}%)'
                        if eta is not None:
                            txt += f' · faltam ~{self._fmt(eta)} · {vel:.1f}x o tempo real'
                        put(('status', txt, pct))
                        put(('geral', (base + feito) / total_audio * 100, time.time() - t_inicio))
                        put(('item', iid, f'transcrevendo {pct:.0f}%', 'rodando'))
                        if not avisou[0] and gasto > 120 and vel and vel < 0.8 and mid != 'base':
                            avisou[0] = True
                            put(('log', f'    Aviso: neste computador o modelo está a {vel:.1f}x o tempo real (mais lento que o próprio áudio). '
                                        'Se tiver pressa: Cancelar, trocar para "Rápido (base)" e Transcrever (ele continua de onde parou só no mesmo modelo).', 'erro'))
                    segs = M.transcrever(audio, mid, idioma, prog, self.cancelar.is_set, threads=threads, inicio_s=inicio)
                    del audio
                    todos = (andamento['segs'] if andamento else []) + segs
                    S.salvar_dados(c, todos, dur, nome_modelo, idioma)
                    S.apagar_andamento(c)
                    dados = S.carregar_dados(c)
                    put(('log', f'[{n}/{len(itens)}] {c.name}: transcrito em {self._fmt(time.time() - t0)} ({len(todos)} trechos).', 'ok'))
                put(('item', iid, 'gerando resumo, quiz e arquivos...', 'rodando'))
                r = S.gerar_saidas(c, dados, opc)
                item['pasta'] = r['pasta']
                item['leitor'] = r['arquivos'].get('leitor')
                item['status'] = 'ok'
                nf = len(r['analise']['fatos']['lista'])
                if r.get('correcoes'):
                    put(('log', f'    dicionário: {r["correcoes"]} correção(ões) de siglas e termos.', None))
                put(('item', iid, f'✓ pronto · {len(r["arquivos"])} arquivo(s) · {nf} fato(s)', 'ok'))
                put(('log', f'    salvo em: {r["pasta"]}', None))
            except M.Cancelado:
                if acumulados:
                    S.salvar_andamento(c, acumulados, acumulados[-1]['fim'], mid, idioma)
                    put(('item', iid, f'parou em {self._fmt(acumulados[-1]["fim"])} (continua de lá)', 'erro'))
                else:
                    put(('item', iid, 'cancelado', 'erro'))
                break
            except Exception as e:
                if acumulados:
                    S.salvar_andamento(c, acumulados, acumulados[-1]['fim'], mid, idioma)
                item['status'] = 'erro'
                put(('item', iid, f'erro: {e}', 'erro'))
                put(('log', f'[{n}/{len(itens)}] {c.name}: ERRO {type(e).__name__}: {e}\n{traceback.format_exc(limit=3)}', 'erro'))
            feito_audio += item['dur'] or dur
            put(('geral', feito_audio / total_audio * 100, time.time() - t_inicio))
        if self.cancelar.is_set():
            put(('fim_cancelado', 'Cancelado. O que já terminou ficou salvo, e o arquivo interrompido continua de onde parou na próxima vez.'))
        else:
            put(('fim', time.time() - t_inicio))

    def _processar_msgs(self):
        try:
            while True:
                m = self.msgs.get_nowait()
                tipo = m[0]
                if tipo == 'status':
                    self.l_status.config(text=m[1])
                    self.pb_arq['value'] = m[2]
                elif tipo == 'geral':
                    self.pb_geral['value'] = m[1]
                    self.l_geral.config(text=f'Fila: {m[1]:.0f}% · tempo total {self._fmt(m[2])}')
                elif tipo == 'item':
                    if self.tree.exists(m[1]):
                        self.tree.set(m[1], 'status', m[2])
                        self.tree.item(m[1], tags=(m[3],) if m[3] else ())
                elif tipo == 'log':
                    self.escrever(m[1], m[2])
                elif tipo == 'download':
                    lidos, total = m[1], m[2]
                    pct = lidos / total * 100 if total else 0
                    self.pb_arq['value'] = pct
                    self.l_status.config(text=f'Baixando o modelo... {lidos / 1048576:.0f} de {total / 1048576:.0f} MB ({pct:.0f}%)')
                elif tipo == 'modelo_ok':
                    self._travar(False)
                    self._atualiza_modelo()
                    self.l_status.config(text='Modelo pronto. O robô agora funciona sem internet.')
                    self.escrever('Modelo instalado.', 'ok')
                    if m[2]:
                        self.raiz.after(200, m[2])
                elif tipo == 'modelo_erro':
                    self._travar(False)
                    self._atualiza_modelo()
                    self.l_status.config(text='Não consegui baixar o modelo.')
                    self.escrever('Erro no modelo: ' + m[1], 'erro')
                    messagebox.showerror('Modelo', 'Não consegui baixar/instalar o modelo:\n\n' + m[1] +
                                         '\n\nSe a rede bloqueia o download, baixe em outra rede e use\nModelos > Importar arquivo do modelo, '
                                         'ou copie a pasta "modelos" de outro computador.')
                elif tipo == 'fim':
                    self._travar(False)
                    self.pb_arq['value'] = 100
                    self.pb_geral['value'] = 100
                    ok = sum(1 for i in self.fila if i['status'] == 'ok')
                    self.l_status.config(text=f'Concluído em {self._fmt(m[1])} · {ok} arquivo(s) pronto(s). Dois cliques abre o Leitor.')
                    self.escrever('Fila concluída.', 'ok')
                    self._atualiza_modelo()
                elif tipo == 'fim_cancelado':
                    self._travar(False)
                    self.l_status.config(text=m[1])
                    self.escrever(m[1], 'erro')
        except queue.Empty:
            pass
        self.raiz.after(100, self._processar_msgs)

    # ------------------------------------------------------------ busca em todas as transcrições
    def janela_busca(self):
        JanelaBusca(self)

    def ajuda(self):
        j = tk.Toplevel(self.raiz)
        j.title('Como usar · Transcritor do Futuro?')
        j.configure(bg=CARD)
        j.geometry('760x620')
        t = tk.Text(j, bg=CARD2, fg=TINTA2, font=('Consolas', 10), relief='flat', wrap='word', padx=16, pady=14)
        t.insert('1.0', AJUDA)
        t.configure(state='disabled')
        t.pack(fill='both', expand=True, padx=10, pady=10)
        j.bind('<Escape>', lambda e: j.destroy())

    def sair(self):
        if self.rodando and not messagebox.askyesno('Sair', 'Ainda está transcrevendo. Quer mesmo sair? (o arquivo atual será perdido)'):
            return
        self.cancelar.set()
        self._salvar_config()
        self.raiz.destroy()


class JanelaBusca:
    def __init__(self, app):
        self.app = app
        j = self.j = tk.Toplevel(app.raiz)
        j.title('Buscar em todas as transcrições')
        j.configure(bg=CARD)
        j.geometry('980x600')
        topo = tk.Frame(j, bg=CARD)
        topo.pack(fill='x', padx=14, pady=12)
        tk.Label(topo, text='Pasta:', bg=CARD, fg=TINTA2).pack(side='left')
        self.v_pasta = tk.StringVar(value=str(app.S.PASTA_DADOS))
        tk.Entry(topo, textvariable=self.v_pasta, bg=CARD2, fg=TINTA, insertbackground=TINTA, relief='flat', width=60,
                 highlightthickness=1, highlightbackground=LINHA).pack(side='left', padx=6, ipady=4)
        app._botao_sec(topo, 'Escolher...', self.escolher).pack(side='left')
        l2 = tk.Frame(j, bg=CARD)
        l2.pack(fill='x', padx=14)
        tk.Label(l2, text='Buscar:', bg=CARD, fg=TINTA2).pack(side='left')
        self.v_termo = tk.StringVar()
        e = tk.Entry(l2, textvariable=self.v_termo, bg=CARD2, fg=TINTA, insertbackground=TINTA, relief='flat', width=40, font=(FONTE, 11),
                     highlightthickness=1, highlightbackground=LINHA)
        e.pack(side='left', padx=6, ipady=4)
        e.bind('<Return>', lambda ev: self.buscar())
        e.focus_set()
        app._botao(l2, '🔎  Buscar', self.buscar).pack(side='left')
        self.l_res = tk.Label(l2, text='Busca em todas as transcrições já feitas pelo robô.', bg=CARD, fg=SUAVE, font=(FONTE, 9))
        self.l_res.pack(side='left', padx=12)
        fr = tk.Frame(j, bg=CARD)
        fr.pack(fill='both', expand=True, padx=14, pady=12)
        self.tree = ttk.Treeview(fr, columns=('tempo', 'trecho'), show='tree headings')
        self.tree.heading('#0', text='Aula', anchor='w')
        self.tree.heading('tempo', text='Minuto')
        self.tree.heading('trecho', text='Trecho', anchor='w')
        self.tree.column('#0', width=240)
        self.tree.column('tempo', width=70, anchor='center', stretch=False)
        self.tree.column('trecho', width=620)
        sb = ttk.Scrollbar(fr, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        self.tree.bind('<Double-1>', self.abrir)
        tk.Label(j, text='Dois cliques abre o Leitor já no minuto encontrado.', bg=CARD, fg=SUAVE, font=(FONTE, 9)).pack(anchor='w', padx=14, pady=(0, 10))
        j.bind('<Escape>', lambda ev: j.destroy())
        self.alvos = {}

    def escolher(self):
        p = filedialog.askdirectory(title='Pasta com as transcrições', parent=self.j)
        if p:
            self.v_pasta.set(p)

    def buscar(self):
        import analise as A
        termo = A.norm(self.v_termo.get().strip())
        pasta = Path(self.v_pasta.get().strip() or '.')
        self.tree.delete(*self.tree.get_children())
        self.alvos = {}
        if len(termo) < 2:
            self.l_res.config(text='Digite pelo menos 2 letras.')
            return
        if not pasta.exists():
            self.l_res.config(text='Pasta não encontrada.')
            return
        n_aulas = n_hits = 0
        for dj in sorted(list(pasta.rglob('*.json'))):
            try:
                d = json.load(open(dj, encoding='utf-8'))
            except Exception:
                continue
            segs = A.dividir_segmentos(d.get('segs', []))
            hits = [s for s in segs if termo in A.norm(s['txt'])]
            if not hits:
                continue
            n_aulas += 1
            nome = Path(d.get('arquivo', dj.stem)).stem
            pai = self.tree.insert('', 'end', text=f'{nome}  ({len(hits)})', open=True)
            html = Path(d['leitor']) if d.get('leitor') else dj.with_name(dj.name.replace('_dados.json', '_leitor.html'))
            self.alvos[pai] = (html, hits[0]['ini'])
            for s in hits[:200]:
                iid = self.tree.insert(pai, 'end', text='', values=(A.fmt(s['ini']), s['txt']))
                self.alvos[iid] = (html, s['ini'])
                n_hits += 1
        self.l_res.config(text=f'{n_hits} trecho(s) em {n_aulas} aula(s).' if n_hits else 'Nada encontrado.')

    def abrir(self, e):
        iid = self.tree.identify_row(e.y)
        if iid in self.alvos:
            html, t = self.alvos[iid]
            if os.path.exists(self.app.S.caminho_win(html)):
                self.app.abrir_leitor(html, t)
            else:
                messagebox.showinfo('Leitor', 'Essa aula não tem Leitor (HTML). Reprocesse com a saída "Leitor interativo" marcada.', parent=self.j)


def main():
    try:
        if sys.platform.startswith('win'):
            from ctypes import windll
            windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    raiz = tk.Tk()
    App(raiz)
    raiz.mainloop()


if __name__ == '__main__':
    main()
