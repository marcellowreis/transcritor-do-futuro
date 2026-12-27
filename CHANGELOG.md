# Histórico de versões — Transcritor do Futuro?

## 1.1.0 — 27/12/2026
- Novo: dicionário de correções (correcoes.txt, botão "Editar..." ou Ferramentas > Editar dicionário de correções).
  Corrige as siglas e termos que o Whisper erra sempre do mesmo jeito: "CBS e BS" -> "CBS e IBS", "Sexta básica" ->
  "Cesta básica", "fisicofins" -> "PIS/Cofins", "Anbisa" -> "Anvisa", "MCM/NCN/LCM" -> "NCM", "SEBAS" -> "CEBAS",
  "C-Class Trib" -> "cClassTrib", "Nexo 5" -> "Anexo 5" e outros. Você pode incluir os seus (errado => certo).
  As trocas valem para o TXT, a legenda, o Leitor, o resumo, os fatos e o quiz; a transcrição guardada continua original,
  então, depois de editar o dicionário, basta transcrever de novo com "Reaproveitar" marcado.
- TXT em blocos mais curtos, como no TurboScribe: de ~20 s a 1 min, quebrando nas pausas (antes eram blocos de ~4 min).
- Pontuação: tira o ponto que aparecia no meio da frase quando o áudio era cortado numa pausa
  ("aula de número 6. aqui dos regimes" vira "aula de número 6 aqui dos regimes").
- Novo: tira repetições em sequência que o Whisper às vezes gera ("Tá? Tá? Tá? Tá?" vira "Tá?").
- Processadores híbridos (Intel de 12ª geração em diante, com núcleos rápidos e econômicos): o robô pede ao Windows
  para não tratá-lo como programa de segundo plano, para não perder velocidade com a janela minimizada.
  No teste de 27/12/2026 caía de 1.2x para 0.7x o tempo real depois de sair da janela.
- Avisos antes de transcrever: memória do computador acima de 85% e notebook na bateria.
- Ajuda (F1) e README: explica que tudo roda no seu computador, sem servidor (por isso não é tão rápido quanto sites
  como o TurboScribe), e dá dicas de velocidade.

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

## Próximas versões (planejado)
- Gravar o som do computador ou do microfone e mandar direto para a fila.
- Testar se 4 núcleos rendem mais que 6 nos processadores híbridos e ajustar o "Automático".
- Lista de palavras do assunto direto no Whisper: o motor atual (sherpa-onnx) não aceita; o dicionário faz esse papel.

## Ideias (memorização)
- Cards (flashcards) com "sabia / errei" e revisão espaçada ("Revisão do dia" com os cards vencidos).
- Ligue os pares (termo x o que diz).
- Linha do tempo embaralhada (colocar datas e prazos em ordem).
- Complete a frase (palavra-chave faltando).
