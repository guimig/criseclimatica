# A01 — encerramento da tentativa histórica única (03/12/2026)

A tentativa foi executada em 02/12/2026, após a auditoria pública da [execução 46949580157](https://github.com/guimig/criseclimatica/actions/runs/46949580157), commit bf5737e. O guard emitiu no_previous_attempt às 19:20:39 UTC, reservou a tentativa no [artefato 15643735778](https://github.com/guimig/criseclimatica/actions/runs/46949580157/artifacts/15643735778) e a consulta terminou às 19:21:22 UTC, com código 1 informacional (não falha da publicação). Artefato sujeito à retenção original de 7 dias; nenhuma alteração de retenção.

| Alvo UTC | Agregado | Série bruta |
|---|---|---|
| 2026-11-29 12:00 | Indisponível/inválido nas três estações | invalid_csv |
| 2026-12-02 12:00 | 0,0 mm informado nas três estações | invalid_csv |

Estações 420130701A, 420130702A e 420130704A: nenhum registro bruto ou fronteira confirmada e 0/6 pares elegíveis. Zero informado não demonstra zero observado. Não incorporar aos indicadores de desempenho de previsão ou classificação de risco. O diagnóstico posterior attempt_already_reserved confirmou o bloqueio de repetição. A04 segue dependente de observação instrumental comparável.

O mecanismo temporário de reserva e a chamada automática são removidos do workflow; o script de sondagem diagnóstica manual permanece, sem nova tentativa autorizada. O código do guard e seus testes anteriores permanecem no histórico Git. A auditoria pública dos produtos continua; a permissão adicional actions: read do job audit deixa de ser necessária. Não alterar cron, segredos, pesos, nível consultivo ou retenção. Referência: [checkpoint #91](https://github.com/guimig/criseclimatica/issues/91#issuecomment-7378084679).
