# Transcritor do Futuro? — robô de transcrição

Transcreve aulas, reuniões e vídeos **no seu computador** (o áudio não sai da máquina) e já entrega:
texto em blocos com tempo, legenda, resumo com os fatos citados, quiz e um Leitor interativo com o áudio
sincronizado ao texto.

## Instalação (uma vez)
1. Tenha o **Python 3.10 ou mais novo** (https://www.python.org/downloads/ — marque "Add python.exe to PATH").
2. Descompacte a pasta do robô onde quiser (ex.: `Documentos\Transcritor do Futuro`).
3. Dê dois cliques no **`instalar.bat`**. Ele instala 3 bibliotecas: `sherpa-onnx`, `av` e `numpy`.
4. Abra pelo **`Abrir Transcritor.bat`** (ou dois cliques no `Transcritor do Futuro.pyw`).

Na primeira transcrição o robô baixa o modelo de IA do GitHub (k2-fsa/sherpa-onnx), só uma vez:

| Modelo | Tamanho | Quando usar |
|---|---|---|
| Preciso (turbo) — recomendado | ~564 MB | aulas e conteúdo técnico: acerta pontuação, números e leis |
| Intermediário (small) | ~640 MB | meio-termo |
| Rápido (base) | ~208 MB | quando a pressa importa mais que a precisão (umas 3x mais rápido) |

### Rede que bloqueia o download (empresa)
- **Opção 1:** use o robô uma vez em casa (ele baixa para a pasta `modelos`) e copie a pasta `modelos` inteira
  para o mesmo lugar no outro computador.
- **Opção 2:** baixe em outra rede os arquivos abaixo e use **Modelos > Importar arquivo do modelo**:
  - `https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-whisper-turbo.tar.bz2`
  - `https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/silero_vad.onnx`

## Como usar
1. **+ Arquivos** (vários de uma vez) ou **+ Pasta**. Dá para ir somando. Aceita MP3, WAV, M4A, OGG, FLAC, MP4, MKV, MOV, WEBM...
2. Escolha o modelo, o idioma, as partes do resumo, as perguntas do quiz e os arquivos de saída.
3. **▶ Transcrever**. Acompanhe o tempo restante. **■ Cancelar** para no meio (o que terminou fica salvo).
4. Dois cliques num arquivo pronto abre o **Leitor interativo**. **📂 Abrir pasta** mostra os arquivos.

## O que sai
Por padrão, **na mesma pasta do áudio, com o mesmo nome** (ex.: `Aula 01.mp3` → `Aula 01.txt`), sem criar pasta nova.
Marque só as saídas que quiser: se marcar só o TXT, sai só o TXT. Também dá para escolher a pasta "Transcrições"
ao lado do áudio ou outra pasta.

| Arquivo | O que é |
|---|---|
| `nome.txt` | texto em blocos com tempo, no modelo do TurboScribe |
| `nome_linha_a_linha.txt` | cada frase com o minuto |
| `nome.srt` | legenda (LinkedIn, YouTube, VLC, CapCut...) |
| `nome_leitor.html` | **Leitor interativo**: abre no Chrome/Edge |
| `nome_resumo.txt` | fatos citados, termos e linha do tempo |
| `nome_quiz.txt` | perguntas com gabarito |
| `nome_prompt_IA.txt` | prompt pronto para Claude/ChatGPT |

A transcrição em si fica guardada na pasta `transcricoes` do robô (usada para reaproveitar, continuar e buscar).
O andamento de transcrições interrompidas fica em `recuperacao`.

### Leitor interativo
- O áudio (ou vídeo) toca junto com o texto e a frase falada fica destacada; clique numa frase para ouvir dali.
- Busca no texto; atalhos: **Espaço** tocar/pausar, **← / →** voltar/avançar 5 s.
- **Fatos citados**: leis, artigos, anexos, percentuais, datas e anos, com o minuto e quantas vezes apareceu.
- Termos técnicos (CBS, IBS, NBS, NCM, cClassTrib...), linha do tempo e quiz, tudo clicável.
- **IA em um clique**: copia o prompt e abre o Claude, o ChatGPT ou o Gemini; cole a resposta de volta e o resumo/quiz são reescritos.
- O Leitor aponta para o áudio original. Se você mover o áudio, ele oferece "Localizar o áudio".

## Dicionário de correções
O Whisper erra siglas e termos técnicos sempre do mesmo jeito (ex.: "CBS e BS" no lugar de "CBS e IBS").
O robô corrige isso pelo arquivo `correcoes.txt`, criado na pasta do robô na primeira vez. Para abrir: botão
**Editar...** (ao lado de "Corrigir siglas") ou **Ferramentas > Editar dicionário de correções**.

- Uma troca por linha: `errado => certo` (ex.: `Sexta básica => Cesta básica`).
- Vale a palavra inteira e não liga para maiúscula/minúscula. As trocas são feitas de cima para baixo.
- A transcrição guardada continua original. Depois de editar, transcreva de novo com **Reaproveitar** marcado:
  ele refaz o TXT, o Leitor, o resumo e o quiz em segundos, já corrigidos.

## Outras funções
- **Reaproveitar transcrição já feita**: refaz só resumo, quiz e saídas (segundos, em vez de minutos).
- **Continuar de onde parou**: o andamento é guardado a cada 2 minutos; se cancelar, der erro ou o computador desligar, ele retoma dali.
- **Buscar em todas as aulas (F3)**: procura uma palavra em todas as transcrições já feitas e abre o Leitor no minuto.

## Atalhos
Ctrl+O adicionar · F5 transcrever · F3 buscar · F1 ajuda · ESC sair

## Arquivos do robô
| Arquivo | Função |
|---|---|
| `Transcritor do Futuro.pyw` | janela do robô |
| `motor_transcricao.py` | modelos, leitura do áudio, detector de fala e Whisper |
| `analise.py` | blocos de texto, legenda, fatos citados, resumo, quiz, prompt |
| `saidas.py` | grava os arquivos de saída e o Leitor |
| `correcoes.py`, `correcoes.txt` | dicionário de correções (o .txt é criado sozinho e você pode editar) |
| `leitor_template.html` | modelo do Leitor interativo |
| `versao.py`, `CHANGELOG.md` | versão e histórico |
| `config.json` | suas últimas opções (criado sozinho) |
| `modelos/` | modelos de IA baixados (pode copiar entre computadores) |
| `transcricoes/` | as transcrições feitas (reaproveitar e buscar) |
| `recuperacao/` | andamento de transcrições interrompidas |

## Limites
- A transcrição automática erra algumas palavras (nomes próprios, siglas). Os fatos citados só são tão bons
  quanto a transcrição: se o Whisper ouvir "2020" em vez de "2025", o fato sai com 2020.
- O resumo e o quiz automáticos escolhem frases do próprio áudio; para texto reescrito, use a IA em um clique.
- **Não é tão rápido quanto sites como o TurboScribe.** Lá o áudio vai para um servidor potente; aqui tudo roda no
  seu computador, então a velocidade depende da máquina. Em troca: grátis, sem limite de minutos e o áudio não sai do PC.
- Em computador mais antigo, use o modelo Rápido; o robô avisa quando o Preciso estiver mais lento que o próprio áudio.
  A opção "Núcleos" em Automático costuma ser a melhor.
- Dicas de velocidade: deixe o notebook no carregador, feche o navegador e outros programas numa aula longa e, se o
  computador está ligado há dias, reinicie antes. O robô avisa quando a memória está quase cheia ou está na bateria.
