# Plano diretor V2 — 02/12/2026

Continuidade do C01–C10, cuja implementação foi publicada e teve aceite C10. Referência: #84 e #86. Foco Araquari, dados atuais, arquitetura estática, quatro estações com pesos iguais quando elegíveis, classificação consultiva. Não ampliar automaticamente escopo ou alterar portarias.

| Ciclo | Prioridade | Entrega | Estado inicial |
|---|---|---|---|
| A01 | P0 | Concluir #87, #88 e Telegram #11; auditoria e bytes reais | #87 integrado; confirmar publicação e demais PRs |
| A02 | P0 | Qualidade por leitura, elegibilidade, cobertura por variável | Primeira entrega em homologação |
| A03 | P0 | Validade comum, risco/requisitos/fontes, expiração | Pendente |
| A04 | P1 | Pareamento e verificação prospectiva, horizontes 6/12/24/48/72h condicionados | Depende de sondagem #88 e cobertura |
| A05 | P1 | Recuperação de fontes oficiais e IFC | Dependências externas, #86 |
| A06 | P1 | Resumo compacto, séries separadas e carregamento por aba | Pendente |
| A07 | P2 | Retenção por finalidade e tempo útil, limites e Actions | Pendente |
| A08 | P2 | Disponibilidade esperada vs efetiva, diagnóstico diário | Pendente |
| A09 | P2 | Qualidade e acessibilidade sem reformulação ampla | Pendente |
| A10 | P3 | Novas integrações condicionadas a benefício verificável | Condicionado |

Critérios: identidade íntegra, zero ausência como zero, zero flags desconhecidas como confirmadas, publicação habitual <=45min, redução >90% Telegram e >70% carga essencial (medir bytes), sem regressão nos gráficos ou notificações. Cada ciclo: branch, testes, PR, merge autorizado, publicação, auditoria de dados reais, rollback e checkpoint. Não inferir superioridade de modelos nem sucesso instrumental de workflow verde. Registrar apenas dados compactos, preservar segurança e frequência.

A01: PR #87 integrado em 87a4432; CI 46930218354, 514 testes; #88 CI 46928982040, 514 testes; Telegram #11 CI 46928921532, 70 testes. Integrar consumidor somente depois de validar contexto público do produtor. Publicação 46930588727 anterior a #87: 43 JSON, 7.372.492 bytes, 12/20 localidades Open-Meteo, 9 capturas e 54 grupos, sem pares suficientes. Auditoria dos três produtos aprovada. 
A02: ver [nota](A02_QUALIDADE_INSTRUMENTAL_2026_12_02.md). 

## Atualização consolidada em 03/12/2026 — 12h07 BRT

Preservada a tabela inicial acima como registro do planejamento original; o quadro abaixo é o estado de execução, com links de evidência. O [checkpoint #91](https://github.com/guimig/criseclimatica/issues/91) contém o diário detalhado de commits, testes, publicações e bloqueios.

| Ciclo | Situação comprovada / pendência |
|---|---|
| A01 | Encerrado: tentativa única histórica CEMADEN sem CSV válido/pares elegíveis, mecanismo removido (#98); Telegram compacto em operação (#11/#12). [Nota](A01_ENCERRAMENTO_SONDAGEM_2026_12_03.md). |
| A02 | Integrado #89; qualidade por variável e veto a BME desconhecido/rejeitado; não implica calibração. |
| A03 | Observatório #90 e Telegram #12 publicados/homologados em operação ordinária; relógios e política de risco consultivo preservados. |
| A04 | Ainda imaturo na geração 12h07: 36 capturas, 54 grupos, 216 sampled/pending, nenhum matched/missing. Primeiro alvo 15h BRT, maturação após 17h BRT. Não afrouxar pareamento. |
| A05 | Dependência instrumental e de provedores. #86: 8/8 variáveis recentes, flag de calibração BME ausente, chuva 24h incompleta (1.285/1.440 min validados em 12h07); Defesa Civil SC indisponível, INMET chuva não configurado. |
| A06 | Aceite técnico concluído #97, #99–#104; 80,47% redução essencial, 50,86% home com gráficos, 85,54% Visão geral, sobre JSON da mesma geração. [Nota e evidências](A06_DISTRIBUICAO_DADOS_2026_12_02.md). Benchmark HTTP/latência não realizado. |
| A07 | #92 retenção de contingência publicada; #105 retenção por finalidade de bins IFC integrada em ded1830, CI de PR 47134726107 (536 testes Python e equivalência de gráficos), publicação 47135083355 ainda pendente nesta fotografia. Retenção de screenshots por categoria em homologação. [Nota](A07_RETENCAO_CONTINGENCIA_2026_12_02.md). |
| A08 | #93 publicado e auditado; 3/3 slots fechados desde início da nova cadência na geração 12h07; não representa uptime. |
| A09 | #96 publicado e aprovado em CI/UX, regressões testadas nos ciclos A06. |
| A10 | Expansão não autorizada automaticamente: depende de benefício e comparabilidade; não criar nova base ou fonte sem evidência. |

Meta Telegram >90% atingida por comparação de payloads reais (1.761.752 B legado integral+episódios vs 49.699 B contexto+manifesto+episódios, ~97,18% de redução antes de compressão HTTP). A06 essencial >70% atingida. Sem confirmação de qualidade física, pareamento ainda sem amostra madura e limitação de benchmark externo, não afirmar aceite instrumental, superioridade de modelos ou confiabilidade meteorológica universal. Próximo: homologar A07b e política dos artefatos, continuar A04 após maturação em coleta ordinária e A05 com responsáveis, A10 conforme evidência. Preservar regras, pesos, fontes, cron, segredos e destinatários. Não repetir sondagem histórica já encerrada.

### Complemento de aceite — 03/12/2026, 14h03 BRT

- A07b #105 publicado e homologado: 4.410/4.410 registros anteriores elegíveis preservados sem alterações; 1.582 bins expirados conforme política. Publicação 47135083355 e coleta ordinária 47157332808 aprovadas. A07c #106 CI/UX aprovados no head adca0f6; artefato 15738527961 confirma retenção de 3 dias. Evidências completas na [nota A07](A07_RETENCAO_CONTINGENCIA_2026_12_02.md).
- Coleta ordinária 14h03m36s: 54 JSON/8.366.159 B, 6/6 produtos auditados, 7/7 slots fechados, Open-Meteo 20/20, histórico multifontes 4.428/6.000 registros. Não representa cobertura meteorológica integral ou uptime contínuo.
- A04: 45 capturas, 54 grupos, 270 pares potenciais sampled/pending, 0 matched/0 missing. Primeiro alvo às 15h BRT; maturação somente após 17h BRT. Sem pontuação antecipada.
- A05: 8/8 variáveis IFC recentes, temperatura/umidade/pressão ainda desconhecidas quanto à qualidade instrumental (flag bme_cal_ok ausente). Chuva 24h: 1.385/1.440 minutos validados, incompleta; janelas de 1h e 3h completas, 6/12/24h incompletas. Nenhuma nova consulta extraordinária ou intervenção instrumental. Ver #86.

A06 e A07b aceitos tecnicamente. A07c aguarda integração do PR #106 com este complemento. A04/A05/A10 permanecem condicionados às evidências descritas; não ampliar o sistema apenas por falta de outras tarefas de desenvolvimento.

## Aceite técnico consolidado — 03/12/2026, 15h17m36s BRT

Base revisada: merge #107, `be643ed46c289fb570fa498bf670ab71ac81a456`. [CI pós-merge 47171539020](https://github.com/guimig/criseclimatica/actions/runs/47171539020) aprovado; [publicação 47171538891](https://github.com/guimig/criseclimatica/actions/runs/47171538891) build/deploy/audit success, 6/6 digests na primeira tentativa. [Artefato 15757713099](https://github.com/guimig/criseclimatica/actions/runs/47171538891/artifacts/15757713099) examinado localmente; SHA256 conferido. 54 JSON/8.391.209 B de 48 MB; 34 produtos JSON de topo com publication_at igual à geração; classificação integral, resumo e contexto Telegram exatamente iguais. Open-Meteo 20/20, recuperação da indisponibilidade transitória de 8/20 na geração 15h12; fallback ECMWF preservou as quatro variáveis locais naquela geração. Histórico multifontes 4.451/6.000 (307 bins finos e 4.144 demais), sem saturação; 9/9 slots fechados, não uptime.

| Ciclo | Aceite atual e pendência |
|---|---|
| A01 | Encerrado quanto ao software, recuperação histórica sem pares validados; Telegram compacto homologado. |
| A02 | Publicado; flags desconhecidas não entram em estatísticas confirmadas; calibração física pendente em A05. |
| A03 | Publicado e homologado: identidade e validade consultiva, consumidor Telegram. [Nota de expiração operacional](A03_CONTRATO_CLASSIFICACAO_2026_12_02.md): duas recusas por candidato vencido, recuperação após nova publicação; não flexibilizar automaticamente. |
| A04 | Mecanismo implementado; [viabilidade empírica condicionada](A04_VIABILIDADE_OBSERVACIONAL_2026_12_03.md). 45 capturas/54 grupos/270 pendentes; 0/84 alvos-estação exatos no histórico de sete dias e zero temperatura local reportada. Primeira maturação 17h BRT. Não equiparar proximidade temporal a pares. |
| A05 | Dependência externa (#86): 8/8 últimas leituras IFC simultâneas, bme_cal_ok ausente, 0 variáveis BME confirmadas; janela móvel 24h com 1.390/1.440 min validados, incompleta; Defesa Civil SC indisponível e INMET horário não configurado. |
| A06 | Homologado; metas de bytes de JSON atingidas. Sem medição de latência HTTP. |
| A07 | Encerrado tecnicamente: #92/#105/#106 integrados, publicados e auditados. [Nota A07](A07_RETENCAO_CONTINGENCIA_2026_12_02.md). |
| A08 | Publicado; cadência nominal monitorada sem inferir uptime. |
| A09 | #96 e #107 homologados, [A09b](A09B_SINTESE_COMPACTA_2026_12_03.md) publicado, #72 encerrado por substituição. |
| A10 | Condicionado a benefício e comparabilidade comprovados; não ampliar automaticamente. |

O aceite do desenvolvimento não encerra as dependências observacionais. O limite de qualidade física do IFC, disponibilidade externa, desempenho dos modelos, latência de rede e entrega de novas mensagens Telegram não foi resolvido ou provado por esta auditoria. Próximas ações: examinar geração ordinária após maturação A04; acompanhar #86 sem intervenção instrumental; considerar A10 somente mediante nova evidência. Não iniciar refatoração ou coleta adicional para preencher a espera. Registro permanente: #91.

## Aceite consolidado — 07/12/2026, 15h03m14s BRT

Base funcional `133a57ce6ec4b7db7c17a311e0d6215beb5adbe2`, merge #111. [Publicação pós-merge 47867283671](https://github.com/guimig/criseclimatica/actions/runs/47867283671) às 13h38m07s e três coletas ordinárias posteriores aprovadas. [Publicação 47885478457](https://github.com/guimig/criseclimatica/actions/runs/47885478457) às 15h03m14s: 6/6 produtos auditados na primeira tentativa; [artefato 16088914803](https://github.com/guimig/criseclimatica/actions/runs/47885478457/artifacts/16088914803), SHA256 `601023ecf746b538071ae31af1843277f5507a7fa1405959364ad0a6bbd48ecc` conferido. 54 JSON/9.277.603 B (48 MB de teto), Open-Meteo 20/20 localidades, histórico multifontes 4.722/6.000 registros, sem conflitos, 200/201 slots fechados (99,50%, não uptime). Classificação consultiva idêntica nos três produtos integral/compacto/Telegram, marcador A03b preservado.

| Ciclo | Estado na data de corte |
|---|---|
| A01 | Aceite técnico concluído; tentativa histórica única sem CSV válido, não repetir automaticamente. |
| A02 | Controle de qualidade em produção; confirmação física do instrumento segue dependente de A05. |
| A03 | #109 / A03b publicado, [nota de aceite](A03B_DESEMPATE_VALIDADE_2026_12_03.md); prazo de atualização distinto do prazo da evidência, nível mais alto obrigatório e consumidor sem reclassificação. Telegram #13, main b2711a7, 74 testes e ciclos ordinários aprovados. Não é teste de entrega de mensagens. |
| A04 | Mecanismo implementado e em operação. 189 capturas, 54 grupos, 1.131 pares potenciais, 648 maduros sem observação comparável, 483 pendentes, 0 válidos; [diagnóstico e piloto preservado](A04_VIABILIDADE_OBSERVACIONAL_2026_12_03.md). Dependência externa, não avaliar desempenho. |
| A05 | Dependência externa (#86): 8/8 últimas leituras às 14h59m45s; chuva 24h 1.435/1.440 min validados, incompleta; flag bme_cal_ok ausente, 0 confirmados T/UR/P; Defesa Civil SC indisponível, INMET chuva não configurado. |
| A06 | Aceite técnico anterior preservado; metas de redução de bytes de JSON atingidas; sem benchmark de latência HTTP. |
| A07 | Aceite técnico anterior preservado, armazenamento dentro dos limites. |
| A08 | #110 / [A08b publicado](A08B_CONFIABILIDADE_PUBLICACAO_2026_12_07.md); regressão de retenção INMET e diagnósticos de entrega homologados em testes. Aguardar ocorrência natural equivalente para avaliar o comportamento de falha em produção, não induzi-la. |
| A09 | #107 e #111 publicados; [A09c](A09C_RESUMO_VERIFICACAO_2026_12_07.md) resume pares e limitações, preserva tabela completa. |
| A10 | Não iniciar expansão sem benefício, disponibilidade e comparabilidade demonstrados. |

Encerramento técnico do V2, ressalvadas dependências externas de A04/A05 e aceites condicionais, não significa ausência de defeitos ou validação meteorológica universal. Próximas ações são receber arquivo bruto com semântica/cobertura documentadas, obter esclarecimento instrumental, acompanhar a ocorrência natural de falhas e reavaliar A10 apenas com evidência. Preservar o recorte mínimo de três previsões do primeiro alvo no documento A04 como evidência da investigação, não como ampliação da retenção operacional. Não criar novas funcionalidades só para manter o ciclo de desenvolvimento. Diário permanente: [#91](https://github.com/guimig/criseclimatica/issues/91).
