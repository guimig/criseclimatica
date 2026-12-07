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

## Maturação e preservação do piloto mínimo — 07/12/2026

[Publicação 47885478457](https://github.com/guimig/criseclimatica/actions/runs/47885478457), geração 18:03:14Z (15h03m14s BRT), [artefato 16088914803](https://github.com/guimig/criseclimatica/actions/runs/47885478457/artifacts/16088914803) SHA256 `601023ecf746b538071ae31af1843277f5507a7fa1405959364ad0a6bbd48ecc`; `data/forecast_verification.json` SHA256 `5a7db2dbe021becfba8dd1144bc20e0d2a6644939d2fd7013a6a858ee0cceb0f`, ambos conferidos offline. Continuidade desde 02/12 16:19:22Z; 189 capturas, 108 maduras, 54 grupos. Todas as métricas nulas, todos insufficient_pairs. Contagens:

| Antecedência | Potenciais | Maduros sem observação comparável | Válidos | Pendentes |
|---|---:|---:|---:|---:|
| 24h | 378 | 288 | 0 | 90 |
| 48h | 378 | 216 | 0 | 162 |
| 72h | 375 | 144 | 0 | 231 |
| Total | 1131 | 648 | 0 | 483 |

16 alvos maduros distintos (96 requisitos de observação por estação/variável/alvo, não 648 falhas independentes). No histórico da publicação anterior de 13h03, 340 horários distintos de chuva reportada, 338 comuns às três estações; 89 horários comuns com valores distintos. As distâncias mínimas para os 16 alvos coincidem entre as três estações (0 exatos; 14 até 60s; 16 até 5min). Isso sugere relógio de referência comum no serviço de acumulados, não demonstra a semântica da janela física. Temperatura CEMADEN local reportada não encontrada no histórico examinado. Não alterar critérios.

### Evidência mínima preservada para o piloto

A janela operacional de sete dias é móvel. Para que a primeira investigação não dependa da permanência do artefato de Actions, transcrevemos exclusivamente as três capturas originais do primeiro alvo, sem ampliar a base pública ou a retenção. Identidade: location_id=araquari; target_at=2026-12-03T18:00:00Z; horizon_hours=24; saved_at=2026-12-02T16:19:22Z; model_run_at=null para as três. Antecedência da captura, não da rodada; valores de precipitação horária referidos ao intervalo 17–18Z.

| model (id original) | collected_at UTC | precipitation_mm | temperature_c |
|---|---|---:|---:|
| best_match | 2026-12-02T16:16:40Z | 0.0 | 22.4 |
| ecmwf_ifs025 | 2026-12-02T16:19:20Z | 0.0 | 22.9 |
| ncep_gfs_global | 2026-12-02T16:19:21Z | 0.1 | 19.4 |

Fonte: primeiras três linhas de captures do JSON identificado por hash acima, valores exatamente como publicados. Não reconstruir retrospectivamente a previsão. Não importar esta tabela como verdade observada, nem utilizá-la como avaliação representativa, ranking ou insumo de risco.

### Condição de retomada externa

Obter arquivo bruto oficial de pluviometria SC/Araquari, dezembro/2026 (Mapa Interativo CEMADEN ou exportação histórica legitimamente disponibilizada na PED), com registros e metadados originais. Piloto: 420130701A (Rainha), 420130702A (Porto Grande), 420130704A (Centro), 03/12 17–18Z (14–15 BRT), incluindo fronteiras. Registrar hash do arquivo, unidade, fuso, tipo de registro (incremento, contador ou agregado), convenção do timestamp, frequência esperada, lacunas/duplicatas, flags e cobertura; somente reconstruir uma hora se a equivalência temporal e a qualidade forem demonstradas. Não inferir zero por ausência, somar janelas móveis ou arredondar o horário. Se o piloto confirmar comparabilidade, avaliar os alvos 03/12 18Z; 04–06/12 00/06/12/18Z; 07/12 00/06/12Z, condicionados à disponibilidade das previsões originais. A transcrição acima preserva somente o primeiro alvo. Preservar originais fora do Git; não criar base extensa. Para temperatura, requerer referência observacional local elegível separada. Sem arquivo bruto identificado, não desenvolver parser baseado em esquema presumido, repetir a sondagem A01 ou automatizar confirmação humana. O A04 permanece condicionado, mesmo com A09c publicado.
