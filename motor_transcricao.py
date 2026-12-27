# -*- coding: utf-8 -*-
"""
Transcritor do Futuro? — motor de transcrição.
Whisper (OpenAI) rodando no próprio computador via sherpa-onnx, com detector de fala (Silero VAD).
Os modelos ficam na pasta "modelos" ao lado do robô (dá para copiar a pasta de um computador para outro).
"""
import os
import re
import shutil
import ssl
import tarfile
import time
import urllib.request
from pathlib import Path

try:
    import numpy as np
except Exception:  # o robô avisa na tela que falta instalar
    np = None

PASTA_APP = Path(__file__).resolve().parent
PASTA_MODELOS = PASTA_APP / 'modelos'
URL_BASE = 'https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/'
TAXA = 16000

MODELOS = {
    'turbo': {'nome': 'Preciso (turbo) — recomendado', 'arquivo': 'sherpa-onnx-whisper-turbo.tar.bz2', 'mb': 564, 'prefixo': 'turbo'},
    'base':  {'nome': 'Rápido (base)',                 'arquivo': 'sherpa-onnx-whisper-base.tar.bz2',  'mb': 208, 'prefixo': 'base'},
    'small': {'nome': 'Intermediário (small)',         'arquivo': 'sherpa-onnx-whisper-small.tar.bz2', 'mb': 640, 'prefixo': 'small'},
}
ARQ_VAD = 'silero_vad.onnx'
IDIOMAS = {'Português': 'pt', 'Inglês': 'en', 'Espanhol': 'es', 'Detectar automaticamente': ''}
EXTENSOES = ('.mp3', '.wav', '.m4a', '.aac', '.ogg', '.opus', '.flac', '.wma', '.mp4', '.mkv', '.mov', '.avi', '.webm', '.mpeg', '.mpg', '.3gp')

# frases que o Whisper costuma "inventar" em silêncio ou música
ALUCINACOES = re.compile(r'amara\.org|legendas pela comunidade|legendado por|obrigad[oa] por assistir|inscreva-se no canal|'
                         r'subt[ií]tulos por|transcri[çc][aã]o e legendas|\bE a[íi]\?$', re.I)


class Cancelado(Exception):
    pass


# ---------------------------------------------------------------- modelos
def pasta_modelo(mid):
    return PASTA_MODELOS / mid

def modelo_instalado(mid):
    p = pasta_modelo(mid)
    return all((p / f).exists() for f in ('encoder.int8.onnx', 'decoder.int8.onnx', 'tokens.txt'))

def vad_instalado():
    return (PASTA_MODELOS / ARQ_VAD).exists()

def _contexto_ssl():
    # usa os certificados do sistema (no Windows inclui os da empresa, quando houver proxy corporativo)
    ctx = ssl.create_default_context()
    try:
        ctx.load_default_certs()
    except Exception:
        pass
    return ctx

def _abrir_url(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'TranscritorDoFuturo/1.0'})
    return urllib.request.urlopen(req, timeout=60, context=_contexto_ssl())

class _LeitorComProgresso:
    """embrulha um arquivo/resposta HTTP contando os bytes lidos (para a barra de progresso)."""
    def __init__(self, f, total, progresso, cancelado):
        self.f, self.total, self.lidos, self.progresso, self.cancelado = f, total, 0, progresso, cancelado
        self._ultimo = 0
    def read(self, n=-1):
        if self.cancelado and self.cancelado():
            raise Cancelado()
        b = self.f.read(n)
        self.lidos += len(b)
        agora = time.time()
        if self.progresso and (agora - self._ultimo > 0.3 or not b):
            self._ultimo = agora
            self.progresso(self.lidos, self.total)
        return b

def _extrair_modelo(fileobj, mid):
    """lê o .tar.bz2 em fluxo e guarda só os 3 arquivos int8 usados (encoder, decoder, tokens)."""
    prefixo = MODELOS[mid]['prefixo']
    destino = pasta_modelo(mid)
    tmp = destino.with_name(destino.name + '_baixando')
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True, exist_ok=True)
    alvos = {f'{prefixo}-encoder.int8.onnx': 'encoder.int8.onnx',
             f'{prefixo}-decoder.int8.onnx': 'decoder.int8.onnx',
             f'{prefixo}-tokens.txt': 'tokens.txt'}
    achados = set()
    with tarfile.open(fileobj=fileobj, mode='r|bz2') as tar:
        for m in tar:
            nome = os.path.basename(m.name)
            if m.isfile() and nome in alvos:
                src = tar.extractfile(m)
                with open(tmp / alvos[nome], 'wb') as out:
                    shutil.copyfileobj(src, out, 1024 * 1024)
                achados.add(nome)
                if len(achados) == len(alvos):
                    break
    if len(achados) != len(alvos):
        shutil.rmtree(tmp, ignore_errors=True)
        raise RuntimeError('O arquivo do modelo não tem os arquivos esperados. Confira se baixou o modelo certo.')
    shutil.rmtree(destino, ignore_errors=True)
    tmp.rename(destino)

def baixar_vad(progresso=None, cancelado=None):
    PASTA_MODELOS.mkdir(parents=True, exist_ok=True)
    with _abrir_url(URL_BASE + ARQ_VAD) as r:
        total = int(r.headers.get('Content-Length') or 0)
        leitor = _LeitorComProgresso(r, total, progresso, cancelado)
        tmp = PASTA_MODELOS / (ARQ_VAD + '.tmp')
        with open(tmp, 'wb') as out:
            shutil.copyfileobj(leitor, out, 256 * 1024)
        tmp.replace(PASTA_MODELOS / ARQ_VAD)

def baixar_modelo(mid, progresso=None, cancelado=None):
    """baixa do GitHub (k2-fsa/sherpa-onnx) e já extrai, sem guardar o .tar.bz2 inteiro."""
    PASTA_MODELOS.mkdir(parents=True, exist_ok=True)
    if not vad_instalado():
        baixar_vad(None, cancelado)
    with _abrir_url(URL_BASE + MODELOS[mid]['arquivo']) as r:
        total = int(r.headers.get('Content-Length') or MODELOS[mid]['mb'] * 1024 * 1024)
        _extrair_modelo(_LeitorComProgresso(r, total, progresso, cancelado), mid)

def importar_modelo_arquivo(caminho, progresso=None, cancelado=None):
    """para redes que bloqueiam o download: usa o .tar.bz2 baixado em outro lugar (ou o silero_vad.onnx)."""
    caminho = Path(caminho)
    PASTA_MODELOS.mkdir(parents=True, exist_ok=True)
    if caminho.name == ARQ_VAD:
        shutil.copy2(caminho, PASTA_MODELOS / ARQ_VAD)
        return 'vad'
    mid = next((k for k, v in MODELOS.items() if v['arquivo'] == caminho.name), None)
    if not mid:
        raise RuntimeError('Nome de arquivo não reconhecido. Use um destes: ' + ', '.join(v['arquivo'] for v in MODELOS.values()) + f' ou {ARQ_VAD}.')
    with open(caminho, 'rb') as f:
        _extrair_modelo(_LeitorComProgresso(f, caminho.stat().st_size, progresso, cancelado), mid)
    return mid


# ---------------------------------------------------------------- áudio
def duracao_arquivo(caminho):
    import av
    try:
        with av.open(str(caminho)) as c:
            if c.duration:
                return c.duration / 1_000_000
            st = next((s for s in c.streams if s.type == 'audio'), None)
            if st is not None and st.duration and st.time_base:
                return float(st.duration * st.time_base)
    except Exception:
        return None
    return None

def carregar_audio(caminho, progresso=None, cancelado=None):
    """decodifica qualquer áudio/vídeo para 16 kHz mono float32 (usa o FFmpeg embutido no pacote 'av')."""
    import av
    total = duracao_arquivo(caminho) or 0
    pedacos = []
    with av.open(str(caminho)) as c:
        st = next((s for s in c.streams if s.type == 'audio'), None)
        if st is None:
            raise RuntimeError('Este arquivo não tem faixa de áudio.')
        st.thread_type = 'AUTO'
        res = av.AudioResampler(format='flt', layout='mono', rate=TAXA)
        ultimo = 0
        for frame in c.decode(st):
            if cancelado and cancelado():
                raise Cancelado()
            for f in res.resample(frame):
                pedacos.append(f.to_ndarray().reshape(-1).copy())
            if progresso and frame.time is not None and time.time() - ultimo > 0.3:
                ultimo = time.time()
                progresso(frame.time, total)
        for f in res.resample(None):
            pedacos.append(f.to_ndarray().reshape(-1).copy())
    audio = np.concatenate(pedacos) if pedacos else np.zeros(0, dtype=np.float32)
    return audio.astype(np.float32, copy=False)



# ---------------------------------------------------------------- desempenho no Windows
def manter_velocidade():
    """
    Processadores híbridos (ex.: Intel de 12ª geração em diante, com núcleos rápidos e econômicos):
    quando a janela sai da frente, o Windows 11 passa o programa para os núcleos econômicos e a
    transcrição fica bem mais lenta. Aqui o robô pede ao Windows para não fazer isso (desliga o
    "EcoQoS"/power throttling só deste programa). Em outros sistemas não faz nada.
    """
    if os.name != 'nt':
        return False
    try:
        import ctypes
        from ctypes import wintypes

        class PPTS(ctypes.Structure):
            _fields_ = [('Version', wintypes.ULONG), ('ControlMask', wintypes.ULONG), ('StateMask', wintypes.ULONG)]
        k32 = ctypes.windll.kernel32
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        k32.SetProcessInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        k32.SetProcessInformation.restype = wintypes.BOOL
        st = PPTS(1, 0x1 | 0x4, 0)  # EXECUTION_SPEED + IGNORE_TIMER_RESOLUTION, estado 0 = sempre em alta
        ok = k32.SetProcessInformation(k32.GetCurrentProcess(), 4, ctypes.byref(st), ctypes.sizeof(st))  # 4 = ProcessPowerThrottling
        return bool(ok)
    except Exception:
        return False


def avisos_do_computador():
    """lista de avisos (memória quase cheia, notebook na bateria). Só no Windows."""
    avisos = []
    if os.name != 'nt':
        return avisos
    try:
        import ctypes
        from ctypes import wintypes

        class MEM(ctypes.Structure):
            _fields_ = [('dwLength', wintypes.DWORD), ('dwMemoryLoad', wintypes.DWORD), ('ullTotalPhys', ctypes.c_ulonglong),
                        ('ullAvailPhys', ctypes.c_ulonglong), ('ullTotalPageFile', ctypes.c_ulonglong), ('ullAvailPageFile', ctypes.c_ulonglong),
                        ('ullTotalVirtual', ctypes.c_ulonglong), ('ullAvailVirtual', ctypes.c_ulonglong), ('ullAvailExtendedVirtual', ctypes.c_ulonglong)]
        m = MEM(); m.dwLength = ctypes.sizeof(MEM)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)) and m.dwMemoryLoad >= 85:
            livre = m.ullAvailPhys / 1024 ** 3
            avisos.append(f'a memória do computador está em {m.dwMemoryLoad}% (livre: {livre:.1f} GB). Isso deixa a transcrição mais lenta. '
                          'Feche o navegador e outros programas; se o computador está ligado há dias, reiniciar ajuda.')

        class PWR(ctypes.Structure):
            _fields_ = [('ACLineStatus', ctypes.c_ubyte), ('BatteryFlag', ctypes.c_ubyte), ('BatteryLifePercent', ctypes.c_ubyte),
                        ('SystemStatusFlag', ctypes.c_ubyte), ('BatteryLifeTime', wintypes.DWORD), ('BatteryFullLifeTime', wintypes.DWORD)]
        pw = PWR()
        if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(pw)) and pw.ACLineStatus == 0:
            avisos.append('o notebook está na bateria. No carregador ele transcreve mais rápido.')
    except Exception:
        pass
    return avisos

# ---------------------------------------------------------------- transcrição
_cache = {}

def _reconhecedor(mid, idioma, threads):
    import sherpa_onnx
    chave = (mid, idioma, threads)
    if chave not in _cache:
        _cache.clear()
        p = pasta_modelo(mid)
        _cache[chave] = sherpa_onnx.OfflineRecognizer.from_whisper(
            encoder=str(p / 'encoder.int8.onnx'), decoder=str(p / 'decoder.int8.onnx'), tokens=str(p / 'tokens.txt'),
            language=idioma, task='transcribe', num_threads=threads, tail_paddings=-1)
    return _cache[chave]

def _vad(threads):
    import sherpa_onnx
    cfg = sherpa_onnx.VadModelConfig()
    cfg.silero_vad.model = str(PASTA_MODELOS / ARQ_VAD)
    cfg.silero_vad.min_silence_duration = 0.5
    cfg.silero_vad.min_speech_duration = 0.3
    cfg.silero_vad.max_speech_duration = 20
    cfg.sample_rate = TAXA
    cfg.num_threads = 1
    return sherpa_onnx.VoiceActivityDetector(cfg, buffer_size_in_seconds=120)

def limpar_texto(txt):
    txt = re.sub(r'\s+', ' ', (txt or '')).strip()
    if not txt or ALUCINACOES.search(txt) or re.search(r'(\w)\1{5,}', txt):
        return ''
    # repetição em loop ("e aí e aí e aí ...")
    ws = txt.split()
    if len(ws) >= 12 and len(set(ws)) <= len(ws) / 4:
        return ''
    return txt

def nucleos_auto():
    """núcleos físicos (aproximado): em processadores com 2 linhas por núcleo, usar todas costuma deixar mais lento."""
    n = os.cpu_count() or 2
    return max(1, n // 2) if n >= 4 else n

def transcrever(audio, mid='turbo', idioma='pt', progresso=None, cancelado=None, threads=None, inicio_s=0.0):
    """
    audio: numpy float32 16 kHz mono. Devolve lista de segmentos {'ini','fim','txt'}.
    progresso(feito_s, total_s, segmento_ou_None) é chamado durante o processo.
    inicio_s: continua a partir deste ponto do áudio (para retomar uma transcrição interrompida).
    """
    threads = threads or nucleos_auto()
    manter_velocidade()
    rec = _reconhecedor(mid, idioma, threads)
    vad = _vad(threads)
    total = len(audio) / TAXA
    segs, ultimo_txt = [], None
    janela = 512

    def processar_fila():
        nonlocal ultimo_txt
        while not vad.empty():
            if cancelado and cancelado():
                raise Cancelado()
            s = vad.front
            ini = s.start / TAXA + inicio_s
            amostras = np.array(s.samples, dtype=np.float32)
            vad.pop()
            if len(amostras) < TAXA * 0.4:
                continue
            st = rec.create_stream()
            st.accept_waveform(TAXA, amostras)
            rec.decode_stream(st)
            txt = limpar_texto(st.result.text)
            if not txt or txt == ultimo_txt:
                continue
            ultimo_txt = txt
            seg = {'ini': round(ini, 2), 'fim': round(ini + len(amostras) / TAXA, 2), 'txt': txt}
            segs.append(seg)
            if progresso:
                progresso(seg['fim'], total, seg)

    passo = TAXA * 5  # alimenta o detector de fala de 5 em 5 segundos
    comeco = int(max(0.0, inicio_s) * TAXA)
    if comeco:
        audio = audio[comeco:]
    for i in range(0, len(audio), passo):
        if cancelado and cancelado():
            raise Cancelado()
        bloco = audio[i:i + passo]
        for k in range(0, len(bloco), janela):
            vad.accept_waveform(bloco[k:k + janela])
        processar_fila()
        if progresso:
            progresso(min(total, inicio_s + (i + passo) / TAXA), total, None)
    vad.flush()
    processar_fila()
    return segs
