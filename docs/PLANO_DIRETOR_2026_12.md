# Plano diretor de aprimoramento — dezembro de 2026

## Diretrizes

Araquari é o foco; preservar GitHub Pages, atualização de 30 minutos, quatro estações com pesos iguais entre observações elegíveis, separação de observação/previsão/aviso e classificação consultiva. Não produzir falsa normalidade, chuva zero por ausência ou totais completos a partir de parciais. Não ampliar indiscriminadamente armazenamento ou território.

## Linha de base (02/12/2026)

- Main auditada: a41dca92cfe4621b6b9af4e0cb2ded42872f2415.
- [Publicação 11h03 BRT](https://github.com/guimig/criseclimatica/actions/runs/46897652420): 475 testes Python e validações JS; Open-Meteo 20/20, Cemaden disponível, IFC disponível com 20/1440 minutos de chuva validada em 24h, flags termohigrométricas 0 confirmadas/108 desconhecidas/77 rejeitadas por variável, Defesa Civil indisponível, INMET chuva recente não configurada. O log antigo exibia suggested_level da camada anterior, não é prova do nível v4 efetivamente publicado.
- [Telegram 11h10 BRT](https://github.com/guimig/Telegram-criseclimatica/actions/runs/46899501020): 62 testes; modo real, zero notificações relevantes, não comprova novo envio.
- Nenhuma alteração de regra institucional autorizada pela auditoria técnica.

## Etapas e critérios

| Ciclo | Prioridade | Entrega/aceite | Estado inicial |
| --- | --- | --- | --- |
| C01 | P0 | Diagnóstico por fonte, requisitos ausentes, histórico diário limitado, contrato e validação | PR #76 integrado; 480 testes e publicação real aprovados |
| C02 | P0 | Causas das lacunas IFC, sondagem bruta/agregada, flags, recuperação sem afrouxar critérios | PR #77 integrado; 483 testes e publicação real aprovados; estação permanece desatualizada |
| C03 | P0 | Suficiência separada do risco, expiração e interpretação textual sem falsa normalidade | PR #78 integrado; 484 testes na branch e UX aprovados; verificar publicação |
| C04 | P1 | Recuperar fontes oficiais, ou documentar bloqueios legítimos | PR #79 em homologação; bloqueios externos documentados |
| C05 | P1 | Equivalência temporal/espacial e elegibilidade observacional | Primeira entrega em homologação |
| C06 | P1 | Verificação de previsões por horizonte e variável, amostras compactas | Pendente |
| C07 | P2 | Eficiência, limites, segurança, recuperação, sem crescimento desnecessário | Pendente |
| C08 | P2 | Contrato, notificações e recuperação do Telegram | Pendente |
| C09 | P2 | Interface de suficiência, saúde das fontes, gráficos e testes visuais | Pendente |
| C10 | P3 | Expansão analítica/territorial condicionada à evidência de benefício | Pendente |

## C01 — contrato e retomada

`data/system_health.json`: diagnóstico operacional, 18 produtos, status originais normalizados, relógio de avaliação distinto do relógio de tentativa quando informado pela fonte, última consulta bem-sucedida conhecida, referência original e idade quando disponíveis, cobertura de produtos quantificáveis, sequência de publicações com falha, requisitos faltantes do classificador final. Históricos de 30 dias locais agregados por fonte e status; contam publicações, não chamadas HTTP. Limite de 350 kB. Sem dados brutos ou mensagens de erro externas. Fixture não alimenta histórico operacional. Perda do histórico diagnóstico é explicitamente marcada, sem bloquear as demais fontes. Ainda não mede latência individual ou comprova a origem de falhas de rede; complementar em C02/C04/C07. Interface em C09, acesso direto ao JSON após implantação.

Próxima etapa: confirmar CI e publicação do PR C01, verificar JSON e nível final no log; depois C02 com sondagem de limites e lacunas, flags e diagnósticos específicos. Reversão: revert do commit do ciclo, sem apagar histórico meteorológico; arquivo diagnóstico é aditivo.

## C02 — recuperação e diagnóstico instrumental (02/12/2026)

- C01: PR #76 integrado em a43777a, [CI](https://github.com/guimig/criseclimatica/actions/runs/46918835900) aprovou 480 testes Python, JS e build sintético. [Publicação iniciada](https://github.com/guimig/criseclimatica/actions/runs/46919355048), ainda não certificada ao preparar este ciclo.
- Sondagem real do CI às 12h48 BRT: última amostra original retornada 10h30m27s BRT; cadência predominante 5 s entre amostras consecutivas, mas lacunas e agregados com 1–60 amostras por bloco. Rain_increment e bme_cal_ok sem amostras; rain_total, rain_daily e rain_suspects_total presentes. Flags bme_stale/humidity_valid/bme_consec_fails exibiram períodos explícitos de invalidade; não se confunde falta de calibração confirmada com falha comprovada. Atraso observado pode depender da transmissão ou recuperação na API; não prova causa física.
- Diagnóstico: contagens, limites atingidos, primeiro/último timestamp, maior lacuna, margens e idade por chave; sem armazenar telemetria bruta. Sondagem com mesmo período/limites 300 e 1000 e duas metades para separar truncamento de ausência de dados.
- Correção: flag de suspeita ausente não é mudança comprovada. Falta de evidência continua impedindo validação do bloco, mas pode ser recuperada; mudanças observadas continuam com veto duro. Vetos antigos combinados preservados por prudência. Uma consulta de reparo existente pode recuperar até três lacunas elegíveis adjacentes sem aumentar teto de chamadas ou enfraquecer critérios. Flags termohigrométricas agora registram ausências e negatividades individualmente.
- Próximo: confirmar CI, logs da sondagem segmentada, merge e primeira publicação. Verificar resultado real C01/C02. Persistindo atraso/flags ausentes, encaminhar aos responsáveis pela estação para diagnóstico de firmware, transmissão e calibração. C03: rever expiração de avisos de validade incerta e negações por cláusula, separar suficiência da classificação sem mudar regras institucionais. Reversão: revert do commit C02; formato atual é aditivo, histórico de vetos permanece.

## Retomada consolidada — 02/12/2026

- C01: [PR #76](https://github.com/guimig/criseclimatica/pull/76), a43777a; [publicação real](https://github.com/guimig/criseclimatica/actions/runs/46919355048) aprovada. Log exibe classificação final e requisitos faltantes.
- C02: [PR #77](https://github.com/guimig/criseclimatica/pull/77), 8fbbe76; [CI](https://github.com/guimig/criseclimatica/actions/runs/46919749817) 483 testes; [publicação real](https://github.com/guimig/criseclimatica/actions/runs/46920423547) aprovada. Sondagem: 300 vs 416 vs 226+190=416, maior lacuna interna 496s. Última telemetria original com ~142 min de atraso na sondagem. Produção posterior: consulta bruta de uma hora sem amostras, nenhuma lacuna reparada; não se presume causa física nem se afrouxam critérios. Encaminhamento ao responsável pela estação.
- C03: [PR #78](https://github.com/guimig/criseclimatica/pull/78), 391fce6, [CI](https://github.com/guimig/criseclimatica/actions/runs/46920342069) 484 testes na branch independente, [UX](https://github.com/guimig/criseclimatica/actions/runs/46920342075) aprovada. [Publicação](https://github.com/guimig/criseclimatica/actions/runs/46921217904) a confirmar. Ver [metodologia v5](C03_CLASSIFICACAO_V5_2026_12_02.md).
- C04: [PR #79](https://github.com/guimig/criseclimatica/pull/79) independente, CI a confirmar. Não equivale à recuperação das fontes.
- C05: [equivalência observacional](C05_EQUIVALENCIA_OBSERVACIONAL_2026_12_02.md), primeira entrega. Verificar CI e publicar; completar metadados externos quando disponíveis.
- Próximo C06; retomar C04/C05 pelos PRs abertos, conferir a versão real publicada e não inferir sucesso de uma fonte a partir de workflow verde.
