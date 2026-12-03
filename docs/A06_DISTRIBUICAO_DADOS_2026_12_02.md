# A06 — distribuição em camadas (primeira etapa: produtor)

## Medição de referência
Artefato 15634319069 (14h12 BRT): dashboard.json 1.573.740 B; síntese 1.390.031 B; observation_history interna 890.803 B (924 chuvas 1h e 924 chuvas 24h Cemaden, 1.126 registros IFC); campus_history interna 364.970 B, exatamente igual ao histórico de campus_station.json; forecast_series 18.127 B. observation_history.json externo 191.472 B. Os números internos são reserialização compacta, não bytes de transferência HTTP.

## Primeira entrega
Novo dashboard_summary.json é uma projeção exata do dashboard sem três séries pesadas: forecast_series, synthesis.observation_history e synthesis.campus_history. Não altera a classificação, as observações atuais, avisos, estatísticas nem janelas de chuva. Tipo distinto, flag no manifesto, identity e marcador explícito de séries ausentes (não são zero nem vazias). Validação staged compara toda a projeção; auditoria pós-deploy confere seu digest. Limite 1 MB, sem novo histórico persistido nem requisição externa. O dashboard legado permanece completo até migração dos consumidores. Este PR ainda não altera transferência do navegador, e tem custo transitório do resumo adicional.

## Continuidade (somente após A02/A03 homologados)
1. Confirmar produto real e medir bytes; meta do primeiro conteúdo essencial >=70% de redução em relação a dashboard completo.
2. Carregar manifesto e resumo (se flag presente), renderizar informações essenciais, identificar gráfico pendente, hidratar séries da mesma geração de modo independente; preservar fallback legado e falha segura. Não permitir mistura de gerações ou exibir ausência de séries como ausência de observações.
3. Preferir observation_history.json e campus_station.json já existentes, e um recorte exclusivamente necessário das referências IFC antigas; evitar publicar outro arquivo de histórico integral. Validar igualdade de séries para 24/72/168/240 h, chuva e vento/temperatura, mesmos tooltips e filtros. Manter painel completo disponível até migração de consumidores; avaliar remoção de duplicação apenas depois.
4. Reorganizar Dados e fontes por aba ativa, cache por identidade, sem recarregar produtos iguais; medir primeiro conteúdo, bytes, requests, desktop/mobile, offline e cache misturado. 
Rollback: revert produtor antes da migração, ou consumidor primeiro após migração. Não alterar cron, risco, pesos, fontes ou retenção.

## A06.1 — leitor compacto da síntese detalhada

A síntese em Dados e fontes não utiliza as três séries omitidas; a primeira migração limita-se a este componente. Após ler o manifesto, consulta o resumo quando a flag e identidade estão presentes. Verifica versão, tipo, identidade, origem, ausência declarada das séries e identidade da classificação; se a projeção falhar, tenta o dashboard integral da mesma geração. Não hidrata séries, não substitui classificação, não apaga a última leitura válida. Os gráficos da página inicial continuam no produto integral. Testes de contrato e navegador; medir bytes e confirmar produção antes de migrar gráficos. Revert deste PR restaura o leitor integral sem modificar o produtor.

## A06.2a — produtor de séries conservador

O contrato dashboard_series.json mantém forecast_series integral, as quatro séries IFC efetivamente lidas por getChartSeries (temperatura, vento médio, rajadas, chuva 1h) e fallback normalizado IFC com os sete campos utilizados. A reconstrução de chuva e registros regionais continuam no resumo; observation_history.json externo continua fonte dos pontos Cemaden/METAR. Não replica os registros Cemaden internos nem baixa novas fontes; não corta o fallback com base em uma única amostra. Ausência, zero, ordem, qualidade instrumental, janelas e extremos não sofrem transformação. Identidade e flag próprias; igualdade exata da projeção no validador, digest na auditoria pós-deploy, teto de 2 MB dentro do orçamento global existente. O produto é regenerado, sem novo histórico persistido.

Prova anterior registrada na issue #91 (144 comparações sobre dados reais, redução conservadora ~52,3% com histórico externo). CI compara via getChartSeries o artefato offline e casos densos/vazios em todos os períodos, variáveis e modos. Custo transitório de um produto adicional até a migração dos consumidores; o dashboard integral permanece intacto. Antes de migrar home: medir bytes do produto real, preservar estado de hidratação e assegurar identidade das três fontes (manifesto/resumo/séries, mais histórico externo); testar falha, cache misturado, seleção e atualização. Rollback: revert produtor enquanto nenhum consumidor depende dele; depois, primeiro revert consumidor. Não confundir redução de JSON com bytes HTTP/tempo de carregamento.
