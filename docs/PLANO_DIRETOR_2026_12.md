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
| C01 | P0 | Diagnóstico por fonte, requisitos ausentes, histórico diário limitado, contrato e validação | Código no PR; CI/produção a confirmar |
| C02 | P0 | Causas das lacunas IFC, sondagem bruta/agregada, flags, recuperação sem afrouxar critérios | Pendente |
| C03 | P0 | Suficiência separada do risco, expiração e interpretação textual sem falsa normalidade | Pendente |
| C04 | P1 | Recuperar fontes oficiais, ou documentar bloqueios legítimos | Pendente |
| C05 | P1 | Equivalência temporal/espacial e elegibilidade observacional | Pendente |
| C06 | P1 | Verificação de previsões por horizonte e variável, amostras compactas | Pendente |
| C07 | P2 | Eficiência, limites, segurança, recuperação, sem crescimento desnecessário | Pendente |
| C08 | P2 | Contrato, notificações e recuperação do Telegram | Pendente |
| C09 | P2 | Interface de suficiência, saúde das fontes, gráficos e testes visuais | Pendente |
| C10 | P3 | Expansão analítica/territorial condicionada à evidência de benefício | Pendente |

## C01 — contrato e retomada

`data/system_health.json`: diagnóstico operacional, 18 produtos, status originais normalizados, relógio de avaliação distinto do relógio de tentativa quando informado pela fonte, última consulta bem-sucedida conhecida, referência original e idade quando disponíveis, cobertura de produtos quantificáveis, sequência de publicações com falha, requisitos faltantes do classificador final. Históricos de 30 dias locais agregados por fonte e status; contam publicações, não chamadas HTTP. Limite de 350 kB. Sem dados brutos ou mensagens de erro externas. Fixture não alimenta histórico operacional. Perda do histórico diagnóstico é explicitamente marcada, sem bloquear as demais fontes. Ainda não mede latência individual ou comprova a origem de falhas de rede; complementar em C02/C04/C07. Interface em C09, acesso direto ao JSON após implantação.

Próxima etapa: confirmar CI e publicação do PR C01, verificar JSON e nível final no log; depois C02 com sondagem de limites e lacunas, flags e diagnósticos específicos. Reversão: revert do commit do ciclo, sem apagar histórico meteorológico; arquivo diagnóstico é aditivo.
