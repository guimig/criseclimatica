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

## Evidência adicional do artefato C06 e teste de viabilidade
Artefato GitHub Pages 15630406969 da execução 46923855945 (publicação 2026-12-02T16:19:22Z): baixado e inspecionado localmente, 51 JSON e 7.766.865 bytes; todos com publication_at idêntico. 9 capturas (3 modelos x 3 horizontes), 54 grupos pendentes, nenhum par observado. 5.978 registros normalizados, zero conflitos; 305 observações horárias rolantes de chuva por cada uma das três estações CEMADEN, mas zero coincidências com 28 alvos UTC 00/06/12/18 em sete dias. Uma observação por estação tinha fim em hora inteira fora da grade. Nenhuma temperatura local elegível no histórico; as três estações na publicação mostram sensores 10 (chuva) e 240 (intensidade), não 60 (temperatura). A datahora do produto de acumulados recentes é mantida como informada; não se presume relógio instrumental nem se arredonda janela.

A [especificação oficial PED Swagger 2.0.2](https://sws.cemaden.gov.br/PED/api/ui/swagger.json) documenta `/pcds-acum/acumulados-historicos` com data de referência explícita, município IBGE e código opcional da estação; `/pcds/pcds-dados-pg` permite intervalo delimitado, rede, sensor e paginação. [Cemaden — pluviômetros automáticos](https://www2.cemaden.gov.br/pluviometros-automatico/) descreve transmissão de 10 min em chuva e 60 min sem chuva; dados brutos podem conter inconsistências. Não se presume significado de códigos de qualidade nem completude a partir de zero informado. Não se calcula chuva horária por simples arredondamento.

Sondagem única na introdução do script no push main, após auditoria pública e orçamento anterior de requisições: dois alvos históricos (29/11 12Z, referência próxima com chuva 1,2 mm no Centro; 02/12 12Z, contraste), somente Araquari IBGE 4201307, sensor 10, até três páginas por alvo, até oito solicitações PED no total. Não redireciona JWT, não imprime payload/segredos, não persiste dados brutos, não introduz novo agendamento nem amplia risco. Informa relógios de início/fim, códigos como reportados, presença de lacunas, candidato de soma apenas com sete relógios contíguos e código 0000 reportado, e diferença do acumulado oficial; nenhum resultado entra no avaliador. Um padrão horário zero não prova completude. Retentativa manual não automática; datas históricas do piloto expiram em sete dias. A evidência orientará um novo PR se a cobertura efetiva for demonstrada. C09 integrado após CI e UX; aguardar produção.