# A04 — viabilidade observacional da verificação prospectiva (03/12/2026)

## Evidência examinada

[Publicação 47171538891](https://github.com/guimig/criseclimatica/actions/runs/47171538891), geração 03/12/2026 18:17:36 UTC (15h17m36s BRT), [artefato 15757713099](https://github.com/guimig/criseclimatica/actions/runs/47171538891/artifacts/15757713099), SHA256 `5b838171ce81bd7650b93583523047be398ef683145cfbdb68988caca6b79377` conferido. Leitura offline de forecast_verification.json, multisource_history.json, cemaden.json e código do commit be643ed46c289fb570fa498bf670ab71ac81a456. Não houve nova requisição ao provedor nem tentativa histórica adicional (ver A01).

| Estação CEMADEN | Registros reportados de chuva 1h | Alvos UTC exatos / 28 | Distância até 60 s / 28 | Distância até 5 min / 28 | Registros locais reportados de temperatura |
|---|---:|---:|---:|---:|---:|
| Rainha (420130701A) | 318 | 0 | 22 | 23 | 0 |
| Porto Grande (420130702A) | 318 | 0 | 22 | 23 | 0 |
| Centro (420130704A) | 318 | 0 | 22 | 23 | 0 |

Método reprodutível: restringir registros a source=cemaden, scope=araquari, method=reported, às três estações e à variável rain_1h_mm ou temperature_c. Janela de sete dias do produto; 28 alvos UTC 00/06/12/18 de 27/11 00Z a 03/12 18Z. Contar registros e, para cada alvo e estação, calcular o menor valor absoluto da diferença temporal para end_at. Nas três estações o menor desvio observado foi 1 s e a mediana, 34 s. As colunas de distância são somente diagnóstico, não pares elegíveis. Os 954 registros de chuva não são 954 observações independentes nem demonstração de cobertura contínua. A base já publicada não contém temperatura local reportada para essas estações.

O primeiro alvo prospectivo, 03/12 18Z (15h BRT), tem 3 capturas de 24h (uma por modelo, 2 variáveis por captura, 3 estações: 18 pares potenciais). Nos dados disponíveis às 15h17, as três janelas de chuva mais próximas terminam às 18:00:23Z e começam às 17:00:23Z. A consulta CEMADEN usa datahora da resposta, convertida para UTC e preservada em observed_at; multisource usa esse relógio para end_at. Não há evidência de que datahora possa ser arredondado ou reinterpretado como fronteira exata da hora civil, nem de que seja o relógio do instrumento em vez do serviço de agregação. O deslocamento de janela impede equivalência exata com a previsão de chuva horária; proximidade de segundos não comprova igualdade dos intervalos, mesmo quando os valores informados são zero.

## Decisão e critério de continuidade

- A04 está **implementado quanto ao mecanismo**, mas a viabilidade empírica continua condicionada a observações comparáveis. A hipótese de bloqueio temporal já documentada em C06 permanece sustentada pelo histórico mais recente.
- Na geração examinada há 45 capturas (15 por horizonte 24/48/72h), 54 grupos, 270 pares potenciais, todos pendentes, nenhum matched/missing; min_pairs=10 por modelo/horizonte/variável/estação. O primeiro alvo só pode ser avaliado em publicação com relógio >= 03/12 20Z (17h BRT). Não marcar ausências futuras como já verificadas. Quando maturar, reconciliar sampled=pending+matched+missing_observation; se não chegar observação compatível, registrar missing, não zero. Métricas ausentes até mínimo de pares.
- Não arredondar timestamps, interpolar chuva, substituir por precipitação estimada, afrouxar limiar de pares, ampliar para 6/12h, adicionar estação sem comparabilidade, ou deduzir habilidade/ranking. Manter retenção 7 dias e tetos. O piloto histórico A01 foi encerrado sem CSV bruto validado; não repetir consulta sem nova evidência e autorização.
- Próximo passo: examinar primeira publicação ordinária >=20Z e, depois, uma janela representativa de alvos maduros. Caso ausência persista, obter documentação técnica da semântica de datahora e dos intervalos da fonte ou observações brutas com cobertura e fronteiras verificáveis; testar em protocolo separado antes de alterar o pareamento. A05 e A10 seguem condicionados às respectivas evidências, sem forçar novas integrações.

Referências: [C06](C06_VERIFICACAO_PREVISOES_2026_12_02.md), [A01](A01_ENCERRAMENTO_SONDAGEM_2026_12_03.md), [checkpoint #91](https://github.com/guimig/criseclimatica/issues/91). Nenhum algoritmo, dado, cron ou critério alterado.
