# Histórico de versões — Transcritor do Futuro?

## 1.0.0 — 26/12/2026
Primeira versão do robô (substitui a página no navegador).
- Transcrição no próprio computador com Whisper (sherpa-onnx), sem limite de duração.
- Modelos: Preciso (turbo, recomendado), Intermediário (small) e Rápido (base); download automático do GitHub
  na 1ª vez, ou importação manual do arquivo (.tar.bz2) para redes que bloqueiam.
- Fila com vários arquivos (de uma vez ou somando um a um, ou uma pasta inteira); áudio e vídeo.
- Cancelar no meio sem perder o que já terminou; progresso com tempo restante e velocidade.
- Saídas: TXT em blocos com tempo (modelo TurboScribe), TXT linha a linha, legenda SRT, resumo com fatos citados
  (leis, artigos, anexos, percentuais, datas), quiz com gabarito, prompt para IA.
- Leitor interativo (HTML): áudio sincronizado com o texto, clique na frase para ouvir, busca, fatos e linha do tempo
  clicáveis, quiz, IA em um clique (Claude/ChatGPT).
- Reaproveita transcrição já feita (refaz só resumo, quiz e saídas).
- Buscar em todas as transcrições de uma pasta (F3), abrindo o Leitor no minuto encontrado.
- Filtro de "alucinações" comuns do Whisper em silêncio/música.

## Próxima versão (planejado)
- Gravar o som do computador ou do microfone e mandar direto para a fila.
