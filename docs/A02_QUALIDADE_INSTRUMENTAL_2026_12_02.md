# A02 — separar atualidade, flags e elegibilidade

Amostra de produção 46930588727 (14h05 BRT): IFC disponível por pelo menos uma leitura recente; temperatura 0 confirmadas/105 desconhecidas/57 rejeitadas; umidade e pressão 0/104/57. Classificação amarelo, 8 requisitos disponíveis, Open-Meteo 12/20 localidades. Os números são contagens do processamento de séries e último registro, não contagem de instantes únicos.

Primeira entrega: por ponto termohigrométrico `instrument_quality=confirmed|unknown`, rejeitado removido e memória de veto mantida. Confirmação indica flags na janela de cinco minutos, não calibração metrológica independente. Dados legados sem flag são desconhecidos, não certificados retroativamente. Série histórica e tooltip distinguem qualidade; estatística local e derivados termohigrométricos (extremos, ponto de orvalho, índice de calor e tendência de pressão) usam somente pontos com flags conferidas; dados desconhecidos permanecem consultáveis. Compatação de 30 min só confirma grupo quando todos os pontos são confirmados. Não modifica chuva, vento, pesos iguais ou limiares de risco. Diagnóstico acrescenta oito referências por variável, atualidade e qualidade. Estado geral disponível continua compatível com contrato v1.

Próximo: CI/UX, integração, verificar artefato real e leitura por variável, auditoria dos demais derivados e veto histórico (especialmente agregados antigos). Dependência física #86 permanece. Rollback: revert do PR; nenhum novo segredo, mudança instrumental ou alteração de cron.

Veto tardio também remove amostras históricas de 5 min e, conservadoramente, o agregado de 30 min que pode contê-las, inclusive se a consulta atual falhou. Teste de preservação da memória negativa e rótulos dos gráficos. A origem do instrumento não foi alterada.
