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
| C03 | P0 | Suficiência separada do risco, expiração e interpretação textual sem falsa normalidade | PR #78 integrado; 484 testes na branch, UX e publicação real aprovados |
| C04 | P1 | Recuperar fontes oficiais, ou documentar bloqueios legítimos | PR #79 integrado; 486 testes na branch e publicação real aprovada; bloqueios externos documentados |
| C05 | P1 | Equivalência temporal/espacial e elegibilidade observacional | PR #80 integrado; 491 testes na branch e publicação aprovada |
| C06 | P1 | Verificação de previsões por horizonte e variável, amostras compactas | PR #81 integrado e publicado; 9 capturas reais, 54 grupos pendentes; viabilidade observacional a aprimorar |
| C07 | P2 | Eficiência, limites, segurança, recuperação, sem crescimento desnecessário | PR #82 integrado e publicado; 7.745.393 bytes, 50 JSON, sem alertas de limite |
| C08 | P2 | Contrato, notificações e recuperação do Telegram | PR Telegram #10 integrado; 65 testes e ciclo operacional real aprovados |
| C09 | P2 | Interface de suficiência, saúde das fontes, gráficos e testes visuais | PR #83 integrado; CI e UX aprovados; publicação pendente |
| C10 | P3 | Aceite e expansão condicionada à evidência de benefício | PR #85: aceite pós-publicação e sondagem histórica pontual; CI pendente |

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

## Retomada adicional — 02/12/2026

- C03: [publicação v5](https://github.com/guimig/criseclimatica/actions/runs/46921217904) aprovada, 487 testes combinados, nível final amarelo com requisitos completos no log real, IFC stale. Isso não demonstra ausência de perigo ou recuperação do instrumento.
- C04: [PR #79](https://github.com/guimig/criseclimatica/pull/79), e0475b6; [CI](https://github.com/guimig/criseclimatica/actions/runs/46921161792) 486 testes; [publicação](https://github.com/guimig/criseclimatica/actions/runs/46921777900) aprovada. Bloqueios externos permanecem.
- C05: [PR #80](https://github.com/guimig/criseclimatica/pull/80), f9fbfa5, [CI](https://github.com/guimig/criseclimatica/actions/runs/46921833645) 491 testes. [Publicação](https://github.com/guimig/criseclimatica/actions/runs/46922324459) a confirmar.
- C06: [PR #81](https://github.com/guimig/criseclimatica/pull/81); [CI inicial](https://github.com/guimig/criseclimatica/actions/runs/46922257578) falhou num teste que expirava pela avaliação e não pelo alvo. Teste corrigido; consulta de temperatura indexada. [Método](C06_VERIFICACAO_PREVISOES_2026_12_02.md). Reconciliado com C07, CI combinado obrigatório.
- C07: [PR #82](https://github.com/guimig/criseclimatica/pull/82), 58c44d3; [CI](https://github.com/guimig/criseclimatica/actions/runs/46922619597) aprovado; [orçamento](C07_ORCAMENTO_PUBLICACAO_2026_12_02.md). Conferir tamanhos reais antes de novos ajustes.
- C08: [PR Telegram #10](https://github.com/guimig/Telegram-criseclimatica/pull/10), validade efetiva e cobertura v5; testar CI e execução normal, sem teste de mensagem real. Sem mudança de cron/grupo.
- Próximo: confirmar C05/C07 produção e C06/C08 CI, avançar C09. C10 depende de amostras e fontes suficientes, não é ampliação automática.

## Retomada C06/C09

- C06: PR #81 integrado em 0b2b823; CI 46923583734 aprovou 503 testes Python, JS e build. Ainda falta verificar a publicação real, a captura prospectiva e maturação de pares. C05 publicação 46922324459 confirmada. C08 main 1b445ad com CI 46923414940 aprovado; execução real posterior pendente.
- C09: CI inicial 46923645380 rejeitou a referência fixa a um cache-buster antigo, não o comportamento meteorológico. Atualizado contrato para exigir versão sem congelar seu valor. Incluídos testes de carregamento sob demanda, tabela real de fixture, identidade e responsividade. Reconciliado com C06. Aguardar CI do head atualizado e UX.
- Checkpoint operacional: [issue #84](https://github.com/guimig/criseclimatica/issues/84).

## Retomada adicional — evidência de artefato C06

- [C06 publicação](https://github.com/guimig/criseclimatica/actions/runs/46923855945) aprovada; artefato 15630406969 auditado diretamente (51 JSON, zero identidades divergentes, 7.766.865 bytes). 9 capturas reais e 54 grupos pendentes. Histórico 5.978 registros; 305 chuvas horárias por estação, 0/28 alvos exatos por estação, ausência de temperatura CEMADEN local. Não inferir precisão. C10 acrescenta sondagem de endpoints históricos oficiais com janelas explícitas, sem imputar ou publicar observações não verificadas.
- [Telegram real](https://github.com/guimig/Telegram-criseclimatica/actions/runs/46924575227) aprovou 65 testes, modo real sem mudança relevante e 0 notificações; não comprova entrega de nova mensagem.
- C09 #83 integrado 7b9c165, CI 46924511285 e UX 46924511032 aprovados. C10 #85 reconciliado, requer CI e auditoria pública; ver [documentação](C10_ACEITE_OPERACIONAL_2026_12_02.md) e issue #84.

## Aceite C10 e próximos passos verificados — 02/12/2026

- PR #85 integrado d2cc72b; 511 testes, CI 46926499782 e CI main 46926822490 aprovados. [Publicação real 46926822468](https://github.com/guimig/criseclimatica/actions/runs/46926822468): build, deploy e auditoria SHA-256 de latest/system_health/forecast_verification aprovados na primeira tentativa. Artefato 15632675386: 51 JSON, 7.754.037 bytes, zero identidades divergentes. Todos os dez ciclos têm implementação integrada e publicada. Aceite técnico não equivale à recuperação completa das fontes ou à demonstração de desempenho.
- Sondagem Cemaden: acumulados históricos para os alvos 29/11 12Z e 02/12 12Z retornaram, respectivamente, Rainha 0,0/0,0, Porto Grande 0,6/0,0 e Centro 1,4/0,0 mm. Brutos paginados não retornaram (unexpected_status). Não são observações verificadas; nenhum par admitido. Feasibility: 0/28 alvos exatos por estação, 307 acumulados rolantes de 1h por estação e nenhuma temperatura local CEMADEN elegível; 9 capturas e 54 grupos pendentes.
- [C06.1 — sondagem CSV](C06_1_CEMADEN_HISTORICO_2026_12_02.md), PR #88, segunda consulta oficial delimitada, sem coleta recorrente. CI e produção pendentes.
- [C07.1 — contexto compacto](https://github.com/guimig/criseclimatica/pull/87) e [Telegram #11](https://github.com/guimig/Telegram-criseclimatica/pull/11), ambos em homologação. Estimativa baseada no artefato C09: transferência ordinária não compactada 1.538.693 → 51.495 bytes (−96,65%); economia real ainda não aferida. Integrar consumidor somente após produtor publicado e auditado.
- Issue #86: C10 registrou nova temperatura às 13h33m56s BRT, 25 °C, sem confirmação por flags; sete outras variáveis mantiveram 10h30m27s. Não afirmar recuperação integral. Manter investigação da estação e fontes oficiais.
- Retomada: #84 é o checkpoint operacional atualizado. Não ampliar território nem alterar os níveis de risco por automatismo.
