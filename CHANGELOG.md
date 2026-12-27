# Histórico de versões — Transcritor do Futuro?

## 1.0.2 — 27/12/2026
- Corrigido: número que não é ano virava "fato" e pergunta do quiz (ex.: "aula de número 6" ouvido como "aula de 2006").
  Agora um ano só conta quando aparece num jeito de falar de data ou prazo ("em 2027", "até 2033", "a partir de 2026",
  "nº 6 de 2026", "31 de dezembro de 2032").
- Saídas que vêm marcadas por padrão: só o TXT e o Leitor interativo (resumo e quiz já estão dentro do Leitor;
  a legenda SRT é para vídeo). Os outros continuam disponíveis para marcar.
- Leitor interativo: novo botão "Abrir no Gemini", ao lado do Claude e do ChatGPT.

## 1.0.1 — 27/12/2026
- Corrigido: erro ao salvar quando o caminho da pasta + nome do arquivo passava de 260 caracteres (limite do Windows).
  Agora os nomes são encurtados só quando precisa e o robô usa o modo de caminho longo do Windows.
- Por padrão, os arquivos saem na mesma pasta do áudio, com o mesmo nome, sem criar pasta nova
  (se marcar só o TXT, sai só o TXT). Continua dando para usar a pasta "Transcrições" ou uma pasta escolhida.
- A transcrição em si (_dados.json) agora fica na pasta "transcricoes" do robô, não junto das aulas.
- Continua de onde parou: o andamento é guardado a cada 2 minutos; se cancelar, der erro ou o computador desligar,
  a próxima transcrição do mesmo arquivo (mesmo modelo e idioma) retoma daquele ponto.
- Opção "Núcleos" (Automático = núcleos físicos) e aviso quando o modelo está mais lento que o próprio áudio.
- A busca em todas as aulas agora procura em todas as transcrições já feitas pelo robô.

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
