# C10 — aceite operacional e decisão fundamentada de expansão

O foco permanece Araquari. Não acrescentar novos fornecedores ou critérios de risco até haver evidência de benefício e comparabilidade. C10 inicia pelo aceite real, não por expansão territorial automática.

## Evidência de linha de base

Publicação C07 [46922739452](https://github.com/guimig/criseclimatica/actions/runs/46922739452), 02/12/2026 às 13h16 BRT: 50 JSON, 7.745.393 bytes não compactados; nenhum produto próximo do limite individual. Multisource 2.889.015 bytes, dashboard 1.517.673 bytes. IFC stale, Defesa Civil indisponível, INMET horário não configurado; Cemaden e Open-Meteo disponíveis. A publicação foi aprovada; isso não comprova todas as integrações nem ausência de risco. C06 integrado (#81) com 503 testes combinados; a primeira amostra prospectiva e os pares posteriores ainda precisam ser observados.

## Aceite operacional

Após validação staged, calcular digest SHA-256 dos três produtos compactos latest.json, system_health.json e forecast_verification.json. O job pós-deploy, sem segredos e sem novo agendamento, confere bytes públicos contra o mesmo artefato com no máximo quatro tentativas. Não baixa história bruta, não gera arquivos adicionais e não trata resultado do deploy como comprovação de entrega por CDN. Falha de verificação marca apenas a etapa de aceite, não desfaz o deploy. Não comprova a entrega de todos os arquivos nem a qualidade meteorológica: amostra operacional explícita.

O log de preparação registra os seis grupos estação/variável, número de registros elegíveis, primeira/última observação e quantos alvos UTC 00/06/12/18 da janela móvel de sete dias são compatíveis com o C06 (chuva fim exato, temperatura até 5 min, exclui conflitos; alvo amadurecido há 2h). Não substitui métrica de desempenho nem prova falha instrumental; os dados arquivados podem ser incompletos, inclusive por limite de retenção. As contagens não são armazenadas em outro JSON.

## Gate antes de expansão

1. Concluir C09 e confirmar entrega pública de C06/C09; observar o bot em ciclo normal com versão nova.
2. Confirmar que há capturas reais e pares prospectivos válidos; publicar métricas somente conforme mínimo de 10 pares, não como ranking. Usar as oportunidades históricas para identificar se o protocolo amostral é viável, sem aproximar chuva horária indevidamente.
3. Levantar causa de atraso da estação IFC junto a responsáveis e confirmar documentação/credenciais legítimas de INMET, Defesa Civil e Epagri. Sem flexibilizar sensores, burlar acesso ou inventar observação.
4. Se ampliar, justificar qual variável ou cobertura ausente o novo produto supre, período, território, qualidade, custo/retentiva e validação independente; não modificar pesos ou classificação com base em um piloto curto. Caso não haja evidência, manter escopo.

Rollback: reverter este commit remove o aceite adicional, não afeta coleta, risco, arquivos publicados, periodicidade ou históricos. 
